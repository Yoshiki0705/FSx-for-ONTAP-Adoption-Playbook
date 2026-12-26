---
title: FSx for ONTAP の文書は custom connector で AWS Context に入れられる — ACL に使うのは利用者のメールアドレスで、ONTAP のファイル ACL は読まれない
lifecycle: [design, build]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-23
region: us-east-1
lang: ja
---

# FSx for ONTAP の文書を、コピーせずに AWS Context へ入れられるか？

入れられます。custom connector で、文書と ACL を自分で送ります。ただし ACL に使われるのは利用者のメールアドレスで、ONTAP のファイル ACL は読まれません。

## このノートで学べること

- 文書を汎用バケットへコピーせずに、AWS Context へ入れる経路（custom connector）と、その取り込みを自分で持つ範囲
- ACL の識別子がメールアドレスであること、IAM ロールの呼び出しでは 0 件になること
- Glue テーブルの経路と S3 コネクタの結果を、別の環境で再確認した結果
- S3 Annotations がアクセスポイントに書けないことと、リージョンの制約

## このノートが答えないこと

- IAM Identity Center、SAML、OIDC のユーザー ID が、ACL ありのナレッジベースへ渡る仕組み（このノートの検査は IAM ロールの呼び出しだけです）
- 東京リージョン（ap-northeast-1）での動作。AWS Context が提供されているのは 3 リージョンだけです
- 大量のデータでの取り込み時間と費用。サンプルは 12 行の CSV と 3 本の短い文書です
- NTFS や POSIX のファイル ACL を、メールアドレスの ACL へ変換する方法
- Lake Formation と S3 Access Grants による利用者単位の認可。[VPC 外のエージェントからデータへ届く経路](agent-access-routes-after-reinvent-2026.md)が扱っています

## 前提レベル

advanced

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)

---

### 結論

- **文書は custom connector で入ります。** ボリュームから読んだ文書と ACL を `IngestKnowledgeBaseDocuments` で送ると、AWS Context の問い合わせが「45 日」と答え、引用が付きました。同期の仕組みは自分で持ちます
- **ACL の識別子は、利用者が渡すメールアドレスです。** ONTAP のファイル ACL は、AWS Context にもナレッジベースにも読まれません。ACL ありの文書は、ユーザーを指定しない検索と、IAM ロールからの AWS Context の問い合わせで 0 件でした
- **S3 コネクタにアクセスポイントのエイリアスは渡せません。** [既存の検証](agent-access-routes-after-reinvent-2026.md)と同じ結果を、権限を与えた構成で再確認しました
- **S3 Annotations はアクセスポイントに書けません。** 汎用バケットには書けます
- **AWS Context を作れるリージョンは 3 つで、データソースは同じリージョンに置く必要があります**

> **Evidence**: この節の内容は、`us-east-1` で 2026-12-22〜23（UTC）に実行した結果と、AWS の公式ドキュメントの記載に基づきます。
> 各節に、どちらに基づくかを書きました。**測ったのは 1 構成・各 1 回です。** 結果を再現する手順は、
> このノートの末尾の確認手順の節にあります。

---

### 背景

AWS Context は、データ間の関係を知識グラフにして、AI エージェントが検索とクエリに使えるようにするサービスです。2026-12-01 に一般提供が始まりました（[AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-context-is-now-generally-available/)）。FSx for ONTAP のデータが入る経路は、2 つあります。

| 種類 | 入口 | FSx for ONTAP からの経路 |
|---|---|---|
| 構造化データ | AWS Glue Data Catalog の接続 | S3 Access Point を場所にした Glue テーブル |
| 文書 | Amazon Bedrock Managed Knowledge Base の接続 | custom connector で送る。または汎用バケットへコピーして S3 コネクタを使う |

FSx for ONTAP を直接のデータソースとする記載は、公式ドキュメントにありません。文書をナレッジベースへ入れる 2 つの方法のうち、このノートが測ったのは custom connector です。

---

### 詳細

#### custom connector で送る文書の取り込み

