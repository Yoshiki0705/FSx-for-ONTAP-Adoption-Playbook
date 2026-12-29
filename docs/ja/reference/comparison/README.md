# 比較マトリクス / Comparison Matrices

<!-- audit-file-allow: neutrality -->
<!-- 中立性ルールを説明するために禁止表現を引用します / Quotes forbidden phrasing to define the rule. -->

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md)

---

選択肢を比較する資料を置きます。目的は「どれが優れているか」を決めることではなく、
**どの状況にどれが向くか**を読者が判断できるようにすることです。

Comparison material lives here. The goal is not to decide which option is superior, but to let
readers judge **which option suits which situation**.

---

## 執筆ルール / Authoring rules

| ルール / Rule | 理由 / Reason |
|---|---|
| トレードオフは**推奨案の制約も含めて**対称に書く / State trade-offs symmetrically, **including for the recommended option** | 片方の弱点だけを列挙すると比較ではなく主張になる / Listing only one side's weaknesses turns a comparison into an argument |
| 「選び方」セクションを必ず添える / Always include a "how to choose" section | 表だけでは読者が自分の状況に当てはめられない / A table alone does not let readers map it onto their own situation |
| ベンダー対決の枠組みを使わない / Do not use vendor-versus framing | 「X は Y より優れている」ではなく「X は A に向き、Y は B に向く」/ Not "X is better than Y" but "X suits A; Y suits B" |
| 数値には測定条件を併記する / State measurement conditions alongside numbers | 条件のない数値は再現できない / A number without conditions cannot be reproduced |
| 比較時点を明記する / Record the comparison date | 機能は変わる。古い比較は誤解を招く / Capabilities change; a stale comparison misleads |

`make audit` が優劣表現・ベンダー対決表現を検出します。
`make audit` flags superiority claims and vendor-versus phrasing.

---

## テンプレート / Template

```markdown
---
title: <何と何を比較するか>
lifecycle: [design]
domains: [<該当テーマ>]
evidence: documented
source: <URL>
lang: ja
---

# <タイトル>

## 結論
<どの状況にどれが向くか、1-3 行で>

## 比較
| 観点 | 選択肢 A | 選択肢 B | 選択肢 C |
|---|---|---|---|
| 向いている状況 | | | |
| トレードオフ | | | |
| 前提条件 | | | |
| 運用負荷 | | | |
| コスト特性 | | | |

## 選び方
| # | 確認項目 | 判断への影響 |
|---|---|---|
| 1 | | |

## よくある誤解
| 誤解 | 実際 |
|---|---|
| | |

## 比較時点
YYYY-MM-DD 時点の情報です。
```

---

## 一覧 / Index

