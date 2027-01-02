---
title: A scenario map for FSx for ONTAP in VDI on AWS — what each vendor documents as FSLogix storage, and which ONTAP features answer which VDI problem
lifecycle: [assess, design]
domains: [client-access, data-protection, security-governance, cost]
evidence: documented
source: vendor documentation
lang: en
---
# A scenario map for FSx for ONTAP in VDI on AWS

[🏠 Repository home](../README.md) | [Reference](../../ja/reference/README.md)

---

## Conclusion

- Microsoft, Google Cloud and NetApp documentation list ONTAP-based services (Azure NetApp Files, Google Cloud NetApp Volumes) as storage for FSLogix profiles. The FSLogix material from AWS covers only Amazon FSx for Windows File Server (FSx for Windows below).
- Neither AWS nor NetApp documents FSLogix profiles on Amazon FSx for NetApp ONTAP (FSx for ONTAP below). The validation in this repository measures how that configuration behaves during failures and under I/O.
- ONTAP features answer six VDI problems: sign-in I/O, availability during a failover, the storage cost of unused profiles, recovery from changes made by ransomware or AI agents, replication to another Region, and migration from on-premises. The same share's files can also be read by AI and analytics services through S3 Access Points.
- Using continuously available (CA) shares for FSLogix is documented for Azure NetApp Files and Google Cloud NetApp Volumes, but not for ONTAP or FSx for ONTAP. Check each vendor's documentation before adopting it.
- When an AI agent rewrites many files with valid credentials, Autonomous Ransomware Protection (ARP) is not guaranteed to stop it. Recovery relies on a snapshot taken before the change and on restore points that an administrator's credentials cannot delete.

> **Tier**: `documented`. This page indexes vendor documentation read on 2026-12-30 and this repository's validation records. A row on this map does not mean the combination was confirmed on FSx for ONTAP; read the "evidence" column of each row and the tier of the linked page.

---

## Scope of this page

**Who it is for**: people designing VDI on AWS (Amazon WorkSpaces, Amazon WorkSpaces Applications, RDS on EC2, Citrix, Omnissa Horizon) who must decide where profiles and file shares live, and people who have combined ONTAP with VDI on-premises or on Azure and want to know whether the same approach works on AWS.

**What you get**: what each vendor documents as FSLogix storage, which ONTAP feature answers which VDI problem, where the AWS evidence is, and the constraints to compare when choosing.

**Not covered** (and why):

