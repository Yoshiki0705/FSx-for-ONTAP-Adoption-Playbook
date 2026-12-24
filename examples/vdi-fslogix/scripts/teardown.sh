#!/usr/bin/env bash
# Deletes everything deploy.sh and post-deploy.sh created, in reverse order, and nothing else.
#   scripts/teardown.sh
# You type the prefix to confirm. Before running it, save what you need (see cleanup/cleanup-plan.md,
# section 2): the results, the logs in the artifact bucket, and the cost record.
# Scope: the stacks <prefix>-01..05 (with everything they own: file systems, SVM, volumes, shares, ACLs,
# directory and the AD objects in it, instances, VPC) and the secret <prefix>/test-users. The script
# never enables or changes any retention or lock setting.
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"

LOG="$ROOT/results/logs/build/teardown-$(date -u +%Y%m%dT%H%M%SZ).log"; mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1

acct=$(aws sts get-caller-identity --query Account --output text)
echo "account: ${acct:0:4}******** region: $REGION prefix: $PREFIX"
for s in 05-compute 04-fsx-windows 03b-ontap-svm 03-fsx-ontap 02-directory 01-network; do
  st=$(aws cloudformation describe-stacks --stack-name "$(stack "$s")" --query 'Stacks[0].StackStatus' --output text 2>/dev/null) || st="(none)"
  echo "  $(stack "$s"): $st"
done
printf 'Type the prefix (%s) to delete the stacks above: ' "$PREFIX"
read -r answer
[ "$answer" = "$PREFIX" ] || { echo "stopped"; exit 1; }

ontap_fs=$(out 03-fsx-ontap FileSystemId); win_fs=$(out 04-fsx-windows FileSystemId)
started_iso=$(date -u +%Y-%m-%dT%H:%M:%S)
bucket=$(out 01-network ArtifactBucketName)

delete_stack() {
  local name; name=$(stack "$1")
  aws cloudformation describe-stacks --stack-name "$name" >/dev/null 2>&1 || { echo "absent: $name"; return 0; }
  echo "deleting $name ..."
  aws cloudformation delete-stack --stack-name "$name"
  if aws cloudformation wait stack-delete-complete --stack-name "$name"; then
    echo "  deleted: $name"
  else
    echo "  FAILED: $name. Read the events, fix the cause, and run teardown.sh again:" >&2
    # shellcheck disable=SC2016 # the backticks are JMESPath literals, not shell
    aws cloudformation describe-stack-events --stack-name "$name" --max-items 10 \
      --query 'StackEvents[?contains(ResourceStatus,`FAILED`)].[LogicalResourceId,ResourceStatusReason]' --output text >&2
    return 1
  fi
}

# Instances and the Windows file system first; the SVM must go while the directory still exists, so that
# ONTAP can remove its computer object.
# DataSync tasks and locations from A-17 (tagged with this prefix) hold ENIs in the VPC; remove them first.
"$ROOT/scripts/datasync-a17.sh" delete || echo "  DataSync cleanup failed; check the DataSync console" >&2
delete_stack 05-compute
delete_stack 04-fsx-windows
delete_stack 03b-ontap-svm
delete_stack 03-fsx-ontap
# RDS SAL (License Manager user-based subscriptions, docs/rds-sal-setup.md): unsubscribe the users, delete the
# managed RD Licensing server, and deregister the directory while it still exists. Billing for a user stops
# at the end of the month in which the user is removed from the directory, which the 02 stack deletion does.
dir_id=$(out 02-directory DirectoryId)
if [ -n "$dir_id" ]; then
  idp="ActiveDirectoryIdentityProvider={DirectoryId=$dir_id}"
  for u in $(aws license-manager-user-subscriptions list-product-subscriptions --product REMOTE_DESKTOP_SERVICES \
               --identity-provider "$idp" --query "ProductUserSummaries[?Status=='SUBSCRIBED' || Status=='AUTO_SUBSCRIBED'].Username" --output text 2>/dev/null); do
    aws license-manager-user-subscriptions stop-product-subscription --username "$u" --product REMOTE_DESKTOP_SERVICES \
      --identity-provider "$idp" >/dev/null && echo "  RDS SAL unsubscribed: $u"
  done
  # Only this directory's endpoint, and only one not already deleted: the account is shared, and a deleted
  # endpoint stays in the list (DeleteLicenseServerEndpoint then fails with "already deleted").
  idp_arn=$(aws license-manager-user-subscriptions list-identity-providers \
              --query "IdentityProviderSummaries[?IdentityProvider.ActiveDirectoryIdentityProvider.DirectoryId=='$dir_id'].IdentityProviderArn | [0]" \
              --output text 2>/dev/null)
  for arn in $(aws license-manager-user-subscriptions list-license-server-endpoints \
                 --query "LicenseServerEndpoints[?IdentityProviderArn=='$idp_arn' && LicenseServerEndpointProvisioningStatus!='DELETED'].LicenseServerEndpointArn" \
                 --output text 2>/dev/null); do
    aws license-manager-user-subscriptions delete-license-server-endpoint --license-server-endpoint-arn "$arn" \
      --server-type RDS_SAL >/dev/null && echo "  RD Licensing server endpoint deleted"
  done
  # A user who signed in to a session host shows as AUTO_SUBSCRIBED, and unsubscribing is asynchronous
  # (UNSUBSCRIBING). Deregistering the directory before every user reads UNSUBSCRIBED fails with "still has
  # active subscriptions", and the directory then cannot be deleted ("still has authorized applications").
  for _ in $(seq 1 30); do
    left=$(aws license-manager-user-subscriptions list-product-subscriptions --product REMOTE_DESKTOP_SERVICES \
             --identity-provider "$idp" --query "length(ProductUserSummaries[?Status!='UNSUBSCRIBED'])" --output text 2>/dev/null || echo 0)
    [ "${left:-0}" = 0 ] && break
    echo "  waiting for $left RDS SAL user(s) to read UNSUBSCRIBED"; sleep 20
  done
  if aws license-manager-user-subscriptions list-identity-providers --query 'IdentityProviderSummaries[].IdentityProvider' \
       --output text 2>/dev/null | grep -q "$dir_id"; then
    aws license-manager-user-subscriptions deregister-identity-provider --product REMOTE_DESKTOP_SERVICES \
      --identity-provider "$idp" >/dev/null && echo "  directory deregistered from License Manager"
  fi
