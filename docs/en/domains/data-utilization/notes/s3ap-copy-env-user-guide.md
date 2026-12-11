---
title: "Every request through an S3 Access Point is authorized as one file system user, whichever principal calls it: a guide for users of access points created with examples/s3-access-points-copy"
lifecycle: [build, operate]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: en
---

# Using the S3 Access Point that the S3 Access Points copy-test environment created (for users)

This guide is for people who call an S3 Access Point created by the template in [`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/), from an application or a tool on their own machine. It covers how to get the alias and ARN, which user the requests are authorized as, what you can read and write, where you can call from, and where the audit records are.

## What you will learn

- What to get from the operator, and how to get the S3 Access Point's name, alias and ARN
- That every request is authorized as one file system user
- That what you can read and write is decided by the volume's permissions, not by IAM
- That an S3 Access Point whose network origin is `VPC` cannot be called from outside the VPC
- That the audit record is split between the ONTAP audit and CloudTrail S3 data events

## What this note does not answer

- Creating, removing and choosing a form. The [operator guide](s3ap-copy-env-operator-guide.md) covers that
- How to read the template and scripts. The [developer guide](s3ap-copy-env-developer-guide.md) covers that
- The authorization design of an S3 Access Point (how to write IAM and access point policies, and how to tell which layer refused). [S3 Access Point authorization design](../../security-governance/notes/access-point-authorization-layers.md) covers that
- The design of volume permissions (mode bits and ACLs)

## Prerequisite level

basic

## Body

> This is the English translation. Japanese is authoritative for technical accuracy. Please report any discrepancy.
>
> **Evidence**: `verified` (tested 2026-12-10 UTC, `ap-northeast-1`, ONTAP 9.19.1P4D3). For the S3 Access Point on an existing volume (UNIX user `pcuser`), only the read of one key with ListObjectsV2 was confirmed, once. Writing was not tried.

### What you get from the operator

The operator creates the S3 Access Point. The name and the user differ by form.

| S3 Access Point | Created in these forms | Volume it is attached to | File system user |
|---|---|---|---|
| `<NamePrefix>-dst-ap` | New, existing file system, existing SVM | The newly created `ct_dsnfs` (UNIX) | UNIX `root` (fixed) |
| `<NamePrefix>-ntfs-ap` | New, existing file system. In an existing SVM, only when a Windows user is passed | The newly created `ct_ntfs` (NTFS) | A Windows user (`CTSMBSRV\smbtest` in the new and existing file system forms) |
| `<NamePrefix>-ap` | Existing volume | The existing volume the operator named | The user the operator named (`UNIX` or `WINDOWS`) |

Confirm these 4 values with the operator.

1. The name of the S3 Access Point you will use (including the `<NamePrefix>` in the table in "What you get from the operator")
2. The account ID and the Region. You can call an S3 Access Point only from the same account and the same Region (the basis for the constraint is [Constraints when using S3 Access Points for FSx for ONTAP as S3](../../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語))
3. The file system user the S3 Access Point authorizes requests as
4. The network origin (`Internet` or `VPC`)

### Getting the alias and ARN

If you know the name, the Amazon FSx API returns the alias and ARN.

```bash
aws fsx describe-s3-access-point-attachments --names ctvol-ap \
  --query "S3AccessPointAttachments[0].S3AccessPoint"
```

`Alias` in the output is the alias, and `ResourceARN` is the ARN. The ARN has the form `arn:aws:s3:<region>:<account ID>:accesspoint/<name>`, and an object has `/object/<key>` after it. The alias has the form `<name>-<random string>-ext-s3alias`. Either can be used as the argument where an S3 API takes a bucket name ([AWS description](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/referencing-access-points-for-fsxn.html)).

```bash
aws s3api list-objects-v2 --bucket arn:aws:s3:ap-northeast-1:123456789012:accesspoint/ctvol-ap --max-keys 1
```

If you put the alias in a configuration file, re-creating the S3 Access Point changes the alias. Re-creating it under a different name changes the ARN too. When the operator re-creates it, update your configuration.

On the IAM side, the policy of the calling role or user must allow the S3 actions you need on 2 forms of the ARN: `accesspoint/<name>` and, for objects, `accesspoint/<name>/object/*`. This template attaches no access point policy to the S3 Access Point. The client role the template creates allows `s3:*` on `<NamePrefix>-*` S3 Access Points, for testing. Narrow your application's role to the actions it needs.

### Every request is authorized as one user

A request through an S3 Access Point, whichever IAM principal made it, is authorized as the one file system user bound to the S3 Access Point, against the volume's permissions. If application A's role calls, or application B's role calls, the volume sees the same user reading and writing.

- An IAM policy decides whether you can call (the entrance). It does not decide what you can touch inside the volume
- The file system user is fixed when the S3 Access Point is created and cannot be changed afterwards. To change it, the S3 Access Point has to be created again
- So if you want to separate what each caller can touch, separate the S3 Access Points and their users. Separating the callers' roles alone does not separate the ranges inside the volume

### What decides what you can read and write

What you can read and write is the permission that file system user has on the volume's files. On a UNIX volume that is the mode bits, and on an NTFS volume it is the ACLs. Allowing `s3:*` in IAM does not let you read or write beyond the volume's permissions.

| User | Measurement | Conditions |
|---|---|---|
| UNIX `root` | Could read, and remove, a file owned by 1234:5678 with mode 640 | One measurement recorded in the README of another pattern (archive-verify-delete) |
| UNIX non-root (uid 65534) | DeleteObject returned `AccessDenied` in a directory owned by `root` with mode 755 | One measurement in the same README |
| UNIX `pcuser` | ListObjectsV2 on the volume root (uid 0, gid 0, mode 755) succeeded and returned one key. Writing was not tried | 2026-12-10, existing 2 GiB volume, once |
| NTFS Windows user | The owner of a file created by PutObject was the S3 Access Point's Windows user, and one inherited ACL entry was attached | Measured 2026-11-30. Recorded in [Reading files written through S3 Access Points over NFS and SMB](../../../../ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md) (日本語) |

From the `pcuser` row, root mode 755 suggests `pcuser` cannot write at the root. Writing was not tried, so this is not confirmed.

`<NamePrefix>-dst-ap` touches all of the newly created `ct_dsnfs` as `root`. That is fine for a test volume. If you build the same configuration on a volume that holds production data, do not choose `root`.

### Network origin and where you can call from

The network origin is decided when the S3 Access Point is created and cannot be changed afterwards. To check it, use `aws s3control get-access-point --account-id <account ID> --name <S3 Access Point name> --query NetworkOrigin`.

| Network origin | Where you can call from | Status |
|---|---|---|
| `Internet` | From the internet. From inside a VPC too, through an S3 gateway endpoint | Calls from inside a VPC were confirmed on 2026-08-17 and 2026-08-18 |
| `VPC` | Only from the VPC given at creation, through an S3 gateway endpoint or an interface endpoint. Not from outside that VPC | Not tested |

A caller that enters the VPC over VPN, Direct Connect, Transit Gateway or peering is not routed by a gateway endpoint. So calling a `VPC` origin S3 Access Point from on premises needs an interface endpoint (per AWS documentation; summarized in [S3 Access Point authorization design](../../security-governance/notes/access-point-authorization-layers.md)).

### Where the audit records are

"Who did what" is recorded in 2 places. Neither alone can answer it.

| Record | What it keeps | What it does not keep |
|---|---|---|
| The ONTAP file access audit | The kind of operation, the volume and path, the user bound to the S3 Access Point (a SID for a Windows user). `Source` is `HTTP` | The calling IAM principal. The caller's address (the address recorded is on the AWS side) |
| CloudTrail S3 data events | The calling IAM principal, the API operation, `sourceIPAddress` | The result of authorizing as the file system user inside the volume |

This template enables neither. Enable the ONTAP audit on the ONTAP side, and configure CloudTrail S3 data events for the S3 Access Point. In the existing volume form, ask the operator whether the ONTAP audit is already enabled. The details are in [Who Appears in the Audit Log](../../security-governance/notes/access-point-authorization-layers.md#who-appears-in-the-audit-log) and [ONTAP audit and CloudTrail: who records what](../../security-governance/notes/access-point-authorization-layers.md#ontap-audit-and-cloudtrail-who-records-what) in the authorization note.

If you create one shared S3 Access Point, the file access audit records everyone as the same principal. If you need to trace file-level operations per caller, separate the S3 Access Points.

### When a call fails

| What you see | Where to look |
|---|---|
| `AccessDenied` | Whether the IAM side (Layer 1) or the volume's permissions (Layer 2) refused. How to tell is in [`AccessDenied` tells you which layer refused](../../security-governance/notes/access-point-authorization-layers.md#accessdenied-tells-you-which-layer-refused) |
| A call from outside the VPC times out or is refused | Check the network origin (the table in "Network origin and where you can call from"). If it is `VPC`, call from inside the VPC |
| Only writes and removals return `AccessDenied` while reads work | The volume's permissions. Ask the operator whether that file system user can write in that directory |
| The S3 Access Point is missing, or its state is not `AVAILABLE` | Ask the operator for the result of `aws fsx describe-s3-access-point-attachments --names <name> --query "S3AccessPointAttachments[0].[Lifecycle,LifecycleTransitionReason]"` |

### What was not tested

- Calling an S3 Access Point whose network origin is `VPC` (reason: time. A VPC endpoint has to be prepared separately)
- An S3 Access Point for a Windows user in the existing volume form (reason: time)
- Writing as `pcuser` (reason: out of scope. The run deliberately wrote nothing to an existing volume)

## Read next

[Operator guide for the S3 Access Points copy-test environment](s3ap-copy-env-operator-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/data-utilization/notes/s3ap-copy-env-user-guide.md) | [English](s3ap-copy-env-user-guide.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->
