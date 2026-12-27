# Domain — Cost

---

Covers capacity, tiering, and the gap between estimates and measurements. Estimates usually miss because of assumptions, not unit prices.

---

## Read first

**This turns what you already have in hand into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you have | Read first | What it settles |
|---|---|---|
| **A bill** that came in higher than expected | [When the bill came in higher than expected](../../../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) | **provisioned or consumed is the first branch.** Reducing usage does not move a provisioned charge |
| **An estimate** for something not built yet | [Assumptions that make an estimate wrong](notes/provisioned-versus-consumed.md#typical-estimation-assumptions-that-break) | **deduplication and compression do not reduce the SSD bill** |
| **A cut already chosen** | [What is billed](notes/provisioned-versus-consumed.md#what-is-billed) | what the cut trades away. **If a requirement fixed the provisioned amount, there is nothing to cut** |

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | What is billed and what is not | [What is billed](notes/provisioned-versus-consumed.md#what-is-billed) |
| 2 | How far tiering actually brings cost down | [Tiering does not always cost less](notes/provisioned-versus-consumed.md#tiering-does-not-always-save-money) |
| 3 | Which assumptions typically break an estimate | [The assumptions that break an estimate](notes/provisioned-versus-consumed.md#typical-estimation-assumptions-that-break) |
| 4 | How to account for Snapshot capacity impact | [Snapshots show up as capacity](notes/provisioned-versus-consumed.md#snapshots-consume-capacity) |
| 5 | How to weigh the cost-availability-performance trade-off | [Weighing the trade-off symmetrically](notes/provisioned-versus-consumed.md#how-to-weigh-trade-offs) |
| 6 | Whether to choose external archiving or the capacity pool tier | [They are ordered, not alternatives](notes/archiving-and-tiering-are-ordered-not-alternatives.md) |
| 7 | Whether a published reduction rate can be used as an estimate | [The basis for the reduction, and the configuration in the footnote](notes/archiving-and-tiering-are-ordered-not-alternatives.md#the-basis-for-the-reduction-and-the-configuration-in-the-footnote) |
| 8 | Whether AI cost is decided by the token price, and where FSx for ONTAP acts | [AI cost is not tokens alone](../../../ja/domains/cost/notes/finops-for-ai-adjacent-cost.md) (日本語) |
| 9 | What Tokenomics, the forming industry standard, is trying to define | [What Tokenomics is defining](../../../ja/domains/cost/notes/finops-for-ai-adjacent-cost.md) (日本語) |
| 10 | How access and performance and cost change per protocol and connecting service | [Cost and performance by access path](../../../ja/domains/cost/notes/access-path-cost-and-performance-by-service.md) (日本語) |
| 11 | How does the storage cost of cold data differ on Amazon EFS, FSx for ONTAP, and FSx for Windows, and what changes because FSx for Windows has no tiering | [Tiering and cost on Amazon EFS, FSx for ONTAP, and FSx for Windows](../../reference/comparison/file-storage-tiering-and-cost.md) |
| 12 | How many hours until EFS moves data to IA and Archive, and what happens to read latency and the storage class when it is read; how files under 128 KiB show up in stored volume | [EFS tier transition and read and write measurements](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語) |
| 13 | How FSx for ONTAP tiering policies All and Auto and the cloud retrieval policy change reads of cold data | [FSx for ONTAP tiering and retrieval policy measurements](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語) |
| 14 | What changes when one FSx for ONTAP file system uses a different tiering policy per volume (design sketch) | [FSx for ONTAP can set a tiering policy per volume in one file system, a placement FSx for Windows lacks (design sketch, untested combination)](../../../ja/domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md) (日本語) |
| 15 | Why the console reports storage efficiency as Disabled, and what turns on post-process compression | [Storage efficiency defaults and what the console's Enabled and Disabled mean](../../../ja/domains/cost/notes/storage-efficiency-defaults-and-console-status.md) (日本語) |
| 16 | What ONTAP `df`, `volume show-footprint` and logical space reporting each count | [What ONTAP df, volume show-footprint and logical space reporting count](../../../ja/domains/cost/notes/capacity-commands-df-footprint-and-logical-reporting.md) (日本語) |

---

## Cost once the architecture is decided

**This module holds the FSx for ONTAP billing model** — what is billed on what was provisioned, what on what was consumed, and how far tiering reduces it.

**The cost structure of a particular architecture belongs to the repository that operates it.** Nothing is transcribed here: the same figure in two places goes stale in one of them.

| Decided | Where the cost structure lives | What it holds |
|---|---|---|
| **Collect through S3, consume over a file protocol** | [FinOps — S3 standard against an FSx for ONTAP S3 access point](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/comparison/finops-s3-vs-s3ap.md) (日本語) | The billing-dimension mapping and three structural differences. **Reading the same data repeatedly, or once, changes which is cheaper** |
| **About to run a performance test** | [FinOps — cost per test pattern](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/comparison/finops-performance-test-patterns.md) (日本語) | **The cost of the measurement environment itself**, what is billed by time against by usage, and what happens if it is left running |
| **Choosing a monitoring route** | [Cost model — Direct Send / Collector / Firehose](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/cost-model.md) (日本語) | Monthly comparison across three routes, and **the input values an estimate needs** |
| **Monitoring is running; is the estimate right** | [Cost validation](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/cost-validation.md) (日本語) | Reconciling the estimate against **actual billing data** |
| **Putting data on an analytics platform** | [Cost estimation](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/main/docs/adoption-guide/cost-estimation.md) | Component breakdown and **scaling formulas**. Metadata-only against full copy |
| **The S3 access point portal has been running** | [Cost measurement](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/ja/cost-measurement.md) (日本語) | **Measuring from Cost Explorer.** Not an estimate |

**A figure brought here is registered as a citation** ([citation index](../../../ja/reference/cross-repo-index.md) (日本語)). Unit prices carry a retrieval date and a region, and a figure without them cannot be compared.

**Unit prices themselves are on the [AWS pricing page](https://aws.amazon.com/fsx/netapp-ontap/pricing/).** Every figure in those repositories is as of its retrieval date and does not replace it.

---

## FinOps for AI perspective

**The cost of an AI workload is not decided by the token price alone.** The industry framing taking shape (Tokenomics) places most of the cost not in tokens but in adjacent cost — storage, cache, and the people who build the pipeline. **FSx for ONTAP is one option that acts on the storage and cache part of that adjacent cost.**

| What you want | Read | What it holds |
|---|---|---|
| How AI cost breaks down and where FSx for ONTAP acts | [AI cost is not tokens alone](../../../ja/domains/cost/notes/finops-for-ai-adjacent-cost.md) (日本語) | The adjacent-cost breakdown, the Tokenomics roadmap (still being written), and when it does and does not help |
| The per-protocol, per-service breakdown | [Cost and performance by access path](../../../ja/domains/cost/notes/access-path-cost-and-performance-by-service.md) (日本語) | NFS / SMB / S3 access points / block / FlexCache against each connecting service, on three axes |
| How to choose a path | [Choosing an AI access path](../../../ja/reference/comparison/finops-for-ai-access-paths.md) (日本語) | A comparison matrix with a selection flowchart |
| Keeping the sources current | [External source tracking](../../../ja/reference/external-sources.md) (日本語) | A gate that re-confirms Tokenomics / FOCUS / cloud-provider primary sources each quarter |

**Measured figures are cited from the spoke repositories; this repository holds the judgment.** Token prices and AI-service prices are volatile, so no fixed figure is baked in here.

---

## Structure

| Directory | Contents |
|---|---|
| [`notes/`](notes/) | Smallest unit of knowledge. One file = one concern. Frontmatter carries the `evidence` tier |

---

## How to read this

Always check the `evidence` field in each note's frontmatter.

| Tier | Meaning |
|---|---|
| `verified` | Reproduced by the author in the stated environment. `verified_on` gives the date |
| `documented` | Stated in vendor / AWS documentation. `source` gives the reference |
| `field-observation` | Observed once in the field, not reproduced. Do not generalize |
| `hypothesis` | Reasoned expectation, untested |

See the [Evidence Policy](../../evidence-policy.md) for the full criteria.

---

## Related

- [Browse by lifecycle](../../navigation.md#lifecycle-axis--playbooks)
- [Comparison Matrices](../../../ja/reference/comparison/)
- [Navigation Guide](../../navigation.md)
- [Glossary](../../../ja/reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/domains/cost/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
