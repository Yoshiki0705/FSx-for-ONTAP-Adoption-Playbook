#!/usr/bin/env bash
#
# Remove everything deploy.sh and verify.sh created, then check that nothing is left.
#
# Order matters: the AWS Context agent contexts first, then their connections, then the extra
# data source verify.sh may have left, the bucket contents, and the stack. The stack removes the
# file system and the S3 Access Point through the Amazon FSx API. Do not remove a volume that had
# an S3 Access Point attached with the ONTAP CLI: ONTAP refuses, because the access point's
# internal bucket is still associated with it, while the Amazon FSx API succeeds.
#
# Without --apply this prints what it would remove and exits. It deletes nothing unless both
# --apply and --i-understand-this-deletes are given.
#
# Requires: the AWS CLI v2 (a release with the `context` command) and jq.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# lib.sh is checked as its own input by this gate; the gate runs shellcheck without -x, so it
# cannot follow the source on its own.
# shellcheck source=lib.sh disable=SC1091
. "$HERE/lib.sh"

STACK="ctxverify"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
PREFIX=""
APPLY="false"
ACK="false"
KEEP_DISCOVERY="false"
SKIP_CONTEXT="false"

usage() {
  cat <<'USAGE'
Usage: teardown.sh --region REGION --apply --i-understand-this-deletes [options]
Deletes the environment and checks that nothing remains. Prints the plan only without --apply.

Required:
  --region REGION                  The Region deploy.sh used. (Or set AWS_REGION.)
  --apply                          Delete. Without it the script prints the plan and exits.
  --i-understand-this-deletes      A second flag, so that shell history cannot delete by accident.
Options:
  --stack-name NAME                The stack deploy.sh created. Default: ctxverify
  --name-prefix PREFIX             Name prefix used at deploy time. Default: the saved one, or ctxverify
  --keep-glue-discovery            Do not restore the AWS Glue auto-discovery setting that deploy.sh
                                   changed. Use it if something else in the account now depends on it.
  --skip-context                   Do not delete AWS Context resources (use only if the CLI has no
                                   `context` command and you removed them another way).
  -h, --help                       Show this help.
Environment:
  AWS_CLI        Path of the AWS CLI to run. Default: aws
  CTX_STATE_DIR  Where deploy.sh saved the environment.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    --name-prefix) need_value "$1" "$#"; PREFIX="$2"; shift 2 ;;
    --apply) APPLY="true"; shift ;;
    --i-understand-this-deletes) ACK="true"; shift ;;
    --keep-glue-discovery) KEEP_DISCOVERY="true"; shift ;;
    --skip-context) SKIP_CONTEXT="true"; shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done

[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
[ -z "$PREFIX" ] || check_prefix "$PREFIX"

if [ "$APPLY" != "true" ]; then
  cat <<PLAN
Plan (nothing is deleted without --apply and --i-understand-this-deletes)
  Region .... $REGION
  Stack ..... $STACK
  Deletes ... AWS Context agent contexts and connections named <prefix>-*, any extra Amazon Bedrock
              data source verify.sh left, the control bucket's objects, the stack (file system, S3
              Access Point, buckets, Glue databases, knowledge bases, IAM roles)
  Restores .. the AWS Glue auto-discovery setting deploy.sh changed
  Then ...... lists anything left over by prefix and tag, and exits non-zero if something remains
PLAN
  exit 0
fi
[ "$ACK" = "true" ] || die "--apply also needs --i-understand-this-deletes"

# ---------------------------------------------------------------------------- from here on: AWS
require_tools
[ "$SKIP_CONTEXT" = "true" ] || require_context_cli

STATE="$(state_dir)"
mkdir -p "$STATE"
if [ -z "$PREFIX" ]; then
  if [ -f "$STATE/prefix" ]; then PREFIX="$(cat "$STATE/prefix")"; else PREFIX="ctxverify"; fi
fi
check_prefix "$PREFIX"
ACCOUNT="$(awsx sts get-caller-identity --query Account --output text)"
log "account ending ...${ACCOUNT: -4}, Region $REGION, stack $STACK, prefix $PREFIX, $(utc_and_jst)"

# A listing that fails must stop the script. Treating a failed listing as an empty one would end
# with "nothing left" because the call was refused, not because nothing was left.
list_items() {
  # list_items LABEL COMMAND...  -> one item per line; "None" and blanks removed
  local label="$1" raw
  shift
  raw="$("$@")" || die "could not list $label"
  printf '%s\n' "$raw" | tr '\t' '\n' | sed '/^None$/d;/^$/d'
}

ids_by_prefix() {
  # ids_by_prefix LIST_COMMAND  -> IDs of items whose name starts with "<prefix>-"
  list_items "AWS Context $1" awsx context "$1" --query "items[?starts_with(name, '${PREFIX}-')].id" --output text
}

delete_context_resources() {
  local id ids deadline
  ids="$(ids_by_prefix list-agent-contexts)"
  while read -r id; do
    [ -n "$id" ] || continue
    log "deleting agent context $id"
    awsx context delete-agent-context --agent-context-id "$id" >/dev/null
  done <<<"$ids"
  # Deletion is asynchronous, and a connection cannot go while an agent context still uses it.
  deadline=$(($(date +%s) + 900))
  while [ -n "$(ids_by_prefix list-agent-contexts)" ]; do
    [ "$(date +%s)" -ge "$deadline" ] && die "agent contexts are still deleting after 15 minutes"
    sleep 10
  done
  ids="$(ids_by_prefix list-connections)"
  while read -r id; do
    [ -n "$id" ] || continue
    log "deleting connection $id"
    awsx context delete-connection --connection-id "$id" >/dev/null
  done <<<"$ids"
  deadline=$(($(date +%s) + 900))
  while [ -n "$(ids_by_prefix list-connections)" ]; do
    [ "$(date +%s)" -ge "$deadline" ] && die "connections are still deleting after 15 minutes"
    sleep 10
  done
}

