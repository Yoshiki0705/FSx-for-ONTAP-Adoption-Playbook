---
title: コンソールで作ったクローンは API に即座に現れ、S3 Access Points まで 1 回の観測で約 93 秒 — 遅れるのは ONTAP 側で作ったクローン
lifecycle: [design, build]
domains: [data-utilization, data-protection]
evidence: verified
verified_on: 2026-11-22
region: ap-northeast-1
deployment_type: SINGLE_AZ_1
lang: ja
---
# クローンを S3 Access Points につなぐまでの待ち時間は、作る経路で変わるか？

変わります。AWS の管理コンソールで作ると API に即座に現れ、ONTAP 側で作ると数百秒から千数百秒以上かかります。

## このノートで学べること

- コンソールの「既存のボリュームからクローン」と「S3 アクセス: 有効」を同時に指定すると、クローンの作成と S3 Access Points のアタッチが 1 回の操作で済むこと
- そのクローンが `describe-volumes` に現れるまでの待ちがないこと（クリックの約 7 秒後に `CREATING` で現れた）
- 待ちが残るのは ONTAP REST API や CLI で作ったクローンで、経路による差であること
- コンソールが使う `CloneConfiguration` が、[2026-11-23 の告知](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-fsx-for-netapp-ontap-additional-resources/)で API リファレンス、SDK、CloudFormation、ユーザーガイドに載ったこと

## このノートが答えないこと

