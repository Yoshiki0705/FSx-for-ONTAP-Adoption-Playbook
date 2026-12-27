# Domain — Security & Governance

---

Covers encryption, audit, permission design, and considerations for regulated workloads. What is written here are design considerations, not legal or compliance judgments.

---

## Read first

**This turns what you already have in hand into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you have | Read first | What it settles |
|---|---|---|
| **Restricting access** | [Comparing the ways to restrict access](../../../ja/reference/comparison/access-restriction-options.md) (日本語) | **the options do not sit in one layer.** This is not a table to pick a single row from |
| **Asked who read what** | [Two faces of auditing, and the hole in one of them](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#監査の-2-つの面と片方の穴の存在) (日本語) | **some of it cannot be answered.** There are reads that leave no record |
| **About to run something that cannot be undone** | [Approval for an irreversible operation is taken separately](../../../ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md) (日本語) | **why the approval is separate, and which value to settle before acting** |

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | The encryption options and where their boundaries lie | [At-rest encryption is automatic; in-transit conditions differ by method](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#プラットフォームが提供するものと自分に残るもの) (日本語) |
| 2 | How to record who did what | [Two audit planes, one with a documented gap](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#監査の-2-つの面と片方の穴の存在) (日本語) |
| 3 | How to move permission design toward least privilege | [Separate the administrators](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#権限設計--管理者の分離) (日本語) |
| 4 | Which points come up for regulated workloads | [What gets asked, and what can be answered as fact](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#規制ワークロードで問われる論点) (日本語) |
| 5 | Considerations when crossing the OT / IT boundary | [Mechanisms for crossing a segmented boundary, and their limits](../../../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md#分離された境界をまたぐときに使える仕組みとその限界) (日本語) |
| 6 | How to govern operations that cannot be undone | [Approval for an irreversible operation is separate from approval for the task](../../../ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md) (日本語) |
| 7 | How to restrict access through an S3 access point, and how to write the policy | [S3 Access Point authorization design — evaluation order and the two layers that narrow access](notes/access-point-authorization-layers.md) |
| 8 | What to bound when handing out snapshots and clones without admin rights | [What you bound when handing out experiment branches is more than permissions](../../../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |
| 9 | Whether SMB logon success, failure, and logoff are recorded in the audit log | [4624 is recorded, but what it counts is sessions](notes/smb-logon-audit-event-coverage.md) |
| 10 | What happens to availability when auditing is enabled | [An exhausted audit destination stops access, but not at the moment it fills](notes/audit-log-space-and-client-access.md) |
| 11 | How far antivirus can be applied, and what is settled before the product | [The antivirus choice is settled before the vendor](notes/vscan-scope-is-bounded-before-the-vendor.md) |
| 12 | In what order to decide how far antivirus scanning applies | [How far antivirus scanning applies](../../reference/decision-trees/vscan-antivirus-scope.md) |
| 13 | Which controls protect the admin plane, and how far they are configurable on FSx for ONTAP | [Admin-plane protection is not one setting but a combination of several controls](notes/admin-plane-protection-depends-on-several-controls.md) |
| 14 | How file-system administration and SVM administration are separated, and how to list the commands `fsxadmin` can run | [File-system and SVM administration use separate endpoints and users, and the commands fsxadmin can run are listed by security login role show](../../../ja/domains/security-governance/notes/vsadmin-vserver-context-and-role-command-lists.md) (日本語) |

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
🌐 [日本語](../../../ja/domains/security-governance/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
