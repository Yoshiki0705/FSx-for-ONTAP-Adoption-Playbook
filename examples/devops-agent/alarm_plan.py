#!/usr/bin/env python3
"""Print `aws cloudwatch put-metric-alarm` commands for a baseline FSx for ONTAP alarm set.

Nothing is created: the output is a plan to read and then run. The metric names and
dimensions were listed from a live file system with `aws cloudwatch list-metrics`.

  python3 alarm_plan.py --fs fs-0123456789abcdef0 --region ap-northeast-1 \
      --sns arn:aws:sns:ap-northeast-1:123456789012:fsx-alarms
"""
import argparse, shlex

# (suffix, metric, extra dimensions, comparison, threshold, statistic, period s, evaluations, datapoints)
ALARMS = [
    ("ssd-capacity-warn", "StorageCapacityUtilization", {"StorageTier": "SSD", "DataType": "All"}, "GreaterThanOrEqualToThreshold", 75, "Average", 300, 3, 3),
    ("ssd-capacity-crit", "StorageCapacityUtilization", {"StorageTier": "SSD", "DataType": "All"}, "GreaterThanOrEqualToThreshold", 90, "Average", 300, 3, 2),
    ("throughput-warn", "FileServerDiskThroughputUtilization", {}, "GreaterThanOrEqualToThreshold", 75, "Average", 300, 3, 3),
    ("throughput-crit", "FileServerDiskThroughputUtilization", {}, "GreaterThanOrEqualToThreshold", 90, "Average", 300, 3, 2),
    ("iops-warn", "FileServerDiskIopsUtilization", {}, "GreaterThanOrEqualToThreshold", 75, "Average", 300, 3, 3),
    ("disk-iops-warn", "DiskIopsUtilization", {}, "GreaterThanOrEqualToThreshold", 75, "Average", 300, 3, 3),
    ("network-warn", "NetworkThroughputUtilization", {}, "GreaterThanOrEqualToThreshold", 75, "Average", 300, 3, 3),
    ("cpu-warn", "CPUUtilization", {}, "GreaterThanOrEqualToThreshold", 80, "Average", 300, 3, 3),
    # Burst balance: low is bad. Percent of burst credits left.
    ("throughput-burst-low", "FileServerDiskThroughputBalance", {}, "LessThanOrEqualToThreshold", 20, "Average", 300, 3, 3),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--region", default="ap-northeast-1")
    ap.add_argument("--sns", help="SNS topic ARN for alarm actions (omit for actionless alarms)")
    ap.add_argument("--prefix", default=None)
    a = ap.parse_args()
    prefix = a.prefix or a.fs
    for suf, metric, dims, cmp_, thr, stat, period, evals, dp in ALARMS:
        d = [f"Name=FileSystemId,Value={a.fs}"] + [f"Name={k},Value={v}" for k, v in dims.items()]
        cmd = ["aws", "cloudwatch", "put-metric-alarm", "--region", a.region,
               "--alarm-name", f"{prefix}-{suf}", "--namespace", "AWS/FSx", "--metric-name", metric,
               "--dimensions", *d, "--statistic", stat, "--period", str(period),
               "--evaluation-periods", str(evals), "--datapoints-to-alarm", str(dp),
               "--threshold", str(thr), "--comparison-operator", cmp_, "--treat-missing-data", "notBreaching"]
        if a.sns:
            cmd += ["--alarm-actions", a.sns]
        print(" ".join(shlex.quote(c) for c in cmd))


if __name__ == "__main__":
    main()
