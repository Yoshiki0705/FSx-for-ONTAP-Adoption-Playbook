#!/usr/bin/env bash
#
# Run the checks against the environment deploy.sh created, and write the results as JSON.
#
# Every check is an observation with a control that is expected to work, so that a failure on the
# FSx for ONTAP side can be told apart from a broken environment. For each check the result records
# what was expected, what was observed, and whether they agree. A rejection that the documentation
# predicts is recorded as a match, not as a failure.
#
# Reads the S3 Access Point, the Glue tables and the knowledge bases. It creates one temporary data
# source (check 3) and deletes it again. It writes nothing to the sample data.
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
GRAPH_WAIT_MIN=20
ONLY="1,2,3,4,5"

usage() {
  cat <<'USAGE'
Usage: verify.sh --region REGION [options]
Runs the verification checks and writes a JSON result file. Changes no sample data.

Required:
  --region REGION        The Region deploy.sh used. (Or set AWS_REGION.)
Options:
  --stack-name NAME      The stack deploy.sh created. Default: ctxverify
  --graph-wait MINUTES   How long to wait for AWS Context to build its graph from the documents
                         before recording an empty answer. Default: 20
  --only LIST            Run only these checks, for example 3,5. Default: 1,2,3,4,5
  -h, --help             Show this help.
Environment:
  AWS_CLI        Path of the AWS CLI to run. Default: aws
  CTX_STATE_DIR  Where deploy.sh saved the environment.
Checks:
  1  S3 Annotations on the access point and on the bucket
  2  Glue tables and ExecuteSql over the access point and over the bucket
  3  The S3 connector of a managed knowledge base pointed at the access point alias
  4  Documents through the S3 connector and the two custom connectors, read by AWS Context
  5  A direct knowledge base search with an allowed user, a denied user and no user, ACLs on
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    --graph-wait) need_value "$1" "$#"; GRAPH_WAIT_MIN="$2"; shift 2 ;;
    --only) need_value "$1" "$#"; ONLY="$2"; shift 2 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done

[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
printf '%s\n' "$GRAPH_WAIT_MIN" | grep -Eq '^[0-9]{1,3}$' || die "--graph-wait must be a number of minutes"
printf '%s\n' "$ONLY" | grep -Eq '^[1-5](,[1-5])*$' || die "--only must be a comma-separated list of check numbers from 1 to 5"
[ -f "$(state_dir)/outputs.json" ] || die "no saved environment for stack $STACK in $REGION. Run deploy.sh first."
[ -f "$(state_dir)/context.json" ] || die "AWS Context resources were not created (deploy.sh --skip-context?). Run deploy.sh without it."

require_tools
require_context_cli
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required

STATE="$(state_dir)"
PREFIX="$(cat "$STATE/prefix")"
ACCOUNT="$(awsx sts get-caller-identity --query Account --output text)"
RESULTS_DIR="$STATE/results"
mkdir -p "$RESULTS_DIR"
LINES="$(mktemp)"
trap 'rm -f "$LINES"' EXIT
STARTED="$(utc_and_jst)"

rec() {
  # rec ID SUBJECT EXPECTED OBSERVED MATCHES
  jq -cn --arg id "$1" --arg s "$2" --arg e "$3" --arg o "$4" --arg m "$5" \
    '{id: $id, subject: $s, expected: $e, observed: $o, matches: $m}' >>"$LINES"
  log "check $1 [$2]: $4  (expected: $3; matches: $5)"
}

oneline() {
  tr '\n' ' ' | sed -E 's/[[:space:]]+/ /g; s/^ //; s/ $//' | cut -c1-280
}

# AWS Context refuses a sign-in that uses the legacy experience of trusted identity propagation
# (IAM Identity Center) when it queries a Glue table. So the AWS Context queries run as the
# verifier role the stack creates, with credentials from an assumed role session. The credentials
# live in this process's memory and are handed to one child process at a time, never printed.
V_AK="" V_SK="" V_ST=""
acquire_verifier() {
  local creds
  creds="$(awsx sts assume-role --role-arn "$(out VerifierRoleArn)" --role-session-name ctxverify \
    --duration-seconds 3600 --query Credentials --output json)" || die "could not assume the verifier role"
  V_AK="$(jq -r .AccessKeyId <<<"$creds")"
  V_SK="$(jq -r .SecretAccessKey <<<"$creds")"
  V_ST="$(jq -r .SessionToken <<<"$creds")"
}

awsv() {
  (
    export AWS_ACCESS_KEY_ID="$V_AK" AWS_SECRET_ACCESS_KEY="$V_SK" AWS_SESSION_TOKEN="$V_ST"
    unset AWS_PROFILE AWS_DEFAULT_PROFILE
    exec "$AWS_BIN" --region "$REGION" "$@"
  )
}

# A request the CLI refused to build never reached AWS, so it says nothing about the service.
is_client_error() {
  case "$1" in *ParamValidation*) return 0 ;; *) return 1 ;; esac
}

