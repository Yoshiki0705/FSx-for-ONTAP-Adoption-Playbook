# Domain — Performance

---

Covers throughput design, latency, caching, and shared-bandwidth behavior. Always read a number together with the environment it was measured in.

---

## Reading order

**If you have arrived with a figure that is lower than expected, the first step is isolating what it measured, not tuning.**

| Order | Read | What it settles |
|---|---|---|
| 1 | [Working out what a measured throughput figure actually measured](../../../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | Which of four ceilings the figure hit. **The remedy for one is a no-op for the others** |
| 2 | [Levers for raising throughput](../../../ja/reference/comparison/throughput-levers.md) (日本語) | Six levers against the ceiling each one moves. **The two that moved the measured figure most carry no additional charge** |
| 3 | [A figure from a single connection measures the client, not the storage](notes/a-single-connection-measures-the-client.md) | The measured figures and every condition behind them |
| 4 | [Performance evidence map](../../reference/performance-evidence-map.md) | Which Spoke document holds the result, per protocol and topic. An index of locations, carrying no performance values |

**If you are about to write a throughput requirement, read 3 first.** A requirement stated only in MB/s does not settle anything.

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | Where throughput is determined and where it is shared | [Throughput is not set by one value](notes/where-throughput-is-determined-and-shared.md) |
| 2 | How bandwidth is shared across protocols | [How bandwidth is shared across protocols](notes/what-you-cannot-read-from-cloudwatch.md#how-bandwidth-is-shared-between-protocols) |
| 3 | How to look at latency tails (p99) | [p99 is not available from volume operation-time metric pairs](notes/what-you-cannot-read-from-cloudwatch.md) |
| 4 | What makes a workload benefit from caching | [When caching helps](notes/what-you-cannot-read-from-cloudwatch.md#when-the-cache-helps) |
| 5 | How to design a benchmark that reproduces | [What a reproducible benchmark records](notes/what-you-cannot-read-from-cloudwatch.md#what-a-reproducible-benchmark-requires) |
| 6 | What a figure measured here is actually measuring | [A figure from a single connection measures the client, not the storage](notes/a-single-connection-measures-the-client.md) |
| 7 | Why the same configuration returns different numbers | [Where the 45% spread comes from](notes/a-single-connection-measures-the-client.md#what-the-45-range-actually-is) |
| 8 | Which lever to try first | [Levers for raising throughput](../../../ja/reference/comparison/throughput-levers.md) (日本語) |
| 9 | What limits the files in one directory, and what listing a large directory costs | [A single directory has its own size cap](notes/directory-size-is-capped-separately-from-file-count.md) |
| 10 | Where a FlexGroup spreads load, and what stays put after creation | [A FlexGroup balances when files are created, not afterward](notes/flexgroup-balances-at-file-creation-not-afterward.md) |
| 11 | Can the QoS burst defaults be changed on FSx for ONTAP | [The QoS burst defaults are user-modifiable](notes/qos-burst-defaults-are-user-modifiable.md) |
| 12 | Which workloads the QoS ceiling and burst help, and how to choose between QoS and other ways to cap throughput | [Which workloads do the QoS ceiling and burst help](notes/qos-ceiling-burst-use-cases.md) |
| 13 | Where to look when FlexCache reads but will not write, and why an unauthenticated peer cannot be reverted | [Where to look first when FlexCache reads but will not write](../../../ja/domains/performance/notes/flexcache-origin-permissions-and-peering-constraints.md) (日本語) |
| 14 | In which Regions can third-generation file systems be created, and do the documented limits match a real file system | [Third-generation file systems could be created in only the 3 US Regions of 7 checked](../../../ja/domains/performance/notes/third-generation-file-systems-and-where-the-sources-disagree.md) (日本語) |
| 15 | Can the broadcast domain MTU be changed, and does the result change with generation and ONTAP version | [On first generation the broadcast domain MTU could be changed through both REST and the CLI](../../../ja/domains/performance/notes/broadcast-domain-mtu-can-be-changed-on-first-generation.md) (日本語) |
| 16 | How much does enabling SMB encryption and signing lower performance, and how do the defaults differ by service | [With SMB encryption and signing, the difference in this load was within ±7%](../../../ja/domains/performance/notes/smb-encryption-and-signing-cost-in-this-test.md) (日本語) |
| 17 | What changes the value when you measure I/O to one file | [One-file I/O changes with the number of files and how the preceding write used the cache](../../../ja/domains/performance/notes/single-file-io-depends-on-file-count-and-prior-caching.md) (日本語) |
| 18 | How tiering policy All and FSx for Windows HDD differ from SSD in the same tests | [Tiering policy All gave a median read latency of 25 to 30 ms and FSx for Windows HDD stopped at about 160 IOPS](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語) |
| 19 | How FSx for ONTAP with tiering policy None compares with FSx for Windows SSD on the same tests | [FSx for ONTAP with tiering policy None gave more IOPS than FSx for Windows SSD on the same 21 tests and showed no drop right after a write-back write](../../../ja/domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md) (日本語) |
| 20 | How to split the latency of a slow read or write into columns such as disk, capacity pool and the QoS ceiling | [ONTAP's `qos statistics volume latency show` splits a slow read or write into columns such as disk, capacity pool and the QoS ceiling](../../../ja/domains/performance/notes/layered-latency-triage-with-ontap-statistics.md) (日本語) |
| 21 | `CapacityPoolReadOperations` stayed 0 for more than 7 hours of reads on a tiering policy All volume (one observation). How do you tell whether reads come from the capacity pool? | [On a volume with tiering policy All, capacity pool reads stayed at 0 for more than 7 hours: one observation and how to read it](../../../ja/domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md) (日本語) |
| 22 | When SMB performance is low, which ONTAP-side settings to read, and what to check on macOS | [When SMB performance is low, read Large MTU, Multichannel and credits on the ONTAP side, and check signing and change notification on macOS](../../../ja/domains/performance/notes/smb-server-options-for-throughput-and-mac-clients.md) (日本語) |
| 23 | Whether to put everything in one volume, split it into volumes, or use a FlexGroup, and what the volume logical data limit is (1.25PB shown on one file system) | [Volume size, logical data, file count and volume count are separate limits](../../../ja/domains/performance/notes/split-volumes-or-flexgroup-and-the-logical-data-limit.md) (日本語) |
| 24 | How long the same reads take on EFS IA and Archive, the FSx for ONTAP capacity pool and S3 Standard, and which measurements in this repository can be set side by side | [With the same seven reads, the order of EFS IA and Archive, the FSx for ONTAP capacity pool and S3 Standard changed from one read pattern to another](../../../ja/domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md) (日本語) |
| 25 | How the time and MB/s of one read differ when one Windows client reads files of the same size over SMB, S3 Access Points and S3 Standard, and which SMB small-file cells are left out of the comparison | [Reading 8 KiB to 1 MiB files one at a time for the first time from one Windows client, the median was 6.2 to 13.6 ms over SMB, 40.8 to 49.9 ms over S3 Access Points and 34.9 to 77.7 ms from S3 Standard](../../../ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md) (日本語) |
| 20 | Does putting an analytics clone in another SVM reduce the effect on production, and how far does a QoS ceiling restore it | [An analytics clone uses the same file server as production even in another SVM](../../../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md) (日本語) |

---

## FlexCache and tuning primary sources

| Read | What it settles |
|---|---|
| [NetApp/AWS primary-source map for FlexCache and storage tuning](../../reference/netapp-primary-sources-map.md) | The discovery path to the TRs and recommended-practice docs to read for design, operation, and build. Indexes locations, not the documents' conclusions |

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
- [Performance evidence map](../../reference/performance-evidence-map.md) — an index of where results live, across Spokes, by protocol and topic
- [Observability](../observability/) — choosing the route the performance numbers come through
- [Comparison Matrices](../../../ja/reference/comparison/)
- [Navigation Guide](../../navigation.md)
- [Glossary](../../../ja/reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/domains/performance/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
