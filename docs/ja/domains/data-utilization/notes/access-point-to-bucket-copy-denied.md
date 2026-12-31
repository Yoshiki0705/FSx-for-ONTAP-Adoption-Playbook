---
title: S3 Access Points をコピー元にした CopyObject と UploadPartCopy は 2026-12-21 に 9 条件すべてで 403 AccessDenied になり、ONTAP には届いていなかった。GetObject と PutObject の組み合わせは通った
lifecycle: [design, migrate, operate]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-21
region: ap-northeast-1
deployment_type: SINGLE_AZ_1
ontap_version: 9.19.1P4D3
lang: ja
---
# S3 Access Points をコピー元にしたサーバー側コピーが 403 になる事象の記録と、動く代替手段

[🏠 リポジトリトップ](../../../../../README.md) | [サーバー側コピーの用途](s3-access-points-server-side-copy-use-cases.md)

## このノートで学べること

- 2026-12-21 に、Access Point をコピー元、同じリージョンの汎用バケットをコピー先とする `CopyObject`、`UploadPartCopy`、`aws s3 cp` が、試した 9 つの条件のすべてで `403 AccessDenied` になったこと
- 同じ日に、Access Point からの `GetObject`、バケットから Access Point へのコピー、同じ Access Point の中のコピーは成功したこと
- 拒否が、ONTAP の監査に記録が残る前（AWS 側）で決まっていること
- 条件を変えても結果が変わらなかった範囲
- Access Point から `GetObject` で読み、バケットへ `PutObject`（大きいファイルはマルチパート）で書く方法が通ったこと
- この記録から言えないこと

## このノートが答えないこと

- 拒否の原因と、いつ戻るか。原因は私には特定できていません。公開された告知も見つけられていません
- ほかのアカウント、ほかのリージョン、第 2 世代以降、Multi-AZ での挙動（理由: 範囲外。検証環境は 1 つのファイルシステムです）
- 回避手段のコストの試算（理由: 範囲外）
- 5 GiB を超えるファイルの回避手段（理由: 時間の都合。マルチパートでは 2 ファイルを確かめました）

## 前提レベル

intermediate

## 本文

> **区分**: `verified`（検証日 2026-12-21、`ap-northeast-1`、`SINGLE_AZ_1` 第 1 世代 1 HA ペア、ONTAP 9.19.1P4D3）。**各条件を 1 回ずつ試した結果です。** 以前の成功の記録は、CloudTrail の記録を読んだものです。

### 観測の要点

| 項目 | 内容 |
|---|---|
| 失敗した操作 | Access Point をコピー元、汎用バケットをコピー先とする `CopyObject`、`UploadPartCopy`、`aws s3 cp` |
| 失敗の形 | `403 AccessDenied`。CloudTrail には、同じ秒の `CopyObject` と、`invokedBy` が `AWS Internal` の内部 `GetObject`（403）が残る。コピー先への書き込みは記録されない |
| 成功した操作（同じ日） | Access Point からの `GetObject`、汎用バケットから Access Point へのコピー、同じ Access Point の中のコピー |
| 最後の成功と最初の失敗 | 最後の成功は 2026-12-08 16:36:34 UTC（別のファイルシステム）。最初に確認した失敗は 2026-12-21 08:54:11 UTC。その間は試していません |

### 検証環境

| 項目 | 値 |
|---|---|
| ファイルシステム | `SINGLE_AZ_1`、1 HA ペア、128 MBps。2026-06 に作成した、ほかの用途のボリュームも載る共用のもの |
| ONTAP | 9.19.1P4D3（ONTAP の REST API で読み取り）。管理者に更新履歴の権限がなく、パッチの適用日は分かりません |
| Access Point | Internet 起点と VPC 起点。ファイルシステムユーザーは UNIX の `root` と、Windows のドメインユーザーの 2 通り。UNIX は UNIX スタイル、Windows は NTFS（AD 参加の SVM）のボリューム |
| 呼び出し元 | Mac から、IAM Identity Center の管理者権限のロール。同じ VPC の EC2 から、Access Point と汎用バケットだけに絞った一時の IAM ロール。AWS CLI 2.38.3、boto3 1.45.5 |
| コピー先 | 当日作成した汎用バケット 2 つ（SSE-S3、パブリックアクセスブロック有効、バケットポリシーなし）。2026-11-24 作成の既存バケット 1 つ |

