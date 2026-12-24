#!/usr/bin/env python3
"""Summarise DiskSpd XML results (scripts/remote/perf/diskspd-matrix.ps1) into one CSV row per test.

Usage: python3 scripts/perf_summary.py <run-id> [<run-id> ...]   (reads results/perf/<run-id>/)

For multi-process tests (<name>.pNNN.xml) the IOPS and MB/s are summed over processes and the latency
percentiles are taken as the maximum over processes (a conservative bound, not a merged distribution).
Latency comes from DiskSpd -L: per-target percentiles in milliseconds. Errors are DiskSpd's
reported I/O errors. CPU is the client's average from the counters CSV.
"""
import csv
import glob
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCTS = ("50", "95", "99", "99.9")


def parse(path):
    r = ET.parse(path).getroot()
    secs = float(r.findtext("TimeSpan/TestTimeSeconds"))
    rb = wb = rc = wc = 0
    for t in r.iter("Target"):
        rb += int(t.findtext("ReadBytes") or 0)
        wb += int(t.findtext("WriteBytes") or 0)
        rc += int(t.findtext("ReadCount") or 0)
        wc += int(t.findtext("WriteCount") or 0)
    lat = {}
    for b in r.findall("TimeSpan/Latency/Bucket"):
        p = b.findtext("Percentile")
        key = str(float(p)).rstrip("0").rstrip(".")
        if key in PCTS:
            lat[key] = max(float(b.findtext("ReadMilliseconds") or 0), float(b.findtext("WriteMilliseconds") or 0))
    avg_r = r.findtext("TimeSpan/Latency/AverageReadMilliseconds")
    avg_w = r.findtext("TimeSpan/Latency/AverageWriteMilliseconds")
    avg = max(float(avg_r or 0), float(avg_w or 0))
    errs = sum(int(e.text) for e in r.iter("IoErrorCount") if e.text) if r.find(".//IoErrorCount") is not None else 0
    return {"secs": secs, "rb": rb, "wb": wb, "rc": rc, "wc": wc, "lat": lat, "avg": avg, "errs": errs}


def cpu(csv_path):
    vals = []
    if os.path.exists(csv_path):
        with open(csv_path, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                parts = line.rstrip().rsplit(",", 1)
                if len(parts) == 2 and "processor(_total)" in parts[0].lower():
                    try:
                        vals.append(float(parts[1]))
                    except ValueError:
                        pass
    return round(statistics.mean(vals), 1) if vals else ""


def main(run_ids):
    w = csv.writer(sys.stdout)
    w.writerow(["run_id", "test", "processes", "read_iops", "write_iops", "read_MBps", "write_MBps",
                "avg_ms", "p50_ms", "p95_ms", "p99_ms", "p99.9_ms", "io_errors", "client_cpu_pct"])
    for rid in run_ids:
        d = os.path.join(ROOT, "results", "perf", rid)
        names = sorted({re.sub(r"\.p\d{3}\.xml$|\.xml$", "", os.path.basename(p))
                        for p in glob.glob(os.path.join(d, "*.xml"))})
        for n in names:
            files = sorted(glob.glob(os.path.join(d, n + ".p*.xml"))) or [os.path.join(d, n + ".xml")]
            res = []
            for f in files:
                try:
                    res.append(parse(f))
                except (ET.ParseError, TypeError, ValueError) as e:
                    print(f"# skip {os.path.basename(f)}: {e}", file=sys.stderr)
            if not res:
                continue
            secs = statistics.mean(x["secs"] for x in res)
            mb = 1024 * 1024
            w.writerow([rid, n, len(res),
                        round(sum(x["rc"] for x in res) / secs), round(sum(x["wc"] for x in res) / secs),
                        round(sum(x["rb"] for x in res) / secs / mb, 1), round(sum(x["wb"] for x in res) / secs / mb, 1),
                        round(max(x["avg"] for x in res), 3)]
                       + [round(max(x["lat"].get(p, 0) for x in res), 3) for p in PCTS]
                       + [sum(x["errs"] for x in res), cpu(os.path.join(d, n + ".counters.csv"))])


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
