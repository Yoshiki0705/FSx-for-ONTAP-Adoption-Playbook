#!/usr/bin/env bash
#
# Remove everything deploy.sh created, then check that nothing is left.
# The gateway stack (gateway-template.yaml, named <stack>-gateway) goes first. The stack removes the knowledge base, the vector index, the S3 Access Point and the volume
# through the Amazon FSx API. Objects written through the access point are removed first, because a
# volume that still holds them is not what the stack should be asked to delete.
#
# Without --apply this prints what it would remove and exits. It deletes nothing unless both
# --apply and --i-understand-this-deletes are given.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh disable=SC1091
. "$HERE/lib.sh"
STACK="copilot-verify"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
APPLY="false"
ACK="false"
while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    --apply) APPLY="true"; shift ;;
    --i-understand-this-deletes) ACK="true"; shift ;;
    -h | --help) echo "Usage: teardown.sh --region REGION --apply --i-understand-this-deletes [--stack-name NAME]"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
if [ "$APPLY" != "true" ] || [ "$ACK" != "true" ]; then
  echo "Plan: delete the objects under the access point, then stack $STACK in $REGION (knowledge base,"
  echo "S3 Vectors index and bucket, S3 Access Point, volume, IAM role). Nothing is deleted without"
  echo "--apply and --i-understand-this-deletes."
  exit 0
fi
require_tools
export_checksum_env
if ALIAS="$(stack_output AccessPointAlias 2>/dev/null)" && [ -n "$ALIAS" ] && [ "$ALIAS" != "None" ]; then
  log "removing objects under the access point"
  awsx s3 rm "s3://$ALIAS/" --recursive --only-show-errors || log "nothing to remove, or the access point is gone"
fi
# The gateway stack first: it reads the knowledge base id from the other stack. A missing stack is fine.
log "deleting stack $STACK-gateway"
awsx cloudformation delete-stack --stack-name "$STACK-gateway"
awsx cloudformation wait stack-delete-complete --stack-name "$STACK-gateway"
log "deleting stack $STACK"
awsx cloudformation delete-stack --stack-name "$STACK"
awsx cloudformation wait stack-delete-complete --stack-name "$STACK"
log "checking that nothing is left"
LEFT=0
if awsx cloudformation describe-stacks --stack-name "$STACK" >/dev/null 2>&1; then
  log "stack still exists"; LEFT=1
fi
N="$(awsx bedrock-agent list-knowledge-bases --query "length(knowledgeBaseSummaries[?starts_with(name, 'copilot')])" --output text)"
[ "$N" = "0" ] || { log "knowledge bases left: $N"; LEFT=1; }
[ "$LEFT" = "0" ] || die "something is left; inspect by hand"
log "teardown complete"
