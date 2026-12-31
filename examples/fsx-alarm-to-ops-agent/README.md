# Start an AWS Ops Agent investigation from an FSx for ONTAP CloudWatch alarm

Reference for the one file in this directory. The results are in
[the review note](../../docs/ja/domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md#cloudwatch-のアラームから調査を始める形) (日本語).

AWS Ops Agent does not start an investigation when a CloudWatch alarm enters ALARM. This template
adds that step for one Amazon FSx for NetApp ONTAP alarm: an Amazon EventBridge rule on the alarm's
state change invokes an AWS Lambda function that calls `CreateBacklogTask` with task type
`INVESTIGATION` and priority `HIGH`. The pattern follows the AWS sample for Incident Detection and
Response alarms.

| Resource | What it does |
|---|---|
| `SsdAlarm` | `StorageCapacityUtilization` (`StorageTier=SSD`, `DataType=All`) at or above a threshold, 5-minute average |
| `AlarmRule` | Matches `CloudWatch Alarm State Change` to `ALARM` for that alarm |
| `Function` | Builds the title and description from the event and creates the investigation. The event ID is the client token, so a retried delivery does not open a second investigation |
| `FunctionRole` | `aidevops:CreateBacklogTask` on one agent space only |

The alarm is created after the rule and its invoke permission. In the first version the alarm
entered ALARM 28 seconds before the rule existed, and that state change reached nobody.

```bash
aws cloudformation deploy --stack-name fsx-alarm-to-ops-agent --template-file template.yaml \
  --capabilities CAPABILITY_IAM --parameter-overrides \
  FileSystemId=fs-0123456789abcdef0 AgentSpaceId=<agent-space-id> SsdUtilizationThreshold=75
```

To test the path, deploy with `SsdUtilizationThreshold=1`; the alarm enters ALARM at the first
evaluation. Delete the stack afterwards, because an alarm held in ALARM sends no further events.

Add more alarms (throughput, IOPS, burst balance) the same way; `../devops-agent/alarm_plan.py`
prints a starting set.
