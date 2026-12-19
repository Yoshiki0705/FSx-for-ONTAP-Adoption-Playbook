# Kiro シリーズのプライベートネットワーク設計

> 「閉域網で FSx for ONTAP を使う」は 1 つの経路では決まりません。Kiro API、MCP、FSx for ONTAP、Knowledge Base の取り込みと検索を分けて判定します。

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)

---

## 5 つの通信経路

| # | 通信経路 | 設計で決めること | 確認する資料 |
|---|---|---|---|
| 1 | Kiro のサインイン、推論、設定、テレメトリ、更新 | Kiro API への PrivateLink、コンテンツ保存リージョン、推論リージョン、更新とテレメトリの送信先 | [Kiro interface endpoints](https://kiro.dev/docs/privacy-and-security/vpc-endpoints.md)、[Data protection](https://kiro.dev/docs/privacy-and-security/data-protection/) |
| 2 | Kiro／Kiro Crew から MCP サーバー | stdio なら実行ホスト。remote なら URL、DNS、TLS、認証ヘッダー、ネットワーク許可リスト | [Kiro MCP](https://kiro.dev/docs/mcp/)、[Kiro Crew Integrations](https://kiro.dev/docs/crew/capabilities/mcp-tools/) |
| 3 | MCP サーバー／マウント元から FSx for ONTAP | S3 Access Points の NetworkOrigin、VPC endpoint、DNS、データ LIF／管理 LIF への経路、IAM と ONTAP の認可 | [FSx for ONTAP のネットワーク設定](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) |
| 4 | Bedrock Knowledge Bases から S3 Access Points への取り込み | Knowledge Base の種類、S3 Access Points の NetworkOrigin、ingestion role | [公式 RAG チュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html) |
| 5 | Knowledge Base の検索、ベクトルストア、モデル推論 | `Retrieve` の呼び出し元、Bedrock PrivateLink、ベクトルストアのリージョンとネットワーク、派生データの保持 | [Amazon Bedrock VPC endpoints](https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html)、[Kiro Crew Knowledge](https://kiro.dev/docs/crew/features/knowledge/) |

**経路 1 が閉域でも、経路 3〜5 が閉域になるとは限りません。** 逆に、経路 3 を VPC 内に置いても、Kiro の推論や Bedrock の取り込みは別に評価します。

![左の利用者端末から Amazon EC2 の Kiro Remote SSH ホストへ SSH／SSM ProxyCommand で接続し、EC2 から Amazon FSx for NetApp ONTAP へ NFS／SMB、S3 Access Points へ S3 API、AWS PrivateLink の Kiro API、Amazon Bedrock の PrivateLink へ接続する。](../../../_assets/images/kiro-remote-ssh-private-paths.svg)

*図 1: Remote SSH ホストを置いた閉域データ経路と Kiro／Bedrock の PrivateLink。*（[ダークテーマ版](../../../_assets/images/kiro-remote-ssh-private-paths-dark.svg)、[English](../../../_assets/images/kiro-remote-ssh-private-paths-en.svg)）

| 図の接続 | 通信の内容 | 確認する条件 |
|---|---|---|
| 利用者端末 → Amazon EC2 | SSH / SSM ProxyCommand。Kiro IDE の Remote SSH ではファイルと agent が SSH 先で動く | SSH の認証、SSM のセッション、Kiro のダウンロード・認証 endpoint への HTTPS |
| Amazon EC2 → FSx for ONTAP | NFS / SMB。Kiro のファイルツールがデータ LIF を使う | データ LIF への経路、DNS、マウント権限、ファイル ACL |
| Amazon EC2 → S3 Access Points | MCP サーバーから S3 API。VPC 起点なら S3 Gateway endpoint を使う | NetworkOrigin、VPC endpoint、IAM、ファイルシステム ID |
| Amazon EC2 → Kiro API | AWS PrivateLink の Kiro API endpoint | 対応リージョンと Private DNS。ap-northeast-1 のサービス名は列挙されていない |
| Amazon EC2 → Amazon Bedrock | Bedrock Runtime の PrivateLink | モデル実行と推論リージョン。S3 Access Points の取り込み経路とは別 |

![Kiro Web／Mobile のマネージド cloud sandbox から、利用者の VPC 内の VPC connection network interface を通り、FSx for ONTAP へ NFS／SMB、S3 Access Points へ S3 API で接続する。](../../../_assets/images/kiro-cloud-session-vpc.svg)

*図 2: Kiro Web／Mobile の cloud session から VPC 内の資源への接続。*（[ダークテーマ版](../../../_assets/images/kiro-cloud-session-vpc-dark.svg)、[English](../../../_assets/images/kiro-cloud-session-vpc-en.svg)）

| 図の接続 | 通信の内容 | 確認する条件 |
|---|---|---|
| 利用者 → Kiro cloud sandbox | HTTPS / cloud session | Kiro Web／Mobile／IDE／CLI は同じ cloud session を操作する |
| cloud sandbox → VPC connection | sandbox に割り当てた network interface | Enterprise、IAM Identity Center、Controls、us-east-1 の Kiro profile、同一リージョンの VPC |
| VPC connection → FSx for ONTAP | NFS / SMB | セキュリティグループ、ルート、マウント手順。公式の FSx for ONTAP 固有手順は別途確認 |
| VPC connection → S3 Access Points | MCP / AWS CLI / SDK から S3 API | S3 Gateway / Interface endpoint、IAM ロール、NetworkOrigin |

**図 1 と図 2 は設計と確認済みの部品を示す図です。** Kiro クライアントを VPC 内で動かした end-to-end の閉域確認は、[このリポジトリで確認した経路](#このリポジトリで確認した経路)の範囲に限られます。

---

## Kiro API と VPC の 2 方向

Kiro には、向きの異なる 2 つの接続機能があります。

| 機能 | 通信の向き | 用途 | 2026-12-19 に確認した条件 |
|---|---|---|---|
| Kiro interface endpoint（AWS PrivateLink） | VPC 内の資源、または VPN 経由のオンプレミス資源 → Kiro API | Kiro API をインターネットゲートウェイなしで呼ぶ | 列挙されたサービス名は us-east-1、eu-central-1、GovCloud。Private DNS 名は us-east-1／eu-central-1。`ap-northeast-1` のサービス名は列挙されていない。2026-12-19 に `us-east-1` の閉じた VPC で Kiro CLI V2 の実行を確認 |
| cloud sessions の VPC connection | Kiro cloud sandbox → 利用者の VPC | cloud session から VPC 内の private resource へ接続 | Enterprise、IAM Identity Center、Controls、us-east-1 の Kiro profile、同一リージョンの VPC。1〜20 サブネット、1〜5 セキュリティグループ。個人 Kiro Power アカウントでは設定項目を確認できず、未実行 |

**PrivateLink があることを、Kiro cloud sandbox が FSx for ONTAP に接続できる根拠にしません。** 前者は Kiro API の入口、後者は sandbox の出口です。

Kiro の推論には、Kiro profile の geography 内の推論リージョンと、Global routing を使うモデルがあります。データの保存リージョンと推論リージョンは別なので、モデルごとの記載も確認します。

---

## 配置パターンごとの扱い

| 配置 | 向く場面 | 併せて確認する項目 |
|---|---|---|
| Kiro IDE／CLI／Crew をローカルまたは VPC 内ホストで実行 | ファイルを直接扱う、MCP サーバーを近くに置く、ローカル Knowledge を使う | Kiro API の PrivateLink と DNS、ホストからデータ LIF／管理 LIF への経路、IAM と ONTAP の認可 |
| Kiro IDE を Remote SSH で VPC 内 Linux ホストに接続 | ファイルと agent を SSH 先で動かす | SSH の経路、Linux ホストの Kiro ダウンロード・認証・サービス endpoint への HTTPS、ファイルと MCP の経路 |
| Kiro Web／Mobile／cloud session | cloud sandbox で repository 作業を行う | VPC connection の提供条件、sandbox のセキュリティグループとルート、IAM ロール、MCP 設定が使えるネットワークモード |
| Kiro Crew の remote Gateway | Gateway とデータを同じ VPC に置き、操作画面だけを手元に置く | SSH tunnel、Gateway ホストの Kiro CLI 認証、Knowledge と会話・監査ログの保存先 |
| Amazon Bedrock Knowledge Bases を検索 | 既存の Knowledge Base を Kiro から使う | 取り込み経路と検索経路の分離、Knowledge Base の種類、ベクトルストア、派生データの保持 |

---

## S3 Access Points のネットワーク起点

FSx for ONTAP の S3 Access Points は、NetworkOrigin によって到達経路が変わります。

| NetworkOrigin | 到達経路 | 設計上の注意 |
|---|---|---|
| VPC | bound VPC 内の VPC endpoint を経由した要求だけを許可 | 作成後に変更できない。オンプレミスから VPN／Direct Connect／Transit Gateway 経由で使う場合は S3 Interface endpoint と DNS が必要 |
| Internet | IAM 認証とポリシーを満たす要求を、VPC、オンプレミス、インターネットから受け付ける | 匿名公開ではない。Block Public Access は常時有効。閉域だけに限定するには、`aws:SourceVpc` などの明示的な Deny を設計する必要がある |

VPC 内の EC2、Lambda、ECS から使う場合は、S3 Gateway endpoint を経路表に追加できます。オンプレミスから入ってくる通信は Gateway endpoint のルート対象外なので、S3 Interface endpoint を使います。

**S3 Access Points の NetworkOrigin と、ONTAP 側のファイルシステム ID は別の制御です。** どちらも通らないとオブジェクト操作は成立しません。

---

## Bedrock Knowledge Bases の 2 つの経路

### 取り込み経路

[公式の FSx for ONTAP RAG チュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html)は、S3 Access Points を **Internet network origin** にすることを前提にしています。Internet origin は IAM 認証を必須としますが、VPC origin による閉域強制とは別です。

Knowledge Base の種類も分けます。2026-12-04 の `us-east-1` での 1 回の検証では、従来の `VECTOR` + S3 Vectors は S3 Access Points から取り込め、Managed Knowledge Base の S3 コネクタは失敗しました。通常のバケットを使う対照は成功しています。一般化せず、検証時の種類と条件を残します。記録は[VPC 外のエージェントからデータへ届く経路](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)にあります。

### 検索経路

Kiro Crew は既存の Knowledge Base を検索時に live query します。検索結果は Knowledge Base の索引から返るため、元ファイルの更新が即時に反映されるわけではありません。更新は Knowledge Base 側の同期で反映します。

検索側には、Amazon Bedrock の `bedrock-agent-runtime` などの interface VPC endpoint を使えます。ただし、検索側の PrivateLink が、取り込み側の NetworkOrigin 要件を変えるわけではありません。

---

## 確認項目

閉域設計を検証するときは、成功するはずの操作と、失敗するはずの操作を同じ環境で実行します。

| 対象 | 成功するはずの操作 | 失敗するはずの操作 |
|---|---|---|
| S3 Access Points の一覧・取得 | 既知の prefix とキーを返し、本文の SHA-256 が一致 | 存在しない prefix は 0 件。許可していない別の alias を指定する引数がない |
| IAM と ONTAP の 2 段階認可 | 許可した実行 ID とファイルシステム ID で読める | IAM を外す、またはファイルシステム ID の権限を絞ると拒否される |
| VPC 起点のネットワーク | bound VPC 内の endpoint から読める | bound VPC 外の経路からは拒否される。VPN／Direct Connect からは Interface endpoint を使う |
| ONTAP REST MCP | 許可した読み取り API だけが返る | 書き込み系ツールが存在しない。管理 LIF への経路がないホストからは接続できない |
| Knowledge Base の検索 | 既知の語句で本文と source URI が返る | 同期前は新しい本文を返さない。検索と取り込みを別の結果として記録する |
| 監査 | CloudTrail で呼び出し元と操作を追える | S3 Access Points に固定した ID と、MCP 呼び出し元の IAM ID を混同しない |

AD 参加 SVM では、ドメインコントローラーへの到達性もデータ操作に影響します。`HeadBucket` の成功だけで正常と判定せず、`ListObjectsV2` や `GetObject` の結果で確認します。

---

## このリポジトリで確認した経路

| 経路 | 実行結果 | 確認できていない範囲 |
|---|---|---|
| Kiro IDE → ローカル MCP サーバー → Internet 起点の S3 Access Points | 一覧・取得が成功し、78 バイトの本文が一致 | Kiro API の PrivateLink、VPC 起点、Kiro クライアントを VPC 内で動かす構成 |
| Kiro CLI → ローカル MCP サーバー → Internet 起点の S3 Access Points | 一覧・取得が成功し、74 バイトの本文が一致 | 同上 |
| Kiro Crew → ローカル MCP サーバー → Internet 起点の S3 Access Points | 一覧・取得が成功し、74 バイトの本文が一致 | 同上 |
| Kiro IDE／CLI／Crew → Bedrock Knowledge Bases の検索 | Kiro IDE／CLI は `bedrock_kb_retrieve`、Crew は `local_knowledge_search` で本文と source URI を取得 | Knowledge Base の同期 |
| VPC 内の Windows ホスト → S3 Gateway endpoint → VPC 起点の S3 Access Points | `ListObjectsV2` と `GetObject` が成功。7 バイトの SHA-256 が Internet 起点の対照と一致 | Kiro クライアントを同じ VPC で動かす構成、VPN／Direct Connect |
| Kiro Web cloud session → IAM ロール → S3 Access Points | Internet 起点の S3 Access Points で一覧・取得が成功。91 バイトの本文が一致 | VPC connection、VPC 起点、利用者ごとの認可。実行ログには outbound network `allow all` と表示された |
| Kiro Web cloud session → IAM ロール → Bedrock Knowledge Bases | `Retrieve` が本文を返した | Knowledge Base の同期、VPC 内の検索経路 |
| 閉じた VPC の EC2 → Kiro API PrivateLink | NAT／インターネットゲートウェイなしで Private DNS 名が VPC 内 IP に解決し、Kiro CLI V2 が `kiro-privatelink-ok` を返した | `us-east-1` の Kiro API のみ。FSx for ONTAP、MCP、Bedrock、`ap-northeast-1`、V3 agent engine |
| Remote SSH ホストの Kiro CLI V2 → NFSv4.1 → FSx for ONTAP | プライベートサブネットの Linux ホストから `/vol1` をマウントし、`fs_read` が 31 バイトの本文を一致して返した | Kiro IDE の Remote SSH 画面操作、SMB、書き込み、Kiro API の PrivateLink |

Remote SSH と PrivateLink の図は接続方式を示しています。実行したのは、Remote SSH ホストの NFS 読み取りと、別の `us-east-1` 検証 VPC での Kiro API PrivateLink を個別に確認した範囲です。1 つの VPC で、SSH 先の Kiro CLI から FSx for ONTAP と Kiro API の両方を閉域で使った end-to-end の確認ではありません。

Kiro クライアントを VPC 内で動かす経路として、Remote SSH ホストの Kiro CLI V2 と NFS 読み取り、閉じた VPC の EC2 から Kiro API への PrivateLink を個別に確認しました。ただし、Kiro API、MCP、FSx for ONTAP、Bedrock Knowledge Bases の取り込みと検索を 1 つの構成で閉域に通した end-to-end の確認ではありません。各経路の結果を組み合わせて、未確認の構成まで成立したとは扱いません。既存の AWS サービス測定は[確認済みの所在マップ](../../reference/verification-evidence-locator.md)から辿れます。

---

## 関連ドキュメント

- [Kiro シリーズから FSx for ONTAP のデータを使う](README.md) — サーフェス別の連携
- [Kiro シリーズの対応状況](current-status.md) — 版、提供状態、リージョン
- [S3 Access Points の権限設計](../../domains/security-governance/notes/access-point-authorization-layers.md) — IAM と ONTAP の 2 段階認可
- [AI エージェントのデータアクセス経路を決める](../../reference/decision-trees/ai-agent-service-data-access.md) — 全体の選定ツリー
- [確認済みの所在マップ](../../reference/verification-evidence-locator.md) — プロトコルと AWS サービスの既存測定
- [FSx for ONTAP S3 Access Points のネットワーク設定](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) — NetworkOrigin と VPC endpoint

---

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)
