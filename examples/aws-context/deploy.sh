#!/usr/bin/env bash
#
# Deploy the AWS Context verification environment: the CloudFormation stack, the sample data,
# the AWS Glue crawls, and the AWS Context connections and agent contexts.
#
# Without --apply this prints the plan and the billable resources and exits. It calls nothing.
#
# The stack creates an Amazon FSx for NetApp ONTAP file system, which bills by the hour until
# teardown.sh removes it. Read the Cost section of README.md first.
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
PREFIX="ctxverify"
EXISTING_VOLUME=""
VPC_ID=""
SUBNET_ID=""
AP_USER="root"
APPLY="false"
ENABLE_DISCOVERY="false"
SKIP_CONTEXT="false"
ALLOW_REGION="false"

usage() {
  cat <<'USAGE'
Usage: deploy.sh --region REGION [options]
Deploys the stack, loads the sample data, crawls it, and creates the AWS Context resources.
Prints the plan and changes nothing unless --apply is given.

Required:
  --region REGION             An AWS Context Region: us-east-1, us-west-2 or eu-west-1.
                              (Or set AWS_REGION.)
Options:
  --apply                     Create the resources. Without it, print the plan and exit.
  --stack-name NAME           CloudFormation stack name. Default: ctxverify
  --name-prefix PREFIX        3-16 lower-case letters and digits. Default: ctxverify
  --existing-volume-id ID     Attach the S3 Access Point to this volume (fsvol-...) instead of
                              creating a file system, SVM and volume.
  --vpc-id ID --subnet-id ID  Where to create the new file system. Required unless
                              --existing-volume-id is given. The stack creates no network.
  --access-point-user NAME    UNIX user the access point authorizes requests as. Default: root
  --enable-glue-auto-discovery
                              AWS Context needs AWS Glue auto-discovery on. It is an account and
                              Region setting that lets anyone allowed to search the catalog find
                              metadata from other AWS services. Without this flag the script stops
                              if it is off. The previous value is saved and teardown.sh restores it.
  --skip-context              Stop after the data is loaded and crawled (no `aws context` calls).
  --allow-unsupported-region  Skip the Region check. AWS Context is not available there, so only
                              the storage side can be built.
  -h, --help                  Show this help.
Environment:
  AWS_CLI        Path of the AWS CLI to run. Default: aws
  CTX_STATE_DIR  Where the scripts remember the environment between runs.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --region) need_value "$1" "$#"; REGION="$2"; shift 2 ;;
    --stack-name) need_value "$1" "$#"; STACK="$2"; shift 2 ;;
    --name-prefix) need_value "$1" "$#"; PREFIX="$2"; shift 2 ;;
    --existing-volume-id) need_value "$1" "$#"; EXISTING_VOLUME="$2"; shift 2 ;;
    --vpc-id) need_value "$1" "$#"; VPC_ID="$2"; shift 2 ;;
    --subnet-id) need_value "$1" "$#"; SUBNET_ID="$2"; shift 2 ;;
    --access-point-user) need_value "$1" "$#"; AP_USER="$2"; shift 2 ;;
    --apply) APPLY="true"; shift ;;
    --enable-glue-auto-discovery) ENABLE_DISCOVERY="true"; shift ;;
    --skip-context) SKIP_CONTEXT="true"; shift ;;
    --allow-unsupported-region) ALLOW_REGION="true"; shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done

