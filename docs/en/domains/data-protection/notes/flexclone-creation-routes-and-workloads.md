---
title: FlexClone can also be created from the Amazon FSx console, API and CloudFormation, so use the ONTAP CLI and REST only when you cannot wait for it to appear on the AWS side, or for ONTAP-specific operations
lifecycle: [design, build, operate]
domains: [data-protection, data-utilization]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones
lang: en
---
# The four routes for creating a FlexClone, and how to choose by workload

A FlexClone can be created through three AWS-side routes as well as the ONTAP CLI and REST API. Choose by use, and allow for the period after deleting a clone when the parent cannot yet be deleted.
[Domain: Data protection](../README.md)

## What you will learn

- A FlexClone (a volume clone) can be created through four routes: the Amazon FSx console, the AWS CLI and Amazon FSx API, AWS CloudFormation, and the ONTAP CLI and REST API
- Before 2026-11-23, a clone could only be created with the ONTAP CLI or REST API. It can now also be created through three routes on the AWS side
- The routes differ in the credentials they need, the operation record (CloudTrail), the wait until the clone appears on the AWS side, and whether you can attach S3 Access Points at the same time
- Which route to start from for each use: refreshing dev and test environments, short-lived CI/CD environments, per-experiment branches for AI, verifying a recovery point, and test copies of a database

## What this note does not answer

- General durations for each route. The measured values are in the linked records and are not copied here
- What happens when you update the template after creating a clone with CloudFormation. It is in the "What has not been measured" table below
- Whether a clone can be split from its parent through the Amazon FSx API (reason: out of scope. The user guide shows the procedure only for the console)
- How to create a FlexCache. FlexCache is still an ONTAP-side operation

## Prerequisite level

intermediate

## Body

> **Classification**: `documented` (the AWS documentation was read in full on 2027-01-01). The measurements for each route carry their own classification in the linked notes. This note is an index from routes to uses. The measured values are in the linked notes.

### Conclusion

- **The Amazon FSx API can specify a clone when it creates a volume.** `OntapConfiguration` of `CreateVolume` has `CloneConfiguration`, which takes the parent volume (`ParentVolumeId`) and, optionally, a snapshot of the parent (`SnapshotId`). Without a snapshot, ONTAP takes a new snapshot of the parent and creates the clone from it ([CreateCloneConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateCloneConfiguration.html), checked on 2027-01-01)
- **CloudFormation also has `OntapConfiguration.CloneConfiguration` on `AWS::FSx::Volume`** ([reference](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-fsx-volume-ontapconfiguration.html), checked on 2027-01-01. The property description shows "Property description not available")
- **The announcement of 2026-11-23 made snapshots, clones and SnapMirror manageable from the Amazon FSx console, API and CloudFormation.** Until then they could be created only with the ONTAP CLI or REST API ([Recent updates](../../../../ja/reference/recent-updates.md) (日本語))
- **The use decides the route.** If you want to restrict with IAM, record in CloudTrail, and create without ONTAP credentials or a VPC, use the AWS-side routes. If you work at the parent's own place and combine the clone with ONTAP-specific operations (such as estimating the capacity a split needs), the ONTAP CLI and REST API remain

### How the four routes differ

| Route | Credentials and reachability | Operation record | Until it appears on the AWS side | Source and measurement |
|---|---|---|---|---|
| Amazon FSx console | IAM | CloudTrail | Listed as `CREATING` about 7 seconds after the click (once) | [User guide](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones), [Measured: console clone](../../../../ja/domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) (日本語) |
| AWS CLI and Amazon FSx API | IAM | CloudTrail | Listed as `CREATING` within 1.4 seconds of the request (six runs on 2026-12-20) | [CreateOntapVolumeConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateOntapVolumeConfiguration.html), [Measured: API clone](../../../../ja/domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) (日本語) |
| AWS CloudFormation | IAM | Stack events. The CloudTrail record is in the "What has not been measured" table below | In the "What has not been measured" table below | [Reference](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-fsx-volume-ontapconfiguration.html). This repository has no measurement of creating a clone from a template (reason: out of scope) |
| ONTAP CLI and REST API | `fsxadmin` or `vsadmin`, and network reachability to the management endpoint | Depends on the ONTAP audit settings. It does not appear in CloudTrail | Observations took hundreds to over a thousand seconds, and the upper bound is not known | [How snapshots, clones and SnapMirror are used](../../../../ja/domains/data-protection/notes/snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md) (日本語), [Data protection methods compared](../../../../ja/reference/comparison/data-protection-methods.md) (日本語) |

