---
title: Amplify Gen3 は Gen2 と土台が違うため、Gen2 のファイルポータルは差し替えではなく再設計の対象になる
lifecycle: [design, migrate]
domains: [client-access, data-utilization]
evidence: documented
source: https://aws.amazon.com/blogs/aws/aws-builds-new-paths-from-idea-to-app-for-developers/
lang: ja
---
# Amplify Gen3 とファイルポータルの接点

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

---

## 結論

**Amplify Gen3 の公開情報を読む限り、Gen2 で作ったファイルポータルは設定の変更では移れず、バックエンドの作り直しになります。** Gen2 は Amazon Cognito、AWS AppSync、Amazon DynamoDB、CDK を土台にします。Gen3 は PostgreSQL、Better Auth、PostgREST を土台にし、公開された説明に AppSync も Cognito も出てきません。Gen2 から Gen3 への移行手順は、2026-12-01 時点で見つけられませんでした。

| 判断に要る点 | 状況 |
|---|---|
| Gen3 は新規アプリの出発点として使えるか | 使える。2026-11-30 に公開され、無料の Basic プランがある |
| 既存の Gen2 アプリを Gen3 へ移す公式手順 | 見つけられていない。公開情報では、既存 Gen2 アプリの扱いに触れていない |
| Gen2 のサポート終了時期 | 見つけられていない |
| FSx for ONTAP S3 Access Points や VPC 内の ONTAP REST API への到達 | 公式の説明は「組織の AWS 上のインフラへ安全につなげる」まで。仕組みは読めていない |
| Gen2 を続ける判断 | 現時点で止める理由は公開情報にない。再設計の費用と比べて決める |

**この文書は公開情報の整理で、Gen3 を動かして確認した結果は含みません。** ポータル側の記述は、`FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` の現行コードを読んだ範囲のもので、実行して確かめたものではありません。

---

## 区分と調査範囲