# ------------------------------------------------------------------------- check 1: S3 Annotations
check_annotations() {
  local payload bucket subject res
  payload="$(mktemp)"
  printf '{"checked_by":"verify.sh"}\n' >"$payload"
  for subject in access-point bucket; do
    if [ "$subject" = access-point ]; then bucket="$(out AccessPointAlias)"; else bucket="$(out ControlBucketName)"; fi
    if res="$(awsx s3api put-object-annotation --bucket "$bucket" --key tables/orders/orders.csv \
      --annotation-name ctxverify --annotation-payload "$payload" 2>&1)"; then
      if [ "$subject" = bucket ]; then
        rec 1 "$subject" "accepted" "accepted" true
      else
        rec 1 "$subject" "rejected (documented: not supported)" "accepted" false
      fi
      awsx s3api delete-object-annotation --bucket "$bucket" --key tables/orders/orders.csv --annotation-name ctxverify >/dev/null 2>&1 || true
    elif is_client_error "$res"; then
      rec 1 "$subject" "a response from the service" "the request was not sent: $(printf '%s' "$res" | oneline)" false
    else
      if [ "$subject" = access-point ]; then
        rec 1 "$subject" "rejected (documented: not supported)" "rejected: $(printf '%s' "$res" | oneline)" true
      else
        rec 1 "$subject" "accepted" "rejected: $(printf '%s' "$res" | oneline)" false
      fi
    fi
  done
  rm -f "$payload"
}

# ------------------------------------------------------------------------- check 2: tables
expected_totals() {
  awk -F, 'NR > 1 {s[$3] += $6} END {for (r in s) printf "%s=%.2f\n", r, s[r]}' "$HERE/sample-data/tables/orders/orders.csv" | sort | paste -sd';' -
}

observed_totals() {
  # observed_totals CONNECTION_ID DATABASE
  local table_arn="arn:aws:glue:$REGION:$ACCOUNT:table/$2/orders" res try
  local query
  query="$(jq -cn --arg t "$table_arn" '{sql: {statement: ("SELECT \"region\", SUM(\"amount_usd\") AS \"total\" FROM \"" + $t + "\" GROUP BY \"region\" ORDER BY \"region\""), tables: [{glueTableArn: $t}]}}')"
  for try in 1 2 3 4 5; do
    if res="$(awsv context execute-sql --agent-context-id "$(ctxid ctx_tables)" --connection-id "$1" --sql-query "$query" --output json 2>&1)"; then
      printf '%s' "$res" | jq -r '.rows[] | .values | [(.[0].stringValue), ((.[1].doubleValue // (.[1].stringValue | tonumber)) | tostring)] | @tsv' |
        awk -F'\t' '{printf "%s=%.2f\n", $1, $2}' | sort | paste -sd';' -
      return 0
    fi
    [ "$try" -lt 5 ] || {
      printf 'ERROR: %s' "$(printf '%s' "$res" | oneline)"
      return 0
    }
    sleep 20
  done
}

