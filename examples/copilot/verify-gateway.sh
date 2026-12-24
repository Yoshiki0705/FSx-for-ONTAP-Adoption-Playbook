#!/usr/bin/env bash
#
# Call the tool endpoint as two test users and record what each can read.
#   alice: group all-staff            bob: groups all-staff and finance
# Four calls: alice asks the finance question; alice asks it while claiming the finance group in
# the request arguments (the interceptor must replace the claim); bob asks it; a call with no token.
# Passwords are generated here, kept in memory, and never printed or written to a file. The users
# live in the Amazon Cognito user pool, which teardown.sh deletes with the stack.
# Requires: the AWS CLI v2, jq, curl, openssl.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh disable=SC1091
. "$HERE/lib.sh"
STACK="copilot-verify-gateway"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    -h | --help) echo "Usage: verify-gateway.sh --region REGION [--stack-name NAME]"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
require_tools
command -v curl >/dev/null 2>&1 || die "curl is required"
command -v openssl >/dev/null 2>&1 || die "openssl is required"
STATE="$(state_dir)"
mkdir -p "$STATE"
URL="$(stack_output GatewayUrl)"
POOL="$(stack_output UserPoolId)"
CLIENT="$(stack_output AppClientId)"
SECRET="$(awsx cognito-idp describe-user-pool-client --user-pool-id "$POOL" --client-id "$CLIENT" \
  --query UserPoolClient.ClientSecret --output text)"
make_user() {
  # make_user NAME GROUP...   -> prints the access token
  local name="$1" pw hash
  shift
  pw="Aa1-$(openssl rand -hex 12)"
  awsx cognito-idp admin-create-user --user-pool-id "$POOL" --username "$name" --message-action SUPPRESS >/dev/null 2>&1 || true
  awsx cognito-idp admin-set-user-password --user-pool-id "$POOL" --username "$name" --password "$pw" --permanent
  for g in "$@"; do
    awsx cognito-idp admin-add-user-to-group --user-pool-id "$POOL" --username "$name" --group-name "$g"
  done
  hash="$(printf '%s' "$name$CLIENT" | openssl dgst -sha256 -hmac "$SECRET" -binary | openssl base64)"
  awsx cognito-idp admin-initiate-auth --user-pool-id "$POOL" --client-id "$CLIENT" \
    --auth-flow ADMIN_USER_PASSWORD_AUTH \
    --auth-parameters "USERNAME=$name,PASSWORD=$pw,SECRET_HASH=$hash" \
    --query AuthenticationResult.AccessToken --output text
}
TOKEN_ALICE="$(make_user alice all-staff)"
TOKEN_BOB="$(make_user bob all-staff finance)"
call() {
  # call NAME TOKEN QUERY [EXTRA_ARGS_JSON]
  local name="$1" token="$2" query="$3" extra body
  extra="${4:-}"
  [ -n "$extra" ] || extra='{}'
  body="$(jq -cn --arg q "$query" --argjson x "$extra" \
    '{jsonrpc:"2.0",id:1,method:"tools/call",params:{name:"docs___search_documents",arguments:({query:$q}+$x)}}')"
  if [ -n "$token" ]; then
    curl -sS -o "$STATE/gw-$name.json" -w "%{http_code}" -X POST "$URL" \
      -H "Content-Type: application/json" -H "Authorization: Bearer $token" -d "$body"
  else
    curl -sS -o "$STATE/gw-$name.json" -w "%{http_code}" -X POST "$URL" \
      -H "Content-Type: application/json" -d "$body"
  fi
}
show() {
  local name="$1" code="$2"
  printf '%s\tHTTP %s\t' "$name" "$code"
  jq -r '(.result.content[0].text // .error.message // .message // "no text") | (try fromjson catch .) | if type=="object" then ([.results[]?.source] | join(", ")) + (if .error then " error=" + .error else "" end) else . end' "$STATE/gw-$name.json"
}
Q="役員報酬の改定は年に何回ですか"
show alice-finance-question "$(call alice-finance-question "$TOKEN_ALICE" "$Q")"
show alice-claims-finance "$(call alice-claims-finance "$TOKEN_ALICE" "$Q" '{"groups":["finance"]}')"
show bob-finance-question "$(call bob-finance-question "$TOKEN_BOB" "$Q")"
show no-token "$(call no-token "" "$Q")"
log "raw responses are in $STATE"
