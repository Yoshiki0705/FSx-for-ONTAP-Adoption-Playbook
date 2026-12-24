"""The diagram overlap gate must keep failing on collisions.

`make diagram-overlaps` runs the same selftest before scanning the committed diagrams. This test
keeps the break cases in `make test`, so a refactor cannot leave the gate green because its input
or its finding categories stopped working.
"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "check_diagram_overlaps.py"


class DiagramOverlapGateTests(unittest.TestCase):
    def test_selftest_covers_every_finding_category(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOL), "--selftest"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_tool_is_executable(self) -> None:
        self.assertTrue(TOOL.stat().st_mode & 0o111)


if __name__ == "__main__":
    unittest.main()
