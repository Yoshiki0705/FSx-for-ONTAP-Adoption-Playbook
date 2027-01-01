---
title: S3 Access Points のサーバー側コピーは、直接読めない用途と、バケット側の機能が要る用途に使う
lifecycle: [design, migrate, operate]
domains: [data-utilization, cost]
evidence: verified
verified_on: 2026-11-26
region: ap-northeast-1
ontap_version: 9.19.1P4
lang: ja
---

# S3 Access Points のサーバー側コピーは、どの用途で使い、どの用途で使わないか

ボリュームのファイルをバケットへ、バケットのオブジェクトをボリュームへ、サーバー側で写せるようになりました。サーバー側コピーを使うのは、読む側が Access Point を直接読めないときと、バケット側にしかない機能（アーカイブ用のストレージクラス、S3 Lifecycle、イベント通知など）が要るときです。直接読めるなら、コピーしない構成を先に検討します。

## このノートで学べること

- アクセス頻度の低いファイルを、容量プールに置いたままにするか、サーバー側コピーでバケットへ移すかの判断
- 2026-11-22 に告知されたサーバー側コピー（`CopyObject` / `UploadPartCopy`）で、新しく組めるようになった用途と、組めない用途
- 5 GiB を超えるファイル、ファイルの属性、S3 Batch Operations、アーカイブ用のストレージクラスとの往復を、実機で確かめた結果
- 「S3 が正本で、ファイルとしての性能が欲しい」構成（HiL テスト、EDA、メディア、ゲノム解析など）で、コピーを使う範囲
- オンプレミスの ONTAP で同じ目的に使われている運用が、FSx for ONTAP ではどう置き換わるか
- 連携する AWS サービスと外部ツールのうち、Access Point での動作を出典か実測で確かめられたものと、確かめられていないもの

## このノートが答えないこと

- SnapMirror、FlexCache、FlexClone によるボリューム単位の複製の設計。サーバー側コピーはオブジェクト単位で、これらの代わりにはなりません
- S3 Object Lock などの WORM 機能を使った保持設計。不可逆な設定なので、保持期間を名指しした承認を別に取ってください（[不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)）
- 料金の見積り。下の金額は単価 × 数量の計算例で、請求額ではありません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain: データ活用](../README.md)

---

