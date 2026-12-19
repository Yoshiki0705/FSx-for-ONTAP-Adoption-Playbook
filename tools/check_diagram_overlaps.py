#!/usr/bin/env python3
"""Detect text and icon collisions in the committed diagram exports.

The other diagram gates read style and direction. This one reads the geometry a reader sees:

* label ink within 2 logical pixels of another label, an icon, or another cell's border
* an edge path through an icon or another cell's label
* box/note text that no longer fits inside its own rectangle
* unrelated connector paths sharing a segment or crossing

It reads only committed .drawio and .svg files, so `make all` needs neither the icon package nor
the draw.io CLI. Label images are larger than the words inside them, and frame titles are exported
at the full width of their frame. The checker therefore measures the non-background pixels of the
embedded PNG rather than trusting the image rectangle. That distinction matters: a frame title's
full-width rectangle is crossed by many arrows that never touch the words.

An edge label sitting on its own edge is not a finding. That is a deliberate draw.io convention,
and the edge style gives the label an opaque background. A service name or another cell's label
under an arrow is a finding.

Exit status is 0 when no collision is found and 1 otherwise. `--selftest` runs synthetic fixtures
that exercise each finding and a clean control.
"""

from __future__ import annotations

import argparse
import base64
import itertools
import re
import struct
import sys
import tempfile
import zlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from xml.etree import ElementTree as ET

SVG_NS = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}"
TOLERANCE = 0.5
CLEARANCE = 2.0
NODE_GAP = 16.0
EDGE_MIN = 30.0


# --- PNG ink bounds ---------------------------------------------------------------------------


