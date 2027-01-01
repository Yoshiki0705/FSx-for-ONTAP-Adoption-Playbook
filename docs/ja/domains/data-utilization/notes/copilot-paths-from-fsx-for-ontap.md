---
title: FSx for ONTAP の文書を Copilot 向けの検索に使う AWS 側の構成は東京で動く — Knowledge Bases は ONTAP の権限を見ないので、利用者ごとの絞り込みは Gateway の前処理で持つ
lifecycle: [design, build]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-24
region: ap-northeast-1
lang: ja
---

# FSx for ONTAP の文書を、Microsoft Copilot から使える形で AWS 側に用意できるか？

<!-- spoke-checked: copilot -->

<!-- spoke-checked: aws-service -->

AWS 側は用意できます。Amazon Bedrock Knowledge Bases（従来型）が S3 Access Points を通して文書を取り込み、Amazon Bedrock AgentCore の Gateway が利用者のグループで結果を絞りました。Copilot Studio から呼ぶ部分は、このノートでは実行していません。他のリポジトリの記録との関係は、[検証結果の所在の索引](../../../reference/verification-evidence-locator.md)にあります。姉妹リポジトリの検索（2026-12-24 と 2027-01-01）では、Copilot から FSx for ONTAP を読んだ実測は見つからず、関連するのは[判断表](../../../reference/decision-trees/ai-agent-service-data-access.md)の 1 行だけでした。

## このノートで学べること

- S3 Access Points を Knowledge Bases のデータソースにしたときの、取り込み、出典、更新、削除の反映
- Knowledge Bases が ONTAP のファイル権限を見ないこと、メタデータの絞り込みで所属ごとに結果を分けられること
- Amazon Bedrock の Managed Knowledge Base の S3 コネクタが、東京でもアクセスポイントのエイリアスを拒否すること
- AgentCore の Gateway（JWT の検証）と前処理（インターセプター）で、利用者のグループを Lambda の絞り込みに渡せること
- Microsoft 側の入口 4 つの、公式ドキュメント上の違い

## このノートが答えないこと

- Copilot Studio、Microsoft 365 Copilot、Fabric、Foundry を実際に動かした結果。Microsoft 側は公式ドキュメントの記述だけです
- Microsoft Entra ID のトークンを Gateway の検証に使えるか。測ったのは Amazon Cognito のトークンだけです
- 大量の文書での取り込み時間と費用。サンプルは 3 本の短い文書です
- NTFS の ACL を所属の表現に変換する方法。メタデータは、文書ごとに手で付けた値です

## 前提レベル

advanced

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)

---

### 結論

- **文書は S3 Access Points のまま取り込めました。** 3 本の文書の取り込みは失敗 0 件、約 10 秒で、回答の出典にアクセスポイントのエイリアスのパスが付きました
- **Knowledge Bases は ONTAP の権限を見ません。** 絞り込みなしの検索では、財務部門だけの文書も返りました。文書ごとのメタデータ `access=all-staff` で絞ると、消えました
- **更新と削除は、同期を実行するまで反映されません。** 書き換えた文書は Sync の前は旧値で、Sync の後に新値になりました（3 本で約 25 秒以内）。削除も同じです
- **Managed Knowledge Base の S3 コネクタは、東京でも拒否しました。** 2026-12-04 の `us-east-1` の記録と同じ結果です。従来型の Knowledge Bases とは別の機能です
- **利用者のグループは、Gateway の前処理で Lambda に渡せました。** 一般の社員のトークンで、引数に財務のグループを足しても、財務の文書は返りませんでした

> **Evidence**: この節の内容は、`ap-northeast-1` で 2026-12-24（UTC 05:47 から 06:35）に実行した結果と、公式ドキュメントの記載に基づきます。各項目は 1 回の実行です。

---

### 背景

Microsoft Copilot 側の入口は 4 つあります。公式ドキュメントの記述の比較です。実行した結果ではありません（2026-12-24 と 2027-01-01 に閲覧）。

