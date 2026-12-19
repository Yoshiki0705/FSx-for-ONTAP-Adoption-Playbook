# Kiro シリーズから FSx for ONTAP のデータを使う

> Kiro に FSx for ONTAP 専用の組み込みコネクタがあるのではなく、Kiro の実行場所と、ファイルアクセス・MCP・Knowledge の組み合わせで連携します。

[🏠 リポジトリトップ](../../../../README.md) | [AI エージェントのジャンル](../README.md)

---

Kiro IDE、Kiro for VS Code、Kiro CLI、Kiro Web、Kiro Mobile、Kiro Crew から、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）上のファイルを扱う経路をまとめます。Kiro の公式資料で確認できる機能と、このリポジトリで実行した確認を分けます。

**公式資料で確認できるのは、汎用 MCP、AWS SDK、Knowledge です。** FSx for ONTAP 固有の操作は、NFS／SMB のマウント、S3 Access Points や ONTAP REST API を呼ぶ MCP サーバー、Kiro CLI の knowledge、Kiro Crew の Knowledge Library を組み合わせて実現します。

![Kiro シリーズから FSx for ONTAP への 4 経路。Kiro IDE／CLI は MCP サーバー経由で S3 Access Points と ONTAP REST API を呼び、Kiro Crew はローカル Knowledge と NFS／SMB マウントを使う。Kiro Web／Mobile は MCP サーバー経由で S3 Access Points を呼び、Kiro Crew は Bedrock Knowledge Bases を検索する。Kiro Powers は MCP サーバーと Skills を配布する。](../../../_assets/images/kiro-series-connectivity.svg)

