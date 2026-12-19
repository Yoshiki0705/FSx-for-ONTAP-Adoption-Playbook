# Kiro シリーズの対応状況

> 版、提供状態、リージョン、接続条件だけをここに置きます。連携の考え方は[Kiro シリーズの連携](README.md)に置き、同じ説明を繰り返しません。

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)

---

## Kiro サーフェス

| 項目 | 確認できたこと | 適用範囲・版 | 確認日 | 出典 |
|---|---|---|---|---|
| Kiro IDE | ローカル、Remote SSH、cloud session。MCP と共通の agent harness | IDE 1.7.25 を確認端末にインストール済み。workspace MCP 設定で接続とツール呼び出しを確認 | 2026-12-19 | [How Kiro works](https://kiro.dev/docs/how-kiro-works.md)、[Remote SSH](https://kiro.dev/docs/ide/remote-development/ssh.md) |
| Kiro for VS Code | Kiro IDE と同じ agent、workspace の `.kiro` を共有 | VS Code extension | 2026-12-19 | [Kiro for VS Code](https://kiro.dev/docs/extensions/vscode/) |
| Kiro CLI | ローカルと cloud session。V3 が既定。MCP、`/knowledge`、headless 実行 | CLI 3.13.0 を確認端末にインストール済み。`/knowledge` は V3 で既定有効。Remote SSH 検証ホストと PrivateLink 検証 VPC では V2 agent engine を実行 | 2026-12-19 | [Kiro CLI](https://kiro.dev/docs/cli/)、[Knowledge management](https://kiro.dev/docs/cli/experimental/knowledge-management.md) |
| Kiro Web | 全セッションが cloud session。sandbox 内の local MCP、remote MCP、IAM ロール | Pro／Pro+／Pro Max／Power。cloud sessions は us-east-1／eu-central-1。IAM ロールで S3 Access Points の一覧・取得と Bedrock Knowledge Bases の検索を実行 | 2026-12-19 | [Kiro Web](https://kiro.dev/docs/web/)、[Powers and MCP](https://kiro.dev/docs/web/sandbox/mcp/) |
| Kiro Mobile | Kiro Web と同じ cloud session を共有 | セッションはクラウドで実行。MCP prompts／resources の挿入と Memory は対象外。モバイルアプリ自体の実行は未実施 | 2026-12-19 | [Kiro Mobile](https://kiro.dev/docs/mobile/) |
| Kiro Crew | Gateway をローカル、Docker、remote host などに配置。local／remote MCP、Knowledge Library、Bedrock Knowledge Base source | 0.14.3 を確認端末にインストール済み。隔離した `KIROCREW_HOME` で MCP と Bedrock Knowledge Base source を実行 | 2026-12-19 | [Kiro Crew](https://kiro.dev/docs/crew/)、[Knowledge](https://kiro.dev/docs/crew/features/knowledge/) |
| ACP 対応クライアント | クライアントが `kiro-cli acp` を起動し、MCP サーバーをセッションへ渡す | クライアント固有の機能差を確認 | 2026-12-19 | [Kiro CLI ACP](https://kiro.dev/docs/cli/acp.md) |

---

## 接続と Knowledge の条件

| 項目 | 確認できたこと | 適用範囲・版 | 確認日 | 出典 |
|---|---|---|---|---|
| Kiro interface endpoints | VPC 内の資源から Kiro API への PrivateLink。オンプレミスは VPN と Route 53 inbound endpoint を組み合わせる | 列挙されたサービス名は us-east-1、eu-central-1、GovCloud。Private DNS は us-east-1／eu-central-1。`us-east-1` の閉じた VPC で Kiro CLI V2 の実行を確認 | 2026-12-19 | [Kiro and interface endpoints](https://kiro.dev/docs/privacy-and-security/vpc-endpoints.md) |
| cloud sessions の VPC connection | cloud sandbox から利用者の VPC への network interface | Enterprise、IAM Identity Center、Controls、us-east-1 の profile、同一リージョンの VPC。個人 Kiro Power アカウントでは設定項目を確認できず、未実行 | 2026-12-19 | [Connect cloud sessions to your VPC](https://kiro.dev/docs/cloud-sessions/vpc.md) |
| Kiro MCP | IDE／CLI／Web／Mobile で local stdio と remote HTTP／SSE。Web／Mobile の remote は URL と headers | remote MCP の OAuth sign-in はサーフェスと Powers によって異なる | 2026-12-19 | [Model Context Protocol](https://kiro.dev/docs/mcp/) |
| Kiro Powers | MCP サーバー、Skills、有効化時のコンテキストを配布。IDE／CLI V3／Web／Mobile で利用可能 | Web／Mobile の remote MCP OAuth は Powers 経由。Power の版と実行場所を利用者側で確認 | 2026-12-19 | [Powers](https://kiro.dev/docs/powers.md) |
| Kiro CLI `/knowledge` | Fast は BM25、semantic は all-minilm-l6-v2。明示的な add／update | CLI 3.10.3 以降は agent の `knowledge` ツールが file read 権限に従う | 2026-12-19 | [Knowledge management](https://kiro.dev/docs/cli/experimental/knowledge-management.md) |
| Kiro Crew Bedrock Knowledge Base source | 既存の Knowledge Base を検索時に live query。ローカルに本文を保存しない | 1 gateway の Bedrock sources は 1 つの AWS profile／region。Knowledge Base 1 つにつき 1 回の `Retrieve` | 2026-12-19 | [Kiro Crew Knowledge](https://kiro.dev/docs/crew/features/knowledge/) |
| Kiro Crew ローカル Knowledge | ファイル／フォルダを chunk、entity extraction、embedding。in-process または Ollama | フォルダは確認後に走査。追加ファイルを定期的に反映 | 2026-12-19 | [Kiro Crew Knowledge](https://kiro.dev/docs/crew/features/knowledge/)、[Memory](https://kiro.dev/docs/crew/features/memory/) |
| Kiro 組織の MCP ガバナンス | MCP の有効／無効と registry allowlist | IAM Identity Center／API key 認証の IDE／CLI に適用。Kiro Web の共有 MCP 設定は別扱い | 2026-12-19 | [MCP governance](https://kiro.dev/docs/enterprise/governance/mcp/)、[Kiro Web IAM Identity Center](https://kiro.dev/docs/web/identity-center/) |

---

## FSx for ONTAP と AWS 側の条件

| 項目 | 確認できたこと | 適用範囲・版 | 確認日 | 出典 |
|---|---|---|---|---|
| S3 Access Points の VPC origin | bound VPC 内の endpoint を必須化。VPN／Direct Connect からは Interface endpoint | NetworkOrigin は作成後に変更不可 | 2026-12-19 | [Network access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) |
| S3 Access Points の Internet origin | IAM 認証を必須とし、匿名公開ではない。VPC 内からも認証付きで利用可能 | Block Public Access は常時有効 | 2026-12-19 | [Network access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) |
| 従来の Knowledge Base（`VECTOR`） | S3 Access Points の alias から同期できる記録がある | 2026-12-04、`us-east-1`、S3 Vectors、Internet origin、1 回 | 2026-12-19 に既存記録を確認 | [検証記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)、[公式チュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html) |
| Managed Knowledge Base の S3 コネクタ | S3 Access Points の alias は `FAILED`、通常のバケットは `AVAILABLE` | 2026-12-04、`us-east-1`、1 回。Kiro Crew の検索対応とは別の結果 | 2026-12-19 に既存記録を確認 | [検証記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) |
| AgentCore Runtime から S3 Access Points | `networkMode: PUBLIC` から Internet origin の S3 Access Points を SDK で読めた | 2026-12-04、`us-east-1`、1 回。エージェント ID による許可・拒否も確認 | 2026-12-19 に既存記録を確認 | [検証記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) |
| AWS Ops Agent と Kiro | Kiro からは `aws-ops-agent` power で Ops Agent の remote MCP に接続。Ops Agent 側は別の MCP サーバーを登録可能 | Ops Agent 側の MCP は Streamable HTTP、ツール allowlist、private connection に対応 | 2026-12-19 | [Ops Agent MCP 接続](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-devops-agent-remote-servers-connecting-to-the-devops-agent-mcp-server.html)、[Ops Agent への MCP 登録](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-mcp-servers.html) |

---

## このリポジトリでの実行記録

| 実行環境 | 実行したこと | 結果 | 対象外 |
|---|---|---|---|
| macOS、Kiro IDE 1.7.25、2026-12-19 | workspace MCP 設定を一時追加し、`s3ap_list_objects` / `s3ap_get_object_text` / `bedrock_kb_retrieve` を呼び出す | MCP ログに `mcp.connect.ok` と `mcp.listTools.ok`。78 バイトのオブジェクトを本文一致で取得。確認後に設定を復元 | Kiro Web、Kiro Mobile、Remote SSH |
| macOS、Kiro CLI 3.13.0 V3、boto3 1.42.97、2026-12-19 | `s3ap_list_objects` と `s3ap_get_object_text` を Kiro CLI から呼び、`ap-northeast-1` の Internet origin の S3 Access Points を読む | 74 バイト、`truncated: false`、本文一致。Kiro CLI のツールログでも完了を確認 | Kiro API の PrivateLink、Kiro クライアントを VPC 内で動かす構成 |
| 同上 | `bedrock_kb_retrieve` を Kiro CLI から呼び、`us-east-1` の既存 Knowledge Base を検索 | 本文と source URI を取得。スコア 0.8427544236 | Knowledge Base の同期 |
| VPC 内の Windows ホスト、AWS CLI 2.36.14、2026-12-19 | 一時的な VPC 起点の S3 Access Points を S3 Gateway endpoint 経由で一覧・取得 | 7 バイト、SHA-256 が Internet 起点の対照と一致。一時的な access point と IAM ポリシーを削除 | Kiro クライアントを VPC 内で動かす構成、VPN／Direct Connect |
| macOS、Kiro Crew 0.14.3、隔離した `KIROCREW_HOME`、2026-12-19 | `s3ap_list_objects` と `s3ap_get_object_text` を Kiro Crew から呼ぶ | 74 バイト、本文一致。transcript に MCP 呼び出しと完了を記録 | Kiro Web、Kiro Mobile |
| 同上 | 参照実装の単体テスト 7 件 | すべて成功。取得上限と固定された alias／Knowledge Base ID を確認 | AWS への書き込み |
| Kiro Web cloud session、IAM ロール、2026-12-19 | Internet 起点の S3 Access Points を一覧・取得し、Bedrock Knowledge Bases を検索 | 91 バイトのオブジェクトを本文一致で取得。`Retrieve` が本文を返した。検証後に IAM ロール設定と一時ロールを削除し、Network access を `Repository access only` に復元 | VPC connection、VPC 起点、利用者ごとの認可。実行ログには outbound network `allow all` と表示 |
| `us-east-1` の閉じた VPC、Kiro CLI 3.13.0 V2、2026-12-19 | インターネットゲートウェイと NAT のない VPC で Kiro API の PrivateLink 経由に DNS と HTTPS を確認し、Kiro CLI を実行 | `runtime.us-east-1.kiro.dev`、`q.us-east-1.amazonaws.com`、`codewhisperer.us-east-1.amazonaws.com` が VPC 内 IP に解決。Kiro CLI が `kiro-privatelink-ok` を返した。VPC、endpoint、EC2、S3 バケット、API キーを削除 | FSx for ONTAP、MCP、Bedrock、`ap-northeast-1`、V3 agent engine |
| プライベートサブネットの Linux ホスト、Kiro CLI 3.13.0 V2、2026-12-19 | SSH／SSM ProxyCommand で接続し、NFSv4.1 で FSx for ONTAP の `/vol1` をマウント。`fs_read` で 31 バイトのファイルを読み取る | Kiro CLI が本文を一致して返した。検証用ファイル、公開鍵、Kiro CLI、API キー、swap、マウントを削除 | Kiro IDE の Remote SSH 画面操作、SMB、書き込み |
| 同上、RAM 913 MiB | Kiro CLI 3.13.0 V3 の起動を試す | KAS bundle の展開に失敗し、OOM kill を 1 回観測。V2 は 2 GiB の swap を追加して実行 | V3 の一般的な最小メモリ要件の断定 |

---

## 更新の粒度

| 変えるもの | 更新先 |
|---|---|
| Kiro の新サーフェス、MCP transport、Knowledge の仕様 | このページの該当行と、[Kiro シリーズの連携](README.md)の対応表 |
| PrivateLink のサービス名、対応リージョン、cloud sessions VPC の条件 | [プライベートネットワーク設計](private-networking.md)の該当行 |
| Knowledge Base の種類、コネクタ、NetworkOrigin | [Bedrock Knowledge Bases のページ](../bedrock-knowledge-base/README.md)と[選定ツリー](../../reference/decision-trees/ai-agent-service-data-access.md) |
| 参照実装のツールや上限 | [MCP サーバーの README](../../../../automation/kiro-fsx-mcp/README.md)と単体テスト |
| 新しい実行結果 | 実行環境、日付、リージョン、回数、対象外を添えて「このリポジトリでの実行記録」へ追記 |
| 実行待ちの検証 | [Issue #531](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/531)（Kiro Mobile、cloud sessions VPC connection、Remote SSH GUI）、[Issue #532](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/532)（VPC 起点の Knowledge Base 取り込み） |

更新のたびに図を作り直さないために、選定ツリーには安定した分岐だけを置き、製品名と提供状態はこのページで管理します。

---

## 関連ドキュメント

- [Kiro シリーズから FSx for ONTAP のデータを使う](README.md)
- [Kiro シリーズのプライベートネットワーク設計](private-networking.md)
- [AI エージェントのデータアクセス経路を決める](../../reference/decision-trees/ai-agent-service-data-access.md)
- [直近のアップデートと設計への影響](../../reference/recent-updates.md)
- [確認済みの所在マップ](../../reference/verification-evidence-locator.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)
