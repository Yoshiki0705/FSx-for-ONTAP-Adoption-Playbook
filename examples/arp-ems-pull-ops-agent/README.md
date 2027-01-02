# ARP/AI detection notice by reading EMS, with AWS Ops Agent triage

Reference for the files in this directory. The results and the reasoning are in
[the note](../../docs/ja/domains/observability/notes/arp-detection-can-be-polled-from-any-subnet.md) (日本語).

## What this does

Amazon FSx for NetApp ONTAP sends EMS notifications (mail, syslog, webhook) only to the file
system's preferred subnet. This example does not use those notifications. An AWS Lambda function
in a subnet you choose reads the EMS log over the ONTAP REST API every few minutes. When a new
`callhome.arw.activity.seen` event (the ARP/AI detection event) appears, the function publishes
it to Amazon SNS and, optionally, posts an HMAC-signed incident to an AWS Ops Agent webhook. The
webhook starts an Ops Agent investigation, which reads the AWS side (FSx for ONTAP API, snapshots,
AWS CloudTrail) and posts its findings.

The notice itself never depends on the AI agent. SNS receives it whether or not the webhook is set.

## Files

| File | What it does | Changes AWS or ONTAP |
|---|---|---|
| `template.yaml` | SNS topic, SSM parameter for state, Lambda function in your subnets, egress-only security group, EventBridge Scheduler schedule. Reuses your VPC, subnets and fsxadmin secret | AWS |
| `handler.py` | The function. Actions: `poll` (default), `fingerprint`, `inspect`, `generate_test` | `generate_test` creates one EMS event; the others read only |
| `deploy.sh` | `aws cloudformation package` and `deploy` with the parameters above | AWS |
| `ops_agent_webhook.py` | Creates a generic HMAC webhook on an agent space and writes its URL and secret straight into Secrets Manager | Ops Agent, Secrets Manager |

## Run it

```bash
# 1. Optional: the webhook (an agent space has one HMAC webhook)
python3 ops_agent_webhook.py --space <agent-space-id> --secret-name <name>

# 2. First deploy, without the certificate pin
STACK=arp-ems-pull FS_ID=fs-0123456789abcdef0 FS_NAME=myfs \
ONTAP_SECRET_ARN=<fsxadmin secret ARN> VPC_ID=vpc-... SUBNET_IDS=subnet-... \
ARTIFACT_BUCKET=<existing bucket> WEBHOOK_SECRET_ARN=<from step 1> ./deploy.sh

# 3. Read the certificate fingerprint (sends no credentials), then deploy again with it
aws lambda invoke --function-name <FunctionName> --cli-binary-format raw-in-base64-out \
  --payload '{"action":"fingerprint"}' out.json
TLS_SHA256=<sha256 from out.json> ... ./deploy.sh

# 4. Check: ONTAP version, EMS destinations, filters that name the event
aws lambda invoke --function-name <FunctionName> --cli-binary-format raw-in-base64-out \
  --payload '{"action":"inspect"}' out.json

# 5. Test the path with a placeholder event (deploy with ALLOW_TEST_EVENT=true first,
#    and set it back to false afterwards). This is not an ARP detection.
aws lambda invoke ... --payload '{"action":"poll"}' out.json          # records the baseline
aws lambda invoke ... --payload '{"action":"generate_test"}' out.json
aws lambda invoke ... --payload '{"action":"poll"}' out.json          # notifies
```

Subscribe an email address or another endpoint to the `TopicArn` output to receive the notice.

## Safety built in

| Behaviour | Why |
|---|---|
| HTTP 401 or 403 from ONTAP writes `auth_failed` to the state parameter; later runs stop before sending credentials, and one SNS message says so | Retrying a stale fsxadmin password every few minutes can lock the account. Clear the parameter after fixing the secret |
| The first poll records the newest event per node and sends nothing | Detections already in the EMS log are not announced again |
| TLS is pinned to the certificate's SHA-256 | The earlier scripts in this repository connected with certificate verification off. Pinning detects a replaced certificate instead. The endpoint's certificate verifies against the AWS CA bundle and fails against the default trust store (curl verify error 19), and the package is only `handler.py`, so the pin stays |
| EMS values are reduced to `[A-Za-z0-9_.:@/-]`, 64 characters, before they go into a notice | File names and extensions in ARP data can be chosen by an attacker, and the webhook text is read by an AI agent |
| Each notified event is also written, reduced the same way, as one JSON line to the function's log group, and the webhook text names that log group and the incident ID | The webhook passes only the title and description to the agent; the rest reaches it through a log query. Five detections sent within 18 minutes were handled as one investigation with four links, and the linked one read this log line (one run, placeholder events) |
| Lambda and scheduler retries are 0; reserved concurrency is 1 | One failed run does not become several logins, and two runs never race on the state |
| `generate_test` is refused unless `ALLOW_TEST_EVENT` is `true` | A production deployment cannot create placeholder detections |

Not built in: an ONTAP role narrower than fsxadmin. fsxadmin could not create one: a REST
`POST /api/security/roles` (HTTP 403), the CLI passthrough `security login rest-role create`
(HTTP 403) and an SSH `security login create -role readonly` were all refused (2027-01-02).

### Settings worth knowing

| Setting | Default | Effect |
|---|---|---|
| `WEBHOOK_COOLDOWN_MINUTES` (template `WebhookCooldownMinutes`) | 0 in the handler, 20 in the template | After a webhook, detections inside this window go to SNS only; the next webhook's description says how many were held. Linked incidents resume the agent each time, so ten spaced links cost about 950 agent-seconds against 319 with the cooldown. A detection held back reaches the agent only if a later one arrives |
| `LOG_REFERENCE` | `true` | `false` leaves the log group and incident ID out of the webhook text. The agent found the log group either way (one run each) |
| `FS_SG_ID` (template `FileSystemSecurityGroupId`) | empty | Adds TCP 443 from the function's security group to the file system's. Without it the first `fingerprint` timed out |

Each `poll` also logs a `{"poll": ...}` JSON line with the counts.

## Cleanup

Delete the stack. A Lambda function in a VPC can take tens of minutes to delete while its network
interfaces are released. Delete the webhook secret and the packaged object under `ARTIFACT_BUCKET`.
