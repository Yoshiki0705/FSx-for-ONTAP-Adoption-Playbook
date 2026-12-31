# AWS Ops Agent for a read-only Amazon FSx for NetApp ONTAP review

Reference for the files in this directory. The findings and the reasoning behind each rule are in
[the note](../../docs/ja/domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md) (日本語).
AWS Ops Agent was named AWS DevOps Agent until 2026-12. The CLI and SDK service name is still `devops-agent`, the endpoints and service principal use `aidevops`, and the managed policies keep their `AIDevOps…` names.

## What this does

It creates one agent space that can read the account, then asks it fixed questions about one
FSx for ONTAP file system and saves each answer as a Markdown file. The agent space cannot change
FSx for ONTAP resources; it uses the AWS managed policy `AIDevOpsAgentAccessPolicy`.

## Files

| File | What it does | Changes AWS |
|---|---|---|
| `setup.sh` | Creates two IAM roles, one agent space, the account association and the operator app. Idempotent | IAM, Ops Agent |
| `ask.py` | Sends one prompt file, waits for the final answer, writes it to a file | Starts a chat (billed agent time) |
| `ground-truth.sh` | Prints the file system name, deployment type, volume and SVM counts, unhealthy volumes and SVMs, and alarm count from the FSx for ONTAP and CloudWatch APIs | Nothing |
| `alarm_plan.py` | Prints `put-metric-alarm` commands for a baseline alarm set. Runs nothing | Nothing |
| `teardown.sh` | Deletes the agent space; with `--roles` also the two roles | IAM, Ops Agent |
| `prompts/*.md` | Seven review prompts: alarm coverage, unhealthy volumes and SVMs, cost, security, resilience, recent features, event routing and tags | Nothing |

## Run it

```bash
SPACE=$(./setup.sh)                       # prints the agent space id
./ground-truth.sh fs-0123456789abcdef0 > .private/truth.txt
python3 -m venv .venv && .venv/bin/pip install boto3
for p in prompts/*.md; do
  .venv/bin/python ask.py --space "$SPACE" --prompt-file "$p" \
    --var FS_ID=fs-0123456789abcdef0 --var REGION=ap-northeast-1 \
    --out ".private/devops-agent/$(basename "$p")" &
done; wait
```

Write answers under `.private/` or another ignored path. They contain account and resource IDs.

## Rules for using the answers

1. Compare the first lines of each answer with `ground-truth.sh`. A preliminary reply in one run
   described a different file system (another name, 4 volumes instead of 35, and CloudWatch metrics
   that do not exist); the final reply corrected it.
2. Every prompt asks the agent to label statements OBSERVED or INFERRED. Treat INFERRED as a lead to check.
3. Open each announcement URL before citing it. The six URLs in one run all resolved and matched their titles.
4. Thresholds from `alarm_plan.py` are starting values, not measured ones. Tune them against the file
   system's own history before routing them to a pager.
5. `AWS/FSx` `DiskReadBytes` and `DiskWriteBytes` are per-period sums, so a threshold written in MB/s
   needs the period divided out. One agent answer missed this.

## Cleanup

`./teardown.sh "$SPACE" --roles`. Credits and billing for the agent are an account-level matter;
`aws devops-agent get-account-usage` reports hours used in the agent's own account.
