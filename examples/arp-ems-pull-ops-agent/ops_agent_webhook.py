#!/usr/bin/env python3
"""Create a generic HMAC webhook on an AWS Ops Agent agent space and store it in Secrets Manager.

AWS Ops Agent returns the webhook secret once, in the AssociateService response. This script
writes {"url": ..., "secret": ...} straight into a new Secrets Manager secret and prints only
the secret ARN and the webhook host, so the value never reaches a terminal or a log.
An agent space holds one HMAC webhook; if it already has one, rotate it in the console instead.

  python3 ops_agent_webhook.py --space <agent-space-id> --secret-name <name> [--region ap-northeast-1]
"""

import argparse
import json
import urllib.parse

import boto3


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", required=True)
    ap.add_argument("--secret-name", required=True)
    ap.add_argument("--region", default="ap-northeast-1")
    a = ap.parse_args()

    agent = boto3.client("devops-agent", region_name=a.region)
    sm = boto3.client("secretsmanager", region_name=a.region)

    for assoc in agent.list_associations(agentSpaceId=a.space).get("associations", []):
        if "eventChannel" not in (assoc.get("configuration") or {}):
            continue
        hooks = agent.list_webhooks(
            agentSpaceId=a.space, associationId=assoc["associationId"]
        )
        if any(h.get("webhookType") == "hmac" for h in hooks.get("webhooks", [])):
            raise SystemExit(
                "this agent space already has an HMAC webhook; rotate it in the console"
            )

    # The event channel service is registered once per account; a second agent space reuses it.
    existing = [
        s["serviceId"]
        for s in agent.list_services().get("services", [])
        if s.get("serviceType") == "eventChannel"
    ]
    service_id = (
        existing[0]
        if existing
        else agent.register_service(
            service="eventChannel", serviceDetails={"eventChannel": {"type": "webhook"}}
        )["serviceId"]
    )
    resp = agent.associate_service(
        agentSpaceId=a.space, serviceId=service_id, configuration={"eventChannel": {}}
    )
    hook = resp.get("webhook") or {}
    if not hook.get("webhookUrl") or not hook.get("webhookSecret"):
        raise SystemExit(
            f"no webhook secret in the response (keys: {sorted(hook)}); rotate it in the console"
        )

    arn = sm.create_secret(
        Name=a.secret_name,
        Description=f"AWS Ops Agent HMAC webhook for agent space {a.space}",
        SecretString=json.dumps(
            {"url": hook["webhookUrl"], "secret": hook["webhookSecret"]}
        ),
    )["ARN"]
    print(
        json.dumps(
            {
                "secret_arn": arn,
                "webhook_host": urllib.parse.urlparse(hook["webhookUrl"]).netloc,
                "association_id": resp["association"]["associationId"],
                "service_id": service_id,
            }
        )
    )


if __name__ == "__main__":
    main()
