# ナビゲーションガイド

---

## 結論

入口は 4 つです。自分の環境の特徴から引く表、プロジェクトの進行から引く `playbooks/`、論点から引く `domains/`、選択肢を決める `reference/decision-trees/` です。**初見なら [自分の環境から引く](#自環境からの引き方) から始めてください。** 構成の特徴を選べば読む順序が決まります。

どの入口から入っても、同じノートに着きます。選択肢が複数あって決めきれない場合は `reference/decision-trees/` から始めてください。

---

## 読み始める場所

```mermaid
graph TD
    Q{何を知りたいか} --> A[移行できるか判断したい]
    Q --> B[特定フェーズの進め方を知りたい]
    Q --> C[特定の技術論点を調べたい]
    Q --> D[他の選択肢と比べたい]
    Q --> E[似た状況の事例を読みたい]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## 自環境からの引き方

上の分岐は「何を知りたいか」から入ります。「自分の構成だとどこを読むべきか」で引きたい場合はこちらを使ってください。左端が自環境の特徴、右が読む順序です。

| 自環境の特徴 | 最初に読む | 次に読む |
|---|---|---|
| 移行元が ONTAP（オンプレミス / 他クラウド） | [移行方式 決定ツリー](reference/decision-trees/migration-method.md) | [評価](playbooks/01-assess/) → [設計](playbooks/02-design/) |
| 移行元が Windows ファイルサーバー（SMB / NTFS ACL 保持が要件） | [移行方式 決定ツリー](reference/decision-trees/migration-method.md) | [マルチプロトコル・ID](domains/multiprotocol-identity/) |
| 移行元が ONTAP 以外の NAS | [移行方式 決定ツリー](reference/decision-trees/migration-method.md) | [評価](playbooks/01-assess/) |
| NFS と SMB を同じデータに対して使う | [セキュリティスタイルが権限評価のモデルを決める](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) | [セキュリティ・ガバナンス](domains/security-governance/) |
| **SMB で運用中のボリュームを NFS からも使いたい** | [SMB で運用中のボリュームに NFS を足すのに複製は要らない](domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) | [セキュリティスタイルが権限評価のモデルを決める](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) |
| **NFS 側から権限を確認したい / 拒否の理由が分からない** | [NFS 側から見える権限表現が実際の可否と一致しない](domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) | [セキュリティスタイルが権限評価のモデルを決める](domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) |
| Active Directory 連携が前提 | [マルチプロトコル・ID](domains/multiprotocol-identity/) | [設計](playbooks/02-design/) |
| SMB のユーザー管理と監査を設計したい | [SMB のユーザー管理と監査 決定ツリー](reference/decision-trees/smb-identity-and-audit.md) | [マルチプロトコル・ID](domains/multiprotocol-identity/) |
| SMB が急に提供できなくなった | [SMB を提供できない SVM がある](domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) | [SMB のユーザー管理と監査 決定ツリー](reference/decision-trees/smb-identity-and-audit.md) |
| 監査ログを有効化したい / ローカルユーザーを棚卸ししたい | [監査宛先の枯渇はアクセスを止める](domains/security-governance/notes/audit-log-space-and-client-access.md) | [最終ログオン属性は無い](domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) |
| 新規構築（移行元なし） | [設計](playbooks/02-design/) | [構築](playbooks/04-build/) → [運用](playbooks/05-operate/) |
| **Amazon EFS で足りるか FSx for ONTAP か迷っている** | [どの AWS ファイルストレージかを決める](reference/decision-trees/file-storage-selection.md) | [ファイルストレージの選択肢の比較](reference/comparison/file-storage-options.md) |
| **iSCSI / NVMe-oF でブロックを提供する** | [ブロックプロトコルとレイアウトの決定木](reference/decision-trees/block-protocol-and-layout.md) | [ブロックストレージ](domains/block-storage/) |
| **ブロックにするか Amazon EBS で足りるか迷っている** | [ブロックストレージの選択肢の比較](reference/comparison/block-storage-options.md) | [共有ブロックが設計を変える条件](domains/block-storage/notes/when-shared-block-changes-the-design.md) |
| **EBS で回している構成の費用と比べたい** | [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) | [ブロックストレージを 30 分で動かす手順](domains/block-storage/quickstart.md) |
| **ブロック（LUN）のデータを本番に影響を与えずにファイルや S3 API で分析したい** | [LUN の中身はファイルプロトコルに現れない](domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) | [ブロックからファイルへ運ぶ経路の比較](reference/comparison/block-to-file-routes.md) |
| **ボリュームを別の SVM へ移したい / FlexClone を移せるか調べたい** | [`volume rehost` が変えるのは所有 SVM だけで、中身は変わらない](domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) | [ブロックからファイルへ運ぶ経路の比較](reference/comparison/block-to-file-routes.md) |
| **クローンで分析や AI の読み取りをしたい / 本番の性能への影響を知りたい** | [分析用のクローンは SVM を分けても本番と同じファイルサーバーを使う](domains/performance/notes/clone-analytics-isolation-and-qos.md) | [FlexClone を作る 4 つの窓口](domains/data-protection/notes/flexclone-creation-routes-and-workloads.md) |
| **測ったスループットが想定より低い** | [手元のスループット値は何を測ったのかを判定する](reference/decision-trees/measured-throughput-triage.md) | [スループットを上げる手段の比較](reference/comparison/throughput-levers.md) |
| すでに稼働中で、性能を詰めたい | [性能](domains/performance/) | [最適化](playbooks/06-optimize/) |
| すでに稼働中で、コストを見直したい | [コスト](domains/cost/) | [最適化](playbooks/06-optimize/) |
| **監視をどう構成するか決めたい** | [監視経路の選択 決定木](reference/decision-trees/observability-route.md) | [可観測性](domains/observability/) |
| **AWS Ops Agent（旧称 AWS DevOps Agent）に FSx for ONTAP を読み取り専用でレビューさせたい** | [AWS Ops Agent による読み取り専用レビュー](domains/observability/notes/devops-agent-reviews-fsx-for-ontap-read-only.md) | [監視経路の選択 決定木](reference/decision-trees/observability-route.md) |
| **手元の Windows / Mac / WSL2 から使いたい** | [端末からデータに届く経路の決定木](reference/decision-trees/client-access-route.md) | [クライアントアクセス](domains/client-access/) |
| **端末からマウントできない / VPN は繋がっているのに届かない** | [端末の到達経路の比較](reference/comparison/endpoint-reachability-options.md) | [端末別にできることの比較](reference/comparison/client-endpoint-capabilities.md) |
| **自分の業種から、何を決めればよいか調べたい** | [業種別リソースマップ — 読む順序](reference/industry-resource-map.md#業種から入ったときの読む順序) | [業種別索引](reference/industry-resource-map.md#業種別索引) |
| **自分のワークロードから、最初に読むノートを決めたい** | [ワークロード別の入口マップ](reference/workload-entry-map.md) | [ワークロード別の入口](reference/workload-entry-map.md#ワークロード別の入口) |
| **既存の製品を FSx for ONTAP と組み合わせたい** | [課題別 ISV / SaaS 選択肢マップ](reference/isv-solution-map.md) | [掲載基準を満たさないもの](reference/isv-solution-map.md#掲載基準を満たさないもの) |
| 上限値に当たらないか確認したい | [上限値・クォータ](reference/limits/) | [設計](playbooks/02-design/) |
| S3 API や分析基盤からアクセスしたい | [FSx for ONTAP S3 AP の前提条件](domains/data-utilization/notes/s3-access-point-constraints.md) | [アクセスポイントポリシーの書き方](domains/security-governance/notes/access-point-authorization-layers.md) |
| **アクセス頻度の低いファイルを、元のパスで開けるまま保管料金だけ下げたい** | [階層化ポリシーの比較](reference/comparison/tiering-policies.md) | [S3 Glacier 系へ移して取り除く用途と連携先](domains/data-utilization/notes/archive-use-cases-and-integrations.md) |
| **アーカイブしたデータの所在を追わずに運用したい（アーカイブレス。取り除いたファイルは、戻しを待つ）** | [用途と連携先のノート（アーカイブ処理）](domains/data-utilization/notes/archive-use-cases-and-integrations.md)、[取り込んだファイルの所有者・ACL・監査（取り込み処理）](domains/security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) | [archive-verify-delete（再利用できるコード）](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **アクセス頻度の低いファイルを S3 Glacier 系へ移し、ボリュームから取り除きたい**（元のパスで開けなくなってよいデータ） | [S3 Glacier 系へ移して取り除く用途と連携先](domains/data-utilization/notes/archive-use-cases-and-integrations.md) | [S3 Glacier 系のクラスへ移す仕組みの比較](reference/comparison/archive-tiering-library-options.md) |
| **S3 のデータをボリュームに取り込み、取り込み先の親ディレクトリの権限が付くことを確かめたい** | [取り込んだファイルの所有者・ACL・監査](domains/security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) | [archive-verify-delete の README の「取り込みの使い分け」](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete#取り込みの使い分け)、[復元待ちの取り込みと承認の有効期間](domains/security-governance/notes/access-point-authorization-layers.md#復元待ちの取り込みと承認の有効期間) |
| **GCP と FSx for ONTAP の到達性とサンプルを検証したい** | [到達性とサンプルデータの事前確認](reference/gcp-to-fsx-ontap-preflight-and-sample-validation.md) | [ピアリングとレプリケーションの未解決項目](reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md) |
| AI / ML の学習データを置き、実験ごとに分岐させたい | [学習データセットの版と実験ブランチの制約](domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) | [実験ブランチを配るときに縛る 3 つの対象](domains/security-governance/notes/self-service-without-storage-admin.md) |

**どの行でも、読んだ内容をそのまま本番に適用しないでください。** 各ノートの `evidence` 区分を確認し、[本番に取り入れる前の確認](evidence-policy.md#本番に取り入れる前の確認) の手順を通してください。

---

## ライフサイクル軸 — `playbooks/`

プロジェクトの進行に沿った入口です。前のフェーズの出力が次のフェーズの入力になります。

| # | モジュール | 主な出力 | 次に読む |
|---|---|---|---|
| 01 | [評価](playbooks/01-assess/) | 現行インベントリ、制約リスト | 02 設計 |
| 02 | [設計](playbooks/02-design/) | 構成決定、不可逆項目の確定 | 03 移行 |
| 03 | [移行](playbooks/03-migrate/) | 移行計画、切替手順、ロールバック手順 | 04 構築 |
| 04 | [構築](playbooks/04-build/) | IaC、自動化、構築後検証 | 05 運用 |
| 05 | [運用](playbooks/05-operate/) | 監視設計、Runbook | 06 最適化 |
| 06 | [最適化](playbooks/06-optimize/) | 性能・コストの改善結果 | — |

---

## テーマ軸 — `domains/`

論点から引く入口です。ライフサイクル横断で参照されます。

| モジュール | 典型的な質問 |
|---|---|
| [データ保護](domains/data-protection/) | Snapshot をどう設計するか / 本当に復旧できるか |
| [データ活用](domains/data-utilization/) | コピーを増やさず分析・AI に使えるか |
| [セキュリティ・ガバナンス](domains/security-governance/) | 暗号化・監査・権限をどう設計するか |
| [性能](domains/performance/) | スループットはどこで決まり、どこで共有されるか |
| [コスト](domains/cost/) | 見積もりと実測がなぜずれるか |
| [マルチプロトコル・ID](domains/multiprotocol-identity/) | NFS と SMB で権限がなぜ食い違うか |
| [ブロックストレージ](domains/block-storage/) | iSCSI / NVMe-oF で LUN を出すとき何が先に決まるか |
| [可観測性](domains/observability/) | どの経路で監視するか / データをどこに置けるか |
| [クライアントアクセス](domains/client-access/) | 手元の端末からどう届くか / 端末の種類で何が使えなくなるか |

---

## 横断リファレンス — `reference/`

| ディレクトリ | 使う場面 |
|---|---|
| [決定ツリー](reference/decision-trees/) | 選択肢が複数あり、どれを選ぶか決めたい |
| [比較マトリクス](reference/comparison/) | 他の選択肢とのトレードオフを整理したい |
| [業種別リソースマップ](reference/industry-resource-map.md) | 業種を入口に、読むモジュールと公開リソースを引きたい |
| [課題別 ISV / SaaS 選択肢マップ](reference/isv-solution-map.md) | 課題を入口に、組み合わせが公表されている製品と判断ノートの有無を引きたい |
| [ワークロード別の入口マップ](reference/workload-entry-map.md) | ワークロードを入口に、最初に読むノートの節と、それが防ぐ問題を引きたい |
| [性能実測の所在マップ](reference/performance-evidence-map.md) | ある性能が、実装と実測を持つ別リポジトリ（Spoke。[一覧](../../README.md#関連リポジトリ--判断の場所と実装の場所)）のどの文書で実測済みかを探したい。**「性能は未測定」と書く前に確認する** |
| [確認済みの所在マップ](reference/verification-evidence-locator.md) | SMB・NTFS・サイズ境界・Lambda・Athena・Bedrock などの実測の記録の所在を探したい。**「確認していません」と書く前に確認する** |
| [プロジェクト間の引用索引](reference/cross-repo-index.md) | ある数値を、どの Spoke から引いているか確かめたい |
| [上限値・クォータ](reference/limits/) | 設計が上限に当たらないか確認したい |
| [用語集](reference/glossary/) | ONTAP / AWS の用語の定義を確認したい |

---

## ハンズオン開催 — `workshop-studio/`

| ドキュメント | 使う場面 |
|---|---|
| [Workshop Studio](workshop-studio/) | 公開ワークショップをイベントの持ち時間に収めたい |

---

## 事例 — `case-studies/`

[Case Studies](case-studies/) には、技術支援の現場で得た知見を**一般化された教訓**として載せています。企業名・組織名・実際の識別子・組織が特定できる構成は一切含みません。

事例は次の形式で書かれています。

| セクション | 内容 |
|---|---|
| 状況 | 業種と規模帯のみ（例: 製造業 / 数百 TB 規模） |
| 課題 | 何が問題だったか |
| 検討した選択肢 | 採用しなかった案とその理由 |
| 判断 | 何を選び、なぜそう判断したか |
| 結果 | 何が起きたか（想定どおりでなかった点も含む） |
| 一般化できる教訓 | 他の環境に持ち出せる部分 |

---

## 知見の信頼度の読み方

各ノートの frontmatter に `evidence` 区分があります。**これを確認せずに引用しないでください。**

| 区分 | 一言で |
|---|---|
| `verified` | 記載環境で著者が再現済み |
| `documented` | 公式ドキュメントに記載あり |
| `field-observation` | 一度観測、再現未確認。一般化不可 |
| `hypothesis` | 未検証の推論 |

詳細は [知見の分類ポリシー](evidence-policy.md) を参照してください。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| `playbooks/` と `domains/` は別々の情報を持つ | 同じノートを 2 つの軸から参照しています。重複ではなく多重の動線です |
| 数値はそのまま自分の環境に使える | 数値は測定環境とセットです。条件が違えば再検証が必要です |
| 事例は具体的な構成が載っている | 意図的に抽象化しています。組織が特定できる情報は載せません |
| 上限値は常に最新 | `reference/limits/` は検証日付きです。日付が古い項目は再確認してください |

---

## 関連ドキュメント

- [知見の分類ポリシー](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — 執筆規約
- [AGENTS.md](../../AGENTS.md) — AI エージェント向けの規約
- [llms.txt](../../llms.txt) — LLM 向けリポジトリマップ

---

<!-- lang-switcher:start -->
🌐 [日本語](navigation.md) | [English](../en/navigation.md) | [한국어](../ko/navigation.md) | [简体中文](../zh-CN/navigation.md) | [繁體中文](../zh-TW/navigation.md) | [Français](../fr/navigation.md) | [Deutsch](../de/navigation.md) | [Español](../es/navigation.md) | [🏠 リポジトリトップ](../../README.md)
<!-- lang-switcher:end -->