delete_extra_data_sources() {
  local kb ds list
  [ -f "$STATE/outputs.json" ] || return 0
  kb="$(out KnowledgeBaseS3Id)"
  [ -n "$kb" ] || return 0
  list="$(list_items "data sources of $kb" awsx bedrock-agent list-data-sources --knowledge-base-id "$kb" \
    --query "dataSourceSummaries[?name=='s3-fsx-alias'].dataSourceId" --output text)"
  while read -r ds; do
    [ -n "$ds" ] || continue
    log "deleting leftover data source $ds"
    awsx bedrock-agent delete-data-source --knowledge-base-id "$kb" --data-source-id "$ds" >/dev/null
  done <<<"$list"
}

empty_bucket() {
  local bucket
  [ -f "$STATE/outputs.json" ] || return 0
  bucket="$(out ControlBucketName)"
  [ -n "$bucket" ] || return 0
  if awsx s3api head-bucket --bucket "$bucket" >/dev/null 2>&1; then
    log "emptying $bucket"
    awsx s3 rm "s3://$bucket" --recursive >/dev/null
  fi
}

delete_stack() {
  if ! awsx cloudformation describe-stacks --stack-name "$STACK" >/dev/null 2>&1; then
    log "stack $STACK does not exist"
    return 0
  fi
  log "deleting stack $STACK (a file system takes 10 to 30 minutes)"
  awsx cloudformation delete-stack --stack-name "$STACK"
  if ! awsx cloudformation wait stack-delete-complete --stack-name "$STACK"; then
    log "the stack did not delete. Failed resources:"
    awsx cloudformation describe-stack-events --stack-name "$STACK" \
      --query "StackEvents[?ResourceStatus=='DELETE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text || true
    die "stack deletion failed. Fix the reason above and run teardown.sh again."
  fi
}

restore_discovery() {
  local prior now
  [ "$KEEP_DISCOVERY" != "true" ] || {
    log "leaving AWS Glue auto-discovery as it is (--keep-glue-discovery)"
    return 0
  }
  [ -f "$STATE/glue-discovery.prior" ] || return 0
  prior="$(cat "$STATE/glue-discovery.prior")"
  now="$(awsx glue get-catalog-discovery --query Mode --output text)"
  if [ "$prior" != "$now" ]; then
    awsx glue put-catalog-discovery --mode "$prior"
    log "AWS Glue auto-discovery: $now -> $prior"
  fi
}

leftovers() {
  # Prints one line per leftover, then "COUNT n". A failed listing stops the script (list_items).
  local n=0 items lower
  if awsx cloudformation describe-stacks --stack-name "$STACK" >/dev/null 2>&1; then
    printf 'stack %s\n' "$STACK"
    n=$((n + 1))
  fi
  report() {
    # report KIND ITEMS
    local kind="$1" item
    while read -r item; do
      [ -n "$item" ] || continue
      printf '%s %s\n' "$kind" "$item"
      n=$((n + 1))
    done <<<"$2"
  }
  if [ "$SKIP_CONTEXT" != "true" ]; then
    items="$(ids_by_prefix list-agent-contexts)"
    report agent-context "$items"
    items="$(ids_by_prefix list-connections)"
    report connection "$items"
  fi
  items="$(list_items "Glue databases" awsx glue get-databases --query "DatabaseList[?starts_with(Name, '${PREFIX}_')].Name" --output text)"
  report glue-database "$items"
  items="$(list_items "knowledge bases" awsx bedrock-agent list-knowledge-bases --query "knowledgeBaseSummaries[?starts_with(name, '${PREFIX}-')].name" --output text)"
  report knowledge-base "$items"
  items="$(list_items "FSx for ONTAP file systems" awsx fsx describe-file-systems --query "FileSystems[?Tags[?Key=='Purpose' && Value=='aws-context-verify']].FileSystemId" --output text)"
  report fsx-file-system "$items"
  lower="$(printf '%s' "$STACK" | tr '[:upper:]' '[:lower:]')"
  items="$(list_items "buckets" awsx s3api list-buckets --query "Buckets[?starts_with(Name, '${lower}-controlbucket')].Name" --output text)"
  report bucket "$items"
  printf 'COUNT %s\n' "$n"
}

[ "$SKIP_CONTEXT" = "true" ] || delete_context_resources
delete_extra_data_sources
empty_bucket
delete_stack
restore_discovery

log "checking for leftovers (prefix $PREFIX, tag Purpose=aws-context-verify)"
REPORT="$(leftovers)"
printf '%s\n' "$REPORT"
COUNT="$(printf '%s\n' "$REPORT" | awk '/^COUNT /{print $2}')"
if [ "$COUNT" = "0" ]; then
  rm -f "$STATE/outputs.json" "$STATE/context.json" "$STATE/prefix" "$STATE/glue-discovery.prior"
  log "nothing left. Saved results stay in $STATE/results"
else
  die "$COUNT resource(s) remain. Remove them by hand, then run teardown.sh again."
fi