The console row is a single observation on 2026-11-22, and the API row is six measurements on 2026-12-20. The ONTAP row is one observation by another Spoke (1,177 seconds) and another run in which the clone had still not appeared after 1,258 seconds; this repository has not re-measured it.
**A clone created with the ONTAP CLI or REST API waits until it appears in the Amazon FSx API.** During the wait it cannot be the target of AWS-side operations such as attaching S3 Access Points. Automation that wants to avoid the wait creates the clone through an AWS-side route.

### Conditions when you create it from the AWS side

- The parent is a FlexVol or FlexGroup volume on the same file system. The clone is created in the same SVM as its parent. If you specify a different SVM, the request is rejected with `IncompatibleParameterError` (the parent must be in the same SVM), checked on 2027-01-02. With the ONTAP REST API, specifying `clone.parent_svm` created a clone in a different SVM ([measurement record](../../../../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md) (日本語))
- While the clone exists, you cannot delete the parent volume or the snapshot the clone was created from
- A split, which detaches the clone from its parent, copies the data the clone shared with the parent into the clone's own capacity. The user guide shows the procedure for the console
- Even after you delete a clone volume, the deleted clone stays in the ONTAP recovery queue for at least 12 hours, and the parent cannot be deleted during that time. How to check and clear it is in "The period when deleting a clone does not yet let you delete the parent" below

### The period when deleting a clone does not yet let you delete the parent

After you delete a clone volume, you sometimes cannot delete the parent volume right away.

