---
title: AI エージェントのデータアクセスは製品名より先に実行場所・閉域範囲・認可単位で決まる

lifecycle: [assess, design]
domains: [data-utilization, security-governance]
evidence: documented
source: https://kiro.dev/docs/mcp/
lang: ja
---

# AI エージェントのデータアクセスは製品名より先に実行場所・閉域範囲・認可単位で決まる

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [決定木](README.md)

---

## 結論

Kiro、Amazon Quick、Amazon Bedrock Knowledge Bases、Amazon Bedrock AgentCore、Claude Desktop などの AI サービスから FSx for ONTAP のデータを選ぶときは、製品名より先に次の 4 つを決めます。

1. **エージェントがどこで動くか** — ローカル／VPC 内ホスト、cloud sandbox、マネージドサービスの runtime
2. **どのアクセス方式が要るか** — NFS／SMB のファイル、S3 Access Points、ONTAP REST API、RAG の索引
3. **どこまでを閉域にするか** — Kiro API、MCP、FSx for ONTAP、Knowledge Base の取り込みと検索を分ける
4. **誰の単位で認可するか** — ファイル ACL を保つか、エージェント／サービス単位で固定し、索引や取得後に利用者を判定するか

この決定木は、AI・HPC ワークロードで FSx for ONTAP をデータ層に置くかを扱う[AI・HPC ワークロードのデータ層](ai-workload-data-layer.md)の後段です。データ層に FSx for ONTAP を置くと決めたあと、AI サービスとの接続方式を選びます。

---

## 選択のフロー

```mermaid
graph TD
    START[AI サービスで FSx for ONTAP のデータを扱う] --> RUN{エージェントの実行場所}

    RUN -->|ローカル / VPC 内 / オンプレミス| LOCAL{必要なアクセス}
    RUN -->|cloud sandbox| CLOUD{接続面}
    RUN -->|マネージドサービスの runtime| MANAGED{読み取り方式}

    LOCAL -->|POSIX ファイル| FILE[NFS / SMB をマウント]
    LOCAL -->|S3 API / ONTAP REST| MCP[MCP または SDK を実行ホストに置く]
    LOCAL -->|RAG| INDEX{索引の場所}

    INDEX -->|実行ホスト| LOCALIDX[Kiro CLI knowledge /<br/>Kiro Crew ローカル Knowledge]
    INDEX -->|Bedrock Knowledge Bases| KB[Knowledge Base の種類と<br/>NetworkOrigin を確認]

    CLOUD -->|MCP / AWS CLI / SDK| CLOUDCHECK[VPC connection、許可リスト、<br/>IAM ロールを個別に確認]
    MANAGED -->|S3 Access Points を直接指定| DIRECT[NetworkOrigin と<br/>派生索引を確認]
    MANAGED -->|独自ツール| MCP

    FILE --> AUTH{利用者ごとの ACL を再現するか}
    MCP --> AUTH
    LOCALIDX --> AUTH
    KB --> AUTH
    CLOUDCHECK --> AUTH
    DIRECT --> AUTH

    AUTH -->|要る| SPLIT[アクセスポイント / 索引を分ける<br/>または取得後に判定]
    AUTH -->|エージェント / サービス単位で足りる| FIXED[固定 ID を最小権限にし<br/>監査も設計]
```

**同じ内容を表でも書きます。** mermaid が描画されない環境と、スクリーンリーダー・クローラーのためです。

| 問い | 答え | 行き先 |
|---|---|---|
| エージェントの実行場所 | ローカル／VPC 内／オンプレミス | 必要なアクセス方式を決める |
| 同上 | cloud sandbox | MCP、AWS CLI／SDK と、VPC connection・許可リスト・IAM ロールを個別に確認 |
| 同上 | マネージドサービスの runtime | サービスが S3 Access Points を直接読むか、独自ツール経由かを確認 |
| 必要なアクセス（ローカル／VPC 内） | POSIX ファイル | NFS／SMB をマウント |
| 同上 | S3 API／ONTAP REST | MCP または SDK を実行ホストに置く |
| 同上 | RAG | 索引の場所を決める |
| 索引の場所 | 実行ホスト | Kiro CLI `/knowledge`、Kiro Crew ローカル Knowledge |
| 同上 | Bedrock Knowledge Bases | Knowledge Base の種類と NetworkOrigin を確認 |
| 読み取り方式（マネージドサービス） | S3 Access Points を直接指定 | NetworkOrigin と派生索引を確認 |
| 同上 | 独自ツール | MCP または SDK の実行場所と認可を確認 |
| 利用者ごとの ACL を再現するか | 要る | アクセスポイント／索引を分ける、索引側で絞る、取得後に判定する |
| 同上 | エージェント／サービス単位で足りる | 固定 ID を最小権限にし、呼び出し元の監査も設計する |

---

## 選択肢ごとの制約

