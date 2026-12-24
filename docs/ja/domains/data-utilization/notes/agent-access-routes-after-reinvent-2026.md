---
title: VPC を持たないエージェントは FSx for ONTAP のデータを S3 Access Points で読め、エージェント ID で絞れる。AWS Context は Glue のテーブル経由でだけ読め、Lake Formation の認可と S3 Access Grants は Access Point を対象にできない
lifecycle: [design]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-04
region: us-east-1
lang: ja
---

# VPC 外のエージェントからデータへ届く経路

## 結論

re:Invent 2026 の期間に、エージェントがデータへ届く経路に関わる告知が 4 つありました。どの告知の本文にも FSx for ONTAP の記載がないので、2026-12-04 に `us-east-1` で 1 回ずつ動かして確かめました。各結果には、成功するはずの対照（通常の S3 バケットなど）を同じ手順で並べています。

| 告知 | FSx for ONTAP で確かめた結果 | 対照の結果 |
|---|---|---|
| 1. S3 Files と EFS を VPC 外のエージェントから直接マウント（2026-11） | **FSx for ONTAP のボリュームを直接マウントする手段はありませんでした。** 代わりに、VPC 設定なし（`networkMode: PUBLIC`）の AgentCore Runtime から、ネットワークの起点を Internet にした S3 Access Points でファイルを読めました（79 バイト、SHA-256 は書き込んだ値と一致） | AgentCore Runtime の `s3BucketMount` は、通常のバケットならマウントできました。Access Point のエイリアスは作成時に拒否されました |
| 2. AWS Context の一般提供（2026-12） | **Glue Data Catalog のテーブル（場所は S3 Access Points のエイリアス）を経由すれば読めました。** `ExecuteSql` と `AgenticRetrieve` の両方が、FSx for ONTAP 上の CSV から正しい合計（tokyo 320、osaka 80）を返しました。Lake Formation に権限の判定を任せた構成では失敗しました（3 の行） | 同じ構成で、通常のバケットのテーブルは Lake Formation に判定を任せても読めました |
| 3. trusted identity propagation の IAM フェデレーション対応（2026-11） | **個人単位の認可の土台になる 2 つの仕組みが、どちらも Access Point を対象にできませんでした。** S3 Access Grants は Access Point を場所として登録できません。Lake Formation は登録を受け付けますが、払い出す認証情報で Access Point を読めません | 通常のバケットでは、Access Grants の登録と認証情報の払い出し、Lake Formation の払い出しによる Athena のクエリがすべて成功しました |
| 4. IAM の agent and workload identity（プレビュー、2026-12） | **FSx for ONTAP の S3 Access Points のポリシーで、エージェントの ID（`aws:OriginIdentity/Subject`）による許可と拒否が効きました** | 同じ実行ロールで ID を持たないランタイムは、明示的な拒否で読めませんでした。ポリシーを外すと読めました |

エージェントに FSx for ONTAP のデータを読ませる経路は、次の 3 つに整理できます。

- **ファイル単位で読ませる**: S3 Access Points で読ませます。エージェント単位で絞るなら、Access Point のポリシーにエージェントの ID を条件として書きます。
- **表として読ませる**: Glue のテーブルにします。利用者単位の認可（Lake Formation、trusted identity propagation）は、FSx for ONTAP の Access Point では成立しませんでした。
- **文書を AWS Context に入れる**: AWS Context がつなげるのは Bedrock の Managed Knowledge Base だけで、その S3 コネクタは Access Point のエイリアスを読めませんでした（2 番目の結果の表）。

## 検証環境と手順

| 項目 | 値 |
|---|---|
| 日付 | 2026-12-04（UTC 10:20〜12:30） |
| リージョン | `us-east-1`。AWS Context は東京で呼び出すと「AWS Context is not enabled for this account」が返り、使えませんでした |
| FSx for ONTAP | `SINGLE_AZ_1`、SSD 1,024 GiB、128 MBps、UNIX セキュリティ形式のボリューム 1 つ |
| S3 Access Points | ファイルシステムユーザーは UNIX の `root`、ネットワークの起点は Internet |
| データ | `docs/readme.txt`（79 バイト）と `sales/sales.csv`（3 行）。S3 Access Points の `PutObject` で書き込み |
| SDK | boto3 / botocore 1.44.18（AWS Context と IAM のエージェント ID の API を含む版） |
| 回数 | 各項目 1 回。対照も 1 回 |

検証に使ったリソースは、ファイルシステムを含めてすべて削除しました。Lake Formation の管理者設定は、検証前の値（管理者なし）に戻しました。

## 1 番目の結果: VPC 外のエージェントからの読み取り