| Source | Content |
|---|---|
| AWS user guide | You cannot delete a parent volume while a clone exists. Delete the clone or split it first ([Deleting volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/deleting-volumes.html), [Volume clones](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones)). These two pages do not describe the recovery queue (read in full on 2027-01-02) |
| NetApp documentation | A volume deleted with `volume delete` moves to a partially deleted state and is kept in the volume recovery queue for at least 12 hours by default. Deleting the SVM also empties the queue ([Protection against accidental volume deletion](https://docs.netapp.com/us-en/ontap/volumes/protection-accidental-volume-deletion-concept.html)) |
| NetApp CLI reference | `volume recovery-queue purge -vserver <svm> -volume <name in the queue>` removes a volume from the queue. It needs the advanced privilege ([volume recovery-queue purge](https://docs.netapp.com/us-en/ontap-cli-9141/volume-recovery-queue-purge.html)) |
| Measured in this Hub | 2027-01-02, ap-northeast-1, ONTAP 9.19.1P4D3. After 11 clones were deleted through the AWS API and 1 through ONTAP REST, all 12 stayed in the queue, and deleting 6 parents failed with the reason "has clones". After the 12 were purged, the parents could be deleted within a few minutes ([measurement record](../../../../ja/domains/performance/notes/clone-analytics-isolation-and-qos.md) (日本語)). The same behavior is recorded for LUN clones ([The window where a deleted clone still blocks parent deletion](../../block-storage/notes/lun-layout-decides-recovery-granularity.md#the-window-where-a-deleted-clone-still-blocks-parent-deletion)) |

- A volume in the queue is renamed to `<original name>_<number>` and does not appear in the Amazon FSx API list. When deleting from the AWS side fails, `LifecycleTransitionReason` in `describe-volumes` shows that the volume has clones
- On FSx for ONTAP, you can use the ONTAP REST private CLI with `fsxadmin`. Read the list with `GET /api/private/cli/volume/recovery-queue`, and pass `vserver` and `volume` (the name in the queue) to `POST /api/private/cli/volume/recovery-queue/purge`
- A purge cannot be undone. The queue also holds volumes that other people deleted. Pass only the names of clones you created and deleted yourself
- The order for tear-down is: delete the clone, check the queue and purge your own entries, then delete the parent. If you automate this, put this order into the tear-down procedure

### Where to start, by workload

| Use | Suitable route | Read first | Problem it prevents |
|---|---|---|---|
| Refresh a dev and test environment with a copy of production | Console or API. API or CloudFormation if repeated | [Provision an app's working volume with FlexClone](../../../../ja/domains/data-protection/notes/snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md#アプリの作業用ボリュームを-flexclone-で払い出す選択肢と1-ボリューム固定との比較) (日本語) | The parent's deletion is blocked, a split needs capacity, the volume-count limit |
| Create and delete short-lived environments in CI/CD | API (from a Lambda outside the VPC. The Amazon FSx integration of Step Functions did not accept `CloneConfiguration` in the record of 2026-11-29) | [The 2026-11 update in Serverless Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/ja/fsx-ontap-2026-11-updates.md) (日本語) | Keeping ONTAP credentials and a Lambda in the VPC only to create clones |
| Branch the data for each AI agent experiment | API or CloudFormation. If you attach S3 Access Points, [attach them right after the clone](../../../../ja/domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) (日本語) | [Dataset versions and experiment branches](../../../../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md#実験ブランチ--flexclone-の効果と-3-つの制約) (日本語), [Reproducing research datasets](../../data-utilization/notes/reproducible-research-datasets-for-agents.md) | The volume-count limit, the clone not inheriting QoS, the identifier to keep in the experiment record |
| Verify a recovery point after a failure or ransomware | Look up the recovery point's snapshot ID with the Amazon FSx API and then create the clone with it (there is one measurement where a clone was created by specifying a snapshot ID) | [Data protection methods compared: restore test](../../../../ja/reference/comparison/data-protection-methods.md#リストアテスト) (日本語) | A verification clone that is left behind and blocks the parent's deletion |
| A test copy of a database that contains LUNs | The clone can be created on the AWS side. LUN mapping is on the ONTAP side | [A database on LUNs can be restored without quiescing](../../block-storage/notes/a-database-on-luns-recovers-without-quiescing.md) | The LUNs in the clone appear as disks separate from the parent |
| A trial before changing the protocol or the security style | Any route. `volume modify` is on the ONTAP side | [Adding a protocol does not need a clone](../../multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) | Changing the production volume first |
| A check just before a migration cutover | The migration tool creates it on the ONTAP side, so you cannot choose the route | [Capacity of the ATX clones](../../../../ja/playbooks/03-migrate/notes/atx-finalize-flexclone-capacity.md) (日本語) | A wrong capacity estimate after the split |

### Where the ONTAP CLI and REST API remain

- Estimating the capacity a split needs (`volume clone show -estimate`) is an ONTAP CLI operation ([Data protection methods compared](../../../../ja/reference/comparison/data-protection-methods.md) (日本語))
- ONTAP-specific settings after the clone is created, such as LUN mapping, export policies, SMB shares and changing the security style, are on the ONTAP side
- When a migration tool or an existing operation creates clones on the ONTAP side, you cannot choose the creation route. Plan on waiting until the clone appears on the AWS side

### What has not been measured

| Item | Reason | Condition to verify |
|---|---|---|
| Creating a clone with CloudFormation, including the seconds until it appears on the AWS side and the CloudTrail `CreateVolume` record | Out of scope | Create a stack that writes `CloneConfiguration` on `AWS::FSx::Volume` and run it once through deletion |
| Updating the template after creating a clone with CloudFormation | Out of scope | Update the template of the created stack and confirm with `describe-volumes` that the clone keeps its relationship to the parent |
| A split through the API | Out of scope | Check in the API reference whether the Amazon FSx API has an operation that detaches a clone from its parent |
| Creating a clone by specifying, as `SnapshotId`, a snapshot taken by ARP | Out of scope. It appears in the list, but no operation used the ARP snapshot | On a volume that has an ARP snapshot, run `CreateVolume` once with that `SnapshotId`. An ARP snapshot limits the deletion order, so use a disposable volume |
| The difference in clone performance or capacity between routes | Out of scope | Create clones from the same parent on the AWS side and the ONTAP side and apply the same load |

## Verify it in your environment

| # | Step | What it confirms |
|---|---|---|
| 1 | Run `aws fsx create-volume` with `CloneConfiguration` (`ParentVolumeId`) in `OntapConfiguration` and create one clone | That the AWS-side route works |
| 2 | Run `aws fsx describe-volumes` every 5 seconds and record the seconds until it appears as `CREATING` and until `CREATED` | That it appears in the list right after creation |
| 3 | To compare, run `volume clone create` with the ONTAP CLI from the same parent and measure the time until it appears in the same way as step 2 | The difference in wait between routes |
| 4 | Read the `CreateVolume` record of step 1 in CloudTrail | That the operation is recorded and `requestParameters` contains the parent |

### Expected result

```text
AWS-side route: appears in describe-volumes right after creation
ONTAP-side route: can take hundreds of seconds or more to appear (record your own value)
CloudTrail: the AWS-side CreateVolume is recorded. The ONTAP side is not
```

## Read next

[A clone made in the console appears in the API at once, and S3 Access Points follow in about 93 seconds in one observation](../../../../ja/domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) (日本語)

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/data-protection/notes/flexclone-creation-routes-and-workloads.md) | [English](flexclone-creation-routes-and-workloads.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->