### 9 つの条件の結果

時刻は UTC です。VPC 内の EC2 からの操作は、同じ VPC の S3 ゲートウェイエンドポイントを経由しました。

| # | 時刻 | 条件 | 操作 | 結果 |
|---|---|---|---|---|
| 1 | 08:54:11 | Mac、Internet 起点の Access Point（UNIX） | `CopyObject` Access Point → バケット | 403 |
| 2 | 08:54:44 | EC2、同じ Access Point | `GetObject` | 成功 |
| 3 | 08:54:50 | EC2、同じ Access Point | `CopyObject` Access Point → バケット | 403 |
| 4 | 08:54:53 | EC2、同じボリュームに当日作成した VPC 起点の Access Point（UNIX） | `CopyObject` Access Point → バケット | 403 |
| 5 | 08:54:56 | 同上 | `CopyObject` バケット → Access Point | 成功 |
| 6 | 08:55:02 | 同上 | `UploadPartCopy` Access Point → バケット | 403 |
| 7 | 10:11:45 | Mac、Windows ユーザーの Access Point（NTFS） | `GetObject` | 成功 |
| 8 | 10:12:08 | 同上 | `CopyObject` Access Point → バケット | 403 |
| 9 | 10:12:29 | 同上 | `CopyObject` 同じ Access Point の中 | 成功 |

### 変えても結果が変わらなかった条件

次を 1 つずつ変えて試し、どれも 403 でした。

- 呼び出し元: SSO のロールのセッション、Access Point とバケットだけに絞った一時の IAM ロール
- Access Point: 既存の 3 つ（UNIX と Windows のユーザー、Access Point ポリシーの有無）、同じボリュームに当日作成したもの、当日作成したボリュームに作ったもの
- Access Point ポリシー: 呼び出し元を明示的に許可（付与後 50 秒以上待った）
- コピーのパラメータ: `MetadataDirective`、`TaggingDirective`、`ChecksumAlgorithm`、`StorageClass`、`CopySourceIfMatch`、これらの組み合わせ
- `CopySource` の書き方: エイリアス、Access Point の ARN、文字列
- コピー先のバケット: 当日作成の 2 つ、既存の 1 つ、`BlockedEncryptionTypes` の SSE-C の指定の有無
- コピー元のファイル: S3 API で書いたもの、NFS で書いたもの
- ネットワーク: Internet 起点と VPC 起点。Mac と、同じ VPC の EC2（ゲートウェイエンドポイント経由）

### 拒否が起きる位置

- CloudTrail: 失敗した `CopyObject` と同じ秒に、コピー元の Access Point への内部 `GetObject`（`invokedBy` が `AWS Internal`）が 403 で記録されました。コピー先への書き込みの記録はありません。VPC 内の EC2 からの要求では、内部 `GetObject` にも VPC エンドポイントの ID が記録されていました
- ONTAP の監査（NTFS ボリューム、AD 参加の SVM）: ボリュームとは別に監査ログ用のボリュームを作り、SVM の監査を有効にして、コピー元のディレクトリに、Everyone の成功と失敗の監査エントリを置きました。`GetObject` と、同じ Access Point の中のコピーの読み取りは、`4663 Read Object`（`Source=HTTP`、成功）として記録されました。403 になったコピーには、成功も失敗も記録がありません
- ONTAP の EMS: 拒否された時刻の前後にイベントはありませんでした（保持は 2026-12-20 20:14 以降）
- 判断: 拒否される内部の読み取りは、ONTAP に届いていません。Access Point のファイルシステムユーザー、UNIX と Windows の対応づけ、ファイルの権限は、原因ではありません（NTFS は監査で確認。UNIX は CloudTrail の形が同じで、監査はしていません）
- 監査の設定は、確認の後に元へ戻しました（監査エントリの削除、SVM の監査の無効化、ログ用ボリュームの削除）

