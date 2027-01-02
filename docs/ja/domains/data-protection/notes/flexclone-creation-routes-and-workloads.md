---
title: FlexClone は Amazon FSx のコンソール・API・CloudFormation でも作れるので、ONTAP の CLI と REST は、AWS 側に現れるまで待てない場面と ONTAP 固有の操作に限って使う
lifecycle: [design, build, operate]
domains: [data-protection, data-utilization]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones
lang: ja
---
# FlexClone を作る 4 つの窓口と、ワークロード別の選び方

FlexClone は、ONTAP の CLI と REST API のほかに、AWS 側の 3 つの窓口でも作れます。用途で窓口を選び、クローンを消した後に親をまだ消せない期間に備えます。
[🏠 リポジトリトップ](../../../../../README.md) | [Domain: データ保護](../README.md)

## このノートで学べること

- FlexClone（ボリュームのクローン）を作る窓口が、Amazon FSx のコンソール、AWS CLI と Amazon FSx API、AWS CloudFormation、ONTAP の CLI と REST API の 4 つあること
- 2026-11-23 より前は、クローンの作成は ONTAP の CLI か REST API でしかできませんでした。いまは、AWS 側の 3 つの窓口でも作れます
- 窓口によって、必要な資格情報、操作の記録（CloudTrail）、AWS 側に現れるまでの待ち、S3 Access Points を同時に付けられるかが違うこと
- 開発とテストの環境更新、CI/CD の短命な環境、AI の実験ごとの分岐、復旧点の検証、データベースのテストコピーといった用途ごとに、どの窓口から読み始めるか

## このノートが答えないこと

- 窓口ごとの所要時間の一般的な値。測定値は、リンク先の実測記録にあります。このノートには写していません
- CloudFormation でクローンを作ったあと、テンプレートを更新したときの挙動。下の「測っていないこと」の表にあります
- クローンの split（親との切り離し）を Amazon FSx の API で行えるか（理由: 範囲外。ユーザーガイドが手順を示すのはコンソールです）
- FlexCache の作成窓口。FlexCache は、この ONTAP 側の操作に変わりはありません

## 前提レベル

intermediate

## 本文

> **区分**: `documented`（AWS のドキュメントを 2027-01-01 に全文で読みました）。各窓口の実測は、リンク先のノートが区分を持ちます。このノートは、窓口と用途の対応を示す索引です。測定値は、リンク先のノートにあります。

### 結論

- **Amazon FSx の API は、ボリュームの作成でクローンを指定できます。** `CreateVolume` の `OntapConfiguration` に `CloneConfiguration` があり、親のボリューム（`ParentVolumeId`）と、任意で親の Snapshot（`SnapshotId`）を指定します。Snapshot を指定しないと、ONTAP が親の新しい Snapshot を作って、そこからクローンを作ります（[CreateCloneConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateCloneConfiguration.html)、2027-01-01 に確認）
- **CloudFormation にも `AWS::FSx::Volume` の `OntapConfiguration.CloneConfiguration` があります**（[リファレンス](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-fsx-volume-ontapconfiguration.html)、2027-01-01 に確認。プロパティの説明は「Property description not available」と表示されます）
- **2026-11-23 の告知で、スナップショット、クローン、SnapMirror が Amazon FSx のコンソール、API、CloudFormation から管理できるようになりました。** それまでは ONTAP の CLI か REST API でしか作れませんでした（[最近の更新](../../../reference/recent-updates.md)）
- **窓口の選び方は、用途が決めます。** IAM で絞り、CloudTrail に残し、ONTAP の資格情報や VPC を使わずに作るなら、AWS 側の窓口です。親と同じ場所で、ONTAP 固有の操作（split の必要容量の見積りなど）と組み合わせるなら、ONTAP の CLI と REST API が残ります

### 4 つの窓口の違い

| 窓口 | 資格情報と到達性 | 操作の記録 | AWS 側に現れるまで | 出典と実測 |
|---|---|---|---|---|
| Amazon FSx コンソール | IAM | CloudTrail | クリックの約 7 秒後に `CREATING` で一覧に出た（1 回） | [ユーザーガイド](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones)、[実測: コンソールのクローン](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) |
| AWS CLI と Amazon FSx API | IAM | CloudTrail | 要求の 1.4 秒以内に `CREATING` で一覧に出た（2026-12-20 の 6 回） | [CreateOntapVolumeConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateOntapVolumeConfiguration.html)、[実測: API のクローン](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) |
| AWS CloudFormation | IAM | スタックのイベント。CloudTrail の記録は、下の「測っていないこと」の表にあります | 下の「測っていないこと」の表にあります | [リファレンス](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-fsx-volume-ontapconfiguration.html)。クローンをテンプレートで作った実測は、このリポジトリにありません（理由: 範囲外） |
| ONTAP の CLI と REST API | `fsxadmin` か `vsadmin`、管理エンドポイントへのネットワーク到達性 | ONTAP の監査の設定次第。CloudTrail には出ません | 数百秒から千数百秒かかった観測があり、上限は分かっていません | [SnapMirror・スナップショット・クローンの使われ方](snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md)、[データ保護方式の比較](../../../reference/comparison/data-protection-methods.md) |

