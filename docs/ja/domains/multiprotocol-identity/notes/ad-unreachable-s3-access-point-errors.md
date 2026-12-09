---
title: AD 参加 SVM の S3 Access Points は、ドメインコントローラーに届かなくなると、1〜5 分ほどで InvalidBucketState で失敗する
lifecycle: [design, operate]
domains: [multiprotocol-identity, data-utilization]
evidence: verified
verified_on: 2026-12-06
region: ap-northeast-1
lang: ja
---
# AD 参加 SVM の S3 Access Points は、ドメインコントローラーに届かなくなると、1〜5 分ほどで InvalidBucketState で失敗する

> **Evidence**: `verified`。2026-12-06（UTC）、ap-northeast-1 の 1 つの環境で、ドメインコントローラーへの通信を止めて確認しました。止めた期間は 1 つのセッションで 2 回です。2026-12-09 に、別のファイルシステムで 1 回、同じ操作を観測しました（「2026-12-09 の別の観測」の節）。環境は「検証環境」の節にあります。

## 結論

FSx for ONTAP の SVM が AWS Managed Microsoft AD に参加していて、S3 Access Points のファイルシステムユーザーがドメインユーザーのとき、ディレクトリのドメインコントローラーへ届かなくなると、データ操作は止まります。ただし止まるのは通信を止めてから数分以内で、それまでは成功し続けました。始まるまでの時間は、2026-12-06 の 2 回では約 3〜5 分後、2026-12-09 の 1 回では 65 秒後でした。

- 失敗した操作は `ListObjectsV2`、`GetObject`、`PutObject` です。エラーは `AccessDenied` ではなく `InvalidBucketState`（「The request is not valid for the current state of the bucket」）でした
- `HeadBucket` は成功と `409 Conflict` を交互に返しました。`HeadBucket` は健全性の確認に使えません。成功しても、失敗しても、データ操作の可否を表しません
- 同じファイルシステムの AD に参加していない SVM（UNIX ユーザーの Access Point）は、通信を止めている間も動き続けました
- 通信を戻すと、2026-12-06 の観測では 5 分以内にデータ操作が回復しました（2 分後の確認では、まだ失敗していました）。2026-12-09 の観測では、最初の成功は約 5 分後で、そのあと約 18 分後まで間欠的に失敗しました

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

3〜5 分の猶予は、止めた期間 2 回の観測です。猶予が生じる理由は調べていません。猶予の長さが一般にどのくらいかも、この 2 回からは言えません。2026-12-09 の別の環境の 1 回では猶予が 65 秒で、3〜5 分と合いません（下の節）。

## 2026-12-09 の別の観測

別のファイルシステム（第 1 世代 `SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D3、AWS Managed Microsoft AD に参加した SVM、NTFS ボリュームと、ファイルシステムユーザーがドメインユーザーの Access Point）で、ディレクトリのコントローラー用セキュリティグループの入力規則 18 件をすべて取り消し、約 2 分後（1 分 54 秒）に同じ 18 件を戻しました。`HeadBucket`、`CopyObject`、`ListObjectsV2`、`PutObject` を約 22 秒ごとに実行しました（戻したあとの後半は 14 秒ごと）。**1 回の測定で、再現は確認していません。**

| 観測 | 2026-12-09（1 回） | 2026-12-06（2 回） |
|---|---|---|
| 取り消してから、データ操作の失敗が始まるまで | 65 秒後から `CopyObject` と `PutObject` が `InvalidBucketState`。20 秒後と 42 秒後は成功 | 約 3〜5 分後 |
| `ListObjectsV2` | 110 秒後まで成功、134 秒後に初めて失敗 | 失敗した（時刻は記録なし） |
| 戻してから、最初の成功まで | `CopyObject` 316 秒後、`PutObject` 294 秒後 | 5 分以内（2 分後の確認では失敗） |
| 戻したあとの間欠的な失敗 | `CopyObject` と `PutObject` は 1,076 秒後（約 18 分）まで、`ListObjectsV2` は 1,350 秒後まで。84 回のプローブで `CopyObject` 21 回、`PutObject` 23 回、`ListObjectsV2` 21 回が失敗 | 確認していない（5 分以内に回復した、という確認だけ） |

- **条件つきで両方を残します。** 失敗が始まるまでは 65 秒から約 5 分、戻ってからの回復は 5 分以内から 18 分以上の幅があります。違いの原因は確かめていません。ONTAP のパッチ（9.19.1P4D1 と 9.19.1P4D3）、ディレクトリ、プローブの間隔（約 1 分と約 22 秒）、取り消していた時間が違うので、どれが効いたかは言えません
- **戻したあとの ONTAP の DC の状態**（戻した約 8 分後と 17 分後。05:04 と 05:13 UTC）は、`ms_ldap` が 2 台とも `unavailable`、`ms_dc` が 1 台 `ok`、もう 1 台 `undetermined` でした。Windows クライアントからは、389、636、445、88、53 が両方のドメインコントローラーへ届き、`nltest /dsgetdc` も成功しました。LDAP の `unavailable` が間欠的な失敗の原因かどうかは確かめていません
- **`InvalidBucketState` も CloudTrail の `CopyObject` の記録に残ります**（25 件）。取り込みの所有者、ACL、監査の記録を含む同じ環境の測定は、[S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)にあります

## 測っていないこと

| 項目 | 理由の分類 |
|---|---|
| 他の ONTAP の版 | 時間（この版の 1 構成だけを測った） |
| 自己管理の AD | 範囲外（AWS Managed Microsoft AD のみを使った） |
| 猶予が 3〜5 分と 65 秒になる理由と、条件を変えたときの長さ | 時間（調べていない） |
| 2026-12-09 の観測の再現、`ms_ldap` を `unavailable` から戻す操作 | 時間（1 回きりの測定として扱う） |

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
| ドメインコントローラーに届かなくなれば、すぐ止まる | 2026-12-06 の環境では 3〜5 分は成功し続け、2026-12-09 の環境でも 42 秒後までは成功しました。通信の遮断を、直後の成功で否定できません |

## 関連ドキュメント

- [AD への依存は参加時ではなく生涯続く](ad-dependency-lasts-the-lifetime.md): サービスアカウントとメンテナンスの面から見た AD への依存
- [S3 Access Points の制約](../../data-utilization/notes/s3-access-point-constraints.md): 疎通確認の考え方
- [知見の分類ポリシー](../../../evidence-policy.md)

## Read next

[AD への依存は参加時ではなく生涯続く](ad-dependency-lasts-the-lifetime.md)
