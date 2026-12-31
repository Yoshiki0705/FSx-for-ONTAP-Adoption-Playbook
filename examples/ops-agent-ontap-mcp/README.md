# Read-only ONTAP MCP server for AWS Ops Agent

Reference for the files in this directory. The results and the reasoning are in
[the note](../../docs/ja/domains/observability/notes/ops-agent-reads-ontap-through-a-readonly-mcp-server.md) (日本語).

## What this does

AWS Ops Agent reads the AWS side of Amazon FSx for NetApp ONTAP: the Amazon FSx API, Amazon
CloudWatch and AWS CloudTrail. It cannot read ONTAP itself. This MCP server gives it seven
read-only tools that call the ONTAP REST API:

| Tool | ONTAP REST call |
|---|---|
| `ontap_cluster_info` | `GET /api/cluster`, `GET /api/cluster/nodes` |
| `ontap_list_ems_events` | `GET /api/support/ems/events` |
| `ontap_list_volume_arp_state` | `GET /api/storage/volumes?fields=anti_ransomware.state` |
| `ontap_list_volume_snapshots` | `GET /api/storage/volumes/{uuid}/snapshots` |
| `ontap_list_snapmirror_relationships` | `GET /api/snapmirror/relationships` |
| `ontap_aggregate_space` | `GET /api/storage/aggregates` |
| `ontap_list_network_routes` | `GET /api/network/ip/routes` |

The server speaks the MCP Streamable HTTP transport from an AWS Lambda function URL with
`AWS_IAM` auth. AWS Ops Agent assumes `SigningRole` and signs each request with SigV4 (service
`lambda`). AWS Ops Agent does not support private connections for SigV4 MCP servers, so the URL is
public and IAM is the only gate. The function runs in your VPC to reach the cluster management
endpoint.

`skills/fsx-ontap-ems-and-arp/` is an Ops Agent skill (`SKILL.md` plus `skill.json` with its name, description and agent types) with measured facts about EMS
delivery and ARP/AI detections. Without it, the agent read zero cluster-scope routes through the
tool and still blamed a security group.

## Files

| File | What it does | Changes AWS or ONTAP |
|---|---|---|
| `template.yaml` | Function, function URL, signing role, state parameter, egress-only security group | AWS |
| `mcp_server.py` | The MCP server. Only GET calls to ONTAP | Nothing on ONTAP |
| `register.py` | Registers the server (`RegisterService`, `mcpserversigv4`) and enables the tools in one agent space as `READ_ONLY`; `--remove` undoes both | AWS Ops Agent |
| `skills/fsx-ontap-ems-and-arp/` | Skill to upload with `register.py --skill`, which calls `CreateAsset` (`assetType` `skill`) | AWS Ops Agent |

## Run it

```bash
aws cloudformation package --template-file template.yaml --s3-bucket <existing bucket> \
  --output-template-file /tmp/packaged.yaml
aws cloudformation deploy --stack-name ops-agent-ontap-mcp --template-file /tmp/packaged.yaml \
  --capabilities CAPABILITY_IAM --parameter-overrides \
  ManagementHost=management.<fs-id>.fsx.<region>.amazonaws.com TlsSha256=<sha256> \
  OntapSecretArn=<fsxadmin secret ARN> VpcId=vpc-... SubnetIds=subnet-...
python3 register.py --space <agent-space-id> --endpoint <McpEndpoint> --role <SigningRoleArn>
```

Get `TlsSha256` with the `fingerprint` action of
[`../arp-ems-pull-ops-agent/handler.py`](../arp-ems-pull-ops-agent/README.md), or from
`openssl s_client` on a host in the VPC.

## Safety built in

| Behaviour | Why |
|---|---|
| Only GET calls; every tool is registered as `READ_ONLY` | Read-only tools run without operator approval, so they must not change anything |
| HTTP 401 or 403 from ONTAP writes `auth_failed` to the state parameter; later calls stop before sending credentials | An agent can call tools many times in one investigation; a stale fsxadmin password must not be retried into a lock |
| Text from ONTAP is reduced to `[A-Za-z0-9 _.,:;/()[]=@%+-]` and a length limit | Volume names, file names and EMS text can carry attacker-chosen strings that the agent reads |
| Name arguments must match `^[A-Za-z0-9_.:-]{1,203}$` | The agent's arguments become ONTAP query values |
| Reserved concurrency 5 | One investigation cannot open many parallel ONTAP sessions. At 2, a custom agent's parallel tool calls failed with HTTP 429 |

Not built in: an ONTAP role narrower than fsxadmin. A read-only REST role would limit what the
stored credential can do if the function is misused; it was not tested here.

## Cleanup

`python3 register.py --space <id> --remove --service-id <id> --association-id <id>`, then delete
the stack (a Lambda function in a VPC can take tens of minutes to delete), then delete the skill
with `DeleteAsset`.
