---
title: AZ 障害に備えたブロックストレージの設計は、書き込み時間・IOPS・切り替え・再同期・複数ボリューム・複数ホストの 6 点で決まる
lifecycle: [assess, design]
domains: [block-storage, cost, performance, data-protection]
evidence: verified
verified_on: 2026-12-04
region: ap-northeast-1
lang: ja
---
# AZ 障害に備えたブロックストレージの設計ポイント

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)

---

2026-11-30 に Amazon EBS のマルチ AZ ボリュームが発表されました。AWS でブロックのデータを 2 つの AZ に同期して置く方法は、EBS のマルチ AZ ボリュームと、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）マルチ AZ の LUN（iSCSI、NVMe/TCP）の 2 つです。このノートは、AZ 障害に備えたブロックストレージを設計する方に向けて、両方に共通する設計の観点を、東京リージョンの測定値と AWS ドキュメントで整理します。扱うのは、書き込み 1 回の時間、書き込み IOPS とキュー深度、切り替えの判断と実行、standby 側の障害と再同期、複数ボリュームとバックアップ、複数ホストとファイルのプロトコルの 6 点です。同じ日に発表された Adaptive Volumes（`gp3a` / `io2a`）と TRIM は、[EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md) に書きました。

> **区分**: 測定値は `verified`（2026-12-01 と 2026-12-04、ap-northeast-1、各構成 1 環境、クライアント 1 台）、仕様と単価は AWS 公式ドキュメントと Price List API の記載です。単価の計算は公開単価を使った算術であって、本番の見積りではありません。

---

## 結論

設計で決めることを、ポイントごとに 1 行で書きます。用語は次の節にあります。

- **書き込み 1 回の時間**: 4 KiB の同期書き込み（キュー深度 1）で、2 つの AZ への同期複製は約 1.5〜1.7 ms を足しました。EBS の `gp3` は約 0.91 ms から約 2.60 ms へ、FSx for ONTAP の NFS は 0.31 ms から約 1.86 ms へ増えました。AZ の組み合わせで往復時間が変わるので、使う組み合わせで測ります
- **書き込み IOPS**: 達成できる IOPS は、キュー深度 ÷ 書き込み時間で決まります。EBS のマルチ AZ `gp3` は、キュー深度 1 で 382 IOPS、キュー深度 16 で、指定した 3,000 IOPS の値に届きました。アプリケーションが並列に書けるかを確かめます
- **切り替えの判断と実行**: EBS のマルチ AZ ボリュームは、自動では切り替わりません。利用者が障害を検知して `FailoverVolumes` を呼び、standby 側の AZ のインスタンスを用意します。`FailoverVolumes` の呼び出しの開始から standby 側の最初の読み取りの成功まで 2.8 秒でした（アプリケーションの書き込みの再開時間ではありません）。切り替えを前提にする前に `FailoverReadiness` を読みます。作成から `in-sync` になるまでの時間は一定ではありませんでした。FSx for ONTAP マルチ AZ は、AWS のドキュメントによると自動で切り替わり、通常 60 秒未満です。スループットキャパシティの変更に伴うフェイルオーバーでは、書き込みの停止は NFS が最長 45.9 秒、iSCSI が 10.1 秒でした
- **standby 側の障害と再同期**: standby 側の障害でも、ボリュームは使い続けられます。ただし、再同期が終わるまで切り替えられません。AWS のドキュメントは、再構築を最初の 1 TiB で最大 6 時間と書いています。このノートでは再現していません
- **複数ボリュームとバックアップ**: 複数のボリュームに 1 つのアプリケーションのデータを置くなら、standby の AZ を揃えて、`FailoverVolumes` にインスタンス ID を渡すインスタンス単位の切り替えにします。マルチ AZ の設定は、Snapshot と AMI に引き継がれません
- **複数ホストとファイルのプロトコル**: EBS のマルチ AZ ボリュームは、1 台のホストにつなぎます。複数ホストが同じブロックを使うなら、LUN を複数ホストにマップし、クラスタ対応のファイルシステムかアプリケーションを前提にします。EBS に置いたデータがファイルシステム上のファイルで、アプリケーションを NFS / SMB のマウントへ置き換えられる場合は、S3 Access Points でもそのファイルを読めます。LUN のまま置いたデータは、NFS・SMB・S3 Access Points では読めません。容量プールへの階層化は、LUN のボリュームにも設定でき、東京で 1 GiB が移ることを確かめました
- **月額**: 1,024 GiB のストレージ部分は、EBS のマルチ AZ `gp3` が約 $196.61、FSx for ONTAP マルチ AZ 第 2 世代の最小構成が約 $1,516.03 です。単価の差は同じ性能に対する差ではありません

---

## 用語

| 用語 | このノートでの意味 |
|---|---|
| マルチ AZ ボリューム | 作成時に standby の AZ を指定する EBS ボリューム。書き込みを active と standby の 2 つの AZ に同期して保存する。standby 側は、フェイルオーバーするまで読み書きもマウントもできない |
| `FailoverVolumes` | マルチ AZ ボリュームの active と standby の AZ を入れ替える EC2 の API。呼ぶのは利用者 |
| シングル AZ | 1 つの AZ にだけ置く構成。EBS では通常のボリューム、FSx for ONTAP ではデプロイタイプの 1 つ |
| FSx for ONTAP マルチ AZ | 1 組の HA ペア（2 台のファイルサーバー）を 2 つの AZ に置き、書き込みを AZ 間で同期して複製するデプロイタイプ。通常時にクライアントを受ける側が preferred の AZ、切り替え後に引き継ぐ側が standby の AZ |
| スループットキャパシティ | FSx for ONTAP のファイルシステムに指定する処理能力で、MBps 単位。料金の軸になる |
| SVM | FSx for ONTAP のファイルシステムの中に作る、NFS や iSCSI の接続先を持つ論理サーバー |
| LUN | FSx for ONTAP のボリュームの中に作る、iSCSI や NVMe/TCP で見せるブロックデバイス |
| マルチパス | 1 つの LUN に複数のネットワーク経路でつなぎ、障害時に経路を切り替える仕組み。Linux では `dm-multipath` が担う |
| 容量プール | FSx for ONTAP の、SSD より安い容量課金の保管層。ボリュームごとの階層化ポリシーで、アクセス頻度の低いデータが移る |
| S3 Access Points | S3 の API でボリュームのファイルを読み書きする入口 |
| FlexClone / SnapMirror | データをコピーせずにボリュームの書き込み可能な複製を作る機能 / ボリュームを別のファイルシステムへ複製する機能 |
| 同期書き込み | 保存先に記録されてから完了を返す書き込み。`dd` の `oflag=direct,dsync` で 4 KiB ずつ書いた |
| キュー深度 | 完了を待たずに同時に出している書き込みの数。キュー深度 1 は、前の書き込みの完了を待ってから次を書くこと |
| RPO 0 | 完了を返した書き込みを失わないこと |

