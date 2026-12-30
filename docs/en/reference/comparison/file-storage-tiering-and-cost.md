---
title: Tiering and cost for file storage — cold data gets cheaper on EFS and FSx for ONTAP but not on FSx for Windows, so what the bill follows differs
lifecycle: [assess, design, optimize]
domains: [cost, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html
lang: en
---
# Tiering and cost on Amazon EFS, FSx for ONTAP, and FSx for Windows

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

---

## Conclusion

**Storage cost falls automatically for data nobody uses on Amazon EFS and Amazon FSx for NetApp ONTAP (FSx for ONTAP below). Amazon FSx for Windows File Server (FSx for Windows below) has no such feature.** The FSx for Windows User Guide names two ways to lower storage cost: the storage type (HDD or SSD) and data deduplication ([Managing storage on FSx for Windows File Server](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html), read in full on 2026-12-26). It describes no tiering feature there, and I found none in the performance page ([FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html), read in full the same day).

| Aspect | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| Does cold data move to a cheaper tier | Yes (per file) | Yes (per block) | No |
| What the storage bill follows | Used amount in each tier | Provisioned SSD, and used amount in the capacity pool | Provisioned storage (SSD or HDD) |
| Read/write charges | Yes (proportional to volume) | Capacity pool reads are billed per request | None |
| Throughput charges | Elastic bills data read and written, Provisioned bills what you provision ([Throughput and IOPS billing](#throughput-and-iops-billing)) | Provisioned throughput capacity | Provisioned throughput capacity |
| Ways to lower the bill later | Change the lifecycle policy | Change the tiering policy (per volume) | Deduplication, or rebuild from SSD to HDD |

**Without this difference in mind, people assume that AWS file storage gets cheaper by itself for cold data, and underestimate FSx for Windows.** The sections below cover the estimate and the difference in how each service feels in use.

> **Classification**: `documented`. This is what I read in AWS public documentation and the Price List API on 2026-12-26. Performance figures quote the verified note linked below; this document measured nothing new. Monthly costs are derived from unit prices, not invoices.

---

## What people imagine tiering to be, and what it is

**The table applies the behavior readers expect from the word "tiering" to each service.**

| Common expectation | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| Unused data moves to a cheaper tier by itself | It does. Defaults are 30 days to IA and 90 days to Archive | It does. `Auto` after a cooling period (31 days by default), `All` right after writing | It does not. No tiering feature is described |
| Reading cheaper-tier data adds a charge | IA and Archive are billed by the amount read (GB) | The capacity pool is billed per request | No read charge. You pay for what you provision |
| You pay only for what you use | Used amount | SSD is provisioned, the capacity pool is used amount | Provisioned amount. You can increase it but not decrease it |
| Each tier performs differently | IA and Archive: tens of milliseconds to the first byte | Capacity pool: tens of milliseconds | HDD has higher latency than SSD, and all data gets the same performance |
| You can change tiers later | Change the lifecycle policy | Change the tiering policy per volume | HDD to SSD is possible. SSD to HDD means creating a new file system from a backup |

---

## What having no tiering on FSx for Windows means

**You cannot make only cold data cheaper, so the unit of saving is the whole file system.** The User Guide lists two ways.

| Way | Scope | Constraint |
|---|---|---|
| Choose HDD | All data in the file system | Chosen at creation. HDD to SSD can be changed, but SSD to HDD means creating a new file system from a backup. HDD has higher latency and lower IOPS and throughput per unit of storage than SSD (IOPS are 12 baseline and 80 burst per TiB; when burst credits run out it drops to baseline). SSD IOPS cannot be configured |
| Turn on deduplication | Data with much duplicated content | The User Guide gives an average of 50 to 60% savings for general-purpose file shares (30 to 50% for user documents, 70 to 80% for software development data). It uses file server memory and processing, so throughput capacity needs headroom |

**Storage capacity can only be increased, never decreased.** Each increase is at least 10% of current capacity, with at least 6 hours between increases (same page). Because the bill follows the provisioned amount, over-provisioning is billed for the unused part too.

**Cost that does not move with access is both an advantage and a limit.** With no read or write charges, a month that rereads everything costs the same. But more cold data does not make the bill smaller.

---

## Monthly cost estimate

**This is the monthly cost of holding the same 10 TiB (10,240 GiB), built from unit prices (derived values).** It shows the shape of the billing, not an invoice. The assumptions match [Choosing between Amazon EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md#monthly-cost-estimate).

- Assumptions: Tokyo, Multi-AZ (EFS is Regional), on demand. The read and write volumes are unsourced placeholders. 20% of the data (2 TiB) is read often, that 2 TiB is read in full 4 times a month, and 2 TiB (2,048 GB) is written per month (the same as A in [Monthly cost by sample pattern](#monthly-cost-by-sample-pattern))
- FSx for Windows prices come from the AWS Price List API version published 2026-12-22 (effective 2026-12-01): SSD $0.276, HDD $0.030 per GB-month, throughput $5.175 per MBps-month, backup $0.050 per GB-month. Single-AZ: SSD $0.156, HDD $0.016, throughput $2.53
- FSx for ONTAP SSD is sized to keep the stored data plus file metadata (3% of the data) at 80% utilization or less (minimum 1,024 GiB). Metadata stays on SSD and is 1 to 3% of the data for files of 32 KB or more on average ([Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html), checked 2026-12-29). The SSD space ONTAP reserves for itself (up to 16%) is not included
- Each cell is Multi-AZ / Single-AZ (Regional / One Zone for EFS). Single-AZ prices are in [Monthly cost on Single-AZ](#monthly-cost-on-single-az)
- Throughput capacity is 128 MBps for FSx for Windows too, matching the minimum of first-generation FSx for ONTAP. The User Guide's recommended minimum is 512 MBps for 10 TiB of SSD and 128 MBps for 10 TiB of HDD
- Not included: data transfer, backup capacity, savings from deduplication, EFS metering rounding, FSx for ONTAP capacity pool request charges (about $2 a month for the writes in configuration B). No equal-performance assumption is made
- Amazon EFS serves NFS only, so it cannot hold an SMB share or FSLogix VHDX files. Its row and column show the shape of the bill only

| Configuration | EFS | FSx for ONTAP (first generation) | FSx for Windows (SSD) | FSx for Windows (HDD) |
|---|---|---|---|---|
| A. Keep everything where it reads fast | About $4,157 / $2,437 | About $4,149 / $2,094 | About $3,489 / $1,921 | About $970 / $488 |
| B. Move the cold 80% to a cheaper tier | About $1,372 / $983 | About $1,467 / $753 | About $3,489 / $1,921 (no tier, so same as A) | About $970 / $488 (same as A) |

The breakdown of configuration B (USD, Multi-AZ) is as follows. FSx for ONTAP SSD in configuration B is 2,944 GiB (the 2,048 GiB of hot data plus about 307 GiB of metadata at 80% utilization or less). The row for tiering policy `None` is configuration A, with the cold data on SSD too, at 13,184 GiB.

| Configuration | Fast tier storage | Cold tier storage | Provisioned throughput, reads and writes | Total |
|---|---|---|---|---|
| EFS | $737 | $164 | $471 | About $1,372 |
| FSx for ONTAP (first generation) | $883 | $390 | $193 | About $1,467 |
| FSx for ONTAP (first generation, tiering policy `None`, all on SSD) | $3,955 | $0 | $193 | About $4,149 |
| FSx for Windows (SSD) | $2,826 | $0 | $662 | About $3,489 |
| FSx for Windows (HDD) | $307 | $0 | $662 | About $970 |
| FSx for ONTAP (first generation, tiering policy `All`, all data in the capacity pool) | $307 | $487 | $193 | About $988 |

![Stacked bars of the monthly cost of six configurations: about $1,372 for EFS, $1,467 for FSx for ONTAP with the cold 80% in the capacity pool, $4,149 for FSx for ONTAP tiering policy None with everything on SSD, $3,489 for FSx for Windows SSD, $970 for HDD, and $988 for FSx for ONTAP tiering policy All with all data in the capacity pool.](../../../_assets/images/charts/chart-tiering-monthly-cost-en.svg)

The figure carries the same numbers as the table above ([dark theme](../../../_assets/images/charts/chart-tiering-monthly-cost-en-dark.svg), [Japanese](../../../_assets/images/charts/chart-tiering-monthly-cost.svg)).

**With 512 MBps, FSx for Windows SSD costs about $5,476.** Built at the User Guide's recommended minimum throughput, even configuration A exceeds FSx for ONTAP and EFS. The FSx for Windows bill is the sum of provisioned storage and provisioned throughput.

**To compare configurations that keep all data on the cheaper tier, read the FSx for Windows HDD row next to the FSx for ONTAP tiering policy `All` row.** The `All` row uses the first-generation minimum SSD of 1,024 GiB (about 10% of the 10 TiB) and puts all 10,240 GiB in the capacity pool (1,024 GiB × $0.300 + 10,240 GiB × $0.0476 + 128 MBps × $1.511). The metadata (about 307 GiB) fits in the 1,024 GiB minimum. The 80%-cold row provisions 2,944 GiB of SSD to keep the hot 20% on SSD; `All` does not need that.

The about $988 excludes capacity pool request charges. Under `All`, reads and writes of hot data also reach the capacity pool. The size of one request comes from CloudWatch (`CapacityPoolReadBytes` ÷ `CapacityPoolReadOperations`) in the `All` measurement of the [VDI test](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語) (2026-12-25, Tokyo, first generation Multi-AZ, 256 MBps, one 60-second run per test): about 8 KiB for 8 KiB random reads, about 130 KiB for 1 MiB sequential reads, and about 4 MiB for writes. This assumes billed requests equal the CloudWatch operation counts (not checked against a bill). Adding them from the unit prices under the same assumptions (2 TiB read 4 times a month, 2 TiB written) gives the following. FSx for Windows HDD has no read or write charge.

| Shape of the hot-data reads | Reads (8,192 GiB) | Writes (2,048 GiB, about 4 MiB each) | `All` monthly total |
|---|---|---|---|
| 8 KiB random (about 8 KiB per request) | About $397 | About $2.46 | About $1,388 |
| Sequential (about 130 KiB per request, computed at 128 KiB) | About $25 | About $2.46 | About $1,015 |

**These unit prices ($0.00037 per 1,000 read requests, $0.0047 per 1,000 write requests) equal the S3 Standard GET and PUT prices of an S3 general purpose bucket.** Tokyo, read from the AWS Price List API on 2026-12-28 (`AmazonFSx` `APN1-Requests.MAZ:CPoolStdRd` and `CPoolStdWr`; `AmazonS3` `APN1-Requests-Tier2` and `APN1-Requests-Tier1`). I have not checked the S3 request price that applies when you read through FSx for ONTAP S3 Access Points. To check it, read the matching row of the S3 pricing page or look at the bill for a month in which you read through S3 Access Points.

**The HDD column assumes all data is on HDD.** You cannot put only cold data on HDD. The HDD row holds only when all data accepts HDD performance. The HDD IOPS I measured stopped at about 160 ([verified note](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語)).

### Reference: monthly cost of 10 TiB in an S3 general purpose bucket

Read times are in [a measurement that reads files of the same size over SMB, S3 Access Points and S3 Standard from one Windows client](../../../ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md) (日本語). This table is about cost only.

**S3 cannot be read over SMB.** It is a separate store read through the S3 API, so it is not an option for SMB clients or for FSLogix VHDX files. These rows show the shape of the bill only. They use the same assumptions (10,240 GiB, 2 TiB read in full 4 times a month, 2 TiB written per month, cold data not read) with Tokyo prices of S3 Standard $0.025 and S3 Standard-IA $0.0138, S3 Glacier Instant Retrieval $0.005 and the S3 Intelligent-Tiering Archive Instant Access tier $0.005 per GB-month (monitoring and automation $0.0025 per 1,000 objects, 2026-12-29), GET $0.00000037 and PUT $0.0000047 per request (Standard-IA GET $0.000001), read from the Price List API on 2026-12-28. Derived values. The request counts are placeholders: the read and write volume divided by the object size. Data transfer is not included.

| Configuration | Object size | Storage | Requests | Total |
|---|---|---|---|---|
| All data in S3 Standard | 1 MiB | $256 | $12.96 | About $269 |
| All data in S3 Standard | 128 KiB | $256 | $103.68 | About $360 |
| Cold 80% in S3 Standard-IA | 1 MiB | $164 | $12.96 | About $177 |
| Cold 80% in S3 Standard-IA | 128 KiB | $164 | $103.68 | About $268 |
| Cold 80% in S3 Glacier Instant Retrieval | 1 MiB | $92 | $12.96 | About $105 |
| Cold 80% in S3 Glacier Instant Retrieval | 128 KiB | $92 | $103.68 | About $196 |
| S3 Intelligent-Tiering (after cold data moves to the Archive Instant Access tier) | 1 MiB | $92, monitoring and automation $26 | $12.96 | About $131 |

- There is no throughput capacity charge. Request charges for the hot data (about 8 times higher at 128 KiB, $103.68, than at 1 MiB) are the shape that differs from the other rows
- S3 Standard-IA has a 30-day minimum storage duration and a 128 KB minimum billable object size, and charges $0.01 per GB retrieved. Cold data is not read here, so retrieval is $0. A 128 KiB object sits at the minimum billable size boundary
- The lifecycle transition requests from Standard to Standard-IA ($0.00001 per request) are not included. Moving the 8,192 GiB of cold data once costs about $84 at 1 MiB and about $671 at 128 KiB

---

## Configurations without tiering, and what tiering changes

**Tiering lowers the storage charge; it does not change the throughput charge.** The table puts the same 10 TiB (2 TiB of hot data read 4 times a month, 2 TiB written per month, cold data not read) in a configuration without tiering and a tiered configuration on each of the three services, split into storage, throughput, and access to cold data. Tokyo, Multi-AZ (EFS Regional; S3 stores data across three or more AZs). Derived from unit prices, not invoices. The assumptions are those of [Monthly cost estimate](#monthly-cost-estimate) and [Reference: monthly cost of 10 TiB in an S3 general purpose bucket](#reference-monthly-cost-of-10-tib-in-an-s3-general-purpose-bucket). S3 request counts assume 1 MiB objects, a placeholder.

| Service | Configuration | Storage | Throughput and requests | Access to cold data (unit price if read) | Total |
|---|---|---|---|---|---|
| Amazon EFS | No tiering (Standard only) | $3,686 | Elastic reads and writes $471 | None | About $4,157 |
| Amazon EFS | Cold 80% in IA | $901 | Elastic reads and writes $471 | Reads from IA $0.012 per GB | About $1,372 |
| FSx for ONTAP | No tiering (tiering policy `None`, SSD 13,184 GiB) | $3,955 | 128 MBps of throughput capacity $193 | None | About $4,149 |
| FSx for ONTAP | Cold 80% in the capacity pool (SSD 2,944 GiB) | $1,273 | 128 MBps $193, capacity pool writes about $2 | $0.00037 per 1,000 requests | About $1,469 (includes the writes, about $2; without them, about $1,467) |
| Amazon S3 | No tiering (S3 Standard only) | $256 | Requests $12.96 | None | About $269 |
| Amazon S3 | Cold 80% in S3 Standard-IA | $164 | Requests $12.96 | Retrieval $0.01 per GB | About $177 |
| Amazon S3 | Cold 80% in S3 Glacier Instant Retrieval | $92 | Requests $12.96 | Retrieval $0.03 per GB | About $105 |
| Amazon S3 | S3 Intelligent-Tiering (after cold data not accessed for 90 days moves to the Archive Instant Access tier) | $92, monitoring and automation $26 | Requests $12.96 | No retrieval charge | About $131 |

![Horizontal bars of the monthly cost of three services. EFS: $4,157 without tiering, $1,372 with 80% cold data in IA. FSx for ONTAP: $4,149 and $1,469. S3: $269 and $177.](../../../_assets/images/charts/chart-tiering-untiered-vs-tiered-cost-en.svg)

The figure carries the same numbers as the table above ([dark theme](../../../_assets/images/charts/chart-tiering-untiered-vs-tiered-cost-en-dark.svg), [Japanese](../../../_assets/images/charts/chart-tiering-untiered-vs-tiered-cost.svg)).

- **Tiering lowered the monthly cost by about $2,785 on EFS, about $2,680 on FSx for ONTAP, and about $92 to $164 on S3.** All of it is the storage charge; the throughput and request column is the same as without tiering
- **Throughput is billed differently on each service.** EFS Elastic scales with the amount read and written ($0.04 per GB read, $0.07 per GB written), $471 under these assumptions, and this column grows as reads and writes grow. FSx for ONTAP charges for the throughput capacity provisioned, which does not change with the amount read or written; if peak demand exceeds 128 MBps, provision more ([Throughput and IOPS billing](#throughput-and-iops-billing)). S3 has no throughput charge and bills per request
- **S3 cannot be read over NFS or SMB.** The S3 rows show the shape of the bill and are not listed as a place for a file share
- **S3 storage classes have a minimum storage duration and a minimum billable object size.** S3 Standard-IA has 30 days and 128 KB; S3 Glacier Instant Retrieval has 90 days and 128 KB. S3 Intelligent-Tiering moves objects not accessed for 30 days to the Infrequent Access tier and for 90 days to the Archive Instant Access tier, and keeps objects smaller than 128 KB in the Frequent Access tier without monitoring them. Monitoring and automation cost $0.0025 per 1,000 objects ([Understanding and managing Amazon S3 storage classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html) and the Price List API, both checked 2026-12-29). While the cold data is in the Infrequent Access tier, its storage is $113 ($0.0138 per GB-month) and the total is about $203
- This repository measured read times on S3 Standard only ([What was not measured](#what-was-not-measured)). AWS documentation describes S3 Standard-IA and S3 Glacier Instant Retrieval as available for millisecond access, and the three access tiers of S3 Intelligent-Tiering as low latency (same page)

**What to take into account with tiering is the time to read cold data.** With the same seven read patterns, EFS IA took 4.4 to 17.7 times as long as Standard, and the FSx for ONTAP capacity pool (`All`) took 9.9 to 34 times as long as `None` ([The same seven operations on tiers without tiering](../../../ja/domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md#階層化しない層での同じ-7-つの操作) (日本語), Tokyo, 2026-12-25 to 29). Data that needs the performance of the untiered configuration goes on separate `None` volumes on FSx for ONTAP, or on an EFS file system without a lifecycle policy.

**You can also build the same thing yourself from Amazon EBS and S3.** One example is an NFS or SMB server on Amazon EC2 with EBS volumes and a job you write to move unused files to S3. NetApp Cloud Volumes ONTAP runs ONTAP on EC2, uses EBS (gp3, gp2 or io1) as the performance tier and S3 as the capacity tier, and moves blocks with the same tiering policies ([Learn about data tiering with Cloud Volumes ONTAP](https://docs.netapp.com/us-en/storage-management-cloud-volumes-ontap/concept-data-tiering.html), checked 2026-12-29). In both, you decide and operate the instance size, the availability design, software updates, and EBS capacity and performance. This document does not estimate a self-built configuration (reason: out of scope. The cost depends heavily on the number of instances and the redundancy design, so it cannot be fixed to one value).

---

## How the monthly cost moves with the share of cold data

**EFS and FSx for ONTAP monthly costs move with the cold share, and FSx for Windows does not.** Same assumptions (the frequently read part is read in full 4 times a month), varying the share that is read often. Each cell is Multi-AZ / Single-AZ (Regional / One Zone for EFS); the figure shows Multi-AZ.

| Share read often | EFS (cold part in IA) | FSx for ONTAP (cold part in the capacity pool) | FSx for Windows (SSD) | FSx for Windows (HDD) |
|---|---|---|---|---|
| 100% | About $5,468 / $3,748 | About $4,149 / $2,094 | About $3,489 / $1,921 | About $970 / $488 |
| 50% | About $2,908 / $2,020 | About $2,472 / $1,255 | About $3,489 / $1,921 | About $970 / $488 |
| 20% | About $1,372 / $983 | About $1,467 / $753 | About $3,489 / $1,921 | About $970 / $488 |
| 5% | About $604 / $465 | About $964 / $501 | About $3,489 / $1,921 | About $970 / $488 |

- The 100% EFS row is high because the whole volume is read 4 times a month, adding the Elastic throughput read charge ($0.04 per GB)
- FSx for ONTAP sizes SSD so the frequently read part stays at or under 80% usage (frequently read amount plus 3% metadata, ÷ 0.8). The throughput commitment (about $193) applies at any share
- In the 5% row the frequently read part is 512 GiB, and SSD is the 1,024 GiB minimum (with about 307 GiB of metadata, exactly the minimum at 80% usage). That widens the gap between FSx for ONTAP and EFS
- On Multi-AZ, FSx for ONTAP is lower at 50% or more read often and EFS at 20% or less. On Single-AZ, FSx for ONTAP is lower except in the 5% row

![Monthly cost lines when the share read often is 100%, 50%, 20% and 5%. EFS falls from $5,468 to $604 and FSx for ONTAP from $4,149 to $964. FSx for Windows stays at $3,489 on SSD and $970 on HDD.](../../../_assets/images/charts/chart-tiering-cost-by-cold-share-en.svg)

The figure carries the same numbers as the table above ([dark theme](../../../_assets/images/charts/chart-tiering-cost-by-cold-share-en-dark.svg), [Japanese](../../../_assets/images/charts/chart-tiering-cost-by-cold-share.svg)).

**Redo this table with your own data's coldness (distribution of last access dates).** When the cold share is small, tiering saves little, and in some conditions FSx for Windows SSD has the lowest monthly cost.

### Monthly cost on Single-AZ

**On Single-AZ (One Zone for EFS), FSx for ONTAP and FSx for Windows cost about half, and on EFS only storage falls.** The monthly costs are the values to the right of "/" in the two tables above. Unit prices are Tokyo values from the Price List API, retrieved 2026-12-29.

| Item | EFS One Zone | FSx for ONTAP Single-AZ | FSx for Windows Single-AZ |
|---|---|---|---|
| Fast tier storage | Standard $0.192 / GB-month | SSD $0.150 / GB-month | SSD $0.156, HDD $0.016 / GB-month |
| Cold tier storage | One Zone-IA $0.0145 / GB-month; no Archive | Capacity pool $0.0238 / GB-month | No tiers |
| Throughput | Elastic: reads $0.04, writes $0.07 / GB | First generation $0.906, second generation $2.013 / MBps-month | $2.53 / MBps-month |

- The EFS Price List has no Elastic row specific to One Zone, so the Regional prices are used
- EFS Archive is a storage class of Regional file systems only ([EFS storage classes](https://aws.amazon.com/efs/storage-classes/), checked 2026-12-29)
- The EFS One Zone Elastic and Provisioned quotas are 3 GiBps read and 1 GiBps write and cannot be increased. Regional Elastic in Tokyo is 60 GiBps read and 5 GiBps write ([Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html), checked 2026-12-29)
- Second-generation Single-AZ FSx for ONTAP capacity pool storage uses the same row as the first generation (`SAZ_2N:CPoolStd`, $0.0238). The Price List has no row specific to the second generation, and the usage type table on the [billing and usage reports page](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/FSxONTAP-Billing.html) lists the capacity pool rows as shared by the first, second and third generations (checked 2026-12-29)

- On Single-AZ, FSx for ONTAP is lower than EFS in every row except 5%. EFS One Zone lowers only storage; read and write charges ($471 a month here) are the same as Regional
- In the 5% row, EFS One Zone (about $465) is lower than FSx for ONTAP (about $501). The difference comes from the 1,024 GiB SSD minimum of FSx for ONTAP
- Single-AZ and One Zone keep the data in one AZ. The EFS availability SLA is 99.99% for Regional and 99.9% for One Zone ([EFS storage classes](https://aws.amazon.com/efs/storage-classes/)). Decide whether an AZ outage is acceptable before comparing monthly costs

---

## Throughput and IOPS billing

**Choosing on capacity unit prices and access frequency alone can miss throughput billing, which can reverse the order of the monthly cost.** EFS and FSx for ONTAP bill throughput in different ways. Unit prices are the AWS Price List API values for the Tokyo Region (EFS effective 2026-11-01, FSx for ONTAP effective 2026-12-01, retrieved 2026-12-28).

| Item | Amazon EFS | FSx for ONTAP |
|---|---|---|
| How throughput is billed | Choose one of three modes. Elastic bills data read and written, Provisioned bills what you provision, Bursting has no extra charge | Provisioned throughput capacity, billed whether used or not |
| Throughput unit price | Elastic: reads $0.04 / GB, writes $0.07 / GB. Provisioned: $7.20 / MiBps-month | First-generation Single-AZ $0.906, first-generation Multi-AZ $1.511, second-generation Multi-AZ $3.148 / MBps-month |
| IOPS billing | None (counted in throughput metering) | Up to 3 IOPS per GiB of SSD at no extra charge; above that Single-AZ $0.0204, Multi-AZ $0.0408 / IOPS-month |
| Reads and writes on the cold tier | IA reads and writes $0.012 / GB, Archive reads and writes (including moving data into the tier) $0.036 / GB. With Elastic, the throughput charge is added | Capacity pool reads $0.00037, writes $0.0047 / 1,000 requests |

The EFS user guide ([Amazon EFS performance specifications](https://docs.aws.amazon.com/efs/latest/ug/performance.html), read in full on 2026-12-28) states the following about billing and performance.

- Elastic bills the amount of data and metadata read and written. Each NFS request counts toward throughput as 4 KB or its actual size, whichever is larger
- The Bursting baseline is 50 KiBps per GiB stored in Standard. Data in IA and Archive does not count toward it
- Provisioned bills the provisioned throughput above the baseline that the Standard data provides
- The guide recommends Elastic for spiky workloads with an average-to-peak ratio of 5% or less, and Provisioned for 5% or more

**Monthly data read or written and the throughput charge (derived from unit prices).** The FSx for ONTAP column is the first-generation Multi-AZ minimum of 128 MBps (128 × $1.511, about $193), the same whatever is read or written.

| Data read or written per month | EFS Elastic (all reads) | EFS Elastic (all writes) | FSx for ONTAP 128 MBps |
|---|---|---|---|
| 1 TiB | about $41 | about $72 | about $193 |
| 5 TiB | about $205 | about $358 | about $193 |
| 20 TiB | about $819 | about $1,434 | about $193 |
| 100 TiB | about $4,096 | about $7,168 | about $193 |

- The EFS Elastic read charge passes about $193 at about 4,835 GB (about 4.7 TiB) read per month; for writes, at about 2,763 GB
- 100 TiB per month averages about 42 MiB/s over the month. FSx for ONTAP's 128 MBps is set by the peak demand, not the average. If the peak exceeds 128 MBps, raise the throughput capacity and pay for it (the second-generation Multi-AZ minimum for one HA pair is 384 MBps, about $1,209)
- Reading from EFS IA adds the $0.012 / GB IA charge to the $0.04 / GB Elastic charge, for $0.052 / GB

**On EFS, moving more data to IA changes the Bursting and Provisioned throughput terms.** With 95% of 10 TiB in IA, Standard holds 0.5 TiB and the Bursting baseline is 25 MiBps (500 MiBps when everything is in Standard). Provisioning 128 MiBps then bills the 103 MiBps above the baseline, about $742 per month (103 × $7.20). With everything in Standard the baseline exceeds 128 MiBps, so no such charge applies. Storage cost goes down, and the shape of the throughput cost changes.

On FSx for ONTAP, throughput capacity is shared by every volume on the file system, and capacity pool reads fall within it. Changing the share of cold data does not change the throughput capacity charge.

---

## Monthly cost by sample pattern

**Four uses estimated, combining storage, throughput billing and access to cold data.** Unit prices are the same Tokyo values as in [Throughput and IOPS billing](#throughput-and-iops-billing) and [Monthly cost estimate](#monthly-cost-estimate); the figures are derived, not invoices. A is a share that Windows clients use over SMB, so it compares FSx for ONTAP with FSx for Windows and shows EFS only for reference. B to D compare EFS with FSx for ONTAP.

- Size: 10 TiB and 100 TiB (computed with 1 TiB = 1,024 GB). At 100 TiB, data, the data read often, reads, writes and peak demand are all multiplied by 10. C also shows the case where peak demand does not grow
- EFS is Regional (One Zone in the Single-AZ columns) with Elastic throughput, cold data in IA. The One Zone Elastic and Provisioned quota is 3 GiBps read and cannot be increased ([Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html), checked 2026-12-29)
- FSx for ONTAP keeps cold data in the capacity pool. SSD is sized to keep the data read often plus file metadata (3% of the data) at 80% utilization or less (minimum 1,024 GiB). Metadata stays on SSD and is 1 to 3% of the data for files of 32 KB or more on average ([Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html), checked 2026-12-29). The SSD space ONTAP reserves for itself (up to 16%) is not included
- At this size, SSD utilization with the hot data in place is about 80%, above the 50% at which `Auto` starts tiering ([Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html))
- FSx for ONTAP throughput capacity is the tier that meets peak demand. First generation in Tokyo goes up to 2,048 MBps, so D at 100 TiB uses the second generation (one HA pair, up to 6,144 MBps) ([Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)). Second-generation capacity pool storage uses the same row as the first generation (the Price List has no second-generation row, and the [billing and usage reports page](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/FSxONTAP-Billing.html) lists the capacity pool usage types as shared by the first, second and third generations; checked 2026-12-30)
- FSx for Windows storage capacity equals the data. One file system holds up to 64 TiB ([Quotas](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/limits.html)), so 100 TiB uses two file systems at 1,024 MBps each, the same cost as one
- Deduplication and compression savings appear only in the "with savings" rows for A: AWS's documented typical values for general-purpose file shares (65% for FSx for ONTAP; 50% from the 50 to 60% for FSx for Windows). Metadata gets no savings
- Capacity pool requests are included only where they reach $1 or more. The range in B comes from the size of one read (about 160 KB versus about 56 KB)
- Not included: data transfer, backups, snapshots, migration costs such as AWS DataSync, additional SSD IOPS

Amounts are approximate; each cell is Multi-AZ / Single-AZ.

| Pattern | Configuration | 10 TiB | 100 TiB |
|---|---|---|---|
| A. Department file share (Windows, SMB): the 2 TiB read often is read 4 times a month; 2 TiB written; peak 128 MBps | FSx for ONTAP | $1,469 / $755 | $15,851 / $8,246 |
| | FSx for ONTAP, with savings | $716 / $379 | $8,324 / $4,483 |
| | FSx for Windows, SSD | $3,489 / $1,921 | $38,861 / $21,156 |
| | FSx for Windows, SSD, with savings | $2,076 / $1,123 | $24,730 / $13,169 |
| | FSx for Windows, HDD | $970 / $488 | $13,670 / $6,820 |
| | FSx for Windows, HDD, with savings | $816 / $406 | $12,134 / $6,001 |
| | (Reference) EFS, for NFS clients | $1,372 / $983 | $13,722 / $9,830 |
| B. Full reads for analytics and RAG: A plus reading all data once a month | EFS | $1,880 / $1,491 | $18,801 / $14,909 |
| | FSx for ONTAP | $1,489 to 1,526 / $775 to 812 | $16,049 to 16,418 / $8,444 to 8,813 |
| C. Mostly storage: the 0.5 TiB read often is read 4 times a month; 0.2 TiB written | EFS, IA | $475 / $336 | $4,751 / $3,356 |
| | EFS, Archive | $378 / — | $3,779 / — |
| | EFS, Provisioned (128 MiBps; 1,280 MiBps at 100 TiB) | $1,120 / $981 | $11,205 / $9,810 |
| | FSx for ONTAP (peak stays at 128 MBps) | $964 / $501 | $7,898 / $3,970 |
| | FSx for ONTAP (peak 1,280 MBps at 100 TiB) | — | $10,800 / $5,709 |
| D. Large files: 3 TiB read often; 50 TiB read and 1 TiB written a month; peak 512 MBps | EFS, Elastic | $3,369 / $2,813 | $33,690 / not on one file system (see the D note below) |
| | EFS, Provisioned 512 MiBps | $3,856 / $3,300 | above the default quota on one file system (see the D note below) |
| | FSx for ONTAP (second generation at 100 TiB) | $2,383 / $1,269 | $35,438 / $20,422 |

![Horizontal bars of the monthly cost per pattern at 10 TiB, Multi-AZ. A: EFS (reference) $1,372, FSx for ONTAP $1,469. B: EFS $1,880, FSx for ONTAP $1,489. C: EFS $475, FSx for ONTAP $964. D: EFS $3,369, FSx for ONTAP $2,383.](../../../_assets/images/charts/chart-tiering-pattern-monthly-cost-en.svg)

The figure shows the 10 TiB, Multi-AZ values of the table above ([dark background](../../../_assets/images/charts/chart-tiering-pattern-monthly-cost-en-dark.svg), [日本語](../../../_assets/images/charts/chart-tiering-pattern-monthly-cost.svg)).

- **A**: A department share of Office documents, PDFs and mail is commonly opened by Windows clients over SMB, with Active Directory authentication and NTFS ACLs. The AWS [comparison page](https://aws.amazon.com/compare/efs-and-fsx-for-windows/) lists Windows file shares as a use for FSx for Windows, and the [EFS quotas page](https://docs.aws.amazon.com/efs/latest/ug/limits.html) states that using EFS with Microsoft Windows isn't supported
- **A**: Without savings, FSx for Windows on HDD is the lowest at every size and deployment; with savings, FSx for ONTAP is. AWS describes HDD as [designed for workloads including departmental shares and home directories](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html); its disk IOPS are 12 baseline and 80 burst per TiB, and disk throughput is up to 1 GBps per file system ([FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html)). FSx for Windows at 10 TiB uses 128 MBps in the table; SSD at the 512 MBps minimum the user guide recommends comes to about $5,476 (Multi-AZ)
- **A**: The smaller the average file, the larger the metadata share (3.5% at 8 KB and 7% at 4 KB on average, [Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html)). On a share with many small files such as mail, size FSx for ONTAP SSD for more than 3%
- **A**: FSx for ONTAP SSD at 10 TiB is 2,944 GiB (2,048 GiB read often plus about 307 GiB of metadata). On Multi-AZ, EFS for NFS clients is about $97 lower; on Single-AZ, FSx for ONTAP is about $228 lower. At 100 TiB with peak demand at 1,024 MBps or less, FSx for ONTAP is $14,303 / $7,318
- **A**: Savings depend on the content. docx, xlsx and PDF files are often compressed inside the format; the rates here are AWS's typical values, not measured on this comparison's test data. FSx for Windows storage capacity cannot be decreased later, so if savings turn out smaller than assumed, capacity has to be increased. Deduplication needs memory that depends on throughput capacity
- **B**: FSx for ONTAP is lower at every size and deployment. EFS bills in proportion to the amount read each month (18 TiB at 10 TiB). Reading 10 TiB takes about 24 hours at FSx for ONTAP's 128 MBps and about 6 hours at 512 MBps; reading 100 TiB at 2,048 MBps takes about 15 hours. Throughput capacity, SSD capacity and IOPS can be updated up to four times in 24 hours combined ([Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html)). To read every file in the same Windows share as A, compare against FSx for Windows
- **C**: EFS is lower at every size and deployment. On FSx for ONTAP, the 1,024 GiB SSD minimum and capacity pool storage cost more per GB than EFS IA. EFS Archive works only on Regional file systems with Elastic and has a 90-day minimum storage duration. Provisioned bills what exceeds the baseline set by Standard (25 MiBps for 0.5 TiB)
- **D**: FSx for ONTAP is lower at 10 TiB; at 100 TiB on Multi-AZ, EFS is about $1,748 lower. FSx for ONTAP moves to the second generation, whose throughput price is about twice as high
- **"Not on one file system" for D at 100 TiB**: this is a performance limit, not a cost or file size limit. The peak demand (ten times the 512 MBps of 10 TiB, 5,120 MBps) exceeds the read throughput one EFS file system can deliver. The limits and options are in the table below ([Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html), checked 2026-12-30)

| Option | Read limit of one file system | Monthly cost (100 TiB, estimate) | Considerations |
|---|---|---|---|
| Use EFS Regional with Elastic | 60 GiBps in Tokyo (5 GiBps write); an increase can be requested from AWS Support | $33,690 (same as the Multi-AZ column) | Higher storage price than One Zone; data in two or more AZs |
| Split EFS One Zone Elastic into two file systems | 3 GiBps each (about 3,221 MBps; 1 GiBps write); cannot be raised | About $28,130 (ten times the 10 TiB One Zone value; EFS has no per-file-system fixed fee) | Split the data and clients so each file system's peak stays at or below 3 GiBps; there is no longer one namespace |
| Use EFS Regional with Provisioned | Default 3 GiBps in Tokyo (1 GiBps write); an increase can be requested from AWS Support | Depends on the request | Each increase is reviewed individually |
| Use EFS One Zone with Provisioned | 3 GiBps; cannot be raised | Not on one file system | Needs splitting, as with One Zone Elastic |
| Use FSx for ONTAP second-generation Single-AZ | 6,144 MBps with one HA pair | $20,422 (the table value) | Throughput price about twice the first generation |

With any option, one EFS NFS client reaches at most 1,500 MiBps of combined read and write (Elastic, mounted with amazon-efs-utils 2.0 or later or the EFS CSI driver), and 500 MiBps otherwise. Reading 5,120 MBps needs four or more clients (ten or more at 500 MiBps).

On EFS almost every line grows tenfold with the amount. On FSx for ONTAP, storage grows with the amount, but throughput capacity rises in steps, and above the first-generation limit it moves to the second-generation price. When sizing, decide first which tier the peak demand falls into, not only the amount of data.

For read times, look up the rows that resemble each pattern in [the same-seven-reads comparison](../../../ja/domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md) (日本語): Office documents and small documents for A, small documents and random text reads for B, the video seek and the 8 MiB CSV read for D.

### Breakdown at 10 TiB, Multi-AZ

| Pattern | Configuration | Fast tier | Cold tier | Throughput | Access to cold data | Total |
|---|---|---|---|---|---|---|
| A | FSx for ONTAP 128 MBps (SSD 2,944 GiB) | $883 | $390 | $193 | $2 | $1,469 |
| | FSx for Windows, SSD, 128 MBps | SSD $2,826 (all data) | — | $662 | $0 | $3,489 |
| | FSx for Windows, HDD, 128 MBps | HDD $307 (all data) | — | $662 | $0 | $970 |
| | (Reference) EFS, Elastic | $737 | $164 | $471 | $0 | $1,372 |
| B | EFS, Elastic | $737 | $164 | $881 | $98 | $1,880 |
| | FSx for ONTAP 128 MBps | $883 | $390 | $193 | $22 to 59 | $1,489 to 1,526 |
| C | EFS, IA | $184 | $195 | $96 | $0 | $475 |
| | EFS, Archive | $184 | $97 | $96 | $0 | $378 |
| | FSx for ONTAP 128 MBps (SSD 1,024 GiB) | $307 | $463 | $193 | $0 | $964 |
| D | EFS, Elastic | $1,106 | $143 | $2,120 | $0 | $3,369 |
| | FSx for ONTAP 512 MBps (SSD 4,224 GiB) | $1,267 | $341 | $774 | $1 | $2,383 |

### Pattern A by write volume

**Writes in A are set to the amount produced if the 2 TiB read often were saved again once a month (2 TiB a month, 20 TiB at 100 TiB).** No AWS documentation giving a general reference value for write volume was found (checked 2026-12-28), so the value is a placeholder. Values for other monthly write volumes (10 TiB, Multi-AZ, no savings):

| Writes per month | EFS Elastic (reference, NFS) | Of which write charges | FSx for ONTAP 128 MBps | FSx for Windows, HDD |
|---|---|---|---|---|
| 0.2 TiB | about $1,243 | $14 | about $1,467 | about $970 |
| 2 TiB | about $1,372 | $143 | about $1,469 | about $970 |
| 6 TiB | about $1,659 | $430 | about $1,474 | about $970 |
| 10 TiB | about $1,946 | $717 | about $1,479 | about $970 |

- EFS Elastic bills $0.07 per GB written. FSx for ONTAP and FSx for Windows do not bill by write volume within the provisioned throughput capacity. The increase on FSx for ONTAP is capacity pool write requests
- Above about 3.4 TiB of writes a month, EFS (reference) exceeds FSx for ONTAP
- EFS Elastic also bills metadata reads and writes (listing, creating, renaming) as reads and writes. Data operations are metered at a minimum of 32 KiB each and metadata operations at 4 KiB ([How Amazon EFS reports file system and object sizes](https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html), checked 2026-12-28). On a share with many small files, the billed amount exceeds the bytes written
- Replicating to another EFS with EFS Replication also bills writes on the destination ([Amazon EFS pricing](https://aws.amazon.com/efs/pricing/)). Data that moves to IA incurs IA writes ($0.012 per GB, Price List API, retrieved 2026-12-28)
- More writes grow backup storage on every service. FSx for ONTAP snapshots and FSx for Windows shadow copies also use file system capacity. None of these are in the estimate
- Estimate your own share's write volume from the write statistics of the file server before migration, or from the size of incremental backups

---

## How each service feels in use

**The wait for cold data and the number of I/Os you can issue at once differ by service.**

| Aspect | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| Reading cold data | IA and Archive: tens of milliseconds to the first byte | Capacity pool: tens of milliseconds. Measured with tiering policy `All`, the median latency was 25 to 30 ms (queue depth 4 and up) | There is no cold class. The User Guide gives single-digit milliseconds for HDD |
| Issuing I/O in parallel | As documented for EFS | IOPS grew with queue depth (73 to 7,893 IOPS) | SSD stops at the SSD IOPS. HDD stopped at about 160 IOPS and did not grow with depth |
| File or block | Moves per file | Moves per block. Under `Auto`, only blocks read randomly go back to SSD (sequential reads stay cold) | No such distinction |

The HDD and tiering policy `All` figures come from running the same tests as on SSD in the Tokyo Region ([verified note](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語)). They are one run each and not general limits. **The file-versus-block difference showed up in the measurements like this.** With return on first access, EFS returned the whole file to Standard even for a 1 MiB partial read, and with no return the file stayed in IA and Archive. FSx for ONTAP `Auto` with the `default` retrieval policy returned only the 64 KiB position that was read to SSD speed, and the neighbors stayed cold. One or two runs each ([EFS measurement](../../../ja/domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) (日本語), [FSx for ONTAP measurement](../../../ja/domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) (日本語)).

---

## Per-volume tiering policy and performance on the same tests

**FSx for ONTAP lets you choose the tiering policy per volume; on FSx for Windows every share is on the same tier.** Only FSx for ONTAP can hold hot data on SSD and cold data on a cheaper tier in one file system.

![A diagram of an SMB client reaching FSx for ONTAP, with volume A (tiering policy None), volume B (Auto) and volume C (All), and FSx for Windows, where every share is on one tier (SSD or HDD)](../../../_assets/images/fsx-tiering-per-volume-en.svg)

The figure carries the same information as the next table ([dark theme](../../../_assets/images/fsx-tiering-per-volume-en-dark.svg), [Japanese](../../../_assets/images/fsx-tiering-per-volume.svg)).

| Point | FSx for ONTAP | FSx for Windows |
|---|---|---|
| Unit that picks the tier | Volume (`None`, `Auto`, `All`, `Snapshot Only`) | The whole file system (SSD or HDD) |
| Hot data on SSD | A volume with `None` | An SSD file system |
| Cold data on a cheaper tier | A volume with `Auto` or `All` | No setting; split into separate file systems |
| Things to operate | Policy, cooling period and retrieval policy per volume | The tier, once at creation |

**On the same day, with 256 MBps and 1,024 GiB of SSD, FSx for ONTAP with tiering policy `None` gave higher IOPS than FSx for Windows SSD.** Each is one measurement and not a general limit ([verified note](../../../ja/domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md) (日本語)).

| Test (8 KiB and others, write-through) | FSx for ONTAP (`None`) | FSx for Windows (SSD, 12-26) |
|---|---|---|
| 4 KiB random write | 16,394 IOPS | 3,112 IOPS |
| Concurrent I/O to eighty 1 GiB files | 46,416 IOPS | 3,124 IOPS |
| 8 KiB random, queue depth 32 | 4,154 IOPS | 919 IOPS (the 12-21 run gave 3,116 IOPS) |
| Right after a write-back write | 4,345 IOPS | 923 IOPS |

![IOPS at queue depths 1, 8 and 32. FSx for Windows SSD stays near 920 in the 12-26 run and near 3,100 in the 12-21 run. Tiering policy None gives 3,170, 3,793 and 4,154. Tiering policy All gives 73, 1,695 and 7,893. HDD stays near 165.](../../../_assets/images/charts/chart-tiering-none-queue-depth-en.svg)

The figure carries the same numbers as the table in the [verified note](../../../ja/domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md) (日本語) ([dark theme](../../../_assets/images/charts/chart-tiering-none-queue-depth-en-dark.svg), [Japanese](../../../_assets/images/charts/chart-tiering-none-queue-depth.svg)). When I ran the same 21 tests twice on FSx for Windows SSD, the tests that dropped differed between runs. Tiering policy `None` keeps cold data on SSD too, so its monthly cost is configuration A, about $4,033. A [design sketch](../../../ja/domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md) (日本語) shows how to build this placement in one file system. I did not measure a file system that holds all three policies at once.

---

## How to choose

**When the cold share is large, a service with tiering lowers the monthly cost. When the share is small and you need SMB and Windows features, the FSx for Windows monthly cost does not depend on it.**

| Situation | Option | What to check |
|---|---|---|
| Cold data is 5 to 80% and you want storage cost to fall automatically | EFS or FSx for ONTAP | How often cold data is read (reprocessing, embedding generation) and whether tens of milliseconds of wait is acceptable |
| You mainly use Windows features (DFS-R, Windows ACLs, existing AD operations) | FSx for Windows | How much throughput to provision. Whether HDD is enough or SSD is needed |
| You need SMB and also want lower cost for cold data | FSx for ONTAP | The minimum configuration (for example SSD 1,024 GiB) and operating SSD at 80% usage or less |
| Hot and cold data are mixed, and clients use SMB | FSx for ONTAP (tiering policy per volume) | How to split volumes, when `Auto` starts moving data (SSD use above 50%), and that throughput capacity is shared by all volumes |
| There is almost no cold data | All three can work | The minimum configuration and provisioned billing (EFS starts from zero; FSx for ONTAP and FSx for Windows start from the provisioned amount) |

**Every option has constraints.** EFS bills reads and writes in proportion to volume, and once you use Archive you cannot return to Bursting or Provisioned. FSx for ONTAP has a monthly minimum configuration, and tiering policy `Auto` does not run when SSD usage is 50% or less. FSx for Windows has no tiering and cannot reduce capacity. This does not say which service is better.

---

## Checks before estimating

1. **Cold share**: take the distribution of last access dates from the file server audit logs or access times. Without a share, you cannot estimate the tiering effect
2. **How often and how much cold data is read**: reprocessing, embedding generation, full antivirus scans. EFS bills GB read, FSx for ONTAP bills requests, FSx for Windows bills 0
3. **Required throughput and how it is billed**: FSx for Windows and FSx for ONTAP bill what you provision. EFS Elastic bills data read and written (reads $0.04 / GB, writes $0.07 / GB). Estimate monthly data read and written and the peak demand, and look them up in [Throughput and IOPS billing](#throughput-and-iops-billing). On EFS, moving much data to IA lowers the Bursting and Provisioned baseline
4. **Performance floor**: FSx for Windows HDD has 12 baseline and 80 burst IOPS per TiB. When burst credits run out it drops to baseline, so a share with many concurrent I/Os needs SSD
5. **Capacity changes**: FSx for Windows cannot reduce capacity. Before provisioning generously, check how fast you can add (10% or more per step, 6 hours apart)

---

## What was not measured

- EFS billed amounts (access charges and tiering charges), and the time until a file that returned to Standard moves to IA again (Reason: time. What was measured is in the verified notes)
- Savings from deduplication (Reason: out of scope. I quoted the User Guide value)
- Read times on S3 Standard-IA, S3 Glacier Instant Retrieval and S3 Intelligent-Tiering (Reason: out of scope. Verifying needs the same data in each storage class, read three times with the seven-operation scripts)
- How the FSx for ONTAP capacity pool operation counts map to billed requests (Reason: time. The operation counts are in the verified note; billing takes days to appear)
- Data transfer and backup costs (Reason: out of scope. Not in the estimate)
- The S3 request price when reading through FSx for ONTAP S3 Access Points (Reason: time. The FSx for ONTAP pricing page only refers to S3 pricing)
- Tiering policy `Auto` on SMB with the 21 tests, and one file system that holds all three policies at once (Reason: budget and time)
- Monthly cost of third-generation FSx for ONTAP (Reason: out of scope)

---

## Primary sources consulted

| Source | What I used | Date checked |
|---|---|---|
| [Managing storage on FSx for Windows File Server](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html) | Storage types, HDD to SSD change, increase-only capacity, deduplication savings | 2026-12-26 (full text) |
| [FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html) | HDD disk IOPS (12 baseline and 80 burst per TiB), HDD latency, recommended minimum throughput | 2026-12-26 (full text) |
| AWS Price List API (`AmazonFSx`, `Asia Pacific (Tokyo)`, `Windows`) | FSx for Windows unit prices. Published 2026-12-22, effective 2026-12-01 | 2026-12-26 |
| [Choosing between Amazon EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md) | EFS and FSx for ONTAP unit prices, tiering mechanisms, estimate assumptions | 2026-12-25 |
| AWS Price List API (`AmazonFSx` and `AmazonS3`, `Asia Pacific (Tokyo)`) | FSx for ONTAP capacity pool request prices, S3 Standard and Standard-IA storage, GET and PUT prices | 2026-12-28 |
| [Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html) | Use from Microsoft Windows isn't supported; default Provisioned quota | 2026-12-28 |
| [Amazon EFS and Amazon FSx for Windows (comparison page)](https://aws.amazon.com/compare/efs-and-fsx-for-windows/) | FSx for Windows listed for Windows file shares | 2026-12-28 |
| [What is FSx for Windows File Server?](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html) | HDD designed for departmental shares and home directories | 2026-12-28 |
| [FSx for Windows File Server quotas](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/limits.html) | Maximum storage capacity per file system (64 TiB) | 2026-12-28 (full text) |
| [FSx for Windows File Server pricing](https://aws.amazon.com/fsx/windows/pricing/) | Typical deduplication savings | 2026-12-28 |
| [Managing storage capacity (FSx for ONTAP)](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html) | Typical storage-efficiency savings | 2026-12-28 |

---

## As-of date

Information as of 2026-12-26. **Features and prices change.** Check each source's current version before using this for design.

---

## Related documents

- [Comparison matrices](../../../ja/reference/comparison/README.md) (日本語): hub for this directory
- [Choosing between Amazon EFS and FSx for ONTAP](efs-and-fsx-for-ontap-selection.md): the two-service comparison including freshness, recovery points, and tamper resistance
- [Comparing tiering policies](../../../ja/reference/comparison/tiering-policies.md) (日本語)
- [Comparing file storage options](../../../ja/reference/comparison/file-storage-options.md) (日本語)
- [Billing splits into "provisioned" and "consumed"](../../domains/cost/notes/provisioned-versus-consumed.md)
- [How tiering policy All and FSx for Windows HDD differ from SSD in the same tests](../../../ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) (日本語)
- [How FSx for ONTAP with tiering policy None compares with FSx for Windows SSD on the same tests](../../../ja/domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md) (日本語)
- [Choosing None, Auto and All per volume in one FSx for ONTAP file system](../../../ja/domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md) (日本語)
- [A test environment that runs VDI FSLogix profiles on FSx for ONTAP and FSx for Windows under the same conditions](../../../../examples/vdi-fslogix/README.md) (日本語): performance, DFS and failover results for profiles on SMB
- [Evidence policy](../../evidence-policy.md)

---

[🏠 Repository home](../../README.md) | [Reference](../../../ja/reference/README.md) | [Comparison matrices](../../../ja/reference/comparison/README.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/reference/comparison/file-storage-tiering-and-cost.md) | [English](file-storage-tiering-and-cost.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
