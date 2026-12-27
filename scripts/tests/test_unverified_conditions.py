"""A claim of "not verified" without its condition must fail, and a paired one must not."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_unverified_conditions import count_violations, verdict


class Claims(unittest.TestCase):
    def test_bare_claim_fails(self) -> None:
        self.assertEqual(count_violations("# t\n\n実機では確かめていません。\n"), 1)

    def test_claim_with_condition_passes(self) -> None:
        self.assertEqual(
            count_violations(
                "# t\n\n未確認です（確かめる条件は[表](#測っていないこと)）。\n"
            ),
            0,
        )

    def test_section_table_needs_the_condition_column(self) -> None:
        text = "## 測っていないこと\n\n| 項目 | 理由 |\n|---|---|\n| a | b |\n"
        self.assertEqual(count_violations(text), 1)

    def test_empty_condition_cell_fails(self) -> None:
        text = "## 測っていないこと\n\n| 項目 | 確かめる条件 |\n|---|---|\n| a |  |\n"
        self.assertEqual(count_violations(text), 1)


class Ratchet(unittest.TestCase):
    def test_growth_and_surplus_both_fail(self) -> None:
        self.assertEqual(verdict(2, 3), "over")
        self.assertEqual(verdict(None, 1), "over")
        self.assertEqual(verdict(2, 1), "stale")

    def test_the_cli_fails_on_a_bare_claim(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.md").write_text("# t\n\n未確認です。\n", encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "check_unverified_conditions.py"),
                    "--root",
                    tmp,
                ],
                check=False,
                capture_output=True,
            )
            self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
