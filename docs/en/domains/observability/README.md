# Domain — Observability

---

Covers **how to choose a collection route** when monitoring Amazon FSx for NetApp ONTAP. What to monitor and where to set thresholds belongs to [Operate](../../playbooks/05-operate/); how throughput and latency are determined belongs to [Performance](../performance/). This module only covers which route the values come through.

Implementation of each route (templates, per-vendor integrations, building the collection stack) lives in [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations). Once Route 1 (CloudWatch) is chosen, start from its [monitoring design](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/en/monitoring-design.md) page (the CloudFormation monitoring templates, where each one's scope ends, and where the Terraform module fits) and its [AWS-native alternative matrix](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/en/native-alternative-matrix.md) (System Manager view → CloudWatch metric → template). **This module answers "which one to choose", not "how to build it".**

**For environments that manage infrastructure with Terraform, a Terraform module that builds Route 1's dashboard and alarms is implemented and verified in the same repository**. `terraform/fsxn-monitoring-dashboard/` creates a CloudWatch dashboard, capacity and network-throughput-utilization alarms, opt-in CPU, disk and per-volume alarms, and optional SNS email notification. How to fetch it, the required IAM permissions, and the deploy-to-removal steps are in the [module README (current)](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/terraform/fsxn-monitoring-dashboard/README.md). When fetching, pin the module with the release tag `terraform-fsxn-monitoring-dashboard-v0.1.1` using `?ref=terraform-fsxn-monitoring-dashboard-v0.1.1` (Release: [terraform-fsxn-monitoring-dashboard-v0.1.1](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/releases/tag/terraform-fsxn-monitoring-dashboard-v0.1.1)). CloudFormation remains the primary AWS-native path, and the module is the option for managing the same build in a Terraform workflow. Choose by the IaC tool your environment already uses.

The verification consists of sample runs recorded by that repository, not production estimates. From 2026-10-05 to 2026-10-07 (UTC), in `ap-northeast-1`, on one first-generation `SINGLE_AZ_1` file system with one HA pair, it covered offline `terraform fmt` / `validate` / `terraform test`, data on every dashboard series, alarms going OK → ALARM → OK (the file-system capacity alarm with real data written), and create, a tag change, plan and destroy by a role holding only the [published minimum IAM policy](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/terraform/fsxn-monitoring-dashboard/examples/basic/iam-policy.json) in its ARN-scoped form. The IAM run used v0.1.0; v0.1.1 changes only the dashboard body. The policy link shows the current version. Second-generation and multi-HA-pair file systems and SNS notification delivery are not verified. The module declares AWS provider `>= 6.67.0`, and the runs used 6.67.0. Masked console screenshots of the dashboard and the alarm list are in the [verification record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/en/verification-results-cloudwatch-monitoring.md#dashboard-and-alarm-screenshots-on-2026-10-07).

---

## Read first

**This turns what you already have in hand into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you have | Read first | What it settles |
|---|---|---|
| **No monitoring in place yet** | [Observability route decision tree](../../../ja/reference/decision-trees/observability-route.md) (日本語) | **there is more than one route, and authentication and data residency narrow it first** |
| **Bringing an on-premises Grafana setup** | [On-premises dashboards do not transfer as they are](../../../ja/domains/observability/notes/on-prem-dashboards-do-not-transfer.md) (日本語) | why they do not, and what is needed to move them |
| **Extending across accounts or sites** | [Cross-account is a network problem, not an IAM one](../../../ja/domains/observability/notes/cross-account-is-a-network-problem.md) (日本語) | **fixing IAM does not make it reachable.** The obstruction is elsewhere |
| **Letting AWS Ops Agent (formerly AWS DevOps Agent) review a file system read-only** | [Read-only review with AWS Ops Agent](../../../ja/domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md) (日本語) | **check every answer against API facts before using it.** One run: the first reply described a different file system. Scripts are in [`examples/devops-agent/`](../../../../examples/devops-agent/README.md) |
| **Letting AWS Ops Agent read the ONTAP side too (EMS, ARP state, snapshots, routes)** | [AWS Ops Agent reads ONTAP through a read-only MCP server](../../../ja/domains/observability/notes/ops-agent-reads-ontap-through-a-readonly-mcp-server.md) (日本語) | **seeing the facts was not enough; the agent placed the cause in ONTAP only when told to load a skill.** Seven tools, answers under five conditions, and the errors found. Rebuildable setup in [`examples/ops-agent-ontap-mcp/`](../../../../examples/ops-agent-ontap-mcp/README.md) |
| **Building monitoring or automation on EMS events (which event names, which route)** | [EMS routes and use cases](../../../ja/domains/observability/notes/ems-event-routes-by-use-case.md) (日本語) | **EMS does not appear in the Amazon FSx API.** Read and delivery methods, event names per use case, sending to CloudWatch Logs. Which events real operations produced and which they did not (a full aggregate raised `monitor.volume.full`, not `aggr.full`; `passwd.changed` came only from an fsxadmin change; export-policy denials and SMB logon failures raised no EMS event) |
| **Sending EMS events such as ARP/AI detections out by mail or webhook** | [EMS notifications do not leave the preferred subnet directly](../../../ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) (日本語) | **a relay or proxy in the file system's preferred subnet is required.** Architecture diagrams, and the Multi-AZ, TLS and SMTP AUTH constraints. A rebuildable environment is in [`examples/arp-ems-mail-notification/`](../../../../examples/arp-ems-mail-notification/) |
| **Notifying ARP/AI detections without a relay in the preferred subnet, and handing first triage to an AI agent** | [ARP/AI detection notice by a Lambda function that reads EMS](../../../ja/domains/observability/notes/arp-detection-can-be-polled-from-any-subnet.md) (日本語) | **reading EMS lets the function sit in any subnet.** Results on Single-AZ and Multi-AZ (failover, pause and resume, three real ARP/AI detections), what the AWS Ops Agent investigation checked, how many investigations and how much agent time, the webhook cooldown, and guards against auth failure and duplicate notices. Rebuildable setup in [`examples/arp-ems-pull-ops-agent/`](../../../../examples/arp-ems-pull-ops-agent/README.md) |
| **Route 1 (CloudWatch) chosen, with infrastructure managed in Terraform** | [fsxn-monitoring-dashboard Terraform module README](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/terraform/fsxn-monitoring-dashboard/README.md) (current) | how to fetch it, the required IAM permissions, and the deploy-to-removal steps. Pin the module with the release tag `terraform-fsxn-monitoring-dashboard-v0.1.1` when fetching. **Verified on a first-generation file system with one HA pair only** |

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | Which collection route to choose | [Monitoring route decision tree](../../../ja/reference/decision-trees/observability-route.md) (日本語) |
| 2 | What each route trades away | [Monitoring route comparison](../../../ja/reference/comparison/observability-routes.md) (日本語) |
| 3 | Whether the on-premises Grafana dashboards carry over | [On-premises dashboards do not carry over](../../../ja/domains/observability/notes/on-prem-dashboards-do-not-transfer.md) (日本語) |
| 4 | What operational load Harvest adds once chosen | [Harvest has no remote_write](../../../ja/domains/observability/notes/harvest-has-no-remote-write.md) (日本語) |
| 5 | What changes when spanning accounts or sites | [Cross-account is a network problem, not an IAM one](../../../ja/domains/observability/notes/cross-account-is-a-network-problem.md) (日本語) |
| 6 | Which conditions narrow the choice before you make it | [Route choice is bounded by access and authentication](../../../ja/domains/observability/notes/route-choice-is-bounded-by-access-and-auth.md) (日本語) |
| 7 | What operational risk monitoring itself introduces | [The number of monitored targets sets the blast radius of a lockout](../../../ja/domains/observability/notes/harvest-has-no-remote-write.md#ロック時の影響範囲を決める収集対象数) (日本語) |
| 8 | Whether request count, HTTP error rate, or request latency is available per S3 Access Point | Amazon S3 documents request metrics filtered by Access Point, but applicability to an Access Point attached to an FSx for ONTAP volume remains **open**. Keep aggregate storage telemetry and [CloudTrail S3 data events](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-monitoring-logging.html) as separate signals. |
| 9 | Whether EMS events (an ARP/AI detection, for example) can be sent by mail, syslog or webhook to another subnet or the internet | [EMS notifications do not leave the preferred subnet directly](../../../ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) (日本語) |
| 10 | Which event names to filter on, which route to receive them by, and what to run the response with | [EMS routes and use cases](../../../ja/domains/observability/notes/ems-event-routes-by-use-case.md) (日本語) |

---

## Choosing a route

**There is no single recommended route.** The first split is what you need to see.

```mermaid
graph TD
    A[Monitor FSx for ONTAP] --> Q{What do you need to see}

    Q -->|AWS-published metrics suffice| CW["Route 1: CloudWatch<br/>no extra stack"]
    Q -->|ONTAP internal granularity| G{Want the shipped<br/>dashboards}
    Q -->|Consolidate into existing SaaS| S["Route 3: SaaS<br/>check data residency first"]

    G -->|Yes| H["Route 2: Harvest + Prometheus + Grafana<br/>check the 10 unsupported first"]
    G -->|Only a few values| R["Route 4: ONTAP REST directly<br/>maintenance is yours"]
```

**The same content is also given as a table below**, so the decision is available where the diagram does not render.

| What you need to see | Additional split | Route |
|---|---|---|
| AWS-published metrics suffice | — | Route 1 (CloudWatch) |
| ONTAP internal granularity | Want the shipped dashboards | Route 2 (Harvest + Prometheus + Grafana) |
| ONTAP internal granularity | Only a few values | Route 4 (ONTAP REST directly) |
| Consolidate into existing SaaS | Check data residency first | Route 3 (SaaS) |

### The four routes at a glance

| Route | Suits | Trade-off |
|---|---|---|
| Amazon CloudWatch metrics + dashboards | AWS-native. No extra stack. Ends at IAM | ONTAP internal granularity is not exposed. Latency is available as an average only |
| NetApp Harvest + Prometheus + Grafana | ONTAP internal granularity. Shipped dashboards | Adds a collection stack to operate. **Some dashboards are unavailable.** Amazon Managed Service for Prometheus needs one extra hop |
| SaaS observability (Datadog / Splunk / Elastic and others) | Reuses existing investment. Logs and metrics in one place | Ingestion billing. **Data leaves the VPC.** Residency needs checking |
| ONTAP REST directly (self-built) | Exactly the values you want. No intermediate layer | Building and maintaining it is yours. Dashboards too |

**Which condition leads to which route is in the [decision tree](../../../ja/reference/decision-trees/observability-route.md) (日本語); the full trade-offs and the "how to choose" section are in the [comparison](../../../ja/reference/comparison/observability-routes.md) (日本語).**

---

## Structure

| Directory | Contents |
|---|---|
| [`notes/`](../../../ja/domains/observability/notes/) | Smallest unit of knowledge. One file = one concern. Frontmatter carries the `evidence` tier (日本語) |
| [`checklists/`](../../../ja/domains/observability/checklists/) | Checklists for field use. [Route selection checklist](../../../ja/domains/observability/checklists/route-selection.md) (日本語) |

---

## How to read this

Always check the `evidence` field in each note's frontmatter.

| Tier | Meaning |
|---|---|
| `verified` | Reproduced by the author in the stated environment. `verified_on` gives the date |
| `documented` | Stated in vendor / AWS documentation. `source` gives the reference |
| `field-observation` | Observed once in the field, not reproduced. Do not generalize |
| `hypothesis` | Reasoned expectation, untested |

**Every note in this module is `documented`, except the [note on where EMS notifications reach](../../../ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) (日本語) and the [note on EMS routes and use cases](../../../ja/domains/observability/notes/ems-event-routes-by-use-case.md) (日本語), which are `verified`, and the [note on read-only review with AWS Ops Agent](../../../ja/domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md) (日本語), which is `field-observation`.** The `documented` claims are confirmed against primary sources, but **they include no measurement by the author.** The "verify in your own environment" section of each note is written as steps for the reader to run.

See the [Evidence Policy](../../evidence-policy.md) for the full criteria.

---

## Common misconceptions

| Misconception | Actually |
|---|---|
| The on-premises Grafana dashboards work as they are | **10 are unsupported and 8 are disabled by default.** The absence of Health and Headroom affects operational design |
| Harvest can send straight to Amazon Managed Service for Prometheus | **It has no remote_write.** A scraper plus SigV4 adds one hop |
| Cross-account monitoring is an IAM configuration | **The target is the ONTAP management LIF, so it is a network reachability problem.** It is not an AWS API |
| Cross-platform is an extension of cross-account | **The design changes in kind.** What changes is not that collection becomes distributed, though — **a pull route still collects into one place across sites, and only the push route (FPolicy) needs a collector per site**, because ONTAP holds the external engine's IP and opens the connection itself. What grows is routes, credentials and fault isolation ([details](../../../ja/domains/observability/notes/cross-account-is-a-network-problem.md#収集元の数を決めるのは接続の向き) (日本語)) |
| Amazon Managed Grafana can be embedded in a company portal | **It does not support anonymous access.** IdP-initiated login is unsupported too |
| ZAPI is deprecated, so migrating to REST is mandatory | **End of availability was postponed indefinitely.** The reason to prefer REST is feature coverage, not deprecation |
| There is one official sizing guideline | **The sources disagree.** You have to settle it against your own target count and metric count |
| Adding monitoring is read-only, so it is safe | **It authenticates as the admin account.** More targets widen the blast radius of a lockout |

---

## Related

- [Browse by lifecycle](../../navigation.md#lifecycle-axis--playbooks)
- [Operate](../../playbooks/05-operate/) — what to monitor and where thresholds go
- [Performance](../performance/) — how throughput and latency are determined
- [Comparison Matrices](../../../ja/reference/comparison/) (日本語)
- [Navigation Guide](../../navigation.md)
- [Glossary](../../../ja/reference/glossary/) (日本語)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/domains/observability/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