[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
check_region_name "$REGION"
check_stack_name "$STACK"
check_prefix "$PREFIX"
printf '%s\n' "$EXISTING_VOLUME" | grep -Eq '^(fsvol-[0-9a-f]{17})?$' || die "--existing-volume-id must look like fsvol-0123456789abcdef0"
printf '%s\n' "$VPC_ID" | grep -Eq '^(vpc-[0-9a-f]{8,17})?$' || die "--vpc-id must look like vpc-0123456789abcdef0"
printf '%s\n' "$SUBNET_ID" | grep -Eq '^(subnet-[0-9a-f]{8,17})?$' || die "--subnet-id must look like subnet-0123456789abcdef0"
if [ -z "$EXISTING_VOLUME" ]; then
  [ -n "$VPC_ID" ] || die "--vpc-id is required unless --existing-volume-id is given (the stack creates no network)"
  [ -n "$SUBNET_ID" ] || die "--subnet-id is required unless --existing-volume-id is given"
fi
if [ "$ALLOW_REGION" != "true" ] && ! region_is_ga "$REGION"; then
  die "AWS Context is not generally available in $REGION (available: $GA_REGIONS). Every source must be in the same Region as the agent context. Use --allow-unsupported-region to build the storage side anyway."
fi

if [ "$APPLY" != "true" ]; then
  cat <<PLAN
Plan (nothing is created without --apply)
  Region ........ $REGION
  Stack ......... $STACK   (name prefix: $PREFIX)
  Storage ....... $([ -n "$EXISTING_VOLUME" ] && echo "existing volume $EXISTING_VOLUME (access point only)" || echo "new FSx for ONTAP file system, SVM, volume and S3 Access Point in $SUBNET_ID")
  Other ......... control S3 bucket, 2 AWS Glue databases and crawlers, 3 Amazon Bedrock managed
                  knowledge bases, 6 IAM roles
  AWS Context ... 5 connections (2 to the Glue catalog, 3 to the knowledge bases), 4 agent contexts
                  $([ "$SKIP_CONTEXT" = "true" ] && echo "(skipped: --skip-context)")
  Billing ....... the file system bills by the hour until teardown.sh runs
  Account-wide .. AWS Glue auto-discovery must be on ($([ "$ENABLE_DISCOVERY" = "true" ] && echo "this run will turn it on if needed" || echo "this run stops if it is off"))
Run again with --apply to create it.
PLAN
  exit 0
fi

# ---------------------------------------------------------------------------- from here on: AWS
require_tools
[ "$SKIP_CONTEXT" = "true" ] || require_context_cli
# The S3 Access Point does not store checksums, so ask the CLI to send them only when an operation
# requires one. Set as a precaution; not measured here.
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required

STATE="$(state_dir)"
mkdir -p "$STATE"
ACCOUNT="$(awsx sts get-caller-identity --query Account --output text)"
log "account ending ...${ACCOUNT: -4}, Region $REGION, $(utc_and_jst)"

step_discovery() {
  local mode
  mode="$(awsx glue get-catalog-discovery --query Mode --output text)"
  [ -f "$STATE/glue-discovery.prior" ] || printf '%s\n' "$mode" >"$STATE/glue-discovery.prior"
  if [ "$mode" = "OPTED_IN" ]; then
    log "AWS Glue auto-discovery is already OPTED_IN"
    return 0
  fi
  [ "$ENABLE_DISCOVERY" = "true" ] ||
    die "AWS Glue auto-discovery is $mode in $REGION and AWS Context needs it on. It is an account-wide setting; re-run with --enable-glue-auto-discovery to turn it on (teardown.sh restores $mode)."
  awsx glue put-catalog-discovery --mode OPTED_IN
  log "AWS Glue auto-discovery: $mode -> OPTED_IN (saved; teardown.sh restores it)"
}

step_stack() {
  local overrides=("NamePrefix=$PREFIX" "AccessPointUserName=$AP_USER")
  [ -z "$EXISTING_VOLUME" ] || overrides+=("ExistingVolumeId=$EXISTING_VOLUME")
  [ -z "$VPC_ID" ] || overrides+=("VpcId=$VPC_ID")
  [ -z "$SUBNET_ID" ] || overrides+=("SubnetId=$SUBNET_ID")
  log "deploying stack $STACK (a new file system takes 15 to 30 minutes)"
  awsx cloudformation deploy --stack-name "$STACK" --template-file "$HERE/template.yaml" \
    --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
    --tags Purpose=aws-context-verify \
    --parameter-overrides "${overrides[@]}"
  awsx cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs' --output json |
    jq 'map({(.OutputKey): .OutputValue}) | add' >"$STATE/outputs.json"
  printf '%s\n' "$PREFIX" >"$STATE/prefix"
  log "outputs saved to $STATE/outputs.json"
}

put_sample() {
  # put_sample BUCKET_OR_ALIAS KEY...
  local bucket="$1" key
  shift
  for key in "$@"; do
    awsx s3api put-object --bucket "$bucket" --key "$key" --body "$HERE/sample-data/$key" >/dev/null
  done
}

step_data() {
  local alias bucket
  alias="$(out AccessPointAlias)"
  bucket="$(out ControlBucketName)"
  local keys=(tables/orders/orders.csv docs/returns-policy.md docs/shipping-policy.md docs/escalation-runbook.md)
  log "writing sample data through the S3 Access Point and to the control bucket"
  put_sample "$alias" "${keys[@]}"
  put_sample "$bucket" "${keys[@]}"
}

crawl() {
  local name="$1" state last
  log "crawling $name"
  awsx glue start-crawler --name "$name" >/dev/null
  local deadline=$(($(date +%s) + 900))
  while :; do
    state="$(awsx glue get-crawler --name "$name" --query Crawler.State --output text)"
    [ "$state" = "READY" ] && break
    [ "$(date +%s)" -ge "$deadline" ] && die "crawler $name did not finish in 15 minutes (state $state)"
    sleep 15
  done
  last="$(awsx glue get-crawler --name "$name" --query Crawler.LastCrawl.Status --output text)"
  [ "$last" = "SUCCEEDED" ] || die "crawler $name ended with $last. See: aws glue get-crawler --name $name --query Crawler.LastCrawl.ErrorMessage"
}

step_crawl() {
  crawl "$(out CrawlerFsx)"
  crawl "$(out CrawlerControl)"
}

# create_connection NAME TYPE LOCATION_ARN INGESTION_ROLE DATA_ACCESS_ROLE [SCOPE_JSON]
create_connection() {
  local name="$1" dtype="$2" location="$3" ingest="$4" access="$5" scope="${6:-}"
  local existing
  existing="$(ctxid "conn_$name")"
  if [ -n "$existing" ]; then
    printf '%s' "$existing"
    return 0
  fi
  local args=(context create-connection --name "$name"
    --data-source "$(jq -cn --arg t "$dtype" --arg a "$location" '{type: $t, location: {arn: $a}}')"
    --ingestion-config "$(jq -cn --arg r "$ingest" '{roleArn: $r}')"
    --access-config "$(jq -cn --arg r "$access" '{iamRole: {roleArn: $r}}')"
    --tags Purpose=aws-context-verify)
  [ -z "$scope" ] || args+=(--scope "$scope")
  local id
  id="$(awsx "${args[@]}" --query id --output text)"
  save_ctxid "conn_$name" "$id"
  printf '%s' "$id"
}

glue_scope() {
  jq -cn --arg db "$1" '{selectors: [{path: [{level: "glueService", id: "GLUE"}, {level: "glueDatabase", id: $db}]}]}'
}

wait_connection() {
  wait_for 600 5 ACTIVE awsx context get-connection --connection-id "$1" --query status --output text ||
    die "connection $1 did not become ACTIVE"
}

# create_agent_context NAME MAPPINGS_JSON KEY
create_agent_context() {
  local name="$1" mappings="$2" key="$3" existing id
  existing="$(ctxid "ctx_$key")"
  if [ -n "$existing" ]; then
    return 0
  fi
  id="$(awsx context create-agent-context --name "$name" --connection-mappings "$mappings" \
    --tags Purpose=aws-context-verify --query id --output text)"
  save_ctxid "ctx_$key" "$id"
  log "agent context $name: $id"
}

step_context() {
  local catalog="arn:aws:glue:$REGION:$ACCOUNT:catalog"
  local gi gd ki kd
  gi="$(out ContextGlueIngestionRoleArn)"
  gd="$(out ContextGlueDataAccessRoleArn)"
  ki="$(out ContextKbIngestionRoleArn)"
  kd="$(out ContextKbDataAccessRoleArn)"
  # IAM is eventually consistent; a new role can be refused for a few seconds.
  sleep 15

  local c_fsx c_ctl c_s3 c_cus c_acl
  c_fsx="$(create_connection "$PREFIX-glue-fsx" GLUE_DATA_CATALOG "$catalog" "$gi" "$gd" "$(glue_scope "${PREFIX}_fsx")")"
  c_ctl="$(create_connection "$PREFIX-glue-ctl" GLUE_DATA_CATALOG "$catalog" "$gi" "$gd" "$(glue_scope "${PREFIX}_ctl")")"
  c_s3="$(create_connection "$PREFIX-kb-s3" BEDROCK_KNOWLEDGE_BASE "$(out KnowledgeBaseS3Arn)" "$ki" "$kd")"
  c_cus="$(create_connection "$PREFIX-kb-custom" BEDROCK_KNOWLEDGE_BASE "$(out KnowledgeBaseCustomArn)" "$ki" "$kd")"
  c_acl="$(create_connection "$PREFIX-kb-customacl" BEDROCK_KNOWLEDGE_BASE "$(out KnowledgeBaseCustomAclArn)" "$ki" "$kd")"
  local c
  for c in "$c_fsx" "$c_ctl" "$c_s3" "$c_cus" "$c_acl"; do wait_connection "$c"; done

  local data="arn:aws:context:$REGION::ontology/data"
  local enterprise="arn:aws:context:$REGION::ontology/enterprise"
  glue_mapping() {
    jq -cn --arg c "$1" --arg o "$data" --arg db "$2" \
      '{connectionId: $c, ontologyMappings: [{ontologyId: $o}],
        pathSegments: [{level: "glueService", id: "GLUE"}, {level: "glueDatabase", id: $db}]}'
  }
  kb_mapping() {
    jq -cn --arg c "$1" --arg o "$enterprise" '{connectionId: $c, ontologyMappings: [{ontologyId: $o}]}'
  }
  create_agent_context "$PREFIX-tables" "[$(glue_mapping "$c_fsx" "${PREFIX}_fsx"),$(glue_mapping "$c_ctl" "${PREFIX}_ctl")]" tables
  create_agent_context "$PREFIX-docs-s3" "[$(kb_mapping "$c_s3")]" docs_s3
  create_agent_context "$PREFIX-docs-custom" "[$(kb_mapping "$c_cus")]" docs_custom
  create_agent_context "$PREFIX-docs-customacl" "[$(kb_mapping "$c_acl")]" docs_customacl
  local key
  for key in tables docs_s3 docs_custom docs_customacl; do
    wait_for 900 10 ACTIVE awsx context get-agent-context --agent-context-id "$(ctxid "ctx_$key")" --query status --output text ||
      die "agent context $key did not become ACTIVE"
  done
}