check_tables() {
  local want got db conn tables
  want="$(expected_totals)"
  for db in fsx ctl; do
    local dbname="${PREFIX}_$db"
    tables="$(awsx glue get-tables --database-name "$dbname" --query 'TableList[].Name' --output text 2>&1 | oneline)"
    if [ "$tables" = "orders" ]; then
      rec 2a "glue-$db" "the crawler created table orders" "tables: $tables" true
    else
      rec 2a "glue-$db" "the crawler created table orders" "tables: ${tables:-none}" false
    fi
    conn="$(ctxid "conn_$PREFIX-glue-$db")"
    got="$(observed_totals "$conn" "$dbname")"
    if [ "$got" = "$want" ]; then
      rec 2b "execute-sql-$db" "$want" "$got" true
    else
      rec 2b "execute-sql-$db" "$want" "$got" false
    fi
  done
}

# ------------------------------------------------------------------------- check 3: S3 connector
# A new data source is CREATING for a short while and then settles on AVAILABLE or FAILED.
wait_while_creating() {
  local kb="$1" id="$2" st deadline=$(($(date +%s) + 300))
  while :; do
    st="$(awsx bedrock-agent get-data-source --knowledge-base-id "$kb" --data-source-id "$id" --query dataSource.status --output text 2>/dev/null || true)"
    [ "$st" = "CREATING" ] || [ -z "$st" ] || return 0
    [ "$(date +%s)" -ge "$deadline" ] && return 0
    sleep 5
  done
}

# Remove a data source this check left behind earlier. A data source that is still CREATING cannot
# be deleted, so wait for it first. Without this, a leftover makes the next run fail on the name.
drop_alias_data_source() {
  local kb="$1" id
  id="$(awsx bedrock-agent list-data-sources --knowledge-base-id "$kb" \
    --query "dataSourceSummaries[?name=='s3-fsx-alias'].dataSourceId | [0]" --output text 2>/dev/null | sed 's/^None$//')"
  [ -n "$id" ] || return 0
  wait_while_creating "$kb" "$id"
  awsx bedrock-agent delete-data-source --knowledge-base-id "$kb" --data-source-id "$id" >/dev/null 2>&1 || true
  # Deleting a data source whose content is removed with it takes a few minutes.
  local deadline=$(($(date +%s) + 900))
  while [ -n "$(awsx bedrock-agent list-data-sources --knowledge-base-id "$kb" --query "dataSourceSummaries[?name=='s3-fsx-alias'].dataSourceId | [0]" --output text 2>/dev/null | sed 's/^None$//')" ]; do
    [ "$(date +%s)" -ge "$deadline" ] && die "could not remove the leftover data source s3-fsx-alias"
    sleep 5
  done
}

