---
title: Where tiering is used and what it connects to — on-premises ONTAP, FSx for ONTAP and Amazon EFS differ in why they move cold data, how much of it a read moves back to the fast tier, and which AWS services they connect to
lifecycle: [assess, design, migrate, optimize]
domains: [cost, data-utilization, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html
lang: en
---

# Where tiering is used and what it connects to

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

---

## Conclusion

**On-premises ONTAP (FabricPool), the capacity pool of Amazon FSx for NetApp ONTAP (FSx for ONTAP below) and the IA and Archive classes of Amazon EFS all move cold data to a cheaper tier. They differ in the unit they move and in how much of the data a read moves back to the fast tier (Standard on EFS, SSD on FSx for ONTAP).** Data moved back is read faster next time, and it is then billed at the fast tier's storage price. This document collects, from public sources, where each is used and which AWS services sit beside it.

| Mechanism | Unit moved | Uses the sources name | What a read moves back to the fast tier |
|---|---|---|---|
| FabricPool on on-premises ONTAP | 4 MB objects built from 4 KB blocks | Reclaiming flash (snapshots, VM backups, VM templates), archive volumes | A random read brings back only the blocks read; a sequential read leaves them cold |
| FSx for ONTAP capacity pool | Blocks (ONTAP tiering; one capacity pool write averaged 2.93 to 4.23 MB in measurements; NetApp documents 4 MB objects) | Avoiding a full SSD during migration, sizing SSD, high-efficiency workloads, branch-office file shares | With Auto and the default retrieval policy, only the part read returned in the measured range. All and never do not return data. Measured values are in [Measured values in this repository](#measured-values-in-this-repository) |
| Amazon EFS IA and Archive | Files | IA for data read a few times a quarter, Archive for data read a few times a year or less (EFS user guide) | Not returned by default; with return-on-first-access the whole file returns |

![Figure: top row, Amazon FSx for NetApp ONTAP replicated by SnapMirror from on-premises NetApp ONTAP moves cold blocks to the capacity pool. Middle row, Amazon Bedrock Knowledge Bases and Amazon Athena read the same volume through Amazon S3 Access Points (from documentation). Third row, Amazon EFS used by Amazon EC2 moves cold files to IA and Archive. Fourth row, an FSx for ONTAP volume protected by Tamperproof Snapshot and SnapLock (WORM) can still tier to the capacity pool, and its backups are copied to an AWS Backup logically air-gapped vault (from documentation)](../../../_assets/images/tiering-use-cases-map-en.svg)

The figure carries the same content as the table above and the text ([dark theme](../../../_assets/images/tiering-use-cases-map-en-dark.svg), [日本語](../../../_assets/images/tiering-use-cases-map.svg)). FSx for ONTAP and the capacity pool in the first row, and the third row, were measured. The SnapMirror replication from on premises in the first row and the second row were not. The second-row volume can be the same as the first one or a different one. The fourth row comes from documentation: tiering with Tamperproof Snapshot and SnapLock is in [New FSx for ONTAP users](#new-fsx-for-ontap-users), and the logically air-gapped vault (a backup store that AWS Backup manages apart from the production account, protected from deletion and change) is in [Choosing an AWS Backup logically air-gapped vault](../../../ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md) (日本語). Reading tiered data through S3 Access Points was not measured.

**This table alone does not decide the choice.** The difference in unit shows up in both monthly cost and latency once the read pattern is known. Entry points by question: on-premises use is in "[On-premises ONTAP](#on-premises-ontap)", new and existing FSx for ONTAP users have two sections, AWS service connections are in "[AWS services and SaaS](#aws-services-and-saas)", measured values are in "[Measured values in this repository](#measured-values-in-this-repository)", and the order of decisions is in "[How to choose](#how-to-choose)".

> **Tier**: `documented`. Public sources read in full on 2026-12-26. This organizes design considerations; it is not a legal, compliance or regulatory judgment. Entries marked "measured" quote another note in this repository, measured in the Tokyo Region; nothing is newly measured here. Figures from case studies (savings, migration time) come from the sources and were not reproduced.

**Terms**: "Cold" means not read for a while (judged per file on EFS and per block on ONTAP). The "retrieval policy" is the `cloud-retrieval-policy` setting of an FSx for ONTAP volume; it decides whether a read of cold data brings it back to SSD. A "Spoke" is a public repository for one topic that sits beside this Hub.

---

## Scope and method

**Four questions were asked.** Official documentation, official AWS blogs and official NetApp documentation were read in full, not as search snippets.

1. What do on-premises ONTAP users use this feature for?
2. What are new and existing FSx for ONTAP users expected to use it for?
3. Which AWS systems and services is it expected to be combined with?
4. What does the official Amazon EFS documentation say IA and Archive are for ([Managing storage lifecycle](https://docs.aws.amazon.com/efs/latest/ug/lifecycle-management-efs.html), read in full on 2026-12-26)?

**The number of case studies is small, and that is part of the scope.** Three cases were readable: an AWS Partner's telecom SaaS, an anonymous manufacturer's migration, and a branch-office file-share design. The rest are "expected uses" written by each vendor; the number of real deployments is unknown.

---

## On-premises ONTAP

**FabricPool uses an all-flash (or all-SSD FAS) aggregate as the performance tier and an object store as the place for cold data.** It works on blocks, so it covers both files and LUNs, and applications do not see the movement ([NetApp concept page](https://docs.netapp.com/us-en/ontap/concepts/fabricpool-concept.html)).

| Use | Policy that fits | What the source says | Caution |
|---|---|---|---|
| Reclaiming space from snapshots and snapshot-based backups | Snapshot-Only | Moves VM backups and blocks not shared with the active file system | On-premises ONTAP brings cold blocks back to the performance tier on restore. On FSx for ONTAP they do not return when the retrieval policy is never |
| Idle VMs, VM templates, cold parts of a datastore | Auto | `tiering-minimum-cooling-days` sets how many days count as cold | Latency-sensitive applications feel the speed of the return |
| Secondary data (protection, regulatory retention) volumes | All | Suits archive volumes that are rarely read | Not recommended for VMware datastores, because data moves right after it is written. A full read during recovery comes from the cold tier and is slow. On FSx for ONTAP, All does not return data to SSD on a read. In this repository, a first scan of 20,000 small files in the capacity pool took about 550 seconds (three Auto volumes with retrieval policies default, never and on-read; not measured on All. The second scan, about 11 seconds, came from the cache and cannot be used to estimate recovery time. [Measurement note](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語)) |
| SAN data (FC, iSCSI) | A private object store | SAN timeouts are 60 to 120 seconds with no reconnect; reachability of a public cloud cannot be guaranteed, so a private cloud is recommended | Decide whether a public S3 target is acceptable if it becomes unreachable |

The source is the [FlexPod FabricPool description](https://docs.netapp.com/us-en/flexpod/hybrid-cloud/cloud-fabricpool_fabricpool.html) (read in full on 2026-12-26). The behaviors it lists:

- 1,024 blocks of 4 KB are packed into a 4 MB object; the size cannot be changed
- When a cold block is read and becomes hot, only the requested blocks return, not the whole object or file
- Random reads return; sequential reads such as an antivirus scan stay cold
- By default data moves only when the performance tier is more than 50% used; above 70% cold data is read directly without being written back (70% is the value before ONTAP 9.7; from 9.7 it is 90%, per TR-4598 as cited in [Tiering policy comparison](../../../ja/reference/comparison/tiering-policies.md) (日本語))
- Encryption is AES-256-GCM on the performance tier, and the path to the object store uses TLS 1.2

**These thresholds are ONTAP defaults.** FSx for ONTAP has its own SSD-usage thresholds ([Tiering policy comparison](../../../ja/reference/comparison/tiering-policies.md) (日本語)).

**Inactive data reporting (IDR) estimates the cold amount before anything moves.** It counts data cold at the default 31 days. The amount that actually moves depends on the volume's policy, so it does not always match IDR.

---

## New FSx for ONTAP users

| Situation | What the sources say | What to check |
|---|---|---|
| Large migration | Written data lands on SSD first and moves later. If writes outrun the move the migration stalls, and above 98% SSD use tiering stops. Cloud Write writes straight to the capacity pool | NFS only. The volume's tiering policy must be All, on version 9.14.1P5 or later. It cannot be a SnapMirror source or destination, and cannot be enabled on a volume with existing backups. Enable backups again after disabling it. SMB migrations still write to SSD. Inline deduplication and compression apply, but background deduplication and compression on SSD do not, so the efficiency examples below do not carry over |
| Sizing SSD | Size SSD small from the cold-to-hot ratio (80 to 20 as an example). Plan 1 GiB of SSD for metadata per 10 GiB placed in the capacity pool | Start with Snapshot-only if the ratio is unknown |
| High-efficiency workloads | File shares, backups, source repositories, media, EDA, big-data preprocessing, genomics. Examples of combined compression and deduplication: 65% for home directories, 70% for virtual machines, 65 to 70% for databases, 75% for EDA | These are examples, not measurements. Confirm in your own tests what the data efficiency features achieve on your data |
| Branch-office file share | A Multi-AZ FSx for ONTAP with FlexCache at the branches. The example estimate uses a 30 to 70 split of SSD and capacity pool, 256 MBps and 100 TB | The source says write-back caching starts to pay off when latency to the origin exceeds about 8 ms. ONTAP 9.15.1 or later is required |

Sources: [AWS Storage Blog: Cloud Write](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/), [AWS Storage Blog: sizing](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/), [AWS Storage Blog: branch-office file share](https://aws.amazon.com/blogs/storage/how-a-customer-reduced-storage-tco-by-28-with-amazon-fsx-for-netapp-ontap/) (all read in full on 2026-12-26).

**There is one anonymous manufacturing migration.** From a non-ONTAP source, over 300 TB took about two weeks because the migration kept pausing for tiering to finish; with Cloud Write it took about two days (85% shorter), the AWS blog says. No conditions (file count, network, procedure) are given, so the figure cannot be applied to your migration. For an ONTAP source, the same blog also describes SnapMirror into a destination volume set to All. **During a migration, watch SSD use in CloudWatch.** The sizing blog says tiering stops when SSD fills. The cause (inflow faster than tiering), the fixes and the migration patterns are in [When migrations to tiering All stall](../../../ja/playbooks/03-migrate/notes/tiering-all-migration-stalls-when-inflow-exceeds-tiering.md) (日本語).

**On FSx for ONTAP, volumes that use Tamperproof Snapshot or SnapLock can also tier to the capacity pool.** The AWS user guide says FSx for ONTAP supports tiering to the capacity pool on all SnapLock volumes, regardless of the SnapLock type ([How SnapLock works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html), checked 2026-12-30). A NetApp KB says on-premises ONTAP does not treat data tiered to an object store as tamper-proof, so it limits Tamperproof Snapshot to volumes that do not tier (tiering policy `none` and no tiered blocks). The same KB says FSx for ONTAP supports SnapLock Compliance and Tamperproof Snapshot because its ONTAP instance and object store are fully managed and not accessible ([NetApp KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)). WORM-protected data can therefore sit on the capacity pool tier at its lower storage price. The retention period cannot be shortened once set, so decide the value and the volumes before enabling it.

---

## Existing FSx for ONTAP users

- **Review the tiering policy of each volume.** The default differs by how the volume was created ([defaults by creation method](../../../ja/playbooks/06-optimize/notes/tiering-defaults-differ-by-creation-method.md) (日本語)). A volume left at Snapshot-only keeps active data on SSD. After a change, do not rely on the response of the Amazon FSx UpdateVolume API; read the volume's setting back from ONTAP. On a volume whose retrieval policy was on-read, ONTAP rejected a change of the tiering policy to all while UpdateVolume returned success. Judge a review by three things: SSD usage, the share moved to the capacity pool, and the latency of reading cold data. A Spoke, FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns, carries an operations tool (OPS3 Tiering Optimizer) that proposes policy and cooling-period changes. It was not run here.
- **Design for reading cold data.** Whether a read brings data back to SSD depends on the policy and the retrieval policy ([Tiering policy comparison](../../../ja/reference/comparison/tiering-policies.md) (日本語), [measurement note](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語)). When you measure read performance, remember that blocks left in the SSD tier after tiering are reused for reads ([tiering local cache](../../../ja/domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md) (日本語)).
- **Decide the Tamperproof Snapshot retention before enabling it.** On FSx for ONTAP, Tamperproof Snapshot works on volumes that tier ([NetApp KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)). The "not on FabricPool volumes" restriction in the ONTAP documentation applies to on-premises ONTAP. The lock cannot be released before it expires, so decide the retention period and the number of snapshots first.
- **Show the same volume to AWS services through S3 Access Points.** The data is used without copying to S3, but some operations are not supported ([S3 Access Points constraints](../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語)).
- **Move files to an archive class.** This is a separate mechanism, and the files can no longer be opened at the original path ([archive use cases](../../../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [tiering and archiving are ordered](../../domains/cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)). On the Tokyo test file system, from 2026-12-21 a server-side copy from an S3 Access Points source to a general purpose bucket (`CopyObject`, `UploadPartCopy`) returned 403 `AccessDenied`; the same setup worked up to 2026-12-08. The cause has not been identified and no public notice was found. Reading with `GetObject` on the client and writing with `PutObject` (multipart for large files) worked, with matching SHA-256. A design that relies on server-side copy should keep this path as a fallback.

---

## AWS services and SaaS

**With S3 Access Points attached to a volume, services that take S3 as their entry point can read and write the volume's files without a copy.** The user guide gives step-by-step guides for seven (read in full on 2026-12-26).

| Connection | How it is used (user guide) | Typical user |
|---|---|---|
| Amazon Athena | Query files on an NFS or SMB share with SQL through the AWS Glue Data Catalog | Data analyst |
| AWS Lambda | Process files serverlessly: thumbnails, text extraction, transcription | Application developer |
| AWS Glue | Transform with Apache Spark, Python shell or Ray and write results back to the same volume | Data engineer |
| Amazon Bedrock Knowledge Bases | Build RAG grounded in documents on the volume | Generative AI developer |
| Amazon EMR Serverless | Run PySpark and Spark SQL without a cluster | Data engineer |
| Amazon CloudFront | Deliver video from the volume as HLS | Media production |
| AWS Transfer Family | Expose the volume as an SFTP, FTPS or FTP endpoint to outside parties | Team exchanging files externally |

**Some settings of an access point cannot be changed later.** The network origin (whether it is limited to a VPC) is fixed at creation ([S3 Access Points constraints](../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語)). Check first that each connection can reach that origin. For example, the Athena tutorial assumes an access point with an internet network origin, because Athena reaches S3 from managed infrastructure outside your VPC; an access point with a VPC network origin denies Athena's requests ([Athena tutorial](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-query-data-with-athena.html), checked on 2026-12-26). For outward-facing connections (Transfer Family to outside parties, RAG grounding), decide the data classification and access rights first. Permission must be granted both on the AWS side (IAM and the access point policy) and on the file system side (the file system user). Design for the requester to be recorded through CloudTrail data events.

**AWS also names further connections in its announcement.** Amazon SageMaker training, Amazon Quick Suite knowledge bases, and third-party services that integrate with S3 ([AWS News Blog](https://aws.amazon.com/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/)). The announcement says they can connect; it gives no result for any individual third-party product.

**From containers (Amazon EKS), use the Trident CSI driver.** An AWS blog shows models trained on premises replicated by SnapMirror to FSx for ONTAP, with inference pods sharing one volume ([Hybrid ML inferencing](https://aws.amazon.com/blogs/storage/hybrid-ml-inferencing-on-amazon-eks-with-amazon-fsx-for-netapp-ontap-and-on-premises-netapp/)). Pod startup fell from 228 seconds on the first start to about 101 seconds afterwards in that blog's measurement. The saving comes from skipping the model download and CUDA kernel compilation; the remaining time is provisioning a GPU node (about 31 seconds) and loading the model into GPU memory (about 67 seconds). It is one configuration: a 1.5B model on g6.4xlarge. The blog does not say which tiering policy the model volume used. If the model sits on an All or Auto volume, the first read after it goes cold may be slow (not measured).

**One AWS Partner case exists.** A partner providing telecom SaaS shares one volume between a service on EKS that writes over NFS and Athena analytics through S3 Access Points. It removed the replica S3 bucket and reports a 20% smaller analytics footprint ([AWS Storage Blog](https://aws.amazon.com/blogs/storage/how-mycom-optimized-its-saas-data-fabric-with-amazon-s3-access-points-and-amazon-fsx-for-netapp-ontap/)). Its access point is limited to a VPC, and the reader (an AWS Glue crawler) goes through a VPC connection in the same subnet as the file system. The case blog does not say how Athena reads in that design; check it in your own design together with the Athena tutorial's assumption above. This is one case's design and is not generalized to multi-tenant designs.

> **Relation to tiering**: the sources I read do not describe the latency or billing of reading capacity-pool data through S3 Access Points. The Spokes I checked (FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns, FSx-for-ONTAP-Cyber-Resilience-Patterns) hold no record of this combination either. So I measured the latency once, on 2026-12-28, on a Tokyo file system created only for the test (first-generation Single-AZ, 128 MBps). With capacity pool reads confirmed by `CapacityPoolReadBytes`, a 64 KiB range `GetObject` averaged 114 ms (50 ms for the same data on SSD), and a 40 MiB `GetObject` averaged 72 MB/s (94 MB/s on SSD), over 20 objects each ([test conditions](../../../ja/domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md#新しいファイルシステムでの測定) (日本語)). Billing is not measured; the reason is in "[Not measured](#not-measured)". <!-- spoke-checked: aws-service -->

### Using data stored on EFS with AI and analytics services

**Amazon EFS has no feature that lets the S3 API read and write the files in a file system, as S3 Access Points do for FSx for ONTAP.** This is the scope searched on 2026-12-28: the EFS user guide, the Amazon Bedrock Knowledge Bases list of data sources ([Create a managed knowledge base](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-create.html)) and AWS What's New. An EFS "access point" is an entry point for mounting over NFS, not an S3 API endpoint. Four approaches are available.

| Approach | What it gives | Considerations |
|---|---|---|
| Read from services that can mount EFS | AWS Lambda, Amazon ECS, Amazon EKS, Amazon SageMaker training jobs ([FileSystemDataSource](https://docs.aws.amazon.com/sagemaker/latest/APIReference/API_FileSystemDataSource.html)), Amazon Bedrock AgentCore Runtime (mounts an EFS access point you specify; [What's New](https://aws.amazon.com/about-aws/whats-new/2026/05/amazon-bedrock-agentcore-runtime/)) | Services that enter through S3 (Athena, the S3 data source of Bedrock Knowledge Bases and others) cannot read it |
| Copy to an S3 bucket with AWS DataSync | Usable by services that enter through S3 ([transferring from EFS to S3 with DataSync](https://repost.aws/knowledge-center/datasync-transfer-efs-s3)) | The data lives in two places: storage for the copy, DataSync charges, a delay before changes appear, and permissions managed twice |
| Move the source of truth to S3 and use it as files through Amazon S3 Files | The same data through the S3 API and as files. S3 Files is built on EFS technology and mounts an S3 bucket as a file system ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/)) | A data migration. Time before file writes appear in S3, and S3 Files charges ([S3 Files and S3 Access Points compared](../../../ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) (日本語)) |
| Ingest with a Bedrock Knowledge Bases custom connector | Puts EFS documents into a knowledge base directly through the API | You build the ingestion and track file changes yourself |

If you want the same files over NFS (or SMB) and the S3 API without keeping two copies, another approach is to move the data to FSx for ONTAP and attach S3 Access Points. That takes migration work and the monthly minimum of FSx for ONTAP (1,024 GiB of SSD and throughput capacity). The choice depends on how many services read through the S3 API, whether a copy delay is acceptable, and whether the data can be moved.

---

## Measured values in this repository

Values measured once or twice in the Tokyo Region, tier `verified`. EFS was Regional, Elastic, NFSv4.1. FSx for ONTAP was Single-AZ first generation, 128 MBps, ONTAP 9.19.1P4D3, retrieval policy default. Quote one row only together with this environment. Rows measure different things (time to the first byte, time to read 64 KiB), so do not compare numbers across rows.

| Decision | Measured value | Note |
|---|---|---|
| Time for EFS to move data to IA and Archive | About 24 hours after the write (AFTER_1_DAY; unchanged at 23 h 49 min, moved at 24 h 4 min) | [EFS measurement](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語) |
| First read of a cold EFS file (Tokyo, Regional, Elastic, one run) | 77.6 to 119.2 ms to the first byte (about 3 ms from Standard) | Same note |
| With return-on-first-access | Reading 1 MiB of a 256 MiB file returned the whole file (about 268 MB) to Standard | Same note |
| Share moved to the capacity pool with All on FSx for ONTAP | 72.7% right after the write, then 96.3% (the Auto control stayed 100% on SSD) | [FSx for ONTAP measurement](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語) |
| Reading a cold 64 KiB on FSx for ONTAP (Single-AZ first generation, 128 MBps, Auto, default retrieval policy) | 80 to 86 ms (two runs); 2.4 to 4.8 ms when re-read after dropping the cache | Same note |

Each row above comes from a different measurement. The repository holds five sets of tiering read measurements, and the client and the read pattern differ from set to set. Values for EFS IA and Archive, the FSx for ONTAP capacity pool and S3 Standard read with the same data, the same client type and the same seven read patterns, and which sets can be set side by side, are in [the same-seven-reads comparison](../../../ja/domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md) (日本語). In that comparison the order changed from one read pattern to another.

- Reading 8 MiB from the middle of a 52.8 MB CSV: 155.7 to 158.3 ms on EFS IA and Archive, 281.1 ms on S3 Standard, 810.2 ms on FSx for ONTAP
- Reading 500 small documents one by one: per file, 22.4 ms on FSx for ONTAP, 37.8 ms on S3 Standard, 42.9 to 44.5 ms on EFS IA and Archive

---

## How to choose

Fix the read pattern first, and the options narrow as follows.

1. **Cold data is read in part from the same file** (large files, part of an archived document): on FSx for ONTAP with the retrieval policy at default and the Auto policy, only the part read returned in the measured range (one configuration, two runs). EFS with return-on-first-access returned the whole file. Measure once on your own data in either case.
2. **Small files dominate**: EFS IA and Archive treat files under 128 KiB as 128 KiB, so the saving is smaller. The measurement is in the [EFS measurement](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語).
3. **SSD may run out during a migration**: check the Cloud Write conditions of FSx for ONTAP (NFS, All, 9.14.1P5 or later).
4. **You want S3-entry services to use the same data**: FSx for ONTAP does it with S3 Access Points. To read EFS data through the S3 API you need a copy to S3 (DataSync, for example, whose scheduled runs are at most hourly). S3 Files works the other way round: it keeps the S3 bucket as the source and reads it as files. Sources and measured values are in the freshness section of [Choosing between EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md). The freshness difference is in [Choosing between EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md).
5. **Moving SAN data to a public object store**: decide first whether an outage is acceptable.
6. **When FSx for ONTAP is not needed**: if NFSv4 Linux clients are enough, ONTAP features (SnapMirror, FlexClone, ONTAP snapshots) are not used and most data is cold, Amazon EFS costs less. In the estimate in [Tiering and cost](file-storage-tiering-and-cost.md), EFS was lower when 20% or less of the data was read often (at 20%, about $1,372 against about $1,467) and FSx for ONTAP was lower at 50% or more (at 50%, about $2,472 for FSx for ONTAP and about $2,908 for EFS). The assumptions are 10 TiB, Tokyo, Multi-AZ prices (EFS Regional), the frequently read part read in full four times a month, and placeholder read and write volumes. The latency measurements used Single-AZ first generation, a different configuration from this estimate.

**Every option has constraints.** FSx for ONTAP needs the minimum SSD allocation (1,024 GiB), the retrieval policy and the SSD-usage thresholds in the design. EFS lets the return setting (return on first access or not) move both monthly cost and latency, and bills files under 128 KiB as 128 KiB.

---

## Not measured

<!-- spoke-checked: performance -->
The Spokes that hold performance measurements cover other combinations (for example S3 Files throughput in S3-Burst-on-ONTAP-Files); none of them covers tiered data read through S3 Access Points.

| Item | Reason | Condition to verify | Procedure |
|---|---|---|---|
| The billing of reading capacity-pool data through S3 Access Points, and its correspondence to capacity-pool read operations | Technically hard | Billing detail per file system and volume, with time. Today's billing is daily and account-wide | In a dedicated account, run only one kind of read per day and compare Cost Explorer usage with CloudWatch operation counts |
| Encryption of EFS IA and Archive and of the FSx for ONTAP capacity pool | Out of scope | This document covers tiering behavior; a separate document comparing encryption | Read the encryption pages of each service's user guide |
| Reproducing the savings and migration times of the cases above | Out of scope | The same scale and conditions (file count, network) as the cases | Measure migration time and savings under the conditions in the case blogs |
| Results per AWS Partner or SaaS product | Products outside the scope | An environment and permission to try each product | Follow each product's documentation with the access point alias as the source |
| Latency and cost of tiering on-premises ONTAP to S3 | Out of scope | This document supports the FSx for ONTAP and EFS decision; an on-premises ONTAP system and a network path | Point FabricPool at S3 and record cold reads and the bill |
| The FabricPool thresholds (50%, and 90% from ONTAP 9.7) on FSx for ONTAP | Time | A dedicated file system whose SSD usage can be moved around 50% and 90% | Change the usage and read the tiering and read-back amounts in CloudWatch. FSx for ONTAP values are in [Tiering policy comparison](../../../ja/reference/comparison/tiering-policies.md) (日本語) |

---

## Sources read

| Source | Used for | Read |
|---|---|---|
| [ONTAP FabricPool concept](https://docs.netapp.com/us-en/ontap/concepts/fabricpool-concept.html) | Block-level behavior, files and LUNs | 2026-12-26 (full) |
| [FlexPod FabricPool](https://docs.netapp.com/us-en/flexpod/hybrid-cloud/cloud-fabricpool_fabricpool.html) | Uses per policy, 4 MB objects, 50% and 70% (before ONTAP 9.7) thresholds, SAN caution, encryption | 2026-12-26 (full) |
| [EFS: Managing storage lifecycle](https://docs.aws.amazon.com/efs/latest/ug/lifecycle-management-efs.html) | Uses of IA and Archive, return setting, writes to IA and Archive files | 2026-12-26 (full) |
| [AWS Storage Blog: Cloud Write](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/) | Migration case, Cloud Write conditions | 2026-12-26 (full) |
| [AWS Storage Blog: sizing](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) | Cold share estimate, SSD allowance, efficiency by workload | 2026-12-26 (full) |
| [AWS Storage Blog: branch-office file share](https://aws.amazon.com/blogs/storage/how-a-customer-reduced-storage-tco-by-28-with-amazon-fsx-for-netapp-ontap/) | FlexCache and a 30 to 70 estimate | 2026-12-26 (full) |
| [S3 Access Points with AWS services](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html) | Seven connections | 2026-12-26 (full) |
| [AWS News Blog: integration with S3](https://aws.amazon.com/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/) | Announced connections | 2026-12-26 (full) |
| [AWS Storage Blog: Hybrid ML inferencing](https://aws.amazon.com/blogs/storage/hybrid-ml-inferencing-on-amazon-eks-with-amazon-fsx-for-netapp-ontap-and-on-premises-netapp/) | EKS, Trident and SnapMirror design and measurement | 2026-12-26 (full) |
| [AWS Storage Blog: an AWS Partner's SaaS case](https://aws.amazon.com/blogs/storage/how-mycom-optimized-its-saas-data-fabric-with-amazon-s3-access-points-and-amazon-fsx-for-netapp-ontap/) | Partner case | 2026-12-26 (full) |

---

## As of

Information as of 2026-12-26. **Features and version conditions change.** Check the current version of each source before using it in a design.

---

## Related documents

- [Comparison matrices](../../../ja/reference/comparison/README.md): hub of this directory
- [Tiering policy comparison](../../../ja/reference/comparison/tiering-policies.md) (日本語)
- [Tiering and cost on EFS, FSx for ONTAP, and FSx for Windows](file-storage-tiering-and-cost.md)
- [Choosing between EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md)
- [Industry resource map](../../../ja/reference/industry-resource-map.md) (日本語)
- [Workload entry map](../workload-entry-map.md)
- [Evidence policy](../../evidence-policy.md)

---

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/reference/comparison/tiering-use-cases-and-integrations.md) | [English](tiering-use-cases-and-integrations.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
