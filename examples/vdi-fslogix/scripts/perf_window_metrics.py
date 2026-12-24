#!/usr/bin/env python3
# Prints FSx CloudWatch metrics (1-minute maximum) for the time window of named DiskSpd tests, read from
# results/perf/<run-id>/progress.log. Usage: python3 scripts/perf_window_metrics.py <fs-id> <test-name>...
# (edit RUN below or pass RUN=<run-id> in the environment).
import subprocess, json, sys, re
log = open('results/perf/' + __import__('os').environ.get('RUN', '20261212T155905Z-abba') + '/progress.log', encoding='utf-8-sig').read().splitlines()
win = {}
for l in log:
    m = re.match(r'(\S+) (start|end) (\S+)$', l.strip())
    if m: win.setdefault(m.group(3), {})[m.group(2)] = m.group(1)[:19] + 'Z'
metrics = ['FileServerDiskIopsUtilization', 'FileServerDiskThroughputUtilization', 'DiskIopsUtilization', 'CPUUtilization', 'FileServerDiskIopsBalance']
for test in sys.argv[2:]:
    w = win[test]; print('==', test, w['start'], '->', w['end'])
    for mname in metrics:
        out = subprocess.run(['aws', 'cloudwatch', 'get-metric-statistics', '--region', 'ap-northeast-1', '--namespace', 'AWS/FSx',
            '--metric-name', mname, '--dimensions', f'Name=FileSystemId,Value={sys.argv[1]}', '--start-time', w['start'], '--end-time', w['end'],
            '--period', '60', '--statistics', 'Maximum', '--output', 'json'], capture_output=True, text=True).stdout
        pts = sorted(json.loads(out)['Datapoints'], key=lambda x: x['Timestamp']) if out else []
        print(f'  {mname:38}', ' '.join(f"{p['Maximum']:.0f}" for p in pts))
