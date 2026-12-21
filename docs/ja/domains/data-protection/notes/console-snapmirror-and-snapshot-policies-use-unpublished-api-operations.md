---
title: コンソールの SnapMirror とスナップショットポリシーは Amazon FSx API の操作で、2026-11-23 に AWS CLI・SDK・CloudFormation から使えるように公開された
lifecycle: [design, operate]
domains: [data-protection]
evidence: verified
verified_on: 2026-11-24
region: ap-northeast-1
deployment_type: [SINGLE_AZ_1, SINGLE_AZ_3, MULTI_AZ_3]
lang: ja
---

# コンソールの SnapMirror とスナップショットポリシーは AWS CLI から使えるか？

使えます。2026-11-23 に、スナップショット、クローン、SnapMirror による複製を、Amazon FSx コンソール、Amazon FSx API、AWS CloudFormation から管理できるようになったと告知されました。

[What's New: Amazon FSx for NetApp ONTAP adds AWS CloudFormation and Console support for snapshots, clones, and data replication](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-fsx-for-netapp-ontap-additional-resources/)

![Amazon FSx コンソールの SnapMirror 関係の一覧。左のナビゲーションの ONTAP の下に、ストレージ仮想マシン、クラスターピア、SVM ピア、SnapMirror 関係、SnapMirror ポリシー、スナップショットポリシーが並ぶ](../../../../_assets/images/aws-console-fsx-ja-ontap-navigation.png)

英語の画面は[こちら](../../../../_assets/images/aws-console-fsx-en-ontap-navigation.png)です（ID、アカウント、相手のボリューム名はマスクした）。

![AWS マネジメントコンソールは Amazon FSx API で送信元の FSx for ONTAP を操作し、送信元から宛先へ SnapMirror がつながる。管理用の Amazon EC2 は ONTAP CLI / REST API で宛先を操作する。右の欄に、コンソールの画面、2026-11-23 に公開された経路、自動化の経路を書いている](../../../../_assets/images/fsx-console-snapmirror-planes.svg)

図の「SVM ピア（両側に作る）」は 2026-11-22 のコンソールの観測で、2026-12-21 の確認で片側から作れることが分かりました（図は再生成していません。[詳細](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md#2026-12-21-の確認と確認していないこと)）。図のそれ以外の内容は本文の表と同じです（[暗い背景の版](../../../../_assets/images/fsx-console-snapmirror-planes-dark.svg)）。

## このノートで学べること

- Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、クラスターピア、SVM ピア、SnapMirror 関係、SnapMirror ポリシー、スナップショットポリシーを、AWS の API・CLI・CloudFormation で扱えること
- 追加された 20 の API 操作と、最初に対応した AWS CLI と SDK の版
- ONTAP の CLI・REST API で以前に作った関係が、AWS の API からも読めること（実測）
- 告知とユーザーガイドが書いていない点と、実機で確かめた差

## このノートが答えないこと

- 更新（`Update*`）の操作の挙動（実行していない）
- 作成した関係の転送の性能と料金（測っていない）
- CloudFormation でこれらのリソースを作成・削除したときの挙動（試していない）

## 前提レベル

intermediate

## 本文

> **区分**: 告知の内容、API・CLI・CloudFormation の記載は `documented`（2026-11-24 に閲覧）。作成と削除の操作は `us-east-1` の第 3 世代 2 台（2026-11-22）、公開 SDK での読み取りは `ap-northeast-1` の第 1 世代 `SINGLE_AZ_1`（2026-11-24）で確かめた `verified` です。

### 告知の内容

What's New（2026-11-23）は、スナップショット、ボリュームのクローン、SnapMirror による複製を、Amazon FSx コンソール、Amazon FSx API、AWS CloudFormation から管理できるようになったと告知しています。これまでは ONTAP の CLI か REST API でしか設定できなかったもので、ONTAP の CLI・REST API も引き続き使えます。FSx for ONTAP が提供されているすべてのリージョンが対象です。

### 追加された API 操作

Amazon FSx API リファレンスの操作一覧は 68 操作になりました（2026-11-22 には 45 操作）。FSx for ONTAP 向けに次の 20 操作が加わり、AWS CLI と SDK でも呼べます。

| 対象 | 操作 |
|---|---|
| クラスターピア | `CreateClusterPeer`、`DescribeClusterPeers`、`UpdateClusterPeer`、`DeleteClusterPeer` |
| SVM ピア | `CreateStorageVirtualMachinePeer`、`DescribeStorageVirtualMachinePeers`、`UpdateStorageVirtualMachinePeer`、`DeleteStorageVirtualMachinePeer` |
| SnapMirror 関係 | `CreateSnapmirrorRelationship`、`DescribeSnapmirrorRelationships`、`UpdateSnapmirrorRelationship`、`DeleteSnapmirrorRelationship` |
| SnapMirror ポリシー | `CreateSnapmirrorPolicy`、`DescribeSnapmirrorPolicies`、`UpdateSnapmirrorPolicy`、`DeleteSnapmirrorPolicy` |
| スナップショットポリシー | `CreateSnapshotPolicy`、`DescribeSnapshotPolicies`、`UpdateSnapshotPolicy`、`DeleteSnapshotPolicy` |

あわせて、次の点が変わりました。

- 既存の `CreateSnapshot`、`DescribeSnapshots`、`UpdateSnapshot`、`DeleteSnapshot` のページが FSx for ONTAP を対象に含めるようになった
- `CreateVolume` の `OntapConfiguration` に `CloneConfiguration`（親ボリューム ID と、任意でスナップショット ID）が載った。クローンの分割は `UpdateVolume` の `CloneConfiguration`（`SplitAction=START`）で行う
- 操作名の `Snapmirror` は m が小文字。`DescribeSnapMirrorPolicies` のように大文字で送ると `UnknownOperationException` が返る（2026-11-22 に実測）

| 経路 | 最初に対応した版 |
|---|---|
| botocore（AWS SDK for Python の基盤） | 1.44.10（2026-11-23 公開） |
| AWS CLI v2 | 2.42.2（2026-11-23 公開） |
| AWS CloudFormation | `AWS::FSx::ClusterPeer`、`AWS::FSx::StorageVirtualMachinePeer`、`AWS::FSx::SnapmirrorPolicy`、`AWS::FSx::SnapmirrorRelationship`、`AWS::FSx::SnapshotPolicy` のテンプレートリファレンス。`AWS::FSx::Volume` の `OntapConfiguration` に `CloneConfiguration` |

古い版の AWS CLI と SDK には、これらの操作がありません。

### ONTAP で作った関係が AWS の API から見えること

公開 SDK（botocore 1.44.10）で `DescribeSnapmirrorRelationships`、`DescribeClusterPeers`、`DescribeStorageVirtualMachinePeers` を呼びました（`ap-northeast-1`、2026-11-24）。告知の前に ONTAP の CLI・REST API で作ったクラスターピア、SVM ピア、SnapMirror 関係も、AWS 側で取り込みの操作をせずに結果に含まれていました。相手は Google Cloud NetApp Volumes とオンプレミスの ONTAP です。コンソールの一覧でも同じでした（ID、IP アドレス、クラスター名、相手のボリューム名はマスクした）。

![SnapMirror 関係の一覧。Google Cloud NetApp Volumes の SVM を送信元とする SnapMirrored の関係と、オンプレミスの SVM を送信元とする Broken off の関係が並ぶ](../../../../_assets/images/aws-console-fsx-ja-snapmirror-relationships-hybrid.png)

![SVM ピアの一覧。Google Cloud NetApp Volumes の SVM が 2 件、オンプレミスの SVM が 2 件、PEERED で並ぶ](../../../../_assets/images/aws-console-fsx-ja-svm-peers-hybrid.png)

ユーザーガイドは、ONTAP の CLI・REST API で作った関係が API に現れるかを書いていません（2026-11-24 に閲覧したページの範囲）。

Google Cloud NetApp Volumes から複製している SnapMirrored の関係は、`Healthy` が `true` で、`LagTimeInMinutes` が 70,240（約 49 日）でした。API リファレンスは `LagTimeInMinutes` を、宛先へ転送した最新のスナップショットを作ってからの経過時間と説明しています。`Healthy` だけでは遅れを判断できないので、遅れの閾値は別に決めてください。

### 実機で確かめた点とドキュメントの差

| 項目 | ドキュメントの記載（2026-11-24） | 実機で確かめたこと |
|---|---|---|
| SVM ピアを作る側 | ユーザーガイドは「片側から作る」と書く。クラスターピアがすべての SVM を許可していれば、作成した時点で使える | コンソールで送信元側だけに作ると、宛先側の関係の作成画面が「デスティネーション SVM には、ソース SVM との SVM ピアがありません」と表示した（2026-11-22、[詳細](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)）。ユーザーガイドのスクリプト例のコメントは、宛先の SVM から作るとしている。2026-12-21 に API で、同じファイルシステム内の 2 つの SVM の間に片側から作ると、もう一方は 114 秒から約 6 分後に自動で現れた（4 回、クラスターピアなし、コンソールは未確認。[条件](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md#2026-12-21-の確認と確認していないこと)） |
| クラスターピアのパスフレーズ | Secrets Manager のシークレットで渡す。ユーザーガイドの CLI の手順はカスタマー管理の KMS キーを使う。API リファレンスは `PassphraseSecretArn` を必須、CloudFormation のリファレンスは必須ではないと書いており、食い違う | カスタマー管理の KMS キーで暗号化したシークレットで作成できた。既定の AWS 管理キー（`aws/secretsmanager`）のシークレットでは、作成が `PassphraseSecretArn is not accessible` で断られた（2026-11-22、[詳細](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md#パスフレーズのシークレットに必要なカスタマー管理の-kms-キー)） |
| SVM ピアのアプリケーション | `SNAPMIRROR`、`FILE_COPY`、`LUN_COPY`、`FLEXCACHE` を選べる。別のクラスターとのピアで File copy と LUN copy を使えないという記載はない | Google Cloud NetApp Volumes とのピアに File copy と LUN copy を指定すると、ONTAP がエラー 9895996 で拒否し、ピアは `Failed` になった（2026-11-23、[詳細](../../../playbooks/03-migrate/notes/lun-copy-and-file-copy-stay-inside-one-file-system.md)） |
| クローンへの S3 Access Points のアタッチ | 記載なし | コンソールのクローン作成画面から、S3 Access Points をアタッチできた（2026-11-22、[詳細](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md)） |
| ユーザーガイドのドキュメント履歴 | この機能の項目はまだない（最新の項目は 2026-11-06） | — |

### 告知の前の公開情報の確認と、画面が呼んだ 15 操作

この節は、2026-11-23 の告知の前に行った確認の記録です。確認日は 2026-11-22（日本時間の 22:58〜23:45）で、2026-11-23 の 11:30 ごろに、What's New、ドキュメント履歴、API リファレンス、botocore、サービス認可リファレンスを取り直しました。変わっていたのはサービス認可リファレンスだけでした。値の出所は、公開済みのブログ記事（コンソールの SnapMirror とスナップショットポリシーを扱う記事。2026-11-24 に追記）の記述です。このノートの区分は変えていません。2026-11-24 時点の根拠は、上の各節にあります。

| 確認先 | 2026-11-22 の結果 |
|---|---|
| What's New の最新 100 件 | FSx for ONTAP の項目は第 3 世代の告知の 1 件だけ。これらの画面には触れていない |
| AWS Storage Blog の最新 20 件と AWS News Blog | これらの画面に触れた記事なし |
| ユーザーガイドのドキュメント履歴 | 該当する項目なし。第 3 世代の項目もまだない |
| ユーザーガイドのスナップショットのページ | カスタムのスナップショットポリシーは ONTAP の CLI か REST API で作る、という記述のまま |
| Amazon FSx API リファレンスの操作一覧 | 45 操作。画面が呼ぶ 15 の操作はない |
| 公開 SDK（botocore 1.44.9、当日の最新版） | 15 の操作はなく、`CreateVolume` にもクローンの指定がない |
| サービス認可リファレンス（Amazon FSx） | 2026-11-22 には 15 の操作に対応する IAM アクションの記載なし。2026-11-23 の再確認では 20 の IAM アクションが載っていた。画面が呼ぶ 15 操作と、更新の 5 操作（`UpdateClusterPeer`、`UpdateStorageVirtualMachinePeer`、`UpdateSnapmirrorPolicy`、`UpdateSnapmirrorRelationship`、`UpdateSnapshotPolicy`）。リソースタイプ `cluster-peer`、`svm-peer`、`snapmirror-policy`、`snapmirror-relationship`、`snapshot-policy` の ARN の形式もある |
| AWS CloudFormation のレジストリ（`aws cloudformation list-types`、us-east-1 と ap-northeast-1） | 5 つの型が公開の型として登録されていた。`AWS::FSx::ClusterPeer`、`AWS::FSx::StorageVirtualMachinePeer`、`AWS::FSx::SnapmirrorPolicy`、`AWS::FSx::SnapmirrorRelationship` は 2026-11-06、`AWS::FSx::SnapshotPolicy` は 2026-10-30 の登録。型の定義は、作成に `fsx:CreateClusterPeer` などの IAM アクションを求める。`AWS::FSx::Volume` の定義には `CloneConfiguration` がある |
| CloudFormation テンプレートリファレンス | 5 つの型のページはなく、URL を開くと入門ページへ転送された。`AWS::FSx::Volume` のページに `CloneConfiguration` はない（2026-11-23 に更新された） |
| AWS Cloud Control API（`aws cloudcontrol list-resources` と `get-resource`、ap-northeast-1） | 5 つの型とも読み取れた。件数はコンソールの一覧と一致し、SnapMirror 関係は `State`、`Healthy`、`LagTimeInMinutes` を返した |
| AWS CDK と、Terraform の AWS Cloud Control プロバイダーの変更履歴 | 5 つの型の記載なし |
| 私のアカウントの CloudTrail | 画面の操作に対応するイベントが `fsx.amazonaws.com` から記録されている |

型の定義は公開の場所にあり、`aws fsx` の CLI では呼べなくても、`aws cloudcontrol` で型の名前を指定すれば読めました。文書のない型だったので、項目の意味、制約、作成と削除の挙動は、JSON スキーマから読み取るしかない状態でした。Cloud Control API からの作成と削除は試していません。

画面が呼んだ操作は、CloudTrail の `fsx.amazonaws.com` のイベントで確認しました。一覧画面を開くと読み取りのイベントが残り、コンソールから作成した操作の名前も同じく確認できました。削除は、検証用に作ったものだけです。

| 対象 | 読み取り（一覧画面） | 作成（コンソールが呼んだ） | 削除（検証用に作ったものだけ） |
|---|---|---|---|
| スナップショットポリシー | `DescribeSnapshotPolicies` | `CreateSnapshotPolicy` | `DeleteSnapshotPolicy` |
| SnapMirror ポリシー | `DescribeSnapmirrorPolicies` | `CreateSnapmirrorPolicy` | `DeleteSnapmirrorPolicy` |
| SnapMirror 関係 | `DescribeSnapmirrorRelationships` | `CreateSnapmirrorRelationship` | `DeleteSnapmirrorRelationship` |
| クラスターピア | `DescribeClusterPeers` | `CreateClusterPeer` | `DeleteClusterPeer` |
| SVM ピア | `DescribeStorageVirtualMachinePeers` | `CreateStorageVirtualMachinePeer` | `DeleteStorageVirtualMachinePeer` |

- 読み取り 5、作成 5、削除 5 の 15 操作で、2026-11-22 には、どれも `aws fsx` の公開 SDK のモデルにありませんでした。CloudFormation の型の定義が作成に求める IAM アクションの名前（`fsx:CreateClusterPeer` など）は、この操作名と一致します。2026-11-23 には、サービス認可リファレンスにも同じ名前のアクションが載っていました
- 検証のため、読み取りと削除の操作を、署名付きのリクエストで直接呼びました。どちらも HTTP 200 が返りました。削除は応答の確認だけで、直後に一覧から消えたかの読み戻しはしていません。この呼び方は勧めません
- 2026-11-24 時点では、この 15 の操作に更新の 5 操作を加えた 20 の操作が公開されています（[追加された API 操作](#追加された-api-操作)）

2026-11-22 に、この確認から書いた判断は次のとおりです。いずれも、2026-11-23 の告知で前提がなくなりました。

- 告知も記載もなく、正式に公開された機能として扱える根拠は、確認日の時点ではありませんでした（例外はサービス認可リファレンス）。利用の可否と今後の扱いは、AWS の発表を待つ必要があると考えました
- 段階的な展開か、プレビューか、一部のアカウントに限ったものかは分かりませんでした。画面を見たのは、私のアカウントの東京と us-east-1 だけです
- 未公開の操作は、本番の環境に送らない。名前も入力項目も、予告なく変わる可能性がありました。作成と削除の確認は、検証用に作った使い捨ての第 3 世代のファイルシステムだけで行いました
- 本番の手順や自動化には組み込まず、ONTAP の CLI・REST API を使う設計を続けるのが安全だと考えました

### 設計への影響

| これまでの前提 | 2026-11-23 以降 |
|---|---|
| スナップショットポリシーは ONTAP の CLI か REST API で作り、AWS 側からは名前を指定するだけ | AWS の API と CloudFormation で作れる。作成後にスケジュールは変えられず、CloudFormation ではスケジュールの変更がリソースの置き換えになる |
| SnapMirror のピアリングと関係の作成は、ONTAP の管理エンドポイントに入って行う | AWS の API と CloudFormation で作れる。ONTAP の資格情報を自動化の仕組みに持たせずに済み、操作は CloudTrail に残る |
| 複製の状態を見るには ONTAP に入る | `DescribeSnapmirrorRelationships` で `State`、`Healthy`、`LagTimeInMinutes`、`UnhealthyReason`、`TransferState` を読める |
| GUI で複製を扱うには、管理用のエージェントか中継の関数、外部の AWS アカウントが引き受ける IAM ロール、ファイルシステムの登録を用意する | Amazon FSx のコンソール、AWS CLI、API、CloudFormation は、同じアカウントの IAM の権限だけで動く。エージェントも中継の関数も、外部のアカウントとの信頼関係も、ファイルシステムの登録も要らない。ONTAP で以前に作った関係も、取り込みの操作なしに一覧と API に出る（上の「ONTAP で作った関係が AWS の API から見えること」） |
| 誰が操作できるかは ONTAP のロールで決める | IAM のアクションとリソースタイプで決められる。クラスターピアは AWS の外の ONTAP につながる入口なので、`CreateClusterPeer` を許す範囲を絞る。その名前を SCP や権限境界に書いて、コンソールの操作を止められるかは確かめていない |

SVM ピアで File copy と LUN copy を許可しても、コピーそのもの（LUN copy、file copy）は引き続き ONTAP の CLI・REST API の操作です。FlexCache の作成も ONTAP の CLI で行います（ユーザーガイドに手順がある）。

### SVM ピアで選べるアプリケーションと設計で読む資料

画面と API は ONTAP の設定をそのまま項目にしているので、設計は ONTAP の資料とユーザーガイドの両方で行います。

| 設計すること | 読む資料 |
|---|---|
| クラスターピアの前提（インタークラスター LIF、経路、ファイアウォール） | [AWS: クラスターピアの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-cluster-peers.html)、[NetApp: クラスターピアリングの前提条件](https://docs.netapp.com/us-en/ontap/peering/prerequisites-cluster-peering-reference.html)、[AWS: セキュリティグループで許可する通信](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limit-access-security-groups.html) |
| SVM ピアの作り方とアプリケーション | [AWS: SVM ピアの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-svm-peers.html)、[NetApp: vserver peer create（アプリケーションの指定）](https://docs.netapp.com/us-en/ontap-cli/vserver-peer-create.html) |
| SnapMirror の関係とポリシー | [AWS: SnapMirror 関係の作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-snapmirror-relationships.html)、[AWS: SnapMirror ポリシーの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-snapmirror-policies.html)、[AWS: SnapMirror によるレプリケーション](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)、[NetApp: 統合レプリケーション](https://docs.netapp.com/us-en/ontap/data-protection/snapmirror-unified-replication-concept.html) |
| スナップショットとポリシー | [AWS: スナップショット](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html)、[AWS: スナップショットポリシーの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-snapshot-policies.html) |
| クローン | [AWS: ボリュームのクローン](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones)、[AWS: ボリュームの作成](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-volumes.html) |
| FlexCache | [AWS: FlexCache によるデータの複製](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-flexcache.html)、[NetApp: FlexCache で使える機能](https://docs.netapp.com/us-en/ontap/flexcache/supported-unsupported-features-concept.html) |
| CloudFormation | [AWS::FSx::SnapmirrorRelationship](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-snapmirrorrelationship.html) ほか、上の表の型のテンプレートリファレンス |

資料はどれも 2026-11-24 に開けることを確かめました。

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws --version` で AWS CLI v2 が 2.42.2 以降かを確かめる | これらのコマンドが使える版か |
| 2 | `aws fsx describe-snapmirror-relationships` と `aws fsx describe-storage-virtual-machine-peers` を実行する | ONTAP で作った関係とピアが含まれるか |
| 3 | 結果の `Healthy` と `LagTimeInMinutes` を並べて見る | 遅れが `Healthy` に現れているか |

どの手順も読み取りだけで、リソースを変更しません。

### 期待結果

```text
手順 2 の結果に、ONTAP の CLI・REST API で作った SnapMirror 関係と SVM ピアも含まれる
手順 3 で、Healthy が true でも LagTimeInMinutes が大きい関係がありうる
```

## Read next

[Snapshot は復旧計画ではない](snapshots-are-not-a-recovery-plan.md)

このノートの確認をまとめた解説記事: [2026-11-22 時点、FSx for ONTAP のコンソールに告知なしで表示された SnapMirror・スナップショットポリシーの画面と、公開情報との照合](https://hakobiya.hatenablog.com/entry/fsxn-console-snapmirror-snapshot-policy-cli-api)（はてなブログ。英語版は [dev.to](https://dev.to/aws-builders/fsx-for-ontap-console-snapmirror-and-snapshot-policies-can-the-aws-cli-and-api-use-them-reading-2cd9)。2026-11-23 の告知を記事にも追記した）
