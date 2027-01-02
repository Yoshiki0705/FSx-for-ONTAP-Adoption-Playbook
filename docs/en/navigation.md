# Navigation Guide

---

## Conclusion

There are four entry points: a table keyed on your environment, the lifecycle axis (`playbooks/`), the topic axis (`domains/`), and the decision trees (`reference/decision-trees/`). **If this is your first visit, start from [Start from your environment](#start-from-your-environment)** — pick the row that matches your configuration and it gives you a reading order.

Enter through `playbooks/` when your question is "which phase am I in", and through `domains/` when it is "I need to research this concern." Every entry point reaches the same notes. If several options are on the table and you cannot pick, start from `reference/decision-trees/`.

---

## Where to start

```mermaid
graph TD
    Q{What do you need} --> A[Decide whether to migrate]
    Q --> B[Learn how to run a phase]
    Q --> C[Research a technical concern]
    Q --> D[Compare against other options]
    Q --> E[Read a similar situation]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## Start from your environment

The branches above start from "what do you want to know". Use this table instead to start from
**"given my configuration, what should I read"**. The left column describes your environment; the
rest gives a reading order.

| Your environment | Read first | Read next |
|---|---|---|
| Source is ONTAP (on premises or another cloud) | [Migration method decision tree](../ja/reference/decision-trees/migration-method.md) (日本語) | [Assess](playbooks/01-assess/) → [Design](playbooks/02-design/) |
| Source is a Windows file server (SMB, NTFS ACLs must be preserved) | [Migration method decision tree](../ja/reference/decision-trees/migration-method.md) (日本語) | [Multiprotocol identity](domains/multiprotocol-identity/) |
| Source is a non-ONTAP NAS | [Migration method decision tree](../ja/reference/decision-trees/migration-method.md) (日本語) | [Assess](playbooks/01-assess/) |
| NFS and SMB against the same data | [Security style determines the permission model](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) | [Security and governance](domains/security-governance/) |
| **Serving a volume already in use over SMB to NFS clients as well** | [Adding NFS to a volume already serving SMB needs no clone](domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) | [Security style determines the permission model](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) |
| **Checking permissions from the NFS side, or explaining a denial** | [The NFS-side permission view does not match the enforced outcome](domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) | [Security style determines the permission model](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) |
| Active Directory integration is a given | [Multiprotocol identity](domains/multiprotocol-identity/) | [Design](playbooks/02-design/) |
| Designing SMB user management and auditing | [SMB identity and auditing decision tree](reference/decision-trees/smb-identity-and-audit.md) | [Multiprotocol identity](domains/multiprotocol-identity/) |
| **Unsure whether Amazon EFS is enough or FSx for ONTAP is needed** | [Which AWS file storage decision tree](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | [File storage options comparison](../ja/reference/comparison/file-storage-options.md) (日本語) |
| **Serving block over iSCSI or NVMe-oF** | [Block protocol and layout decision tree](../ja/reference/decision-trees/block-protocol-and-layout.md) (日本語) | [Block storage](domains/block-storage/) |
| **Unsure whether block is needed or Amazon EBS is enough** | [Block storage options comparison](../ja/reference/comparison/block-storage-options.md) (日本語) | [When shared block changes the design](domains/block-storage/notes/when-shared-block-changes-the-design.md) |
| **Comparing cost against an existing Amazon EBS estate** | [What stops Amazon EBS being the cheaper answer](domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) | [Block storage quickstart](domains/block-storage/quickstart.md) |
| **Analysing data on a LUN over files or the S3 API without touching production** | [LUN contents do not reach the file protocols](domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) | [Routes for moving block data to files](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Moving a volume to another SVM, or checking whether a FlexClone can be moved** | [`volume rehost` changes the owning SVM, not the contents](domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) | [Routes for moving block data to files](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Reading a clone for analytics or AI, or asking how it affects production performance** | [An analytics clone uses the same file server as production, even in another SVM](../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md) (日本語) | [Four ways to create a FlexClone, and where to start by workload](domains/data-protection/notes/flexclone-creation-routes-and-workloads.md) |
| SMB stopped being served without warning | [An SVM that cannot serve SMB](domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) | [SMB identity and auditing decision tree](reference/decision-trees/smb-identity-and-audit.md) |
| Enabling audit logs / inventorying local users | [Destination exhaustion stops access](domains/security-governance/notes/audit-log-space-and-client-access.md) | [No last-logon attribute exists](domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) |
| Greenfield, nothing to migrate | [Design](playbooks/02-design/) | [Build](playbooks/04-build/) → [Operate](playbooks/05-operate/) |
| **A measured throughput figure is lower than expected** | [Working out what a measured throughput figure actually measured](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | [Levers for raising throughput](../ja/reference/comparison/throughput-levers.md) (日本語) |
| Already running, tuning performance | [Performance](domains/performance/) | [Optimize](playbooks/06-optimize/) |
| Already running, reviewing cost | [Cost](domains/cost/) | [Optimize](playbooks/06-optimize/) |
| **Deciding how to set up monitoring** | [Monitoring route decision tree](../ja/reference/decision-trees/observability-route.md) (日本語) | [Observability](domains/observability/) |
| **Letting AWS Ops Agent (formerly AWS DevOps Agent) review FSx for ONTAP read-only** | [Read-only review with AWS Ops Agent](../ja/domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md) (日本語) | [Monitoring route decision tree](../ja/reference/decision-trees/observability-route.md) (日本語) |
| **Working out what to decide, starting from your industry** | [Industry resource map — reading order](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) | [Industry index](../ja/reference/industry-resource-map.md#業種別索引) (日本語) |
| **Picking the notes to read first, starting from your workload** | [Workload entry map](reference/workload-entry-map.md) | [Entry points by workload](reference/workload-entry-map.md#entry-points-by-workload) |
| **Combining a product you already run with FSx for ONTAP** | [ISV and SaaS solution map by problem](reference/isv-solution-map.md) | [Candidates that did not meet the bar](reference/isv-solution-map.md#candidates-that-did-not-meet-the-bar) |
| Checking whether a design hits a limit | [Limits and quotas](../ja/reference/limits/) | [Design](playbooks/02-design/) |
| Reaching the data over the S3 API or from an analytics platform | [Prerequisites for FSx for ONTAP S3 AP](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | [Writing the access point policy](domains/security-governance/notes/access-point-authorization-layers.md) |
| **Lowering the storage price of rarely accessed files while they still open at their original path** | [Tiering policy comparison](../ja/reference/comparison/tiering-policies.md) (日本語) | [Uses and integrations for moving files to S3 Glacier storage classes](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| **Running archives without tracking where archived data is kept or which resources hold it (archiveless; removed files wait for a restore)** | [Uses and integrations note: the archive process (volume to S3 Glacier)](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [Owner, ACL and audit for ingested files: the ingest process (S3 to the volume)](domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [archive-verify-delete (reusable code)](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **Moving rarely accessed files to S3 Glacier storage classes and removing them from the volume** (data that can lose its original path) | [Uses and integrations for moving files to S3 Glacier storage classes](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | [Comparison of mechanisms that move files to S3 Glacier storage classes](../ja/reference/comparison/archive-tiering-library-options.md) (日本語) |
| **Ingesting S3 data into a volume and checking which permissions the files get from the destination directory** | [Owner, ACL and audit for ingested files](domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [Choosing how to ingest (section of the archive-verify-delete README)](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete/README.en.md#choosing-how-to-ingest), [Ingest that waits for a restore, and the approval validity](domains/security-governance/notes/access-point-authorization-layers.md#ingest-that-waits-for-a-restore-and-the-approval-validity) |
| **Checking GCP-to-FSx for ONTAP reachability and sample data** | [Preflight and sample validation](reference/gcp-to-fsx-ontap-preflight-and-sample-validation.md) | [Peering and replication open items](reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md) |
| Hosting AI/ML training data and branching it per experiment | [Constraints on dataset versions and experiment branches](../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) (日本語) | [The three things to bound when handing out branches](../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |

Two things to know about the links above.

| Marking | What to expect |
|---|---|
| **(日本語)** | Not translated. Prose *and* diagram labels are Japanese, so treat these as a pointer to the topic, not as the explanation. URLs, commands, and product terms are still language-neutral |
| Unmarked | An English page, or a `reference/` hub page. Hub pages are single files holding English and Japanese text together, so some of their cells are in Japanese |

Translation requests are welcome as an
[Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues).

**Do not apply anything you read here directly to production.** Check each note's `evidence` tier
and work through [Before adopting into production](evidence-policy.md#before-adopting-into-production).

---

## Lifecycle axis — `playbooks/`

The entry point that follows project progression. Each phase's output is the next phase's input.

| # | Module | Primary output | Read next |
|---|---|---|---|
| 01 | [Assess](playbooks/01-assess/) | Current inventory, constraint list | 02 Design |
| 02 | [Design](playbooks/02-design/) | Configuration decisions, irreversible items settled | 03 Migrate |
| 03 | [Migrate](playbooks/03-migrate/) | Migration plan, cutover procedure, rollback procedure | 04 Build |
| 04 | [Build](playbooks/04-build/) | Infrastructure as code, automation, post-build verification | 05 Operate |
| 05 | [Operate](playbooks/05-operate/) | Monitoring design, runbooks | 06 Optimize |
| 06 | [Optimize](playbooks/06-optimize/) | Performance and cost improvement results | — |

---

## Topic axis — `domains/`

The entry point that starts from a concern. Referenced across all lifecycle phases.

| Module | Typical question |
|---|---|
| [Data protection](domains/data-protection/) | How to design Snapshot policy / can we actually recover |
| [Data utilization](domains/data-utilization/) | Can analytics and AI use this without multiplying copies |
| [Security & governance](domains/security-governance/) | How to design encryption, audit, and permissions |
| [Performance](domains/performance/) | Where throughput is determined and where it is shared |
| [Cost](domains/cost/) | Why estimates and measurements diverge |
| [Multiprotocol & identity](domains/multiprotocol-identity/) | Why permissions disagree between NFS and SMB |
| [Block storage](domains/block-storage/) | What is already decided before you choose iSCSI or NVMe-oF |
| [Observability](domains/observability/) | Which route to monitor through, and where the data may be stored |

---

## Cross-cutting reference — `reference/`

| Directory | When to use it |
|---|---|
| [Decision trees](../ja/reference/decision-trees/README.md) | Several options exist and you need to pick one |
| [Comparison matrices](../ja/reference/comparison/) | You need the trade-offs against other options laid out |
| [Industry resource map](../ja/reference/industry-resource-map.md) (日本語) | You want to enter from an industry and be told which modules to read |
| [ISV and SaaS solution map by problem](reference/isv-solution-map.md) | You want to enter from a problem and see which products have a published combination, and which of them this repository has a design note for |
| [Workload entry map](reference/workload-entry-map.md) | You want to enter from your workload and find the note sections to read first, and the problem each prevents |
| [Cross-repository citation index](../ja/reference/cross-repo-index.md) (日本語) | You want to check which repository a given figure is cited from |
| [Limits and quotas](../ja/reference/limits/) | You need to confirm a design will not hit a limit |
| [Glossary](../ja/reference/glossary/) | You need the definition of an ONTAP or AWS term |

---

## Hands-on workshops — `workshop-studio/`

| Directory | When to use |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Measured timings and module selection to fit a public AWS Workshop Studio workshop into the available time slot (日本語) |

---

## Case studies — `case-studies/`

[Case Studies](case-studies/) carries findings from field technical-support work as **generalized lessons**. They contain no company or organization names, no real identifiers, and no configuration that could identify an organization.

Each case study follows this shape:

| Section | Contents |
|---|---|
| Situation | Industry and scale band only (e.g. manufacturing / several hundred TB) |
| Problem | What was going wrong |
| Options considered | Alternatives that were not chosen, and why |
| Decision | What was chosen and on what reasoning |
| Outcome | What actually happened, including where it did not match expectations |
| Generalizable lesson | The part that transfers to other environments |

---

## How to read the confidence level

Each note's frontmatter carries an `evidence` tier. **Do not cite a note without checking it.**

| Tier | In one line |
|---|---|
| `verified` | Reproduced by the author in the stated environment |
| `documented` | Stated in official documentation |
| `field-observation` | Observed once, not reproduced. Not generalizable |
| `hypothesis` | Reasoned expectation, untested |

See the [Evidence Policy](evidence-policy.md) for details.

---

## Common misconceptions

| Misconception | Reality |
|---|---|
| `playbooks/` and `domains/` hold different information | They reference the same notes from two axes. Not duplication, but multiple paths in |
| Numbers can be applied directly to your environment | A number comes with its measurement environment. Different conditions require re-verification |
| Case studies include concrete configurations | They are deliberately abstracted. Nothing that could identify an organization is included |
| Limit values are always current | `reference/limits/` entries carry verification dates. Re-check anything with an old date |

---

## Related documents

- [Evidence Policy](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — authoring conventions
- [AGENTS.md](../../AGENTS.md) — conventions for AI agents
- [llms.txt](../../llms.txt) — repository map for LLMs

---

<!-- lang-switcher:start -->
🌐 [日本語](../ja/navigation.md) | [English](navigation.md) | [한국어](../ko/navigation.md) | [简体中文](../zh-CN/navigation.md) | [繁體中文](../zh-TW/navigation.md) | [Français](../fr/navigation.md) | [Deutsch](../de/navigation.md) | [Español](../es/navigation.md) | [🏠 Repository home](README.md)
<!-- lang-switcher:end -->
