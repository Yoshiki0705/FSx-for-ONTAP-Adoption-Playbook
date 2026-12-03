#!/usr/bin/env bash
#
# Print the replication state of an Amazon EBS multi-AZ volume at a fixed interval.
#
# The state comes from describe-volume-status (MultiAvailabilityZoneStatusDetails). A multi-AZ volume
# that is not attached or has not been written to reports insufficient-data; it reports in-sync and
# ready only after writes have started. Run this next to measure-sync-write.sh to confirm the volume
# stayed in-sync for the whole measurement.
#
# Requires: an AWS CLI that returns MultiAvailabilityZoneStatusDetails (a CLI without multi-AZ
# volume support prints "None" for both fields), and ec2:DescribeVolumeStatus.
set -euo pipefail

VOLUME_ID=""
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
INTERVAL=5
SAMPLES=60

usage() {
  cat <<'USAGE'
Usage: sample-replication-state.sh --volume-id vol-... [--region REGION]
                                   [--interval SECONDS] [--samples N]
Output, one line per sample:
  <UTC time> ReplicationDataState=<state> FailoverReadiness=<readiness>
Stops early, with exit status 0, after the volume has been in-sync and ready for 3 samples in a row.
USAGE
}

die() { echo "sample-replication-state: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --volume-id) VOLUME_ID="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --interval) INTERVAL="$2"; shift 2 ;;
    --samples) SAMPLES="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done

[ -n "$VOLUME_ID" ] || { usage >&2; die "--volume-id is required"; }
[ -n "$REGION" ] || die "--region is required (or set AWS_REGION)"
command -v aws >/dev/null 2>&1 || die "aws is required but not installed"
case "$INTERVAL$SAMPLES" in
  *[!0-9]*) die "--interval and --samples must be non-negative integers" ;;
esac

stable=0
for _ in $(seq 1 "$SAMPLES"); do
  out="$(aws ec2 describe-volume-status --region "$REGION" --volume-ids "$VOLUME_ID" \
    --query 'VolumeStatuses[0].MultiAvailabilityZoneStatusDetails.[ReplicationDataState,FailoverReadiness]' \
    --output text)" || die "describe-volume-status failed for $VOLUME_ID"
  read -r state readiness <<<"$out"
  printf '%s ReplicationDataState=%s FailoverReadiness=%s\n' \
    "$(date -u +%FT%TZ)" "${state:-None}" "${readiness:-None}"
  if [ "${state:-}" = "in-sync" ] && [ "${readiness:-}" = "ready" ]; then
    stable=$((stable + 1))
    [ "$stable" -ge 3 ] && exit 0
  else
    stable=0
  fi
  sleep "$INTERVAL"
done
