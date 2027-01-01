# Irreversible retention features: why no verification record exists

Read this before writing "no record", "no evidence" or "not verified" about SnapLock, snapshot locking
(Tamperproof Snapshot), S3 Object Lock, S3 Glacier Vault Lock, AWS Backup Vault Lock or EBS snapshot
lock. `scripts/guard_unverified_claims.py` routes those claims here (route `immutability`).

## The absence is a decision

The repository and its Spokes hold no live-resource verification of these features. That is a policy, not a gap to close.
On 2026-08-06 a verification of a documented claim created a SnapLock audit log volume of 128 MiB. The volume, its
SVM and the whole file system then could not be deleted for a minimum of six months, and the run produced no usable
finding. Rule and gate: [AGENTS.md, Immutability (WORM) features](../../AGENTS.md#immutability-worm-features-never-enable-one-on-your-own-judgement).

| Feature | Evidence tier kept | Live verification | What is recorded instead |
|---|---|---|---|
| SnapLock (volume, audit log volume, privileged delete) | documented | not run, by policy | [AWS: Deleting SnapLock volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snaplock-delete-volume.html), the SnapLock note in `docs/ja/domains/data-protection/notes/` |
| Snapshot locking (Tamperproof Snapshot) | documented | enabling only on a throwaway volume with a named lock period, decided by the human | the same note |
| S3 Object Lock, Vault Lock, Backup Vault Lock, EBS snapshot lock | documented | not run, by policy | service documentation |

Through an FSx for ONTAP S3 access point, `PutObjectRetention`, `PutObjectLegalHold`, Object Lock and Object Versioning are
listed as not supported ([AWS: object API support](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html),
read 2027-01-01). Immutability on the volume is set on the ONTAP side.

## How to write about it

1. Search before saying a record is missing: this repository, the Hub's AGENTS.md section above, the Spokes
   (`make spoke-search Q="SnapLock"`), and the private notes. State where you looked.
2. Write "not verified on live resources, by policy" with a link to this page. Do not write it as a backlog item,
   and do not propose running the verification, even with an approval step, when the request says not to.
3. A request to verify needs a human instruction that names the retention value and the widest scope, and a
   disposable file system or account. See the gate in AGENTS.md.

## Testing the guard

The cases live inside the script deliberately. Once the hook is active, **passing a sample locking command on the command line gets the verification run itself blocked** — which happened during development. Keeping them internal means checking the guard never requires a matching string to cross the shell.