# Documents go in after the connections exist: a knowledge base sends its content to AWS Context
# when a data source syncs, so content that was synced earlier would never be sent.
build_docs_json() {
  local with_acl="$1" f id items='[]'
  for f in "$HERE"/sample-data/docs/*.md; do
    id="$(basename "$f" .md)"
    items="$(jq -c --arg id "$id" --rawfile body "$f" --argjson acl_on "$with_acl" \
      --slurpfile acl "$HERE/sample-data/docs-acl.json" '
      . + [{content: {dataSourceType: "CUSTOM",
                      custom: {customDocumentIdentifier: {id: $id},
                               inlineContent: {textContent: {data: $body}, type: "TEXT"},
                               sourceType: "IN_LINE"}},
            metadata: ({type: "IN_LINE_ATTRIBUTE",
                        inlineAttributes: [{key: "source", value: {stringValue: "fsx-sample", type: "STRING"}}]}
                       + (if $acl_on then {accessControlList: $acl[0][$id]} else {} end))}]' <<<"$items")"
  done
  printf '%s' "$items"
}

step_documents() {
  local kb ds job
  kb="$(out KnowledgeBaseS3Id)"
  ds="$(out KnowledgeBaseS3DataSourceId)"
  log "syncing the S3 connector over the control bucket"
  job="$(awsx bedrock-agent start-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" --query ingestionJob.ingestionJobId --output text)"
  wait_for 900 15 COMPLETE awsx bedrock-agent get-ingestion-job --knowledge-base-id "$kb" --data-source-id "$ds" \
    --ingestion-job-id "$job" --query ingestionJob.status --output text || die "the S3 connector sync did not complete"

  log "sending documents through the custom connectors (ACLs off, then on)"
  awsx bedrock-agent ingest-knowledge-base-documents --knowledge-base-id "$(out KnowledgeBaseCustomId)" \
    --data-source-id "$(out KnowledgeBaseCustomDataSourceId)" --documents "$(build_docs_json false)" >/dev/null
  awsx bedrock-agent ingest-knowledge-base-documents --knowledge-base-id "$(out KnowledgeBaseCustomAclId)" \
    --data-source-id "$(out KnowledgeBaseCustomAclDataSourceId)" --documents "$(build_docs_json true)" >/dev/null
}

step_discovery
step_stack
step_data
step_crawl
if [ "$SKIP_CONTEXT" != "true" ]; then
  step_context
  step_documents
fi
log "done. Next: ./verify.sh --region $REGION --stack-name $STACK"
log "the file system bills until: ./teardown.sh --region $REGION --stack-name $STACK --apply --i-understand-this-deletes"