def _png_pixels(data: bytes):
    """Decode an 8-bit non-interlaced PNG into rows and a pixel accessor."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    idat = b""
    width = height = bit = color_type = None
    trns = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        kind = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if interlace != 0:
                return None
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"tRNS":
            trns = chunk
        elif kind == b"IEND":
            break
    if width is None or bit != 8:
        return None
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if not channels:
        return None
    raw = zlib.decompress(idat)
    stride = width * channels
    rows: list[bytearray] = []
    previous = bytearray(stride)
    offset = 0
    for _y in range(height):
        filter_type = raw[offset]
        offset += 1
        scan = bytearray(raw[offset : offset + stride])
        offset += stride
        for x in range(stride):
            left = scan[x - channels] if x >= channels else 0
            above = previous[x]
            upper_left = previous[x - channels] if x >= channels else 0
            if filter_type == 1:
                scan[x] = (scan[x] + left) & 255
            elif filter_type == 2:
                scan[x] = (scan[x] + above) & 255
            elif filter_type == 3:
                scan[x] = (scan[x] + ((left + above) // 2)) & 255
            elif filter_type == 4:
                p = left + above - upper_left
                pa, pb, pc = abs(p - left), abs(p - above), abs(p - upper_left)
                predictor = (
                    left
                    if pa <= pb and pa <= pc
                    else (above if pb <= pc else upper_left)
                )
                scan[x] = (scan[x] + predictor) & 255
            elif filter_type != 0:
                return None
        rows.append(scan)
        previous = scan

    def rgba(row: bytearray, x: int) -> tuple[int, int, int, int]:
        i = x * channels
        if color_type == 6:
            return row[i], row[i + 1], row[i + 2], row[i + 3]
        if color_type == 4:
            gray = row[i]
            return gray, gray, gray, row[i + 1]
        if color_type == 2:
            return row[i], row[i + 1], row[i + 2], 255
        if color_type == 0:
            gray = row[i]
            return gray, gray, gray, 255
        index = row[i]
        if trns is not None and index < len(trns):
            return 0, 0, 0, trns[index]
        return 0, 0, 0, 255

    return width, height, rows, rgba


@cache
def _ink_bbox(href: str) -> tuple[float, float, float, float, int, int] | None:
    """Return the non-background pixel bounds of an embedded PNG label."""
    if "image/png" not in href:
        return None
    try:
        data = base64.b64decode(href.split(",", 1)[1])
    except (ValueError, IndexError):
        return None
    decoded = _png_pixels(data)
    if not decoded:
        return None
    width, height, rows, rgba = decoded
    corners = [
        rgba(rows[0], 0),
        rgba(rows[0], width - 1),
        rgba(rows[-1], 0),
        rgba(rows[-1], width - 1),
    ]
    opaque = all(pixel[3] > 250 for pixel in corners)
    background = corners[0]
    min_x, min_y, max_x, max_y = width, height, -1, -1
    for y, row in enumerate(rows):
        for x in range(width):
            red, green, blue, alpha = rgba(row, x)
            if opaque:
                hit = (
                    max(
                        abs(red - background[0]),
                        abs(green - background[1]),
                        abs(blue - background[2]),
                    )
                    > 28
                )
            else:
                hit = alpha > 16
            if hit:
                min_x, min_y = min(min_x, x), min(min_y, y)
                max_x, max_y = max(max_x, x), max(max_y, y)
    if max_x < 0:
        return None
    return min_x, min_y, max_x + 1, max_y + 1, width, height


# --- SVG geometry ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def inset(self, amount: float) -> Box:
        return Box(
            self.x + amount,
            self.y + amount,
            self.w - 2 * amount,
            self.h - 2 * amount,
        )

    def expanded(self, amount: float) -> Box:
        return Box(
            self.x - amount,
            self.y - amount,
            self.w + 2 * amount,
            self.h + 2 * amount,
        )

    def intersects(self, other: Box) -> bool:
        return not (
            self.right <= other.x
            or other.right <= self.x
            or self.bottom <= other.y
            or other.bottom <= self.y
        )


@dataclass
class Item:
    kind: str  # "label" or "icon"
    cell: str
    box: Box
    href: str = ""
    symbol_view: tuple[float, float] | None = None

    def ink_box(self) -> Box:
        """The visible bounds of a label, not its full exported image rectangle."""
        info = _ink_bbox(self.href)
        if not info:
            return self.box
        x0, y0, x1, y1, pixel_w, pixel_h = info
        if self.symbol_view:
            view_w, view_h = self.symbol_view
            scale_x = self.box.w / view_w
            scale_y = self.box.h / view_h
            return Box(
                self.box.x + x0 * view_w / pixel_w * scale_x,
                self.box.y + y0 * view_h / pixel_h * scale_y,
                (x1 - x0) * view_w / pixel_w * scale_x,
                (y1 - y0) * view_h / pixel_h * scale_y,
            )
        return Box(
            self.box.x + x0 * self.box.w / pixel_w,
            self.box.y + y0 * self.box.h / pixel_h,
            (x1 - x0) * self.box.w / pixel_w,
            (y1 - y0) * self.box.h / pixel_h,
        )


@dataclass(frozen=True)
class DrawioMeta:
    edges: set[str]
    vertex_styles: dict[str, str]
    endpoints: dict[str, tuple[str, str]]
    geometry: dict[str, Box]


@dataclass(frozen=True)
class Finding:
    path: Path
    category: str
    first: str
    second: str
    detail: str

    def __str__(self) -> str:
        return f"{self.path}: [{self.category}] {self.first} / {self.second}: {self.detail}"


def _cell_id(element: ET.Element, parents: dict[ET.Element, ET.Element]) -> str:
    current = element
    while current in parents:
        current = parents[current]
        if current.get("data-cell-id"):
            return current.get("data-cell-id", "")
    return ""


def _drawio_meta(path: Path) -> DrawioMeta:
    root = ET.parse(path).getroot()
    edges: set[str] = set()
    endpoints: dict[str, tuple[str, str]] = {}
    styles: dict[str, str] = {}
    geometry: dict[str, Box] = {}
    for cell in root.iter("mxCell"):
        cell_id = cell.get("id", "")
        geo = cell.find("mxGeometry")
        if cell.get("vertex") == "1" and geo is not None and geo.get("width"):
            geometry[cell_id] = Box(
                float(geo.get("x", 0)),
                float(geo.get("y", 0)),
                float(geo.get("width", 0)),
                float(geo.get("height", 0)),
            )
        if cell.get("edge") == "1":
            edges.add(cell_id)
            endpoints[cell_id] = (cell.get("source", ""), cell.get("target", ""))
        if cell.get("vertex") == "1":
            styles[cell_id] = cell.get("style", "")
    return DrawioMeta(edges, styles, endpoints, geometry)


def _svg_items(root: ET.Element) -> list[Item]:
    parents = {child: parent for parent in root.iter() for child in parent}
    symbols: dict[str, tuple[str, str, float, float]] = {}
    for symbol in root.iter(f"{SVG_NS}symbol"):
        image = next(symbol.iter(f"{SVG_NS}image"), None)
        href = "" if image is None else image.get(f"{XLINK}href", "")
        kind = "label" if "image/png" in href else "icon"
        view = symbol.get("viewBox", "0 0 0 0").split()
        symbols[symbol.get("id", "")] = (kind, href, float(view[2]), float(view[3]))
    items: list[Item] = []
    for element in root.iter():
        symbol_view = None
        if element.tag == f"{SVG_NS}image":
            if element.get("x") is None:
                continue
            href = element.get(f"{XLINK}href", "")
            kind = "label" if "image/png" in href else "icon"
        elif element.tag == f"{SVG_NS}use":
            href = element.get("href") or element.get(f"{XLINK}href", "")
            href = href.removeprefix("#")
            symbol = symbols.get(href)
            if not symbol:
                continue
            kind, href, view_w, view_h = symbol
            symbol_view = (view_w, view_h)
        else:
            continue
        box = Box(
            float(element.get("x", 0)),
            float(element.get("y", 0)),
            float(element.get("width", 0)),
            float(element.get("height", 0)),
        )
        items.append(Item(kind, _cell_id(element, parents), box, href, symbol_view))
    return items


def _svg_paths(root: ET.Element) -> list[tuple[str, str]]:
    parents = {child: parent for parent in root.iter() for child in parent}
    return [
        (_cell_id(path, parents), path.get("d", ""))
        for path in root.iter(f"{SVG_NS}path")
    ]


def _path_points(data: str) -> list[tuple[float, float]]:
    """Parse the orthogonal M/L/H/V paths emitted by draw.io."""
    tokens = re.findall(r"[MLHVZmlhvz]|-?\d*\.?\d+", data)
    index = 0
    command = None
    current = (0.0, 0.0)
    start = None
    points: list[tuple[float, float]] = []
    while index < len(tokens):
        if tokens[index].isalpha():
            command = tokens[index]
            index += 1
        if command is None or command not in "MLHVZmlhvz":
            break
        if command in "Mm":
            x, y = float(tokens[index]), float(tokens[index + 1])
            index += 2
            if command == "m":
                x += current[0]
                y += current[1]
            current = (x, y)
            start = current
            points.append(current)
            command = "l" if command == "m" else "L"
        elif command in "Ll":
            x, y = float(tokens[index]), float(tokens[index + 1])
            index += 2
            if command == "l":
                x += current[0]
                y += current[1]
            current = (x, y)
            points.append(current)
        elif command in "Hh":
            x = float(tokens[index])
            index += 1
            if command == "h":
                x += current[0]
            current = (x, current[1])
            points.append(current)
        elif command in "Vv":
            y = float(tokens[index])
            index += 1
            if command == "v":
                y += current[1]
            current = (current[0], y)
            points.append(current)
        elif command in "Zz":
            if start:
                points.append(start)
            index += 1
            command = None
        else:
            break
    return points


def _segment_hits_box(a: tuple[float, float], b: tuple[float, float], box: Box) -> bool:
    """Liang-Barsky segment/rectangle intersection."""
    x1, y1, x2, y2 = box.x, box.y, box.right, box.bottom
    dx, dy = b[0] - a[0], b[1] - a[1]
    p = (-dx, dx, -dy, dy)
    q = (a[0] - x1, x2 - a[0], a[1] - y1, y2 - a[1])
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return False
        else:
            t = qi / pi
            if pi < 0:
                if t > u2:
                    return False
                u1 = max(u1, t)
            else:
                if t < u1:
                    return False
                u2 = min(u2, t)
    return True


def _path_hits_box(data: str, box: Box) -> bool:
    points = _path_points(data)
    return any(_segment_hits_box(a, b, box) for a, b in itertools.pairwise(points))


def _orientation(
    a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]
) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segment_relation(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> str | None:
    """Return 'overlap' for shared length, 'cross' for a proper crossing, else None."""
    o1 = _orientation(a, b, c)
    o2 = _orientation(a, b, d)
    o3 = _orientation(c, d, a)
    o4 = _orientation(c, d, b)
    if o1 == 0 and o2 == 0 and o3 == 0 and o4 == 0:
        # Collinear: compare projections on the longer axis.
        if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
            low = max(min(a[0], b[0]), min(c[0], d[0]))
            high = min(max(a[0], b[0]), max(c[0], d[0]))
        else:
            low = max(min(a[1], b[1]), min(c[1], d[1]))
            high = min(max(a[1], b[1]), max(c[1], d[1]))
        return "overlap" if high - low > 1 else None
    if o1 * o2 < 0 and o3 * o4 < 0:
        return "cross"
    return None


def _is_box_or_note(style: str) -> bool:
    if "shape=image" in style or "shape=mxgraph.aws4.group" in style:
        return False
    if "verticalAlign=middle" in style:
        return True
    return (
        "verticalAlign=top" in style
        and "align=left" in style
        and "spacingLeft" not in style
    )


def _svg_rects(root: ET.Element) -> dict[str, Box]:
    parents = {child: parent for parent in root.iter() for child in parent}
    rects: dict[str, Box] = {}
    for rect in root.iter(f"{SVG_NS}rect"):
        if rect.get("width") == "100%":
            continue
        cell = _cell_id(rect, parents)
        if cell:
            rects[cell] = Box(
                float(rect.get("x", 0)),
                float(rect.get("y", 0)),
                float(rect.get("width", 0)),
                float(rect.get("height", 0)),
            )
    return rects


def check_file(svg_path: Path, drawio_path: Path) -> list[Finding]:
    meta = _drawio_meta(drawio_path)
    root = ET.parse(svg_path).getroot()
    items = _svg_items(root)
    paths = [(cell, d) for cell, d in _svg_paths(root) if cell in meta.edges]
    findings: list[Finding] = []

    # Labels against other labels and icons. Start with the cheap full rectangles so PNG decoding
    # happens only for pairs that can actually collide.
    for index, first in enumerate(items):
        for second in items[index + 1 :]:
            if first.kind == "icon" and second.kind == "icon":
                continue
            if not first.box.intersects(second.box):
                continue
            first_box = first.ink_box() if first.kind == "label" else first.box
            second_box = second.ink_box() if second.kind == "label" else second.box
            if first_box.expanded(CLEARANCE).intersects(second_box.expanded(CLEARANCE)):
                findings.append(
                    Finding(
                        svg_path,
                        "label-overlap",
                        first.cell,
                        second.cell,
                        f"{first.kind} and {second.kind} ink bounds overlap",
                    )
                )

    # Edge paths against icons and other cells' labels. Own-edge labels are intentionally skipped.
    # Arrowheads are short paths by construction; skip them so a normal terminal attachment is not
    # reported as an intrusion into an icon.
    long_paths = []
    for edge_cell, data in paths:
        points = _path_points(data)
        if any(
            abs(b[0] - a[0]) + abs(b[1] - a[1]) >= 20
            for a, b in itertools.pairwise(points)
        ):
            long_paths.append((edge_cell, data))
    for edge_cell, data in long_paths:
        if not data.startswith("M"):
            continue
        for item in items:
            if item.kind == "icon":
                target = item.box.inset(2)
                if target.w > 0 and target.h > 0 and _path_hits_box(data, target):
                    findings.append(
                        Finding(
                            svg_path,
                            "edge-icon",
                            edge_cell,
                            item.cell,
                            "edge path enters an icon",
                        )
                    )
                continue
            if item.cell == edge_cell:
                continue
            if not _path_hits_box(data, item.box.inset(1)):
                continue
            ink = item.ink_box().inset(1)
            if ink.w > 0 and ink.h > 0 and _path_hits_box(data, ink):
                findings.append(
                    Finding(
                        svg_path,
                        "edge-label",
                        edge_cell,
                        item.cell,
                        "edge path crosses another cell's label",
                    )
                )

    # Connector-to-connector collisions. A shared source point is fine; a shared segment or a
    # proper crossing is not. Fan-out edges need separate corridors.
    edge_segments: list[
        tuple[str, list[tuple[tuple[float, float], tuple[float, float]]]]
    ] = []
    for edge_cell, data in paths:
        points = _path_points(data)
        segments = [
            (a, b)
            for a, b in itertools.pairwise(points)
            if abs(b[0] - a[0]) + abs(b[1] - a[1]) >= 20
        ]
        if segments:
            edge_segments.append((edge_cell, segments))
    reported_pairs: set[tuple[str, str]] = set()
    for index, (first_cell, first_segments) in enumerate(edge_segments):
        for second_cell, second_segments in edge_segments[index + 1 :]:
            if first_cell == second_cell:
                continue
            first_ends = set(meta.endpoints.get(first_cell, ("", "")))
            second_ends = set(meta.endpoints.get(second_cell, ("", "")))
            if first_ends & second_ends:
                # Fan-out and fan-in share a terminal. Their common trunk is intentional; only
                # unrelated connectors must avoid one another.
                continue
            pair = (first_cell, second_cell)
            if pair in reported_pairs:
                continue
            relation = None
            for a, b in first_segments:
                for c, d in second_segments:
                    relation = _segment_relation(a, b, c, d)
                    if relation:
                        break
                if relation:
                    break
            if relation:
                reported_pairs.add(pair)
                findings.append(
                    Finding(
                        svg_path,
                        "edge-overlap" if relation == "overlap" else "edge-crossing",
                        first_cell,
                        second_cell,
                        "connector paths share a segment"
                        if relation == "overlap"
                        else "connector paths cross",
                    )
                )

    # Text must stay inside a box/note rectangle. Icon labels belong below their icons and are not
    # checked here.
    rects = _svg_rects(root)
    for item in items:
        if item.kind != "label" or item.cell not in rects:
            continue
        if not _is_box_or_note(meta.vertex_styles.get(item.cell, "")):
            continue
        rect = rects[item.cell]
        outside = (
            item.box.x < rect.x
            or item.box.y < rect.y
            or item.box.right > rect.right
            or item.box.bottom > rect.bottom
        )
        if not outside:
            continue
        ink = item.ink_box()
        overflow = (
            max(0.0, rect.x - ink.x),
            max(0.0, rect.y - ink.y),
            max(0.0, ink.right - rect.right),
            max(0.0, ink.bottom - rect.bottom),
        )
        if max(overflow) > TOLERANCE:
            findings.append(
                Finding(
                    svg_path,
                    "text-fit",
                    item.cell,
                    item.cell,
                    f"label ink exceeds its box by {max(overflow):.1f}px",
                )
            )

    # A label must not sit on another cell's border. Frame titles are exported at the full frame
    # width, so the ink bounds are used here too. This is the check that catches a connector label
    # parked on a VPC border or a box label touching an adjacent frame.
    for item in items:
        if item.kind != "label":
            continue
        ink = item.ink_box().expanded(CLEARANCE)
        if ink.w <= 0 or ink.h <= 0:
            continue
        for other_cell, rect in rects.items():
            if other_cell == item.cell:
                continue
            if "shape=image" in meta.vertex_styles.get(other_cell, ""):
                continue
            borders = (
                Box(rect.x, rect.y, rect.w, 2),
                Box(rect.x, rect.bottom - 2, rect.w, 2),
                Box(rect.x, rect.y, 2, rect.h),
                Box(rect.right - 2, rect.y, 2, rect.h),
            )
            if any(ink.intersects(border) for border in borders):
                findings.append(
                    Finding(
                        svg_path,
                        "border-label",
                        item.cell,
                        other_cell,
                        "label ink crosses another cell's border",
                    )
                )
                break
    findings.extend(_layout_findings(svg_path, meta))
    return findings


def _gap(a: Box, b: Box) -> float:
    """Clear distance between two rectangles; negative when they overlap."""
    dx = max(a.x - b.right, b.x - a.right)
    dy = max(a.y - b.bottom, b.y - a.bottom)
    if dx > 0 and dy > 0:
        return max(dx, dy)
    return max(dx, dy)


def _is_leaf(style: str) -> bool:
    """Icons and plain boxes. Frames, groups and notes are containers or annotations."""
    if "shape=mxgraph.aws4.group" in style or "dashed=1" in style:
        return False
    return "shape=image" in style or "verticalAlign=middle" in style


def _layout_findings(svg_path: Path, meta: DrawioMeta) -> list[Finding]:
    """Spacing rules read from the diagram source, before any rendering.

    * `node-gap`: two icons or boxes closer than NODE_GAP touch visually. An 80px icon beside a box
      with no gap reads as one shape, and the connector between them has no room to exist.
    * `edge-short`: a connector whose ends are closer than EDGE_MIN has no visible shaft; its
      arrowhead sits on top of the next shape. The draw.io skills call this the arrowhead-over-bend
      rule: the last segment before a target needs at least 20px.
    """
    findings: list[Finding] = []
    leaves = {
        cell: box
        for cell, box in meta.geometry.items()
        if _is_leaf(meta.vertex_styles.get(cell, ""))
    }
    names = sorted(leaves)
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            # Stacked plain boxes (a list of results) may sit close; an icon may not.
            if not (
                "shape=image" in meta.vertex_styles.get(first, "")
                or "shape=image" in meta.vertex_styles.get(second, "")
            ):
                continue
            gap = _gap(leaves[first], leaves[second])
            if gap < NODE_GAP:
                findings.append(
                    Finding(
                        svg_path,
                        "node-gap",
                        first,
                        second,
                        f"icons or boxes are {gap:.0f}px apart (minimum {NODE_GAP:.0f}px)",
                    )
                )
    for edge, (source, target) in meta.endpoints.items():
        if source in meta.geometry and target in meta.geometry:
            gap = _gap(meta.geometry[source], meta.geometry[target])
            if gap < EDGE_MIN:
                findings.append(
                    Finding(
                        svg_path,
                        "edge-short",
                        edge,
                        target,
                        f"connector ends are {gap:.0f}px apart (minimum {EDGE_MIN:.0f}px)",
                    )
                )
    return findings


def _self_test() -> int:
    """Synthetic controls for every finding category, plus a clean control."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        images = root / "images"
        diagrams = root / "diagrams"
        images.mkdir()
        diagrams.mkdir()
        svg = images / "sample.svg"
        drawio = diagrams / "sample.drawio"
        drawio.write_text(
            """<mxfile><diagram><mxGraphModel><root>
<mxCell id="0"/><mxCell id="1" parent="0"/>
<mxCell id="a" value="A" style="rounded=1;whiteSpace=wrap;html=1;verticalAlign=middle;" vertex="1" parent="1"><mxGeometry x="0" y="0" width="40" height="40" as="geometry"/></mxCell>
<mxCell id="b" value="B" style="shape=image;" vertex="1" parent="1"><mxGeometry x="0" y="0" width="40" height="40" as="geometry"/></mxCell>
<mxCell id="frame" value="" style="rounded=1;whiteSpace=wrap;html=1;" vertex="1" parent="1"><mxGeometry x="35" y="0" width="40" height="40" as="geometry"/></mxCell>
<mxCell id="e" style="edgeStyle=orthogonalEdgeStyle;" edge="1" parent="1" source="a" target="b"><mxGeometry relative="1" as="geometry"/></mxCell>
<mxCell id="f" style="edgeStyle=orthogonalEdgeStyle;" edge="1" parent="1" source="c" target="d"><mxGeometry relative="1" as="geometry"/></mxCell>
</root></mxGraphModel></diagram></mxfile>""",
            encoding="utf-8",
        )
        # A 1x1 opaque PNG gives an ink bbox equal to the whole image, which is enough to exercise
        # the collision logic without a font renderer.
        pixel = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBASc"
            "Y42YAAAAASUVORK5CYII="
        )
        href = f"data:image/png;base64,{pixel}"
        svg.write_text(
            f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="200" height="200">
<defs><symbol id="label" viewBox="0 0 1 1"><image width="1" height="1" xlink:href="{href}"/></symbol>
<symbol id="icon" viewBox="0 0 1 1"><image width="1" height="1" xlink:href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxIiBoZWlnaHQ9IjEiPjxyZWN0IHdpZHRoPSIxIiBoZWlnaHQ9IjEiIGZpbGw9ImJsYWNrIi8+PC9zdmc+"/></symbol></defs>
<g data-cell-id="a"><rect x="0" y="0" width="40" height="40"/><image x="30" y="30" width="20" height="20" xlink:href="{href}"/></g>
<g data-cell-id="b"><rect x="35" y="0" width="40" height="40"/><use x="15" y="15" width="20" height="20" href="#icon"/></g>
<g data-cell-id="frame"><rect x="35" y="0" width="40" height="40"/></g>
<g data-cell-id="e"><path d="M 20 20 L 100 20 L 100 40 L 0 40"/></g>
<g data-cell-id="f"><path d="M 20 20 L 60 20 L 60 80"/></g>
</svg>""",
            encoding="utf-8",
        )
        findings = check_file(svg, drawio)
        categories = {finding.category for finding in findings}
        if "label-overlap" not in categories:
            print("diagram-overlaps: selftest missed label overlap", file=sys.stderr)
            return 1
        if "edge-icon" not in categories:
            print(
                "diagram-overlaps: selftest missed edge/icon collision", file=sys.stderr
            )
            return 1
        if "edge-label" not in categories:
            print(
                "diagram-overlaps: selftest missed edge/label collision",
                file=sys.stderr,
            )
            return 1
        if "border-label" not in categories:
            print(
                "diagram-overlaps: selftest missed border/label collision",
                file=sys.stderr,
            )
            return 1
        if "edge-overlap" not in categories:
            print(
                "diagram-overlaps: selftest missed connector overlap",
                file=sys.stderr,
            )
            return 1
        if "text-fit" not in categories:
            print("diagram-overlaps: selftest missed text overflow", file=sys.stderr)
            return 1

        for category, message in (
            ("node-gap", "box touching an icon"),
            ("edge-short", "connector with no visible shaft"),
        ):
            if category not in categories:
                print(f"diagram-overlaps: selftest missed {message}", file=sys.stderr)
                return 1

        # A clean control: icon and label do not touch, and the edge stays away. The sources are
        # replaced too, so shapes keep the spacing the layout rules ask for.
        drawio.write_text(
            """<mxfile><diagram><mxGraphModel><root>
<mxCell id="0"/><mxCell id="1" parent="0"/>
<mxCell id="a" value="A" style="rounded=1;whiteSpace=wrap;html=1;verticalAlign=middle;" vertex="1" parent="1"><mxGeometry x="0" y="0" width="40" height="40" as="geometry"/></mxCell>
<mxCell id="b" value="B" style="shape=image;" vertex="1" parent="1"><mxGeometry x="100" y="0" width="40" height="40" as="geometry"/></mxCell>
<mxCell id="e" style="edgeStyle=orthogonalEdgeStyle;" edge="1" parent="1" source="a" target="b"><mxGeometry relative="1" as="geometry"/></mxCell>
</root></mxGraphModel></diagram></mxfile>""",
            encoding="utf-8",
        )
        svg.write_text(
            f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="200" height="200">
<defs><symbol id="label" viewBox="0 0 1 1"><image width="1" height="1" xlink:href="{href}"/></symbol></defs>
<g data-cell-id="a"><rect x="0" y="0" width="40" height="40"/><image x="5" y="5" width="10" height="10" xlink:href="{href}"/></g>
<g data-cell-id="b"><use x="100" y="100" width="20" height="20" href="#label"/></g>
<g data-cell-id="e"><path d="M 0 150 L 100 150"/></g>
</svg>""",
            encoding="utf-8",
        )
        clean = check_file(svg, drawio)
        if clean:
            print("diagram-overlaps: selftest clean control failed", file=sys.stderr)
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="SVG files to check")
    parser.add_argument(
        "--selftest", action="store_true", help="run synthetic fixtures"
    )
    args = parser.parse_args()
    if args.selftest:
        return _self_test()
    root = Path(__file__).resolve().parents[1]
    svg_paths = (
        [Path(path) for path in args.paths]
        if args.paths
        else sorted((root / "docs/_assets/images").glob("*.svg"))
    )
    findings: list[Finding] = []
    checked = 0
    for svg_path in svg_paths:
        drawio_path = (
            svg_path.parent.parent
            / "diagrams"
            / svg_path.name.replace(".svg", ".drawio")
        )
        if not drawio_path.is_file():
            print(
                f"diagram-overlaps: no .drawio source for {svg_path}", file=sys.stderr
            )
            return 1
        findings.extend(check_file(svg_path, drawio_path))
        checked += 1
    if findings:
        for finding in findings:
            print(finding)
        print(
            f"diagram-overlaps: {len(findings)} collision(s) in {checked} diagram(s)",
            file=sys.stderr,
        )
        return 1
    print(f"diagram-overlaps: {checked} diagram(s) have no label/icon/edge collisions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
