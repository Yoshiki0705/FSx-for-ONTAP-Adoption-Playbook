# Architecture diagram standards

> Extracted from `AGENTS.md` so it is not loaded on every turn. Read this when creating, editing, regenerating, or exporting a diagram.
>
> `AGENTS.md` remains authoritative on any disagreement.

Follow the same standard as sibling repositories:

- Official AWS Architecture Icons, current quarterly Asset Package only. Do **not** use draw.io's bundled `mxgraph.aws4` (2019 generation).
- Service icons 80×80 (`Arch_*_64.svg` native), resource icons 48×48 (`Res_*_48.svg`). No rescaling, no mixing.
- Labels use official service names with the `Amazon`/`AWS` prefix. No abbreviations (`ALB` → `Elastic Load Balancing`). Non-AWS elements (`NFS クライアント`, `Windows ファイルサーバー`) need no prefix.
- Arrows: single-color preset open arrow only (`endArrow=open;endFill=0;strokeColor=#232F3E`). No color-coding or dashed-line semantics.
- **Diagrams are generated from a spec, never hand-edited.** `tools/build_diagrams.py` holds the geometry and the `LABELS` table; `make diagrams` regenerates every language and theme and exports SVG + PNG, and `make diagrams-check` fails when a committed file no longer matches the spec. Both need the icon package, so neither is part of `make all`. Editing the XML directly is what `--check` exists to catch.
- Sources live in `docs/_assets/diagrams/`, exports in `docs/_assets/images/` and `docs/_assets/images/png/`. Diagrams are language-neutral; the underscore marks the directory as not-content, which is also why the validators skip it.
- Ship **both themes**: light is the default and what docs display; dark is generated from light with `Res_*_48_Dark` icon substitution and linked alongside.
- Never commit the icon asset package itself — only diagrams with icons already embedded.
- `ET.parse()` passing is not verification. **Render the PNG and look at it**, per language. If the
  client or model cannot read images, do not claim a visual inspection: run `make diagram-overlaps`
  and report the geometric checks that were actually performed.
- `@2x` exports exceed the 2000px read limit; downscale to a preview before reading.
- `make diagram-overlaps` reads the committed `.drawio` and `.svg` files, so it needs neither the
  AWS icon package nor the draw.io CLI. It runs in `make all` and CI.

## Label size — the floor is what a reader sees, not the attribute

`make diagram-fonts` enforces this, and `tools/check_diagram_fonts.py` is where the numbers live.

A label is displayed at the size it has **after** the image is scaled down to fit the column it
sits in, so a wider canvas makes every label smaller. Every diagram in this repository was
authored at `fontSize=11` on a canvas near 1200px, which reaches a reader at about 8px — below
the point where the measured figures in a notes box can be read on a laptop. Nothing reported it,
because `fontSize=11` looks unremarkable in a style string and the exported PNG is inspected at
full size.

Two floors, both required:

| Floor | Value | What it stops |
|---|---|---|
| Effective size — `fontSize × min(1, 880 / rendered width)` | **≥ 14px** | A label that is legible in the editor and not on the page |
| Source `fontSize` | **≥ 16px** | Satisfying the first floor by shrinking the canvas rather than growing the text |

880px is the reader's column on GitHub, dev.to and hatenablog. The rendered width comes from the
exported SVG when one exists, not from `pageWidth`: draw.io crops to content and adds `--border`,
so the two differ.

| Canvas width | Required `fontSize` |
|---|---|
| ≤ 880px | 16 |
| 1200px | 20 |
| 1600px | 26 |
| 2000px | 32 |

**Widening the canvas raises the floor.** The cheapest diagram to keep compliant is one whose
canvas is close to 880px, where 16 suffices.

When a compliant label no longer fits, work down this list. Shrinking the font is not on it.

1. Fold the label to two lines (the two-line maximum above still applies; never break mid-word).
2. Move the notes box out of the figure and into body prose as a table. Figure annotations are the
   densest text in any diagram here and the least suited to being an image — prose is searchable,
   translatable and reachable by a screen reader.
