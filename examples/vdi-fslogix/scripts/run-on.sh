#!/usr/bin/env bash
# Runs one PowerShell script on one instance of the 05-compute stack through SSM Run Command, with the
# environment values ($Cfg) prepended, and saves the full output under results/logs/run/.
#   scripts/run-on.sh <Mgmt01|Dfsn01|Dfsn02|Rdsh01|Rdsh02|Load01|Load02> <script.ps1> [log-path]
# Example: scripts/run-on.sh Load01 scripts/remote/checks/z2-file-ops.ps1
# Arguments for the script: SCRIPT_ARGS="Target=ontap" scripts/run-on.sh ... (read as $Arg.Target)
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
[ "$#" -ge 2 ] || { sed -n '2,6p' "$0"; exit 2; }
ssm_run "$1" "$2" "${3:-}"