check_connector_alias() {
  local kb alias cfg res ds status job jstatus indexed dstate
  kb="$(out KnowledgeBaseS3Id)"
  alias="$(out AccessPointAlias)"
  drop_alias_data_source "$kb"
  cfg="$(jq -cn --arg b "$alias" --arg a "$ACCOUNT" \
    '{type: "MANAGED_KNOWLEDGE_BASE_CONNECTOR", managedKnowledgeBaseConnectorConfiguration: {connectorParameters: {type: "S3", version: "1", connectionConfiguration: {bucketName: $b, bucketOwnerAccountId: $a}}}}')"
  if ! res="$(awsx bedrock-agent create-data-source --knowledge-base-id "$kb" --name s3-fsx-alias \
    --data-source-configuration "$cfg" --data-deletion-policy DELETE --output json 2>&1)"; then
    if is_client_error "$res" || printf '%s' "$res" | grep -q "already exists"; then
      rec 3 "s3-connector-with-access-point-alias" "a response about the connector configuration" "the check itself failed: $(printf '%s' "$res" | oneline)" false
    else
      rec 3 "s3-connector-with-access-point-alias" "not accepted (documented prerequisite: a general purpose bucket)" "rejected at creation: $(printf '%s' "$res" | oneline)" true
    fi
    return 0
  fi
  ds="$(printf '%s' "$res" | jq -r '.dataSource.dataSourceId')"
  status="created"
  # A sync cannot start until the data source is AVAILABLE, and it can settle on FAILED instead.
  wait_while_creating "$kb" "$ds"
  dstate="$(awsx bedrock-agent get-data-source --knowledge-base-id "$kb" --data-source-id "$ds" --query dataSource.status --output text 2>&1 | oneline)"
  if [ "$dstate" != "AVAILABLE" ]; then
    local why
    why="$(awsx bedrock-agent get-data-source --knowledge-base-id "$kb" --data-source-id "$ds" --query 'dataSource.failureReasons[0]' --output text 2>&1 | sed -E 's/[0-9]{12}/<acct>/g' | oneline)"
    rec 3 "s3-connector-with-access-point-alias" "not usable (documented prerequisite: a general purpose bucket)" "created; data source status $dstate; reason: $why" true
    awsx bedrock-agent delete-data-source --knowledge-base-id "$kb" --data-source-id "$ds" >/dev/null 2>&1 || true
    return 0
  fi
  if job="$(awsx bedrock-agent start-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" --query ingestionJob.ingestionJobId --output text 2>&1)"; then
    wait_for 600 15 COMPLETE awsx bedrock-agent get-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" --ingestion-job-id "$job" --query ingestionJob.status --output text || true
    jstatus="$(awsx bedrock-agent get-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" --ingestion-job-id "$job" --query ingestionJob.status --output text 2>&1 | oneline)"
    indexed="$(awsx bedrock-agent get-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" --ingestion-job-id "$job" --query 'ingestionJob.statistics.numberOfNewDocumentsIndexed' --output text 2>&1 | oneline)"
    status="created; sync $jstatus; documents indexed: $indexed"
    if [ "$indexed" = "0" ] || [ "$indexed" = "None" ]; then
      rec 3 "s3-connector-with-access-point-alias" "not accepted (documented prerequisite: a general purpose bucket)" "$status" true
    else
      rec 3 "s3-connector-with-access-point-alias" "not accepted (documented prerequisite: a general purpose bucket)" "$status" false
    fi
  else
    rec 3 "s3-connector-with-access-point-alias" "not accepted (documented prerequisite: a general purpose bucket)" "created; sync did not start: $(printf '%s' "$job" | oneline)" true
  fi
  awsx bedrock-agent delete-data-source --knowledge-base-id "$kb" --data-source-id "$ds" >/dev/null 2>&1 || true
}