| 試したこと | 結果 |
|---|---|
| Amazon FSx の API に、EFS と S3 Files の `CreateMountSession`（`NetworkOrigin: EXTERNAL_NETWORK`）に当たる操作があるか | ない（SDK のサービスモデルで確認。EFS と S3 Files にはある） |
| AgentCore Runtime の `filesystemConfigurations` に FSx for ONTAP の項目があるか | ない。項目は `s3FilesAccessPoint`、`efsAccessPoint`、`s3BucketMount`、`sessionStorage`、`capacityProviderVolume` |
| `s3BucketMount` に FSx for ONTAP の Access Point のエイリアスを指定 | `CreateAgentRuntime` が `ValidationException` で拒否。メッセージは「access point aliases, Multi-Region Access Points and S3 Tables buckets can't be mounted」 |
| `s3BucketMount` に通常のバケットを指定（対照） | マウントでき、同じファイルの SHA-256 が一致 |
| `networkMode: PUBLIC` のランタイムから、boto3 の `GetObject` で Access Point のエイリアスを読む | 成功。79 バイト、SHA-256 一致 |

## 2 番目の結果: AWS Context

| 試したこと | 結果 |
|---|---|
| Glue のテーブル（`Location` は `s3://<Access Point のエイリアス>/sales/`）を作り、Athena で集計（対照） | 成功（tokyo 320、osaka 80） |
| AWS Context の接続（`GLUE_DATA_CATALOG`、範囲は `glueDatabase`）とエージェントコンテキストを作成 | 作成でき、テーブル、ジョブ、データセット（`s3://<エイリアス>/sales`）のノードが取り込まれた |
| `ExecuteSql`（テーブルは Glue のテーブル ARN で指定） | 成功。Athena と同じ合計 |
| `AgenticRetrieve` に「sales テーブルの tokyo の合計」を質問 | 回答は 320。内訳（order_id 1 と 3）と、テーブル ARN への引用つき |
| 接続の範囲を `s3Bucket` にして、Access Point のエイリアスを指定 | 接続は作成できたが、ノードは 1 つも取り込まれなかった |
| `ExecuteSql` を IAM Identity Center の利用者のまま実行 | 拒否。「legacy experience of trusted identity propagation」は Lake Formation に対応していない、という説明。IAM ロールに切り替えて実行した |
| 文書を Bedrock Knowledge Bases 経由で入れる: 従来型（`VECTOR`、S3 Vectors）の知識ベースのデータソースに Access Point のエイリアスを指定 | 取り込み成功（1 件）。`Retrieve` で本文が返った |
| 同じ知識ベースを AWS Context の接続にする | 「Only managed knowledge bases are supported.」で拒否 |
| Managed Knowledge Base（`MANAGED`）の S3 コネクタに Access Point のエイリアスを指定 | データソースが `FAILED`。理由は「ロールが `s3://<エイリアス>/docs/` へのアクセスを拒否された」。権限を `s3:Get*` と `s3:List*` に広げても同じ |
| 同じロール、同じコネクタで通常のバケットを指定（対照） | `AVAILABLE` |

Managed Knowledge Base のコネクタがどの呼び出しで失敗したかは、エラーの文面からは分かりません。同じエイリアスに対して、バケット単位の API（`GetBucketAcl`、`GetBucketOwnershipControls`、`GetBucketEncryption`、`GetBucketVersioning`、`GetPublicAccessBlock` など）は `NotImplemented` を返しました。コネクタがこれらを呼ぶことが原因と考えていますが、コネクタの内部の呼び出しは見えないので、この部分は推測です。

## 3 番目の結果: S3 Access Grants と Lake Formation

| 試したこと | 結果 |
|---|---|
| S3 Access Grants の場所に `s3://<FSx の Access Point のエイリアス>/`、その下の接頭辞、Access Point の ARN を登録 | 3 つとも `InvalidAccessGrantsLocation` |
| 通常の S3 Access Point のエイリアスを場所に登録 | 同じく `InvalidAccessGrantsLocation`（FSx for ONTAP に固有ではない） |
| 既定の場所（`s3://`）の下に、Access Point のエイリアスを接頭辞にした許可を作成 | 「The requested S3 Bucket does not exist」 |
| 通常のバケットの場所、許可、`GetDataAccess`（対照） | すべて成功 |
| Lake Formation にエイリアスの場所を登録 | 受け付けられた |
| 権限を持たない読み手ロールに Lake Formation でテーブルの SELECT を与え、Athena でクエリ | 失敗。払い出された認証情報のセッションポリシーが、Access Point の ARN（`arn:aws:s3:us-east-1:<account>:accesspoint/<name>`）への `s3:ListBucket` を許していない |
| 同じ手順を通常のバケットのテーブルで実行（対照） | 成功 |
| 読み手ロールが IAM で直接エイリアスを読む | `AccessDenied`（読み手の IAM 権限に S3 はない） |

Lake Formation が払い出すセッションポリシーは登録した場所（`arn:aws:s3:::<エイリアス>/sales`）に合わせて書かれ、S3 は Access Point の ARN で判定するので、両者が一致しないと考えています。

