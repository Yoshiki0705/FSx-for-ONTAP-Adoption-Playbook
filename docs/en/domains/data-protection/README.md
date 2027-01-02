# Domain — Data Protection

---

Covers Snapshot, SnapMirror, SnapLock, backup, and ransomware readiness. "Protected" and "recoverable" are two different claims.

---

## Read first

**This turns what you already have in hand into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you have | Read first | What it settles |
|---|---|---|
| **Snapshots are already being taken** | [What each mechanism protects against](notes/snapshots-are-not-a-recovery-plan.md#what-each-mechanism-protects-against) | **a Snapshot is lost with the volume it lives on** |
| **A copy is needed in another region or account** | [A backup copy holds no file system until it is restored](../../../ja/domains/data-protection/notes/backup-copies-across-regions-and-accounts.md) (日本語) | what exists at the destination and what does not, and how it differs from SnapMirror |
| **An isolation target is needed for AWS-account compromise** | [AWS Backup's logically air-gapped vault as an isolation option](../../../ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md) (日本語) | **the file system key and the vault key are decided first, and no documented way back was found for either** |
| **Ransomware protection has been asked for** | [Enabling SnapLock and locking are separate](../../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語) | **three irreversible steps.** Privileged delete is unavailable once retention expires |
| **Infrequently accessed files should move to an S3 Glacier storage class and be removed from the volume** | [Use cases and integrations for moving files to S3 Glacier and removing them](../../../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | Removed files remain in Snapshots and at the SnapMirror destination, and **no capacity is freed while they are retained.** The [measured behavior](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/data-lifecycle/archive-verify-delete/README.en.md#behavior-confirmed-in-end-to-end-runs) is in the implementation's README. The list of copies that remain after deletion is on [this page in the Cyber-Resilience-Patterns repository](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/data-protection/deletion-requests-and-retained-copies.md) |

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | How to design a Snapshot policy | [Work back from the limits and retention](notes/snapshots-are-not-a-recovery-plan.md#limits-and-retention-periods) |
| 2 | What SnapMirror protects and what it does not | [Having snapshots is not the same as being able to recover](notes/snapshots-are-not-a-recovery-plan.md#what-each-mechanism-protects-against) |
| 3 | How to use WORM / SnapLock and what is irreversible | [Enabling SnapLock is not the same as locking](../../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) (日本語) |
| 4 | How to verify the recovery procedure | [Actually exercising a restore](notes/snapshots-are-not-a-recovery-plan.md#verify-in-your-own-environment) |
| 5 | What is effective as ransomware readiness | [Ransomware readiness is layered](../../../ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md#層で考えるランサムウェア対策) (日本語) |
| 6 | Whether an existing third-party backup product can be used as it is | [It reaches it by a route that is not the AWS API](notes/third-party-backup-reaches-it-by-another-route.md) |
| 7 | How to read "supported" in vendor material; whether absence from a list means non-support | [Telling a stated exclusion from an absence](notes/third-party-backup-reaches-it-by-another-route.md#telling-a-stated-exclusion-from-an-absence) |
| 8 | When to choose AWS Backup's logically air-gapped vault as an isolation option, and what must be decided first | [Where the four isolation options keep recovery points](../../../ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md) (日本語) |
| 9 | What remains in Snapshots, at the SnapMirror destination, and in backups after infrequently accessed files are moved to an S3 Glacier storage class and removed, and how to bring them back | [Use cases and integrations for moving files to S3 Glacier and removing them](../../../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| 10 | Whether only ARP/AI detections can be notified by mail, and how to trigger a detection to test it | [ARP/AI detection is notified by callhome.arw.activity.seen](../../../ja/domains/data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md) (日本語). Where the notification can reach: [EMS notifications do not leave the preferred subnet directly](../../../ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) (日本語). Notifying without a relay in the preferred subnet, with a real detection run: [ARP/AI detection notice by a Lambda function that reads EMS](../../../ja/domains/observability/notes/arp-detection-can-be-polled-from-any-subnet.md) (日本語) |
| 11 | What deleting a Snapshot gives back, when autodelete runs, and how the settings that show, hide or block `.snapshot` differ | [The space a Snapshot delete returns can be checked beforehand with compute-reclaimable, and the autodelete volume trigger runs when Snapshots exceed the reserve and volume usage reaches a threshold](../../../ja/domains/data-protection/notes/snapshot-reclaimable-space-autodelete-and-visibility.md) (日本語) |
| 12 | Whether SnapMirror keeps the source volume's deduplication and compression savings, and how to limit its bandwidth | [SnapMirror keeps the source's savings and has two ways to throttle](../../../ja/domains/data-protection/notes/snapmirror-keeps-source-savings-and-has-two-throttles.md) (日本語) |
| 13 | Which routes create a FlexClone, where to start for each use, and how to check and clear the period when deleting a clone does not yet let you delete the parent | [The four routes for creating a FlexClone, and how to choose by workload](notes/flexclone-creation-routes-and-workloads.md#the-period-when-deleting-a-clone-does-not-yet-let-you-delete-the-parent) |

---

## Structure

| Directory | Contents |
|---|---|
| [`notes/`](notes/) | Smallest unit of knowledge. One file = one concern. Frontmatter carries the `evidence` tier |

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
🌐 [日本語](../../../ja/domains/data-protection/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
