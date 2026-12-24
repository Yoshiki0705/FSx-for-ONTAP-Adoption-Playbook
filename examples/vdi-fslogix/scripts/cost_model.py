#!/usr/bin/env python3
"""Cost model for the validation environment (ap-northeast-1, on-demand, USD).

Unit prices are the AWS Price List API values read on 2026-12-12 (service codes AmazonFSx,
AmazonEC2, AWSDirectoryService). Re-read them before approval: `aws pricing get-products`
with the usagetype shown next to each constant. Hours and sizes are the plan, not measurements.

Usage: python3 scripts/cost_model.py            # prints Markdown tables
"""

HOURS_PER_MONTH = (
    730  # FSx prices are per month; the service bills hourly on the same basis
)

# --- FSx for NetApp ONTAP (AmazonFSx, fileSystemType ONTAP) -------------------------------
# usagetype: APN1-Storage.MAZ2:SSD / APN1-ThroughputCapacity.MAZ2 / ...SAZ_2N2 (Gen2) / ...SAZ_2N (Gen1)
ONTAP = {
    "gen2-multi-az": {"ssd_gb": 0.300, "tput_mbps": 3.148, "iops": 0.0408},
    "gen2-single-az": {"ssd_gb": 0.150, "tput_mbps": 2.013, "iops": 0.0204},
    "gen1-multi-az": {"ssd_gb": 0.300, "tput_mbps": 1.511, "iops": 0.0408},
    "gen1-single-az": {"ssd_gb": 0.150, "tput_mbps": 0.906, "iops": 0.0204},
}
# --- FSx for Windows File Server (fileSystemType Windows) ---------------------------------
# usagetype: APN1-Storage.MultiAZ:SSD / APN1-ThroughputCapacity.MultiAZ / APN1-Storage / APN1-ThroughputCapacity
WINDOWS = {
    "multi-az": {"ssd_gb": 0.276, "tput_mbps": 5.175, "iops": 0.0288},
    "single-az": {"ssd_gb": 0.156, "tput_mbps": 2.530, "iops": 0.0144},
}
# --- Other services (USD per hour unless noted) -------------------------------------------
EC2_WIN = {
    "t3.large": 0.1364,
    "m6i.xlarge": 0.432,
    "m6in.2xlarge": 1.08404,
}  # AmazonEC2, Windows, shared
MANAGED_AD_STD_DC_HR = (
    0.073  # AWSDirectoryService APN1-Std-MicrosoftAD-DC-Usage, 2 DCs per directory
)
NAT_HR = 0.062  # APN1-NatGateway-Hours
NAT_GB = 0.062  # APN1-NatGateway-Bytes
GP3_GB_MONTH = 0.096  # APN1-EBS:VolumeUsage.gp3


def fsx_month(price, ssd_gib, tput, extra_iops=0):
    return (
        ssd_gib * price["ssd_gb"]
        + tput * price["tput_mbps"]
        + extra_iops * price["iops"]
    )


def fsx_hours(price, ssd_gib, tput, hours, extra_iops=0):
    return fsx_month(price, ssd_gib, tput, extra_iops) / HOURS_PER_MONTH * hours


