#!/usr/bin/env python3
"""Ask an AWS Ops Agent (formerly AWS DevOps Agent) agent space a question and save the final answer.

The AWS CLI (2.38) hides send-message, so this uses boto3 (>= the release that
ships the devops-agent client). The agent answers in two phases: a preliminary
reply, then a final one after its sub-agents finish. Read the later one, and
check it against the real resource: the preliminary reply once described a
different file system.

  python3 ask.py --space <id> --prompt-file prompts/alarm-coverage.md \
      --var FS_ID=fs-0123456789abcdef0 --out out/alarm-coverage.md
"""
import argparse, json, sys, time
import boto3


def text_of(content):
    if isinstance(content, str):
        content = json.loads(content)
    blocks = content.get("content", []) if isinstance(content, dict) else []
    return "".join(b.get("text", "") for b in blocks if isinstance(b, dict))


def latest_final(client, space, exe):
    recs = client.list_journal_records(
        agentSpaceId=space, executionId=exe, order="DESC", limit=20)["records"]
    for r in recs:
        if r.get("recordType") == "final_response":
            return text_of(r["content"])
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", required=True)
    ap.add_argument("--region", default="ap-northeast-1")
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--var", action="append", default=[], help="KEY=VALUE, replaces {KEY}")
    ap.add_argument("--out", required=True)
    ap.add_argument("--user", default="reviewer")
    ap.add_argument("--settle", type=int, default=90, help="seconds with no change before stopping")
    ap.add_argument("--max-wait", type=int, default=1200)
    a = ap.parse_args()

    prompt = open(a.prompt_file, encoding="utf-8").read()
    for kv in a.var:
        k, v = kv.split("=", 1)
        prompt = prompt.replace("{" + k + "}", v)
    if "{" in prompt and "}" in prompt:
        import re
        left = re.findall(r"\{[A-Z_]+\}", prompt)
        if left:
            sys.exit(f"unfilled variables: {left}")

    c = boto3.client("devops-agent", region_name=a.region)
    exe = c.create_chat(agentSpaceId=a.space, userId=a.user, userType="IAM")["executionId"]
    for _ in c.send_message(agentSpaceId=a.space, executionId=exe, userId=a.user, content=prompt)["events"]:
        pass  # drain the stream
    start, last, stable = time.time(), "", 0
    while time.time() - start < a.max_wait:
        txt = latest_final(c, a.space, exe)
        stable = stable + 5 if txt == last else 0
        last = txt
        if txt and stable >= a.settle:
            break
        time.sleep(5)
    open(a.out, "w", encoding="utf-8").write(last)
    print(f"{exe} {len(last)} chars -> {a.out}")


if __name__ == "__main__":
    main()