---

## 設計ポイント 1：書き込み 1 回の時間と AZ の組み合わせ

2 つの AZ へ同期して書くので、書き込み 1 回の時間は、AZ 間の往復時間の分だけ長くなります。EBS のドキュメントは、マルチ AZ の書き込み時間を、シングル AZ の書き込み時間、AZ 間の往復時間、少しの複製の処理の合計として説明しています。読み取りは、シングル AZ と同程度です。

次の表は、4 KiB の同期書き込み（キュー深度 1）で、`dd` の所要時間を 3,000 で割った 1 回の書き込みの時間です。同じ EC2 から 3 ラウンド測りました。

| 書き込み先 | ラウンド 1 | ラウンド 2 | ラウンド 3 | 3 ラウンドの平均 |
|---|---|---|---|---|
| EBS のシングル AZ `gp3` | 0.914 ms | 0.904 ms | 0.901 ms | 0.906 ms |
| EBS のマルチ AZ `gp3` | 2.698 ms | 2.543 ms | 2.546 ms | 2.596 ms |
| FSx for ONTAP マルチ AZ（iSCSI、マルチパス 2 経路） | 1.852 ms | 1.854 ms | 1.845 ms | 1.850 ms |
| FSx for ONTAP マルチ AZ（NFSv4.1） | 1.866 ms | 1.862 ms | 1.846 ms | 1.858 ms |

![1 回の同期書き込みの時間。EBS のシングル AZ は 0.906 ms、マルチ AZ は 2.596 ms。FSx for ONTAP のマルチ AZ は iSCSI が 1.850 ms、NFSv4.1 が 1.858 ms。](../../../../_assets/images/charts/chart-block-sync-write-latency.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-block-sync-write-latency-dark.svg)、[English](../../../../_assets/images/charts/chart-block-sync-write-latency-en.svg)）。

- EBS のマルチ AZ ボリュームは、同じ `gp3` のシングル AZ より、1 回の同期書き込みが約 1.7 ms 長くなりました
- FSx for ONTAP では、iSCSI と NFS の差が 0.01 ms 未満でした。この条件では、プロトコルの違いは書き込みの時間にほとんど表れていません。差は 3 ラウンドの平均で 0.008 ms で、ラウンド 1 だけが 0.014 ms でした（ラウンド 2 は 0.008 ms、ラウンド 3 は 0.001 ms）
- 同じ構成の別のファイルシステムでは、NFS が 1.971〜1.984 ms でした。ファイルシステムを作り直すと、0.1 ms 程度は変わりえます
- EBS の 2 構成だけを、マルチ AZ ボリュームへ 4 分間書き込んでから測り、測定中は 5 秒ごとに複製の状態を取得しました。測定区間の 6 回の取得は、すべて `in-sync` と `ready` でした。値は、シングル AZ が 0.891〜0.895 ms、マルチ AZ が 2.523〜2.528 ms で、前の表の 3 ラウンドの平均との差が 0.07 ms 以内でした

FSx for ONTAP のシングル AZ を対照にすると、AZ 間の同期複製が足す時間は、どちらでも同じ大きさです。次の表は、2026-12-04 の `dd` の同期書き込み 3,000 回（キュー深度 1）です。

| 書き込み先 | 1 回の書き込みの時間 |
|---|---|
| FSx for ONTAP シングル AZ（NFS） | 0.31 ms |
| FSx for ONTAP シングル AZ（iSCSI） | 0.385〜0.392 ms |
| FSx for ONTAP マルチ AZ（NFS） | 1.867 ms |
| FSx for ONTAP マルチ AZ（iSCSI） | 1.854〜1.868 ms |

FSx for ONTAP のマルチ AZ とシングル AZ の差は約 1.5 ms です。EBS のマルチ AZ が足す約 1.5〜1.7 ms と同じ大きさです。

`io2` でも、同期書き込みの時間は約 1.7 ms 増えました。次の表は、2026-12-04 の `dd` の同期書き込み（キュー深度 1）です。

| ボリューム | 1 回の書き込みの時間 |
|---|---|
| `gp3` のシングル AZ | 約 0.90 ms |
| `gp3` のマルチ AZ（standby が `apne1-az1`） | 2.54 ms |
| `gp3` のマルチ AZ（standby が `apne1-az2`） | 2.42 ms |
| `io2` のシングル AZ | 0.34 ms |
| `io2` のマルチ AZ | 2.03 ms |

AZ の組み合わせで、足される時間は変わります。`ping` の往復時間は、`apne1-az4` から `apne1-az1` が平均 1.77 ms、`apne1-az2` が平均 1.36 ms でした。この往復時間と、EBS のドキュメントの式は、測定した増加分に合います。増加分は、シングル AZ の `gp3`（約 0.90 ms）との差で、standby が `apne1-az1` のとき約 1.64 ms、`apne1-az2` のとき約 1.52 ms でした。EBS のドキュメントの式（シングル AZ の書き込み時間 + 往復時間 + 少しの複製の処理）で見積もった値に近い値です。