def md_table(header, rows):
    out = [
        "| " + " | ".join(header) + " |",
        "|" + "|".join("---" for _ in header) + "|",
    ]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    # Plan (D2): ONTAP first generation Multi-AZ and Windows Multi-AZ, the same throughput on both.
    # 256 MBps while functional (144 h), 512 MBps for the performance run (24 h).
    ssd = 1024
    plan = [("機能検証", 256, 144), ("性能比較", 512, 24)]
    ontap_rows, win_rows = [], []
    ontap = win = 0.0
    for label, tput, h in plan:
        o = fsx_hours(ONTAP["gen1-multi-az"], ssd, tput, h)
        w = fsx_hours(WINDOWS["multi-az"], ssd, tput, h)
        ontap += o
        win += w
        ontap_rows.append(
            (
                f"FSx for ONTAP（{label}）",
                f"第 1 世代 Multi-AZ、SSD 1,024 GiB、{tput} MBps",
                h,
                f"({ssd}×0.300 + {tput}×1.511)/730×{h}",
                f"{o:,.2f}",
            )
        )
        win_rows.append(
            (
                f"FSx for Windows（{label}）",
                f"Multi-AZ、SSD 1,024 GiB、{tput} MBps",
                h,
                f"({ssd}×0.276 + {tput}×5.175)/730×{h}",
                f"{w:,.2f}",
            )
        )
    ec2 = [
        ("mgmt01", "t3.large", 1, 168),
        ("dfsn01/02", "t3.large", 2, 96),
        ("rdsh01/02", "m6i.xlarge", 2, 96),
        ("load01/02", "m6in.2xlarge", 2, 24),
    ]
    ec2_rows, ec2_total = [], 0.0
    for name, it, n, h in ec2:
        c = EC2_WIN[it] * n * h
        ec2_total += c
        ec2_rows.append((name, it, n, h, f"{EC2_WIN[it]:.4f}", f"{c:,.2f}"))
    ebs = 7 * 60 * GP3_GB_MONTH / HOURS_PER_MONTH * 168
    ad = MANAGED_AD_STD_DC_HR * 2 * 168
    nat = NAT_HR * 168 + NAT_GB * 30  # 30 GB through NAT is an assumption
    other = ebs + ad + nat
    total = ontap + win + ec2_total + other

    print("### 計画構成の費用（7 日間 168 時間）\n")
    rows = (
        ontap_rows
        + win_rows
        + [
            ("EC2 合計", "下表", "", "", f"{ec2_total:,.2f}"),
            (
                "EBS gp3",
                "7 台 × 60 GiB（停止中も課金）",
                168,
                "7×60×0.096/730×168",
                f"{ebs:,.2f}",
            ),
            (
                "AWS Managed Microsoft AD Standard",
                "ドメインコントローラー 2 台",
                168,
                "0.073×2×168",
                f"{ad:,.2f}",
            ),
            (
                "NAT Gateway",
                "1 台、通過 30 GB（仮定）",
                168,
                "0.062×168 + 0.062×30",
                f"{nat:,.2f}",
            ),
            ("**合計**", "", "", "", f"**{total:,.2f}**"),
        ]
    )
    print(md_table(["項目", "構成", "時間", "計算", "USD"], rows))
    print("\n#### EC2（Windows、共有テナンシー、Tokyo）\n")
    print(
        md_table(
            ["名前", "インスタンスタイプ", "台数", "稼働時間", "USD/時", "USD"],
            ec2_rows,
        )
    )

    print("\n### 性能比較の追加ペア B（任意、8 時間、512→1,024 MBps の増分）\n")
    pb_o = fsx_hours(ONTAP["gen1-multi-az"], ssd, 1024, 8) - fsx_hours(
        ONTAP["gen1-multi-az"], ssd, 512, 8
    )
    pb_w = fsx_hours(WINDOWS["multi-az"], ssd, 1024, 8) - fsx_hours(
        WINDOWS["multi-az"], ssd, 512, 8
    )
    print(
        md_table(
            ["追加分", "USD"],
            [
                ("ONTAP 第 1 世代 512→1,024 MBps（8 時間分）", f"{pb_o:,.2f}"),
                ("Windows 512→1,024 MBps（8 時間分）", f"{pb_w:,.2f}"),
                ("**増分合計**", f"**{pb_o + pb_w:,.2f}**"),
            ],
        )
    )

    print("\n### 月額単価の比較（SSD 1,024 GiB、730 時間、追加 IOPS なし）\n")
    rows = []
    for label, price, tput in [
        ("ONTAP 第 1 世代 Multi-AZ 256 MBps", ONTAP["gen1-multi-az"], 256),
        ("Windows Multi-AZ 256 MBps", WINDOWS["multi-az"], 256),
        ("ONTAP 第 1 世代 Multi-AZ 512 MBps", ONTAP["gen1-multi-az"], 512),
        ("Windows Multi-AZ 512 MBps", WINDOWS["multi-az"], 512),
        ("ONTAP 第 1 世代 Multi-AZ 1,024 MBps", ONTAP["gen1-multi-az"], 1024),
        ("Windows Multi-AZ 1,024 MBps", WINDOWS["multi-az"], 1024),
        ("（参考）ONTAP 第 2 世代 Multi-AZ 384 MBps", ONTAP["gen2-multi-az"], 384),
        ("（参考）ONTAP 第 1 世代 Single-AZ 256 MBps", ONTAP["gen1-single-az"], 256),
        ("（参考）Windows Single-AZ 256 MBps", WINDOWS["single-az"], 256),
    ]:
        m = fsx_month(price, ssd, tput)
        rows.append((label, f"{m:,.2f}", f"{m / HOURS_PER_MONTH:.3f}"))
    print(md_table(["構成", "USD/月", "USD/時"], rows))

    print(
        "\n### 容量を変えたときの月額（730 時間、Multi-AZ、同じスループット 512 MBps、追加 IOPS なし）\n"
    )
    print(
        "単価から算出した値です。利用量の仮定を含まず、2 つのサービスの性能が同等であることも主張しません。\n"
    )
    rows = []
    for gib in (1024, 5120, 10240):
        mo = fsx_month(ONTAP["gen1-multi-az"], gib, 512)
        mw = fsx_month(WINDOWS["multi-az"], gib, 512)
        rows.append((f"{gib:,}", f"{mo:,.2f}", f"{mw:,.2f}"))
    print(md_table(["SSD（GiB）", "ONTAP 第 1 世代 USD/月", "Windows USD/月"], rows))


if __name__ == "__main__":
    main()