| 資料 / Document | 比較対象 / Options compared | 比較時点 / As of |
|---|---|---|
| [棚卸しの値をどこから取るかの比較](inventory-sources.md) | 設定情報 / 実アクセスの観測 / 容量 / ファイル数 / メタデータ量 / 性能の観測 / バージョン / 権限 | 2026-09-08 |
| [ONTAP 側の設定に届く経路の比較](ontap-configuration-routes.md) | ONTAP REST / CLI / カスタムリソース / SSM / 手作業 | 2026-09-08 |
| [アクセスを絞る手立ての比較](access-restriction-options.md) | Security Group / S3 AP のポリシー / エクスポートポリシー / NTFS ACL・UNIX モード / igroup・CHAP・portset / 管理操作の分離 | 2026-09-08 |
| [データ保護方式の比較](data-protection-methods.md) | Snapshot / ボリュームバックアップ / AWS Backup / SnapMirror（+ SnapLock の 2 モード） | 2026-09-20 |
| [オンプレミスの NAS / SAN 運用概念と ONTAP の対応](on-prem-concept-mapping.md) | ファイルサーバー / 名前空間 / volume / LUN / multipath / Snapshot / replication / tiering / quota / audit | 2026-09-20 |
| [階層化ポリシーの比較](tiering-policies.md) | `NONE` / `SNAPSHOT_ONLY` / `AUTO` / `ALL` | 2026-08-06 |
| [ブロックストレージの選択肢の比較](block-storage-options.md) | Amazon EBS / EBS Multi-Attach / FSx for ONTAP の iSCSI と NVMe/TCP | 2026-09-05 |
| [監視経路の比較](observability-routes.md) | Amazon CloudWatch / NetApp Harvest + Prometheus + Grafana / SaaS / ONTAP REST 直叩き | 2026-09-05 |
| [スループットを上げる手段の比較](throughput-levers.md) | `nconnect` / SMB Multichannel / `tcp-max-xfer-size` / 台数 / SSD と IOPS / スループットキャパシティ | 2026-09-05（引用した実測 / cited measurements: 2026-10-15） |
| [ファイルストレージの選択肢の比較](file-storage-options.md) | Amazon EFS / Amazon S3 Files / FSx for ONTAP / FSx for Windows File Server / FSx for Lustre / Amazon S3 + Mountpoint / S3 File Gateway | 2026-09-06（SMB の記述 / SMB statements: 2026-10-14） |
| [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md) / [Choosing between EFS and FSx for ONTAP](../../../en/reference/comparison/efs-and-fsx-for-ontap-selection.md) | 判定規則 / データの鮮度 / AI・分析サービスへの接続口 / 復旧点と復旧時間 / 接続範囲 / 改ざん耐性（Tamperproof スナップショット、SnapLock） / 読みの待ち時間 / コスト構造と階層化（Amazon EFS と FSx for ONTAP の 2 者） | 2026-12-29 |
| [ファイルストレージの階層化とコスト](file-storage-tiering-and-cost.md) / [Tiering and cost on EFS, FSx for ONTAP, and FSx for Windows](../../../en/reference/comparison/file-storage-tiering-and-cost.md) | 階層化の有無（FSx for Windows にはない）/ 保管料が連動するもの / 10 TiB の月額とコールドデータの割合による動き / コールドデータを読むときの使用感（Amazon EFS・FSx for ONTAP・FSx for Windows の 3 者） | 2026-12-26 |
| [階層化の使いどころと連携先](tiering-use-cases-and-integrations.md) / [Where tiering is used and what it connects to](../../../en/reference/comparison/tiering-use-cases-and-integrations.md) | オンプレミスの ONTAP の使いどころ / FSx for ONTAP の新規と既存の使いどころ / S3 Access Points でつながる AWS のサービス / 測定値との対応 / 選び方（オンプレミスの ONTAP、FSx for ONTAP、Amazon EFS の 3 者） | 2026-12-26 |
| [ブロックからファイルへ運ぶ経路の比較](block-to-file-routes.md) | ホスト上のファイルコピー / AWS DataSync / コード変換を持つ転送の仕組み（+ 変換の置き方 3 通り） | 2026-09-11 |
| [端末別にできることの比較](client-endpoint-capabilities.md) | Windows / WSL2 の Linux / Mac / ネイティブ Linux / WorkSpaces・AppStream / Chromebook・iPad × ブロック・ファイル・オブジェクト | 2026-09-13 |
| [端末の到達経路の比較](endpoint-reachability-options.md) | Client VPN / Site-to-Site VPN / Direct Connect / VDI / ブラウザ（+ Verified Access） | 2026-09-13 |
| [AI のアクセス経路の選び方](finops-for-ai-access-paths.md) | S3 Access Points / NFS / SMB / ブロック（iSCSI・NVMe/TCP）/ FlexCache 経由 × 接続サービス | 2026-11-09 |
| [FSx for ONTAP のファイルをアーカイブ用のクラスへ移す仕組みの比較](archive-tiering-library-options.md) | ボリュームの階層化 / ストレージ内蔵の階層化とスタブ / ディレクトリを S3 へ写す機能 / データ管理ソフト / オブジェクトを正本にするファイル基盤 / AWS DataSync / OSS / デジタル保存システム / S3 API だけの照合と削除（+ バックアップ製品との組み合わせ） | 2026-11-26 |

---

## 関連ドキュメント / Related documents

- [移行方式 決定ツリー](../decision-trees/migration-method.md) / [Migration Method Decision Tree](../decision-trees/migration-method.md)
- [知見の分類ポリシー](../../evidence-policy.md) / [Evidence Policy](../../../en/evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md)
