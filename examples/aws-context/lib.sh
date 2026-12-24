#!/usr/bin/env bash
# shellcheck shell=bash
#
# Shared helpers for deploy.sh, verify.sh and teardown.sh. Sourced, never run.
#
# Nothing in this file calls AWS at load time. The scripts parse and validate their arguments
# first and only then call a function from here that does, so a refused invocation never reaches
# the API. scripts/tests/test_aws_context_example_scripts.py holds the scripts to that.

# The AWS CLI to run. Set AWS_CLI to a full path to use a newer CLI side by side with the one on
# PATH: the `context` command exists only in recent AWS CLI v2 releases.
AWS_BIN="${AWS_CLI:-aws}"

# Regions where AWS Context was generally available on 2026-12-01 (AWS What's New). Every data
# source, AWS Glue connection and knowledge base has to be in the same Region as the agent context.
GA_REGIONS="us-east-1 us-west-2 eu-west-1"

log() {
  printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*"
}

die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

# Call the AWS CLI. Every call goes through here so that AWS_CLI and the Region are honored in
# one place.
awsx() {
  "$AWS_BIN" --region "$REGION" "$@"
}

need_value() {
  # need_value --flag "$#"  : the flag was the last word, so it has no value.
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
  printf '%s\n' "$1" | grep -Eq '^[a-z]{2}(-[a-z]+)+-[0-9]$' ||
    die "--region must look like us-east-1"
}

region_is_ga() {
  local r
  for r in $GA_REGIONS; do
    [ "$r" = "$1" ] && return 0
  done
  return 1
}

# The directory that remembers one environment between the three scripts.
state_dir() {
  local base="${CTX_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/aws-context-verify}"
  printf '%s/%s-%s' "$base" "$STACK" "$REGION"
}

require_tools() {
  command -v jq >/dev/null 2>&1 || die "jq is required"
  command -v "$AWS_BIN" >/dev/null 2>&1 || die "the AWS CLI ($AWS_BIN) is required"
}

# `aws context` is missing from older CLI v2 releases, and a missing command is easy to mistake
# for a permissions problem. The probe prints an input skeleton locally: it makes no API call, and
# unlike `help` it does not need a pager or the manual page renderer.
require_context_cli() {
  "$AWS_BIN" context list-connections --generate-cli-skeleton input >/dev/null 2>&1 ||
    die "this AWS CLI has no 'context' command. Install a recent AWS CLI v2 and point AWS_CLI at it ($("$AWS_BIN" --version 2>&1 | head -n 1))"
}

utc_and_jst() {
  printf 'UTC %s / JST %s' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(TZ=Asia/Tokyo date +%Y-%m-%dT%H:%M:%S%z)"
}

# Read one stack output from the saved outputs file.
out() {
  jq -r --arg k "$1" '.[$k] // empty' "$(state_dir)/outputs.json"
}

# Read one saved Context identifier (connection and agent context IDs).
ctxid() {
  local file
  file="$(state_dir)/context.json"
  [ -f "$file" ] || return 0
  jq -r --arg k "$1" '.[$k] // empty' "$file"
}

save_ctxid() {
  local file
  file="$(state_dir)/context.json"
  [ -f "$file" ] || printf '{}\n' >"$file"
  local tmp
  tmp="$(mktemp)"
  jq --arg k "$1" --arg v "$2" '.[$k] = $v' "$file" >"$tmp" && mv "$tmp" "$file"
}

# Wait until a command prints the wanted value. wait_for <seconds> <interval> <want> <cmd...>
wait_for() {
  local limit="$1" interval="$2" want="$3" now
  shift 3
  local deadline=$(($(date +%s) + limit))
  while :; do
    now="$("$@" 2>/dev/null || true)"
    [ "$now" = "$want" ] && return 0
    [ "$(date +%s)" -ge "$deadline" ] && {
      log "gave up waiting for '$want' (last value: '${now:-none}')"
      return 1
    }
    sleep "$interval"
  done
}