trusted identity propagation で利用者個人に認可を引き継ぐ先は、S3 Access Grants と Lake Formation です。どちらも FSx for ONTAP の Access Point を対象にできなかったので、FSx for ONTAP のデータに利用者単位の認可を付ける経路は、この 2 つでは組めません。共有の IAM ロールのまま利用者を区別したい場合は、ONTAP 側の認可（ファイルシステムユーザーの異なる Access Point を分ける、NFS や SMB の権限）で分けることになります。

## 4 番目の結果: エージェント ID による絞り込み

AgentCore Runtime を 2 つ、同じ実行ロールとコードで作りました。片方には IAM のエージェント ID のテンプレート（アカウント単位のプロバイダ、定義 `runtime/account-provider-default:1`）を付け、もう片方には付けていません。FSx for ONTAP の Access Point のポリシーには、[AgentCore のドキュメント](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-agent-workload-identity.html)の例と同じ 3 文（ID が一致すれば許可、一致しなければ拒否、別のプロバイダなら拒否）を書きました。

| ランタイム | Access Point のポリシーあり | ポリシーを外した後 |
|---|---|---|
| ID あり | 読めた（SHA-256 一致） | 試していない |
| ID なし | `AccessDenied`（with an explicit deny in a resource-based policy） | 読めた |

ID なしのランタイムが拒否された理由は、ポリシーの拒否文です。ポリシーを外すと同じランタイムが読めたので、拒否の原因はポリシーの条件と確定しました。FSx for ONTAP の S3 Access Points は、`aws:OriginIdentity/Subject` と `aws:OriginIdentity/Issuer` を条件として判定しています。

## 使い分け

| 状況 | 向く経路 | 根拠 |
|---|---|---|
| 正本が Amazon S3 にあり、VPC を持たない実行環境のエージェントがファイルとして読む | S3 Files または EFS のマウント | 告知と、この検証の対照 |
| 正本が FSx for ONTAP にあり、VPC を持たないエージェントに読ませる | S3 Access Points（ネットワークの起点は Internet）を SDK で読む | 1 番目の結果 |
| 同じ実行ロールを使う複数のエージェントのうち、特定のエージェントだけに読ませる | Access Point のポリシーに `aws:OriginIdentity/*` の条件を書く | 4 番目の結果 |
| FSx for ONTAP 上の表を AWS Context から問い合わせる | Glue のテーブルにして、IAM の権限で読ませる | 2 番目の結果 |
| 利用者単位の認可（Lake Formation、S3 Access Grants、trusted identity propagation）が要る | 対象のデータを S3 バケットへ写す（S3 Access Points のサーバー側コピーなど）か、ONTAP 側の権限で分ける | 3 番目の結果 |
| FSx for ONTAP の文書を AWS Context に入れる | custom connector で文書を送る（コピーなし）。コピーしてよいなら、S3 バケットへ写して S3 コネクタでつなぐ | 2 番目の結果（S3 コネクタはエイリアスを読めない）と、表の下の説明 |

文書を S3 バケットへ写さずに AWS Context へ入れる経路として、custom connector があります。ACL の扱いとあわせて [FSx for ONTAP の文書を、コピーせずに AWS Context へ入れられるか？](aws-context-paths-from-fsx-for-ontap.md) に書きました。

S3 バケットへ写す場合の属性と待ち時間は、[S3 Files と FSx for ONTAP のサーバー側コピー](s3-files-and-access-points-bridged-by-copy.md) にあります。S3 Access Points の一般的な制約は [S3 Access Points の制約](s3-access-point-constraints.md) にあります。

どの経路が優れているかではなく、正本がどこにあり、エージェントがどこで動き、誰の単位で認可するかで選びます。

## この結果の範囲

- 結果は `us-east-1` で 2026-12-04 に 1 回ずつ確かめたものです。サービスの更新で変わりえます。特に IAM のエージェント ID はプレビューです。
- AgentCore Runtime はプラットフォームバージョン V2 で動かしました。Lambda MicroVM からの読み取りは試していません。読み取りの経路は SDK の `GetObject` で、AgentCore Runtime と同じです。
- AWS Context の `ExecuteSql` は、接続にデータアクセスロールを置かず、呼び出し側の IAM ロールで実行しました。
- Managed Knowledge Base のコネクタの失敗原因は、上に書いたとおり推測を含みます。

## 関連ドキュメント

- [直近のアップデートと設計への影響](../../../reference/recent-updates.md)
- [ファイルストレージの選択肢の比較](../../../reference/comparison/file-storage-options.md)
- [ユーザーがデータへ届く経路](../../../playbooks/02-design/notes/how-end-users-reach-the-data.md)
- [AI エージェントのページ](../../../ai-agents/README.md)