| 入口 | FSx for ONTAP 側 | 認可 | 更新の反映 |
|---|---|---|---|
| Copilot Studio の MCP ツール | AWS 側の MCP サーバ（このノートの構成）が S3 Access Points を読む | OAuth 2.0 のトークンを、MCP サーバが判定する | MCP サーバの実装で決まる |
| Microsoft 365 Copilot の federated connectors（MCP 利用） | 同じく MCP サーバ | 利用者の権限。Entra の SSO か OAuth 2.0。利用者ごとに Microsoft 365 Copilot アドオンが要る | 都度読むので索引の更新待ちはない |
| Microsoft 365 Copilot の File Share コネクタ | SMB の共有（Windows ファイル共有として） | Share ACL か NTFS ACL。ユーザーとグループは AD の管理下 | フルクロールだけ |
| OneLake のショートカットと Foundry IQ | S3 互換のショートカット。認証はアクセスキーとシークレットだけ | ショートカット由来の内容は、権限を考慮した検索から除外される（プレビュー） | インデクサーの実行の時点 |

この構成は、1 行目と 2 行目の入口が共通して使う、AWS 側の MCP サーバにあたります。

---

### 詳細

#### 取り込みと出典

S3 Access Points（ネットワーク起点は Internet、UNIX の `root`）を、従来型の Knowledge Bases（S3 Vectors、Titan Text Embeddings v2）の S3 データソースに指定しました。エイリアスをバケット名として受け付けます。RetrieveAndGenerate の回答には、出典として、元のパスが 1 件付きました。更新後の文書に期限の記載がないときは、回答も「記載がない」と答えました。

#### 権限の扱い

絞り込みなしの Retrieve は、財務部門だけの質問に、財務の文書を先頭で返しました。Knowledge Bases は、ボリュームの UNIX や NTFS の権限を読みません。`access` というメタデータを文書ごとに付け、検索に `access=all-staff` の条件を付けたときだけ、財務の文書が消えました。

#### Managed Knowledge Base の S3 コネクタ

アクセスポイントのエイリアスを向けたデータソースは、作成の直後に `FAILED` になりました。理由は、ロールが `s3://<エイリアス>/` へのアクセスを拒否されたというものでした。ロールにはアクセスポイントの ARN の許可があります。2 回目はバケットの ARN の許可も足しましたが、結果は同じでした。

#### Gateway での利用者ごとの絞り込み

構成は、Amazon Cognito（ユーザープールとグループ `all-staff`、`finance`）、AgentCore の Gateway（`CUSTOM_JWT`）、REQUEST インターセプター、Lambda のツールです。インターセプターが、検証済みのトークンからグループを読み、ツールの引数 `groups` を置き換えます。Lambda は、そのグループから許可する `access` の値を決めて、Knowledge Bases を検索します。

| 呼び出し | 結果 |
|---|---|
| `all-staff` の利用者が、財務の質問をする | `all-staff` の文書だけが返る |
| 同じ利用者が、引数に `groups=[finance]` を足す | 同じ結果。インターセプターが置換する |
| `all-staff` と `finance` の利用者が、財務の質問をする | 財務の文書が返る |
| トークンなし | HTTP 401 |

この結果は、Gateway が IAM の呼び出し元から利用者を判断しないことと合っています。Managed Knowledge Base 用のコネクタは、呼び出し側が `userContext` を渡す設計で、この構成では使っていません。

#### 検証環境

| 項目 | 値 |
|---|---|
| リージョン | ap-northeast-1 |
| ファイルシステム | 既存の検証用ファイルシステムの UNIX の SVM に、1 GiB のボリュームを新規に作成 |
| アクセスポイント | `NetworkOrigin` は Internet、UNIX ユーザーは `root` |
| Knowledge Bases | 従来型、S3 Vectors、Titan Text Embeddings v2。推論プロファイルは `jp.amazon.nova-2-lite-v1:0` |
| データ | 架空の文書 3 本（全員向け 2 本、財務のみ 1 本）と、メタデータのファイル |
| 検査の実行日 | 2026-12-24（UTC 05:47 から 06:35）。日本時間 2026-12-24 |
| 環境 | `examples/copilot/` の 2 つのテンプレート（`template.yaml`、`gateway-template.yaml`）。[環境の README](../../../../../examples/copilot/README.md) |

