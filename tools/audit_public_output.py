#!/usr/bin/env python3
"""Pre-publication audit for a public repository.

Eight independent concerns, all of which have historically been caught late or not at all:

  1. naming      - "Amazon FSx for NetApp ONTAP" / "FSx for ONTAP" are the only accepted forms,
                   and three products must never be proposed.
  2. neutrality  - vendor-versus framing is inappropriate for an AWS Community Builder.
  3. pii         - personal names, account IDs, internal IPs, case numbers must never be committed.
  4. role-label  - inline callouts labeled with a job title imply a review that did not happen.
  5. support-referral - telling a reader to contact AWS or NetApp Support is not a finding, and
                   publishing it before a case exists puts a dead end in a knowledge base.
  6. support-attribution - a vendor's support reply is the vendor's confidential information, so it
                   cannot be the published basis for a claim, however it is worded.
  7. sales-vocabulary - promotional adjectives and unsupported outcomes are rejected from public
                   prose unless a verbatim external title carries a line-level allowance.
  8. ai-style / ai-style-warn - writing-style signals from tools/ai_style_rules.py, Markdown only.
                   ai-style (D1 / D2 / D5 / D14) is gated; ai-style-warn is counted, not gated.
                   See REPORT_ONLY_CATEGORIES and WARNING_CATEGORIES.

Two escape hatches, because there are two genuinely different reasons for a false positive.

Line level - a single line legitimately contains a flagged pattern:

    Some verbatim citation title containing the short form   <!-- allow:naming -->
    | `name@example.com` | "(internal reviewer)" |          <!-- allow:pii -->

File level - the whole document's job is to *define* the rules, so it must quote what it forbids.
Declare it once anywhere in the first 40 lines:

    <!-- audit-file-allow: naming,neutrality,pii -->

`allow:all` opts a single line out entirely. Use every marker sparingly: each one is a claim that
the match is a false positive, and a reviewer should be able to see why at a glance.

Run:  python3 tools/audit_public_output.py [--path DIR]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_style_rules
from frontmatter import IGNORED_DIRS

# `tools` is added on top of the shared list: these validators necessarily contain the
# patterns they search for, so auditing them reports every rule as a violation of itself.
SKIP_DIRS = (*IGNORED_DIRS, "tools")
# `.sh` is here because examples/ ships shell scripts. Leaving it out would have created the
# failure mode this repository has already hit twice: a detector that is silent because of its scan
# range rather than because the tree is clean. A script's comments carry exactly the naming, vendor
# and private-address content this audit exists to catch.
SCAN_SUFFIXES = {".md", ".txt", ".yml", ".yaml", ".json", ".sh"}

CATEGORIES = (
    "naming",
    "neutrality",
    "pii",
    "role-label",
    "support-referral",
    "support-attribution",
    "sales-vocabulary",
    "ai-style",
    "ai-style-warn",
)
# The HTML comment wrapper is required, not decoration. Without it, **a line that merely mentions
# `allow:naming` in prose suppresses the detector on that line** - inside backticks too, so every
# line documenting these markers was exempting itself. Verified before tightening: one line in the
# tree relied on the loose form and no new finding appears. It also made the budget count prose as
# markers, so writing about a marker could fail `make allow-budget` with nothing wrong - the loud
# half of the same defect.
ALLOW = re.compile(
    r"<!--[^>]*?allow:"
    r"(naming|neutrality|pii|role-label|support-referral|support-attribution|sales-vocabulary"
    r"|ai-style-warn|ai-style|all)"
    r"[^>]*?-->"
)
# Bounded so the trailing "-->" of the HTML comment is not swallowed into the category list.
FILE_ALLOW = re.compile(r"audit-file-allow:\s*([a-z-]+(?:\s*,\s*[a-z-]+)*)")
FILE_ALLOW_SCAN_LINES = 40

# ---------------------------------------------------------------- naming

# `\b` is the wrong boundary in a Japanese repository, and it fails silently in the direction
# that matters most.
#
# Python defines `\b` in terms of `\w`, and `\w` matches CJK. So `\bFSx\b` matches `FSx を使う`
# and does **not** match `FSxを使う` — there is no boundary between `x` and `を`, because both
# are word characters. The same applies on the left: `のFSx` never matched either. Japanese prose
# attaches particles directly, so the common form is the one that went unreported, and this is
# the most-repeated rule in the project.
#
# Reported by a sibling repository, which hit the identical asymmetry in a parity checker: its
# trailing `(?![\w])` let `100 MB and up` match while `100MB以上` did not, so the check was
# silent on exactly the language it existed to read, and it inflated its own findings with false
# positives manufactured by the same rule.
#
# These say "not adjacent to an ASCII word character", which treats a Japanese character as a
# boundary. Do not replace them with `\b`.
ASCII_LEFT = r"(?<![A-Za-z0-9_])"
ASCII_RIGHT = r"(?![A-Za-z0-9_])"

# The spellings that are never acceptable. The three FSx forms use the boundaries above, not `\b`:
# `FSxNを使う` and `構成でFSxN` put a Japanese character directly against the name, and `\bFSxN\b`
# matched neither, so the form that is common in this repository was the one that went unreported.
# `FSx ONTAP` and `FSx NetApp` had the same two boundaries and the same hole. The bare-`FSx` rule
# below caught them anyway, but under its own message and only for as long as that rule stayed.
NAMING_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(ASCII_LEFT + r"FSxN" + ASCII_RIGHT), "use 'FSx for ONTAP'"),
    (
        re.compile(ASCII_LEFT + r"FSx\s+ONTAP" + ASCII_RIGHT),
        "use 'FSx for ONTAP' (missing 'for')",
    ),
    (
        re.compile(ASCII_LEFT + r"FSx\s+NetApp" + ASCII_RIGHT),
        "use 'Amazon FSx for NetApp ONTAP'",
    ),
    (
        re.compile(r"冷えた(?:データ|層|割合|量|まま)|冷えたら"),
        (
            "use 'コールドデータ' / 'ホットデータ' (the terms in the Japanese AWS and NetApp "
            "documentation)"
        ),
    ),
    (
        re.compile(r"\bBlueXP\b|NetApp\s+Workload\s+Factory|NetApp\s+Console\b"),
        (
            "do not propose; reframe to CloudWatch / ONTAP REST API / FabricPool / DataSync / "
            "Snapshot-FlexClone-SnapMirror"
        ),
    ),
]

# Bare "FSx" that is prose rather than part of an accepted phrase or an identifier.
BARE_FSX = re.compile(
    r"(?<!Amazon\s)"  # "Amazon FSx" is the official family name, not an abbreviation
    + ASCII_LEFT
    + r"FSx"
    + ASCII_RIGHT
    # The lookaheads follow the boundary, so they still see the text after "FSx".
    + r"(?!\s+for\s+(?:NetApp\s+)?ONTAP)"  # FSx for ONTAP / FSx for NetApp ONTAP
    + r"(?!\s+for\s+(?:Windows|Lustre|OpenZFS))"  # sibling AWS services are legitimate
    + r"(?!-for-ONTAP)"  # repo / URL slugs
    + r"(?![-\w]*\.(?:md|py|ya?ml|json|svg|png|drawio))"  # filenames
)
# Contexts where "FSx" is a token, not prose. Matched against the same span as BARE_FSX
# rather than the whole line: as a line-wide test, one URL or one backticked identifier
# exempted every bare "FSx" beside it, and prose next to a link went unreported for as
# long as the rule existed. Links are common in these notes, so that was most of them.
IDENT_CONTEXT = re.compile(
    r"FSx[A-Za-z0-9_]*\s*[=:]|AWS::FSx|aws\s+fsx|\bfsx-|FSxOntap|FSX_"
)
# Spans where prose rules do not apply, removed before the prose tests run. Replaced with
# spaces so that reported column offsets and the "Amazon " lookbehind stay meaningful.
NON_PROSE = re.compile(r"https?://\S+|`[^`]*`")

# A sentence wrapped across a line break is still one sentence, and the required name is routinely
# split that way: `FSx for` ends one line and `ONTAP` starts the next, or `Amazon` ends one line and
# `FSx` starts the next. Read one line at a time, the first is a bare `FSx` (the lookahead cannot see
# `for ONTAP`) and the second has lost its `Amazon` lookbehind, so correct text was reported as a
# violation. Found during a sibling repository's naming-gate work.
#
# So a line is judged together with its neighbours, but only as far as the sentence continues. A
# blank line, a list item, a table row and a code fence each end it, because none of them is the next
# words of the same sentence. A comment or quote marker does not: a wrapped shell or YAML comment and
# a wrapped block quote carry the sentence on behind the marker.
CONTINUATION_PREFIX = re.compile(r"[ \t]*(?:[#>][ \t]*)*")
# `FSx for NetApp ONTAP` wrapped at every space leaves three lines after the `FSx`.
CONTINUATION_LINES = 3


def _blank(match: re.Match[str]) -> str:
    """The same number of spaces, so offsets and the `Amazon ` lookbehind stay meaningful."""
    return " " * len(match.group())


def _continuation(line: str) -> str:
    """A neighbouring line as the next words of a sentence: non-prose blanked, markers dropped."""
    return CONTINUATION_PREFIX.sub("", NON_PROSE.sub(_blank, line), count=1)


def has_bare_fsx(line: str, before: str = "", after: Sequence[str] = ()) -> bool:
    """Whether `line` has a bare "FSx" that is prose, reading a name wrapped across lines as one.

    `before` is the previous line and `after` the lines that follow, each only while it belongs to the
    same run of text (the caller stops at a code fence). BARE_FSX still does the judging; this only
    supplies the text its lookarounds need to see. Only a match that starts on `line` counts: one in a
    neighbour is judged when that line is the one being read.
    """
    prose = NON_PROSE.sub(_blank, line)
    if "FSx" not in prose:
        return False
    lead = CONTINUATION_PREFIX.match(prose).end()
    previous = _continuation(before).rstrip()
    head = previous + "\n" if previous else ""
    tail = ""
    for following in after:
        words = _continuation(following)
        if not words.strip():
            break
        tail += "\n" + words
    text = head + prose[lead:] + tail
    line_start, line_end = len(head), len(head) + len(prose) - lead
    shift = len(head) - lead
    for match in BARE_FSX.finditer(text):
        if not line_start <= match.start() < line_end:
            continue
        window = prose[max(0, match.start() - shift - 12) : match.end() - shift + 12]
        if not IDENT_CONTEXT.search(window):
            return True
    return False


# ---------------------------------------------------------------- neutrality

NEUTRALITY_RULES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"競合(ツール|製品|他社)|より優れて|優位性|劣[るっ]て"),
        "use right-tool-for-the-job framing; state trade-offs symmetrically",
    ),
    (
        re.compile(r"\b(?:beats|outperforms)\s+\w", re.IGNORECASE),
        "avoid vendor-versus phrasing",
    ),
    (
        re.compile(
            r"\b(?:is|are)\s+(?:far\s+)?(?:better|superior|inferior)\s+(?:than|to)\b",
            re.IGNORECASE,
        ),
        "state which option suits which context instead",
    ),
    (
        re.compile(
            r"\bgame[- ]changer\b|\bbest[- ]in[- ]class\b|\bindustry[- ]leading\b",
            re.IGNORECASE,
        ),
        "avoid marketing superlatives; show, don't tell",
    ),
    (
        # Positioning language. There is no context in this repository where an option needs to be
        # framed as a differentiator: the comparison rule is "X suits A; Y suits B".
        re.compile(r"差別化|\bdifferentiator\b", re.IGNORECASE),
        "avoid positioning language; say which option suits which situation",
    ),
    (
        # The reader here is a practitioner deciding about their own environment, not a customer
        # being sold to. Writing 顧客環境 adopts a vendor's viewpoint about the reader, and it
        # arrived in this repository three times purely by copying vendor phrasing.
        # Use 自組織 / 利用者側 / 移行元 instead. Quoting a vendor document is not a reason to keep
        # it -- paraphrase.
        re.compile(r"顧客"),
        "the reader is a practitioner, not a customer; use 自組織 / 利用者側 / 移行元",
    ),
]

# Every registered category is required by the default audit. Keep the named set so a migration can
# stage a category without changing the selection mechanism; any member must be temporary and is
# mutation-tested against the default gate.
#
# ai-style was staged here while the Hub's existing D1 / D2 / D5 / D14 findings were fixed. Those
# findings are now zero, so the category is gated: a fail-tier D1 / D2 / D5 / D14 finding fails the
# default audit. The warning-level rules stay in WARNING_CATEGORIES and are only counted.
REPORT_ONLY_CATEGORIES: frozenset[str] = frozenset()
# Never gating, even when named in --only: the warning-level rules are symptoms counted for review,
# and a false positive there must not be able to stop a commit.
WARNING_CATEGORIES = frozenset({"ai-style-warn"})

SALES_VOCABULARY_RULES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"顧客|お客様|差別化|訴求|決め手|勝ち|負け|テイクアウト|競合奪還|ソリューション|提案|商談|"
            r"最も確実|業界をリードする|劇的に速|大幅に改善|堅牢(?:な|で|性)|強固(?:な|で|性)|"
            r"シームレス|スムーズ|圧倒的|究極|最強|革命的|非常に|極めて|かなり"
        ),
        "replace sales vocabulary with reader roles, applicable conditions, and measured behavior",
    ),
    (
        re.compile(
            r"\b(?:customer|customers|competitive|differentiator|win|wins|winning)\b|"
            r"\bvalue\s+proposition\b|\bbest[- ]in[- ]class\b|\bindustry[- ]leading\b|"
            r"\b(?:best|seamless|revolutionary|ultimate|unmatched|unrivaled|effortless)\b|"
            r"\b(?:dramatically|significantly)\s+(?:faster|improves?|improved)\b|"
            r"\b(?:guarantees?|eliminates?)\s+(?:all|every)\b|"
            r"\bcompeting\s+(?:tools?|products?)\b",
            re.IGNORECASE,
        ),
        "replace sales vocabulary with reader roles, applicable conditions, and measured behavior",
    ),
]

# ---------------------------------------------------------------- pii / internal identifiers

PII_RULES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\bcase\s*[#:]?\s*\d{5,}\b", re.IGNORECASE),
        "remove support case numbers; say 'filed with the vendor (tracked)'",
    ),
    (
        # Explicit boundaries, not `\b`: see ASCII_LEFT. `課題AB-I-1234` was excluded by its own
        # leading boundary, and Japanese prose is where these IDs actually get written.
        re.compile(ASCII_LEFT + r"[A-Z]{2,4}-I-\d{4,}" + ASCII_RIGHT),
        "remove vendor-internal ticket IDs; say 'an internal product request (tracked)'",
    ),
    (
        re.compile(r"/Users/[A-Za-z][\w.-]*/"),
        "personal absolute path; use a relative path or ${PROJECT_DIR}",
    ),
    (
        # Explicit boundaries, not `\b`: see ASCII_LEFT. A Japanese character before the local
        # part suppressed the match, so `連絡先name@example.jp` went unreported.
        re.compile(
            r"(?<![0-9A-Za-z_.+-])[0-9A-Za-z_.+-]+@"
            r"(?!example\.(?:com|org)(?![0-9A-Za-z_.]))"
            r"[0-9A-Za-z-]+\.[a-z]{2,}(?![0-9A-Za-z_.])"
        ),
        "remove email addresses; use '(internal reviewer)' or an example.com address",
    ),
    (
        # Explicit boundaries, not `\b`: see ASCII_LEFT. `管理IPは10.0.0.1です` was suppressed at
        # both ends, which is the form an internal address appears in here.
        re.compile(
            r"(?<![0-9A-Za-z_.])"
            r"(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))"
            r"\.\d{1,3}\.\d{1,3}"
            r"(?![0-9A-Za-z_.])"
        ),
        "mask internal IPs as 10.0.x.x or <management-ip>",
    ),
]

# 12-digit AWS account IDs other than the sanctioned placeholder. The boundaries are explicit
# for the reason given at ASCII_LEFT: `\w` matches CJK, so `アカウント123456789013` was excluded
# by its own lookbehind.
ACCOUNT_ID = re.compile(r"(?<![0-9A-Za-z_.])\d{12}(?![0-9A-Za-z_.])")
PLACEHOLDER_ACCOUNT = "123456789012"

# Real resource identifiers. `fs-` and `svm-` were already covered by the account-ID rule only by
# accident of digit count, and the ONTAP cluster name form was covered by nothing: an FSx for ONTAP
# cluster is named `FsxId<hex>`, which is the file system ID with the `fs-` swapped for a prefix, so
# every CLI prompt and every `FileServer` dimension value carries it. A real one reached a published
# note and the audit passed, because no rule looked for it. The sanctioned stand-ins are the
# hex-digit placeholder from AGENTS.md and the literal EXAMPLE the ONTAP transcripts already use.
RESOURCE_ID = re.compile(r"\b(?:FsxId|fs-|svm-|vol-)[0-9a-f]{8,}\b")
PLACEHOLDER_RESOURCE_IDS = frozenset(
    {
        "fs-0123456789abcdef0",
        "svm-0123456789abcdef0",
        "vol-0123456789abcdef0",
    }
)

# Inline callouts labeled with a role/persona imply a review that did not happen.
#
# Two patterns, because the family is wider than the first one assumed. The first version matched
# `lens` and `の視点` in a blockquote callout. A sibling repository then reported two forms it could
# not see: `レンズ` (added), and `（Storage Specialist 観点）` as a *section heading* rather than a
# callout. Each miss was found by a person, not by this file — which is the argument for widening on
# the word list and on the form at the same time.
#
# This first pattern needs no role token, so its vocabulary has to be **idiom-bound**. `lens` and
# `レンズ` qualify: outside this construction nobody labels a callout with them. `視点` did not, and
# was in the list anyway — so 「> **コストの視点からの補足**」 and 「> **運用視点の注意**」 were
# reported, both of them topic labels naming no person. That is the same mistake `観点` was already
# kept out of this list to avoid; only one of the two ordinary words had been handled. Asked about it
# by a sibling repository, whose own detector requires a role token on every path and therefore never
# had the hole. `perspective` moves for the same reason — 「> **Cost perspective**」 is a topic.
#
# `の視点` stays, but only when it **ends** the label, which is the shape of the construction:
# 「**X の視点**」. A topic label puts the word mid-label and continues past it. That keeps the one
# thing this token-free path is uniquely for — a label naming a *person*, whose name no role-token
# list can hold. Nothing else in this file covers that form: the `pii` rules match case numbers,
# ticket IDs, paths, addresses and identifiers, and **not a bare personal name**. Dropping `の視点`
# entirely would have left 「> **<a name> の視点**」 matched by no rule at all — caught only because
# the sibling asked what else covered it before agreeing to the change.
#
# The residual is stated rather than hidden: a topic label that ends in `の視点`
# (「> **コストの視点**」) is still reported. Position is a habit of word order and carries no
# information about whether a person is named, so no regex separates that from 「**<a name> の視点**」.
# The surface is narrower than "any label containing 視点", and none of the neutral topic labels this
# repository actually prescribes — `**Security note**`, `**〜に関する補足**` — ends that way.
ROLE_LABEL = re.compile(
    r"^\s*>\s*\*\*(?:[^*]*(?:lens|レンズ)[^*]*|[^*]*の視点\s*)\*\*", re.IGNORECASE
)

# `観点` and `視点` are ordinary words — 「セキュリティの観点から」 is not a role label. So this
# second pattern requires a role token *and* a lens word in the same label, which is what makes it
# read as "a person in this role reviewed this". It covers headings as well as callouts, because a
# heading carries the same implication and is more visible.
#
# The tokens are *job titles*, not fields of practice. A sibling repository drew this line while
# relabeling its own headings: it changed `（VMware Specialist 観点）` and `（Storage Specialist 観点）`
# and deliberately kept `（FinOps 観点）` and `（Reliability/Ops 観点）`, on the grounds that the latter
# name a subject rather than a person. That is the right cut, and this list did not make it — it
# carried bare `FinOps`, `AppSec`, `DevOps` and `SRE`, so 「FinOps 観点」 was rejected while
# 「Reliability/Ops 観点」 passed. Arbitrary, and in the direction that costs a gate its credibility:
# the ban exists because a job title implies a person in that role reviewed the content, and a field
# name implies no such thing. Dropping the bare disciplines loses no coverage, because the role forms
# of all four end in a title that is still listed — `FinOps Engineer`, `AppSec Engineer`. `SA`, `CISO`
# and `DPO` stay, being titles that stand alone.
#
# Every ASCII token is bounded on **both** sides, because an unbounded one matches inside a longer
# and unrelated word. The list carried `SA\b`, a boundary on the right only, and that single
# character produced a false positive and a miss at the same time: 「USA 市場の観点」 was reported,
# while 「（SA観点）」 was not — `\b` needs a non-word character, and Python counts CJK as a word
# character, so the particle-adjacent form that is normal in Japanese never had a boundary to find.
# Reported by a sibling repository. Checking the rest of the list found four more members of the
# same family: `Lead` inside `Leadership`, `Admin` inside `Administration`, `Engineer` inside
# `Engineering`, and — because this pattern is case-insensitive — `SA` inside `Visa`. Each is a
# field or an unrelated noun, so each was a heading the gate would have reddened for no reason.
#
# `s?` keeps the plural: `Engineers` and `Reviewers` name people, while `Engineering` names a
# field. That is the same job-title-versus-field cut as above, applied to word endings.
#
# The boundary class holds `_` and digits, not only letters. A class of `[^A-Za-z]` would be
# *looser* than `\b` — it treats `_` as a boundary, so a configured identifier reads as prose.
# `scripts/tests/test_cjk_word_boundaries.py` pins that with `FSx_OnPre`.
#
# The Japanese tokens take no ASCII boundary class: Japanese attaches particles without a space, so
# one around 担当 or エンジニア would block exactly the adjacent form this change exists to catch.
#
# That reasoning is right about ASCII boundaries and says nothing about the *prefix* problem, which
# the same tokens have. 「## エンジニアリングの観点」 and 「## 担当範囲の観点」 were both reported —
# a field and a scope, neither a person. Reported by a sibling repository, which hit `エンジニア`
# inside `エンジニアリング` in its own copy. Checking the rest of the list found exactly one more,
# `担当` inside every kanji compound built on it, and no others: `アーキテクト` is not a prefix of
# `アーキテクチャ` (they diverge at the sixth character), and `スペシャリスト`, `責任者`, `レビュア`
# are prefixes of nothing ordinary.
#
# The guards are script-based rather than a list of compounds, because a list of compounds is a guess
# about which nouns exist. `担当` followed by a kanji is a compound noun; `担当者` is a person, so it
# is listed first and matches before the guard applies. `エンジニア` followed by more katakana is a
# longer katakana word.
#
# `レビュア` deliberately gets no katakana guard: `レビュアー` is the ordinary spelling of the same
# word, and the guard would block it. The cost of the `エンジニア` guard is stated for the same
# reason — `エンジニアチーム` names a group of people and now passes.
_ROLE_W = r"[A-Za-z0-9_]"
_ROLE_TITLE = (
    r"Specialist|Engineer|Architect|Officer|Analyst|Consultant|Manager|Lead|Admin|Reviewer|"
    r"Practitioner|SA|CISO|DPO"
)
_ROLE = (
    rf"(?<!{_ROLE_W})(?:{_ROLE_TITLE})s?(?!{_ROLE_W})|"
    r"スペシャリスト|エンジニア(?![ァ-ヶー])|アーキテクト|担当者|担当(?![一-龠])|責任者|レビュア"
)
_LENS = r"lens|レンズ|視点|観点|perspective"
ROLE_LABEL_WITH_ROLE = re.compile(
    rf"^\s*(?:>\s*\*\*|#{{2,6}}\s+)[^\n]*?(?:{_ROLE})[^\n]*?(?:{_LENS})", re.IGNORECASE
)

# ---------------------------------------------------------------- support referral
#
# Directing a reader to a vendor's support desk is not knowledge. It is the absence of it, and
# publishing it does three things a knowledge base should not: it hands the reader a dead end, it
# implies the question was pursued as far as it can be pursued, and it dates badly, because the
# behaviour that prompted it is usually documented somewhere already.
#
# This exists because it was written. A note in this repository once concluded that a FlexClone
# relationship blocking a volume deletion "could not be cleared" and that the remedy was to wait or
# to file with the vendor. The mechanism was ONTAP's volume recovery queue, documented, with a
# one-command remedy -- found only after a reviewer asked whether the question had been researched at
# all. The claim of impossibility and the support referral arrived together, and the referral is the
# half a regex can see.
#
# What is matched here is an instruction aimed at the reader: contact them, file with them, escalate
# to them. If a case really is the only remaining path, that belongs in `.private/`, not in a
# published note.
#
# Attribution -- "AWS Support confirmed X (date)" -- is a different failure and is matched by
# `support-attribution` below. It used to be explicitly permitted here, on the reasoning that
# recording where a fact came from is not the same as sending the reader away. That reasoning was
# sound about referrals and wrong about publication, and the section below says why.
SUPPORT_REFERRAL = re.compile(
    r"(?:AWS\s+Support|NetApp\s+Support|ベンダー|サポート)\s*(?:に|へ)\s*"
    r"(?:問い合わせ|上げ|連絡|相談|起票|確認を依頼)"
    r"|(?:file|filing|open|raise|escalate)\s+(?:a\s+)?(?:support\s+)?(?:case|ticket)\s+with"
    r"|contact\s+(?:AWS|NetApp)\s*Support"
    r"|ベンダーに上げ|サポートケースを(?:開|起)",
    re.IGNORECASE,
)

# ------------------------------------------------- support-attribution
#
# A vendor's support reply cannot be the published basis for a claim. AWS treats replies from AWS
# Support as its confidential information under the customer agreement and asked, in a reply on a
# case in 2026-09, that they not be published; NetApp, Databricks and Snowflake carry comparable
# terms, so the rule is vendor-neutral.
#
# **Paraphrasing is not a way around it.** What is confidential is the content, not the wording, so
# "Support confirmed X", "サポートの回答によれば X" and "X であるとの回答を得た" are the same act.
#
# This replaces an explicit permission. Several notes here were sourced to what a vendor confirmed
# during a case, with a date, on the reasoning that attribution merely records where a fact came
# from. It does -- and that is the problem: it makes the published claim rest on a source a reader
# cannot consult and the author is not free to quote.
#
# A reply may still change what you conclude. What it cannot do is appear as the reason. After a
# reply, one of three things has to happen before the claim is published: find the public page that
# says it (`documented`), observe it yourself (`verified`), or leave it `open` and say so.
#
# What stays publishable, and is deliberately not matched: the fact that a question was asked, the
# date, and that a feature or documentation request was filed. Those are the ledger's own fields.
# Also not matched: "サポート対象" and "サポートされません" -- those are about whether a product
# supports something, not about a support desk. And "NetApp Support のログインが必要" names a
# portal, not a reply. Both shapes are in the test fixtures.
#
# Two corrections found by running it across sibling repositories, one in each direction. It
# missed 'AWS サポート確認済み', because 確認 was not in the reply-noun list. And it fired on
# 'FSx S3 Access Point のサポートが実際に機能することを確認' -- the vendor name was optional in
# the subject alternative, so any 'サポートが...確認' matched. The vendor name is now required
# there, with `サポート側` as the one exception, since that phrase names the desk on its own.
# **A detector that is loose in one direction is usually tight in the other**: both defects were
# in the same two lines.
#
# The English half then turned out to be narrower than the Japanese half. It only saw the desk as
# the subject of a verb -- 'AWS Support confirmed' -- and walked past 'confirmed with AWS Support',
# 'the May 2026 AWS Support discussion', 'AWS Support findings', 'Databricks Support response' and
# 'Alternative Paths Identified by Snowflake Support'. Enumerating what four sibling repositories
# actually wrote, rather than what the pattern imagined, is what found them.
#
# The same enumeration on the Japanese side turned up 72 unmatched shapes, and the attributions
# among them were all one construction: the desk, a connective, an evidentiary noun --
# による確認結果, とのやり取りに由来, からの回答により, により…確認, も…確認. **The connectives
# were the gap, not the nouns.** Two are deliberately left out because they carry the opposite
# meaning: `への` ('サポートへの確認をしていない' is a statement about not having asked) and 回答
# followed by 待ち ('回答を待機' is the honest way to write 'asked, no answer yet').
SUPPORT_ATTRIBUTION = re.compile(
    # A vendor's support desk, then a connective, then a noun that makes the desk the source of
    # a finding. `への` is absent from the connectives on purpose: "サポートへの確認をしていない"
    # is a statement about *not* having asked. And 回答 followed by 待ち / を待 is the act of
    # waiting for one, which is the honest way to write "asked, no answer yet".
    r"(?:AWS|NetApp|Databricks|Snowflake|ClickHouse|ベンダー)\s*(?:Support|サポート)\s*"
    r"(?:の|による|により|からの|との|様の)?\s*(?:（[^）\n]{0,20}）\s*(?:により|による)?\s*)?"
    # The window carries a date or a modifier -- "サポート 2026 年 5 月確認", "サポートの明確な指針".
    # **`へ` and `に` are excluded from it, and that exclusion is what keeps the rule usable**:
    # every publishable shape points *at* the desk with one of those two particles, and every
    # attribution points away from it.
    r"[^。\nへに]{0,14}?"
    r"(?:回答(?!\s*(?:待ち|を\s*待))|見解|返信|指摘|案内|確認結果|追加確認|確認|指針|やり取り|検証|分析)"
    r"|サポート回答"
    # Reported speech: "仕様であるとの回答を得ました", "検討する旨の回答を得ています". **The quotative
    # particle is doing the work**, because the desk is often named in an earlier sentence and not
    # in this one. Without it the alternative fired on "即時回答を得る GenAI エージェント", which is
    # a sentence about a question-answering product.
    r"|(?:との|という|旨の)\s*(?:回答|見解|説明)\s*(?:を\s*(?:得|受け|もら)|が\s*あり)"
    # The desk as the subject of confirming or reproducing.
    r"|(?:(?:AWS|NetApp|Databricks|Snowflake|ClickHouse|ベンダー)\s*(?:Support|サポート)|サポート側)"
    # `に` is excluded here on purpose: "サポートに確認中" is the act of asking and stays
    # publishable. The completed form "サポートに確認した / 済み" has its own alternative below.
    r"\s*(?:が|は|も|で|により|による)[^。\n]{0,40}?"
    r"(?:確認|回答|再現|指摘|説明|照合|提案|提示|分析|エスカレーション)"
    # Presenting a completed confirmation as the basis. "確認中" is the act of asking and is left
    # alone on purpose.
    r"|(?:Support|サポート)\s*(?:に|へ)\s*確認\s*(?:した|済み)"
    # English: the desk as the subject of a reporting verb.
    r"|(?:AWS|NetApp|Databricks|Snowflake|ClickHouse)\s+Support\s+"
    r"(?:confirmed|reproduced|replied|advised|stated|said|indicated|explained|clarified"
    r"|escalated|considers|considered|declined|identified|suggested|acknowledged"
    r"|answered|is\s+still\s+considering)"
    # English: the desk followed by a noun that makes it the source of a finding. "case",
    # "submission" and "site" are deliberately absent -- drafting an inquiry, and naming a
    # portal, stay publishable.
    r"|(?:AWS|NetApp|Databricks|Snowflake|ClickHouse)\s+[Ss]upport\s+"
    r"(?:findings?|clarification|confirmation|response|answer|recommendation|guidance"
    r"|statement|discussion|engagement|position|assessment)"
    # English: an evidentiary verb pointing at the desk. The bare infinitive is left alone,
    # because "what to confirm with AWS Support" is a plan rather than a basis.
    r"|(?:confirmed|verified|validated|clarified|established|identified|escalated)\s+"
    r"(?:with|by|through|to)\s+(?:AWS|NetApp|Databricks|Snowflake|ClickHouse)\s+[Ss]upport"
    r"|(?:per|according\s+to)\s+(?:AWS|NetApp|Databricks|Snowflake)\s+[Ss]upport",
    re.IGNORECASE,
)

# A third shape, found by running the rule over a fourth repository: **the desk in a citation
# slot, with no verb and no evidentiary noun for the alternatives above to catch.**
#
#     | ... | [API support](https://...), [AWS Support (verified)](verified 2026-05-22) |
#     | **Confirmed** | 2026-05-22 (AWS Support, product-level limitation) |
#
# Both put the desk where a reader looks for a source. The first is also a broken link -- its
# target is the string "verified 2026-05-22" -- which is what a citation to something
# unpublishable degrades into. Neither carries a reporting verb, so every alternative above
# walks past them, and a source column is the one place attribution matters most.
#
# Matching any parenthesis that mentions the desk would swallow the publishable shapes, which
# live in parentheses too: "(2026-05 に照会中)", "(filed with AWS Support)", "(AWS Support case)".
# So the paren is matched first and the publishable ones are subtracted, rather than trying to
# express both in one pattern -- the direction that produced two false positives last time.
# The desk alternative stops short of four words that turn the same two tokens into something
# else, all four found by running this over four repositories: a portal ("NetApp Support Site"),
# a credential for one ("NetApp Support アカウント要" beside a MySupport link), and a support
# contract ("ベンダーサポート契約を意味するものではありません", which is a disclaimer that no
# contract is implied -- the opposite of citing a reply).
_DESK = (
    r"(?:AWS|NetApp|Databricks|Snowflake|ClickHouse|ベンダー)\s*(?:Support|サポート)"
    # "ClickHouse supports this" is a statement about a product, and the rule already says so
    # for サポート対象 and サポートされません. The English form was missing, so a parenthesis
    # reading "(IMDS v1/v2 -- ClickHouse supports this)" was reported as a citation.
    + ASCII_RIGHT
    + r"(?!\s*(?:Site|サイト|アカウント|account|契約|contract))"
)
SUPPORT_CITATION = re.compile(
    # A parenthesis whose content names the desk.
    rf"[(（][^)）\n]*{_DESK}[^)）\n]*[)）]"
    # A link whose *label* names the desk and whose target is not a URL. The target matters:
    # `[AWS Support](https://console.aws.amazon.com/support/)` is a portal link and stays
    # publishable, which is why matching the label alone reported it. The target is inside the
    # match so the permit below can read it too.
    rf"|\[[^\]\n]*{_DESK}[^\]\n]*\]\((?!https?://)[^)\n]*\)"
    # The desk word elided: "（AWS 確認、2026-08-29）", "(AWS confirmed, 2026-08-29)". The same
    # act, written so the source is not named -- found on the Japanese half of a note whose
    # English half said "(AWS Support, 2026-08-29)" in the same place. The vendor has to be
    # immediately followed by the verb, which is what separates it from "AWS ドキュメントで確認"
    # and "confirmed against the AWS documentation": those name a page, and are publishable.
    r"|[(（]\s*(?:AWS|NetApp|Databricks|Snowflake|ClickHouse)\s*"
    r"(?:確認|回答|見解|confirmed|advised|stated)",
    re.IGNORECASE,
)
# Asking, when, and filing stay publishable, so a parenthesis that says one of those is not a
# citation to a reply. `へ` and `に` are here for the same reason they are excluded from the
# window above: they point at the desk.
SUPPORT_CITATION_PERMIT = re.compile(
    r"asked|filed|submitted|opened|inquiry|question|case|portal|login|sign\s*in"
    # An answer that has not arrived is the honest way to write it, in either language.
    r"|under\s+confirmation|awaiting|pending|no\s+answer"
    r"|照会|問い合わせ|起票|提出|待ち|中\b|へ|に",
    re.IGNORECASE,
)


def _git_ignored(root: Path, candidates: list[Path]) -> set[Path]:
    """Paths git is configured to ignore.

    This audit is about **published** output, so a path that can never be committed is a false
    positive by construction. SKIP_DIRS alone cannot express that: it is a list of directory names
    that has to be extended every time a new ignored directory appears, and the failure is silent in
    the wrong direction - the audit reports a finding in a file no reader will ever see, and
    `make all` stops. That happened the first time an example generated credential material into a
    gitignored directory: the ACM certificate ARN it wrote was flagged as an account ID.

    One batched `git check-ignore` call rather than one per file, and a failure to run git leaves
    every candidate in the scan. Scanning too much is the safe direction for this tool.
    """
    if not candidates:
        return set()
    try:
        result = subprocess.run(
            ["git", "check-ignore", "--stdin", "-z"],
            input="\0".join(str(p.relative_to(root)) for p in candidates),
            capture_output=True,
            text=True,
            cwd=root,
            check=False,
            # An inherited GIT_DIR outranks cwd, so under a pre-commit hook this would test
            # ignore rules against the hook's repository rather than `root`. Scrub GIT_*.
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        )
    except (OSError, ValueError):
        return set()
    # Exit 0 means at least one path matched, 1 means none did; anything else is a real error and
    # leaves the scan wide rather than narrowing it on a broken signal.
    if result.returncode not in (0, 1):
        return set()
    return {root / name for name in result.stdout.split("\0") if name}


def iter_files(root: Path):
    candidates = [
        path
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and not any(part in SKIP_DIRS for part in path.relative_to(root).parts)
        and path.suffix.lower() in SCAN_SUFFIXES
    ]
    ignored = _git_ignored(root, candidates)
    for path in candidates:
        if path not in ignored:
            yield path


def file_allowances(lines: list[str]) -> set[str]:
    """Categories a document opts out of wholesale via an audit-file-allow declaration."""
    allowed: set[str] = set()
    for line in lines[:FILE_ALLOW_SCAN_LINES]:
        match = FILE_ALLOW.search(line)
        if not match:
            continue
        for raw in match.group(1).split(","):
            category = raw.strip()
            if category in CATEGORIES:
                allowed.add(category)
            elif category:
                raise SystemExit(
                    f"audit-file-allow: unknown category {category!r} "
                    f"(allowed: {', '.join(CATEGORIES)})"
                )
    return allowed


CODE_SPAN = re.compile(r"`[^`]*`")
# A fenced block and a code span are two forms of one rule - **this is code, not prose** - and only
# one of them was implemented. A sibling repository named the shape after finding the same split in
# its own detector: the recorded rule was not missing, its scope was one step too narrow.
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def iter_lines(
    lines: Sequence[str],
) -> Iterator[tuple[int, str, bool, str, tuple[str, ...]]]:
    """Yield (number, line, in_fence, before, after) for every line the audit reads.

    A fence delimiter is not read, and neither is a fence-shaped line inside a fence: they are the
    syntax around the code, not text. A fence closes only on a line made of its own character, at
    least as long as the opener.

    `before` is the previous line and `after` the next CONTINUATION_LINES, each only while it is a
    line this function also yields. That is what stops a sentence at a code fence: the delimiter is
    not yielded, so the lines on either side of it are never each other's neighbours.
    """
    inside: list[bool | None] = []  # None marks a delimiter, which is not read
    fence_marker: str | None = None
    for line in lines:
        fence = FENCE.match(line)
        if fence_marker is None and fence:
            fence_marker = fence.group(1)
            inside.append(None)
        elif fence_marker is not None and fence:
            candidate = fence.group(1)
            if (
                candidate[0] == fence_marker[0]
                and len(candidate) >= len(fence_marker)
                and set(line.strip()) == {fence_marker[0]}
            ):
                fence_marker = None
            inside.append(None)
        else:
            inside.append(fence_marker is not None)
    for index, in_fence in enumerate(inside):
        if in_fence is None:
            continue
        before = lines[index - 1] if index and inside[index - 1] is not None else ""
        after: list[str] = []
        last = min(index + 1 + CONTINUATION_LINES, len(lines))
        for following in range(index + 1, last):
            if inside[following] is None:
                break
            after.append(lines[following])
        yield index + 1, lines[index], in_fence, before, tuple(after)


def _outside_code_spans(line: str):
    """Yield (segment, is_code) pairs so a rule can apply to prose only, once."""
    position = 0
    for match in CODE_SPAN.finditer(line):
        if match.start() > position:
            yield line[position : match.start()], False
        yield match.group(0), True
        position = match.end()
    if position < len(line):
        yield line[position:], False


def marker_categories(line: str, in_fence: bool = False) -> set[str]:
    """Categories this line *directs* to be suppressed.

    **The single definition of "is this a marker".** It was written three times - here, in the budget's
    counter, and in the inert check - and a fourth place removed markers from the raw line while the
    others detected them in the code-span-stripped one. **Widths that differ by one step produce a
    line that fails whether the marker stays or goes**, with each check correct on its own. A sibling
    repository hit exactly that and reported the fix: extract it, rather than align two copies, because
    two copies get touched one at a time.
    """
    if in_fence:
        return set()
    return {
        match.group(1)
        for segment, is_code in _outside_code_spans(line)
        if not is_code
        for match in ALLOW.finditer(segment)
    }


def strip_markers(line: str, in_fence: bool = False) -> str:
    """The line with its honoured markers removed, and nothing else.

    Paired with `marker_categories` deliberately: whatever counts as a marker is what gets removed. A
    marker shown inside a code span is an example, so it survives here - the earlier version removed
    it, which is the width mismatch this pairing prevents.
    """
    if in_fence:
        return line
    return "".join(
        segment if is_code else ALLOW.sub("", segment)
        for segment, is_code in _outside_code_spans(line)
    )


def audit_line(
    line: str,
    file_allowed: frozenset[str] = frozenset(),
    in_fence: bool = False,
    scan_sales: bool = True,
    before: str = "",
    after: Sequence[str] = (),
) -> list[tuple[str, str]]:
    """Return (category, message) findings for one line, honouring allow markers.

    `before` and `after` are the neighbouring lines of the same run of text, from `iter_lines`. Only
    the bare-`FSx` rule reads them, so that a name wrapped across a line break is judged as one name.
    Every other rule reads `line` alone.

    **A marker inside a code span or a fenced block is documentation of the syntax, not a use of it.**
    The two are one rule in two shapes - this is code, not prose - and only the code-span half was
    implemented here. A sibling repository found the identical split in its own detector, where a
    heading telling authors to add a marker went unreported because the example silenced the very line
    describing it.

    Without this,
    the line in `AGENTS.md` that tells an author to write `<!-- allow:naming -->` was itself an
    exempt line - and appending a code-span marker to any sentence silenced the detector on it,
    which is the same smuggling path as the prose form. Findings are still matched against the
    original line, so a forbidden term inside a code span is still reported.
    """
    allowed = marker_categories(line, in_fence) | set(file_allowed)
    # Sales vocabulary is a staged subset of the existing neutrality policy. Existing scoped
    # neutrality allowances on rule-definition files and verbatim citation titles therefore
    # continue to cover it; requiring a second marker would invalidate reviewed allowances.
    if "neutrality" in allowed:
        allowed.add("sales-vocabulary")
    if "all" in allowed:
        return []

    findings: list[tuple[str, str]] = []

    if "naming" not in allowed:
        for pattern, message in NAMING_RULES:
            if pattern.search(line):
                findings.append(("naming", message))
        if has_bare_fsx(line, before, after):
            findings.append(("naming", "bare 'FSx'; use 'FSx for ONTAP'"))

    if "neutrality" not in allowed:
        for pattern, message in NEUTRALITY_RULES:
            if pattern.search(line):
                findings.append(("neutrality", message))

    if "sales-vocabulary" not in allowed and not in_fence and scan_sales:
        prose = NON_PROSE.sub(lambda match: " " * len(match.group()), line)
        for pattern, message in SALES_VOCABULARY_RULES:
            if pattern.search(prose):
                findings.append(("sales-vocabulary", message))

    if "pii" not in allowed:
        for pattern, message in PII_RULES:
            if pattern.search(line):
                findings.append(("pii", message))
        for match in ACCOUNT_ID.finditer(line):
            if match.group() != PLACEHOLDER_ACCOUNT:
                findings.append(
                    ("pii", f"possible AWS account ID; use {PLACEHOLDER_ACCOUNT}")
                )
                break
        for match in RESOURCE_ID.finditer(line):
            if match.group() not in PLACEHOLDER_RESOURCE_IDS:
                findings.append(
                    (
                        "pii",
                        (
                            f"real resource identifier {match.group()!r}; "
                            "use fs-0123456789abcdef0 / FsxIdEXAMPLE"
                        ),
                    )
                )
                break

    if "support-referral" not in allowed and SUPPORT_REFERRAL.search(line):
        findings.append(
            (
                "support-referral",
                (
                    "do not tell a reader to contact vendor support; publish the mechanism, or "
                    "record the open question in .private/ until there is an answer"
                ),
            )
        )
    citation = SUPPORT_CITATION.search(line)
    if citation and SUPPORT_CITATION_PERMIT.search(citation.group(0)):
        citation = None
    if "support-attribution" not in allowed and (
        SUPPORT_ATTRIBUTION.search(line) or citation
    ):
        findings.append(
            (
                "support-attribution",
                (
                    "a vendor's support reply cannot be the published basis for a claim; cite the "
                    "public page, state your own observation, or mark it open. Recording that you "
                    "asked, and when, is fine"
                ),
            )
        )
    if "role-label" not in allowed and (
        ROLE_LABEL.match(line) or ROLE_LABEL_WITH_ROLE.match(line)
    ):
        findings.append(
            (
                "role-label",
                (
                    "role/persona-labeled callout implies a review that did not happen; "
                    "relabel to a neutral topic note (e.g. '**Security note**')"
                ),
            )
        )

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", default=str(ROOT), help="directory to audit")
    # A sibling repository can be clean on one rule while carrying a backlog on another --
    # one has 710 naming findings and zero support attributions. Without this it could not
    # gate the rule it has cleared, because the run fails on the backlog and the new rule's
    # result is invisible inside it. A gate that cannot be switched on is not a gate.
    parser.add_argument(
        "--only",
        default="",
        help=(
            f"comma-separated categories to report ({', '.join(CATEGORIES)}); "
            "default is required categories only"
        ),
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="print findings but return success (informational report; not a gate)",
    )
    args = parser.parse_args()

    only = frozenset(c.strip() for c in args.only.split(",") if c.strip())
    # An unscoped run requires every category except two sets. REPORT_ONLY_CATEGORIES holds a
    # category only while its corpus backlog is being removed; WARNING_CATEGORIES never gates. A
    # behavioral test and mutation pin that default so neither set can silently narrow `make audit`.
    active = only or (
        frozenset(CATEGORIES) - REPORT_ONLY_CATEGORIES - WARNING_CATEGORIES
    )
    unknown = only - frozenset(CATEGORIES)
    if unknown:
        # Raising beats reporting nothing: a typo in --only would otherwise make the gate
        # pass on every input, which is the failure mode this whole file exists to avoid.
        raise SystemExit(
            f"--only: unknown category {', '.join(sorted(unknown))} "
            f"(allowed: {', '.join(CATEGORIES)})"
        )

    root = Path(args.path).resolve()
    findings: list[str] = []
    warnings: list[str] = []
    style_counts = {"ai-style": 0, "ai-style-warn": 0}
    fatal_errors: list[str] = []
    scanned = 0

    for path in iter_files(root):
        scanned += 1
        rel = path.relative_to(root)
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            findings.append(f"{rel}: not valid UTF-8")
            continue
        file_allowed = frozenset(file_allowances(lines))
        frontmatter_end = 0
        if path.suffix.lower() == ".md" and lines and lines[0].strip() == "---":
            closing = next(
                (
                    index
                    for index, value in enumerate(lines[1:], start=2)
                    if value.strip() == "---"
                ),
                None,
            )
            if closing is None:
                fatal_errors.append(f"{rel}: frontmatter opens but never closes")
                continue
            frontmatter_end = closing
        prose_file = path.suffix.lower() in {".md", ".txt"}
        for lineno, line, in_fence, before, after in iter_lines(lines):
            scan_sales = prose_file and not (
                frontmatter_end and lineno <= frontmatter_end
            )
            for category, message in audit_line(
                line,
                file_allowed,
                in_fence,
                scan_sales=scan_sales,
                before=before,
                after=after,
            ):
                if category not in active:
                    continue
                findings.append(f"{rel}:{lineno}: [{category}] {message}")
        if path.suffix.lower() == ".md":
            text = "\n".join(lines)
            language = ai_style_rules.language_of(rel.as_posix(), text)
            for found in ai_style_rules.scan_markdown(text, language, rel.as_posix()):
                category = ai_style_rules.CATEGORY_FOR_LEVEL[found.level]
                marked = marker_categories(lines[found.line - 1])
                if category in file_allowed or category in marked or "all" in marked:
                    continue
                style_counts[category] += 1
                if category not in active:
                    continue
                entry = f"{rel}:{found.line}: [{category}] {found.rule} {found.message}"
                (warnings if category in WARNING_CATEGORIES else findings).append(entry)

    if fatal_errors:
        print(f"Audit could not inspect {len(fatal_errors)} file(s):", file=sys.stderr)
        for error in fatal_errors:
            print(f"  {error}", file=sys.stderr)
        return 2

    if warnings:
        print(f"Audit warnings (not a gate) ({len(warnings)} finding(s)):")
        for warning in warnings:
            print(f"  {warning}")
    if not only:
        print(
            f"audit: ai-style findings: {style_counts['ai-style']} fail-tier (gated), "
            f"{style_counts['ai-style-warn']} warning "
            "(details: make ai-style-report)"
        )

    if findings:
        label = "Audit report" if args.report else "Audit failed"
        destination = sys.stdout if args.report else sys.stderr
        print(f"{label} ({len(findings)} finding(s)):", file=destination)
        for finding in findings:
            print(f"  {finding}", file=destination)
        if args.report:
            print("public-output report (not a gate): findings require remediation")
            return 0
        return 1

    scope = f" for {', '.join(sorted(only))}" if only else ""
    print(f"audit: {scanned} file(s) clean{scope}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
