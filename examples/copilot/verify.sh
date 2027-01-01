#!/usr/bin/env bash
#
# Ask the knowledge base three questions and record what comes back.
#   1. A question the all-staff documents answer: is the source document shown, as a path through the
#      access point?
#   2. A question only the finance-only document answers, with no filter: does the knowledge base
#      return it? (It does not read file permissions, so it is expected to.)
#   3. The same question with the filter access=all-staff: is the finance-only document gone?
# Results go to the state directory as JSON. Nothing is created.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh disable=SC1091
. "$HERE/lib.sh"
STACK="copilot-verify"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    -h | --help) echo "Usage: verify.sh --region REGION [--stack-name NAME]"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
require_tools
STATE="$(state_dir)"
mkdir -p "$STATE"
KB_ID="$(stack_output KnowledgeBaseId)"
retrieve() {
  # retrieve NAME QUERY [FILTER_JSON]
  local out="$STATE/retrieve-$1.json"
  if [ $# -ge 3 ]; then
    awsx bedrock-agent-runtime retrieve --knowledge-base-id "$KB_ID" \
      --retrieval-query "{\"text\":\"$2\"}" \
      --retrieval-configuration "{\"vectorSearchConfiguration\":{\"numberOfResults\":5,\"filter\":$3}}" >"$out"
  else
    awsx bedrock-agent-runtime retrieve --knowledge-base-id "$KB_ID" \
      --retrieval-query "{\"text\":\"$2\"}" \
      --retrieval-configuration '{"vectorSearchConfiguration":{"numberOfResults":5}}' >"$out"
  fi
  jq -r --arg n "$1" '.retrievalResults[] | "\($n)\t\(.score)\t\(.location.s3Location.uri)"' "$out"
}
log "1. all-staff question (no filter)"
retrieve q1 "国内出張の宿泊費の上限はいくらですか"
log "2. finance-only question (no filter)"
retrieve q2 "役員報酬の改定は年に何回ですか"
log "3. finance-only question with filter access=all-staff"
retrieve q3 "役員報酬の改定は年に何回ですか" '{"equals":{"key":"access","value":"all-staff"}}'
log "raw responses are in $STATE"