> **注意**: 上記はこの構成での実測です。各項目は 1 回の実行で、他のリージョン、大量の文書、Entra のトークンでの挙動を示しません。

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| Knowledge Bases とアクセスポイントの手順、Internet 起点、1 文書 50 MB | [Build a RAG application using Amazon Bedrock Knowledge Bases](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html) |
| Gateway の認証の種類、`WWW-Authenticate` の案内 | [Set up inbound authorization for your gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-inbound-auth.html) |
| Gateway のインターセプター | [Using interceptors with Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-interceptors.html) |
| Copilot Studio の MCP 接続と認証 | [Connect your agent to an existing MCP server](https://learn.microsoft.com/en-us/microsoft-copilot-studio/mcp-add-existing-server-to-agent) |
| federated connectors | [Federated connectors overview](https://learn.microsoft.com/en-us/microsoft-365/copilot/connectors/federated-connectors-overview) |
| File Share コネクタ | [File Share connector](https://learn.microsoft.com/en-us/microsoft-365/copilot/connectors/fileshare-connector) |
| OneLake の権限とショートカット | [Preserve OneLake permissions](https://learn.microsoft.com/en-us/azure/search/search-indexer-onelake-permissions)、[S3 compatible shortcut](https://learn.microsoft.com/en-us/fabric/onelake/create-s3-compatible-shortcut) |

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| Knowledge Bases は、ONTAP のファイル権限で検索結果を絞る | 絞りません。メタデータの条件を、呼び出し側が付けます |
| 文書を書き換えれば、検索結果もすぐ変わる | 同期を実行するまで、旧値が返ります |
| Managed Knowledge Base でも、アクセスポイントのエイリアスを S3 コネクタに渡せる | 東京でも拒否されました。従来型の Knowledge Bases は受け付けます |
| Gateway に渡したグループの引数は、呼び出し側を信頼してよい | 呼び出し側が足した値は、インターセプターが置換します。トークンの値だけが使われます |
| Copilot Studio から、この構成が動くと確認できた | このノートは Copilot Studio を実行していません |

---

### 関連ドキュメント

- [Domain — データ活用](../README.md) — このモジュールのハブ
- [VPC 外のエージェントからデータへ届く経路](agent-access-routes-after-reinvent-2026.md) — Managed Knowledge Base の S3 コネクタの拒否と、Glue テーブルの経路
- [AWS Context への経路](aws-context-paths-from-fsx-for-ontap.md) — Managed Knowledge Base と ACL の扱い
- [FSx for ONTAP S3 AP は「S3 として使える」わけではない](s3-access-point-constraints.md) — 非対応の S3 機能
- [S3 Access Point は全リクエストを 1 つの ID で認可する](reaching-data-without-copies.md) — ファイル ACL が引き継がれない理由
- [Copilot 連携の AWS 側の検証環境](../../../../../examples/copilot/README.md) — このノートの結果を再現するテンプレートとスクリプト
- [検証結果の所在の索引](../../../reference/verification-evidence-locator.md)
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)

## 自環境での確認手順

環境の作成と撤去は、[`examples/copilot/`](../../../../../examples/copilot/README.md) のスクリプトで行います。作成には、既存のファイルシステムにボリュームを足す操作と、Knowledge Bases、Gateway が含まれ、撤去まで課金されます。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `./deploy.sh --region ap-northeast-1 --svm-id svm-...` でプランを見る | 作られるリソース |
| 2 | 同じコマンドに `--apply` を付けて作る | 取り込みが 3 本とも成功すること |
| 3 | `./verify.sh --region ap-northeast-1` を実行する | 出典、絞り込みなしと絞り込みありの差、更新と削除の反映 |
| 4 | `./verify-gateway.sh --region ap-northeast-1` を実行する | 利用者ごとの結果、引数の置換、トークンなしの 401 |
| 5 | `./teardown.sh --region ap-northeast-1 --apply --i-understand-this-deletes` で撤去する | 残りが 0 件であること |

### 期待結果

```text
取り込み: 3 本とも成功、失敗 0 件
絞り込みなし: 財務のみの文書も返る。access=all-staff で絞ると返らない
更新と削除: Sync の前は旧い結果、Sync の後に新しい結果
Gateway: all-staff の利用者は all-staff の文書のみ、引数に groups を足しても同じ。finance を含む利用者は財務の文書も返る。トークンなしは 401
```

このノートの記述は、2026-12-24 時点の結果です。

## Read next

[VPC 外のエージェントからデータへ届く経路](agent-access-routes-after-reinvent-2026.md)
