#!/usr/bin/env bash
# Delete the agent space and (with --roles) the two IAM roles created by setup.sh.
# Usage: REGION=ap-northeast-1 ./teardown.sh <agent-space-id> [--roles]
set -euo pipefail
REGION="${REGION:-ap-northeast-1}"
SPACE="${1:?agent space id required}"
aws devops-agent delete-agent-space --agent-space-id "$SPACE" --region "$REGION"
if [ "${2:-}" = "--roles" ]; then
  for pair in DevOpsAgentRole-AgentSpace:AIDevOpsAgentAccessPolicy DevOpsAgentRole-WebappAdmin:AIDevOpsOperatorAppAccessPolicy; do
    r="${pair%%:*}"; p="${pair##*:}"
    aws iam detach-role-policy --role-name "$r" --policy-arn "arn:aws:iam::aws:policy/$p"
    for ip in $(aws iam list-role-policies --role-name "$r" --query 'PolicyNames[]' --output text); do
      aws iam delete-role-policy --role-name "$r" --policy-name "$ip"
    done
    aws iam delete-role --role-name "$r"
  done
fi