| 方式 | 向く場面 | 引き受ける制約 |
|---|---|---|
| NFS／SMB マウント | ファイルパス、POSIX 権限、同時読み書きが必要 | 実行ホストからデータ LIF への経路とマウント権限が必要。Kiro Web／Mobile の cloud sandbox では VPC connection とファイルマウントを分けて評価する |
| MCP／SDK | 必要な操作だけを複数の AI クライアントへ渡す | MCP サーバーの実装・運用、供給元の信頼、ツール allowlist、認証情報の管理が必要。S3 Access Points 経由では元の ACL が自動継承されない |
| ローカル Knowledge | 実行ホスト内に索引を置き、フォルダ検索を手軽に使う | 索引の更新を利用者が管理する。抽出・回答のモデル経路は別。ファイルの ACL が索引や回答に自動継承されない |
| Bedrock Knowledge Bases | マネージドな同期、埋め込み、ベクトルストアを使う | データソースの種類と NetworkOrigin を確認する。本文、チャンク、埋め込み、索引の所在・権限・保持を管理する |
| Kiro Crew の Bedrock Knowledge Base source | 既存の Knowledge Base を Crew から live query する | Crew の `Live` は元ファイルの即時反映ではない。1 gateway の Bedrock sources は 1 つの AWS profile／region |

---

## サービス別の入口

<details>
<summary><strong>Kiro、AWS の AI サービス、他社 MCP クライアントを含む対応表</strong></summary>

