# Reference

<!-- audit-file-allow: neutrality -->
<!-- 中立性ルールを説明するために禁止表現を引用します / Quotes forbidden phrasing to define the rule. -->

[🏠 リポジトリトップ](../../../README.md) | [🏠 Repository home](../../en/README.md)

---

ライフサイクル・テーマの両軸から参照される横断リファレンスです。
Cross-cutting reference material, referenced from both the lifecycle and topic axes.

---

## 構成 / Structure

| ディレクトリ / Directory | 内容 / Contents |
|---|---|
| [`decision-trees/`](decision-trees/) | 選択フローチャート。複数の選択肢からどれを選ぶか / Selection flowcharts |
| [`comparison/`](comparison/) | 比較マトリクス。トレードオフを対称に記載。[オンプレミスの NAS / SAN 運用概念と ONTAP の対応](comparison/on-prem-concept-mapping.md)を含む / Comparison matrices with symmetric trade-offs, including the on-premises NAS/SAN concept mapping |
| [`limits/`](limits/) | 上限値・クォータ。出典と検証日付き / Limits and quotas, with source and verification date |
| [`glossary/`](glossary/) | ONTAP / AWS 用語集 / Terminology |
| [`industry-resource-map.md`](industry-resource-map.md) | 業種別リソースマップ。業種から入ったときにどのモジュールを読むかの対応と、公開事例・実装パターン・設計ノートの横断索引 / Industry resource map: which modules to read when entering from an industry, plus a cross-index of case studies, implementation patterns, and design notes |
| [`isv-solution-map.md`](isv-solution-map.md) | 課題別 ISV / SaaS 選択肢マップ。組み合わせが公表されている選択肢と、判断ノートの有無、まだ確認できていないものの区別 / Problem-first map of ISV and SaaS options whose combination with FSx for ONTAP is published, which of them this repository has a design note for, and which could not be confirmed。**英語版あり / [English version](../../en/reference/isv-solution-map.md)** |
| [`modernization-journey-map.md`](modernization-journey-map.md) | モダナイゼーション旅程マップ。移行を入口に、各段階でどの Hub モジュール・決定木・実装パターンを読むかの導線。業種軸ではなくモダナイゼーションの段階で spoke 群を並べ替えたもの / Modernization journey map: with migration as the entry, which Hub module, decision tree, and implementation pattern to read at each stage, arranged by modernization stage rather than by industry。**英語版あり / [English version](../../en/reference/modernization-journey-map.md)** |
| [`workload-entry-map.md`](workload-entry-map.md) | ワークロード別の入口マップ。走らせているワークロードから、最初に読むノートの節と、それが防ぐ問題を引く索引。知見は持たずリンクだけを置く / Workload entry map: from the workload you run to the note sections to read first and the problem each prevents; links only, no findings of its own。**英語版あり / [English version](../../en/reference/workload-entry-map.md)** |
| [`ontap-commands-and-apis.md`](ontap-commands-and-apis.md) | ONTAP のコマンド・REST API・権限の入口。版ごとに取り直す記録として、確かめたいことから読むものを引く。知見は持たずリンクだけを置く / Entry point for ONTAP commands, REST APIs, and permissions: re-taken per version, with links only |
| [`ontap-release-features-and-fsx-for-ontap.md`](ontap-release-features-and-fsx-for-ontap.md) | ONTAP 9.17.1 から 9.20.1 の新機能と、FSx for ONTAP で使えることを確かめた行の記録。リリースノートの記載と実機の確認を分けて書く。世代と版が変わるたびに取り直す / New features of ONTAP 9.17.1 to 9.20.1 and which of them were confirmed on FSx for ONTAP; the release-note text and the check on a real file system are kept apart, and re-taken per generation and version |
| [`fsx-ontap-fit-conditions.md`](fsx-ontap-fit-conditions.md) | 利用者のエージェントが判定に使う適合条件・適合しない条件と、根拠に使ってはいけないもの / Fit and non-fit conditions for a consuming agent, and what must not be used as grounds |
| [`cyber-resilience-fit-conditions.md`](cyber-resilience-fit-conditions.md) | サイバーレジリエンスの要件（削除させない、隔離する、削除依頼に応える、復旧目標）から、S3 Object Lock、AWS Backup、FSx for ONTAP のどれが第一候補になるかを判定するための入力・判定・適合しない条件と、根拠に使ってはいけないもの / Requirement-based fit conditions for cyber resilience: inputs, decision rows, limits, and what must not be used as grounds (Japanese only) |
| [`performance-evidence-map.md`](performance-evidence-map.md) | 性能実測の所在マップ。プロトコル・論点ごとに、どの Spoke のどの文書に結果があるかの索引。性能値は書かず所在だけを並べる / Performance evidence map: which Spoke document holds the measured result, per protocol and topic; an index of locations carrying no performance values。**英語版あり / [English version](../../en/reference/performance-evidence-map.md)** |
| [`verification-evidence-locator.md`](verification-evidence-locator.md) | 確認済みの所在マップ。SMB・NTFS・50 GiB の境界・Lambda・Athena・Bedrock などについて、実測の記録がどこにあるかの索引。結果は写さず所在だけを置く |
| [`file-protocol-resource-map.md`](file-protocol-resource-map.md) | ファイルプロトコルの一次情報・公開 IaC の索引と、資料間の食い違い / Index of file-protocol primary sources and public infrastructure as code, and where they disagree |
| [`block-storage-resource-map.md`](block-storage-resource-map.md) | ブロックの一次情報・公開 IaC の索引と、資料間の食い違い / Index of block primary sources and public infrastructure as code, and where they disagree |
| [`aws-emulator-fsx-ontap-scope.md`](aws-emulator-fsx-ontap-scope.md) / [English](../../en/reference/aws-emulator-fsx-ontap-scope.md) | AWS Emulator で FSx for ONTAP を試せる範囲。ファイルシステムの作成・更新は動き、SVM・ボリューム・S3 Access Points は未実装、ONTAP の中身は対象外。1 回観測 / The scope of AWS Emulator for FSx for ONTAP: file system create/update works; SVM, volume, and S3 Access Points are not implemented; ONTAP internals are out of scope. Observed once |
| [`decision-trees/ai-agent-service-data-access.md`](decision-trees/ai-agent-service-data-access.md) | AI エージェントのデータアクセス経路の選定。Kiro、Quick、Bedrock Knowledge Bases、AgentCore、他社 MCP クライアントを、実行場所・接続方式・閉域範囲・認可単位で選ぶ / Selecting AI-agent data access by runtime, connection method, private scope, and authorization unit, covering Kiro, Quick, Bedrock Knowledge Bases, AgentCore, and other MCP clients |
| [`../ai-agents/kiro/README.md`](../ai-agents/kiro/README.md) | Kiro シリーズの FSx for ONTAP 連携。IDE／VS Code／CLI／Web／Mobile／Crew の実行場所、MCP、Knowledge、RAG、閉域経路 / Kiro-series integration with FSx for ONTAP: surfaces, MCP, Knowledge, RAG, and private network paths |
| [`recent-updates.md`](recent-updates.md) | 直近のアップデートと設計への影響。四半期ごとに更新 / Recent updates and their design implications, refreshed quarterly |
| [`cross-repo-index.md`](cross-repo-index.md) | プロジェクト間の引用索引。どの主張をどのリポジトリから引いているかと、分担の原則 / Index of cross-repository citations: which claim is cited from where, and the division of labour |
| [`external-sources.md`](external-sources.md) | 外部情報ソースの追跡。Tokenomics / FOCUS / クラウド各社の一次情報の URL・最終確認日・確認スコープを管理し、ゲートで古さを検出する / External source tracking: the URL, last-checked date, and review scope of tracked primary sources (Tokenomics, FOCUS, cloud providers), with a gate that flags staleness |
| [`cyber-resilience-capability-map.md`](cyber-resilience-capability-map.md) | サイバーレジリエンス機能マップ。どの Spoke が NIST CSF 2.0 のどの機能を担うかの 1 枚。詳細は各 Spoke のドキュメントへ送る / Cyber resilience capability map: a one-page view of which Spoke covers which NIST CSF 2.0 function, sending you to each Spoke's documentation for detail。**英語版あり / [English version](../../en/reference/cyber-resilience-capability-map.md)** |
| [`vdi-scenario-map.md`](vdi-scenario-map.md) | AWS の VDI で FSx for ONTAP を使うシナリオの地図。各社の文書が FSLogix の保存先として書いていること、VDI の課題と ONTAP の機能の対応、ランサムウェアと AI エージェントによる変更への備え、選び方 / VDI scenario map for FSx for ONTAP on AWS: what each vendor documents as FSLogix storage, which ONTAP feature answers which VDI problem, protection against ransomware and AI agents, and how to choose。**英語版あり / [English version](../../en/reference/vdi-scenario-map.md)** |
| [`tech-predictions-2027-readiness-map.md`](tech-predictions-2027-readiness-map.md) | 2027 年の技術予測への備えの地図。AWS CTO のブログ記事の 5 つの予測ごとに、データの側で備えることと詳細の置き場所を示す / Readiness map for the 2027 tech predictions: for each of the five predictions in the AWS CTO's blog post, what to prepare on the data side and where the detail lives。**英語版あり / [English version](../../en/reference/tech-predictions-2027-readiness-map.md)** |
| [`gcp-to-fsx-ontap-preflight-and-sample-validation.md`](gcp-to-fsx-ontap-preflight-and-sample-validation.md) / [English](../../en/reference/gcp-to-fsx-ontap-preflight-and-sample-validation.md) | GCP と FSx for ONTAP の到達性、NFS サンプル検証、DP read-only 確認 / GCP reachability, NFS sample validation, and DP read-only checks |
| [`gcp-to-fsx-ontap-peering-and-replication-open-items.md`](gcp-to-fsx-ontap-peering-and-replication-open-items.md) / [English](../../en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md) | Google Cloud NetApp Volumes 管理面のピアリング・レプリケーション未解決項目 / Open items for peering and replication managed by Google Cloud NetApp Volumes |
| [`flexcache-cli-nfs-simplified.md`](flexcache-cli-nfs-simplified.md) / [English](../../en/reference/flexcache-cli-nfs-simplified.md) | FlexCache CLI 手順 (NFS編) – 簡易版。SMB 版に対応する NFSv3 + write-around + FlexGroup の最短経路 / FlexCache CLI procedure (NFS), the NFSv3 + write-around + FlexGroup short path matching the SMB version |
| [`netapp-primary-sources-map.md`](netapp-primary-sources-map.md) / [English](../../en/reference/netapp-primary-sources-map.md) | FlexCache とストレージチューニングの NetApp／AWS 一次資料マップ。設計・運用・構築で読む TR / ベストプラクティスへの導線。資料の結論は転記せず所在だけを索引 / NetApp/AWS primary-source map for FlexCache and storage tuning: the discovery path to TRs and best-practice docs for design, operation, and build; indexes locations, not conclusions |

---

## 執筆時のルール / Authoring rules

### 比較マトリクス / Comparison matrices

推奨する選択肢の制約も必ず書きます。ベンダー対決の枠組み（「X は Y より優れている」）は使いません。
用途に応じた選択（「X は A に向き、Y は B に向く」）として提示し、「選び方」セクションを必ず添えます。

Always state the recommended option's own constraints. Do not use vendor-versus framing
("X is better than Y"). Present options as suited to different contexts ("X suits A; Y suits B")
and always include a "how to choose" section.

### 上限値 / Limits

各値には出典と検証日を付けます。ドキュメント記載値と実測値が異なる場合は**両方**を書き、
差分の理由が分かっていればそれも書きます。

Every value carries a source and a verification date. Where the documented value and the measured
value differ, record **both**, and the reason for the difference when it is known.

---

[🏠 リポジトリトップ](../../../README.md) | [🏠 Repository home](../../en/README.md)