3. Narrow the canvas toward 880px and stack elements vertically. Height does not compete for width,
   and top-to-bottom flow is the reading order a diagram should already have.
4. Split the figure.
5. Abstract — collapse individual resources into the role they play.

## Collision gate — labels, icons, and arrows

`make diagram-overlaps` reads the committed `.drawio` and `.svg` files. It checks the geometry
conditions that `diagram-fonts` and `diagram-flow` do not read:

| Finding | What it catches |
|---|---|
| `label-overlap` | Label ink within 2 logical px of another label or icon |
| `edge-icon` | An arrow path entering an icon, beyond the terminal arrowhead |
| `edge-label` | An arrow path crossing another cell's label |
| `text-fit` | Box or note text extending outside its own rectangle |
| `border-label` | Label ink within 2 logical px of another cell's frame or box border |
| `edge-overlap` | Unrelated connector paths sharing a segment |
| `edge-crossing` | Unrelated connector paths crossing |
| `node-gap` | An icon within 16px of another icon or box (stacked plain boxes are exempt) |
| `edge-short` | A connector whose source and target are closer than 30px, so it has no visible shaft |

An edge label on its own edge is not a finding. That is draw.io's label convention and the edge
style supplies an opaque background. A service name or another cell's label under an arrow is a
finding.

Connectors that share a source or target terminal may share a short trunk. Connectors from
different terminals may not share a segment or cross. This keeps a fan-out readable without
treating a normal tree-shaped trunk as a collision.

The checker measures the non-background pixels of each embedded PNG. A label's image rectangle is
larger than its words, and a frame title is exported at the full frame width. Using the image
rectangle alone produces false positives, such as an arrow crossing an empty part of a frame title;
using only a label-to-label rectangle check misses the arrow entirely. The selftest covers every
finding category and a clean control, and runs before the scan.

Label-to-label, label-to-icon, and label-to-border checks require 2 logical pixels of clear space, so
a 1px contact at the exported size cannot become a visible 2px contact in the @2x PNG. Arrowheads
are allowed to touch an icon at their terminal; the edge checks use a small inset for that reason.

An ad-hoc script that prints collisions but exits 0 is not a gate. A check that runs outside
`make all` and CI is not a gate either. If a script is used while authoring, its result must be
promoted into a tracked check before the change is called complete.

## Layout rules adopted from external guidance

The checks above are necessary but not sufficient. The following public guidance is applied when a
diagram is created or rearranged:

