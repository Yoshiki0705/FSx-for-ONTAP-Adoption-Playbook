# S3 Access Points copy-test environment — rebuild it from one template and three scripts

Reference for the files in this directory. The environment is the one behind the measurements in the
Amazon FSx for NetApp ONTAP (FSx for ONTAP) notes on S3 Access Points and copy tools. The Japanese
runbook, with the measurement-by-measurement checklist, is
[S3 Access Points コピー検証環境の再構築手順](../../docs/ja/domains/data-utilization/notes/s3ap-copy-test-environment.md).

## What it backs

| Hub note | What it needs from the environment |
|---|---|
| [S3 Access Points のサーバー側コピーの用途](../../docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md) | UNIX volume with an S3 Access Point, general purpose buckets (versioned with SSE-KMS, EventBridge notification), a directory bucket |
| [S3 Access Points で書いたファイルを NFS と SMB で読む](../../docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md) | UNIX and NTFS volumes, workgroup SMB server, local SMB user, an S3 Access Point per volume, a Linux client with `nfs-utils` and `cifs-utils` |
| [S3 Files と Access Points のコピー連携](../../docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) | UNIX volume with an S3 Access Point, a general purpose bucket |
| [アーカイブ用ツールの選択肢の比較](../../docs/ja/reference/comparison/archive-tiering-library-options.md) | `rclone` and `s5cmd` on the client, a DataSync task between two volumes |

The measured values in those notes came from the captured configuration, which this template
reproduces: ONTAP 9.19.1P4D1, first-generation Single-AZ (`SINGLE_AZ_1`), 1024 GiB SSD, 128 MBps,
Amazon Linux 2023 on `t3.large`. A different ONTAP version, throughput or client changes what you
measure; state the difference before comparing.

## Differences from the captured environment

| Captured | Here | Why |
|---|---|---|
| Automatic backups kept 30 days | `AutomaticBackupRetentionDays` defaults to 0 | A disposable file system should leave no backup after teardown. Set 30 to match |
| Copy source `ct_src` on a second, shared file system | Volume `ct_src` on this file system | The second file system was not part of this environment. The DataSync task copies between two volumes of one file system |
| Data-protection volume `ct_smdst` | Not created | No SnapMirror relationship was configured, so it held no data. Create it with `volume create -type DP` if a measurement needs it |
| Shared SSM instance profile | Role created by the stack | The shared profile is not reproducible, and the stack-owned role is deleted with it |
| Access points named `ct-dst-ap`, `ct-ntfs-ap` | `<NamePrefix>-dst-ap`, `<NamePrefix>-ntfs-ap` | Prefix-based names avoid collisions |

## Files

| File | What it does | Reaches |
|---|---|---|
| `fsxontap-s3ap-copy-test.yaml` | Security groups, file system, SVM `ctdstsvm`, volumes `ct_src` `ct_rsync` `ct_dsnfs` `ct_dd` `ct_pv` (UNIX) and `ct_ntfs` (NTFS), the S3 Access Point on `ct_dsnfs`, the client instance and its role, two general purpose buckets, a directory bucket, the restore-event rule with its log group, optional DataSync task | CloudFormation |
| `setup-environment.sh` | Creates the two secrets if missing and deploys the stack | AWS API |
| `setup-ontap.sh` | Runs `ontap-setup.py` on the client through Systems Manager, then creates the S3 Access Point on `ct_ntfs`. `--verify` also mounts and writes | AWS API, ONTAP REST API |
| `ontap-setup.py` | Workgroup SMB server `CTSMBSRV` (workgroup `CTSMB`), local user `smbtest`, shares `ct_dsnfs` and `ct_ntfs`, name mapping `CTSMBSRV\smbtest` to `root`. Idempotent. Runs on the client | ONTAP REST API |
| `teardown.sh` | Ordered removal with read-back. Reports only unless `--apply` | AWS API |

No S3 Object Lock, SnapLock, snapshot locking or Vault Lock is configured anywhere. Teardown is
therefore always possible.

## Prerequisites

- An existing VPC and one subnet with a route to the Systems Manager endpoints (NAT gateway, or the
  `ssm`, `ssmmessages` and `ec2messages` interface endpoints). With `InstallCopyTools=true` the
  subnet also needs internet access for the `rclone` 1.76.0 and `s5cmd` 2.3.0 downloads.
- `aws` CLI v2 with credentials that can create the resources above, `python3`, `shellcheck` only if
  you lint.
- Region: the measurements used `ap-northeast-1`. Directory buckets need an Availability Zone ID that
  exists in the Region (`DirectoryBucketAzId`, default `apne1-az4`).

## Cost

Prices from the AWS Price List API, `ap-northeast-1`, read on 2026-12-07, on-demand, first-generation
Single-AZ file system.

