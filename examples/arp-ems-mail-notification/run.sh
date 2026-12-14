#!/bin/bash
# Operator-side runner for the ARP EMS mail verification (CloudFormation + ONTAP REST scripts).
#
#   VPC_ID=vpc-... SUBNET_ID=subnet-... ./run.sh deploy
#   ./run.sh ready
#   ./run.sh phase setup | p1 | p2-prepare | p2-run | p2-observe <ISO-UTC-until> | p2-collect
#   ./run.sh phase check-dns | check-tls-relay | check-imap | syslog-stall | restore-attempt
#   ./run.sh relaylog            # relay host Postfix log (only with EnableTlsRelayHost=true)
#   ./run.sh pack                # copy all evidence from the mail host to ./evidence/<stack>/
#   ./run.sh destroy             # delete the stack, then check for leftovers
#
# Nothing here prints the fsxadmin password: the mail host reads it from Secrets Manager itself.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
STACK=${STACK:-arp-ems-mail-iac}
REGION=${REGION:-ap-northeast-1}
RELAY=${ENABLE_TLS_RELAY:-false}
EVD=${EVD:-$HERE/evidence/$STACK}
mkdir -p "$EVD"

cf_out() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text
}

ssm_cmd() {  # ssm_cmd <instance-id> <timeout-seconds> <shell script text>
  local iid=$1 to=$2 script=$3 params cid st
  params=$(python3 -c 'import json,sys; print(json.dumps({"commands":[sys.argv[1]],"executionTimeout":[sys.argv[2]]}))' "$script" "$to")
  cid=$(aws ssm send-command --region "$REGION" --instance-ids "$iid" --document-name AWS-RunShellScript \
        --parameters "$params" --query Command.CommandId --output text) || return 1
  while :; do
    sleep 10
    st=$(aws ssm get-command-invocation --region "$REGION" --command-id "$cid" --instance-id "$iid" --query Status --output text 2>/dev/null)
    case "$st" in InProgress|Pending|Delayed|"") continue ;; *) break ;; esac
  done
  aws ssm get-command-invocation --region "$REGION" --command-id "$cid" --instance-id "$iid" \
    --query '[StandardOutputContent,StandardErrorContent]' --output text
  [ "$st" = Success ]
}