コンソールの行は 2026-11-22 の 1 回の観測、API の行は 2026-12-20 の 6 回の実測です。ONTAP 側の行は、別の Spoke の 1 回の観測（1,177 秒）と、1,258 秒でも現れなかった別の回で、このリポジトリでは再測定していません。

**ONTAP の CLI と REST API で作ったクローンは、Amazon FSx の API に現れるまで待ちます。** 待ちの間は、S3 Access Points のアタッチなど、AWS 側の操作の対象になりません。待ちを避けたい自動化は、AWS 側の窓口で作ります。

### AWS 側の窓口で作るときの条件

- 親は、同じファイルシステムの FlexVol か FlexGroup のボリュームです。クローンは、親と同じ SVM に作られます。別の SVM を指定すると、`IncompatibleParameterError`（親と同じ SVM である必要がある）で拒否されます（2027-01-02 に確認）。ONTAP の REST API では、`clone.parent_svm` を指定して別の SVM にクローンを作れました（[測定の記録](../../performance/notes/clone-analytics-isolation-and-qos.md)）
- クローンがある間は、親のボリュームと、クローンの元になった Snapshot を削除できません
- 親から切り離す split は、クローンが親と共有していたデータを、クローン自身の容量にコピーする操作です。ユーザーガイドが手順を示すのは、コンソールです
- クローンのボリュームを削除しても、削除したクローンは ONTAP の回復キューに 12 時間以上残り、その間は親を削除できません。確認と解消の手順は、下の「クローンを消しても親を消せない期間」にあります

### クローンを消しても親を消せない期間

クローンのボリュームを削除しても、親のボリュームをすぐには削除できないことがあります。

