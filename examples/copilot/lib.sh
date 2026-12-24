#!/usr/bin/env bash
# shellcheck shell=bash
#
# Shared helpers for deploy.sh, verify.sh and teardown.sh. Sourced, never run.
# Nothing here calls AWS at load time: a refused invocation never reaches the API.
AWS_BIN="${AWS_CLI:-aws}"
log() {
  printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*"
}
die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}
awsx() {
  "$AWS_BIN" --region "$REGION" "$@"
}
need_value() {
  [ "$2" -ge 2 ] || die "$1 needs a value"
}
check_prefix() {
  printf '%s\n' "$1" | grep -Eq '^[a-z][a-z0-9]{2,15}$' ||
    die "--name-prefix must be 3 to 16 lower-case letters and digits, starting with a letter"
}
check_stack_name() {
  printf '%s\n' "$1" | grep -Eq '^[A-Za-z][A-Za-z0-9-]{0,127}$' ||
    die "--stack-name must start with a letter and contain only letters, digits and hyphens"
}
check_region_name() {
  printf '%s\n' "$1" | grep -Eq '^[a-z]{2}(-[a-z]+)+-[0-9]$' || die "--region must look like ap-northeast-1"
}
# One directory remembers an environment between the three scripts.
state_dir() {
  local base="${COPILOT_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/copilot-paths-verify}"
  printf '%s/%s-%s' "$base" "$STACK" "$REGION"
}
require_tools() {
  command -v jq >/dev/null 2>&1 || die "jq is required"
  command -v "$AWS_BIN" >/dev/null 2>&1 || die "the AWS CLI ($AWS_BIN) is required"
}
# The S3 Access Point does not store checksums, so send them only when an operation requires one.
# Set as a precaution; not measured here.
export_checksum_env() {
  export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
  export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
}
stack_output() {
  awsx cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey==\`$1\`].OutputValue | [0]" --output text
}