# ------------------------------------------------------------------------- check 4: documents
ask() {
  # ask AGENT_CONTEXT_KEY  -> prints: <count of retrieved items>|<yes/no found 45 days>|<citations>|<answer>
  local res
  res="$(awsv context agentic-retrieve --agent-context-id "$(ctxid "ctx_$1")" \
    --messages 'role=USER,content=How many days does a buyer have to return an unused product?' --output json 2>&1)" || {
    printf 'ERROR|no|0|%s' "$(printf '%s' "$res" | oneline)"
    return 0
  }
  printf '%s' "$res" | jq -r '
    [ (.retrievedContext | length),
      ((([.retrievedContext[]?.content.text // empty] + [.answer // empty]) | join(" ") | test("45")) | if . then "yes" else "no" end),
      ((.citations // []) | length),
      ((.answer // "") | gsub("[\\n\\r]+"; " ") | .[0:200]) ] | join("|")'
}

check_documents() {
  local key label deadline result count found
  for key in docs_s3 docs_custom docs_customacl; do
    deadline=$(($(date +%s) + GRAPH_WAIT_MIN * 60))
    while :; do
      result="$(ask "$key")"
      count="${result%%|*}"
      found="$(printf '%s' "$result" | cut -d'|' -f2)"
      [ "$found" = "yes" ] && break
      # ERROR with a PYI- marker is the local CLI failing to start, not a reply from the service.
      if [ "$count" = "ERROR" ]; then
        case "$result" in *PYI-*) ;; *) break ;; esac
      fi
      [ "$(date +%s)" -ge "$deadline" ] && break
      log "$key: no answer yet (retrieved items: $count); the graph can take about 10 minutes to fill"
      sleep 60
    done
    case "$key" in
      docs_s3) label="s3-connector-over-bucket" ;;
      docs_custom) label="custom-connector-acl-off" ;;
      docs_customacl) label="custom-connector-acl-on" ;;
      *) label="$key" ;;
    esac
    if [ "$key" = docs_customacl ]; then
      rec 4 "$label" "observation only: the caller is an IAM role, not a user matching an ACL entry" "retrieved|45 days found|citations|answer = $result" n/a
    elif [ "$found" = "yes" ]; then
      rec 4 "$label" "the answer contains 45 days" "retrieved|45 days found|citations|answer = $result" true
    else
      rec 4 "$label" "the answer contains 45 days" "retrieved|45 days found|citations|answer = $result" false
    fi
  done
}

# ------------------------------------------------------------------------- check 5: ACL-aware search
retrieve_as() {
  # retrieve_as KB_OUTPUT_KEY USER_OR_EMPTY  -> prints: <results>|<yes/no found 45 days>|<error or empty>
  local args res
  args=(bedrock-agent-runtime retrieve --knowledge-base-id "$(out "$1")"
    --retrieval-query 'text=How many days does a buyer have to return an unused product?')
  [ -z "$2" ] || args+=(--user-context "userId=$2")
  if ! res="$(awsx "${args[@]}" --output json 2>&1)"; then
    printf 'ERROR|no|%s' "$(printf '%s' "$res" | oneline)"
    return 0
  fi
  printf '%s' "$res" | jq -r '[(.retrievalResults | length),
    ((([.retrievalResults[]?.content.text // empty] | join(" ")) | test("45 days")) | if . then "yes" else "no" end), ""] | join("|")'
}

check_acl_retrieval() {
  local r count found ok
  # judge SUBJECT EXPECTED: records the result of the search just made, with the agreement in $ok.
  judge() {
    if [ "$ok" = true ]; then
      rec 5 "$1" "$2" "results=$count, 45 days found=$found" true
    else
      rec 5 "$1" "$2" "results=$count, 45 days found=$found ($r)" false
    fi
  }
  parse() {
    count="${r%%|*}"
    found="$(printf '%s' "$r" | cut -d'|' -f2)"
  }
  # Control: the knowledge base with ACLs off answers without any user.
  r="$(retrieve_as KnowledgeBaseCustomId "")"; parse
  ok=false; [ "$found" = "yes" ] && ok=true
  judge acls-off-no-user "answers without a user"
  r="$(retrieve_as KnowledgeBaseCustomAclId alice@example.com)"; parse
  ok=false; [ "$found" = "yes" ] && ok=true
  judge acls-on-allowed-user "the document is returned"
  r="$(retrieve_as KnowledgeBaseCustomAclId bob@example.com)"; parse
  ok=false; [ "$count" != "ERROR" ] && [ "$found" = "no" ] && ok=true
  judge acls-on-denied-user "the denied document is not returned"
  r="$(retrieve_as KnowledgeBaseCustomAclId "")"; parse
  ok=false; [ "$count" = "0" ] && ok=true
  judge acls-on-no-user "zero results (documented: ACL-enabled sources return nothing without a user)"
}

want() {
  case ",$ONLY," in *",$1,"*) return 0 ;; *) return 1 ;; esac
}

acquire_verifier
log "AWS Context queries run as $(awsv sts get-caller-identity --query Arn --output text | sed -E 's/[0-9]{12}/<acct>/g')"
want 1 && check_annotations
want 2 && check_tables
want 3 && check_connector_alias
want 4 && check_documents
want 5 && check_acl_retrieval

OUTFILE="$RESULTS_DIR/$(date -u +%Y%m%dT%H%M%SZ).json"
jq -s --arg region "$REGION" --arg stack "$STACK" --arg started "$STARTED" --arg cli "$("$AWS_BIN" --version 2>&1 | head -n 1)" \
  '{environment: {region: $region, stack: $stack, started: $started, aws_cli: $cli}, checks: .}' "$LINES" >"$OUTFILE"
log "results: $OUTFILE"
printf '\n%-4s %-42s %-8s\n' check subject matches
jq -r '.checks[] | [.id, .subject, .matches] | @tsv' "$OUTFILE" | awk -F'\t' '{printf "%-4s %-42s %-8s\n", $1, $2, $3}'