### 結論

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のボリュームに付けた S3 Access Points と、Amazon S3 の汎用バケットの間で、`CopyObject` と `UploadPartCopy` によるサーバー側のコピーができます（[What's New、2026-11-22](https://aws.amazon.com/about-aws/whats-new/2026/11/s3-access-points-server-side-copy-fsx/)）。データはコピーを指示したクライアントを通りません。これまでは、EC2 や AWS Lambda がオブジェクトを一度取得し、アップロードし直していました。

> **2026-12-21 の観測**: このノートの結果は、この日より前のものです。2026-12-21 には、検証したアカウントで、Access Point をコピー元、汎用バケットをコピー先とする `CopyObject` と `UploadPartCopy` が、試した 9 条件のすべてで `403 AccessDenied` になりました。バケットから Access Point へのコピーと、同じ Access Point の中のコピーは成功しました。2027-01-01 には、別のリポジトリが 1 つの環境で同じ向きのコピーを 1 回ずつ再実行し、同じく `AccessDenied` でした。条件と、代わりに通った方法は[別のノート](access-point-to-bucket-copy-denied.md)にあります。

用途は次の 3 つに分かれます。

| 用途の型 | 例 | コピーが要る理由 |
|---|---|---|
| バケット側の機能が要る | S3 Glacier Deep Archive への退避、S3 Lifecycle、イベント通知、Amazon Macie、クロスリージョンレプリケーション | Access Point の側では、ストレージクラスは `FSX_ONTAP` だけで、Lifecycle とイベント通知は非対応です（[対応表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)）。Macie とレプリケーションは対応表に載っていません |
| ファイルとして渡す | データレイクのバケットにあるデータを、NFS / SMB で読む装置やアプリへ渡す | 読む側が S3 API に対応していません |
| 別のファイルシステムへ渡す | 別のファイルシステム、別のアカウントの Access Point へ写す | 同じリージョンの中で、ファイルをマウントせずに別のファイルシステムや別のアカウントの Access Point へ写したい |

アクセス頻度の低いファイルの保管料金を下げるだけなら、先にボリュームの階層化を検討します。東京リージョンの Single-AZ では、容量プールの保管料金（$0.0238 / GB-月）は S3 Standard の最初の 50 TB（$0.025 / GB-月、2026-11-24 取得）と同じくらいで、ファイルのパス、アクセス権、スナップショットは変わりません。S3 Glacier 系のクラスへコピーするのは、容量プールの保管料金よりさらに下げたい場合や、バケット側の機能が要る場合です（[容量プールに置いたままにするか、バケットへ移すかの判断](#容量プールに置いたままにするかバケットへ移すかの判断)）。

Amazon Athena、AWS Glue、Amazon Bedrock Knowledge Bases のように Access Point を直接読めるサービスにデータを読ませるだけなら、バケットへコピーする必要はありません（[AWS サービスでの利用](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html)）。コピーは複製なので、正本が 2 か所になり、どちらを更新するかの約束が要ります。

設計の前に知っておく制約は次の 4 つです。

1. 写るのは中身だけです。所有者、パーミッション、更新時刻はコピー先の設定とコピーした時刻になり、パーミッションは 640 が 644 になりました（2026-11-24 の実測）
2. 1 回の `CopyObject` は 5 GiB までです。それを超えるファイルは `UploadPartCopy` を使うマルチパートのコピーで写せます（6 GiB で実測）
3. 50 GiB を超えるファイルは、Access Point を通してボリュームへ写せません。ボリュームへ書けるオブジェクトの大きさの上限が 50 GiB だからで、この上限はユーザーガイドの対応表に書かれています（測ったのは、バケットからボリュームへの向きも、ボリュームからバケットへの向きも 6 GiB まで）
4. S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive にあるオブジェクトをボリュームへ戻すときは、先にバケット側で復元が要ります（実測）

> **区分**: 機能の範囲は、What's New とユーザーガイドの記載です（2026-11-24 に閲覧）。下の「[実機で確かめた範囲](#実機で確かめた範囲)」は、このリポジトリで 2026-11-24 に `ap-northeast-1` の第 1 世代 `SINGLE_AZ_1`（ONTAP 9.19.1P4）で 1 回ずつ確かめた結果です。用途、連携先、費用の節で「推測」と書いた箇所は、測っていません。

---

### 実機で確かめた範囲

環境は次のとおりです。コピーはすべて AWS CLI から実行しました。

| 項目 | 値 |
|---|---|
| コピー元 | 第 1 世代 `SINGLE_AZ_1`、ONTAP 9.19.1P4、UNIX セキュリティスタイルのボリュームに付けた Access Point（ファイルシステムユーザーは UNIX の root） |
| コピー先 | 別の第 1 世代 `SINGLE_AZ_1` のボリュームに付けた Access Point、同じリージョンの汎用バケット |
| 比べ方 | NFS でマウントして読んだファイルの SHA-256、`HeadObject`、`stat` |
| 回数 | 各 1 回。所要時間はサンプル実行で、本番の見積りではありません |
| 確認日（2026-11-24） | 次の 2 行に書いた分を除く、すべてのコピー、復元の要求、ボリュームへの戻し、SHA-256 の比較。標準取り出しで復元した 8 MiB のオブジェクトの戻しを含む |
| 確認日（2026-11-25） | S3 Glacier Deep Archive の標準取り出しで復元した 1 KiB と 6 GiB のオブジェクトの、ボリュームへの戻しと SHA-256 の比較。Price List API の再取得（容量プールのリクエスト料金。値は「[容量プールに置いたままにするか、バケットへ移すかの判断](#容量プールに置いたままにするかバケットへ移すかの判断)」にある。ほかの単価は、取り直した範囲を記録していないので、2026-11-24 の取得として扱う）。`CopyObject` の API リファレンスと NetApp のドキュメントの記述の確認 |
| 確認日（2026-11-26） | S3 Glacier Deep Archive の大容量取り出しで復元した 8 MiB のオブジェクトの、ボリュームへの戻しと SHA-256 の比較 |
| 確認日（2026-12-31） | 作成から 37 日（UTC の日付）の S3 Intelligent-Tiering のオブジェクト（S3 Inventory で `INFREQUENT` を確認）の、ボリュームへの戻しと SHA-256 の比較 |
| 日付の基準 | 日本時間 |

| # | 確かめたこと | 結果 |
|---|---|---|
| 1 | 8 MiB のオブジェクトを、バケット → Access Point、Access Point → バケット、同じ Access Point の中、別のファイルシステムの Access Point へ `CopyObject` | すべて成功し、中身が一致（[制約ノートの表](s3-access-point-constraints.md#バケットと別の-access-point-の間のサーバー側のコピー)） |
| 2 | 6 GiB のファイルを 1 回の `CopyObject` でバケットへ、また別の Access Point へ | どちらも `InvalidRequest`（The specified copy source is larger than the maximum allowable size for a copy source: 5368709120） |
| 3 | 同じ 6 GiB を `aws s3 cp`（768 パートの `UploadPartCopy`）で、Access Point → バケット、バケット → 別の Access Point、Access Point → 別の Access Point | 3 つとも成功し、中身が一致。所要時間は順に 24 秒、129 秒、131 秒 |
| 4 | 所有者 1234:5678、モード 640、更新時刻 2020-01-02 のファイルを、別の Access Point へ直接、またバケット経由でコピー | 中身は一致。コピー先の所有者は 0:1、モードは 644、更新時刻はコピーした時刻になった。コピー元の `HeadObject` は `LastModified` にファイルの更新時刻を返したが、ユーザー定義のメタデータは空 |
| 5 | S3 Batch Operations の `S3PutObjectCopy` ジョブで、バケットのオブジェクトを Access Point へ（`TargetResource` に Access Point のエイリアスを指定） | 2 件とも成功。コピー先のストレージクラスは `FSX_ONTAP` |
| 6 | 同じジョブ型で、マニフェストの `Bucket` 列に Access Point のエイリアスを書き、バケットへ | 1 件成功。中身が一致 |
| 7 | S3 のストレージクラスとの往復 | [制約ノートの往復の表](s3-access-point-constraints.md#s3-のストレージクラスとの往復)にまとめた。`GLACIER` と `DEEP_ARCHIVE` から戻すときは、先にバケット側で復元が要る |

![2 つの枠が上下に並ぶ。上の枠は書き出しで、FSx for ONTAP のボリュームから S3 Access Points を通り、CopyObject または UploadPartCopy で Amazon S3 の汎用バケットへ写す。下の枠は取り込みで、汎用バケットのオブジェクトを CopyObject で S3 Access Points を通してボリュームへ写す。2 つのクラスは先に RestoreObject で復元する。右の欄に、汎用バケットの 8 つのクラスすべてへ書き出せたこと、そのまま取り込めた 6 つのクラス、先に復元が要る 2 つのクラス、コピー先がボリュームのときは SSE-FSX と FSX_ONTAP だけであることを書いている。](../../../../_assets/images/s3ap-server-side-copy-archive.svg)

図 1: S3 Access Points のサーバー側コピーによるアーカイブの往復。上下の FSx for ONTAP は同じファイルシステムでもよい。右の欄の内容は、下の「[ストレージクラスとコピーのオプションの実測一覧](#ストレージクラスとコピーのオプションの実測一覧)」と[制約ノートの往復の表](s3-access-point-constraints.md#s3-のストレージクラスとの往復)と同じで、2026-11-24 に ap-northeast-1 で 1 回ずつ確かめた結果です。

結果 4 から、コピーはファイルの中身を写す操作で、POSIX の所有者・モード・更新時刻は写らないことが分かります。今回のコピー先の Access Point はファイルシステムユーザーが UNIX の root で、所有者 0:1 はこの設定によるものと考えています（[認可は 1 つの ID で行われる](reaching-data-without-copies.md)）。root 以外のユーザーは試していません。モードが 644 になるので、ほかのユーザーに読ませたくないファイルは、写した後にモードを付け直すか、読める範囲を絞ったディレクトリへ写します。ファイルの属性を保ったまま移したいときは、POSIX の属性なら rsync や AWS DataSync（NFS）、NTFS の ACL なら DataSync（SMB）、ボリューム単位なら SnapMirror を使います。NTFS の ACL を持つボリュームでは測っていません。

コピー元の Access Point の `HeadObject` と `ListObjectsV2` は、`LastModified` にファイルの更新時刻を返しました。更新されていないファイルを選ぶ処理はこの値で組めます。最後に読まれた時刻は S3 API では返らないので、読まれていないファイルを選ぶなら、最後に読まれた時刻を、NFS の `stat` か ONTAP の機能で調べます。

結果 2 と 3 から、5 GiB を超えるファイルは `UploadPartCopy` を使えば写せます。大きさの主な上限は、1 回の `CopyObject` の 5 GiB と、ボリュームへ書くオブジェクト全体の 50 GiB の 2 つです。混同しやすいので、関係する上限とあわせて表にまとめます。

| 上限 | 値 | かかる場所 | 超えたとき |
|---|---|---|---|
| 1 回の `CopyObject` で写せるコピー元の大きさ | 5 GiB（5,368,709,120 バイト） | コピー元がバケットでも Access Point でも | `InvalidRequest`（実測 2） |
| マルチパートのコピー（`UploadPartCopy`）の 1 パート | 5 MiB〜5 GiB、最大 10,000 パート（[S3 の上限](https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html)） | 5 GiB を超えるファイルを写すとき | パートの指定が拒否される |
| ボリュームへ書くオブジェクト全体 | 50 GiB（[対応表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)） | コピー先が FSx for ONTAP のボリュームのとき。マルチパートのコピーも含む | `CompleteMultipartUpload` で失敗する（`PutObject` での実測は[方向で非対称なサイズ上限](s3-access-point-constraints.md#方向で非対称なサイズ上限)と[検証記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/s3ap-object-size-limits-verification.md)） |
| バケットへ書くオブジェクト全体 | 48.8 TiB（[S3 の上限](https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html)） | コピー先が汎用バケットのとき | - |
| ボリュームから読む大きさ | 上限なし（[対応表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)） | コピー元が FSx for ONTAP のボリュームのとき | - |

`UploadPartCopy` そのものに 50 GiB の上限があるわけではありません。50 GiB は、ボリューム側に置けるオブジェクトの上限です。AWS CLI の `aws s3 cp` と `aws s3 sync` は、コピー元のファイルが 5 GiB を超えると、1 回の `CopyObject` から `UploadPartCopy` を使うマルチパートのコピーへ自動で切り替えます。50 GiB を超えるファイルをバケットからボリュームへ移すときは、ファイルを NFS / SMB でボリュームへ書き込みます（AWS DataSync など）。ボリュームからバケットへ 50 GiB を超えるファイルを写す方向は試していません。クライアントツールでも結果が分かれます。コピー元が 5 GiB を超えるとき、`aws s3api copy-object` と `s5cmd cp` は単一の `CopyObject` で `InvalidRequest` になり、`aws s3 cp` と `rclone copyto` はマルチパートのコピーで成功しました（6 GiB、両方向、各 1 回。[サーバー側コピーとクライアントツール](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns/blob/main/docs/server-side-copy.md)）。

---

### ストレージクラスとコピーのオプションの実測一覧

汎用バケットのストレージクラスごとに、両方向のコピーを 3 つの大きさで確かめました。環境は上の「実機で確かめた範囲」と同じで、2026-11-24 に 1 回ずつ実行しました。所要時間は `aws s3 cp`（6 GiB は 768 パートのマルチパートのコピー）のサンプルで、本番の見積りではありません。中身は、ボリューム側は NFS で読んだファイルの SHA-256、バケット側は取得したオブジェクトの SHA-256 で比べました。

| ストレージクラス | Access Point → バケット | バケット → Access Point（復元なし） | 1 KiB の往復 | 6 GiB: Access Point → バケット | 6 GiB: バケット → Access Point |
|---|---|---|---|---|---|
| S3 Standard（`STANDARD`） | 成功 | 成功 | 成功 | 24 秒 | 130 秒 |
| S3 Reduced Redundancy（`REDUCED_REDUNDANCY`） | 成功 | 成功 | 成功 | 20 秒 | 134 秒、135 秒 |
| S3 Standard-IA（`STANDARD_IA`） | 成功 | 成功 | 成功 | 20 秒 | 223 秒、130 秒 |
| S3 One Zone-IA（`ONEZONE_IA`） | 成功 | 成功 | 成功 | 19 秒 | 134 秒 |
| S3 Intelligent-Tiering（`INTELLIGENT_TIERING`） | 成功 | 成功 | 成功 | 20 秒 | 134 秒 |
| S3 Glacier Instant Retrieval（`GLACIER_IR`） | 成功 | 成功 | 成功 | 22 秒 | 133 秒 |
| S3 Glacier Flexible Retrieval（`GLACIER`） | 成功 | `InvalidObjectState`。迅速取り出し、標準取り出しで復元した後はどちらも成功 | 成功（迅速取り出しで復元した後） | 24 秒 | 132 秒（迅速取り出しで復元した後） |
| S3 Glacier Deep Archive（`DEEP_ARCHIVE`） | 成功 | `InvalidObjectState`。標準取り出し、大容量取り出しで復元した後はどちらも成功 | 成功（標準取り出しで復元した後） | 23 秒 | 131 秒（標準取り出しで復元した後） |

表の読み方を補足します。

- 「バケット → Access Point」で中身が一致したコピーは、どれもコピー先のクラスが `FSX_ONTAP` になりました
- 6 GiB の「バケット → Access Point」で 2 つの値があるのは、2 回実行した結果です。S3 Standard-IA は 130〜223 秒と幅がありました。回数が少ないので、クラスによる差とは読めません
- S3 Standard-IA、S3 One Zone-IA、S3 Glacier Instant Retrieval は、128 KB 未満のオブジェクトも 128 KB として課金されます（[Amazon S3 のストレージクラスの比較](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)）。1 KiB のファイルも写せましたが、料金は 128 KB 分です
- S3 Reduced Redundancy は、AWS が使わないよう勧めているクラスです（[Amazon S3 のストレージクラスの比較](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)）。写せることを確かめただけで、勧めるものではありません
- S3 Intelligent-Tiering は、すぐに読める層（高頻度アクセス）にあるオブジェクトと、作成から 30 日を過ぎて低頻度アクセスの層へ移ったオブジェクトを試しました。低頻度アクセスの層のオブジェクトは、ボリュームの Access Point へ 1 回の `CopyObject` で戻せ、SHA-256 が記録と一致しました（2026-12-31、1 MiB、1 回。コピー先は AD に参加した SVM の WINDOWS タイプの Access Point で、上の表の UNIX タイプとは別）。アーカイブ用の層（Archive Access、Deep Archive Access）と、90 日で移るアーカイブインスタントアクセスの層は、移るまでの日数が足りないので、まだ試していません
- 大きなファイルを写す前に、コピー先のボリュームの空き容量を確かめます。空きが足りないと、`CompleteMultipartUpload` が `InsufficientCapacity` で失敗します。`CompleteMultipartUpload` が `ServiceUnavailable` を返すこともあります

S3 の API が定義するストレージクラスの値のうち、このノートが扱うのは 13 個です（`CopyObject` の `x-amz-storage-class`）。汎用バケットに置けない値も含めて、確かめた範囲を次に並べます。

2026-11-25 に `CopyObject` の API リファレンスを読み直すと、この 13 個のほかに `AWS_BACKUP_WARM` と `AWS_BACKUP_LOW_COST_WARM` も載っていました。この 2 つは試しておらず、用途も確かめていません。

| ストレージクラス | 確かめた範囲 | 確かめていない範囲と理由 |
|---|---|---|
| `STANDARD`、`REDUCED_REDUNDANCY`、`STANDARD_IA`、`ONEZONE_IA`、`GLACIER_IR` | 両方向、1 KiB・8 MiB・6 GiB | なし |
| `INTELLIGENT_TIERING` | 両方向、1 KiB・8 MiB・6 GiB。高頻度アクセスの層だけ | 低頻度アクセス（30 日）、アーカイブインスタントアクセス（90 日）、アーカイブアクセスとディープアーカイブアクセス（任意、90 日と 180 日）。層へ移るまでの日数が要るので、2026-12-24、2027-02-22、2027-05-23 に、層へ移ったオブジェクトをボリュームへ戻せるかを確かめる（[#435](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/435)） |
| `GLACIER` | ボリュームから写す方向は 3 つの大きさ。戻す方向は、復元の後に 1 KiB・8 MiB・6 GiB（迅速）、8 MiB（標準、大容量） | なし |
| `DEEP_ARCHIVE` | ボリュームから写す方向は 3 つの大きさ。戻す方向は、復元の後に 1 KiB・8 MiB・6 GiB（標準）、8 MiB（大容量） | なし |
| `EXPRESS_ONEZONE` | ディレクトリバケットとの間は両方向とも失敗。汎用バケットへ指定すると `InvalidStorageClass` | ディレクトリバケットは、告知が挙げる「汎用バケット」に入らない |
| `OUTPOSTS` | 汎用バケットへ指定すると `InvalidStorageClass` | S3 on Outposts の環境がない。ドキュメントでは、S3 on Outposts の `CopyObject` は同じ Outposts バケットの中だけで、ほかの種類のバケットとの間は非対応（[CopyObject の API リファレンス](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CopyObject.html)） |
| `SNOW` | 汎用バケットへ指定すると `InvalidStorageClass` | Snow のデバイスがない。現行の Snowball Edge は 2025-11-07 から新しい利用者に提供されていない（[availability change](https://docs.aws.amazon.com/snowball/latest/developer-guide/snowball-edge-availability-change.html)） |
| `FSX_ONTAP` | FSx for ONTAP の Access Point へ指定すると成功。バケットへ指定すると `InvalidArgument` | なし |
| `FSX_OPENZFS` | FSx for OpenZFS の Access Point との間を、下の「[FSx for OpenZFS の Access Point との間](#fsx-for-openzfs-の-access-point-との間)」で確かめた | なし |

S3 on Outposts のデータを FSx for ONTAP へ移す経路は、ドキュメントから 2 つ組めます。AWS DataSync（エージェントが要る）で S3 on Outposts から汎用バケットへ移し、そこからサーバー側のコピーで Access Point へ写す経路と、DataSync で S3 on Outposts から FSx for ONTAP（NFS / SMB）へ直接移す経路です（[DataSync で転送できる場所](https://docs.aws.amazon.com/datasync/latest/userguide/working-with-locations.html)）。どちらも試していません。

ストレージクラス以外の指定と、汎用バケット以外のコピー先も確かめました。

| 確かめたこと | 結果 |
|---|---|
| Access Point → 汎用バケット、`--storage-class` に `EXPRESS_ONEZONE`、`OUTPOSTS`、`SNOW` | `InvalidStorageClass` |
| Access Point → 汎用バケット、`--storage-class FSX_ONTAP` | `InvalidArgument`（FSX_ONTAP is not allowed.） |
| バケット → Access Point、`--storage-class FSX_ONTAP` | 成功。`FSX_ONTAP` を明示してもよい |
| バケット → Access Point、`--storage-class` に `STANDARD_IA`、`GLACIER_IR` | `InvalidStorageClass` |
| Access Point → 別の Access Point、`--storage-class FSX_ONTAP` | 成功 |
| Access Point → S3 Express One Zone のディレクトリバケット | `InternalServerError`（3 回とも） |
| S3 Express One Zone のディレクトリバケット → Access Point | `InvalidArgument`（Invalid copy source header） |
| 対照: 汎用バケットとディレクトリバケットの間（タグのないオブジェクト） | 両方向とも成功。タグの付いたオブジェクトは、ディレクトリバケットへは `NotImplemented` |
| バージョニングと SSE-KMS（AWS マネージドキー）を有効にしたバケットの古いバージョン → Access Point（`?versionId=` を指定） | 成功。古いバージョンの中身が写り、コピー先の暗号化は `aws:fsx` |
| Access Point → バージョニングと SSE-KMS を有効にしたバケット | 成功。コピー先は `aws:kms` で、新しいバージョンができた |
| Access Point → バケット、`--server-side-encryption` に `AES256`、`aws:kms` | どちらも成功し、指定した暗号化になった |
| バケット → Access Point、`--server-side-encryption aws:fsx` | 成功（`AES256` は `InvalidArgument`） |
| タグ（既定の `COPY`） | バケット → Access Point、Access Point → バケットのどちらでも、コピー元のタグが写った |
| タグ（`--tagging-directive REPLACE`）、バケット → Access Point | 成功。指定したタグに置き換わった |
| ユーザー定義のメタデータ（`--metadata-directive REPLACE`） | 両方向とも成功。Access Point 側でも `HeadObject` がメタデータと Content-Type を返した |
| `--checksum-algorithm SHA256` | どちらのコピー先でも成功。バケットは `ChecksumSHA256` を返し、Access Point は返さなかった |
| `--copy-source-if-match`（Access Point のオブジェクトの ETag） | 正しい ETag で成功、違う ETag で `PreconditionFailed` |
| `UploadPartCopy` の `--copy-source-range`、Access Point → バケット、2 パート | 成功。中身が一致 |

復元が終わるまでの時間は、次のとおりでした（どれも 2026-11-24 に要求、各 1 回。大きさは表の列のとおり）。迅速取り出しと大容量取り出しは、バケットの Amazon EventBridge 通知（Object Restore Initiated と Object Restore Completed）の時刻で測りました。6 GiB の迅速取り出しは 69 秒でした。S3 Glacier Deep Archive の 1 KiB と 6 GiB の標準取り出しも EventBridge の時刻で測りました。それ以外の標準取り出しの時間は、状態を確かめた時刻から求めた幅です。

| クラスと取り出し | 復元にかかった時間 | ドキュメントの目安 |
|---|---|---|
| S3 Glacier Flexible Retrieval、迅速 | 70 秒 | 1〜5 分 |
| S3 Glacier Flexible Retrieval、標準 | 1 時間 22 分〜4 時間 30 分の間 | 3〜5 時間 |
| S3 Glacier Flexible Retrieval、大容量 | 5 時間 34 分 | 5〜12 時間 |
| S3 Glacier Deep Archive、標準（8 MiB） | 7 時間 43 分〜10 時間 51 分の間 | 12 時間以内 |
| S3 Glacier Deep Archive、標準（1 KiB） | 8 時間 01 分 | 12 時間以内 |
| S3 Glacier Deep Archive、標準（6 GiB） | 8 時間 14 分 | 12 時間以内 |
| S3 Glacier Deep Archive、大容量（8 MiB） | 36 時間 13 分 | 48 時間以内 |

大容量取り出しで復元した S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive のオブジェクトも、ボリュームへ戻せ、中身が一致しました。S3 Glacier Deep Archive の 3 つ（1 KiB、8 MiB、6 GiB）は、どれも戻したファイルを NFS で読んだ SHA-256 が元のファイルと一致し、コピー先のクラスは `FSX_ONTAP` でした。

S3 Express One Zone のディレクトリバケットとの間のコピーは、What's New とユーザーガイドが挙げる「汎用バケット」の範囲の外で、今回は両方向とも失敗しました。ディレクトリバケットとの間でデータを動かすなら、汎用バケットを経由します。

### FSx for OpenZFS の Access Point との間

Amazon FSx for OpenZFS のボリュームに付けた S3 Access Points でも、FSx for ONTAP と同じく、バケットとの間、別の Access Point との間、ストレージクラス、6 GiB のコピーを確かめました。環境は、2026-11-24 に `ap-northeast-1` に作った `SINGLE_AZ_HA_2`（SSD 64 GiB、160 MBps）のファイルシステムの子ボリュームです。Access Point のファイルシステムユーザーは POSIX の UID 0、GID 0 にしました。確認の後、ファイルシステムは削除しました。

FSx for OpenZFS で S3 Access Points を付けられるのは、HA の構成（Single-AZ (HA) と Multi-AZ）のボリュームだけです（[Access points restrictions](https://docs.aws.amazon.com/fsx/latest/OpenZFSGuide/access-point-restrictions-limitations-naming-rules.html)）。2026-11-24 時点の `ap-northeast-1a` では、SSD の `SINGLE_AZ_HA_1` は作成できず、`SINGLE_AZ_HA_2` は作成できました。

| 確かめたこと | 結果 |
|---|---|
| バケット → FSx for OpenZFS の Access Point（8 MiB） | 成功。コピー先のクラスは `FSX_OPENZFS`、暗号化は `aws:fsx` |
| FSx for ONTAP の Access Point → FSx for OpenZFS の Access Point（8 MiB） | 成功。中身が一致 |
| FSx for OpenZFS の Access Point → FSx for ONTAP の Access Point（8 MiB） | 成功。コピー先のクラスは `FSX_ONTAP` |
| FSx for OpenZFS の Access Point → バケット、汎用バケットの 8 つのクラス | 8 つとも成功 |
| バケット → FSx for OpenZFS の Access Point（復元なし） | すぐに読める 6 つのクラスから成功。`GLACIER` と `DEEP_ARCHIVE` は `InvalidObjectState`。`GLACIER` は迅速取り出しで復元した後に成功 |
| FSx for OpenZFS の Access Point への `--storage-class` | `FSX_OPENZFS` は成功。`FSX_ONTAP` と `STANDARD` は `InvalidStorageClass` |
| バケットへ `--storage-class FSX_OPENZFS` | `InvalidArgument`（FSX_OPENZFS is not allowed.） |
| FSx for OpenZFS の Access Point への暗号化 | `aws:fsx` は成功。`AES256` は `InvalidArgument` |
| 6 GiB（`aws s3 cp`、マルチパートのコピー） | FSx for ONTAP → FSx for OpenZFS が 108 秒、バケット（`GLACIER_IR`）→ FSx for OpenZFS が 113 秒、復元した `GLACIER` → FSx for OpenZFS が 109 秒、FSx for OpenZFS → バケットが 69 秒。NFS で読んだ SHA-256 がすべて一致 |
| 6 GiB を 1 回の `CopyObject` で | バケットをコピー元にすると、すぐに `InvalidRequest`。FSx for OpenZFS の Access Point をコピー元にすると、23〜72 秒後に接続が閉じられ、オブジェクトはできなかった（3 回） |
| ファイルの属性 | コピー先のファイルの所有者は 0:0、モードは 644 になった。所有者は、Access Point に設定したユーザー |
| タグとユーザー定義のメタデータ | コピー元のタグが写り、`--metadata-directive REPLACE` も成功 |

1 回の `CopyObject` で 5 GiB を超えたときの返り方は、FSx for ONTAP（すぐに `InvalidRequest`）と FSx for OpenZFS（接続が閉じられる）で違いました。どちらもオブジェクトはできないので、5 GiB を超えるファイルは、コピー元によらず `UploadPartCopy` で写します。

FSx for OpenZFS について、選ぶ前に知っておく点は次のとおりです（[What is Amazon FSx for OpenZFS?](https://docs.aws.amazon.com/fsx/latest/OpenZFSGuide/what-is-fsx.html)、[Managing volumes](https://docs.aws.amazon.com/fsx/latest/OpenZFSGuide/managing-volumes.html)）。

- ファイルのプロトコルは NFS（v3、v4.0、v4.1、v4.2）で、SMB と iSCSI はありません。S3 API は S3 Access Points で使います
- デプロイの単位はファイルシステムで、その中にボリュームを階層で作ります。ボリュームごとに、容量の上限、圧縮、NFS のエクスポート、ユーザーとグループのクォータを分けられます
- FSx for ONTAP の SVM（ストレージ仮想マシン）にあたる単位はありません。1 つのファイルシステムを複数の利用者で分けるときは、ボリュームと NFS のエクスポートで分けます。管理用のエンドポイントや、Active Directory への参加を利用者ごとに分けることはできません

---

### 容量プールに置いたままにするか、バケットへ移すかの判断

アクセス頻度の低いファイルの保管料金を下げるとき、最初の選択肢はボリュームの階層化です。階層化ポリシーを設定したボリュームでは、データが SSD から容量プールへ自動で移ります。`AUTO` では設定した日数のあいだアクセスされなかったデータが移り（SSD の使用率が 50% を超えているときだけ）、`ALL` ではアクセスの有無に関わらず移ります。SSD は確保した量に課金されるので、保管料金が下がるのは、空いた分だけ SSD の確保容量を小さくしたときです。新しく作るファイルシステムでは、よく読まれるデータに合わせて SSD を見積もります。第 2 世代と第 3 世代のファイルシステムは、作った後に SSD の確保容量を減らせます。第 1 世代は増やすことしかできません。サーバー側コピーでバケットへ移すのは、容量プールの保管料金よりさらに下げたい場合や、バケット側の機能が要る場合です。

東京リージョン（ap-northeast-1）の保管料金です（保管料金は 2026-11-24、容量プールの読み取りと書き込みのリクエスト料金は 2026-11-25 に Price List API で取得）。FSx for ONTAP の SSD は確保した量に、容量プールと S3 は使った量に課金されます。

| 置き場所 | 保管料金（GB-月） | 読み書きで加わる料金 | 最小保管期間 |
|---|---|---|---|
| FSx for ONTAP の SSD（Single-AZ / Multi-AZ） | $0.150 / $0.300 | なし | なし |
| FSx for ONTAP の容量プール（Single-AZ / Multi-AZ） | $0.0238 / $0.0476 | 読み取り $0.00037 / 1,000 リクエスト、書き込み $0.0047 / 1,000 リクエスト | なし |
| S3 Standard（最初の 50 TB） | $0.025 | GET や PUT などのリクエスト料金 | なし |
| S3 Standard-IA | $0.0138 | リクエスト料金と、GB あたりの取り出し料金 | 30 日 |
| S3 Glacier Instant Retrieval | $0.005 | リクエスト料金と、GB あたりの取り出し料金 | 90 日 |
| S3 Glacier Deep Archive | $0.002 | 復元のリクエスト料金と、GB あたりの取り出し料金 | 180 日 |

Single-AZ の容量プールの保管料金は、S3 Standard の最初の 50 TB と同じくらいです（50 TB を超えると S3 Standard は $0.024、500 TB を超えると $0.023 に下がります。2026-12-10 の価格リスト）。Multi-AZ の容量プールは、S3 Standard の約 1.9 倍、S3 Glacier Deep Archive の約 24 倍です。容量プールに置いたままにする場合と、サーバー側コピーでバケットへ移す場合では、次の点が変わります。

| 観点 | 容量プールに置いたまま | サーバー側コピーでバケットへ移す |
|---|---|---|
| ファイルのパスと読み方 | 変わらない。利用者はこれまでどおり NFS / SMB で読める | バケットのオブジェクトになる。ファイルとして読むには、ボリュームへ戻す |
| 所有者、パーミッション、更新時刻 | 残る | 引き継がれない。中身だけが写る |
| スナップショット、SnapMirror、バックアップ | ボリュームの機能を続けて使える | バケット側で別に設計する（バージョニング、レプリケーション、S3 Object Lock など） |
| 移すときの作業 | 階層化ポリシーを設定する。データ自体は自動で移る。SSD の料金を下げるには、SSD の確保容量の見直しも要る | 対象の選別、コピー、照合、元のファイルの削除を、利用者が組む |
| 読み戻し | ファイルとして読める。読み取りのリクエスト料金がかかり、SSD より遅くなる可能性がある（測っていない）。`AUTO` では、ランダムに読まれたデータが SSD に戻る | S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive からは、復元を待ってから戻す |
| 保管料金 | Single-AZ で S3 Standard と同じくらい。Multi-AZ はその約 2 倍 | S3 Glacier Deep Archive なら、Single-AZ の容量プールの約 12 分の 1、Multi-AZ の約 24 分の 1 |
| バケット側の機能 | 使えない。Access Point の側には、S3 Lifecycle もイベント通知もない | S3 Lifecycle、S3 Object Lock、イベント通知、レプリケーションを使える |
| SSD の使用量 | メタデータは SSD に残る | 元のファイルをボリュームから消すと、SSD と容量プールの使用量が減る。SSD の料金が下がるのは、確保容量を小さくしたとき |

容量プールに置いたままにするのは、次の場合です。

- 読まれる可能性が残っている場合
- ファイルのパスやアクセス権を保ちたい場合
- スナップショットやバックアップを続けたい場合
- データ量に対して、保管料金の差が小さい場合

サーバー側コピーでバケットへ移すのは、次の場合です。

- データ量が大きく、容量プールとの保管料金の差が、コピー、照合、復元の運用の手間より大きい場合。S3 Glacier Deep Archive との差は、1 TiB あたり月約 $22（Single-AZ）、月約 $47（Multi-AZ）です
- 180 日より長く残し、読み戻すことがまれな場合
- S3 Lifecycle、S3 Object Lock、レプリケーション、イベント通知など、バケット側の機能が要る場合
- ファイルシステムを小さくする、または廃止する場合

どちらを選ぶ場合も、容量プールのデータは、繰り返し読まれると読み取りのリクエスト料金がかかります。読まれ方を測ってから判断します。

参考:

- [Volume storage capacity（FSx for ONTAP ユーザーガイド、階層化ポリシー）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)
- [Amazon FSx for NetApp ONTAP の料金](https://aws.amazon.com/fsx/netapp-ontap/pricing/)
- [Amazon S3 の料金](https://aws.amazon.com/s3/pricing/)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [階層化が常に安くなるとは限らない理由](../../cost/notes/provisioned-versus-consumed.md#階層化が常に安くなるとは限らない理由)
- [外部ツールのアーカイブと容量プール階層の順序](../../cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)

---

### 直接読むか、コピーするかの判断

先に、読む側が対応しているプロトコルで分けます。

| 読む側 | 第一の選択肢 | コピーが要る場合 |
|---|---|---|
| S3 API で読み、Access Point のエイリアスか ARN を指定できる（Athena、Glue、Bedrock Knowledge Bases、SageMaker など） | Access Point を直接読む | バケット側の機能（Lifecycle、イベント通知、Macie、バージョニング、レプリケーション）が要るとき |
| NFS / SMB でしか読めない（物理装置、既存の業務アプリ、Windows のクライアント） | ボリュームをマウントする | 正本がバケットにあり、そのデータを装置の近くのボリュームへ写す必要があるとき |
| 別のファイルシステムや別のアカウント | FlexCache、SnapMirror、Access Point ポリシーでの共有 | ボリューム全体ではなく、選んだファイルだけを写したいとき |

サーバー側コピーは、ファイル単位で、ファイルの属性を写さず、変更分だけを送る増分の仕組みもありません。SnapMirror のような整合性のあるボリュームの複製や、FlexCache のような読まれた分だけを持つキャッシュとは、使う場面が違います。

---

### 新規の利用者と既存の利用者の用途

「新規」は、これから FSx for ONTAP を入れる利用者、「既存」は、すでにボリュームを運用している利用者です。根拠の列の「実測」は上の表の番号、「文書」はユーザーガイドか What's New、「推測」は測っていないものです。

| # | 用途 | 主な利用者 | 方向 | これまでの方法 | 確かめる制約 | 根拠 |
|---|---|---|---|---|---|---|
| 1 | アクセスの少ないファイルを S3 Glacier Deep Archive へ退避する | 既存 | Access Point → バケット | クライアントで取得して再アップロード、または外部のアーカイブツール | 容量プールの保管料金で足りるかを先に確認する（[判断](#容量プールに置いたままにするかバケットへ移すかの判断)）。属性が写らない（実測 4）。ボリューム側の削除は別の操作。最小保管期間 180 日 | 実測 7、文書 |
| 2 | 退避したファイルをボリュームへ戻す | 既存 | バケット → Access Point | 復元後にクライアントで取得して書き込み | 先にバケット側で `RestoreObject`。Access Point の側は `RestoreObject` 非対応 | 実測 7、文書 |
| 3 | データレイクのバケットにあるデータを、NFS / SMB の業務アプリへ渡す | 新規、既存 | バケット → Access Point | マウントしたホストで `aws s3 sync` | 所有者はコピー先 Access Point のユーザーになる（実測 4）。アプリが期待する所有者は別に設定する | 実測 1、4 |
| 4 | 移行の初期投入（バケットにある過去のデータを入れる） | 新規 | バケット → Access Point | DataSync、マウントしたホストでのコピー | NTFS の ACL など属性が要るなら DataSync の側。属性が要らなければマウント用のホストが要らない | 実測 1、3、4 |
| 5 | 処理結果をバケットへ公開し、イベント通知や Lifecycle に載せる | 既存 | Access Point → バケット | クライアントで取得して再アップロード | Access Point の側にイベント通知はないので、コピーのきっかけは定期実行か、書き込んだアプリからの呼び出し | 実測 1、文書 |
| 6 | 別のファイルシステム、別のアカウントへ選んだファイルを渡す | 既存 | Access Point → Access Point | NFS で両方をマウントしてコピー | 同じリージョンだけ。アカウントをまたぐ場合は、コピー元とコピー先の両側の IAM と Access Point ポリシーで許可が要る。アカウントをまたぐコピーは測っていない | 実測 1、文書 |
| 7 | 開発・テスト用のボリュームへ、選んだデータを写す | 既存 | Access Point → Access Point | NFS でのコピー | ボリューム全体なら FlexClone を検討する。FlexClone は元のボリュームとブロックを共有するので、変更した分だけ容量を使う。個人情報の匿名化は別の工程 | 実測 1、推測 |
| 8 | 大きなメディアファイルを配信・保管用のバケットへ送る | 既存 | Access Point → バケット | クライアントで取得して再アップロード | 5 GiB を超えるとマルチパートのコピーが要る（実測 2、3） | 実測 2、3 |
| 9 | アプリがボリュームに出すログやダンプを、分析・保管用のバケットへ送る | 既存 | Access Point → バケット | cron と AWS CLI | 新しいファイルの検出は一覧の走査になる。FSx for ONTAP のバックアップの代わりにはならない | 実測 1、文書 |
| 10 | 大量のファイルをまとめてコピーする | 新規、既存 | 両方向 | 自作のスクリプト | S3 Batch Operations の Copy ジョブが使えた（実測 5、6）。ジョブで写せるのは 1 件 5 GB まで、コピー元とコピー先はそれぞれ 1 つ（[Batch Operations の制限](https://docs.aws.amazon.com/AmazonS3/latest/userguide/batch-ops-copy-object.html)）。マニフェストは `ListObjectsV2` の結果から作った | 実測 5、6、文書 |

用途 1 と 2 を組み合わせると、ボリュームを作業場所、S3 Glacier 系のクラスを長期の保管場所にして、ファイルを行き来させる運用ができます。ファイルの一覧と、どのファイルをどこへ移したかの記録は、利用者が持つことになります。[ファイルポータルと既存の実装](#ファイルポータルと既存の実装)の節も参照してください。

退避した後にボリュームのファイルを消すときは、次の順で確かめます。

1. 写す前に、ファイルごとにパス、大きさ、更新時刻、所有者、モード、SHA-256 を記録する。戻したときに属性を付け直すのにも使う
2. 写した後、バケットの `HeadObject` が返す大きさを、写す前に記録した大きさと比べる。ETag は中身の MD5 ではなく、ボリューム側にはチェックサムが保存されない（[対応表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)）ので、中身の一致は、ボリュームのファイルとバケットのオブジェクトの SHA-256 を自分で比べて確かめる
3. 確認できたファイルだけを消す。スナップショットが消したファイルのブロックを持っている間は、容量は空かない

この手順を担う既存の製品と、S3 API だけで組む場合の流れと組み合わせ方は、[アーカイブ用のクラスへ移す仕組みの比較](../../../reference/comparison/archive-tiering-library-options.md)にまとめました。業界ごとの用途と、連携できる AWS サービスは、[ファイルを S3 Glacier 系へ移してボリュームから取り除く用途と連携先](archive-use-cases-and-integrations.md)にあります。

マルチパートのコピーが途中で止まると、パートが残ります。バケット側に残ったパートは S3 Lifecycle の不完全なマルチパートアップロードの削除で、ボリューム側に残ったパートは `AbortMultipartUpload` で片付けます。対応表は、中断したパートがファイルシステムの使用量に数えられると書いています。

コピー先のバケットに S3 Object Lock の既定の保持期間が設定されていると、写したオブジェクトにもその保持期間がかかり、期間中は消せません。保持の設計は、法令や規制の判断ではなく、システム設計上の考慮として扱い、保持期間を名指しした承認を取ってから設定してください。

退避先のバケットについては、次の項目を設計の段階で決めておきます。いずれもシステム設計上の確認事項で、法令や規制への適合の判断ではありません。

| 項目 | 決めること |
|---|---|
| 保管場所 | バケットのリージョン。コピーは同じリージョンの中だけ |
| 暗号化 | バケットの既定の暗号化（SSE-S3 か SSE-KMS）。SSE-KMS なら、コピーを呼ぶ側に鍵の権限が要る |
| アクセス制御 | バケットポリシーと、Block Public Access の設定 |
| 保持 | S3 Lifecycle による削除の時期。S3 Object Lock を使うかどうかは、保持期間を名指しした承認を取ってから |
| 記録 | 誰がいつ写し、戻したかを残す方法（AWS CloudTrail のデータイベントなど） |

### 取り込みの用途ごとの、これまでの方法と確かめていない範囲

バケットからボリュームへの取り込みの用途を、これまでの方法と、確かめていない範囲で整理します。「これまで」は、この機能より前の方法を整理したもので、調査にもとづくものではありません。確かめたことは、上の「[実機で確かめた範囲](#実機で確かめた範囲)」と「[ストレージクラスとコピーのオプションの実測一覧](#ストレージクラスとコピーのオプションの実測一覧)」にあります。

| 用途 | 例 | これまで | 確かめていないこと |
|---|---|---|---|
| 退避したファイルをボリュームへ戻す | 再解析や監査の依頼で、S3 Glacier 系のクラスへ退避したファイルを、NFS / SMB のアプリが読める場所へ戻す | 復元した後、クライアントで取得して書き込む | S3 Glacier Deep Archive の大容量取り出しは、8 MiB だけ確かめた（2026-11-26。1 KiB と 6 GiB は未確認）。S3 Intelligent-Tiering のアーカイブ用の層 |
| バケットにあるデータを、NFS / SMB でしか読めない装置やアプリへ渡す | データレイクのバケットにある走行ログを、再生する装置に読ませる（次の節の例） | ボリュームをマウントしたホストで `aws s3 sync` を回す。または AWS DataSync のタスクを作る | 小さなファイルを大量に写したときのリクエストレート。FlexCache の元のボリュームへ写したファイルが、Cache から読めるまでの時間 |
| 移行の初期投入 | 過去のデータがバケットにあり、新しいボリュームへ入れる | DataSync、またはマウントしたホストでのコピー | 並列に写したときのスループットと、大量のデータでの所要時間。NTFS の ACL を持つボリューム（このノートの測定は UNIX セキュリティスタイルだけ） |
| 大量のファイルをまとめて写す | 退避したファイルの一覧から、対象を指定して戻す | 自作のスクリプト | ジョブで写せるのは 1 件 5 GB まで（ドキュメントの記述）。数万件以上のジョブの所要時間 |

---

### S3 が正本で、ファイルとしての性能が欲しい構成

[S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) は、S3 API で集めたデータを、FlexCache を通して NFS / SMB で読ませる構成を扱います。このリポジトリの基準構成では、正本は FSx for ONTAP のボリューム（Origin）で、S3 Access Points は書き込みの入口です。正本が汎用バケットにある形は、比較の対象や、移行の出発点として出てきます。サーバー側コピーで変わるのは、正本がバケットにある形での、ボリュームへのデータの取り込み方です。

下の表のユースケースと試算は、S3-Burst-on-ONTAP-Files の [architecture.md](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/architecture.md) と [finops-s3-vs-s3ap.md](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/comparison/finops-s3-vs-s3ap.md) にあるものです。試算は ap-northeast-1、2026-08-09 取得の単価による計算で、実測ではありません。「コピーで変わること」は、すべて推測です。

HiL の例の出典は、AWS の記事「[Accelerating HiL Testing for AV/ADAS with a Hybrid Cloud Approach – AWS and NetApp](https://aws.amazon.com/blogs/industries/accelerating-hil-testing-for-av-adas-with-a-hybrid-cloud-approach-aws-and-netapp/)」です。この記事は、必要なデータをオンプレミスの NetApp ストレージへ一度だけ送って再利用する構成で、egress 費用を年間最大 75% 減らせるとしています。試算の条件は、テストリグ 8 台、初回の転送が約 400 TB です（記述を 2026-12-21 に確認）。これは AWS の記事に書かれた試算で、このリポジトリで測った値ではありません。記事の送り先はオンプレミスの NetApp ストレージで、FSx for ONTAP ではなく、サーバー側コピーにも FlexCache にも触れていません。サーバー側コピーが同じ課題に使えるというのは推測です。

| ユースケース | 読む側 | オブジェクトの大きさ（試算の前提） | 正本がバケットにあるときのこれまでの取り込み | コピーで変わること（推測） |
|---|---|---|---|---|
| 自動車の AV / ADAS の HiL（Hardware-in-the-Loop）テスト。走行ログとセンサーデータをテストベンチで再生する | AWS の外に置いた物理のテストベンチ（NFS / SMB） | 約 1 MiB、月 2,000 万件 | DataSync | DataSync のタスクと中継のホストなしで、バケットから Origin へ写せる。1 件が 5 GiB より小さいので 1 回の `CopyObject` で足りる。月 2,000 万件のリクエスト料金と所要時間、写したファイルが Cache から読めるまでの時間は測っていない |
| EDA / CAE。設計ジョブの入出力 | HPC のジョブ（NFS） | 約 256 KiB、月 6,000 万件 | DataSync | 小さなファイルが多いので、1 件 1 リクエストの料金と、Access Point のリクエストレートの上限が先に問題になりうる |
| メディア / VFX のレンダリング素材 | 制作端末、レンダリングノード（SMB / NFS） | 約 500 MiB、月 5 万件 | DataSync | 5 GiB を超える素材はマルチパートのコピー（実測 3）。50 GiB を超える素材は Access Point へ写せない |
| ゲノム解析のシーケンサー出力 | HPC クラスタ（NFS） | 約 8 MiB、月 200 万件 | DataSync | 5 GiB を超える BAM / FASTQ はマルチパートのコピー。S3 Glacier 系に退避済みのデータは、先に復元が要る |
| 車載 / IoT のテレメトリ | 解析ジョブ | 約 64 KiB、月 3 億件 | DataSync（比較対象） | 小さなファイルが多く、コピーのリクエスト料金が DataSync の転送料金を上回る可能性がある |
| AWS の外の利用者が同じデータを繰り返し読む | AWS の外のクライアント | 4 MiB、20 TiB を月 30 回 | DataSync で全量を写す案 | 全量を写す手段に、コピーが加わる。読まれた分だけを持ち込む FlexCache の性質は変わらない |
| 石油・ガス、製造の品質検査、医療画像、IoT / エッジ、リモートワーク | NFS / SMB の端末 | 試算なし | 記述なし | 判断する材料がない |

HiL テストを例に、取り込みの経路を比べます。

| 経路 | 正本 | テストベンチへの渡し方 | 向いている場面 |
|---|---|---|---|
| 基準構成 | Origin のボリューム。走行ログは Access Point へ `PutObject` で集める | FlexCache の Cache を NFS / SMB で読む | 新しく収集の経路を作れる |
| バケットが正本、コピーで取り込む | 汎用バケット | 必要なログだけを Origin へ `CopyObject` し、FlexCache で配る | 収集はすでにバケットへ流れていて、変えられない |
| バケットが正本、DataSync で取り込む | 汎用バケット | DataSync のタスクで Origin へ写し、FlexCache で配る | ファイルの属性やスケジュールの管理を DataSync に任せたい |
| バケットが正本、Amazon S3 Files で読む | 汎用バケット | S3 Files を NFSv4.1 / v4.2 でマウントする | 読む側が AWS 上の Linux で、マウントヘルパーを入れられる |

S3-Burst-on-ONTAP-Files は、HiL のテストベンチが NFSv3 に固定された AWS の外の装置である前提で、S3 Files を「要件を満たさない」としています。この前提が自分の環境で成り立つかを先に確かめてください。S3 Files の速さと月額は、[S3 Files の実測の記事](https://hakobiya.hatenablog.com/entry/fsxn-s3files-value-measured)にあります。

---

### オンプレミスの ONTAP での運用からの置き換え

オンプレミスの ONTAP から Amazon S3 の保管料金の安いストレージクラスへデータを移す方法として、NetApp のドキュメントには、ONTAP の機能と NetApp のクラウドサービスの組み合わせが載っています（2026-11-25 時点のドキュメントの記述で、このノートでは試していない）。方法によって、写す単位、選べるストレージクラス、データが通る経路が違います。

| オンプレミスでの運用 | 写す単位、選べるクラス、目的 | FSx for ONTAP とサーバー側コピーでの扱い | 出典 |
|---|---|---|---|
| FabricPool（ONTAP の機能）と、それを設定する NetApp Cloud Tiering で、使われていないブロックを Amazon S3 へ階層化する | ブロック。S3 Standard に置き、ライフサイクルの規則で S3 Standard-IA、S3 One Zone-IA、S3 Intelligent-Tiering、S3 Glacier Instant Retrieval の 4 つへ移せる。S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive は選べない。ファイルからは透過的 | FSx for ONTAP では容量プールの階層化が同じ目的に使える。ファイル単位でクラスを選ぶコピーとは別の層 | [FabricPool の要件](https://docs.netapp.com/us-en/ontap/fabricpool/requirements-concept.html)、[Cloud Tiering の S3 のストレージクラス](https://docs.netapp.com/us-en/data-services-cloud-tiering/reference-aws-support.html) |
| SnapMirror Cloud（ONTAP の機能）と、それを使う NetApp Backup and Recovery（旧 Cloud Backup）で、オブジェクトストレージへバックアップする | ボリュームのスナップショットのバックアップ。S3 Standard に作られ、30 日後に S3 Standard-IA へ移る。ONTAP 9.10.1 以降は、アーカイブ用のクラスを選ぶと、指定した日数の後に S3 Glacier Flexible Retrieval か S3 Glacier Deep Archive へ移る。アーカイブ用のクラスにあるバックアップは、復元の前に取り出しが要る | FSx for ONTAP では、バックアップと SnapMirror がボリューム単位の保護に使える。コピーはボリュームの保護手段ではない | [SnapMirror Cloud の概要](https://docs.netapp.com/us-en/ontap/concepts/snapmirror-cloud-backups-object-store-concept.html)、[Backup and Recovery のアーカイブ用のクラス](https://docs.netapp.com/us-en/data-services-backup-recovery/prev-reference-aws-archive-storage-tiers.html) |
| NetApp Copy and Sync（旧 Cloud Sync）で、NFS / SMB のファイルを S3 へ同期する | ファイル。S3 Standard、S3 Intelligent-Tiering、S3 Standard-IA、S3 One Zone-IA、S3 Glacier Instant Retrieval、S3 Glacier Flexible Retrieval、S3 Glacier Deep Archive の 7 つから選べる。データブローカー（AWS などの仮想マシンか、Linux のホスト）がファイルを読んで書き、最初のコピーの後はスケジュールに従って変更を同期する | ファイルを選んで移す処理は、サーバー側コピーでも行える。サーバー側コピーでは、データはコピーを指示したクライアントを通らない。スケジュールと変更の同期は含まない | [Copy and Sync の対応する同期関係](https://docs.netapp.com/us-en/data-services-copy-sync/reference-supported-relationships.html)、[同期関係の作成](https://docs.netapp.com/us-en/data-services-copy-sync/task-creating-relationships.html) |
| 外部のデータ管理ツールで、ファイル単位にアーカイブする | 最終アクセス日時などで選び、元のパスから読み戻せるようにする | コピーで置き換えられるのは移動の部分だけ。選別、元のパスからの読み戻し、メタデータの管理はコピーに含まれない | [AWS Storage Blog の製造業の事例](https://aws.amazon.com/blogs/storage/cost-optimized-file-storage-with-amazon-fsx-for-netapp-ontap-and-komprise/)、[アーカイブと階層化の順序](../../cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md) |
| ONTAP S3 のマルチプロトコル（NAS バケット）で、NAS のデータを S3 API のアプリに見せる | 分析・機械学習から、コピーせずに読む | FSx for ONTAP では S3 Access Points が同じ目的の機能。サーバー側コピーは、これに、Access Point とバケットの間でデータを移す手段を加える | [ONTAP S3 マルチプロトコル](https://docs.netapp.com/us-en/ontap/s3-multiprotocol/) |
| オンプレミスから SnapMirror で FSx for ONTAP へ移し、その後アーカイブする | 段階的な移行とアーカイブ | 移したボリュームの Access Point から、バケットの各クラスへコピーできる。この流れを手順として公開した事例は見つかっていない | [SnapMirror による移行](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) |

この表の NetApp のサービスと外部ツールは、公開されたドキュメントと事例に出てくるものとして名前を挙げています。推奨ではなく、このノートでは試していません。

---

### 連携する AWS サービスと外部ツール

「Access Point での動作」の列は、FSx for ONTAP の Access Point で動くことを、出典か実測で確かめたかどうかです。

| サービス、ツール | コピーとの関係 | Access Point での動作 | 出典、補足 |
|---|---|---|---|
| AWS CLI、AWS SDK | コピーを呼ぶ | 実測 1〜4 | `aws s3 cp` は 5 GiB を超えると自動でマルチパートのコピーになる |
| S3 Batch Operations | 大量のコピーをジョブにする | 実測 5、6 | マニフェストの作成、IAM ロール、完了レポートの置き場所は利用者が用意する |
| AWS Lambda | コピーを呼ぶ処理 | 同じ Access Point の中は記録あり | Lambda から同じ Access Point の中で `copy_object` を呼ぶ実装が、[FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) のファイルポータルにある。バケットとの間のコピーを Lambda から呼ぶ形は、AWS CLI と同じ API なので組める（推測） |
| AWS Step Functions | コピーの順序、再試行、記録 | 測っていない | 同じリポジトリの [大量バッチ処理のガイド](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/large-batch-processing-guide.md) は、1,000 件を超える処理で Distributed Map への移行を勧めている。目的は処理の並列化で、コピーではない <!-- spoke-checked: copyobject --> |
| Amazon EventBridge Scheduler | 定期的なコピーのきっかけ | 該当なし | Access Point の側にイベント通知がないので、定期実行が起点になる |
| AWS DataSync | 別の転送の仕組み | 該当なし | ファイルの属性を保つ移行や、スケジュールの管理が要るときの選択肢 |
| AWS Transfer Family | 外部とのファイル受け渡しの入口 | 文書 | [Transfer Family と S3 Access Points](https://docs.aws.amazon.com/transfer/latest/userguide/fsx-s3-access-points.html)。バケットで受けたデータを共有領域へ写す後段にコピーを置ける（推測） |
| Amazon Athena、AWS Glue | Access Point を直接読む | 文書 | [Athena のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-query-data-with-athena.html)。コピーは要らない |
| Amazon Bedrock Knowledge Bases | Access Point をデータソースにする | 文書 | [RAG のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html)。コピーは要らない |
| Amazon Macie | バケットの機密データの検出 | 対象外の記録あり | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) の記録は、Macie がストレージクラス `FSX_ONTAP` のオブジェクトを対象外にすると整理している。検査が要るならバケットへのコピーが前提になる（推測） |
| S3 Lifecycle | バケットへ写した後のクラスの移動、期限切れの削除 | バケット側の機能 | コピーの時点でクラスを指定できる（実測 7）ので、S3 Lifecycle による移動を待たずに、オブジェクトを S3 Glacier 系のクラスへ置ける |
| AWS CloudTrail | コピーの記録 | データイベントは記録あり | Access Point 経由の操作が S3 のデータイベントとして記録されることは、[制約ノート](s3-access-point-constraints.md)と [FSx-for-ONTAP-Observability-integrations の記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/integrations/grafana/docs/en/cloudtrail-trigger-alternative.md)にある。`CopyObject` がコピー元とコピー先のどちらのイベントとして出るかは測っていない <!-- spoke-checked: cloudtrail --> |
| AWS CLI、s5cmd、rclone | コピーを呼ぶ | 実測の記録あり | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns の記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns/blob/main/benchmarks/records/2026-11-24-client-tools-stage3.md#サーバー側コピーの結果)は、2026-11-24 に 256 MiB のバケット → Access Point のコピーを確かめている。`aws s3 cp` は `UploadPartCopy` のマルチパートのコピーを、s5cmd はサーバー側のコピーを行った。rclone は既定で `X-Amz-Storage-Class: STANDARD` を送って `InvalidStorageClass` で失敗し、`--s3-storage-class FSX_ONTAP` を付けると成功した <!-- spoke-checked: rclone --> |

---

### アーカイブの往復の費用

単価は 2026-11-24 に Price List API で ap-northeast-1 について取得しました。下の金額は単価 × 数量の計算例で、請求額ではありません。表にない費目（容量プールのリクエスト料金、スループットキャパシティ、S3 Batch Operations のジョブ料金）は含みません。S3 Standard の保管単価（最初の 50 TB）は $0.025 / GB-月、Access Point の PUT・COPY は $0.00108 / 1,000 件です。

| 単価（ap-northeast-1） | 値 |
|---|---|
| FSx for ONTAP Single-AZ の SSD | $0.150 / GB-月 |
| FSx for ONTAP Single-AZ の容量プール | $0.0238 / GB-月 |
| S3 Glacier Flexible Retrieval の保管 | $0.0045 / GB-月 |
| S3 Glacier Deep Archive の保管 | $0.002 / GB-月 |
| S3 Glacier Instant Retrieval の保管 | $0.005 / GB-月 |
| S3 Glacier Deep Archive への `CopyObject` | $0.065 / 1,000 リクエスト |
| S3 Glacier Deep Archive からの取り出し（Standard / Bulk） | $0.022 / GB、$0.005 / GB |
| S3 Glacier Deep Archive の復元リクエスト（Standard / Bulk） | $0.1142 / 1,000、$0.025 / 1,000 |

計算の前提は、10 TiB（10,240 GB）、平均約 105 MiB のファイル 10 万件を容量プールから S3 Glacier Deep Archive へ移し、そのうち 1 TiB（1 万件）を 1 回戻す、というものです。

| 項目 | 計算 | 金額 |
|---|---|---|
| 容量プールに置いたままの保管 | 10,240 GB × $0.0238 | $243.71 / 月 |
| S3 Glacier Deep Archive に置いた保管 | 10,240 GB × $0.002 | $20.48 / 月 |
| 比較: S3 Glacier Instant Retrieval に置いた保管 | 10,240 GB × $0.005 | $51.20 / 月 |
| 移すときのコピー（S3 Glacier Deep Archive 側） | 10 万件 × $0.065 / 1,000 | $6.50（1 回） |
| 移すときのコピー（Access Point 側のリクエスト） | 10 万件 × $0.00108 / 1,000 | 約 $0.11（1 回） |
| 復元した一時コピーを 7 日置く | 1,024 GB × $0.025 × 7 / 30 | 約 $5.97（1 回） |
| 1 TiB を Standard の取り出しで戻す | 1,024 GB × $0.022 + 1 万件 × $0.1142 / 1,000 | $23.67（1 回） |
| 1 TiB を Bulk の取り出しで戻す | 1,024 GB × $0.005 + 1 万件 × $0.025 / 1,000 | $5.37（1 回） |
| 10 万件分のメタデータ（1 件 40 KB。8 KB は S3 Standard、32 KB は S3 Glacier Deep Archive の単価） | 10 万件 × 8 KB ≒ 0.8 GB × $0.025 + 10 万件 × 32 KB ≒ 3.2 GB × $0.002 | 約 $0.03 / 月 |

保管料金の差（$243.71 − $20.48 = 月 $223.23）は、データがすでに容量プールにあることを前提にしています。SSD（$0.150 / GB-月）に置いたデータを容量プールへ移し、その分だけ SSD の確保容量を小さくできれば、10 TiB あたり月 $1,292.29（10,240 GB × ($0.150 − $0.0238)）下がります。SSD の確保容量を小さくしなければ、SSD の料金は変わりません。容量プールから S3 Glacier Deep Archive へ移してさらに下がる額は、1 TiB あたり月約 $22 です。S3 Glacier Instant Retrieval なら、10 TiB での差は月 $192.51 で、最小保管期間は 90 日です。この差が、コピー、照合、元のファイルの削除、復元を待つ運用の手間に見合うかで判断します。

S3 Glacier Deep Archive には 180 日の最小保管期間があり、それより前に削除すると残りの日数分の保管料金がかかります。10 TiB の場合、180 日分の保管料金（$20.48 × 6 = $122.88）は、移した時点で払うことが決まります。180 日より前に戻して消す予定のファイルは、S3 Glacier Deep Archive と、S3 Glacier Instant Retrieval など最小保管期間の短いクラスを、費用で比べます。オブジェクトごとに 40 KB のメタデータも課金されます（[Amazon S3 の料金](https://aws.amazon.com/s3/pricing/)）。小さなファイルが多いと、コピーと復元のリクエスト料金とメタデータの比重が上がります。ボリュームへ戻したデータが SSD と容量プールのどちらに置かれるかは、ボリュームの階層化ポリシーで決まります（推測。確かめていません）。

小さなファイルの例として、1 件 64 KiB のファイル 10 万件（約 6.1 GiB）を S3 Glacier Deep Archive へ移す場合を計算します。6.1 GiB を上の 10 TiB の計算と同じく GB の数として扱います。

| 項目 | 金額 |
|---|---|
| データの保管（6.1 GB × $0.002） | 約 $0.0122 / 月 |
| メタデータの保管（上の表の 10 万件分の計算） | 約 $0.0264 / 月 |
| 合計 | 約 $0.0386 / 月 |
| 移すときの `CopyObject`（10 万件 × $0.065 / 1,000） | $6.50（1 回） |

$6.50 は、月 $0.0386 の約 168 か月分（$6.50 ÷ $0.0386）です。小さなファイルでは、保管料金より、コピーのリクエスト料金のほうが大きくなります。

---

### ファイルポータルと既存の実装

関連するリポジトリには、コピーを使う実装が 2 つあります。どちらも、今回のリリースより前の前提で書かれています。

| 実装 | 現在の動き | サーバー側コピーで変えられること（推測） |
|---|---|---|
| [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) のファイルポータル（`solutions/amplify-portal/functions/list-files/index.py`） | 名前の変更、移動、コピー、ゴミ箱への移動と復元を、同じ Access Point の中の `copy_object` で行う。ファイルが 5 GiB を超えると、ファイルポータルがその操作を、理由を示して断る | バケットへの退避と、バケットからの復元を画面の操作として加えられる。5 GiB を超えるファイルもマルチパートのコピーで扱える |
| [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) の管理コンソール（`management-console/lambda/s3_copy_handler.py`） | ダウンロード用の一時バケットへ、Lambda がオブジェクトを取得してアップロードし直す。そのとき、Lambda はオブジェクトの本文をメモリに読み込む | 一時バケットへのサーバー側コピーに置き換えれば、Lambda のメモリと実行時間がファイルの大きさに縛られなくなる |

ファイルポータルにアーカイブの操作を加えるなら、どのファイルを、いつ、どのクラスへ移したかの記録と、復元にかかる時間を利用者に示す画面が要ります。ドキュメントの目安は、S3 Glacier Flexible Retrieval が迅速 1〜5 分、標準 3〜5 時間、大容量 5〜12 時間、S3 Glacier Deep Archive が標準 12 時間以内、大容量 48 時間以内です（[Understanding archive retrieval options](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html)）。S3 Intelligent-Tiering でも、アーカイブ用の層へ移ったオブジェクトは復元が要ります。

---

### 測っていないこと

- NTFS の ACL を持つボリューム（SMB の利用者がいる環境）での、コピー先のファイルの所有者と ACL
- アカウントをまたぐコピー、FlexCache のボリュームに付けた Access Point からのコピー
- S3 Intelligent-Tiering のアーカイブ用の層に移ったオブジェクトのコピー
- S3 on Outposts と Snow（環境とデバイスがない）
- 小さなファイルを大量にコピーしたときのリクエストレートの上限と所要時間
- FlexCache の Origin のボリュームへ写したファイルが、Cache から読めるようになるまでの時間
- 第 2 世代、Multi-AZ のファイルシステムでのコピー
- 並列に写したときのスループットと、ペタバイト規模での所要時間（コピーは 1 件ずつ順に実行した）
- コピー元のバケットで S3 Object Lock が有効な場合（バージョニングと SSE-KMS（AWS マネージドキー）を有効にしたバケットは確かめた）
- AWS Lambda や AWS Step Functions からコピーを呼ぶ構成

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| アクセス頻度の低いファイルは、S3 Glacier 系のクラスへ移さないと安くならない | 容量プールへの階層化で、東京リージョンの Single-AZ では S3 Standard の最初の 50 TB と同じくらいの単価になる。S3 Glacier 系へ移すのは、それより下げたい場合やバケット側の機能が要る場合 |
| サーバー側コピーで、ファイルの属性ごと移せる | 中身だけが写る。所有者、モード、更新時刻は、コピー先の Access Point の設定とコピーした時刻になった（実測 4） |
| 5 GiB を超えるファイルはコピーできない | 1 回の `CopyObject` は 5 GiB まで。`UploadPartCopy` を使うマルチパートのコピーで 6 GiB を写せた（実測 2、3） |
| コピーできるなら、SnapMirror や FlexClone は要らない | コピーはオブジェクト単位で、整合性のあるボリュームの複製も、差分の転送もない |
| S3 Glacier Deep Archive へ移したファイルは、すぐ戻せる | 先にバケット側で復元を要求し、完了を待つ。Access Point の側では `RestoreObject` は使えない |
| Access Point を直接読めるサービスにも、バケットへのコピーが要る | Athena、Glue、Bedrock Knowledge Bases は Access Point を直接読める |

---

### 参照した一次情報

- [What's New: Amazon S3 Access Points for Amazon FSx now support server-side copy](https://aws.amazon.com/about-aws/whats-new/2026/11/s3-access-points-server-side-copy-fsx/)（2026-11-22）
- [Access point compatibility（FSx for ONTAP ユーザーガイド）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)
- [Restoring an archived object（Amazon S3 ユーザーガイド）](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects.html)
- [Copying objects with S3 Batch Operations（Amazon S3 ユーザーガイド）](https://docs.aws.amazon.com/AmazonS3/latest/userguide/batch-ops-copy-object.html)
- [Amazon S3 の料金](https://aws.amazon.com/s3/pricing/)

### 関連ドキュメント

- [FSx for ONTAP S3 Access Points は S3 として使えるか](s3-access-point-constraints.md)
- [コピーを増やさずにデータへ届けるにはどうするか](reaching-data-without-copies.md)
- [ファイルを S3 Glacier 系へ移してボリュームから取り除く用途と連携先](archive-use-cases-and-integrations.md)
- [外部ツールのアーカイブと容量プール階層の順序](../../cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [課金は「確保した量」と「使った量」に分かれる](../../cost/notes/provisioned-versus-consumed.md)
- [不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 小さなファイルを 1 つ、バケットから Access Point へ `CopyObject` で写す | 権限とネットワークの前提が整っているか |
| 2 | 5 GiB を超えるファイルを、バケットから Access Point へ `aws s3 cp` で写し、コピー先のファイルを NFS で読んで求めた SHA-256 を、コピー元の SHA-256 と比べる | 一致すれば、マルチパートのコピーが成功している |
| 3 | コピー先のファイルを `stat` で読む | 所有者とモードが、アプリの期待どおりか。ファイルシステムユーザーが root の Access Point では `0:1` と `644` だった |
| 4 | `--storage-class DEEP_ARCHIVE` でバケットへ写したファイルを復元し、`head-object` の `Restore` が `ongoing-request="false"` になってから `CopyObject` で戻す | 往復の手順と所要時間 |

```bash
aws s3api copy-object \
  --bucket <destination-access-point-alias> \
  --key check/sample.bin \
  --copy-source <source-bucket>/check/sample.bin
aws s3api head-object --bucket <destination-access-point-alias> --key check/sample.bin \
  --query '[StorageClass,ServerSideEncryption,ContentLength]' --output text
```

### 期待結果

```text
FSX_ONTAP    aws:fsx    <コピー元と同じバイト数>
```

実際の出力では、3 つの値がタブで区切られます。

1 つ目のコマンドは、コピー先のボリュームにファイルを 1 つ作ります。終わったら、このコマンドで作ったファイルを `aws s3api delete-object` で消してください。手順 4 の S3 Glacier Deep Archive は 180 日の最小保管期間があり、早く消しても残りの日数分の保管料金がかかります。

## Read next

[FSx for ONTAP S3 Access Points は S3 として使えるか](s3-access-point-constraints.md)
