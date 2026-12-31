#!/usr/bin/env python3
"""Register the read-only ONTAP MCP server with AWS Ops Agent and enable its tools in one agent space.

Registration is account-level (RegisterService, service "mcpserversigv4"); enabling tools is per
agent space (AssociateService). Every tool is classified READ_ONLY, which is what the server
implements. Pass --remove to delete the association and deregister the server.

  python3 register.py --space <agent-space-id> --endpoint <McpEndpoint> --role <SigningRoleArn>
  python3 register.py --space <agent-space-id> --remove --service-id <id> --association-id <id>
  python3 register.py --space <agent-space-id> --skill skills/fsx-ontap-ems-and-arp

--skill uploads <dir>/SKILL.md as a single-file skill asset, with the name, description and
agent_types from <dir>/skill.json. The description decides when the agent loads the skill.
"""

import argparse
import json
import pathlib

import boto3

TOOLS = [
    "ontap_cluster_info",
    "ontap_list_ems_events",
    "ontap_list_volume_arp_state",
    "ontap_list_volume_snapshots",
    "ontap_list_snapmirror_relationships",
    "ontap_aggregate_space",
    "ontap_list_network_routes",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", required=True)
    ap.add_argument("--region", default="ap-northeast-1")
    ap.add_argument("--endpoint")
    ap.add_argument("--role")
    ap.add_argument("--name", default="fsx-ontap-readonly")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--service-id")
    ap.add_argument("--association-id")
    ap.add_argument("--skill", help="directory holding SKILL.md and skill.json")
    a = ap.parse_args()
    agent = boto3.client("devops-agent", region_name=a.region)

    if a.skill:
        folder = pathlib.Path(a.skill)
        meta = json.loads((folder / "skill.json").read_text(encoding="utf-8"))
        body = (folder / "SKILL.md").read_text(encoding="utf-8")
        asset = agent.create_asset(
            agentSpaceId=a.space,
            assetType="skill",
            metadata=meta,
            content={"file": {"path": "SKILL.md", "body": {"text": body}}},
        )["asset"]
        print(json.dumps({"skill_asset_id": asset["assetId"]}))
        return

    if a.remove:
        if a.association_id:
            agent.disassociate_service(
                agentSpaceId=a.space, associationId=a.association_id
            )
        if a.service_id:
            agent.deregister_service(serviceId=a.service_id)
        print(json.dumps({"removed": True}))
        return

    service_id = agent.register_service(
        service="mcpserversigv4",
        serviceDetails={
            "mcpserversigv4": {
                "name": a.name,
                "endpoint": a.endpoint,
                "description": "Read-only ONTAP REST tools for one FSx for ONTAP file system",
                "authorizationConfig": {
                    "region": a.region,
                    "service": "lambda",
                    "roleArn": a.role,
                },
            }
        },
    )["serviceId"]
    assoc = agent.associate_service(
        agentSpaceId=a.space,
        serviceId=service_id,
        configuration={
            "mcpserversigv4": {
                "tools": TOOLS,
                "toolDetails": [
                    {"name": t, "toolClassification": "READ_ONLY"} for t in TOOLS
                ],
            }
        },
    )["association"]
    print(
        json.dumps(
            {
                "service_id": service_id,
                "association_id": assoc["associationId"],
                "status": assoc.get("status"),
            }
        )
    )


if __name__ == "__main__":
    main()