| 出どころ | 内容 |
|---|---|
| AWS のユーザーガイド | 親のボリュームは、クローンがある間は削除できません。クローンを削除するか、split が先に要ります（[ボリュームの削除](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/deleting-volumes.html)、[ボリュームのクローン](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html#volume-clones)）。この 2 ページに、回復キューの記述は見つかりませんでした（2027-01-02 に全文を読んだ） |
| NetApp のドキュメント | `volume delete` で削除したボリュームは、部分的に削除された状態になり、既定で 12 時間以上、回復キュー（volume recovery queue）に保持されます。SVM を削除するとキューも空になります（[Protection against accidental volume deletion](https://docs.netapp.com/us-en/ontap/volumes/protection-accidental-volume-deletion-concept.html)） |
| NetApp の CLI リファレンス | `volume recovery-queue purge -vserver <svm> -volume <キューの中の名前>` が、キューからボリュームを取り除きます。advanced 特権が要ります（[volume recovery-queue purge](https://docs.netapp.com/us-en/ontap-cli-9141/volume-recovery-queue-purge.html)） |
| この Hub の実測 | 2027-01-02、ap-northeast-1、ONTAP 9.19.1P4D3。AWS の API で 11 本、ONTAP の REST で 1 本のクローンを削除すると、12 本すべてがキューに残り、親 6 本の削除が「クローンがある」の理由で失敗しました。キューの 12 本を purge すると、親を数分以内に削除できました（[測定の記録](../../performance/notes/clone-analytics-isolation-and-qos.md)）。同じ挙動は、LUN のクローンでも記録があります（[クローンを消しても親が消せない期間](../../block-storage/notes/lun-layout-decides-recovery-granularity.md#クローンを消しても親が消せない期間)） |

- キューの中のボリュームは、`<元の名前>_<数字>` の名前になり、Amazon FSx の API の一覧には現れません。AWS 側で消すと失敗する理由は、`describe-volumes` の `LifecycleTransitionReason` に「クローンがある」と出ます
- FSx for ONTAP では、`fsxadmin` で ONTAP の REST の private CLI を使えます。`GET /api/private/cli/volume/recovery-queue` で一覧を読み、`POST /api/private/cli/volume/recovery-queue/purge` に `vserver` と `volume`（キューの中の名前）を渡します
- purge は戻せません。キューには、ほかの人が削除したボリュームも入ります。自分が作って消したクローンの名前だけを渡してください
- 撤去の順序は、クローンを削除する、キューを確認して自分の分を purge する、親を削除する、の順です。自動化する場合は、この順序を撤去の手順に入れます

### ワークロード別の読み始め

| 用途 | 向く窓口 | 最初に読む | 防ぐ問題 |
|---|---|---|---|
| 開発とテストの環境を、本番のコピーで更新する | コンソール、API。繰り返すなら API か CloudFormation | [アプリの作業用ボリュームを FlexClone で払い出す](snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md#アプリの作業用ボリュームを-flexclone-で払い出す選択肢と1-ボリューム固定との比較) | 元のボリュームの削除が止まる、split に容量が要る、ボリューム数の上限 |
| CI/CD で短命の環境を作って消す | API（VPC 外の Lambda から。Step Functions の Amazon FSx 連携は、2026-11-29 の記録で `CloneConfiguration` を受け付けませんでした） | [Serverless Patterns の 2026-11 アップデート](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/ja/fsx-ontap-2026-11-updates.md) | ONTAP の資格情報と VPC 内の Lambda を、クローン作成のためだけに持つ |
| AI エージェントの実験ごとに、データを分岐する | API か CloudFormation。S3 Access Points を付けるなら [クローンの直後に付ける](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) | [データセットの版と実験ブランチ](../../data-utilization/notes/dataset-versions-and-experiment-branches.md#実験ブランチ--flexclone-の効果と-3-つの制約)、[研究データセットの再現](../../data-utilization/notes/reproducible-research-datasets-for-agents.md) | ボリューム数の上限、QoS を引き継がないこと、実験の記録に残す識別子 |
| 障害やランサムウェアの後に、復旧点を検証する | 復旧点の Snapshot を、Amazon FSx の API で ID に引いてから指定して作る（Snapshot の ID を指定して作れた実測が 1 回ある） | [データ保護方式の比較 — リストアテスト](../../../reference/comparison/data-protection-methods.md#リストアテスト) | 検証用クローンが、親の削除を止めたまま残る |
| LUN を含むデータベースのテストコピー | クローンの作成は AWS 側でも可。LUN のマッピングは ONTAP 側 | [LUN を含むデータベースは静止せずに戻せる](../../block-storage/notes/a-database-on-luns-recovers-without-quiescing.md) | クローンの中の LUN は、親と別のディスクとして見えること |
| プロトコルやセキュリティスタイルを変える前の試験 | どの窓口でも。`volume modify` は ONTAP 側 | [プロトコルを足すのにクローンは要らない](../../multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) | 本番のボリュームで先に変えてしまう |
| 移行の切り替えの直前の確認 | 移行ツールが ONTAP 側で作るので、窓口は選べない | [ATX のクローンの容量](../../../playbooks/03-migrate/notes/atx-finalize-flexclone-capacity.md) | split の後の容量の見込み違い |

### ONTAP の CLI と REST API が残る場面

- split の必要容量の見積り（`volume clone show -estimate`）は、ONTAP の CLI です（[データ保護方式の比較](../../../reference/comparison/data-protection-methods.md)）
- LUN のマッピング、export policy、SMB 共有、セキュリティスタイルの変更など、クローンを作った後の ONTAP 固有の設定は、ONTAP 側です
- 移行ツールや既存の運用が、ONTAP 側でクローンを作る場合は、作成の窓口を選べません。AWS 側に現れるまで待つ前提で組みます

### 測っていないこと

| 項目 | 理由 | 確かめる条件 |
|---|---|---|
| CloudFormation でクローンを作った実測。AWS 側に現れるまでの秒数と、CloudTrail の `CreateVolume` の記録を含む | 範囲外 | `AWS::FSx::Volume` に `CloneConfiguration` を書いたスタックを作り、削除まで 1 回通せること |
| CloudFormation でクローンを作ったあとの、テンプレートの更新 | 範囲外 | 作ったスタックのテンプレートを更新し、`describe-volumes` でクローンと親の関係が保たれていること |
| API での split | 範囲外 | 親から切り離す操作が、Amazon FSx の API にあるかを、API リファレンスで確かめること |
| ARP が取る Snapshot を `SnapshotId` に指定してクローンを作る操作 | 範囲外。一覧には出るが、ARP の Snapshot を使う操作は行っていない | ARP の Snapshot を持つボリュームで、その `SnapshotId` を指定して `CreateVolume` を 1 回実行できること。ARP の Snapshot は、削除の順序に制約があるので、使い捨てのボリュームで行う |
| 窓口の違いによる、クローンの性能や容量の差 | 範囲外 | 同じ親から、AWS 側と ONTAP 側でクローンを作り、同じ負荷をかけられること |

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws fsx create-volume` に `OntapConfiguration` の `CloneConfiguration`（`ParentVolumeId`）を指定して、クローンを 1 つ作る | AWS 側の窓口で作れること |
| 2 | `aws fsx describe-volumes` を 5 秒間隔で実行し、`CREATING` で現れるまでの秒数と、`CREATED` までの秒数を記録する | 作成の直後から一覧に出ること |
| 3 | 比べるときは、同じ親から ONTAP の CLI で `volume clone create` し、手順 2 と同じ方法で現れるまでを測る | 経路による待ちの差 |
| 4 | CloudTrail で、手順 1 の `CreateVolume` の記録を読む | 操作が残り、`requestParameters` に親が入ること |

### 期待結果

```text
AWS 側の窓口: 作成の直後から describe-volumes に出る
ONTAP 側の窓口: 現れるまで数百秒以上かかることがある（自環境の値を記録する）
CloudTrail: AWS 側の窓口の CreateVolume が残る。ONTAP 側は残らない
```

## Read next

[コンソールで作ったクローンは API に即座に現れ、S3 Access Points まで 1 回の観測で約 93 秒](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md)

<!-- lang-switcher:start -->
🌐 [日本語](flexclone-creation-routes-and-workloads.md) | [English](../../../../en/domains/data-protection/notes/flexclone-creation-routes-and-workloads.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->
