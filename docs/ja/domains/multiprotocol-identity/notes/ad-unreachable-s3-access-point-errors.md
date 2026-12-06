---
title: AD 参加 SVM の S3 Access Points は、ドメインコントローラーに届かなくなると 3〜5 分後に InvalidBucketState で失敗する
lifecycle: [design, operate]
domains: [multiprotocol-identity, data-utilization]
evidence: verified
verified_on: 2026-12-06
region: ap-northeast-1
lang: ja
---
# AD 参加 SVM の S3 Access Points は、ドメインコントローラーに届かなくなると 3〜5 分後に InvalidBucketState で失敗する

> **Evidence**: `verified`。2026-12-06（UTC）、ap-northeast-1 の 1 つの環境で、ドメインコントローラーへの通信を止めて確認しました。止めた期間は 1 つのセッションで 2 回です。環境は「検証環境」の節にあります。

## 結論

FSx for ONTAP の SVM が AWS Managed Microsoft AD に参加していて、S3 Access Points のファイルシステムユーザーがドメインユーザーのとき、ディレクトリのドメインコントローラーへ届かなくなると、データ操作は止まります。ただし止まるのは通信を止めてから約 3〜5 分後で、それまでは成功し続けました。

- 失敗した操作は `ListObjectsV2`、`GetObject`、`PutObject` です。エラーは `AccessDenied` ではなく `InvalidBucketState`（「The request is not valid for the current state of the bucket」）でした
- `HeadBucket` は成功と `409 Conflict` を交互に返しました。`HeadBucket` は健全性の確認に使えません。成功しても、失敗しても、データ操作の可否を表しません
- 同じファイルシステムの AD に参加していない SVM（UNIX ユーザーの Access Point）は、通信を止めている間も動き続けました
- 通信を戻すと、5 分以内にデータ操作が回復しました（2 分後の確認では、まだ失敗していました）

したがって、`InvalidBucketState` が返ったときは、IAM のポリシーより先に、SVM が参加しているドメインのドメインコントローラーへ届くかを確認します。

## 検証環境

| 項目 | 値 |
|---|---|
| 検証日 | 2026-12-06（UTC） |
| リージョン | ap-northeast-1 |
| ファイルシステム | FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D1 |
| ディレクトリ | AWS Managed Microsoft AD（Standard）。ドメインコントローラー 2 台を 2 つの AZ に配置 |
| AD 参加 SVM | 上のディレクトリに参加。`FileSystemAdministratorsGroup` は `Domain Admins`。中間 OU あり。NTFS スタイルのボリュームと、ファイルシステムユーザーがドメインユーザーの S3 Access Points |
| 対照 | 同じファイルシステムの、AD に参加していない SVM。ファイルシステムユーザーが UNIX ユーザーの S3 Access Points |
| 通信を止めた方法 | ディレクトリのドメインコントローラー用セキュリティグループのインバウンドルールを、すべて取り消した |

> **注意**: 上記はこの環境での観測です。一般的なサービスの仕様や、本番環境での再現を保証するものではありません。

## 観測した経過

| 状態 | 結果 |
|---|---|
| ドメインコントローラーに届く | `ListObjectsV2`、`GetObject`、`PutObject` が成功。アーカイブ、削除、Expedited の復元までを通すアーカイブ・検証・削除の手順も成功 |
| インバウンドルールを取り消してから約 3〜5 分 | 操作は成功し続けた |
| それ以降 | AD 参加 SVM の Access Point で、`ListObjectsV2`、`GetObject`、`PutObject` が `InvalidBucketState` で失敗。`HeadBucket` は成功と `409 Conflict` の交互 |
| 同じ間の対照の Access Point | 成功し続けた |
| ルールを戻す | 5 分以内にデータ操作が回復。戻した 2 分後の 1 回の確認では、まだ失敗 |

3〜5 分の猶予は、止めた期間 2 回の観測です。猶予が生じる理由は調べていません。猶予の長さが一般にどのくらいかも、この 2 回からは言えません。

## 測っていないこと

| 項目 | 理由の分類 |
|---|---|
| 他の ONTAP の版 | 時間（この版の 1 構成だけを測った） |
| 自己管理の AD | 範囲外（AWS Managed Microsoft AD のみを使った） |
| 猶予が 3〜5 分になる理由と、条件を変えたときの長さ | 時間（調べていない） |

## 自環境での確認手順

検証用のファイルシステムで行ってください。ドメインコントローラー用のセキュリティグループを変えるので、本番のディレクトリでは行いません。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | AD 参加 SVM の Access Point に `ListObjectsV2` と `PutObject` を実行する | 通信を止める前の基準。成功すること |
| 2 | 対照として、AD に参加していない SVM の Access Point にも同じ操作をする | 通信を止めても影響を受けない側の基準 |
| 3 | ドメインコントローラー用セキュリティグループのインバウンドルールを控えてから、すべて取り消す | ドメインコントローラーへ届かない状態 |
| 4 | 1 分おきに、両方の Access Point へデータ操作と `HeadBucket` を実行する | 失敗が始まるまでの時間と、エラーコード |
| 5 | 控えたルールを戻し、同じ操作を続ける | 回復までの時間 |

## よくある誤解

| 誤解 | 実際 |
|---|---|
| `HeadBucket` が成功すれば、データ操作も通る | この環境では、ドメインコントローラーに届かない間、`HeadBucket` は成功と `409 Conflict` を交互に返し、データ操作は失敗しました。データ操作で確認します |
| データ操作が失敗したら、権限（`AccessDenied`）の問題である | ドメインコントローラーに届かないとき、返ったのは `InvalidBucketState` でした |
| ドメインコントローラーに届かなくなれば、すぐ止まる | この環境では 3〜5 分は成功し続けました。通信の遮断を、直後の成功で否定できません |

## 関連ドキュメント

- [AD への依存は参加時ではなく生涯続く](ad-dependency-lasts-the-lifetime.md): サービスアカウントとメンテナンスの面から見た AD への依存
- [S3 Access Points の制約](../../data-utilization/notes/s3-access-point-constraints.md): 疎通確認の考え方
- [知見の分類ポリシー](../../../evidence-policy.md)

## Read next

[AD への依存は参加時ではなく生涯続く](ad-dependency-lasts-the-lifetime.md)
