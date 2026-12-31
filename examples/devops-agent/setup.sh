#!/usr/bin/env bash
# Create an AWS Ops Agent (formerly AWS DevOps Agent) agent space for read-only FSx for ONTAP review. Idempotent.
# Usage: REGION=ap-northeast-1 ./setup.sh [space-name]
# Prints the agent space id on the last line. Needs IAM role-creation rights.
set -euo pipefail
REGION="${REGION:-ap-northeast-1}"
NAME="${1:-fsxn-monitoring}"
ACCT="$(aws sts get-caller-identity --query Account --output text)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

trust() { # $1 = JSON list of actions
  cat <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow",
 "Principal":{"Service":"aidevops.amazonaws.com"},"Action":$1,
 "Condition":{"StringEquals":{"aws:SourceAccount":"${ACCT}"},
 "ArnLike":{"aws:SourceArn":"arn:aws:aidevops:${REGION}:${ACCT}:agentspace/*"}}}]}
JSON
}
ensure_role() { # name, trust-json, managed-policy
  if ! aws iam get-role --role-name "$1" >/dev/null 2>&1; then
    trust "$2" > "$TMP/$1.json"
    aws iam create-role --role-name "$1" --assume-role-policy-document "file://$TMP/$1.json" >/dev/null
  fi
  aws iam attach-role-policy --role-name "$1" --policy-arn "$3"
}
ensure_role DevOpsAgentRole-AgentSpace '"sts:AssumeRole"' arn:aws:iam::aws:policy/AIDevOpsAgentAccessPolicy
ensure_role DevOpsAgentRole-WebappAdmin '["sts:AssumeRole","sts:TagSession"]' arn:aws:iam::aws:policy/AIDevOpsOperatorAppAccessPolicy
cat > "$TMP/sl.json" <<JSON
{"Version":"2012-10-17","Statement":[{"Sid":"AllowCreateServiceLinkedRoles","Effect":"Allow",
 "Action":["iam:CreateServiceLinkedRole"],
 "Resource":["arn:aws:iam::${ACCT}:role/aws-service-role/resource-explorer-2.amazonaws.com/AWSServiceRoleForResourceExplorer"]}]}
JSON
aws iam put-role-policy --role-name DevOpsAgentRole-AgentSpace \
  --policy-name AllowCreateServiceLinkedRoles --policy-document "file://$TMP/sl.json"

SPACE="$(aws devops-agent list-agent-spaces --region "$REGION" \
  --query "agentSpaces[?name=='${NAME}'].agentSpaceId | [0]" --output text)"
if [ -z "$SPACE" ] || [ "$SPACE" = None ]; then
  SPACE="$(aws devops-agent create-agent-space --name "$NAME" --region "$REGION" \
    --description "FSx for ONTAP read-only review" --query agentSpace.agentSpaceId --output text)"
  aws devops-agent associate-service --agent-space-id "$SPACE" --service-id aws --region "$REGION" \
    --configuration "{\"aws\":{\"assumableRoleArn\":\"arn:aws:iam::${ACCT}:role/DevOpsAgentRole-AgentSpace\",\"accountId\":\"${ACCT}\",\"accountType\":\"monitor\"}}" >/dev/null
  aws devops-agent enable-operator-app --agent-space-id "$SPACE" --auth-flow iam --region "$REGION" \
    --operator-app-role-arn "arn:aws:iam::${ACCT}:role/DevOpsAgentRole-WebappAdmin" >/dev/null
fi
echo "$SPACE"
