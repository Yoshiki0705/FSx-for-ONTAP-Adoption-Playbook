#!/usr/bin/env python3
"""Keep `llms.txt` entries short, and keep the set of long ones shrink-only.

Agents and crawlers that read `llms.txt` often truncate long entries or the whole file. An entry
whose answer sits past its first thousand characters is missed by a reader that keeps only the head.
The llmstxt.org format sets no numeric limit, so the budget below is this repository's choice.

**Existing long entries are recorded in a baseline with their current length, so the gate can only
tighten.** Three verdicts fail:

- `over`: an entry exceeds the budget and the baseline does not list it. A new long entry has to be a
  deliberate act, which is what regenerating the baseline makes it.
- `grown`: a listed entry is longer than its recorded length.
- `stale`: a listed entry is shorter than recorded, or no longer over the budget, or gone. Harmless
  today, but the surplus is headroom: the entry could grow back to the old length and pass. Regenerate
  to ratchet the record down.

The total file size is reported against a second budget as a warning only, for now.

An entry is a line. Its key in the baseline is the first link target on the line, which survives the
line-number shifts that almost every edit causes. A line without a link is keyed by its first 60
characters. Length is counted in characters, not bytes, so Japanese text is not penalised 3:1.

Usage:
    python3 tools/check_llms_length.py            # verify
    python3 tools/check_llms_length.py --write    # regenerate the baseline after a deliberate change
    python3 tools/check_llms_length.py --selftest # verdict truth table, no filesystem
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "llms.txt"
BASELINE = ROOT / "docs" / "agent" / "llms-length-baseline.txt"

# Characters per entry line. A starting value; entries over it are listed in the baseline.
LINE_BUDGET = 1000
# Bytes for the whole file. Reported as a warning, not a failure.
FILE_BUDGET = 64_000

FAILING = ("over", "grown", "stale")
LINK = re.compile(r"\]\(([^)\s]+)")
FALLBACK_KEY_CHARS = 60

HEADER = """\
# llms.txt entries longer than the line budget, with their length in characters. Generated - do not hand-edit.
#
# Regenerate with: python3 tools/check_llms_length.py --write
# The set is shrink-only. A new long entry, or a listed one that grows, fails the gate. A listed
# entry that shrinks also fails, so the record is ratcheted down and the surplus cannot be used to
# let the entry grow back.
#
# Format: <length>\\t<key>, sorted by key. The key is the first link target on the line.
"""


def entry_key(line: str) -> str:
    match = LINK.search(line)
    if match:
        return match.group(1)
    return "line:" + line[:FALLBACK_KEY_CHARS]


def measure(text: str) -> dict[str, int]:
    """Length in characters of every entry line over the budget, keyed by `entry_key`.

    Two long lines with the same key keep the longer, so a duplicated link cannot hide one.
    """
    over: dict[str, int] = {}
    for line in text.split("\n"):
        length = len(line)
        if length <= LINE_BUDGET:
            continue
        key = entry_key(line)
        over[key] = max(length, over.get(key, 0))
    return over


def length_verdict(*, recorded: int | None, actual: int | None) -> str:
    """Compare one entry against its baseline. `actual` is None when the entry is within budget.

    | recorded | actual | verdict |
    |---|---|---|
    | absent | within budget | `ok` |
    | absent | n | `over` |
    | n | > n | `grown` |
    | n | < n or within budget | `stale` |
    | n | n | `ok` |
    """
    if recorded is None:
        return "ok" if actual is None else "over"
    if actual is None or actual < recorded:
        return "stale"
    if actual > recorded:
        return "grown"
    return "ok"


def compare(
    recorded: dict[str, int], actual: dict[str, int]
) -> list[tuple[str, str, int | None, int | None]]:
    """Every non-ok verdict as (verdict, key, recorded, actual)."""
    findings = []
    for key in sorted(set(recorded) | set(actual)):
        verdict = length_verdict(recorded=recorded.get(key), actual=actual.get(key))
        if verdict in FAILING:
            findings.append((verdict, key, recorded.get(key), actual.get(key)))
    return findings


def parse_baseline(text: str) -> dict[str, int]:
    recorded: dict[str, int] = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        length, _, key = line.partition("\t")
        recorded[key] = int(length)
    return recorded


def render_baseline(actual: dict[str, int]) -> str:
    rows = "".join(f"{length}\t{key}\n" for key, length in sorted(actual.items()))
    return HEADER + rows


def describe(finding: tuple[str, str, int | None, int | None]) -> str:
    verdict, key, recorded, actual = finding
    if verdict == "over":
        return f"over     {actual} chars (budget {LINE_BUDGET}), not in the baseline: {key}"
    if verdict == "grown":
        return f"grown    {recorded} -> {actual} chars: {key}"
    now = "within budget or gone" if actual is None else f"{actual} chars"
    return f"stale    recorded {recorded}, now {now}: {key}"


def selftest() -> int:
    long_line = "- [t](docs/a.md): " + "x" * LINE_BUDGET
    cases = [
        ("no entry over budget", measure("- [t](a.md): short\n"), {}),
        (
            "one long entry is keyed by its link",
            measure(long_line),
            {"docs/a.md": len(long_line)},
        ),
        ("a line at the budget is not over", measure("y" * LINE_BUDGET), {}),
        (
            "a line without a link is keyed by its head",
            measure("z" * (LINE_BUDGET + 1)),
            {"line:" + "z" * FALLBACK_KEY_CHARS: LINE_BUDGET + 1},
        ),
        ("Japanese counts characters, not bytes", measure("あ" * LINE_BUDGET), {}),
    ]
    failures = [name for name, got, want in cases if got != want]
    table = [
        (None, None, "ok"),
        (None, 1200, "over"),
        (1200, 1300, "grown"),
        (1200, 1100, "stale"),
        (1200, None, "stale"),
        (1200, 1200, "ok"),
    ]
    failures += [
        f"verdict({recorded}, {actual}) != {want}"
        for recorded, actual, want in table
        if length_verdict(recorded=recorded, actual=actual) != want
    ]
    # The point of the gate: a deliberately over-long line fails, and a compliant file passes.
    if not compare({}, measure(long_line)):
        failures.append("an over-long line did not fail")
    if compare({}, measure("- [t](a.md): short\n")):
        failures.append("a compliant file failed")
    if parse_baseline(render_baseline({"docs/a.md": 1234})) != {"docs/a.md": 1234}:
        failures.append("baseline does not round-trip")
    for failure in failures:
        print(f"selftest failure: {failure}", file=sys.stderr)
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="regenerate the baseline")
    parser.add_argument(
        "--selftest", action="store_true", help="verdict truth table, no filesystem"
    )
    args = parser.parse_args()
    if args.selftest:
        return selftest()

    text = TARGET.read_text(encoding="utf-8")
    actual = measure(text)
    size = len(text.encode("utf-8"))
    if size > FILE_BUDGET:
        print(
            f"warning: llms.txt is {size} bytes, over the {FILE_BUDGET} byte file budget",
            file=sys.stderr,
        )

    if args.write:
        BASELINE.write_text(render_baseline(actual), encoding="utf-8")
        print(
            f"wrote {BASELINE.relative_to(ROOT)}: {len(actual)} entries over {LINE_BUDGET} chars"
        )
        return 0

    recorded = (
        parse_baseline(BASELINE.read_text(encoding="utf-8"))
        if BASELINE.exists()
        else {}
    )
    findings = compare(recorded, actual)
    for finding in findings:
        print(describe(finding), file=sys.stderr)
    if findings:
        print(
            "llms.txt: shorten the entry and move the detail into the linked note. After a deliberate "
            "change, regenerate with: python3 tools/check_llms_length.py --write",
            file=sys.stderr,
        )
        return 1
    print(
        f"llms.txt: {len(actual)} listed entries over {LINE_BUDGET} chars, none grown; {size} bytes"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