- Comparing VDI services with each other, such as Amazon WorkSpaces and Azure Virtual Desktop (out of scope; this page is about where the storage goes)
- Organisation names from published cases (this repository's rule; only industry, scale and use are given)
- Claims from sponsored or reseller articles (not primary sources)
- New measurements (this page is an index; measurements are in the linked validation records)

---

## What each vendor documents as FSLogix storage

The FSLogix documentation says containers can be stored on any share that supports SMB, and also says that FSLogix gives no storage design guidance ([FSLogix container storage options](https://learn.microsoft.com/en-us/fslogix/concepts-container-storage-options), [FSLogix prerequisites](https://learn.microsoft.com/en-us/fslogix/overview-prerequisites)). How to choose the storage is left to each cloud's and each storage vendor's documentation.

| Published by | Storage it lists | Recommendation or conditions | Statement on CA shares | Source |
|---|---|---|---|---|
| Microsoft (Azure Virtual Desktop) | Azure Files, Azure NetApp Files, Storage Spaces Direct | Recommends Azure Files for most users. The use case for Azure NetApp Files is "general purpose to enterprise scale" | None | [Storage FSLogix profile container](https://learn.microsoft.com/en-us/azure/virtual-desktop/store-fslogix-profile) |
| Microsoft (FSLogix) | SMB shares; also Azure page blobs with Cloud Cache | Its table gives Azure NetApp Files the use case "ultra performance or migration from NetApp on-premises". With standard containers FSLogix provides no resiliency itself and relies on the storage provider | None | [Container storage options](https://learn.microsoft.com/en-us/fslogix/concepts-container-storage-options), [Container high availability](https://learn.microsoft.com/en-us/fslogix/concepts-container-high-availability) |
| Microsoft (Azure NetApp Files how-to) | Azure NetApp Files SMB volumes | Keep concurrent profiles on one regular volume to 3,000. Kerberos is required | Recommends enabling CA | [Configure profile containers with Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp) |
| Google Cloud | Google Cloud NetApp Volumes SMB shares | Can host profile sharing for virtual desktops | CA shares are supported only for FSLogix profiles and SQL Server | [Use cases](https://docs.cloud.google.com/netapp/volumes/docs/discover/use-cases), [Application resilience](https://docs.cloud.google.com/netapp/volumes/docs/plan-and-prepare/application-resilience) |
| NetApp (ONTAP) | In an Omnissa Horizon design, FlexGroup for profile shares, FlexCache with DFS for distributed caching | Cites deduplication, compression, thin provisioning and SnapMirror active sync | The KB scopes ONTAP CA shares to Hyper-V, SQL Server, and FSLogix on Azure NetApp Files | [Omnissa Horizon with NetApp](https://docs.netapp.com/us-en/netapp-solutions-virtualization/euc/omnissa-netapp-architecture.html), [NetApp KB: SMB CA shares](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares) |
| AWS (blogs and Prescriptive Guidance) | FSx for Windows | AppStream 2.0 (now WorkSpaces Applications) and a multi-Region WorkSpaces design with Cloud Cache. For large VDI migrations, FSx for Windows can provide the SMB storage | None | [AppStream 2.0 and FSLogix](https://aws.amazon.com/blogs/desktop-and-application-streaming/use-amazon-fsx-and-fslogix-to-optimize-application-settings-persistence-on-amazon-appstream-2-0/), [WorkSpaces across Regions](https://aws.amazon.com/blogs/desktop-and-application-streaming/optimize-user-experience-in-amazon-workspaces-across-aws-regions/), [Storage for VDI migrations](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-vdi/storage-considerations.html) |
| AWS (FSx for ONTAP User Guide) | Roaming profiles and home folders for WorkSpaces | FSLogix is not mentioned | The CA share setting is not mentioned | [Using Amazon WorkSpaces with FSx for ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-workspaces.html) |

Three points follow from this table.

1. On Azure and Google Cloud, using ONTAP features as FSLogix profile storage comes with documented procedures and conditions.
2. On AWS, the combination of FSx for ONTAP and FSLogix has no documentation. The design inputs are this repository's validation ([FSLogix validation summary](../../../examples/vdi-fslogix/docs/final-report.md) (日本語), [note on CA shares](../../ja/domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md) (日本語)) and the conditions in the other vendors' documents above.
3. Each service documents CA differently. What Azure NetApp Files and Google Cloud NetApp Volumes document is not evidence for FSx for ONTAP.

---

## VDI problems and the ONTAP features that answer them

The left column lists problems that VDI causes on the storage holding profiles and shares. "Documents for other environments" lists documents that describe using the feature for VDI on-premises or on another cloud. "Evidence on FSx for ONTAP" shows how much of the same can be said on AWS.

| VDI problem | ONTAP feature | Documents for other environments | Evidence on FSx for ONTAP |
|---|---|---|---|
| Sign-ins at the start of the working day concentrate I/O. The FSLogix example uses 10 IOPS per user in steady state and 50 IOPS at sign-in and sign-out | SSD tier and cache, changing throughput capacity | Azure NetApp Files publishes a 500-user logon test and how to choose a performance tier ([Azure NetApp Files and AVD](https://learn.microsoft.com/en-us/azure/azure-netapp-files/solutions-windows-virtual-desktop)) | Measured: values by I/O pattern and logon times ([performance results](../../../examples/vdi-fslogix/docs/performance-results.md) (日本語), [validation summary](../../../examples/vdi-fslogix/docs/final-report.md) (日本語)). Many simultaneous sign-ins were not measured here. S3-Burst-on-ONTAP-Files has an SMB test that varies the client count ([performance evidence map](performance-evidence-map.md)), but it does not measure FSLogix sign-in I/O ([what was not measured](#what-was-not-measured)) |
| Profile saves fail during a file server failover or a short disconnect | Multi-AZ failover and CA shares | Azure NetApp Files and Google Cloud NetApp Volumes document CA for FSLogix | Measured: on CA shares, no errors during a 30-second disconnect or a planned failover; writes failed during a 120-second disconnect ([note on CA shares](../../ja/domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md) (日本語)) |
| After a session host crashes, another host cannot open the profile | Lock retention on CA shares | None found | Measured: 188.6 to 206.7 seconds until the lock was released (6 runs), and the FSLogix retry settings ([validation summary](../../../examples/vdi-fslogix/docs/final-report.md) (日本語)) |
| Profiles of departed or long-absent users add to SSD storage cost | Per-volume tiering policies and the capacity pool | The FSLogix documentation gives "migration from NetApp on-premises" as an Azure NetApp Files use case | Values derived from unit prices, plus measured capacity-pool reads ([tiering and cost comparison](comparison/file-storage-tiering-and-cost.md), [per-volume tiering](../../ja/domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md) (日本語)) |
| Similar profiles and images take up capacity | Deduplication and compression | Cited by NetApp's Horizon design | The feature is documented ([Storage efficiency](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-efficiency.html)). Savings on VDI data were not measured ([what was not measured](#what-was-not-measured)) |
| One user's profile is corrupted and only that one should be restored | Snapshots | Azure NetApp Files describes copying one profile from `~snapshot` and reverting a whole volume | Measured: one profile restored from a snapshot (one run each, [validation summary](../../../examples/vdi-fslogix/docs/final-report.md) (日本語)) |
| Home folders and department shares are managed apart from profiles, and Linux also reads them | Several volumes in one SVM, both SMB and NFS | NetApp's Horizon design cites FlexGroup for profile shares | Documented ([one NTFS volume over several protocols](../domains/multiprotocol-identity/notes/cross-protocol-access-to-one-ntfs-volume.md)) |
| Analytics or AI reads slow the I/O of users signing in on the same file system | A QoS maximum throughput on the clone. Separating SVMs does not isolate performance | None found | Measured (not an FSLogix workload). An uncapped read lowered production IOPS, and a 32 MBps ceiling restored it to 77 to 87 percent of baseline ([note on analytics clones (日本語)](../../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md)). Running it together with a sign-in surge was not measured ([what was not measured](#what-was-not-measured)) |

---

## Scenario list

The evidence tier of each scenario and the document to read first. The tiers are defined in the [evidence policy](../evidence-policy.md).

| Scenario | What it covers | Evidence | Read first |
|---|---|---|---|
| (a) FSLogix profiles | Compares FSx for ONTAP and FSx for Windows on saves during failures, re-logon after a crash, I/O and logon time | Measured (1 to 3 runs each; deployment type and throughput capacity differ by measurement) | [Validation summary](../../../examples/vdi-fslogix/docs/final-report.md) (日本語), [where each service fits by VDI product](../../../examples/vdi-fslogix/docs/adoption-scenarios.md) (日本語) |
| (b) Home folders and department shares | Puts them on separate volumes in the same SVM as the profiles, and decides whether to keep the DFS namespace or move to an SVM alias path | Measured and documented | [Leaving DFS for direct share paths](../domains/client-access/notes/leaving-dfs-for-direct-share-paths.md), [DFS-R cannot include FSx for ONTAP or FSx for Windows](../../ja/domains/client-access/notes/dfs-replication-cannot-include-fsx-file-systems.md) (日本語) |
| (c) Tiering unused profiles | Splits volumes by policy: profiles on `None`, home folders on `Auto`, departed users' profiles on `All` | Derived values and measurements. The three combined were not measured ([what was not measured](#what-was-not-measured)) | [Tiering and cost comparison](comparison/file-storage-tiering-and-cost.md), [tiering and protection by what is stored](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#41-置くもの別の階層化とデータ保護の組み合わせ) (日本語) |
| (d) Protection against changes by ransomware and AI agents | The table in the next section | Documented (ARP notification and its default were measured) | "Protection against ransomware and AI agents" below |
| (e) Replication to another Region | Replicates profiles and shares with SnapMirror, and how it differs from writing to several locations with FSLogix Cloud Cache | Documented. Cloud Cache was not measured ([what was not measured](#what-was-not-measured)) | [Data protection methods](../../ja/reference/comparison/data-protection-methods.md) (日本語), [backup copies across Regions and accounts](../../ja/domains/data-protection/notes/backup-copies-across-regions-and-accounts.md) (日本語) |
| (f) Migration from on-premises ONTAP | Moves data with SnapMirror; from other file servers, uses DataSync or robocopy and keeps NTFS ACLs | Documented and measured | [Choosing a migration method](../../ja/reference/decision-trees/migration-method.md) (日本語), [keeping NTFS metadata with DataSync and robocopy](../../ja/playbooks/03-migrate/notes/datasync-and-robocopy-keep-ntfs-metadata-into-fsx-for-ontap.md) (日本語) |
| (g) Datastores for VM-based VDI | Amazon EVS supports FSx for ONTAP as an NFS, iSCSI or NVMe/TCP datastore | Documented ([Amazon EVS User Guide](https://docs.aws.amazon.com/evs/latest/userguide/fsx-ontap.html)). Not measured with VDI ([what was not measured](#what-was-not-measured)) | [Amazon EVS section of recent updates](../../ja/reference/recent-updates.md) (日本語) |
| (h) AI and analytics on share files | Reads files through S3 Access Points from Amazon Athena or Amazon Bedrock Knowledge Bases without copying them | Documented, plus a read-time measurement | [AI and analytics on the same share's files](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#42-同じ共有のファイルの-ai-と分析での利用) (日本語) |

---

## Protection against ransomware and AI agents

Besides users, a VDI file share can be reached by AI agents run inside the organisation (agents that summarise, organise or rewrite files) and by outside attackers who drive stolen credentials with AI agents. Both use the same four paths people use: SMB, S3 Access Points, the ONTAP management plane and the AWS API. The table below therefore splits threats by path and lists what stops them and what recovers from them. It is a design arrangement built from documentation; no change by an AI agent was reproduced in this validation ([what was not measured](#what-was-not-measured)).

| Threat and path | What stops or detects it | How to recover | Documentation and constraints on FSx for ONTAP |
|---|---|---|---|
| Ransomware encrypting files from a compromised client (SMB) | ARP (detects entropy changes, new file extensions and file IOPS surges, then takes a snapshot); FPolicy extension blocking | The snapshot ARP took, or a locked snapshot | ARP is documented ([ARP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/ARP.html)). On a first-generation file system, ARP/AI was disabled on newly created volumes ([measured note](../../ja/domains/data-protection/notes/new-volumes-start-with-arp-disabled-on-first-generation.md) (日本語)). FPolicy appears only in an AWS blog ([ransomware protection blog](https://aws.amazon.com/blogs/storage/protecting-data-against-ransomware-with-amazon-fsx-for-netapp-ontap/)) |
| An internal AI agent rewriting or deleting many files with valid credentials (SMB) | Create a dedicated user for the agent and limit where it can write with NTFS ACLs. Point its writes at a volume or FlexClone separate from the source data (a clone in another SVM does not isolate performance, so put a QoS ceiling on its traffic; [note on analytics clones (日本語)](../../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md)). Record which user changed what with file access auditing | A snapshot taken before the change; the snapshot interval sets how fine the restore points are | Auditing is documented ([File access auditing](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/file-access-auditing.html)). ARP detection depends on file content and the pattern of operations, so it is not guaranteed to stop bulk rewrites that look like normal edits (the AWS ARP page says ARP does not prevent administrators with credentials from acting) |
| An AI agent reading and writing through S3 Access Points | Limit operations in the access point policy (no write operations for an agent that only reads). Use separate access points and file system users per visibility scope | Snapshots | Authorization is evaluated by IAM and the access point policy, then as one file system user ([two authorization layers](../domains/security-governance/notes/access-point-authorization-layers.md), [routes for agents](../../ja/domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) (日本語)). Locks on the source do not extend to copies kept in indexes or vector stores |
| An agent or attacker holding administrator credentials (`fsxadmin`, `vsadmin`) deleting snapshots or volumes (management plane) | Do not give agents administrator credentials. Put a human approval in front of irreversible operations | Locked snapshots and SnapLock Compliance volumes; neither can be deleted before expiry, even by an administrator | Multi-admin verification (MAV) is not documented in the FSx for ONTAP User Guide ([admin-plane protection](../domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md)). Locks and SnapLock Compliance cannot be undone before expiry, and storage is charged for the whole period ([irreversible choices with SnapLock](../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語)) |
| An agent or attacker holding AWS credentials deleting file systems or backups (AWS API) | Restrict the Amazon FSx delete actions with IAM. Record API calls with AWS CloudTrail | Backups in a logically air-gapped vault shared with another account | Logically air-gapped vaults support FSx for ONTAP ([volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html), [the air-gapped vault as an isolation option](../../ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md) (日本語)). Whether a compromised AWS account can delete a volume that holds locked snapshots was not checked ([what was not measured](#what-was-not-measured)) |

Agents' own operations also need approval before anything irreversible. In this repository, an AI agent doing verification work created a SnapLock audit log volume, and the whole file system could not be deleted for six months ([the immutability section of AGENTS.md](../../../AGENTS.md#immutability-worm-features-never-enable-one-on-your-own-judgement), [note on approving irreversible operations](../../ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md) (日本語)). Remove locking, retention and deletion from the operations an agent may run, and have a person run them after approval.

A restore can only go back to a snapshot taken before the change began. If the change started before the snapshot, or is noticed after the retention period, no clean point is left. The protection placement for profiles, home folders and documents with retention periods is in the table on [tiering and protection by what is stored](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#41-置くもの別の階層化とデータ保護の組み合わせ) (日本語). Which repository covers each NIST CSF 2.0 function is in the [cyber resilience capability map](cyber-resilience-capability-map.md).

---

## Published designs and cases from on-premises and other clouds

Designs and cases written in primary sources. Numbers are values from each source's environment.

| Environment | What it describes | Type of source | Source |
|---|---|---|---|
| Azure | From a 500-user logon test in which about 62 users signed in to each VM (D16as_v4), the page estimates that one environment can support 60,000 users | Vendor test and an estimate extrapolated from it | [Azure NetApp Files and AVD](https://learn.microsoft.com/en-us/azure/azure-netapp-files/solutions-windows-virtual-desktop) |
| Azure | Procedure for FSLogix profiles on Azure NetApp Files: enabling CA, 3,000 profiles per volume, Kerberos | How-to | [Configure profile containers with Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp) |
| Google Cloud | NetApp Volumes CA shares can be used for FSLogix profiles. I/O pauses during maintenance range from a few seconds to 120 seconds depending on the service level | Specification | [Application resilience](https://docs.cloud.google.com/netapp/volumes/docs/plan-and-prepare/application-resilience) |
| On-premises | In an Omnissa Horizon design: deduplication and compression on datastores, FlexGroup for profile shares, FlexCache with DFS for distributed caching | Design guide | [Omnissa Horizon with NetApp](https://docs.netapp.com/us-en/netapp-solutions-virtualization/euc/omnissa-netapp-architecture.html) |
| AWS | A logistics company moved VDI for about 3,500 users. Home folders went to FSx for ONTAP (with the capacity pool, replicated between two Regions with SnapMirror every 15 minutes) and the Outlook cache to FSx for Windows | A case published on an AWS blog. Where the FSLogix profiles themselves went is not stated | A published case on the AWS Storage Blog (link omitted under the rule not to name organisations) |

The Azure case and test give values for Azure NetApp Files. FSx for ONTAP also runs ONTAP, but performance is set differently (Azure NetApp Files by service level times capacity, FSx for ONTAP by throughput capacity and SSD IOPS), and CA is documented differently. Do not reuse the Azure values as an estimate for FSx for ONTAP.

---

## How to choose

On AWS, the options for FSLogix profiles and file shares are FSx for Windows and FSx for ONTAP. The documentation and the measurements show where each fits.

| Aspect | FSx for Windows fits when | FSx for ONTAP fits when |
|---|---|---|
| Documentation | You want to follow a configuration that AWS documents for FSLogix | You can make up for the missing FSLogix documentation with validation in your own environment |
| Behavior during failures | Writes on CA shares succeeded even through a 120-second disconnect (4 runs) | The write stall during a planned failover was shorter in two of the cases on CA shares (one run each) |
| Storage cost | Most data keeps being read. With all 10 TiB on SSD, the monthly cost is about $3,489 (100% used) to about $4,195 (80% headroom) for FSx for Windows and about $4,149 for FSx for ONTAP (derived values) | Much of the data is not used. Moving 80% of 10 TiB to the capacity pool gives about $1,467 (derived value) |
| Protection | Shadow copies and AWS Backup (Vault Lock) are enough | You combine locked snapshots, SnapLock and ARP |
| Other uses of the same data | SMB only | Also read over NFS, or by AI and analytics through S3 Access Points |
| DFS | You keep using DFS-R (supported only on Single-AZ 1) | You replace DFS-R with SnapMirror, or move to an alias path |

Constraints when you choose FSx for ONTAP:

- Neither AWS nor NetApp documents FSLogix profiles on it, or CA shares for FSLogix (table above).
- Even on CA shares, writes failed during a 120-second disconnect (4 runs).
- Capacity-pool reads gave 73 IOPS at queue depth 1 ([tiering and cost comparison](comparison/file-storage-tiering-and-cost.md)). Keep profiles on a `None` volume.
- Snapshot locks and SnapLock Compliance cannot be undone before expiry.
- MAV is not in the AWS User Guide, and the observation covers one environment ([scope of the MAV observations](ontap-commands-and-apis.md#scope-of-the-mav-observations)).

Constraints when you choose FSx for Windows:

- There is no tiering.
- DFS-R is supported only on Single-AZ 1.
- S3 Access Points cannot be attached, and the Amazon Q Business and Amazon Kendra connectors do not accept new users (checked 2026-12-30).

---

## What was not measured

| Item | Reason | How to verify |
|---|---|---|
| Many simultaneous sign-ins (a sign-in storm) | Budget (it needs session hosts and load in proportion to the user count) | From session hosts sized for the expected user count, start sign-ins at the same time as at the start of a working day, and record logon time and file system latency |
| FSLogix Cloud Cache | Out of scope (this validation covered standard containers) | Put two file systems in `CCDLocations`, cut the connection to one, and record saves and logons |
| Deduplication and compression savings on VDI data | Time (no set of profiles close to real data was prepared) | Put a set of profiles close to real data on a volume and compare usage before and after storage efficiency |
| `None`, `Auto` and `All` volumes combined in one file system | Time (each policy was measured separately) | Create the three volumes in one file system, put profiles, home folders and departed users' profiles on them, and record SSD and capacity-pool usage for a month |
| Whether ARP detects bulk rewrites by an AI agent | Out of scope (ARP detection was checked in another validation with encryption-like writes) | As a regular user, rewrite many files in a way that is not encryption (for example replacing sentences), and record the ARP state and EMS notifications |
| Whether a compromised AWS account can delete a volume that holds locked snapshots | Out of scope (locks cannot be undone before expiry, so a disposable account and file system are needed) | After a person names the retention value and approves it, create a locked snapshot on a volume in a disposable account, call `DeleteVolume`, and record the response and the state tens of seconds later |
| Omnissa Horizon on Amazon EVS with FSx for ONTAP datastores | Out of scope (this validation covered SMB shares) | Attach an FSx for ONTAP NFS datastore to an EVS environment and measure logon time and I/O on Horizon virtual desktops |
| A sign-in surge together with analytics on a clone | Out of scope (the clone measurement used fio and DiskSpd loads, not FSLogix sign-ins) | From session hosts, start sign-ins as at the start of a working day while reading a clone sequentially without and with a ceiling, and compare logon times |
| Whether MAV can be used on FSx for ONTAP | Out of scope (FSx-for-ONTAP-Cyber-Resilience-Patterns holds an observation from one environment, one version and `fsxadmin`; its scope is in [scope of the MAV observations](ontap-commands-and-apis.md#scope-of-the-mav-observations)) | Check whether MAV can be set through the AWS management paths (console, AWS CLI, API), and whether `fsxadmin` on another version can run the `security multi-admin-verify` commands |

<!-- lang-switcher:start -->
🌐 [日本語](../../ja/reference/vdi-scenario-map.md) | [English](vdi-scenario-map.md) | [🏠 Repository home](../README.md)
<!-- lang-switcher:end -->
