#!/usr/bin/env bash
# Drives the DiskSpd load matrix (scripts/remote/perf/diskspd-matrix.ps1) on Load01.
#   scripts/perf.sh start <ontap|windows> <rep> [duration] [warmup] [only] [extra]   prints the run ID; extra = e.g. "Reconnect=1 SmbLog=1"
#   scripts/perf.sh series [duration] [warmup]      ABBA x3 (ontap,windows,windows,ontap,ontap,windows) in one job
#   scripts/perf.sh status <run-id>                                         progress on the client
#   scripts/perf.sh fetch <run-id>                                          results to results/perf/<run-id>/
#   scripts/perf.sh summary <run-id>...                                     one CSV row per test
# A run of the full matrix takes about (warmup + duration + 15 s) x 21 tests, 2 h 20 min with 60 + 300 s.
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
# Run from nohup/background with stdin detached: the AWS CLI aborted with "init_sys_streams: Bad file
# descriptor" when the background job had no stdin.
exec </dev/null
cmd="${1:-}"; shift || true
case "$cmd" in
  start)
    svc="$1"; rep="$2"; dur="${3:-300}"; wu="${4:-60}"; only="${5:-}"; extra="${6:-}"
    id="$(date -u +%Y%m%dT%H%M%SZ)-$svc-r$rep"
    SCRIPT_ARGS="Service=$svc Rep=$rep Duration=$dur Warmup=$wu RunId=$id Bucket=$(out 01-network ArtifactBucketName)${only:+ Only=$only}${extra:+ $extra}" \
      ssm_run Load01 "$ROOT/scripts/remote/perf/diskspd-matrix.ps1" "$ROOT/results/logs/e/start-$id.log" >/dev/null
    grep started "$ROOT/results/logs/e/start-$id.log" || { cat "$ROOT/results/logs/e/start-$id.log"; exit 1; }
    echo "run-id: $id" ;;
  series)
    dur="${1:-300}"; wu="${2:-60}"; id="$(date -u +%Y%m%dT%H%M%SZ)-abba"
    SCRIPT_ARGS="Sequence=ontap:1,windows:1,windows:2,ontap:2,ontap:3,windows:3 Duration=$dur Warmup=$wu RunId=$id Bucket=$(out 01-network ArtifactBucketName)" \
      ssm_run Load01 "$ROOT/scripts/remote/perf/diskspd-matrix.ps1" "$ROOT/results/logs/e/start-$id.log" >/dev/null
    grep started "$ROOT/results/logs/e/start-$id.log" || { cat "$ROOT/results/logs/e/start-$id.log"; exit 1; }
    echo "run-id: $id" ;;
  status)
    tmp=$(mktemp); printf "Get-Content 'C:\\\\perf\\\\%s\\\\progress.log' -Tail 4\n" "$1" > "$tmp.ps1"
    ssm_run Load01 "$tmp.ps1" "$tmp.log" >/dev/null || true; sed -n '2,5p' "$tmp.log" | tr -d '\r'; rm -f "$tmp" "$tmp.ps1" "$tmp.log" ;;
  fetch)
    mkdir -p "$ROOT/results/perf/$1"
    aws s3 sync --quiet "s3://$(out 01-network ArtifactBucketName)/perf/$1/" "$ROOT/results/perf/$1/"
    find "$ROOT/results/perf/$1" -type f | wc -l ;;
  summary)
    python3 "$ROOT/scripts/perf_summary.py" "$@" ;;
  *) sed -n '2,8p' "$0"; exit 2 ;;
esac