| 項目 | 内容 |
|---|---|
| 区分 | `documented`。Gen3 の記述は AWS の公開文書と発表記事からの要約。ポータル側の依存は、`FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` の `solutions/amplify-portal` を 2026-12-01 に読んだ結果 |
| 読んだ Gen3 の資料 | [AWS ニュースブログの発表記事](https://aws.amazon.com/blogs/aws/aws-builds-new-paths-from-idea-to-app-for-developers/)、[Amazon の製品解説](https://www.aboutamazon.com/news/aws/what-is-aws-amplify)、[サービス認可リファレンス](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amplifygen3.html)、第三者の報道 1 本 |
| 読んでいない資料 | Gen3 のユーザーガイド本体（取得した結果が空だった）、API リファレンス |
| ポータル側で読んでいない範囲 | フロントエンド（`src/`）、`package.json`、`backend.ts` の末尾約 1,000 行、各 Lambda ハンドラーの中身 |
| 日付の基準 | 発表日は 2026-11-30（AWS の発表ページの掲載日）。調査日は 2026-12-01 |

---

## Gen3 の公開情報

### 構成

- 発表記事によると、バックエンドは PostgreSQL、Better Auth、PostgREST を使い、サーバーレスです。インスタンスサイズを選ぶ必要がなく、通信がないときは停止し、次のリクエストで数秒かけて起動します。
- `aws amplifygen3 deploy` でデプロイし、`aws amplifygen3 local init --type fullstack` でデータベースと認証を初期化し、`aws amplifygen3 local run` でローカル実行します。
- 環境ごとに別のデータベースを持ちます。最初から preview と production の 2 環境があり、1 手順でロールバックできます。
- 発表記事は 15 以上、Amazon の製品解説は 18 のフレームワークを自動認識するとしています。数字は資料間で食い違うため、どちらも転記にとどめます。

### 認可の単位

サービス認可リファレンスのプレフィックスは `amplifygen3` で、Gen2 の `amplify` とは別です。リソース型は 8 つです。

| リソース型 | 読み取れること |
|---|---|
| App、Environment、Branch、Alias、Deployment、DomainAssociation | アプリ、環境、ブランチ、別名、デプロイ、独自ドメインの単位で IAM を書く |
| NetworkConnector | ネットワーク接続の資源。VPC 内の資源につなぐ部品とみられるが、動作の説明は読めていない |
| IntegrationConfiguration | 連携設定の資源。内容の説明は読めていない |

アクションには、`Connect`（REST インターフェースまたは Postgres リレー経由でバックエンドへ接続）、WebACL の関連付け、段階的ロールアウトの取り消し、フォーク元の PR のデプロイ承認があります。

### 料金

発表記事は、Basic プランが月 0 ドルで期限なし、定額プランは月 20 ドルからで、超過分を使う場合は上限額を自分で決めると書いています。プランごとの含有量は、この文書では AWS の資料で確認していないため書きません。

---

## ポータルが Gen2 に依存している箇所

下の表は、ポータルの現行コードが Gen2 のどの機構を使うか（左）と、Gen3 の公開情報で対応する記述があるか（右）の対応です。

| ポータルの機構（Gen2） | Gen3 の公開情報での対応 |
|---|---|
| Cognito のユーザープールと 7 つのグループ（ロール 5 つ、スコープ 2 つ）、メールと TOTP によるサインイン | Better Auth が認証を担う。グループによる認可、TOTP、SAML / OIDC の外部 IdP に対応するかは読めていない |
| 外部 IdP のグループを、Pre Token Generation トリガーで Cognito グループへ写す方式 | 対応する仕組みは読めていない |
| AppSync のカスタム JS リゾルバー 26 本（多くは Lambda を呼ぶ汎用ディスパッチ。2 本は Step Functions を HTTP で呼ぶ） | AppSync の記述なし。API の入口は PostgREST になる |
| Amplify が管理する 6 モデルと、CDK で足した DynamoDB テーブル 7 つ | データは PostgreSQL。DynamoDB の記述なし |
| CDK で足す Lambda（Python 3.13、arm64）、Step Functions、EventBridge、CloudWatch アラーム、関数ごとの IAM ロール | Gen2 の CDK 拡張に相当する仕組みは読めていない |
| VPC 内の Lambda から ONTAP REST API を呼ぶ（資格情報は Secrets Manager） | NetworkConnector が候補。動作は読めていない |
| Lambda のロールと、Identity Pool 経由でブラウザが直接呼ぶ権限で、S3 Access Points の ARN を IAM で絞る | Identity Pool に相当する仕組みは読めていない |
| ブランチごとにバックエンドを分ける Amplify Hosting のパイプライン | 環境ごとにデータベースを分ける点は近い。ブランチとの対応は読めていない |

Gen3 の説明は、データベースと認証を中心にした新規アプリの簡便さに向けられています。ポータルのように、AWS の他のサービス（S3 Access Points、Step Functions、Textract、Athena）を多く呼ぶ構成が、Gen3 の上でどう書けるかは、公開情報からは判断できません。

---

## 公開情報で確認できていない点

| 点 | 確認の手がかり |
|---|---|
| 既存の Gen2 アプリの扱い（継続、移行手順、終了時期） | AWS からの案内、Amplify のドキュメントの更新 |
| 外部 IdP、グループ、MFA の対応 | Gen3 のユーザーガイド |
| NetworkConnector で、VPC 内の ONTAP の管理エンドポイントと S3 Access Points に届くか | Gen3 のユーザーガイド、小さな試作 |
| サーバーレス PostgreSQL の起動遅延（数秒）を、ポータルの操作が許容できるか | 試作での測定 |
| 企業向けプラン（規制対応のコンプライアンス）の提供時期 | 発表記事は「近日提供」としているが、日付は示されていない |

---

## 継続か移行かの選び方

| 選択肢 | 向く状況 | 制約 |
|---|---|---|
| Gen2 を続ける | 稼働中のポータルがあり、AppSync、Cognito、CDK の拡張に依存している | Gen2 の今後の扱いが未公表。機能の追加は Gen3 に集まる可能性がある |
| Gen3 で新しく作る | データベースと認証が中心の新規アプリで、早く公開したい | ポータルのように AWS の他のサービスを広く呼ぶ構成は、公開情報だけでは書けるか判断できない |
| Gen3 を試作して判断する | 外部 IdP、VPC 内の ONTAP、S3 Access Points への到達が要件にある | 試作の費用が要る。結果は 1 つの環境のものになる |

どの選択肢も、ポータルが使う認可（グループ、スコープ、S3 Access Points の二層認可）を、移行先で同じ強さで再現できることが前提です。この確認が取れるまでは、既存のポータルの設計判断を変える根拠はありません。

---

## 次に確認すること

1. Gen3 のユーザーガイドを全文読み、上の「確認できていない点」を更新する。
2. 外部 IdP、NetworkConnector、Lambda 相当の拡張について、小さな試作で到達可否を確認する。試作は使い捨てのアカウントで行い、削除できない機能は使わない。
3. 既存 Gen2 アプリの扱いが AWS から示されたら、この文書の結論の表を直す。

`FSx-for-ONTAP-Observability-integrations` の `integrations/amplify-portal` は、このポータルを「Gen2 のファイルポータル」として参照しています。結論が変わった場合は、その記述も見直す対象です。