| Item | Price | Per hour at the defaults |
|---|---|---|
| SSD storage | $0.15 per GB-month, 1024 GB | $0.21 |
| Throughput capacity | $0.906 per MBps-month, 128 MBps | $0.16 |
| SSD IOPS | 3 IOPS per GB are included (3072); only IOPS above that are charged | $0 |
| `t3.large` Linux | $0.1088 per hour | $0.11 |
| EBS gp3 (30 + 12 GiB), secrets, buckets, DataSync | Small; DataSync charges only when a task runs | Not itemized |
| **Total** | | **about $0.48 per hour** |

Hourly figures divide the monthly price by 730 hours. The file system cannot be stopped, so billing
runs until teardown finishes.

## Deploy

```bash
cd examples/s3-access-points-copy
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1
./setup-ontap.sh --region ap-northeast-1 --verify
```

The first command takes about 20 to 30 minutes, almost all of it the file system. `--verify` mounts
`ct_dsnfs` and `ct_src` over NFS and `ct_ntfs` over SMB, writes one file on each, and writes one
object through each S3 Access Point.

## What each measurement needs

| Measurement | Use |
|---|---|
| Server-side copy between a volume and a bucket | `<prefix>-dst-ap` and the two buckets; run from the client |
| NFS and SMB visibility after an S3 write | `<prefix>-dst-ap` with NFS on `ct_dsnfs`; `<prefix>-ntfs-ap` with SMB on `ct_ntfs` |
| Restore events | Bucket from output `BucketPlainName`; events land in log group `/aws/events/<prefix>-restore` |
| Copy tools | `rclone`, `s5cmd`, `rsync` on the client; volumes `ct_rsync` and `ct_dd`; the DataSync task `<prefix>-src-to-dsnfs` |

## Teardown

```bash
./teardown.sh --region ap-northeast-1            # report only
./teardown.sh --region ap-northeast-1 --apply --delete-secrets
```

Order and why: S3 Access Points first (a volume with an access point cannot be deleted), bucket
contents next (a versioned bucket is not empty while a delete marker remains), then volumes with
`SkipFinalBackup=true`, the SVM and the file system through the Amazon FSx API, then the stack. Deleting the
volumes through the stack would take a final backup of each, which is the Amazon FSx default and a billable
leftover. Every step is read back; the script exits non-zero if anything is still there.

## Live test

One run on 2026-12-07 (UTC) in `ap-northeast-1`, default parameters except `NamePrefix=cttest`. Each
step ran once; the timings are single observations.

| Step | Time | Result |
|---|---|---|
| `setup-environment.sh` (stack create) | 18 min 41 s, of which the file system 15 min 6 s | `CREATE_COMPLETE`. The new file system came up on ONTAP 9.19.1P4D3, not the 9.19.1P4D1 of the captured environment; the template cannot pin the version |
| `setup-ontap.sh --verify` (second run, after the fixes below) | 41 s | NFS v4.1 mounts of `ct_dsnfs` and `ct_src`, SMB 3.0 mount of `ct_ntfs`, one file written and removed on each; `cttest-ntfs-ap` reached `AVAILABLE` in about 30 s; PutObject, GetObject and DeleteObject succeeded through both S3 Access Points |
| Client tools | | `rclone` v1.76.0, `s5cmd` v2.3.0, `rsync` 3.5.2, `nfs-utils`, `cifs-utils` present |

Bugs the run found, fixed in these files:

1. `setup-ontap.sh` read the Run Command text from standard input, so every command it sent was
   empty and the wait for the client bootstrap never matched. The text is now passed as an argument.
2. Creating the NTFS access point with CLI shorthand kept the escaped backslash in the Windows
   user name `CTSMBSRV\smbtest`, and the attachment went to `FAILED` ("Failed to lookup the provided user in
   ONTAP"). The same value passed as a JSON file reached `AVAILABLE`.
3. `setup-ontap.sh` exited 0 when an access point was `FAILED` or a probe failed. It now exits 1.

`teardown.sh --apply --delete-secrets` then removed the live stack once (2026-12-07 UTC): access points,
buckets including the directory bucket, volumes, SVM and file system (no backup left), the stack, and both
secrets, each read back as gone. Two fixes came out of that run:

1. `wait_gone` piped `aws ... | grep -q` under `set -o pipefail`, so once a resource was gone the pipeline
   returned the AWS CLI's non-zero status and the match never counted; each wait ran to its 30-minute limit.
   It now captures the output first and then matches.
2. A secret deleted with `--force-delete-without-recovery` is still described for a few seconds, so the
   one-shot read-back reported it as still there. The secret step now polls.

## Not verified here

- Other Regions and ONTAP versions.
- Multi-AZ and second-generation file systems (`SINGLE_AZ_2`, `MULTI_AZ_2`): different price rows and
  a different `DeploymentType` parameter set.
- Active Directory joined SVMs. See [`examples/multiprotocol-ad/`](../multiprotocol-ad/).