### 以前は成功していた記録

CloudTrail のデータイベントに、同じ向きのコピーの成功が残っていました。

| 日付（UTC） | 場所 | 回数 |
|---|---|---|
| 2026-12-06 | 今回のファイルシステムの VPC 起点の Access Point。VPC 内の EC2 から、同じゲートウェイエンドポイント経由 | 同日の合計は 1,603 回（Mac からの 1 回を含む） |
| 2026-12-08 | 別のファイルシステム（同日作成、削除済み）の Internet 起点の Access Point。AWS Step Functions の SDK 統合 | 94 回 |

12-21 に、12-06 と同じ構成（同じ SVM、UNIX の `root`、VPC 起点の Access Point、ゲートウェイエンドポイント、VPC 内の EC2）を作り直して試しても、403 でした（条件 4 と 6）。ネットワーク起点、経路、ファイルシステムの作成時期は、原因ではありません。12-08 と 12-21 の間に何かが変わったことは確かですが、いつかは、その間を試していないので分かりません。

### 2027-01-01 の再実行（別リポジトリの記録）

このノートの検証日より後に、同じ向きのコピーを別のリポジトリが 1 回ずつ再実行しています。次は、その[記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns/blob/03d8890/benchmarks/records/2027-01-01-ap-to-bucket-copy-recheck.md)の転記で、このリポジトリでは再測定していません。

