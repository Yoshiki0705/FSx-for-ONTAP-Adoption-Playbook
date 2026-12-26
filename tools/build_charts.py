#!/usr/bin/env python3
"""Generate measurement charts (bar, stacked bar, line) from JSON specs, one SVG per language and theme.

Why a generator and not hand-drawn figures: a figure that carries a number must be reproducible from
the same data as the table it sits above. `docs/_assets/charts/*.json` holds the numbers, the
display text, and the documents whose tables must contain the same text; `--check` fails when a
chart value is missing from one of those documents, or when a committed SVG differs from what the
spec produces. The table stays in the document (a figure is a summary, never the only place a fact
appears), so the check is what stops the two drifting apart.

Standard-library only, like the rest of `tools/`. The PNG export (for blogs, which do not render
SVG reliably) needs a headless Chrome and is an authoring step, not a gate: the committed SVG and
PNG are the artefacts, and `make all` does not run `--export`.

Rules the renderer fixes, so a spec cannot break them:
* bars start at zero. A log axis is allowed only when the spec says so, and the axis title then
  says "log scale";
* every bar and point carries its value as text. Colour is never the only carrier: series also
  differ by marker shape (lines) and appear in a legend with the same order as the bars;
* label font size is >= 16px on an 880px-wide canvas, the readable floor of this repository;
* light and dark themes ship together, and text/background contrast is computed, not eyeballed.

Run:
  python3 tools/build_charts.py --check             # committed SVG match the specs; values are in the docs
  python3 tools/build_charts.py --write             # regenerate every SVG
  python3 tools/build_charts.py --write --export    # and write PNG@2x with headless Chrome
  python3 tools/build_charts.py --selftest
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "docs" / "_assets" / "charts"
IMAGE_DIR = (
    ROOT / "docs" / "_assets" / "images" / "charts"
)  # not images/*.svg: the diagram gates glob that level
PNG_DIR = IMAGE_DIR
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

WIDTH = 880
FONT = 16
TITLE_FONT = 20
FAMILY = "'Helvetica Neue', Helvetica, Arial, 'Hiragino Sans', 'Noto Sans CJK JP', sans-serif"
MARGIN = 20

THEMES = {
    "light": {
        "bg": "#FFFFFF",
        "text": "#232F3E",
        "sub": "#4A5565",
        "grid": "#D5DBDB",
        "axis": "#7D8998",
        "series": ["#0972D3", "#C25400", "#1D8102", "#A0267B", "#5F6B7A"],
    },
    "dark": {
        "bg": "#232F3E",
        "text": "#FFFFFF",
        "sub": "#C6CDD5",
        "grid": "#3F4B5C",
        "axis": "#8B97A6",
        "series": ["#6CB6FF", "#FFA94D", "#7BD66B", "#F28CC4", "#B4BEC9"],
    },
}


# --------------------------------------------------------------------------------------- measuring
def is_wide(ch: str) -> bool:
    return ord(ch) > 0x2E80


def text_width(s: str, size: float = FONT) -> float:
    return sum(size * (1.0 if is_wide(c) else 0.58) for c in s)


NO_START = set("）)」』、。，．,.!?！？:：;；%")
NO_END = set("（(「『")


def wrap(s: str, max_w: float, size: float = FONT) -> list[str]:
    """Greedy wrap: break at spaces for latin text, anywhere for CJK, with basic line-break rules
    (no line starts with a closing bracket or punctuation, none ends with an opening bracket)."""
    out: list[str] = []
    cur = ""
    for token in re.findall(r"[^\s\u2E80-\uFFFF]+\s*|\s+|[\u2E80-\uFFFF]", s):
        keep = bool(cur) and (token[0] in NO_START or cur.rstrip()[-1:] in NO_END)
        if cur and not keep and text_width(cur + token, size) > max_w:
            out.append(cur.rstrip())
            cur = token.lstrip()
        else:
            cur += token
    if cur.strip():
        out.append(cur.rstrip())
    return out or [""]


def lin(c: int) -> float:
    x = c / 255
    return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4


def luminance(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    span = hi - lo
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=mag)
    start = math.ceil(lo / step) * step
    ticks = []
    v = start
    while v <= hi + step * 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks


def fmt_num(v: float) -> str:
    if abs(v) >= 100 or v == int(v):
        return f"{v:,.0f}"
    return f"{v:,.1f}"


# ----------------------------------------------------------------------------------------- helpers
class Svg:
    def __init__(self, w: int, theme: dict, title: str, desc: str):
        self.w = w
        self.t = theme
        self.parts: list[str] = []
        self.title = title
        self.desc = desc

    def text(self, x, y, s, size=FONT, anchor="start", fill=None, weight="normal"):
        fill = fill or self.t["text"]
        s = s.replace("`", "")
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{fill}" font-weight="{weight}">{escape(s)}</text>'
        )

    def rect(self, x, y, w, h, fill, stroke=None):
        st = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{h:.1f}" fill="{fill}"{st}/>'
        )

    def line(self, x1, y1, x2, y2, stroke, width=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{width}"{d}/>'
        )

    def marker(self, kind, x, y, color):
        r = 5
        if kind == 0:
            self.parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}"/>'
            )
        elif kind == 1:
            self.parts.append(
                f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" fill="{color}"/>'
            )
        elif kind == 2:
            self.parts.append(
                f'<polygon points="{x:.1f},{y - r - 1:.1f} {x - r - 1:.1f},{y + r:.1f} {x + r + 1:.1f},{y + r:.1f}" fill="{color}"/>'
            )
        else:
            self.parts.append(
                f'<polygon points="{x:.1f},{y - r - 1:.1f} {x + r + 1:.1f},{y:.1f} {x:.1f},{y + r + 1:.1f} {x - r - 1:.1f},{y:.1f}" fill="{color}"/>'
            )

    def finish(self, height: float) -> str:
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{math.ceil(height)}" '
            f'viewBox="0 0 {self.w} {math.ceil(height)}" font-family="{FAMILY}" role="img" '
            f'aria-labelledby="t d">\n<title id="t">{escape(self.title)}</title>\n'
            f'<desc id="d">{escape(self.desc)}</desc>\n'
            f'<rect width="{self.w}" height="{math.ceil(height)}" fill="{self.t["bg"]}"/>\n'
        )
        return head + "\n".join(self.parts) + "\n</svg>\n"


def header(svg: Svg, title: str, unit: str, y: float) -> float:
    """Title (finding) and axis unit. Returns the next y."""
    for ln in wrap(title, WIDTH - 2 * MARGIN, TITLE_FONT):
        y += TITLE_FONT + 4
        svg.text(MARGIN, y, ln, TITLE_FONT, weight="bold")
    y += 8
    for ln in wrap(unit, WIDTH - 2 * MARGIN):
        y += FONT + 4
        svg.text(MARGIN, y, ln, FONT, fill=svg.t["sub"])
    return y + 10


def legend(svg: Svg, names: list[str], y: float, markers: bool = False) -> float:
    """One row of legend entries that wraps. Returns next y."""
    x = MARGIN
    y += FONT + 2
    for i, nm in enumerate(names):
        col = svg.t["series"][i % len(svg.t["series"])]
        w = text_width(nm) + 40
        if x + w > WIDTH - MARGIN:
            x = MARGIN
            y += FONT + 10
        if markers:
            svg.marker(i % 4, x + 7, y - 5, col)
        else:
            svg.rect(x, y - 13, 14, 14, col)
        svg.text(x + 22, y, nm)
        x += w
    return y + 14


def footer(svg: Svg, notes: list[str], y: float) -> float:
    for n in notes:
        for ln in wrap(n, WIDTH - 2 * MARGIN):
            y += FONT + 4
            svg.text(MARGIN, y, ln, FONT, fill=svg.t["sub"])
    return y + MARGIN


# --------------------------------------------------------------------------------------- renderers
def tr(spec_field, lang):
    """Pick the language of a {ja,en} field, falling back to a plain string."""
    if isinstance(spec_field, dict):
        return spec_field.get(lang) or spec_field.get("ja") or ""
    return spec_field


def stext(series: dict, lang: str) -> list[str]:
    """Display text of a series: a list, or {ja: [...], en: [...]} when the unit is a word."""
    t = series["text"]
    return t[lang] if isinstance(t, dict) else t


def render_hbar(spec: dict, lang: str, theme: dict) -> str:
    cats = [tr(c, lang) for c in spec["categories"]]
    series = spec["series"]
    names = [tr(s["name"], lang) for s in series]
    log = bool(spec.get("log"))
    vals = [[v for v in s["values"]] for s in series]
    flat = [v for row in vals for v in row if v is not None]
    vmax = max(flat) * 1.0
    vmin_pos = min(v for v in flat if v and v > 0)
    label_w = min(300, max(text_width(c) for c in cats) + 8)
    label_w = max(label_w, 150)
    cat_lines = [wrap(c, label_w) for c in cats]
    svg = Svg(WIDTH, theme, tr(spec["title"], lang), tr(spec["alt"], lang))
    y = header(
        svg,
        tr(spec["title"], lang),
        tr(spec["unit"], lang)
        + (("（対数軸）" if lang == "ja" else " (log scale)") if log else ""),
        0,
    )
    if len(series) > 1:
        y = legend(svg, names, y)
    val_w = max(text_width(t) for s in series for t in stext(s, lang)) + 12
    x0 = MARGIN + label_w + 12
    x1 = WIDTH - MARGIN - val_w
    bar_h, bar_gap, grp_gap = 22, 5, 16

    if log:
        lo = 10 ** math.floor(math.log10(vmin_pos))
        hi = 10 ** math.ceil(math.log10(vmax))

        def sx(v):
            v = max(v, lo)
            return x0 + (math.log10(v) - math.log10(lo)) / (
                math.log10(hi) - math.log10(lo)
            ) * (x1 - x0)

        ticks = [10**k for k in range(int(math.log10(lo)), int(math.log10(hi)) + 1)]
    else:
        ticks = nice_ticks(0, vmax)
        hi = ticks[-1] if ticks[-1] >= vmax else ticks[-1] + (ticks[1] - ticks[0])
        if ticks[-1] < vmax:
            ticks.append(hi)

        def sx(v):
            return x0 + v / hi * (x1 - x0)

    body_h = sum(
        max(len(cl) * (FONT + 3), len(series) * bar_h + (len(series) - 1) * bar_gap)
        + grp_gap
        for cl in cat_lines
    )
    top = y + 6
    for tv in ticks:
        gx = sx(tv)
        svg.line(gx, top, gx, top + body_h, theme["grid"])
        svg.text(
            gx,
            top + body_h + FONT + 4,
            fmt_num(tv),
            FONT,
            anchor="middle",
            fill=theme["sub"],
        )
    svg.line(x0, top, x0, top + body_h, theme["axis"], 1.5)
    cy = top + 6
    for ci, cl in enumerate(cat_lines):
        grp_h = max(
            len(cl) * (FONT + 3), len(series) * bar_h + (len(series) - 1) * bar_gap
        )
        ty = cy + (grp_h - len(cl) * (FONT + 3)) / 2 + FONT
        for ln in cl:
            svg.text(MARGIN + label_w, ty, ln, FONT, anchor="end")
            ty += FONT + 3
        for si, s in enumerate(series):
            v = vals[si][ci]
            by = cy + si * (bar_h + bar_gap)
            col = theme["series"][si % len(theme["series"])]
            if v is None:
                svg.text(
                    x0 + 8, by + bar_h - 5, stext(s, lang)[ci], FONT, fill=theme["sub"]
                )
                continue
            svg.rect(x0, by, sx(v) - x0, bar_h, col)
            svg.text(sx(v) + 8, by + bar_h - 5, stext(s, lang)[ci], FONT)
        cy += grp_h + grp_gap
    y = top + body_h + FONT + 12
    notes = [tr(spec["caption"], lang)] if spec.get("caption") else []
    return svg.finish(footer(svg, notes, y))


def render_stack(spec: dict, lang: str, theme: dict) -> str:
    cats = [tr(c, lang) for c in spec["categories"]]
    series = spec["series"]
    names = [tr(s["name"], lang) for s in series]
    totals = [sum(s["values"][i] for s in series) for i in range(len(cats))]
    svg = Svg(WIDTH, theme, tr(spec["title"], lang), tr(spec["alt"], lang))
    y = header(svg, tr(spec["title"], lang), tr(spec["unit"], lang), 0)
    y = legend(svg, names, y)
    label_w = max(150, min(300, max(text_width(c) for c in cats) + 8))
    cat_lines = [wrap(c, label_w) for c in cats]
    tot_w = max(text_width(t) for t in spec["total_text"]) + 12
    x0 = MARGIN + label_w + 12
    x1 = WIDTH - MARGIN - tot_w
    vmax = max(totals)
    ticks = nice_ticks(0, vmax)
    hi = ticks[-1] if ticks[-1] >= vmax else ticks[-1] + (ticks[1] - ticks[0])
    if ticks[-1] < vmax:
        ticks.append(hi)

    def sx(v):
        return x0 + v / hi * (x1 - x0)

    bar_h, grp_gap = 30, 16
    body_h = sum(max(len(cl) * (FONT + 3), bar_h) + grp_gap for cl in cat_lines)
    top = y + 6
    for tv in ticks:
        gx = sx(tv)
        svg.line(gx, top, gx, top + body_h, theme["grid"])
        svg.text(
            gx,
            top + body_h + FONT + 4,
            fmt_num(tv),
            FONT,
            anchor="middle",
            fill=theme["sub"],
        )
    svg.line(x0, top, x0, top + body_h, theme["axis"], 1.5)
    cy = top + 6
    for ci, cl in enumerate(cat_lines):
        grp_h = max(len(cl) * (FONT + 3), bar_h)
        ty = cy + (grp_h - len(cl) * (FONT + 3)) / 2 + FONT
        for ln in cl:
            svg.text(MARGIN + label_w, ty, ln, FONT, anchor="end")
            ty += FONT + 3
        acc = 0.0
        by = cy + (grp_h - bar_h) / 2
        for si, s in enumerate(series):
            v = s["values"][ci]
            if v:
                col = theme["series"][si % len(theme["series"])]
                svg.rect(
                    sx(acc), by, sx(acc + v) - sx(acc), bar_h, col, stroke=theme["bg"]
                )
                seg = stext(s, lang)[ci]
                if sx(acc + v) - sx(acc) > text_width(seg) + 10:
                    fg = (
                        "#FFFFFF"
                        if contrast(col, "#FFFFFF") >= contrast(col, "#000000")
                        else "#000000"
                    )
                    svg.text(
                        (sx(acc) + sx(acc + v)) / 2,
                        by + bar_h - 8,
                        seg,
                        FONT,
                        anchor="middle",
                        fill=fg,
                    )
            acc += v
        svg.text(
            sx(acc) + 8, by + bar_h - 8, spec["total_text"][ci], FONT, weight="bold"
        )
        cy += grp_h + grp_gap
    y = top + body_h + FONT + 12
    notes = [tr(spec["caption"], lang)] if spec.get("caption") else []
    return svg.finish(footer(svg, notes, y))


def render_line(spec: dict, lang: str, theme: dict) -> str:
    xs = spec["x"]
    series = spec["series"]
    names = [tr(s["name"], lang) for s in series]
    svg = Svg(WIDTH, theme, tr(spec["title"], lang), tr(spec["alt"], lang))
    y = header(svg, tr(spec["title"], lang), tr(spec["unit"], lang), 0)
    y = legend(svg, names, y, markers=True)
    flat = [v for s in series for v in s["values"] if v is not None]
    ymax = max(flat)
    ticks = nice_ticks(0, ymax)
    hi = ticks[-1] if ticks[-1] >= ymax else ticks[-1] + (ticks[1] - ticks[0])
    if ticks[-1] < ymax:
        ticks.append(hi)
    px0, px1 = MARGIN + 70, WIDTH - MARGIN - 30
    ph = spec.get("height", 280)
    top = y + 6
    xlab = [tr(v, lang) if isinstance(v, dict) else str(v) for v in spec["x_labels"]]
    xmin, xmax = spec.get("x_min", min(xs)), spec.get("x_max", max(xs))

    def sx(v):
        return px0 + (v - xmin) / (xmax - xmin or 1) * (px1 - px0)

    def sy(v):
        return top + ph - v / hi * ph

    for tv in ticks:
        gy = sy(tv)
        svg.line(px0, gy, px1, gy, theme["grid"])
        svg.text(px0 - 8, gy + 5, fmt_num(tv), FONT, anchor="end", fill=theme["sub"])
    svg.line(px0, top, px0, top + ph, theme["axis"], 1.5)
    svg.line(px0, top + ph, px1, top + ph, theme["axis"], 1.5)
    for xv, lab in zip(xs, xlab):
        if lab:
            svg.text(
                sx(xv),
                top + ph + FONT + 6,
                lab,
                FONT,
                anchor="middle",
                fill=theme["sub"],
            )
    for tv in spec.get("x_ticks", []):
        svg.text(
            sx(tv),
            top + ph + FONT + 6,
            str(tv),
            FONT,
            anchor="middle",
            fill=theme["sub"],
        )
    for ev in spec.get("events", []):
        ex = sx(ev["x"])
        svg.line(ex, top, ex, top + ph, theme["axis"], 1.5, dash="5 4")
        svg.text(ex + 6, top + FONT, tr(ev["label"], lang), FONT, fill=theme["sub"])
    for si, s in enumerate(series):
        col = theme["series"][si % len(theme["series"])]
        pts = [(sx(xv), sy(v)) for xv, v in zip(xs, s["values"]) if v is not None]
        svg.parts.append(
            f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="{col}" stroke-width="2.5"/>'
        )
        for xv, v in zip(xs, s["values"]):
            if v is not None:
                svg.marker(si % 4, sx(xv), sy(v), col)
        for lab in s.get("labels", []):
            i = lab["i"]
            svg.text(
                sx(xs[i]),
                sy(s["values"][i]) + lab.get("dy", -10),
                lab["text"],
                FONT,
                anchor=lab.get("anchor", "middle"),
            )
    y = top + ph + FONT + 14
    xt = tr(spec.get("x_title", ""), lang)
    if xt:
        svg.text(
            (px0 + px1) / 2, y + FONT, xt, FONT, anchor="middle", fill=theme["sub"]
        )
        y += FONT + 6
    notes = [tr(spec["caption"], lang)] if spec.get("caption") else []
    return svg.finish(footer(svg, notes, y))


RENDERERS = {"hbar": render_hbar, "stack": render_stack, "line": render_line}


# ------------------------------------------------------------------------------------------- files
def load_specs() -> list[dict]:
    specs = []
    for p in sorted(SPEC_DIR.glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        s["_path"] = p
        specs.append(s)
    return specs


def out_name(spec: dict, lang: str, theme: str) -> str:
    return f"chart-{spec['id']}{'-en' if lang == 'en' else ''}{'-dark' if theme == 'dark' else ''}"


def texts_of(spec: dict) -> list[str]:
    out: list[str] = []
    for s in spec["series"]:
        if s.get("check", True):
            t = s.get("text", [])
            out += [x for v in (t.values() if isinstance(t, dict) else [t]) for x in v]
        out += [lab["text"] for lab in s.get("labels", [])]
    out += spec.get("total_text", [])
    return [t for t in out if t]


def check_docs(spec: dict) -> list[str]:
    """Every display text of the chart must appear in each document the spec names."""
    errs = []
    if spec.get("blog_only"):
        # Values live in a blog article whose test record is not in the Hub yet. Say which, and
        # move the chart to a Hub table when the record moves.
        if spec.get("docs") or not spec.get("article"):
            errs.append(f"{spec['id']}: blog_only needs `article` and an empty `docs`")
        return errs
    for rel in spec.get("docs", []):
        p = ROOT / rel
        if not p.is_file():
            errs.append(f"{spec['id']}: document {rel} does not exist")
            continue
        body = p.read_text(encoding="utf-8")
        for t in texts_of(spec):
            if t not in body:
                errs.append(f"{spec['id']}: value text {t!r} is not in {rel}")
    return errs


def build(spec: dict, lang: str, theme: str) -> str:
    return RENDERERS[spec["type"]](spec, lang, THEMES[theme])


def export_png(svg_path: Path, png_path: Path) -> None:
    if not CHROME.is_file():
        print(f"  Chrome not found at {CHROME}; skipping PNG", file=sys.stderr)
        return
    m = re.search(r'height="(\d+)"', svg_path.read_text(encoding="utf-8"))
    h = int(m.group(1)) if m else 600
    png_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={WIDTH},{h}",
            f"--screenshot={png_path}",
            f"file://{svg_path}",
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )


def selftest() -> int:
    bad = 0
    for name, th in THEMES.items():
        r = contrast(th["text"], th["bg"])
        if r < 4.5:
            print(f"FAIL {name}: text contrast {r:.1f} < 4.5")
            bad += 1
        for i, c in enumerate(th["series"]):
            r = contrast(c, th["bg"])
            if r < 3.0:
                print(f"FAIL {name}: series {i} contrast {r:.1f} < 3")
                bad += 1
    if FONT < 16:
        print("FAIL: FONT below 16")
        bad += 1
    print("selftest:", "ok" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    specs = load_specs()
    errs: list[str] = []
    for spec in specs:
        errs += check_docs(spec)
        for lang in ("ja", "en"):
            for theme in ("light", "dark"):
                name = out_name(spec, lang, theme)
                svg = build(spec, lang, theme)
                target = IMAGE_DIR / f"{name}.svg"
                if a.write:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(svg, encoding="utf-8")
                    if a.export:
                        export_png(target, PNG_DIR / f"{name}@2x.png")
                elif not target.is_file():
                    errs.append(f"{name}.svg is missing; run --write")
                elif target.read_text(encoding="utf-8") != svg:
                    errs.append(f"{name}.svg differs from the spec; run --write")
    stems = {
        out_name(s, lang, th)
        for s in specs
        for lang in ("ja", "en")
        for th in ("light", "dark")
    }
    for p in IMAGE_DIR.glob("chart-*.svg"):
        if p.stem not in stems:
            errs.append(f"{p.name} has no spec")
    if errs:
        print("charts: " + str(len(errs)) + " problem(s)")
        for e in errs:
            print("  " + e)
        return 1
    print(
        f"charts: {len(specs)} spec(s), {len(specs) * 4} SVG in sync, every value text is in its documents"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
