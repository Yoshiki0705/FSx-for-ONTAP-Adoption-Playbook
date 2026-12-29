---
title: Choosing between Amazon EFS and FSx for ONTAP — when protocols do not decide, data freshness, recovery points, and billing units do
lifecycle: [assess, design, build, operate]
domains: [cost, data-protection, data-utilization, performance]
evidence: documented
source: https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/
lang: en
---
# Choosing between Amazon EFS and FSx for ONTAP

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

---

## Conclusion

**When NFSv4 Linux clients are all you need, both Amazon EFS and Amazon FSx for NetApp ONTAP (FSx for ONTAP below) are valid choices.** What protocols and operating systems decide is covered in [Comparing file storage options](../../../ja/reference/comparison/file-storage-options.md) (日本語). This document covers the six axes that remain after that.

| Axis | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Data freshness | Readers that mount the file system see no replication delay. Reading through the S3 API needs a copy to S3, and a scheduled DataSync run is at most once an hour | The same volume is read directly through S3 Access Points, so there is no replication delay. Measured time from a write to the first read through the opposite path is p50 44 ms or less in all four directions |
| Recovery point and recovery | AWS Backup runs at most once an hour, and the EFS replication RPO is 15 minutes. Restored data lands in a recovery directory, not in the original location | Users can restore their own files from snapshots. SnapMirror can run every 5 minutes, and AWS Backup at most once an hour |
| Tamper resistance | Isolate backups with an AWS Backup vault | Besides vaults, you can use volume-level Tamperproof Snapshot and SnapLock, and ARP. Tamperproof Snapshot and SnapLock are settings that cannot be undone |
| Connection scope | Mount from other VPCs, including VPCs in other accounts, and replicate to EFS in another account. There is no replication with ONTAP | The same connections, plus SnapMirror and FlexCache with ONTAP on premises and in other AWS accounts. FlexCache with Google Cloud NetApp Volumes ONTAP mode was measured in both directions in this repository ([Connection scope](#connection-scope)) |
| Read latency | Standard took about 3 ms to the first byte, and IA and Archive took 77.6 to 119.2 ms (Tokyo, one run) | A 64 KiB read took 1.8 ms on SSD (`None`) and 28.5 ms on the capacity pool (`All`), per read. Across the same seven read patterns, `None` took 0.25 to 0.76 times as long as EFS Standard ([Read latency](#read-latency)) |
| Billing unit and tiering | Billed by what you use (stored data and read/write volume). There is no minimum size | Billed by what you provision (SSD, throughput, IOPS). Cold data moves to the capacity pool, and reads from it are billed per request |

**Neither option is better in every case.** In the same-conditions estimate, EFS costs less when the stored volume is small and reads and writes are few, and the gap to the fixed cost of FSx for ONTAP narrows as read volume grows ([Monthly cost estimate](#monthly-cost-estimate)). When your requirements sit on the freshness and recovery side, apply the checklist in [How to choose](#how-to-choose) from the top.

> **Classification**: `documented`. It is based on AWS public documentation and the Price List API as read on 2026-12-25. Values marked "measured" are quoted from other notes in this repository, measured in the Tokyo Region; this document measures nothing new. Monthly amounts are derived from unit prices and are not billed amounts.
>
> **No measured recovery time is included.** To state an RTO, you need to measure how long a restore takes.

---

## Decision rules

**This document is about choosing between two AWS services.** Like the AWS blog [How to choose an AWS file storage service](https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/) (Japanese), it narrows the options from requirements. A person or an AI agent reaches the same result with these steps.

1. Mark each requirement R1 to R5 below as "needed", "not needed" or "unknown"
2. If any is "needed", that row's verdict is the result. Write the matching IDs in the result
3. If all are "not needed", measure cost (C1) and read latency (C2) with your own data volume and read pattern, and decide
4. If any is "unknown", do not give a result. Write the unknown IDs and the requirement to confirm

| ID | Requirement | Amazon EFS | FSx for ONTAP | Verdict when needed |
|---|---|---|---|---|
| R1 | Clients that use NFSv3, SMB, iSCSI, Windows, or macOS | Not available (NFSv4 Linux only) | Available | FSx for ONTAP |
| R2 | The same data through files and the S3 API within seconds, without a copy in between | A copy to S3 is needed (DataSync runs at most hourly) | S3 Access Points read the same volume directly | FSx for ONTAP |
| R3 | A link to existing ONTAP (on premises, ONTAP in other clouds such as Google Cloud NetApp Volumes ONTAP mode, FSx for ONTAP in another AWS account or VPC) with SnapMirror or FlexCache | Not possible (data moves by copy) | Possible (documentation and measurements per cloud are in [Connection scope](#connection-scope)) | FSx for ONTAP |
| R4 | Tamperproof Snapshot, SnapLock, or ARP | Not available (vault isolation and lock only) | Available (settings that cannot be undone) | FSx for ONTAP |
| R5 | Users restore files from snapshots themselves, or the recovery point interval is under 15 minutes | Restores land in a recovery directory, and the replication RPO is 15 minutes | Restore from snapshots, and SnapMirror runs at most every 5 minutes | FSx for ONTAP |
| C1 | Small stored volume, few reads and writes, irregular use | Billed by what you use, with no minimum | The provisioned amount is a fixed cost | Measure and decide ([Monthly cost estimate](#monthly-cost-estimate)) |
| C2 | A short per-read time budget, or repeated reads of parts of cold data | The seven read patterns on Standard took 1.3 to 4.0 times as long as FSx for ONTAP `None` | `None` is short, and some `All` reads took more than a second | Measure and decide ([Read latency](#read-latency)) |

Only when none of R1 to R5 applies do the two services not split on requirements. What remains is C1 and C2. **Neither is better in every case.** R1 to R5 are decided because EFS has no such feature.

---

## Where the criteria come from and what was added

**The criteria used by official comparisons and selection articles cluster around workload type, protocol and OS, performance tuning, and the pricing model.** Data freshness for AI and analytics, restore granularity, and the billing differences of tiering lie outside them. The criteria were taken from these sources (all read in full on 2026-12-25).

| Source | Criteria it uses | How this document uses it |
|---|---|---|
| [AWS product comparison (EFS and FSx for ONTAP)](https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/) | Workloads it suits, key features, pricing model (pay per stored GB versus per provisioned GB), free tier | The pricing model became the "billing unit" axis |
| [How to choose an AWS file storage service (AWS blog, published 2023, Japanese)](https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/) | Protocol, client OS, performance tuning such as `nconnect`, small-file latency from spreading data across AZs, use from Lambda and Fargate, Regions, a PoC with realistic data | Protocol and performance are left to the existing comparison; compute integration and small files went into "Easily overlooked criteria" |
| [Well-Architected SAP Lens 14.3](https://docs.aws.amazon.com/wellarchitected/latest/sap-lens/best-practice-14-3.html) | Access patterns (many small files, parallel writes, write/read ratio), snapshots, clones, replication | Access patterns became an item in the selection checklist |
| [Planning storage for AI datasets (external explainer)](https://www.cloudspress.com/how-to-plan-storage-for-large-ai-datasets-and-video-archives/) | Access frequency, update behavior, RPO and RTO, retention, restore tests, total cost in three situations: normal operation, large restore, reprocessing | Used only to confirm the criteria; no numbers were taken |
| AWS service documentation (EFS, AWS Backup, DataSync, FSx for ONTAP) | Recovery mechanisms, tiering, pricing, limits | Every number comes from here |

**This document adds three criteria.** No single source brought them together when read side by side.

1. Data freshness (from a write until it can be read through the path you need)
2. Restore granularity, and where restored data lands
3. The unit that decides tiering, and what reading cold data costs

The external explainer also recommends modeling restore time, transfer capacity, retrieval cost, and recovery objectives before choosing a storage destination, and estimating total cost in three situations: normal operation, a large restore, and a full reprocessing run. A tier that is cheapest in a normal month can become the most expensive in a month that reads everything. The monthly estimate in this document reflects that idea.

---

## Criteria overview

| # | Criterion | What it decides | Section |
|---|---|---|---|
| 1 | Protocol and OS | Whether you need NFSv3, SMB, iSCSI, or Windows narrows the options | [Existing comparison](../../../ja/reference/comparison/file-storage-options.md) (日本語) |
| 2 | Data freshness | Time until written data can be read through the S3 API or an analytics platform | [Data freshness](#data-freshness) |
| 3 | Connection points to AI and analytics services | Bedrock Knowledge Bases, agents outside a VPC, Glue | [Connection points to AI and analytics services](#connection-points-to-ai-and-analytics-services) |
| 4 | Recovery points and recovery time | Capture interval, restore granularity, where restored data lands | [Recovery points and recovery time](#recovery-points-and-recovery-time) |
| 5 | Tamper resistance and access control | Vaults, Tamperproof Snapshot and SnapLock, permission models | [Tamper resistance and access control](#tamper-resistance-and-access-control) |
| 6 | Cost structure and tiering | Billing units, minimum size, tiering differences, break-even by access pattern | [Cost structure and tiering](#cost-structure-and-tiering) |
| 7 | Shape of performance and read latency | Per-client limits, `nconnect`, time per read on each tier | [Existing comparison](../../../ja/reference/comparison/file-storage-options.md) (日本語), [Read latency](#read-latency) |
| 8 | Connection scope | Links to other VPCs, accounts, on-premises, and ONTAP in other clouds | [Connection scope](#connection-scope) |
| 9 | Easily overlooked criteria | Small files, Regions, change detection, exit paths | [Easily overlooked criteria](#easily-overlooked-criteria) |

---

## Data freshness

**The time from a write to a read through the path you need changes by orders of magnitude depending on whether a copy sits in between.** The table lists the time until a reader can see a write, by path.

| Path | From write to readable | Classification and source |
|---|---|---|
| Another client reads a mounted EFS file system | No copy or sync is involved, so there is no replication delay. The effect of the client attribute cache is not measured here | Follows from the structure |
| Copy EFS files to S3 with DataSync | A scheduled run is at most once an hour. A schedule shorter than 1 hour cannot be set | `documented`. [DataSync task scheduling](https://docs.aws.amazon.com/datasync/latest/userguide/task-scheduling.html) |
| Replicate EFS to another file system | After the initial sync, the RPO is 15 minutes for most file systems. With frequent changes and either more than 100 million files or files over 100 GB, it can take longer | `documented`. [EFS replication](https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html) |
| Read an S3 bucket as files through S3 Files, with the bucket as the source of truth | Write to S3, read as a file: p50 1,533 ms. Write as a file, read from S3: p50 63,769 ms, which includes a 60-second wait for writes to stop before the export to S3 | Measured (2026-09-01, Tokyo, n=30) and the [S3 Files synchronization specification](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html). No maximum propagation time is documented |
| Read an FSx for ONTAP volume through S3 Access Points | Write as a file, read through the S3 API: p50 44 ms. Write through the S3 API, read over NFS: p50 3 ms. All four directions are p50 44 ms or less. No copy is involved; the same volume is read | Measured (2026-08-09, Tokyo, n=30, NFSv3, `actimeo=0`, 64 B). [Four-direction measurements](../../../ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md) (日本語) |
| Replicate FSx for ONTAP to another file system with SnapMirror | The transfer schedule can be as short as 5 minutes | `documented`. [SnapMirror scheduling](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html) |
| Server-side copy of FSx for ONTAP files to an S3 bucket | 0.07 to 0.35 seconds for a 64 B file (21 runs). A 1 GiB copy from a bucket to a volume took 11.6 to 19.8 seconds | Measured (2026-11-30, Tokyo). [Bridging with server-side copy](../../../ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) (日本語) |

**Two cautions apply to the measured values.** First, with a default NFSv3 mount, a client that looked up a directory before it existed does not see that directory for about 28 to 30 seconds (measured on FSx for ONTAP; the NFS client cache is the suspected cause). The same mechanism can affect reads of EFS over NFS, but EFS was not measured. Second, p50 and p90 are measured quantiles, not guarantees.

**Neither option can rely on S3 event notifications to start processing on a change.** The FSx for ONTAP S3 Access Points compatibility table lists `GetBucketNotificationConfiguration` as an [unsupported operation](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html). The repository [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) holds a record of trying ONTAP FPolicy under this constraint (`docs/aws-feature-requests/native-s3ap-notifications-evidence.md`, 2026-08-26, ONTAP 9.18.1P3D1). FPolicy detected writes made over NFS and SMB and did not detect operations made through S3 Access Points. Changes to data written through S3 Access Points are therefore picked up by periodic listing. For EFS, an AWS re:Post answer says there is no EventBridge notification for file creation or modification (the answer is three years old and not confirmed in the official documentation).

**Decide freshness by who is waiting.** The speed you need differs between writing through the S3 API and reading as files, and the reverse. First check whether a path where files are written and an S3 API job picks them up sits on the critical path of your processing.

---

## Connection points to AI and analytics services

The difference in connection points shows up as **whether the data is copied elsewhere or read where it is**.

| Target | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Amazon Bedrock Knowledge Bases | EFS is not in the data source list (Amazon S3, Confluence, SharePoint, Salesforce, web crawler, custom). Copy to S3 with DataSync, or send through a custom data source | Not in the list either, but an [official AWS tutorial](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html) uses an S3 Access Point alias as an S3 data source. It assumes the network origin is Internet |
| Agent runtimes without a VPC | Mount through the `efsAccessPoint` setting of AgentCore Runtime | There is no mount setting; read through S3 Access Points (network origin Internet) with an SDK. Measured (2026-12-04, `us-east-1`, one run) |
| Tabular analytics (Glue, Athena) | Copy to S3, then define a Glue table | A Glue table whose location is an S3 Access Point alias was readable. Lake Formation authorization and S3 Access Grants could not target an Access Point. Measured (2026-12-04, one run) |
| Use from compute | The AWS blog lists use from Lambda and Fargate as an EFS characteristic | The same article lists iSCSI and the ONTAP feature set, besides NFS and SMB. It does not cover mounting directly from Lambda or Fargate |
| Narrowing by user or application | EFS access points enforce a user identity and a root directory, combined with IAM policies | The Access Point policy accepted the agent identity as a condition. Measured (2026-12-04). ONTAP-side permissions apply separately |

**In the EFS, DataSync, and Bedrock Knowledge Bases documentation read on 2026-12-25, no mechanism for reading EFS files directly through the S3 API was found.** DataSync supports transfers between EFS and S3. S3 Files is a separate mechanism that shows an S3 bucket, as the source of truth, as files; it does not export files stored on EFS to S3. Capabilities are added over time, so check the latest What's New before using this in a design.

Details are in [Choosing access paths for AI](../../../ja/reference/comparison/finops-for-ai-access-paths.md) (日本語), [Paths by which agents outside a VPC read data](../../../ja/domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) (日本語), and [S3 Access Points constraints](../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語). FSx for ONTAP S3 Access Points have constraints such as a 50 GiB upload limit and no support for Object Versioning, Object Lock, Object Lifecycle, or conditional writes ([compatibility table](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)).

---

## Recovery points and recovery time

The recovery procedure and its duration change with **capture interval, restore granularity, and where restored data lands**.

| Item | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Shortest capture interval | AWS Backup snapshot backups run at most once an hour. Point-in-time recovery is not supported. The EFS replication RPO is 15 minutes | Snapshots follow a policy you set. The default policy keeps up to 6 hourly, 2 daily, and 2 weekly snapshots. SnapMirror can run every 5 minutes and AWS Backup at most once an hour. Point-in-time recovery is not supported |
| Protection in place by default | A file system created in the console is backed up automatically by AWS Backup by default (daily, 35-day retention). One created with the CLI or API has this on by default only for One Zone | Every volume gets the `default` snapshot policy. ARP was disabled on new volumes on ONTAP 9.19.1P4, first generation (measured) |
| File and directory restore | AWS Backup item-level restore by path. Wildcards are not supported, and paths are case sensitive | Users restore on their own. Linux and macOS copy from the `.snapshot` directory; Windows uses "Previous Versions" |
| Prerequisite for restore | The default backup vault access policy also denies starting a restore (`backup:StartRestoreJob`). Edit the policy before the first restore | Restoring from a volume backup needs a destination file system and SVM ([Comparing data protection methods](../../../ja/reference/comparison/data-protection-methods.md), 日本語) |
| Where restored data lands | Not in the original location. It appears under `aws-backup-restore_<datetime>` at the root, and you move it back by hand. Overwriting restores are not supported | Users choose where to copy from a snapshot. A volume backup is restored to a new volume |
| Restore speed (documented guideline) | 1,500 files per second or 200 MBps, whichever is slower. Lower for large files or directories | Copying files from a snapshot is ordinary client I/O. No dedicated guideline is documented |
| Consistency during capture | Changes during a backup can cause duplicated, skewed, or missing data. Pausing applications or backing up in quiet periods is recommended | A snapshot is a point-in-time image of a volume. Design application consistency separately |
| Item count limits | Item-level restore in the console is described as up to 10 items in the body and up to 5 items in the steps and API description, on the same page | 1,023 snapshots and 4,091 backups per volume |
| Effect on capacity | AWS Backup storage is billed | Changed data in snapshots consumes SSD capacity. Snapshots are not included in volume backups |

**A worked example for estimating recovery time.** These are derived by dividing by the EFS documented guideline (200 MBps, 1,500 files per second); they are not measurements.

| What is restored | Calculation | Result |
|---|---|---|
| 1 TiB (few files) | 1,048,576 MiB ÷ 200 (treating MBps as MiB/s) | About 5,243 seconds (about 87 minutes) |
| 10 million files | 10,000,000 ÷ 1,500 files/s | About 6,667 seconds (about 1.9 hours) |

The documentation says the slower rate governs, so for 1 TiB in 10 million files, the file-count side gives a floor of about 1.9 hours. Restored data lands in a recovery directory, so the time to move it back to the original location is not included. The time to revert a whole volume from an FSx for ONTAP snapshot is not measured here.

**Having snapshots is not the same as being able to recover.** A snapshot lives in the same volume and does not protect against loss of the volume or the file system ([Snapshots are not a recovery plan](../../domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md)). The protection scope of FSx for ONTAP backups, replication, and snapshots is in [Comparing data protection methods](../../../ja/reference/comparison/data-protection-methods.md) (日本語).

---

## Connection scope

**Across VPCs, accounts, and clouds, the difference comes down to whether you can connect to ONTAP.** The table reflects AWS and vendor documentation read on 2026-12-29.

| Setup | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Use from a client in another VPC | Connect with VPC peering or Transit Gateway. VPCs in other accounts also work ([EFS tutorial](https://docs.aws.amazon.com/efs/latest/ug/efs-different-vpc.html)) | Clients in other VPCs, including other accounts and Regions, can use it. For Multi-AZ, NFS, SMB, and management access from outside the deployment VPC needs Transit Gateway. Single-AZ does not ([client access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html)) |
| Replicate to another AWS account | EFS replication supports other accounts. You must specify an IAM role ([EFS replication](https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html)). The RPO is 15 minutes | SnapMirror. Both sides create a cluster peer, and in another account the other administrator creates the matching peer. The console's Replicate volume works only within the same account and Region. The interval is at least 5 minutes ([SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)) |
| Replicate or cache with FSx for ONTAP in another VPC | EFS replicates only between EFS file systems | SnapMirror and FlexCache work between networks linked by VPC peering, Transit Gateway, Direct Connect, or Site-to-Site VPN. Every inter-cluster LIF must reach every other, and the security groups must allow the traffic ([cluster peer](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-cluster-peers.html)). SnapMirror and FlexCache do not need Transit Gateway ([client access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html)) |
| On-premises ONTAP | There is no replication with ONTAP. Move data by copy, for example with DataSync | SnapMirror works in both directions. FlexCache has three configurations: on-premises origin with an FSx for ONTAP cache, FSx for ONTAP origin with an on-premises cache, and FSx for ONTAP to FSx for ONTAP ([FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-flexcache.html)) |
| ONTAP-based services in other clouds | Same as above | See the notes below |

**Combinations with ONTAP-based services in other clouds differ by service and mode.**

- AWS documentation names another FSx for ONTAP file system and on-premises ONTAP as SnapMirror peers. The FlexCache configurations are the three above. A 2022 [AWS Storage Blog](https://aws.amazon.com/blogs/storage/caching-data-using-amazon-fsx-for-netapp-ontap/) also lists Cloud Volumes ONTAP as an origin
- In Google Cloud NetApp Volumes ONTAP mode (Flex Unified), a storage pool corresponds to an ONTAP cluster, and you create and manage volumes, snapshots and replication with the ONTAP REST API ([ONTAP-mode overview](https://docs.cloud.google.com/netapp/volumes/docs/ontap/overview)). After a cluster peer and an SVM peer, SnapMirror and FlexCache run, and SnapMirror is listed from any ONTAP source to ONTAP mode and from ONTAP mode to any ONTAP destination ([Peer clusters and SVMs](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms), checked 2026-12-29)
- This repository created a cluster peer and an SVM peer (allowing both SnapMirror and FlexCache) between FSx for ONTAP and Google Cloud NetApp Volumes ONTAP mode, and measured FlexCache in both directions (FSx for ONTAP as origin, and Google Cloud NetApp Volumes as origin). It also created a SnapMirror relationship from FSx for ONTAP to Google Cloud NetApp Volumes once and, after a Break, resynchronized it in the reverse direction (FlexCache 2026-12-17 to 19, SnapMirror 2026-09-29 to 10-06, Tokyo and asia-northeast1, HA VPN; [GCP and FSx for ONTAP peering and replication](../gcp-to-fsx-ontap-peering-and-replication-open-items.md))
- The Standard, Premium, and Extreme service levels of Google Cloud NetApp Volumes receive SnapMirror from ONTAP-based systems through [external replication](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview) and [volume migration](https://docs.cloud.google.com/netapp/volumes/docs/migrate/ontap/overview). They are allow-listed GA
- The Azure NetApp Files [migration assistant](https://learn.microsoft.com/en-us/azure/azure-netapp-files/migrate-volumes) accepts on-premises ONTAP and Cloud Volumes ONTAP (ONTAP 9.14.1 or later) as the source. Snapshot locking must be turned off on the source volumes, so a volume that uses Tamperproof Snapshot cannot be a source as it is. The Azure documentation does not name FSx for ONTAP. That does not mean it cannot be used. The condition to confirm is that, on one volume, the inter-cluster LIFs of FSx for ONTAP and Azure NetApp Files reach each other over Direct Connect or Site-to-Site VPN and the cluster peer reaches Available

---

## Tamper resistance and access control

**Both can separate the backup location from production with the same tools.** Beyond that, the tools differ.

| Topic | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Backup isolation | Supports AWS Backup logically air-gapped vaults and cross-Region and cross-account copies (AWS Backup feature table, 2026-12-25) | Same |
| Preventing deletion of recovery points | The default backup vault access policy denies deleting recovery points. Editing the policy allows deletion | Besides logically air-gapped vaults, there are volume-level Tamperproof Snapshot and SnapLock (differences in the table below). Retention periods cannot be undone, so human approval comes first |
| Ransomware detection | AWS Backup malware protection (Amazon GuardDuty integration) does not cover EFS (the feature table says "No"; scan targets are EC2, EBS, S3) | AWS Backup malware protection does not cover it either. ONTAP ARP is enabled per volume instead. It was disabled on new first-generation volumes and had to be turned on (measured) |
| Permission model | POSIX permissions. The EFS quotas page lists ACLs, Kerberos, and mandatory locking as unsupported. Narrow the entry point with IAM policies and access points | Both NFS and SMB permission models are available. See [Comparing ways to restrict access](../../../ja/reference/comparison/access-restriction-options.md) (日本語) |

**Tamperproof Snapshot and SnapLock differ in what they protect and in whether an administrator can still delete.**

| Mechanism | What it protects | Deletion by an administrator before expiry | Notes |
|---|---|---|---|
| Tamperproof Snapshot (snapshot locking) | Snapshots | Not even an ONTAP administrator can delete. It works on volumes that are not SnapLock volumes | It is less indelible than SnapLock Compliance ([NetApp technical report](https://docs.netapp.com/us-en/ontap-technical-reports/ransomware-solutions/ransomware-snaplock-tamperproof-snapshots.html)). The AWS API has no parameter for it |
| SnapLock Compliance | Files in the volume | Cannot be deleted, even if an administrator tries to re-initialize the array (same report) | No privileged delete. Legal hold is available |
| SnapLock Enterprise | Files in the volume | An authorized administrator can delete with privileged delete | Meant for testing before Compliance |

EFS has no equivalent. What you can use with EFS is vault isolation and vault lock in AWS Backup ([SnapLock and layered ransomware readiness](../../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語)).

**A read-only replica is not isolation from tampering.** Both EFS replication and SnapMirror are continuously updated copies; a file deleted at the source disappears from the latest state at the destination on the next transfer. Keep a mechanism that retains generations, such as a backup vault or snapshots at the destination.

**Do not enable settings that cannot be undone in the momentum of choosing storage.** FSx for ONTAP Tamperproof Snapshot and SnapLock, and AWS Backup vault lock, make data undeletable until the retention period ends. Before setting them, decide the retention value, the scope affected, and whether any early reversal exists, and get approval ([SnapLock and layered ransomware readiness](../../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語); [Choosing an AWS Backup logically air-gapped vault](../../../ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md) (日本語)).

---

## Cost structure and tiering

Read cost in three parts: billing units, the shape of the monthly amount, and how tiering works. Unit prices are Tokyo Region on-demand prices, and the estimate is derived.

**Amazon FSx for Windows File Server has no tiering and is not in the two-service tables of this section.** For the monthly shape against FSx for Windows over SMB, and how it moves with the cold share, see [Tiering and cost on Amazon EFS, FSx for ONTAP, and FSx for Windows](file-storage-tiering-and-cost.md).

### How the billing units differ

**EFS bills by what you use; FSx for ONTAP bills by what you provision.** Unit prices are the on-demand prices returned by the AWS Price List API for the Tokyo Region (`ap-northeast-1`), excluding tax. The EFS data was published on 2026-12-10 (effective 2026-11-01) and the FSx for ONTAP data on 2026-12-22 (effective 2026-12-01).

| Item | Amazon EFS (Regional) | FSx for ONTAP (Multi-AZ) |
|---|---|---|
| Primary storage | Standard $0.36 / GB-month | SSD $0.300 / GB-month (provisioned amount) |
| Cold storage | IA $0.02 (the Elastic throughput item), Archive $0.01 / GB-month. The Price List API has another IA item at $0.0272, which appears to be for the legacy throughput modes | Capacity pool $0.0476 / GB-month (amount used) |
| Reading cold data | IA reads and writes $0.012 / GB; Archive access $0.036 / GB | Capacity pool reads $0.00037 and writes $0.0047 per 1,000 requests |
| Throughput | Elastic reads $0.04 / GB, writes $0.07 / GB. Provisioned $7.20 / MiBps-month | You provision $1.511 / MBps-month (first generation) or $3.148 / MBps-month (second generation) |
| IOPS | Included in the throughput charge | By default 3,072 IOPS per TiB of SSD; provisioning above that is $0.0408 / IOPS-month |
| Minimum size | None | 1,024 GiB of SSD plus throughput of 128 MBps (first generation) or 384 MBps (second generation) |
| Minimum monthly amount (derived) | $0 (empty) | About $501 (first generation), about $1,516 (second generation) |
| Backup | AWS Backup pricing (stored and restored amount) | $0.050 / GB-month (ONTAP backup storage) |

**EFS IA and Archive bill files under 128 KiB as 128 KiB.** File metadata (2 KiB per file) always stays in Standard, and IA and Archive access is metered in 128 KiB increments ([metering](https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html)). For data with many small files, stored volume ends up larger than expected even when the IA unit price is low.

For FSx for ONTAP Single-AZ, SSD is $0.150 and the capacity pool is $0.0238 / GB-month. For EFS One Zone, Standard is $0.192 / GB-month.

### Monthly cost estimate

**This is a derived monthly amount for storing the same 10 TiB (10,240 GiB), built from the unit prices.** It is not a billed amount; it shows how the billing shapes differ.

- Assumptions: Tokyo, Multi-AZ (Regional for EFS), the prices above. The read and write volumes are unsourced placeholders. 20% of the data (2 TiB) is read often: all of it is read 4 times a month (8,192 GB), and 2 TiB (2,048 GB) is written per month. The cold 80% is not read
- Not included: data transfer, backup and snapshot capacity, request charges to the FSx for ONTAP capacity pool, savings from deduplication and compression, EFS metering rounding
- FSx for ONTAP SSD holds the stored data plus file metadata (3% of the data) at 80% utilization or less ([Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html))
- No equal-performance assumption is made. 128 MBps (first generation) and 384 MBps (second generation) are each generation's minimum throughput

| Configuration | EFS | FSx for ONTAP (first generation / second generation) |
|---|---|---|
| A. Keep everything where it can be read quickly | Standard 10,240 GiB at $3,686 + reads and writes $471 = about $4,157 | SSD of 13,184 GiB at $3,955 + throughput $193 / $1,209 = about $4,149 / $5,164 |
| B. Put the cold 80% on a cheaper tier | Standard 2,048 GiB and IA 8,192 GiB (Elastic) at $901 + reads and writes $471 = about $1,372 | SSD 2,944 GiB at $883 + capacity pool 8,192 GiB at $390 + throughput $193 / $1,209 = about $1,467 / $2,482 |
| A (One Zone / Single-AZ) | Standard 10,240 GiB at $1,966 + reads and writes $471 = about $2,437 | SSD of 13,184 GiB at $1,978 + throughput $116 / $773 = about $2,094 / $2,751 |
| B (One Zone / Single-AZ) | Standard 2,048 GiB and One Zone-IA 8,192 GiB at $512 + reads and writes $471 = about $983 | SSD 2,944 GiB at $442 + capacity pool 8,192 GiB at $195 + throughput $116 / $773 = about $753 / $1,410 |

**Two things can be read from the table.** First, in configuration B on Multi-AZ, EFS is about $95 lower than first-generation FSx for ONTAP, and above about 3.4 TiB of writes a month FSx for ONTAP is lower. On Single-AZ, FSx for ONTAP is about $230 lower. Second, EFS read and write charges scale with volume, while FSx for ONTAP throughput is set by what you provision. For configuration A, the monthly read volume at which the EFS total exceeds FSx for ONTAP when only reads grow is as follows.

| Compared against | Calculation | Monthly read volume |
|---|---|---|
| First generation (128 MBps) | ($4,149 − $3,686 − $143) ÷ $0.04 / GB | About 7,970 GB (about 7.8 TiB) |
| Second generation (384 MBps) | ($5,164 − $3,686 − $143) ÷ $0.04 / GB | About 33,360 GB (about 32.6 TiB) |

$143 is the charge for 2 TiB of writes a month. On One Zone and Single-AZ, EFS in configuration A already exceeds first generation with no reads (about $2,109 against about $2,094), and exceeds second generation (384 MBps, about $2,751) at about 16,030 GB (about 15.7 TiB) read a month. The amounts were not rounded before dividing, so the results differ slightly from the formula. The calculation assumes the same reads can be served at 128 MBps or 384 MBps, which was not measured. It also leaves out the savings when compression and deduplication shrink the stored volume. Substitute your own efficiency ratio and access pattern into the same formula.

**This estimate covers a normal month only.** A reprocessing month that reads all cold data and a month with a large restore need separate estimates. For example, reading all 8,192 GiB of cold data once adds, on EFS IA, 8,192 GB × $0.012 in access charges plus 8,192 GB × $0.04 of Elastic reads (about $426). The FSx for ONTAP capacity pool bills by request count. If data is reprocessed often, reconsider placing it on a cold tier.

### How the tiering mechanisms differ

**EFS moves cold data per file; FSx for ONTAP moves it per block.** The criteria and the way data comes back when read also differ.

| Aspect | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Unit moved | File, judged by the time it was last accessed in Standard | Data block, decided by the volume tiering policy (`Auto`, `Snapshot Only`, `All`, `None`) |
| Default cooling period | 30 days to IA, 90 days to Archive (configurable) | 31 days (configurable from 2 to 183). Data moves 24 to 48 hours after the cooling period ends |
| Scope of the setting | Lifecycle policy for the whole file system | Per volume |
| What happens on read | By default data does not return. You can choose "return to Standard on first access" | With `Auto`, random reads return data to SSD while sequential reads (such as an antivirus scan) leave it cold. With `All`, reads do not bring it back. A cloud retrieval policy can override this |
| Conditions to start | None | At SSD utilization of 50% or less, `Auto` and `Snapshot Only` do not move data; only `All` does. At 90% or more, returning data to SSD stops, and at 98% or more tiering stops |
| Metadata | Always in Standard | Always on SSD |
| Billing for reading the cold tier | Per amount of data retrieved (GB) | Per request count |
| Cold tier response | Tens of milliseconds to first byte | Tens of milliseconds |
| Relation to backups | Backs up all data regardless of class. A restore puts everything back in Standard | The documentation says volume backups transfer faster for data kept on SSD |

**Tiering does not always lower cost.** If a job regularly scans all cold data (generating AI embeddings, re-indexing), EFS charges by the amount retrieved, and FSx for ONTAP adds request charges and the time and cost of moving data back to SSD. For FSx for ONTAP tiering policies, see [Comparing tiering policies](../../../ja/reference/comparison/tiering-policies.md) (日本語). For the difference between provisioned and consumed billing, see [Billing splits into "provisioned" and "consumed"](../../domains/cost/notes/provisioned-versus-consumed.md).

### Tiering effect by access pattern

**How data is read changes both the cost and the wait of tiering.** EFS handles cold data per file and FSx for ONTAP per block, so behavior differs when a large file is read in part, repeatedly.

**What the documentation says.**

| Aspect | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Response when cold data is read | IA and Archive return the first byte in tens of milliseconds. In the Tokyo measurement, a read with no return took 77.6 to 119.2 ms to the first byte, and no wait for the whole file appeared ([measurement](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語)) | The capacity pool responds in tens of milliseconds. With `Auto`, only the blocks read at random are written back to SSD |
| Billing for what is read | IA and Archive access is metered in 128 KiB increments. By default the file stays in IA or Archive after it is read | Billed by the number of read requests. Once blocks are back on SSD, they are read from the provisioned SSD capacity |
| Second and later reads | By default, every read gets the IA response (tens of milliseconds) and an IA access charge | With `Auto`, the returned blocks respond at SSD speed. They cool again after the cooling period (31 days by default) |
| Full sequential scan (for example, generating embeddings) | Charged IA access plus Elastic read fees for the amount read | With `Auto`, blocks read sequentially stay cold and do not occupy SSD. Requests are still billed |
| Frequently updated data | A write to a file in IA goes to Standard first and becomes eligible for tiering after 24 hours. Archive has a 90-day minimum storage duration | NetApp's documentation advises against `All` on read/write volumes with normal client traffic, because updates fragment objects and lower read performance |

**Reading a cold file did not wait for the whole file when return was off.** In the Tokyo measurement (one run each), the first byte from IA and Archive took 77.6 to 119.2 ms (about 3 ms from Standard), a 24 MB PowerPoint file took 473 to 474 ms in full, and a 256 MiB file took 1,632 to 1,852 ms. With "transition into Standard on first access", reading only 1 MiB of a 256 MiB file returned the whole file to Standard (+268.4 MB), so the unit that returns is the file, not the block. Extracting one 2 MiB member from a zip also returned the whole 209.7 MB zip. The documentation describes that setting as intended for workloads with many small files that need the lowest latency. For a workload that reads part of a large file, one read moves the whole file to Standard, adding the access charge for the move and the Standard storage price ([EFS measurement](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語), [FSx for ONTAP measurement](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語)).

**Break-even points derived from unit prices (derived values).** They show how many times a month you must read all of the cold data before moving it up a tier is cheaper. For EFS, Elastic throughput and Tokyo prices were used (Standard $0.36, IA $0.02, Archive $0.01 per GB-month; IA reads $0.012, Archive reads $0.036, Elastic reads $0.04 per GB).

| Compared | Formula | Full reads per month |
|---|---|---|
| EFS Standard and IA | ($0.36 − $0.02) ÷ $0.012 | About 28 (when all data is read almost daily) |
| EFS IA and Archive | ($0.02 − $0.01) ÷ ($0.036 − $0.012) | About 0.4 (Archive when data is read less than once in 2 to 3 months) |
| FSx for ONTAP SSD and capacity pool (each read request is 4 KiB) | ($0.375 − $0.0476) ÷ $0.097 / GiB | About 3.4 |
| Same (64 KiB) | ($0.375 − $0.0476) ÷ $0.00606 / GiB | About 54 |
| Same (1 MiB) | ($0.375 − $0.0476) ÷ $0.00038 / GiB | About 864 |

**The FSx for ONTAP rows change by two orders of magnitude with the assumed data size per request.** I found no statement of the size of one request in the AWS documentation. In CloudWatch for the `All` measurement of the [VDI test](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語) (2026-12-25, Tokyo, first generation Multi-AZ, 256 MBps), one read request was about 8 KiB for 8 KiB random reads and about 130 KiB for 1 MiB sequential reads (assuming billed requests equal the CloudWatch operation counts; not checked against a bill). The SSD price is $0.300 ÷ 0.8 = $0.375 / GiB because utilization of 80% or less is recommended. With `Auto`, blocks that return to SSD are not billed per request on later reads, so read the counts in the table as counts of first reads. The EFS rows exclude the throughput and latency difference (Standard in under a millisecond, IA in tens of milliseconds).

**Three things follow.**

1. On price alone, EFS IA is cheaper than Standard unless all of the data is read almost every day. What decides it is whether tens of milliseconds of response is acceptable.
2. For the FSx for ONTAP capacity pool, when each read is small, the per-read charge can exceed the storage price difference. For large sequential reads, the charge is small.
3. For a workload that repeatedly reads part of a large file, FSx for ONTAP `Auto` can keep only the range read on SSD, because blocks return individually. On EFS, either the file stays in IA with an access charge on every read, or the first-access setting moves the whole file to Standard.

**Tuning levers.**

| Lever | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Time until data goes cold | 30 days to IA and 90 days to Archive by default, configurable | Cooling period of 31 days (2 to 183), set per volume |
| How data returns | Does not return by default. Can return to Standard on first access | `Auto` (returns on random reads), `All` (does not return), cloud retrieval policy (`default`, `never`, `on-read`, `promote`). `promote` cannot be set with `Auto`; it applies to `none` or `snapshot-only` (ONTAP rejected it with `Auto` on 2026-12-25) |
| Treatment of sequential reads | No distinction documented | Stays cold under `Auto` |
| Constraints | Archive requires Elastic throughput, and with Archive you cannot go back to Bursting or Provisioned. Archive has a 90-day minimum storage duration | `Auto` does not move data at SSD utilization of 50% or less, and returning data to SSD stops at 90% or more |

The effect of tuning depends on how the data is read. Check the read pattern (whole file or part, sequential or random, cycle) in your actual access logs before setting the cooling period and the return behavior.

---

## Read latency

**The order of the tiers changes with the read pattern, both between the untiered tiers and between the cold tiers.** These values come from one Tokyo configuration, the same data and the same client, with seven read patterns (one EC2 t3.micro. EFS is Regional with Elastic throughput. FSx for ONTAP is first generation, Single-AZ, 128 MBps. Untiered tiers are the median of three runs, and cold tiers are one run each). The unit is ms, and each value is the total for one read pattern.

| Read pattern | EFS Standard | FSx for ONTAP `None` | EFS IA | FSx for ONTAP `All` | S3 Standard |
|---|---|---|---|---|---|
| Seek 4 places in each of 3 videos | 205.8 | 50.9 | 1,227.8 | 1,748.9 | 1,528.2 |
| 8 MiB from the middle of a CSV | 35.5 | 27.0 | 155.7 | 810.2 | 281.1 |
| Read 10 Office documents in full | 183.5 | 59.9 | 1,406.5 | 679.3 | 1,136.6 |
| 500 small documents | 1,259.3 | 538.0 | 22,246.4 | 11,210.1 | 18,889.1 |

The source is the [comparison of the same seven read patterns](../../../ja/domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md) (日本語). The table shows 4 of the 7 rows. In the other 3 rows, `None` was also shorter than EFS Standard.

- Untiered tiers: in all seven read patterns, FSx for ONTAP `None` took less time than EFS Standard (0.25 to 0.76 times; EFS Standard had patterns where the third run was lower). The gap is a reason to choose only when the application's time budget is below the EFS Standard value
- Cold tiers: the order changed by pattern. The 8 MiB read took 155.7 ms on EFS IA, shorter than 810.2 ms on FSx for ONTAP `All` and 797.7 ms on `Auto` (retrieval policy default). For 500 small documents, `All` took 11,210.1 ms and `Auto` took 1,635.8 ms, both shorter than 22,246.4 ms on EFS IA. I think the `Auto` values include blocks returned to SSD by the previous read (one run; [measurement note](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語))
- Latency does not decide the choice in some cases. If milliseconds per read are enough, or cold data is read only a few times a quarter, the question is whether tens of ms on EFS IA is acceptable

Values change with the configuration (client size, throughput setting, AZ layout). Pick the row closest to your application's read pattern and measure it again the same way.

---

## Easily overlooked criteria

| Criterion | What happens | Where to check |
|---|---|---|
| Minimum size and where billing starts | EFS billing starts at practically zero when empty. FSx for ONTAP adds the provisioned SSD and throughput to the monthly amount as soon as it is created | [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html), the billing unit table above |
| Many small files | EFS writes across AZs, so latency for small files and metadata writes can increase. IA and Archive bill files under 128 KiB as 128 KiB. The Well-Architected SAP Lens also says network file systems may be unsuitable for many small files, highly parallel writes, or a high write/read ratio | A PoC with data close to production (the AWS blog also recommends one) |
| Regions and generations | An AWS blog published in 2023 says FSx for ONTAP is not available in the Osaka Region. The [performance page](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) as of 2026-12-25 lists first generation in Osaka, and first and second generation in Tokyo | The publication date of a comparison article and the current Region table |
| Cross-AZ traffic | For EFS, access to a mount target in another AZ incurs the EC2 data transfer rate of $0.01 / GB in each direction. Cross-AZ billing for FSx for ONTAP was not investigated in this document | [EFS pricing](https://aws.amazon.com/efs/pricing/) |
| Synchronous replication | FSx for ONTAP SnapMirror is asynchronous only; synchronous replication, including StrictSync, is not supported. EFS replication is also a method that reflects changes only up to the last sync time at the destination, with an RPO of 15 minutes | The freshness table above |
| Exit paths | Getting data out of EFS means copying, for example with DataSync. FSx for ONTAP supports copying and also supports replication with an on-premises ONTAP cluster through SnapMirror | [SnapMirror documentation](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html), [DataSync supported locations](https://docs.aws.amazon.com/datasync/latest/userguide/working-with-locations.html) |
| Operational visibility | EFS is watched through CloudWatch metrics such as `StorageBytes`, `TimeSinceLastSync`, `MeteredIOBytes`, and `PercentIOLimit`; FSx for ONTAP through metrics such as `SnapMirrorLagTime` | [EFS metrics](https://docs.aws.amazon.com/efs/latest/ug/efs-metrics.html), [Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html) |

---

## How to choose

**If any of R1 to R5 ([Decision rules](#decision-rules)) is needed, EFS is not an option.** If none applies, measure only the two rows for cost and read latency (rows 6 and 9) with your own data volume and read pattern.

Apply the table from the top. **Each row lists the constraints of both sides.**

| # | Check | When Amazon EFS fits (its constraint) | When FSx for ONTAP fits (its constraint) |
|---|---|---|---|
| 1 | Protocol and OS | NFSv4 Linux clients are enough (NFSv3, SMB, and Windows are not available) | You need NFSv3, SMB, iSCSI, Windows, or macOS (you operate the ONTAP management layer) |
| 2 | Freshness for readers on the S3 API side | A delay of minutes to hours is fine on the S3 side (you build and run the copy path to S3; DataSync is at most hourly) | You want the same data in files and through the S3 API within seconds (some S3 Access Points features are unsupported) |
| 3 | Connection to AI and analytics services | Agents outside a VPC mount and read (Bedrock Knowledge Bases goes through S3 or a custom source) | Read the original volume directly through an S3 Access Point alias (Lake Formation authorization is not available) |
| 4 | Recovery point interval and granularity | Capture by the hour or by the day is enough (restored data lands in a recovery directory) | You need replication in minutes, or file restores by users (snapshots use SSD capacity) |
| 5 | Protection against tampering | Isolation with an AWS Backup vault is enough | You also want Tamperproof Snapshot, SnapLock, or ARP (the settings that cannot be undone need approval) |
| 6 | Shape of cost | Small stored volume, few reads and writes, irregular use (usage charges add up as reads grow) | Large stored volume, much cold data, many reads, efficiency gains apply (the provisioned amount is a fixed cost) |
| 7 | Scope of operations | You want to stay within what AWS manages, or use it from Lambda or Fargate | You can operate SVMs, volumes, tiering, and snapshot policies |
| 8 | Existing assets | No ONTAP assets | You connect to on-premises ONTAP, FSx for ONTAP in another AWS account or VPC, or ONTAP-based services in other clouds (SnapMirror, FlexCache; documentation for other clouds is limited, see [Connection scope](#connection-scope)) |
| 9 | Read latency | A per-read budget of up to tens of ms is fine, and cold data is read rarely (in the seven measured read patterns, FSx for ONTAP `None` was faster even than EFS Standard) | You need short times even on the untiered tier, or you repeatedly read parts of cold data (some `All` reads took more than a second, and the provisioned SSD is a fixed cost) |

The diagram shows the same order of decisions. Its content is the same as the table above.

```mermaid
flowchart TD
    A[Protocol and OS] -->|NFSv3 SMB iSCSI Windows needed| F[FSx for ONTAP]
    A -->|NFSv4 Linux only| B[Freshness on the S3 side]
    B -->|Seconds, shared with S3 API| F
    B -->|Minutes to hours is fine| C[Recovery and tamper resistance]
    C -->|Minute-level replication, file restore, Tamperproof Snapshot, SnapLock| F
    C -->|Vault isolation is enough| L[Read latency]
    L -->|Short times needed even untiered| F
    L -->|Tens of ms is acceptable| D[Shape of cost]
    D -->|Small volume, few reads and writes, irregular| E[Amazon EFS]
    D -->|Large volume, much cold data| F
```

---

## Public cases that evaluated a setup using EFS

**In the search on 2026-12-29, one public case described how a setup using EFS was evaluated for FSx for ONTAP, with the evaluation criteria.** I searched AWS, NetApp, the pages of companies that publish cases, and general blogs, and read the full text. The number of documents found does not represent how many organizations actually evaluated the two.

| Case | What it says about EFS | Evaluation criteria | Published conclusion |
|---|---|---|---|
| [MYCOM OSI (AWS Partner Network blog, 2023)](https://aws.amazon.com/blogs/apn/how-mycom-osi-optimized-saas-storage-with-amazon-fsx-for-netapp-ontap/) | A SaaS on EKS used EFS extensively. As stored data grew, the team evaluated managed NFS alternatives that avoid implementing data efficiency in the application | Performance (throughput and IOPS set separately), deduplication and compression, two tiers, recovery from snapshots, and NFS use across AZs (EFS One Zone mounts only from the same AZ, and multiple AZs need Standard at a higher cost) | It offers both EFS and FSx for ONTAP, and chooses per tenant by data volume and availability requirements. Benchmarks and a compression ratio are published, but the baseline configuration is not stated |
| [PayPay Card (AWS case study, Japanese)](https://aws.amazon.com/jp/solutions/case-studies/paypay-card-case-study/) | EFS does not appear | It says responsiveness was considered for the file sharing service | Adopted FSx for ONTAP (in a mainframe migration). It does not say whether EFS was compared |

**The MYCOM OSI case does not conclude against EFS either.** What it shows is that, for telco data whose volume keeps growing, the evaluation criteria were performance, data efficiency, tiers, recovery, and use across AZs. These overlap with rows 6 and 9 of this document. The PayPay Card case does not say EFS was compared, so it is not treated as an example of choosing again after EFS. When no comparison result is public, first check the conditions at the top of "How to choose" (rows 1, 2, 4, 5, and 8), then measure rows 6 and 9 with your own data.

---

## Order of checks from selection to operation

| Stage | What to check | Amazon EFS | FSx for ONTAP |
|---|---|---|---|
| Selection | Apply requirements to the 9 items above. Run a PoC with realistic data | Measure small-file counts and read/write volume | Measure throughput capacity and SSD utilization |
| Implementation | Decide how data leaves | The path to S3 (DataSync interval), a custom data source | S3 Access Points policy, whether Internet origin is needed, NFS client attribute cache |
| Build | Confirm the protection defaults | AWS Backup automatic backups (turn them on yourself when created with the CLI or API), lifecycle policy, throughput mode | Snapshot policy, enabling ARP, tiering policy and cooling period, SnapMirror interval |
| Operation | Monitor and rehearse | `TimeSinceLastSync`, `StorageBytes`, restore rehearsal (down to moving data back from the recovery directory) | `SnapMirrorLagTime`, SSD utilization at 80% or less, snapshot capacity, restore rehearsal |

---

## What was not measured

| Not measured | Reason |
|---|---|
| Actual duration of an EFS restore with AWS Backup | Cost (needs a billed test environment and a large dataset) |
| Duration of one DataSync run from EFS to S3 | Time |
| Duration of reverting a whole FSx for ONTAP volume from a snapshot | Out of scope (this document organizes public documentation) |
| Visibility delay from the NFS attribute cache on EFS | Out of scope |
| Reconciling the monthly estimate with actual bills | Cost |
| Real behavior of putting EFS into Bedrock Knowledge Bases through a custom data source | Out of scope |
| Cross-AZ traffic charges for FSx for ONTAP Multi-AZ | Time |
| EFS billed amounts (access charges and tiering charges), and whether FSx for ONTAP billed requests match the CloudWatch operation counts | Time (billing takes days to appear) |
| Comparison of file access auditing | Time (the relevant AWS page could not be retrieved as body text on 2026-12-25) |

---

## Common misconceptions

| Misconception | Reality |
|---|---|
| Files on EFS are automatically reflected in S3 | EFS itself does not reflect to S3. S3 Files is a separate mechanism with the bucket as the source of truth. Getting data from EFS to S3 means copying, for example with DataSync, whose schedule is at most hourly |
| With a backup, you can restore straight to the original location | An EFS restore with AWS Backup lands in a recovery directory, and you move it back by hand |
| Moving data to IA or Archive always makes it cheaper | IA and Archive bill reads and bill files under 128 KiB as 128 KiB. FSx for ONTAP `Auto` does not move data while SSD utilization is 50% or less |
| Snapshots cover ransomware too | A snapshot lives in the same volume. It does not protect against loss of the volume or compromise of administrative credentials. ARP may be disabled on new volumes |
| EFS, with no minimum size, is always cheaper than FSx for ONTAP | Only when stored volume is small and reads and writes are few. As read volume grows, EFS usage charges add up |
| Running DataSync hourly keeps S3 nearly current | The shortest interval is the interval between run starts. The time to finish a transfer varies with data volume and file count |

---

## Primary sources consulted

All were read on 2026-12-25.

| Source | URL | What it was used for |
|---|---|---|
| AWS: Amazon EFS and Amazon FSx for NetApp ONTAP comparison | <https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/> | Comparison criteria, pricing model |
| AWS blog: How to choose an AWS file storage service (Japanese) | <https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/> | Selection criteria, the PoC recommendation |
| AWS Partner Network blog: MYCOM OSI SaaS storage (read on 2026-12-29) | <https://aws.amazon.com/blogs/apn/how-mycom-osi-optimized-saas-storage-with-amazon-fsx-for-netapp-ontap/> | Evaluation criteria for a setup that used EFS |
| AWS case study: PayPay Card (Japanese, read on 2026-12-29) | <https://aws.amazon.com/jp/solutions/case-studies/paypay-card-case-study/> | FSx for ONTAP chosen for file sharing for responsiveness |
| AWS Well-Architected SAP Lens 14.3 | <https://docs.aws.amazon.com/wellarchitected/latest/sap-lens/best-practice-14-3.html> | Access patterns |
| AWS: EFS lifecycle management | <https://docs.aws.amazon.com/efs/latest/ug/lifecycle-management-efs.html> | How tiering works |
| AWS: EFS metering | <https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html> | The 128 KiB minimum charge |
| AWS: EFS replication | <https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html> | The 15-minute RPO |
| AWS: Backing up EFS file systems | <https://docs.aws.amazon.com/efs/latest/ug/awsbackup.html> | Default backups, restore guideline |
| AWS: EFS performance | <https://docs.aws.amazon.com/efs/latest/ug/performance.html> | Throughput modes, IA response |
| AWS: EFS access points | <https://docs.aws.amazon.com/efs/latest/ug/efs-access-points.html> | Access control |
| AWS: EFS quotas | <https://docs.aws.amazon.com/efs/latest/ug/limits.html> | Unsupported NFS features (ACLs, Kerberos, mandatory locking), `nconnect` |
| AWS: EFS pricing | <https://aws.amazon.com/efs/pricing/> | Billing components, cross-AZ traffic |
| External explainer: planning storage for AI datasets | <https://www.cloudspress.com/how-to-plan-storage-for-large-ai-datasets-and-video-archives/> | Confirming criteria (no numbers used) |
| AWS Backup: Restoring an EFS file system | <https://docs.aws.amazon.com/aws-backup/latest/devguide/restoring-efs.html> | Item-level restore, recovery directory |
| AWS Backup: Backup plan options and configuration | <https://docs.aws.amazon.com/aws-backup/latest/devguide/plan-options-and-configuration.md> | Hourly minimum, malware scan targets |
| AWS Backup: Feature availability | <https://docs.aws.amazon.com/aws-backup/latest/devguide/backup-feature-availability.html> | Point-in-time recovery, air-gapped vault, malware protection |
| AWS DataSync: Task scheduling | <https://docs.aws.amazon.com/datasync/latest/userguide/task-scheduling.html> | The hourly minimum |
| AWS DataSync: Supported locations | <https://docs.aws.amazon.com/datasync/latest/userguide/working-with-locations.html> | Transfers among EFS, S3, and FSx for ONTAP |
| AWS: S3 Files synchronization | <https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html> | The 60-second wait, S3 as source of truth |
| AWS: Bedrock Knowledge Bases data sources | <https://docs.aws.amazon.com/bedrock/latest/userguide/data-source-connectors.html> | The data source list |
| AWS re:Post: EFS and EventBridge | <https://repost.aws/questions/QUxhRcSK0WREOHEMTu_Qo2RQ/efs-integration-with-eventbridge> | Whether change notifications exist (not official documentation) |
| AWS: FSx for ONTAP quotas | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html> | Minimum size, snapshot limits |
| AWS: FSx for ONTAP performance | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html> | Generations and Regions, throughput |
| AWS: FSx for ONTAP snapshots | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html> | Default policy, capacity impact |
| AWS: Restoring files from snapshots | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/user-restore-all-clients.html> | User-driven restore |
| NetApp: ONTAP FabricPool volume tiering policies | <https://docs.netapp.com/us-en/ontap/fabricpool/tiering-policies-concept.html> | Random versus sequential reads, caution on `All` |
| AWS: Features of Amazon EFS | <https://docs.aws.amazon.com/efs/latest/ug/features.html> | Storage class comparison, minimum charge, minimum duration |
| AWS: FSx for ONTAP volume storage capacity | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html> | Tiering policies, cooling period, thresholds |
| AWS: Replicating with SnapMirror | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html> | The 5-minute minimum, no synchronous mode |
| AWS: S3 Access Points compatibility | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html> | Supported operations and constraints |
| AWS Price List API (AmazonEFS, AmazonFSx) | Tokyo, on demand | Unit prices |

---

## As-of date

This reflects information as of 2026-12-25. **Capabilities and prices change.** Check the current version of each source before using this in a design. The EFS prices are from the version published on 2026-12-10 and the FSx for ONTAP prices from the version published on 2026-12-22.

**Comparisons like this go out of date against reality.** An AWS blog published in 2023 says FSx for ONTAP is not available in the Osaka Region, while the AWS page as of 2026-12-25 lists first generation in Osaka.

---

## Related documents

- [Comparison matrices](../../../ja/reference/comparison/README.md) (日本語): the hub of this directory
- [Comparing file storage options](../../../ja/reference/comparison/file-storage-options.md) (日本語): protocols, the location of the source of truth, performance limits
- [File storage selection decision tree](../../../ja/reference/decision-trees/file-storage-selection.md) (日本語): narrowing by protocol and existing assets
- [When FSx for ONTAP fits and when it does not](../../../ja/reference/fsx-ontap-fit-conditions.md) (日本語)
- [Comparing data protection methods](../../../ja/reference/comparison/data-protection-methods.md) (日本語): what snapshots, backups, and SnapMirror each cover
- [Comparing tiering policies](../../../ja/reference/comparison/tiering-policies.md) (日本語)
- [Tiering and cost on Amazon EFS, FSx for ONTAP, and FSx for Windows](file-storage-tiering-and-cost.md): whether tiering exists and how the monthly cost moves, including FSx for Windows
- [Choosing access paths for AI](../../../ja/reference/comparison/finops-for-ai-access-paths.md) (日本語)
- [How long until a write is visible on the other side](../../../ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md) (日本語)
- [Bridging S3 Files buckets and FSx for ONTAP volumes with server-side copy](../../../ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) (日本語)
- [Paths by which agents outside a VPC read data](../../../ja/domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) (日本語)
- [Snapshots are not a recovery plan](../../domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md)
- [Billing splits into "provisioned" and "consumed"](../../domains/cost/notes/provisioned-versus-consumed.md)
- [Evidence policy](../../evidence-policy.md)

---

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/reference/comparison/efs-and-fsx-for-ontap-selection.md) | [English](efs-and-fsx-for-ontap-selection.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