別の検証（[東京で 3 通りの AZ の組を測った記事（クラスメソッド）](https://dev.classmethod.jp/articles/ebs-multi-az-volumes-az-pair-latency/)）では、`apne1-az1` と `apne1-az2` の間の往復時間が平均 0.55 ms で、`gp3` のマルチ AZ が足す時間は 652 µs でした。ほかの 2 組は往復時間が約 1.5 ms で、足す時間は 1,358〜1,520 µs です。AZ の組み合わせは、AWS Network Manager の Infrastructure Performance にある AZ 間レイテンシ（P50）で比べられます。AZ 名と AZ ID の対応はアカウントごとに違うので、AZ ID で指定します。

---

## 設計ポイント 2：書き込み IOPS とキュー深度

達成できる書き込み IOPS は、キュー深度 ÷ 書き込み時間で見積もれます。AWS のドキュメントの例は、書き込みが 900 µs のとき、10,000 IOPS にはキュー深度 9 以上が必要、というものです。プロビジョンした IOPS とインスタンスの上限でも頭打ちになります。書き込みが長くなるマルチ AZ は、アプリケーションが並列に書かないと、同じ IOPS に届きません。

次の表は、4 KiB のランダム書き込みを `fio` で測った、1 秒あたりの書き込み回数（IOPS）です。同じ構成でも、`dd`（設計ポイント 1 の表）と `fio` では測り方が違うので、1 回の書き込みの時間に最大で約 0.13 ms の差が出ます（FSx for ONTAP マルチ AZ の iSCSI で、`dd` が 1.850 ms、`fio` が 1.980 ms）。キュー深度 1 の列には、1 回あたりの平均の時間を併記します。EBS は 3,000 IOPS を指定して作りました。

| 書き込み先 | キュー深度 1 | 4 | 16 | 32 |
|---|---|---|---|---|
| EBS のシングル AZ `gp3` | 1,099（0.898 ms） | 3,149 | 3,054 | 3,059 |
| EBS のマルチ AZ `gp3` | 382（2.588 ms） | 1,572 | 3,149 | 3,052 |
| FSx for ONTAP マルチ AZ の NFS | 538（1.828 ms） | 2,041 | 8,135 | 15,592 |
| FSx for ONTAP マルチ AZ の iSCSI | 491（1.980 ms） | 2,128 | 8,362 | 14,552 |
| FSx for ONTAP シングル AZ の NFS | 3,106（0.301 ms） | 10,493 | 21,019 | 31,726 |
| FSx for ONTAP シングル AZ の iSCSI | 2,186（0.432 ms） | 8,366 | 25,312 | 27,650 |

- EBS のマルチ AZ `gp3` は、キュー深度 1 で 382 IOPS でした。1 ÷ 2.588 ms の約 386 に近い値です。キュー深度 1 では、シングル AZ の約 35% で、キュー深度 16 で指定値に届きました
- EBS の 2 つのボリュームは、キュー深度 16 以上で約 3,050〜3,150 になります。この頭打ちは、3,000 IOPS を指定したことによるもので、ボリュームタイプの上限ではありません
- FSx for ONTAP は、ファイルシステムのスループットキャパシティの範囲で IOPS が伸び、キュー深度 32 のマルチ AZ の NFS で約 15,600 でした。EBS とは、この条件での比較で、価格が違います
- キュー深度 1 のランダム読み取りは、EBS `gp3` が約 1,670 IOPS（0.59 ms）、FSx for ONTAP が 3,155〜4,950 IOPS（平均の時間は 0.18〜0.30 ms。1 ÷ IOPS では 0.20〜0.32 ms）でした。FSx for ONTAP のほうが短い理由は、ファイルサーバーのキャッシュを経由するためと考えています。キャッシュの影響は切り分けていません
- 別の検証（上の AZ の組を測った記事）でも、キュー深度 32 では、設定した 3,000 IOPS 付近でした

---

## 設計ポイント 3：切り替えの判断と実行

### EBS のマルチ AZ ボリューム

EBS のマルチ AZ ボリュームは、自動では切り替わりません。利用者が `FailoverVolumes` を呼びます。呼んだあとのストレージの切り替えは、99% の場合 10 秒未満で完了するよう設計されています。切り替えのために、次のことを利用者が用意します。

- **切り替えの判断**: ボリュームの信号（I/O の停止など）と、AZ の信号（Amazon Application Recovery Controller の zonal autoshift の通知）を判断に使えます
- **切り替えの前提**: `FailoverReadiness` が `ready` でないと、`FailoverNotReady` で拒否されます。`DryRun` は権限だけを確かめ、準備状態は確かめません
- **standby 側のインスタンス**: standby 側の AZ のインスタンスに、あらかじめボリュームを接続しておけます。standby 側では読み書きもマウントもできません。切り替えのあとに、マウント、アプリケーションの起動、DNS などによる向け先の変更を行います
- **standby 側の容量**: standby 側の AZ の EC2 の容量は保証されません。On-Demand Capacity Reservation などで確保します
- **完了の確認**: `DescribeVolumes` で AZ が入れ替わったことを見ます。EventBridge には、EBS Failover Notification（`completed`、2 分で `stalled`）が届きます

AWS Elastic Disaster Recovery は、2026-11-30 からマルチ AZ ボリュームに対応しました。`FailoverVolumes` のあとも、standby 側のインスタンスから、同じソースサーバーの複製が続きます。ルートボリュームとエージェントのファイルのボリュームが、standby 側に接続されている必要があります（[AWS DRS のドキュメント](https://docs.aws.amazon.com/drs/latest/userguide/ebs-multi-az.html)）。

### 作成直後の複製の状態

作成から `in-sync` と `ready` になるまでの時間は、一定ではありませんでした。2 つの観測があります。

- 2026-12-01、10 GiB の `gp3`（active が `apne1-az4`、standby が `apne1-az1`）では、インスタンスに接続せず、書き込みもしない 150 秒の間、`ReplicationDataState` と `FailoverReadiness` が `insufficient-data` のままでした。インスタンスへ接続して書き込みを始めてから 93.7 秒で、`in-sync` と `ready` になりました。作成から `available` までは 8.5 秒でした
- 別の検証（[Amazon EBS がサポートした multi-AZ ボリュームを試してみた（クラスメソッド）](https://dev.classmethod.jp/articles/amazon-ebs-multi-az-volumes/)）では、8 GiB の `gp3` が、作成から 1 分 47 秒で、接続する前に `in-sync` と `ready` になりました

この差の原因は、切り分けていません。切り替えを前提にする前に、`FailoverReadiness` が `ready` であることを読みます。

### FSx for ONTAP マルチ AZ

FSx for ONTAP マルチ AZ は、AWS のドキュメントによると、障害の検知から standby の昇格までが自動で、通常 60 秒未満です。切り替えのあとに利用者がすることは、プロトコルで変わります。

- NFS と SMB は、同じ IP のまま継続します
- iSCSI と NVMe/TCP は、クライアント側のマルチパスが経路を切り替えます。マルチパスの構成は、利用者が行います

### 切り替え中の書き込み停止の測定

書き込みの停止は、4 KiB の同期書き込み（`O_DIRECT` と `O_DSYNC`）を 1 本ずつ繰り返し、成功した書き込みの間隔が 0.5 秒を超えた区間として数えました。

| 構成 | 起こした操作 | 結果 |
|---|---|---|
| EBS のマルチ AZ | active 側のインスタンス A が書き込みを続け、standby 側の AZ のインスタンス B が同じボリュームへの読み取りを繰り返し試みた状態で、`FailoverVolumes` を呼んだ。B の読み取りは、切り替えの前は `errno=121` で失敗し、切り替えの後に成功した | A の最後の書き込みの成功から B の最初の読み取りの成功まで 1.8 秒。`FailoverVolumes` の呼び出しの開始から B の最初の読み取りの成功まで 2.8 秒。どちらも、アプリケーションの書き込みの再開時間ではない。A は、その後ずっと `errno=121` を返した。時刻は各インスタンスの時計の値 |
| FSx for ONTAP マルチ AZ | スループットキャパシティを 384 MBps から 768 MBps へ変更した。AWS のドキュメントは、この変更で HA ペアがフェイルオーバーとフェイルバックを行うと説明している | 完了まで約 23 分。この間、NFS、iSCSI、NVMe/TCP の 3 つのクライアントが書き込みを続けた。エラーで返った書き込みは NVMe/TCP の 7 回で、NFS と iSCSI は 0 回。最長の停止は NFS が 45.9 秒、iSCSI が 10.1 秒、NVMe/TCP が 10.1 秒。そのほかの停止は、NFS が約 4 秒、iSCSI と NVMe/TCP が 0.4〜0.9 秒 |

- EBS の測定では、B のインスタンスを、利用者があらかじめ用意しています
- FSx for ONTAP の測定は、ノードや AZ の障害ではなく、スループットキャパシティの変更に伴うフェイルオーバーとフェイルバックです。AZ 障害そのものは、理由の分類が「技術的に難しい」（検証環境で AZ 障害を起こせない）ので、再現していません。2026-12-27 に別の検証（SMB、1 回）で、AWS Fault Injection Service により優先サーバーのサブネットへの AZ をまたぐ通信を 5 分拒否しましたが、FSx for ONTAP の経路先は変わらず、フェイルオーバーは観測されませんでした（ONTAP のノードの状態は取れていません。[FSLogix の測定のノート](../../client-access/notes/fslogix-containers-on-continuously-available-shares.md)）
- AWS ドキュメントの「通常 60 秒未満」と、この測定の最大 45.9 秒は、矛盾しません
- スループットキャパシティの変更は、完了まで約 23 分かかります。クライアントのタイムアウトと再試行を確かめてから変更します
- ONTAP の REST API からテイクオーバーを起動する経路（`/private/cli/storage/failover/takeover`）は、`fsxadmin` では使えませんでした（404）

---

## 設計ポイント 4：standby 側の障害と再同期

EBS のマルチ AZ ボリュームで standby 側に障害が起きても、ボリュームは使い続けられます。AWS のドキュメントによると、次のことが起きます。

- **I/O の停止**: `out-of-sync` へ移る間、I/O が通常最大約 60 秒止まりうる
- **再構築の時間**: 最初の 1 TiB は最大 6 時間。16 TiB までは、1 TiB ごとに約 1.2 時間。16 TiB を超えるデータは、最大 24 時間（ベストエフォート）
- **切り替えの制限**: 追いつくまで、`FailoverVolumes` で切り替えられない

再同期の間は AZ 障害に備えた状態ではないので、再構築の時間が、備えのない時間になります。ボリュームの大きさで、この時間は変わります。

standby の AZ を変えるときは、`ModifyVolume` を使います。複製している間は `FailoverNotAllowed` で切り替えられません。料金は、複製したデータ量に対してかかります。

FSx for ONTAP マルチ AZ の standby 側の障害と再同期は、再現していません。理由の分類は「技術的に難しい」で、「測定の条件と範囲」に書きました。

---

## 設計ポイント 5：複数ボリュームとバックアップ

### 複数ボリュームを 1 つのアプリケーションが使う場合

複数のマルチ AZ ボリュームをストライプする、または 1 つのアプリケーションのデータを複数のボリュームに置く場合、AWS のドキュメントは、次の構成を示しています。

- standby の AZ を、すべてのボリュームで揃えます
- 切り替えは、`FailoverVolumes` にボリューム ID ではなくインスタンス ID を渡す呼び方（AWS のドキュメントが示すインスタンス単位のフェイルオーバー）で、まとめて行います。この呼び方では、そのインスタンスに接続し、active 側がそのインスタンスの AZ にあるマルチ AZ ボリュームが、ボリューム間でクラッシュ整合で、全部か無しで切り替わります

ボリュームごとに別々に切り替える方法は、AWS のドキュメントが示すクラッシュ整合の保証の対象ではありません。

### バックアップ

- Snapshot は、active 側から作ります
- マルチ AZ の設定は、Snapshot と AMI に引き継がれません。復元したボリュームは、マルチ AZ の設定を、あらためて指定して作ります
- Data Lifecycle Manager の `MultiAvailabilityZone` ポリシーは、15 分ごとに Snapshot を作り、最新の 1 つを残します
- AWS Elastic Disaster Recovery で、リージョンをまたぐ DR を組めます（設計ポイント 3）

FSx for ONTAP では、Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使えます。SnapMirror は、別のリージョンのファイルシステムへ複製します。EBS には Volume Clones（ボリュームの即時の複製）があり。API は `CopyVolumes` です。マルチ AZ ボリュームでは、Volume Clones の API である `CopyVolumes` が使えません（2026-12-01 に `UnsupportedOperation` で拒否されました）。

---

## 設計ポイント 6：複数ホストと、ファイルのプロトコル

### 複数ホストが同じデータを使う場合

EBS のマルチ AZ ボリュームは、1 つのボリュームを複数のインスタンスへ接続する Multi-Attach に対応していません。有効にすると、EC2 の API が拒否しました（`InvalidParameterCombination`）。

FSx for ONTAP の LUN は、複数ホストの igroup にマップできます。複数のホストが同じ LUN に同時に書くには、クラスタ対応のファイルシステムか、複数ホストの同時書き込みを前提にしたアプリケーションが要ります。条件は、[共有ブロックが設計を変える条件](when-shared-block-changes-the-design.md)に書いています。

### Auto Scaling グループとスポットインスタンス

EBS のマルチ AZ ボリュームは、Auto Scaling グループにもスポットインスタンスにも対応していません。FSx for ONTAP の NFS は、スポットインスタンス（1 回限りの要求）と、Auto Scaling グループのオンデマンドのインスタンスの両方から、NFSv4 でマウントし、書いたファイルを読み戻せました。スポットとオンデマンドを混ぜた Auto Scaling グループは、確かめていません（理由: 時間）。

### ブロックのままのデータと、ファイルとして置くデータ

ブロック（LUN）のまま置いたデータは、FlexClone で複製しても LUN のままで、NFS・SMB・S3 Access Points では読めません（[LUN の中身はファイルのプロトコルに出ない](lun-contents-do-not-reach-file-protocols.md)）。

EBS に置いたデータが、ファイルシステム上のファイルで、アプリケーションを NFS / SMB のマウントへ置き換えられる場合に限り、FSx for ONTAP の NFS / SMB のボリュームに置いたファイルを、S3 Access Points でも読めます。この前提を満たすと、S3 Access Points が選択肢に入ります。容量プールへの階層化は、この前提を満たさなくても、LUN を置いたボリュームに設定できます（表の後の段落）。次の表は、2 つの機能を並べたものです。

| 選択肢 | 何が変わるか | 東京で確認したこと | 向かない場合 |
|---|---|---|---|
| 容量プールへの階層化 | ボリュームの階層化ポリシーに従い、データが SSD から容量プールへ移る。`AUTO` なら、SSD の使用率が 50% を超えているときに、冷却期間のあいだアクセスされなかったデータが移る。マルチ AZ の単価は、SSD $0.300 / GB-月に対し、容量プール $0.0476 / GB-月 | 2026-12-04 に、階層化ポリシー `ALL` のボリュームを NFS と LUN で 1 つずつ作り、乱数の 1 GiB を書いた。書き込んだあとに読んだ容量プールの使用量は、NFS のボリュームが 0.94 GB、LUN のボリュームが 1.07 GB（1 GiB は約 1.074 GB）で、のちに両方とも 1 GiB の全量になった。最初に読んだ時刻は記録していない。読み戻した SHA-256 は、書いた元のファイルと一致した。`AUTO` の移行は、冷却期間 2 日の満了から 24〜48 時間とドキュメントにある | 同じデータを繰り返し読む場合。容量プールから読むと、1,000 件あたり $0.00037 のリクエスト料金がかかり、SSD より遅くなることがある。階層化しても、SSD の確保容量を小さくしない限り、SSD の料金は下がらない |
| S3 Access Points | 同じボリュームのファイルを、S3 API（`GetObject`、`PutObject`、`ListObjectsV2` など）で読み書きできる。データはボリュームに置いたままで、NFS と同時に使える | NFS で書いた 26 バイトのファイルを S3 Access Points で読み、SHA-256 が NFS 側と一致した。S3 API で書いたオブジェクトが、NFS で同じ内容のファイルとして見えた（所有者は root、グループは daemon）。S3 Access Points の作成から `AVAILABLE` まで 31.2 秒 | S3 の全機能を使う場合。Versioning、Lifecycle、Object Lock、Event Notifications などは使えない |

階層化は、ブロックのボリュームにも設定できます。LUN を置いたボリュームでも、階層化ポリシー `ALL` で、容量プールへ移ることを測定で確認しました。NetApp の技術文書 TR-4695 は、ONTAP 一般について、SAN では容量層に 2 分到達できないとホストに読み取りエラーが返りうると書いています。FSx for ONTAP では、容量プールへの経路を利用者が止められないので、この条件は再現できません。ブロックのデータで階層化を使う場合は、読み取りエラーの条件を先に確かめます。

S3 Access Points は、LUN の中身には使えません。データベースのようにブロックデバイスを前提にするアプリケーションでは、S3 API で読む経路は加わりません。

---

## AWS Storage Blog の検証との突き合わせ

2026-12-07 に、AWS Storage Blog に「[Building resilient workloads with Amazon EBS multi-AZ volumes](https://aws.amazon.com/blogs/storage/building-resilient-workloads-with-amazon-ebs-multi-az-volumes/)」が公開されました。AWS が Amazon Linux 2023 と XFS で、standby 側のインスタンスを動かしたまま切り替えを試した記事です。このノートの測定と突き合わせた結果です（2026-12-08 に全文を読んだ）。

### 一致した点

| 論点 | このノートの測定 | AWS Storage Blog の記述 |
|---|---|---|
| 書き込みの時間 | マルチ AZ が足す時間は、`gp3` で約 1.5〜1.7 ms、`io2` で約 1.7 ms。AZ 間の往復時間と同じ大きさ | 書き込みは AZ 間の往復 1 回分ほど長くなり、読み取りは変わらない |
| 切り替え後の元の active 側 | 切り替えのあと、元の active 側のインスタンスの書き込みは、ずっと `errno=121` で失敗した | 元の active 側の I/O を EBS が拒否し、XFS が log I/O error -121 で停止した。2 台が同時に書くことはない |
| 切り替えの時間 | `FailoverVolumes` の呼び出しから standby 側の最初の読み取りの成功まで 2.8 秒 | ストレージの切り替えは 10 秒未満。XFS のジャーナルの再生は 1 秒未満 |
| AZ の組み合わせ | standby の AZ を変えると、同じ `gp3` で 2.54 ms と 2.42 ms | AWS Network Manager の Infrastructure Performance で、AZ の組み合わせごとの往復時間を比べてから作る |

### AWS Storage Blog が加えた設計の論点

次の論点は、設計ポイント 3 と 4 を補うものです。このノートでは実機で確かめていません。AWS の公開記事の記述として引きます。

- **切り替えの判断に使う信号**: AWS は、1 つの信号では足りないとして、複数を組み合わせる方法を示しています
  - NVMe のログページ 0xd1 で、切り替えの準備状態と複製の状態を、1 秒に 1 回まで読めます。読み取りが成功すること自体が、EBS に到達できる証拠になります
  - NVMe のログページ 0xd0 で、キューの長さと完了した I/O の数を読めます。キューが 0 より大きいまま I/O の数が増えなければ、I/O が止まっています。IOPS やスループットの上限に達しているだけなら、切り替える理由になりません
  - `iflag=direct` を付けた 4 KiB の直接読み取りで、ボリュームが I/O を返すかを確かめます。付けないと、Linux のページキャッシュが答えて、停止を隠します
  - CloudWatch の `VolumeStalledIOCheck`、`VolumeReplicationDataState`、`VolumeFailoverReadiness` は 1 分ごとで、通知に使います
- **切り替えを判断する時間**: active 側が動いたまま standby 側を失うと、EBS は約 60 秒後にボリュームをシングル AZ の状態へ移します。移ったあとは、standby が追いつくまで切り替えられません。AWS は、30 秒のように早めに判断する例を挙げ、本番では自動化が要るとしています。Amazon Application Recovery Controller の通知は、シングル AZ へ移ったあとに届くことがあるので、唯一のきっかけにしないよう書いています
- **元の active 側の隔離**: AWS の検証では、切り替えのあと、I/O のない元の active 側が、マウントされたままに見え、キャッシュにあるファイルを返し続けました。古いデータを返さないよう、AWS の手順では、切り替えの前に元の active 側のアプリケーションを止めてアンマウントするか、インスタンスを止めます。手順は、準備状態の確認、元の active 側の隔離、切り替え、新しい active 側でのマウントと向け先の変更、の 4 段です
- **切り替えの直後の切り戻し**: 切り替えの直後に切り戻すと、`FailoverNotReady` が返ることがあります。`ready` と `in-sync` に戻るまで待ちます
- **元の AZ が戻ったとき**: 元の active 側は、操作なしで新しい standby として再同期します。元の AZ が戻らないときは、`ModifyVolume` で standby を 3 つ目の AZ へ移します。このとき `ForceDetachStandby` を使います
- **IAM のポリシー**: マルチ AZ ボリュームでは、条件キーの `ec2:AvailabilityZone` と `ec2:AvailabilityZoneId` が 2 つの AZ を持ちます。AZ で絞ったポリシーを見直します
- **`nvme_core.io_timeout`**: AWS が勧める最大値（Amazon Linux の既定値）のままにします。下げると、回復できた停止が I/O エラーとファイルシステムの停止になりえます
- **standby 側のインスタンス**: 止めておくとインスタンスの料金はかかりませんが、切り替えのあとに起動の時間がかかり、起動できる容量も要ります。動かしておくと、ログページ 0xd1 を standby 側から毎秒読めます

### 非対応の機能の追加

AWS Storage Blog は、このノートの比較表にない非対応の機能を 3 つ挙げています。Amazon EC2 のマネージドインスタンス、ルートボリュームの置き換え、障害のあるボリュームの I/O の自動有効化です。

### FSx for ONTAP マルチ AZ と照らし合わせると

AWS Storage Blog の手順のうち、障害の検知と切り替えの実行は、FSx for ONTAP マルチ AZ ではサービスが自動で行います（設計ポイント 3 の AWS ドキュメントの記述）。利用者に残るのは、iSCSI と NVMe/TCP のマルチパスの構成と、クライアントのタイムアウトと再試行の確認です。EBS のマルチ AZ ボリュームでは、これらの手順を自分で組み、自分のアプリケーションの条件で試すことになります。

## 月額の算術

東京リージョンの公開単価で、1 台のホストが 1,024 GiB を使う場合のストレージ部分を計算しました。

- EBS の単価は、2026-11-01 有効のものを、2026-12-01 に AWS Price List API で取得しました。AWS の料金表の GB は 1024³ バイトで、容量の GiB にそのまま掛けています
- FSx for ONTAP の単価も、2026-11-01 有効のものを、2026-12-01 に AWS Price List API で取得しました
- `gp3` に含まれる 3,000 IOPS と 125 MiB/s の範囲に収まるため、追加の料金はかかりません

| 構成 | 計算 | 月額 |
|---|---|---|
| EBS のシングル AZ `gp3` | 1,024 × $0.096 | $98.30 |
| EBS のマルチ AZ `gp3` | 1,024 × $0.192 | $196.61 |
| FSx for ONTAP マルチ AZ 第 2 世代の最小構成 | SSD 1,024 × $0.300 + スループットキャパシティ 384 × $3.148 | $1,516.03 |

- 表は公開単価を使った算術で、実際の請求額ではありません。FSx for ONTAP マルチ AZ 第 2 世代の最小構成は、EBS のマルチ AZ `gp3` の約 7.7 倍です
- FSx for ONTAP のスループットキャパシティ 384 MBps と EBS の 125 MiB/s は、単位が異なり、性能の水準も違います。月額の差は、同じ性能に対する差ではありません
- FSx for ONTAP は、GB 単価が EBS より高く、スループットキャパシティが別に加わります。同じデータを複数のコピーで持つ場合、階層化する場合、重複排除と圧縮を使う場合は、総額が入れ替わることがあります。このノートでは、その条件を試算していません。EBS が安くなくなる境目は、[EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)にまとめています
- マルチ AZ が要らず、使った容量に課金されるボリュームを選ぶ場合は、[EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md) に書きました

---

## 構成の比較

AWS の公開ドキュメントに基づく比較です。出典は「[参照した情報](#参照した情報)」にあります。

| 観点 | EBS のマルチ AZ ボリューム（`gp3` / `io2`） | FSx for ONTAP マルチ AZ |
|---|---|---|
| 提供するもの | ブロックデバイス | iSCSI、NVMe/TCP（ブロック）と、NFS、SMB、S3 Access Points |
| 同時に使えるホスト | 1 台（Multi-Attach 非対応） | 複数 |
| AZ 障害時のデータ | 完了を返した書き込みを失わない（RPO 0）と文書化されている | 書き込みを AZ 間で同期して複製すると文書化されている。RPO の数値は、読んだページに見つかっていない |
| AZ 障害時の切り替え | 手動。利用者が障害を検知して `FailoverVolumes` を呼ぶ。呼んだあとのストレージの切り替えは、10 秒未満を目標に設計されている | 自動。障害の検知から standby の昇格まで、通常 60 秒未満と文書化されている |
| 切り替えのあとに利用者がすること | 新しい active 側の AZ のインスタンスで、ボリュームのマウントとアプリケーションの起動を行い、トラフィックの向け先を変更する | iSCSI と NVMe/TCP は、クライアント側のマルチパスが経路を切り替える。NFS と SMB は、同じ IP のまま継続する |
| 起動ディスク | 使える | 使えない |
| 最小の構成 | 1 GiB から | SSD 1,024 GiB とスループットキャパシティ 384 MBps（第 2 世代） |
| Snapshot などのデータ保護 | Snapshot を作れる。マルチ AZ の設定は、Snapshot と AMI に引き継がれない | Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使える |
| アクセス頻度の低いデータ | SSD のまま | NFS、SMB、LUN のボリュームに、容量プールへの階層化を設定できる |
| 非対応の機能 | Multi-Attach、Fast Snapshot Restore、`CopyVolumes`、TRIM、Adaptive Volumes、AWS Fault Injection Service、Auto Scaling グループ、スポットインスタンス | 比較表の項目に該当する非対応の機能は、見つかっていません。FSx for ONTAP の機能すべてを調べたものではありません |
| リージョンをまたぐ DR | AWS Elastic Disaster Recovery が 2026-11-30 から対応 | SnapMirror で別のリージョンのファイルシステムへ複製する |
| 既存のボリュームからの変更 | その場では変換できない（EC2 の API が `InvalidParameterValue` で拒否）。Snapshot から作り直す | デプロイタイプは作成後に変えられない |
| 東京リージョンの単価 | `gp3` ストレージ $0.192 / GB-月（シングル AZ の 2 倍） | SSD $0.300 / GB-月、スループットキャパシティ $3.148 / MBps-月、容量プール $0.0476 / GB-月 |

---

## 測定の条件と範囲

### 測定の条件

| 項目 | 2026-12-01 | 2026-12-04 |
|---|---|---|
| 測った内容 | EBS のマルチ AZ ボリュームの動作、4 KiB の同期書き込み（`dd`、3 ラウンド） | FSx for ONTAP のシングル AZ との比較、キュー深度ごとの IOPS（`fio`）、`io2` と Adaptive Volumes、AZ 間の往復時間（`ping`）、フェイルオーバー中の書き込み停止、NVMe/TCP、階層化、スポットと Auto Scaling グループの NFS マウント |
| クライアント | EC2 `t3.small`、Amazon Linux 2023、`apne1-az4` | EC2 `t3.medium`、Amazon Linux 2023、`apne1-az4` |
| EBS | `gp3` 3,000 IOPS、125 MiB/s。シングル AZ は 13 GiB（`apne1-az4`）、マルチ AZ は 12 GiB（active `apne1-az4`、standby `apne1-az1`） | `gp3` と `io2` を 3,000 IOPS で作成。`gp3a`、`io2a` も測定。standby は `apne1-az1` と `apne1-az2` |
| FSx for ONTAP | `MULTI_AZ_2`（第 2 世代マルチ AZ）、HA ペア 1 組、SSD 1,024 GiB、スループットキャパシティ 384 MBps。preferred が `apne1-az4`、standby が `apne1-az1` | 第 2 世代のマルチ AZ とシングル AZ を、どちらも SSD 1,024 GiB、スループットキャパシティ 384 MBps で作成 |
| ONTAP のバージョン | 記録していません | 9.19.1P4D1 |
| 負荷 | 4 KiB の同期書き込みを 3,000 回、キュー深度 1。ブロックはデバイスへ直接 | `dd` の同期書き込み（キュー深度 1）と、`fio` の 4 KiB ランダム書き込み（`direct=1`、キュー深度 1・4・16・32） |

2026-12-01 の測定の詳細です。

| 項目 | 値 |
|---|---|
| 2 つの EBS ボリュームの大きさが違う理由 | 同じインスタンスに接続した 2 つのボリュームを、OS から見たサイズで見分けるため。性能は、どちらも 3,000 IOPS、125 MiB/s の指定値 |
| FSx for ONTAP の iSCSI | 20 GiB のボリューム（階層化なし、重複排除と圧縮なし）に、10 GiB の LUN。SVM の iSCSI エンドポイント 2 つへログインし、`dm-multipath` で 2 経路にした（優先される経路が 1、待機の経路が 1）。`/etc/multipath.conf` は空のファイルで、ONTAP の既定値を使用 |
| FSx for ONTAP の NFS | 20 GiB の別のボリューム（階層化ポリシー `AUTO`、冷却期間 2 日、重複排除と圧縮なし）を、NFSv4.1 でマウント。先に 16 MiB を書いたファイルへ上書き |
| 繰り返し | 3 ラウンド。各ラウンドで 4 つの書き込み先を同じ順に測定 |

### NVMe/TCP の測定

![キュー深度 1、4、16、32 の 4 KiB ランダム書き込みの IOPS。EBS は約 3,050 で止まり、FSx for ONTAP のマルチ AZ は 15,592、シングル AZ は 31,726 まで伸びる。](../../../../_assets/images/charts/chart-block-random-write-iops.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-block-random-write-iops-dark.svg)、[English](../../../../_assets/images/charts/chart-block-random-write-iops-en.svg)）。

マルチ AZ もシングル AZ も、`dd` と `fio` のどちらでも、1 回の I/O に約 20〜30 ms かかりました。マルチ AZ のランダム書き込みは、キュー深度 1 で 33 IOPS（29.9 ms）、キュー深度 32 で 1,595 IOPS（20 ms）です。クライアントの条件を変えて確かめました。

| 変えた条件 | 結果 |
|---|---|
| 2 つの経路、ラウンドロビン、キュー深度ベースの経路選択、1 経路だけ | 書き込み約 20 ms（1 経路だけは約 30 ms） |
| I/O キューの数を 1、TCP の autocorking を無効、quickack、アイドル後のスロースタートを無効 | 変化なし |
| Amazon Linux 2023 のカーネル 6.1、6.12、6.18 | どれも書き込み約 20 ms、読み取り約 10 ms |
| 8 ジョブを並べる | 400 IOPS、約 20 ms |

`ss` の TCP の往復時間は 25.8 ms、LIF への `ping` は 0.287 ms でした。クライアント側の条件で変わらないので、時間はサーバー側の応答にかかっていると考えています。原因は切り分けていません。値は、ONTAP 9.19.1P4D1 とこの環境での測定値で、NVMe/TCP 一般の性能ではありません。本番の前に、使う環境で測ります。

### EBS のマルチ AZ ボリュームの API の動作

2026-12-01、10 GiB の `gp3`、active が `apne1-az4`、standby が `apne1-az1` です。

| 確認した動作 | 結果 |
|---|---|
| `FailoverVolumes` の条件 | `SourceActiveAvailabilityZone`（現在の active の AZ）の指定が必須。1 ボリュームを対象にし、インスタンスに接続したまま実行した |
| `FailoverVolumes` の所要時間 | 呼び出しから 2.2 秒で、`describe-volumes` が示す active の AZ が入れ替わった。アプリケーションの I/O が再開するまでの時間は、設計ポイント 3 の表のとおり |
| Multi-Attach の有効化 | EC2 の API が拒否した（`InvalidParameterCombination`） |
| `CopyVolumes` | EC2 の API が拒否した（`UnsupportedOperation`） |
| シングル AZ のボリュームのその場での変換 | EC2 の API が拒否した（`InvalidParameterValue`） |
| `gp3a` との組み合わせ | 作成を EC2 の API が拒否した（`UnknownVolumeType`）。`gp3a` のシングル AZ での作成は成功した |

### 測定の範囲

次の項目は、再現していない、または条件が限られます。各項目の末尾に、理由の分類を付けました。

- AZ 障害そのもの: 技術的に難しい（検証環境で AZ 障害を起こせない）。FSx for ONTAP のフェイルオーバーの測定は、スループットキャパシティの変更に伴うものです。ノードの障害は再現していません
- standby 側の障害と再同期（EBS と FSx for ONTAP の両方）: 技術的に難しい（検証環境で standby 側の AZ に障害を起こせない）。設計ポイント 4 の再構築の時間は、AWS のドキュメントの記述です
- クライアントは 1 台、AZ の組み合わせは 2 つ（`apne1-az4` から `apne1-az1`、`apne1-az2`）: 時間。ほかの組み合わせは、別の検証（クラスメソッドの記事）の値を引いています
- 2026-12-01 と 2026-12-04 は、別のファイルシステム: 範囲外。同じ構成でも、ファイルシステムを作り直すと 0.1 ms 程度は変わりえます
- EBS のキュー深度の結果は、3,000 IOPS を指定したボリュームの値: 予算。指定を上げた構成は測っていません
- NVMe/TCP は、ONTAP 9.19.1P4D1 と Amazon Linux 2023 の組み合わせ: 時間。AWS のドキュメントが対象に挙げる RHEL 9.3 は、測っていません（理由: 時間）
- 2026-12-01 の測定の ONTAP バージョン: 記録していません
- スポットとオンデマンドを混ぜた Auto Scaling グループ: 時間
- `AUTO` ポリシーの階層化: 時間。移行の完了を待っていません
- 階層化の使用量を最初に読んだ時刻（書き込みからの経過時間）: 記録していません。元の記録が見つかっていません

---

## 自環境での確認手順

この手順には、`aws ec2 failover-volumes` を含む AWS CLI が必要です。AWS CLI 2.38.3 には、このコマンドがありません。`aws --version` で確かめ、必要なら AWS CLI を更新します。

検証用のボリュームでだけ実行してください。手順 4 と 6 は、書き込み先のデバイスの内容を上書きします。

1. `aws ec2 describe-availability-zones` で、使う AZ の AZ ID（`apne1-az4` など）を調べます。AZ 名と AZ ID の対応は、アカウントごとに違います
2. マルチ AZ ボリュームを作ります。`aws ec2 create-volume --volume-type gp3 --size 12 --availability-zone-id <active の AZ ID> --multi-availability-zone-configuration 'ConfigurationType=multi-az-1,StandbyAvailabilityZones=[{AvailabilityZoneId=<standby の AZ ID>}]'`
3. 比べる対象として、同じ型のシングル AZ のボリュームを、`--size 13` で作ります
4. active の AZ に、マルチ AZ ボリュームに対応した Nitro ベースの EC2 インスタンスを用意し、2 つのボリュームを接続します。マルチ AZ ボリュームへ数分間書き込みます（例: `dd if=/dev/zero of=/dev/<デバイス> bs=1M count=2048 oflag=direct` を繰り返す）。書き込まない間は複製が `insufficient-data` のままです
5. `aws ec2 describe-volume-status` の `MultiAvailabilityZoneStatusDetails` が、`in-sync` と `ready` になるまで待ちます
6. 2 つのボリュームのそれぞれに、`dd if=/dev/zero of=/dev/<デバイス> bs=4k count=3000 oflag=direct,dsync` を実行します。所要時間を 3,000 で割った値が、1 回の同期書き込みの時間です。測定中も `describe-volume-status` を読み、`in-sync` のままか確かめます
7. キュー深度ごとの IOPS は、`fio` に `--rw=randwrite --bs=4k --direct=1 --iodepth=<1、4、16、32>` を指定して測ります
8. `aws ec2 failover-volumes` に、現在の active の AZ を指定して、マルチ AZ ボリュームを切り替えます
9. `aws ec2 describe-volumes` で、active の AZ が入れ替わるまでの時間を測ります
10. 検証後に、ボリュームとインスタンスを削除します

手順 4 から 6 の書き込みと複製の状態の記録は、[`examples/ebs-multi-az/`](../../../../../examples/ebs-multi-az/README.md) のスクリプトにあります。FSx for ONTAP の iSCSI の側は、LUN、igroup、LUN マップを ONTAP REST API で作り、ホストから iSCSI でログインして、`dm-multipath` で経路をまとめます。LUN の作成とマルチパスの接続を行うスクリプトは、[`examples/block-storage/`](../../../../../examples/block-storage/README.md) にあります。マルチパスのデバイス（`/dev/mapper/<WWID>`）に、手順 6 と同じ `dd` を実行します。NFS の側は、ボリュームを NFS でマウントし、ファイルに対して同じ `dd` を実行します。

---

## 参照した情報

| 論点 | 出典 |
|---|---|
| マルチ AZ ボリュームの提供開始、`gp3` と `io2`、RPO 0 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-multi-az-volumes/) |
| 動作、手動のフェイルオーバー、書き込み時間と IOPS の式、standby 側の障害、複数ボリューム、Snapshot の扱い、非対応の機能（2026-12-06 に全文を読んだ） | [EBS ユーザーガイド](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) |
| AWS Elastic Disaster Recovery の対応 | [AWS DRS のドキュメント](https://docs.aws.amazon.com/drs/latest/userguide/ebs-multi-az.html) |
| 切り替えの判断に使う信号、元の active 側の隔離、IAM の条件キー、追加の非対応機能（2026-12-08 に全文を読んだ） | [AWS Storage Blog: Building resilient workloads with Amazon EBS multi-AZ volumes](https://aws.amazon.com/blogs/storage/building-resilient-workloads-with-amazon-ebs-multi-az-volumes/) |
| マルチ AZ ボリュームの料金の考え方、GB の定義 | [Amazon EBS の料金](https://aws.amazon.com/ebs/pricing/) |
| FSx for ONTAP の HA ペア、AZ 間の同期複製、自動フェイルオーバー、NFS と SMB での IP の維持、iSCSI のマルチパス | [FSx for ONTAP の可用性と耐久性](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| 階層化ポリシー、冷却期間、容量プールへ移る時期 | [FSx for ONTAP のボリュームの容量](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) |
| S3 Access Points の S3 API と NFS の併用 | [S3 Access Points でデータにアクセスする](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/accessing-data-via-s3-access-points.html) |
| S3 Access Points で使えない S3 の機能 | [S3 Access Points の制約](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-point-for-fsxn-restrictions-limitations-naming-rules.html) |
| FSx for ONTAP 第 2 世代の最小 SSD とスループットキャパシティ | [FSx for ONTAP のクォータ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| Volume Clones | [AWS: Amazon EBS now supports Volume Clones](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-ebs-volume-clones-instant-volume-copies/) |
| 別の検証: AZ の組み合わせごとの書き込みの時間 | [クラスメソッド: multi-AZ ボリュームの書き込み遅延を AZ ペアを変えて測ってみた](https://dev.classmethod.jp/articles/ebs-multi-az-volumes-az-pair-latency/) |
| 別の検証: DRS と EBS Multi-AZ ボリューム | [クラスメソッド: DRS が EBS Multi-AZ ボリュームをサポートしたので試してみた](https://dev.classmethod.jp/articles/aws-drs-ebs-multi-az-volumes/) |
| FSx for ONTAP と EBS の東京リージョンの単価 | AWS Price List API（どちらも 2026-11-01 有効、2026-12-01 取得） |

---

## 関連ドキュメント

- [ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md) — 共有の意味と最小構成の違い
- [共有ブロックが設計を変える条件](when-shared-block-changes-the-design.md) — AZ をまたぐ要件の行
- [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](when-ebs-stops-being-the-cheaper-answer.md) — 単価の内訳と入れ替わる条件
- [EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md)
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)
