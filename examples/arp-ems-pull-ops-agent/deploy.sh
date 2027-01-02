#!/usr/bin/env bash
# Package and deploy the ARP/AI EMS poller. Reuses an existing VPC, subnet, fsxadmin secret and
# artifact bucket. Run twice: first without TLS_SHA256, then invoke {"action":"fingerprint"} and
# deploy again with the value it returns.
#
#   STACK=arp-ems-pull FS_ID=fs-0123456789abcdef0 FS_NAME=myfs \
#   ONTAP_SECRET_ARN=arn:aws:secretsmanager:...  VPC_ID=vpc-...  SUBNET_IDS=subnet-a,subnet-b \
#   ARTIFACT_BUCKET=my-bucket  [WEBHOOK_SECRET_ARN=arn:...]  [TLS_SHA256=...]  [ALLOW_TEST_EVENT=false] \
#   [FS_SG_ID=sg-...  security group of the file system, when it does not already allow the subnets] \
#   ./deploy.sh
set -euo pipefail
cd "$(dirname "$0")"
REGION="${REGION:-ap-northeast-1}"
: "${STACK:?}" "${FS_ID:?}" "${ONTAP_SECRET_ARN:?}" "${VPC_ID:?}" "${SUBNET_IDS:?}" "${ARTIFACT_BUCKET:?}"
OUT="$(mktemp)"; trap 'rm -f "$OUT"' EXIT

aws cloudformation package --region "$REGION" --template-file template.yaml \
  --s3-bucket "$ARTIFACT_BUCKET" --s3-prefix "$STACK" --output-template-file "$OUT" >/dev/null

aws cloudformation deploy --region "$REGION" --stack-name "$STACK" --template-file "$OUT" \
  --capabilities CAPABILITY_IAM --parameter-overrides \
  FileSystemId="$FS_ID" FileSystemName="${FS_NAME:-}" \
  ManagementHost="management.${FS_ID}.fsx.${REGION}.amazonaws.com" \
  TlsSha256="${TLS_SHA256:-}" OntapSecretArn="$ONTAP_SECRET_ARN" \
  WebhookSecretArn="${WEBHOOK_SECRET_ARN:-}" VpcId="$VPC_ID" SubnetIds="$SUBNET_IDS" \
  FileSystemSecurityGroupId="${FS_SG_ID:-}" WebhookCooldownMinutes="${WEBHOOK_COOLDOWN_MINUTES:-20}" \
  ScheduleExpression="${SCHEDULE:-rate(5 minutes)}" AllowTestEvent="${ALLOW_TEST_EVENT:-false}"

aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
  --query 'Stacks[0].Outputs' --output table
