---
title: "The S3 Access Points copy-test environment can also be built on an existing file system, SVM or volume: a deploy and teardown guide for operators"
lifecycle: [build, operate]
domains: [data-utilization]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: en
---

# Deploying and removing the S3 Access Points copy-test environment on an existing file system, SVM or volume (for operators)

The CloudFormation template and scripts in [`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) build a disposable test environment, and they can also build on top of an Amazon FSx for NetApp ONTAP (FSx for ONTAP) file system, SVM or volume that is already running. This guide is for the infrastructure and storage staff who deploy and remove it. It covers how to choose a form, what each form requires, the parameters and what teardown removes.

## What you will learn

- Which of the 4 forms (new, existing file system, existing SVM, existing volume) to choose in which situation
- For each form, the prerequisites to check before you run, and the commands that check them
- The parameters of each form, and the combinations that the template Rules refuse
- Why `AccessPointUserType` and `AccessPointUserName` are required in the existing volume form
- Why the network origin of an S3 Access Point cannot be changed after creation
- What teardown removes and what it keeps, and which stack outputs decide that scope
- Which message points to which place when a step fails
- That an existing file system shares its throughput with its other SVMs

## What this note does not answer

- How to read the template and scripts, and what to run after changing them. The [developer guide](s3ap-copy-env-developer-guide.md) covers that
- How to call the S3 Access Point that gets created. The [user guide](s3ap-copy-env-user-guide.md) covers that
- The new form's steps, the cost estimate and how to look up values. The [examples README](../../../../../examples/s3-access-points-copy/README.md) and the [environment note](../../../../ja/domains/data-utilization/notes/s3ap-copy-test-environment.md) (日本語) cover those
- Second-generation and Multi-AZ file systems, and SVMs joined to Active Directory (not tested)
- A production design. This environment is a test configuration; what to decide separately for production is in "Test environment and production" in the examples README

## Prerequisite level

intermediate

## Body

> This is the English translation. Japanese is authoritative for technical accuracy. Please report any discrepancy.
>
> **Evidence**: `verified` (tested 2026-12-10 UTC, `ap-northeast-1`, first-generation `SINGLE_AZ_1`, 1,024 GiB, 128 MBps, ONTAP 9.19.1P4D3). The existing file system, existing SVM and existing volume forms were each run once on an existing file system that already had five SVMs used by other work. Durations are single observations; the variance was not measured. What was not tested is listed in "What was not tested" at the end.

### Choosing among the 4 forms

In this guide, a "form" is a combination of what the template creates new and what it uses as already existing. The form is decided by which parameters name existing resources.

| Situation | Form | What you set | What the stack creates | What the stack does not create |
|---|---|---|---|---|
| An empty environment; you want the whole file system, or you measure time or throughput | New (default) | Nothing | File system, SVM, 6 volumes, S3 Access Point (UNIX, `root`), client, buckets, EventBridge rule, log group, DataSync (optional) | Nothing |
| A file system is running, and adding one test SVM is acceptable | Existing file system | `ExistingFileSystemId` | An SVM and the same volumes as the new form | The file system and its security group |
| An SVM exists, possibly with an SMB server, and adding test volumes to it is acceptable | Existing SVM | Also `ExistingSvmId` | 6 volumes, S3 Access Point (UNIX, `root`, on the new volume `ct_dsnfs`), client and so on. No DataSync | The SVM, SMB server, local user, shares, name mapping and the SMB user's secret |
| A volume with data exists, and you want exactly one S3 Access Point on it | Existing volume | Also `ExistingVolumeId`, `AccessPointUserType` and `AccessPointUserName` | One S3 Access Point on that volume (named `<NamePrefix>-ap`) | The volume, client, buckets, rule, DataSync and every ONTAP setting |

The stack touches less from top to bottom. Choose in this order:

1. Only the existing volume form touches a volume that holds other people's data. It creates one entrance through which the contents can be read and written. If you cannot decide which user it acts as, do not choose this form
2. If an SVM can take test volumes, first consider whether the existing SVM form is enough. It creates nothing in the SVM's SMB server or users
3. If adding an SVM is acceptable, use the existing file system form. It needs a free slot under the SVM limit
4. To measure time or throughput, use the new form. An existing file system shares its throughput capacity with its other SVMs

### What each form requires, and the commands that check it

The checking commands only read; none of them changes anything. What `setup-environment.sh` checks by itself is in the right column. When a check disagrees, the script stops with exit code 2 before it calls CloudFormation. The IDs are examples.

#### Existing file system form

| Prerequisite | Command that checks it | Script check |
|---|---|---|
| The file system is in the same VPC as `--vpc-id` | `aws fsx describe-file-systems --file-system-ids fs-0123456789abcdef0 --query 'FileSystems[0].VpcId'` | Yes. A different VPC gives `file system ... is not in ...` |
| A free SVM slot exists | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'length(StorageVirtualMachines)'`. The limit is in [Maximum number of SVMs per file system](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-svms.html#max-svms): 6 at 128 MBps on one HA pair (checked 2026-12-10) | No. At the limit, the create fails |
| No SVM already uses `SvmName` (default `ctdstsvm`) | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'StorageVirtualMachines[].Name'` | No. If one exists, change it with `--param SvmName=` |
| The file system's security groups let the client through: TCP 111, 635, 2049, 4045-4046, 445, 443 and UDP 111, 635, 2049, 4045-4046 | `aws fsx describe-file-systems --file-system-ids fs-0123456789abcdef0 --query 'FileSystems[0].NetworkInterfaceIds'`, then `aws ec2 describe-network-interfaces --network-interface-ids <eni-id> --query 'NetworkInterfaces[].Groups'` for each ID, then `aws ec2 describe-security-groups --group-ids <group-id>` | No. The template does not change another file system's security groups. `--verify` is the first step that fails when they block the client |
| A secret holds that file system's `fsxadmin` password | `aws secretsmanager list-secrets --filters Key=tag-value,Values=fs-0123456789abcdef0`. Use the one whose tags or description name the file system | Checks only that it exists (`--fsxadmin-secret`), not its contents |

In this form, `StorageCapacityGiB`, `ThroughputCapacity` and `AutomaticBackupRetentionDays` are ignored. The `fsxadmin` secret is neither created nor changed. If its password is wrong, `ontap-setup.py` stops at the first `HTTP 401`. Do not run it again with the same secret: repeated failed logins can lock `fsxadmin`.

#### Existing SVM form

Check the following in addition to the existing file system prerequisites. A free SVM slot is not needed.

| Prerequisite | Command that checks it | Script check |
|---|---|---|
| The SVM is on the file system of `--existing-file-system-id` | `aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids svm-0123456789abcdef0 --query 'StorageVirtualMachines[0].FileSystemId'` | Yes. A different file system gives `SVM ... is not on ...` |
| The SVM has no volume named `ct_src`, `ct_rsync`, `ct_dsnfs`, `ct_dd`, `ct_pv` or `ct_ntfs` | `aws fsx describe-volumes --filters Name=storage-virtual-machine-id,Values=svm-0123456789abcdef0 --query 'Volumes[].Name'` | No. A volume name is unique within an SVM, so do not use this form if one of those names exists (the collision was not tried) |
| The export policy of the new volumes lets the client through | On the SVM, in the ONTAP CLI: `vserver export-policy rule show -vserver <SVM name> -policyname <policy name> -fields clientmatch,rorule,rwrule,superuser` | No. It let the client through on the SVM that was tested. An SVM whose policy does not was not tried |
| If you need the S3 Access Point on the NTFS volume, the SVM has an SMB server and the user named by `AccessPointUserName` | ONTAP REST `GET /api/protocols/cifs/local-users` (for a workgroup local user; call it from a client inside the VPC) | No. Without the user, the S3 Access Point goes to `FAILED` |

In this form the script creates no SMB server, local user, share or name mapping in the SVM (`ontap-setup.py --skip-smb`). The output of `setup-ontap.sh` contains the line `existing SVM ...: no SMB server, local user, share or name mapping created`. The S3 Access Point on the NTFS volume `ct_ntfs` is created only when you pass `AccessPointUserType=WINDOWS` and an `AccessPointUserName` (a user of that SVM's SMB server). Passing `UNIX` has no effect in this form. The UNIX S3 Access Point is created only on the newly created `ct_dsnfs`, always as `root`. It is never attached to an existing volume of the SVM.

`--verify` mounts the newly created `ct_dsnfs` and `ct_src` over NFS, writes one file on each and removes it, and then runs PutObject, GetObject and DeleteObject once through the S3 Access Points of the volumes the stack created. It does not mount over SMB.

#### Existing volume form

This form creates no client and no new SVM, and does not log in to ONTAP. So a free SVM slot, security groups that let the client through, and name collisions are not needed. The script checks that the file system is in the same VPC and that the `fsxadmin` secret exists (it does not use the secret's contents). Check the following.

| Prerequisite | Command that checks it | Script check |
|---|---|---|
| The volume is in the SVM of `--existing-svm-id` | `aws fsx describe-volumes --volume-ids fsvol-0123456789abcdef0 --query 'Volumes[0].OntapConfiguration.StorageVirtualMachineId'` | Yes. A different SVM gives `volume ... is not in ...` |
| The user named by `AccessPointUserName` exists on that SVM | For UNIX, ONTAP REST `name-services/unix-users`; for Windows, `GET /api/protocols/cifs/local-users` (workgroup). Call them from inside the VPC | No. Without the user, the S3 Access Point goes to `FAILED` (`Failed to lookup the provided user in ONTAP`) |
| Whether the volume already has an S3 Access Point | `aws fsx describe-s3-access-point-attachments --filters Name=volume-id,Values=fsvol-0123456789abcdef0 --query 'S3AccessPointAttachments[].Name'` | No. A second S3 Access Point on one volume was accepted once, on an NTFS volume ("Checking who can open the files over SMB" in the examples README) |
| The permissions of whoever runs it | `fsx:CreateAndAttachS3AccessPoint`, plus `s3:CreateAccessPoint`, `s3:GetAccessPoint`, `s3:PutAccessPointPolicy` and `s3:DeleteAccessPoint` (per the [API reference](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateAndAttachS3AccessPoint.html)) | No |

Pass `--subnet-id` and `--fsxadmin-secret` in this form too. The stack creates nothing in the subnet and does not log in to ONTAP, but the template parameter and the script argument are required. `--vpc-id` is the VPC that is used when you set the network origin to `VPC`.

### Running each form

Every form uses `setup-environment.sh`, `setup-ontap.sh` and `teardown.sh` in that order. Pass the same `--region`, `--stack-name` and `--name-prefix` to all three.

```bash
cd examples/s3-access-points-copy
# Existing file system
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <secret name>
# Existing SVM (also creating the S3 Access Point on the NTFS volume, with a Windows user)
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <secret name> \
  --existing-svm-id svm-0123456789abcdef0 \
  --access-point-user-type WINDOWS --access-point-user-name <user of the SMB server>
# Existing volume
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <secret name> \
  --existing-svm-id svm-0123456789abcdef0 --existing-volume-id fsvol-0123456789abcdef0 \
  --access-point-user-type UNIX --access-point-user-name <UNIX user> \
  --access-point-network-origin Internet
# In every form, then
./setup-ontap.sh --region ap-northeast-1 --name-prefix ctexist --verify
```

`setup-ontap.sh` behaves differently by form.

| Form | ONTAP setup | `--verify` |
|---|---|---|
| Existing file system | Creates the SMB server, local user, 2 shares and name mapping in the new SVM. Creates the S3 Access Point on the NTFS volume | Writes and removes one file over each NFS and SMB mount. Runs PutObject, GetObject and DeleteObject through both S3 Access Points |
| Existing SVM | None (`--skip-smb`) | The NFS check, and PutObject, GetObject and DeleteObject through the S3 Access Points of the volumes the stack created. No SMB mount |
| Existing volume | None. Waits for the S3 Access Point to become `AVAILABLE` | A read-only call that lists one key with ListObjectsV2. It writes nothing to the existing volume |

### Parameters

| Parameter | Script argument | Default | Meaning |
|---|---|---|---|
| `ExistingFileSystemId` | `--existing-file-system-id` | Empty (a file system is created) | When set, the SVM and the rest go on that file system |
| `ExistingSvmId` | `--existing-svm-id` | Empty (an SVM is created) | When set, that SVM is used. Needs `ExistingFileSystemId` |
| `ExistingVolumeId` | `--existing-volume-id` | Empty (test volumes are created) | When set, only an S3 Access Point is created on that volume. Needs `ExistingSvmId`, `AccessPointUserType` and `AccessPointUserName` |
| `FsxAdminSecretName` | `--fsxadmin-secret` | `<NamePrefix>-fsx-ontap-fsxadmin-credentials` in the new form | Required from the existing file system form onward: an existing secret that holds that file system's `fsxadmin` password |
| `AccessPointUserType` | `--access-point-user-type` | Empty | `UNIX` or `WINDOWS`. Required in the existing volume form. In the existing SVM form, only `WINDOWS` creates the S3 Access Point on the NTFS volume |
| `AccessPointUserName` | `--access-point-user-name` | Empty | Required in the existing volume form. A UNIX user name, or `DOMAIN\user` or a local user of the SMB server. It must exist on the SVM, and it cannot be changed after creation |
| `AccessPointNetworkOrigin` | `--access-point-network-origin` | `Internet` | `Internet` or `VPC`. It affects only the S3 Access Point on an existing volume. It cannot be changed after creation |
| `SvmName` | `--param SvmName=` | `ctdstsvm` | The name of the SVM the stack creates (new and existing file system forms) |

The shared values (name prefix, Region, VPC, subnet, throughput and so on) are in "Values to decide before you run" in the examples README.

The template Rules refuse the following combinations when the stack is created.

| Combination | Message that stops it |
|---|---|
| `ExistingSvmId` without `ExistingFileSystemId` | `ExistingSvmId needs ExistingFileSystemId (the file system that holds the SVM).` |
| `ExistingVolumeId` without `ExistingSvmId` | `ExistingVolumeId needs ExistingSvmId (the SVM that holds the volume).` |
| `ExistingVolumeId` without `AccessPointUserType` | `ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` |
| `ExistingVolumeId` without `AccessPointUserName` | `ExistingVolumeId needs AccessPointUserName.` |

Calling `create-stack` with a made-up volume ID ended with `Parameter validation failed: assertion error: ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` 3 seconds after the create started, and no resource was created (2026-12-10, once). Creating a change set (`create-change-set`) did not stop there and reached `CREATE_COMPLETE`; the stop comes when the change set is executed. `setup-environment.sh` checks the arguments before that and stops with exit code 2.

### Why the user is required in the existing volume form

In the existing volume form, `AccessPointUserType` and `AccessPointUserName` have no default, and both the script and the template stop without them. The reasons are these.

- A request through an S3 Access Point, whichever IAM principal made it, is authorized as the one file system user bound to the S3 Access Point, against the volume's permissions (UNIX mode bits, NTFS ACLs). The range that user can read and write in the volume at the time you create the S3 Access Point becomes the range the S3 Access Point exposes
- If the default were `root`, an S3 Access Point that can read and write every file in the volume would be created without anyone noticing. An existing volume holds other people's data, so the person who creates the S3 Access Point has to choose who it acts as
- The user must exist on the SVM. If it does not, the S3 Access Point goes to `FAILED` (`Failed to lookup the provided user in ONTAP`). It cannot be changed after creation, because the Amazon FSx API has no operation that updates an S3 Access Point attachment. To change it, remove the S3 Access Point and create it again. The alias and ARN change too

The default UNIX users on the SVM that was tested were `nobody` (65535), `pcuser` (65534) and `root` (0) (ONTAP REST `name-services/unix-users`, 2026-12-10). The existing volume run used `pcuser`. What each user can read and write is decided by the volume's permissions. How it looks to the caller is in the [user guide](s3ap-copy-env-user-guide.md).

### Why the network origin cannot be changed after creation

`AccessPointNetworkOrigin` affects only the S3 Access Point on an existing volume.

| Value | Requests the S3 Access Point accepts | Status |
|---|---|---|
| `Internet` (default) | From the internet. From inside a VPC too, through an S3 gateway endpoint | The value used in this guide's run. Calls from inside a VPC were confirmed in separate measurements on 2026-08-17 and 2026-08-18 |
| `VPC` | Only from the VPC given at creation, through an S3 gateway endpoint or an interface endpoint. Not from outside that VPC | Not tested |

Because it cannot be changed after creation, changing it means deleting the stack and creating it again, and the alias and ARN change. Decide the value with the users before you create it. To read it, use `aws s3control get-access-point --account-id <account ID> --name <S3 Access Point name> --query NetworkOrigin`. How the authorization of an S3 Access Point is layered is in [S3 Access Point authorization design](../../security-governance/notes/access-point-authorization-layers.md).

### Sharing throughput on an existing file system

In the existing file system form and the existing SVM form, the stack's volumes and S3 Access Points share the file system's throughput capacity with its other SVMs. The file system's SSD storage and throughput capacity are already billed, so the stack's cost drops to the client and the buckets and so on.

- A time or throughput measurement is affected by the load of other work. Use a dedicated file system for measurements (the new form)
- The stack's `ThroughputCapacity` is ignored in the existing file system form and the existing SVM form. Whether to change the file system's throughput capacity is the decision of whoever owns that file system
- How the performance of the other SVMs changes while the stack's SVM is running was not measured<!-- spoke-checked: performance -->
- Volumes are thin provisioned and use capacity only for the data stored in them ([Managing FSx for ONTAP volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html), checked 2026-12-10). A volume's size is an upper limit

### What teardown removes

`teardown.sh` reads the stack outputs and decides from them what to remove.

| Form | What it removes | What it keeps |
|---|---|---|
| New | S3 Access Points, bucket contents, volumes (no final backup), the SVM, the file system, remaining backups, the stack | The 2 secrets, unless you pass `--delete-secrets` |
| Existing file system | The stack's SVM and its volumes, S3 Access Points, bucket contents, the stack | The file system, other SVMs, the `fsxadmin` secret |
| Existing SVM | The volumes the stack created (`AWS::FSx::Volume` in `list-stack-resources`) with their S3 Access Points, bucket contents, the stack | The SVM, the SVM's existing volumes and S3 Access Points, the file system, the SMB configuration, the `fsxadmin` secret |
| Existing volume | Only the S3 Access Point, through the stack deletion | Everything about the volume (data included), the SVM, the file system |

The outputs that decide the scope are these.

- The file system is deleted only when the output `FileSystemCreatedByStack` is `true` and the file system carries the tag `Purpose=s3ap-copy-test`. Without the tag, it is not deleted
- The SVM is deleted only when the output `SvmCreatedByStack` is `true`
- Except when the whole file system goes, volumes are only those listed as resources of the stack. In the existing volume form, no volume is deleted
- A stack from before the new outputs existed is treated as having created everything (the previous behavior)

Check the scope with a report-only run (no `--apply`). What it keeps appears as the lines `kept: SVM ...`, `kept: the existing volume; the stack's S3 Access Point on it goes with the stack` and `kept: file system ... (not created by this stack), its other SVMs, and the fsxadmin secret`.

```bash
./teardown.sh --region ap-northeast-1 --name-prefix ctexist                        # report only
./teardown.sh --region ap-northeast-1 --name-prefix ctexist --apply --delete-secrets
```

`--delete-secrets` removes the secret `<NamePrefix>-smb-local-user` when it exists, and the `fsxadmin` secret only when the stack created the file system. On an existing file system the `fsxadmin` secret stays. In the existing SVM and existing volume forms the scripts do not create `<NamePrefix>-smb-local-user`. If you run another environment with the same prefix, its secret of that name exists and `--delete-secrets` removes it. Use a different `--name-prefix` for each form.

If you put ONTAP audit logs on a separate volume created through the Amazon FSx API, remove the audit configuration before teardown. The steps are in "Teardown" in the examples README.

### When a step fails

| What you see | Cause | Where to look |
|---|---|---|
| `--existing-file-system-id needs --fsxadmin-secret` (exit code 2) | The existing file system has no secret name | Pass `--fsxadmin-secret` |
| `secret ... not found`, `file system ... is not in ...`, `SVM ... is not on ...`, `volume ... is not in ...` (exit code 2) | The IDs you passed do not belong together | Read the IDs again with the commands in "What each form requires, and the commands that check it" |
| `--existing-svm-id needs --existing-file-system-id`, `--existing-volume-id needs --existing-svm-id` (exit code 2) | An argument is missing | The table in "Parameters" |
| `--existing-volume-id needs --access-point-user-type UNIX or WINDOWS`, `--existing-volume-id needs --access-point-user-name` (exit code 2) | The user was not passed | "Why the user is required in the existing volume form" |
| The stack create fails at the SVM | The SVM limit is reached, or an SVM with that name exists | The SVM slot and name commands under the prerequisites. `aws cloudformation describe-stack-events --stack-name <stack> --query "StackEvents[?ResourceStatus=='CREATE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text` |
| `ontap-setup.py` stops with `HTTP 401` | The secret's password is not that file system's `fsxadmin` password | Do not retry; repeated failures can lock the user. Compare the secret's `LastChangedDate` with the file system's creation time |
| `NFS mount FAILED` | A port is closed, or the client lacks the packages. In an existing SVM, also suspect the export policy (not tried) | On the client, `cat /var/log/client-bootstrap.log`. The security group and export policy rows under the prerequisites |
| `access point ...: FAILED` (exit code 1) | The user is not on the SVM, or the user name has the wrong form (for example a doubled backslash) | `aws fsx describe-s3-access-point-attachments --names <name> --query "S3AccessPointAttachments[0].LifecycleTransitionReason"` |
| `access point ...: MISCONFIGURED` (exit code 1) | The S3 Access Point has a configuration problem. Amazon FSx checks periodically and returns it to `AVAILABLE` once the problem is resolved | Read `LifecycleTransitionReason` with the same command, fix the cause and run `setup-ontap.sh` again |
| `--verify` of the existing volume form reports `FAILED` (exit code 1) | AccessDenied: the user's permission on the volume root, or a caller outside the VPC while the network origin is `VPC` | `aws s3api list-objects-v2 --bucket arn:aws:s3:<region>:<account ID>:accesspoint/<name>` shows the error. To tell the layers apart, see [`AccessDenied` tells you which layer refused](../../security-governance/notes/access-point-authorization-layers.md#accessdenied-tells-you-which-layer-refused) |
| `STILL THERE` from `teardown.sh` (exit code 1) | A resource did not disappear within the 30-minute wait | Run `--apply` again. It removes what is left and skips what is gone |

Failures that do not depend on the form, such as the client not registering with Systems Manager or `create-secret` failing, are in "When a step fails" in the examples README.

### What was measured

2026-12-10 (UTC), `ap-northeast-1`. One existing file system (first-generation `SINGLE_AZ_1`, 1,024 GiB, 128 MBps, ONTAP 9.19.1P4D3, five SVMs used by other work). Each form was run once.

| Form | Run | Duration (once) | Result |
|---|---|---|---|
| Existing file system (`NamePrefix=ctmaru`, new SVM) | Stack create | 3 min 57 s (of which the SVM 2 min 2 s) | `CREATE_COMPLETE` |
| | `setup-ontap.sh --verify` | 1 min 23 s | Login with the existing secret, the NFS and SMB checks, and PutObject, GetObject and DeleteObject through 2 S3 Access Points all succeeded |
| | Before and after listings (SVMs, volumes and S3 Access Points of the file system) | Not timed | The only difference was the stack's SVM, 7 volumes (6 `ct_*` and the SVM root) and 2 S3 Access Points. The `fsxadmin` secret's last-changed date did not change and no backup was created |
| Existing SVM (an SVM with an SMB server, not joined to AD; `NamePrefix=ctsvm`, `AccessPointUserType=WINDOWS`, `AccessPointUserName=administrator`) | `setup-environment.sh` | 3 min 38 s | 0 lines about creating SMB objects. The S3 Access Point on the NTFS volume, with an existing Windows user, reached `AVAILABLE` in about 50 s |
| | `setup-ontap.sh --verify` | About 1 min 11 s | Wrote and removed a file on `ct_dsnfs` and `ct_src` over NFS v4.1. PutObject, GetObject and DeleteObject succeeded through 2 S3 Access Points |
| | Teardown | Not timed | The report listed only the stack's 6 volumes (they matched `list-stack-resources`) and 2 S3 Access Points, with `kept: SVM` and `kept: file system`. After the run, the SVM's volume list (11 volumes) and the file system's S3 Access Point list (8 entries) were the same as before |
| Existing volume (a 2 GiB UNIX volume in the same SVM; root uid 0, gid 0, mode 755; no S3 Access Point; `NamePrefix=ctvol`, `AccessPointUserType=UNIX`, `AccessPointUserName=pcuser`, network origin `Internet`) | Stack create | 38 s | The only resource created was one `AWS::FSx::S3AccessPointAttachment` |
| | `setup-ontap.sh --verify` | Not timed | Succeeded with a read only (ListObjectsV2, `KeyCount` 1) |
| | Teardown | 1 min 4 s | The report showed `kept: SVM`, `kept: the existing volume`, `kept: file system` and only the stack deletion. A read-back confirmed the S3 Access Point and the stack were gone. The volume and S3 Access Point lists were the same as before creation |

Two more checks were made. Passing only a volume to `setup-environment.sh`, with no user, stopped with exit code 2. A report-only teardown against a stack made before the change (no new outputs, file system created by the stack) listed one SVM and the file system, as before.

### What was not tested

- An existing file system whose security groups do not let the client through (reason: budget. The template does not change another file system's security groups, so a dedicated environment is needed)
- An existing SVM joined to Active Directory (reason: out of scope. It creates no SMB configuration, so the effect is expected to be small, but it was not tried. AD is covered by [`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/))
- An S3 Access Point with `AccessPointNetworkOrigin=VPC`, and calls through a VPC endpoint (reason: time. A VPC endpoint has to be prepared separately)
- An S3 Access Point for a Windows user in the existing volume form (reason: time. The run used a UNIX user only)
- An existing SVM where the export policy of the new volumes does not let the client through (reason: time. It let the client through on the SVM tested)
- Writing as `pcuser` (reason: out of scope. The run deliberately wrote nothing to an existing volume. The root mode 755 suggests `pcuser` cannot write at the root, but that was not confirmed)

## Read next

[Developer guide for the S3 Access Points copy-test environment](s3ap-copy-env-developer-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/data-utilization/notes/s3ap-copy-env-operator-guide.md) | [English](s3ap-copy-env-operator-guide.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->