custom connector は、コネクタを持たないソースの文書を、取り込み時に自分で渡す形です（[Custom](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-custom.html)）。AWS Context のユーザーガイドも、コネクタのないソースはこの経路で文書と ACL をナレッジベースへ送る、と案内しています（[Other sources through the custom connector](https://docs.aws.amazon.com/context/latest/userguide/unstructured-custom.html)）。FSx for ONTAP のボリュームでは、文書を S3 Access Point の `GetObject`（または NFS、SMB）で読み出し、`IngestKnowledgeBaseDocuments` で文書と ACL を送ります。

| 経路 | 結果 |
|---|---|
| custom connector（ACL なし） | 「返品は何日以内か」の質問に、「45 日」と答え、引用が付いた。文書の取り込みから、最初の質問への回答まで約 2.5 分 |
| S3 コネクタ（汎用バケット）。対照 | 同じ質問に、「45 日」と答え、引用が 2 件付いた |

**同期の仕組みはありません。** ボリューム側で文書を変更しても、自分で再送するまでナレッジベースに反映されません。ONTAP の変更を検知して再送する処理（FPolicy は S3 Access Points 経由の書き込みを検知しません。[FPolicy が適合するかは、データをどう読むかではなく、どう書くかで決まる](fpolicy-fits-by-how-writes-land.md)）は、自分で用意します。

文書を AWS Context へ送る順序にも注意が要ります。ナレッジベースは、接続を結んだ後の同期で内容を AWS Context へ送ります（[Connect a managed knowledge base](https://docs.aws.amazon.com/context/latest/userguide/unstructured-connect-kb.html)）。この検査は、接続とエージェントコンテキストを作ってから文書を取り込みました。**接続の前に取り込んだ文書が、後から送られるかは測っていません。**

#### ACL の識別子はメールアドレスで、ファイル ACL は対象外

ACL ありの custom connector で、同じ文書を取り込み、ナレッジベースを直接検索しました。

| 検索 | 結果 |
|---|---|
| 許可したユーザー（`alice@example.com`、`returns-policy` を ALLOW）を指定 | `returns-policy` が返った |
| 拒否したユーザー（`bob@example.com`、同じ文書を DENY）を指定 | `returns-policy` は返らなかった |
| ユーザーを指定しない | 0 件。公式ドキュメントの記載どおり |
| AWS Context の `AgenticRetrieve`（IAM ロールの呼び出し）。3 文書とも `INDEXED` になってから 10 分待った | 取得は 0 件で、「見つけられなかった」と答えた。ACL なしの同じ内容は、取り込みの数分後に回答した |

**ACL の識別子は、利用者が渡すメールアドレスです。** ONTAP のファイルの ACL（NTFS の SID や POSIX の uid）を、AWS Context もナレッジベースも読みません。取り込み時に渡した ACL だけが載り、ONTAP 側で権限を変えても、文書を再送するまで反映されません（公式ドキュメントの記載。S3 コネクタと custom connector は実時間の ACL 確認を持ちません。AWS Context 側の [Other sources through the custom connector](https://docs.aws.amazon.com/context/latest/userguide/unstructured-custom.html) も、送った ACL だけが載り、変更は再送で反映されると書いています）。評価に失敗した場合は、エラーではなく 0 件を返します。ナレッジベースの ACL は、アプリケーションが認証した利用者の ID を前提にした絞り込みで、認可の境界ではない、とも明記されています（[Access Control Lists awareness enablement](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-acl.html)）。

**S3 Access Points の側も、要求を 1 つのファイルシステム ID で認可します。** 元のファイル ACL は、アクセスポイントを通るパイプラインには引き継がれません（[S3 Access Point は全リクエストを 1 つの ID で認可する](reaching-data-without-copies.md)）。ファイルの権限をユーザー単位で守る要件では、メールアドレスと文書の対応表を自分で作って保守することになります。

AWS Context が、サインインしたユーザーのメールアドレスをナレッジベースへ渡す仕組み（IAM Identity Center、SAML、OIDC）は、このノートでは測っていません。

#### 別の環境での再確認

[既存の検証](agent-access-routes-after-reinvent-2026.md)（2026-12-04）と同じ項目を、別のファイルシステムで再確認しました。

| 項目 | 既存の検証 | このノート |
|---|---|---|
| Glue テーブル（場所は S3 Access Point のエイリアス）を `ExecuteSql` で問い合わせ | 合計が一致 | 合計が一致（east 697.50、north 381.00、west 552.00）。汎用バケットの対照も一致 |
| `ExecuteSql` のロール | 呼び出し側の IAM ロール | 接続にデータアクセスロールを指定。アクセスポイントの ARN とオブジェクトに `s3:GetObject`、`s3:ListBucket`、Glue に `glue:GetTable`、`glue:GetPartitions`、`lakeformation:GetDataAccess` を与えた |
| Managed Knowledge Base の S3 コネクタにアクセスポイントのエイリアスを指定 | `FAILED`（権限を広げても同じ） | `FAILED`。ロールの権限なし、アクセスポイントの ARN の権限あり、条件キーを外した権限あり、の 3 回とも同じ理由 |
| IAM Identity Center の旧方式のサインインで `ExecuteSql` | 拒否 | 拒否。汎用バケットの対照でも同じ |

**権限を 1 つずつ外して、必要性を確かめてはいません。**

#### S3 Annotations のアクセスポイントへの書き込み不可

`PutObjectAnnotation` を、S3 Access Point のエイリアスと汎用バケットの両方に実行しました。

| 対象 | 結果 |
|---|---|
| FSx for ONTAP のアクセスポイント | `NotImplemented`（`An access point you provided implies functionality that is not implemented`） |
| 汎用バケット。対照 | 成功 |

互換性表でも、アノテーションの 4 つの API は「Not supported」です（[Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)）。AWS Context は S3 Annotations を入力の 1 つとして取り込みますが、前提としては書かれていません（[機能ページ](https://aws.amazon.com/data/context/features/)）。ボリューム上のファイルに文脈を付ける場合は、Glue Data Catalog のビジネス記述か、custom connector で送る文書のメタデータを使います。

#### リージョンの制約

AWS Context は 2026-12-01 の時点で、US East (N. Virginia)、US West (Oregon)、Europe (Ireland) で提供されています。**クロスリージョンのアクセスは非対応で、データソース、Glue の接続、ナレッジベースは、エージェントコンテキストと同じリージョンに置く必要があります**（[Cross-Region considerations](https://docs.aws.amazon.com/context/latest/userguide/what-is-cross-region.html)）。東京で AWS Context を呼び出すと、使えなかったという結果が [既存の検証](agent-access-routes-after-reinvent-2026.md)にあります。

ap-northeast-1 に FSx for ONTAP があり、その上のデータを使いたい場合は、AWS Context があるリージョンにもう 1 つ FSx for ONTAP を置くか、データをそのリージョンへ複製する構成を検討します。**この 2 つの構成は、測っていません。**

---

### 経路の選び方

| データの形 | 経路 | 向く場面 | 引き受ける制約 |
|---|---|---|---|
| テーブル状のファイル（CSV、Parquet など） | S3 Access Point + Glue Crawler + Glue 接続 | データを動かさずに SQL で問い合わせたい | Glue の auto-discovery の有効化。クローラーの推論したスキーマ。アクセスポイントを読むロールの権限設計 |
| 文書で、ボリューム上で更新される | custom connector で送る | コピーを増やさず、送る内容と ACL を自分で決めたい | 取り込みと再送の仕組みを自作する。ACL のメールアドレスの対応表を保守する |
| 文書で、コピーしてよい | 汎用バケットへコピーし、S3 コネクタを使う | 同期をサービスに任せたい | コピーの権限、保持、削除を別に管理する。ACL は ACL ファイルで渡す |

![構成図。Amazon FSx for NetApp ONTAP のボリュームを Amazon S3 Access Points で公開する。文書は、自分で用意した送信処理がアクセスポイント越しに読み、文書本文と ACL を Amazon Bedrock Managed Knowledge Base へ送り、AWS Context に接続する。表形式のデータは、アクセスポイントを場所にした AWS Glue Data Catalog のテーブルを AWS Context に接続する。S3 コネクタにアクセスポイントのエイリアスを渡すと、データソースは FAILED になる](../../../../_assets/images/aws-context-fsxn-paths.svg)

図の流れは、上の表の 3 行と同じです（[暗い背景の版](../../../../_assets/images/aws-context-fsxn-paths-dark.svg)、[English](../../../../_assets/images/aws-context-fsxn-paths-en.svg)）。

```mermaid
flowchart TD
    A[FSx for ONTAP のデータを<br/>AWS Context で使いたい] --> R{AWS Context のある<br/>リージョンか}
    R -->|いいえ| R2[同じリージョンに FSx for ONTAP を置く<br/>またはデータを複製する]
    R -->|はい| F{データの形}
    F -->|テーブル状| T[S3 Access Point + Glue Crawler<br/>+ Glue 接続]
    F -->|文書| C{コピーしてよいか}
    C -->|はい| B[汎用バケット + S3 コネクタ]
    C -->|いいえ| U[custom connector で送る]
    U --> ACL{ユーザー単位の権限が要るか}
    ACL -->|はい| M[メールアドレスの ACL を<br/>自分で作って保守する]
    ACL -->|いいえ| N[ACL なしで送る]
```

---

### 検証環境

| 項目 | 値 |
|---|---|
| リージョン | us-east-1（US East (N. Virginia)） |
| ファイルシステム | FSx for ONTAP 第 1 世代、`SINGLE_AZ_1`、SSD 1,024 GiB、スループット 128 MBps。バックアップなし |
| ONTAP のバージョン | S3 Access Points の前提である 9.17.1 以降。API から正確な版は取れませんでした |
| アクセスポイント | `NetworkOrigin` は Internet（既定）、UNIX ユーザーは `root` |
| AWS Context | GA（2026-12-01）。AWS CLI 2.44.7 の `aws context` で操作 |
| ナレッジベース | Amazon Bedrock Managed Knowledge Base 3 つ（S3 コネクタ、custom connector の ACL なしと ACL あり）。埋め込みモデルは既定の managed |
| データ | 12 行の CSV と、3 本の短い文書 |
| 検査の実行日 | 2026-12-22（UTC）から 2026-12-23（UTC）。日本時間 2026-12-23 |
| 費用 | FSx for ONTAP は約 0.30 ドル/時間（[環境の README](../../../../../examples/aws-context/README.md#cost)） |

> **注意**: 上記はこの構成での実測です。サービスの一般的な上限や、他のリージョン、
> 大量のデータでの挙動を示すものではありません。各項目は 1 回の実行です。

### コンソールでの確認手順

[検証環境](../../../../../examples/aws-context/README.md) を `deploy.sh` で作ったあと、AWS マネジメントコンソールで次の順に見ると、作られたものと答えの出どころを確かめられます。画面は 2026-12-24（日本時間）に `us-east-1` で撮ったもので、コンソールの表示言語は日本語です。アカウント ID、ARN、リソース ID、アクセスポイントのエイリアス、ユーザー名は、撮影前に置き換えています（`123456789012`、`arn:aws:…`、`XXXXXXXXXX`、`<access-point-alias>`、`<user>`）。

| 手順 | コンソールの場所 | 確かめること |
|---|---|---|
| 1 | AWS Context → 概要 | リージョンが AWS Context の提供リージョン（ここでは US East (N. Virginia)）になっていること |
| 2 | AWS Context → エージェントコンテキスト | `ctxverify-tables`、`ctxverify-docs-s3`、`ctxverify-docs-custom`、`ctxverify-docs-customacl` の 4 つがアクティブであること |
| 3 | AWS Context → 接続 | Glue の接続 2 つと、ナレッジベースの接続 3 つがあること。custom connector の接続は「同期したことがない」と表示されます。文書を同期ではなく `IngestKnowledgeBaseDocuments` で送るためです |
| 4 | 接続 → `ctxverify-glue-fsx` | ソースタイプが Glue Data Catalog で、データベースが `ctxverify_fsx` であること。このデータベースのテーブルの場所が、アクセスポイントのエイリアスです |
| 5 | エージェントコンテキスト → `ctxverify-docs-custom` | エンティティのグラフに、送った 3 文書（`returns-policy`、`shipping-policy`、`escalation-runbook`）と、そこから取り出された関係が表示されること |
| 6 | 同じ画面の「コンテキストとチャット」 | 「未使用の商品は何日以内なら返品できますか？」と聞くと、配達から 45 日以内と答え、ソースに `returns-policy` が付くこと |
| 7 | Amazon Bedrock → ナレッジベース → `ctxverify-kb-s3` → `s3-fsx-alias` | S3 コネクタにアクセスポイントのエイリアスを渡したデータソースが、検証に失敗して同期できないこと |
| 8 | Amazon Bedrock → ナレッジベース → `ctxverify-kb-custom` | custom connector のデータソース `custom-fsx` が利用可能で、データソースタイプがカスタムであること |

手順 7 のデータソースは、`verify.sh` の検査 3 と同じ設定を CLI で作ったものです。検査 3 は確認のあとでこのデータソースを消すので、コンソールで見るには、同じ設定で作り直してから開きます。

手順 1 の画面:

![AWS Context の概要の画面。左のメニューに概要、エージェントコンテキスト、接続、オントロジー、キュレーションポリシーがある](../../../../_assets/images/aws-console-context-1-overview.png)

手順 2 の画面:

![エージェントコンテキストの一覧。ctxverify で始まる 4 つがアクティブ](../../../../_assets/images/aws-console-context-2-agent-contexts.png)

手順 3 の画面:

![接続の一覧。Glue の接続 2 つと、Amazon S3 とカスタムのナレッジベースの接続 3 つ。カスタムの接続は同期したことがないと表示される](../../../../_assets/images/aws-console-context-3-connections.png)

手順 4 の画面:

![Glue の接続の詳細。ソースタイプは Glue Data Catalog、データベースは ctxverify_fsx](../../../../_assets/images/aws-console-context-4-glue-connection.png)

手順 5 の画面:

![エージェントコンテキスト ctxverify-docs-custom のエンティティのグラフ。returns-policy、shipping-policy、escalation-runbook の文書と、取り出されたサービスや役割の関係](../../../../_assets/images/aws-console-context-5-agent-context-detail.png)

手順 6 の画面:

![コンテキストとチャットの画面。未使用の商品の返品期限を聞くと、配達から 45 日以内と答える](../../../../_assets/images/aws-console-context-6-chat-answer.png)

手順 7 の画面:

![Amazon Bedrock のデータソース s3-fsx-alias の画面。検証に失敗し、ナレッジベースのロールがアクセスポイントのエイリアスへのアクセスを拒否されたと表示される](../../../../_assets/images/aws-console-context-7-s3-connector-failed.png)

手順 8 の画面:

![Amazon Bedrock のナレッジベース ctxverify-kb-custom の画面。データソース custom-fsx が利用可能で、タイプはカスタム](../../../../_assets/images/aws-console-context-8-kb-custom-connector.png)

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| AWS Context の一般提供とリージョン、対応するデータソース | [AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-context-is-now-generally-available/)、[AWS Context features](https://aws.amazon.com/data/context/features/) |
| クロスリージョン非対応、同一リージョンの要件 | [Cross-Region considerations](https://docs.aws.amazon.com/context/latest/userguide/what-is-cross-region.html) |
| Glue テーブルの接続、データアクセスロール、`ExecuteSql` | [AWS Glue tables and S3 tables](https://docs.aws.amazon.com/context/latest/userguide/glue-data-catalog-source.html)、[ExecuteSql](https://docs.aws.amazon.com/cli/latest/reference/context/execute-sql.html) |
| 文書はナレッジベース経由、接続の順序 | [Unstructured sources](https://docs.aws.amazon.com/context/latest/userguide/unstructured-sources.html)、[Connect a managed knowledge base](https://docs.aws.amazon.com/context/latest/userguide/unstructured-connect-kb.html) |
| S3 コネクタの前提（同一リージョンの汎用バケット） | [Amazon S3](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-s3.html) |
| custom connector、ACL の渡し方、ACL の識別子と失敗時の挙動 | [Custom](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-custom.html)、[Other sources through the custom connector](https://docs.aws.amazon.com/context/latest/userguide/unstructured-custom.html)、[Document-level access controls](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-custom-acl.html)、[Access Control Lists awareness enablement](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-acl.html)、[ACL-aware retrieval](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-retrieve-acl.html) |
| アノテーション API が非対応 | [Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html) |
| Glue の auto-discovery | [Enabling auto-discovery](https://docs.aws.amazon.com/glue/latest/dg/catalog-auto-discovery.html) |

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| 文書を AWS Context に入れるには、汎用バケットへコピーするしかない | custom connector で、コピーせずに文書と ACL を送れます。取り込みと再送は自分で持ちます |
| ファイルの ACL が AWS Context の検索結果に反映される | 反映されません。ACL は、利用者が渡すメールアドレスです |
| ACL を有効にすれば、ナレッジベースが認可を行う | ナレッジベースは渡された ID で絞り込むだけで、認証も認可もしません |
| ACL ありの文書は、IAM ロールで AWS Context に問い合わせても返る | 返りませんでした。ユーザーを指定しない検索と同じく 0 件です |
| S3 Access Point は S3 バケットとして、ナレッジベースの S3 コネクタに渡せる | 渡せませんでした。権限を与えても `FAILED` でした |
| S3 Annotations でボリューム上のファイルに文脈を付けられる | アクセスポイントには書けません |
| ap-northeast-1 の FSx for ONTAP を、そのまま AWS Context に接続できる | クロスリージョンは非対応で、AWS Context がある 3 リージョンに限られます |

---

### 関連ドキュメント

- [Domain — データ活用](../README.md) — このモジュールのハブ
- [VPC 外のエージェントからデータへ届く経路](agent-access-routes-after-reinvent-2026.md) — Glue テーブルの経路、S3 コネクタの拒否、Lake Formation と S3 Access Grants
- [FSx for ONTAP S3 AP は「S3 として使える」わけではない](s3-access-point-constraints.md) — 非対応の S3 機能
- [S3 Access Point は全リクエストを 1 つの ID で認可する](reaching-data-without-copies.md) — ファイル ACL が引き継がれない理由
- [AWS Context の検証環境](../../../../../examples/aws-context/README.md) — このノートの結果を再現するテンプレートとスクリプト
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)

## 自環境での確認手順

環境の作成と撤去は、[`examples/aws-context/`](../../../../../examples/aws-context/README.md) の 3 本のスクリプトで行います。作成には FSx for ONTAP のファイルシステムが含まれ、削除まで時間課金です。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `./deploy.sh --region us-east-1 --vpc-id ... --subnet-id ...` でプランを見る | 作られるリソースと、アカウント全体の設定を変えること |
| 2 | 同じコマンドに `--apply --enable-glue-auto-discovery` を付けて作る | 構造化の経路と文書の経路が、自分の環境で作れること |
| 3 | `./verify.sh --region us-east-1` を実行する | 5 つの検査の期待と観察が一致するか |
| 4 | 結果の JSON で、検査 3（S3 コネクタ）の理由の文面を読む | 自分の環境でも、エイリアスが拒否されるか |
| 5 | `./teardown.sh ... --apply --i-understand-this-deletes` で撤去する | 残りが 0 件であること |

手順 3 の結果は、`~/.local/state/aws-context-verify/<スタック名>-<リージョン>/results/` に JSON で残ります。

### 期待結果

```text
検査 1: アクセスポイントは NotImplemented、汎用バケットは成功
検査 2: Glue テーブルへの ExecuteSql が、CSV から計算した集計と一致（両方）
検査 3: S3 コネクタのデータソースが FAILED（アクセスポイントのエイリアス）
検査 4: S3 コネクタ（汎用バケット）と custom connector が「45 日」と回答。ACL あり（IAM ロールの呼び出し）は 0 件
検査 5: ACL あり — 許可ユーザーは文書を取得、拒否ユーザーは取得できず、ユーザー指定なしは 0 件
```

検査 3 の結果が環境で違った場合は、AWS のドキュメントの更新を確認してください。このノートの記述は、2026-12-23 時点の結果です。

## Read next

[VPC 外のエージェントからデータへ届く経路](agent-access-routes-after-reinvent-2026.md)
