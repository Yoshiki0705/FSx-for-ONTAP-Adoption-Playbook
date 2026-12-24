---
title: File-protocol resource map — the official sources to read first, and where they disagree
lifecycle: [assess, design, build]
domains: [performance, multiprotocol-identity, data-utilization, cost]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-it-works-fsx-ontap.html
lang: en
---
# File-protocol resource map

[🏠 Repository home](../README.md) | [Reference](../../ja/reference/README.md)

---

## Conclusion

**The primary sources for file protocols are split across a separate guide for each service.** Checking one NFS version means opening the Amazon EFS quotas page, the Amazon S3 Files unsupported-features page and the Amazon FSx for NetApp ONTAP "how it works" page separately.
**This index puts them on one page.** It is the file-side counterpart of the [block storage resource map](../../ja/reference/block-storage-resource-map.md) (日本語).
**The sources were not collected by hand.** [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) extracted by script the URLs that its prose actually cites (commit `0705ae5`, 119 URLs), and this repository sorted them into its own section structure. **A hand-written table drifts because only one side gets updated, so the export is generated.**
**All 119 URLs returned HTTP 200 on 2026-09-06.** No page was unreachable. Read [How reachability was checked, and its limits](#how-reachability-was-checked-and-its-limits) before relying on that: one check is not evidence that a page is alive.
> **Tier**: `documented`. The point of each row rests on what its source states (checked on 2026-09-06). **This repository has not re-measured any of it.** The measurements belong to the repository they were exported from. The division of responsibility is in the [cross-repository citation index](../../ja/reference/cross-repo-index.md) (日本語).

---

## Reading order

```mermaid
graph TD
    START[Decided to serve files] --> PROTO{Check the protocols you need}
    PROTO --> ONTAP1["AWS: How FSx for ONTAP works<br/>NFS v3-v4.2 and SMB"]
    PROTO --> EFS1["AWS: EFS quotas<br/>No NFSv3, no Windows"]
    PROTO --> S3F1["AWS: S3 Files quotas<br/>NFSv4.1 and 4.2, no nconnect"]

    ONTAP1 --> PERF{Check the shape of the limits}
    EFS1 --> PERF
    S3F1 --> PERF
    PERF --> P1["AWS: FSx for ONTAP performance<br/>Three performance characteristics"]
    PERF --> P2["AWS: EC2 network bandwidth<br/>5 Gbps full duplex per flow"]
    PERF --> P3["AWS: EFS managing throughput<br/>Quotas change with the mode"]

    P1 --> ID{Check the permission model}
    P2 --> ID
    P3 --> ID
    ID --> NA1["NetApp: security styles<br/>Downsides of Mixed are in a KB"]
    ID --> AWS2["AWS: SMB workgroup setup<br/>NTLM only, no Kerberos"]

    NA1 --> CACHE{Caching and replication}
    AWS2 --> CACHE
    CACHE --> NA2["NetApp: FlexCache support table<br/>Origin and Cache differ"]
    CACHE --> NA3["NetApp: FlexCache sizing<br/>Origin-side resource needs"]

    NA2 --> OPS{Operations}
    NA3 --> OPS
    OPS --> RP["re:Post: snapshots consume free space"]
    OPS --> KB["NetApp KB: volume autosize"]
```

**The same order is written as a table**, so it can be followed where the diagram does not render.

| # | What to decide | Read first |
|---|---|---|
| 1 | The protocols you need | The protocols each service supports (the "Protocol" rows under [primary sources for carrying out the steps](#primary-sources-for-carrying-out-the-steps)) |
| 2 | The shape of the limits | Whether a limit applies per client, per flow or per file system (the "Limit" rows of the same tables) |
| 3 | The permission model | Security styles and identity mapping ([NetApp documentation](#netapp-documentation-for-checking-ontap-behavior)) |
| 4 | Caching and replication | The FlexCache support table and sizing (same section) |
| 5 | Reaching it from outside AWS | Direct Connect and AWS Interconnect ([routes](#primary-sources-for-reaching-fsx-for-ontap-from-outside-aws)) |
| 6 | What you hit first in operation | Capacity and snapshots (the re:Post section, and "Clones and capacity" in the NetApp documentation) |

---

## Primary sources for carrying out the steps

### Amazon S3 Files

**General availability was in 2026-04, and the documentation is split across 10 pages.** Supported protocols and unsupported features are on different pages.

| Kind | Resource | Point |
|------|----------|------|
| Overview | [AWS: Working with Amazon S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files.html) | The architecture and how 128 KiB is handled. **It presents a bucket as an EFS file system**, and Amazon EFS is the foundation |
| Constraints | [AWS: Unsupported features, limits, and quotas](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-quotas.html) | **Supports NFSv4.1 and NFSv4.2.** ACLs, Kerberos, mandatory locking, `nconnect` and optional NFSv4.2 features are unsupported. **The feature description page also lists v4.0, so the two pages disagree** ([below](#discrepancies-between-sources)) |
| Prerequisites | [AWS: Prerequisites for S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) | It must be a general purpose bucket. **S3 versioning on the linked bucket is required** |
| Synchronization | [AWS: Synchronization](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html) | Bucket to file system follows S3 event notifications and normally takes seconds. **Some changes are reflected and some are not, and that affects the design** |
| Procedure | [AWS: Mounting S3 file systems on Amazon EC2](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html) | Mount procedure |
| Limits | [AWS: Performance specifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html) | Time and limits for each direction of synchronization |
| Billing | [AWS: Metering](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html) | **Data streamed directly from the bucket does not incur file-system data charges.** The billing boundary is here |
| Operations | [AWS: S3 Files best practices](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html) | A growing `PendingExports` signals a backlog <!-- allow:sales-vocabulary - exact external title --> |

### Amazon EFS

| Kind | Resource | Point |
|------|----------|------|
| Protocol | [AWS: What is Amazon EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html) | **NFSv4.0 and NFSv4.1.** It is also the foundation of S3 Files |
| Constraints | [AWS: Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html) | **NFSv2 and NFSv3 are unsupported. ACLs, Kerberos and mandatory locking are unsupported. Use from Windows is unsupported.** The per-client read and write total is 500 MiBps, and **1,500 MiBps applies only with Elastic throughput and EFS client 2.0 or later, or the EFS CSI driver** |
| Constraints | [AWS: Using NFS to mount EFS file systems](https://docs.aws.amazon.com/efs/latest/ug/mounting-fs-old.html) | **`nconnect` is unsupported. Mounting from EC2 running Windows is unsupported** (this row is the basis for "EFS does not support SMB") |
| Limits | [AWS: Managing file system throughput](https://docs.aws.amazon.com/efs/latest/ug/managing-throughput.html) | **The per-client quota changes with the throughput mode.** This is why a plain mount and the mount helper get different allowances |
| Operations | [AWS: Amazon EFS performance tips](https://docs.aws.amazon.com/efs/latest/ug/performance-tips.html) | Mount options that disable the attribute cache have a large effect on performance |

### FSx for ONTAP

| Kind | Resource | Point |
|------|----------|------|
| Protocol | [AWS: How Amazon FSx for NetApp ONTAP works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-it-works-fsx-ontap.html) | **NFS v3 / v4.0 / v4.1 / v4.2 and SMB. iSCSI and NVMe/TCP from the same file system** |
| Protocol | [AWS: Accessing your FSx for ONTAP data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html) | Supported clients and the SVM endpoint types |
| Limits | [AWS: FSx for ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) | **Performance divides into three characteristics** (network I/O, cache size, disk I/O). The first two are decided by throughput capacity alone |
| Limits | [AWS: Availability and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) | Throughput options for each generation |
| Capacity | [AWS: Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html) | Typical savings rates by workload are published |
| Capacity | [AWS: Managing volumes (storage efficiency)](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html) | How tiering to the capacity pool relates to efficiency |
| Billing | [AWS: FSx for ONTAP billing](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/FSxONTAP-Billing.html) | **SnapLock is a separate license item.** The list of billing items differs in granularity from the blog |
| Protection | [AWS: Protecting your data with volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html) | The scope of volume backups |
| Protection | [AWS: DeleteVolumeOntapConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_DeleteVolumeOntapConfiguration.html) | **The default for the final backup on volume deletion cannot be read from the API reference.** The source repository observed that 4 backups remained after teardown, and treats the default as unconfirmed |
| Cache | [AWS: Replicating with FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-flexcache.html) | Where FlexCache sits on FSx for ONTAP |
| Cache | [AWS: Creating a FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-flexcache.html) | **Creation requires advanced privilege.** Some operations do not go through with the default `fsxadmin` role |
| SMB | [AWS: SMB server workgroup setup](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/smb-server-workgroup-setup.html) | **Workgroup mode is NTLM only and does not support Kerberos.** This is the ceiling when serving SMB without AD |
| ONTAP tools | [AWS: Managing resources using NetApp applications](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html) | The boundary between what AWS manages and the ONTAP-side tools |

### FSx for ONTAP S3 Access Points

**For reading files through the S3 API, the support table and the constraints are on separate pages.**

| Kind | Resource | Point |
|------|----------|------|
| Constraints | [AWS: Restrictions, limitations, and naming rules](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-point-for-fsxn-restrictions-limitations-naming-rules.html) | Planning-stage constraints such as same account and same Region |
| Support table | [AWS: Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html) | Which S3 operations go through. **AWS itself states that this table is a partial list. A "list of unsupported operations" built from it is not exhaustive.** The differences that change a design, with their check dates, are in [differences that change a design when reading the support table](../../ja/domains/data-utilization/notes/s3-access-point-constraints.md#対応表を読むときに設計を変える差分) (日本語). **Rows move**: `Presign` changed from unsupported to Supported |
| Authorization | [AWS: Managing access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html) | **Both the AWS side and the ONTAP side must allow the request** (two-layer authorization) |
| Referencing | [AWS: Referencing access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/referencing-access-points-for-fsxn.html) | The reference format as a virtual-hosted-style URI |
| Network | [AWS: Configuring network access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) | VPC endpoint configuration |
| Triage | [AWS: Troubleshooting](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) | Symptoms and remedies |

### Amazon S3 primary sources

| Kind | Resource | Point |
|------|----------|------|
| Limits | [AWS: Performance design patterns for Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html) | 3,500 PUT/COPY/POST/DELETE and 5,500 GET/HEAD per second per prefix |
| Billing | [AWS: Lifecycle general considerations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-expire-general-considerations.html) | **Minimum storage duration.** 30 days for Standard-IA and One Zone-IA, 90 days for Glacier Flexible Retrieval, 180 days for Glacier Deep Archive |

### Client-side limits

| Kind | Resource | Point |
|------|----------|------|
| Limits | [AWS: Amazon EC2 instance network bandwidth](https://docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-network-bandwidth.html) | **5 Gbps full duplex per network flow.** A single connection of an FSx for ONTAP file protocol (NFS, SMB) hits this limit, which is separate from EFS's per-client quota |

### Example configurations by industry

| Kind | Resource | Point |
|------|----------|------|
| Case | [AWS: Deploying VDI for subsurface oil and gas](https://docs.aws.amazon.com/solutions/deploying-vdi-for-subsurface-oil-and-gas-on-aws/index.html) | Seismic data on S3, mounted over NFS from interpretation workstations |

---

## Primary sources for reaching FSx for ONTAP from outside AWS

**From on premises or another cloud, the route constrains you before the protocol does.** 10 of the 119 exported URLs belong here.

| Kind | Resource | Point |
|------|----------|------|
| Route | [AWS: Getting started with AWS Interconnect – multicloud](https://docs.aws.amazon.com/interconnect/latest/userguide/getting-started.html) | **Transit Gateway and virtual private gateway are both Regional**, and need a connection that serves that Region |
| Availability | [AWS: Regional availability (AWS Interconnect)](https://docs.aws.amazon.com/interconnect/latest/userguide/region-availability.html) | **For each other cloud, the usable Region pairs and whether the pairing is GA or preview differ.** The set of pairs grows, so do not write it from memory; read it each time you design. The same page also has a section for AWS Interconnect – last mile, which is a different service |
| Availability (checked summary) | [S3-Burst-on-ONTAP-Files: connectivity to other clouds](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/en/multi-cloud-connectivity.md) | A table checked weekly against the AWS page above, and the connection options for Google Cloud, Azure and OCI. **The check only reports differences as an issue; updating the table is manual. Treat the AWS page as authoritative for the list of pairs** |
| Encryption | [AWS: MAC Security in Direct Connect](https://docs.aws.amazon.com/directconnect/latest/UserGuide/MACsec.html) | MACsec is supported only on 10 Gbps and 100 Gbps connections |
| Procedure | [AWS: Getting started with MACsec](https://docs.aws.amazon.com/directconnect/latest/UserGuide/direct-connect-mac-sec-getting-started.html) | CKN / CAK setup procedure |

---

## AWS blogs that underpin design decisions

| Resource | Point |
|----------|------|
| [AWS: Enabling multiprotocol workloads with Amazon FSx for NetApp ONTAP](https://aws.amazon.com/blogs/storage/enabling-multiprotocol-workloads-with-amazon-fsx-for-netapp-ontap/) | The official explanation of serving the same data over NFS and SMB |
| [AWS: How to size an Amazon FSx for NetApp ONTAP file system](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) | **The cost components are broken down at a different granularity from the user guide.** You need to say which one you cited, including how SnapLock is handled |
| [AWS: How a customer reduced storage TCO by 28% with Amazon FSx for NetApp ONTAP](https://aws.amazon.com/blogs/storage/how-a-customer-reduced-storage-tco-by-28-with-amazon-fsx-for-netapp-ontap/) | **128 GB of RAM and 20 or more CPUs are strongly recommended on the FlexCache Origin side.** This is why a design that looks only at the Cache side fails <!-- allow:sales-vocabulary - exact external title --> |
| [AWS: Accelerating HiL testing for AV/ADAS with a hybrid cloud approach](https://aws.amazon.com/blogs/industries/accelerating-hil-testing-for-av-adas-with-a-hybrid-cloud-approach-aws-and-netapp/) | Driving logs gathered in S3 and replayed over NFS on HiL test benches |
| [AWS: EDA scale with FSx for NetApp ONTAP and IBM LSF](https://aws.amazon.com/cn/blogs/industries/eda-scale-with-fsx-for-netapp-ontap-and-ibm-lsf/) | Design-job input and output staged in S3 and processed by toolchains on NFS |

---

## NetApp documentation for checking ONTAP behavior

**Behavior that the AWS guides do not cover can be confirmed only here.** NetApp KB articles are included in this section.

### FlexCache

| Resource | Point |
|----------|-------|
| [NetApp: FlexCache supported and unsupported features](https://docs.netapp.com/us-en/ontap/flexcache/supported-unsupported-features-concept.html) | **Origin and Cache support different features.** Read this table before deciding what goes where |
| [NetApp: FlexCache sizing](https://docs.netapp.com/us-en/ontap/flexcache/sizing-concept.html) | Sizing guidance |
| [NetApp: FlexCache write-back guidelines](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-guidelines.html) | **Write-back needs ONTAP 9.15.1 or later, and 9.17.1P1 brought an important improvement.** A typical case of behavior changing by version |
| [NetApp: Enable FlexCache duality](https://docs.netapp.com/us-en/ontap/flexcache/enable-flexcache-duality.html) | **A configuration that allows ONTAP's own S3 access to a Cache volume** |

### Security style and identity

| Resource | Point |
|----------|-------|
| [NetApp KB: Disadvantages of the Mixed security style](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_the_disadvantages_of_the_Mixed_security_style) | **Read before choosing Mixed.** The disadvantages are listed |
| [NetApp: FPolicy configuration types](https://docs.netapp.com/us-en/ontap/nas-audit/fpolicy-config-types-concept.html) | Options for detecting changes on the server side, and their configuration types |

### ONTAP S3 (separate from FSx for ONTAP S3 Access Points)

**These are easy to confuse, so they are separated.** ONTAP acting as an S3 server itself is different from the AWS-side access point.

| Resource | Point |
|----------|-------|
| [NetApp: ONTAP version support for S3](https://docs.netapp.com/us-en/ontap/s3-config/ontap-version-support-s3-concept.html) | ONTAP itself acts as an S3 object server with its own dedicated buckets |
| [NetApp: S3 multiprotocol (NAS bucket)](https://docs.netapp.com/us-en/ontap/s3-multiprotocol/index.html) | **A form that lays an S3 namespace over an existing NFS or SMB volume** |
| [NetApp: NAS data requirements for client access](https://docs.netapp.com/us-en/ontap/s3-multiprotocol/nas-data-requirements-client-access-reference.html) | **Arbitrary object names cannot be used.** The S3 name limit is 1,024 bytes, and file-name and directory-name constraints apply |
| [NetApp: ONTAP S3 interoperability](https://docs.netapp.com/us-en/ontap/s3-config/ontap-s3-interoperability-concept.html) | Which other features can be used together |
| [NetApp: Removing a NAS bucket configuration](https://docs.netapp.com/us-en/ontap/revert/remove-nas-bucket-task.html) | Procedure for reverting |
| [NetApp: Learn about ONTAP S3 configuration](https://docs.netapp.com/us-en/ontap/s3-config/index.html) | Entry point to ONTAP S3 configuration (updated 2025-02-25). **The page itself says the content of TR-4814 was merged here in July 2024.** This row was added by the 2026-10 TR delegation and is not among the 119 exported URLs |
| [NetApp: Client protocols supported by Cloud Volumes ONTAP](https://docs.netapp.com/us-en/bluexp-cloud-volumes-ontap/concept-client-protocols.html) | ONTAP S3 is listed as a supported protocol |

### Clones and capacity

| Resource | Point |
|----------|-------|
| [NetApp: FlexClone concepts](https://docs.netapp.com/us-en/ontap/concepts/flexclone-volumes-files-luns-concept.html) | **Changes written to a clone are not shared** |
| [NetApp: Determining the space used by a FlexClone](https://docs.netapp.com/ja-jp/ontap/volumes/determine-space-used-flexclone-task.html) | How to check the capacity actually consumed |
| [NetApp: Splitting a clone from its parent](https://docs.netapp.com/ja-jp/ontap/volumes/split-flexclone-from-parent-task.html) | **A split is an explicit operation that ends sharing** (`volume clone split start`) |
| [NetApp: Prerequisites for `volume rehost`](https://docs.netapp.com/us-en/ontap/volumes/rehost-volume-another-svm-task.html) | **A clone and the parent of a clone cannot be rehosted.** A split comes first ([explanation](../domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md)) |
| [NetApp: Features not supported with rehost](https://docs.netapp.com/us-en/ontap/volumes/features-supported-volume-rehost-concept.html) | SVM DR / MetroCluster / SnapLock / FlexGroup / cloned volumes |
| [NetApp: Rehosting SAN volumes](https://docs.netapp.com/us-en/ontap/volumes/rehost-san-task.html) | **7 settings are lost after a rehost.** LUNs are kept but unmapped |
| [NetApp KB: ONTAP Space Usage](https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/ONTAP_Space_Usage) | The breakdown of capacity. **The first page to open when the numbers do not add up** |
| [NetApp KB: What is volume autosize](https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/What_is_volume_autosize_in_Data_ONTAP) | **A way around writes failing when capacity fills** |
| [NetApp KB: Efficiencies on blocks tiered to FabricPool](https://kb.netapp.com/Advice_and_Troubleshooting/Data_Storage_Software/ONTAP_OS/Does_ONTAP_apply_efficiencies_to_blocks_that_are_tiered-out_to_Fabricpool%3F) | Whether efficiency applies after tiering |
| [NetApp: Cautions when increasing the maximum directory size](https://docs.netapp.com/us-en/ontap/volumes/cautions-increasing-maximum-directory-size-concept.html) | **The downsides of raising it are stated explicitly** |

### Encryption in transit

| Resource | Point |
|----------|-------|
| [NetApp: Preparing for IPsec](https://docs.netapp.com/us-en/ontap/networking/ipsec-prepare.html) | **ONTAP 9.8 or later.** It covers IP traffic between clients and the SVM |
| [NetApp: Data replication encryption](https://docs.netapp.com/us-en/ontap-technical-reports/ontap-security-hardening/data-replication-encryption.html) | Cluster peering encryption. **ONTAP 9.6 or later, TLS 1.2 AES-256 GCM** |
| [NetApp: NFS over TLS overview](https://docs.netapp.com/us-en/ontap-technical-reports/nfs-tls/nfs-tls-overview.html) | **Introduced in ONTAP 9.19.1.** NetApp lists ONTAP for cloud as unsupported in its prerequisites, and whether it works on FSx for ONTAP is unconfirmed ([summary](../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#nfs-over-tls-の位置づけと-fsx-for-ontap-での未確認の範囲) (日本語)). This row was added by the 2026-10 TR delegation and is not among the 119 exported URLs |

### NFSv4.x versions and feature differences

**The rows in this section were added by the 2026-10 TR delegation and are not among the 119 exported URLs.** The count above is unchanged. The TRs describe ONTAP in general; whether the same holds on FSx for ONTAP is in the last row below.

| Resource | Point |
|----------|-------|
| [TR-4067: NFS in NetApp ONTAP](https://www.netapp.com/pdf.html?item=/media/10720-tr-4067.pdf) (June 2023), "NFSv4.x considerations" | How to enable NFSv4.x (ID domain, per-version ACL options `-v4.0-acl` / `-v4.1-acl`). **A client negotiates the highest version the NFS server supports** |
| TR-4067, "NFSv4 delegations" | The per-version delegation options are **disabled by default**. The TR says **delegations do not cache metadata, so the effect is small for workloads with many files** |
| TR-4067, "NFSv4.1 features" | In NFSv4.1 the delegation callback uses the same TCP connection as ordinary requests (NFSv4.0 uses a separate connection) |
| TR-4067, "NFSv4.2" | NFSv4.2 has no option of its own to enable it; it is enabled and disabled together with `-v4.1`. **The TR says there is no performance difference between NFSv4.1 and NFSv4.2.** Labeled NFS needs ONTAP 9.9.1 or later |
| [TR-4962: NFSv4.2 extended attributes](https://www.netapp.com/pdf.html?item=/media/84595-tr-4962.pdf) (ONTAP 9.12.1, April 2023) | Extended attributes (xattr) need both NFSv4.1 and `v4.2-xattrs`, both enabled by default, per SVM. **xattr is different from NFSv4 named attributes** |
| "Wsize/rsize" in the client-side recommendations of TR-4067 | At mount time the client matches rsize and wsize to the `-tcp-max-xfer-size` value. **The ONTAP default is 64K and the maximum that can be set is 1MB. The default is not a ceiling.** The reason a measurement showed 65536 is in the [verification status of S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification-status.md) (日本語) |
| [S3-Burst-on-ONTAP-Files: perf-matrix-results.md](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md) (日本語) | The measurement showing that the NFS version did not decide throughput, and the reservation that NFSv4.0 with `nconnect` working is not a basis for a production configuration. The values are not copied here |
| [S3-Burst-on-ONTAP-Files: protocol-matrix-efs-vs-ontap.md](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/protocol-matrix-efs-vs-ontap.md) (日本語) | An observation that `nconnect` connections opened even with NFSv4.0. **It is not a statement of support** |
| [AWS: Accessing your FSx for ONTAP data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html) | FSx for ONTAP supports NFS v3, v4.0, v4.1 and v4.2. **Whether delegations, NFSv4 ACLs, xattr and labeled NFS each work on FSx for ONTAP is unconfirmed** (searched for in the AWS documentation on 2026-10-02 and not found) |

### Confirming that a command exists

| Resource | Point |
|----------|-------|
| [NetApp: ONTAP CLI command reference](https://docs.netapp.com/us-en/ontap-cli/) | **Where to look up whether a command exists.** On FSx for ONTAP some commands cannot be run with the `fsxadmin` role, so existing and being runnable are different |

---

## re:Post for when you are stuck

| Resource | Point |
|----------|-------|
| [AWS re:Post: Why snapshots consume free space](https://repost.aws/knowledge-center/fsx-ontap-correct-snapshot-spill) | **The conditions under which space is not released after deletion.** The first page to read when capacity fills and writes fail |
| [AWS re:Post: Managing FSx for ONTAP S3 Access Points in a centralized VPC endpoint architecture](https://www.repost.aws/articles/ARIOhwOHPMSOupacb7AbcdAQ/managing-fsxn-s3-access-points-in-centralized-vpc-endpoint-architectures) | The context of intermittent `AccessDenied`. **The source repository did not isolate the cause and treats it as unconfirmed. Do not use it to assert a cause** |

---

## Public IaC and samples for automation

| Resource | Point |
|----------|-------|
| [auto_vdbench](https://github.com/shuichi-taketani/auto_vdbench) | A wrapper for Oracle VDBENCH. **The tool the source repository used to measure NFS and SMB.** Parameters cannot be passed from the command line |
| [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | Industry use cases and implementation patterns for S3 Access Points. **Documents relevant to this index**: `docs/s3ap-authorization-model.md` (authorization model), `docs/s3ap-compatibility-notes.md` (compatibility), `docs/flexcache-poc-checklist.md` (PoC phases) |
| [Same: correction to the FPolicy and S3 Access Points coverage](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/errata-fpolicy-s3ap-coverage.md) (日本語) | **Blocking with FPolicy does not hold for writes that arrive through an S3 Access Point.** Published as a correction to an article |
| [Same: FlexCache and S3 Access Points support matrix](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/support-matrix-fsx-ontap-flexcache-s3ap.md) (日本語) | **Whether something works on a managed service cannot be decided from the ONTAP version alone.** Confirm it in a real environment in a PoC |

**This repository has digests of the authorization model and the S3 Access Points constraints.** Reading [S3 Access Point authorization design](../domains/security-governance/notes/access-point-authorization-layers.md) and [S3 Access Points are not "usable as S3"](../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) first is faster.

> **If the citation gate fails on the FPolicy correction, suspect progress on the ONTAP side first.** The probe for this row (`書き込みが S3 Access Point 経由で届く場合には成り立たない`) is registered in the [citation index](../../ja/reference/cross-repo-index.md) (日本語) as `retraction`, and **the most likely cause of it firing is that a later ONTAP started to accept `s3` as an FPolicy event protocol.** Today only `cifs` / `nfsv3` / `nfsv4` are accepted and `s3` is rejected. **If so, what happened is progress, not a retraction, and the correction document is not at fault**, but the wording of this index would still need rewriting. **Because the role name points only to "retraction", check this possibility before starting an investigation.** The source repository gave advance notice of it.

---

## Availability announcements (What's New)

**This section is not in `block-storage-resource-map.md`.** Announcements of availability, GA and preview are not primary sources, product pages or pricing, so they get their own section.

**The Interconnect and OCI NetApp Storage Service rows were checked on 2026-12-06.** Most announcements are AWS What's New posts, and the 2026-09 row alone is an Oracle announcement. The review deadline for these two rows is in the table of [tracked external sources](../../ja/reference/external-sources.md) (日本語), and a weekly check reports when it passes.

| Date | Resource | Point |
|---|----------|------|
| 2026-04 | [Amazon S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/) | **34 Regions at GA.** The source repository created, mounted and deleted a file system in ap-northeast-1 |
| 2026-04 | [GA of AWS Interconnect – multicloud](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-announces-ga-AWS-interconnect-multicloud/) | **Google Cloud was the only partner at GA.** Microsoft Azure and OCI were announced for later in 2026 |
| 2026-05 | [Same: OCI preview](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-announces-AWS-interconnect-multicloud-oci-preview/) | The start of the preview |
| 2026-07 | [Same: OCI GA](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-announces-AWS-interconnect-multicloud-OCI-GA/) | **The interval from preview to GA can be read here** (2026-05 to 2026-07). At GA there was one Region pair (us-east-1 and OCI Ashburn) |
| 2026-08 | [Same: Microsoft Azure preview](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-announces-AWS-interconnect-multicloud-microsoft-azure-preview/) | **This was a preview.** GA is in the 2026-11 row below, and one of the 4 Regions listed for the preview is not in GA. Do not build a design on something that is still in preview |
| 2026-09 | [Oracle: announcement of OCI NetApp Storage Service](https://www.oracle.com/news/announcement/netapp-and-oracle-to-launch-fully-managed-cloud-storage-service-for-demanding-ai-and-enterprise-workloads-2026-09-29/) | **An announcement only; it is not yet available.** GA is planned "within the next 12 months", and no Region has been published. Oracle attaches a disclaimer that this is product direction and not a commitment to deliver. One news report says it is in preview with a limited set of users, but the announcement itself does not say so. **Do not build a design on it, and put it in a diagram only when it is labeled as planned** |
| 2026-11 | [Same: Microsoft Azure GA](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-announces-AWS-interconnect-multicloud-azure-ga/) | **The GA Regions are us-east-1, ap-southeast-2 and eu-central-1.** AWS can now connect to Google Cloud, Azure and OCI with the same procedure. Read each cloud's Region pairs from the availability row in [the routes section](#primary-sources-for-reaching-fsx-for-ontap-from-outside-aws) |
| 2024-12 | [AWS Direct Connect location (Osaka)](https://aws.amazon.com/about-aws/whats-new/2024/12/aws-direct-connect-location-osaka-japan/) | A location was added |

---

## Where to check unit prices and availability locations

**No numbers are written in this section.** They get revised, so the treatment is the same as the [block side](../../ja/reference/block-storage-resource-map.md) (日本語), which fetches them from the Price List API and writes them with a date. The source repository also holds its cost model in code and does not take it from product pages.

| Resource | What to check |
|----------|------|
| [AWS: FSx for ONTAP pricing](https://aws.amazon.com/fsx/netapp-ontap/pricing/) | **The pricing is not the same as for an S3 bucket.** SSD capacity, capacity pool, SSD IOPS and throughput capacity are separate items |
| [AWS: Amazon S3 pricing](https://aws.amazon.com/s3/pricing/) | **Charges for transition requests.** Moving data with a lifecycle rule also incurs request charges |
| [AWS: Amazon S3 FAQs](https://aws.amazon.com/s3/faqs/) | **The minimum billable object size.** It is 128 KB for Standard-IA, so a 6 KB object is billed as 128 KB |
| [AWS: Direct Connect locations](https://aws.amazon.com/directconnect/locations) | The list of locations |
| [AWS: AWS Interconnect – multicloud](https://aws.amazon.com/interconnect/multicloud/) | The scope of the feature |

---

## Discrepancies between sources

**Judgments are written out here.** Which source was taken, or deliberately not taken, is stated.

| # | Point | Discrepancy | How this repository handles it |
|---|---|---|---|
| 1 | Whether there is an NVMe read cache | The performance specification table for "other Regions" has no NVMe cache column, while the deployment-types section says "an NVMe read cache is attached to Single-AZ file systems with 2 GBps or more that were created on or after 2022-11-28". **Both are official AWS** | **Take the deployment-types section.** The source repository settled it by asking ONTAP directly (`external-cache` showed 0 records on a 128 MBps configuration and `is_enabled: true` on a 2048 MBps one), and [that record](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-iops-concurrency.md) (日本語) is what is cited. **It is not written as "the table just lacks a column".** Whether a missing column means "not documented" or "unsupported" changes the conclusion, so it is left as a discrepancy |
| 2 | The write limit of 6,144 MBps on the second generation | The general rule (writes are one third of throughput capacity, so 2,048) against 1,024 MBps for Single-AZ writes in the exceptions table | **No judgment is made.** The source repository's measured 2,063.00 MB/s agrees with the former within 5.6% and not with the latter, but the source repository also withholds judgment. Taking one side would contradict the cited record. **Do not cite it in the form "it reached twice the published value"** |
| 3 | Whether Amazon S3 Files supports NFSv4.0 | The list of constraints says "NFSv4.1 and NFSv4.2", and the feature description says "NFSv4.2, NFSv4.1 and NFSv4.0". **Both are official AWS** | **Take the narrower one (v4.1 / v4.2).** If only a v4.0 client is available, confirm on a real environment |
| 4 | The upper limit of Amazon EFS Provisioned throughput | The cost estimate assumed "Tokyo is in the lower group", but a 3,072 MiB/s request failed with `exceeds the maximum limit 1024.000000 MiB/s` | **Treat 1,024 MiB/s as a Service Quotas value and do not generalize it into a Regional limit.** The lesson is that having a table is not enough; check before running that the value you submit matches the table |
| 5 | Time to create an Amazon S3 Files file system | A published measurement article says "several minutes to a dozen or so". The source repository found it already available at the first poll, with a mount target in 77 seconds | **No judgment is made on which is representative.** The source repository created one file system only |
| 6 | The S3 Access Points operation support table | This is not a discrepancy but a property of the table. **AWS states that its support table is a partial list.** In addition, **rows move**: `Presign` changed from unsupported to Supported | **When using this table as the basis for "X cannot be done", state that it is not exhaustive and give the check date.** When citing a measurement that disagreed with the table, **look at which point in the table's history the measurement was made against** |
| 7 | The granularity of FSx for ONTAP billing items | The user guide billing page and the AWS Storage Blog sizing article list the cost components differently | **State which one was cited.** That SnapLock is a separate license item is on the user guide side |

---

## How reachability was checked, and its limits

**All 119 exported URLs returned HTTP 200 on 2026-09-06.** For that reason there is no section for unreachable pages.

**However, one check is not evidence that a page is alive.** During this check one blog post on `azure.microsoft.com` returned 503 and returned 200 on retry. **A 503 from a bot filter and a 404 for a removed page are different.** Recording "unreachable" from a single result would remove a live page from the text.

| What was checked | What was not checked |
|---|---|
| Each URL returns 200 including redirects (2026-09-06) | That the page content is the same as when the source repository cited it |
| A transient 503 was separated by retrying | That a redirect leads to the intended document (a 301 to a parent page still ends in 200) |

**The source repository does not judge reachability by machine.** A link that fails the external link check is removed from the text or replaced, which is the healthier arrangement for an index. A broken page is not kept in the index, so no candidates exist at export time.

---

## What the index leaves out

**19 of the 119 exported URLs are not included.** The reasons are below.

| Kind | Example | Reason |
|---|---|---|
| Multicloud connectivity pages of other clouds | Interconnect documentation of Azure, Google Cloud and Oracle | **For the route from outside AWS, the AWS-side primary sources are enough.** The facing side's procedures are material for whoever designs that side |
| Documentation of other clouds' file services | 3 Azure NetApp Files cache pages | **This index covers choosing files and protocols and does not list other clouds' service specifications.** The FlexCache claims for other clouds are in [the cross-cloud note](../../ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md#参照した公式ドキュメント) (日本語), which lists the primary sources there with check dates. Putting them here too would split the check dates of one source across 2 places. The entrances Azure NetApp Files offers, and the FSx for ONTAP features that play a similar role, are in [a separate note](../../ja/domains/data-utilization/notes/azure-netapp-files-entrances-and-fsx-ontap-equivalents.md) (日本語) |
| Icon packages for diagrams | Each cloud's architecture icons | Not documentation |
| Meta documents on conventions and specifications | Keep a Changelog, llms.txt, Contributor Covenant | This repository has its own, and the index covers something else |
| General Linux man pages | `inotify(7)` | Not a primary source for file protocols |
| Personal blogs and community posts | A NetApp community blog, a zenn article | **They are not primary sources, so treat them claim by claim if cited.** Putting them in the index in bulk would mix the standing of sources |
| Links to this repository itself | 9 anchors into this repository | An index that points at itself takes the reader nowhere |

**The exclusion decisions are also built into the source repository's classifier.** Badge images, the Pricing Calculator and placeholders (strings like `http://<data-lif`) were dropped before export, which reduced the rows to delete by hand here.

---

## Notes for handing this to an AI agent

| Note | Reason |
|---|---|
| **This index is "where to read first", not the answer** | Each row's point is compressed to one line. Open the source before using it for a decision |
| **Treat "not supported" as a claim** | Amazon EFS NFSv4.2 is not written as "unsupported"; it is only absent from the list of supported protocols. **Asserting non-support from an absence in a list keeps asserting an old constraint after the feature is added** |
| **Do not separate numbers from their environment** | Every measured value belongs to the source repository, and its text states the date, Region, ONTAP version, generation, specified throughput, SSD, IOPS, object size and concurrency |
| **Do not take one side of a discrepancy** | #2 and #5 of [Discrepancies between sources](#discrepancies-between-sources) are not judged by this repository or by the source repository |
| **Do not treat a table marked as a partial list as exhaustive** | The S3 Access Points operation support table is one |

---

## Related documents

- [Reference](../../ja/reference/README.md) — the hub for this module
- [Block storage resource map](../../ja/reference/block-storage-resource-map.md) (日本語) — the same kind of index for the block side
- [Comparison of file storage options](../../ja/reference/comparison/file-storage-options.md) (日本語) — a selection made with this index's primary sources
- [Deciding which AWS file storage](../../ja/reference/decision-trees/file-storage-selection.md) (日本語) — the order of the selection judgment
- [Judging what a throughput figure measured](../../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — isolating limits
- [Industry resource map](../../ja/reference/industry-resource-map.md) (日本語) — an index entered by industry
- [Cross-repository citation index](../../ja/reference/cross-repo-index.md) (日本語) — how the source repository's measurements are cited
- [Evidence policy](../evidence-policy.md)

---

[🏠 Repository home](../README.md) | [Reference](../../ja/reference/README.md)
<!-- lang-switcher:start -->
🌐 [日本語](../../ja/reference/file-protocol-resource-map.md) | [English](file-protocol-resource-map.md) | [🏠 Repository home](../README.md)
<!-- lang-switcher:end -->
