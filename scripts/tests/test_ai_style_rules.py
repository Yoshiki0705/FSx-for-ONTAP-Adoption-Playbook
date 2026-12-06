"""Every writing-style rule fires on its positive and stays silent on its negative.

The examples live on the rules themselves (`Rule.positive` / `Rule.negative` in
`tools/ai_style_rules.py`), because the copyable file's `--selftest` needs them too and two copies
of one example set drift. This file adds what a selftest cannot say about itself: that every rule
has examples at all, that non-prose spans are excluded, that languages are kept apart, and that the
audit stages the fail-tier category instead of gating on it.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import ai_style_rules as rules
import audit_public_output as audit

BROKEN = "上は**「自分の構成」**で引く。\n"
RENDERED = "次は**自分の構成**で引く。\n"
# Enough kana for language_of to read a file with no language in its path as Japanese.
JA_LEAD = "これはひらがなを十分に含む日本語の段落です。\n\n"


def rule_ids(document: str, lang: str = "ja", relpath: str = "") -> set[str]:
    return {finding.rule for finding in rules.scan_markdown(document, lang, relpath)}


class EachRuleHasAPositiveAndANegative(unittest.TestCase):
    def test_every_rule_carries_examples(self) -> None:
        """A rule added without examples has no evidence that it can fire or stay quiet."""
        for rule in rules.RULES:
            with self.subTest(rule=rule.id):
                self.assertTrue(rule.positive, f"{rule.id} has no positive example")
                self.assertTrue(rule.negative, f"{rule.id} has no negative example")
                self.assertIn(rule.level, rules.CATEGORY_FOR_LEVEL)
                self.assertTrue(
                    rule.defect, f"{rule.id} does not name the defect it suggests"
                )

    def test_positives_fire(self) -> None:
        for rule in rules.RULES:
            for lang, document in rule.positive:
                with self.subTest(rule=rule.id, document=document[:40]):
                    self.assertIn(rule.id, rule_ids(document, lang))

    def test_negatives_are_silent(self) -> None:
        for rule in rules.RULES:
            for lang, document in rule.negative:
                with self.subTest(rule=rule.id, document=document[:40]):
                    self.assertNotIn(rule.id, rule_ids(document, lang))

    def test_the_fail_tier_is_exactly_the_agreed_four(self) -> None:
        fail = {rule.id for rule in rules.RULES if rule.level == "fail"}
        self.assertEqual(fail, {"D1", "D2", "D5", "D14", "D26", "D27"})

    def test_rule_ids_are_unique(self) -> None:
        ids = [rule.id for rule in rules.RULES]
        self.assertEqual(len(ids), len(set(ids)))


class CoinageLabelsD25(unittest.TestCase):
    """D25 fires on a coinage used as a label, not on a plain word, a verb, or a contract file."""

    def test_label_forms_fire(self) -> None:
        cases = {
            "bracket tag en": ("en", "The run is [verified] today.\n"),
            "attested": ("en", "The claim is attested.\n"),
            "witness bucket": ("en", "Stored in the witness bucket.\n"),
            "evidence ledger": ("en", "Logged in the evidence ledger.\n"),
            "zero-call": ("en", "It is a zero-call path.\n"),
            "run envelope": ("en", "See the run envelope.\n"),
            "open / not measured": ("en", "Marked open / not measured.\n"),
            "ja 証拠台帳": ("ja", "この主張は証拠台帳に記録した。\n"),
            "ja ゼロコール": ("ja", "これはゼロコールの経路だ。\n"),
        }
        for name, (lang, document) in cases.items():
            with self.subTest(name=name):
                self.assertIn("D25", rule_ids(document, lang))

    def test_plain_words_and_verbs_are_silent(self) -> None:
        cases = {
            "bare verified": ("en", "We verified it in a real environment.\n"),
            "verb witnessed": ("en", "We witnessed the execution.\n"),
            "bare run": ("en", "The run finished.\n"),
            "unlocked": ("en", "That unlocked the account.\n"),
            "not measured alone": ("en", "We have not measured this.\n"),
            "ja 検証済み": ("ja", "検証済みで安心だ。\n"),
            "ja 実行回数": ("ja", "実行回数を記録した。\n"),
        }
        for name, (lang, document) in cases.items():
            with self.subTest(name=name):
                self.assertNotIn("D25", rule_ids(document, lang))

    def test_code_identifiers_and_schema_keys_are_silent(self) -> None:
        self.assertNotIn("D25", rule_ids("変数 `witness_bucket` を使う。\n"))
        self.assertNotIn("D25", rule_ids("YAML の `tier: verified` を書く。\n"))
        self.assertNotIn("D25", rule_ids("パス `evidence-ledger-v1/x` を開く。\n"))

    def test_mermaid_fence_is_silent(self) -> None:
        document = "```mermaid\ngraph LR\n  V[verified]\n  D[documented]\n```\n本文。\n"
        self.assertNotIn("D25", rule_ids(document, "ja", "docs/ja/evidence-policy.md"))

    def test_tier_contract_files_are_excluded_by_name(self) -> None:
        self.assertNotIn("D25", rule_ids("The run is [verified].\n", "en", "AGENTS.md"))
        self.assertNotIn(
            "D25",
            rule_ids("証拠台帳に記録した。\n", "ja", "docs/ja/evidence-policy.md"),
        )

    def test_an_ordinary_document_still_fires(self) -> None:
        self.assertIn(
            "D25", rule_ids("The run is [verified].\n", "en", "docs/en/foo.md")
        )


class LedgerFormsD25(unittest.TestCase):
    """D25 catches the compounds that name the private record, and only those.

    A bare ledger is an accounting word, the Japanese 台帳 is an ordinary word for a register, and a
    sibling repository's document title is cited as a name. None of those may fire.
    """

    def test_the_four_compounds_fire_in_english(self) -> None:
        for phrase in (
            "private ledger",
            "private run ledger",
            "run ledger",
            "Environment ledger",
            "Private Run Ledger",
        ):
            with self.subTest(phrase=phrase):
                document = f"Values go in the {phrase}.\n"
                self.assertIn("D25", rule_ids(document, "en"))

    def test_the_compounds_fire_inside_japanese_prose(self) -> None:
        cases = {
            "private ledger": "実値は private ledger にだけ保存する。\n",
            "private run ledger": "出力は private run ledger に残す。\n",
            "Environment ledger": "先に Environment ledger を確定する。\n",
            "run ledger": "結果を run ledger に記録する。\n",
        }
        for name, document in cases.items():
            with self.subTest(name=name):
                self.assertIn("D25", rule_ids(document, "ja"))

    def test_a_compound_written_right_after_kana_still_fires(self) -> None:
        """A word boundary is absent between a kana and a Latin letter, so the pattern must not need one."""
        self.assertIn(
            "D25", rule_ids("実値は非公開のprivate ledgerに保存する。\n", "ja")
        )

    def test_ordinary_uses_are_silent(self) -> None:
        cases = {
            "general ledger": ("en", "The general ledger records each transaction.\n"),
            "bare ledger": ("en", "A ledger lists the entries.\n"),
            "hyperledger": ("en", "Hyperledger Fabric is a framework.\n"),
            "sibling document title": (
                "en",
                "The delegation ledger lists what each Technical Report handed over.\n",
            ),
            "ja 台帳 as a register": (
                "ja",
                "アカウント台帳に用途と所有者を記録する。\n",
            ),
            "ja bare ledger": ("ja", "ledger に載っていない経路を調べる。\n"),
            "latin letter before the phrase": ("ja", "xprivate ledger は別の語だ。\n"),
            "latin letter after the phrase": ("en", "See the runledgers directory.\n"),
        }
        for name, (lang, document) in cases.items():
            with self.subTest(name=name):
                self.assertNotIn("D25", rule_ids(document, lang))

    def test_code_spans_and_urls_are_silent(self) -> None:
        self.assertNotIn(
            "D25", rule_ids("ファイル `delegation-ledger.md` を開く。\n", "ja")
        )
        self.assertNotIn(
            "D25",
            rule_ids("See [the table](https://example.com/private-ledger).\n", "en"),
        )
        self.assertNotIn("D25", rule_ids("変数 `private_ledger` を使う。\n", "ja"))

    def test_tier_contract_files_stay_excluded(self) -> None:
        self.assertNotIn(
            "D25", rule_ids("Keep it in the private ledger.\n", "en", "AGENTS.md")
        )
        self.assertIn(
            "D25", rule_ids("Keep it in the private ledger.\n", "en", "docs/en/foo.md")
        )


class NonProseIsExcluded(unittest.TestCase):
    def test_fence_code_span_comment_frontmatter_and_switcher(self) -> None:
        cases = {
            "fence": "```text\n速さが核心です。\nご不明な点があればどうぞ。\n```\n",
            "code span": "例: `速さが核心です。` と `ご不明な点` は書かない。\n",
            "comment": "<!-- 速さが核心です。ご不明な点 -->\n本文。\n",
            "multi-line comment": "<!--\n速さが核心です。\nご不明な点\n-->\n本文。\n",
            "frontmatter": "---\ntitle: 速さが核心です。\n---\n本文。\n",
            "switcher": (
                "<!-- lang-switcher:start -->\n速さが核心です。ご不明な点\n"
                "<!-- lang-switcher:end -->\n本文。\n"
            ),
        }
        for name, document in cases.items():
            with self.subTest(name=name):
                found = rule_ids(document)
                self.assertNotIn("D2", found)
                self.assertNotIn("D5", found)

    def test_d1_ignores_code(self) -> None:
        self.assertNotIn("D1", rule_ids("`" + BROKEN.strip() + "`\n"))
        self.assertNotIn("D1", rule_ids("```text\n" + BROKEN + "```\n"))

    def test_line_numbers_are_those_of_the_file(self) -> None:
        document = "---\ntitle: x\n---\n\n" + BROKEN
        lines = {f.line for f in rules.scan_markdown(document, "ja") if f.rule == "D1"}
        self.assertEqual(lines, {5})


class LanguagesAreKeptApart(unittest.TestCase):
    def test_japanese_only_rule_is_silent_in_english(self) -> None:
        self.assertNotIn("D2", rule_ids("速さが核心です。\n", "en"))

    def test_unscanned_languages_return_nothing(self) -> None:
        self.assertEqual(rules.scan_markdown(BROKEN, "ko"), [])

    def test_language_of(self) -> None:
        self.assertEqual(
            rules.language_of("docs/en/x.md", "日本語の本文です。" * 5), "en"
        )
        self.assertEqual(rules.language_of("docs/ko/x.md", ""), "ko")
        self.assertEqual(rules.language_of("README-ja.md", "English only"), "ja")
        self.assertEqual(
            rules.language_of("guide.en.md", "日本語の本文です。" * 5), "en"
        )
        self.assertEqual(
            rules.language_of("AGENTS.md", "これはひらがなとカタカナの本文です。"), "ja"
        )
        self.assertEqual(rules.language_of("AGENTS.md", "English prose only."), "en")


class CopyableCli(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "tools" / "ai_style_rules.py"), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    def test_fail_flag_gates_and_default_does_not(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            note = Path(name) / "note.md"
            note.write_text(BROKEN, encoding="utf-8")
            self.assertEqual(self.run_cli(name).returncode, 0)
            self.assertEqual(self.run_cli(name, "--fail").returncode, 1)
            note.write_text(RENDERED, encoding="utf-8")
            self.assertEqual(self.run_cli(name, "--fail").returncode, 0)

    def test_markers_exclude_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "marked.md").write_text(
                BROKEN.strip() + " <!-- allow:ai-style -->\n", encoding="utf-8"
            )
            (root / "declared.md").write_text(
                "<!-- audit-file-allow: ai-style -->\n" + BROKEN, encoding="utf-8"
            )
            (root / "blog").mkdir()
            (root / "blog" / "post.md").write_text(JA_LEAD + BROKEN, encoding="utf-8")
            self.assertEqual(
                self.run_cli(name, "--fail", "--exclude", "blog/*").returncode, 0
            )
            summary = self.run_cli(name, "--summary")
            self.assertIn("| ai-style | ja | D1 | 2 |", summary.stdout)
            self.assertIn("| blog/post.md | ja | 2 | 2 |", summary.stdout)

    def test_selftest(self) -> None:
        self.assertEqual(self.run_cli("--selftest").returncode, 0)


class AuditStagesTheCategory(unittest.TestCase):
    """The audit counts ai-style by default, gates on it only when named, never on warnings."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_audit(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "audit_public_output.py"),
                "--path",
                str(self.root),
                *args,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=180,
        )

    def test_default_audit_gates_on_fail_tier_and_counts_warnings(self) -> None:
        # ai-style is no longer report-only, so the four fail-tier rules (here D1, D2, D5, D14)
        # fail the default audit. The one ai-style-warn finding (D18) stays a count in the summary.
        self.write(
            "note.md",
            BROKEN
            + "速さが核心です。\n\nご不明な点があればどうぞ。\n\n## **重要**な設定\n\n"
            "転送 — 差分のみ\n",
        )
        result = self.run_audit()
        self.assertEqual(result.returncode, 1)
        self.assertIn("[ai-style] D1", result.stderr)
        self.assertIn(
            "audit: ai-style findings: 5 fail-tier (gated), 1 warning",
            result.stderr + result.stdout,
        )

    def test_naming_the_fail_tier_gates_on_it(self) -> None:
        """A scoped --only ai-style run gates on a fail-tier finding, as the default run now does."""
        self.write("note.md", BROKEN)
        result = self.run_audit("--only", "ai-style")
        self.assertEqual(result.returncode, 1)
        self.assertIn("note.md:1: [ai-style] D1", result.stderr)

    def test_warnings_never_gate(self) -> None:
        self.write("note.md", "転送 — 差分のみ\n")
        result = self.run_audit("--only", "ai-style-warn")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("note.md:1: [ai-style-warn] D18", result.stdout)

    def test_line_marker_suppresses_only_its_category(self) -> None:
        self.write(
            "note.md", "速さが核心です。転送 — 差分のみ <!-- allow:ai-style -->\n"
        )
        result = self.run_audit("--only", "ai-style,ai-style-warn")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("note.md:1: [ai-style-warn] D18", result.stdout)
        self.assertNotIn("[ai-style] D2", result.stdout + result.stderr)

    def test_file_declaration_suppresses_the_category(self) -> None:
        self.write("note.md", "<!-- audit-file-allow: ai-style -->\n" + BROKEN)
        result = self.run_audit("--only", "ai-style")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_non_markdown_files_are_not_scanned(self) -> None:
        self.write("notes.txt", "速さが核心です。\n")
        self.write("config.yml", "title: 速さが核心です。\n")
        result = self.run_audit("--only", "ai-style,ai-style-warn")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(
            "ai-style", result.stdout.replace("for ai-style, ai-style-warn", "")
        )

    def test_the_staging_constants(self) -> None:
        # ai-style is gated now that the Hub corpus is clean: it is no longer report-only, so a
        # fail-tier finding fails the default audit. ai-style-warn stays counted, never gated.
        self.assertNotIn("ai-style", audit.REPORT_ONLY_CATEGORIES)
        self.assertEqual(audit.REPORT_ONLY_CATEGORIES, frozenset())
        self.assertIn("ai-style-warn", audit.WARNING_CATEGORIES)
        self.assertEqual(
            set(rules.CATEGORY_FOR_LEVEL.values()), {"ai-style", "ai-style-warn"}
        )


CRITERIA = ROOT / "docs" / "agent" / "writing-quality.md"


class TheCriteriaDocumentFollowsItsOwnRules(unittest.TestCase):
    def test_no_findings(self) -> None:
        findings = rules.scan_markdown(CRITERIA.read_text(encoding="utf-8"), "ja")
        self.assertEqual(
            [(f.line, f.rule) for f in findings],
            [],
            "the criteria document breaks the rules it defines",
        )

    def test_the_rule_table_matches_the_rule_definitions(self) -> None:
        """The table restates each rule's level, languages and defect; they must not drift."""
        rows = {}
        for line in CRITERIA.read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 6 and cells[0] in rules.RULE_BY_ID:
                rows[cells[0]] = cells
        self.assertEqual(
            set(rows), set(rules.RULE_BY_ID), "a rule is missing from the table"
        )
        for rule in rules.RULES:
            with self.subTest(rule=rule.id):
                _id, _what, level, langs, defect, _views = rows[rule.id]
                self.assertEqual(
                    level, "fail 予定" if rule.level == "fail" else "warning"
                )
                self.assertEqual(langs, ", ".join(rule.langs))
                self.assertEqual(defect, rule.defect)


if __name__ == "__main__":
    unittest.main()
