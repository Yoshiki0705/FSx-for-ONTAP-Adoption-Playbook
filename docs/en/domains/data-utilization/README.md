# Domain — Data Utilization

---

How to use NAS-resident data from analytics, AI, and applications without multiplying copies of it.

---

## Read first

**This turns what you want to do into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you want to do | Read first | What it settles |
|---|---|---|
| **Reading or writing through the S3 API** | [An FSx for ONTAP S3 AP is not a drop-in for S3](../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | **same account and same region are design-time constraints, not deployment details** |
| **Feeding an AI or RAG pipeline** | [What flattened permissions mean](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#権限が平坦化されることの意味) (日本語) | **the original ACLs are not carried through.** Scoping has to be designed into the index (a metadata filter is a condition the caller attaches, not enforcement of permissions) |
| **Copying selected files between a bucket and the volume (uses other than archiving)** | [Which uses suit server-side copy through S3 Access Points, and which do not](../../../ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md) (日本語) | **if the data can be read directly, no copy is needed.** Attributes are not carried over, and objects in S3 Glacier Flexible Retrieval or Deep Archive must be restored before they can be copied back |
| **Checking whether the archive process of archiveless (users need not track where archived data is kept) suits your data: moving files to S3 Glacier storage classes and removing them from the volume** | [Archiveless: uses and integrations for moving files to S3 Glacier storage classes](../../../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | **the archive process (volume to S3 Glacier) suits only data that can lose its original path and can wait for a restore (minutes to 48 hours, depending on the storage class and retrieval tier).** For the ingest process (S3 to the volume), see [owner, ACL and audit for ingested files](../security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject). Files that must keep opening at their original path use capacity pool tiering instead. Most AWS services connect to the archive bucket, not to the access point |
| **Ingesting S3 objects into the volume under file permissions and audit** | [Owner, ACL and audit for files created by ingest (`CopyObject`)](../security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | **the owner is the user bound to the access point and the ACL is inherited from the destination parent.** The IAM caller is not in the ONTAP audit; CloudTrail records it when data events are configured |
| **Deploying or removing the S3 Access Points environment on an existing file system, SVM or volume (operators)** | [Deploy and teardown guide for operators](notes/s3ap-copy-env-operator-guide.md) | There are four forms. An access point on an existing volume needs the file system user it is authorized as; teardown removes only what the stack created |
| **Reading or changing that template and its scripts (developers)** | [Guide for developers](notes/s3ap-copy-env-developer-guide.md) | Three `Existing*Id` parameters decide the resources, and the scripts read the stack's outputs back to decide their scope |
| **Using an S3 Access Point the template created (users)** | [Guide for users](notes/s3ap-copy-env-user-guide.md) | Every request is authorized as one file system user, so the volume's permissions decide what can be read or written |
| **Avoiding another copy of the data** | [Three ways to avoid a copy](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#コピーを増やさない-3-つの手段) (日本語) | the three mechanisms and what each commits you to |

---

## Questions this module answers

Questions 7 to 16 of the Japanese module README have no English translation yet, so this table skips from 6 to 17.

| # | Question | Notes |
|---|---|---|
| 1 | What is and is not possible over the S3 API | [FSx for ONTAP S3 AP is not "S3 you can use as S3"](../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) |
| 2 | How to connect an analytics platform | [Connecting an analytics platform](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#分析基盤への接続) (日本語) |
| 3 | How to handle permissions in AI / RAG | [What flattened permissions mean](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#権限が平坦化されることの意味) (日本語) |
| 4 | What a copy-minimizing design looks like | [Three ways to reach data without copying](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#コピーを増やさない-3-つの手段) (日本語) |
| 5 | Where read acceleration is worth applying | [When FlexCache helps](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#flexcache-が効く条件) (日本語) |
| 6 | Which path exposes data to end users over a browser or SFTP | [Four paths end users take to the data](../../../ja/playbooks/02-design/notes/how-end-users-reach-the-data.md) (日本語) |
| 17 | Which industries' uses fit moving rarely accessed files to S3 Glacier storage classes and removing them from the volume, and which AWS services and products connect | [Uses and integrations for moving files to S3 Glacier storage classes](../../../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |

---

## Working implementations — related repositories

Reference architectures that implement the concepts in this module. When you need concrete code beyond the knowledge notes, start here.

| Project | What it does | Stack |
|---|---|---|
| [S3 Burst on ONTAP Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | Collect via S3 API, consume via FlexCache NFS/SMB. No copy job, p50 8 ms propagation. Suited for HiL test benches, EDA, rendering, IoT | CFn + SAM. [Blog post](https://hakobiya.hatenablog.com/entry/fsxn-s3burst-flexcache-collect-s3-consume-files) (日本語). Follow-ups: [Part 2, the ceilings of three paths](https://hakobiya.hatenablog.com/entry/fsxn-s3burst-throughput-ceilings-three-paths) (日本語), [Amazon S3 Files measured for speed and monthly cost](https://dev.to/aws-builders/i-measured-the-speed-and-monthly-cost-of-amazon-s3-files-which-lets-you-use-s3-as-files-and-how-1970) |
| [File Portal UI (Amplify Gen2)](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/amplify-portal) | Browser access to NAS files without VPN + AI processing (classification, anomaly detection, semantic search). Works alongside Nextcloud | Amplify Gen2 + Bedrock. [Blog post](https://hakobiya.hatenablog.com/entry/fsxn-file-portal-1-browser-access) |
| [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) (FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | Copies rarely accessed files to an S3 Glacier bucket, verifies the copies, and removes the originals from the volume after approval. It also has an ingest process that copies S3 objects into the volume | AWS SAM + AWS Step Functions + AWS Lambda + AWS Fargate. Measurements: [measurement records](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/data-lifecycle/archive-verify-delete/README.en.md#measurement-records) |
| [Lakehouse integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Query files via Athena / Glue / Spark through S3 AP. Data stays on NAS | S3 AP + Glue / Athena |
| [Agentic RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | Permission-aware RAG. **The original ACLs are not carried through; permissions are rebuilt in a separate index and evaluated at retrieval time** (read [what flattened permissions mean](../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md#権限が平坦化されることの意味) (日本語) first) | CDK + Bedrock |

---

## Structure

| Directory | Contents |
|---|---|
| [`notes/`](../../../ja/domains/data-utilization/notes/) | Smallest unit of knowledge. One file = one concern. Frontmatter carries the `evidence` tier |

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
🌐 [日本語](../../../ja/domains/data-utilization/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