| サービス | 実行環境と接続面 | FSx for ONTAP のデータ経路 | 閉域・認可で確認する項目 | 詳細 |
|---|---|---|---|---|
| Kiro IDE／Kiro for VS Code | ローカル、Remote SSH、cloud session。ファイルと MCP | ローカル／SSH 先の NFS／SMB、MCP／SDK | Kiro API とデータ経路の分離、cloud session の VPC connection、ファイル ACL | [Kiro シリーズ](../../ai-agents/kiro/README.md) |
| Kiro Powers | MCP サーバー、Skills、有効化時のコンテキストを配布する形態 | データ経路は配布先の Kiro サーフェスと同じ | Power の版、MCP サーバーの実行場所、環境変数、認証情報 | [Kiro 公式: Powers](https://kiro.dev/docs/powers.md) |
| Kiro CLI | ローカル、リモートホスト、cloud session。ファイル、MCP、`/knowledge` | ローカル／リモートホストの NFS／SMB、MCP／SDK、ローカル knowledge | `/knowledge` の保存先と更新、headless 実行の承認 | [Kiro シリーズ](../../ai-agents/kiro/README.md) |
| Kiro Web／Kiro Mobile | cloud sandbox。local／remote MCP、AWS CLI／SDK、IAM ロール | MCP／SDK 経由の S3 Access Points、ONTAP REST | VPC connection の Enterprise／us-east-1 条件、ネットワークモード、IAM ロール | [Kiro シリーズ](../../ai-agents/kiro/README.md) |
| Kiro Crew | ローカル／remote Gateway。local／remote MCP、ローカル Knowledge、Bedrock Knowledge Base source | Gateway ホストの NFS／SMB、MCP／SDK、Knowledge Library | Gateway の配置、SSH tunnel、推論経路、Knowledge と会話・監査ログの保存先 | [Kiro シリーズ](../../ai-agents/kiro/README.md) |
| Amazon Quick | Quick の S3 integration | S3 Access Points をナレッジベースに取り込み | 取り込み層と利用者層の document-level ACL、派生ナレッジベースの管理 | [Amazon Quick](../../ai-agents/quick/README.md) |
| Amazon Bedrock Knowledge Bases | Knowledge Base のデータソースと `Retrieve` API | S3 Access Points を同期し、ベクトルストアを検索 | Knowledge Base の種類、NetworkOrigin、ingestion role、索引側の認可 | [Bedrock Knowledge Bases](../../ai-agents/bedrock-knowledge-base/README.md) |
| Amazon Bedrock AgentCore | Runtime、Gateway、Lambda などの独自ツール | Runtime／Lambda から S3 Access Points を SDK で読む、MCP gateway | Runtime の networkMode、S3 Access Points の NetworkOrigin、エージェント ID | [検証記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) |
| Amazon Bedrock Agents | Agent の action group、Knowledge Base 関連付け、Lambda などの実行面 | Knowledge Base 経由、または Lambda／ツールから S3 Access Points を読む | Knowledge Base の種類、Lambda の VPC／IAM、action group の認可 | 個別ページを追加するときに公式資料と実行記録を登録 |
| Amazon Q Business | Q Business のコネクタと API。S3 Access Points を直接指定できるかを個別に確認 | コネクタがデータを取り込む経路と、アプリから検索する経路を分ける | データソースの対応、ACL の同期、索引の所在、PrivateLink | 個別ページを追加するときに公式資料と実行記録を登録 |
| AWS Ops Agent | Ops Agent の MCP サーバー登録、Kiro からの `aws-ops-agent` power | Ops Agent から独自 MCP サーバー経由で ONTAP REST、Kiro から Ops Agent の remote MCP | MCP の向き、Streamable HTTP、認証、private connection、ツール allowlist | [AWS Ops Agent](../../ai-agents/devops-agent/README.md) |
| Microsoft Copilot Studio、OpenAI、Google などの AI サービス | ベンダーごとのコネクタ、API、MCP／ツール実行環境 | サービスが直接取り込むか、実行環境のツールが FSx for ONTAP を読むかを分ける | データの送信先と保持、PrivateLink／VPC 接続、ツール引数、利用者認可 | 個別ページを追加するときに公式資料と実行記録を登録 |
| Claude Desktop | ローカル MCP クライアント | S3 Access Points へ接続する MCP サーバー | 設定書式と実行結果を分ける。MCP サーバー、NetworkOrigin、認可境界 | [Client Access Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns/blob/78cc1da914ae27691f27d6f9dcc1d16861fdd600/patterns/mcp/claude-desktop/README.md) |
| そのほかの AI エージェントサービス | ベンダーごとの実行環境と MCP／API | サービスが直接読むか、実行環境のツールが読むかを分ける | データの送信先、PrivateLink／VPC 接続、派生索引、利用者単位の認可を個別に確認 | 個別の公式資料を一次情報として追加 |

</details>

表にないサービスは、FSx for ONTAP と連携できないという意味ではありません。公式資料か実行記録を追加するときは、同じ列で 1 行を足します。

---

## 選定の順序

1. POSIX の意味論や既存ファイル ACL が必要なら、ファイルマウントを先に検討する
2. 複数の AI クライアントから同じ読み取り操作を安全に使いたいなら、MCP を検討する
3. ローカルの検索で足りるなら、Kiro CLI `/knowledge` または Kiro Crew ローカル Knowledge を検討する
4. マネージドな RAG が必要なら、Knowledge Base の種類と NetworkOrigin を確認する
5. すべての通信経路を閉域にする要件なら、MCP サーバーと索引・モデル実行環境を VPC 内に置く設計に絞り、各サービスの対応を個別に確認する

どの方式でも、元のファイル ACL が自動で AI サービスの利用者認可になるわけではありません。利用者ごとの制御が必要なら、アクセスポイント／索引の分割、索引側の絞り込み、取得後の判定を比較します。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| Kiro がローカルで動くので、データも推論も閉域になる | Kiro の実行場所、Kiro API、MCP、FSx for ONTAP、Knowledge Base は別の経路。個別に確認する |
| Internet network origin は匿名公開を意味する | IAM 認証と Block Public Access は残る。ただし、VPC origin による閉域強制とは別 |
| S3 Access Points 経由なら元の ACL が AI サービスに渡る | S3 Access Points に固定したファイルシステム ID で認可される。元の ACL は自動継承されない |
| Kiro Crew の `Live` は FSx for ONTAP の更新をその場で読む | Knowledge Base の索引を検索する。更新は Knowledge Base 側の同期で反映される |
| Bedrock Knowledge Base なら、どの種類でも S3 Access Points を直接読める | 種類とコネクタで結果が異なりうる。2026-12-04 の `us-east-1` の記録では、`VECTOR` と Managed Knowledge Base で結果が分かれた |
| 1 枚の図に全製品を載せれば更新しやすい | 製品名と提供状態は変わる。安定した分岐を図に置き、変動する対応表と出典を別に管理する |

---

## この決定木が答えないこと

| 問い | 置き場所 |
|---|---|
| そもそも AI・HPC のデータ層に FSx for ONTAP を置くか | [AI・HPC ワークロードのデータ層](ai-workload-data-layer.md) |
| Kiro のサーフェス別の機能と版 | [Kiro シリーズの対応状況](../../ai-agents/kiro/current-status.md) |
| Kiro API、MCP、Bedrock の通信経路 | [Kiro シリーズのプライベートネットワーク設計](../../ai-agents/kiro/private-networking.md) |
| S3 Access Points の認可評価順序 | [S3 Access Points 経由のリクエストはどう判定されるか](access-point-authorization.md) |
| RAG の索引と権限設計 | [権限が平坦化されることの意味](../../domains/data-utilization/notes/reaching-data-without-copies.md#ai--rag-で設計する対象) |
| MCP サーバーの供給元とツール選定 | [FSx-for-ONTAP-Agentic-Access-Aware-RAG: MCP external tool selection](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/blob/320f522a2bd1df39e37230b0a1a4853593bfe29a/docs/mcp-external-tool-selection.md) |

---

## 関連ドキュメント

- [Kiro シリーズから FSx for ONTAP のデータを使う](../../ai-agents/kiro/README.md)
- [Bedrock Knowledge Bases のデータソースに FSx for ONTAP を使う](../../ai-agents/bedrock-knowledge-base/README.md)
- [AI・HPC ワークロードのデータ層に FSx for ONTAP を経由させるかを決める](ai-workload-data-layer.md)
- [端末からデータに届く経路の選択](client-access-route.md)
- [VPC 外のエージェントからデータへ届く経路](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)
- [決定木](README.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [決定木](README.md)
