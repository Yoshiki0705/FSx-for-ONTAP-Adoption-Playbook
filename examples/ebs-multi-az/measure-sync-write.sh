#!/usr/bin/env bash
#
# Measure the time of one synchronous write to one or more destinations from this host.
#
# Each destination receives COUNT writes of BS bytes, one at a time (queue depth 1), with
# dd oflag=direct,dsync. The script prints the elapsed time divided by COUNT, which is the time of
# one write. It was used to compare an Amazon EBS single-AZ volume, an EBS multi-AZ volume, and an
# Amazon FSx for NetApp ONTAP LUN (iSCSI) and NFS file from the same instance.
#
# A destination is either
#   - a block device (/dev/nvme1n1, /dev/mapper/<WWID>): OVERWRITTEN from its first byte. Requires
#     --overwrite, and is refused when the device or any partition is mounted, or
#   - a file path (/mnt/fsx/test.bin): created at 16 MiB when missing, then overwritten in place
#     with conv=notrunc, so file-extension cost is not part of the measurement.
#
# What the number is not: it is not an IOPS figure and it is not a latency percentile. Queue depth
# is 1 and the result is a mean over COUNT writes. Compare destinations only when they are measured
# in the same run from the same instance.
#
# Requires: bash 5 (EPOCHREALTIME), dd, awk, lsblk. Run as a user that can write the destinations.
set -euo pipefail

ROUNDS=3
COUNT=3000
BS=4k
WARMUP=0
OVERWRITE="false"
TARGETS=()

usage() {
  cat <<'USAGE'
Usage: measure-sync-write.sh [--rounds N] [--count N] [--bs SIZE] [--warmup SECONDS]
                             [--overwrite] DESTINATION [DESTINATION ...]
  --rounds N       Rounds. Each round measures every destination once, in the order given.
                   Default 3.
  --count N        Writes per destination per round. Default 3000.
  --bs SIZE        Write size accepted by dd. Default 4k.
  --warmup SECONDS Before measuring, write to each block device continuously for this long. An
                   EBS multi-AZ volume reports insufficient-data until it has been written to, so
                   this brings it to in-sync before the first round. Default 0 (none).
  --overwrite      Required to write to a block device. The device content is destroyed.
Output, one line per measurement:
  round=<n> destination=<path> ms_per_write=<value>
USAGE
}

die() { echo "measure-sync-write: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --rounds) ROUNDS="$2"; shift 2 ;;
    --count) COUNT="$2"; shift 2 ;;
    --bs) BS="$2"; shift 2 ;;
    --warmup) WARMUP="$2"; shift 2 ;;
    --overwrite) OVERWRITE="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) usage >&2; die "unknown option: $1" ;;
    *) TARGETS+=("$1"); shift ;;
  esac
done

[ "${#TARGETS[@]}" -gt 0 ] || { usage >&2; die "give at least one destination"; }
[ -n "${EPOCHREALTIME:-}" ] || die "bash 5 or later is required (EPOCHREALTIME is not set)"
for tool in dd awk lsblk; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is required but not installed"
done
case "$ROUNDS$COUNT$WARMUP" in
  *[!0-9]*) die "--rounds, --count and --warmup must be non-negative integers" ;;
esac

# Check every destination before writing to any of them.
for t in "${TARGETS[@]}"; do
  if [ -b "$t" ]; then
    [ "$OVERWRITE" = "true" ] ||
      die "$t is a block device and its content would be destroyed; pass --overwrite to allow it"
    mounted="$(lsblk -nro MOUNTPOINTS "$t" 2>/dev/null | tr -d '[:space:]')"
    [ -z "$mounted" ] || die "$t (or a partition of it) is mounted at $mounted; refusing to overwrite"
  elif [ -e "$t" ] && [ ! -f "$t" ]; then
    die "$t exists and is neither a block device nor a regular file"
  fi
done

export LC_ALL=C

if [ "$WARMUP" -gt 0 ]; then
  for t in "${TARGETS[@]}"; do
    [ -b "$t" ] || continue
    echo "warmup: writing to $t for ${WARMUP}s"
    # The loop is killed by timeout; the dd that is running at that moment finishes on its own.
    # shellcheck disable=SC2016  # $1 must expand in the inner shell, not here
    timeout --kill-after=5 "$WARMUP" bash -c \
      'while :; do dd if=/dev/zero of="$1" bs=1M count=2048 oflag=direct 2>/dev/null; done' _ "$t" ||
      true
  done
fi

for t in "${TARGETS[@]}"; do
  if [ ! -b "$t" ] && [ ! -e "$t" ]; then
    dd if=/dev/zero of="$t" bs=1M count=16 conv=fsync 2>/dev/null
  fi
done

for round in $(seq 1 "$ROUNDS"); do
  for t in "${TARGETS[@]}"; do
    conv=""
    [ -b "$t" ] || conv="conv=notrunc"
    start="$EPOCHREALTIME"
    # shellcheck disable=SC2086  # $conv is empty or one dd operand, and must not be quoted
    dd if=/dev/zero of="$t" bs="$BS" count="$COUNT" oflag=direct,dsync $conv 2>/dev/null ||
      die "dd failed on $t"
    end="$EPOCHREALTIME"
    ms="$(awk -v s="$start" -v e="$end" -v n="$COUNT" 'BEGIN { printf "%.3f", (e - s) / n * 1000 }')"
    echo "round=$round destination=$t ms_per_write=$ms"
  done
done
