---
title: "The 4 forms of the copy-test environment are decided by three `Existing*Id` parameters, and the scripts act on the outputs they read back: a developer guide"
lifecycle: [build, operate]
domains: [data-utilization]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: en
---

# Reading and extending the template and scripts of the S3 Access Points copy-test environment (for developers)

This guide is for people who read or change the template and scripts in [`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/). It covers which resources each form creates, how Conditions, Rules and outputs relate, which outputs decide the scope of teardown, and what to run after a change.

## What you will learn

- Which resources each of the 4 forms (new, existing file system, existing SVM, existing volume) creates, and which it does not
- How three parameters pass through the Conditions to switch resources and outputs
- Which combinations the Rules refuse, and why
- Which outputs `teardown.sh` and `setup-ontap.sh` read to change what they do
- The order of the checks to run after a change, and what each one finds

## What this note does not answer

- How to choose a form, deploy and remove. The [operator guide](s3ap-copy-env-operator-guide.md) covers that
- How to call the S3 Access Point that gets created. The [user guide](s3ap-copy-env-user-guide.md) covers that
- The design decisions of the new form and the result of one run. The [environment note](../../../../ja/domains/data-utilization/notes/s3ap-copy-test-environment.md) (日本語) covers those
- Changes for second-generation or Multi-AZ file systems (not tested)

## Prerequisite level

advanced

## Body

> This is the English translation. Japanese is authoritative for technical accuracy. Please report any discrepancy.
>
> **Evidence**: `verified` (tested 2026-12-10 UTC, `ap-northeast-1`, ONTAP 9.19.1P4D3). The correspondence between template and scripts in this guide was written by reading the files. The live results are one run of each form. This directory has no automated tests; checks come from commands run by hand and from a live run.

### Overall structure

The form is decided only by whether three template parameters, `ExistingFileSystemId`, `ExistingSvmId` and `ExistingVolumeId`, are empty. Whether they are empty becomes the Conditions, and the Conditions switch resources and outputs. The scripts do not recompute the form from their arguments; they read the stack's outputs and parameters back and decide what to do from them.

| File | How it decides the form | What it reads |
|---|---|---|
| `fsxontap-s3ap-copy-test.yaml` | Whether the 3 `Existing*Id` are empty | Parameters |
| `setup-environment.sh` | The combination of arguments (it checks the same combinations as the template Rules, before it calls CloudFormation) | Arguments, AWS `describe` calls |
| `setup-ontap.sh` | The stack outputs `SvmCreatedByStack` and `VolumesCreatedByStack` | Outputs, the parameters `AccessPointUserType` and `AccessPointUserName` |
| `teardown.sh` | The stack outputs `FileSystemCreatedByStack`, `SvmCreatedByStack`, `VolumesCreatedByStack` and `ExistingVolumeAccessPointName` | Outputs, `list-stack-resources`, the file system's tags |
| `ontap-setup.py` | The argument `--skip-smb` | Arguments, passed by `setup-ontap.sh` |

### Resources each form creates

| Resource | Condition | New | Existing file system | Existing SVM | Existing volume |
|---|---|---|---|---|---|
| `FsxSecurityGroup`, `FileSystem` | `CreateFileSystem` | Created | Not created | Not created | Not created |
| `Svm` | `CreateSvm` | Created | Created | Not created | Not created |
| `ClientSecurityGroup`, `ClientRole`, `ClientInstanceProfile`, `Client` | `CreateTestVolumes` | Created | Created | Created | Not created |
| `VolumeSource`, `VolumeRsync`, `VolumeDsnfs`, `VolumeDd`, `VolumePv`, `VolumeNtfs` | `CreateTestVolumes` | Created | Created | Created | Not created |
| `AccessPointUnix` (`<NamePrefix>-dst-ap`, `VolumeDsnfs`, UNIX `root`) | `CreateTestVolumes` | Created | Created | Created | Not created |
| `AccessPointExisting` (`<NamePrefix>-ap`, `ExistingVolumeId`) | `AttachExistingVolume` | Not created | Not created | Not created | Created |
| `BucketPlain`, `BucketVersioned`, `DirectoryBucket`, `RestoreLogGroup`, `RestoreLogPolicy`, `RestoreRule` | `CreateTestVolumes` | Created | Created | Created | Not created |
| `DataSyncSourceLocation`, `DataSyncDestinationLocation`, `DataSyncTask` | `WithDataSync` | Created when `CreateDataSync` is `true` | Created when `CreateDataSync` is `true` | Not created | Not created |

The scripts create some things outside the template.

| What is created | Where | New | Existing file system | Existing SVM | Existing volume |
|---|---|---|---|---|---|
| SMB server, local user, 2 shares, name mapping | `ontap-setup.py` (run by `setup-ontap.sh` through Run Command) | Created | Created | Not created (`--skip-smb`) | Not created |
| The S3 Access Point `<NamePrefix>-ntfs-ap` on `ct_ntfs` | `setup-ontap.sh` (`create-and-attach-s3-access-point`) | Created | Created | Only when you pass `AccessPointUserType=WINDOWS` and `AccessPointUserName` | Not created |
| The SMB user's secret `<NamePrefix>-smb-local-user` | `setup-environment.sh` | Created | Created | Not created | Not created |
| The `fsxadmin` secret | `setup-environment.sh` | Created | Not created (an existing one is used) | Not created (an existing one is used) | Not created (an existing one is used) |

DataSync is not created on an existing SVM because the template cannot build the SVM's ARN (`!GetAtt Svm.ResourceARN` works only when the stack creates the SVM).

### How Conditions, Rules and outputs relate

| Condition | Expression | Where it is used |
|---|---|---|
| `CreateFileSystem` | `ExistingFileSystemId` is empty | `FsxSecurityGroup`, `FileSystem`, the `FileSystemId` of `Svm`, and the outputs `FileSystemId`, `FileSystemCreatedByStack` and `FsxSecurityGroupId` |
| `CreateSvm` | `ExistingSvmId` is empty | `Svm`, the `StorageVirtualMachineId` of each volume, the outputs `SvmId` and `SvmCreatedByStack`, and `WithDataSync` |
| `CreateTestVolumes` | `ExistingVolumeId` is empty | The 4 client resources, the 6 volumes, `AccessPointUnix`, the buckets, the rule, `WithDataSync`, and outputs such as `ClientInstanceId` |
| `AttachExistingVolume` | The negation of `CreateTestVolumes` | `AccessPointExisting` and the output `ExistingVolumeAccessPointName` |
| `WindowsUser`, `HasUserName`, `VpcOrigin` | `AccessPointUserType` is `WINDOWS`, `AccessPointUserName` is not empty, `AccessPointNetworkOrigin` is `VPC` | The `FileSystemIdentity` and `S3AccessPoint` of `AccessPointExisting` |
| `InstallTools` | `InstallCopyTools` is `true` | The client's user data |
| `WithDataSync` | `CreateTestVolumes` and `CreateSvm` and `CreateDataSync` is `true` | The 3 DataSync resources |

Whether the 3 `Existing*Id` parameters are empty gives 8 combinations, and 4 of them make sense. The Rules refuse the rest.

| Rule | Condition (`RuleCondition`) | What it requires |
|---|---|---|
| `ExistingSvmNeedsExistingFileSystem` | `ExistingSvmId` is not empty | `ExistingFileSystemId` is not empty |
| `ExistingVolumeNeedsExistingSvm` | `ExistingVolumeId` is not empty | `ExistingSvmId`, `AccessPointUserType` and `AccessPointUserName` are all not empty |

Without the Rules, a stack with `ExistingVolumeId` and an empty `AccessPointUserName` would go on to create `AccessPointExisting` with a user named `unset`, and the S3 Access Point would probably go to `FAILED` (not tried). The Rules refuse it before any resource is created.

The `FileSystemIdentity` of `AccessPointExisting` has a branch that puts the string `unset` in when `AccessPointUserName` is empty. That branch is never deployed. It is a value that keeps the template valid in the forms where the user name is empty. The Rules stop the combination where `AttachExistingVolume` is true and the user name is empty, before it can be deployed.

The outputs, and who reads them:

| Output | Forms that have it | Value | Read by |
|---|---|---|---|
| `FileSystemId` | All | The file system created, or `ExistingFileSystemId` | `setup-ontap.sh`, `teardown.sh` |
| `FileSystemCreatedByStack` | All | `true` when `CreateFileSystem` | `teardown.sh` (deleting the file system, and deleting the `fsxadmin` secret) |
| `FsxAdminSecretName` | All | The secret name that was passed | `setup-ontap.sh` (logging in to ONTAP) |
| `SvmId` | All | The SVM created, or `ExistingSvmId` | `setup-ontap.sh`, `teardown.sh` |
| `SvmCreatedByStack` | All | `true` when `CreateSvm` | `setup-ontap.sh` (`--skip-smb`), `teardown.sh` (deleting the SVM) |
| `VolumesCreatedByStack` | All | `true` when `CreateTestVolumes` | `setup-ontap.sh` (the early exit of the existing volume form), `teardown.sh` (the scope of volumes) |
| `ExistingVolumeAccessPointName` | Existing volume | `<NamePrefix>-ap` | `setup-ontap.sh` (waiting for `AVAILABLE`), `teardown.sh` (the read-back) |
| `ClientInstanceId`, `ClientSecurityGroupId` | All except existing volume | The client's values | `setup-ontap.sh`, users |
| `FsxSecurityGroupId` | New | The file system's security group | Inbound rules for other tools |
| `BucketPlainName`, `BucketVersionedName`, `DirectoryBucketName`, `UnixAccessPointName` | All except existing volume | The name of each resource | `teardown.sh` (emptying the buckets) |

An output that does not exist comes back as an empty string from `aws cloudformation describe-stacks --query "Stacks[0].Outputs[?OutputKey=='X'].OutputValue" --output text`. The `param()` function in `setup-ontap.sh` uses `| [0]`, so a parameter that does not exist prints `None`. When you compare, handle both the empty string and `None`.

### Which outputs teardown uses to decide its scope

`teardown.sh` reads the outputs first and decides the scope with these variables.

| Variable | Where it comes from | What it decides |
|---|---|---|
| `FS_CREATED` | The output `FileSystemCreatedByStack`. If the output is empty and `FS_ID` is set, `true` (an old stack). Even when `true`, it becomes `false` if the file system lacks the tag `Purpose=s3ap-copy-test` | Deleting the file system and the remaining backups. Deleting the `fsxadmin` secret |
| `SVM_CREATED` | The output `SvmCreatedByStack`. If the output is empty and `SVM_ID` is set, `true` | Deleting the SVM. When `false`, `kept: SVM ...` |
| `VOLS_CREATED` | The output `VolumesCreatedByStack`. If the output is empty and `SVM_ID` is set, `true` | The scope of volumes when `FS_CREATED` is not `true` |
| `VOLS` | All volumes of the file system when `FS_CREATED` is `true`. Otherwise, when `VOLS_CREATED` is `true`, the `AWS::FSx::Volume` entries of `list-stack-resources`. In neither case, empty | Detaching S3 Access Points and deleting volumes |
| `AP_EXISTING` | The output `ExistingVolumeAccessPointName` | The read-back. The S3 Access Point goes away with the stack |

Volumes come from `list-stack-resources` so that no existing volume of an existing SVM is touched. Only when the stack created the file system are all of its volumes in scope. The whole file system goes, and an SVM added by hand has to go too, but it cannot be deleted while it holds volumes.

The deletion order is S3 Access Points, bucket contents, volumes (no final backup), the SVM, the file system, backups, the stack, then secrets. Volumes are removed first through the Amazon FSx API because letting the stack delete them creates a final backup for each volume. Every stage is read back, and the script exits non-zero if anything is still there.

`setup-ontap.sh` also branches on the outputs.

| Condition | What it does |
|---|---|
| `VolumesCreatedByStack` is `false` | Does no ONTAP setup and waits for the S3 Access Point named by `ExistingVolumeAccessPointName` to become `AVAILABLE`. `--verify` lists one key with ListObjectsV2. Exit code 1 if it is not `AVAILABLE` |
| `SvmCreatedByStack` is `false` | `ontap-setup.py --skip-smb`. The NTFS S3 Access Point is created only when the parameter `AccessPointUserType` is `WINDOWS` and `AccessPointUserName` is not empty. Otherwise it prints `skipped S3 Access Point ...` |
| Neither | The normal setup including SMB, and creating the S3 Access Point on `ct_ntfs` |

### What to run after a change

The order goes from cheap and fast to the live environment.

1. **Static checks.** `make cfn` (`cfn-lint`; `CFN_PATHS` includes `examples`) and `make shell` (`shellcheck --severity=style`; `SH_PATHS` includes `examples`). `ontap-setup.py` is not in the scope of `make python` (`PY_PATHS`), so check it with `python3 -m py_compile examples/s3-access-points-copy/ontap-setup.py` and a live run
2. **Negative tests.** Feed it an input that must not pass and see that it stops.
   - Pass `setup-environment.sh` only `--existing-volume-id` and no `--access-point-user-type`. Expect exit code 2 and `--existing-volume-id needs --access-point-user-type UNIX or WINDOWS`
   - Call `aws cloudformation create-stack` directly with a made-up volume ID (a well-formed `fsvol-0123456789abcdef0`) and a real VPC and subnet, without `AccessPointUserType`. Expect `Parameter validation failed: assertion error: ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` within seconds and no resource created (confirmed in 3 seconds on 2026-12-10). The VPC and subnet must be real because the parameter types are `AWS::EC2::VPC::Id` and `AWS::EC2::Subnet::Id`
   - The Rules do not stop at change set creation. `aws cloudformation deploy` uses a change set, so if you remove the pre-check in `setup-environment.sh`, the stop comes when the change set is executed

3. **Checking the teardown scope.** Run a report-only `teardown.sh` against a stack made before the new outputs existed, and see that it lists the same scope as before the change (one SVM and the file system). For a stack of each form, read the `kept:` lines and the list of what it would remove in a report-only run. A branch you cannot reach live (the path that stops on an ONTAP audit volume) can be exercised with a stub that replaces `aws`, but that is not a live result. Write it as "checked with a stub only" until a live run. Before you trust a check that uses a stub, see it fail once against the script from before the change
4. **A live run.** Choose one form, and take the same listings before creating, after creating and after teardown, then compare them.

   ```bash
   aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'StorageVirtualMachines[].[StorageVirtualMachineId,Name]' --output text | sort > svm-before.txt
   aws fsx describe-volumes --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'Volumes[].[VolumeId,Name]' --output text | sort > volumes-before.txt
   aws fsx describe-s3-access-point-attachments --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'S3AccessPointAttachments[].Name' --output text | tr '\t' '\n' | sort > access-points-before.txt
   aws fsx describe-backups --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'Backups[].BackupId' --output text
   aws secretsmanager describe-secret --secret-id <fsxadmin secret> --query LastChangedDate --output text
   ```

   See that the difference after creation is only the stack's resources, and that after teardown the listings are the same as before creation with `diff`. Also see that the `fsxadmin` secret's last-changed date has not changed and that no new backup exists. In the 2026-12-10 run this comparison confirmed that the difference on the existing file system was only one SVM, 7 volumes and 2 S3 Access Points

5. **Documents.** The value tables and the teardown scope in the examples README, the [operator guide](s3ap-copy-env-operator-guide.md) and the [environment note](../../../../ja/domains/data-utilization/notes/s3ap-copy-test-environment.md) (日本語) match the code. Then `make all`

When you add a form, change these together: the parameters and Rules, the Condition, the resources and outputs, the pre-checks in `setup-environment.sh`, the branches in `setup-ontap.sh` and `teardown.sh`, and the checks above. When you add an output, confirm that `teardown.sh` lists the same scope as before for an old stack that lacks it.

### What was not tested

- Other Regions, and ONTAP versions other than 9.19.1P4D3 (reason: budget)
- Second-generation and Multi-AZ file systems (reason: out of scope. The `DeploymentType` parameters change)
- `AccessPointNetworkOrigin=VPC`, and the `WINDOWS` user in the existing volume form (reason: time)
- Automated tests (reason: out of scope. This directory has no test directory and is not in `TEST_DIRS`)

## Read next

[User guide for the S3 Access Points copy-test environment](s3ap-copy-env-user-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/data-utilization/notes/s3ap-copy-env-developer-guide.md) | [English](s3ap-copy-env-developer-guide.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->
