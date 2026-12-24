#!/usr/bin/env bash
# B and C series against one file system, end to end, with every step's log kept. Session hosts rdsh01 and
# rdsh02, RDP from load02 (driver-autologon.ps1 must be active), test users val-u001..val-u004 only
# (RDS SAL), never more than 2 sessions at a time.
#   scripts/b-series.sh <ontap|windows> [phase ...]
#   phases (default all, in this order): b1-b8 b9 b12 b16 c1-c2 b11
#   c4 (60 min) is separate: scripts/b-series.sh ontap c4
# Each phase signs every user it used out before it ends, so phases can be re-run one at a time.
# Logs: results/logs/b/<svc>/<phase>-*.log; summary lines are appended to results/b/<svc>-summary.txt.
# shellcheck disable=SC2086 # intentional: `set -- $x` splits a "host user service" string into positional parameters
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
exec </dev/null
svc=${1:?ontap or windows}; shift
case "$svc" in
  ontap)   server="$(stack_param 03b-ontap-svm SvmNetBiosName).$(out 02-directory DomainName)" ;;
  windows) server=$(aws fsx describe-file-systems --file-system-ids "$(out 04-fsx-windows FileSystemId)" --query 'FileSystems[0].DNSName' --output text) ;;
  dev)     server="dfsn02.$(out 02-directory DomainName)" ;;   # rehearsal on b/dev-share.ps1, not a test
  *) echo "ontap or windows" >&2; exit 2 ;;
esac
CA="\\\\$server\\profiles_ca"; NOCA="\\\\$server\\profiles"
[ "$svc" = dev ] && { CA="\\\\$server\\fslogix-dev"; NOCA=$CA; }
phases=${*:-b1-b8 b9 b12 b16 c1-c2 b11}
L="$ROOT/results/logs/b/$svc"; mkdir -p "$L" "$ROOT/results/b"
S="$ROOT/results/b/$svc-summary.txt"
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$S"; }
run() { # run <logical> <script> <logname> [args]
  local lg="$L/$3.log"
  if ! SCRIPT_ARGS="${4:-}" ssm_run "$1" "$ROOT/scripts/remote/$2" "$lg" >/dev/null 2>&1; then say "FAILED $3 (see $lg)"; return 1; fi
}
pick() { grep -E "$2" "$L/$1.log" | head -${3:-20}; }
logon()  { run Load02 b/rdp-logon.ps1 "$1" "User=$2 Host=$3 Seconds=${4:-900}"; }
logoff() { run "$2" b/session-logoff.ps1 "$1" "User=$3"; }
ev()     { run "$2" b/evidence.ps1 "$1" "User=$3 SinceMinutes=${4:-3} ${5:-}"; }
config() { for h in Rdsh01 Rdsh02; do run $h b/fslogix-config.ps1 "$1-$h" "Location=$2 ${3:-}"; done; }
files()  { run Mgmt01 b/container-files.ps1 "$1" "Location=$2 User=$3"; }
opens()  { run Mgmt01 checks/a13-open-files.ps1 "$1"; }
key='container_attached|Temporary=|logon_seconds|loadProfile time|^marker|ERROR|Trusted DC|^[0-9:]+ (25|26|31|41|57) '

