# S3 Access Points copy-test environment — rebuild it from one template and three scripts

An Amazon FSx for NetApp ONTAP (FSx for ONTAP) test environment, with volumes, S3 Access Points,
buckets and a Linux client, that you create and delete with one CloudFormation template and three
scripts. By default it builds a disposable file system. It can also build on a file system, an SVM or a
volume you already run: an existing file system gets one new SVM with the test volumes, an existing SVM
gets the test volumes, and an existing volume gets one S3 Access Point and nothing else (see
[Using an existing file system, SVM or volume](#using-an-existing-file-system-svm-or-volume)). It is the
environment behind the measurements in this repository's notes on S3 Access Points
and copy tools (this repository is the FSx for ONTAP Adoption Playbook). Use it
to reproduce those measurements, as a test bed for another tool that needs an FSx for ONTAP volume
with an S3 Access Point, such as the
[archive-verify-delete pattern](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)
(see [Using this environment with archive-verify-delete](#using-this-environment-with-archive-verify-delete)),
or to put an S3 Access Point on an existing volume.
It is not a production design: [what to decide separately for production](#test-environment-and-production)
is listed below. The Japanese runbook, with the measurement-by-measurement checklist, is
[S3 Access Points コピー検証環境の再構築手順](../../docs/ja/domains/data-utilization/notes/s3ap-copy-test-environment.md).

## Guides by role

| Role | English | 日本語 |
|---|---|---|
| Operator: deploys and removes it (choosing a form, prerequisites and the commands that check them, parameters, why the user is required on an existing volume, teardown scope) | [Operator guide](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-operator-guide.md) | [運用者向けの手引き](../../docs/ja/domains/data-utilization/notes/s3ap-copy-env-operator-guide.md) |
| Developer: reads or changes the template and scripts (resources per form, Conditions, Rules and outputs, how teardown decides its scope, what to run after a change) | [Developer guide](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-developer-guide.md) | [開発者向けの手引き](../../docs/ja/domains/data-utilization/notes/s3ap-copy-env-developer-guide.md) |
| User: calls the S3 Access Point that gets created (alias and ARN, who requests are authorized as, what can be read and written, network origin, audit records) | [User guide](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-user-guide.md) | [利用者向けの手引き](../../docs/ja/domains/data-utilization/notes/s3ap-copy-env-user-guide.md) |

Contents: [guides by role](#guides-by-role) · [values to decide](#values-to-decide-before-you-run) · [steps](#steps) ·
[failure triage](#when-a-step-fails) · [access points](#s3-access-points-in-this-environment) ·
[SMB checks](#checking-who-can-open-the-files-over-smb) · [secrets](#secrets) · [files](#files) · [cost](#cost) · [measurements](#what-each-measurement-needs) ·
[teardown](#teardown) · [live test](#live-test)

## Values to decide before you run

You run `setup-environment.sh` and `setup-ontap.sh` on your own machine, with your own AWS
credentials. Decide these values first. The first three have no default.

| Value | Passed as | How to find it | Example | How to choose |
|---|---|---|---|---|
| Region | `--region`, or the `AWS_REGION` environment variable | `aws configure get region` | `ap-northeast-1` | The measurements used `ap-northeast-1`; other Regions were not tested |
| VPC | `--vpc-id` | `aws ec2 describe-vpcs --query "Vpcs[].[VpcId,IsDefault,Tags[?Key=='Name']\|[0].Value]" --output table` | `vpc-0123456789abcdef0` | An existing VPC. The template creates only security groups, no network |
| Subnet | `--subnet-id` | `aws ec2 describe-subnets --filters Name=vpc-id,Values=<vpc-id> --query "Subnets[].[SubnetId,AvailabilityZone,MapPublicIpOnLaunch]" --output table` | `subnet-0123456789abcdef0` | One subnet **in that VPC**. The file system and the client both go in it, so the file system is in this subnet's Availability Zone. It needs the routes in [Network routes](#network-routes) |
| Name prefix | `--name-prefix` | You choose it | `copytest` (default) | 3 to 21 characters, lower-case letters, digits and hyphens, starting with a letter. It names the secrets, the S3 Access Points, the EventBridge rule and the log group. A second environment in the same account and Region needs its own prefix and its own stack name |
| Stack name | `--stack-name` | You choose it | `s3ap-copy-test` (default) | Any unused CloudFormation stack name |
| Directory bucket AZ ID | `--param DirectoryBucketAzId=<id>` | `aws ec2 describe-availability-zones --query "AvailabilityZones[].[ZoneName,ZoneId]" --output table` | `apne1-az4` (default) | An Availability Zone ID in which Amazon S3 offers directory buckets in your Region. It does not have to match the subnet's zone. If your Region has none, remove the `DirectoryBucket` resource from the template |
| Throughput capacity | `--param ThroughputCapacity=<MBps>` | You choose it | `128` (default) | One of 128, 256, 512, 1024, 2048, 4096. The measurements used 128; a different value changes what you measure |
| Optional features | `--param InstallCopyTools=false`, `--param CreateDataSync=false` | You choose them | both `true` by default | `InstallCopyTools=true` downloads `rclone` and `s5cmd` and needs internet access from the subnet. `CreateDataSync=true` creates a DataSync task between two volumes |
| Existing file system | `--existing-file-system-id fs-...` and `--fsxadmin-secret <name>` | `aws fsx describe-file-systems --query "FileSystems[?FileSystemType=='ONTAP'].[FileSystemId,VpcId,OntapConfiguration.ThroughputCapacity]" --output table` | not set (default: a new file system) | Puts the SVM on a file system you already run instead of creating one. See [Using an existing file system, SVM or volume](#using-an-existing-file-system-svm-or-volume) for what it needs and what it leaves alone |
| Existing SVM | `--existing-svm-id svm-...` (needs the two options above) | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=<fs-id> --query "StorageVirtualMachines[].[StorageVirtualMachineId,Name]" --output table` | not set (default: a new SVM) | Puts the test volumes in an SVM you already run. No SMB server, local user, share or name mapping is created in it |
| Existing volume | `--existing-volume-id fsvol-...` (needs the three options above) | `aws fsx describe-volumes --filters Name=storage-virtual-machine-id,Values=<svm-id> --query "Volumes[].[VolumeId,Name]" --output table` | not set (default: the test volumes) | Creates one S3 Access Point on that volume and nothing else. Needs the two rows below |
| Access point user | `--access-point-user-type UNIX\|WINDOWS` and `--access-point-user-name <name>` | ONTAP REST `name-services/unix-users` for UNIX; `protocols/cifs/local-users` or your domain for Windows | not set | **Required with an existing volume**, and no default: every request through the access point is authorized as this one user, so a default of `root` would hand out the whole volume. The user must exist on the SVM and cannot be changed later. With an existing SVM, `WINDOWS` and an SMB server user also create the access point on the NTFS volume |
| Access point network origin | `--access-point-network-origin Internet\|VPC` | You choose it | `Internet` (default) | Only for the access point on an existing volume. Fixed at creation: changing it means deleting the stack and creating it again |
| Backup retention | `--param AutomaticBackupRetentionDays=<days>` | You choose it | `0` (default) | `0` leaves no backup after teardown. The environment behind the notes' measurements kept 30 days (see [Differences](#differences-from-the-measured-environment)) |

Everything else (file system, SVM, volume and share names, passwords) is fixed or generated. The
scripts print the generated names; the next sections list them.

### Using an existing file system, SVM or volume

By default the template creates a file system. Three options narrow what it creates, each needing the one
before it:

| Option | The stack creates | The stack does not create |
|---|---|---|
| `--existing-file-system-id` | One SVM (named by `--param SvmName=<name>`, default `ctdstsvm`) with the test volumes, S3 Access Points and the rest | The file system and its security group |
| plus `--existing-svm-id` | The six test volumes, the S3 Access Point on `ct_dsnfs` (UNIX, `root`), the client, buckets and the rest. No DataSync task | The SVM, and in it any SMB server, local user, share or name mapping; the SMB user's secret |
| plus `--existing-volume-id` | One S3 Access Point on that volume, named `<NamePrefix>-ap` | The volume, client, buckets, rule, DataSync task and every ONTAP setting |

With an existing file system or SVM the cost of the environment drops to the client instance and the
buckets, because the SSD storage and throughput capacity are already billed for that file system. The
role guides ([operator](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-operator-guide.md),
[developer](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-developer-guide.md),
[user](../../docs/en/domains/data-utilization/notes/s3ap-copy-env-user-guide.md)) cover each form in depth.

#### Existing file system

Before you choose it, check these on the existing file system:

| Requirement | How to check | Why |
|---|---|---|
| A free SVM slot | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=<fs-id> --query 'length(StorageVirtualMachines)'`, against the limit for its throughput capacity in [Maximum number of SVMs per file system](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-svms.html#max-svms) (6 at 128 MBps on one HA pair, checked 2026-12-10) | The stack creates one SVM; the create fails when the file system is at its limit |
| The same VPC | `aws fsx describe-file-systems --file-system-ids <fs-id> --query 'FileSystems[0].VpcId'` | The client goes in `--subnet-id`; `setup-environment.sh` refuses a file system in another VPC |
| Security groups that already allow the client | `aws ec2 describe-security-groups --group-ids <groups on the file system's network interfaces>` | The template does not change another file system's security groups. The client needs TCP 111, 635, 2049, 4045-4046, 445 and 443 and UDP 111, 635, 2049 and 4045-4046 to the file system, for example through a rule that allows the VPC's CIDR |
| A secret with that file system's `fsxadmin` password | Tags or description of the secret that name the file system (`aws secretsmanager list-secrets --filters Key=tag-value,Values=<fs-id>`) | `setup-environment.sh` does not create or change it. A secret with the wrong password makes `ontap-setup.py` stop at the first `HTTP 401`; do not run it again with the same secret, since repeated failed logins can lock `fsxadmin` |
| No SVM, volume or SMB server name that collides | `--param SvmName=` if `ctdstsvm` exists; the SMB server is the workgroup name `CTSMBSRV` on the new SVM | Names are per SVM, so other SVMs' volumes named `ct_*` do not collide |

What changes on the existing file system: one SVM is added with the volumes `ct_src`, `ct_rsync`,
`ct_dsnfs`, `ct_dd`, `ct_pv` (20 GiB each) and `ct_ntfs` (1 GiB), a workgroup SMB server, a local SMB user,
two shares, one name mapping and two S3 Access Points on that SVM. Amazon FSx volumes are thin provisioned and
consume capacity only for the data stored in them
([Managing FSx for ONTAP volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html),
checked 2026-12-10), so the sizes above are limits, not reservations. A measurement on this SVM shares the file system's throughput capacity
with the other SVMs, so use a file system of its own for measurements of time or throughput.
[Teardown](#teardown) removes only that SVM and what is on it, and keeps the file system, its other
SVMs and the `fsxadmin` secret.

#### Existing SVM

Add `--existing-svm-id svm-...`. The SVM must be on the file system you named (`setup-environment.sh`
checks), and it needs no free SVM slot. The stack adds the six test volumes and one UNIX S3 Access Point
(on the new `ct_dsnfs`, as `root`). Check that the SVM has no volume named `ct_src`, `ct_rsync`, `ct_dsnfs`,
`ct_dd`, `ct_pv` or `ct_ntfs` (`aws fsx describe-volumes --filters Name=storage-virtual-machine-id,Values=<svm-id> --query "Volumes[].Name"`;
a name clash was not tried) and that the export policy of new volumes lets the client in (it did on the
SVM tested).

`setup-ontap.sh` then runs `ontap-setup.py --skip-smb`: **it creates no SMB server, local user, share or
name mapping in the SVM**, and prints `existing SVM ...: no SMB server, local user, share or name mapping created`.
The access point on the NTFS volume `ct_ntfs` is created only when you pass
`--access-point-user-type WINDOWS` and `--access-point-user-name <a user of the SVM's SMB server>`; the user must exist,
or the access point goes to `FAILED`. Any other `--access-point-user-type` has no effect in this form.
`--verify` writes and removes one file on `ct_dsnfs` and `ct_src` over NFS and runs PutObject, GetObject and
DeleteObject through the access points of the volumes the stack created. It does not mount SMB.

#### Existing volume

Add `--existing-volume-id fsvol-...`, `--access-point-user-type` and `--access-point-user-name`. The volume must
be in the SVM you named. The stack then creates exactly one S3 Access Point, `<NamePrefix>-ap`, and
nothing else: no volume, client, bucket, rule, DataSync task or ONTAP setting. `--subnet-id` and `--fsxadmin-secret`
are still required (the template parameter and the script argument have no default), though nothing is created in
the subnet and ONTAP is not logged in to.

```bash
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <secret name> \
  --existing-svm-id svm-0123456789abcdef0 --existing-volume-id fsvol-0123456789abcdef0 \
  --access-point-user-type UNIX --access-point-user-name <UNIX user>
./setup-ontap.sh --region ap-northeast-1 --name-prefix ctexist --verify
```

`setup-ontap.sh` does no ONTAP setup in this form. It waits for the access point to become `AVAILABLE`, and
`--verify` makes one read-only call (ListObjectsV2, one key); it writes nothing to the volume.

**Why the user is required.** A request through an S3 Access Point is authorized as the one file system user bound
to the access point, whichever IAM principal made it, against the volume's own permissions (UNIX mode bits,
NTFS ACLs). A default of `root` would create, without anyone choosing it, an access point that can read and
write every file in a volume that holds other people's data, so the person who creates the access point
chooses who it acts as. The user must exist on the SVM (otherwise the access point goes to `FAILED` with
`Failed to lookup the provided user in ONTAP`) and cannot be changed later, because the Amazon FSx API has no
update operation for an attachment. `setup-environment.sh` exits 2 before calling CloudFormation when either value is missing, and the
template's Rules refuse the stack the same way (see [Live test](#live-test)).

**Network origin.** `--access-point-network-origin` is `Internet` (default) or `VPC` and applies only to
this access point. It is fixed at creation; changing it means deleting the stack and creating it again, and the alias changes.
`VPC` accepts requests only from the stack's VPC, through an S3 gateway or interface endpoint (not tested).

### Network routes

The subnet needs two routes, for two different callers.

1. **From the client instance to AWS Systems Manager.** `setup-ontap.sh` reaches the client only through
   Systems Manager, so the subnet needs a NAT gateway, or the `ssm`, `ssmmessages` and `ec2messages`
   interface endpoints. List the endpoints in your VPC with
   `aws ec2 describe-vpc-endpoints --filters Name=vpc-id,Values=<vpc-id> --query "VpcEndpoints[].ServiceName"`;
   for a route table, `aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=<subnet-id>`
   (a subnet without its own association uses the VPC's main route table).
2. **From the client instance to the internet or to Amazon S3.** The client downloads packages at boot.
   With `InstallCopyTools=true` it also downloads `rclone` 1.76.0 and `s5cmd` 2.3.0 from their release
   pages. The measurements that copy between a volume and a bucket run on the client, so the client also
   needs a route to Amazon S3 (a NAT gateway, or an S3 gateway endpoint). Which of these routes the
   2026-12-07 run used is not recorded in this directory.

The `--verify` probes of `setup-ontap.sh` (PutObject, GetObject, DeleteObject through each S3 Access
Point) run on your machine, not on the client, and need a route from your machine to Amazon S3.

### Permissions

Credentials that can create and delete CloudFormation stacks, Amazon FSx file systems, SVMs, volumes
and S3 Access Points (`fsx:CreateAndAttachS3AccessPoint` also needs `s3:CreateAccessPoint`,
`s3:GetAccessPoint`, `s3:PutAccessPointPolicy` and `s3:DeleteAccessPoint`, per the
[API reference](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateAndAttachS3AccessPoint.html),
read 2026-12-08), EC2 instances and security groups, IAM roles (`CAPABILITY_IAM`), S3 and S3 directory
buckets, Secrets Manager secrets, Systems Manager Run Command, DataSync, EventBridge and CloudWatch Logs.
This directory does not provide a least-privilege policy.

## Steps

Run the steps in this order. Steps 3 and 4 take about 20 to 30 minutes together, almost all of it
creating the file system.

1. **Check your tools and credentials.** You need `aws` CLI v2, `python3` and `base64`.
   `aws sts get-caller-identity --query Arn --output text` should print the ARN you expect; `shellcheck`
   is only for linting.
2. **Decide the values** in the table above. Write them down; steps 3 to 5 reuse the Region, the stack
   name and the name prefix.
3. **Create the secrets and the stack.**

   ```bash
   cd examples/s3-access-points-copy
   ./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
     --region ap-northeast-1
   ```

   Expected: two lines `==> created secret: <NamePrefix>-fsx-ontap-fsxadmin-credentials` and
   `==> created secret: <NamePrefix>-smb-local-user` (or `==> secret exists: ...` on a re-run); then
   `==> deploying stack s3ap-copy-test in ap-northeast-1`; after 18 to 30 minutes the CloudFormation
   success message and `==> file system fs-... Next: setup-ontap.sh ...`. Check:
   `aws cloudformation describe-stacks --stack-name s3ap-copy-test --query "Stacks[0].StackStatus" --output text`
   prints `CREATE_COMPLETE`.
4. **Configure ONTAP and create the NTFS S3 Access Point.** Add `--stack-name` and `--name-prefix` if you
   changed them in step 3.

   ```bash
   ./setup-ontap.sh --region ap-northeast-1 --verify
   ```

   Expected, in order: `==> waiting for the client to register with Systems Manager`; `==> ONTAP REST setup
   on the client`; the ONTAP version line (`ONTAP: 9.19.1...`); one line each for the SMB server, the local
   SMB user, the shares `ct_dsnfs` and `ct_ntfs` and the name mapping (`created ...` the first time,
   `... exists` on a re-run); one `volume UUID: <volume> <uuid>` line per volume; with `--verify`, the lines
   `NFS mount and write OK` (for `ct_dsnfs` and `ct_src`) and `SMB mount and write OK: ct_ntfs`;
   `==> creating S3 Access Point <NamePrefix>-ntfs-ap ...`; `access points: AVAILABLE AVAILABLE`; with
   `--verify`, `OK: <NamePrefix>-dst-ap` and `OK: <NamePrefix>-ntfs-ap`; and `==> done`. The script exits 0 only
   after all of these. Keep the `volume UUID:` lines: tools such as the archive-verify-delete pattern
   ask for them.
5. **Use the environment** for the measurement you want: [What each measurement needs](#what-each-measurement-needs).
6. **Delete it when you finish.** The file system cannot be stopped, so billing runs until
   [teardown](#teardown) finishes.

The scripts are safe to run again after a partial failure: every object is looked up first and created
only when missing.

## When a step fails

| Where | What you see | Likely cause | What to check or do |
|---|---|---|---|
| Step 3 | The usage text and exit code 2 | `--vpc-id`, `--subnet-id` or the Region is missing | Pass all three |
| Step 3 | `create-secret` fails | A secret with that name is scheduled for deletion; a name deleted with a recovery window cannot be reused for 7 days | Choose another `--name-prefix`, or delete the old secret with `--force-delete-without-recovery` |
| Step 3 | The stack rolls back | A resource failed to create. The usual suspects are the subnet or Availability Zone for the file system, and `DirectoryBucketAzId` for the directory bucket | `aws cloudformation describe-stack-events --stack-name <stack> --query "StackEvents[?ResourceStatus=='CREATE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text` |
| Step 4 | The wait for the client takes the full 10 minutes, then `send-command` fails (the usual error is `InvalidInstanceId`; not reproduced here) | The client never registered with Systems Manager: no route to the Systems Manager endpoints | Check [Network routes](#network-routes), then run `setup-ontap.sh` again |
| Step 4 | `ONTAP refused ...: HTTP 401` | The password in `<NamePrefix>-fsx-ontap-fsxadmin-credentials` is no longer the file system's `fsxadmin` password, for example because the secret was edited after the file system was created | Do not retry in a loop: repeated failed logins can lock the user. Compare the secret's `LastChangedDate` with the file system's creation time, and fix the password on the ONTAP side |
| Step 4 | A traceback ending in a timeout or connection error | The client cannot reach the management endpoint on TCP 443 | The file system's security group (output `FsxSecurityGroupId`) must allow 443 from the client group (output `ClientSecurityGroupId`). The template does this; check nobody removed the rule |
| Step 4 | `NFS mount FAILED` or `SMB mount FAILED` | The packages did not install at boot, or a port is closed | On the client: `cat /var/log/client-bootstrap.log`. The template opens NFS and SMB from the client group only |
| Step 4 | `access points: ... FAILED` and exit code 1 | The attachment could not be created | `aws fsx describe-s3-access-point-attachments --names <ap-name> --query "S3AccessPointAttachments[0].LifecycleTransitionReason"`. A Windows user name passed with a doubled backslash gave `Failed to lookup the provided user in ONTAP` ([Live test](#live-test)) |
| Step 4 | `access points: ... MISCONFIGURED` and exit code 1 | The attachment has a configuration problem. Amazon FSx checks periodically and returns it to `AVAILABLE` when the problem is resolved ([CloudFormation reference](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-s3accesspointattachment.html), read 2026-12-08) | Read `LifecycleTransitionReason` as in the previous row, fix the cause, and run `setup-ontap.sh` again |
| Step 4 | `FAILED: <ap-name>` in the probes | Your credentials lack S3 permissions on the access point, or your machine has no route to Amazon S3 | Run `aws s3api list-objects-v2 --bucket arn:aws:s3:<region>:<account-id>:accesspoint/<ap-name>` to see the error |
| Teardown | `STILL THERE` and exit code 1 | A resource did not disappear within its 30-minute wait | Run `teardown.sh --apply` again; it skips what is gone |

## S3 Access Points in this environment

| Access point | Volume | Created by | File system user | Network origin |
|---|---|---|---|---|
| `<NamePrefix>-dst-ap` | `ct_dsnfs` (UNIX) | The template (`AccessPointUnix`) | UNIX user `root` | Internet |
| `<NamePrefix>-ntfs-ap` | `ct_ntfs` (NTFS) | `setup-ontap.sh`, through `aws fsx create-and-attach-s3-access-point`, after `ontap-setup.py` has created the SMB user | Windows user `CTSMBSRV\smbtest` (the local user created by `ontap-setup.py`). With an existing SVM, the `--access-point-user-name` you pass, and the access point exists only when you pass `WINDOWS` | Internet |
| `<NamePrefix>-ap` | The existing volume you named (`--existing-volume-id`) | The template (`AccessPointExisting`) | The `--access-point-user-type` and `--access-point-user-name` you pass; required, no default | `--access-point-network-origin` (default Internet) |

- **Network origin.** Except for `<NamePrefix>-ap` with `--access-point-network-origin VPC`, neither the template
  nor `setup-ontap.sh` passes a VPC configuration. The API takes
  one only to restrict an access point to a VPC, and without it Amazon S3 reports `NetworkOrigin` as
  `Internet` ([GetAccessPoint](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetAccessPoint.html),
  read 2026-12-08). To read it: `aws s3control get-access-point --account-id <account-id> --name <ap-name> --query NetworkOrigin`
  (not run in the 2026-12-07 run). An Internet-origin access point can still be called from inside a VPC
  through an S3 gateway endpoint; this repository measured that twice
  ([domain knowledge](../../docs/agent/domain-knowledge.md), `ap-northeast-1`, 2026-08-17 and 2026-08-18).
- **The file system user cannot be changed.** The Amazon FSx API has actions to create, describe and
  detach-and-delete an S3 Access Point attachment, and none to update one
  ([Actions](https://docs.aws.amazon.com/fsx/latest/APIReference/API_Operations.html), read 2026-12-08).
  To change the user, delete the access point and create a new one; its alias and ARN change too.
- **The `root` identity.** This environment uses root for the UNIX access point. The archive-verify-delete
  README records that, as root, it read and deleted a file owned by 1234:5678 with mode 640, and that with a
  non-root user (uid 65534) `DeleteObject` failed with `AccessDenied` in a directory owned by root with mode
  755 (one measurement each). A production access point needs a user chosen for the data it serves. The
  name mapping `CTSMBSRV\smbtest` to `root` that `ontap-setup.py` creates maps the SMB user to root for SMB
  access to the UNIX-style volume `ct_dsnfs`.
- **Owner and ACL of files written through the NTFS access point.** `PutObject` produced files owned by the
  Windows user of the access point, with one inherited ACL entry (Everyone, full control). That was
  measured on 2026-11-30 and is in the section on owner and mode of
  [S3 Access Points で書いたファイルを NFS と SMB で読む](../../docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md).
  `CopyObject` from a general purpose bucket into the NTFS volume was measured on 2026-12-09 (ONTAP
  9.19.1P4D3, this environment, 3 calls per item): the owner, the inherited ACL and the ONTAP audit
  record were the same as for `PutObject`, and the new file's ACL comes from its parent directory. The
  results, with an AD-joined SVM beside them, are in
  [S3 Access Point の権限設計](../../docs/ja/domains/security-governance/notes/access-point-authorization-layers.md).
  To repeat them you need a second Windows user and a Windows client, which this template does not
  create: see [Checking who can open the files over SMB](#checking-who-can-open-the-files-over-smb).

## Checking who can open the files over SMB

The template has one local SMB user (`smbtest`) and a Linux client, so it cannot show whether a second
Windows user is refused. The 2026-12-09 run (this environment, ONTAP 9.19.1P4D3, `ap-northeast-1`, one run)
added the pieces below by hand. The sequence is what that run did. The commands are shown as a guide and
were not re-run in exactly this form, and nothing here is a script in this directory.

1. **A Windows client.** A Windows Server 2022 instance (`t3.large`) in the same subnet, with the stack's
   output `ClientSecurityGroupId` as its security group (the file system allows SMB from that group) and an
   instance profile you create yourself with `AmazonSSMManagedInstanceCore`. The run connected to it with
   Systems Manager Run Command (running as `SYSTEM`) and used `net use`.
2. **More local users.** `ontap-setup.py` creates only `smbtest`. The run added `authorized` and `denied`
   through the ONTAP REST API (`POST /api/protocols/cifs/local-users`, from the client instance, as
   `ontap-setup.py` does). `GET /api/protocols/cifs/local-users?fields=sid` returns the SIDs you need below.
3. **An access point for another user.** `setup-ontap.sh` creates the NTFS access point for `smbtest`
   only. To create one for another local user, pass the same shape as a JSON file (not CLI shorthand, see
   [Live test](#live-test)) to `aws fsx create-and-attach-s3-access-point`. A second access point on the
   same volume was accepted.
4. **ACLs on a parent directory.** From a Windows client, `icacls /grant` and `Set-Acl` failed for the CIFS
   server's *local* users ("No mapping between account names and security IDs", "Some or all identity
   references could not be translated"), also with the SID written out. We think the client cannot
   translate SIDs of the file server's local accounts (not confirmed). What worked was Windows PowerShell
   5.1 (.NET Framework) writing only the DACL with a `SecurityIdentifier`:

   ```powershell
   $di  = New-Object System.IO.DirectoryInfo('\\<svm-dns-name>\ct_ntfs\parent')
   $acl = $di.GetAccessControl([System.Security.AccessControl.AccessControlSections]::Access)
   $acl.SetAccessRuleProtection($true, $false)          # stop inheritance, drop the inherited entries
   foreach ($sid in '<administrators-sid>', '<access-point-user-sid>') {
     $id = New-Object System.Security.Principal.SecurityIdentifier($sid)
     $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule(
       $id, 'Modify', 'ContainerInherit,ObjectInherit', 'None', 'Allow')))
   }
   $di.SetAccessControl($acl)
   ```

   Two details from the run. Run `icacls /inheritance:r` alone and the owner can still change the DACL but
   can no longer create children, so add your own entry in the same step. And a `CopyObject` into a directory
   whose ACL lacks the access point's user fails with `AccessDenied` and creates nothing.
5. **Two users from one Windows client.** `net use` keeps one credential per server name; a second
   connection to the same name appeared to reuse the first or to fail (the cause was not examined). The run used the SVM's DNS name for one user
   and its IP address for the other, ran `net use * /delete` before each set, and printed the exit code of
   every `net use`. A read that "succeeded" for the user who should be refused was a failed connection
   that had been discarded. The same files measured again after fixing this were refused (7 of 7).
6. **Auditing, if you turn it on.** The run wrote the logs to a volume created with the Amazon FSx API
   and enabled the audit configuration with `POST /api/protocols/audit`. The volume is not a stack
   resource and **blocks teardown**, see [Teardown](#teardown).

## Secrets

`setup-environment.sh` creates two Secrets Manager secrets, if no secret of that name exists. An existing
one is reused and its value is not checked. Each holds JSON `{"username": ..., "password": ...}`; the
password is 24 random letters and digits, generated on your machine, written through a file with mode
0600 and never printed. After the stack exists, both are tagged `FileSystemId=<fs-id>` and
`Purpose=s3ap-copy-test`.

| Secret | Holds | Read by | Deleted by |
|---|---|---|---|
| `<NamePrefix>-fsx-ontap-fsxadmin-credentials` | `fsxadmin` and its password | CloudFormation at stack creation (it becomes the file system's `fsxadmin` password, through the template parameter `FsxAdminSecretName`, so it appears in no parameter or output); `ontap-setup.py` on the client, to log in to the ONTAP REST API | `teardown.sh --delete-secrets` |
| `<NamePrefix>-smb-local-user` | `smbtest` and its password | `ontap-setup.py` (creates the local SMB user, and mounts the share with `--verify`); `setup-ontap.sh` (takes the user name for the NTFS access point) | `teardown.sh --delete-secrets` |

The client's IAM role can read secrets whose names start with `<NamePrefix>-`. Without `--delete-secrets`
both secrets stay (about $0.40 per month each, per the note in `teardown.sh`) and the next
`setup-environment.sh` with the same prefix reuses them.

With an existing file system the `fsxadmin` secret is yours: `setup-environment.sh` neither creates nor tags it,
and `teardown.sh --delete-secrets` never removes it. With an existing SVM or volume no SMB user's secret is created either, but
`teardown.sh --delete-secrets` still removes a secret named `<NamePrefix>-smb-local-user` if one exists. If another
environment uses the same prefix, give this one its own `--name-prefix`.

## Differences from the measured environment

The notes in this repository cite measurements from one environment: ONTAP 9.19.1P4D1, first-generation
Single-AZ (`SINGLE_AZ_1`), 1024 GiB SSD, 128 MBps, Amazon Linux 2023 on `t3.large`. This template builds
the same configuration, called the *measured environment* below. A different ONTAP version, throughput or
client changes what you measure; state the difference before comparing.

| Measured environment | Here | Why |
|---|---|---|
| Automatic backups kept 30 days | `AutomaticBackupRetentionDays` defaults to 0 | A disposable file system should leave no backup after teardown. Set 30 to match |
| Copy source `ct_src` on a second, shared file system | Volume `ct_src` on this file system | The second file system was not part of this environment. The DataSync task copies between two volumes of one file system |
| Data-protection volume `ct_smdst` | Not created | No SnapMirror relationship was configured, so it held no data. Create it with `volume create -type DP` if a measurement needs it |
| Shared Systems Manager instance profile | Role created by the stack | The shared profile is not reproducible, and the stack-owned role is deleted with it |
| Access points named `ct-dst-ap`, `ct-ntfs-ap` | `<NamePrefix>-dst-ap`, `<NamePrefix>-ntfs-ap` | Prefix-based names avoid collisions |

## Notes that use this environment

| Note in this repository | What it needs from the environment |
|---|---|
| [S3 Access Points のサーバー側コピーの用途](../../docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md) | UNIX volume with an S3 Access Point, general purpose buckets (versioned with SSE-KMS, EventBridge notification), a directory bucket |
| [S3 Access Points で書いたファイルを NFS と SMB で読む](../../docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md) | UNIX and NTFS volumes, workgroup SMB server, local SMB user, an S3 Access Point per volume, a Linux client with `nfs-utils` and `cifs-utils` |
| [S3 Files と Access Points のコピー連携](../../docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) | UNIX volume with an S3 Access Point, a general purpose bucket |
| [アーカイブ用ツールの選択肢の比較](../../docs/ja/reference/comparison/archive-tiering-library-options.md) | `rclone` and `s5cmd` on the client, a DataSync task between two volumes |

## Files

| File | What it does | Talks to |
|---|---|---|
| `fsxontap-s3ap-copy-test.yaml` | By default creates the security groups, the file system, the SVM (storage virtual machine) `ctdstsvm`, the volumes `ct_src`, `ct_rsync`, `ct_dsnfs`, `ct_dd` and `ct_pv` (UNIX) and `ct_ntfs` (NTFS), the S3 Access Point on `ct_dsnfs`, the client instance and its role, two general purpose buckets, a directory bucket, the restore-event rule with its log group, and optionally a DataSync task. `ExistingFileSystemId`, `ExistingSvmId` and `ExistingVolumeId` leave out the file system, the SVM, or everything but one S3 Access Point (see [Using an existing file system, SVM or volume](#using-an-existing-file-system-svm-or-volume)) | CloudFormation |
| `setup-environment.sh` | Creates the [secrets](#secrets) that are missing (the `fsxadmin` one only for a new file system, the SMB user's only without an existing SVM), checks that the existing IDs belong together, then deploys the stack | AWS API |
| `setup-ontap.sh` | Runs `ontap-setup.py` on the client through AWS Systems Manager (SSM) Run Command, then creates the S3 Access Point on `ct_ntfs`. `--verify` also mounts the volumes and writes one file on each, and writes one object through each access point. With an existing SVM it skips the SMB setup; with an existing volume it only waits for the access point, and `--verify` reads one key | AWS API, ONTAP REST API (through the client) |
| `ontap-setup.py` | Creates the workgroup SMB server `CTSMBSRV` (workgroup `CTSMB`), the local user `smbtest`, the shares `ct_dsnfs` and `ct_ntfs` (ACL: Everyone, full control) and the name mapping `CTSMBSRV\smbtest` to `root`; prints each volume's UUID. With `--skip-smb` (an existing SVM) it creates none of the SMB objects. Safe to run again. Runs on the client instance, not on your machine | ONTAP REST API |
| `teardown.sh` | Removes what the stack created, in order, and reads each step back. Reports only unless `--apply`. Its scope follows the stack outputs (see [Teardown](#teardown)) | AWS API |

No S3 Object Lock, SnapLock, snapshot locking or Vault Lock is configured anywhere, so no retention
setting blocks deletion. Deletion still has to follow the order in [Teardown](#teardown).

`ontap-setup.py` turns TLS certificate verification off when it calls the ONTAP REST API. AWS documents
two options for the `fsxadmin` REST API: disable TLS validation, or trust the AWS certificate authority
bundle for your Region ([Using the ONTAP REST API](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html#netapp-ontap-api),
read 2026-12-08). The script takes the first option because the environment is disposable and the path
is inside the VPC.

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

## What each measurement needs

| Measurement | Resources to use |
|---|---|
| Server-side copy between a volume and a bucket | `<NamePrefix>-dst-ap` and the two buckets; run from the client |
| NFS and SMB visibility after an S3 write | `<NamePrefix>-dst-ap` with NFS on `ct_dsnfs`; `<NamePrefix>-ntfs-ap` with SMB on `ct_ntfs` |
| Restore events | Bucket from output `BucketPlainName`; events land in log group `/aws/events/<NamePrefix>-restore` |
| Copy tools | `rclone`, `s5cmd`, `rsync` on the client; volumes `ct_rsync` and `ct_dd`; the DataSync task `<NamePrefix>-src-to-dsnfs` |

Open a shell on the client with `aws ssm start-session --target <ClientInstanceId>` (the instance has
no SSH key and no inbound rule). To mount a volume by hand, the junction path is `/<volume name>` (for
example `/ct_dsnfs`) and the host is the SVM's NFS DNS name:
`aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids <SvmId> --query "StorageVirtualMachines[0].Endpoints.Nfs.DNSName" --output text`,
then `sudo mount -t nfs -o nfsvers=4.1 <dns-name>:/ct_dsnfs /mnt/ct_dsnfs`, which is what `--verify` does.

## Using this environment with archive-verify-delete

The [archive-verify-delete pattern](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)
asks for the values below when you deploy it. This table says where each one comes from in this
environment. The commands are standard `describe` calls, and the 2026-12-07 run did not execute them;
the pattern itself was not deployed against this environment in that run.

| Pattern parameter | Value in this environment | How to read it |
|---|---|---|
| `AccessPointAlias` and `AccessPointArn` | The `S3AccessPoint.Alias` and `S3AccessPoint.ResourceARN` of `<NamePrefix>-dst-ap` (`ct_dsnfs`, UNIX user `root`, Internet origin) | `aws fsx describe-s3-access-point-attachments --names <NamePrefix>-dst-ap --query "S3AccessPointAttachments[0].S3AccessPoint"` |
| `AccessPointAlias` for the NTFS access point | If you point the pattern at `<NamePrefix>-ntfs-ap` (volume `ct_ntfs`, a Windows user) instead, the same command with `--names <NamePrefix>-ntfs-ap`. The table above gives only the UNIX access point | `aws fsx describe-s3-access-point-attachments --names <NamePrefix>-ntfs-ap --query "S3AccessPointAttachments[0].S3AccessPoint.Alias" --output text` |
| `VolumeUuid` | The UUID of `ct_dsnfs`, the volume behind that access point | The `volume UUID: ct_dsnfs ...` line that `setup-ontap.sh` printed in step 4 |
| `OntapManagementIp` | The file system's management endpoint, the one `ontap-setup.py` logs in to with `fsxadmin` | `aws fsx describe-file-systems --file-system-ids <FileSystemId> --query "FileSystems[0].OntapConfiguration.Endpoints.Management"` (DNS name and IP addresses) |
| `OntapSecretArn` | `<NamePrefix>-fsx-ontap-fsxadmin-credentials`, JSON with `username` and `password` | `aws secretsmanager describe-secret --secret-id <NamePrefix>-fsx-ontap-fsxadmin-credentials --query ARN --output text` |
| `VpcId` and `SubnetIds` | The VPC and subnet you chose in step 2 | Your own values. The pattern's REST function and its Fargate task run in this subnet, so it needs the routes the pattern's README lists |
| Reachability | The pattern's REST function must reach the management endpoint on TCP 443. This stack's file system security group allows 443 only from the client group | Add an inbound rule for the pattern's security group on the group in output `FsxSecurityGroupId` |

If you sign in with IAM Identity Center (SSO): on 2026-12-09, with SAM CLI 1.169.0, `sam deploy` stopped
with "Error when retrieving token from sso: Token has expired and refresh failed" while
`aws sts get-caller-identity` succeeded in the same shell. Exporting short-lived credentials first
made the same `sam deploy` work (one failure, then success on the rerun):

```bash
eval "$(aws configure export-credentials --format env)"
```

Other pattern parameters (the archive bucket, notification email, Fargate image) have nothing to do with
this environment. Settings of this environment that change what the pattern sees:

- **Volume access-time settings.** The template does not set `-atime-update` or `-atime-update-period` on any volume,
  so the volumes use the ONTAP defaults. The ONTAP CLI reference gives `-atime-update` a default of `true`
  ([volume modify](https://docs.netapp.com/us-en/ontap-cli/volume-modify.html), read 2026-12-08) and states no
  default for `-atime-update-period`; the value on these volumes was not read. The pattern's `selection=ATIME`
  depends on both. To read them, connect with `ssh fsxadmin@<management DNS name>` and run
  `set -privilege advanced`, then `volume show -vserver ctdstsvm -volume ct_dsnfs -fields atime-update,atime-update-period`
  (not run here).
- **Export policy.** The template does not create or change an NFS export policy; the volumes use the
  one ONTAP gives them. Whether its rule lets uid 0 act as root (`-superuser`, default `none`) was not
  read. The pattern's `reapply.sh` runs `chown` as root on an NFS mount, and ONTAP lets only root change
  an owner by default (`-chown-mode restricted`, [export-policy rule create](https://docs.netapp.com/us-en/ontap-cli/vserver-export-policy-rule-create.html),
  read 2026-12-08). Before relying on it, read the rule with
  `vserver export-policy rule show -vserver ctdstsvm -policyname <policy> -fields clientmatch,rorule,rwrule,superuser`.
- **ONTAP REST user.** Only `fsxadmin` was used. Whether a user with read-only REST permissions is enough
  for the pattern was not tested.
- **Management endpoint.** The file system management endpoint with `fsxadmin`, not an SVM management
  endpoint, is the combination `ontap-setup.py` exercises.

## Test environment and production

Decide each of these again for a production use. The test environment makes the choice that is simplest
to create and delete.

| This environment | What a production use decides separately |
|---|---|
| Access point user is `root`; an SMB user is mapped to `root` | Which file system user each access point acts as, and what that user may read and delete |
| `fsxadmin` credentials in a secret with no rotation; the client role reads every `<NamePrefix>-` secret | Which ONTAP account an application uses, who may read its secret, and how it is rotated |
| TLS verification off for the ONTAP REST API | Whether to trust the AWS certificate authority bundle for your Region |
| First-generation Single-AZ, no automatic backups, volumes deleted without a final backup | The deployment type, the backup policy and the retention requirement |
| SMB shares with Everyone full control; one client security group is the only source | Share ACLs, security group sources and network paths |
| No audit or monitoring configuration (DataSync logging is off) | Logging, alarms and who watches them |
| Client role has `s3:*` on the test buckets and `<NamePrefix>-*` access points | A role limited to the actions a job needs |
| `teardown.sh --apply --delete-secrets` force-deletes the secrets; volumes go without a final backup | Deletion approval, retention and recovery |

## Prerequisites

- An existing VPC and one subnet in it (see [Network routes](#network-routes)).
- `aws` CLI v2 with credentials that can create the resources above, `python3`, `base64`, and
  `shellcheck` only if you lint.
- Region: the measurements used `ap-northeast-1`. Directory buckets need an Availability Zone ID that
  exists in the Region (`DirectoryBucketAzId`, default `apne1-az4`).

## Teardown

```bash
./teardown.sh --region ap-northeast-1            # report only
./teardown.sh --region ap-northeast-1 --apply --delete-secrets
```

Add `--stack-name` and `--name-prefix` if you changed them. The scope follows what the stack created, which
the script reads from the stack outputs:

| Form | Removed | Kept |
|---|---|---|
| New file system | S3 Access Points, bucket contents, every volume, the SVM, the file system, remaining backups, the stack | The two secrets, unless `--delete-secrets` |
| Existing file system | The stack's SVM (output `SvmId`), the volumes and S3 Access Points on it, bucket contents, the stack | The file system, its other SVMs, the `fsxadmin` secret |
| Existing SVM | Only the volumes in the stack's resources (`AWS::FSx::Volume` in `list-stack-resources`), their S3 Access Points, bucket contents, the stack | The SVM and its other volumes and S3 Access Points, the file system, the SMB configuration, the `fsxadmin` secret |
| Existing volume | The stack's S3 Access Point, with the stack | The volume and its data, the SVM, the file system, the `fsxadmin` secret |

The decisions behind the table: the file system is deleted only when the output `FileSystemCreatedByStack` is
`true` and the file system carries the tag `Purpose=s3ap-copy-test`; the SVM only when `SvmCreatedByStack` is
`true`; no volume at all when `VolumesCreatedByStack` is `false`. A stack from before those outputs existed
is treated as having created everything. Read the report-only run before `--apply`: it lists every
volume, access point and SVM it would remove, and prints `kept: SVM ...`, `kept: the existing volume ...` and
`kept: file system ...` for what it leaves. **If you turned on ONTAP auditing and put
its logs on an extra volume (see [SMB checks](#checking-who-can-open-the-files-over-smb)), remove the
audit configuration first.** A volume that holds audit logs cannot be deleted
("Cannot delete the volume because it is configured to hold audit logs"); the volume returns to `CREATED`,
and the SVM and the file system behind it cannot be deleted either. On 2026-12-09 `teardown.sh` waited
its 30 minutes for that volume and then stopped at the SVM delete with exit code 1; it now stops at the
volume with the reason. Remove the configuration through the ONTAP REST API with
`PATCH /api/protocols/audit/<svm-uuid>` (`{"enabled": false}`) and then
`DELETE /api/protocols/audit/<svm-uuid>`. The `DELETE` answered 500 "Final consolidation is in progress"
on the first call and succeeded on the second. Then run `teardown.sh --apply` again.
The script's wait-and-stop on the audit volume was checked against a stubbed `aws` command only, not
against a live file system.

Order and why: S3 Access Points first (a
volume with an access point cannot be deleted), bucket contents next (a versioned bucket is not empty
while a delete marker remains), then volumes with `SkipFinalBackup=true`, the SVM and the file system
through the Amazon FSx API, then the stack. Deleting the volumes through the stack would take a final
backup of each, which is the Amazon FSx default and a billable leftover. Every step is read back; the
script exits non-zero if anything is still there. Without `--delete-secrets` the two [secrets](#secrets)
stay.

## Live test

One run on 2026-12-07 (UTC) in `ap-northeast-1`, default parameters except `NamePrefix=cttest`. Each
step ran once; the timings are single observations.

| Step | Time | Result |
|---|---|---|
| `setup-environment.sh` (stack create) | 18 min 41 s, of which the file system 15 min 6 s | `CREATE_COMPLETE`. The new file system came up on ONTAP 9.19.1P4D3, not the 9.19.1P4D1 of the measured environment; the template cannot pin the version |
| `setup-ontap.sh --verify` (second run, after the fixes below) | 41 s | NFS v4.1 mounts of `ct_dsnfs` and `ct_src`, SMB 3.0 mount of `ct_ntfs`, one file written and removed on each; `cttest-ntfs-ap` reached `AVAILABLE` in about 30 s; PutObject, GetObject and DeleteObject succeeded through both S3 Access Points |
| Client tools | Not timed | `rclone` v1.76.0, `s5cmd` v2.3.0, `rsync` 3.5.2, `nfs-utils`, `cifs-utils` present |

Problems the run found, fixed in these files:

1. `setup-ontap.sh` read the Run Command text from standard input, so every command it sent was
   empty and the wait for the client bootstrap never matched. The text is now passed as an argument.
2. Creating the NTFS access point with CLI shorthand kept the escaped backslash in the Windows
   user name `CTSMBSRV\smbtest`, and the attachment went to `FAILED` ("Failed to lookup the provided user in
   ONTAP"). The same value passed as a JSON file reached `AVAILABLE`.
3. `setup-ontap.sh` exited 0 when an access point was `FAILED` or a probe failed. It now exits 1.

`teardown.sh --apply --delete-secrets` then removed the live stack once (2026-12-07 UTC): access points,
buckets including the directory bucket, volumes, SVM and file system (no backup left), the stack, and both
secrets, each read back as gone. That run found two problems in the script's waiting, fixed in
`teardown.sh`: a wait for a deleted resource ran to its 30-minute limit even though the resource was
already gone, and a secret deleted with `--force-delete-without-recovery` stays describable for a few
seconds, so the secret step now polls until it disappears.

The `volume UUID:` lines of `ontap-setup.py`, the `FsxSecurityGroupId` output and the look-up commands in this
README were added after that run. They passed static checks (`cfn-lint`, `shellcheck`, a stubbed call of the
UUID function) and were not run against a live file system.

### On an existing file system

One run on 2026-12-10 (UTC) in `ap-northeast-1` against an existing first-generation Single-AZ file system
(1,024 GiB, 128 MBps, ONTAP 9.19.1P4D3) that already held five SVMs used by other work, with
`--existing-file-system-id`, `--fsxadmin-secret` (the file system's existing secret), `NamePrefix=ctmaru`
and `CreateDataSync=false`. Each step ran once.

| Step | Time | Result |
|---|---|---|
| `setup-environment.sh` (stack create) | 3 min 57 s (22:34:23 to 22:38:20 UTC), of which the SVM 2 min 2 s | `CREATE_COMPLETE`. Outputs `FileSystemCreatedByStack=false`, `FileSystemId` the existing file system. No file system and no file system security group created; the existing secret was neither created nor tagged |
| `setup-ontap.sh --verify` | 1 min 23 s (22:39:02 to 22:40:25 UTC) | The first login with the existing secret succeeded. SMB server, local user, two shares and the name mapping created on the new SVM; NFS and SMB mounts wrote and removed one file each; `ctmaru-ntfs-ap` reached `AVAILABLE` in about 70 s; PutObject, GetObject and DeleteObject succeeded through both S3 Access Points |
| `teardown.sh` report only, then `--apply --delete-secrets` | Not timed | The report listed the two access points, the six `ct_*` volumes and the SVM of this stack only, and `kept: file system ...`. The apply removed them, the stack, the buckets and the SMB user's secret, each read back as gone |

The SVMs, volumes and S3 Access Points of the file system were listed before and after. The only
difference was the stack's SVM, its seven volumes (six `ct_*` and the SVM root) and its two access points.
The file system stayed `AVAILABLE`, no backup was created, and the existing `fsxadmin` secret was
unchanged (its last-changed date stayed at the earlier one). The client security group reached the file
system because that file system's security group already allowed the VPC's CIDR; a file system whose groups
do not was not tried.

A report-only run against a stack created before this change (no `FileSystemCreatedByStack` output, its own
file system tagged `Purpose=s3ap-copy-test`) listed its SVM once and its file system for deletion, as before.

### On an existing SVM

One run on 2026-12-10 (UTC) in `ap-northeast-1`, on the same existing file system (first-generation Single-AZ,
1,024 GiB, 128 MBps, ONTAP 9.19.1P4D3, five other SVMs), in an SVM that already had an SMB server (workgroup
mode, not joined to Active Directory). Options: `--existing-file-system-id`, `--existing-svm-id`,
`--access-point-user-type WINDOWS`, `--access-point-user-name administrator` (a user of that SMB server),
`NamePrefix=ctsvm`. Each step ran once.

| Step | Time | Result |
|---|---|---|
| `setup-environment.sh` | 3 min 38 s (23:28:24 to 23:32:02 UTC) | The six test volumes, the client and the buckets were created. No SVM, no DataSync task, no SMB user secret |
| `setup-ontap.sh --verify` | About 1 min 11 s (23:32:02 to 23:33:13 UTC) | It printed `existing SVM ...: no SMB server, local user, share or name mapping created`; 0 lines about creating an SMB object. NFS v4.1 writes and removals on `ct_dsnfs` and `ct_src` succeeded. The access point on the NTFS volume, for the existing Windows user, reached `AVAILABLE` in about 50 s. PutObject, GetObject and DeleteObject succeeded through both access points |
| `teardown.sh` report only, then `--apply --delete-secrets` | Not timed | The report listed the stack's six volumes (the same as `list-stack-resources`) and two access points, and `kept: SVM`, `kept: file system`. After the apply, the SVM's volume list (11 volumes) and the file system's access point list (8 entries) were the same as before |

### On an existing volume

One run on 2026-12-10 (UTC) in `ap-northeast-1`, in the same SVM, on an existing 2 GiB UNIX volume (root
owned by uid 0, gid 0, mode 755, no access point). Options: `--existing-file-system-id`, `--existing-svm-id`,
`--existing-volume-id`, `--access-point-user-type UNIX`, `--access-point-user-name pcuser`, the default network origin
(`Internet`), `NamePrefix=ctvol`. Each step ran once.

| Step | Time | Result |
|---|---|---|
| `setup-environment.sh` | 38 s (23:37:23 to 23:38:01 UTC) | The only resource created was one `AWS::FSx::S3AccessPointAttachment` |
| `setup-ontap.sh --verify` | Not timed | Read only (ListObjectsV2, one key); it succeeded (`KeyCount` 1). Nothing was written to the volume |
| `teardown.sh` report only, then `--apply` | 1 min 4 s for the apply (23:40:27 to 23:41:31 UTC) | The report showed `kept: SVM`, `kept: the existing volume` and `kept: file system`, and only the stack deletion. A read-back confirmed the access point and the stack were gone. The volume list and the access point list were the same as before |

Writing as `pcuser` was not tried, because the run was set not to write to an existing volume. The root mode 755 suggests
`pcuser` cannot write at the volume root, but that is not confirmed.

Two more checks. `setup-environment.sh` with `--existing-volume-id` and no user stopped with exit code 2 and
`--existing-volume-id needs --access-point-user-type UNIX or WINDOWS`. The template's Rules were exercised by calling
`aws cloudformation create-stack` with a made-up volume ID and no `AccessPointUserType`: it stopped 3 seconds after
the create started with `Parameter validation failed: assertion error: ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).`
and created no resource. `create-change-set` with the same values reached `CREATE_COMPLETE`, so the Rules stop the
stack when the change set is executed, not when it is created.

## Not tested with this template

- Other Regions and ONTAP versions (reason: budget; each needs its own file system).
- Multi-AZ and second-generation file systems (`SINGLE_AZ_2`, `MULTI_AZ_2`) (reason: out of scope for this
  template; they use different price rows and a different `DeploymentType` parameter set).
- Active Directory joined SVMs, new or existing (reason: out of scope; see [`examples/multiprotocol-ad/`](../multiprotocol-ad/). An existing SVM gets no SMB configuration from this template, so the effect is expected to be small, but it was not tried).
- A subnet that reaches Systems Manager and Amazon S3 only through VPC endpoints (reason: time; the
  routes of the 2026-12-07 run are not recorded).
- An existing file system whose security groups do not let the client in (reason: budget; the template does not
  change another file system's security groups, so this needs a file system of its own).
- An S3 Access Point with `--access-point-network-origin VPC`, called through a VPC endpoint (reason: time; the endpoint
  has to be prepared separately).
- An S3 Access Point for a Windows user on an existing volume (reason: time; the run used a UNIX user).
- An existing SVM where the export policy of the new volumes does not let the client in (reason: time; it did on
  the SVM tested).
- Writing through the access point on an existing volume (reason: out of scope; the run deliberately wrote nothing to an existing volume).