| 項目 | 内容 |
|---|---|
| 実施日 | 2027-01-01 01:53〜01:54（日本時間） |
| 環境 | `ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、128 MBps。UNIX スタイルのボリュームの Access Point（インターネット起点、UNIX の `root`、Access Point のポリシーなし）。AWS CLI 2.38.3、IAM Identity Center の管理者ロール |
| 対象 | 64 MiB のオブジェクト 1 つ。並列度 1、各操作 1 回、集計なし。サンプル測定 |
| 結果 | Access Point からの `GetObject` は成功。Access Point をコピー元、同じリージョンの汎用バケットをコピー先とする `CopyObject` と `UploadPartCopy` は `AccessDenied`。対照のバケットから Access Point へのコピーは成功 |

転記元が測っていない範囲は、このノートでも測っていません。確かめる条件は、原因と復旧時期は AWS が公開で知らせること、5 GiB を超えるコピーは 5 GiB を超えるファイルで同じ操作を実行できること、VPC 起点と Windows のファイルシステムユーザーは上の 9 条件のうち該当する 1 つを実行できること、ほかのアカウントとリージョンは該当する環境で `CopyObject` を 1 回実行できることです。`GetObject` と `PutObject` の組み合わせは、この再実行では試していません。したがって、12-21 の 403 が 2027-01-01 に 1 つの環境でも再現した、という範囲までが言えることです。

### 動く代替手段

- Access Point から `GetObject` で読み、汎用バケットへ `PutObject` で書く（大きいファイルはマルチパートアップロード）
- 2 つのファイルで試し、コピー元とコピー先の SHA-256 が一致しました
- この方法ではデータがクライアントを通るので、クライアントの帯域と実行時間に依存します。サーバー側コピーの利点（クライアントを経由しない）は得られません

### 公開されている記述

- AWS のユーザーガイドの [Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html) は、`CopyObject` と `UploadPartCopy` を、同じリージョンのコピーで Supported としています（2026-12-21 に確認）
- [Copying a file to an Amazon S3 bucket using an S3 access point](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/copy-object-ap-to-bucket.html) は、`copy-object` と `aws s3 cp`、`aws s3 mv` の例を示しています。必要な権限や、いま使えない場合の記述はありません（2026-12-29 に全文を確認）
- 拒否や制限を知らせる公開の告知は、2026-12-21 の調査では見つかりませんでした。2026-12-29 に再読したのは、上のコピーの手順のページだけです
- この事象について、2026-12-21 に AWS へ問い合わせています。回答は、このノートの根拠に使っていません

### 設計への影響

- Access Point から汎用バケットへのサーバー側コピーを前提にする構成（アーカイブして検証してから元を消す流れなど）は、この日付以降、この環境では、その段で止まります
- 流れを止めないなら、上の代替手段に置き換えるか、バケットから Access Point へのコピー（成功）に向きを変えられる構成かを検討します
- `aws s3 mv` は、コピーの後に元を消す操作です。コピーが 403 なら元は消えないと考えられますが、試していません（理由: 時間の都合）
- このノートの検証日は 2026-12-21 です。その後の記録は、上の 2027-01-01 の再実行（別リポジトリ、1 環境）だけで、その日も 403 でした。それ以降の状態と、読者の環境の今の挙動は、下の手順で確かめられます

### 測っていないこと

| 項目 | 理由 | 確かめる条件 |
|---|---|---|
| 12-08 から 12-21 の間にいつ変わったか | 時間の都合。その間にこの向きのコピーを試していない | その期間の、Access Point をコピー元にしたコピーが CloudTrail のデータイベントに残っていること。残っていなければ確かめられない |
| 第 2 世代以降、Multi-AZ、ほかのリージョンとアカウント | 範囲外。検証環境は 1 つ | 該当する構成のファイルシステムで、上の 9 条件のうち `CopyObject` の 1 つを実行できること |
| UNIX ボリュームでの ONTAP の監査 | 時間の都合。CloudTrail の形が NTFS と同じなので、同じ位置で拒否されていると見ている | UNIX スタイルのボリュームの SVM で監査を有効にし、拒否されるコピーを 1 回実行できること |
| AWS 内部（Step Functions、Lambda）からの 12-21 時点の呼び出し | 技術的に難しい。一時ロールの信頼に Step Functions を足す操作が、承認の範囲外で止まった | 信頼の変更に承認があるか、既存の Step Functions の実行ロールで `copyObject` を 1 回実行できること |
| 5 GiB を超えるファイルの代替手段 | 時間の都合 | 5 GiB を超えるファイルと、同じリージョンの EC2 で、マルチパートの `PutObject` を実行できること |

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | Access Point の下に、1 MiB 程度のファイルを置く | 以降の手順の対象 |
| 2 | `aws s3api get-object --bucket <Access Point のエイリアス> --key probe.bin /tmp/probe.bin` を実行する | 読み取りが通ること（対照） |
| 3 | `aws s3api copy-object --copy-source "<Access Point のエイリアス>/probe.bin" --bucket <汎用バケット> --key probe-copy.bin` を実行する | 今のコピーが 403 になるか |
| 4 | 3 が失敗したら、`aws s3api put-object --bucket <汎用バケット> --key probe-put.bin --body /tmp/probe.bin` を実行し、`shasum -a 256` で 2 つを比べる | 代替手段が通ること |
| 5 | CloudTrail のデータイベントで、3 と同じ秒の `GetObject` の `invokedBy` と `errorCode` を見る | 拒否が内部の読み取りで起きているか |

### 期待結果

```text
2 の GetObject: 成功
3 の CopyObject: 403 AccessDenied（成功する環境では、コピー先にオブジェクトができる）
4 の SHA-256: 一致
5: invokedBy が AWS Internal の GetObject が 403
```

3 が成功する場合は、その環境と日付を記録し、このノートの前提と比べます。

## Read next

[サーバー側コピーは、どの用途で使い、どの用途で使わないか](s3-access-points-server-side-copy-use-cases.md)
