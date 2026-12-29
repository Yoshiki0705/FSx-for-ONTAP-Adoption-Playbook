---
title: Amazon EFS と FSx for ONTAP の選び分け — プロトコルで決まらないときは、データの鮮度・復旧点・課金単位で決まる
lifecycle: [assess, design, build, operate]
domains: [cost, data-protection, data-utilization, performance]
evidence: documented
source: https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/
lang: ja
---
# Amazon EFS と FSx for ONTAP の選び分け

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

---

## 結論

**NFSv4 系の Linux クライアントだけで足りるとき、Amazon EFS と Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）はどちらも選べます。** プロトコルと OS で決まる範囲は [ファイルストレージの選択肢の比較](file-storage-options.md) にあります。この文書は、その後に残る 6 つの軸を扱います。

| 軸 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| データの鮮度 | ファイルとして読む側に複製の遅れはありません。S3 API で読むには S3 へのコピーが要り、DataSync のスケジュール実行は最短 1 時間です | 同じボリュームを S3 Access Points で直接読むので、複製の遅れがありません。書いてから反対側の経路で読めるまでの測定値は、4 方向すべて p50 44 ms 以内です |
| 復旧点と復旧 | AWS Backup は最短 1 時間、EFS レプリケーションの RPO は 15 分です。復元物は元の場所ではなく復元用ディレクトリに出ます | スナップショットから利用者が自分でファイルを戻せます。SnapMirror は最短 5 分、AWS Backup は最短 1 時間です |
| 改ざん耐性 | AWS Backup のボールトで隔離します | ボールトに加えて、ボリューム単位の Tamperproof スナップショットと SnapLock、ARP を選べます。Tamperproof スナップショットと SnapLock は戻せない設定です |
| 接続範囲 | 別 VPC と別アカウントの VPC からマウントでき、別アカウントの EFS へ複製できます。ONTAP との複製はありません | 同じ接続に加えて、オンプレミスと別アカウントの ONTAP と SnapMirror、FlexCache でつなげます。Google Cloud NetApp Volumes の ONTAP モードとの FlexCache は、両方の向きをこのリポジトリで測りました（[接続範囲の違い](#接続範囲の違い)） |
| 読みの待ち時間 | Standard は先頭の 1 バイトまで約 3 ms、IA と Archive は 77.6〜119.2 ms でした（東京、1 回） | 64 KiB の読みは、SSD（`None`）が 1 回あたり 1.8 ms、容量プール（`All`）が 28.5 ms でした。同じ 7 つの読み方で、`None` は EFS の Standard の 0.25〜0.76 倍の時間でした（[読みの待ち時間](#読みの待ち時間)） |
| 課金単位と階層化 | 使った量（保存量と読み書きの量）に課金します。最小構成はありません | 確保した量（SSD、スループット、IOPS）に課金します。コールドデータは容量プールへ移り、読み出しはリクエスト数で課金します |

**どちらかが常に有利という結論は出ません。** 同じ条件で月額を試算すると、保存量が小さく読み書きが少ないほど EFS が低く、読み取りの量が増えるほど FSx for ONTAP との差が縮みます（[月額の試算](#月額の試算)）。要件が鮮度と復旧の側にあるときは、下の「[選び方](#選び方)」の確認項目を上から当ててください。

> **区分**: `documented`。AWS の公開ドキュメントと Price List API を 2026-12-25 に読んだ範囲です。「測定値」と書いた箇所は、このリポジトリの別のノートが東京リージョンで測った値の引用で、この文書では新たに測っていません。月額は単価からの導出値で、請求額ではありません。
>
> **復旧時間の実測値は含みません。** RTO の値を示すには、復元にかかった時間の測定が要ります。

---

## 判定規則

**この文書は、AWS 上の 2 つのサービスの使い分けです。** AWS ブログ [AWS ファイルストレージサービスの選び方](https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/)と同じく、要件から選択肢を絞ります。人も AI エージェントも、次の手順で同じ結論に着きます。

1. 要件を、下の R1〜R5 ごとに「要る」「要らない」「不明」で判定する
2. 「要る」が 1 つでもあれば、その行の判定が結論です。結論には、当てはまった ID を書く
3. すべて「要らない」なら、費用（C1）と読みの待ち時間（C2）を、自分のデータの量と読み方で測って決める
4. 「不明」があれば、結論を出さず、不明な ID と、確かめる要件を書く

| ID | 要件 | Amazon EFS | FSx for ONTAP | 要るときの判定 |
|---|---|---|---|---|
| R1 | NFSv3、SMB、iSCSI、Windows、macOS のクライアントから使う | 使えません（NFSv4 系の Linux のみ） | 使えます | FSx for ONTAP |
| R2 | 同じデータを、ファイルと S3 API の両方から、コピーを挟まず秒以内で使う | S3 へのコピーが要ります（DataSync は最短 1 時間） | S3 Access Points で同じボリュームを直接読みます | FSx for ONTAP |
| R3 | 既存の ONTAP（オンプレミス、Google Cloud NetApp Volumes の ONTAP モードなどの他クラウドの ONTAP、別の AWS アカウントや VPC の FSx for ONTAP）と、SnapMirror か FlexCache でつなぐ | つなげません（コピーで移します） | つなげます（他クラウドごとの文書と測定は[接続範囲の違い](#接続範囲の違い)） | FSx for ONTAP |
| R4 | Tamperproof スナップショット、SnapLock、ARP のいずれかを使う | 使えません（ボールトの隔離とロックのみ） | 使えます（戻せない設定です） | FSx for ONTAP |
| R5 | 利用者が自分でスナップショットからファイルを戻す、または復旧点の間隔を 15 分未満にする | 復元は復元用ディレクトリへ、複製の RPO は 15 分です | スナップショットから戻せ、SnapMirror は最短 5 分です | FSx for ONTAP |
| C1 | 保存量が小さく、読み書きが少なく、使い方が不規則 | 使った量に課金され、最小構成がありません | 確保した量が固定費です | 測って決める（[月額の試算](#月額の試算)） |
| C2 | 1 回の読みの許容時間が短い、またはコールドデータの一部を繰り返し読む | Standard の 7 つの読み方は、FSx for ONTAP の `None` の 1.3〜4.0 倍の時間でした | `None` は短く、`All` は 1 秒を超える読み方があります | 測って決める（[読みの待ち時間](#読みの待ち時間)） |

R1〜R5 のどれにも当たらない場合だけ、2 つは要件で分かれません。そのとき残る判断材料は、C1 と C2 です。**どちらかが常に有利という結論は出ません。** R1〜R5 は、EFS に当該機能がないために決まる行です。

---

## 比較の観点の出どころと追加した観点

**公式の比較と選び方の記事が使う観点は、ワークロードの種類、プロトコルと OS、性能のチューニング、料金モデルに集まっています。** データを AI や分析に使うときの鮮度、復旧の粒度、階層化の課金の違いは、その外にあります。観点は次の資料から取りました（2026-12-25 に全文を読んだもの）。

| 資料 | 使っている観点 | この文書での扱い |
|---|---|---|
| [AWS の製品比較（EFS と FSx for ONTAP）](https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/) | 向くワークロード、主な機能、料金モデル（保存量課金と確保量課金）、無料利用枠 | 料金モデルを「課金単位」の軸にしました |
| [AWS ファイルストレージサービスの選び方（AWS ブログ、2023 年公開）](https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/) | プロトコル、利用 OS、`nconnect` などの性能調整、AZ 間の分散による小さなファイルの遅延、Lambda と Fargate からの利用、リージョン、実データでの PoC | プロトコルと性能は既存の比較に委ね、コンピュートからの利用と小さなファイルを「見落とされやすい観点」に入れました |
| [Well-Architected SAP Lens 14.3](https://docs.aws.amazon.com/wellarchitected/latest/sap-lens/best-practice-14-3.html) | アクセスパターン（小さなファイルの多さ、並列書き込み、書き込みと読み取りの比）、スナップショット・クローン・複製 | アクセスパターンを選び方の確認項目に入れました |
| [AI データセットの保存先の計画（外部の解説記事）](https://www.cloudspress.com/how-to-plan-storage-for-large-ai-datasets-and-video-archives/) | アクセス頻度、更新の仕方、RPO と RTO、保持期間、復元訓練、平常時・大規模復元・再処理の 3 場面での総費用 | 観点の確認にだけ使い、数値は取っていません |
| AWS のサービス別ドキュメント（EFS、AWS Backup、DataSync、FSx for ONTAP） | 復旧の仕組み、階層化、料金、上限 | 数値の根拠はすべてここから取りました |

**この文書で追加した観点は 3 つです。** 資料を横断して比べたときに、どの資料にも一箇所にまとまっていなかったものです。

1. データの鮮度（書いてから、読みたい経路で読めるまで）
2. 復旧の粒度と、復元物の置き場所
3. 階層化の判定単位と、コールドデータを読んだときの課金

外部の解説記事も、保存先を選ぶ前に、復元時間、転送容量、取り出し費用、復旧目標をモデル化するよう書いています。さらに、平常時、大規模な復元、全件の再処理の 3 つの場面で総費用を見積もるよう勧めています。平常時に最も安い階層が、全件を読む月には最も高くなることがあるためです。この文書の月額の試算にも、この考え方を入れました。

---

## 観点の一覧

| # | 観点 | 決まる範囲 | 本文の節 |
|---|---|---|---|
| 1 | プロトコルと OS | NFSv3、SMB、iSCSI、Windows が要るかで選択肢が絞られます | [既存の比較](file-storage-options.md) |
| 2 | データの鮮度 | 書いたデータを S3 API や分析基盤で読めるまでの時間 | [データの鮮度](#データの鮮度) |
| 3 | AI・分析サービスへの接続口 | Bedrock Knowledge Bases、VPC 外のエージェント、Glue | [AI・分析サービスへの接続口](#ai分析サービスへの接続口) |
| 4 | 復旧点と復旧時間 | 取得間隔、復元の粒度、復元物の置き場所 | [復旧点と復旧時間](#復旧点と復旧時間) |
| 5 | 改ざん耐性とアクセス制御 | ボールト、Tamperproof スナップショットと SnapLock、権限の仕組み | [改ざん耐性とアクセス制御](#改ざん耐性とアクセス制御) |
| 6 | コスト構造と階層化 | 課金単位、最小構成、階層化の違い、アクセスパターン別の損益分岐 | [コスト構造と階層化](#コスト構造と階層化) |
| 7 | 性能の形と読みの待ち時間 | クライアント単位の上限、`nconnect`、階層ごとの 1 回の読みの時間 | [既存の比較](file-storage-options.md)、[読みの待ち時間](#読みの待ち時間) |
| 8 | 接続範囲 | 別 VPC、別アカウント、オンプレミス、他クラウドの ONTAP との接続 | [接続範囲の違い](#接続範囲の違い) |
| 9 | 見落とされやすい観点 | 小さなファイル、リージョン、変更の検知、退出経路 | [見落とされやすい観点](#見落とされやすい観点) |

---

## データの鮮度

**書いたデータを、読みたい経路で読めるまでの時間は、経路にコピーが挟まるかどうかで桁が変わります。** 次の表は、書き込みから読み手に見えるまでの時間を経路ごとに並べたものです。

| 経路 | 書き込みから読めるまで | 区分と出どころ |
|---|---|---|
| EFS をマウントした別クライアントが読む | コピーも同期も挟まないので、複製の遅れはありません。クライアントの属性キャッシュの影響は、この文書では測っていません | 構造から言えること |
| EFS のファイルを DataSync で S3 へ写す | スケジュール実行の最短間隔は 1 時間です。1 時間より短い間隔では、スケジュールを組めません | `documented`。[DataSync のスケジュール](https://docs.aws.amazon.com/datasync/latest/userguide/task-scheduling.html) |
| EFS を別のファイルシステムへレプリケーションする | 初回の同期のあと、ほとんどのファイルシステムで RPO は 15 分です。変更が頻繁で、ファイルが 1 億個を超えるか 100 GB を超えるファイルがあると、15 分を超えることがあります | `documented`。[EFS レプリケーション](https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html) |
| S3 のバケットを正本にして S3 Files でファイルとして読む | S3 で書く → ファイルで読む p50 1,533 ms、ファイルで書く → S3 で読む p50 63,769 ms。後者は、書き込みが止んで 60 秒待ってから S3 へ書き出す仕組みの待ちが乗ります | 測定値（2026-09-01、東京、n=30）と、[S3 Files の同期の仕様](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)。最大反映時間の記載は見つかりません |
| FSx for ONTAP のボリュームを S3 Access Points で読む | ファイルで書く → S3 API で読む p50 44 ms、S3 API で書く → NFS で読む p50 3 ms。4 方向すべてで p50 44 ms 以内です。コピーを挟まず、同じボリュームを読みます | 測定値（2026-08-09、東京、n=30、NFSv3、`actimeo=0`、64 B）。[4 方向の実測](../../domains/data-utilization/notes/how-long-until-a-write-is-visible.md) |
| FSx for ONTAP を別のファイルシステムへ SnapMirror で複製する | 転送スケジュールは最短 5 分です | `documented`。[SnapMirror のスケジュール](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html) |
| FSx for ONTAP のファイルを S3 のバケットへサーバー側でコピーする | 64 B のファイルで 0.07〜0.35 秒（21 回）。バケットからボリュームへの 1 GiB のコピーは 11.6〜19.8 秒です | 測定値（2026-11-30、東京）。[サーバー側コピーでつなぐ](../../domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md) |

**測定値の読み方に 2 つの注意があります。** 1 つ目は、NFSv3 の既定のマウントで、書く前に存在しないディレクトリを引いたクライアントには、そのディレクトリが約 28〜30 秒見えない例外があることです（FSx for ONTAP で測定、NFS クライアントのキャッシュが原因と考えています）。この種の遅れは、EFS を NFS で読む場合にも同じ仕組みで起こりえますが、EFS では測っていません。2 つ目は、p50 と p90 は実測の分位点で、保証値ではないことです。

**変更を検知して処理を起動する経路は、どちらも S3 のイベント通知に頼れません。** FSx for ONTAP の S3 Access Points は、`GetBucketNotificationConfiguration` を [サポートしない操作](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html) に挙げています。[FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) は、この制約の下で ONTAP の FPolicy を試した記録（`docs/aws-feature-requests/native-s3ap-notifications-evidence.md`、2026-08-26、ONTAP 9.18.1P3D1）を持っています。FPolicy は NFS と SMB 経由の書き込みを検知し、S3 Access Points 経由の操作は検知しませんでした。そのため、S3 Access Points 経由で書き込まれるデータの変更は、定期的な一覧取得で拾います。EFS は、ファイルの作成や変更を EventBridge へ通知する機能がないと、AWS re:Post の回答が述べています（3 年前の回答で、公式ドキュメントでは確認できていません）。

**鮮度の要件は、待つ側がどちらかで決めます。** S3 API の側で書いてファイルの側で読む経路と、その逆の経路では、必要な反映速度が違います。ファイルで書いたデータを S3 API のジョブが拾う経路が、処理の流れの途中にあるかどうかを先に確認してください。

---

## AI・分析サービスへの接続口

接続口の違いは、**データを別の場所へ写すか、元の場所のまま読むか**に表れます。

| 接続先 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| Amazon Bedrock Knowledge Bases | データソースの一覧（Amazon S3、Confluence、SharePoint、Salesforce、Web クローラー、カスタム）に EFS はありません。S3 へ DataSync で写すか、カスタムのデータソースで送ります | 一覧には載りませんが、S3 Access Points のエイリアスを S3 のデータソースにする [AWS 公式のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html) があります。ネットワークの起点は Internet が前提です |
| VPC を持たないエージェント実行環境 | AgentCore Runtime の `efsAccessPoint` でマウントします | マウントする項目はなく、S3 Access Points（ネットワークの起点は Internet）を SDK で読みます。測定値（2026-12-04、`us-east-1`、1 回） |
| 表形式の分析（Glue、Athena） | S3 へ写してから Glue のテーブルにします | S3 Access Points のエイリアスを場所にした Glue のテーブルで読めました。Lake Formation の認可と S3 Access Grants は、Access Point を対象にできませんでした。測定値（2026-12-04、1 回） |
| コンピュートからの利用 | AWS ブログは、Lambda と Fargate などから使えることを EFS の特徴として挙げています | 同じ記事は FSx for ONTAP の特徴として、NFS と SMB に加えて iSCSI と ONTAP の機能群を挙げています。Lambda と Fargate からの直接のマウントは、記事では扱っていません |
| 利用者・アプリ単位の絞り込み | EFS アクセスポイントで、ユーザー ID とルートディレクトリを強制し、IAM のポリシーと組み合わせます | Access Point のポリシーに、エージェントの ID を条件として書けました。測定値（2026-12-04）。ONTAP 側の権限は別に適用されます |

**2026-12-25 に EFS、DataSync、Bedrock Knowledge Bases のドキュメントを読んだ範囲では、EFS のファイルを S3 API で直接読む仕組みは見つかりませんでした。** DataSync は EFS と S3 の間の転送に対応しています。S3 Files は S3 のバケットを正本にしてファイルとして見せる別の仕組みで、EFS に置いたファイルを S3 へ出す仕組みではありません。機能は後から追加されるので、設計に使う前に最新の What's New を確認してください。

詳細は [AI のアクセス経路の選び方](finops-for-ai-access-paths.md)、[VPC 外のエージェントがデータを読む経路](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)、[S3 Access Points の制約](../../domains/data-utilization/notes/s3-access-point-constraints.md) にあります。FSx for ONTAP の S3 Access Points には、アップロード 50 GiB まで、Object Versioning・Object Lock・Object Lifecycle・条件付き書き込みなどが非対応という制約があります（[互換性の表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)）。

---

## 復旧点と復旧時間

復旧の手順と時間は、**取得の間隔、復元の粒度、復元物の置き場所**の 3 点で変わります。

| 項目 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| 取得の最短間隔 | AWS Backup のスナップショット方式は最短 1 時間です。ポイントインタイム復旧には対応していません。EFS レプリケーションの RPO は 15 分です | スナップショットは、ポリシーで間隔を決めます。既定のポリシーは、毎時（最大 6 個）、日次（2 個）、週次（2 個）です。SnapMirror は最短 5 分、AWS Backup は最短 1 時間です。ポイントインタイム復旧には対応していません |
| 事前の保護（既定） | コンソールで作った場合は、AWS Backup の自動バックアップが既定で有効です（日次、保持 35 日）。CLI と API で作った場合は、One Zone だけが既定で有効です | すべてのボリュームに `default` のスナップショットポリシーが付きます。ARP は、ONTAP 9.19.1P4 の第 1 世代で、新規ボリュームで無効でした（測定値） |
| ファイル・ディレクトリ単位の復元 | AWS Backup のアイテム単位の復元で、パスを指定します。ワイルドカードは使えず、大文字小文字を区別します | 利用者が自分で戻せます。Linux と macOS は `.snapshot` ディレクトリからコピー、Windows は「以前のバージョン」です |
| 復元の前提 | 既定のバックアップボールトのアクセスポリシーは、復元の開始（`backup:StartRestoreJob`）も拒否します。初回の復元の前に、ポリシーを編集します | ボリュームのバックアップからの復元には、復元先のファイルシステムと SVM が要ります（[データ保護方式の比較](data-protection-methods.md)） |
| 復元物の置き場所 | 元の場所には戻らず、ルート直下の `aws-backup-restore_<日時>` に出ます。手で元の場所へ移します。上書き復元には対応していません | スナップショットからのコピー先は、利用者が決めます。ボリュームのバックアップは、新しいボリュームへ復元します |
| 復元の速度（文書の目安） | 1 秒あたり 1,500 ファイルか 200 MBps の遅い方。大きなファイルやディレクトリでは下がります | スナップショットからのファイルコピーは、通常のクライアント I/O です。専用の目安値は文書にありません |
| 取得中の整合性 | 取得中の変更で、重複・欠落・ずれが起こりえます。アプリの停止か、変更のない時間帯での取得を勧めています | スナップショットはボリューム単位の時点像です。アプリの整合性は別に設計します |
| 件数の上限 | コンソールでのアイテム単位の復元は、本文が 10 件まで、手順と API の説明が 5 件までと書いていて、同じページ内で食い違います | 1 ボリュームあたりスナップショット 1,023 個、バックアップ 4,091 個です |
| 容量への影響 | AWS Backup のバックアップストレージに課金します | スナップショットは、変更された分が SSD 容量を消費します。スナップショットはボリュームのバックアップに含まれません |

**復旧の時間を見積もるときの計算の例です。** EFS の文書の目安（200 MBps、1 秒あたり 1,500 ファイル）から割り算した導出値で、測定値ではありません。

| 復元するもの | 計算 | 結果 |
|---|---|---|
| 1 TiB（ファイル数が少ない場合） | 1,048,576 MiB ÷ 200（MBps を MiB/秒とみなす） | 約 5,243 秒（約 87 分） |
| 1,000 万ファイル | 10,000,000 ÷ 1,500 ファイル/秒 | 約 6,667 秒（約 1.9 時間） |

文書は「遅い方」が決めると書いているので、1 TiB で 1,000 万ファイルなら、ファイル数の側の約 1.9 時間が下限の目安です。復元物は復元用ディレクトリに出るので、元の場所へ戻す作業の時間は含みません。FSx for ONTAP のスナップショットからボリューム全体を戻す操作の所要時間は、この文書では測っていません。

**スナップショットがあることと、復旧できることは別です。** スナップショットは同じボリュームの中にあり、ボリュームやファイルシステムの喪失は守りません（[Snapshot があることと復旧できることは別](../../domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md)）。FSx for ONTAP のバックアップ、複製、スナップショットの守備範囲は [データ保護方式の比較](data-protection-methods.md) にあります。

---

## 接続範囲の違い

**VPC、アカウント、クラウドをまたぐときの違いは、ONTAP との接続の有無に集まります。** 次の表は、AWS と各社の文書を 2026-12-29 に読んだ範囲です。

| 構成 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| 別 VPC のクライアントから使う | VPC ピアリングか Transit Gateway でつなぎます。別アカウントの VPC でも使えます（[EFS の手順](https://docs.aws.amazon.com/efs/latest/ug/efs-different-vpc.html)） | 別の VPC（別アカウント、別リージョンも）から使えます。Multi-AZ は、配置した VPC の外から NFS、SMB、管理の接続を使うときに Transit Gateway が要ります。Single-AZ は要りません（[クライアントの接続](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html)） |
| 別の AWS アカウントへ複製する | EFS のレプリケーションが、別アカウントに対応します。IAM ロールの指定が必須です（[EFS のレプリケーション](https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html)）。RPO は 15 分です | SnapMirror です。両側でクラスターピアを作り、別アカウントでは相手の管理者が対のピアを作ります。コンソールの Replicate volume は、同じアカウントと同じリージョンの中だけです。最短 5 分です（[SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)） |
| 別 VPC の FSx for ONTAP との複製とキャッシュ | EFS 同士のレプリケーションです | SnapMirror と FlexCache は、VPC ピアリング、Transit Gateway、Direct Connect、Site-to-Site VPN でつないだネットワーク同士で使えます。すべてのインタークラスター LIF 同士の疎通と、セキュリティグループの許可が前提です（[クラスターピア](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-cluster-peers.html)）。SnapMirror と FlexCache のために Transit Gateway は要りません（[クライアントの接続](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html)） |
| オンプレミスの ONTAP | ONTAP との複製はありません。DataSync などのコピーで移します | SnapMirror は双方向です。FlexCache は、オンプレミスが origin で FSx for ONTAP がキャッシュ、FSx for ONTAP が origin でオンプレミスがキャッシュ、FSx for ONTAP 同士の 3 構成です（[FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-flexcache.html)） |
| 他クラウドの ONTAP 系サービス | 同上 | 下の補足 |

**他クラウドの ONTAP 系サービスとの組み合わせは、サービスとモードで違います。**

- AWS の文書が SnapMirror の相手に挙げるのは、別の FSx for ONTAP とオンプレミスの ONTAP です。FlexCache の構成も、上の 3 つです。2022 年の [AWS Storage Blog](https://aws.amazon.com/blogs/storage/caching-data-using-amazon-fsx-for-netapp-ontap/) は、origin に Cloud Volumes ONTAP も挙げています
- Azure NetApp Files の[移行アシスタント](https://learn.microsoft.com/en-us/azure/azure-netapp-files/migrate-volumes)は、オンプレミスの ONTAP と Cloud Volumes ONTAP（ONTAP 9.14.1 以降）を元にできます。元のボリュームの Snapshot locking は、無効にする必要があります。Tamperproof スナップショットを使うボリュームは、そのままでは元にできません
- Google Cloud NetApp Volumes の ONTAP モード（Flex Unified）は、ストレージプールが 1 つの ONTAP クラスターに当たり、ボリューム、スナップショット、レプリケーションを ONTAP の REST API で作って管理します（[ONTAP モードの概要](https://docs.cloud.google.com/netapp/volumes/docs/ontap/overview)）。クラスターピアと SVM ピアを作ると SnapMirror と FlexCache を使え、SnapMirror は、どの ONTAP からも ONTAP モードへ、ONTAP モードからどの ONTAP へも送れると書かれています（[Peer clusters and SVMs](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms)、2026-12-29 に確認）
- このリポジトリでは、FSx for ONTAP と Google Cloud NetApp Volumes の ONTAP モードの間で、クラスターピアと SVM ピア（SnapMirror と FlexCache の両方を許可）を作り、FlexCache を両方の向き（FSx for ONTAP が Origin、Google Cloud NetApp Volumes が Origin）で測りました。SnapMirror も、FSx for ONTAP から Google Cloud NetApp Volumes への関係を作り、Break のあとに逆向きの Reverse Resync で同期し直したことが 1 回あります（FlexCache は 2026-12-17〜19、SnapMirror は 2026-09-29〜10-06、東京と asia-northeast1、HA VPN。[GCP と FSx for ONTAP のピアリングとレプリケーション](../gcp-to-fsx-ontap-peering-and-replication-open-items.md)）
- Google Cloud NetApp Volumes の Standard、Premium、Extreme のサービスレベルは、[外部レプリケーション](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview)と[ボリューム移行](https://docs.cloud.google.com/netapp/volumes/docs/migrate/ontap/overview)で、ONTAP 系のシステムを元にして SnapMirror で受けます。許可リスト制の GA です
- Azure NetApp Files と FSx for ONTAP の組み合わせは、上の Azure の文書に書かれていません。書かれていないことは、使えないことを意味しません。確かめる条件は、FSx for ONTAP のインタークラスター LIF と相手の LIF が、Direct Connect か Site-to-Site VPN 越しに互いに疎通し、クラスターピアの状態が Available になることを、1 ボリュームで確かめられることです

---

## 改ざん耐性とアクセス制御

**どちらも、バックアップの置き場所を本番から分けるところまでは同じ手段を使えます。** その先の手段は違います。

| 論点 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| バックアップの隔離 | AWS Backup の論理エアギャップボールトとクロスリージョン・クロスアカウントのコピーに対応します（AWS Backup の機能表、2026-12-25） | 同じです |
| 復旧ポイントの削除の防止 | 既定のバックアップボールトのアクセスポリシーは、復旧ポイントの削除を拒否します。ポリシーを編集すると削除できます | 論理エアギャップボールトのほかに、ボリューム単位の Tamperproof スナップショットと SnapLock があります（違いは下の表）。保持期間は戻せないので、人の承認が前提です |
| ランサムウェアの検知 | AWS Backup のマルウェア保護（Amazon GuardDuty 連携）は、EFS を対象にしません（機能表で「No」。スキャン対象は EC2、EBS、S3） | 同じく AWS Backup のマルウェア保護は対象外です。代わりに ONTAP の ARP をボリュームごとに有効にします。第 1 世代の新規ボリュームでは無効で、有効化が要りました（測定値） |
| 権限の仕組み | POSIX の権限です。ACL、Kerberos、mandatory locking は EFS の Quotas に非対応と書かれています。IAM のポリシーとアクセスポイントで入口を絞ります | NFS と SMB の両方の権限モデルを使えます。詳細は [アクセスを絞る手立ての比較](access-restriction-options.md) にあります |

**Tamperproof スナップショットと SnapLock は、守る範囲と、管理者でも消せないかが違います。**

| 手段 | 守る対象 | 保持期限までの管理者による削除 | 補足 |
|---|---|---|---|
| Tamperproof スナップショット（Snapshot locking） | スナップショット | ONTAP の管理者でも消せません。SnapLock ボリュームでなくても使えます | SnapLock Compliance ほど「消せない」性質は強くありません（[NetApp の技術レポート](https://docs.netapp.com/us-en/ontap-technical-reports/ransomware-solutions/ransomware-snaplock-tamperproof-snapshots.html)）。AWS の API にパラメーターがありません |
| SnapLock Compliance | ボリューム内のファイル | 消せません。管理者がアレイの再初期化を試みても同じです（同技術レポート） | 特権削除はありません。Legal Hold を使えます |
| SnapLock Enterprise | ボリューム内のファイル | 特権削除で、認可された管理者は消せます | Compliance を使う前の検証向けです |

EFS には、これらに当たる機能がありません。EFS で使える手段は、AWS Backup のボールトの隔離とボールトロックです（Hub の [SnapLock とランサムウェア対策の層](../../domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md)）。

**「読み取り専用の複製」は、改ざんからの隔離ではありません。** EFS のレプリケーションも SnapMirror も、継続して更新される複製で、ソースで消したファイルは次の転送で宛先の最新状態からも消えます。世代を残す仕組み（バックアップのボールト、宛先のスナップショット）を別に持ってください。

**戻せない設定を、保存先の選定の勢いで有効にしないでください。** FSx for ONTAP の Tamperproof スナップショットと SnapLock、AWS Backup のボールトロックは、保持期間が終わるまで削除できなくなります。設定前に、保持期間の値、影響が及ぶ範囲、早期に戻す手段の有無を決めて承認を得ます（[SnapLock とランサムウェア対策の層](../../domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md)、[論理エアギャップボールトの選び方](../../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)）。

---

## コスト構造と階層化

コストの違いは、課金単位、月額の形、階層化の仕組みの 3 つに分けて読みます。単価は東京リージョンのオンデマンド価格で、試算は導出値です。

**Amazon FSx for Windows File Server には階層化がなく、この節の 2 者の表には入っていません。** SMB で FSx for Windows と比べるときの月額の形と、コールドデータの割合による動きは、[ファイルストレージの階層化とコスト](file-storage-tiering-and-cost.md)にあります。

### 課金単位の違い

**EFS は使った量に、FSx for ONTAP は確保した量に課金します。** 単価は AWS Price List API が返した、東京リージョン（`ap-northeast-1`）のオンデマンド価格です。EFS は 2026-12-10 公開（適用開始 2026-11-01）、FSx for ONTAP は 2026-12-22 公開（適用開始 2026-12-01）の版で、税別です。

| 費目 | Amazon EFS（Regional） | FSx for ONTAP（Multi-AZ） |
|---|---|---|
| 主な保存 | Standard $0.36 / GB-月 | SSD $0.300 / GB-月（確保した量） |
| コールドデータの保存 | IA $0.02（Elastic スループットの項目）、Archive $0.01 / GB-月。Price List API には別の IA の項目 $0.0272 もあり、従来のスループットモード向けと考えられます | 容量プール $0.0476 / GB-月（使った量） |
| コールドデータの読み出し | IA の読み取りと書き込みは $0.012 / GB、Archive のアクセスは $0.036 / GB | 容量プールの読み取り $0.00037、書き込み $0.0047 / 1,000 リクエスト |
| スループット | Elastic の読み取り $0.04 / GB、書き込み $0.07 / GB。Provisioned は $7.20 / MiBps-月 | $1.511 / MBps-月（第 1 世代）、$3.148 / MBps-月（第 2 世代）を確保します |
| IOPS | スループットの課金に含まれます | 既定は SSD 1 TiB あたり 3,072 IOPS で、超えて確保した分は $0.0408 / IOPS-月 |
| 最小構成 | なし | SSD 1,024 GiB と、スループット 128 MBps（第 1 世代）または 384 MBps（第 2 世代） |
| 最小構成の月額（導出値） | 0 円（空の状態） | 約 $501（第 1 世代）、約 $1,516（第 2 世代） |
| バックアップ | AWS Backup の料金（保存量と復元量） | $0.050 / GB-月（ONTAP のバックアップ保存） |

**EFS の IA と Archive は、128 KiB 未満のファイルを 128 KiB として課金します。** ファイルのメタデータ（1 ファイルあたり 2 KiB）は常に Standard に置かれ、IA と Archive のアクセスは 128 KiB 単位で計測されます（[メータリング](https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html)）。小さなファイルが多いデータでは、IA の単価が低くても保存量が想定より増えます。

FSx for ONTAP の Single-AZ は、SSD が $0.150、容量プールが $0.0238 / GB-月です。EFS の One Zone は Standard が $0.192 / GB-月です。

### 月額の試算

**同じ 10 TiB（10,240 GiB）を置いたときの月額を、単価から組み立てた導出値です。** 請求額ではなく、課金の形の違いを見るための計算です。

- 前提: 東京、Multi-AZ（EFS は Regional）、上の単価。読み書きの量は出典のない仮置きです。データ全体の 20%（2 TiB）が頻繁に読まれ、その 2 TiB を月に 4 回すべて読み（8,192 GB）、月に 2 TiB（2,048 GB）を書きます。コールドデータ 80% は読みません
- 含めない費目: データ転送、バックアップとスナップショットの容量、FSx for ONTAP の容量プールへのリクエスト課金、重複排除と圧縮による削減、EFS の計測の端数
- FSx for ONTAP の SSD は、置くデータとファイルのメタデータ（データの 3%）を、使用率 80% 以下に収める大きさです（[Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html)）
- 性能が同等という前提は置いていません。第 1 世代の 128 MBps と第 2 世代の 384 MBps は、それぞれの最小のスループットです

| 構成 | EFS | FSx for ONTAP（第 1 世代 / 第 2 世代） |
|---|---|---|
| A. 全量をすぐ読める場所に置く | Standard 10,240 GiB で $3,686 + 読み書き $471 = 約 $4,157 | SSD 13,184 GiB で $3,955 + スループット $193 / $1,209 = 約 $4,149 / $5,164 |
| B. コールドデータ 80% を安い階層へ置く | Standard 2,048 GiB と IA 8,192 GiB（Elastic）で $901 + 読み書き $471 = 約 $1,372 | SSD 2,944 GiB で $883 + 容量プール 8,192 GiB で $390 + スループット $193 / $1,209 = 約 $1,467 / $2,482 |
| A（One Zone / Single-AZ） | Standard 10,240 GiB で $1,966 + 読み書き $471 = 約 $2,437 | SSD 13,184 GiB で $1,978 + スループット $116 / $773 = 約 $2,094 / $2,751 |
| B（One Zone / Single-AZ） | Standard 2,048 GiB と One Zone-IA 8,192 GiB で $512 + 読み書き $471 = 約 $983 | SSD 2,944 GiB で $442 + 容量プール 8,192 GiB で $195 + スループット $116 / $773 = 約 $753 / $1,410 |

**この表から読めることは 2 つです。** 1 つ目は、構成 B の Multi-AZ では EFS が FSx for ONTAP の第 1 世代より約 $95 低く、書き込みが月約 3.4 TiB を超えると FSx for ONTAP が低くなることです。Single-AZ では FSx for ONTAP が約 $230 低くなります。2 つ目は、EFS の読み書きの課金は量に比例し、FSx for ONTAP のスループットは確保した量で決まることです。構成 A で、読み取りだけが増えたとき EFS の合計が FSx for ONTAP を超える月間の読み取り量は、次のとおりです。

| 比べる相手 | 計算 | 月間の読み取り量 |
|---|---|---|
| 第 1 世代（128 MBps） | ($4,149 − $3,686 − $143) ÷ $0.04 / GB | 約 7,970 GB（約 7.8 TiB） |
| 第 2 世代（384 MBps） | ($5,164 − $3,686 − $143) ÷ $0.04 / GB | 約 33,360 GB（約 32.6 TiB） |

$143 は、月 2 TiB の書き込みの課金です。One Zone と Single-AZ では、構成 A の EFS は読み取りが 0 でも第 1 世代を上回ります（約 $2,109 と約 $2,094）。第 2 世代（384 MBps、約 $2,751）を上回るのは、月に約 16,030 GB（約 15.7 TiB）を読んだときです。金額の端数を丸めずに計算したので、式の値と少し違います。この計算は、同じ読み取り量を 128 MBps や 384 MBps のスループットで処理できる前提を含み、その性能は測っていません。圧縮と重複排除で保存量が減る場合の削減分も含みません。読者のデータの効率化率とアクセスパターンを当てはめて、同じ式を引き直してください。

**この試算は、平常時の月だけを見ています。** コールドデータを全件読む再処理の月と、大規模に復元する月は、別の見積もりが要ります。たとえば、コールドデータ 8,192 GiB を 1 回すべて読むと、EFS の IA は 8,192 GB × $0.012 の読み取りに加えて Elastic の読み取り 8,192 GB × $0.04 が乗ります（約 $426）。FSx for ONTAP の容量プールは、リクエスト数に課金します。再処理の頻度が高いデータは、コールドデータの層に置く前提を見直してください。

### 階層化の仕組みの違い

**EFS はファイル単位で、FSx for ONTAP はブロック単位でコールドデータを移します。** 判定の基準も、コールドデータを読んだときの戻り方も違います。

| 観点 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| 移す単位 | ファイル。最後に Standard でアクセスされた時刻から判定します | データブロック。ボリュームの階層化ポリシー（`Auto`、`Snapshot Only`、`All`、`None`）で決まります |
| 既定の冷却期間 | IA へ 30 日、Archive へ 90 日（変更できます） | 31 日（2〜183 日で変更できます）。移動は冷却期間が過ぎた 24〜48 時間後です |
| 設定の範囲 | ファイルシステム全体のライフサイクルポリシー | ボリュームごと |
| 読んだときの戻り方 | 既定では戻りません。「初回アクセス時に Standard へ戻す」を選べます | `Auto` では、ランダムな読み取りで SSD に戻り、順次の読み取り（ウイルススキャンなど）ではコールドのままです。`All` では読んでも戻りません。クラウド取得ポリシーで上書きできます |
| 動き出す条件 | なし | SSD の使用率が 50% 以下のとき、`Auto` と `Snapshot Only` は移動しません。`All` だけが移します。90% 以上で SSD への戻しが止まり、98% 以上で階層化が止まります |
| メタデータ | 常に Standard | 常に SSD |
| コールドデータの層の読み出しの課金 | 取得したデータ量（GB）に課金します | リクエスト数に課金します |
| コールドデータの層の応答 | 最初のバイトまで数十ミリ秒 | 数十ミリ秒 |
| バックアップとの関係 | 階層に関係なく全データを取得します。復元すると、すべて Standard に戻ります | SSD に置いたデータのほうが、ボリュームのバックアップの転送が速いと書かれています |

**階層化は、常に費用を下げるわけではありません。** コールドデータの層に置いたデータを全件走査する処理（AI の埋め込み生成、再インデックスなど）が定期的にあると、EFS は取得量に、FSx for ONTAP はリクエスト数と SSD への戻りに応じた費用と時間がかかります。FSx for ONTAP の階層化ポリシーの比較は [階層化ポリシーの比較](tiering-policies.md)、確保した量と使った量の課金の違いは [課金は「確保した量」と「使った量」に分かれる](../../domains/cost/notes/provisioned-versus-consumed.md) にあります。

### アクセスパターン別の階層化の効果

**読まれ方で、階層化の費用と待ち時間の両方が変わります。** EFS はファイル単位、FSx for ONTAP はブロック単位でコールドデータを扱うので、大きなファイルの一部だけを繰り返し読むときの挙動が分かれます。

**文書が書いている範囲は次のとおりです。**

| 観点 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| コールドデータを読んだときの応答 | IA と Archive は最初のバイトまで数十ミリ秒です。東京の測定では、戻さない設定の読みは、最初のバイトまで 77.6〜119.2 ms で、全体の取り出しを待つ挙動は見えませんでした（[測定](../../domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md)） | 容量プールは数十ミリ秒です。`Auto` では、ランダムに読んだブロックだけが SSD へ書き戻されます |
| 読んだ分の課金 | IA と Archive のアクセスは、128 KiB 単位で計測します。既定では、読んだあともファイルは IA と Archive に残ります | 読んだ分のリクエスト数に課金します。ブロックが SSD へ戻ったあとは、SSD の確保済みの容量で読めます |
| 2 回目以降の読み | 既定では、毎回 IA の応答（数十ミリ秒）と IA のアクセス料がかかります | `Auto` なら、戻したブロックは SSD の応答になります。冷却期間（既定 31 日）が過ぎると、またコールドになります |
| 全件の順次走査（埋め込み生成など） | 読んだ量に、IA のアクセス料と Elastic の読み取り料がかかります | `Auto` では、順次に読んだブロックはコールドのままで、SSD を占有しません。リクエスト数には課金します |
| 頻繁に更新するデータ | IA のファイルへの書き込みは、まず Standard に書かれ、24 時間後から階層化の対象です。Archive は最短 90 日の保存期間があります | `All` を、通常のクライアントトラフィックがある読み書きのボリュームに使うことを、NetApp の文書は勧めていません。更新でオブジェクトが断片化し、読み取り性能が下がるためです |

**コールドなファイルを読んでも、戻さない設定では、全体の取り出しを待つ挙動は見えませんでした。** 東京の測定（各 1 回）では、IA と Archive の最初のバイトまでは 77.6〜119.2 ms（Standard は約 3 ms）で、24 MB のパワーポイントの全体は 473〜474 ms、256 MiB のファイルの全体は 1,632〜1,852 ms でした。「初回アクセス時に Standard へ戻す」を選ぶと、256 MiB のファイルの 1 MiB だけを読んでも、ファイル全体（+268.4 MB）が Standard へ戻り、戻す単位はブロックではなくファイルでした。zip から 2 MiB のメンバーを 1 つ取り出す操作でも、zip 全体の 209.7 MB が戻りました。この設定は、小さなファイルが多く、最も低い遅延が要る用途向けと文書が書いています。大きなファイルの一部だけを読む用途では、1 回の読みで全体が Standard へ移り、移動のアクセス料と Standard の保管料が乗ります（[EFS の測定](../../domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md)、[FSx for ONTAP の測定](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）。

**損益分岐を単価から導きました（導出値）。** コールドデータ全体を、月に何回読むと階層を上げたほうが安くなるかです。EFS は Elastic スループットで、東京の単価（Standard $0.36、IA $0.02、Archive $0.01 / GB-月、IA の読み取り $0.012、Archive の読み取り $0.036、Elastic の読み取り $0.04 / GB）を使いました。

| 比べるもの | 式 | 月間の全体の読み取り回数 |
|---|---|---|
| EFS の Standard と IA | ($0.36 − $0.02) ÷ $0.012 | 約 28 回（ほぼ毎日全体を読むとき） |
| EFS の IA と Archive | ($0.02 − $0.01) ÷ ($0.036 − $0.012) | 約 0.4 回（2〜3 か月に 1 回より少ないとき Archive） |
| FSx for ONTAP の SSD と容量プール（1 回の読みが 4 KiB のリクエストのとき） | ($0.375 − $0.0476) ÷ $0.097 / GiB | 約 3.4 回 |
| 同（64 KiB のとき） | ($0.375 − $0.0476) ÷ $0.00606 / GiB | 約 54 回 |
| 同（1 MiB のとき） | ($0.375 − $0.0476) ÷ $0.00038 / GiB | 約 864 回 |

**FSx for ONTAP の行は、リクエスト 1 回で読むデータ量の仮定で、結果が 2 桁変わります。** 1 回のリクエストの大きさは、AWS の文書に記載を見つけていません。[VDI の検証](../../domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md)の `All` の測定（2026-12-25、東京、第 1 世代 Multi-AZ、256 MBps）の CloudWatch の値では、8 KiB のランダムな読み取りで約 8 KiB、1 MiB の順次の読み取りで約 130 KiB でした（課金されるリクエストの数は CloudWatch の操作数と同じと仮定し、請求とは突き合わせていません）。SSD の単価は、使用率 80% 以下を勧めるので $0.300 ÷ 0.8 = $0.375 / GiB としました。読んだブロックが SSD に戻る `Auto` では、同じブロックの 2 回目以降の読みにリクエスト課金が乗らないので、表の回数は最初の読みの回数として読みます。EFS の行は、スループットと遅延の違い（Standard はミリ秒未満、IA は数十ミリ秒）を含みません。

**この結果から読めることは 3 つです。**

1. EFS の IA は、価格の面では、ほぼ毎日全体を読まない限り Standard より安くなります。判断を分けるのは、応答の数十ミリ秒を許せるかです。
2. FSx for ONTAP の容量プールは、1 回の読みが小さいと、読むたびの課金が保管料の差を上回ることがあります。大きな順次の読みでは、課金は小さくなります。
3. 大きなファイルの一部だけを繰り返し読む用途は、ブロック単位で SSD に戻る FSx for ONTAP の `Auto` が、読んだ範囲だけを SSD に置けます。EFS は、既定ではファイルが IA に残って毎回アクセス料がかかるか、初回アクセス時の設定でファイル全体が Standard へ移るかの、どちらかです。

**調整できる項目を並べます。**

| 調整項目 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| 冷やすまでの期間 | IA へ 30 日、Archive へ 90 日が既定で、変更できます | 冷却期間が 31 日（2〜183 日）で、ボリュームごとに変えます |
| 戻し方 | 既定は戻さない。初回アクセス時に Standard へ戻せる | `Auto`（ランダム読みで戻る）、`All`（戻らない）、クラウド取得ポリシー（`default`、`never`、`on-read`、`promote`）。`promote` は `Auto` では設定できず、`none` か `snapshot-only` のときに使います（ONTAP が `Auto` への設定を拒否することを 2026-12-25 に確認） |
| 順次の読みの扱い | 区別の記載なし | `Auto` ではコールドのまま |
| 制約 | Archive は Elastic スループットが前提で、Archive を使うと Bursting と Provisioned には戻せません。Archive は最短 90 日の保存期間があります | SSD の使用率が 50% 以下では `Auto` が動かず、90% 以上で SSD への戻しが止まります |

調整の効果は、読み方の特徴で決まります。ファイルの読み方（全体か一部か、順次かランダムか、周期）を、実データのアクセスログで確かめてから、冷却期間と戻し方を決めてください。

---

## 読みの待ち時間

**階層化しない層どうしでも、コールドデータの層どうしでも、同じ読み方の時間は読み方ごとに順序が変わります。** 東京の 1 つの構成で、同じデータ、同じクライアントの 7 つの読み方を測った値です（EC2 t3.micro 1 台。EFS は Regional の Elastic、FSx for ONTAP は第 1 世代 Single-AZ の 128 MBps。階層化しない層は 3 回の中央値、コールドデータの層は各 1 回）。単位は ms で、値は読み方 1 つ分の合計です。

| 読み方 | EFS Standard | FSx for ONTAP `None` | EFS IA | FSx for ONTAP `All` | S3 Standard |
|---|---|---|---|---|---|
| 動画 3 本を 4 か所ずつシーク | 205.8 | 50.9 | 1,227.8 | 1,748.9 | 1,528.2 |
| CSV の中ほどの 8 MiB | 35.5 | 27.0 | 155.7 | 810.2 | 281.1 |
| Office 文書 10 個の全体読み | 183.5 | 59.9 | 1,406.5 | 679.3 | 1,136.6 |
| 小さな文書 500 個 | 1,259.3 | 538.0 | 22,246.4 | 11,210.1 | 18,889.1 |

出典は [同じ 7 つの読み方での比較](../../domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md)で、表は 7 行のうち 4 行です。残りの 3 行も、`None` は EFS の Standard より短い時間でした。

- 階層化しない層: 7 つの読み方のすべてで、FSx for ONTAP の `None` が EFS の Standard より短い時間でした（0.25〜0.76 倍。EFS の Standard は、3 回目に値が小さくなった読み方があります）。この差が選ぶ理由になるのは、アプリケーションの許容時間が、EFS の Standard の値を下回るときです
- コールドデータの層: 順序は読み方で入れ替わりました。8 MiB の読みは EFS の IA が 155.7 ms で、FSx for ONTAP の `All` の 810.2 ms、`Auto`（取得ポリシー default）の 797.7 ms より短く、小さな文書 500 個は `All` が 11,210.1 ms、`Auto` が 1,635.8 ms で、EFS の IA の 22,246.4 ms より短い時間でした。`Auto` の値は、直前の読みで SSD へ戻ったブロックを含むと考えています（1 回の測定。[測定ノート](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）
- 待ち時間が選択を左右しない場合もあります。1 回の読みの許容がミリ秒単位で足りる、またはコールドデータを四半期に数回しか読まないなら、EFS の IA の数十 ms を許せるかで決まります

構成（クライアントの大きさ、スループットの設定、AZ の構成）を変えると値は変わります。自分のアプリケーションの読み方に近い行を選び、同じ読み方で測り直してください。

---

## 見落とされやすい観点

| 観点 | 何が起きるか | 確認する先 |
|---|---|---|
| 最小構成と課金の起点 | EFS は空の状態で課金が実質ゼロから始まります。FSx for ONTAP は作った時点で、SSD とスループットの確保分が月額に乗ります | [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)、上の課金単位の表 |
| 小さなファイルの多さ | EFS は AZ をまたいで書くため、小さなファイルとメタデータの書き込みの遅延が増えることがあります。IA と Archive は 128 KiB 未満を 128 KiB として課金します。Well-Architected の SAP Lens も、小さなファイルが多いとき、並列書き込みが多いとき、書き込みと読み取りの比が高いときは、ネットワークファイルシステムが向かないことがあると書いています | 実データに近い形での PoC（AWS ブログも勧めています） |
| リージョンと世代 | 2023 年公開の AWS ブログは、FSx for ONTAP が大阪リージョンに未対応と書いています。2026-12-25 の [性能のページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) は、大阪の第 1 世代、東京の第 1 世代と第 2 世代に対応と書いています | 比較記事の公開日と、現在のリージョン表 |
| AZ をまたぐ通信 | EFS は、別 AZ のマウントターゲットへのアクセスに、AZ の出入りそれぞれ $0.01 / GB の EC2 のデータ転送料がかかります。FSx for ONTAP の AZ 間通信の課金は、この文書では調べていません | [EFS の料金](https://aws.amazon.com/efs/pricing/) |
| 同期レプリケーション | FSx for ONTAP の SnapMirror は非同期のみで、同期（StrictSync を含む）は非対応です。EFS のレプリケーションも、最終同期時刻までの変更だけを宛先に反映する方式で、RPO は 15 分と書かれています | 上の鮮度の表 |
| 退出経路 | EFS から出す経路は DataSync などのコピーです。FSx for ONTAP はコピーに加えて、SnapMirror でオンプレミスの ONTAP クラスターとの複製にも対応します | [SnapMirror のドキュメント](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)、[DataSync の対応表](https://docs.aws.amazon.com/datasync/latest/userguide/working-with-locations.html) |
| 運用の見える化 | EFS は `StorageBytes`、`TimeSinceLastSync`、`MeteredIOBytes`、`PercentIOLimit` など、FSx for ONTAP は `SnapMirrorLagTime` などの CloudWatch メトリクスで見ます | [EFS のメトリクス](https://docs.aws.amazon.com/efs/latest/ug/efs-metrics.html)、[ボリュームのメトリクス](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html) |

---

## 選び方

**R1〜R5（[判定規則](#判定規則)）のどれか 1 つでも要るなら、EFS は選択肢から外れます。** どれにも当たらないときは、費用と待ち時間の 2 行（行 6 と行 9）だけを、自分のデータの量と読み方で測ります。

次の表を上から当てます。**各行で、どちらの側にも制約を書いています。**

| # | 確認項目 | Amazon EFS が合う状況（その制約） | FSx for ONTAP が合う状況（その制約） |
|---|---|---|---|
| 1 | プロトコルと OS | NFSv4 系の Linux だけで足りる（NFSv3、SMB、Windows には使えません） | NFSv3、SMB、iSCSI、Windows、macOS のどれかが要る（ONTAP の管理面を運用します） |
| 2 | S3 API 側の読み手が要る鮮度 | S3 側は分から時間の遅れで足りる（S3 へ写す経路を作って運用します。DataSync の最短は 1 時間） | ファイルと S3 API の両方で同じデータを、秒以内に使いたい（S3 Access Points の非対応機能があります） |
| 3 | AI・分析サービスへの接続 | VPC 外のエージェントがマウントして読む（Bedrock Knowledge Bases は S3 経由かカスタムです） | S3 Access Points のエイリアスで、元のボリュームを直接読む（Lake Formation の認可は使えません） |
| 4 | 復旧点の間隔と粒度 | 時間から日の単位の取得で足りる（復元物は復元用ディレクトリに出ます） | 分単位の複製や、利用者によるファイルの復元が要る（スナップショットが SSD 容量を使います） |
| 5 | 改ざんへの備え | AWS Backup のボールトによる隔離で足りる | Tamperproof スナップショット、SnapLock、ARP も使いたい（戻せない設定の承認が前提です） |
| 6 | 費用の形 | 保存量が小さい、読み書きが少ない、使い方が不規則（読み取りが増えると従量が積み上がります） | 保存量が大きい、コールドデータが多い、読み取りが多い、重複排除と圧縮の削減幅が大きい（確保した量が固定費になります） |
| 7 | 運用の範囲 | AWS が管理する範囲で完結させたい、Lambda や Fargate から使いたい | SVM、ボリューム、階層化、スナップショットのポリシーを運用できる |
| 8 | 既存の資産 | ONTAP の資産がない | オンプレミス、別の AWS アカウントや VPC の FSx for ONTAP、他クラウドの ONTAP 系サービスとつなぐ（SnapMirror、FlexCache。他クラウドとの組み合わせは文書が限られます。[接続範囲の違い](#接続範囲の違い)） |
| 9 | 読みの待ち時間 | 1 回の読みの許容が数十 ms まであり、コールドデータを読む頻度が低い（測定した 7 つの読み方では、階層化しない層でも FSx for ONTAP の `None` より長い時間でした） | 階層化しない層でも短い時間が要る、またはコールドデータの一部を繰り返し読む（`All` の読みは 1 秒を超える読み方があり、SSD の確保が固定費になります） |

次の図は、同じ判断の順序です。内容は上の表と同じです。

```mermaid
flowchart TD
    A[プロトコルと OS] -->|NFSv3 SMB iSCSI Windows が要る| F[FSx for ONTAP]
    A -->|NFSv4 系の Linux のみ| B[S3 側の鮮度]
    B -->|秒以内で S3 API と共有| F
    B -->|分から時間でよい| C[復旧と改ざん耐性]
    C -->|分単位の複製 ファイル復元 Tamperproof スナップショット SnapLock| F
    C -->|ボールト隔離で足りる| L[読みの待ち時間]
    L -->|階層化しない層でも短い時間が要る| F
    L -->|数十 ms まで許せる| D[費用の形]
    D -->|保存量小 読み書き少 不規則| E[Amazon EFS]
    D -->|保存量大 コールドデータの量が多い| F
```

---

## EFS を使っていた構成を評価した公開事例

**EFS を使っていた構成から FSx for ONTAP を評価した過程を、評価の観点つきで公開している事例は、2026-12-29 の調査で 1 件でした。** AWS、NetApp、事例を載せた各社のページと、一般のブログを検索し、全文を読んだ範囲です。見つかった資料の数は、実際に評価した組織の数を表しません。

| 事例 | EFS について書かれていること | 評価の観点 | 公開された結論 |
|---|---|---|---|
| [MYCOM OSI（AWS Partner Network ブログ、2023 年公開）](https://aws.amazon.com/blogs/apn/how-mycom-osi-optimized-saas-storage-with-amazon-fsx-for-netapp-ontap/)（[日本語](https://aws.amazon.com/jp/blogs/news/how-mycom-osi-optimized-saas-storage-with-amazon-fsx-for-netapp-ontap/)） | EKS 上の SaaS が EFS を広く使っていた。保存量の増加を受けて、アプリ側でデータ効率化を実装せずに済む、マネージドの NFS の選択肢を評価した | 性能（スループットと IOPS を別に設定）、重複排除と圧縮、2 つの階層、スナップショットによる復旧、AZ をまたぐ NFS の利用（EFS の One Zone は同じ AZ からしかマウントできず、複数 AZ には Standard が要り費用が増える） | EFS と FSx for ONTAP の両方を提供し、利用する組織ごとにデータ量と可用性の要件で使い分ける。ベンチマークと圧縮率も載っていますが、比較の基準になった構成は書かれていません |
| [PayPay カード（AWS 導入事例）](https://aws.amazon.com/jp/solutions/case-studies/paypay-card-case-study/) | EFS は出てきません | ファイル共有サービスに「レスポンス性」を考慮した、と書かれています | FSx for ONTAP を採用（メインフレームからの移行）。EFS と比べたかどうかは書かれていません |

**MYCOM OSI の事例も、EFS を外す結論ではありません。** 読み取れるのは、保存量が増えるテレコムのデータで、評価の観点が性能、データ効率、階層、復旧、AZ をまたぐ利用にあったことです。この文書の行 6 と行 9 を含む観点と重なります。PayPay カードの事例は、EFS と比べたと書いていないので、EFS から選び直した例としては扱いません。比べた結果が公開されていない場合は、「選び方」の冒頭の条件（行 1、2、4、5、8）に当たるかを先に確認し、残りの行 6 と行 9 を自分のデータで測ってください。

---

## 選定から運用までの確認順序

| 段階 | 確認すること | Amazon EFS | FSx for ONTAP |
|---|---|---|---|
| 選定 | 要件を上の 9 項目に当てる。実データに近い形で PoC をする | 小さなファイルの多さと読み書きの量を測る | スループットキャパシティと SSD の使用率を測る |
| 実装 | データの出口を決める | S3 へ写す経路（DataSync の間隔）、カスタムデータソース | S3 Access Points のポリシー、Internet origin の要否、NFS クライアントの属性キャッシュ |
| 構築 | 保護の既定を確かめる | AWS Backup の自動バックアップ（CLI と API で作ったときは自分で有効化）、ライフサイクルポリシー、スループットモード | スナップショットポリシー、ARP の有効化、階層化ポリシーと冷却期間、SnapMirror の間隔 |
| 運用 | 監視と訓練をする | `TimeSinceLastSync`、`StorageBytes`、復元訓練（復元用ディレクトリから戻す手順まで） | `SnapMirrorLagTime`、SSD 使用率 80% 以下、スナップショット容量、復元訓練 |

---

## 測っていないこと

| 測っていないこと | 理由 |
|---|---|
| EFS の AWS Backup の復元の実所要時間 | 費用（課金される検証環境と大きなデータが要る） |
| DataSync の EFS から S3 への実行 1 回の所要時間 | 時間 |
| FSx for ONTAP のボリューム全体のスナップショット復元の所要時間 | 範囲外（この文書は公開文書の整理です） |
| EFS の NFS の属性キャッシュによる可視化の遅れ | 範囲外 |
| 月額の試算と実請求の突き合わせ | 費用 |
| EFS を S3 のカスタムデータソース経由で Bedrock Knowledge Bases に入れる実機の動作 | 範囲外 |
| FSx for ONTAP の Multi-AZ の AZ 間通信の料金 | 時間 |
| EFS の請求額（アクセス料と階層化の料金）と、FSx for ONTAP の課金されるリクエストの数が CloudWatch の操作数と一致するか | 時間（請求の反映に日数がかかる） |
| ファイルアクセスの監査の比較 | 時間（AWS の該当ページを 2026-12-25 に本文として取得できませんでした） |

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| EFS に置いたファイルは S3 に自動で反映される | EFS 自体は S3 に反映しません。S3 Files は S3 のバケットを正本にする別の仕組みです。EFS から S3 へは DataSync などでコピーし、スケジュールは最短 1 時間です |
| バックアップがあれば、すぐに元の場所に戻せる | EFS の AWS Backup の復元物は、復元用ディレクトリに出ます。元の場所へ手で移す作業が要ります |
| IA や Archive に移せば、必ず安くなる | IA と Archive は読み出しに課金し、128 KiB 未満を 128 KiB として課金します。FSx for ONTAP の `Auto` は SSD の使用率が 50% 以下では動きません |
| スナップショットがあれば、ランサムウェアにも備えられる | スナップショットは、同じボリュームの中にあります。ボリューム全体の喪失や管理権限の侵害は守りません。ARP は新規ボリュームで無効のことがあります |
| 最小構成のない EFS が、常に FSx for ONTAP より安い | 保存量が小さく読み書きが少ないときに限ります。読み取りの量が増えると、EFS の従量が積み上がります |
| DataSync を 1 時間おきにすれば、S3 側がほぼ最新になる | 最短間隔は実行の開始の間隔です。転送の完了までの時間は、データ量とファイル数で変わります |

---

## 参照した一次情報

読んだ日は、すべて 2026-12-25 です。

| 資料 | URL | 使った箇所 |
|---|---|---|
| AWS: Amazon EFS and Amazon FSx for NetApp ONTAP の比較 | <https://aws.amazon.com/compare/efs-and-fsx-for-netapp-ontap/> | 比較の観点、料金モデル |
| AWS ブログ: AWS ファイルストレージサービスの選び方 | <https://aws.amazon.com/jp/blogs/news/choose-filestorageservice/> | 選び方の観点、PoC の勧め |
| AWS Partner Network ブログ: MYCOM OSI の SaaS ストレージ（読んだ日 2026-12-29） | <https://aws.amazon.com/blogs/apn/how-mycom-osi-optimized-saas-storage-with-amazon-fsx-for-netapp-ontap/> | EFS を使っていた構成の評価の観点 |
| AWS 導入事例: PayPay カード（読んだ日 2026-12-29） | <https://aws.amazon.com/jp/solutions/case-studies/paypay-card-case-study/> | ファイル共有にレスポンス性で FSx for ONTAP を採用 |
| AWS Well-Architected SAP Lens 14.3 | <https://docs.aws.amazon.com/wellarchitected/latest/sap-lens/best-practice-14-3.html> | アクセスパターン |
| AWS: EFS ライフサイクル管理 | <https://docs.aws.amazon.com/efs/latest/ug/lifecycle-management-efs.html> | 階層化の仕組み |
| AWS: EFS のメータリング | <https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html> | 128 KiB の最小課金 |
| AWS: EFS レプリケーション | <https://docs.aws.amazon.com/efs/latest/ug/efs-replication.html> | RPO 15 分 |
| AWS: EFS のバックアップ | <https://docs.aws.amazon.com/efs/latest/ug/awsbackup.html> | 既定のバックアップ、復元の目安 |
| AWS: EFS の性能 | <https://docs.aws.amazon.com/efs/latest/ug/performance.html> | スループットモード、IA の応答 |
| AWS: EFS アクセスポイント | <https://docs.aws.amazon.com/efs/latest/ug/efs-access-points.html> | アクセス制御 |
| AWS: EFS の Quotas | <https://docs.aws.amazon.com/efs/latest/ug/limits.html> | 非対応の NFS 機能（ACL、Kerberos、mandatory locking）、`nconnect` |
| AWS: EFS の料金 | <https://aws.amazon.com/efs/pricing/> | 課金の構成、AZ 間通信 |
| 外部の解説記事: AI データセットの保存先の計画 | <https://www.cloudspress.com/how-to-plan-storage-for-large-ai-datasets-and-video-archives/> | 観点の確認（数値は不使用） |
| AWS Backup: EFS の復元 | <https://docs.aws.amazon.com/aws-backup/latest/devguide/restoring-efs.html> | アイテム単位の復元、復元用ディレクトリ |
| AWS Backup: バックアッププランの設定 | <https://docs.aws.amazon.com/aws-backup/latest/devguide/plan-options-and-configuration.md> | 最短 1 時間、マルウェアスキャンの対象 |
| AWS Backup: 機能表 | <https://docs.aws.amazon.com/aws-backup/latest/devguide/backup-feature-availability.html> | ポイントインタイム復旧、エアギャップボールト、マルウェア保護 |
| AWS DataSync: スケジュール | <https://docs.aws.amazon.com/datasync/latest/userguide/task-scheduling.html> | 最短 1 時間 |
| AWS DataSync: 転送先の組み合わせ | <https://docs.aws.amazon.com/datasync/latest/userguide/working-with-locations.html> | EFS と S3 と FSx for ONTAP の転送 |
| AWS: S3 Files の同期 | <https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html> | 60 秒の待ち、S3 が正本 |
| AWS: Bedrock Knowledge Bases のデータソース | <https://docs.aws.amazon.com/bedrock/latest/userguide/data-source-connectors.html> | データソースの一覧 |
| AWS re:Post: EFS と EventBridge | <https://repost.aws/questions/QUxhRcSK0WREOHEMTu_Qo2RQ/efs-integration-with-eventbridge> | 変更通知の有無（公式ドキュメントではありません） |
| AWS: FSx for ONTAP の Quotas | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html> | 最小構成、スナップショットの上限 |
| AWS: FSx for ONTAP の性能 | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html> | 世代とリージョン、スループット |
| AWS: FSx for ONTAP のスナップショット | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html> | 既定のポリシー、容量への影響 |
| AWS: スナップショットからのファイル復元 | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/user-restore-all-clients.html> | 利用者による復元 |
| NetApp: ONTAP FabricPool のボリューム階層化ポリシー | <https://docs.netapp.com/us-en/ontap/fabricpool/tiering-policies-concept.html> | ランダム読みと順次読み、`All` の注意 |
| AWS: EFS の機能 | <https://docs.aws.amazon.com/efs/latest/ug/features.html> | ストレージクラスの比較、最小課金、最短保存期間 |
| AWS: FSx for ONTAP のボリューム容量 | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html> | 階層化ポリシー、冷却期間、しきい値 |
| AWS: SnapMirror のレプリケーション | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html> | 最短 5 分、同期は非対応 |
| AWS: S3 Access Points の互換性 | <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html> | 対応する操作と制約 |
| AWS Price List API（AmazonEFS、AmazonFSx） | 東京、オンデマンド | 単価 |

---

## 比較時点

2026-12-25 時点の情報です。**機能と単価は変わります。** 設計に使う前に各出典の現行版を確認してください。EFS の単価は 2026-12-10 公開、FSx for ONTAP の単価は 2026-12-22 公開の版です。

**この種の比較は、古い記事が現在と食い違います。** 2023 年公開の AWS ブログは、FSx for ONTAP の大阪リージョン未対応を書いていますが、2026-12-25 の AWS のページは大阪の第 1 世代に対応と書いています。

---

## 関連ドキュメント

- [比較マトリクス](README.md): このディレクトリのハブ
- [ファイルストレージの選択肢の比較](file-storage-options.md): プロトコル、正本の位置、性能の上限
- [ファイルストレージ選定 決定ツリー](../decision-trees/file-storage-selection.md): プロトコルと既存資産からの絞り込み
- [FSx for ONTAP が適合する条件と適合しない条件](../fsx-ontap-fit-conditions.md)
- [データ保護方式の比較](data-protection-methods.md): Snapshot、バックアップ、SnapMirror の守備範囲
- [階層化ポリシーの比較](tiering-policies.md)
- [ファイルストレージの階層化とコスト](file-storage-tiering-and-cost.md): FSx for Windows を含む 3 者の、階層化の有無と月額の動き
- [AI のアクセス経路の選び方](finops-for-ai-access-paths.md)
- [書いたものが反対側で見えるまでの時間は方向で決まるか？](../../domains/data-utilization/notes/how-long-until-a-write-is-visible.md)
- [S3 Files のバケットと FSx for ONTAP のボリュームをサーバー側コピーでつなぐ](../../domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md)
- [VPC 外のエージェントがデータを読む経路](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)
- [Snapshot があることと復旧できることは別](../../domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md)
- [課金は「確保した量」と「使った量」に分かれる](../../domains/cost/notes/provisioned-versus-consumed.md)
- [知見の分類ポリシー](../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

<!-- lang-switcher:start -->
🌐 [日本語](efs-and-fsx-for-ontap-selection.md) | [English](../../../en/reference/comparison/efs-and-fsx-for-ontap-selection.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
