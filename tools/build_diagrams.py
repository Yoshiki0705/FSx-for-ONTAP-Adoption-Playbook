#!/usr/bin/env python3
"""Generate the architecture diagrams from a spec, one file per language and theme.

Provenance: the machinery here — direct `.drawio` XML generation, icons embedded as
`data:image/svg+xml,<base64>` data URIs, `--check` against the committed files, and
`stabilize_svg()` — is copied from `tools/build_diagrams.py` in the sibling repository
`S3-Burst-on-ONTAP-Files`. Divergences, all deliberate:

* one diagram rather than three, so `DIAGRAMS` is short and the spec functions are inline;
* a **theme** axis was added. This repository's diagram standard ships light and dark together,
  and dark substitutes the `Res_*_48_Dark` variant of every general resource icon. The sibling
  ships light only, so its renderer has no theme parameter;
* no `LOCAL_ICONS`: this diagram uses AWS assets only, so the third-party badge handling and its
  per-vendor rules are not carried over.

Why the XML is written directly rather than through the draw.io MCP tools or the built-in
`mxgraph.aws4.*` shapes — each was tried in a sibling project and the findings recorded there:

* `insert_image_vertex` embeds icons in a form the draw.io CLI drops on export, so the picture is
  right on screen and empty in the exported file;
* `mxgraph.aws4.*` carries the 2019 icon generation, not the current quarterly asset package;
* the data URI must be `data:image/svg+xml,<base64>`. Written as the MIME specification would
  suggest, `data:image/svg+xml;base64,`, draw.io renders nothing and the export still succeeds.

The `mxgraph.aws4.group` *container* shapes are a different thing from the aws4 icon set and are
used: they draw a boundary, not a service mark.

Icons are read from the AWS Architecture Icons package rather than copied in. The package is a
quarterly release from https://aws.amazon.com/architecture/icons/ and is never committed, so this
is an authoring step and not a gate — the generated `.drawio` and the exported images are the
committed artefacts, and `make all` does not run it.

Run:
  python3 tools/build_diagrams.py --check           # committed files still match the spec
  python3 tools/build_diagrams.py --write           # regenerate every .drawio
  python3 tools/build_diagrams.py --write --export  # and run the draw.io CLI for SVG + PNG
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent.parent
DIAGRAM_DIR = ROOT / "docs" / "_assets" / "diagrams"
IMAGE_DIR = ROOT / "docs" / "_assets" / "images"
PNG_DIR = IMAGE_DIR / "png"

LANGS = ("ja", "en")
THEMES = ("light", "dark")

# Fixed so regeneration is byte-stable. A changing timestamp puts every diagram in every diff and
# hides the edit that mattered.
MODIFIED = "2026-08-28T00:00:00.000Z"
DRAWIO_CLI = Path("/Applications/draw.io.app/Contents/MacOS/draw.io")

# --- icons ---------------------------------------------------------------------------------------

# Relative to the package root, with `{d}` standing for the release date and `{v}` for the
# light/dark variant of the general resource icons. The date appears in every top-level directory
# inside the package and changes quarterly, so it is read off the directory name rather than
# written here — one home for one fact, and a wrong guess shows up as a missing icon.
#
# The `_Light` suffix on the general resource icons is easy to miss: `Res_Disk_48.svg` does not
# exist, `Res_Disk_48_Light.svg` does.
ICONS = {
    "fsx_ontap": (
        "Architecture-Service-Icons_{d}/Arch_Storage/64/"
        "Arch_Amazon-FSx-for-NetApp-ONTAP_64.svg"
    ),
    "aws_backup": (
        "Architecture-Service-Icons_{d}/Arch_Storage/64/Arch_AWS-Backup_64.svg"
    ),
    "disk": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Disk_48_{v}.svg",
    "ec2": "Architecture-Service-Icons_{d}/Arch_Compute/64/Arch_Amazon-EC2_64.svg",
    # The package names FSx for Windows File Server "WFS" in the file name only; the label carries
    # the official name.
    "fsx_windows": "Architecture-Service-Icons_{d}/Arch_Storage/64/Arch_Amazon-FSx-for-WFS_64.svg",
    "license_manager": (
        "Architecture-Service-Icons_{d}/Arch_Management-Tools/64/Arch_AWS-License-Manager_64.svg"
    ),
    "directory_service": (
        "Architecture-Service-Icons_{d}/Arch_Security-Identity/64/"
        "Arch_AWS-Directory-Service_64.svg"
    ),
    "cloudtrail": (
        "Architecture-Service-Icons_{d}/Arch_Management-Tools/64/Arch_AWS-CloudTrail_64.svg"
    ),
    "cognito": (
        "Architecture-Service-Icons_{d}/Arch_Security-Identity/64/Arch_Amazon-Cognito_64.svg"
    ),
    "iam": (
        "Architecture-Service-Icons_{d}/Arch_Security-Identity/64/"
        "Arch_AWS-Identity-and-Access-Management_64.svg"
    ),
    "user": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_User_48_{v}.svg",
    "users": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Users_48_{v}.svg",
    "folder": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Folder_48_{v}.svg",
    "document": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Document_48_{v}.svg",
    "logs": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Logs_48_{v}.svg",
    "lambda": "Architecture-Service-Icons_{d}/Arch_Compute/64/Arch_AWS-Lambda_64.svg",
    "cloudwatch": (
        "Architecture-Service-Icons_{d}/Arch_Management-Tools/64/"
        "Arch_Amazon-CloudWatch_64.svg"
    ),
    "eventbridge": (
        "Architecture-Service-Icons_{d}/Arch_Application-Integration/64/"
        "Arch_Amazon-EventBridge_64.svg"
    ),
    "aws_vpn": (
        "Architecture-Service-Icons_{d}/Arch_Networking-Content-Delivery/64/"
        "Arch_AWS-Site-to-Site-VPN_64.svg"
    ),
    "aws_vpc": (
        "Architecture-Service-Icons_{d}/Arch_Networking-Content-Delivery/64/"
        "Arch_Amazon-Virtual-Private-Cloud_64.svg"
    ),
    "healthomics": (
        "Architecture-Service-Icons_{d}/Arch_Artificial-Intelligence/64/"
        "Arch_AWS-HealthOmics_64.svg"
    ),
    "s3": (
        "Architecture-Service-Icons_{d}/Arch_Storage/64/"
        "Arch_Amazon-Simple-Storage-Service_64.svg"
    ),
    # A storage resource icon, not a general one: it ships a single file with no Light/Dark
    # variant, so no `{v}` here. Placed at 48 per the resource-icon size rule.
    "s3_tables": (
        "Resource-Icons_{d}/Res_Storage/"
        "Res_Amazon-Simple-Storage-Service_S3-Tables_48.svg"
    ),
    "agentcore": (
        "Architecture-Service-Icons_{d}/Arch_Artificial-Intelligence/64/"
        "Arch_Amazon-Bedrock-AgentCore_64.svg"
    ),
    "bedrock": (
        "Architecture-Service-Icons_{d}/Arch_Artificial-Intelligence/64/"
        "Arch_Amazon-Bedrock_64.svg"
    ),
    "privatelink": (
        "Architecture-Service-Icons_{d}/Arch_Networking-Content-Delivery/64/"
        "Arch_AWS-PrivateLink_64.svg"
    ),
    "vpc_endpoints": (
        "Resource-Icons_{d}/Res_Networking-Content-Delivery/"
        "Res_Amazon-VPC_Endpoints_48.svg"
    ),
    # S3 Files ships as a storage resource icon only, with no Light/Dark variant (like S3 Tables).
    "s3_files": "Resource-Icons_{d}/Res_Storage/Res_Amazon-Simple-Storage-Service_S3-Files_48.svg",
    "step_functions": (
        "Architecture-Service-Icons_{d}/Arch_Application-Integration/64/"
        "Arch_AWS-Step-Functions_64.svg"
    ),
    "dynamodb": "Architecture-Service-Icons_{d}/Arch_Databases/64/Arch_Amazon-DynamoDB_64.svg",
    "kms": (
        "Architecture-Service-Icons_{d}/Arch_Security-Identity/64/"
        "Arch_AWS-Key-Management-Service_64.svg"
    ),
    "fargate": "Architecture-Service-Icons_{d}/Arch_Containers/64/Arch_AWS-Fargate_64.svg",
    "sns": (
        "Architecture-Service-Icons_{d}/Arch_Application-Integration/64/"
        "Arch_Amazon-Simple-Notification-Service_64.svg"
    ),
    "s3_glacier": (
        "Architecture-Service-Icons_{d}/Arch_Storage/64/"
        "Arch_Amazon-Simple-Storage-Service-Glacier_64.svg"
    ),
    # EBS storage resource icons ship a single file with no Light/Dark variant, so no `{v}`.
    "ebs_volume": "Resource-Icons_{d}/Res_Storage/Res_Amazon-Elastic-Block-Store_Volume_48.svg",
    "ebs_volume_gp3": "Resource-Icons_{d}/Res_Storage/Res_Amazon-Elastic-Block-Store_Volume-gp3_48.svg",
    "ebs_snapshot": "Resource-Icons_{d}/Res_Storage/Res_Amazon-Elastic-Block-Store_Snapshot_48.svg",
    # The resource icon for an access point, which the standard prefers over the generic bucket.
    "secrets_manager": (
        "Architecture-Service-Icons_{d}/Arch_Security-Identity/64/"
        "Arch_AWS-Secrets-Manager_64.svg"
    ),
    "quick": (
        "Architecture-Service-Icons_{d}/Arch_Business-Applications/64/Arch_Amazon-Quick_64.svg"
    ),
    "s3_access_point": (
        "Resource-Icons_{d}/Res_Storage/"
        "Res_Amazon-Simple-Storage-Service_General-Access-Points_48.svg"
    ),
    "backup_vault": "Resource-Icons_{d}/Res_Storage/Res_AWS-Backup_Backup-Vault_48.svg",
    "glue": "Architecture-Service-Icons_{d}/Arch_Analytics/64/Arch_AWS-Glue_64.svg",
    "transit_gateway": (
        "Architecture-Service-Icons_{d}/Arch_Networking-Content-Delivery/64/"
        "Arch_AWS-Transit-Gateway_64.svg"
    ),
    "direct_connect": (
        "Architecture-Service-Icons_{d}/Arch_Networking-Content-Delivery/64/"
        "Arch_AWS-Direct-Connect_64.svg"
    ),
    "servers": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Servers_48_{v}.svg",
    # A network interface stands for an endpoint (a LIF). The package ships one file with no
    # Light/Dark variant, so no `{v}`.
    # A general-purpose mark for an ONTAP logical interface (LIF) on either cloud. The AWS network
    # interface icon is not used: a LIF on Google Cloud is not an AWS resource, and the same mark on
    # both sides keeps the two clusters drawn alike.
    "globe": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Globe_48_{v}.svg",
    "server": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Server_48_{v}.svg",
    "client": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Client_48_{v}.svg",
    "internet": "Resource-Icons_{d}/Res_General-Icons/Res_48_{v}/Res_Internet_48_{v}.svg",
    "efs": "Architecture-Service-Icons_{d}/Arch_Storage/64/Arch_Amazon-EFS_64.svg",
    "athena": "Architecture-Service-Icons_{d}/Arch_Analytics/64/Arch_Amazon-Athena_64.svg",
}

# Google Cloud icons come from the official product-icon packages. Cloud VPN and Cloud Router are
# retained in the official legacy package because the current package exposes the networking and
# storage category marks, not service-specific replacements. The package is never committed.
GOOGLE_ICONS = {
    "gcp_compute": (
        "core",
        "Unique Icons/Compute Engine/SVG/ComputeEngine-512-color-rgb.svg",
    ),
    "gcp_storage": ("category", "Category Icons/Storage/SVG/Storage-512-color.svg"),
    "gcp_vpn": ("legacy", "cloud_vpn/cloud_vpn.svg"),
    "gcp_router": ("legacy", "cloud_router/cloud_router.svg"),
}

# Native sizes. Rescaling is what the AWS icon guidelines forbid, so the size follows the asset:
# 80 for an architecture (service) icon, 48 for a resource icon.
ICON_SIZE = {
    "fsx_ontap": 80,
    "aws_backup": 80,
    "disk": 48,
    "ec2": 80,
    "fsx_windows": 80,
    "license_manager": 80,
    "directory_service": 80,
    "cloudtrail": 80,
    "cognito": 80,
    "iam": 80,
    "user": 48,
    "users": 48,
    "folder": 48,
    "document": 48,
    "logs": 48,
    "lambda": 80,
    "cloudwatch": 80,
    "eventbridge": 80,
    "aws_vpn": 80,
    "aws_vpc": 80,
    "gcp_compute": 80,
    "gcp_storage": 80,
    "gcp_vpn": 80,
    "gcp_router": 80,
    "healthomics": 80,
    "s3": 80,
    "s3_tables": 48,
    "agentcore": 80,
    "bedrock": 80,
    "privatelink": 80,
    "vpc_endpoints": 48,
    "secrets_manager": 80,
    "quick": 80,
    "s3_access_point": 48,
    "backup_vault": 48,
    "s3_files": 48,
    "step_functions": 80,
    "dynamodb": 80,
    "kms": 80,
    "fargate": 80,
    "sns": 80,
    "s3_glacier": 80,
    "ebs_volume": 48,
    "ebs_volume_gp3": 48,
    "ebs_snapshot": 48,
    "glue": 80,
    "transit_gateway": 80,
    "direct_connect": 80,
    "servers": 48,
    "globe": 48,
    "server": 48,
    "client": 48,
    "internet": 48,
    "efs": 80,
    "athena": 80,
}

# --- styles --------------------------------------------------------------------------------------

GROUP_POINTS = (
    "points=[[0,0],[0.25,0],[0.5,0],[0.75,0],[1,0],[1,0.25],[1,0.5],[1,0.75],"
    "[1,1],[0.75,1],[0.5,1],[0.25,1],[0,1],[0,0.75],[0,0.5],[0,0.25]]"
)

# The readability floor, enforced by `make diagram-fonts`. A label is displayed at the size it has
# after the image is scaled into the reader's column, so these two numbers and `Diagram.width` are
# one decision: at 16 the canvas may be about 1000px before the effective size drops under 14px.
# The old values were 11 and 12 on a 1220px canvas, which reached a reader at roughly 8px.
# Raising them without also rebuilding the layout only trades unreadable text for collided text.
FONT_BODY = 16
FONT_GROUP = 18


@dataclass(frozen=True)
class Palette:
    """Everything the theme changes. Icon variant included, so one lookup covers the whole switch."""

    variant: str
    background: str
    ink: str
    cloud_stroke: str
    region_stroke: str
    box_stroke: str
    frame_stroke: str
    cluster_stroke: str
    svm_stroke: str
    gcnv_stroke: str


PALETTES = {
    "light": Palette(
        variant="Light",
        background="#FFFFFF",
        ink="#232F3E",
        cloud_stroke="#232F3E",
        region_stroke="#00A4A6",
        box_stroke="#232F3E",
        frame_stroke="#666666",
        # The storage-category green of the file system frame in the AWS documentation figures,
        # and the orange dotted frame they use for an SVM.
        cluster_stroke="#7AA116",
        svm_stroke="#ED7100",
        # Blue for the Google Cloud NetApp Volumes cluster, so it is not read as the FSx for ONTAP
        # file system, which takes the storage green.
        gcnv_stroke="#1A73E8",
    ),
    "dark": Palette(
        variant="Dark",
        background="#232F3E",
        ink="#FFFFFF",
        cloud_stroke="#FFFFFF",
        region_stroke="#4DD2D4",
        box_stroke="#FFFFFF",
        frame_stroke="#B0B8C1",
        cluster_stroke="#A8CC4B",
        svm_stroke="#F89256",
        gcnv_stroke="#8AB4F8",
    ),
}


def group_style(
    gr_icon: str, stroke: str, ink: str, dashed: bool, background: str
) -> str:
    return (
        f"{GROUP_POINTS};outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;"
        f"fontSize={FONT_GROUP};"
        f"fontStyle=1;fontColor={ink};shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{gr_icon};"
        f"strokeColor={stroke};fillColor=none;verticalAlign=top;align=left;spacingLeft=30;"
        # 30, the offset the AWS group shape uses to clear its own corner badge. Raised
        # past it, a boundary's title travels along the top edge and comes to rest beside
        # an icon that is merely inside the boundary, where it reads as that icon's label
        # while the icon's real label sits underneath -- two names, one of them wrong.
        # `tools/check_diagram_flow.py` fails the build above 30.
        # The title needs a background for the same reason an edge label does: it sits at the
        # top-left of the frame, and a boundary crossed by a vertical run has that run passing
        # straight through the words. `fillColor=none` keeps the frame transparent, so this paints
        # behind the text only.
        f"spacingTop=4;dashed={1 if dashed else 0};labelBackgroundColor={background};"
    )


def icon_style(data_uri: str, ink: str, plate: str = "") -> str:
    """`plate` is a fill drawn behind the picture, never a recolouring of it. It is empty except
    for an icon that ships no dark variant and is listed in `Diagram.dark_plate`."""
    backing = f"imageBackground={plate};" if plate else ""
    return (
        "sketch=0;html=1;shape=image;verticalLabelPosition=bottom;verticalAlign=top;"
        f"labelPosition=center;align=center;imageAspect=1;aspect=fixed;fontSize={FONT_BODY};"
        f"fontColor={ink};{backing}image={data_uri};"
    )


def box_style(stroke: str, ink: str) -> str:
    """A named resource with no official icon.

    Backups and recovery points have no icon in the AWS asset package that is not an AWS Backup
    mark, and this figure's main path is the FSx for ONTAP native copy. Borrowing the AWS Backup
    resource icon for it would attribute the native path to AWS Backup, which is the confusion the
    article exists to remove. A named box states the resource without claiming a service.
    """
    return (
        f"rounded=1;whiteSpace=wrap;html=1;strokeColor={stroke};fillColor=none;"
        f"fontColor={ink};fontSize={FONT_BODY};verticalAlign=middle;align=center;"
    )


def frame_style(stroke: str, ink: str) -> str:
    """A dashed grouping, used where an edge must arrive at a set of resources rather than at one.

    The restore creates a file system, an SVM and a volume. An edge landing on the file system icon
    alone would say the backup restores into an existing file system, which is the misreading the
    article corrects.
    """
    return (
        f"rounded=1;whiteSpace=wrap;html=1;dashed=1;dashPattern=8 4;strokeColor={stroke};"
        f"fillColor=none;fontColor={ink};fontSize={FONT_BODY};verticalAlign=top;align=center;"
        "spacingTop=8;"
    )


def nested_frame_style(kind: str, p: Palette, indent: int) -> str:
    """A frame that nests: a cloud, an ONTAP cluster, or an SVM.

    The three shapes are told apart by line, not by colour alone, because the standard keeps
    meaning out of colour: a cloud is a thin solid line in the ink colour, a cluster (an FSx for
    ONTAP file system, or the storage pool on the other cloud) is a thick solid line, and an SVM is
    a dotted line. The title sits at the top left, right of a badge when `indent` clears one, and
    carries a background so an edge that runs behind it does not strike through the words.
    """
    stroke, width, dash = {
        "cloud": (p.cloud_stroke, 1, ""),
        "cluster": (p.cluster_stroke, 3, ""),
        "gcnv": (p.gcnv_stroke, 3, ""),
        # An on-premises ONTAP cluster has no cloud-vendor colour, so it takes the neutral frame
        # grey at the cluster's line weight.
        "onprem": (p.frame_stroke, 3, ""),
        "svm": (p.svm_stroke, 2, "dashed=1;dashPattern=2 4;"),
    }[kind]
    return (
        f"rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;{dash}"
        f"strokeColor={stroke};strokeWidth={width};fillColor=none;fontColor={p.ink};"
        f"fontSize={FONT_BODY};verticalAlign=top;align=left;spacingLeft={indent};"
        f"spacingTop=6;labelBackgroundColor={p.background};"
    )


def note_style(stroke: str, ink: str) -> str:
    """A 補足 / Notes box: left-aligned, top-aligned, so ※ items read as a list.

    A notes box carries ※-marked items with a bold noun-phrase headline each, not prose. It is the
    one box whose text is meant to be read left to right as lines rather than centred as a caption,
    so it aligns left and to the top rather than inheriting `box_style`'s centring. No edge touches
    it: a note annotates the figure, it is not a step in the flow, so the direction gate never sees
    it.
    """
    return (
        f"rounded=1;whiteSpace=wrap;html=1;strokeColor={stroke};fillColor=none;"
        f"fontColor={ink};fontSize={FONT_BODY};verticalAlign=top;align=left;"
        "spacingLeft=10;spacingRight=10;spacingTop=8;"
    )


def edge_style(ink: str, background: str) -> str:
    """An edge and its label.

    `labelBackgroundColor` is set explicitly because draw.io's default is an opaque white plate
    behind every edge label. On the dark canvas that plate stays white while the text turns white
    with it, so each label renders as a blank rectangle — visible only in the exported PNG, which is
    why the standard says to look at the picture rather than trust a parse.
    """
    return (
        "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=open;endFill=0;"
        f"strokeColor={ink};strokeWidth=1;fontSize={FONT_BODY};fontColor={ink};"
        f"labelBackgroundColor={background};"
    )


# --- labels --------------------------------------------------------------------------------------

# Product names and API action names stay English in both languages: they are identifiers, and the
# naming rule requires the official service name with its Amazon / AWS prefix. Prose — panel
# titles, resource descriptions, the footnote — is localized.
LABELS: dict[str, dict[str, str]] = {
    "aws_cloud": {"ja": "AWS Cloud", "en": "AWS Cloud"},
    # --- Kiro-series FSx for ONTAP connectivity figures ---
    # --- Kiro series sharing one FSx for ONTAP volume (kiro-shared-volume-source-of-truth) ---
    "kiro_team": {
        "ja": "メンバー<br>(Crew アプリ)",
        "en": "Teammates<br>(Crew app)",
    },
    "kiro_shared_crew": {
        "ja": "Shared Kiro Crew<br>(1 台のホスト)",
        "en": "Shared Kiro Crew<br>(one host)",
    },
    "kiro_ide_cli": {
        "ja": "Kiro IDE / Kiro CLI<br>(個人の環境)",
        "en": "Kiro IDE / Kiro CLI<br>(individual)",
    },
    "kiro_ssot_frame": {"ja": "唯一の正本", "en": "Source of truth"},
    "kiro_protect": {
        "ja": "データ保護<br>Snapshot / FlexClone<br>SnapMirror",
        "en": "Data protection<br>Snapshot / FlexClone<br>SnapMirror",
    },
    "kiro_quick": {"ja": "AWS Quick", "en": "AWS Quick"},
    "kiro_other_services": {
        "ja": "Athena / Glue<br>Lambda<br>EMR Serverless",
        "en": "Athena / Glue<br>Lambda<br>EMR Serverless",
    },
    "kiro_notes_ssot": {
        "ja": (
            "<b>補足</b><br><br>"
            "<b>※1 正本</b><br>ファイルは FSx for ONTAP に置いたまま<br>NFS / SMB と S3 API の両方で読み書き<br><br>"
            "<b>※2 派生データ</b><br>Knowledge Base の索引、Quick のナレッジベース、<br>Kiro の Knowledge 索引は別の場所に作られる。<br>権限と保持は別に設計<br><br>"
            "<b>※3 同時書き込み</b><br>同じファイルを同時に更新する運用は<br>ロックとバージョン管理を別に設計"
        ),
        "en": (
            "<b>Notes</b><br><br>"
            "<b>*1 Source</b><br>Files stay on FSx for ONTAP and are read<br>and written over NFS / SMB and the S3 API<br><br>"
            "<b>*2 Derived data</b><br>Knowledge Base indexes, Quick knowledge bases,<br>and Kiro Knowledge indexes live elsewhere.<br>Design their permissions and retention separately<br><br>"
            "<b>*3 Concurrent writes</b><br>Updating one file at the same time needs<br>locking and version control designed separately"
        ),
    },
    "kiro_user": {"ja": "利用者", "en": "User"},
    "kiro_local_clients": {
        "ja": "Kiro IDE / Kiro CLI<br>Kiro for VS Code",
        "en": "Kiro IDE / Kiro CLI<br>Kiro for VS Code",
    },
    "kiro_web_box": {
        "ja": "Kiro Web / Kiro Mobile<br>cloud session",
        "en": "Kiro Web / Kiro Mobile<br>cloud session",
    },
    "kiro_crew": {"ja": "Kiro Crew<br>Gateway", "en": "Kiro Crew<br>Gateway"},
    "kiro_mcp": {
        "ja": "MCP サーバー<br>stdio / Streamable HTTP",
        "en": "MCP server<br>stdio / Streamable HTTP",
    },
    "kiro_mount": {"ja": "NFS / SMB<br>マウント", "en": "NFS / SMB<br>mount"},
    "kiro_local_knowledge": {
        "ja": "ローカル Knowledge<br>Kiro CLI / Kiro Crew",
        "en": "Local Knowledge<br>Kiro CLI / Kiro Crew",
    },
    "kiro_fsx": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "kiro_s3ap": {"ja": "S3 Access Points", "en": "S3 Access Points"},
    "kiro_ontap_api": {"ja": "ONTAP REST API", "en": "ONTAP REST API"},
    "kiro_bedrock": {
        "ja": "Amazon Bedrock<br>(Knowledge Bases)",
        "en": "Amazon Bedrock<br>(Knowledge Bases)",
    },
    "kiro_vector": {
        "ja": "Amazon S3<br>(vector store)",
        "en": "Amazon S3<br>(vector store)",
    },
    "kiro_file_tools": {"ja": "ファイルツール", "en": "File tools"},
    "kiro_powers_note": {
        "ja": "Kiro Powers: MCP サーバー / Skills / 有効化コンテキストの配布",
        "en": "Kiro Powers: distribute MCP servers, Skills, and activation context",
    },
    "kiro_mcp_call": {"ja": "MCP", "en": "MCP"},
    "kiro_nfs_smb": {"ja": "NFS / SMB", "en": "NFS / SMB"},
    "kiro_s3_api": {"ja": "S3 API", "en": "S3 API"},
    "kiro_ontap_rest": {"ja": "ONTAP REST", "en": "ONTAP REST"},
    "kiro_sync": {"ja": "同期", "en": "Sync"},
    "kiro_retrieve": {"ja": "Retrieve", "en": "Retrieve"},
    "kiro_local_index": {"ja": "ローカル索引", "en": "Local index"},
    "kiro_folder": {"ja": "マウント済みフォルダ", "en": "Mounted folder"},
    "kiro_ec2": {
        "ja": "Amazon EC2<br>(Kiro Remote SSH host)",
        "en": "Amazon EC2<br>(Kiro Remote SSH host)",
    },
    "kiro_privatelink": {
        "ja": "AWS PrivateLink<br>(Kiro API)",
        "en": "AWS PrivateLink<br>(Kiro API)",
    },
    "kiro_api_call": {"ja": "Kiro API", "en": "Kiro API"},
    "kiro_bedrock_privatelink": {
        "ja": "Amazon Bedrock<br>(PrivateLink)",
        "en": "Amazon Bedrock<br>(PrivateLink)",
    },
    "kiro_bedrock_runtime": {
        "ja": "Bedrock Runtime<br>(PrivateLink)",
        "en": "Bedrock Runtime<br>(PrivateLink)",
    },
    "kiro_vpc": {"ja": "VPC", "en": "VPC"},
    "kiro_private_subnet": {"ja": "プライベートサブネット", "en": "Private subnet"},
    "kiro_vpc_endpoint": {
        "ja": "Amazon VPC<br>Endpoint (S3 Gateway)",
        "en": "Amazon VPC<br>Endpoint (S3 Gateway)",
    },
    "kiro_ssh": {"ja": "SSH / SSM ProxyCommand", "en": "SSH / SSM ProxyCommand"},
    "kiro_vpc_connection": {
        "ja": "VPC connection<br>network interface",
        "en": "VPC connection<br>network interface",
    },
    "kiro_cloud_sandbox": {
        "ja": "Kiro cloud sandbox<br>(managed)",
        "en": "Kiro cloud sandbox<br>(managed)",
    },
    "kiro_cloud_tools": {
        "ja": "MCP / AWS CLI / SDK",
        "en": "MCP / AWS CLI / SDK",
    },
    "kiro_https": {"ja": "HTTPS / cloud session", "en": "HTTPS / cloud session"},
    "kiro_remote_private": {
        "ja": "VPC 内の private resource",
        "en": "Private resources in the VPC",
    },
    "kiro_ingest_frame": {"ja": "取り込み", "en": "Ingestion"},
    "kiro_query_frame": {"ja": "検索", "en": "Query"},
    "kiro_disk": {"ja": "ローカル索引<br>(disk)", "en": "Local index<br>(disk)"},
    "kiro_notes_private": {
        "ja": (
            "<b>補足</b><br>各行は同じ EC2 Remote SSH ホストを使う<br><br>"
            "<b>※1 Kiro API PrivateLink</b><br>us-east-1 / eu-central-1 /<br>GovCloud。ap-northeast-1 の<br>サービス名は列挙されていない<br><br>"
            "<b>※2 通信の方向</b><br>PrivateLink は VPC から<br>Kiro API へ。cloud sessions の<br>VPC connection は<br>sandbox から VPC へ"
        ),
        "en": (
            "<b>Notes</b><br>Each lane uses the same EC2 Remote SSH host<br><br>"
            "<b>*1 Kiro API PrivateLink</b><br>us-east-1 / eu-central-1 /<br>GovCloud. No ap-northeast-1<br>service name is listed<br><br>"
            "<b>*2 Direction</b><br>PrivateLink: VPC to Kiro API.<br>Cloud-session VPC connection:<br>sandbox to the VPC"
        ),
    },
    "kiro_notes_cloud": {
        "ja": (
            "<b>補足</b><br>"
            "<b>※ Enterprise / IAM Identity Center / Controls</b><br>"
            "us-east-1 の Kiro profile と<br>同一リージョンの VPC。<br>"
            "FSx 固有のマウント手順は<br>別途確認"
        ),
        "en": (
            "<b>Notes</b><br>"
            "<b>* Enterprise / IAM Identity Center / Controls</b><br>"
            "A us-east-1 Kiro profile and<br>a VPC in the same Region.<br>"
            "FSx mount steps are<br>a separate check"
        ),
    },
    "kiro_notes_rag": {
        "ja": (
            "<b>補足</b><br><br>"
            "<b>※1 取り込み</b><br>公式の FSx for ONTAP RAG<br>チュートリアルは Internet<br>network origin が前提<br><br>"
            "<b>※2 派生データ</b><br>正本の移動が不要でも、<br>本文・チャンク・埋め込み・<br>索引の権限と保持は別に設計"
        ),
        "en": (
            "<b>Notes</b><br><br>"
            "<b>*1 Ingestion</b><br>The FSx for ONTAP RAG tutorial<br>requires an Internet network origin<br><br>"
            "<b>*2 Derived data</b><br>Even with no source move,<br>design permissions and retention for<br>text, chunks, embeddings, and indexes"
        ),
    },
    # --- FSLogix profiles on two managed file servers (vdi-fslogix-file-servers) ---
    "vdi_pc": {"ja": "Amazon EC2<br>（利用者の PC）", "en": "Amazon EC2<br>(user PC)"},
    "vdi_rdsh": {
        "ja": "Amazon EC2<br>（RD セッションホスト ×2）",
        "en": "Amazon EC2<br>(RD Session Host x2)",
    },
    "vdi_loadgen": {"ja": "Amazon EC2<br>（DiskSpd）", "en": "Amazon EC2<br>(DiskSpd)"},
    "vdi_storage_frame": {
        "ja": "Multi-AZ、SSD 1,024 GiB（256 または 512 MBps）",
        "en": "Multi-AZ, SSD 1,024 GiB (256 or 512 MBps)",
    },
    "vdi_fsx_ontap": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "vdi_fsx_windows": {
        "ja": "Amazon FSx for<br>Windows File Server",
        "en": "Amazon FSx for<br>Windows File Server",
    },
    "vdi_ad": {
        "ja": "AWS Directory Service<br>（Managed Microsoft AD）",
        "en": "AWS Directory Service<br>(Managed Microsoft AD)",
    },
    "vdi_dfs": {
        "ja": "Amazon EC2<br>（DFS 名前空間 ×2）",
        "en": "Amazon EC2<br>(DFS Namespaces x2)",
    },
    "vdi_license": {
        "ja": "AWS License Manager<br>（RDS SAL）",
        "en": "AWS License Manager<br>(RDS SAL)",
    },
    "vdi_rdp": {"ja": "RDP", "en": "RDP"},
    "vdi_smb_profile": {"ja": "SMB（FSLogix の VHDX）", "en": "SMB (FSLogix VHDX)"},
    "vdi_smb_diskspd": {"ja": "SMB（DiskSpd）", "en": "SMB (DiskSpd)"},
    "vdi_notes": {
        "ja": (
            "<b>補足</b><br><br>"
            "<b>※1 CA の共有</b><br>30 秒の切断の間、<br>保存は待たされて成功<br><br>"
            "<b>※2 多数のファイルへの<br>同時の I/O</b><br>両方とも SSD の IOPS<br>（3,072）が上限<br><br>"
            "<b>※3 1 ファイルの<br>8 KiB ランダム</b><br>FSx for ONTAP<br>　77,912 IOPS<br>"
            "FSx for Windows<br>　約 925 IOPS<br>　（最初の 3 回）<br>　約 3,120 IOPS<br>　（後の 3 回）<br><br>"
            "<b>※4 壊れた VHDX の復元</b><br>FSx for ONTAP は<br>Snapshot から 0.5 秒<br>FSx for Windows は<br>一覧の更新の後に<br>@GMT のパスで開けた"
        ),
        "en": (
            "<b>Notes</b><br><br>"
            "<b>*1 CA shares</b><br>During a 30 s<br>network loss, saves<br>waited and succeeded<br><br>"
            "<b>*2 I/O to many files</b><br>Both capped by<br>SSD IOPS (3,072)<br><br>"
            "<b>*3 8 KiB random<br>to one file</b><br>FSx for ONTAP<br>&nbsp;&nbsp;77,912 IOPS<br>"
            "FSx for Windows<br>&nbsp;&nbsp;about 925 IOPS<br>&nbsp;&nbsp;(first 3 runs)<br>&nbsp;&nbsp;about 3,120 IOPS<br>&nbsp;&nbsp;(later 3 runs)<br><br>"
            "<b>*4 Broken VHDX restore</b><br>FSx for ONTAP: from<br>a Snapshot in 0.5 s<br>FSx for Windows: the<br>@GMT path opened<br>after a list refresh"
        ),
    },
    # --- Tiering policy per volume (fsx-tiering-per-volume) ---
    "tier_client": {
        "ja": "Amazon EC2<br>（Windows クライアント）",
        "en": "Amazon EC2<br>(Windows client)",
    },
    "tier_ontap_frame": {
        "ja": "ボリュームごとに階層化ポリシーを選ぶ",
        "en": "A tiering policy per volume",
    },
    "tier_windows_frame": {
        "ja": "層は全体で 1 つ",
        "en": "One tier for all",
    },
    "tier_fsx_ontap": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "tier_fsx_windows": {
        "ja": "Amazon FSx for<br>Windows File Server",
        "en": "Amazon FSx for<br>Windows File Server",
    },
    "tier_vol_a": {
        "ja": "ボリューム A：ホットデータ<br><b>None</b>：SSD だけ",
        "en": "Volume A: hot data<br><b>None</b>: SSD only",
    },
    "tier_vol_b": {
        "ja": "ボリューム B：共有フォルダー<br><b>Auto</b>：コールドは容量プール",
        "en": "Volume B: shared folders<br><b>Auto</b>: cold data to pool",
    },
    "tier_vol_c": {
        "ja": "ボリューム C：コールドデータ<br><b>All</b>：容量プール",
        "en": "Volume C: cold data<br><b>All</b>: capacity pool",
    },
    "tier_windows_box": {
        "ja": "全共有が同じ層<br>SSD か HDD<br>（作成時に選ぶ）",
        "en": "Every share on one tier<br>SSD or HDD<br>(chosen at creation)",
    },
    "tier_smb": {"ja": "SMB", "en": "SMB"},
    "tier_notes": {
        "ja": (
            "<b>補足</b><br><br>"
            "<b>None</b><br>データは SSD だけ<br>に置く<br><br>"
            "<b>Auto</b><br>SSD の使用率が<br>50% を超え、冷却<br>期間を過ぎた<br>コールドデータを<br>移す<br><br>"
            "<b>All</b><br>書き込んだデータを<br>容量プールへ移す<br><br>"
            "<b>FSx for Windows</b><br>フォルダー単位で<br>層を分けられない"
        ),
        "en": (
            "<b>Notes</b><br><br>"
            "<b>None</b><br>Keeps data on<br>the SSD only<br><br>"
            "<b>Auto</b><br>Moves cold data<br>past the cooling<br>period once SSD<br>use exceeds 50%<br><br>"
            "<b>All</b><br>Moves written data<br>to the capacity pool<br><br>"
            "<b>FSx for Windows</b><br>Cannot split tiers<br>by folder"
        ),
    },
    # --- Data protection per kind of VDI share (vdi-data-protection) ---
    "prot_client": {
        "ja": "Amazon EC2<br>（セッションホスト）",
        "en": "Amazon EC2<br>(session host)",
    },
    "prot_ontap_frame": {
        "ja": "ボリュームごとに層と保護を選ぶ",
        "en": "Tier and protection per volume",
    },
    "prot_windows_frame": {
        "ja": "全体で 1 つの層",
        "en": "One tier for all",
    },
    "prot_vol_a": {
        "ja": "A：FSLogix のプロファイル<br><b>None</b><br>スナップショットのロック",
        "en": "A: FSLogix profiles<br><b>None</b><br>Locked snapshots",
    },
    "prot_vol_b": {
        "ja": "B：ホームフォルダー<br><b>Auto</b><br>スナップショットのロック",
        "en": "B: Home folders<br><b>Auto</b><br>Locked snapshots",
    },
    "prot_vol_c": {
        "ja": "C：保存期間のある文書<br><b>All</b><br>SnapLock Compliance",
        "en": "C: Retained records<br><b>All</b><br>SnapLock Compliance",
    },
    "prot_windows_box": {
        "ja": "全共有が<br>SSD か HDD<br>シャドウコピー",
        "en": "All shares on SSD<br>or HDD<br>Shadow copies",
    },
    "prot_backup": {"ja": "AWS Backup", "en": "AWS Backup"},
    "prot_vault": {
        "ja": "論理エアギャップ<br>ボールト<br>（別のアカウント<br>から復元できる）",
        "en": "Logically air-gapped<br>vault<br>(restore from<br>another account)",
    },
    "prot_smb": {"ja": "SMB", "en": "SMB"},
    "prot_notes": {
        "ja": (
            "<b>想定する事象と<br>戻し方<br>（FSx for ONTAP）</b><br><br>"
            "<b>ランサムウェアの<br>暗号化</b><br>ロックした<br>スナップショット<br>から戻す<br><br>"
            "<b>正規の権限による<br>誤った変更（AI<br>エージェントを含む）</b><br>スナップショット<br>から戻す<br><br>"
            "<b>管理者の資格情報<br>の侵害</b><br>ロックした<br>スナップショットと<br>SnapLock Compliance<br>は期限まで消せない<br><br>"
            "<b>アカウントの侵害</b><br>論理エアギャップ<br>ボールトから、<br>別のアカウントで<br>復元する"
        ),
        "en": (
            "<b>Events and how<br>to recover<br>(FSx for ONTAP)</b><br><br>"
            "<b>Ransomware<br>encryption</b><br>Restore from a<br>locked snapshot<br><br>"
            "<b>Wrong changes by<br>valid accounts<br>(AI agents too)</b><br>Restore from<br>a snapshot<br><br>"
            "<b>Stolen admin<br>credentials</b><br>Locked snapshots<br>and SnapLock<br>Compliance cannot<br>be deleted early<br><br>"
            "<b>Account<br>compromise</b><br>Restore from the<br>logically air-gapped<br>vault in another<br>account"
        ),
    },
    # --- Leaving a DFS namespace for an alias path (ios-dfs-exit) ---
    "ios_client": {"ja": "iPhone<br>（ファイル App）", "en": "iPhone<br>(Files app)"},
    "ios_dfs_ec2": {
        "ja": "Amazon EC2<br>（DFS 名前空間サーバー）",
        "en": "Amazon EC2<br>(DFS namespace server)",
    },
    "ios_fsx_before": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>（SVM）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>(SVM)",
    },
    "ios_fsx_after": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>（SVM、別名つき）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>(SVM with alias)",
    },
    "ios_frame_before": {
        "ja": "変更前: DFS のパスで接続（iPhone は共有の中のフォルダーが開けない）",
        "en": "Before: connect by DFS path (iPhone cannot open the folder)",
    },
    "ios_frame_after": {
        "ja": "変更後: SVM の別名のパスで接続（DFS は削除）",
        "en": "After: connect by SVM alias path (DFS removed)",
    },
    "ios_edge_dfs": {"ja": "SMB（DFS のパス）", "en": "SMB (DFS path)"},
    "ios_edge_refer": {"ja": "参照先の共有", "en": "Target share"},
    "ios_edge_alias": {"ja": "SMB（別名のパス）", "en": "SMB (alias path)"},
    "ios_notes": {
        "ja": (
            "<b>手順</b><br><br>"
            "1. 現状の確認<br>2. SVM に別名を作る<br>　（NetBIOS 別名、CNAME、SPN）<br>"
            "3. グループポリシーを<br>　別名へ書き換える<br>4. 別名の使用と DFS の<br>　不使用の確認<br>"
            "5. DFS のフォルダーを削除<br>6. DFS のルートを削除<br><br>"
            "<b>確認した端末</b><br>Windows 1 台<br>iPhone 1 台<br>（AWS Client VPN<br>で VPC に接続）"
        ),
        "en": (
            "<b>Steps</b><br><br>"
            "1. Check the current state<br>2. Create an alias for the SVM<br>&nbsp;&nbsp;(NetBIOS alias, CNAME, SPN)<br>"
            "3. Rewrite Group Policy<br>&nbsp;&nbsp;to the alias<br>4. Confirm alias use and<br>&nbsp;&nbsp;DFS non-use<br>"
            "5. Delete the DFS folder<br>6. Delete the DFS root<br><br>"
            "<b>Devices checked</b><br>One Windows PC<br>One iPhone<br>(joined to the VPC<br>by AWS Client VPN)"
        ),
    },
    # --- EMS notification paths (ems-notification-paths, ems-notification-unreachable) ---
    "ems_vpc": {"ja": "VPC", "en": "VPC"},
    "ems_subnet_preferred": {
        "ja": "優先サブネット（ファイルシステムと同じ）",
        "en": "Preferred subnet (the file system's own)",
    },
    "ems_subnet_other": {"ja": "別のサブネット", "en": "Another subnet"},
    "ems_onprem": {"ja": "オンプレミス", "en": "On premises"},
    "ems_fsx_ontap": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "ems_relay": {
        "ja": "Amazon EC2<br>（リレー / プロキシ）",
        "en": "Amazon EC2<br>(relay / proxy)",
    },
    "ems_tgw": {"ja": "AWS Transit<br>Gateway", "en": "AWS Transit<br>Gateway"},
    "ems_dx": {"ja": "AWS Direct<br>Connect", "en": "AWS Direct<br>Connect"},
    "ems_egress": {
        "ja": "インターネット<br>への出口",
        "en": "Internet<br>egress",
    },
    "ems_internet_receiver": {
        "ja": "SMTP サーバー /<br>HTTPS 受信先",
        "en": "SMTP server /<br>HTTPS receiver",
    },
    "ems_hop_ems": {
        "ja": "EMS 通知<br>SMTP / Syslog / HTTP",
        "en": "EMS notification<br>SMTP / Syslog / HTTP",
    },
    "ems_subnet_preferred_short": {"ja": "優先サブネット", "en": "Preferred subnet"},
    "ems_other_receiver": {
        "ja": "Amazon EC2<br>（受信側）",
        "en": "Amazon EC2<br>(receiver)",
    },
    "ems_lambda_url": {
        "ja": "AWS Lambda<br>（関数 URL）",
        "en": "AWS Lambda<br>(function URL)",
    },
    "ems_no_syn": {
        "ja": "到達しない<br>（TCP SYN なし）",
        "en": "Not reached<br>(no TCP SYN)",
    },
    "ems_no_proxy": {
        "ja": "到達しない<br>（プロキシなし）",
        "en": "Not reached<br>(no proxy)",
    },
    # --- multi-AZ block storage design (ebs-multi-az-block-storage-design) ---
    "region_apne1": {"ja": "ap-northeast-1（東京）", "en": "ap-northeast-1 (Tokyo)"},
    "maz_az_active": {
        "ja": "AZ apne1-az4（active / preferred）",
        "en": "AZ apne1-az4 (active / preferred)",
    },
    "maz_az_standby": {"ja": "AZ apne1-az1（standby）", "en": "AZ apne1-az1 (standby)"},
    "maz_ec2": {"ja": "Amazon EC2<br>（クライアント）", "en": "Amazon EC2<br>(client)"},
    "maz_ebs_active": {
        "ja": "Amazon EBS<br>マルチ AZ ボリューム<br>（active）",
        "en": "Amazon EBS<br>multi-AZ volume<br>(active)",
    },
    "maz_ebs_standby": {
        "ja": "Amazon EBS<br>マルチ AZ ボリューム<br>（standby）",
        "en": "Amazon EBS<br>multi-AZ volume<br>(standby)",
    },
    "maz_fsx_preferred": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>マルチ AZ（preferred）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>Multi-AZ (preferred)",
    },
    "maz_fsx_standby": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>マルチ AZ（standby）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>Multi-AZ (standby)",
    },
    "maz_block_write": {"ja": "ブロックデバイス", "en": "Block device"},
    "maz_lun_access": {"ja": "iSCSI / NVMe/TCP", "en": "iSCSI / NVMe/TCP"},
    "maz_sync": {"ja": "同期複製", "en": "Sync<br>replication"},
    "maz_notes": {
        "ja": (
            "<b>4 KiB の書き込み 1 回</b><br>キュー深度 1、東京<br><br>"
            "EBS シングル AZ<br>　0.91 ms<br>EBS マルチ AZ<br>　2.60 ms<br>"
            "FSx for ONTAP<br>シングル AZ（iSCSI）<br>　0.39 ms<br>"
            "FSx for ONTAP<br>マルチ AZ（iSCSI）<br>　1.85 ms<br><br>"
            "<b>切り替え</b><br>EBS: 利用者が<br>FailoverVolumes を呼ぶ<br>"
            "FSx for ONTAP: 自動"
        ),
        "en": (
            "<b>One 4 KiB write</b><br>Queue depth 1, Tokyo<br><br>"
            "EBS single-AZ<br>&nbsp;&nbsp;0.91 ms<br>EBS multi-AZ<br>&nbsp;&nbsp;2.60 ms<br>"
            "FSx for ONTAP<br>Single-AZ (iSCSI)<br>&nbsp;&nbsp;0.39 ms<br>"
            "FSx for ONTAP<br>Multi-AZ (iSCSI)<br>&nbsp;&nbsp;1.85 ms<br><br>"
            "<b>Failover</b><br>EBS: you call<br>FailoverVolumes<br>"
            "FSx for ONTAP: automatic"
        ),
    },
    # --- Adaptive Volumes and TRIM check (ebs-adaptive-volumes-trim-check) ---
    "trim_ec2": {
        "ja": "Amazon EC2<br>（Amazon Linux 2023、XFS）",
        "en": "Amazon EC2<br>(Amazon Linux 2023, XFS)",
    },
    "trim_gp3a": {
        "ja": "Amazon EBS gp3a<br>（TrimOnAttach 有効）",
        "en": "Amazon EBS gp3a<br>(TrimOnAttach enabled)",
    },
    "trim_gp3": {
        "ja": "Amazon EBS gp3<br>（TrimOnAttach 有効）",
        "en": "Amazon EBS gp3<br>(TrimOnAttach enabled)",
    },
    "trim_cw": {
        "ja": "Amazon CloudWatch<br>VolumeConsumedBytes",
        "en": "Amazon CloudWatch<br>VolumeConsumedBytes",
    },
    "trim_snapshot": {"ja": "Amazon EBS<br>Snapshot", "en": "Amazon EBS<br>Snapshot"},
    "trim_fstrim": {"ja": "fstrim（TRIM）", "en": "fstrim (TRIM)"},
    "trim_hourly": {"ja": "1 時間ごと", "en": "Hourly"},
    "trim_create_snapshot": {"ja": "CreateSnapshot", "en": "CreateSnapshot"},
    "trim_notes": {
        "ja": (
            "<b>gp3a の使った容量</b><br>6 GiB を削除して<br>fstrim を実行<br>"
            "次の 1 時間ごとの値で<br>8.07 GiB → 2.07 GiB<br><br>"
            "<b>gp3</b><br><b>（TrimOnAttach 無効）</b><br>fstrim が失敗し、<br>値は不変<br><br>"
            "<b>gp3 の Snapshot</b><br>fstrim が成功しても、<br>130 分後まで<br>ブロック数は不変"
        ),
        "en": (
            "<b>gp3a stored data</b><br>Delete 6 GiB, run fstrim<br>"
            "At the next hourly value:<br>8.07 GiB to 2.07 GiB<br><br>"
            "<b>gp3</b><br><b>(TrimOnAttach disabled)</b><br>fstrim fails;<br>no change<br><br>"
            "<b>gp3 Snapshot</b><br>Even after a successful<br>fstrim, the block count<br>stayed the same<br>for 130 min"
        ),
    },
    # --- archive with verify-then-delete over S3 Access Points (archive-verify-delete) ---
    "avd_control_frame": {
        "ja": "AWS Step Functions が順に呼ぶ: 選択 → 記録 → コピー → 整合性チェック → 承認 → 削除",
        "en": "AWS Step Functions calls in order: select, record, copy, verify, approve, delete",
    },
    "avd_sfn": {"ja": "AWS Step Functions", "en": "AWS Step Functions"},
    "avd_lambda": {
        "ja": "AWS Lambda<br>（5 GiB 以下の<br>ハッシュ）",
        "en": "AWS Lambda<br>(hash,<br>up to 5 GiB)",
    },
    "avd_fargate": {
        "ja": "AWS Fargate<br>（5 GiB 超の<br>ハッシュ、<br>コピー）",
        "en": "AWS Fargate<br>(hash and copy,<br>over 5 GiB)",
    },
    "avd_dynamodb": {
        "ja": "Amazon<br>DynamoDB<br>（状態の記録）",
        "en": "Amazon<br>DynamoDB<br>(ledger)",
    },
    "avd_sns": {
        "ja": "Amazon SNS<br>（承認の依頼）",
        "en": "Amazon SNS<br>(approval request)",
    },
    "avd_approver_box": {
        "ja": "承認する人<br>（返答する）",
        "en": "Approver<br>(replies)",
    },
    "avd_fsx": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "avd_ap": {"ja": "Amazon S3<br>Access Points", "en": "Amazon S3<br>Access Points"},
    "avd_archive": {
        "ja": "Amazon S3 汎用バケット<br>S3 Glacier Instant Retrieval /<br>Flexible Retrieval /<br>Deep Archive",
        "en": "Amazon S3 bucket<br>S3 Glacier Instant Retrieval /<br>Flexible Retrieval /<br>Deep Archive",
    },
    "avd_second": {
        "ja": "Amazon S3<br>（2 つ目のコピー）",
        "en": "Amazon S3<br>(second copy)",
    },
    "avd_backup": {
        "ja": "AWS Backup<br>（移す前の<br>ボリューム）",
        "en": "AWS Backup<br>(volume,<br>before delete)",
    },
    "avd_calls_edge": {
        "ja": "CopyObject、DeleteObject<br>HeadObject（元の確認）",
        "en": "CopyObject, DeleteObject<br>HeadObject (source check)",
    },
    "avd_copy_edge": {
        "ja": "チェックサム付きの<br>サーバー側コピー",
        "en": "Server-side copy<br>with a checksum",
    },
    "avd_second_edge": {
        "ja": "経路 C（同じリージョン）<br>Access Points から直接",
        "en": "Route C (same Region)<br>from the access point",
    },
    "avd_backup_edge": {"ja": "経路 A", "en": "Route A"},
    "avd_head_edge": {
        "ja": "HeadObject<br>（コピー先の整合性チェック）",
        "en": "HeadObject<br>(destination check)",
    },
    "avd_backup_bucket": {
        "ja": "AWS Backup<br>（バケット）",
        "en": "AWS Backup<br>(bucket)",
    },
    "avd_backup_b_edge": {
        "ja": "経路 B<br>（Instant Retrieval<br>のときだけ）",
        "en": "Route B<br>(Instant Retrieval<br>only)",
    },
    "avd_clumio_edge": {"ja": "経路 B", "en": "Route B"},
    "avd_komprise_edge": {"ja": "経路 D", "en": "Route D"},
    "avd_clumio_box": {
        "ja": "Clumio などのバックアップ製品（AWS の外のサービス）<br>（バケットが S3 Glacier Instant Retrieval のときだけ）",
        "en": "Backup products such as Clumio (outside AWS)<br>(only when the bucket is S3 Glacier Instant Retrieval)",
    },
    "avd_komprise_box": {
        "ja": "Komprise などのデータ管理ソフト<br>（選別だけを任せる）",
        "en": "Data management software such as Komprise<br>(selects only)",
    },
    "avd_restore_note": {
        "ja": "復元の流れ（図にない処理）: バケットで復元を要求し、完了を待ち、Access Points へ CopyObject でコピーし直す。所有者、モード、更新時刻は NFS で付け直す。",
        "en": "Restore (the process not drawn): request a restore in the bucket, wait, then CopyObject back through the access point. Owner, mode and mtime are re-applied over NFS.",
    },
    # --- measured-results figure (archive-measured-overview) ---
    "amo_frame_measured": {
        "ja": "測った 4 つの内容（1 回ずつの実測。値は記事の表と同じ）",
        "en": "The 4 things measured (one run each; values match the article's tables)",
    },
    "amo_m1": {
        "ja": "① コピー元のファイルを取り除く前の<br>コピーの一致の確認<br>アーカイブ側のコピーを書き換えた 2 通りとも NOT_VERIFIED になり、ボリュームのファイルは残った",
        "en": "① Check that the copy matches,<br>before removing the source file<br>Both ways of altering the copy gave NOT_VERIFIED,<br>and the volume files stayed",
    },
    "amo_m2": {
        "ja": "② 承認の署名と連鎖の検証<br>監査ツールが 15 件を検査。連鎖が正しいのに BREAK が 3 件。台帳の size の書き換えは未検出",
        "en": "② Approval signature and chain check<br>The audit tool checked 15 records: 3 BREAK on a valid chain, and an edited ledger size went unreported",
    },
    "amo_m3": {
        "ja": "③ 1,000 件の取り込みの所要時間<br>MapConcurrency 1: 37 分 46 秒<br>MapConcurrency 4: 10 分 7 秒（3.7 倍）",
        "en": "③ Time to ingest 1,000 files<br>MapConcurrency 1: 37 min 46 s<br>MapConcurrency 4: 10 min 7 s (3.7x)",
    },
    "amo_m4": {
        "ja": "④ 最終アクセス時刻（ATIME）で選ぶと 0 件になる条件<br>Access Points 経由の読み取りの直後は、3 回中 3 回が 0 件",
        "en": "④ When selecting by last access time (ATIME) returns 0 files<br>Just after an access point read: 0 files in 3 of 3 runs",
    },
    "amo_frame_control": {
        "ja": "AWS Step Functions が呼ぶ: 承認、署名、台帳",
        "en": "AWS Step Functions calls: approval, signing, ledger",
    },
    "amo_approver": {"ja": "承認する人", "en": "Approver"},
    "amo_kms": {
        "ja": "AWS KMS<br>（承認の署名）",
        "en": "AWS KMS<br>(signs the<br>approval)",
    },
    "amo_ddb": {
        "ja": "Amazon<br>DynamoDB<br>（台帳）",
        "en": "Amazon<br>DynamoDB<br>(ledger)",
    },
    "amo_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（アーカイブ先、<br>取り込み元）",
        "en": "Amazon S3 bucket<br>(archive,<br>ingest source)",
    },
    "amo_ask_edge": {"ja": "承認を依頼", "en": "Ask for approval"},
    "amo_sign_edge": {"ja": "署名", "en": "Sign"},
    "amo_ledger_edge": {"ja": "記録", "en": "Record"},
    "amo_calls_edge": {"ja": "呼び出し", "en": "Calls"},
    "amo_copy_edge": {
        "ja": "コピーと整合性チェック<br>（取り込み処理は逆の処理）",
        "en": "Copy and integrity check<br>(ingest process: reverse)",
    },
    # --- measured figure for the archive direction (archive-direction-measured) ---
    "adm_frame_measured": {
        "ja": "測った 3 つの内容（東京リージョン、2026-12-08。値は記事の表と同じ）",
        "en": "The 3 things measured (Tokyo Region, 2026-12-08; values match the article's tables)",
    },
    "adm_m1": {
        "ja": "① コピー元のファイルを取り除く前のコピーの一致の確認<br>アーカイブ側のコピーを書き換えた 2 通りとも NOT_VERIFIED になり、<br>ボリュームのファイルは残った",
        "en": "① Check that the copy matches, before removing the source file<br>Both ways of altering the archive copy gave NOT_VERIFIED,<br>and the files on the volume stayed",
    },
    "adm_m2": {
        "ja": "② 承認の署名と連鎖の検証<br>監査ツールが 15 件を検査: OK 11 件、BREAK 4 件（うち 3 件は連鎖が正しいのに報告）<br>承認の後に台帳の size を書き換えても、監査ツールは報告しなかった",
        "en": "② Approval signature and chain check<br>The audit tool checked 15 records: 11 OK, 4 BREAK (3 of them on a valid chain)<br>It did not report a ledger size edited after approval",
    },
    "adm_m3": {
        "ja": "③ 最終アクセス時刻（ATIME）で選ぶと 0 件になる条件<br>Access Points 経由でファイルを読んだ直後に選び直すと、<br>3 回中 3 回が 0 件",
        "en": "③ When selecting by last access time (ATIME) returns 0 files<br>Selecting again right after reading the files through an access point:<br>0 files in 3 of 3 runs",
    },
    "adm_lambda": {
        "ja": "AWS Lambda<br>（一致の確認、<br>取り除き）",
        "en": "AWS Lambda<br>(match check,<br>removal)",
    },
    "adm_ask_edge": {"ja": "承認を依頼", "en": "Ask for<br>approval"},
    "adm_copy_edge": {
        "ja": "コピーと<br>整合性チェック",
        "en": "Copy and<br>integrity check",
    },
    # --- ingest under file governance: volume side (ingest-file-governance) and audit side
    # (ingest-file-governance-audit) ---
    "igv_frame_control": {
        "ja": "サーバーレスのコピー（承認の後に実行）: AWS Step Functions が AWS Lambda を呼ぶ",
        "en": "Serverless copy (runs after approval): AWS Step Functions calls AWS Lambda",
    },
    "igv_lambda": {
        "ja": "AWS Lambda<br>（CopyObject）",
        "en": "AWS Lambda<br>(CopyObject)",
    },
    "igv_run_edge": {"ja": "呼び出し", "en": "Calls"},
    "igv_bucket": {
        "ja": "Amazon S3<br>汎用バケット<br>（コピー元）",
        "en": "Amazon S3<br>bucket<br>(copy source)",
    },
    "igv_source_edge": {"ja": "コピー元", "en": "Copy source"},
    "igv_ap": {
        "ja": "Amazon S3 Access Points<br>（WINDOWS または UNIX の<br>ファイルシステムユーザー）",
        "en": "Amazon S3 Access Points<br>(WINDOWS or UNIX<br>file system user)",
    },
    "igv_ec2": {
        "ja": "Amazon EC2<br>（SMB または NFS<br>クライアント）",
        "en": "Amazon EC2<br>(SMB or NFS<br>client)",
    },
    "igv_allow_edge": {
        "ja": "許可ユーザー: 開ける",
        "en": "Allowed user: opens",
    },
    "igv_deny_edge": {
        "ja": "非許可ユーザー: 拒否",
        "en": "Other user: refused",
    },
    "igv_frame_fs": {
        "ja": "",
        "en": "",
    },
    "igv_fsx": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "igv_frame_svm": {
        "ja": "SVM（CIFS サーバーと LDAP クライアント）",
        "en": "SVM (CIFS server and LDAP client)",
    },
    "igv_volume": {
        "ja": "NTFS / UNIX ボリューム",
        "en": "NTFS or UNIX volume",
    },
    "igv_dir": {"ja": "親ディレクトリ", "en": "Parent directory"},
    "igv_file": {"ja": "取り込んだファイル", "en": "Ingested file"},
    "igv_acl_box": {
        "ja": "NTFS: 親の ACL（許可グループ、継承）が、子のファイルとディレクトリへ継承される。UNIX: 所有者は uidNumber、グループは主グループ。どちらも、取り込んだファイルの所有者は Access Point のユーザー",
        "en": "NTFS: the parent ACL (allowed group, inherited) passes to child files and directories. UNIX: the owner is the uidNumber and the group is the primary group. In both, the owner of an ingested file is the access point user",
    },
    "igv_frame_win": {
        "ja": "Access Point のユーザーが<br>WINDOWS タイプの場合",
        "en": "When the access point user<br>is a WINDOWS user",
    },
    "igv_frame_unix": {
        "ja": "Access Point のユーザーが<br>UNIX タイプの場合",
        "en": "When the access point user<br>is a UNIX user",
    },
    "igv_wl": {
        "ja": "ワークグループの<br>ローカルユーザー",
        "en": "Workgroup<br>local users",
    },
    "igv_wad": {
        "ja": "AD のドメインユーザー<br>（許可は GrpA、非許可は GrpB）",
        "en": "AD domain users<br>(GrpA allowed, GrpB not)",
    },
    "igv_ul": {
        "ja": "SVM のローカル<br>UNIX ユーザー",
        "en": "SVM local<br>UNIX users",
    },
    "igv_uldap": {
        "ja": "LDAP の UNIX ユーザー<br>（ns-switch: files, ldap）",
        "en": "LDAP UNIX users<br>(ns-switch: files, ldap)",
    },
    "igv_ad": {
        "ja": "AWS Directory Service<br>（AWS Managed Microsoft AD）",
        "en": "AWS Directory Service<br>(AWS Managed Microsoft AD)",
    },
    "igv_ad_edge": {
        "ja": "AD 参加: DC への到達が必要",
        "en": "AD-joined: needs a DC",
    },
    "igv_ldap": {
        "ja": "Amazon EC2<br>LDAP サーバー（OpenLDAP、RFC2307）",
        "en": "Amazon EC2<br>LDAP server (OpenLDAP, RFC2307)",
    },
    "igv_ldap_edge": {"ja": "LDAP クライアント", "en": "LDAP client"},
    "igv_note": {
        "ja": "測定: 東京リージョン、2026-12-09、ONTAP 9.19.1P4D3。NTFS ボリュームは SMB で、許可ユーザーは成功、非許可ユーザーは拒否（ワークグループは 9/9 と 9/9、AD 参加は 3/3 と 3/3）。UNIX ボリュームは NFS で、LDAP の許可ユーザーは 3/3 成功、非許可ユーザーは 3/3 拒否。実線は検証した経路。",
        "en": "Measured in the Tokyo Region on 2026-12-09, ONTAP 9.19.1P4D3. On the NTFS volume over SMB the allowed user succeeded and the other user was refused (workgroup 9/9 and 9/9, AD-joined 3/3 and 3/3). On the UNIX volume over NFS the allowed LDAP user succeeded 3/3 and the other LDAP user was refused 3/3. Solid lines are paths that were exercised.",
    },
    "iga_frame_s3": {
        "ja": "S3 側の記録: AWS CloudTrail のデータイベント",
        "en": "S3-side record: AWS CloudTrail data events",
    },
    "iga_frame_file": {
        "ja": "ファイル側の記録: ONTAP の監査ログ",
        "en": "File-side record: ONTAP audit log",
    },
    "iga_frame_oidc": {
        "ja": "OIDC でログインした呼び出し元（測定した経路）",
        "en": "Caller signed in with OIDC (the path measured)",
    },
    "iga_cognito": {
        "ja": "Amazon Cognito<br>（ユーザープール）",
        "en": "Amazon Cognito<br>(user pool)",
    },
    "iga_iam": {
        "ja": "AWS Identity and Access<br>Management（OIDC プロバイダー）",
        "en": "AWS Identity and Access<br>Management (OIDC provider)",
    },
    "iga_token_edge": {"ja": "ID トークンの発行元", "en": "Token issuer"},
    "iga_assume_edge": {
        "ja": "AssumeRoleWithWebIdentity",
        "en": "AssumeRoleWithWebIdentity",
    },
    "iga_caller": {"ja": "IAM の<br>呼び出し元", "en": "IAM<br>caller"},
    "iga_call_edge": {"ja": "CopyObject", "en": "CopyObject"},
    "iga_ap": {
        "ja": "Amazon S3<br>Access Points",
        "en": "Amazon S3<br>Access Points",
    },
    "iga_trail": {
        "ja": "AWS CloudTrail<br>（データイベント）",
        "en": "AWS CloudTrail<br>(data events)",
    },
    "iga_deliver_edge": {"ja": "配信", "en": "Delivers"},
    "iga_s3": {
        "ja": "Amazon S3<br>（ログの配信先）",
        "en": "Amazon S3<br>(log destination)",
    },
    "iga_trail_box": {
        "ja": "呼び出し元（userIdentity）、コピー先のキー、コピー元のバケットとキーを記録。失敗した要求も記録（ワークグループ 36/36 件、AD 参加 122/122 件）。OIDC の呼び出し元も、データイベントの type は AssumedRole で、sessionContext.webIdFederationData に OIDC の sub が残る（AssumeRoleWithWebIdentity の管理イベントは WebIdentityUser）。ファイルシステム側のユーザーは出ない",
        "en": "Records the caller (userIdentity), the destination key, and the source bucket and key, including failed requests (workgroup 36/36, AD-joined 122/122 events). For an OIDC caller the data event type is AssumedRole, and the OIDC sub stays in sessionContext.webIdFederationData (the AssumeRoleWithWebIdentity management event is WebIdentityUser). The file system user does not appear",
    },
    "iga_fsx": {
        "ja": "Amazon FSx for NetApp ONTAP<br>（SACL を付けた親ディレクトリ）",
        "en": "Amazon FSx for NetApp ONTAP<br>(parent directory with a SACL)",
    },
    "iga_audit_edge": {"ja": "監査イベント", "en": "Audit events"},
    "iga_log": {
        "ja": "ONTAP の監査ログ<br>（別ボリューム、XML）",
        "en": "ONTAP audit log<br>(separate volume, XML)",
    },
    "iga_file_box": {
        "ja": "CopyObject 3 回に 4656（Create Object）が 3 件。Source=HTTP。主体は Access Point のユーザー（NTFS は SID のみで名前は Not Present、UNIX は uid と gid の数値）。OIDC と SSO の呼び出し元は区別されない。SMB の読み取りは Source=CIFS で名前が解決される。SACL（UNIX は監査 ACE）のない親の下は 0 件。書き込みの 4663 は出ない",
        "en": "3 CopyObject calls gave 3 events of 4656 (Create Object). Source=HTTP. The subject is the access point user (NTFS: SID only, name Not Present; UNIX: numeric uid and gid). OIDC and SSO callers are not told apart. SMB reads show Source=CIFS with the name resolved. Under a parent without a SACL (UNIX: an audit ACE): 0 events. No 4663 write event",
    },
    "iga_note": {
        "ja": "測定: 東京リージョン、2026-12-09、ONTAP 9.19.1P4D3、NTFS と UNIX のボリューム。IAM の呼び出し元は CloudTrail、Access Point のユーザーは ONTAP の監査ログにあり、キーと時刻で突き合わせる。実線は検証した経路。",
        "en": "Measured in the Tokyo Region on 2026-12-09, ONTAP 9.19.1P4D3, NTFS and UNIX volumes. The IAM caller is in CloudTrail and the access point user is in the ONTAP audit log; match them by key and time. Solid lines are paths that were exercised.",
    },
    # --- archive and ingest overview, and the two direction figures (archive-ingest-overview,
    # archive-direction-flow, ingest-from-bucket) ---
    "aio_archive_frame": {
        "ja": "アーカイブ処理（ボリュームから S3 Glacier へ）: コピー → 整合性チェック → 承認 → コピー元のファイルを取り除く",
        "en": "Archive process (volume to S3 Glacier): copy, integrity check, approval, remove the source files",
    },
    "aio_ingest_frame": {
        "ja": "取り込み処理（S3 からボリュームへ）: 承認（既定は必要）→ コピー → 整合性チェック。削除も上書きもしない",
        "en": "Ingest process (S3 to the volume): approval (on by default), copy, integrity check. No delete, no overwrite",
    },
    "aio_sfn": {"ja": "AWS Step Functions", "en": "AWS Step Functions"},
    "aio_lambda": {
        "ja": "AWS Lambda<br>（承認の記録）",
        "en": "AWS Lambda<br>(records<br>the approval)",
    },
    "aio_approver": {
        "ja": "承認する人",
        "en": "Approver",
    },
    "aio_approver_default": {
        "ja": "承認する人<br>（既定は必要）",
        "en": "Approver<br>(on by default)",
    },
    "aio_fsx": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "aio_archive_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（アーカイブ先）",
        "en": "Amazon S3 bucket<br>(archive)",
    },
    "aio_source_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（取り込み元）",
        "en": "Amazon S3 bucket<br>(source)",
    },
    "aio_ask_edge": {"ja": "承認を依頼", "en": "Ask for approval"},
    "aio_ask_short": {"ja": "承認を依頼", "en": "Request"},
    "aio_delete_edge": {
        "ja": "コピー元の<br>ファイルを取り除く<br>（承認済みのみ）",
        "en": "Remove source file<br>(approved files only)",
    },
    "aio_reply_edge": {"ja": "承認", "en": "Approve"},
    "aio_archive_copy_edge": {
        "ja": "コピーと整合性チェック",
        "en": "Copy and integrity check",
    },
    "aio_ingest_copy_edge": {"ja": "コピー", "en": "Copy"},
    "adf_frame": {
        "ja": "AWS Step Functions が順に呼ぶ: 選択 → 記録 → コピー → 整合性チェック → 承認 → コピー元のファイルを取り除く",
        "en": "AWS Step Functions calls in order: select, record, copy, integrity check, approve, remove the source file",
    },
    "adf_lambda_hash": {
        "ja": "AWS Lambda<br>（5 GiB 以下の<br>ハッシュ）",
        "en": "AWS Lambda<br>(hash,<br>up to 5 GiB)",
    },
    "adf_fargate": {
        "ja": "AWS Fargate<br>（5 GiB 超の<br>ハッシュ、<br>コピー）",
        "en": "AWS Fargate<br>(hash and copy,<br>over 5 GiB)",
    },
    "adf_dynamodb": {
        "ja": "Amazon<br>DynamoDB<br>（状態の記録）",
        "en": "Amazon<br>DynamoDB<br>(state)",
    },
    "adf_calls_edge": {
        "ja": "CopyObject、DeleteObject、<br>HeadObject",
        "en": "CopyObject, DeleteObject,<br>HeadObject",
    },
    "adf_copy_edge": {
        "ja": "チェックサム付きの<br>サーバー側コピー",
        "en": "Server-side copy<br>with a checksum",
    },
    "adf_second_edge": {
        "ja": "2 つ目のコピー<br>（任意）",
        "en": "Second copy<br>(optional)",
    },
    "adf_archive_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（S3 Glacier のストレージクラス）",
        "en": "Amazon S3 bucket<br>(S3 Glacier storage class)",
    },
    "adf_second_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（2 つ目のコピー）",
        "en": "Amazon S3 bucket<br>(second copy)",
    },
    "adf_note": {
        "ja": "既定では最終更新時刻（MTIME）で選ぶ。最終アクセス時刻（ATIME）で選ぶ場合だけ、ONTAP REST API を使う。<br>2 つ目のバケットへのコピーは任意で、ボリューム上のコピー元のファイルを取り除くのは、承認と整合性チェックの結果が揃ったファイルだけ。",
        "en": "By default, files are selected by last modification time (MTIME). Selection by last access time (ATIME) uses the ONTAP REST API and is optional. The second bucket is optional. Source files on the volume are removed only when they have an approval and a matching integrity check.",
    },
    "ifb_frame": {
        "ja": "AWS Step Functions が順に呼ぶ: 一覧 → 承認（任意）→ 復元 → コピー → 整合性チェック",
        "en": "AWS Step Functions calls in order: list, approve (optional), restore, copy, integrity check",
    },
    "ifb_lambda_check": {
        "ja": "AWS Lambda<br>（5 GiB 以下の<br>読み戻し）",
        "en": "AWS Lambda<br>(read back,<br>up to 5 GiB)",
    },
    "ifb_fargate": {
        "ja": "AWS Fargate<br>（5 GiB 超の<br>コピー、<br>読み戻し）",
        "en": "AWS Fargate<br>(copy and read<br>back, over 5 GiB)",
    },
    "ifb_calls_edge": {
        "ja": "CopyObject、読み戻し",
        "en": "CopyObject, read back",
    },
    "ifb_copy_edge": {
        "ja": "S3 Glacier は<br>復元してから<br>コピー",
        "en": "S3 Glacier:<br>restore first,<br>then copy",
    },
    "ifb_exists_edge": {
        "ja": "キーが既にあれば、EXISTS と<br>記録し、上書きしない",
        "en": "If the key exists, it is recorded<br>as EXISTS and not overwritten",
    },
    "ifb_source_bucket": {
        "ja": "Amazon S3 汎用バケット<br>（取り込み元）",
        "en": "Amazon S3 bucket<br>(source)",
    },
    "ifb_note": {
        "ja": "コピーの後、所有者とモードは、POSIX メタデータから作る再付与スクリプトで NFS から付け直す。元のオブジェクトも Access Points のファイルも削除しない。",
        "en": "After the copy, owner and mode are re-applied over NFS with a script built from the POSIX metadata. Neither the source objects nor the files on the access point are deleted.",
    },
    "region_source": {
        "ja": "ap-northeast-1（東京）",
        "en": "ap-northeast-1 (Tokyo)",
    },
    "region_dest": {
        "ja": "ap-northeast-3（大阪）",
        "en": "ap-northeast-3 (Osaka)",
    },
    # Folded to two lines rather than set smaller. At FONT_BODY the single line is about 220px
    # against an 80px icon, which pushes the neighbouring label out of its own column; the naming
    # rule allows two lines and forbids breaking mid-word, so the break goes at the space.
    "fsx_source": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "fsx_dest": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "aws_backup": {"ja": "AWS Backup", "en": "AWS Backup"},
    "volume_rw": {"ja": "RW ボリューム", "en": "RW volume"},
    "volume_restored": {"ja": "新規ボリューム", "en": "New volume"},
    "backup": {"ja": "ボリュームバックアップ", "en": "Volume backup"},
    "backup_copy": {
        "ja": "バックアップのコピー",
        "en": "Backup copy",
    },
    "vault": {
        "ja": "バックアップボールト",
        "en": "Backup vault",
    },
    # The point of the whole figure: this area holds nothing until a recovery starts.
    "recovery_frame": {
        "ja": "復旧するときに作る（平常時は存在しない）",
        "en": "Created when recovering (absent day to day)",
    },
    "create_backup": {"ja": "CreateBackup", "en": "CreateBackup"},
    "copy_backup": {"ja": "CopyBackup", "en": "CopyBackup"},
    "backup_plan": {
        "ja": "バックアッププラン",
        "en": "Backup plan",
    },
    "copy_rule": {"ja": "コピールール", "en": "Copy rule"},
    "restore": {
        "ja": "CreateVolumeFromBackup",
        "en": "CreateVolumeFromBackup",
    },
    # AWS Backup restores through its own StartRestoreJob, and it lands on the same requirement:
    # an existing file system and SVM in the destination Region, and a new volume. Drawing both
    # arrows into one frame is the point — the constraint is not specific to the native path.
    "restore_backup_svc": {
        "ja": "AWS Backup のリストア",
        "en": "Restore via AWS Backup",
    },
    # --- qos-burst-two-plane ---------------------------------------------------------------------
    # The shared service mark. Folded to two lines for the same column-width reason as fsx_source.
    "fsx_shared": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    # The AWS management plane. Two lines: the console and the AWS API are one plane, and the single
    # line runs wider than the box without buying anything.
    "aws_plane": {
        "ja": "AWS Management Console /<br>FSx for ONTAP AWS API",
        "en": "AWS Management Console /<br>FSx for ONTAP AWS API",
    },
    # The in-VPC client. The service name leads; the role is a second-line qualifier, never the
    # label on its own.
    "ec2_client": {
        "ja": "Amazon EC2<br>（VPC 内クライアント / 踏み台）",
        "en": "Amazon EC2<br>(in-VPC client / bastion)",
    },
    "ontap_api": {"ja": "ONTAP REST / CLI", "en": "ONTAP REST / CLI"},
    # The claim the whole figure makes: the AWS plane has no parameter for burst.
    "no_burst": {
        "ja": "burst 設定パラメータなし",
        "en": "no burst parameter",
    },
    "burst_settable": {
        "ja": "burst 設定可（REST / CLI）",
        "en": "burst settable (REST / CLI)",
    },
    "two_plane_notes": {
        "ja": (
            "<b>補足</b><br>"
            "※1 QoS ポリシーグループとそのバースト設定は ONTAP 管理面の管轄。"
            "AWS 管理面（コンソール / FSx for ONTAP API）には対応するパラメータがない。<br>"
            "※2 分岐点: AWS 管理面はファイルシステムと SVM を作る。"
            "QoS の設定・変更は VPC 内から ONTAP REST / CLI で行う。"
        ),
        "en": (
            "<b>Notes</b><br>"
            "*1 QoS policy groups and their burst settings live in the ONTAP management "
            "plane. The AWS plane (console / FSx for ONTAP API) has no matching parameter.<br>"
            "*2 Split point: the AWS plane creates the file system and SVM. QoS is set and "
            "changed from inside the VPC via ONTAP REST / CLI."
        ),
    },
    # --- qos-ceiling-use-cases -------------------------------------------------------------------
    "ec2_workload": {
        "ja": "Amazon EC2<br>（Oracle / SAP / SQL Server）",
        "en": "Amazon EC2<br>(Oracle / SAP / SQL Server)",
    },
    "cloudwatch": {"ja": "Amazon CloudWatch", "en": "Amazon CloudWatch"},
    "lambda": {"ja": "AWS Lambda", "en": "AWS Lambda"},
    "eventbridge": {"ja": "Amazon EventBridge", "en": "Amazon EventBridge"},
    "protocols": {"ja": "NFS / iSCSI / SMB", "en": "NFS / iSCSI / SMB"},
    "throughput_metrics": {
        "ja": "スループット監視",
        "en": "throughput metrics",
    },
    # Folded to two lines: the horizontal gap between the Lambda icon and the FSx icon is narrower
    # than the single line, which otherwise rode over one icon or the other.
    "qos_automation": {
        "ja": "QoS 自動設定<br>（ONTAP REST）",
        "en": "QoS automation<br>(ONTAP REST)",
    },
    "use_case_notes": {
        "ja": (
            "<b>補足</b><br>"
            "※1 マルチテナント SaaS: QoS を入れ子で適用する（SVM → ボリューム → qtree）。"
            "テナント境界ごとに ceiling と burst を分けて割り当てる。<br>"
            "※2 ユースケースの対応付けは設計パターン（hypothesis）であり、"
            "出典のある導入事例ではない。"
        ),
        "en": (
            "<b>Notes</b><br>"
            "*1 Multi-tenant SaaS: apply QoS nested (SVM -&gt; volume -&gt; qtree), assigning "
            "ceiling and burst per tenant boundary.<br>"
            "*2 The use-case mappings are design patterns (hypothesis), not cited field "
            "deployments."
        ),
    },
    # --- gcp-fsx-ontap figures ------------------------------------------------------------------
    "gcp_cloud": {"ja": "Google Cloud", "en": "Google Cloud"},
    "gcp_vpc": {"ja": "Google Cloud VPC", "en": "Google Cloud VPC"},
    "aws_vpc": {"ja": "Amazon VPC", "en": "Amazon VPC"},
    "gcp_client": {
        "ja": "Compute Engine<br>検証クライアント",
        "en": "Compute Engine<br>validation client",
    },
    "gcp_vpn": {"ja": "Cloud VPN", "en": "Cloud VPN"},
    "gcp_router": {"ja": "Cloud Router", "en": "Cloud Router"},
    "gcnv_storage": {
        "ja": "Google Cloud NetApp Volumes<br>SVM / volume",
        "en": "Google Cloud NetApp Volumes<br>SVM / volume",
    },
    "aws_vpn": {"ja": "AWS Site-to-Site VPN", "en": "AWS Site-to-Site VPN"},
    "fsx_cloud": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "nfs_path": {"ja": "NFS 検証経路", "en": "NFS validation path"},
    "peering": {
        "ja": "Cluster / SVM peering<br>双方向の state 確認",
        "en": "Cluster / SVM peering<br>bilaterally verified state",
    },
    "overview_stop": {
        "ja": "Open: 未検証の provider operation は実行しない",
        "en": "Open: do not run unverified provider operations",
    },
    "direction_forward": {
        "ja": "SnapMirror: FSx for ONTAP → Google Cloud NetApp Volumes",
        "en": "SnapMirror: FSx for ONTAP → Google Cloud NetApp Volumes",
    },
    "direction_overview": {
        "ja": "SnapMirror / Reverse Resync / FlexCache<br>方向別の図を参照",
        "en": "SnapMirror / Reverse Resync / FlexCache<br>see direction figures",
    },
    "direction_reverse": {
        "ja": "Reverse Resync: Google Cloud NetApp Volumes → FSx for ONTAP",
        "en": "Reverse Resync: Google Cloud NetApp Volumes → FSx for ONTAP",
    },
    "direction_flex_forward": {
        "ja": "FlexCache: FSx for ONTAP origin → Google Cloud NetApp Volumes cache",
        "en": "FlexCache: FSx for ONTAP origin → Google Cloud NetApp Volumes cache",
    },
    "direction_flex_reverse": {
        "ja": "FlexCache: Google Cloud NetApp Volumes origin → FSx for ONTAP cache",
        "en": "FlexCache: Google Cloud NetApp Volumes origin → FSx for ONTAP cache",
    },
    "direction_open": {
        "ja": "Open: creation interface / post-state 未検証",
        "en": "Open: creation interface / post-state unverified",
    },
    "origin_fsx": {
        "ja": "Origin<br>Amazon FSx for NetApp ONTAP",
        "en": "Origin<br>Amazon FSx for NetApp ONTAP",
    },
    "origin_gcnv": {
        "ja": "Origin<br>Google Cloud NetApp Volumes",
        "en": "Origin<br>Google Cloud NetApp Volumes",
    },
    "cache_fsx": {
        "ja": "Cache<br>Amazon FSx for NetApp ONTAP",
        "en": "Cache<br>Amazon FSx for NetApp ONTAP",
    },
    "vpn_bgp": {"ja": "VPN / BGP", "en": "VPN / BGP"},
    "route_state": {"ja": "route state", "en": "route state"},
    "initiate_accept": {"ja": "initiate / accept", "en": "initiate / accept"},
    "bilateral_state": {"ja": "bilateral state", "en": "bilateral state"},
    "see_direction_figures": {"ja": "方向別の図を参照", "en": "see direction figures"},
    "state_content": {"ja": "state / content", "en": "state / content"},
    "nfs_2049": {"ja": "NFS / 2049", "en": "NFS / 2049"},
    "source_to_target": {"ja": "source → target", "en": "source → target"},
    "post_state": {"ja": "post-state", "en": "post-state"},
    "cache_gcnv": {
        "ja": "Cache<br>Google Cloud NetApp Volumes",
        "en": "Cache<br>Google Cloud NetApp Volumes",
    },
    # --- genomics-hpc-data-layers ---------------------------------------------------------------
    # The figure makes one claim: data sits in three layers with different roles, and a managed
    # object store does not replace the POSIX shared layer. Each label leads with the official
    # service name; the role is a second-line qualifier, per the naming rule.
    "onprem_ontap": {
        "ja": "オンプレミスの<br>NetApp ONTAP",
        "en": "On-premises<br>NetApp ONTAP",
    },
    "fsx_shared_layer": {
        "ja": "Amazon FSx for NetApp ONTAP<br>（POSIX 共有ファイル層）",
        "en": "Amazon FSx for NetApp ONTAP<br>(POSIX shared file layer)",
    },
    "healthomics_store": {
        "ja": "AWS HealthOmics<br>（run storage を内蔵）",
        "en": "AWS HealthOmics<br>(run storage built in)",
    },
    "s3_tables_query": {
        "ja": "Amazon S3 Tables<br>（構造化バリアントのクエリ）",
        "en": "Amazon S3 Tables<br>(structured variant queries)",
    },
    "agentcore_agent": {
        "ja": "Amazon Bedrock AgentCore<br>（解釈エージェント）",
        "en": "Amazon Bedrock AgentCore<br>(interpretation agent)",
    },
    "mobility_snapmirror": {
        "ja": "FlexCache<br>または SnapMirror",
        "en": "FlexCache<br>or SnapMirror",
    },
    "outside_run_frame": {
        "ja": "run の外側（共有ファイル層を自分で用意する側）",
        "en": "Outside a run (you supply the shared file layer)",
    },
    "managed_run_frame": {
        "ja": "マネージドな解析（共有ファイルシステムはサービスが提供）",
        "en": "Managed analysis (the service supplies the shared file system)",
    },
    "s3_access_point_input": {
        "ja": "Amazon S3 Access Points<br>（S3 API で同じデータを読む）",
        "en": "Amazon S3 Access Points<br>(same data over the S3 API)",
    },
    "via_access_points": {
        "ja": "S3 Access Points 経由<br>（Cache には付けられない）",
        "en": "via S3 Access Points<br>(not on a Cache)",
    },
    "vcf_to_tables": {
        "ja": "VCF → 構造化テーブル",
        "en": "VCF -&gt; structured tables",
    },
    "query_variants": {
        "ja": "バリアントをクエリ",
        "en": "query variants",
    },
    "genomics_notes": {
        "ja": (
            "<b>補足</b><br>"
            "※1 共有ファイル層の置き場は run の外側<br>"
            "AWS HealthOmics の run は共有ファイルシステム（run storage）をサービスが提供する。"
            "FSx for ONTAP が入るのは、共有層を自分で用意する基盤（AWS Batch の EC2 起動タイプ、"
            "自前の HPC、オンプレミス）側。<br>"
            "※2 2 つの枠は線で結んでいない<br>"
            "HealthOmics の入出力は S3 の URI で、FSx for ONTAP の S3 Access Points を指定できる"
            "記載は AWS の文書にない。run の内側へのマウントも文書になく、試されていない。<br>"
            "※3 他クラウドの ONTAP サービスとの FlexCache は、公式ドキュメントに記載はあるが実機の公開記録がない"
        ),
        "en": (
            "<b>Notes</b><br>"
            "*1 The shared file layer sits outside a run<br>"
            "An AWS HealthOmics run gets its shared file system (run storage) from the service. "
            "FSx for ONTAP is a candidate where you supply the shared layer (AWS Batch on EC2, "
            "your own HPC, on premises).<br>"
            "*2 The two frames are deliberately not joined<br>"
            "HealthOmics run inputs and outputs are S3 URIs, and AWS's documents do not show an "
            "FSx for ONTAP S3 Access Point accepted there. Mounting a file system inside a run "
            "is not documented either, and has not been tried.<br>"
            "*3 FlexCache with a non-AWS ONTAP service: documented by the vendors, no published test record"
        ),
    },
    # --- ai-hpc-cross-cloud-mobility ------------------------------------------------------------
    # Reuses the Google Cloud NetApp Volumes/FSx mobility framing of the gcp-fsx figures, lifted to the cross-cloud
    # analytics context: write path local, cross-cloud dependency on the read side.
    "flexcache_fetch": {
        "ja": "FlexCache<br>（必要分を取得）",
        "en": "FlexCache<br>(fetch on demand)",
    },
    "snapmirror_replicate": {
        "ja": "SnapMirror<br>（複製）",
        "en": "SnapMirror<br>(replicate)",
    },
    "serve_s3": {
        "ja": "break せず<br>S3 API で読む",
        "en": "S3 API read,<br>no break",
    },
    "flexcache_row_frame": {
        "ja": "読み取りを近づける: FlexCache（Cache に S3 Access Points は付けられない）※1 ※2",
        "en": "Bring reads closer: FlexCache (no S3 Access Point on a Cache) *1 *2",
    },
    "snapmirror_row_frame": {
        "ja": "S3 API で読ませる: SnapMirror の宛先に S3 Access Points ※1",
        "en": "Serve over S3: S3 Access Point on a SnapMirror destination *1",
    },
    "crosscloud_frame": {
        "ja": "他クラウドの ONTAP サービスとの FlexCache ※3",
        "en": "FlexCache with a non-AWS ONTAP service *3",
    },
    "mob_onprem_cluster": {
        "ja": "NetApp ONTAP<br>（クラスタ）",
        "en": "NetApp ONTAP<br>(cluster)",
    },
    "mob_fsx_title": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "mob_vol_src": {
        "ja": "ボリューム<br>（SnapMirror 元）",
        "en": "Volume<br>(SnapMirror source)",
    },
    "mob_vol_dst": {
        "ja": "ボリューム<br>（SnapMirror の宛先）",
        "en": "Volume<br>(SnapMirror destination)",
    },
    "mob_vol_cache_files": {
        "ja": "ボリューム（Cache）<br>NFS / SMB で読む",
        "en": "Volume (Cache)<br>read over NFS / SMB",
    },
    "mob_vol_cache_nfs": {
        "ja": "ボリューム（Cache）<br>NFS で読む",
        "en": "Volume (Cache)<br>read over NFS",
    },
    "mob_ap": {"ja": "Amazon S3<br>Access Points", "en": "Amazon S3<br>Access Points"},
    "mob_flex_a": {
        "ja": "FlexCache（VPN 経由）<br>実機で 3 日、各 1 回",
        "en": "FlexCache (over VPN)<br>real system, 3 days, once each",
    },
    "mob_flex_b": {
        "ja": "FlexCache（VPN 経由、NFS）<br>実機で 1 回",
        "en": "FlexCache (over VPN, NFS)<br>real system, once",
    },
    "crosscloud_open": {
        "ja": "線を引かない向き: Azure NetApp Files との FlexCache（実機の公開記録なし）",
        "en": "Not drawn (FlexCache with Azure NetApp Files): documented by the vendors, no published test record",
    },
    "mobility_notes": {
        "ja": (
            "<b>補足</b><br>"
            "※1 書き込みはローカル、クロスな依存は読み取り側<br>"
            "書き込み経路にクロスクラウド依存を入れると、取り込みが相手の API に結合する。<br>"
            "※2 FlexCache の Cache は S3 Access Points を付けられない<br>"
            "S3 API で読ませるなら SnapMirror の宛先を使う。<br>"
            "※3 他クラウドとの線は、実機で測った向きだけ<br>"
            "どちらも HA VPN 経由。FSx for ONTAP を Origin、Google Cloud NetApp Volumes を Cache とする向きは 3 日、各 1 回。"
            "<br>Google Cloud NetApp Volumes を Origin、FSx for ONTAP を Cache とする向きは NFS で 1 回。<br>"
            "Azure NetApp Files との FlexCache は公式ドキュメントに記載はあるが、実機の公開記録がなく、線を引いていない。<br>"
            "ネットワーク到達性と FlexCache の成立は別の問い。"
        ),
        "en": (
            "<b>Notes</b><br>"
            "*1 Write local, put the cross-cloud dependency on the read side<br>"
            "A write path that crosses clouds couples ingest to the remote API.<br>"
            "*2 A FlexCache Cache cannot take an S3 Access Point<br>"
            "To serve over the S3 API, use a SnapMirror destination.<br>"
            "*3 A line to a non-AWS service only where it was tested<br>"
            "Both over HA VPN. FSx for ONTAP as Origin and Google Cloud NetApp Volumes as Cache: 3 days, once each. "
            "Google Cloud NetApp Volumes as Origin and FSx for ONTAP as Cache: once, over NFS.<br>"
            "FlexCache with Azure NetApp Files is documented by the vendors with no published test record, "
            "so no line is drawn.<br>"
            "Reachability is not a working FlexCache."
        ),
    },
    # --- third-generation file systems (fsx-third-generation-overview) ---
    "region_use1": {
        "ja": "us-east-1（バージニア北部）",
        "en": "us-east-1 (N. Virginia)",
    },
    "ec2_nas_client": {
        "ja": "Amazon EC2<br>（クライアント）",
        "en": "Amazon EC2<br>(client)",
    },
    "fsx_maz3": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>Multi-AZ 3（1 HA ペア）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>Multi-AZ 3 (1 HA pair)",
    },
    "fsx_saz3": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>Single-AZ 3（1〜12 HA ペア）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>Single-AZ 3 (1-12 HA pairs)",
    },
    "nas_protocols": {"ja": "NFS / SMB / iSCSI", "en": "NFS / SMB / iSCSI"},
    "gen3_notes": {
        "ja": (
            "<b>上限（ドキュメント記載）</b><br>"
            "1 HA ペア:<br>18,432 MBps<br>720,000 SSD IOPS<br>"
            "Single-AZ 3、12 HA ペア:<br>221,184 MBps<br>8,640,000 SSD IOPS<br><br>"
            "<b>デプロイできた<br>リージョン</b><br>"
            "us-east-1<br>us-east-2<br>us-west-2<br>（2026-11-22 時点）<br><br>"
            "<b>単価</b><br>第 2 世代と同じ"
        ),
        "en": (
            "<b>Limits (documented)</b><br>"
            "One HA pair:<br>18,432 MBps<br>720,000 SSD IOPS<br>"
            "Single-AZ 3, 12 pairs:<br>221,184 MBps<br>8,640,000 SSD IOPS<br><br>"
            "<b>Regions where it<br>could be deployed</b><br>"
            "us-east-1<br>us-east-2<br>us-west-2<br>(as of 2026-11-22)<br><br>"
            "<b>Unit prices</b><br>Same as generation 2"
        ),
    },
    # --- console SnapMirror and the management planes (fsx-console-snapmirror-planes) ---
    "console_box": {
        "ja": "AWS マネジメント<br>コンソール",
        "en": "AWS Management<br>Console",
    },
    "fsx_sm_source": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>（送信元）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>(source)",
    },
    "fsx_sm_destination": {
        "ja": "Amazon FSx for<br>NetApp ONTAP<br>（宛先）",
        "en": "Amazon FSx for<br>NetApp ONTAP<br>(destination)",
    },
    "ec2_admin": {
        "ja": "Amazon EC2<br>（管理用）",
        "en": "Amazon EC2<br>(administration)",
    },
    "fsx_api_console": {
        "ja": "Amazon FSx API",
        "en": "Amazon FSx API",
    },
    "snapmirror_edge": {"ja": "SnapMirror", "en": "SnapMirror"},
    "ontap_cli_rest": {"ja": "ONTAP CLI / REST API", "en": "ONTAP CLI / REST API"},
    "planes_notes": {
        "ja": (
            "<b>コンソールの画面</b><br>"
            "・クラスターピア<br>・SVM ピア<br>　（両側に作る）<br>"
            "・SnapMirror ポリシー<br>・SnapMirror 関係<br>・スナップショット<br>　ポリシー<br><br>"
            "<b>公開（2026-11-23）</b><br>Amazon FSx API<br>AWS CLI・SDK<br>AWS CloudFormation<br><br>"
            "<b>自動化の経路</b><br>AWS CLI・SDK・<br>CloudFormation、<br>ONTAP CLI / REST API"
        ),
        "en": (
            "<b>Console screens</b><br>"
            "- Cluster peers<br>- SVM peers<br>&nbsp;&nbsp;(one per side)<br>"
            "- SnapMirror policies<br>- SnapMirror<br>&nbsp;&nbsp;relationships<br>"
            "- Snapshot policies<br><br>"
            "<b>Published (2026-11-23)</b><br>Amazon FSx API<br>AWS CLI, SDKs<br>AWS CloudFormation<br><br>"
            "<b>Automation paths</b><br>AWS CLI, SDKs,<br>CloudFormation,<br>ONTAP CLI / REST API"
        ),
    },
    # --- S3 API in, files out: FSx for ONTAP S3 Access Points vs S3 Files (s3api-in-files-out-ab) ---
    "ab_a_frame": {
        "ja": "正本をボリュームに置く構成（S3 Access Points で FSx for ONTAP に書く）",
        "en": "Source of truth on the volume (written to FSx for ONTAP through S3 Access Points)",
    },
    "ab_b_frame": {
        "ja": "正本をバケットに置く構成（S3 Files で読む）",
        "en": "Source of truth in the bucket (read through S3 Files)",
    },
    "ec2_s3api_writer": {
        "ja": "Amazon EC2<br>（S3 API で書く）",
        "en": "Amazon EC2<br>(writes over S3 API)",
    },
    "ec2_nfs_reader": {
        "ja": "Amazon EC2<br>（同じ EC2 が<br>数 ms で読める）",
        "en": "Amazon EC2<br>(same instance,<br>reads within ms)",
    },
    "ec2_nfs_only_reader": {
        "ja": "Amazon EC2<br>（同じ EC2 が<br>NFS で読む）",
        "en": "Amazon EC2<br>(same instance,<br>reads over NFS)",
    },
    "putobject_edge": {"ja": "PutObject", "en": "PutObject"},
    "nfs_any_edge": {
        "ja": "NFS v3 / v4.1 / v4.2<br>SMB 3.0 / 3.1.1",
        "en": "NFS v3 / v4.1 / v4.2<br>SMB 3.0 / 3.1.1",
    },
    "s3files_import_edge": {
        "ja": "p50 約 1.5 秒で<br>取り込み",
        "en": "Imported in<br>about 1.5 s (p50)",
    },
    "nfs4_edge": {"ja": "NFSv4.1 / 4.2", "en": "NFSv4.1 / 4.2"},
    # --- S3 Files and S3 Access Points joined by server-side copy (s3files-s3ap-copy-bridge) ---
    "bridge_out_frame": {
        "ja": "S3 Files で書いたファイルをボリュームへ",
        "en": "From S3 Files to a volume",
    },
    "bridge_in_frame": {
        "ja": "ボリュームのファイルを S3 Files で読む",
        "en": "From a volume to S3 Files",
    },
    "ec2_linux_nfs4": {
        "ja": "Amazon EC2<br>（Linux、NFSv4）",
        "en": "Amazon EC2<br>(Linux, NFSv4)",
    },
    "s3_files_fs": {"ja": "Amazon S3<br>Files", "en": "Amazon S3<br>Files"},
    "export_edge": {
        "ja": "実測 約 64 秒で<br>エクスポート",
        "en": "Exported after<br>64 s, measured",
    },
    "copy_edge": {"ja": "CopyObject", "en": "CopyObject"},
    "import_edge": {
        "ja": "p50 約 1.1〜1.6 秒で<br>読める",
        "en": "Readable in<br>1.1 to 1.6 s (p50)",
    },
    # --- server-side copy with S3 Access Points and archive classes (s3ap-server-side-copy-archive) ---
    "archive_out_frame": {
        "ja": "書き出し: ボリューム → バケット",
        "en": "Copy out: volume to bucket",
    },
    "archive_back_frame": {
        "ja": "取り込み: バケット → ボリューム",
        "en": "Copy in: bucket to volume",
    },
    "fsx_copy_volume": {
        "ja": "Amazon FSx for<br>NetApp ONTAP",
        "en": "Amazon FSx for<br>NetApp ONTAP",
    },
    "s3ap_copy": {
        "ja": "Amazon S3<br>Access Points",
        "en": "Amazon S3<br>Access Points",
    },
    "s3_copy_bucket": {
        "ja": "Amazon S3<br>（汎用バケット）",
        "en": "Amazon S3<br>(general purpose bucket)",
    },
    "copy_out_edge": {
        "ja": "CopyObject /<br>UploadPartCopy",
        "en": "CopyObject /<br>UploadPartCopy",
    },
    "copy_back_edge": {
        "ja": "CopyObject<br>（2 クラスは<br>復元の後）",
        "en": "CopyObject<br>(2 classes:<br>restore first)",
    },
    "archive_notes": {
        "ja": (
            "<b>書き出せたクラス</b><br>"
            "汎用バケットの<br>8 つすべて<br><br>"
            "<b>そのまま取り込めた</b><br>"
            "・S3 Standard<br>・S3 Standard-IA<br>・S3 One Zone-IA<br>・S3 Intelligent-Tiering<br>"
            "・S3 Glacier Instant<br>　Retrieval<br>・S3 Reduced<br>　Redundancy<br><br>"
            "<b>先に復元が要る</b><br>"
            "・S3 Glacier Flexible<br>　Retrieval<br>・S3 Glacier Deep Archive<br><br>"
            "<b>コピー先がボリューム</b><br>SSE-FSX と FSX_ONTAP<br>のみ<br><br>"
            "2026-11-24 実測<br>（ap-northeast-1）"
        ),
        "en": (
            "<b>Copied out to</b><br>"
            "All eight general<br>purpose classes<br><br>"
            "<b>Copied in directly</b><br>"
            "- S3 Standard<br>- S3 Standard-IA<br>- S3 One Zone-IA<br>- S3 Intelligent-Tiering<br>"
            "- S3 Glacier Instant<br>&nbsp;&nbsp;Retrieval<br>- S3 Reduced<br>&nbsp;&nbsp;Redundancy<br><br>"
            "<b>Restore first</b><br>"
            "- S3 Glacier Flexible<br>&nbsp;&nbsp;Retrieval<br>- S3 Glacier Deep Archive<br><br>"
            "<b>Volume as destination</b><br>SSE-FSX and FSX_ONTAP<br>only<br><br>"
            "Measured 2026-11-24<br>(ap-northeast-1)"
        ),
    },
}

# There is deliberately no `note` label, and no Note shape below. The figure used to carry a nine
# line 補足 box, which was the densest text in the image and the least suited to being one: it was
# the first thing to become illegible when the image was scaled into a reader's column, it cannot be
# searched, selected or reached by a screen reader, and every measured figure in it had to be kept
# in step with the same figure in the prose by hand. All of it already appears in
# `docs/ja/domains/data-protection/notes/backup-copies-across-regions-and-accounts.md`, so moving it
# out removed a duplicate rather than a fact. Removing the mechanism as well as the content is the
# point — a `Note` shape left in place is an invitation to put the next wall of text into a picture.

# --- cross-cloud FlexCache figures (FSx for ONTAP Origin, Google Cloud NetApp Volumes Cache over HA VPN) ---------------
# Five figures for the post on FlexCache between FSx for ONTAP and Google Cloud NetApp Volumes.
# ONTAP resources are drawn the way the AWS documentation draws them: a cluster frame (the file
# system, or the storage pool on the other cloud) holding a dotted SVM frame, which holds the
# volumes and the endpoints. A peer is a relationship made on both sides, so it is one line with an
# arrowhead at each end between the two things it joins. NetApp's own marks are not used: their
# terms of use were not readable when the figures were drawn. The ONTAP elements on the Google
# Cloud side take general-purpose icons, never an AWS resource icon.
LEGEND_ROWS = {
    "flow": {
        "ja": "→ データまたは要求の流れ（両端に矢印がある線は双方向）",
        "en": "→ Data or request flow (a line with an arrowhead at both ends is two-way)",
    },
    "route": {
        "ja": "FlexCache の矢印 = Origin から Cache への関係。通信は intercluster LIF から VPN を通る",
        "en": "FlexCache arrow = the Origin-to-Cache relationship. The traffic goes from the intercluster LIF through the VPN",
    },
    "peer": {
        "ja": "↔ ピアリングの関係（両側に作る）。SVM ピア（層 2）は、クラスタピア（層 1）の後に作る",
        "en": "↔ Peering relationship (created on both sides). The SVM peer (layer 2) is created after the cluster peer (layer 1)",
    },
    "passphrase": {
        "ja": "同じパスフレーズの値を、AWS Secrets Manager と Google Secret Manager に置く",
        "en": "The same passphrase value is stored in AWS Secrets Manager and Google Secret Manager",
    },
    "frames_vpc": {
        "ja": "実線の枠 = クラウド、VPC、ONTAP クラスタ。橙の点線の枠 = SVM（ストレージ仮想マシン）",
        "en": "Solid frame = cloud, VPC, ONTAP cluster. Orange dotted frame = SVM (storage virtual machine)",
    },
    "frames": {
        "ja": "実線の枠 = クラウド、ONTAP クラスタ。橙の点線の枠 = SVM（ストレージ仮想マシン）",
        "en": "Solid frame = cloud, ONTAP cluster. Orange dotted frame = SVM (storage virtual machine)",
    },
    "lif": {
        "ja": "地球のアイコン = LIF（論理インターフェース。接続先のアドレスを持つ）",
        "en": "Globe icon = LIF (logical interface, the address clients connect to)",
    },
    "plain": {
        "ja": "矢印のない線 = 説明の箱と、その説明が指す要素を結ぶ線",
        "en": "Line without an arrowhead = joins a note to the element it describes",
    },
}


def _legend(*rows: str) -> dict[str, str]:
    head = {"ja": "凡例", "en": "Legend"}
    return {
        lang: f"<b>{head[lang]}</b><br>"
        + "<br>".join(LEGEND_ROWS[r][lang] for r in rows)
        for lang in ("ja", "en")
    }


LABELS.update(
    {
        "cc_legend_overview": _legend("flow", "route", "frames_vpc", "lif"),
        "cc_legend_peering": _legend("peer", "passphrase", "frames", "lif"),
        "cc_legend_paths": _legend("flow", "frames"),
        "cc_legend_smb": _legend("flow", "plain", "frames"),
        "cc_legend_dep": {
            "ja": (
                "<b>凡例</b><br>"
                "→ 前提（矢印の元）と、それを前提に作るもの（矢印の先）<br>"
                "角丸の枠 = アイコンのないリソースと設定"
            ),
            "en": (
                "<b>Legend</b><br>"
                "→ Prerequisite (arrow tail) and what is built on it (arrowhead)<br>"
                "Rounded box = a resource or setting with no icon"
            ),
        },
        # --- shared frames, badges and resources ---
        "cc_gcp_frame": {
            "ja": "Google Cloud（asia-northeast1）",
            "en": "Google Cloud (asia-northeast1)",
        },
        "cc_fsx_title": {
            "ja": "Amazon FSx for<br>NetApp ONTAP<br>（ファイルシステム）",
            "en": "Amazon FSx for<br>NetApp ONTAP<br>(file system)",
        },
        "cc_gcnv_title": {
            "ja": "Google Cloud<br>NetApp Volumes<br>（ONTAP モード）",
            "en": "Google Cloud<br>NetApp Volumes<br>(ONTAP mode)",
        },
        "cc_svm": {"ja": "SVM", "en": "SVM"},
        "cc_dlif": {
            "ja": "データ LIF<br>（NFS・SMB）",
            "en": "Data LIF<br>(NFS, SMB)",
        },
        "cc_ilif": {"ja": "Intercluster<br>LIF", "en": "Intercluster<br>LIF"},
        "cc_vol_origin": {"ja": "ボリューム<br>（Origin）", "en": "Volume<br>(Origin)"},
        "cc_vol_cache": {"ja": "ボリューム<br>（Cache）", "en": "Volume<br>(Cache)"},
        "cc_aws_vpn": {
            "ja": "AWS Site-to-Site<br>VPN",
            "en": "AWS Site-to-Site<br>VPN",
        },
        "cc_gcp_vpn": {"ja": "Cloud VPN<br>（HA VPN）", "en": "Cloud VPN<br>(HA VPN)"},
        "cc_gce": {
            "ja": "Compute Engine<br>（クライアント）",
            "en": "Compute Engine<br>(client)",
        },
        # --- overview ---
        "cc_e_flex": {
            "ja": "FlexCache<br>（Origin から Cache へ）",
            "en": "FlexCache<br>(Origin to Cache)",
        },
        "cc_e_tunnel": {
            "ja": "トンネル 4 本<br>（BGP）",
            "en": "4 tunnels<br>(BGP)",
        },
        # --- peering layers ---
        "cc_e_peer_cluster": {
            "ja": "① クラスタピア（層 1）<br>同じパスフレーズ",
            "en": "1. Cluster peer (layer 1)<br>same passphrase",
        },
        "cc_e_peer_svm": {
            "ja": "② SVM ピア（層 2）<br>用途は FlexCache<br>① の後に作る",
            "en": "2. SVM peer (layer 2)<br>for FlexCache<br>created after 1",
        },
        # --- prerequisites ---
        "cc_d_psa": {
            "ja": "<b>プライベート<br>サービス アクセス</b><br>範囲は /20",
            "en": "<b>Private services<br>access</b><br>The range is a /20",
        },
        "cc_d_pool": {
            "ja": "<b>ストレージ プール</b><br>ONTAP モード<br>1024 GiB",
            "en": "<b>Storage pool</b><br>ONTAP mode<br>1024 GiB",
        },
        "cc_d_vpn": {
            "ja": "Cloud VPN（HA VPN）<br>トンネル 4 本、BGP",
            "en": "Cloud VPN (HA VPN)<br>4 tunnels, BGP",
        },
        "cc_d_router": {
            "ja": "Cloud Router ※1<br>（カスタム アドバタイズ）",
            "en": "Cloud Router *1<br>(custom advertisement)",
        },
        "cc_d_cpeer": {
            "ja": (
                "<b>クラスタピア</b><br>"
                "両側に作る<br>"
                "同じパスフレーズを<br>"
                "AWS Secrets Manager と<br>"
                "Google Secret Manager<br>"
                "に置く"
            ),
            "en": (
                "<b>Cluster peer</b><br>"
                "Created on both sides<br>"
                "The same passphrase in<br>"
                "AWS Secrets Manager and<br>"
                "Google Secret Manager"
            ),
        },
        "cc_d_speer": {
            "ja": "<b>SVM ピア</b><br>両側に作る<br>用途は<br>FlexCache",
            "en": "<b>SVM peer</b><br>Created on<br>both sides<br>For FlexCache",
        },
        "cc_d_cache": {
            "ja": "Cache ボリューム<br>（最小 100 GB）",
            "en": "Cache volume<br>(minimum 100 GB)",
        },
        "cc_e_advertise": {"ja": "この範囲<br>を広告", "en": "Advertise<br>this range"},
        "cc_dep_notes": {
            "ja": (
                "<b>補足</b><br>"
                "※1 カスタム アドバタイズの前は、AWS 側が Google Cloud NetApp Volumes の範囲を学べない<br>"
                "この図は Google Cloud 側の前提と、ピアリングの依存だけを描く"
            ),
            "en": (
                "<b>Notes</b><br>"
                "*1 Before the custom advertisement, the AWS side cannot learn the Google Cloud NetApp Volumes range<br>"
                "The figure shows only the Google Cloud prerequisites and the peering dependencies"
            ),
        },
        # --- data paths ---
        "cc_p_gce_w_nfs": {
            "ja": "Compute Engine<br>（NFS で書く）※2",
            "en": "Compute Engine<br>(NFS writer) *2",
        },
        "cc_p_gce_w_smb": {
            "ja": "Compute Engine<br>（SMB で書く）※2",
            "en": "Compute Engine<br>(SMB writer) *2",
        },
        "cc_p_s3": {
            "ja": "S3 API クライアント<br>（PutObject）",
            "en": "S3 API client<br>(PutObject)",
        },
        "cc_p_ap_unix": {
            "ja": "S3 Access Points<br>（UNIX の root）",
            "en": "S3 Access Points<br>(UNIX root)",
        },
        "cc_p_ap_win": {
            "ja": "S3 Access Points<br>（WINDOWS）※1",
            "en": "S3 Access Points<br>(WINDOWS) *1",
        },
        "cc_p_origin_unix": {
            "ja": "ボリューム<br>（Origin、UNIX）",
            "en": "Volume<br>(Origin, UNIX)",
        },
        "cc_p_origin_ntfs": {
            "ja": "ボリューム<br>（Origin、NTFS）",
            "en": "Volume<br>(Origin, NTFS)",
        },
        "cc_p_cache_nfs": {
            "ja": "ボリューム<br>（Cache、NFS）",
            "en": "Volume<br>(Cache, NFS)",
        },
        "cc_p_cache_smb": {
            "ja": "ボリューム<br>（Cache、SMB）",
            "en": "Volume<br>(Cache, SMB)",
        },
        "cc_p_reader": {
            "ja": "Compute Engine<br>（読む側）※2",
            "en": "Compute Engine<br>(reader) *2",
        },
        "cc_e_nfs_w": {"ja": "NFS で書く", "en": "Write over NFS"},
        "cc_e_smb_w": {"ja": "SMB で書く", "en": "Write over SMB"},
        "cc_e_flexcache": {"ja": "FlexCache", "en": "FlexCache"},
        "cc_paths_notes": {
            "ja": (
                "<b>補足</b><br>"
                "※1 WINDOWS は、ワークグループのローカルユーザーの識別情報<br>"
                "※2 NFS・SMB で書く Compute Engine と、Cache から読む Compute Engine は、同じ 1 台の VM<br>"
                "S3 API で書く VM は別の VM。その VM が動く場所は、この図に描いていない"
            ),
            "en": (
                "<b>Notes</b><br>"
                "*1 WINDOWS means the identity of a workgroup local user<br>"
                "*2 The Compute Engine VM that writes over NFS and SMB is the same VM that reads from the Cache<br>"
                "The VM that writes over the S3 API is a different VM. The figure does not show where it runs"
            ),
        },
        # --- SMB read ---
        "cc_s_ce": {
            "ja": "Compute Engine<br>（cifs.ko）",
            "en": "Compute Engine<br>(cifs.ko)",
        },
        "cc_s_cifs": {
            "ja": "CIFS サーバー<br>（SVM に 1 つ）",
            "en": "CIFS server<br>(one per SVM)",
        },
        "cc_s_vol_origin": {
            "ja": "ボリューム<br>（Origin）",
            "en": "Volume<br>(Origin)",
        },
        "cc_e_smb3": {"ja": "SMB 3.0", "en": "SMB 3.0"},
        "cc_e_read": {"ja": "読み取り", "en": "Read"},
        "cc_s_open": {
            "ja": "<b>原因: cifs.ko の<br>クライアント側</b><br>カーネルの dentry の再検証:<br>存在しない名前は固定 1 秒",
            "en": "<b>Cause: the cifs.ko<br>client side</b><br>Kernel dentry revalidation:<br>a name that does not exist<br>is fixed at 1 second",
        },
        "cc_s_control": {
            "ja": "<b>対照: Cache を介さない</b><br>Origin の SMB を、存在しない<br>名前を open し続ける方法で<br>待つ: p50 532 ms<br>（範囲 17〜998 ms）",
            "en": "<b>Control: no Cache involved</b><br>Waiting on the Origin SMB<br>by opening a name that does<br>not exist yet: p50 532 ms<br>(range 17 to 998 ms)",
        },
        "cc_s_methods": {
            "ja": "<b>Compute Engine（cifs.ko）が Cache の SMB を読む 4 つの方法と、p50</b><br>条件: 64 B、並列度 1、n=30、同一 VM、HA VPN 越し、1 回の観測。マウントは vers=3.0,cache=none",
            "en": "<b>Four ways the Compute Engine VM (cifs.ko) reads the Cache over SMB, with p50</b><br>Conditions: 64 B, concurrency 1, n=30, same VM, over HA VPN, one observation. Mounted with vers=3.0,cache=none",
        },
        "cc_s_m1": {
            "ja": (
                "<b>存在しない名前を<br>open し続ける</b><br>"
                "p50 498 ms<br>範囲 29〜1,009 ms<br>"
                "マウントを替えても<br>p50 518〜532 ms"
            ),
            "en": (
                "<b>Keep opening a name<br>that does not exist yet</b><br>"
                "p50 498 ms<br>range 29 to 1,009 ms<br>"
                "With other mount options:<br>p50 518 to 532 ms"
            ),
        },
        "cc_s_m2": {
            "ja": (
                "<b>一覧に名前が出てから<br>open</b><br>p50 41 ms<br>範囲 25〜56 ms"
            ),
            "en": (
                "<b>Wait for the name in<br>the listing, then open</b><br>"
                "p50 41 ms<br>range 25 to 56 ms"
            ),
        },
        "cc_s_m3": {
            "ja": (
                "<b>smbclient の ls を<br>存在するまで繰り返す</b><br>"
                "p50 37 ms<br>範囲 9.6〜248 ms<br>"
                "カーネルを介さない"
            ),
            "en": (
                "<b>Repeat smbclient ls<br>until the name exists</b><br>"
                "p50 37 ms<br>range 9.6 to 248 ms<br>"
                "Bypasses the kernel<br>client"
            ),
        },
        "cc_s_m4": {
            "ja": (
                "<b>書き終えてから<br>読み始める</b><br>"
                "p50 48.9 ms<br>範囲 38.9〜49.7 ms<br>"
                "Origin の SMB 書き、<br>2026-12-17 の測定"
            ),
            "en": (
                "<b>Start reading after<br>the write finishes</b><br>"
                "p50 48.9 ms<br>range 38.9 to 49.7 ms<br>"
                "Origin SMB write,<br>measured 2026-12-17"
            ),
        },
        "cc_s_supp": {
            "ja": (
                "<b>補足</b><br>"
                "存在しない名前を 10 秒間 open し続けると、約 100 万回の open に対し、<br>"
                "/proc/fs/cifs/Stats の CREATE は +10 回（1 秒に 1 回）<br>"
                "機構: upstream Linux v6.1 の fs/cifs/dir.c の cifs_d_revalidate。<br>"
                "VM のカーネルは Debian 6.1.0-58 で、差分は未確認<br>"
                "測定日と ONTAP: 左の 3 つの方法は 2026-12-18（FSx for ONTAP 9.19.1P4D3、Google Cloud NetApp Volumes 9.19.1P5）、<br>"
                "「書き終えてから読み始める」は 2026-12-17（FSx for ONTAP 9.18.1P6）"
            ),
            "en": (
                "<b>Notes</b><br>"
                "Opening a name that does not exist for 10 seconds made about 1 million opens,<br>"
                "and the CREATE count in /proc/fs/cifs/Stats rose by only 10 (once per second)<br>"
                "Mechanism: cifs_d_revalidate in fs/cifs/dir.c of upstream Linux v6.1.<br>"
                "The VM runs Debian 6.1.0-58; the difference from that source is unchecked<br>"
                "Dates and ONTAP: the first three methods on 2026-12-18 (FSx for ONTAP 9.19.1P4D3, Google Cloud NetApp Volumes 9.19.1P5);<br>"
                "start reading after the write on 2026-12-17 (FSx for ONTAP 9.18.1P6)"
            ),
        },
    }
)
# --- cover image labels (crosscloud-flexcache-cover) ---
LABELS.update(
    {
        "cv_title": {
            "ja": "Amazon FSx for NetApp ONTAP と<br>Google Cloud NetApp Volumes を<br>FlexCache でつなぐ",
            "en": "FlexCache between<br>Amazon FSx for NetApp ONTAP<br>and Google Cloud NetApp Volumes",
        },
        "cv_subtitle": {
            "ja": "設計の考慮事項、TIPS、測定結果",
            "en": "Design notes, tips, and measured latency",
        },
        "cv_gcp": {"ja": "Google Cloud", "en": "Google Cloud"},
        "cv_fsx": {
            "ja": "Amazon FSx for NetApp ONTAP",
            "en": "Amazon FSx for NetApp ONTAP",
        },
        "cv_gcnv": {
            "ja": "Google Cloud NetApp Volumes",
            "en": "Google Cloud NetApp Volumes",
        },
        "cv_origin": {"ja": "Origin", "en": "Origin"},
        "cv_cache": {"ja": "Cache", "en": "Cache"},
        "cv_edge": {
            "ja": "<b>FlexCache</b><br>HA VPN",
            "en": "<b>FlexCache</b><br>HA VPN",
        },
    }
)
CJK = re.compile(r"[\u3000-\u30ff\u4e00-\u9fff]")


def label(key: str, lang: str) -> str:
    """Look up a label, refusing to emit Japanese into an English diagram.

    A missing English string is otherwise invisible: the file exports, and the Japanese text simply
    sits in the English figure.
    """
    if key not in LABELS:
        raise SystemExit(f"build_diagrams: no label {key!r}")
    text = LABELS[key][lang]
    if lang != "ja" and CJK.search(text):
        raise SystemExit(
            f"build_diagrams: label {key!r} for {lang!r} contains Japanese"
        )
    return text


# --- spec ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Node:
    cid: str
    icon: str
    label: str
    x: int
    y: int


@dataclass(frozen=True)
class Group:
    cid: str
    label: str
    x: int
    y: int
    width: int
    height: int
    gr_icon: str = "group_aws_cloud"
    kind: str = "cloud"
    dashed: bool = False


@dataclass(frozen=True)
class Box:
    cid: str
    label: str
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Note:
    cid: str
    label: str
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Text:
    """Free text with no shape around it: a cover's title and subtitle. `size` is the source
    fontSize; `muted` takes the secondary ink instead of the primary one."""

    cid: str
    label: str
    x: int
    y: int
    width: int
    height: int
    size: int
    bold: bool = False
    muted: bool = False


@dataclass(frozen=True)
class Frame:
    cid: str
    label: str
    x: int
    y: int
    width: int
    height: int
    # "dashed" is the original grey grouping. "cloud", "cluster" and "svm" are the nested frames
    # of the ONTAP figures; `indent` leaves room for a badge icon at the frame's top left.
    kind: str = "dashed"
    indent: int = 10


@dataclass(frozen=True)
class Edge:
    cid: str
    source: str
    target: str
    label: str = ""
    exit_at: tuple[float, float] | None = None
    entry_at: tuple[float, float] | None = None
    # Where the label sits: position along the path (-1..1, 0 = midpoint) and a pixel nudge. The
    # default midpoint is frequently on top of an icon or another label, and a label is now wide
    # enough that it happens more often than it did at 11px.
    label_at: float | None = None
    label_offset: tuple[int, int] | None = None
    # Corner points of the route. draw.io computes the orthogonal route when the file is drawn and
    # sometimes adds a short jog right after the source; a corner point pins the shape the figure
    # needs (an L that leaves sideways and drops onto the target) without a hand-edited file.
    points: tuple[tuple[int, int], ...] = ()
    # A relationship that exists on both sides (a peer) is one line with an arrowhead at each end,
    # not two lines, one of which would run backwards.
    both: bool = False
    # A plain line has no arrowhead: it joins a note to the things it covers, and says nothing
    # about direction.
    plain: bool = False

    def style(self, ink: str, background: str) -> str:
        style = edge_style(ink, background)
        if self.plain:
            style += "endArrow=none;endFill=0;"
        if self.both:
            style += "startArrow=open;startFill=0;"
        if self.exit_at:
            style += (
                f"exitX={self.exit_at[0]};exitY={self.exit_at[1]};exitDx=0;exitDy=0;"
            )
        if self.entry_at:
            style += f"entryX={self.entry_at[0]};entryY={self.entry_at[1]};entryDx=0;entryDy=0;"
        return style

    def geometry(self) -> list[str]:
        if self.label_at is None and self.label_offset is None and not self.points:
            return ['          <mxGeometry relative="1" as="geometry" />']
        x = "" if self.label_at is None else f'x="{self.label_at}" '
        lines = [f'          <mxGeometry {x}relative="1" as="geometry">']
        if self.label_offset is not None:
            dx, dy = self.label_offset
            lines.append(f'            <mxPoint as="offset" x="{dx}" y="{dy}" />')
        if self.points:
            lines.append('            <Array as="points">')
            lines.extend(
                f'              <mxPoint x="{px}" y="{py}" />' for px, py in self.points
            )
            lines.append("            </Array>")
        lines.append("          </mxGeometry>")
        return lines


@dataclass(frozen=True)
class Diagram:
    name: str
    diagram_id: str
    width: int
    height: int
    groups: tuple[Group, ...] = ()
    frames: tuple[Frame, ...] = ()
    boxes: tuple[Box, ...] = ()
    notes: tuple[Note, ...] = ()
    nodes: tuple[Node, ...] = ()
    edges: tuple[Edge, ...] = ()
    # Icon keys drawn on a white plate in the dark theme only. The AWS package ships a Dark file
    # for general resource icons and these have none (a storage resource icon, or a Google Cloud
    # mark), so the plate stands in for it. Empty for every earlier figure, so theirs are unchanged.
    dark_plate: tuple[str, ...] = ()
    # Free text (title, subtitle) for a cover image.
    texts: tuple[Text, ...] = ()
    # A cover is exported at exactly twice its page size, so it carries no export border and a
    # backdrop rectangle the size of the page, which makes the crop the page and nothing else.
    border: int = 12
    backdrop: bool = False
    # (body, group) font sizes replacing FONT_BODY / FONT_GROUP, for a canvas that is shown at a
    # fixed 1000 px (a cover) rather than scaled into an 880 px column.
    fonts: tuple[int, int] | None = None
    # Dark-theme background for a diagram that should not take the AWS navy of the palette.
    dark_background: str = ""

    def filename(self, lang: str, theme: str) -> str:
        parts = [self.name]
        if lang != "ja":
            parts.append(lang)
        if theme != "light":
            parts.append(theme)
        return "-".join(parts) + ".drawio"


def _backup_copy() -> Diagram:
    """Where a backup can live, and what the destination Region holds while nothing is wrong.

    Two paths are drawn because the article's correction is that they are not the same one. The FSx
    for ONTAP native `CopyBackup` reaches another Region inside one account with no scheduler; AWS
    Backup reaches another Region and another account on a plan. Drawing only the native path is
    what left readers thinking cross-account copies came with it.

    The two Regions are stacked rather than placed side by side. Side by side, the figure needs
    about 1200px of width, and at that width the readability floor asks for `fontSize` 20 — at which
    point the folded service labels no longer fit the columns the icons sit in. Stacking spends
    height instead, which nothing competes for, and brings the canvas near the 880px a reader's
    column gives the image, so `FONT_BODY` is enough. It also puts both cross-Region flows on a
    downward axis, which is the direction they should read in anyway.
    """
    return Diagram(
        name="backup-copy-cross-region",
        diagram_id="backup-copy-cross-region",
        # 810 wide, not the 1220 this diagram used to be. The width is set by the widest row plus a
        # margin and nothing else: every extra 100px of canvas is a further reduction applied to
        # every label once the image is fitted to a reader's column. Empty canvas is not free.
        width=810,
        height=960,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 890),
            Group(
                "region_src",
                "region_source",
                60,
                80,
                660,
                360,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
            Group(
                "region_dst",
                "region_dest",
                60,
                490,
                660,
                400,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        # 520 wide, not 480. The restore edge out of the copy has to enter this frame at
        # a point right of where it leaves, and at 480 the frame's right edge stopped
        # short of the copy box above it, so the only edge in the figure that ran
        # backwards was the one carrying the recovery path.
        frames=(Frame("recovery", "recovery_frame", 105, 665, 520, 200),),
        # Two columns held across both Regions: AWS Backup on the left, the FSx for ONTAP native
        # path on the right. `copy` sits directly under `backup` so the CopyBackup edge is a single
        # straight line instead of a dog-leg that ran alongside the copy-rule edge at almost the
        # same height — two near-parallel lines a reader had to disentangle.
        boxes=(
            Box("backup", "backup", 450, 137, 230, 56),
            Box("copy", "backup_copy", 450, 530, 230, 56),
            Box("vault", "vault", 105, 530, 230, 56),
        ),
        nodes=(
            Node("fsx_src", "fsx_ontap", "fsx_source", 105, 125),
            Node("vol_src", "disk", "volume_rw", 280, 141),
            Node("backup_svc", "aws_backup", "aws_backup", 105, 330),
            Node("fsx_dst", "fsx_ontap", "fsx_dest", 145, 705),
            Node("vol_dst", "disk", "volume_restored", 335, 721),
        ),
        edges=(
            Edge("e1", "fsx_src", "vol_src"),
            Edge("e2", "vol_src", "backup", "create_backup", label_offset=(0, -14)),
            Edge(
                "e3",
                "backup",
                "copy",
                "copy_backup",
                exit_at=(0.5, 1.0),
                entry_at=(0.5, 0.0),
                # Parked above the midpoint: at the midpoint it landed level with the copy-rule
                # edge's horizontal segment and the two labels read as one line.
                label_at=-0.35,
            ),
            # Routed out of the icon's right side rather than its bottom. Exiting the bottom sends
            # the line straight through the two-line service label, which a folded label made
            # unavoidable — the label is now tall enough to occupy the space the edge needs.
            Edge(
                "e4",
                "fsx_src",
                "backup_svc",
                "backup_plan",
                exit_at=(1.0, 0.5),
                entry_at=(1.0, 0.5),
                points=((220, 370),),
            ),
            Edge(
                "e5",
                "backup_svc",
                "vault",
                "copy_rule",
                # Leaves on the left and drops through the empty margin beside the region
                # title. The right-hand route crossed both this node's own AWS Backup label
                # and the destination Region title in the exported SVG.
                exit_at=(0.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((80, 370), (80, 570)),
            ),
            Edge(
                "e6",
                "copy",
                "recovery",
                "restore",
                exit_at=(0.5, 1.0),
                entry_at=(0.9, 0.0),
                label_offset=(0, -16),
            ),
            Edge(
                "e7",
                "vault",
                "recovery",
                "restore_backup_svc",
                exit_at=(0.5, 1.0),
                entry_at=(0.25, 0.0),
                label_offset=(0, -16),
            ),
            Edge("e8", "fsx_dst", "vol_dst"),
        ),
    )


def _qos_two_plane() -> Diagram:
    """Which management plane changes a QoS burst setting, and which one cannot.

    The correction this figure makes is that burst is not an AWS-plane knob. The AWS console and the
    FSx for ONTAP AWS API create the file system and the SVM, but they expose no parameter for a QoS
    policy group or its burst settings. That lives in the ONTAP management
    plane and is reached from inside the VPC over ONTAP REST / CLI.

    Both planes point at one shared FSx for ONTAP mark on the right, and the FSx icon sits below
    both source rows so every edge advances rightwards and downwards: the AWS plane enters the top
    of the icon, the ONTAP chain enters its left. The width is held near 900px so FONT_BODY clears
    the readability floor without folding every label.
    """
    return Diagram(
        name="qos-burst-two-plane",
        diagram_id="qos-burst-two-plane",
        width=940,
        height=620,
        groups=(Group("aws_cloud", "aws_cloud", 30, 30, 880, 400),),
        boxes=(
            Box("aws_plane", "aws_plane", 70, 110, 300, 70),
            Box("ontap_api", "ontap_api", 320, 300, 200, 56),
        ),
        notes=(Note("notes", "two_plane_notes", 30, 450, 880, 140),),
        nodes=(
            # The shared mark sits below both source rows, so the AWS plane enters its top going
            # down and the ONTAP chain enters its left going level-to-down -- neither runs upwards.
            Node("fsx", "fsx_ontap", "fsx_shared", 740, 300),
            # Nudged right of the boundary's left edge: the Japanese qualifier line is wider than
            # the 80px icon, and centred under it at x=90 it crossed the x=30 frame border. Its
            # y centres on the ONTAP box (328) so the EC2 -> box edge is a straight horizontal.
            Node("ec2", "ec2", "ec2_client", 190, 288),
        ),
        edges=(
            # AWS plane -> FSx: leaves the box's right edge, enters the top of the icon. Right and
            # down, and the "no burst parameter" label rides the horizontal run.
            Edge(
                "e1",
                "aws_plane",
                "fsx",
                "no_burst",
                exit_at=(1.0, 0.5),
                entry_at=(0.3, 0.0),
                label_offset=(0, -14),
            ),
            # The ONTAP chain. EC2 -> ONTAP REST / CLI box -> FSx. All rightwards; the burst label
            # sits on the box -> FSx run.
            Edge("e2", "ec2", "ontap_api", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e3",
                "ontap_api",
                "fsx",
                "burst_settable",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
        ),
    )


def _qos_use_cases() -> Diagram:
    """Where a tuned QoS ceiling and burst sit among AWS workloads.

    A hub figure: EC2 workloads reach FSx for ONTAP over NFS / iSCSI / SMB, CloudWatch watches the
    throughput below it, and an EventBridge -> Lambda chain sets QoS over ONTAP REST. FSx is the hub
    on the right; the workload and the automation chain enter it from the left, CloudWatch hangs
    beneath it. Every edge advances rightwards or downwards.

    The multi-tenant SaaS pattern is stated as text in the notes box, not drawn as icons -- nested
    QoS (SVM -> volume -> qtree) is a configuration shape, not an architecture of services. The same
    box records that the mappings are design patterns, not cited deployments. Width is held near
    900px so FONT_BODY clears the floor.
    """
    return Diagram(
        name="qos-ceiling-use-cases",
        diagram_id="qos-ceiling-use-cases",
        width=960,
        height=920,
        # The group reaches y=790 (30 + 760) so the CloudWatch icon's bottom-positioned label,
        # which lands just under the icon at ~y=730-760, clears the frame's bottom border instead
        # of riding on it. The notes box is pushed below the deeper frame.
        groups=(Group("aws_cloud", "aws_cloud", 30, 30, 900, 760),),
        notes=(Note("notes", "use_case_notes", 30, 810, 900, 120),),
        nodes=(
            # EC2 nudged right so the wide Japanese qualifier line clears the x=30 frame border.
            Node("ec2", "ec2", "ec2_workload", 190, 110),
            Node("eventbridge", "eventbridge", "eventbridge", 110, 360),
            Node("lambda", "lambda", "lambda", 380, 360),
            # The hub sits below both left-hand source rows and well above CloudWatch, so the
            # workload and the automation chain enter from the left going down, and the throughput
            # edge drops into a gap deep enough that its label clears the FSx two-line label.
            Node("fsx", "fsx_ontap", "fsx_shared", 680, 470),
            Node("cloudwatch", "cloudwatch", "cloudwatch", 680, 650),
        ),
        edges=(
            # Workload -> FSx: right and down, protocols on the run.
            Edge(
                "e1",
                "ec2",
                "fsx",
                "protocols",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.2),
                label_offset=(0, -14),
            ),
            # Automation chain: EventBridge -> Lambda -> FSx, all rightwards and downwards.
            Edge(
                "e2",
                "eventbridge",
                "lambda",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
            Edge(
                "e3",
                "lambda",
                "fsx",
                "qos_automation",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.6),
                # The two-line label sits on the horizontal run between the two icons; a small pull
                # toward the source keeps it centred in the gap rather than drifting onto FSx.
                label_at=-0.15,
                label_offset=(0, -8),
            ),
            # FSx -> CloudWatch: straight down. The label is pushed down toward CloudWatch so it
            # lands in the gap below the FSx label rather than on top of it.
            Edge(
                "e4",
                "fsx",
                "cloudwatch",
                "throughput_metrics",
                exit_at=(1.0, 0.5),
                entry_at=(1.0, 0.5),
                points=((800, 510), (800, 690)),
                label_offset=(0, 10),
            ),
        ),
    )


def _gcp_overview() -> Diagram:
    return Diagram(
        name="gcp-fsx-ontap-peering-overview",
        diagram_id="gcp-fsx-ontap-peering-overview",
        width=940,
        height=760,
        frames=(
            Frame("gcp_cloud", "gcp_cloud", 30, 30, 300, 700),
            Frame("gcp_vpc", "gcp_vpc", 55, 95, 250, 600),
            Frame("aws_cloud", "aws_cloud", 610, 30, 300, 700),
            Frame("aws_vpc", "aws_vpc", 635, 95, 250, 600),
        ),
        boxes=(
            Box("peering", "peering", 350, 160, 240, 82),
            Box("replication", "direction_overview", 350, 320, 240, 100),
            Box("nfs", "nfs_path", 350, 500, 240, 70),
            Box("stop", "overview_stop", 330, 625, 280, 58),
        ),
        nodes=(
            Node("gcp_client", "gcp_compute", "gcp_client", 140, 136),
            Node("gcp_vpn", "gcp_vpn", "gcp_vpn", 140, 262),
            Node("gcp_router", "gcp_router", "gcp_router", 140, 375),
            Node("gcnv", "gcp_storage", "gcnv_storage", 140, 515),
            Node("aws_vpn", "aws_vpn", "aws_vpn", 710, 262),
            Node("fsx", "fsx_ontap", "fsx_cloud", 710, 515),
        ),
        edges=(
            Edge(
                "e1",
                "gcp_vpn",
                "aws_vpn",
                "vpn_bgp",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge(
                "e2",
                "gcp_client",
                "nfs",
                exit_at=(0.0, 0.5),
                entry_at=(0.5, 1.0),
                points=((100, 176), (100, 600), (470, 600), (470, 570)),
            ),
            Edge(
                "e3",
                "nfs",
                "fsx",
                "nfs_2049",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(-90, -60),
            ),
        ),
    )


def _direction_diagram(
    name: str,
    diagram_id: str,
    direction_label: str,
    source_icon: str,
    source_label: str,
    target_icon: str,
    target_label: str,
    open_label: str,
    source_cloud_label: str,
    target_cloud_label: str,
) -> Diagram:
    return Diagram(
        name=name,
        diagram_id=diagram_id,
        width=940,
        height=560,
        frames=(
            Frame("source_cloud", source_cloud_label, 30, 30, 300, 470),
            Frame("target_cloud", target_cloud_label, 610, 30, 300, 470),
        ),
        boxes=(
            Box("direction", direction_label, 350, 180, 240, 86),
            Box("open", open_label, 345, 335, 250, 70),
        ),
        nodes=(
            Node("source", source_icon, source_label, 140, 175),
            Node("target", target_icon, target_label, 710, 175),
        ),
        edges=(
            Edge(
                "e1",
                "source",
                "direction",
                "source_to_target",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(-20, -70),
            ),
            Edge(
                "e2",
                "direction",
                "target",
                "post_state",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
        ),
    )


def _gcp_snapmirror_forward() -> Diagram:
    return _direction_diagram(
        "gcp-fsx-ontap-snapmirror-fsx-to-gcnv",
        "gcp-fsx-ontap-snapmirror-fsx-to-gcnv",
        "direction_forward",
        "fsx_ontap",
        "fsx_cloud",
        "gcp_storage",
        "gcnv_storage",
        "direction_open",
        "aws_cloud",
        "gcp_cloud",
    )


def _gcp_reverse_resync() -> Diagram:
    return _direction_diagram(
        "gcp-fsx-ontap-reverse-resync-gcnv-to-fsx",
        "gcp-fsx-ontap-reverse-resync-gcnv-to-fsx",
        "direction_reverse",
        "gcp_storage",
        "gcnv_storage",
        "fsx_ontap",
        "fsx_cloud",
        "direction_open",
        "gcp_cloud",
        "aws_cloud",
    )


def _gcp_flexcache_forward() -> Diagram:
    return _direction_diagram(
        "gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache",
        "gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache",
        "direction_flex_forward",
        "fsx_ontap",
        "origin_fsx",
        "gcp_storage",
        "cache_gcnv",
        "direction_open",
        "aws_cloud",
        "gcp_cloud",
    )


def _gcp_flexcache_reverse() -> Diagram:
    return _direction_diagram(
        "gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache",
        "gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache",
        "direction_flex_reverse",
        "gcp_storage",
        "origin_gcnv",
        "fsx_ontap",
        "cache_fsx",
        "direction_open",
        "gcp_cloud",
        "aws_cloud",
    )


def _genomics_data_layers() -> Diagram:
    """Where genomics / HPC data sits: outside a HealthOmics run, and inside the managed analysis.

    Two rows, no edge between them. The top row is what this repository can speak to: on-premises
    ONTAP data reaching FSx for ONTAP (FlexCache fetches what is needed; SnapMirror replicates),
    and the same data read over the S3 API through an S3 Access Point. The bottom row is the
    published HealthOmics -> Amazon S3 Tables -> Amazon Bedrock AgentCore chain, where the run has
    its own shared file system (run storage).

    No edge joins the rows. A HealthOmics run takes S3 URIs, and AWS's documents do not show an
    FSx for ONTAP S3 Access Point accepted there (a sibling repository's evidence ledger records
    this, with the sources), so the figure does not draw it. Every row is read rightwards, and
    nothing leaves the bottom of an icon, so no line crosses an icon's label.
    """
    return Diagram(
        name="genomics-hpc-data-layers",
        diagram_id="genomics-hpc-data-layers",
        width=980,
        height=770,
        frames=(
            Frame("outside_run", "outside_run_frame", 30, 30, 920, 250),
            Frame("managed_run", "managed_run_frame", 30, 310, 920, 230),
        ),
        boxes=(
            # On-premises NetApp ONTAP has no official AWS icon: a named box states the resource
            # without borrowing an AWS service mark.
            Box("onprem", "onprem_ontap", 60, 110, 170, 80),
        ),
        notes=(Note("notes", "genomics_notes", 30, 570, 920, 170),),
        nodes=(
            Node("fsx", "fsx_ontap", "fsx_shared_layer", 400, 110),
            Node("ap", "s3_access_point", "s3_access_point_input", 720, 126),
            Node("healthomics", "healthomics", "healthomics_store", 110, 390),
            Node("s3tables", "s3_tables", "s3_tables_query", 440, 406),
            Node("agentcore", "agentcore", "agentcore_agent", 700, 390),
        ),
        edges=(
            Edge(
                "e1",
                "onprem",
                "fsx",
                "mobility_snapmirror",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge(
                "e2",
                "fsx",
                "ap",
                "via_access_points",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -28),
            ),
            Edge(
                "e3",
                "healthomics",
                "s3tables",
                "vcf_to_tables",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -28),
            ),
            Edge(
                "e4",
                "s3tables",
                "agentcore",
                "query_variants",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -28),
            ),
        ),
    )


def _mob_side(
    pid: str,
    cloud: str,
    cluster: str,
    x: int,
    y: int,
    vol_label: str,
    *,
    width: int = 290,
) -> tuple[tuple[Group, ...], tuple[Frame, ...], tuple[Node, ...]]:
    """One ONTAP system drawn the way the cross-cloud figures draw it: cloud or site, then the
    cluster, then the SVM, then the volume the FlexCache or SnapMirror line lands on.
    `cloud` is aws, onprem or gcp; `cluster` is fsx, onprem or gcnv. `x` and `y` are the cloud
    frame's top left. The cluster badge straddles the cluster frame's top left corner, below the
    cloud's own title. LIFs are left out: this figure is about which volume talks to which, and the
    peering figures draw the LIFs.
    """
    height = 295
    cy = y + 60
    if cloud == "aws":
        groups = (Group(f"{pid}_cloud", "aws_cloud", x, y, width, height),)
        frames: tuple[Frame, ...] = ()
    elif cloud == "onprem":
        groups = (
            Group(
                f"{pid}_cloud",
                "ems_onprem",
                x,
                y,
                width,
                height,
                gr_icon="group_corporate_data_center",
            ),
        )
        frames = ()
    else:
        groups = ()
        frames = (
            Frame(f"{pid}_cloud", "cc_gcp_frame", x, y, width, height, kind="cloud"),
        )
    title, kind, badge, badge_dy, indent = {
        "fsx": ("mob_fsx_title", "cluster", "fsx_ontap", 22, 100),
        "gcnv": ("cc_gcnv_title", "gcnv", "gcp_storage", 22, 100),
        "onprem": ("mob_onprem_cluster", "onprem", "servers", 20, 70),
    }[cluster]
    cluster_w = 260  # the cloud may be wider (S3 Access Points sits beside the cluster)
    svm_w = cluster_w - 30
    frames += (
        Frame(
            f"{pid}_cluster",
            title,
            x + 15,
            cy,
            cluster_w,
            223,
            kind=kind,
            indent=indent,
        ),
        Frame(f"{pid}_svm", "cc_svm", x + 30, cy + 76, svm_w, 135, kind="svm"),
    )
    nodes = (
        Node(f"{pid}_badge", badge, "", x + 25, cy - badge_dy),
        Node(f"{pid}_vol", "disk", vol_label, x + 30 + (svm_w - 48) // 2, cy + 112),
    )
    return groups, frames, nodes


def _mob_edge(cid: str, source: str, target: str, label: str, dx: int = 0) -> Edge:
    """A straight run between two volumes on one horizontal, label above the line."""
    return Edge(
        cid,
        source,
        target,
        label,
        exit_at=(1.0, 0.5),
        entry_at=(0.0, 0.5),
        label_offset=(dx, -28),
    )


def _crosscloud_mobility() -> Diagram:
    """Cross-cloud data mobility: write path local, cross dependency on the read side.
    Two rows, both drawn only from what is documented. Top: on-premises ONTAP as Origin, FSx for
    ONTAP as Cache (FlexCache); the Cache is read over NFS / SMB and an S3 Access Point cannot be
    attached to it, so no S3 edge leaves it. Middle: on-premises ONTAP replicated by SnapMirror to
    FSx for ONTAP, whose destination volume can be read over the S3 API through an S3 Access
    Point without a break.
    A non-AWS ONTAP service gets one edge per measured direction, each drawn between the two
    volumes: FSx for ONTAP as Origin and Google Cloud NetApp Volumes as Cache (three days, once
    each), and Google Cloud NetApp Volumes as Origin with FSx for ONTAP as Cache (once, over NFS), both over HA VPN. The
    second sits on its own row with the clouds swapped, because every edge in a figure advances
    rightwards. The edge style is the preset arrow like every other edge (a different dash would be
    a second meaning carried by line style), so the label and note 3 carry "once". The other
    directions are documented by the vendors with no test record, so they get no line.
    """
    lx, rx = 45, 625
    r1, r2, r3 = 30, 415, 800
    parts = (
        _mob_side("o1", "onprem", "onprem", lx, r1 + 45, "cc_vol_origin"),
        _mob_side("a1", "aws", "fsx", rx, r1 + 45, "mob_vol_cache_files"),
        _mob_side("o2", "onprem", "onprem", lx, r2 + 45, "mob_vol_src"),
        _mob_side("a2", "aws", "fsx", 435, r2 + 45, "mob_vol_dst", width=480),
        _mob_side("a3", "aws", "fsx", lx, r3 + 45, "cc_vol_origin"),
        _mob_side("g3", "gcp", "gcnv", rx, r3 + 45, "cc_vol_cache"),
        _mob_side("g4", "gcp", "gcnv", lx, r3 + 360, "cc_vol_origin"),
        _mob_side("a4", "aws", "fsx", rx, r3 + 360, "mob_vol_cache_nfs"),
    )
    groups = tuple(g for p in parts for g in p[0])
    side_frames = tuple(f for p in parts for f in p[1])
    nodes = tuple(n for p in parts for n in p[2])
    ap_y = r2 + 45 + 60 + 112
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="ai-hpc-cross-cloud-mobility",
        diagram_id="ai-hpc-cross-cloud-mobility",
        width=960,
        height=1865,
        groups=groups,
        frames=(
            Frame("fc_row", "flexcache_row_frame", 30, r1, 900, 355),
            Frame("sm_row", "snapmirror_row_frame", 30, r2, 900, 355),
            Frame("crosscloud", "crosscloud_frame", 30, r3, 900, 754),
            *side_frames,
        ),
        boxes=(Box("open", "crosscloud_open", 60, r3 + 675, 840, 64),),
        notes=(Note("notes", "mobility_notes", 30, 1584, 900, 250),),
        nodes=(*nodes, Node("ap", "s3_access_point", "mob_ap", 830, ap_y)),
        edges=(
            _mob_edge("e1", "o1_vol", "a1_vol", "flexcache_fetch"),
            _mob_edge("e2", "o2_vol", "a2_vol", "snapmirror_replicate"),
            _mob_edge("e3", "a2_vol", "ap", "serve_s3", dx=53),
            _mob_edge("e4", "a3_vol", "g3_vol", "mob_flex_a"),
            _mob_edge("e5", "g4_vol", "a4_vol", "mob_flex_b"),
        ),
    )


def _third_generation_overview() -> Diagram:
    """What a third-generation file system is, and where it could be created on the day checked.

    One Region, two deployment types, one client. The limits and the accepted Regions are short
    text in the notes column rather than icons: they are facts about the service, not resources.
    The canvas is wide and short so the same image serves as the blog cover, which dev.to crops to
    about 2.4:1.
    """
    return Diagram(
        name="fsx-third-generation-overview",
        diagram_id="fsx-third-generation-overview",
        width=1020,
        height=500,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 700, 440),
            Group(
                "region",
                "region_use1",
                60,
                80,
                640,
                370,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        notes=(Note("notes", "gen3_notes", 750, 30, 240, 440),),
        nodes=(
            Node("ec2", "ec2", "ec2_nas_client", 120, 150),
            Node("maz3", "fsx_ontap", "fsx_maz3", 460, 130),
            Node("saz3", "fsx_ontap", "fsx_saz3", 460, 300),
        ),
        edges=(
            Edge(
                "e1",
                "ec2",
                "maz3",
                "nas_protocols",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.75),
                label_at=-0.2,
                label_offset=(0, -14),
            ),
            Edge("e2", "ec2", "saz3", exit_at=(1.0, 0.75), entry_at=(0.0, 0.5)),
        ),
    )


def _console_snapmirror_planes() -> Diagram:
    """Which management plane connects SnapMirror, and which one an automation can rely on.

    The console reaches the file systems through Amazon FSx API operations that were published on
    2026-11-23 (API reference, AWS CLI, SDKs, CloudFormation). The notes column lists those paths
    next to the ONTAP CLI / REST API path from an in-VPC host. Wide and short so the image serves as
    the blog cover.
    """
    return Diagram(
        name="fsx-console-snapmirror-planes",
        diagram_id="fsx-console-snapmirror-planes",
        width=1000,
        height=520,
        groups=(Group("aws_cloud", "aws_cloud", 30, 30, 710, 460),),
        boxes=(Box("console", "console_box", 60, 100, 150, 60),),
        notes=(Note("notes", "planes_notes", 770, 30, 200, 460),),
        nodes=(
            Node("fsx_src", "fsx_ontap", "fsx_sm_source", 340, 90),
            Node("fsx_dst", "fsx_ontap", "fsx_sm_destination", 560, 310),
            Node("ec2", "ec2", "ec2_admin", 110, 310),
        ),
        edges=(
            Edge(
                "e1",
                "console",
                "fsx_src",
                "fsx_api_console",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, 30),
            ),
            Edge(
                "e2",
                "fsx_src",
                "fsx_dst",
                "snapmirror_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                label_at=-0.3,
                label_offset=(0, -14),
            ),
            Edge(
                "e3",
                "ec2",
                "fsx_dst",
                "ontap_cli_rest",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
        ),
    )


def _s3ap_server_side_copy_archive() -> Diagram:
    """Server-side copy between an S3 Access Point and a bucket, as an archive round trip.

    Two rows, each read rightwards, because the flow check forbids a leftward edge: the top row
    copies a volume's file out to a bucket in an archive class, the bottom row copies it back after
    a restore for the two classes that need one. The two volume icons can be the same file system; drawing it twice keeps every edge
    forwards. Which classes were measured in each direction is short text in the notes column, and
    the same facts are tables in the S3 Access Points notes. Wide and short so the image serves as
    the blog cover.
    """
    return Diagram(
        name="s3ap-server-side-copy-archive",
        diagram_id="s3ap-server-side-copy-archive",
        width=1000,
        height=640,
        groups=(Group("aws_cloud", "aws_cloud", 30, 30, 700, 580),),
        frames=(
            Frame("out_row", "archive_out_frame", 60, 80, 640, 240),
            Frame("back_row", "archive_back_frame", 60, 345, 640, 240),
        ),
        notes=(Note("notes", "archive_notes", 750, 30, 230, 580),),
        nodes=(
            Node("fsx_out", "fsx_ontap", "fsx_copy_volume", 110, 160),
            Node("ap_out", "s3_access_point", "s3ap_copy", 356, 176),
            Node("s3_out", "s3", "s3_copy_bucket", 545, 160),
            Node("s3_back", "s3", "s3_copy_bucket", 130, 425),
            Node("ap_back", "s3_access_point", "s3ap_copy", 356, 441),
            Node("fsx_back", "fsx_ontap", "fsx_copy_volume", 560, 425),
        ),
        edges=(
            Edge("e1", "fsx_out", "ap_out", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e2",
                "ap_out",
                "s3_out",
                "copy_out_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -34),
            ),
            Edge(
                "e3",
                "s3_back",
                "ap_back",
                "copy_back_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -46),
            ),
            Edge("e4", "ap_back", "fsx_back", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
        ),
    )


def _s3files_s3ap_copy_bridge() -> Diagram:
    """S3 Files on a bucket and FSx for ONTAP S3 Access Points, joined by server-side copy.

    Two rows, each read rightwards because the flow check forbids a leftward edge. The top row is a
    file written through S3 Files, exported to the bucket after about 64 s (measured) and copied
    to the volume; the bottom row is a volume file copied to the bucket and read through S3 Files.
    The timings are short edge labels only; the measured values and the attribute handling are
    tables in the Hub note `s3-files-and-access-points-bridged-by-copy.md`. Wide and short so the
    image serves as the blog cover.
    """
    return Diagram(
        name="s3files-s3ap-copy-bridge",
        diagram_id="s3files-s3ap-copy-bridge",
        width=1000,
        height=600,
        groups=(Group("aws_cloud", "aws_cloud", 20, 20, 960, 560),),
        frames=(
            Frame("out_row", "bridge_out_frame", 45, 70, 910, 235),
            Frame("in_row", "bridge_in_frame", 45, 325, 910, 235),
        ),
        nodes=(
            Node("ec2_out", "ec2", "ec2_linux_nfs4", 80, 150),
            Node("s3f_out", "s3_files", "s3_files_fs", 276, 166),
            Node("s3_out", "s3", "s3_copy_bucket", 450, 150),
            Node("ap_out", "s3_access_point", "s3ap_copy", 656, 166),
            Node("fsx_out", "fsx_ontap", "fsx_copy_volume", 830, 150),
            Node("fsx_in", "fsx_ontap", "fsx_copy_volume", 80, 405),
            Node("ap_in", "s3_access_point", "s3ap_copy", 276, 421),
            Node("s3_in", "s3", "s3_copy_bucket", 450, 405),
            Node("s3f_in", "s3_files", "s3_files_fs", 656, 421),
            Node("ec2_in", "ec2", "ec2_linux_nfs4", 830, 405),
        ),
        edges=(
            Edge("o1", "ec2_out", "s3f_out", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "o2",
                "s3f_out",
                "s3_out",
                "export_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -46),
            ),
            Edge(
                "o3",
                "s3_out",
                "ap_out",
                "copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge("o4", "ap_out", "fsx_out", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("i1", "fsx_in", "ap_in", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "i2",
                "ap_in",
                "s3_in",
                "copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge(
                "i3",
                "s3_in",
                "s3f_in",
                "import_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -65),
            ),
            Edge("i4", "s3f_in", "ec2_in", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
        ),
    )


def _s3api_in_files_out_ab() -> Diagram:
    """Write over the S3 API, read as files: FSx for ONTAP S3 Access Points (A) and S3 Files (B).

    Two rows read rightwards, one per pattern, so the two implementations of the same flow sit one
    above the other. The waits are short edge labels; the measured tables are in the Hub notes
    `s3-access-points-write-read-over-nfs-versions.md` and `how-long-until-a-write-is-visible.md`.
    """
    return Diagram(
        name="s3api-in-files-out-ab",
        diagram_id="s3api-in-files-out-ab",
        width=1000,
        height=600,
        groups=(Group("aws_cloud", "aws_cloud", 20, 20, 960, 560),),
        frames=(
            Frame("a_row", "ab_a_frame", 45, 70, 910, 235),
            Frame("b_row", "ab_b_frame", 45, 325, 910, 235),
        ),
        nodes=(
            Node("a_w", "ec2", "ec2_s3api_writer", 90, 150),
            Node("a_ap", "s3_access_point", "s3ap_copy", 336, 166),
            Node("a_fsx", "fsx_ontap", "fsx_copy_volume", 560, 150),
            Node("a_r", "ec2", "ec2_nfs_reader", 820, 150),
            Node("b_w", "ec2", "ec2_s3api_writer", 90, 405),
            Node("b_s3", "s3", "s3_copy_bucket", 330, 405),
            Node("b_s3f", "s3_files", "s3_files_fs", 586, 421),
            Node("b_r", "ec2", "ec2_nfs_only_reader", 820, 405),
        ),
        edges=(
            Edge(
                "a1",
                "a_w",
                "a_ap",
                "putobject_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge("a2", "a_ap", "a_fsx", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "a3",
                "a_fsx",
                "a_r",
                "nfs_any_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -46),
            ),
            Edge(
                "b1",
                "b_w",
                "b_s3",
                "putobject_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge(
                "b2",
                "b_s3",
                "b_s3f",
                "s3files_import_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -46),
            ),
            Edge(
                "b3",
                "b_s3f",
                "b_r",
                "nfs4_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
        ),
    )


def _archive_verify_delete() -> Diagram:
    """Archive with verify-then-delete through FSx for ONTAP S3 Access Points.
    The control plane sits in a frame across the top, so every call it makes reaches the data row
    with a downward edge; the data row then reads rightwards from the volume to the archive bucket.
    The second copy is made from the access point directly, so it hangs on a second row beneath the
    archive bucket with its own edge from the access point. AWS Backup stays inside the AWS Cloud
    group (route A for the volume, route B for the bucket); only the SaaS box (Clumio and similar)
    sits outside it. Products without an AWS icon are drawn as labelled boxes, never as logos. The
    same facts are tables in the comparison `archive-tiering-library-options.md`.
    """
    return Diagram(
        name="archive-verify-delete",
        diagram_id="archive-verify-delete",
        width=1000,
        height=1230,
        groups=(Group("aws_cloud", "aws_cloud", 20, 110, 960, 890),),
        frames=(Frame("control", "avd_control_frame", 140, 160, 830, 330),),
        boxes=(
            Box("komprise", "avd_komprise_box", 20, 20, 300, 70),
            Box("approver", "avd_approver_box", 862, 300, 100, 80),
            Box("clumio", "avd_clumio_box", 410, 1030, 570, 70),
        ),
        notes=(Note("restore", "avd_restore_note", 40, 1130, 920, 70),),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 180, 200),
            Node("lam", "lambda", "avd_lambda", 330, 300),
            Node("far", "fargate", "avd_fargate", 440, 300),
            Node("ddb", "dynamodb", "avd_dynamodb", 630, 300),
            Node("sns", "sns", "avd_sns", 745, 300),
            Node("fsx", "fsx_ontap", "avd_fsx", 60, 570),
            Node("ap", "s3_access_point", "avd_ap", 285, 586),
            Node("arc", "s3", "avd_archive", 545, 570),
            Node("bkp2", "aws_backup", "avd_backup_bucket", 850, 570),
            Node("sec", "s3", "avd_second", 545, 800),
            Node("bkp", "aws_backup", "avd_backup", 160, 780),
        ),
        edges=(
            Edge(
                "e_komprise",
                "komprise",
                "sfn",
                "avd_komprise_edge",
                exit_at=(0.4, 1.0),
                entry_at=(0.5, 0.0),
                points=((180, 200),),
                label_offset=(4, 0),
            ),
            Edge(
                "e_lam",
                "sfn",
                "lam",
                exit_at=(1.0, 0.6),
                entry_at=(0.5, 0.0),
                points=((370, 243),),
            ),
            Edge(
                "e_far",
                "sfn",
                "far",
                exit_at=(1.0, 0.45),
                entry_at=(0.5, 0.0),
                points=((480, 231),),
            ),
            Edge(
                "e_ddb",
                "sfn",
                "ddb",
                exit_at=(1.0, 0.15),
                entry_at=(0.5, 0.0),
                points=((670, 207),),
            ),
            Edge(
                "e_sns",
                "sfn",
                "sns",
                exit_at=(1.0, 0.0),
                entry_at=(0.5, 0.0),
                points=((785, 195),),
            ),
            Edge(
                "e_approve", "sns", "approver", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)
            ),
            Edge(
                "calls",
                "sfn",
                "ap",
                "avd_calls_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((309, 263),),
                label_at=0.72,
                label_offset=(-120, 0),
            ),
            Edge(
                "e_head",
                "sfn",
                "arc",
                "avd_head_edge",
                exit_at=(1.0, 0.3),
                entry_at=(0.5, 0.0),
                points=((585, 219),),
                label_at=0.75,
                label_offset=(-150, 40),
            ),
            Edge("e_fsx_ap", "fsx", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_copy",
                "ap",
                "arc",
                "avd_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -40),
            ),
            Edge(
                "e_second",
                "ap",
                "sec",
                "avd_second_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.0, 0.5),
                label_offset=(150, 34),
            ),
            Edge(
                "e_backup",
                "fsx",
                "bkp",
                "avd_backup_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                label_at=0.85,
                label_offset=(40, 0),
            ),
            Edge(
                "e_backup_b",
                "arc",
                "bkp2",
                "avd_backup_b_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -45),
            ),
            Edge(
                "e_clumio",
                "arc",
                "clumio",
                "avd_clumio_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                label_offset=(60, 0),
            ),
        ),
    )


def _archive_ingest_overview() -> Diagram:
    """Both directions between a volume and S3, one row each so every edge reads rightwards.

    The ingest row draws the volume on the right and the source bucket on the left, as the archive
    round trip does, because the flow check forbids a leftward edge. Each row has the same control
    line above its access point: AWS Step Functions, the person who approves, and the AWS Lambda
    function that records the approval. Detail per direction is in the two direction figures.
    """

    def row(top: int, prefix: str, frame: str) -> tuple:
        return (
            Frame(f"{prefix}_frame", frame, 25, top, 940, 370),
            Node(f"{prefix}_sfn", "step_functions", "aio_sfn", 170, top + 50),
            Node(f"{prefix}_lam", "lambda", "aio_lambda", 640, top + 50),
        )

    a_frame, a_sfn, a_lam = row(70, "a", "aio_archive_frame")
    i_frame, i_sfn, i_lam = row(460, "i", "aio_ingest_frame")
    return Diagram(
        name="archive-ingest-overview",
        diagram_id="archive-ingest-overview",
        width=990,
        height=870,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 830),),
        frames=(a_frame, i_frame),
        boxes=(
            Box("a_app", "aio_approver", 370, 70 + 50, 140, 80),
            Box("i_app", "aio_approver_default", 370, 460 + 50, 140, 80),
        ),
        nodes=(
            a_sfn,
            a_lam,
            Node("a_fsx", "fsx_ontap", "aio_fsx", 60, 70 + 210),
            Node("a_ap", "s3_access_point", "avd_ap", 300, 70 + 226),
            Node("a_s3", "s3", "aio_archive_bucket", 560, 70 + 210),
            i_sfn,
            i_lam,
            Node("i_s3", "s3", "aio_source_bucket", 90, 460 + 210),
            Node("i_ap", "s3_access_point", "avd_ap", 300, 460 + 226),
            Node("i_fsx", "fsx_ontap", "aio_fsx", 560, 460 + 210),
        ),
        edges=(
            Edge(
                "a_e1",
                "a_sfn",
                "a_ap",
                "aio_delete_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 188),),
                label_at=0.6,
                label_offset=(70, -18),
            ),
            Edge(
                "a_e2",
                "a_sfn",
                "a_app",
                "aio_ask_short",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_at=-0.2,
                label_offset=(0, -22),
            ),
            Edge(
                "a_e3",
                "a_app",
                "a_lam",
                "aio_reply_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge("a_e4", "a_fsx", "a_ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "a_e5",
                "a_ap",
                "a_s3",
                "aio_archive_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge(
                "i_e1",
                "i_sfn",
                "i_ap",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 568),),
            ),
            Edge(
                "i_e2",
                "i_sfn",
                "i_app",
                "aio_ask_short",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_at=-0.2,
                label_offset=(0, -22),
            ),
            Edge(
                "i_e3",
                "i_app",
                "i_lam",
                "aio_reply_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge(
                "i_e4",
                "i_s3",
                "i_ap",
                "aio_ingest_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge("i_e5", "i_ap", "i_fsx", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
        ),
    )


def _archive_measured_overview() -> Diagram:
    """What the measured article measured, on one figure: four numbered results above the pieces.

    The four boxes carry only values that are in the article's tables, so the figure cannot say
    more than the article does. Below them the control frame and the data row follow the same
    shape as the direction figures: AWS Step Functions on the left, its trunk dropping to the
    approver, AWS KMS and Amazon DynamoDB, and one drop to the access point on the data row. The
    ingest direction reuses the same row, so the copy edge says so instead of drawing a leftward
    arrow.
    """
    return Diagram(
        name="archive-measured-overview",
        diagram_id="archive-measured-overview",
        width=990,
        height=990,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 950),),
        frames=(
            Frame("measured", "amo_frame_measured", 25, 70, 940, 330),
            Frame("control", "amo_frame_control", 25, 430, 940, 320),
        ),
        boxes=(
            Box("m1", "amo_m1", 40, 115, 445, 130),
            Box("m2", "amo_m2", 505, 115, 445, 130),
            Box("m3", "amo_m3", 40, 260, 445, 125),
            Box("m4", "amo_m4", 505, 260, 445, 125),
            Box("approver", "amo_approver", 370, 580, 110, 80),
        ),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 170, 480),
            Node("kms", "kms", "amo_kms", 560, 580),
            Node("ddb", "dynamodb", "amo_ddb", 800, 580),
            Node("fsx", "fsx_ontap", "avd_fsx", 60, 810),
            Node("ap", "s3_access_point", "avd_ap", 300, 826),
            Node("s3", "s3", "amo_bucket", 560, 810),
        ),
        edges=(
            Edge(
                "e_calls",
                "sfn",
                "ap",
                "amo_calls_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 548),),
                label_at=0.85,
                label_offset=(-60, -15),
            ),
            Edge(
                "e_appr",
                "sfn",
                "approver",
                "amo_ask_edge",
                exit_at=(1.0, 0.75),
                entry_at=(0.5, 0.0),
                points=((425, 540),),
                label_at=0.85,
                label_offset=(70, 0),
            ),
            Edge(
                "e_kms",
                "sfn",
                "kms",
                "amo_sign_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                points=((600, 520),),
                label_at=0.85,
                label_offset=(35, 0),
            ),
            Edge(
                "e_ddb",
                "sfn",
                "ddb",
                "amo_ledger_edge",
                exit_at=(1.0, 0.0),
                entry_at=(0.5, 0.0),
                points=((840, 480),),
                label_at=0.85,
                label_offset=(35, 0),
            ),
            Edge("e_fsx", "fsx", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_copy",
                "ap",
                "s3",
                "amo_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -45),
            ),
        ),
    )


def _archive_direction_measured() -> Diagram:
    """What the measured article measured in the archive direction: three results above the pieces.

    The three boxes carry only values that are in the article's tables. The ingest results of the
    older overview (1,000 files) belong to the ingest article and are not drawn here. Below them
    the control frame and the data row follow the direction figures: AWS Step Functions on the left,
    its trunk dropping to the approver, AWS Lambda, AWS KMS and Amazon DynamoDB, and one drop to the
    access point on the data row, which copies from the volume to the archive bucket.
    """
    return Diagram(
        name="archive-direction-measured",
        diagram_id="archive-direction-measured",
        width=990,
        height=1000,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 960),),
        frames=(
            Frame("measured", "adm_frame_measured", 25, 70, 940, 345),
            Frame("control", "amo_frame_control", 25, 445, 940, 320),
        ),
        boxes=(
            Box("m1", "adm_m1", 40, 115, 910, 90),
            Box("m2", "adm_m2", 40, 215, 910, 90),
            Box("m3", "adm_m3", 40, 315, 910, 90),
            Box("approver", "amo_approver", 380, 595, 110, 80),
        ),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 170, 495),
            Node("lam", "lambda", "adm_lambda", 530, 595),
            Node("kms", "kms", "amo_kms", 690, 595),
            Node("ddb", "dynamodb", "amo_ddb", 850, 595),
            Node("fsx", "fsx_ontap", "avd_fsx", 60, 835),
            Node("ap", "s3_access_point", "avd_ap", 300, 851),
            Node("arc", "s3", "adf_archive_bucket", 560, 835),
        ),
        edges=(
            Edge(
                "e_calls",
                "sfn",
                "ap",
                "adf_calls_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 563),),
                label_at=0.85,
                label_offset=(-115, -15),
            ),
            Edge(
                "e_appr",
                "sfn",
                "approver",
                "adm_ask_edge",
                exit_at=(1.0, 0.75),
                entry_at=(0.5, 0.0),
                points=((435, 555),),
                label_at=0.85,
                label_offset=(-44, -10),
            ),
            Edge(
                "e_lam",
                "sfn",
                "lam",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                points=((570, 535),),
            ),
            Edge(
                "e_kms",
                "sfn",
                "kms",
                "amo_sign_edge",
                exit_at=(1.0, 0.25),
                entry_at=(0.5, 0.0),
                points=((730, 515),),
                label_at=0.85,
                label_offset=(35, 0),
            ),
            Edge(
                "e_ddb",
                "sfn",
                "ddb",
                "amo_ledger_edge",
                exit_at=(1.0, 0.0),
                entry_at=(0.5, 0.0),
                points=((890, 495),),
                label_at=0.85,
                label_offset=(35, 0),
            ),
            Edge("e_fsx", "fsx", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_copy",
                "ap",
                "arc",
                "adm_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -40),
            ),
        ),
    )


def _ingest_file_governance() -> Diagram:
    """Figure C1: what an ingested file lands under on the volume, and who may open it.
    Top: the serverless copy. Middle: the source bucket, the access point (whose file system user
    owns what is created) and, to its right, the SMB or NFS client. Below: the file system, with the
    SVM around the volume, the parent directory that carries the permissions, and the ingested file.
    Inside the SVM two frames split the access point user by type: WINDOWS (workgroup local users or
    AD domain users) and UNIX (local UNIX users or LDAP users). Under the file system sit the two
    external identity sources, AWS Directory Service and the LDAP server on Amazon EC2. Both of the
    client's edges end at the file: one is the allowed user, one the refused user.
    """
    return Diagram(
        name="ingest-file-governance",
        diagram_id="ingest-file-governance",
        width=990,
        height=1490,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 1450),),
        frames=(
            Frame("control", "igv_frame_control", 25, 70, 940, 190),
            Frame("fs", "igv_frame_fs", 25, 480, 940, 665),
            Frame("svm", "igv_frame_svm", 270, 530, 685, 585),
            Frame("wfr", "igv_frame_win", 285, 785, 320, 305),
            Frame("ufr", "igv_frame_unix", 620, 785, 320, 305),
        ),
        boxes=(Box("acl", "igv_acl_box", 285, 675, 655, 95),),
        notes=(Note("note", "igv_note", 25, 1360, 940, 100),),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 70, 110),
            Node("lam", "lambda", "igv_lambda", 270, 110),
            Node("src", "s3", "igv_bucket", 40, 300),
            Node("ap", "s3_access_point", "igv_ap", 350, 316),
            Node("ec2", "ec2", "igv_ec2", 595, 300),
            Node("fsx", "fsx_ontap", "igv_fsx", 120, 530),
            Node("vol", "disk", "igv_volume", 466, 590),
            Node("dir", "folder", "igv_dir", 656, 590),
            Node("file", "document", "igv_file", 836, 590),
            Node("wl", "users", "igv_wl", 421, 850),
            Node("wad", "users", "igv_wad", 421, 975),
            Node("ul", "users", "igv_ul", 756, 850),
            Node("uldap", "users", "igv_uldap", 756, 975),
            Node("ad", "directory_service", "igv_ad", 405, 1205),
            Node("ldap", "ec2", "igv_ldap", 740, 1205),
        ),
        edges=(
            Edge(
                "e_run",
                "sfn",
                "lam",
                "igv_run_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge("e_copy", "lam", "ap", exit_at=(1.0, 0.5), entry_at=(0.5, 0.0)),
            Edge(
                "e_src",
                "src",
                "ap",
                "igv_source_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge("e_ap", "ap", "svm", exit_at=(1.0, 0.5), entry_at=(0.4, 0.0)),
            Edge("e_fsx", "fsx", "svm", exit_at=(1.0, 0.5), entry_at=(0.0, 0.1)),
            Edge("e_vol", "vol", "dir", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("e_dir", "dir", "file", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_allow",
                "ec2",
                "file",
                "igv_allow_edge",
                exit_at=(1.0, 0.35),
                entry_at=(0.75, 0.0),
                label_at=-0.45,
                label_offset=(30, -22),
            ),
            Edge(
                "e_deny",
                "ec2",
                "file",
                "igv_deny_edge",
                exit_at=(1.0, 0.65),
                entry_at=(0.25, 0.0),
                label_at=-0.45,
                label_offset=(-30, 22),
            ),
            Edge(
                "e_ad",
                "wfr",
                "ad",
                "igv_ad_edge",
                exit_at=(0.5, 1.0),
                entry_at=(0.5, 0.0),
                label_offset=(110, 40),
            ),
            Edge(
                "e_ldap",
                "ufr",
                "ldap",
                "igv_ldap_edge",
                exit_at=(0.5, 1.0),
                entry_at=(0.5, 0.0),
                label_offset=(90, 40),
            ),
        ),
    )


def _ingest_file_governance_audit() -> Diagram:
    """Figure C2: the two records one CopyObject leaves, and what each one holds.
    Top: an OIDC caller. Amazon Cognito issues the token, the IAM OIDC provider trusts it, and
    AssumeRoleWithWebIdentity gives the caller an IAM role session. Below that row the IAM caller
    reaches the access point. From there one branch goes to AWS CloudTrail (the S3 side) and one to
    the volume with audit events, which go to the ONTAP audit log (the file side). The two records
    share no user field; the note says they are matched by key and time.
    """
    return Diagram(
        name="ingest-file-governance-audit",
        diagram_id="ingest-file-governance-audit",
        width=990,
        height=1180,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 1140),),
        frames=(
            Frame("oidc", "iga_frame_oidc", 25, 70, 560, 170),
            Frame("s3rec", "iga_frame_s3", 400, 270, 565, 380),
            Frame("filerec", "iga_frame_file", 25, 680, 940, 370),
        ),
        boxes=(
            Box("trailbox", "iga_trail_box", 420, 462, 525, 170),
            Box("filebox", "iga_file_box", 45, 915, 900, 110),
        ),
        notes=(Note("note", "iga_note", 25, 1070, 940, 70),),
        nodes=(
            Node("cognito", "cognito", "iga_cognito", 60, 110),
            Node("iam", "iam", "iga_iam", 330, 110),
            Node("caller", "user", "iga_caller", 50, 330),
            Node("ap", "s3_access_point", "iga_ap", 230, 330),
            Node("trail", "cloudtrail", "iga_trail", 440, 314),
            Node("s3", "s3", "iga_s3", 640, 314),
            Node("fsx", "fsx_ontap", "iga_fsx", 290, 740),
            Node("log", "logs", "iga_log", 600, 756),
        ),
        edges=(
            Edge(
                "e_token",
                "cognito",
                "iam",
                "iga_token_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge(
                "e_assume",
                "oidc",
                "caller",
                "iga_assume_edge",
                exit_at=(0.0875, 1.0),
                entry_at=(0.5, 0.0),
                label_offset=(135, 0),
            ),
            Edge(
                "e_call",
                "caller",
                "ap",
                "iga_call_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge("e_trail", "ap", "trail", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("e_fsx", "ap", "fsx", exit_at=(1.0, 0.5), entry_at=(0.5, 0.0)),
            Edge(
                "e_deliver",
                "trail",
                "s3",
                "iga_deliver_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
            Edge(
                "e_audit",
                "fsx",
                "log",
                "iga_audit_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -20),
            ),
        ),
    )


def _archive_direction_flow() -> Diagram:
    """The archive direction alone: who calls what, and where the bytes go.

    AWS Step Functions sits at the left of the control frame. Its trunk runs right and drops to each
    callee, and the drop to the access point lands left of everything else so it crosses no label.
    The approver is a box on the same row, with an edge to the AWS Lambda function that records the
    approval. The data row reads from the volume to the archive bucket, and the optional second
    bucket hangs beneath it, fed from the access point directly.
    """
    return Diagram(
        name="archive-direction-flow",
        diagram_id="archive-direction-flow",
        width=990,
        height=1000,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 850),),
        frames=(Frame("control", "adf_frame", 25, 70, 940, 370),),
        boxes=(Box("approver", "avd_approver_box", 370, 250, 110, 80),),
        notes=(Note("note", "adf_note", 25, 890, 940, 80),),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 170, 110),
            Node("lam_appr", "lambda", "aio_lambda", 520, 250),
            Node("lam_hash", "lambda", "adf_lambda_hash", 645, 250),
            Node("far", "fargate", "adf_fargate", 760, 250),
            Node("ddb", "dynamodb", "adf_dynamodb", 870, 250),
            Node("fsx", "fsx_ontap", "avd_fsx", 60, 520),
            Node("ap", "s3_access_point", "avd_ap", 300, 536),
            Node("arc", "s3", "adf_archive_bucket", 560, 520),
            Node("sec", "s3", "adf_second_bucket", 560, 720),
        ),
        edges=(
            Edge(
                "e_calls",
                "sfn",
                "ap",
                "adf_calls_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 178),),
                label_at=0.85,
                label_offset=(-115, -15),
            ),
            Edge(
                "e_appr",
                "sfn",
                "approver",
                "aio_ask_edge",
                exit_at=(1.0, 0.75),
                entry_at=(0.5, 0.0),
                points=((425, 170),),
                label_at=0.6,
                label_offset=(95, 0),
            ),
            Edge(
                "e_reply",
                "approver",
                "lam_appr",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
            Edge(
                "e_hash",
                "sfn",
                "lam_hash",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                points=((685, 150),),
            ),
            Edge(
                "e_far",
                "sfn",
                "far",
                exit_at=(1.0, 0.25),
                entry_at=(0.5, 0.0),
                points=((800, 130),),
            ),
            Edge(
                "e_ddb",
                "sfn",
                "ddb",
                exit_at=(1.0, 0.0),
                entry_at=(0.5, 0.0),
                points=((910, 110),),
            ),
            Edge("e_fsx", "fsx", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_copy",
                "ap",
                "arc",
                "adf_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -40),
            ),
            Edge(
                "e_second",
                "ap",
                "sec",
                "adf_second_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.0, 0.5),
                label_offset=(-90, 30),
            ),
        ),
    )


def _ingest_from_bucket() -> Diagram:
    """The ingest direction alone, drawn with the source bucket on the left.

    Same control frame as the archive figure, so the two read alike: the callee that differs is
    the AWS Lambda function that reads the file back instead of hashing the source, and AWS Fargate
    also copies above 5 GiB. Nothing in this direction deletes, so there is no delete label.
    """
    return Diagram(
        name="ingest-from-bucket",
        diagram_id="ingest-from-bucket",
        width=990,
        height=840,
        groups=(Group("aws_cloud", "aws_cloud", 10, 20, 960, 690),),
        frames=(Frame("control", "ifb_frame", 25, 70, 940, 370),),
        boxes=(Box("approver", "aio_approver_default", 370, 250, 110, 80),),
        notes=(Note("note", "ifb_note", 25, 730, 940, 80),),
        nodes=(
            Node("sfn", "step_functions", "avd_sfn", 170, 110),
            Node("lam_appr", "lambda", "aio_lambda", 520, 250),
            Node("lam_check", "lambda", "ifb_lambda_check", 645, 250),
            Node("far", "fargate", "ifb_fargate", 760, 250),
            Node("ddb", "dynamodb", "adf_dynamodb", 870, 250),
            Node("src", "s3", "ifb_source_bucket", 90, 520),
            Node("ap", "s3_access_point", "avd_ap", 300, 536),
            Node("fsx", "fsx_ontap", "avd_fsx", 720, 520),
        ),
        edges=(
            Edge(
                "e_calls",
                "sfn",
                "ap",
                "ifb_calls_edge",
                exit_at=(1.0, 0.85),
                entry_at=(0.5, 0.0),
                points=((324, 178),),
                label_at=0.85,
                label_offset=(120, -15),
            ),
            Edge(
                "e_appr",
                "sfn",
                "approver",
                "aio_ask_edge",
                exit_at=(1.0, 0.75),
                entry_at=(0.5, 0.0),
                points=((425, 170),),
                label_at=0.6,
                label_offset=(95, 0),
            ),
            Edge(
                "e_reply",
                "approver",
                "lam_appr",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
            Edge(
                "e_check",
                "sfn",
                "lam_check",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                points=((685, 150),),
            ),
            Edge(
                "e_far",
                "sfn",
                "far",
                exit_at=(1.0, 0.25),
                entry_at=(0.5, 0.0),
                points=((800, 130),),
            ),
            Edge(
                "e_ddb",
                "sfn",
                "ddb",
                exit_at=(1.0, 0.0),
                entry_at=(0.5, 0.0),
                points=((910, 110),),
            ),
            Edge(
                "e_copy",
                "src",
                "ap",
                "ifb_copy_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -62),
            ),
            Edge(
                "e_fsx",
                "ap",
                "fsx",
                "ifb_exists_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, 34),
            ),
        ),
    )


def _ebs_multi_az_block_storage_design() -> Diagram:
    """Two ways to keep block data synchronously in two AZs, and what each measured.

    The AZ boundaries are the subject: the active or preferred side on the left, the standby side on
    the right, with one synchronous-replication edge per implementation. One client writes to both.
    The measured write times and who starts a failover are short text in the notes column; the same
    facts are tables in the EBS multi-AZ note. Wide and short so the image serves as the blog cover.
    """
    return Diagram(
        name="ebs-multi-az-block-storage-design",
        diagram_id="ebs-multi-az-block-storage-design",
        width=1010,
        height=640,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 580),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                515,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        frames=(
            Frame("az_active", "maz_az_active", 70, 125, 380, 445),
            Frame("az_standby", "maz_az_standby", 480, 125, 230, 445),
        ),
        notes=(Note("notes", "maz_notes", 770, 30, 220, 580),),
        nodes=(
            Node("ec2", "ec2", "maz_ec2", 90, 200),
            Node("ebs_active", "ebs_volume", "maz_ebs_active", 336, 216),
            Node("fsx_preferred", "fsx_ontap", "maz_fsx_preferred", 320, 400),
            Node("ebs_standby", "ebs_volume", "maz_ebs_standby", 601, 216),
            Node("fsx_standby", "fsx_ontap", "maz_fsx_standby", 585, 400),
        ),
        edges=(
            Edge(
                "e1",
                "ec2",
                "ebs_active",
                "maz_block_write",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
            Edge(
                "e2",
                "ec2",
                "fsx_preferred",
                "maz_lun_access",
                exit_at=(1.0, 0.75),
                entry_at=(0.0, 0.5),
                label_at=0.0,
                label_offset=(0, 0),
            ),
            Edge(
                "e3",
                "ebs_active",
                "ebs_standby",
                "maz_sync",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(40, -26),
            ),
            Edge(
                "e4",
                "fsx_preferred",
                "fsx_standby",
                "maz_sync",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(40, -26),
            ),
        ),
    )


def _ebs_adaptive_volumes_trim_check() -> Diagram:
    """What TRIM changes on gp3a and on gp3, and where each result was read.

    One instance trims two volumes. The top row reads gp3a stored data from the hourly CloudWatch
    metric; the bottom row reads gp3 Snapshot size. The results are short text in the notes column,
    and the same facts are tables in the Adaptive Volumes note. Wide and short so the image serves
    as the blog cover.
    """
    return Diagram(
        name="ebs-adaptive-volumes-trim-check",
        diagram_id="ebs-adaptive-volumes-trim-check",
        width=1010,
        height=560,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 500),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                435,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        notes=(Note("notes", "trim_notes", 770, 30, 220, 500),),
        nodes=(
            Node("ec2", "ec2", "trim_ec2", 100, 160),
            Node("gp3a", "ebs_volume", "trim_gp3a", 356, 176),
            Node("cw", "cloudwatch", "trim_cw", 580, 160),
            Node("gp3", "ebs_volume_gp3", "trim_gp3", 356, 366),
            Node("snap", "ebs_snapshot", "trim_snapshot", 596, 366),
        ),
        edges=(
            Edge(
                "e1",
                "ec2",
                "gp3a",
                "trim_fstrim",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
            Edge(
                "e2",
                "ec2",
                "gp3",
                "trim_fstrim",
                exit_at=(1.0, 0.75),
                entry_at=(0.0, 0.5),
                label_at=0.0,
                label_offset=(0, 0),
            ),
            Edge(
                "e3",
                "gp3a",
                "cw",
                "trim_hourly",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
            Edge(
                "e4",
                "gp3",
                "snap",
                "trim_create_snapshot",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
        ),
    )


def _vdi_fslogix_file_servers() -> Diagram:
    """The whole validation on one figure: who signs in, where the profile containers live, and what
    the two file servers share.
    The user PC signs in to the session hosts over RDP; the session hosts and the DiskSpd client
    reach both file servers over SMB. The two file systems sit in one frame because they were built
    to the same configuration and every edge reaches both of them, so the edges land on the frame
    rather than fanning out to each icon. Directory, namespace and licensing services are drawn
    without edges: every machine uses them, and drawing those edges would hide the profile path.
    Each edge leaves its source on the right and drops into the frame to the right of the source's
    label, so no vertical run crosses a two-line label; each edge label sits on one line to the left
    of its vertical run, below the first row of labels. Results are short text in the notes column;
    the same facts are tables in the article.
    """
    return Diagram(
        name="vdi-fslogix-file-servers",
        diagram_id="vdi-fslogix-file-servers",
        width=1010,
        height=770,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 710),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                645,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        frames=(Frame("storage", "vdi_storage_frame", 180, 360, 530, 180),),
        notes=(Note("notes", "vdi_notes", 770, 30, 220, 660),),
        nodes=(
            Node("pc", "ec2", "vdi_pc", 70, 140),
            Node("rdsh", "ec2", "vdi_rdsh", 250, 140),
            Node("loadgen", "ec2", "vdi_loadgen", 445, 140),
            Node("fsx_ontap", "fsx_ontap", "vdi_fsx_ontap", 270, 410),
            Node("fsx_windows", "fsx_windows", "vdi_fsx_windows", 530, 410),
            Node("ad", "directory_service", "vdi_ad", 110, 580),
            Node("dfs", "ec2", "vdi_dfs", 335, 580),
            Node("license", "license_manager", "vdi_license", 560, 580),
        ),
        edges=(
            Edge(
                "e_rdp",
                "pc",
                "rdsh",
                "vdi_rdp",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -14),
            ),
            Edge(
                "e_profile",
                "rdsh",
                "storage",
                "vdi_smb_profile",
                exit_at=(1.0, 0.75),
                entry_at=(0.434, 0.0),
                label_at=0.6,
                label_offset=(-100, 0),
            ),
            Edge(
                "e_diskspd",
                "loadgen",
                "storage",
                "vdi_smb_diskspd",
                exit_at=(1.0, 0.75),
                entry_at=(0.81, 0.0),
                label_at=0.6,
                label_offset=(-70, 0),
                points=((609, 200),),
            ),
        ),
    )


def _fsx_tiering_per_volume() -> Diagram:
    """Where FSx for ONTAP can choose a tier for each volume and FSx for Windows cannot.

    One client reaches both file systems over SMB. The FSx for ONTAP frame holds three volumes, each
    with its own tiering policy (None, Auto, All). The FSx for Windows frame holds one box: the whole
    file system is on SSD or on HDD, chosen at creation. What each policy moves and when is short
    text in the notes column; the measured values are tables in the notes of the repository.
    """
    return Diagram(
        name="fsx-tiering-per-volume",
        diagram_id="fsx-tiering-per-volume",
        width=1010,
        height=640,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 580),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                515,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        frames=(
            Frame("ontap", "tier_ontap_frame", 70, 270, 400, 300),
            Frame("windows", "tier_windows_frame", 490, 270, 220, 300),
        ),
        boxes=(
            Box("vol_a", "tier_vol_a", 215, 310, 245, 60),
            Box("vol_b", "tier_vol_b", 215, 400, 245, 60),
            Box("vol_c", "tier_vol_c", 215, 490, 245, 60),
            Box("win_box", "tier_windows_box", 500, 470, 200, 90),
        ),
        notes=(Note("notes", "tier_notes", 770, 30, 220, 580),),
        nodes=(
            Node("client", "ec2", "tier_client", 100, 130),
            Node("fsx_ontap", "fsx_ontap", "tier_fsx_ontap", 100, 370),
            Node("fsx_windows", "fsx_windows", "tier_fsx_windows", 560, 335),
        ),
        edges=(
            Edge(
                "e_ontap",
                "client",
                "ontap",
                "tier_smb",
                exit_at=(1.0, 0.7),
                entry_at=(0.45, 0.0),
                label_offset=(0, 10),
                points=((250, 186),),
            ),
            Edge(
                "e_windows",
                "client",
                "windows",
                "tier_smb",
                exit_at=(1.0, 0.3),
                entry_at=(0.5, 0.0),
                label_offset=(0, -14),
                points=((600, 154),),
            ),
        ),
    )


def _vdi_data_protection() -> Diagram:
    """Which protection fits each kind of VDI share, and the copy kept outside the account.

    The session host reaches both file systems over SMB. In the FSx for ONTAP frame each volume has a
    tiering policy and a protection (locked snapshots for profiles and home folders, SnapLock for
    retained records). FSx for Windows has one tier and shadow copies. AWS Backup copies both into a
    logically air-gapped vault. The notes column maps each event to the way back.
    """
    return Diagram(
        name="vdi-data-protection",
        diagram_id="vdi-data-protection",
        width=1010,
        height=815,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 765),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                700,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        frames=(
            Frame("windows", "prot_windows_frame", 70, 265, 180, 360),
            Frame("ontap", "prot_ontap_frame", 270, 265, 440, 360),
        ),
        boxes=(
            Box("win_box", "prot_windows_box", 80, 485, 160, 120),
            Box("vol_a", "prot_vol_a", 415, 305, 280, 90),
            Box("vol_b", "prot_vol_b", 415, 410, 280, 90),
            Box("vol_c", "prot_vol_c", 415, 515, 280, 90),
            Box("vault", "prot_vault", 520, 665, 190, 100),
        ),
        notes=(Note("notes", "prot_notes", 770, 30, 220, 765),),
        nodes=(
            Node("client", "ec2", "prot_client", 100, 130),
            Node("fsx_windows", "fsx_windows", "tier_fsx_windows", 120, 330),
            Node("fsx_ontap", "fsx_ontap", "tier_fsx_ontap", 300, 405),
            Node("backup", "aws_backup", "prot_backup", 390, 665),
        ),
        edges=(
            Edge(
                "e_windows",
                "client",
                "windows",
                "prot_smb",
                exit_at=(1.0, 0.6),
                entry_at=(0.89, 0.0),
                label_offset=(22, 0),
                points=((230, 178),),
            ),
            Edge(
                "e_ontap",
                "client",
                "ontap",
                "prot_smb",
                exit_at=(1.0, 0.4),
                entry_at=(0.5, 0.0),
                label_offset=(0, -14),
                points=((490, 162),),
            ),
            Edge(
                "e_windows_backup",
                "windows",
                "backup",
                exit_at=(0.5, 1.0),
                entry_at=(0.0, 0.5),
                points=((160, 705),),
            ),
            Edge(
                "e_ontap_backup",
                "ontap",
                "backup",
                exit_at=(0.364, 1.0),
                entry_at=(0.5, 0.0),
            ),
            Edge(
                "e_backup_vault",
                "backup",
                "vault",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.4),
            ),
        ),
    )


def _ios_dfs_exit() -> Diagram:
    """Before and after of leaving a DFS namespace for an SVM alias path.
    Top frame: the iPhone opens a DFS path, the namespace server answers with the target share, and
    the Files app shows "Content Unavailable". Bottom frame: the iPhone connects to the SVM by its
    alias and the folder opens. The six steps and the devices checked are in the notes column.
    """
    return Diagram(
        name="ios-dfs-exit",
        diagram_id="ios-dfs-exit",
        width=1010,
        height=680,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 720, 620),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                680,
                555,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
        ),
        frames=(
            Frame("before", "ios_frame_before", 70, 130, 640, 220),
            Frame("after", "ios_frame_after", 70, 380, 640, 240),
        ),
        notes=(Note("notes", "ios_notes", 770, 30, 220, 620),),
        nodes=(
            Node("client_b", "client", "ios_client", 125, 190),
            Node("dfs", "ec2", "ios_dfs_ec2", 330, 175),
            Node("fsx_b", "fsx_ontap", "ios_fsx_before", 560, 175),
            Node("client_a", "client", "ios_client", 125, 460),
            Node("fsx_a", "fsx_ontap", "ios_fsx_after", 560, 445),
        ),
        edges=(
            Edge(
                "e_dfs",
                "client_b",
                "dfs",
                "ios_edge_dfs",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge(
                "e_refer",
                "dfs",
                "fsx_b",
                "ios_edge_refer",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge(
                "e_alias",
                "client_a",
                "fsx_a",
                "ios_edge_alias",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
        ),
    )


def _ems_notification_paths() -> Diagram:
    """Where an EMS notification (mail, syslog, webhook) can travel from FSx for ONTAP.

    The measured boundary is the file system's preferred subnet: no TCP SYN reached a receiver in
    any other subnet or on the internet. So the figure puts a relay or proxy in that subnet and
    lets it carry the traffic on through the VPC's normal routing, here a transit gateway and a
    Direct Connect link to an on-premises internet egress. The figure is a staircase because every
    edge must read rightwards or downwards: each edge leaves its source on the right and drops onto
    the top of the next icon, to the right of the source's label. The failing paths are the second
    figure; the conditions are tables in the note.
    """
    return Diagram(
        name="ems-notification-paths",
        diagram_id="ems-notification-paths",
        width=960,
        height=1000,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 700, 640),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                570,
                430,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
            Group("vpc", "ems_vpc", 70, 120, 445, 245, gr_icon="group_vpc2"),
            Group(
                "subnet",
                "ems_subnet_preferred",
                90,
                160,
                405,
                185,
                gr_icon="group_security_group",
                kind="region",
            ),
            Group(
                "onprem",
                "ems_onprem",
                690,
                680,
                200,
                170,
                gr_icon="group_corporate_data_center",
            ),
        ),
        nodes=(
            Node("fsx_ontap", "fsx_ontap", "ems_fsx_ontap", 110, 210),
            Node("relay", "ec2", "ems_relay", 360, 210),
            Node("tgw", "transit_gateway", "ems_tgw", 490, 380),
            Node("dx", "direct_connect", "ems_dx", 620, 530),
            Node("egress", "servers", "ems_egress", 766, 720),
            Node("receiver", "internet", "ems_internet_receiver", 856, 885),
        ),
        edges=(
            Edge(
                "e_ems",
                "fsx_ontap",
                "relay",
                "ems_hop_ems",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -30),
            ),
            Edge("e_tgw", "relay", "tgw", exit_at=(1.0, 0.5), entry_at=(0.5, 0.0)),
            Edge("e_dx", "tgw", "dx", exit_at=(1.0, 0.5), entry_at=(0.5, 0.0)),
            Edge(
                "e_egress",
                "dx",
                "egress",
                exit_at=(0.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((600, 570), (600, 760)),
            ),
            Edge(
                "e_receiver",
                "egress",
                "receiver",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
            ),
        ),
    )


def _ems_notification_unreachable() -> Diagram:
    """The two paths that were measured and did not work.

    A receiver in another subnet of the same VPC saw no TCP SYN, and neither did an internet
    endpoint (a Lambda function URL) when no proxy was configured. Both edges are drawn the same way
    as a working edge, since the standard allows no colour or dash semantics; the label carries
    the outcome. The multi-AZ standby case is a time window, not a place, so it is a table row in
    the note rather than a third edge.
    """
    return Diagram(
        name="ems-notification-unreachable",
        diagram_id="ems-notification-unreachable",
        width=820,
        height=600,
        groups=(
            Group("aws_cloud", "aws_cloud", 30, 30, 760, 540),
            Group(
                "region",
                "region_apne1",
                50,
                75,
                720,
                470,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
            Group("vpc", "ems_vpc", 70, 120, 680, 235, gr_icon="group_vpc2"),
            Group(
                "subnet_a",
                "ems_subnet_preferred_short",
                90,
                160,
                270,
                175,
                gr_icon="group_security_group",
                kind="region",
            ),
            Group(
                "subnet_b",
                "ems_subnet_other",
                450,
                160,
                280,
                175,
                gr_icon="group_security_group",
                kind="region",
            ),
        ),
        nodes=(
            Node("fsx_ontap", "fsx_ontap", "ems_fsx_ontap", 170, 205),
            Node("other", "ec2", "ems_other_receiver", 560, 205),
            Node("lambda", "lambda", "ems_lambda_url", 560, 395),
        ),
        edges=(
            Edge(
                "e_other",
                "fsx_ontap",
                "other",
                "ems_no_syn",
                exit_at=(1.0, 0.4),
                entry_at=(0.0, 0.4),
                label_offset=(0, -30),
            ),
            Edge(
                "e_lambda",
                "fsx_ontap",
                "lambda",
                "ems_no_proxy",
                exit_at=(1.0, 0.75),
                entry_at=(0.0, 0.5),
                label_at=0.55,
                label_offset=(0, 0),
                points=((400, 265), (400, 435)),
            ),
        ),
    )


# Icons of the five cross-cloud figures that have no Dark file: the S3 Access Points resource
# icon (thin green outline) and the Google Cloud marks (blue and grey, 3.8:1 and 5.1:1 on the dark
# canvas and thinner at 48 px than the filled AWS service tiles). Compute Engine is a filled
# four-colour mark and stays as it is.
_CC_DARK_PLATE = ("s3_access_point", "gcp_storage", "gcp_vpn", "gcp_router")


def _cc_block(side: str, x0: int, y: int) -> tuple[tuple[Frame, ...], tuple[Node, ...]]:
    """One ONTAP cluster, drawn the same way on both clouds: cluster frame > SVM frame > volume and
    data endpoint, with the intercluster endpoint in the cluster and outside the SVM.
    `y` is the top of the cluster frame and `x0` its left edge. The badge straddles the frame's top
    left corner; for the cluster on Google Cloud it is the generic storage mark and stands for
    nothing but the frame. The Google Cloud cluster takes a blue frame so it is not read as the
    FSx for ONTAP file system.
    """
    gcp = side == "gcp"
    frames = (
        Frame(
            f"{side}_cluster",
            "cc_gcnv_title" if gcp else "cc_fsx_title",
            x0,
            y,
            510,
            265,
            kind="gcnv" if gcp else "cluster",
            indent=100,
        ),
        Frame(f"{side}_svm", "cc_svm", x0 + 20, y + 90, 330, 155, kind="svm"),
    )
    nodes = (
        Node(
            f"{side}_badge", "gcp_storage" if gcp else "fsx_ontap", "", x0 + 10, y - 30
        ),
        Node(f"{side}_dlif", "globe", "cc_dlif", x0 + 76, y + 135),
        Node(
            f"{side}_vol",
            "disk",
            "cc_vol_cache" if gcp else "cc_vol_origin",
            x0 + 236,
            y + 135,
        ),
        Node(f"{side}_ilif", "globe", "cc_ilif", x0 + 430, y + 135),
    )
    return frames, nodes


def _cc_both(
    cid: str,
    a: str,
    b: str,
    label: str,
    x: int,
    y1: int,
    y2: int,
    *,
    at: float,
    offset: tuple[int, int] = (0, 0),
) -> Edge:
    """A relationship drawn down the right-hand side: out of `a` on its right, down a vertical run
    at `x`, and into `b` on its right.
    The two ends sit on one vertical, so the flow gate's verdict is "down". The run stays in the
    gap between the frames' own edges, and the label sits where no frame line crosses it.
    """
    return Edge(
        cid,
        a,
        b,
        label,
        exit_at=(1.0, 0.5),
        entry_at=(1.0, 0.5),
        label_at=at,
        label_offset=offset,
        points=((x, y1), (x, y2)),
        both=True,
    )


def _cc_overview() -> Diagram:
    """Both clouds, the path between them, and the Origin-to-Cache relationship.
    The route is one chain per side: the intercluster LIF, the VPN endpoint, and the tunnels
    between the two endpoints. Cluster peer, SVM peer and FlexCache traffic all take that route, so
    the figure draws it once.
    """
    x0, ay, gy = 210, 185, 660
    aws_frames, aws_nodes = _cc_block("aws", x0, ay)
    gcp_frames, gcp_nodes = _cc_block("gcp", x0, gy)
    ra, rg = ay + 159, gy + 159  # the icon-row centres on each side
    run = (
        x0 + 328
    )  # the FlexCache run, inside the SVM between the volume label and the SVM edge
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-overview",
        diagram_id="crosscloud-flexcache-overview",
        width=980,
        height=1135,
        groups=(
            Group("aws", "aws_cloud", 30, 30, 920, 480),
            Group(
                "region",
                "region_apne1",
                45,
                70,
                890,
                420,
                gr_icon="group_region",
                kind="region",
                dashed=True,
            ),
            Group("vpc", "ems_vpc", 195, 110, 540, 360, gr_icon="group_vpc2"),
        ),
        frames=(
            Frame("gcp", "cc_gcp_frame", 30, 580, 920, 365, kind="cloud"),
            *aws_frames,
            *gcp_frames,
        ),
        notes=(Note("legend", "cc_legend_overview", 30, 975, 920, 135),),
        nodes=(
            *aws_nodes,
            *gcp_nodes,
            Node("avpn", "aws_vpn", "cc_aws_vpn", 780, ra - 40),
            Node("gvpn", "gcp_vpn", "cc_gcp_vpn", 780, rg - 40),
            Node("gce", "gcp_compute", "cc_gce", 60, rg - 40),
        ),
        edges=(
            Edge(
                "flex",
                "aws_vol",
                "gcp_vol",
                "cc_e_flex",
                exit_at=(1.0, 0.5),
                entry_at=(1.0, 0.5),
                label_at=-0.13,
                label_offset=(-100, 0),
                points=((run, ra), (run, rg)),
            ),
            Edge(
                "aroute",
                "aws_ilif",
                "avpn",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                both=True,
            ),
            Edge(
                "tunnel",
                "avpn",
                "gvpn",
                "cc_e_tunnel",
                exit_at=(1.0, 0.5),
                entry_at=(1.0, 0.5),
                label_at=-0.13,
                label_offset=(-60, 0),
                points=((905, ra), (905, rg)),
                both=True,
            ),
            Edge(
                "groute",
                "gcp_ilif",
                "gvpn",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                both=True,
            ),
            Edge(
                "client",
                "gce",
                "gcp_dlif",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
        ),
    )


def _cc_cover() -> Diagram:
    """The cover of the cross-cloud FlexCache article: a 1000 x 420 page exported at 2x, so the PNG
    is 2000 x 840. dev.to crops it to 1000 x 420 and Hatena resizes it to 1200 x 504; a social card
    crops the sides, so everything sits at least 100 px from the left and right edges.
    The title is at the left, the Origin to Cache relationship at the right. The relationship is
    drawn between the two cloud frames, not between the icons, because an icon's name sits under it
    and an arrow from the icon would run through the name.
    """
    ax, fw = 590, 310  # left edge and width of both cloud frames
    cx = ax + fw // 2  # icon column
    ay, gy, fh = 28, 246, 162
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-cover",
        diagram_id="crosscloud-flexcache-cover",
        width=1000,
        height=420,
        border=0,
        backdrop=True,
        fonts=(20, 20),
        dark_background="#111111",
        groups=(Group("aws", "aws_cloud", ax, ay, fw, fh),),
        frames=(Frame("gcp", "cv_gcp", ax, gy, fw, fh, kind="cloud", indent=34),),
        boxes=(
            Box("tag_origin", "cv_origin", ax + fw - 86, ay + 6, 76, 28),
            Box("tag_cache", "cv_cache", ax + fw - 86, gy + 6, 76, 28),
        ),
        texts=(
            Text("title", "cv_title", 100, 134, 470, 130, 26, bold=True),
            Text("subtitle", "cv_subtitle", 100, 272, 470, 30, 18, muted=True),
        ),
        nodes=(
            Node("fsx", "fsx_ontap", "cv_fsx", cx - 40, ay + 46),
            Node("gcnv", "gcp_storage", "cv_gcnv", cx - 40, gy + 46),
        ),
        edges=(
            Edge(
                "flex",
                "aws",
                "gcp",
                "cv_edge",
                exit_at=(0.5, 1.0),
                entry_at=(0.5, 0.0),
                label_at=0.0,
                label_offset=(70, 0),
            ),
        ),
    )


def _cc_rebuild_order() -> Diagram:
    """What has to exist before what. An arrow runs from a prerequisite to the thing built on it.
    The cluster peer and the SVM peer are two boxes: the second is created after the first.
    """
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-rebuild-order",
        diagram_id="crosscloud-flexcache-rebuild-order",
        width=960,
        height=765,
        boxes=(
            Box("psa", "cc_d_psa", 30, 60, 170, 100),
            Box("pool", "cc_d_pool", 290, 60, 210, 100),
            Box("cpeer", "cc_d_cpeer", 530, 130, 240, 200),
            Box("speer", "cc_d_speer", 800, 175, 130, 110),
        ),
        notes=(
            Note("legend", "cc_legend_dep", 30, 545, 900, 90),
            Note("notes", "cc_dep_notes", 30, 655, 900, 90),
        ),
        nodes=(
            Node("vpn", "gcp_vpn", "cc_d_vpn", 75, 266),
            Node("router", "gcp_router", "cc_d_router", 355, 250),
            Node("cache", "disk", "cc_d_cache", 841, 410),
        ),
        edges=(
            Edge("e_pool", "psa", "pool", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_adv",
                "psa",
                "router",
                "cc_e_advertise",
                exit_at=(1.0, 0.85),
                entry_at=(0.0, 0.3),
                points=((245, 145), (245, 274)),
                label_at=-0.2,
                label_offset=(0, 0),
            ),
            Edge("e_vpn", "vpn", "router", exit_at=(1.0, 0.5), entry_at=(0.0, 0.7)),
            Edge(
                "e_pool_peer",
                "pool",
                "cpeer",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.2),
                points=((520, 110), (520, 170)),
            ),
            Edge(
                "e_router_peer",
                "router",
                "cpeer",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.8),
            ),
            Edge("e_svm", "cpeer", "speer", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_cache",
                "speer",
                "cache",
                "cc_e_flexcache",
                exit_at=(0.5, 1.0),
                entry_at=(0.5, 0.0),
                label_offset=(-60, 0),
            ),
        ),
    )


def _cc_peering_layers() -> Diagram:
    """Two peerings, one above the other: the cluster peer joins the intercluster LIFs (layer 1),
    and the SVM peer, made after it, joins the two SVMs (layer 2)."""
    x0, ay, gy = 210, 100, 545
    aws_frames, aws_nodes = _cc_block("aws", x0, ay)
    gcp_frames, gcp_nodes = _cc_block("gcp", x0, gy)
    svm_run, lif_run = x0 + 378, x0 + 535
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-peering-layers",
        diagram_id="crosscloud-flexcache-peering-layers",
        width=960,
        height=1000,
        groups=(Group("aws", "aws_cloud", 30, 30, 900, 355),),
        frames=(
            Frame("gcp", "cc_gcp_frame", 30, 475, 900, 355, kind="cloud"),
            *aws_frames,
            *gcp_frames,
        ),
        notes=(Note("legend", "cc_legend_peering", 30, 860, 900, 135),),
        nodes=(*aws_nodes, *gcp_nodes),
        edges=(
            _cc_both(
                "svmpeer",
                "aws_svm",
                "gcp_svm",
                "cc_e_peer_svm",
                svm_run,
                ay + 167,
                gy + 167,
                at=-0.24,
                offset=(-110, 0),
            ),
            _cc_both(
                "clusterpeer",
                "aws_ilif",
                "gcp_ilif",
                "cc_e_peer_cluster",
                lif_run,
                ay + 159,
                gy + 159,
                at=-0.185,
                offset=(100, 0),
            ),
        ),
    )


def _cc_data_paths() -> Diagram:
    """Who writes where, and how the Origin volumes reach the Cache volumes.
    The loop (write to Origin, FlexCache to Cache, read from Cache) cannot be drawn rightwards and
    downwards with one VM icon, so the Compute Engine VM that writes appears once per protocol on
    the left and once on the right as the reader; a note says it is one VM. Rows: UNIX volume and
    NFS above, NTFS volume and SMB below. The S3 API writers are outside both clouds because the
    record does not say where that VM runs.
    """
    r1, r2 = 360, 650
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-data-paths",
        diagram_id="crosscloud-flexcache-data-paths",
        width=990,
        height=1125,
        groups=(Group("aws", "aws_cloud", 190, 30, 400, 790),),
        frames=(
            Frame("gcp", "cc_gcp_frame", 610, 30, 365, 790, kind="cloud"),
            Frame(
                "aws_cluster",
                "cc_fsx_title",
                205,
                100,
                370,
                700,
                kind="cluster",
                indent=100,
            ),
            Frame("aws_svm", "cc_svm", 220, 190, 340, 590, kind="svm"),
            Frame(
                "gcp_cluster",
                "cc_gcnv_title",
                625,
                100,
                225,
                700,
                kind="gcnv",
                indent=85,
            ),
            Frame("gcp_svm", "cc_svm", 640, 190, 200, 590, kind="svm"),
        ),
        notes=(
            Note("legend", "cc_legend_paths", 30, 850, 930, 90),
            Note("notes", "cc_paths_notes", 30, 960, 930, 135),
        ),
        nodes=(
            Node("aws_badge", "fsx_ontap", "", 215, 70),
            Node("gcp_badge", "gcp_storage", "", 615, 70),
            Node("gw_nfs", "gcp_compute", "cc_p_gce_w_nfs", 50, 192),
            Node("gw_smb", "gcp_compute", "cc_p_gce_w_smb", 50, 490),
            Node("s3u", "client", "cc_p_s3", 66, r1),
            Node("s3w", "client", "cc_p_s3", 66, r2),
            Node("apu", "s3_access_point", "cc_p_ap_unix", 276, r1),
            Node("apw", "s3_access_point", "cc_p_ap_win", 276, r2),
            Node("ou", "disk", "cc_p_origin_unix", 446, r1),
            Node("on", "disk", "cc_p_origin_ntfs", 446, r2),
            Node("cu", "disk", "cc_p_cache_nfs", 746, r1),
            Node("cn", "disk", "cc_p_cache_smb", 746, r2),
            Node("reader", "gcp_compute", "cc_p_reader", 871, r2 - 16),
        ),
        edges=(
            Edge(
                "w_nfs",
                "gw_nfs",
                "ou",
                "cc_e_nfs_w",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.25),
                points=((380, 232), (380, r1 + 12)),
                label_at=0.1,
                label_offset=(0, -22),
            ),
            Edge("w_s3u", "s3u", "apu", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("ap_ou", "apu", "ou", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "w_smb",
                "gw_smb",
                "on",
                "cc_e_smb_w",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.25),
                points=((380, 530), (380, r2 + 12)),
                label_at=0.1,
                label_offset=(0, -22),
            ),
            Edge("w_s3w", "s3w", "apw", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("ap_on", "apw", "on", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "fc_u",
                "ou",
                "cu",
                "cc_e_flexcache",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_at=0.56,
                label_offset=(0, -22),
            ),
            Edge(
                "fc_n",
                "on",
                "cn",
                "cc_e_flexcache",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_at=0.56,
                label_offset=(0, -22),
            ),
            Edge(
                "r_nfs",
                "cu",
                "reader",
                exit_at=(1.0, 0.5),
                entry_at=(0.5, 0.0),
                points=((908, r1 + 24),),
            ),
            Edge("r_smb", "cn", "reader", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
        ),
    )


def _cc_smb_read_methods() -> Diagram:
    """The Cache read over SMB in four ways, with the p50 of each, and the cause of the ~1 s spread.
    Origin above, Cache below, the Compute Engine VM that reads on the left of the Cache cluster.
    The cause box is joined by a plain line to the VM (cifs.ko) The control, an Origin SMB read
    that does not pass through the Cache, is a note joined by a plain line to the Origin CIFS server.
    """
    return Diagram(
        dark_plate=_CC_DARK_PLATE,
        name="crosscloud-flexcache-smb-read-methods",
        diagram_id="crosscloud-flexcache-smb-read-methods",
        width=960,
        height=1435,
        groups=(Group("aws", "aws_cloud", 30, 30, 900, 345),),
        frames=(
            Frame("gcp", "cc_gcp_frame", 30, 435, 900, 345, kind="cloud"),
            Frame(
                "aws_cluster",
                "cc_fsx_title",
                330,
                100,
                400,
                255,
                kind="cluster",
                indent=100,
            ),
            Frame("aws_svm", "cc_svm", 345, 190, 370, 150, kind="svm"),
            Frame(
                "gcp_cluster",
                "cc_gcnv_title",
                330,
                505,
                400,
                255,
                kind="gcnv",
                indent=110,
            ),
            Frame("gcp_svm", "cc_svm", 345, 595, 370, 150, kind="svm"),
            Frame("methods", "cc_s_methods", 30, 810, 900, 270),
        ),
        boxes=(
            Box("open", "cc_s_open", 50, 475, 260, 108),
            Box("control", "cc_s_control", 50, 95, 260, 120),
            Box("m1", "cc_s_m1", 45, 885, 205, 180),
            Box("m2", "cc_s_m2", 260, 885, 205, 180),
            Box("m3", "cc_s_m3", 475, 885, 205, 180),
            Box("m4", "cc_s_m4", 690, 885, 205, 180),
        ),
        notes=(
            Note("supp", "cc_s_supp", 30, 1110, 900, 180),
            Note("legend", "cc_legend_smb", 30, 1305, 900, 105),
        ),
        nodes=(
            Node("aws_badge", "fsx_ontap", "", 340, 70),
            Node("gcp_badge", "gcp_storage", "", 340, 475),
            Node("ovol", "disk", "cc_s_vol_origin", 556, 232),
            Node("ce", "gcp_compute", "cc_s_ce", 110, 621),
            Node("ocifs", "server", "cc_s_cifs", 396, 232),
            Node("cifs", "server", "cc_s_cifs", 396, 637),
            Node("vol", "disk", "cc_vol_cache", 556, 637),
        ),
        edges=(
            Edge(
                "flex",
                "ovol",
                "vol",
                "cc_e_flex",
                exit_at=(1.0, 0.5),
                entry_at=(1.0, 0.5),
                label_at=-0.185,
                label_offset=(-100, 0),
                points=((690, 256), (690, 661)),
            ),
            Edge(
                "smb",
                "ce",
                "cifs",
                "cc_e_smb3",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_at=-0.4,
                label_offset=(0, -22),
            ),
            Edge("read", "cifs", "vol", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge("oread", "ocifs", "ovol", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "control_origin",
                "control",
                "ocifs",
                exit_at=(0.5, 1.0),
                entry_at=(0.0, 0.5),
                plain=True,
            ),
            Edge(
                "cause_client",
                "open",
                "ce",
                exit_at=(0.385, 1.0),
                entry_at=(0.5, 0.0),
                plain=True,
            ),
        ),
    )


def _kiro_series_connectivity() -> Diagram:
    """Kiro surfaces and the four ways they reach FSx for ONTAP data.

    Four horizontal lanes keep every edge on a single row. An earlier version stacked
    shared targets in one column, and the exported image showed long edges crossing
    unrelated boxes. Repetition is the cheaper fix: each lane repeats the small
    target it needs instead of routing a line through another lane.
    """
    return Diagram(
        name="kiro-series-connectivity",
        diagram_id="kiro-series-connectivity",
        width=900,
        height=1040,
        boxes=(
            Box("lane1_mcp", "kiro_mcp", 350, 90, 200, 70),
            Box("lane2_knowledge", "kiro_local_knowledge", 260, 300, 200, 70),
            Box("lane2_mount", "kiro_mount", 520, 300, 180, 70),
            Box("lane3_web", "kiro_web_box", 40, 510, 210, 70),
            Box("lane3_mcp", "kiro_mcp", 350, 510, 200, 70),
            Box("lane4_mcp", "kiro_mcp", 350, 720, 200, 70),
            Box("powers", "kiro_powers_note", 40, 930, 800, 60),
        ),
        nodes=(
            Node("lane1_user", "user", "kiro_user", 40, 100),
            Node("lane1_clients", "client", "kiro_local_clients", 150, 100),
            Node("lane1_s3ap", "s3_access_point", "kiro_s3ap", 615, 105),
            Node("lane1_fsx", "fsx_ontap", "kiro_fsx", 780, 90),
            Node("lane2_crew", "server", "kiro_crew", 45, 315),
            Node("lane2_fsx", "fsx_ontap", "kiro_fsx", 780, 300),
            Node("lane3_s3ap", "s3_access_point", "kiro_s3ap", 615, 525),
            Node("lane3_fsx", "fsx_ontap", "kiro_fsx", 780, 510),
            Node("lane4_crew", "server", "kiro_crew", 45, 735),
            Node("lane4_bedrock", "bedrock", "kiro_bedrock", 615, 720),
            Node("lane4_vector", "s3", "kiro_vector", 780, 735),
        ),
        edges=(
            Edge("lane1_user_clients", "lane1_user", "lane1_clients", plain=True),
            Edge(
                "e_lane1_mcp",
                "lane1_clients",
                "lane1_mcp",
                "kiro_mcp_call",
                label_offset=(0, -28),
            ),
            Edge(
                "lane1_s3",
                "lane1_mcp",
                "lane1_s3ap",
                "kiro_s3_api",
                both=True,
                label_offset=(0, -28),
            ),
            Edge("lane1_attach", "lane1_s3ap", "lane1_fsx", plain=True),
            Edge(
                "lane2_folder",
                "lane2_crew",
                "lane2_knowledge",
                "kiro_folder",
                label_offset=(0, -55),
            ),
            Edge(
                "lane2_index",
                "lane2_knowledge",
                "lane2_mount",
                "kiro_local_index",
                label_offset=(0, -55),
            ),
            Edge(
                "e_lane2_mount",
                "lane2_mount",
                "lane2_fsx",
                "kiro_nfs_smb",
                both=True,
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -65),
            ),
            Edge(
                "e_lane3_mcp",
                "lane3_web",
                "lane3_mcp",
                "kiro_mcp_call",
                label_offset=(0, -28),
            ),
            Edge(
                "lane3_s3",
                "lane3_mcp",
                "lane3_s3ap",
                "kiro_s3_api",
                both=True,
                label_offset=(0, -28),
            ),
            Edge("lane3_attach", "lane3_s3ap", "lane3_fsx", plain=True),
            Edge(
                "e_lane4_mcp",
                "lane4_crew",
                "lane4_mcp",
                "kiro_mcp_call",
                label_offset=(0, -28),
            ),
            Edge(
                "lane4_retrieve",
                "lane4_mcp",
                "lane4_bedrock",
                "kiro_retrieve",
                both=True,
                label_offset=(0, -55),
            ),
            Edge(
                "lane4_index",
                "lane4_bedrock",
                "lane4_vector",
                "kiro_retrieve",
                both=True,
                label_offset=(0, -28),
            ),
        ),
    )


def _kiro_shared_volume_source_of_truth() -> Diagram:
    """One FSx for ONTAP volume used by an individual Kiro and a Shared Kiro Crew host.

    Every edge advances right or down: the two work surfaces sit above the volume, and the AWS
    services that read it through S3 Access Points sit to the right and below it. Both mounts
    share one trunk at x=340, and the three consumers share one trunk at x=765.
    """
    return Diagram(
        name="kiro-shared-volume-source-of-truth",
        diagram_id="kiro-shared-volume-source-of-truth",
        width=1000,
        height=1190,
        frames=(Frame("ssot", "kiro_ssot_frame", 390, 400, 220, 340, kind="dashed"),),
        boxes=(
            Box("protect", "kiro_protect", 410, 620, 180, 100),
            Box("others", "kiro_other_services", 820, 780, 160, 100),
        ),
        notes=(Note("notes", "kiro_notes_ssot", 40, 780, 720, 380),),
        nodes=(
            Node("team", "users", "kiro_team", 20, 110),
            Node("crew", "ec2", "kiro_shared_crew", 160, 90),
            Node("user", "user", "kiro_user", 20, 300),
            Node("ide", "client", "kiro_ide_cli", 160, 300),
            Node("fsx", "fsx_ontap", "kiro_fsx", 460, 460),
            Node("s3ap", "s3_access_point", "kiro_s3ap", 690, 476),
            Node("bedrock", "bedrock", "kiro_bedrock", 850, 460),
            Node("quick", "quick", "kiro_quick", 850, 620),
        ),
        edges=(
            Edge("e_team", "team", "crew"),
            Edge("e_user", "user", "ide", plain=True),
            Edge(
                "e_crew",
                "crew",
                "fsx",
                "kiro_nfs_smb",
                both=True,
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((350, 130), (350, 500)),
                label_at=-0.7,
                label_offset=(-20, -28),
            ),
            Edge(
                "e_ide",
                "ide",
                "fsx",
                "kiro_nfs_smb",
                both=True,
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((350, 324), (350, 500)),
                label_at=-0.7,
                label_offset=(0, -28),
            ),
            Edge(
                "e_s3",
                "fsx",
                "s3ap",
                "kiro_s3_api",
                both=True,
                label_offset=(35, -28),
            ),
            Edge(
                "e_bedrock",
                "s3ap",
                "bedrock",
                "kiro_retrieve",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -28),
            ),
            Edge(
                "e_quick",
                "s3ap",
                "quick",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((805, 500), (805, 660)),
            ),
            Edge(
                "e_others",
                "s3ap",
                "others",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((805, 500), (805, 830)),
            ),
        ),
    )


def _kiro_remote_ssh_private_paths() -> Diagram:
    """Remote SSH execution, private FSx for ONTAP access, and Kiro/Bedrock PrivateLink.

    Each lane repeats the same EC2 host so a reader can follow one connection at a time. The
    previous fan-out from one host made the Kiro API, Bedrock, NFS, and S3 edges cross each
    other's labels; five short horizontal lanes leave room for 18px labels above the arrows.
    """
    return Diagram(
        name="kiro-remote-ssh-private-paths",
        diagram_id="kiro-remote-ssh-private-paths",
        width=900,
        height=1590,
        frames=(
            Frame("vpc", "kiro_vpc", 200, 120, 660, 1080, kind="cloud"),
            Frame("subnet", "kiro_private_subnet", 210, 170, 640, 980),
        ),
        boxes=(),
        notes=(Note("notes", "kiro_notes_private", 40, 1230, 820, 320),),
        nodes=(
            Node("remote", "client", "kiro_local_clients", 40, 260),
            Node("ec2_ssh", "ec2", "kiro_ec2", 280, 250),
            Node("ec2_nfs", "ec2", "kiro_ec2", 280, 390),
            Node("fsx_nfs", "fsx_ontap", "kiro_fsx", 680, 390),
            Node("ec2_s3", "ec2", "kiro_ec2", 280, 610),
            Node("s3ap", "s3_access_point", "kiro_s3ap", 480, 620),
            Node("fsx_s3", "fsx_ontap", "kiro_fsx", 700, 610),
            Node("ec2_api", "ec2", "kiro_ec2", 280, 830),
            Node("privatelink", "privatelink", "kiro_privatelink", 680, 830),
            Node("ec2_bedrock", "ec2", "kiro_ec2", 280, 1010),
            Node("bedrock", "bedrock", "kiro_bedrock_privatelink", 680, 1010),
        ),
        edges=(
            Edge(
                "e_ssh",
                "remote",
                "ec2_ssh",
                "kiro_ssh",
                label_offset=(170, -60),
            ),
            Edge(
                "e_ec2_fsx",
                "ec2_nfs",
                "fsx_nfs",
                "kiro_nfs_smb",
                both=True,
                label_offset=(0, -28),
            ),
            Edge(
                "e_ec2_s3ap",
                "ec2_s3",
                "s3ap",
                "kiro_s3_api",
                both=True,
                label_offset=(0, -28),
            ),
            Edge("e_s3ap_fsx", "s3ap", "fsx_s3", plain=True),
            Edge(
                "e_ec2_privatelink",
                "ec2_api",
                "privatelink",
                "kiro_api_call",
                label_offset=(0, -28),
            ),
            Edge(
                "e_ec2_bedrock",
                "ec2_bedrock",
                "bedrock",
                "kiro_bedrock_runtime",
                label_offset=(0, -75),
            ),
        ),
    )


def _kiro_cloud_session_vpc() -> Diagram:
    """Kiro Web/Mobile cloud sandbox reaching a customer VPC through a VPC connection."""
    return Diagram(
        name="kiro-cloud-session-vpc",
        diagram_id="kiro-cloud-session-vpc",
        width=920,
        height=860,
        frames=(
            Frame("sandbox", "kiro_cloud_sandbox", 230, 60, 300, 240, kind="dashed"),
            Frame("vpc", "kiro_vpc", 600, 40, 300, 700, kind="cloud"),
            Frame("subnet", "kiro_private_subnet", 625, 120, 270, 560),
        ),
        boxes=(
            Box("cloud_tools", "kiro_cloud_tools", 270, 160, 220, 70),
            Box("vpc_connection", "kiro_vpc_connection", 635, 190, 190, 80),
        ),
        notes=(Note("notes", "kiro_notes_cloud", 40, 400, 420, 210),),
        nodes=(
            Node("user", "user", "kiro_user", 50, 100),
            Node("fsx", "fsx_ontap", "kiro_fsx", 700, 390),
            Node("s3ap", "s3_access_point", "kiro_s3ap", 790, 590),
        ),
        edges=(
            Edge(
                "e_user_cloud",
                "user",
                "sandbox",
                "kiro_https",
                label_offset=(-40, -75),
            ),
            Edge(
                "e_tools_vpc",
                "cloud_tools",
                "vpc_connection",
                "kiro_vpc_connection",
                label_offset=(-120, 50),
            ),
            Edge(
                "e_vpc_fsx",
                "vpc_connection",
                "fsx",
                "kiro_nfs_smb",
                both=True,
                label_offset=(-200, 0),
            ),
            Edge(
                "e_vpc_s3ap",
                "vpc_connection",
                "s3ap",
                "kiro_s3_api",
                both=True,
                entry_at=(1.0, 0.5),
                points=((880, 230), (880, 614)),
                label_offset=(-200, -130),
            ),
            Edge("e_s3ap_fsx", "fsx", "s3ap", plain=True),
        ),
    )


def _kiro_rag_sync_and_query() -> Diagram:
    """Bedrock Knowledge Bases ingestion, live retrieval, and local Knowledge."""
    return Diagram(
        name="kiro-rag-sync-and-query",
        diagram_id="kiro-rag-sync-and-query",
        width=1000,
        height=1230,
        frames=(
            Frame("ingest", "kiro_ingest_frame", 20, 30, 960, 300, kind="dashed"),
            Frame("query", "kiro_query_frame", 20, 370, 960, 530, kind="dashed"),
        ),
        boxes=(Box("mcp", "kiro_mcp", 340, 510, 200, 80),),
        notes=(Note("notes", "kiro_notes_rag", 40, 920, 430, 280),),
        nodes=(
            Node("ingest_fsx", "fsx_ontap", "kiro_fsx", 60, 120),
            Node("ingest_s3ap", "s3_access_point", "kiro_s3ap", 305, 130),
            Node("ingest_bedrock", "bedrock", "kiro_bedrock", 545, 120),
            Node("ingest_vector", "s3", "kiro_vector", 800, 120),
            Node("query_crew", "server", "kiro_crew", 55, 530),
            Node("query_bedrock", "bedrock", "kiro_bedrock", 625, 510),
            Node("query_vector", "s3", "kiro_vector", 825, 510),
            Node("local_cli", "client", "kiro_local_clients", 75, 760),
            Node("local_disk", "disk", "kiro_disk", 405, 760),
            Node("local_fsx", "fsx_ontap", "kiro_fsx", 745, 750),
        ),
        edges=(
            Edge(
                "e_ingest_1",
                "ingest_fsx",
                "ingest_s3ap",
                "kiro_s3_api",
                label_offset=(0, -30),
            ),
            Edge(
                "e_ingest_2",
                "ingest_s3ap",
                "ingest_bedrock",
                "kiro_sync",
                label_offset=(0, -30),
            ),
            Edge(
                "e_ingest_3",
                "ingest_bedrock",
                "ingest_vector",
                "kiro_local_index",
                label_offset=(0, -30),
            ),
            Edge(
                "e_query_mcp",
                "query_crew",
                "mcp",
                "kiro_mcp_call",
                label_offset=(0, -30),
            ),
            Edge(
                "e_query_bedrock",
                "mcp",
                "query_bedrock",
                "kiro_retrieve",
                both=True,
                label_offset=(0, -30),
            ),
            Edge(
                "e_query_vector",
                "query_bedrock",
                "query_vector",
                "kiro_retrieve",
                both=True,
                label_offset=(0, -30),
            ),
            Edge(
                "e_local_index",
                "local_cli",
                "local_disk",
                "kiro_local_index",
                label_offset=(0, -30),
            ),
            Edge(
                "e_local_folder",
                "local_disk",
                "local_fsx",
                "kiro_folder",
                both=True,
                label_offset=(0, -35),
            ),
        ),
    )


LABELS.update(
    {
        "acx_cloud": {"ja": "AWS Cloud（us-east-1）", "en": "AWS Cloud (us-east-1)"},
        "acx_fsx_edge": {"ja": "ボリュームを公開", "en": "Exposes the volume"},
        "acx_send": {
            "ja": "送信処理（自分で用意）<br>文書本文と ACL を送る",
            "en": "Sender (you build it)<br>Sends body and ACL",
        },
        "acx_read_edge": {"ja": "ファイルを読む", "en": "Reads files"},
        "acx_kb": {
            "ja": "Amazon Bedrock<br>Managed Knowledge Base",
            "en": "Amazon Bedrock<br>Managed Knowledge Base",
        },
        "acx_glue": {
            "ja": "AWS Glue<br>Data Catalog のテーブル",
            "en": "AWS Glue<br>Data Catalog table",
        },
        "acx_table_edge": {"ja": "場所に指定", "en": "As location"},
        "acx_context": {"ja": "AWS Context", "en": "AWS Context"},
        "acx_connect_edge": {"ja": "接続", "en": "Connection"},
        "acx_s3conn": {
            "ja": "S3 コネクタ<br>データソースが FAILED になる",
            "en": "S3 connector<br>Data source ends FAILED",
        },
        "acx_alias_edge": {"ja": "エイリアス", "en": "Alias"},
        "acx_note": {
            "ja": "ACL の識別子はメールアドレスで、ONTAP のファイル ACL は読まれない。同期はなく、再送するまで変更は反映されない。",
            "en": "The ACL identifier is an email address; the ONTAP file ACL is not read. There is no sync: changes appear only after you resend.",
        },
    }
)


def _aws_context_paths() -> Diagram:
    """Three ways an FSx for ONTAP volume can meet AWS Context, one of which does not work.

    There is no AWS Context icon in the quarterly package yet, so it is a labelled box and not an
    icon, rather than a borrowed mark.
    """
    return Diagram(
        name="aws-context-fsxn-paths",
        diagram_id="aws-context-fsxn-paths",
        width=970,
        height=640,
        groups=(Group("aws_cloud", "acx_cloud", 10, 20, 950, 500),),
        boxes=(
            Box("sender", "acx_send", 380, 90, 210, 80),
            Box("context", "acx_context", 830, 90, 110, 250),
            Box("s3conn", "acx_s3conn", 460, 410, 230, 80),
        ),
        notes=(Note("note", "acx_note", 25, 540, 920, 70),),
        nodes=(
            Node("fsx", "fsx_ontap", "avd_fsx", 40, 90),
            Node("ap", "s3_access_point", "avd_ap", 190, 106),
            Node("kb", "bedrock", "acx_kb", 650, 90),
            Node("glue", "glue", "acx_glue", 460, 250),
        ),
        edges=(
            Edge("e_fsx", "fsx", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_read",
                "ap",
                "sender",
                "acx_read_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge("e_send", "sender", "kb", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_table",
                "ap",
                "glue",
                "acx_table_edge",
                exit_at=(1.0, 0.95),
                entry_at=(0.0, 0.5),
                label_at=0.75,
                label_offset=(0, -22),
            ),
            Edge(
                "e_alias",
                "ap",
                "s3conn",
                "acx_alias_edge",
                exit_at=(1.0, 0.95),
                entry_at=(0.0, 0.5),
                label_at=0.75,
                label_offset=(0, -22),
            ),
            Edge(
                "e_kb",
                "kb",
                "context",
                "acx_connect_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.16),
                label_offset=(0, -18),
            ),
            Edge(
                "e_glue",
                "glue",
                "context",
                "acx_connect_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.8),
                label_offset=(0, -18),
            ),
        ),
    )


# --- tiering use cases and integrations (tiering-use-cases-map) ---
LABELS.update(
    {
        "tum_fsx_frame": {
            "ja": "FSx for ONTAP: ブロック単位で移す",
            "en": "FSx for ONTAP: moves blocks",
        },
        "tum_s3_frame": {
            "ja": "同じボリュームを S3 API で読む（資料の記述）",
            "en": "Same volume via the S3 API (documented)",
        },
        "tum_efs_frame": {
            "ja": "Amazon EFS: ファイル単位で移す",
            "en": "Amazon EFS: moves whole files",
        },
        "tum_onprem": {
            "ja": "オンプレミスの<br>NetApp ONTAP<br>（SnapMirror で複製）",
            "en": "On-premises<br>NetApp ONTAP<br>(replicated by SnapMirror)",
        },
        "tum_tier_edge": {
            "ja": "階層化ポリシーで<br>移動",
            "en": "Moved by the<br>tiering policy",
        },
        "tum_pool": {
            "ja": "capacity pool<br>（コールドブロック）",
            "en": "Capacity pool<br>(cold blocks)",
        },
        "tum_kb": {
            "ja": "Amazon Bedrock<br>Knowledge Bases",
            "en": "Amazon Bedrock<br>Knowledge Bases",
        },
        "tum_athena": {"ja": "Amazon Athena", "en": "Amazon Athena"},
        "tum_ec2": {
            "ja": "Amazon EC2<br>（NFS）",
            "en": "Amazon EC2<br>(NFS)",
        },
        "tum_efs": {
            "ja": "Amazon Elastic<br>File System",
            "en": "Amazon Elastic<br>File System",
        },
        "tum_efs_ia": {
            "ja": "IA / Archive<br>（コールドデータ）",
            "en": "IA / Archive<br>(cold files)",
        },
        "tum_efs_edge": {
            "ja": "ポリシーで<br>自動移動",
            "en": "Moved by the<br>lifecycle policy",
        },
        "tum_prot_frame": {
            "ja": "データ保護: 守ったまま容量プールへ階層化できる",
            "en": "Data protection: protected data can still tier",
        },
        "tum_worm": {
            "ja": "Tamperproof スナップショット<br>SnapLock（WORM）<br>容量プールへも階層化",
            "en": "Tamperproof Snapshot<br>SnapLock (WORM)<br>also tiers to the pool",
        },
        "tum_vault": {
            "ja": "AWS Backup の<br>論理エアギャップボールト",
            "en": "AWS Backup logically<br>air-gapped vault",
        },
        "tum_vault_edge": {
            "ja": "バックアップを<br>コピー",
            "en": "Backup<br>copy",
        },
    }
)


def _tiering_use_cases_map() -> Diagram:
    """Block-level tiering on FSx for ONTAP, the S3 API on the same volume, and file-level tiering on EFS.

    The on-premises ONTAP is a named Box, not an AWS icon. FSx for ONTAP appears twice, once per
    frame, so that the capacity pool branch and the S3 Access Points branch never share an edge
    that would cross a label. Every edge runs right or down. Used as the blog cover.
    """
    return Diagram(
        name="tiering-use-cases-map",
        diagram_id="tiering-use-cases-map",
        width=1000,
        height=1120,
        groups=(Group("aws_cloud", "aws_cloud", 210, 20, 770, 1080),),
        frames=(
            Frame("f_fsx", "tum_fsx_frame", 230, 65, 730, 170),
            Frame("f_s3", "tum_s3_frame", 230, 250, 730, 300),
            Frame("f_efs", "tum_efs_frame", 230, 565, 730, 205),
            Frame("f_prot", "tum_prot_frame", 230, 785, 730, 300),
        ),
        boxes=(
            Box("onprem", "tum_onprem", 20, 70, 170, 110),
            Box("worm", "tum_worm", 520, 830, 260, 100),
        ),
        nodes=(
            Node("fsx_a", "fsx_ontap", "fsx_copy_volume", 280, 85),
            Node("pool", "disk", "tum_pool", 736, 101),
            Node("fsx_b", "fsx_ontap", "fsx_copy_volume", 280, 292),
            Node("ap", "s3_access_point", "s3ap_copy", 500, 308),
            Node("kb", "bedrock", "tum_kb", 730, 292),
            Node("athena", "athena", "tum_athena", 730, 430),
            Node("ec2", "ec2", "tum_ec2", 280, 625),
            Node("efs", "efs", "tum_efs", 440, 625),
            Node("efs_ia", "disk", "tum_efs_ia", 736, 641),
            Node("fsx_c", "fsx_ontap", "fsx_copy_volume", 280, 840),
            Node("vault", "backup_vault", "tum_vault", 736, 975),
        ),
        edges=(
            Edge(
                "e_mig",
                "onprem",
                "fsx_a",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, -22),
            ),
            Edge(
                "e_tier",
                "fsx_a",
                "pool",
                "tum_tier_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(0, 34),
            ),
            Edge("e_ap", "fsx_b", "ap", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_kb",
                "ap",
                "kb",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
            ),
            Edge(
                "e_athena",
                "ap",
                "athena",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                points=((620, 332), (620, 470)),
            ),
            Edge("e_ec2", "ec2", "efs", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_efs",
                "efs",
                "efs_ia",
                "tum_efs_edge",
                exit_at=(1.0, 0.5),
                entry_at=(0.0, 0.5),
                label_offset=(10, 34),
            ),
            Edge("e_worm", "fsx_c", "worm", exit_at=(1.0, 0.5), entry_at=(0.0, 0.5)),
            Edge(
                "e_vault",
                "fsx_c",
                "vault",
                "tum_vault_edge",
                exit_at=(1.0, 0.95),
                entry_at=(0.0, 0.5),
                points=((450, 916), (450, 999)),
                label_offset=(60, 30),
            ),
        ),
    )


DIAGRAMS = (
    _backup_copy(),
    _qos_two_plane(),
    _qos_use_cases(),
    _gcp_overview(),
    _gcp_snapmirror_forward(),
    _gcp_reverse_resync(),
    _gcp_flexcache_forward(),
    _gcp_flexcache_reverse(),
    _genomics_data_layers(),
    _crosscloud_mobility(),
    _third_generation_overview(),
    _console_snapmirror_planes(),
    _s3ap_server_side_copy_archive(),
    _s3files_s3ap_copy_bridge(),
    _s3api_in_files_out_ab(),
    _archive_verify_delete(),
    _archive_ingest_overview(),
    _archive_direction_flow(),
    _archive_measured_overview(),
    _archive_direction_measured(),
    _ingest_file_governance(),
    _ingest_file_governance_audit(),
    _ingest_from_bucket(),
    _ebs_multi_az_block_storage_design(),
    _ebs_adaptive_volumes_trim_check(),
    _vdi_fslogix_file_servers(),
    _fsx_tiering_per_volume(),
    _vdi_data_protection(),
    _ios_dfs_exit(),
    _ems_notification_paths(),
    _ems_notification_unreachable(),
    _cc_overview(),
    _cc_cover(),
    _cc_rebuild_order(),
    _cc_peering_layers(),
    _cc_data_paths(),
    _cc_smb_read_methods(),
    _kiro_series_connectivity(),
    _kiro_shared_volume_source_of_truth(),
    _kiro_remote_ssh_private_paths(),
    _kiro_cloud_session_vpc(),
    _kiro_rag_sync_and_query(),
    _aws_context_paths(),
    _tiering_use_cases_map(),
)


# --- rendering -----------------------------------------------------------------------------------


def icon_package(explicit: str | None) -> Path:
    """Locate the AWS Architecture Icons package."""
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_dir():
            raise SystemExit(f"build_diagrams: --icons {path} is not a directory")
        return path
    env = os.environ.get("AWS_ICON_PACKAGE")
    if env:
        return icon_package(env)
    for candidate in sorted(Path.home().glob("Downloads/Icon-package_*"), reverse=True):
        if candidate.is_dir():
            return candidate
    raise SystemExit(
        "build_diagrams: the AWS Architecture Icons package was not found.\n"
        "  Download the current quarterly release from "
        "https://aws.amazon.com/architecture/icons/ and either leave it in ~/Downloads or pass\n"
        "  --icons <path> / set AWS_ICON_PACKAGE. The package is never committed here, which is\n"
        "  why the generated .drawio files are."
    )


def package_date(package: Path) -> str:
    """Read the release date from a package root or an extracted service-icon directory."""
    match = re.search(
        r"(?:Icon-package_|Architecture-Service-Icons_)(\d{8})", package.name
    )
    if not match:
        for child in package.iterdir():
            match = re.search(r"Architecture-Service-Icons_(\d{8})", child.name)
            if match:
                break
    if not match:
        raise SystemExit(
            f"build_diagrams: cannot read a release date from {package!s}.\n"
            "  Expected an Icon-package_YYYYMMDD directory or extracted "
            "Architecture-Service-Icons_YYYYMMDD directory from "
            "https://aws.amazon.com/architecture/icons/"
        )
    return match.group(1)


def google_icon_package(explicit: str | None) -> dict[str, Path]:
    """Locate the three official Google Cloud icon package roots."""
    if explicit:
        root = Path(explicit).expanduser()
        candidates = {
            "core": root / "core",
            "category": root / "category",
            "legacy": root / "legacy",
        }
        if not all(path.is_dir() for path in candidates.values()):
            raise SystemExit(
                "build_diagrams: --google-icons must contain core/, category/, and legacy/"
            )
        return candidates
    env = os.environ.get("GOOGLE_ICON_PACKAGE")
    if env:
        return google_icon_package(env)
    raise SystemExit(
        "build_diagrams: the Google Cloud product icon packages were not found.\n"
        "  Download the official core, category, and legacy packages from "
        "https://cloud.google.com/icons/ and arrange them under one directory as core/, "
        "category/, and legacy/. The packages are never committed here."
    )


def used_icon_keys(diagrams: tuple[Diagram, ...]) -> set[str]:
    """Every icon key referenced by the given diagrams' nodes.

    Used to decide which icon packages a build actually needs. A change that touches only the
    AWS-icon figures must not demand the Google Cloud packages, which are a separate manual
    download — so the Google packages are loaded lazily, only when a selected diagram references a
    Google icon. This keeps the committed GCP figures' bytes identical (their icons are already
    embedded) while letting an AWS-only change build and check without them, via `--only`.
    """
    return {node.icon for diagram in diagrams for node in diagram.nodes}


def data_uris(
    package: Path, google_packages: dict[str, Path] | None
) -> dict[tuple[str, str], str]:
    """Read every icon, per theme, and build its draw.io data URI.

    Keyed by (icon, theme) because the general resource icons ship a Light and a Dark file and the
    dark diagram has to carry the Dark bytes. Service icons have one file and are read twice; that
    costs nothing and keeps the lookup uniform.

    `google_packages` is `None` when no selected diagram uses a Google icon; the Google loop is
    then skipped so the build does not require packages it will not read.

    The comma-only URI form is required. `data:image/svg+xml;base64,` exports a broken-image
    placeholder rather than failing, so the export "succeeds" and only looking at the picture shows
    it.
    """
    uris: dict[tuple[str, str], str] = {}
    date = package_date(package)
    for theme in THEMES:
        variant = PALETTES[theme].variant
        for key, relative in ICONS.items():
            resolved = relative.format(d=date, v=variant)
            path = package / resolved
            if not path.is_file():
                raise SystemExit(f"build_diagrams: {resolved} missing from {package}")
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            uris[(key, theme)] = f"data:image/svg+xml,{encoded}"
        if google_packages is None:
            continue
        for key, (package_name, relative) in GOOGLE_ICONS.items():
            path = google_packages[package_name] / relative
            if not path.is_file():
                raise SystemExit(
                    f"build_diagrams: {relative} missing from {path.parent}"
                )
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            uris[(key, theme)] = f"data:image/svg+xml,{encoded}"
    return uris


def render(
    diagram: Diagram, lang: str, theme: str, uris: dict[tuple[str, str], str]
) -> str:
    p = PALETTES[theme]
    if theme == "dark" and diagram.dark_background:
        p = replace(p, background=diagram.dark_background)
    suffix = "".join(
        part
        for part in (
            f"-{lang}" if lang != "ja" else "",
            f"-{theme}" if theme != "light" else "",
        )
    )
    name = f"{diagram.name}{suffix}"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<mxfile host="app.diagrams.net" modified="{MODIFIED}" '
            'agent="build_diagrams.py" version="24.0.0" type="device">'
        ),
        f'  <diagram id="{diagram.diagram_id}{suffix}" name="{name}">',
        (
            '    <mxGraphModel dx="1422" dy="762" grid="1" gridSize="10" guides="1" '
            'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
            f'pageWidth="{diagram.width}" pageHeight="{diagram.height}" '
            f'background="{p.background}" math="0" shadow="0">'
        ),
        "      <root>",
        '        <mxCell id="0" />',
        '        <mxCell id="1" parent="0" />',
    ]

    def fit(style: str) -> str:
        if diagram.fonts is None:
            return style
        sizes = {str(FONT_BODY): diagram.fonts[0], str(FONT_GROUP): diagram.fonts[1]}
        return re.sub(
            r"fontSize=(\d+);",
            lambda m: f"fontSize={sizes.get(m.group(1), m.group(1))};",
            style,
        )

    def vertex(
        cid: str, value: str, style: str, x: int, y: int, w: int, h: int
    ) -> None:
        style = fit(style)
        lines.append(
            f"        <mxCell id={quoteattr(cid)} value={quoteattr(value)} "
            f'style={quoteattr(style)} vertex="1" parent="1">'
        )
        lines.append(
            f'          <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />'
        )
        lines.append("        </mxCell>")

    # Edges first, so a vertex paints over a line rather than under it. A group's title sits at
    # the top-left of its frame, and a boundary crossed by a vertical run had that run passing
    # straight through the words; with the edges emitted last, the title's background could not
    # help, because the line was painted after it. Nothing is lost by the swap: no edge in these
    # figures is routed through a filled box, and an edge crossing a frame border is two thin
    # lines of one colour meeting either way.
    if diagram.backdrop:
        vertex(
            "backdrop",
            "",
            f"rounded=0;fillColor={p.background};strokeColor=none;",
            0,
            0,
            diagram.width,
            diagram.height,
        )
    for edge in diagram.edges:
        value = label(edge.label, lang) if edge.label else ""
        lines.append(
            f"        <mxCell id={quoteattr(edge.cid)} value={quoteattr(value)} "
            f'style={quoteattr(fit(edge.style(p.ink, p.background)))} edge="1" '
            f"source={quoteattr(edge.source)} "
            f'target={quoteattr(edge.target)} parent="1">'
        )
        lines += edge.geometry()
        lines.append("        </mxCell>")
    for group in diagram.groups:
        stroke = p.cloud_stroke if group.kind == "cloud" else p.region_stroke
        vertex(
            group.cid,
            label(group.label, lang),
            group_style(group.gr_icon, stroke, p.ink, group.dashed, p.background),
            group.x,
            group.y,
            group.width,
            group.height,
        )
    # Frames and boxes before nodes, so an icon draws on top of the container it sits in.
    for frame in diagram.frames:
        vertex(
            frame.cid,
            label(frame.label, lang),
            frame_style(p.frame_stroke, p.ink)
            if frame.kind == "dashed"
            else nested_frame_style(frame.kind, p, frame.indent),
            frame.x,
            frame.y,
            frame.width,
            frame.height,
        )
    for box in diagram.boxes:
        vertex(
            box.cid,
            label(box.label, lang),
            box_style(p.box_stroke, p.ink),
            box.x,
            box.y,
            box.width,
            box.height,
        )
    for note in diagram.notes:
        vertex(
            note.cid,
            label(note.label, lang),
            note_style(p.box_stroke, p.ink),
            note.x,
            note.y,
            note.width,
            note.height,
        )
    for text in diagram.texts:
        vertex(
            text.cid,
            label(text.label, lang),
            "text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=left;"
            f"verticalAlign=top;spacing=0;fontSize={text.size};"
            f"fontStyle={1 if text.bold else 0};"
            f"fontColor={p.frame_stroke if text.muted else p.ink};",
            text.x,
            text.y,
            text.width,
            text.height,
        )
    for node in diagram.nodes:
        size = ICON_SIZE[node.icon]
        vertex(
            node.cid,
            label(node.label, lang) if node.label else "",
            icon_style(
                uris[(node.icon, theme)],
                p.ink,
                "#FFFFFF"
                if theme == "dark" and node.icon in diagram.dark_plate
                else "",
            ),
            node.x,
            node.y,
            size,
            size,
        )

    lines += ["      </root>", "    </mxGraphModel>", "  </diagram>", "</mxfile>", ""]
    xml = "\n".join(lines)
    if diagram.name.startswith("kiro-"):
        # The Kiro figures are read in the documentation column. Their lanes are spaced for an
        # 18px body and a 20px frame title; the rest of the repository keeps the shared 16/18.
        xml = re.sub(
            r"fontSize=(\d+)",
            lambda match: f"fontSize={int(match.group(1)) + 2}",
            xml,
        )
    return xml


# --- checking ------------------------------------------------------------------------------------


def cells(xml: str) -> list[tuple[str, str, str, str]]:
    """Reduce a document to what a reader sees, so formatting is not compared."""
    out = []
    for cell in ET.fromstring(xml).find(".//root").iter("mxCell"):
        geometry = cell.find("mxGeometry")
        geo = (
            " ".join(f"{k}={v}" for k, v in sorted(geometry.attrib.items()))
            if geometry is not None
            else ""
        )
        style = re.sub(
            r"image=data:image/svg\+xml,([A-Za-z0-9+/=]{16})[A-Za-z0-9+/=]*",
            r"image=<\1...>",
            cell.get("style") or "",
        )
        out.append((cell.get("id") or "", cell.get("value") or "", style, geo))
    return out


def check(uris: dict[tuple[str, str], str], diagrams: tuple[Diagram, ...]) -> int:
    problems = 0
    total = 0
    for diagram in diagrams:
        for lang in LANGS:
            for theme in THEMES:
                total += 1
                path = DIAGRAM_DIR / diagram.filename(lang, theme)
                if not path.is_file():
                    print(f"  missing   {path.relative_to(ROOT)}", file=sys.stderr)
                    problems += 1
                    continue
                want = cells(render(diagram, lang, theme, uris))
                got = cells(path.read_text(encoding="utf-8"))
                if want == got:
                    continue
                problems += 1
                print(f"  differs   {path.relative_to(ROOT)}", file=sys.stderr)
                for a, b in zip(want, got):
                    if a != b:
                        print(f"      spec: {a}", file=sys.stderr)
                        print(f"      file: {b}", file=sys.stderr)
                if len(want) != len(got):
                    print(
                        f"      cell count spec={len(want)} file={len(got)}",
                        file=sys.stderr,
                    )
    if problems:
        print(
            "\n  A generated diagram was edited by hand, or the spec moved without a regenerate.\n"
            "  Run: python3 tools/build_diagrams.py --write --export",
            file=sys.stderr,
        )
        return 1
    print(f"diagrams: {total} file(s) match the spec")
    return 0


# --- exporting -----------------------------------------------------------------------------------


# draw.io stamps a fresh random element id into every SVG export and uses it twice: as the root id
# and as the CSS selector for its adaptive-background rule. Left alone, re-exporting an unchanged
# diagram still rewrites every SVG, and the files that did not change bury the one that did — the
# same failure the fixed MODIFIED timestamp prevents in the .drawio files. The id only has to be
# unique within the document, so deriving it from the file name is enough.
SVG_RANDOM_ID = re.compile(r"ge-svg-[A-Za-z0-9_-]+")


def stabilize_svg(target: Path) -> None:
    text = target.read_text(encoding="utf-8")
    stabilized = SVG_RANDOM_ID.sub(f"ge-svg-{target.stem}", text)
    if stabilized != text:
        target.write_text(stabilized, encoding="utf-8")


def export(diagram: Diagram, lang: str, theme: str) -> None:
    source = DIAGRAM_DIR / diagram.filename(lang, theme)
    stem = source.stem
    if not DRAWIO_CLI.is_file():
        print(
            f"  draw.io CLI not found at {DRAWIO_CLI}; skipping export", file=sys.stderr
        )
        return
    runs = (
        # SVG for the repository: crawlers and screen readers can reach the text.
        (IMAGE_DIR / f"{stem}.svg", ["--format", "svg", "--embed-svg-images"]),
        # PNG at 2x for the blog posts, which do not render SVG reliably.
        (PNG_DIR / f"{stem}@2x.png", ["--format", "png", "--scale", "2"]),
    )
    for target, extra in runs:
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                str(DRAWIO_CLI),
                "--export",
                "--border",
                str(diagram.border),
                *extra,
                "--output",
                str(target),
                str(source),
            ],
            check=True,
            capture_output=True,
        )
        if target.suffix == ".svg":
            stabilize_svg(target)
        elif diagram.backdrop:
            # draw.io pads a page-sized export by one pixel on each side; a cover has to be exactly
            # twice its page, so trim the PNG back to that.
            subprocess.run(
                [
                    "sips",
                    "--cropToHeightWidth",
                    str(diagram.height * 2),
                    str(diagram.width * 2),
                    str(target),
                ],
                check=True,
                capture_output=True,
            )
        print(f"  exported  {target.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="regenerate the .drawio files"
    )
    parser.add_argument("--export", action="store_true", help="also export SVG and PNG")
    parser.add_argument(
        "--check", action="store_true", help="compare committed files to the spec"
    )
    parser.add_argument("--icons", help="path to the AWS Architecture Icons package")
    parser.add_argument(
        "--google-icons",
        help="directory containing extracted core/, category/, and legacy/ Google icon packages",
    )
    parser.add_argument(
        "--only",
        action="append",
        metavar="NAME",
        help=(
            "build or check only the named diagram(s); repeatable. Lets an AWS-only change skip "
            "the Google Cloud packages the GCP figures would otherwise require."
        ),
    )
    args = parser.parse_args()

    if not (args.write or args.check):
        parser.error("give --write or --check")

    names = {d.name for d in DIAGRAMS}
    if args.only:
        unknown = sorted(set(args.only) - names)
        if unknown:
            parser.error(f"--only names no such diagram: {', '.join(unknown)}")
        selected = tuple(d for d in DIAGRAMS if d.name in set(args.only))
    else:
        selected = DIAGRAMS

    needs_google = bool(used_icon_keys(selected) & set(GOOGLE_ICONS))
    google_packages = google_icon_package(args.google_icons) if needs_google else None
    uris = data_uris(icon_package(args.icons), google_packages)

    if args.check:
        return check(uris, selected)

    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for diagram in selected:
        for lang in LANGS:
            for theme in THEMES:
                path = DIAGRAM_DIR / diagram.filename(lang, theme)
                path.write_text(render(diagram, lang, theme, uris), encoding="utf-8")
                print(f"  wrote     {path.relative_to(ROOT)}")
                if args.export:
                    export(diagram, lang, theme)
    return 0


if __name__ == "__main__":
    sys.exit(main())
