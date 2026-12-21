"""The llms.txt length gate fails on a long entry and on growth, and only on those."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import check_llms_length as gate


class Verdicts(unittest.TestCase):
    def test_truth_table(self) -> None:
        table = [
            (None, None, "ok"),
            (None, 1200, "over"),
            (1200, 1300, "grown"),
            (1200, 1100, "stale"),
            (1200, None, "stale"),
            (1200, 1200, "ok"),
        ]
        for recorded, actual, want in table:
            with self.subTest(recorded=recorded, actual=actual):
                self.assertEqual(
                    gate.length_verdict(recorded=recorded, actual=actual), want
                )

    def test_every_failing_verdict_is_reachable(self) -> None:
        reached = {
            gate.length_verdict(recorded=r, actual=a)
            for r in (None, 1200)
            for a in (None, 1100, 1200, 1300)
        }
        self.assertTrue(set(gate.FAILING) <= reached)

    def test_selftest_passes(self) -> None:
        self.assertEqual(gate.selftest(), 0)


class AgainstTheTree(unittest.TestCase):
    def test_the_tracked_baseline_matches_llms_txt(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "check_llms_length.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_grown_entry_fails(self) -> None:
        text = gate.TARGET.read_text(encoding="utf-8")
        recorded = gate.parse_baseline(gate.BASELINE.read_text(encoding="utf-8"))
        key = next(iter(recorded))
        grown = {**gate.measure(text), key: recorded[key] + 1}
        self.assertEqual([f[0] for f in gate.compare(recorded, grown)], ["grown"])


if __name__ == "__main__":
    unittest.main()
