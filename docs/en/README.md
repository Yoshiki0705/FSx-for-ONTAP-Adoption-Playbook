# Amazon FSx for NetApp ONTAP — Adoption Playbook

A body of knowledge for deciding whether to adopt FSx for ONTAP, how to configure it, how to migrate to it and how to run it. Each finding states the environment it was measured in and its evidence tier ([Evidence Policy](evidence-policy.md)).

## Audience

- Architects deciding whether and how to adopt FSx for ONTAP
- Builders planning migration, implementation, and production readiness
- Operators managing performance, protection, security, and cost after launch

## Non-goals

This repository does not perform or replace:

- Contracting or contract negotiation
- License interpretation
- Price quotations or formal estimates
- Procedures for migrating from SaaS file-sharing services
- Environment-specific adoption or procurement decisions
- Final legal, compliance, or regulatory judgments

This repository covers decision inputs grounded in public sources, and builder observations and design views. Observations and views are written separately from documented facts.

## Translation status

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier 1 first-touch guidance is available in eight languages. Tier 2 module hubs are available in Japanese and English. Note and checklist bodies are primarily Japanese, with selected English translations. The Japanese version is authoritative for technical accuracy.

## Before production

- [Pre-production review](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — irreversible settings and checks to exercise before launch
- [At-rest encryption is automatic; in-transit conditions differ by method](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — responsibility boundaries for encryption in transit and auditing

## Get Started

| What you want to do | Guide | Time |
|---|---|---|
| Decide whether FSx for ONTAP fits the workload | [Choose an AWS file storage service](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10 min |
| Learn how to navigate this repository | [Navigation Guide](navigation.md) | 3 min |
| Learn how to read confidence levels | [Evidence Policy](evidence-policy.md) | 5 min |

<details>
<summary><strong>More entry points</strong></summary>

| Situation | Entry point |
|---|---|
| Choose a migration method | [Migration Method Decision Tree](../ja/reference/decision-trees/migration-method.md) (日本語) |
| Check limits and quotas | [Limits and Quotas](../ja/reference/limits/) |
| Compare option trade-offs | [Comparison Matrices](../ja/reference/comparison/) (日本語) |
| Start from an industry | [Industry resource map](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| Start from a workload | [Workload entry map](reference/workload-entry-map.md) |
| Find which repository and document hold a performance measurement | [Performance evidence map](reference/performance-evidence-map.md) |
| Contribute knowledge | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **How to read**: the file-storage decision tree lets you stop reading as soon as FSx for ONTAP turns out not to fit.
> Each module README lists the questions it answers and the corresponding notes.
> Questions without an answer are marked `_未追加_` (Japanese for "not yet added").

<details>
<summary><strong>Symptom routes and available material</strong></summary>

### Entering from a symptom

**For when the starting point is what is happening rather than what you want to do.** Browse the [decision tree index](reference/decision-trees/) and the [comparison index](../ja/reference/comparison/) (日本語).

| What is happening | Where to go |
|---|---|
| **The bill is higher than expected** | [When the bill came in higher than expected](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — provisioned or consumed is the first branch |
| **Throughput is disappointing** | [What a measured throughput figure actually measured](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — which of four ceilings it hit |
| **A change is needed and the order is unclear** | [What to change, and in what order](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — by reversibility, not by expected effect |
| **The template succeeded and the setup is incomplete** | [Where a setting can be created](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — the AWS API against the ONTAP side |
| **A request through an S3 access point is refused** | [How a request through an S3 access point is judged](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — working back from the symptom to the layer that refused |
| **Too many ways to restrict access** | [Comparing the ways to restrict access](../ja/reference/comparison/access-restriction-options.md) (日本語) — they do not sit in one layer |
| **An inventory value cannot be used to decide** | [Where an inventory value can be taken from](../ja/reference/comparison/inventory-sources.md) (日本語) — a list built from configuration does not match reality |
| **No decision on how to reach the ONTAP side** | [Routes to ONTAP-side configuration](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — every route puts the setting outside template management |
| **I want to lower volume usage (move rarely accessed files to S3 Glacier storage classes)** | [Archiveless: uses and integrations for moving files to S3 Glacier storage classes](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語). For ingesting from S3, see [owner, ACL and audit for ingested files](domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject). Removed files no longer open at their original path, so it suits only data that can wait for a restore |

---

### Available today

Each note is one concern per file, and always carries **its primary sources** and **a procedure for checking it in your own environment**. Links marked (日本語) lead to Japanese-only notes. Unmarked links lead to English notes, or to the hub pages of `reference/` (decision trees, comparison, limits, glossary), which are single files holding English and Japanese text together, so some of their cells are in Japanese. ONTAP terms used in the table (SVM, aggregate, LIF, igroup and others) are defined in the [glossary](../ja/reference/glossary/) (日本語). The evidence tier of each note is in its frontmatter (`evidence`).

| Finding | What it answers |
|---|---|
| [Free space does not mean you can still write](playbooks/01-assess/notes/counting-bytes-is-not-counting-files.md) | AWS documents that the default inode count of volumes of 648 GiB and larger stops growing at 21,251,126. In the 2026-08-06 observation, the inode count of 1 TiB and 2 TiB volumes scaled with capacity and did not stop. Check the value in your environment |
| [Fit for a high-file-count workload depends on the shape of the namespace](playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md) | The total file count does not decide it. Estimate inodes, the largest directory, and operation concentration separately |
| [Inactive data reporting on FSx for ONTAP covers only none-policy volumes](../ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) (日本語) | IDR shows the tiering ratio only for none-policy volumes. Four ways to size SSD capacity for a migration when the source cannot run IDR |
| [Deployment type is decided once](playbooks/02-design/notes/deployment-type-is-decided-once.md) | The availability choice also sets the scale-out ceiling. Multi-AZ is fixed at one HA pair |
| [ACL preservation is a privilege problem, not a tool problem](../ja/playbooks/03-migrate/notes/preserving-acls-during-migration.md) (日本語) | Run with the defaults and ACLs are dropped silently, while the job still reports success |
| [The rollback window closes when clients start writing](playbooks/03-migrate/notes/where-the-rollback-window-closes.md) | There is no operation that undoes a cutover, and incremental sync depends on the common snapshot |
| [The IaC boundary is set by the API surface](playbooks/04-build/notes/what-iac-cannot-reach.md) | A successful template is not a complete configuration — ONTAP-level settings are out of reach |
| [Pre-production review](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) | Checklist of the irreversible settings and what to actually exercise before going live |
| [Monitoring fails on averages](playbooks/05-operate/notes/monitoring-fails-on-averages.md) | Why the statistic is decided before the threshold — standby nodes pull the average down |
| [Maintenance proceeds if no window occurs within 14 days after a patch release](../ja/playbooks/05-operate/notes/maintenance-cannot-be-deferred.md) (日本語) | With SSD usage above 90%, throughput is throttled for the duration of patching. On Multi-AZ, if a route is missing because the route table has no free entries, connected clients are disconnected while patching runs |
| [Tiering defaults differ by creation method](../ja/playbooks/06-optimize/notes/tiering-defaults-differ-by-creation-method.md) (日本語) | The console and IaC do not produce the same default policy. Make changes in order of reversibility, starting with the ones that are easiest to undo |
| [Having snapshots is not the same as being able to recover](domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md) | Each mechanism covers a different failure. A snapshot is lost along with its volume |
| [Enabling SnapLock is not the same as locking](../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語) | Three separate irreversible decisions, and privileged delete does not work after expiry |
| [FSx for ONTAP S3 AP is not "S3 you can use as S3"](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | Creation is same-account and same-Region; cross-account use requires permission on both account sides |
| [AWS Transform Finalize is not clean-up; it is the step where physical capacity peaks](../ja/playbooks/03-migrate/notes/atx-finalize-flexclone-capacity.md) (日本語) | The FlexClone split temporarily needs physical capacity for one full copy of the migrated data |
| [An S3 access point authorizes every request as one identity](../ja/domains/data-utilization/notes/reaching-data-without-copies.md) (日本語) | The original ACLs do not carry into an AI or RAG pipeline reading through it |
| [Archiveless: the idea, its two processes and the reusable code](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | Archiveless means users need not track where archived data is kept. It covers moving files to S3 Glacier storage classes and removing them from the volume (the archive process), and ingesting S3 data as files (the ingest process, S3 to the volume; [permissions and audit](domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject)), as checked and approved workflows in the code [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete). Removed files do not open at their original path; you wait for a restore. Before you use it, check in the note that your data suits the archive process. Articles: [overview](https://dev.to/aws-builders/archiveless-archive-and-ingest-between-fsx-for-ontap-and-s3-with-checks-and-approval-as-reusable-3n2i), [archive measurements](https://dev.to/aws-builders/free-up-fsx-for-ontap-capacity-without-tracking-archived-files-reusable-code-to-archive-to-s3-3j2m), [ingest measurements](https://dev.to/aws-builders/use-s3-data-as-files-under-access-permissions-and-audit-logs-on-fsx-for-ontap-reusable-serverless-5aoo) |
| [A file copied from S3 into the volume (ingest) is owned by the user bound to the access point](domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | On NTFS volumes (WINDOWS-type access points) the parent directory's ACL is inherited, and the ingest fails with `AccessDenied` unless the access point user can write to that parent. No way to set per-file permissions at ingest was found in the measurement. UNIX volumes gave a different result, which the note records. The ONTAP audit log records only operations under a location that carries a SACL (an NFSv4 audit ACE on UNIX volumes); under a parent without one it recorded no events. The recorded subject is the SID of the user bound to the access point on NTFS volumes, and the numeric uid and gid on UNIX volumes; the IAM principal that made the call is not recorded in either case. The caller is recorded by CloudTrail S3 data events configured for the access point (off by default). The two records share only the object key and the time. If the run confirms an S3 Glacier restore only after the approval validity period (default 24 hours) has ended, an ingest copies nothing and the restore is still billed; the run checks for completion every 30 minutes by default, so it can notice up to one interval after the restore finishes. Measured on ONTAP 9.19.1P4D3 with `CopyObject` from a bucket in the same account, using a workgroup local user, an AD user, and a caller signed in with OIDC through Amazon Cognito (that one configuration only) |
| [At-rest encryption is automatic; in-transit conditions differ by method, and the audit trail does not record every read](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) | For one object, the SMB audit records only the first read and the first write. Later reads leave no record, so the audit log cannot tell you how many times a file was read |
| [A figure measured over a single connection is not the storage's performance](domains/performance/notes/a-single-connection-measures-the-client.md) | Similar figures can hit different ceilings: EC2's per-flow limit on one side, a service's per-client quota on the other. The figures are cited from S3-Burst-on-ONTAP-Files measurements and were not re-measured here |
| [Throughput is not set by one value](domains/performance/notes/where-throughput-is-determined-and-shared.md) | Second-generation Single-AZ supports up to 12 HA pairs. A file system that uses a block protocol is supported with 6 HA pairs or fewer. A FlexVol is placed on one HA pair's aggregate |
| [A single directory has its own size cap](domains/performance/notes/directory-size-is-capped-separately-from-file-count.md) | A NetApp Technical Report (TR) states, for ONTAP in general, that a directory at the 320 MB default holds 4,341,758 ordinary names or 2,129,918 Japanese names. Not verified on FSx for ONTAP |
| [A FlexGroup balances when files are created, not afterward](domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md) | A NetApp TR states that, for ONTAP in general, placement is decided at creation and that converting from a FlexVol does not redistribute existing data; AWS recommends migrating with AWS DataSync. Some TR values are not verified on FSx for ONTAP |
| [p99 is not available from volume operation-time metric pairs](domains/performance/notes/what-you-cannot-read-from-cloudwatch.md) | Read/write/metadata total time divided by total count is an average; other series expose different statistics and dimensions |
| [Billing splits into provisioned and consumed](domains/cost/notes/provisioned-versus-consumed.md) | Capacity pool tiering adds per-request charges. Deduplication lowers the bill only if you also reduce provisioned capacity |
| [Volume security style decides the permission model](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) | Blocking ID mapping does not block SMB access on an NTFS-style volume |
| [The AD dependency lasts the lifetime, not just the join](domains/multiprotocol-identity/notes/ad-dependency-lasts-the-lifetime.md) | An expired service account is symptomless until the next maintenance window |
| [Some SVMs cannot serve SMB](domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) | The cause is a deleted CIFS server, not the creation date. The ONTAP REST API restores it |
| [An exhausted audit destination stops client access](domains/security-governance/notes/audit-log-space-and-client-access.md) | Not at the moment it fills, but when a buffer you cannot observe is used up. The EMS events that directly report the write failure (such as `adt.dest.directory.full`) are not visible to you |
| [The block protocol choice is narrowed before you make it](domains/block-storage/notes/protocol-choice-is-bounded-before-you-choose.md) | NVMe/TCP is second-generation only, shares its LIFs with iSCSI, and port 4420 is absent from the requirements table |
| [LUN layout decides recovery granularity](domains/block-storage/notes/lun-layout-decides-recovery-granularity.md) | One LUN per volume is not a general recommendation. `lun move` was non-disruptive and kept the WWID |
| [Capacity is counted in three places](domains/block-storage/notes/capacity-is-counted-in-three-places.md) | 1,024 GiB provisioned gave a 907 GiB aggregate, and a reserved LUN consumes its size with nothing written |
| [Paths are the failover mechanism](domains/block-storage/notes/paths-are-the-failover-mechanism.md) | Following the procedure produced 16 paths per LUN, and the connection script is not idempotent |
| [A snapshot of a LUN is crash-consistent by default](domains/block-storage/notes/a-snapshot-of-a-lun-is-crash-consistent.md) | The application-consistent flag is record keeping; quiescing is done by something else |
| [LUNs and igroups sit outside the AWS API](domains/block-storage/notes/block-objects-are-outside-the-aws-api.md) | CloudFormation exposes six Amazon FSx resource types, and none of them is a block object |
| [When shared block changes the design](domains/block-storage/notes/when-shared-block-changes-the-design.md) | Amazon EBS is the straightforward choice for a single attachment. The million-IOPS figure is ten file systems combined |
| [Where Amazon EBS stops being the cheaper answer: the number of copies of the same data, not the number of instances](domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) | The per-GB price is lower on Amazon EBS. In the smallest configuration, 83% of the monthly cost is throughput capacity |
| [Kubernetes block volumes meet the volume limit](domains/block-storage/notes/kubernetes-block-volumes-and-the-volume-limit.md) | What runs out is volumes, not capacity, and the driver choice sets that ceiling |

</details>

---

<details>
<summary><strong>🗺️ Two-Axis Navigation (click to expand)</strong></summary>

### Lifecycle axis — `playbooks/`

Enter here when your question is "which phase am I in right now?"

| # | Module | Question it answers |
|---|---|---|
| 01 | [`01-assess/`](playbooks/01-assess/) | What exists on the current NAS, and what will constrain the migration |
| 02 | [`02-design/`](playbooks/02-design/) | Which configuration, capacity, throughput, and protection scheme to choose |
| 03 | [`03-migrate/`](playbooks/03-migrate/) | Which method to use, how to cut over, and how to roll back |
| 04 | [`04-build/`](playbooks/04-build/) | How to structure IaC, automation, and reproducible builds |
| 05 | [`05-operate/`](playbooks/05-operate/) | How to run monitoring, capacity, incident response, and change management |
| 06 | [`06-optimize/`](playbooks/06-optimize/) | How far to tune performance and cost |

### Topic axis — `domains/`

Enter here when your question is "I need to research this specific concern." These are referenced across all lifecycle phases.

| Module | Question it answers |
|---|---|
| [`data-protection/`](domains/data-protection/) | Snapshot / SnapMirror / SnapLock / backup and ransomware readiness |
| [`data-utilization/`](domains/data-utilization/) | Analytics, AI/RAG, and data access over the S3 API |
| [`security-governance/`](domains/security-governance/) | Encryption, audit, permission design, and how to think about regulated workloads |
| [`performance/`](domains/performance/) | Throughput design, latency, caching, shared bandwidth |
| [`cost/`](domains/cost/) | Capacity, tiering, and the gap between estimates and measurements |
| [`multiprotocol-identity/`](domains/multiprotocol-identity/) | NFS / SMB coexistence, Active Directory integration, ID mapping |
| [`block-storage/`](domains/block-storage/) | iSCSI / NVMe-oF, LUN layout, multipathing, how capacity is counted |
| [`observability/`](domains/observability/) | Choosing a monitoring route, Harvest / Prometheus, data residency |
| [`client-access/`](domains/client-access/) | Reaching data from a Windows, WSL2, or Mac endpoint; mounting; endpoint credentials |

### Cross-cutting reference — `reference/`

| Directory | Contents |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/README.md) | Selection flowcharts (migration method, protection scheme, protocol, SMB identity and auditing) |
| [`comparison/`](../ja/reference/comparison/) | Option comparison matrices (trade-offs stated symmetrically) |
| [`limits/`](../ja/reference/limits/) | Limits and quotas, with sources and verification dates |
| [`glossary/`](../ja/reference/glossary/) | ONTAP / AWS terminology and definitions |
| [`block-storage-resource-map.md`](../ja/reference/block-storage-resource-map.md) (日本語) | Index of block primary sources and public infrastructure as code, and where they disagree |
| [`industry-resource-map.md`](../ja/reference/industry-resource-map.md) (日本語) | Reading order when entering from an industry, plus a cross-index of case studies, implementation patterns and design notes |
| [`cross-repo-index.md`](../ja/reference/cross-repo-index.md) (日本語) | Which claim is cited from which Spoke, with a probe string per citation |

### Hands-on delivery — `workshop-studio/`

| Directory | Contents |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Measured timings and module selection for fitting a public AWS Workshop Studio workshop into the time an event actually has (日本語) |

</details>

<details>
<summary><strong>📁 Shared Module Structure (how to extend)</strong></summary>

Every module under `playbooks/` and `domains/` has the **same internal structure**. To add a new module, copy `_template/`.

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # Module hub
├── notes/             # Smallest unit of knowledge. One file = one concern
│   └── <slug>.md      # YAML frontmatter required
└── checklists/        # Checklists for field use
    └── <slug>.md
```

Each file under `notes/` carries metadata in YAML frontmatter, so that AI agents and web crawlers can interpret it as structure rather than prose.

```yaml
---
title: Triaging low throughput during SnapMirror initial sync
lifecycle: [migrate]          # Tag on the playbooks axis
domains: [performance]        # Tag on the domains axis
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # Required when evidence: verified
ontap_version: 9.17.1P7D1     # Version at verification time (where applicable)
region: ap-northeast-1        # Verification region (where applicable)
lang: en
---
```

The four `evidence` levels let readers judge how far a given note can be relied on. See the [Evidence Policy](evidence-policy.md) for details.

</details>

<details>
<summary><strong>📚 How Case Studies Are Handled (anonymization policy)</strong></summary>

`case-studies/` carries findings from field technical-support work, but **contains no non-public information whatsoever**.

| Not included | Written instead |
|---|---|
| Company, organization, or department names | Industry and scale band (e.g. manufacturing / several hundred TB) |
| Real hostnames, IPs, account IDs | Placeholders (`10.0.x.x`, `123456789012`) |
| Verbatim architecture diagrams | Configuration abstracted to the level the point requires |
| Individual or reviewer names | Role-based references (e.g. "from a storage operations perspective") |
| Support case numbers, internal ticket IDs | "Confirmed with the vendor (tracked)" |

Case studies are written as **generalized lessons**: what the problem was, how it was judged, and what the outcome was. The template lives in [`case-studies/_template/`](../ja/case-studies/_template/). Pre-publication checks are automated via `make audit`.

</details>

<details>
<summary><strong>🌐 Localization Policy (8 languages)</strong></summary>

To balance translation cost against freshness, content is split into **three tiers**.

| Tier | Scope | Languages |
|---|---|---|
| Tier 1 | Root `README`, primary guides under `docs/<lang>/` | All 8 languages |
| Tier 2 | Each module's `README` | Japanese + English |
| Tier 3 | Individual files under `notes/`, `checklists/` | Japanese (English optional) |

Supported: 日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

For Tier 1, CI verifies that **section structure and count match across languages** (`make i18n-check`). Never translated: file paths, commands, badge URLs, anchor IDs, and product or technical terms (ONTAP, SnapMirror, FlexCache, SnapLock, S3 Access Point, and similar).

</details>

<details>
<summary><strong>🤖 For AI Agents and Crawlers</strong></summary>

This repository assumes both human and machine readers.

| File | Purpose |
|---|---|
| [`llms.txt`](../../llms.txt) | Repository-wide map for LLMs ([llmstxt.org](https://llmstxt.org/) convention) |
| [`AGENTS.md`](../../AGENTS.md) | Conventions, prohibitions, and verification steps for coding agents |
| frontmatter in `notes/*.md` | Machine-readable metadata (lifecycle / topic / evidence level / verification date) |
| [`reference/limits/`](../ja/reference/limits/) | Limits structured with sources and verification dates |

**Note for anyone citing this material**: notes marked `evidence: hypothesis` or `field-observation` are not verified facts. Always check the `evidence` field in the frontmatter.

</details>

<details>
<summary><strong>🔧 Contributing and Local Verification</strong></summary>

```bash
make help          # List available targets
make lint          # Markdown lint + frontmatter schema validation
make i18n-check    # Cross-language parity check for Tier 1 docs
make audit         # Pre-publication checks (naming / neutrality / PII / internal IDs)
make links         # Broken link check
make all           # All of the above
```

Issues and Pull Requests are welcome. See [CONTRIBUTING.md](../../CONTRIBUTING.md) for authoring conventions and the [Evidence Policy](evidence-policy.md) for classification criteria.

</details>

---

## Related Repositories

This repository is the **Hub**; the repositories in the table below are **Spokes** (related repositories). **The Hub writes down which configuration to choose, what cannot be undone, and under which conditions each value was measured. A Spoke holds templates, scripts, raw measurements and deployment steps.** The split exists because the same fact in two places goes stale in one of them.

**Once you have decided to use FSx for ONTAP and are building it, read the Spoke.** When you want to check that a configuration is the right one before you build it, come back to the Hub. The table below picks a Spoke from your situation.

**Read the code you are sent to, and pin the commit, before you deploy it.** Each Spoke changes on its own schedule and the Hub does not vouch for its contents. Links from the Hub point at the default branch (`main`), so what you read can differ from what you deploy later. Read the templates and Lambda code yourself, choose the commit you will deploy, and fetch that same commit. A Spoke's templates create resources, possibly including IAM roles, with the permissions of the account you deploy them into; check what they create before you deploy. For a Spoke that uses container images, follow its steps and check where the image comes from.

**The only check the Hub runs is whether a quoted claim still appears in its source.** Claims the Hub quotes from a Spoke are listed in the [citation index](../ja/reference/cross-repo-index.md) (日本語), and the check looks for a string that characterizes the quoted sentence in the cited file. It does not establish that the cited code is safe, correct or deployable.

| Your situation | Spoke to read | What the Spoke holds |
|---|---|---|
| **The source of truth is Amazon S3, and use is read-mostly** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | A decision tree for whether to adopt this shape, **the file-protocol measurements** most of the performance content in the Hub cites, and block (iSCSI / NVMe/TCP) and S3 Access Points measurements ([citation index](../ja/reference/cross-repo-index.md)) |
| **Serving data through an S3 access point and processing it serverlessly** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | Processing pattern implementations, operational patterns for the file system, and latency measurements through S3 Access Points. The number of patterns is whatever its README says. The reusable code for archiveless (moving files to S3 Glacier storage classes, running an integrity check on the copies and removing the originals after approval, and ingesting objects from S3 into the volume) is [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete). Before you use it, check in the Hub's [uses and integrations note](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) that it suits your data |
| **Feeding an AI or RAG pipeline, with the original permissions honoured** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | An implementation on Amazon Bedrock and AWS CDK. **Permissions are rebuilt in a separate index and evaluated at retrieval time** |
| **Aggregating scattered edge or IoT data before analysing it** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | Aggregation into ONTAP, then Bedrock / Athena / SageMaker over S3 access points. **It covers only what is specific to IoT. For the storage layer, it refers back to the Hub's documents.** |
| **Which layer holds ransomware defence** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP, event-driven response through FPolicy, immutability settings with SnapLock and Tamperproof Snapshot, the AWS Backup logically air-gapped vault, recovery procedures with FlexClone and SnapMirror, and third-party integrations |
| **The monitoring route is chosen** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | Forwarding of audit logs, EMS events and FPolicy file operations to monitoring platforms, metrics and alerts, and S3 Access Points read measurements by storage tier ([compare the routes](../ja/reference/comparison/observability-routes.md) (日本語) first) |
| **Putting the data on an analytics platform** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Databricks / Snowflake / Athena / Glue / EMR integrations |
| **Migrating from VMware** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | Migration to Amazon EC2 with FSx for ONTAP |
| **Using it as a datastore for ECS / EKS containers** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | Five configurations with CloudFormation templates: NFS/SMB mounts on ECS on EC2, NetApp Trident persistent volumes on EKS on EC2, and S3 Access Points from Fargate. **General ONTAP knowledge, such as driver choice and the volume-count ceiling, is referenced back to the Hub's documents.** |
| **Modernizing an application while keeping its data on FSx for ONTAP** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | Patterns for modernizing legacy applications while their data stays on FSx for ONTAP (a language-independent scope). The currently verified example is one .NET slice (.NET Framework on Windows → modern .NET on Linux, partly serverless), with procedures and CloudFormation templates |
| **Using FSx for ONTAP S3 Access Points from client tools (AWS CLI, rclone, Mountpoint for Amazon S3, MCP clients and others)** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | Per-tool setup steps, manual checklists, a compatibility matrix and measurement records. **Currently an untested skeleton; it holds no measurements.** S3 Access Points specifications and limits are referenced back to the Hub's documents. |

**Where the order of two steps matters, the decision trees state it.** The [file-storage decision tree](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語) does not cover anything beyond terminal 5 and states the order for handing off to a Spoke's decision tree. The [container datastore decision tree](reference/decision-trees/container-datastore-selection.md) likewise hands off to the Spoke that holds the five configurations once the runtime and the driver are decided.

---

## Disclaimer

This repository is personal technical material and does not represent the official position of any employer.
Statements about governance or regulated workloads are **general design considerations**, not legal or compliance judgments. Benchmark figures are measurements from the stated verification environment; they do not guarantee general service limits or reproduction in a production environment.

The Japanese version of this repository is authoritative for technical accuracy. Other languages are machine-assisted translations that have not been natively reviewed before publication; where they disagree, the Japanese version prevails. Corrections are welcome as an [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues).

## License

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](README.md) | [한국어](../ko/README.md) | [简体中文](../zh-CN/README.md) | [繁體中文](../zh-TW/README.md) | [Français](../fr/README.md) | [Deutsch](../de/README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->