for ph in $phases; do
  say "== $svc $ph start"
  case "$ph" in
  b1-b8)
    config b1-config "$CA" "Odfc=0"
    logon b1-logon val-u001 rdsh01; sleep 75
    ev b1-evidence Rdsh01 val-u001 3 "Marker=write"; pick b1-evidence "$key" | tee -a "$S"
    files b1-files "$CA" val-u001; pick b1-files . | tee -a "$S"
    logoff b4-logoff Rdsh01 val-u001; sleep 20
    ev b4-evidence Rdsh01 val-u001 2; pick b4-evidence '^[0-9:]+ (31|57) |unloadProfile time|ERROR' | tee -a "$S"
    files b4-files "$CA" val-u001; pick b4-files . | tee -a "$S"
    opens b4-openfiles; pick b4-openfiles "val-u001|=== " | tee -a "$S"
    logon b6-logon val-u001 rdsh02; sleep 75
    ev b6-evidence Rdsh02 val-u001 3 "Marker=read"; pick b6-evidence "$key" | tee -a "$S"
    logon b8-logon val-u001 rdsh01; sleep 110
    ev b8-evidence-h1 Rdsh01 val-u001 3; pick b8-evidence-h1 "$key" | tee -a "$S"
    opens b8-openfiles; pick b8-openfiles "val-u001|Profile_val-u001|=== " | tee -a "$S"
    logoff b8-logoff-h1 Rdsh01 val-u001; logoff b8-logoff-h2 Rdsh02 val-u001; sleep 20
    ;;
  b9)
    for share in ca noca; do
      if [ $share = ca ]; then loc=$CA; u=val-u002; else loc=$NOCA; u=val-u003; fi
      config "b9-$share-config" "$loc" "Odfc=0"
      logon "b9-$share-logon" $u rdsh02; sleep 75
      run Rdsh02 b/user-workload.ps1 "b9-$share-wl" "User=$u Minutes=5 Interval=2 Reset=1"; sleep 40
      run Rdsh02 b/nic-blip.ps1 "b9-$share-blip" "Seconds=30"; sleep 170
      run Rdsh02 b/nic-blip.ps1 "b9-$share-record" "Read=1"; pick "b9-$share-record" . 8 | tail -4 | tee -a "$S"
      ev "b9-$share-evidence" Rdsh02 $u 5; pick "b9-$share-evidence" "$key|re-established|lost|Active|Disc" 30 | tee -a "$S"
      sleep 90; run Rdsh02 b/user-workload.ps1 "b9-$share-wlread" "User=$u Read=1"; pick "b9-$share-wlread" . 12 | tee -a "$S"
      logoff "b9-$share-logoff" Rdsh02 $u; sleep 20
    done
    config b9-restore-config "$CA" "Odfc=0"
    ;;
  b12)
    config b12-config "$CA" "Odfc=1"
    logon b12-logon val-u003 rdsh01; sleep 75
    ev b12-evidence Rdsh01 val-u003 3; pick b12-evidence "disk |$key" | tee -a "$S"
    logoff b12-logoff Rdsh01 val-u003; sleep 20
    ev b12-off Rdsh01 val-u003 2; pick b12-off '^[0-9:]+ (31|57) |ERROR' | tee -a "$S"
    files b12-files "$CA" val-u003; pick b12-files . | tee -a "$S"
    config b12-restore-config "$CA" "Odfc=0"
    ;;
  b16)
    config b16-config "$CA" "Odfc=0"
    bash "$ROOT/scripts/b16-logon-times.sh" "$svc-ca" val-u004 rdsh01 11 2>&1 | tee -a "$S"
    ;;
  c1-c2)
    config c-config "$CA" "Odfc=0"
    # C-1: every SAL user signs in once (2 at a time) and runs the workload for 3 minutes.
    for pair in "val-u001 val-u002" "val-u003 val-u004"; do
      set -- $pair
      logon "c1-logon-$1" "$1" rdsh01; logon "c1-logon-$2" "$2" rdsh02; sleep 75
      run Rdsh01 b/user-workload.ps1 "c1-wl-$1" "User=$1 Minutes=3 Interval=2 Reset=1"
      run Rdsh02 b/user-workload.ps1 "c1-wl-$2" "User=$2 Minutes=3 Interval=2 Reset=1"; sleep 200
      for x in "Rdsh01 $1" "Rdsh02 $2"; do set -- $x
        ev "c1-evidence-$2" "$1" "$2" 6; pick "c1-evidence-$2" 'container_attached|Temporary=|logon_seconds|ERROR' | sed "s/^/$2 /" | tee -a "$S"
        run "$1" b/user-workload.ps1 "c1-wlread-$2" "User=$2 Read=1"; pick "c1-wlread-$2" . 8 | sed "s/^/$2 /" | tee -a "$S"
        logoff "c1-logoff-$2" "$1" "$2"
      done; set -- $pair; sleep 20
    done
    # C-2 stage 2: two users start their sign-ins at the same moment (stage 1 is B-16, one user).
    say "c2 stage 2 start"
    logon c2-logon-u001 val-u001 rdsh01 & logon c2-logon-u002 val-u002 rdsh02 & wait; sleep 90
    ev c2-evidence-u001 Rdsh01 val-u001 3; pick c2-evidence-u001 'logon_seconds|loadProfile time|container_attached' | sed 's/^/u001 /' | tee -a "$S"
    ev c2-evidence-u002 Rdsh02 val-u002 3; pick c2-evidence-u002 'logon_seconds|loadProfile time|container_attached' | sed 's/^/u002 /' | tee -a "$S"
    logoff c2-logoff-u001 Rdsh01 val-u001; logoff c2-logoff-u002 Rdsh02 val-u002; sleep 20
    ;;
  c4)
    config c4-config "$CA" "Odfc=0"
    logon c4-logon-u001 val-u001 rdsh01 4200; logon c4-logon-u002 val-u002 rdsh02 4200; sleep 75
    say "c4 workload window start"
    run Rdsh01 b/user-workload.ps1 c4-wl-u001 "User=val-u001 Minutes=60 Interval=5 Reset=1"
    run Rdsh02 b/user-workload.ps1 c4-wl-u002 "User=val-u002 Minutes=60 Interval=5 Reset=1"
    sleep 3660
    say "c4 workload window end"
    run Rdsh01 b/user-workload.ps1 c4-wlread-u001 "User=val-u001 Read=1"; pick c4-wlread-u001 . 8 | sed 's/^/u001 /' | tee -a "$S"
    run Rdsh02 b/user-workload.ps1 c4-wlread-u002 "User=val-u002 Read=1"; pick c4-wlread-u002 . 8 | sed 's/^/u002 /' | tee -a "$S"
    logoff c4-logoff-u001 Rdsh01 val-u001; logoff c4-logoff-u002 Rdsh02 val-u002
    ;;
  b11)
    config b11-config "$CA" "Odfc=0"
    run Mgmt01 b/b11-restore.ps1 b11-snapshot "Target=$svc User=val-u001 Action=snapshot"; pick b11-snapshot . 40 | tee -a "$S"
    gmt=$(sed -n 's/^gmt=//p' "$L/b11-snapshot.log" | tail -1 | tr -d '\r')
    run Mgmt01 b/b11-restore.ps1 b11-corrupt "Target=$svc User=val-u001 Action=corrupt"; pick b11-corrupt zeroed | tee -a "$S"
    logon b11-logon-broken val-u001 rdsh01; sleep 110
    ev b11-evidence-broken Rdsh01 val-u001 3; pick b11-evidence-broken "$key" | tee -a "$S"
    logoff b11-logoff-broken Rdsh01 val-u001; sleep 20
    if [ -n "$gmt" ]; then
      run Mgmt01 b/b11-restore.ps1 b11-restore "Target=$svc User=val-u001 Action=restore Gmt=$gmt"; pick b11-restore 'restored|no previous' | tee -a "$S"
    else say "b11: no @GMT token from the snapshot step; restore skipped"; fi
    logon b11-logon-restored val-u001 rdsh01; sleep 75
    ev b11-evidence-restored Rdsh01 val-u001 3 "Marker=read"; pick b11-evidence-restored "$key" | tee -a "$S"
    logoff b11-logoff-restored Rdsh01 val-u001
    run Mgmt01 b/b11-restore.ps1 b11-cleanup "Target=$svc User=val-u001 Action=cleanup"; pick b11-cleanup . 10 | tee -a "$S"
    ;;
  *) say "unknown phase $ph" ;;
  esac
  say "== $svc $ph end"
done