- 大きいデータを持つボリュームのクローン、第 2・第 3 世代、Multi-AZ での所要時間（未測定）
- ONTAP 側で作ったクローンの反映時間の再測定（今回は測っていない。値は [姉妹プロジェクトの記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/flexcache/devops-cicd/README.md) と [比較表](../../../reference/comparison/data-protection-methods.md#ontap-で作ったボリュームが-aws-の-api-に現れるまでの時間) を引く）
- クローンに S3 Access Points をアタッチできること（ユーザーガイドと API リファレンスには記載がない。このノートはコンソールで 1 回確かめた）

## 前提レベル

intermediate

## 本文
>
> **区分**: `verified`（検証日 2026-11-22、`ap-northeast-1`、`SINGLE_AZ_1` 第 1 世代 1 HA ペア、128 MBps）— 経路ごとの現れるまでの時間と、CloudTrail の呼び出し。**各経路 1 回ずつの観測で、ばらつきは測っていません。**
>
### 3 つの経路の違い

| 作り方 | `describe-volumes` に現れるまで | S3 Access Points が `AVAILABLE` になるまで | 根拠 |
|---|---|---|---|
| ONTAP REST API / CLI でクローンを作り、現れてからアタッチ | 数百秒から千数百秒、別の回では千数百秒でも未出現。上限は不明 | 現れた後にのみアタッチできる | [姉妹プロジェクトの記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/flexcache/devops-cicd/README.md)（約 30 分と記載）、[比較表](../../../reference/comparison/data-protection-methods.md#ontap-で作ったボリュームが-aws-の-api-に現れるまでの時間)（再現しない） |
| コンソールで「既存のボリュームからクローン」と「S3 アクセス: 有効」を指定 | 作成の約 7 秒後に `CREATING` で現れた | 作成開始から約 93 秒（ボリュームは約 61 秒で `CREATED`） | 本ノートの観測 1 回 |
| コンソールと同じ項目を署名付きリクエストで `CreateVolume` に送り、CLI でアタッチ | 即座に `CREATING` | アタッチの要求から 22 秒（ボリュームは作成済み） | 本ノートの観測 1 回 |

**遅れるのは、クローンを ONTAP 側で作り、AWS のコントロールプレーンが後から気づく経路です。** AWS 側でクローンを作る経路では、AWS が最初からボリュームを知っているので、この待ちが起きません。

### コンソールの操作

ボリュームの作成画面で次を指定します。

1. ファイルシステムと SVM を選ぶ。
2. 「ソーススナップショットまたはボリューム（クローン）」で「既存のボリュームからクローン」を選び、親ボリュームを選ぶ。
3. 「S3 アクセス」で「有効」を選び、アクセスポイント名とファイルシステムユーザーを入れる。
![ボリューム作成画面の S3 アクセス欄。有効を選び、アクセスポイント名とファイルシステムユーザーを入力している](../../../../_assets/images/aws-console-fsx-create-volume-s3-access.png)

英語の画面: [クローンの選択肢](../../../../_assets/images/aws-console-fsx-en-create-volume-clone.png)、[S3 アクセスの欄](../../../../_assets/images/aws-console-fsx-en-create-volume-s3-access.png)
クローンは親ボリュームから、ボリュームスタイル、ストレージ効率、容量プールの階層化ポリシー、冷却期間、セキュリティスタイル、スナップショットポリシーを引き継ぎます。画面の説明によれば、作成時には変更できません。NTFS のボリュームをクローンすると、アクセスポイントには Windows ユーザーが必要です。
作成後のボリューム詳細には、クローンであることと親ボリュームが出ます。
![クローンのボリューム詳細。クローンは「はい」、親ボリュームが表示されている](../../../../_assets/images/aws-console-fsx-clone-volume-details.png)

### コンソールが呼ぶ API

CloudTrail には、同じ秒の前後で 2 つの呼び出しが残ります。

| 時刻（UTC） | イベント | 要点 |
|---|---|---|
| 05:53:00 | `CreateVolume` | `ontapConfiguration.cloneConfiguration.parentVolumeId` に親のボリューム ID |
| 05:53:01 | `CreateAndAttachS3AccessPoint` | 作ったばかりのボリューム ID を指定（ボリュームは `CREATING` のまま） |

**`CloneConfiguration` は、[2026-11-23 の告知](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-fsx-for-netapp-ontap-additional-resources/)で公開されました。** botocore 1.44.10 と AWS CLI v2 2.42.2 から、`CreateVolume` の `OntapConfiguration` に `CloneConfiguration`（`ParentVolumeId` と、任意で `SnapshotId`）を指定できます。CloudFormation の `AWS::FSx::Volume` にもあります。ユーザーガイドの [ボリュームの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-volumes.html) と [ボリュームのクローン](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones) は、クローンは親と同じ SVM に作られ、クローンがある間は親を削除できないと書いています（2026-11-24 に閲覧）。告知の前に署名付きリクエストで直接送ったときは、`JunctionPath` が必須でした（2026-11-22）。

### API で繰り返した測定（2026-12-20）

コンソールの 1 回の観測（約 93 秒）がばらつきの範囲に入るかと、S3 Access Points を別に付けた場合の時間を、SDK（boto3 1.45.5）の `CreateVolume`（`CloneConfiguration` あり）と `CreateAndAttachS3AccessPoint` で測りました。`ap-northeast-1`、`SINGLE_AZ_1`、128 MBps、親ボリュームは UNIX スタイル、使用量は約 1 GiB です。アクセスポイントは、ファイルシステムユーザーが UNIX の `root`、ネットワークの起点が Internet です。1 秒ごとに状態を確かめ、3 回ずつ順番に測りました。時間は、起点にした API の呼び出しからの秒数です。

| 経路 | 起点 | ボリュームが `CREATED` | アクセスポイントが `AVAILABLE` | 使える（`HeadObject` が成功）まで |
|---|---|---|---|---|
| クローンを作り、0.2〜1.0 秒後にアクセスポイントを付ける（コンソールと同じ順序） | `CreateVolume` | 55.3、49.2、48.1 秒 | 69.6、62.3、70.9 秒 | `AVAILABLE` の 3.0、2.8、0.4 秒後 |
| クローンが `CREATED` になってから付ける | アタッチの呼び出し | 49.7、48.8、43.7 秒（`CreateVolume` から） | 20.9、19.7、26.4 秒 | `AVAILABLE` の 0.5、1.6、1.9 秒後 |
| クローンではない通常のボリュームを作り、`CREATED` になってから付ける（対照） | アタッチの呼び出し | 49.5、48.2、44.5 秒（`CreateVolume` から） | 17.7、21.7、15.4 秒 | （対象ファイルが無いので測っていない） |

- アクセスポイントを同時に付けた場合、`AVAILABLE` までの合計は 62.3〜70.9 秒でした。この表の測定は、ボリュームが `CREATED` になるまで待ってからアクセスポイントの状態を見始めたので、`CREATED` より前の状態は見ていません。見始めた時点では `CREATING` で、そこから `AVAILABLE` まで 13.1〜22.8 秒でした。`CREATED` より前の状態は、次の節で測り直しました
- `CREATED` になってから付けた場合、クローンの合計は 68.5〜70.6 秒でした（ボリューム 43.7〜49.7 秒と、アタッチ 19.7〜26.4 秒）
- ボリュームを作る時間は、クローンが 43.7〜55.3 秒、通常のボリュームが 44.5〜49.5 秒で、差が見えませんでした。**ボリュームの作成の約 45〜55 秒は、クローンかどうかに関係がありません**
- アクセスポイントの追加は、同時でも別でも 13〜26 秒でした。別に付けたからといって、同時に付けるより極端に遅くはなりません。合計は、同時が 62.3〜70.9 秒、別が 68.5〜70.6 秒でした
- コンソールの 1 回の観測（93 秒、ボリュームの `CREATED` は 61 秒）は、この 3 回より遅い値でした
- 削除は、アクセスポイントが 16.9〜21.0 秒、ボリュームが 49.4〜73.9 秒でした

### 同時に付けたアクセスポイントが一覧に現れる時点（2026-12-22 の測り直し）

アクセスポイントを一覧で見る処理を、アタッチを依頼する前から別のスレッドで 1 秒ごとに動かし、ボリュームの状態とは独立に記録しました。同じファイルシステム、同じ SVM、同じ SDK です。親ボリュームは、容量 2 GiB でデータの入っていない通常のボリュームに作り直したので、使用量が約 1 GiB だった前回とは条件が違います。クローンを作り、0.2〜0.8 秒後にアタッチを依頼する形を、3 回測りました。起点は `CreateVolume` の呼び出しです。

| 回 | アタッチの依頼が返る | 一覧に `CREATING` で現れる | ボリュームが `CREATED` | 一覧で `AVAILABLE` | アクセスポイントが答える（存在しないキーへの `HeadObject` が 404 で返る） |
|---|---|---|---|---|---|
| 1 | 1.1 秒 | 1.7 秒 | 55.3 秒 | 76.9 秒 | `AVAILABLE` の 0.4 秒後 |
| 2 | 0.6 秒 | 1.3 秒 | 48.8 秒 | 72.1 秒 | 2.1 秒後 |
| 3 | 0.6 秒 | 1.1 秒 | 48.8 秒 | 67.8 秒 | 0.6 秒後 |

- アクセスポイントは、依頼が返ってから 0.5〜0.7 秒後の確認で、一覧に `CREATING` で現れました。ボリュームが `CREATED` になる約 49〜55 秒より前です。**前の節の「`CREATED` になるまで見えない」という読み方は、観測の順序による見かけで、実際の挙動ではありません**
- `AVAILABLE` は、ボリュームが `CREATED` になってから 19.0〜23.3 秒後でした。前回の 13.1〜22.8 秒と重なる範囲です。`CreateVolume` からの合計は 67.8〜76.9 秒で、前回の 62.3〜70.9 秒の範囲に収まったのは 3 回のうち 1 回です
- この測定では、アクセスポイントが `CREATED` の前に `AVAILABLE` になることはありませんでした。`CREATED` の前の状態が `CREATING` のままの間に、ボリュームのどの処理を待っているかは、API の結果から分かりません
- 測り直しの記録は、各確認の UTC 時刻を含む JSONL で非公開の場所にあります

### Snapshot の ID を指定して API で作る（2027-01-01）

Snapshot を指定してクローンを作れるかを、使い捨ての親ボリュームで 1 回測りました。同じファイルシステムと SVM（`ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`）に、2 GiB のボリュームを、既定の Snapshot ポリシー（`default`）で作り、ポリシーが最初に取った Snapshot を使いました。クローンの要求と、アクセスポイントのアタッチは、前の節と同じ順序（クローンの直後）で、一覧を見る処理を先に別のスレッドで動かしました。起点は `CreateVolume` の呼び出しです。

| 項目 | 結果 |
|---|---|
| Snapshot の一覧 | Amazon FSx の API（`describe-snapshots`、`volume-id` で絞り込み）が、ポリシーが取った Snapshot（`hourly.2027-01-01_2005`）を `fsvolsnap-…` の ID で返した。`CloneConfiguration` の `SnapshotId` と同じ形式 |
| クローンの要求 | `CloneConfiguration` に `ParentVolumeId` と `SnapshotId` を指定して成功 |
| `describe-volumes` に `CREATING` で現れる | 0.3 秒 |
| ボリュームが `CREATED` | 54.4 秒 |
| アクセスポイントが一覧に `CREATING` で現れる | 1.1 秒 |
| アクセスポイントが `AVAILABLE` | 73.7 秒（`CreateVolume` から。最後の確認は 74.5 秒） |
| `ListObjectsV2` が成功 | `AVAILABLE` の 3.1 秒後。最初の確認は `ServiceUnavailable` |

- **API が返す Snapshot の範囲**: 同じファイルシステムの 35 ボリュームを読むと、ポリシーが取った Snapshot（`hourly`、`daily`、`weekly`）に加えて、SnapMirror の Snapshot、`incident_response`、ARP が取る `Anti_ransomware_periodic_backup.…` も、`fsvolsnap-…` の ID つきで返りました（読み取りだけ。ARP の Snapshot を指定してクローンを作る操作は、この環境では行っていません）
- **クローンの関係**: クローンの `describe-volumes` の `OntapConfiguration` には、`CloneConfiguration` のキーがありましたが、値は `null` でした（1 回）。親と元の Snapshot は、API の応答から読めませんでした
- **所要時間**: `CREATED` までは、前の節の 43.7〜55.3 秒の範囲に入りました。Snapshot を指定しても、指定しなくても、待ちの差は、この 1 回では見えません
- **後片付け**: アクセスポイントとクローンを削除しました。親ボリュームは、クローンを削除した直後は削除できなかったので、残しています（前回と同じ理由です）

### この観測の範囲

| 項目 | 条件 |
|---|---|
| ファイルシステム | `SINGLE_AZ_1`、1 HA ペア、128 MBps、SSD 1,024 GiB |
| 親ボリューム | NTFS、割り当て 100 GiB（データ量は未確認） |
| アクセスポイント | ネットワークオリジンはインターネット、ファイルシステムユーザーは Windows |
| 回数 | 各経路 1 回 |

親のデータ量が大きい場合や、第 2・第 3 世代、Multi-AZ での値は測っていません。**クローン作成は ONTAP の参照コピーですが、AWS 側の処理時間がデータ量に依存しないとは確認していません。**

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | コンソールでクローンと S3 アクセスを同時に指定して作成し、開始時刻を控える | 1 回の操作で両方が作られること |
| 2 | `aws fsx describe-volumes --volume-ids <クローンの ID>` を 5 秒間隔で実行する | **現れるまでの秒数と `CREATED` までの秒数** |
| 3 | `aws fsx describe-s3-access-point-attachments --query 'S3AccessPointAttachments[?Name==`<名前>`].Lifecycle'` を同じ間隔で実行する | **`AVAILABLE` までの秒数** |
| 4 | 比べるときは、同じ親ボリュームから ONTAP CLI で `volume clone create` し、手順 2 と同じ方法で現れるまでを測る | 経路による差。**自環境の値が運用手順のタイムアウトの根拠** |

手順 2 は読み取り専用です。確認後は、作ったアクセスポイントを `aws fsx detach-and-delete-s3-access-point --name <名前>` で、クローンを `aws fsx delete-volume` で消してください。

### 期待結果

```text
コンソール経路: クローンが数秒で CREATING として現れ、1〜2 分で CREATED。アクセスポイントも同じ桁で AVAILABLE
ONTAP 経路: 現れるまでの時間が数百秒以上でばらつく
```

## Read next

[SnapMirror の宛先は break せずに S3 API で読める](serving-a-replication-destination-over-s3.md)
