#!/usr/bin/env python3
"""A claim of "not verified" must say what would have to be true to verify it.

Writing 確かめていない / 未確認 / 測っていません without saying what is missing hands the reader a
gap and no way to close it, and it lets the writer stop looking. This gate pairs every such claim in
`docs/**/*.md` with its condition.

Two rules:

1. **A unit that says it is unverified names the condition.** A unit is a table row, a list item, or a
   paragraph. It passes when it contains `確かめる条件`, or links to the `#測っていないこと` section.
   A unit inside a 測っていないこと section passes when that section's table carries the condition
   (rule 2). Code fences and frontmatter are not read.
2. **The table in a 測っていないこと section has a 確かめる条件 column, and no cell in it is empty.**

**Existing violations are recorded per file in a baseline, so the gate can only tighten.** Three
verdicts fail: `over` (a file has more violations than recorded, or is not listed), `stale` (fewer
than recorded: regenerate to ratchet down). A file that is fixed leaves the baseline.

Usage:
    python3 tools/check_unverified_conditions.py            # verify
    python3 tools/check_unverified_conditions.py --write    # regenerate the baseline
    python3 tools/check_unverified_conditions.py --selftest # truth table, no filesystem
    python3 tools/check_unverified_conditions.py --root DIR # scan another tree, no baseline
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = ROOT / "docs"
BASELINE = ROOT / "docs" / "agent" / "unverified-conditions-baseline.txt"

CLAIM = re.compile(
    r"確かめていません|確かめていない|確認していません|確認していない|未確認|未測定|測っていません|測っていない(?!こと)"
)
CONDITION = re.compile(r"確かめる条件|#測っていないこと")
SECTION = re.compile(r"^#{2,6}\s*測っていないこと\s*$")
HEADING = re.compile(r"^#{1,6}\s")
FENCE = re.compile(r"^\s*(```|~~~)")
ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s+")
EMPTY_CELL = {"", "-", "—", "なし", "なし。"}

HEADER = """\
# Files that say "not verified" without a condition, with the number of violations. Generated - do not hand-edit.
#
# Regenerate with: python3 tools/check_unverified_conditions.py --write
# The set is shrink-only. A file with more violations than recorded, or a new file, fails the gate.
# A file with fewer than recorded also fails, so the record is ratcheted down.
#
# Format: <violations>\\t<path>, sorted by path.
"""


def units(text: str) -> list[tuple[int, str, bool]]:
    """(first line number, text, inside a 測っていないこと section) for every unit that may carry a claim."""
    lines = text.split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    result: list[tuple[int, str, bool]] = []
    in_fence = False
    in_section = False
    buf: list[str] = []
    buf_start = 0

    def flush() -> None:
        nonlocal buf
        if buf:
            result.append((buf_start + 1, "\n".join(buf), in_section))
            buf = []

    for i in range(start, len(lines)):
        line = lines[i]
        if FENCE.match(line):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if HEADING.match(line):
            flush()
            in_section = bool(SECTION.match(line))
            continue
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("|"):
            flush()
            result.append((i + 1, line, in_section))
            continue
        if ITEM.match(line):
            flush()
        if not buf:
            buf_start = i
        buf.append(line)
    flush()
    return result


def section_table_problems(text: str) -> int:
    """Count tables in 測っていないこと sections that lack the condition column or leave a cell empty."""
    lines = text.split("\n")
    problems = 0
    in_section = False
    in_fence = False
    header: list[str] | None = None
    col = -1
    for line in lines:
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if HEADING.match(line):
            in_section = bool(SECTION.match(line))
            header = None
            continue
        if not in_section:
            continue
        if not line.lstrip().startswith("|"):
            if not line.strip():
                header = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        if header is None:
            header = cells
            col = next((i for i, c in enumerate(cells) if "確かめる条件" in c), -1)
            if col < 0:
                problems += 1
            continue
        if col >= 0 and (col >= len(cells) or cells[col] in EMPTY_CELL):
            problems += 1
    return problems


def count_violations(text: str) -> int:
    n = section_table_problems(text)
    for _, unit, in_section in units(text):
        if not CLAIM.search(unit):
            continue
        if CONDITION.search(unit):
            continue
        if in_section and unit.lstrip().startswith("|"):
            continue  # the table check above judges the row through its condition column
        n += 1
    return n


def measure(root: Path) -> dict[str, int]:
    found: dict[str, int] = {}
    for path in sorted(root.rglob("*.md")):
        n = count_violations(path.read_text(encoding="utf-8"))
        if n:
            found[
                path.relative_to(ROOT).as_posix()
                if path.is_relative_to(ROOT)
                else path.as_posix()
            ] = n
    return found


def verdict(recorded: int | None, actual: int | None) -> str:
    """ok / over / stale. `actual` is None when the file has no violation."""
    if recorded is None:
        return "ok" if actual is None else "over"
    if actual is None or actual < recorded:
        return "stale"
    return "over" if actual > recorded else "ok"


def parse_baseline(text: str) -> dict[str, int]:
    recorded: dict[str, int] = {}
    for line in text.splitlines():
        if line and not line.startswith("#"):
            count, _, path = line.partition("\t")
            recorded[path] = int(count)
    return recorded


def render_baseline(actual: dict[str, int]) -> str:
    return HEADER + "".join(f"{n}\t{p}\n" for p, n in sorted(actual.items()))


def selftest() -> int:
    paired = "---\ntitle: x\n---\n# t\n\n本文です。実機では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。\n"
    bare = "# t\n\n実機では確かめていません。\n"
    linked_item = "# t\n\n- 未確認です。確かめる条件: 専用の環境。\n"
    fenced = "# t\n\n```text\n確かめていません\n```\n"
    good_table = "## 測っていないこと\n\n| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |\n|---|---|---|---|\n| 速度 | 予算 | 専用の環境 | 計測 |\n"
    no_col = (
        "## 測っていないこと\n\n| 項目 | 理由の分類 |\n|---|---|\n| 速度 | 予算 |\n"
    )
    empty_cell = "## 測っていないこと\n\n| 項目 | 理由の分類 | 確かめる条件 |\n|---|---|---|\n| 速度 | 予算 |  |\n"
    heading_only = "## 測っていないこと\n\n本文。\n"
    cases = [
        ("paired claim passes", paired, 0),
        ("bare claim fails", bare, 1),
        ("list item with condition passes", linked_item, 0),
        ("claim in a code fence is not read", fenced, 0),
        ("section table with condition passes", good_table, 0),
        ("section table without the column fails", no_col, 1),
        ("empty condition cell fails", empty_cell, 1),
        ("section heading alone is not a claim", heading_only, 0),
    ]
    failed = 0
    for name, text, want in cases:
        got = count_violations(text)
        if got != want:
            print(f"FAIL {name}: expected {want}, got {got}")
            failed += 1
    table = [
        (None, None, "ok"),
        (None, 2, "over"),
        (2, 2, "ok"),
        (2, 3, "over"),
        (2, 1, "stale"),
        (2, None, "stale"),
    ]
    for rec, act, want in table:
        if verdict(rec, act) != want:
            print(f"FAIL verdict({rec},{act}) != {want}")
            failed += 1
    print("selftest: ok" if not failed else f"selftest: {failed} failed")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    if args.root:
        found = measure(args.root.resolve())
        for path, n in found.items():
            print(f"{n}\t{path}")
        print(f"{sum(found.values())} violation(s) in {len(found)} file(s)")
        return 1 if found else 0
    actual = measure(SCAN)
    if args.write:
        BASELINE.write_text(render_baseline(actual), encoding="utf-8")
        print(f"wrote {BASELINE.relative_to(ROOT)}: {len(actual)} file(s)")
        return 0
    recorded = (
        parse_baseline(BASELINE.read_text(encoding="utf-8"))
        if BASELINE.exists()
        else {}
    )
    bad = []
    for path in sorted(set(recorded) | set(actual)):
        v = verdict(recorded.get(path), actual.get(path))
        if v != "ok":
            bad.append(
                f"{v:5} recorded {recorded.get(path)}, now {actual.get(path)}: {path}"
            )
    for line in bad:
        print(line)
    if bad:
        print(
            "\nA claim of 'not verified' must say what would have to be true to verify it. "
            "Add the condition (確かめる条件) next to the claim, or fill the 確かめる条件 column of the "
            "測っていないこと table. After fixing a listed file, run --write to ratchet the baseline down.",
            file=sys.stderr,
        )
        return 1
    print(
        f"unverified-conditions: ok ({sum(actual.values())} recorded violation(s) in {len(actual)} file(s))"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
