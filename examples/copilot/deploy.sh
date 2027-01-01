#!/usr/bin/env bash
#
# Deploy the AWS side: the stack (volume, S3 Access Point, S3 Vectors index, knowledge base),
# the fictional sample documents, and one ingestion job.
#
# Without --apply this prints the plan and exits. It calls nothing.
# Requires: the AWS CLI v2 and jq.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh disable=SC1091
. "$HERE/lib.sh"
STACK="copilot-verify"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
PREFIX="copilot"
SVM_ID=""
AP_USER="root"
APPLY="false"
usage() {
  cat <<'USAGE'
Usage: deploy.sh --region REGION --svm-id svm-... [options]
Required:
  --region REGION        Region of the file system. (Or set AWS_REGION.)
  --svm-id ID            An existing UNIX SVM (svm-...) on ONTAP 9.17.1 or later. The stack
                         creates a volume on it and nothing else on the file system.
Options:
  --apply                Create the resources. Without it, print the plan and exit.
  --stack-name NAME      Default: copilot-verify
  --name-prefix PREFIX   3-16 lower-case letters and digits. Default: copilot
  --access-point-user U  UNIX user the access point authorizes as. Default: root
  -h, --help             Show this help.
Environment:
  AWS_CLI, COPILOT_STATE_DIR
USAGE
}
while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --svm-id) need_value "$1" "$#"; SVM_ID="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    --name-prefix) need_value "$1" "$#"; PREFIX="$2"; shift 2 ;;
    --access-point-user) need_value "$1" "$#"; AP_USER="$2"; shift 2 ;;
    --apply) APPLY="true"; shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done
[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
check_prefix "$PREFIX"
printf '%s\n' "$SVM_ID" | grep -Eq '^svm-[0-9a-f]{17}$' || die "--svm-id must look like svm-0123456789abcdef0"
if [ "$APPLY" != "true" ]; then
  cat <<PLAN
Plan (nothing is created without --apply)
  Region ........ $REGION
  Stack ......... $STACK   (name prefix: $PREFIX)
  Storage ....... one new 1 GiB UNIX volume on $SVM_ID, and an S3 Access Point (network origin Internet,
                  cannot be changed later)
  Search ........ one Amazon S3 Vectors bucket and index, one Amazon Bedrock knowledge base
  Data .......... three fictional documents and their metadata sidecars, written through the access point
  Billing ....... no new file system. The volume uses capacity already paid for; embedding calls and
                  vector storage are a few cents. teardown.sh removes everything.
Run again with --apply to create it.
PLAN
  exit 0
fi
require_tools
export_checksum_env
STATE="$(state_dir)"
mkdir -p "$STATE"
ACCOUNT="$(awsx sts get-caller-identity --query Account --output text)"
log "account ending ...${ACCOUNT: -4}, Region $REGION"
printf '%s\n' "$PREFIX" >"$STATE/prefix"
log "deploying stack $STACK"
awsx cloudformation deploy --stack-name "$STACK" --template-file "$HERE/template.yaml" \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
  --parameter-overrides "NamePrefix=$PREFIX" "SvmId=$SVM_ID" "AccessPointUserName=$AP_USER"
ALIAS="$(stack_output AccessPointAlias)"
KB_ID="$(stack_output KnowledgeBaseId)"
DS_ID="$(stack_output DataSourceId)"
log "access point alias: $ALIAS"
DATA="$STATE/sample-data"
rm -rf "$DATA"
"$HERE/generate-sample-data.sh" "$DATA"
log "writing sample documents through the access point"
awsx s3 cp "$DATA" "s3://$ALIAS/" --recursive --only-show-errors
awsx s3 ls "s3://$ALIAS/" --recursive
log "starting ingestion"
JOB="$(awsx bedrock-agent start-ingestion-job --knowledge-base-id "$KB_ID" --data-source-id "$DS_ID" \
  --query ingestionJob.ingestionJobId --output text)"
for _ in $(seq 1 60); do
  STATUS="$(awsx bedrock-agent get-ingestion-job --knowledge-base-id "$KB_ID" --data-source-id "$DS_ID" \
    --ingestion-job-id "$JOB" --query ingestionJob.status --output text)"
  log "ingestion: $STATUS"
  case "$STATUS" in
    COMPLETE) break ;;
    FAILED) break ;;
  esac
  sleep 10
done
awsx bedrock-agent get-ingestion-job --knowledge-base-id "$KB_ID" --data-source-id "$DS_ID" \
  --ingestion-job-id "$JOB" --query 'ingestionJob.{status:status,statistics:statistics,failureReasons:failureReasons}' \
  >"$STATE/ingestion-$JOB.json"
cat "$STATE/ingestion-$JOB.json"
[ "$STATUS" = "COMPLETE" ] || die "ingestion did not complete: $STATUS"
log "done. Next: verify.sh --region $REGION"