| Source | Rule applied here |
|---|---|
| [AWS Builder Center: How to Design Better AWS Architecture Diagrams](https://builder.aws.com/content/3DttzYU07FWj09CqNczGbfSnYF4/how-to-design-better-aws-architecture-diagrams) | Define the audience and scope before drawing. Separate ingestion, processing, persistence, and failure paths into layers. Prefer a top-to-bottom flow and use dashed boundaries instead of adding decorative colour. |
| [awslabs/diagram-as-code の設計指針](https://github.com/awslabs/diagram-as-code) | Keep the resource hierarchy Canvas → AWS Cloud → Region → VPC → Subnet → Instance. Put external users at the top and internal resources below, group by function or security boundary, and use consistent names. |
| [draw.io connector updates](https://www.drawio.com/blog/connector-updates/) and [waypoint shape](https://www.drawio.com/docs/manual/shapes/waypoint-shape/) | Route connectors around shapes, not through them. Use waypoints and separate corridors for fan-out instead of stacking connectors on one path. Move connector labels away from shape perimeters. |
| [C4 model notation](https://c4model.com/diagrams/notation) | Give each diagram a title and a key, use unidirectional labelled relationships, and name the protocol or technology on each relationship. Keep colour meanings consistent. |

Three public draw.io skills add rules that a geometry gate can check or that a reviewer applies:

| Source | Rule applied here |
|---|---|
| [oharu121/skills, aws-architecture-diagram layout guidelines](https://github.com/oharu121/skills) | Keep a diagram to 15-20 icons. Space icons 80-120px apart horizontally and 60-80px vertically, with 30px of padding inside a group. Do not leave or enter an icon from its bottom edge. Route between rows through a gutter. Put an edge label on a straight segment that crosses nothing. Place managed services outside the VPC. |
| [thomast1906/drawio-mcp-diagramming, layout anti-patterns](https://github.com/thomast1906/drawio-mcp-diagramming) | Give sibling edges distinct labels and offset each label through its `mxGeometry` x/y. Draw one `mxCell` per line. Run a pre-flight checklist before export. |
| [Agents365-ai/drawio-skill, troubleshooting](https://github.com/Agents365-ai/drawio-skill) | The last segment before a target is at least 20px. Use 200-350px spacing for complex diagrams. Do not let a vision check be the only gate for edge geometry; read the SVG paths. |

`node-gap` and `edge-short` check the first and third of these from the `.drawio` source. A box that
touches an icon (0px gap) and a connector between them with no shaft passed every earlier check,
because the gate measured labels and edge paths but never icon-to-box contact, and it skipped paths
shorter than 20px. When boxes and icons are too close, shorten the long arrows elsewhere in the
lane and move the shapes together; do not shrink an icon or a label.

Pre-flight before export: icons at least 16px from neighbours, every connector at least 30px end to
end, one label per edge, no label on a border, and `make diagram-overlaps` exits 0.

For this repository, those rules become four concrete constraints:

1. A label does not sit on a frame or box border, even when the arrow itself must cross that border.
2. A connector label is not duplicated in an adjacent box. One label carries the meaning.
3. A fan-out uses separate corridors or a short shared trunk from one terminal. Arrows from
   different terminals do not share a segment or cross.
4. A figure that needs more than two lines of text per element is split or moved into the prose
   table. More detail belongs in a second diagram, not in a smaller font.

Colour, contrast, and effects (gradients, shadows, emoji) are covered in [`visual-design.md`](visual-design.md) (日本語).

Standard shared with sibling repositories:
`~/.kiro/steering/global-document-readability.md`, derived from
[こんなアーキテクチャ図は嫌だ (JAWS SONIC 2026)](https://speakerdeck.com/naospon/15-of-anti-pattern-in-aws-architecture-diagrams).

## Measurement charts (bar, stacked bar, line)

Architecture diagrams show structure. A table of measured numbers is drawn as a chart when a reader should see the shape first (which bar is longer, where a line stops, what a series does as queue depth grows). The table stays: **a chart never carries a fact the table does not.**

| Rule | Why |
|---|---|
| Generated from `docs/_assets/charts/<id>.json` by `tools/build_charts.py`, never drawn by hand | The numbers live in one place, so the chart and the table cannot drift |
| Each spec lists `docs`: every plotted value text must appear in each listed document, and `make charts-check` (in `make all`) fails otherwise | A chart that disagrees with its table is worse than no chart |
| Bars start at zero. A log axis only when the spec sets `log`, and the axis title then says so | Bar length encodes the value |
| Every bar and point carries its value as text; lines also differ by marker shape; the legend keeps the order of the bars | Colour is never the only carrier |
| Title states the finding, the unit line states what and how many runs, the caption states the environment or the caveat | A figure is read without the text |
| Light, dark, Japanese and English ship together under `docs/_assets/images/charts/` (SVG for the repository, `@2x.png` for blogs) | Same as diagrams. The directory is not `images/*.svg`, which the diagram gates glob |
| Chart types: `hbar` (conditions compared), `stack` (a total split into parts), `line` (a value as a condition changes) | Pie charts and dual axes are not offered |

`make charts` regenerates every file and exports PNG with headless Chrome (an authoring step, like the draw.io export). **Render the PNG and look at it**: a passing `--check` proves the data matches, not that the labels do not collide.