fi
delete_stack 02-directory
# The bucket must be empty before the network stack can delete it.
if [ -n "$bucket" ]; then
  echo "emptying s3://$bucket ..."
  aws s3 rm "s3://$bucket" --recursive --quiet || true
fi
delete_stack 01-network

# Deleting stack 01 puts its two secrets into the Secrets Manager recovery window, and a later deploy with
# the same prefix would then fail to create them. Force-delete them, and the test-users secret that
# deploy.sh created outside the stacks. describe-secret still answers for a secret scheduled for deletion.
for name in "$PREFIX/test-users" "$PREFIX/directory-admin" "$PREFIX/fsxadmin" "license-manager-user-$PREFIX-admin"; do
  arn=$(aws secretsmanager describe-secret --secret-id "$name" --query ARN --output text 2>/dev/null) || continue
  aws secretsmanager delete-secret --secret-id "$arn" --force-delete-without-recovery >/dev/null
  sleep 10
  if aws secretsmanager describe-secret --secret-id "$arn" >/dev/null 2>&1; then
    echo "  secret still present: $name (check it in the console)" >&2
  else
    echo "  deleted: $name"
  fi
done

echo "=== checks"
# CloudFormation takes a final backup of the FSx for Windows file system and of every FSx for ONTAP volume
# when it deletes them, and neither AWS::FSx::FileSystem nor AWS::FSx::Volume has a property to skip it.
# Those backups keep costing. Delete the user-initiated backups of the two file systems created after this
# run started (a backup the user took earlier is kept). FSx for ONTAP and FSx for Windows backups are not AWS Backup recovery points, so
# no vault lock applies to them. KEEP_FINAL_BACKUPS=1 keeps them.
for fs in $ontap_fs $win_fs; do
  # JMESPath cannot order strings, so the creation time is compared in Python.
  for b in $(aws fsx describe-backups --filters "Name=file-system-id,Values=$fs" --output json \
               --query "Backups[?Type=='USER_INITIATED'].{id:BackupId,t:CreationTime}" |
             python3 -c 'import json,sys,datetime as d;s=d.datetime.fromisoformat(sys.argv[1]+"+00:00");print(" ".join(b["id"] for b in json.load(sys.stdin) if d.datetime.fromisoformat(b["t"])>=s))' "$started_iso"); do
    if [ "${KEEP_FINAL_BACKUPS:-0}" = 1 ]; then echo "  final backup kept: $b"; continue; fi
    aws fsx delete-backup --backup-id "$b" --query 'Lifecycle' --output text >/dev/null && echo "  final backup deleted: $b"
  done
  n=$(aws fsx describe-backups --filters "Name=file-system-id,Values=$fs" --query 'length(Backups)' --output text)
  echo "backups left for $fs: $n"
done
# Project tag, not Prefix: environments built before the Prefix tag existed carry only Project.
# Another copy with the same TAG_PROJECT in this Region also shows up here.
left=$(aws resourcegroupstaggingapi get-resources --tag-filters "Key=Project,Values=$TAG_PROJECT" \
        --query 'ResourceTagMappingList[].ResourceARN' --output text)
if [ -z "$left" ]; then echo "tagged resources left: 0"; else echo "tagged resources left (the tag index can lag by minutes):"; echo "$left" | tr '\t' '\n' | sed 's/^/  /'; fi
echo "log: ${LOG#"$ROOT"/}"
