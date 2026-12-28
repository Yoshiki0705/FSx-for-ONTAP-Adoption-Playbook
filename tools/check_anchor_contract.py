#!/usr/bin/env python3
"""Pin the section anchors that other repositories link to.

A heading in this repository is an interface once something outside it links to a section. Renaming
one does not break loudly: GitHub answers an unknown fragment with the top of the page, so the
citing side keeps rendering a link that silently lands somewhere else. Neither repository's link
checker can see it - `check_links.py` resolves anchors inside this tree, and a checker on the other
side cannot resolve an anchor in a repository it does not have.

So the anchors of externally cited documents are recorded in `docs/agent/external-anchor-contract.txt`
and compared here. Renaming a heading then fails the commit gate instead of failing silently in
someone else's docs. Adding, reordering or rewriting sections is unaffected - only the anchor text
matters, which is exactly the surface a citation depends on.

The snapshot is deliberately a second copy of data that already exists in the documents. That is the
mechanism: a rename has to be acknowledged in a diff rather than discovered by a reader.

Run:    python3 tools/check_anchor_contract.py
Update: python3 tools/check_anchor_contract.py --write   (then say so in CHANGELOG.md)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from check_links import anchors_of

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "agent" / "external-anchor-contract.txt"

# Cited without a fragment from `S3-Burst-on-ONTAP-Files`' TR delegation ledger and its handoff
# contract, as the Hub-side body of the High-file-count NAS workloads findings it delegated. JA and
# EN are both cited, so both are listed. Named once because both PATH_ONLY and tracked_files() need it.
HIGH_FILE_COUNT_NOTES = tuple(
    f"docs/{lang}/{rel}"
    for lang in ("ja", "en")
    for rel in (
        "playbooks/01-assess/notes/counting-bytes-is-not-counting-files.md",
        "domains/performance/notes/directory-size-is-capped-separately-from-file-count.md",
        "playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md",
    )
)

# Cited without a fragment from `S3-Burst-on-ONTAP-Files`' TR delegation ledger and its five handoff
# contracts, as the Hub-side bodies of the five TRs it delegated (FlexCache/FlexGroup, NFS, SMB, S3,
# Tiering). The ledger rows point at whole notes, not sections, so every citation is path-only: a
# heading rename breaks nothing for that side, a file move breaks it. Six existing JA notes received
# additions and the FlexGroup note is new in JA and EN, giving eight paths. Named once because both
# PATH_ONLY and tracked_files() need it.
PROTOCOL_TIERING_NOTES = (
    "docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md",
    "docs/ja/domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md",
    "docs/en/domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md",
    "docs/ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md",
    "docs/ja/reference/file-protocol-resource-map.md",
    "docs/ja/reference/comparison/file-storage-options.md",
    "docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md",
    "docs/ja/reference/comparison/tiering-policies.md",
)

# Cited without a fragment from `S3-Burst-on-ONTAP-Files`' TR delegation ledger and the second-round
# three-TR handoff contracts (Data protection, Security hardening, Security), as the Hub-side bodies
# of the TRs it delegated. The contracts' reference_requirements cite each of these by path, not by
# section, so all are path-only: a heading rename breaks nothing for that side, a file move breaks
# it. One note is new in JA and EN (admin-plane protection); the others are existing notes the
# second-round contracts cite path-only and that were not previously registered. The Vscan note is
# registered in both JA and EN: a sibling cites the scope framing from an English-side integration
# page, so leaving EN out would put that citation outside the contract. Named once because both
# PATH_ONLY and tracked_files() need it.
DP_SECURITY_NOTES = (
    "docs/ja/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md",
    "docs/en/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md",
    "docs/ja/reference/comparison/data-protection-methods.md",
    "docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md",
    "docs/ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md",
    "docs/ja/domains/security-governance/notes/vscan-scope-is-bounded-before-the-vendor.md",
    "docs/en/domains/security-governance/notes/vscan-scope-is-bounded-before-the-vendor.md",
    "docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md",
)

# Cited without a fragment from `S3-Burst-on-ONTAP-Files`' verification-status and
# multi-cloud-connectivity documents, as the Hub-side record of the FSx-for-ONTAP-origin ->
# GCNV-ONTAP-mode-cache FlexCache peering direction. The spoke links the file, not a section, so it
# is path-only: a heading rename inside it breaks nothing for that side, a file move breaks the link.
# JA and EN are both cited, so both are listed. The spoke's gate refuses an unlisted citation target,
# so the path is registered here before the citation is written there.
GCNV_PEERING_NOTES = (
    "docs/ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md",
    "docs/en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md",
)

# Cited without a fragment from `S3-Burst-on-ONTAP-Files`' finops comparison and its S3 Files versus
# FlexCache verification record, as the Hub-side bodies of three data-utilization notes. The citing
# side links the files, not sections, so all three are path-only: a heading rename breaks nothing for
# it, a file move breaks it. Its gate refuses a citation into a document this contract does not list,
# which is what failed its scheduled link check. Named once because both PATH_ONLY and
# tracked_files() need it.
S3_COPY_NOTES = (
    "docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md",
    "docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md",
    "docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md",
)
# Cited from outside by path only, with no fragment. Declared rather than inferred: this repository
# cannot see the citing side, so only the citing repository knows which form it uses.
PATH_ONLY = frozenset(
    {
        *PROTOCOL_TIERING_NOTES,
        *DP_SECURITY_NOTES,
        *GCNV_PEERING_NOTES,
        *S3_COPY_NOTES,
        "docs/ja/reference/decision-trees/access-point-authorization.md",
        "docs/ja/navigation.md",
        "docs/en/README.md",
        # Cited without a fragment from three of `S3-Burst-on-ONTAP-Files`' measurement records, as
        # the route from a reader inside the numbers to the guidance built on them. Path-only is the
        # citing side's choice and it is the right one here: both documents are long, and what would
        # break for that side is the file moving, not a heading being renamed inside it.
        "docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md",
        "docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md",
        # Cited without a fragment from `S3-Burst-on-ONTAP-Files`' throughput record, verification
        # index and performance-expectations page, as the Hub-side measurement of SMB, S3 Access Points
        # and S3 Standard read from one Windows client. Path-only: a file move breaks the link, a
        # heading rename does not.
        "docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md",
        *HIGH_FILE_COUNT_NOTES,
        # Cited without a fragment from `S3-Burst-on-ONTAP-Files`' AGENTS.md, which links to this
        # repository's writing-quality criteria as the shared source the spoke follows. The link is
        # to the file, not a section, so a heading rename inside it breaks nothing for that side and
        # a file move breaks the link. The spoke's gate refuses an unlisted citation target, so the
        # path is registered here before the citation is written there.
        "docs/agent/writing-quality.md",
    }
)

# Cited by fragment, but only some of the file's anchors are cited.
#
# The all-or-nothing choice above does not fit every document. `industry-resource-map.md` has 24
# anchors and **one** of them is cited. Recording all 24 fires this gate on 23 renames that break
# nothing for anyone, which is the friction `tracked_files()` says ends with a gate switched off.
# Recording the path alone leaves the cited anchor unprotected, which is the silent break this file
# exists to prevent. Neither is right, so the cited subset is declared.
#
# A declared anchor that no longer exists is recorded as missing rather than dropped. Dropping it
# would leave the snapshot unchanged after a rename — the failure mode being guarded against, in the
# guard itself.
CITED_ANCHORS: dict[str, frozenset[str]] = {
    "docs/ja/reference/industry-resource-map.md": frozenset(
        {"業種から入ったときの読む順序"}
    ),
    # One anchor each, and both documents are long. `a-single-connection-measures-the-client.md`
    # has twelve headings; the citing side wants the one that says when a block figure may be put
    # in that table. Recording the other eleven fires this gate on renames that break nothing.
    "docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md": frozenset(
        {"ブロックの値をこの表に並べる条件"}
    ),
    "docs/ja/domains/block-storage/notes/what-block-monitoring-shows.md": frozenset(
        {"実測した次元とメトリクス"}
    ),
}

HEADER = """\
# Section anchors that other repositories cite. Generated - do not hand-edit.
#
# Regenerate with: python3 tools/check_anchor_contract.py --write
# A change here means a heading was renamed, which silently redirects an external citation to the
# top of the page. Renaming is allowed; doing it without noticing is what this file prevents.
#
# Format: one "<path>#<anchor>" per line, sorted. A path with no anchors records the path alone.
"""


def tracked_files() -> list[Path]:
    """Documents cited by section from outside this repository.

    Confirmed rather than guessed. The citing repository counted 19 anchored links into the Japanese
    file and 18 into the English one, and reported that it references the decision tree and the
    evidence policy in prose only. Both of those were listed here at first and have been removed: a
    contract claiming an anchor is externally cited when it is not makes the gate fire on renames
    that break nothing, and friction without benefit is how a gate ends up switched off.

    The two performance documents were added on the same basis. `S3-Burst-on-ONTAP-Files` asked for
    them by path and said it cites them by fragment rather than by file, because what it wants is two
    specific claims inside a long document. Its own gate refuses an anchored citation into a document
    this contract does not list, so the entry has to exist here before the citation can be written
    there - the ordering is the reverse of what it looks like.

    The decision tree is here on declaration too. A sibling cites it from seven places **without a
    fragment**, so it records the path alone: renaming a heading inside it breaks nothing, and
    **moving the file breaks all seven.** The sibling first reported "four files, eight places" and
    then corrected it - eight counted citation sites, not destinations, and the one anchored citation
    among them was already listed.

    The last three were measured rather than declared, and that is a change of method worth stating.
    A sibling's issue reported three inbound targets; **its tree held six**, because it had since made
    every pattern reachable from a selection guide and that guide cites this repository. The list was
    three days behind the citing side. So `industry-resource-map.md`, `navigation.md` and
    `docs/en/README.md` were added from a shallow clone of that repository - seven links, six distinct
    paths, one of them carrying a fragment.

    **Declaration remains the mechanism and measurement is the audit.** This repository cannot watch
    every citing tree on every commit, and a sibling reporting a citation is still the only way one
    gets registered in time. What measuring establishes is how far behind the register drifts when
    nobody reports, and the answer here was three days.

    The last two came from the reverse direction being noticed as missing. `S3-Burst-on-ONTAP-Files`
    registers 25 probes into one of its own measurement records that this repository cites, and its
    measurement records cited nothing back - the guidance side read the numbers, and a reader inside
    the numbers had no route to the guidance. Adding the citations there hit the ordering stated
    above: its gate refused an anchored citation into a document not listed here, so these two are
    registered first. Both are cited by fragment and both are long, so they go in `CITED_ANCHORS`
    with one anchor each rather than being tracked whole.

    The final two arrived the same way and settled in the other bucket. Completing that reverse
    direction added citations from a third measurement record, and all three point at these two
    documents **without a fragment** - so they go in `PATH_ONLY`. That the same round of work
    produced entries in both buckets is the distinction doing its job: what the citing side needs
    protected is whichever of path or heading its link actually depends on, and it differs per link
    rather than per document.

    The six High-file-count notes (three documents, JA and EN) came by declaration from the same
    sibling. Its TR delegation ledger and handoff contract cite them **without a fragment**, so all
    six are path-only: what breaks for that side is a file moving.

    The eight protocol/tiering notes arrived the same way, from the next round of five delegated TRs.
    The sibling's ledger rows and five handoff contracts cite them **without a fragment** too, so
    they are path-only in `PROTOCOL_TIERING_NOTES`.

    The seven in `DP_SECURITY_NOTES` are the second-round three-TR handoff (Data protection, Security
    hardening, Security). The contracts' reference_requirements cite each by path, so all seven are
    path-only: one note is new in JA and EN, and five are existing JA notes the second-round
    contracts cite but that were not registered before.
    """
    return [
        ROOT
        / "docs"
        / lang
        / "domains"
        / "security-governance"
        / "notes"
        / "access-point-authorization-layers.md"
        for lang in ("ja", "en")
    ] + [
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "performance"
        / "notes"
        / "what-you-cannot-read-from-cloudwatch.md",
        ROOT
        / "docs"
        / "ja"
        / "reference"
        / "decision-trees"
        / "measured-throughput-triage.md",
        ROOT
        / "docs"
        / "ja"
        / "reference"
        / "decision-trees"
        / "access-point-authorization.md",
        ROOT / "docs" / "ja" / "reference" / "industry-resource-map.md",
        ROOT / "docs" / "ja" / "navigation.md",
        ROOT / "docs" / "en" / "README.md",
        ROOT / "docs" / "agent" / "writing-quality.md",
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "performance"
        / "notes"
        / "a-single-connection-measures-the-client.md",
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "block-storage"
        / "notes"
        / "what-block-monitoring-shows.md",
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "block-storage"
        / "notes"
        / "paths-are-the-failover-mechanism.md",
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "performance"
        / "notes"
        / "where-throughput-is-determined-and-shared.md",
        ROOT
        / "docs"
        / "ja"
        / "domains"
        / "performance"
        / "notes"
        / "smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md",
        *(ROOT / rel for rel in HIGH_FILE_COUNT_NOTES),
        *(ROOT / rel for rel in PROTOCOL_TIERING_NOTES),
        *(ROOT / rel for rel in DP_SECURITY_NOTES),
        *(ROOT / rel for rel in GCNV_PEERING_NOTES),
        *(ROOT / rel for rel in S3_COPY_NOTES),
    ]


def snapshot() -> list[str]:
    lines: list[str] = []
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if not path.exists():
            lines.append(f"{rel}#<MISSING FILE>")
            continue
        # A file cited only by path pins the path, not its headings. Recording its anchors would fire
        # this gate on a rename that breaks nothing for the citing side - which is the reason two
        # documents were removed from the list above, and would have applied to a third. What the
        # citing repository needs to hear about is the file moving.
        if rel in PATH_ONLY:
            lines.append(rel)
            continue
        # Only the cited anchors, where the citing side cites a subset. A declared anchor that is
        # gone is recorded as missing, not omitted: omitting it would leave the snapshot identical
        # after the rename this gate exists to catch.
        if rel in CITED_ANCHORS:
            present = anchors_of(path)
            lines.extend(
                f"{rel}#{anchor}"
                if anchor in present
                else f"{rel}#<MISSING ANCHOR: {anchor}>"
                for anchor in sorted(CITED_ANCHORS[rel])
            )
            continue
        anchors = sorted(anchors_of(path))
        lines.extend(
            f"{rel}#{anchor}" for anchor in anchors
        ) if anchors else lines.append(rel)
    return sorted(lines)


def stored() -> list[str] | None:
    if not CONTRACT.exists():
        return None
    return sorted(
        line.strip()
        for line in CONTRACT.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="record the current anchors as the contract",
    )
    args = parser.parse_args()

    current = snapshot()
    if args.write:
        CONTRACT.parent.mkdir(parents=True, exist_ok=True)
        CONTRACT.write_text(HEADER + "\n".join(current) + "\n", encoding="utf-8")
        print(
            f"anchor contract: wrote {len(current)} anchor(s) to {CONTRACT.relative_to(ROOT)}"
        )
        return 0

    previous = stored()
    if previous is None:
        print(
            f"anchor contract: {CONTRACT.relative_to(ROOT)} is missing; "
            f"run python3 tools/check_anchor_contract.py --write",
            file=sys.stderr,
        )
        return 1

    removed = [line for line in previous if line not in current]
    added = [line for line in current if line not in previous]
    if not removed and not added:
        print(f"anchors: {len(current)} externally cited anchor(s) unchanged")
        return 0

    print("anchor contract drift:", file=sys.stderr)
    for line in removed:
        print(f"  GONE  {line}", file=sys.stderr)
    for line in added:
        print(f"  NEW   {line}", file=sys.stderr)
    if removed:
        print(
            "\nA GONE anchor is the dangerous one: an external citation to it now lands on the top\n"
            "of the page instead, and neither side's link checker can see that. If the rename is\n"
            "intended, tell the citing repositories and note it in CHANGELOG.md before recording it.",
            file=sys.stderr,
        )
    else:
        print(
            "\nOnly additions. Nothing external breaks - the snapshot just needs refreshing so that\n"
            "a later rename of these new anchors is still caught.",
            file=sys.stderr,
        )
    print(
        "\nRecord with: python3 tools/check_anchor_contract.py --write",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
