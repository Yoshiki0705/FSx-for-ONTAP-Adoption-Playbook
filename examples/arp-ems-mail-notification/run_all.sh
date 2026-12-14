#!/bin/bash
# Full sequence on a fresh stack: deploy -> setup -> P1 -> P2 (45 min after the last encryption start)
# -> TLS relay -> IMAP -> Syslog stall -> restore attempt -> pack -> destroy.  Usage: STACK=<name> VPC_ID=... SUBNET_ID=... ./run_all.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd); export ENABLE_TLS_RELAY=true
step() { echo "=== $1 $(date -u +%FT%TZ)"; }
step deploy;            "$HERE/run.sh" deploy || exit 1
step ready;             "$HERE/run.sh" ready
step setup;             "$HERE/run.sh" phase setup >/dev/null
step p1;                "$HERE/run.sh" phase p1 >/dev/null
step p2-prepare;        "$HERE/run.sh" phase p2-prepare >/dev/null
step p2-run;            "$HERE/run.sh" phase p2-run >/dev/null
LAST=$(grep P2_ENCRYPT_START "$HERE/evidence/$STACK/phase_p2-run.out" | tail -1 | awk '{print $3}')
UNTIL=$(python3 -c "import datetime,sys; t=datetime.datetime.strptime(sys.argv[1],'%Y-%m-%dT%H:%M:%SZ')+datetime.timedelta(minutes=45); print(t.strftime('%Y-%m-%dT%H:%M:%SZ'))" "$LAST")
step "p2-observe until $UNTIL"
# SSM Run Command is capped by executionTimeout; observe in 20-minute slices.
while [ "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \< "$UNTIL" ]; do
  SLICE=$(python3 -c "import datetime,sys; n=datetime.datetime.utcnow()+datetime.timedelta(minutes=20); u=datetime.datetime.strptime(sys.argv[1],'%Y-%m-%dT%H:%M:%SZ'); print(min(n,u).strftime('%Y-%m-%dT%H:%M:%SZ'))" "$UNTIL")
  "$HERE/run.sh" phase p2-observe "$SLICE" >> "$HERE/evidence/$STACK/observe_all.out" 2>&1
done
step p2-collect;        "$HERE/run.sh" phase p2-collect >/dev/null
step check-tls-relay;   "$HERE/run.sh" phase check-tls-relay >/dev/null; "$HERE/run.sh" relaylog >/dev/null
step check-imap;        "$HERE/run.sh" phase check-imap >/dev/null
step syslog-stall;      "$HERE/run.sh" phase syslog-stall >/dev/null
step restore-attempt;   "$HERE/run.sh" phase restore-attempt >/dev/null
step pack;              "$HERE/run.sh" pack
step destroy;           "$HERE/run.sh" destroy
step "done"