case "${1:-}" in
  net-deploy)   # isolated VPC (NET_STACK); prints the values to export for deploy
    NET=${NET_STACK:-arp-ems-mail-net}
    : "${VPC_CIDR:?set VPC_CIDR to an unused /16}"
    aws cloudformation create-stack --region "$REGION" --stack-name "$NET" --template-body "file://$HERE/network-template.yaml" \
      --parameters ParameterKey=VpcCidr,ParameterValue="$VPC_CIDR" \
      --tags Key=Purpose,Value=arp-ems-mail-test >/dev/null && aws cloudformation wait stack-create-complete --region "$REGION" --stack-name "$NET" || exit 1
    aws cloudformation describe-stacks --region "$REGION" --stack-name "$NET" --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
    ;;
  net-destroy)
    NET=${NET_STACK:-arp-ems-mail-net}
    if aws cloudformation delete-stack --region "$REGION" --stack-name "$NET" \
       && aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name "$NET"; then
      echo "network stack deleted"
    else
      echo "network stack delete failed"; exit 1
    fi
    ;;
  deploy)
    : "${VPC_ID:?set VPC_ID}" "${SUBNET_ID:?set SUBNET_ID}"
    date -u +%FT%TZ > "$EVD/deploy_start.txt"
    aws cloudformation create-stack --region "$REGION" --stack-name "$STACK" \
      --template-body "file://$HERE/template.yaml" --capabilities CAPABILITY_IAM \
      --parameters ParameterKey=VpcId,ParameterValue="$VPC_ID" ParameterKey=SubnetId,ParameterValue="$SUBNET_ID" \
                   ParameterKey=EnableTlsRelayHost,ParameterValue="$RELAY" \
                   ParameterKey=EnableWebhookProbe,ParameterValue="${ENABLE_WEBHOOK:-false}" \
                   ParameterKey=DeploymentType,ParameterValue="${DEPLOYMENT_TYPE:-SINGLE_AZ_1}" \
                   ParameterKey=HostSubnetId,ParameterValue="${HOST_SUBNET_ID:-}" \
                   ParameterKey=StandbySubnetId,ParameterValue="${STANDBY_SUBNET_ID:-}" \
                   "ParameterKey=RouteTableIds,ParameterValue=${ROUTE_TABLE_IDS:-}" \
      --tags Key=Purpose,Value=arp-ems-mail-test >/dev/null || exit 1
    aws cloudformation wait stack-create-complete --region "$REGION" --stack-name "$STACK" || {
      aws cloudformation describe-stack-events --region "$REGION" --stack-name "$STACK" \
        --query "StackEvents[?contains(ResourceStatus,'FAILED')].[LogicalResourceId,ResourceStatusReason]" --output text; exit 1; }
    date -u +%FT%TZ > "$EVD/deploy_end.txt"
    aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
      --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text | grep -vE 'AdminSecretArn' > "$EVD/stack_outputs.txt"
    cf_out AdminSecretArn > "$EVD/.secret_arn"      # kept only to force-delete the secret on destroy
    echo "deployed: $(cat "$EVD/deploy_start.txt") -> $(cat "$EVD/deploy_end.txt")"
    ;;
  ready)
    MAIL=$(cf_out MailHostInstanceId)
    for _ in $(seq 1 60); do
      aws ssm describe-instance-information --region "$REGION" --filters Key=InstanceIds,Values="$MAIL" \
        --query 'InstanceInformationList[0].PingStatus' --output text 2>/dev/null | grep -q Online && break; sleep 10
    done
    for _ in $(seq 1 60); do
      ssm_cmd "$MAIL" 120 'cat /var/tmp/bootstrap-done 2>/dev/null; systemctl is-active postfix dovecot' 2>/dev/null | grep -q '^20' && break; sleep 15
    done
    ssm_cmd "$MAIL" 120 'cat /var/tmp/bootstrap-done; systemctl is-active postfix dovecot; ss -ltn | grep -E ":(25|587|143) "; postconf -n | grep -E "^(mydestination|mynetworks|smtpd_relay_restrictions|smtpd_tls_security_level) "' | tee "$EVD/ready.out"
    ;;
  phase)
    shift; NAME=$1
    MAIL=$(cf_out MailHostInstanceId); MIP=$(cf_out MailHostPrivateIp)
    MGMT=$(cf_out ManagementDnsName); SECRET=$(cf_out AdminSecretArn)
    RIP=""; [ "$RELAY" = true ] && RIP=$(cf_out RelayHostPrivateIp)
    WURL=""; [ "${ENABLE_WEBHOOK:-false}" = true ] && WURL=$(cf_out WebhookUrlOutput)
    B64=$(base64 < "$HERE/scripts/arp_ems_verify.py" | tr -d '\n')
    ENVTXT="AWS_REGION=$REGION\nSECRET_ID=$SECRET\nMGMT_DNS=$MGMT\nSVM_NAME=arpsvm\nARP_VOLUMES=arpvol1,arpvol2,arpvol3\nMAIL_HOST_IP=$MIP\nRELAY_IP=$RIP\nWEBHOOK_URL=$WURL"
    ssm_cmd "$MAIL" 7200 "echo $B64 | base64 -d > /opt/arp_ems_verify.py; printf '$ENVTXT\n' > /etc/arp-verify.env; chmod 600 /etc/arp-verify.env; set -a; . /etc/arp-verify.env; set +a; python3 /opt/arp_ems_verify.py $*" \
      | tee "$EVD/phase_$NAME.out"
    ;;
  relaylog)
    RELAYID=$(cf_out RelayHostInstanceId)
    ssm_cmd "$RELAYID" 120 "grep -E 'connect from|TLS connection established|status=sent|status=deferred|relay=' /var/log/postfix.log | cut -c1-240" | tee "$EVD/relay_postfix.out"
    ;;
  pack)
    MAIL=$(cf_out MailHostInstanceId)
    ssm_cmd "$MAIL" 300 'python3 /opt/arp_ems_verify.py pack' | tee "$EVD/pack.out"
    # The packed file is base64 of a tarball; SSM returns up to 24,000 characters of stdout per call.
    SIZE=$(grep -oE '^[0-9]+' "$EVD/pack.out" | head -1); : > "$EVD/evidence.b64"; OFF=0; CH=18000
    while [ "$OFF" -lt "${SIZE:-0}" ]; do
      ssm_cmd "$MAIL" 120 "python3 -c 'import sys; d=open(\"/var/tmp/evidence.b64\").read(); sys.stdout.write(d[$OFF:$OFF+$CH])'" \
        | tr -d '\t\r\n ' >> "$EVD/evidence.b64"
      OFF=$((OFF + CH))
    done
    GOT=$(wc -c < "$EVD/evidence.b64" | tr -d ' '); echo "fetched $GOT of ${SIZE:-0} base64 characters"
    [ "$GOT" = "${SIZE:-0}" ] || { echo "size mismatch; not unpacking"; exit 1; }
    base64 -d < "$EVD/evidence.b64" > "$EVD/evidence.tgz" && tar xzf "$EVD/evidence.tgz" -C "$EVD" && echo "unpacked into $EVD/evidence"
    ;;
  destroy)
    SECRET=$(cat "$EVD/.secret_arn" 2>/dev/null)
    date -u +%FT%TZ > "$EVD/destroy_start.txt"
    aws cloudformation delete-stack --region "$REGION" --stack-name "$STACK"
    aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name "$STACK" || {
      aws cloudformation describe-stack-events --region "$REGION" --stack-name "$STACK" \
        --query "StackEvents[?contains(ResourceStatus,'FAILED')].[LogicalResourceId,ResourceStatusReason]" --output text; exit 1; }
    date -u +%FT%TZ > "$EVD/destroy_end.txt"
    [ -n "$SECRET" ] && aws secretsmanager delete-secret --region "$REGION" --secret-id "$SECRET" --force-delete-without-recovery >/dev/null 2>&1
    # The backticks below are JMESPath literals inside --query, not shell expansions.
    # shellcheck disable=SC2016
    {
      # Counts use --query on ids and wc -w: length() is evaluated per API page and prints one number per page.
      if aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" >/dev/null 2>&1; then
        echo "stack: still exists ($(aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text))"
      else echo "stack: does not exist"; fi
      echo "FS tagged Purpose=arp-ems-mail-test: $(aws fsx describe-file-systems --region "$REGION" --query 'FileSystems[?Tags[?Key==`Purpose`&&Value==`arp-ems-mail-test`]].FileSystemId' --output text | wc -w | tr -d ' ')"
      echo "FSx for ONTAP backups tagged Purpose=arp-ems-mail-test: $(aws fsx describe-backups --region "$REGION" --query 'Backups[?Tags[?Key==`Purpose`&&Value==`arp-ems-mail-test`]].BackupId' --output text | wc -w | tr -d ' ')"
      echo "EC2 not terminated (tag): $(aws ec2 describe-instances --region "$REGION" --filters Name=tag:Purpose,Values=arp-ems-mail-test Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text | wc -w | tr -d ' ')"
      echo "security groups (tag): $(aws ec2 describe-security-groups --region "$REGION" --filters Name=tag:Purpose,Values=arp-ems-mail-test --query 'SecurityGroups[].GroupId' --output text | wc -w | tr -d ' ')"
      if [ -n "$SECRET" ]; then
        if aws secretsmanager describe-secret --region "$REGION" --secret-id "$SECRET" >/dev/null 2>&1; then echo "secret: still exists"; else echo "secret: not found (deleted)"; fi
      fi
    } | tee "$EVD/destroy_check.txt"
    ;;
  *)
    sed -n '2,13p' "$0"; exit 2 ;;
esac