*図 1: Kiro シリーズから FSx for ONTAP への接続経路。*（[ダークテーマ版](../../../_assets/images/kiro-series-connectivity-dark.svg)、[English](../../../_assets/images/kiro-series-connectivity-en.svg)）図の内容は[目的別の入口](#目的別の入口)の表と同じです。

---

## このページの但し書き

| 内容 | 根拠 |
|---|---|
| Kiro の実行場所、MCP、cloud sessions、PrivateLink、Knowledge の仕様 | Kiro 公式ドキュメント。`documented` |
| FSx for ONTAP との組み合わせ | 文書化された機能を使った設計。公式の end-to-end 手順という意味ではない |
| Kiro IDE 1.7.25 の MCP 接続と呼び出し | workspace の MCP 設定を一時追加し、接続ログと `s3ap_list_objects` / `s3ap_get_object_text` / `bedrock_kb_retrieve` の呼び出しを確認。設定は復元済み |
| Kiro CLI 3.13.0 から S3 Access Points と Bedrock Knowledge Bases を呼んだ結果 | 2026-12-19 の検証環境で実行。範囲は[検証結果と対象外の範囲](#検証結果と対象外の範囲)に記載 |
| Kiro Crew 0.14.3 から MCP と Bedrock Knowledge Base source を使った結果 | 隔離した `KIROCREW_HOME` で Gateway を起動して実行。範囲は同じく検証結果に記載 |
| Kiro Web の cloud session から S3 Access Points と Bedrock Knowledge Bases を呼んだ結果 | 2026-12-19 の検証環境で、IAM ロールを使って実行。VPC connection を使った閉域経路ではない |
| Kiro Mobile | Kiro Web と同じ cloud session の仕様として記載。アプリ自体の実行対象外 |
| Remote SSH ホストでの Kiro CLI と NFS マウント | 2026-12-19 の検証環境で実行。Kiro IDE の Remote SSH 画面操作ではない |
| cloud sessions の VPC connection | 個人 Kiro Power アカウントでは設定項目を確認できず、未実行。Enterprise／IAM Identity Center／Controls が条件 |
| Kiro API の PrivateLink | 2026-12-19 に、インターネット出口のない `us-east-1` の検証 VPC で Kiro CLI V2 を実行。FSx for ONTAP のデータ経路を含む end-to-end ではない |

---

## 目的別の入口

| やりたいこと | 選ぶ Kiro の実行場所と仕組み | データ経路と権限 |
|---|---|---|
| ソースコードや文書をファイルパスで扱う | Kiro IDE、Kiro for VS Code、Kiro CLI をローカルまたは Remote SSH で実行し、NFS／SMB をマウント | ファイル ACL と実行 OS ユーザーがそのまま効く。Kiro が作る索引、会話、メモリの保存先は別に確認 |
| S3 API でファイルを一覧・取得する | 各 Kiro サーフェスの MCP から、S3 Access Points を呼ぶ MCP サーバーを利用 | MCP サーバーの実行 ID と、S3 Access Points に固定したファイルシステム ID の 2 段階。元の ACL は自動継承されない |
| ONTAP の設定や状態を参照する | ONTAP REST API を呼ぶ読み取り専用 MCP サーバーを利用 | 管理 LIF へのネットワーク経路と ONTAP 側の認可が必要。MCP サーバーは AWS 管理面とは別に置く |
| ローカルに索引を作って検索する | Kiro CLI の `/knowledge`、または Kiro Crew の Knowledge Library にローカル／マウント済みフォルダを登録 | 索引の保存先は実行ホスト。CLI は BM25 と semantic、Crew はローカルまたは Ollama の埋め込みを利用。抽出・回答のモデル経路は別に確認 |
| Bedrock Knowledge Bases を検索する | Kiro Crew の Knowledge Library に既存の Knowledge Base を登録。ほかの Kiro からは `bedrock_kb_retrieve` のような MCP ツールを利用 | 検索は Knowledge Base の API。FSx for ONTAP からの同期・索引化とは別の経路 |
| 定期実行や無人実行で使う | Kiro CLI の headless 実行、Kiro Crew の schedule、Kiro Web の cloud session など | 承認を省く範囲とツールの allowlist を設計。Kiro Crew の gateway と Kiro Web の cloud sandbox は別の実行環境 |

---

## Kiro サーフェス別の対応

| サーフェス | 実行場所 | FSx for ONTAP との接続面 | 固有の条件 |
|---|---|---|---|
| Kiro IDE | ローカル、Remote SSH、cloud session | ローカル／SSH 先のファイルと MCP。cloud session は MCP と AWS CLI／SDK | Remote SSH ではファイル、terminal、agent が SSH 先で動く。cloud session はローカル workspace を使わない。1.7.25 で MCP 接続と呼び出しを確認。SSH 先の Kiro CLI V2 と NFS 読み取りも別途確認 |
| Kiro for VS Code | ローカルの VS Code | Kiro IDE と同じ `.kiro` 設定、ファイル、MCP | Restricted Mode では workspace の MCP サーバーと hook を起動しない |
| Kiro CLI | ローカル、リモートホスト、cloud session | ファイル、MCP、`/knowledge`。cloud session は sandbox 内の MCP と AWS CLI／SDK | `/knowledge` はローカルの knowledge base。Bedrock Knowledge Bases ではない |
| Kiro Web | マネージド cloud sandbox | sandbox 内の local MCP、remote MCP、IAM ロールを使った AWS CLI／SDK | IAM ロールの短期認証情報を agent と MCP サーバーに渡せる。VPC connection は Enterprise、IAM Identity Center、us-east-1 の profile、同一リージョンの VPC が条件。IAM ロールで S3 Access Points と Bedrock Knowledge Bases の検索を確認 |
| Kiro Mobile | Kiro Web と同じ cloud sandbox | Kiro Web と同じセッションと設定 | スマホ上では実行しない。MCP prompts／resources の挿入や Memory など、Web と異なる機能差がある |
| Kiro Crew | 自分のマシン、Docker、リモートホストなどの Gateway | local／remote MCP、Knowledge Library、Bedrock Knowledge Base の live retrieval | Gateway ホストの OS・ネットワーク・agent harness に依存。remote Gateway は SSH tunnel で接続可能。0.14.3 で MCP と Bedrock Knowledge Base source を実行 |
| ACP 対応クライアント | クライアントが起動する Kiro CLI | Kiro CLI の agent harness と MCP | MCP 設定を渡すのはクライアント。クライアント固有の UI、ネットワーク、承認は個別に確認 |

Kiro Web と Kiro Mobile は、IDE／CLI からも接続できる cloud session を共有します。Kiro Crew は別のオープンソースの個人向けエージェントで、Kiro Web の cloud sandbox とは実行環境が異なります。

**Kiro Powers は実行サーフェスではなく、MCP サーバー・Skills・有効化時のコンテキストを配布する単位です。** Kiro IDE、Kiro CLI V3、Kiro Web、Kiro Mobile で使え、Web／Mobile では remote MCP の OAuth 接続も Powers を通じて行います。FSx for ONTAP 向けには、読み取り専用 MCP サーバーと設定項目を Power として配布できます。ただし、Power の版、MCP サーバーの実行場所、環境変数、認証情報は利用者側で確認します。AWS Ops Agent の `aws-ops-agent` power は、Kiro から Ops Agent の remote MCP へ接続する配布例です。

---

## 連携する 4 つの経路

### ファイルを直接扱う経路

Kiro を実行するホストに FSx for ONTAP ボリュームを NFS または SMB でマウントし、Kiro のファイルツールから扱います。Kiro 固有の連携ではなく、OS のファイルシステム機能を使う設計です。

- 向く場面: ソースコード、設定ファイル、文書をパスで読み書きする
- 確認する項目: ホストから SVM のデータ LIF への経路、DNS、マウント権限、ファイル ACL、同時編集
- 閉域網の扱い: VPN／Direct Connect／VPC 内の経路を使える。Kiro の推論経路とは別
- 制約: Kiro Web／Mobile の cloud sandbox では、VPC connection とファイルマウントを分けて設計する

### MCP でツールを呼ぶ経路

MCP サーバーが S3 Access Points または ONTAP REST API を呼び、Kiro はそのツールを呼びます。S3 Access Points 側は、ファイルシステム ID を固定したアクセスポイントとして設計します。

- 向く場面: 必要な操作を `list` / `get` などの小さなツールに限定し、Kiro 以外の MCP クライアントにも同じツールを渡す
- 確認する項目: MCP サーバーの実行場所、IAM、S3 Access Points の NetworkOrigin、VPC endpoint、ツール allowlist、監査
- 閉域網の扱い: MCP サーバーを VPC 内ホストに置けば、サーバーから S3 Access Points／ONTAP 管理面への経路を閉域にできる。Kiro から MCP サーバーへの経路は別に必要
- 制約: MCP サーバーの実装と運用を利用者側が持つ。S3 Access Points 経由では元の ACL が自動継承されない

このリポジトリの[読み取り専用 MCP サーバー](../../../../automation/kiro-fsx-mcp/README.md)は、S3 Access Points の一覧・取得と、Bedrock Knowledge Bases の検索だけを提供します。モデルにバケット名や Knowledge Base ID を渡さず、MCP 設定で固定します。

### ローカルの Knowledge を使う経路

Kiro CLI の `/knowledge` と Kiro Crew の Knowledge Library は、ファイルやフォルダを索引化して検索できます。Bedrock Knowledge Bases とは別の仕組みです。

| 機能 | 索引の作り方 | 保存先と更新 |
|---|---|---|
| Kiro CLI `/knowledge` | Fast は BM25、semantic は all-minilm-l6-v2。明示的に `/knowledge add` / `update` | 実行ホストのローカルデータディレクトリ。エージェントごとに分離 |
| Kiro Crew Knowledge Library | ローカルファイル／フォルダを追加。Crew が chunk、entity extraction、embedding を実行 | Gateway ホスト。フォルダは確認後に走査され、追加ファイルを定期的に反映。埋め込みは in-process または Ollama |

Kiro Crew のフォルダ走査は、新規ファイルを追加しただけでは即時に検索できるとは限りません。Kiro CLI も、元のファイルが変わったあとに `/knowledge update` が必要です。

### Bedrock Knowledge Bases を使う経路

Kiro Crew は、既存の Amazon Bedrock Knowledge Base を Knowledge Library に登録し、検索時に live query できます。Kiro IDE／CLI／Web は、Bedrock の `Retrieve` API を呼ぶ MCP ツールを用意して同じ検索を利用します。

**Knowledge Base への検索と、FSx for ONTAP からの取り込みは別の経路です。**

```text
FSx for ONTAP → S3 Access Points → Knowledge Base が同期・索引化
Kiro Crew / MCP ツール → Knowledge Base を検索
```

![上段は FSx for ONTAP から S3 Access Points、Amazon Bedrock Knowledge Bases、Amazon S3 のベクトルストアへの同期。下段は Kiro Crew から MCP サーバー経由で Amazon Bedrock Knowledge Bases を検索する経路と、Kiro CLI からローカル索引を作ってマウント済みフォルダを読む経路。](../../../_assets/images/kiro-rag-sync-and-query.svg)

*図 2: 取り込みと検索を分けた RAG の接続経路。*（[ダークテーマ版](../../../_assets/images/kiro-rag-sync-and-query-dark.svg)、[English](../../../_assets/images/kiro-rag-sync-and-query-en.svg)）

| 経路 | 図の要素 | 確認する条件 |
|---|---|---|
| 取り込み | FSx for ONTAP → S3 Access Points → Knowledge Bases → ベクトルストア | Knowledge Base の種類、NetworkOrigin、同期ジョブ、派生データの権限と保持 |
| Kiro Crew からの検索 | Kiro Crew → MCP サーバー → Knowledge Bases → ベクトルストア | 既存 Knowledge Base の live retrieval。元ファイルの更新は同期後に反映 |
| ローカル Knowledge | Kiro CLI／Kiro IDE → ローカル索引 → マウント済みフォルダ | 索引の保存先、更新、ファイル ACL の扱い |

- Kiro Crew の `Live` は、FSx for ONTAP 上のファイル更新をその場で読む意味ではない
- 公式の FSx for ONTAP RAG チュートリアルは、S3 Access Points の **Internet network origin** を前提にしている
- 2026-12-04 の `us-east-1` での 1 回の検証では、従来の `VECTOR` + S3 Vectors は S3 Access Points から取り込めた。Managed Knowledge Base の S3 コネクタは失敗し、通常のバケットを使う対照は成功した。詳細は[既存の検証記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)を参照
- 取り込んだ本文、チャンク、埋め込み、ベクトル索引の所在・権限・保持・削除を設計する

---

## 検証結果と対象外の範囲

2026-12-19 に、macOS 上の Kiro IDE 1.7.25、Kiro CLI 3.13.0、Kiro Crew 0.14.3、boto3 1.42.97 を使って確認しました。Kiro IDE では workspace の MCP 設定を一時的に追加し、接続ログを確認したうえで `s3ap_list_objects`、`s3ap_get_object_text`、`bedrock_kb_retrieve` を呼びました。確認後に設定を元へ戻しています。Kiro CLI と Kiro Crew でも同じ MCP サーバーを呼びました。

| 確認 | 結果 | 範囲 |
|---|---|---|
| Kiro IDE から S3 Access Points の一覧・取得 | 78 バイトの検証用オブジェクトを取得し、本文一致。MCP ログに `mcp.connect.ok` と `mcp.listTools.ok` | Kiro IDE 1.7.25、workspace MCP 設定を一時追加。確認後に設定を復元 |
| Kiro CLI から S3 Access Points の一覧・取得 | 検証用 prefix に置いた 74 バイトのオブジェクトを取得。`truncated: false`、本文一致 | `ap-northeast-1`、Internet network origin、既存の UNIX root の S3 Access Points。閉域経路の確認ではない |
| Kiro CLI から Bedrock Knowledge Bases の検索 | 既知の語句で本文と source URI を取得。スコア 0.8427544236 | `us-east-1` の既存 Knowledge Base。`bedrock_kb_retrieve` を MCP ツールとして実行 |
| Kiro Crew から S3 Access Points の一覧・取得 | Kiro CLI と同じ 74 バイトのオブジェクトを取得し、本文一致 | Kiro Crew 0.14.3、隔離した `KIROCREW_HOME`、read-only custom agent |
| Kiro Crew Knowledge の Bedrock Knowledge Base source | `local_knowledge_search` が本文と source URI を返した。ソースは `bedrock_kb` の Live として表示 | Kiro Crew 0.14.3、`us-east-1` の既存 Knowledge Base。同期の確認ではない |
| VPC 起点の S3 Access Points への AWS SDK アクセス | VPC 内の Windows ホストから `ListObjectsV2` と `GetObject` が成功。7 バイトの SHA-256 が Internet 起点の対照と一致 | `ap-northeast-1`、一時的な VPC 起点 access point と S3 Gateway endpoint、一時的な IAM ポリシー。Kiro クライアントを VPC 内で動かした確認ではない |
| Kiro Web cloud session から S3 Access Points の一覧・取得 | IAM ロールで 91 バイトのオブジェクトを一覧・取得し、本文一致 | 2026-12-19、マネージド cloud sandbox、Internet 起点の S3 Access Points。VPC connection ではない |
| Kiro Web cloud session から Bedrock Knowledge Bases の検索 | `Retrieve` が本文を返した | `us-east-1` の既存 Knowledge Base。同期の確認ではない |
| Kiro API の PrivateLink | インターネット出口のない VPC 内の EC2 で、Private DNS 名が VPC 内 IP に解決。Kiro CLI V2 が `kiro-privatelink-ok` を返した | `us-east-1`、Kiro API 用 interface endpoint、Kiro CLI 3.13.0 の V2 agent engine。FSx for ONTAP のデータ操作と `ap-northeast-1` は対象外 |
| Remote SSH ホストで Kiro CLI と NFS を使ったファイル読み取り | プライベートサブネットの Linux ホストで `/vol1` を NFSv4.1 マウントし、Kiro CLI V2 の `fs_read` が 31 バイトの本文を一致して返した | Kiro IDE の Remote SSH 画面操作ではない。Kiro CLI 3.13.0 の V2 agent engine、同一 VPC の FSx for ONTAP。SMB と書き込みは対象外 |
| 参照実装の単体テスト | 7 件成功。alias と Knowledge Base ID をモデル引数で変えられないこと、取得上限を確認 | AWS への書き込みなし |

Kiro Crew は検証後に Gateway を停止し、隔離したデータディレクトリと検証用 agent を削除しました。Kiro Web は検証後に IAM ロールの設定と一時ロールを削除し、Network access を `Repository access only` に戻しました。一時的な VPC 起点の S3 Access Points、IAM ポリシー、PrivateLink 検証 VPC、S3 バケット、API キーも削除しています。Remote SSH 検証に使った既存の一時 Linux ホストには、検証用の鍵、Kiro CLI、API キー、swap、NFS マウントを残していません。

Kiro Mobile のアプリ操作、Kiro IDE の Remote SSH 画面操作、cloud sessions の VPC connection、Bedrock Knowledge Bases の VPC 起点 S3 Access Points からの取り込みは実行していません。Remote SSH では SSH／SSM ProxyCommand と SSH 先の Kiro CLI を確認し、Kiro Web ではマネージド cloud sandbox の IAM ロールを確認しています。これらの結果を、別の接続方式の成立として扱いません。既存のプロトコル・AWS サービスの測定記録は、[確認済みの所在マップ](../../reference/verification-evidence-locator.md)から辿れます。未実行項目の実行条件と記録項目は、[Issue #531](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/531) と [Issue #532](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/532) に記録しています。

---

## 選定時の注意点

| 選択肢 | 制約 |
|---|---|
| ファイルマウント | 実行ホストからデータ LIF への経路が必要。Kiro Web／Mobile の cloud sandbox では VPC connection とファイルマウントを分けて評価する |
| MCP | サーバーの実装、認証情報の管理、ツール供給元の信頼、プロンプトインジェクション対策が必要 |
| ローカル Knowledge | 索引の鮮度を利用者が管理する。ファイルの ACL が索引や回答へ自動継承されるわけではない |
| Bedrock Knowledge Bases | データソースの種類と NetworkOrigin を確認する。派生する索引と埋め込みを管理する |
| Kiro API の PrivateLink | VPC 内の資源から Kiro API への方向。Kiro cloud sandbox から利用者の VPC への経路とは別 |

---

## 関連ドキュメント

- [Kiro シリーズのプライベートネットワーク設計](private-networking.md) — 5 つの通信経路と確認手順
- [1 つの FSx for ONTAP ボリュームを Kiro シリーズと AI サービスで共有する設計](shared-volume.md) — 個人の Kiro と Shared Kiro Crew を同じ正本にする構成と利点
- [Kiro シリーズの対応状況](current-status.md) — 変動する版、提供状態、リージョンを確認日付きで管理
- [AI エージェントのデータアクセス経路を決める](../../reference/decision-trees/ai-agent-service-data-access.md) — Kiro 以外の AI サービスも含む選定ツリー
- [Bedrock Knowledge Bases のデータソースに FSx for ONTAP を使う](../bedrock-knowledge-base/README.md) — RAG の取り込み経路
- [読み取り専用 MCP サーバー](../../../../automation/kiro-fsx-mcp/README.md) — 設定と検証用の実装
- [Kiro 公式: MCP](https://kiro.dev/docs/mcp/) — サーフェス別の対応
- [Kiro 公式: Powers](https://kiro.dev/docs/powers.md) — MCP サーバー、Skills、配布と有効化
- [Kiro 公式: cloud sessions](https://kiro.dev/docs/cloud-sessions.md) — 実行場所と設定の適用範囲
- [Kiro 公式: Kiro Crew Knowledge](https://kiro.dev/docs/crew/features/knowledge/) — ローカル Knowledge と Bedrock Knowledge Base source

---

[🏠 リポジトリトップ](../../../../README.md) | [AI エージェントのジャンル](../README.md)
