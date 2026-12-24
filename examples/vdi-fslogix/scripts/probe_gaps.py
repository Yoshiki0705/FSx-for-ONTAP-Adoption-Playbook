#!/usr/bin/env python3
"""Summarise I/O probe logs (scripts/remote/checks/f-io-probe.ps1) collected by throughput-change.sh.

Usage: python3 scripts/probe_gaps.py <probe-logs.txt>

For each probe (service and share) prints: samples, errors, the longest single operation (append and
new-file), and the longest interval between two consecutive successful appends, with its start time.
That interval is the I/O pause a client saw. One sample per second is the resolution.
"""
import sys
from datetime import datetime


def ts(s):
    s = s.strip()
    if "." in s:  # PowerShell 'o' format has 7 fractional digits; Python accepts 6
        head, frac = s.split(".", 1)
        tz = frac[7:] if len(frac) > 7 else ""
        s = f"{head}.{frac[:6]}{tz}"
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main(path):
    probes, cur = {}, None
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\r\n")
        if line.startswith("=== "):
            cur = line[4:].replace(".log", ""); probes[cur] = []; continue
        if not cur or line.startswith("utc,") or line.count(",") < 3:
            continue
        t, a, n, e = line.split(",", 3)
        try:
            probes[cur].append((ts(t), int(a), int(n), e))
        except ValueError:
            continue
    print("probe,samples,errors,max_append_ms,max_new_file_ms,longest_gap_s,gap_start_utc,first_error")
    for name, rows in probes.items():
        if not rows:
            print(f"{name},0"); continue
        errs = [r for r in rows if r[3]]
        ok = [r for r in rows if not r[3].startswith("append")]
        gap, start = 0.0, ""
        for p, q in zip(ok, ok[1:]):
            d = (q[0] - p[0]).total_seconds() + q[1] / 1000.0
            if d > gap:
                gap, start = d, p[0].strftime("%H:%M:%S")
        print(f"{name},{len(rows)},{len(errs)},{max(r[1] for r in rows)},{max(r[2] for r in rows)},"
              f"{gap:.1f},{start},{(errs[0][3][:80] if errs else '')}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
