# SMB and S3 read harness — read the same files over SMB, S3 Access Points and S3 from one Windows client

A single-process Python harness that reads the same bytes over SMB, over an Amazon FSx for NetApp ONTAP
(FSx for ONTAP) S3 Access Point and from an Amazon S3 general purpose bucket, from one Windows client, and
records the time of every read. It produced the numbers in
[the SMB, S3 Access Points and S3 Standard first-read note](../../docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md)
(Japanese). Use it to repeat that measurement in your own account. It creates no AWS resources: you create
the volume, share, access point and bucket yourself (steps below), and you delete them yourself.

> **Not a benchmark tool for production sizing.** It measures one client, one file system and one day. Read
> [what the note says it did not measure](../../docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md#測っていないこと)
> before you quote a number from a run.

## Files

| File | What it is |
|---|---|
| `smb_s3_read.py` | The harness. Sub-commands `gen`, `verify`, `run` and `c1` |
| `drive.py` | Expects the interpreter at `C:\s3ab\py\python.exe` and the harness at `C:\s3ab\smb_s3_read.py`; edit the two paths at the top for your client. Runs the `run` sub-command block by block with a 150-second idle period before each block, in the read-target order used in the note |
| `config.example.json` | The configuration the harness reads from `C:\s3ab\config.json`. Copy it there and fill in the placeholders |

Both Python files are the ones that ran on 2026-12-28, with three edits: the SVM name in the docstring of
`smb_s3_read.py` is replaced by `SVM-B`, the first docstring line names the file's current name, and `drive.py`
points at `smb_s3_read.py` instead of the name it had on the client (`s3ab2.py`). The SHA-256 of the files as run were
`d8269fe06793a218b520fafa69927a535ded3415d080ac578bf2a8d6a79c7683` (`s3ab2.py`) and
`91961a2deb2020e4ea18742a0d06b05a8e57034a57787021aed83395a3593b84` (`drive.py`).

## Method

| Item | What the harness does | Why |
|---|---|---|
| Clock | One process, one `time.perf_counter` for SMB and S3 reads | A different tool per target puts the tool's own overhead into the comparison |
| S3 client | boto3, retries disabled (`max_attempts=1`), connection pool size equal to the concurrency, `s3v4` signing | Counts every throttling response instead of hiding it in a retry. The same method as the [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) harness (the method, not the code) |
| SMB read | `CreateFileW` with `FILE_FLAG_NO_BUFFERING`, then one `ReadFile` of the whole file, then `CloseHandle`. Runs as the measurement user through `LogonUserW` (network logon) and `ImpersonateLoggedOnUser` | The same "no client cache" setting as DiskSpd `-Sh`. SMB then authenticates as the same domain user that the access point uses |
| S3 read | `get_object` to the end of `Body.read()`. The access point is addressed by its ARN in `Bucket` | The read time includes TLS and signing. The first-byte time is recorded but is defined differently from the SMB one, so do not compare it across targets |
| Track W | 1,000 reads per cell, one file (object) per read. Sizes 8 KiB, 64 KiB, 1 MiB. Concurrency 1, 4, 32, 80. Pass 1 reads files never read before, pass 2 reads the same files again | Per-read latency and throughput for "one file at a time" |
| Track R | Reads at random aligned offsets inside twenty 1 GiB files, concurrency 32 (and 1). SMB keeps the file open | A random-read shape comparable with DiskSpd `rr8k` |
| Percentiles | Not computed by the harness. Each read is one row in a gzip CSV; use nearest-rank: sort the `total_ms` of a cell and take the element at rank `ceil(p × n)` | A summary alone cannot be recomputed |
| Client load | A sampler writes CPU and network every 5 seconds to `sys.csv` | A cell with CPU above 80% is a client limit and should not be compared across targets |
| Control C1 | `c1` runs the harness's SMB 8 KiB random read at concurrency 32 on one open file for `--seconds`, discarding the first `--warm` seconds | Compare with DiskSpd on the same file before you trust any SMB IOPS from the harness (below) |

The aggregation script that produced the note's tables is not included. It computed nearest-rank
percentiles per cell from the CSVs.

## Prerequisites

- Windows Server client in the same Availability Zone as the file system, joined to the Active Directory domain of the SVM. The note used EC2 m6i.xlarge (4 vCPU), Python 3.12.8, boto3 1.35.99, `psutil` and DiskSpd 2.2.
- An SVM that has **no ONTAP S3 server and no FPolicy**, joined to Active Directory. Check both before you create anything:
  `GET /api/protocols/s3/services?svm.name=<svm>` and `GET /api/protocols/fpolicy?svm.name=<svm>&fields=*` must return no records.
  The note records what happened on an SVM that had them: the S3 Access Point attachment failed, and file creation over SMB was denied.

- A non-privileged domain user (Domain Users only). Members of Domain Admins skip part of the permission evaluation, so their numbers are not representative.
- The user's password in the environment variable `S3AB_PW`, or in an SSM Parameter Store SecureString that the client's instance role may read (the code looks it up under the name `/s3ab2/20261228/reader` from the original run; change the name in `smb_s3_read.py`, or set `S3AB_PW`). The harness never writes the password to disk.
- An S3 gateway VPC endpoint on the client's subnet route table. Without one, the access point would need an internet network origin, and the network origin cannot be changed after creation.

## Steps

1. Create an NTFS volume (tiering policy `None`, no storage efficiency, no snapshot policy), an SMB share with permissions for the measurement user only, and an S3 Access Point with a WINDOWS identity for the same user and a VPC network origin.
2. Create a general purpose bucket (block public access, SSE-S3). The harness reads S3 Standard from the prefix `std/`. The code can also address an `ia/` prefix for S3 Standard-IA, but its target list is SMB, access point and S3 Standard; the Standard-IA numbers in the note came from an earlier run with a different harness file that is not included.
3. Copy `config.example.json` to `C:\s3ab\config.json` and fill it in. `unc` is the share path, `ap_arn` is the access point ARN, `bucket` is the bucket name.
4. Give the client's instance role least privilege: `s3:GetObject` and `s3:ListBucket` on the access point ARN and the bucket prefixes for the reads, plus `s3:PutObject` on the access point and the bucket prefixes only while you generate the data. Remove the write permission before you measure.
5. Generate the data and check it: `python smb_s3_read.py gen`, then `python smb_s3_read.py verify`. `gen` writes the files of the volume through the access point (`PutObject`), so the same bytes are read back over SMB and over the access point. `verify` compares SHA-256 of 200 files per size per target, and 30 ranges of the large files, with a manifest written at generation.
6. Run the control: DiskSpd `-b8K -r -w0 -o8 -t4 -Sh -d60 -W15 -L` against one 1 GiB file on the share, and `python smb_s3_read.py c1 --seconds 60 --warm 15`, alternating four times. Decide your pass condition before you run (the note used a harness IOPS of 0.8 to 1.25 times DiskSpd's). If it fails, treat the harness SMB IOPS as harness-bound.
7. Run the matrix: `python drive.py W` and then `python drive.py R`. Each block waits 150 seconds first so that one-minute CloudWatch metrics separate the blocks.
8. Pull the one-minute `DiskReadBytes` (file system) and `DataReadBytes` (volume) per block, wait a few minutes after the last block because `DiskReadBytes` is recorded late, and classify each block by the ratio (0.9 and above: read from disk; 0.1 and below: returned from cache; between: not classified).
9. Before you delete anything, copy the raw CSVs, `cells.jsonl`, `sys.csv` and the CloudWatch output somewhere that survives the teardown. Deleting the bucket and the volume removes the only copy of the read data.

## Cost and cleanup

The note's run used one m6i.xlarge Windows client for about 4.6 hours, about 7 GB in S3 Standard for a day, about 18,600 S3 objects, and a new 50 GiB volume on an existing file system. Cost depends on your region, file system and how long you keep the resources; the note records no billed amount. Delete the bucket contents, then the bucket, the access point, the share, the volume (through the AWS API: a volume with an access point is refused by the ONTAP-side delete), the measurement user and computer account, the client instance and its role.
