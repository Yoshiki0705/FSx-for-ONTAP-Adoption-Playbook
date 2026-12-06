---
title: 1 台のホストが AZ をまたいで使うブロックは EBS マルチ AZ が素直で、FSx for ONTAP マルチ AZ は共有・自動切り替え・ファイル提供で分かれる
lifecycle: [assess, design]
domains: [block-storage, cost, performance, data-protection]
evidence: verified
verified_on: 2026-12-04
region: ap-northeast-1
lang: ja
---
# EBS マルチ AZ ボリュームと FSx for ONTAP マルチ AZ の使い分け

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)

---

2026-11-30 に発表された Amazon EBS のマルチ AZ ボリュームと、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）マルチ AZ の使い分けを、東京リージョンの測定と公開単価で整理したノートです。1 台のホストが AZ 障害に備えてブロックストレージを持つときに、どちらを選ぶかを決める方に向けています。同じ日に発表された Adaptive Volumes（`gp3a` / `io2a`）と TRIM は、[EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md) に書きました。

> **区分**: 測定値は `verified`（2026-12-01 と 2026-12-04、ap-northeast-1、各構成 1 環境）、仕様と単価は AWS 公式ドキュメントと Price List API の記載です。単価の計算は公開単価を使った算術であって、本番の見積りではありません。

---

## 結論

接続するホストが 1 台で、ブロックだけを AZ 障害に備えて持ちたいなら、EBS のマルチ AZ ボリュームが素直です。1 GiB から作れ、起動ディスクにも使え、操作が EC2 の API だけで済みます。複数のホストが同時に使う、切り替えをサービスに任せる、同じデータを NFS・SMB・S3 Access Points でも出す、Snapshot などをストレージ側の機能として使う、のどれかに当てはまるなら、FSx for ONTAP マルチ AZ を選びます。4 KiB の同期書き込みの時間は、この選択を決めませんでした。

---

## 設計判断の要点

- **書き込みの時間では決まりません。** 4 KiB の同期書き込み（キュー深度 1）は、EBS のシングル AZ `gp3` が約 0.91 ms、EBS のマルチ AZ `gp3` が約 2.60 ms、FSx for ONTAP マルチ AZ の iSCSI が約 1.85 ms、NFS が約 1.86 ms でした。マルチ AZ どうしの差は約 0.75 ms で、アプリケーションの要件を決める大きさではありません
- **ホストが 1 台で、切り替えを人か自前の自動化で実行してよいなら、EBS のマルチ AZ ボリュームです。** 1,024 GiB の月額は約 $196.61 です。FSx for ONTAP マルチ AZ 第 2 世代の最小構成は約 $1,516.03 で、約 7.7 倍になります
- **複数のホストが同じデータを同時に使うなら、FSx for ONTAP です。** EBS のマルチ AZ ボリュームは、1 つのボリュームを複数のインスタンスへ接続する Multi-Attach に対応していません
- **障害の検知と切り替えをサービスに任せたいなら、FSx for ONTAP です。** AWS のドキュメントは、自動フェイルオーバーを通常 60 秒未満と書いています。EBS は、利用者が `FailoverVolumes` API を呼びます
- **同じデータを NFS・SMB・S3 Access Points でも出す、または読まれないデータを容量プールへ移すなら、FSx for ONTAP です。** マルチ AZ の単価は、SSD が $0.300 / GB-月、容量プールが $0.0476 / GB-月です
- **Auto Scaling グループやスポットインスタンスから使うなら、FSx for ONTAP の NFS です。** EBS のマルチ AZ ボリュームは、どちらにも対応していません

---

## 運用の要点

- EBS のマルチ AZ ボリュームの切り替えは、利用者が障害を検知して `FailoverVolumes` を呼びます。standby 側の AZ のインスタンスは、あらかじめ用意します。この測定では、呼び出しの開始から standby 側の最初の読み取りの成功まで 2.8 秒でした
- FSx for ONTAP のスループット容量の変更は、HA ペアのフェイルオーバーとフェイルバックを伴い、完了まで約 23 分かかりました。その間の最長の書き込み停止は、NFS が 45.9 秒、iSCSI が 10.1 秒でした。クライアントのタイムアウトと再試行を確かめてから変更します
- ONTAP の REST API からテイクオーバーを起動する経路は、`fsxadmin` では使えませんでした（404）
- iSCSI は、クライアント側でマルチパスを構成します。NFS と SMB は、切り替え後も同じ IP のまま継続します
- NVMe/TCP は、この測定で 1 回の I/O が約 20〜30 ms でした。本番の前に、使う環境で測ります
- 階層化ポリシー `ALL` では、NFS のボリュームも LUN を置いたボリュームも容量プールへ移り、読み戻した SHA-256 が元のファイルと一致しました
- S3 Access Points で読み書きできるのは、NFS と SMB のボリュームのファイルだけです。LUN の中身は S3 API に出ません
- AZ 名と AZ ID の対応はアカウントごとに違います。AZ ID で指定し、使う組み合わせで測ります

---

## 用語

| 用語 | このノートでの意味 |
|---|---|
| マルチ AZ ボリューム | 作成時に standby の AZ を指定する EBS ボリューム。書き込みを active と standby の 2 つの AZ に同期して保存する。standby 側は、フェイルオーバーするまで読み書きもマウントもできない |
| `FailoverVolumes` | マルチ AZ ボリュームの active と standby の AZ を入れ替える EC2 の API。呼ぶのは利用者 |
| シングル AZ | 1 つの AZ にだけ置く構成。EBS では通常のボリューム、FSx for ONTAP ではデプロイタイプの 1 つ |
| FSx for ONTAP マルチ AZ | 1 組の HA ペア（2 台のファイルサーバー）を 2 つの AZ に置き、書き込みを AZ 間で同期して複製するデプロイタイプ。通常時にクライアントを受ける側が preferred の AZ、切り替え後に引き継ぐ側が standby の AZ |
| スループット容量 | FSx for ONTAP のファイルシステムに指定する処理能力で、MBps 単位。料金の軸になる |
| SVM | FSx for ONTAP のファイルシステムの中に作る、NFS や iSCSI の接続先を持つ論理サーバー |
| LUN | FSx for ONTAP のボリュームの中に作る、iSCSI で見せるブロックデバイス |
| マルチパス | 1 つの LUN に複数のネットワーク経路でつなぎ、障害時に経路を切り替える仕組み。Linux では `dm-multipath` が担う |
| 容量プール | FSx for ONTAP の、SSD より安い容量課金の保管層。ボリュームごとの階層化ポリシーで、読まれないデータが移る |
| S3 Access Points | S3 の API でボリュームのファイルを読み書きする入口 |
| FlexClone / SnapMirror | データをコピーせずにボリュームの書き込み可能な複製を作る機能 / ボリュームを別のファイルシステムへ複製する機能 |
| 同期書き込み | 保存先に記録されてから完了を返す書き込み。`dd` の `oflag=direct,dsync` で 4 KiB ずつ書いた |
| キュー深度 1 | 前の書き込みの完了を待ってから、次を書くこと |
| RPO 0 | 完了を返した書き込みを失わないこと |

---

## 2 つの構成の比較

AWS の公開ドキュメントに基づく比較です。出典は「[参照した一次情報](#参照した一次情報)」にあります。

| 観点 | EBS のマルチ AZ ボリューム（`gp3` / `io2`） | FSx for ONTAP マルチ AZ |
|---|---|---|
| 提供するもの | ブロックデバイス | iSCSI、NVMe/TCP（ブロック）と、NFS、SMB、S3 Access Points |
| 同時に使えるホスト | 1 台（Multi-Attach 非対応） | 複数 |
| AZ 障害時のデータ | 完了を返した書き込みを失わない（RPO 0）と文書化されている | 書き込みを AZ 間で同期して複製すると文書化されている。RPO の数値は、読んだページに見つかっていない |
| AZ 障害時の切り替え | 手動。利用者が障害を検知して `FailoverVolumes` を呼ぶ。呼んだあとのストレージの切り替えは、10 秒未満を目標に設計されている | 自動。障害の検知から standby の昇格まで、通常 60 秒未満と文書化されている |
| 切り替えのあとに利用者がすること | 新しい active 側の AZ のインスタンスで、ボリュームのマウントとアプリの起動を行い、トラフィックの向け先を変更する | iSCSI と NVMe/TCP は、クライアント側のマルチパスが経路を切り替える。NFS と SMB は、同じ IP のまま継続する |
| 起動ディスク | 使える | 使えない |
| 最小の構成 | 1 GiB から | SSD 1,024 GiB とスループット容量 384 MBps（第 2 世代） |
| Snapshot などのデータ保護 | Snapshot を作れる。マルチ AZ の設定は、Snapshot と AMI に引き継がれない | Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使える |
| 読まれないデータ | SSD のまま | NFS と SMB のボリュームは、容量プールへ階層化できる |
| 非対応の機能 | Multi-Attach、Fast Snapshot Restore、ボリュームコピー（`CopyVolumes` API。同一 AZ で複製する機能）、TRIM、AWS Fault Injection Service、Auto Scaling グループ、スポットインスタンス | この表の比較項目では、該当なし。FSx for ONTAP の機能すべてを調べたものではありません |
| リージョンをまたぐ DR | AWS Elastic Disaster Recovery が 2026-11-30 から対応。`FailoverVolumes` のあとも、同じソースサーバーの複製が standby 側のインスタンスから続く（[AWS DRS のドキュメント](https://docs.aws.amazon.com/drs/latest/userguide/ebs-multi-az.html)） | SnapMirror で別のリージョンのファイルシステムへ複製する |
| 既存のボリュームからの変更 | その場では変換できない。Snapshot から作り直す | デプロイタイプは作成後に変えられない |
| 東京リージョンの単価 | `gp3` ストレージ $0.192 / GB-月（シングル AZ の 2 倍） | SSD $0.300 / GB-月、スループット容量 $3.148 / MBps-月、容量プール $0.0476 / GB-月 |

---

## 測定の条件と結果

### 測定の条件

測定は、東京リージョン（ap-northeast-1）の使い捨ての環境で、2026-12-01 と 2026-12-04 に行いました。

| 項目 | 2026-12-01 | 2026-12-04 |
|---|---|---|
| 測った内容 | EBS のマルチ AZ ボリュームの動作、4 KiB の同期書き込み（`dd`、3 ラウンド） | FSx for ONTAP のシングル AZ との比較、キュー深度ごとの IOPS（`fio`）、`io2` と Adaptive Volumes、AZ 間の往復時間（`ping`）、フェイルオーバー中の書き込み停止、NVMe/TCP、階層化、スポットと Auto Scaling グループの NFS マウント |
| クライアント | EC2 `t3.small`、Amazon Linux 2023、`apne1-az4` | EC2 `t3.medium`、Amazon Linux 2023、`apne1-az4` |
| EBS | `gp3` 3,000 IOPS、125 MiB/s。シングル AZ は 13 GiB（`apne1-az4`）、マルチ AZ は 12 GiB（active `apne1-az4`、standby `apne1-az1`） | `gp3` と `io2` を 3,000 IOPS で作成。`gp3a`、`io2a` も測定。standby は `apne1-az1` と `apne1-az2` |
| FSx for ONTAP | `MULTI_AZ_2`（第 2 世代マルチ AZ）、HA ペア 1 組、SSD 1,024 GiB、スループット容量 384 MBps。preferred が `apne1-az4`、standby が `apne1-az1` | 第 2 世代のマルチ AZ とシングル AZ を、どちらも SSD 1,024 GiB、スループット容量 384 MBps で作成 |
| ONTAP のバージョン | 記録していません | 9.19.1P4D1 |
| 負荷 | 4 KiB の同期書き込みを 3,000 回、キュー深度 1。ブロックはデバイスへ直接 | `dd` の同期書き込み（キュー深度 1）と、`fio` の 4 KiB ランダム書き込み（`direct=1`、キュー深度 1・4・16・32） |

2026-12-01 の測定の詳細です。

| 項目 | 値 |
|---|---|
| 2 つの EBS ボリュームの大きさが違う理由 | 同じインスタンスに接続した 2 つのボリュームを、OS から見たサイズで見分けるため。性能は、どちらも 3,000 IOPS、125 MiB/s の指定値 |
| FSx for ONTAP の iSCSI | 20 GiB のボリューム（階層化なし、重複排除と圧縮なし）に、10 GiB の LUN。SVM の iSCSI エンドポイント 2 つへログインし、`dm-multipath` で 2 経路にした（優先される経路が 1、待機の経路が 1）。`/etc/multipath.conf` は空のファイルで、ONTAP の既定値を使用 |
| FSx for ONTAP の NFS | 20 GiB の別のボリューム（階層化ポリシー `AUTO`、冷却期間 2 日、重複排除と圧縮なし）を、NFSv4.1 でマウント。先に 16 MiB を書いたファイルへ上書き |
| 繰り返し | 3 ラウンド。各ラウンドで 4 つの書き込み先を同じ順に測定 |

### 4 KiB の同期書き込みの時間

表の値は、`dd` の所要時間を 3,000 で割った、1 回の書き込みにかかった時間です。

| 書き込み先 | ラウンド 1 | ラウンド 2 | ラウンド 3 | 3 ラウンドの平均 |
|---|---|---|---|---|
| EBS のシングル AZ `gp3` | 0.914 ms | 0.904 ms | 0.901 ms | 0.906 ms |
| EBS のマルチ AZ `gp3` | 2.698 ms | 2.543 ms | 2.546 ms | 2.596 ms |
| FSx for ONTAP マルチ AZ（iSCSI、マルチパス 2 経路） | 1.852 ms | 1.854 ms | 1.845 ms | 1.850 ms |
| FSx for ONTAP マルチ AZ（NFSv4.1） | 1.866 ms | 1.862 ms | 1.846 ms | 1.858 ms |

- EBS のマルチ AZ ボリュームは、同じ `gp3` のシングル AZ より、1 回の同期書き込みが約 1.7 ms 長くなりました。EBS のドキュメントは、マルチ AZ の書き込み時間を、シングル AZ の書き込み時間、AZ 間の往復時間、少しの複製の処理の合計として説明しています
- FSx for ONTAP では、iSCSI と NFS の差が 0.01 ms 未満でした。この条件では、プロトコルの違いは書き込みの時間にほとんど表れていません
- 同じ構成の別のファイルシステムでは、NFS が 1.971〜1.984 ms でした。ファイルシステムを作り直すと、0.1 ms 程度は変わりえます
- EBS の 2 構成だけを、マルチ AZ ボリュームへ 4 分間書き込んでから測り、測定中は 5 秒ごとに複製の状態を取得しました。測定区間の 6 回の取得は、すべて `in-sync` と `ready` でした。値は、シングル AZ が 0.891〜0.895 ms、マルチ AZ が 2.523〜2.528 ms で、上の表と一致します
- FSx for ONTAP のシングル AZ は、`dd` の同期書き込み 3,000 回で、NFS が 0.31 ms、iSCSI が 0.385〜0.392 ms でした。同じ条件のマルチ AZ は、NFS が 1.867 ms、iSCSI が 1.854〜1.868 ms です。マルチ AZ との差は約 1.5 ms で、EBS のマルチ AZ が足す約 1.5〜1.7 ms と同じ大きさです。AZ 間の同期複製が時間を足す点は、どちらのサービスでも同じです

### キュー深度ごとの IOPS

4 KiB のランダム書き込みを `fio` で測りました。値は 1 秒あたりの書き込み回数（IOPS）で、キュー深度 1 の列には 1 回あたりの平均の時間を併記します。

| 書き込み先 | キュー深度 1 | 4 | 16 | 32 |
|---|---|---|---|---|
| EBS のシングル AZ `gp3` | 1,099（0.898 ms） | 3,149 | 3,054 | 3,059 |
| EBS のマルチ AZ `gp3` | 382（2.588 ms） | 1,572 | 3,149 | 3,052 |
| FSx for ONTAP マルチ AZ の NFS | 538（1.828 ms） | 2,041 | 8,135 | 15,592 |
| FSx for ONTAP マルチ AZ の iSCSI | 491（1.980 ms） | 2,128 | 8,362 | 14,552 |
| FSx for ONTAP シングル AZ の NFS | 3,106（0.301 ms） | 10,493 | 21,019 | 31,726 |
| FSx for ONTAP シングル AZ の iSCSI | 2,186（0.432 ms） | 8,366 | 25,312 | 27,650 |

- EBS の 2 つのボリュームは、3,000 IOPS を指定して作ったので、キュー深度 16 以上で約 3,050〜3,150 になります。この頭打ちは指定値によるもので、ボリュームタイプの上限ではありません。マルチ AZ のボリュームは、キュー深度 1 ではシングル AZ の約 35% で、キュー深度 16 で指定値に届きました
- FSx for ONTAP は、ファイルシステムのスループット容量の範囲で IOPS が伸び、キュー深度 32 のマルチ AZ の NFS で約 15,600 でした。同じ指定の EBS とは、この条件の比較で、価格が違います
- キュー深度 1 のランダム読み取りは、EBS `gp3` が約 1,670 IOPS（0.59 ms）、FSx for ONTAP が 3,155〜4,950 IOPS（0.18〜0.30 ms）でした。FSx for ONTAP のほうが短い理由は、ファイルサーバーのキャッシュを経由するためと考えています。キャッシュの影響は切り分けていません

### io2、Adaptive Volumes、AZ 間の往復時間

`dd` の同期書き込み（キュー深度 1）です。

| ボリューム | 1 回の書き込みの時間 |
|---|---|
| `gp3` のシングル AZ | 約 0.90 ms |
| `gp3` のマルチ AZ（standby が `apne1-az1`） | 2.54 ms |
| `gp3` のマルチ AZ（standby が `apne1-az2`） | 2.42 ms |
| `io2` のシングル AZ | 0.34 ms |
| `io2` のマルチ AZ | 2.03 ms |
| `gp3a` | 0.90 ms |
| `io2a` | 0.35 ms |

`ping` の往復時間は、`apne1-az4` から `apne1-az1` が平均 1.77 ms、`apne1-az2` が平均 1.36 ms でした。マルチ AZ が足す時間は、この往復時間と、EBS のドキュメントが示す式（シングル AZ の時間に、AZ 間の往復時間と少しの複製の処理を足す）に合います。`io2` でも、マルチ AZ は約 1.7 ms を足しました。

### フェイルオーバー中の書き込み停止

| 構成 | 起こした操作 | 結果 |
|---|---|---|
| EBS のマルチ AZ | active 側のインスタンス A が書き込みを続け、standby 側の AZ のインスタンス B が同じボリュームを読み続けた状態で、`FailoverVolumes` を呼んだ | A の最後の書き込みの成功から B の最初の読み取りの成功まで 1.8 秒。呼び出しの開始からでは 2.8 秒。A は、その後ずっと `errno=121` を返した。時刻は各インスタンスの時計の値 |
| FSx for ONTAP マルチ AZ | スループット容量を 384 MBps から 768 MBps へ変更した。AWS のドキュメントは、この変更で HA ペアがフェイルオーバーとフェイルバックを行うと説明している | 完了まで約 23 分。この間、NFS、iSCSI、NVMe/TCP の 3 つのクライアントが書き込みを続けた。エラーで返った書き込みは NVMe/TCP の 7 回で、NFS と iSCSI は 0 回。最長の停止は NFS が 45.9 秒、iSCSI が 10.1 秒、NVMe/TCP が 10.1 秒。そのほかの停止は、NFS が約 4 秒、iSCSI と NVMe/TCP が 0.4〜0.9 秒 |

- EBS では、B のインスタンスを利用者があらかじめ用意します
- FSx for ONTAP の測定は、ノードや AZ の障害ではなく、スループット容量の変更に伴うフェイルオーバーとフェイルバックです。AZ 障害そのものは、検証用の環境で起こせないので測っていません
- AWS ドキュメントの「通常 60 秒未満」と、この測定の最大 45.9 秒は、矛盾しません
- ONTAP の REST API からテイクオーバーを起動する経路（`/private/cli/storage/failover/takeover`）は、`fsxadmin` では使えませんでした（404）

### NVMe/TCP

マルチ AZ もシングル AZ も、`dd` と `fio` のどちらでも、1 回の I/O に約 20〜30 ms かかりました。マルチ AZ のランダム書き込みは、キュー深度 1 で 33 IOPS（29.9 ms）、キュー深度 32 で 1,595 IOPS（20 ms）です。クライアントの条件を変えて確かめました。

| 変えた条件 | 結果 |
|---|---|
| 2 つの経路、ラウンドロビン、キュー深度ベースの経路選択、1 経路だけ | 書き込み約 20 ms（1 経路だけは約 30 ms） |
| I/O キューの数を 1、TCP の autocorking を無効、quickack、アイドル後のスロースタートを無効 | 変化なし |
| Amazon Linux 2023 のカーネル 6.1、6.12、6.18 | どれも書き込み約 20 ms、読み取り約 10 ms |
| 8 ジョブを並べる | 400 IOPS、約 20 ms |

`ss` の TCP の往復時間は 25.8 ms、LIF への `ping` は 0.287 ms でした。クライアント側の条件で変わらないので、時間はサーバー側の応答にかかっていると考えています。原因は切り分けていません。この値は、ONTAP 9.19.1P4D1 とこの環境での測定値で、NVMe/TCP 一般の性能ではありません。

### EBS のマルチ AZ ボリュームで確認した動作

2026-12-01、10 GiB の `gp3`、active が `apne1-az4`、standby が `apne1-az1` です。

| 確認した動作 | 結果 |
|---|---|
| 作成から `available` まで | 8.5 秒 |
| 複製の状態（インスタンスに接続せず、書き込みもしない間） | 150 秒見ていた間、`ReplicationDataState` と `FailoverReadiness` が `insufficient-data` のままだった |
| 複製の状態（インスタンスへ接続して書き込みを始めたあと） | 書き込みの開始から 93.7 秒で、`in-sync` と `ready` になった |
| `FailoverVolumes` の条件 | `SourceActiveAvailabilityZone`（現在の active の AZ）の指定が必須。1 ボリュームを対象にし、インスタンスに接続したまま実行した |
| `FailoverVolumes` の所要時間 | 呼び出しから 2.2 秒で、`describe-volumes` が示す active の AZ が入れ替わった。アプリの I/O が再開するまでの時間は、上のフェイルオーバーの表のとおり |
| Multi-Attach の有効化 | EC2 の API が拒否した（`InvalidParameterCombination`） |
| `CopyVolumes` | EC2 の API が拒否した（`UnsupportedOperation`） |
| シングル AZ のボリュームのその場での変換 | EC2 の API が拒否した（`InvalidParameterValue`） |
| `gp3a` との組み合わせ | 作成を EC2 の API が拒否した（`UnknownVolumeType`）。`gp3a` のシングル AZ での作成は成功した |

---

## 測定の範囲

- クライアントは 1 台、AZ の組み合わせは 2 つ（`apne1-az4` から `apne1-az1`、`apne1-az2`）です。AZ の組み合わせで、AZ 間の往復時間は変わります。別の検証（[東京で 3 通りの AZ の組を測った記事](https://dev.classmethod.jp/articles/ebs-multi-az-volumes-az-pair-latency/)）では、`apne1-az1` と `apne1-az2` の間の往復時間が平均 0.55 ms で、ほかの 2 組（約 1.5 ms）より短く、`gp3` のマルチ AZ が足す時間も約 0.65 ms と、ほかの組（約 1.4〜1.5 ms）より短い結果でした
- 2026-12-01 の測定と 2026-12-04 の測定は、別のファイルシステムです。同じ構成でも、ファイルシステムを作り直すと 0.1 ms 程度は変わりえます
- EBS のキュー深度の結果は、3,000 IOPS を指定したボリュームの値です
- FSx for ONTAP のフェイルオーバーは、スループット容量の変更に伴うものです。ノードの障害と AZ 障害は再現していません
- NVMe/TCP は、ONTAP 9.19.1P4D1 と Amazon Linux 2023 の組み合わせです。AWS のドキュメントが対象に挙げる RHEL 9.3 では測っていません
- 2026-12-01 の測定の ONTAP バージョンは記録していません
- スポットインスタンスと Auto Scaling グループのオンデマンドのインスタンスは、NFSv4 のマウントを確かめました。スポットとオンデマンドを混ぜた Auto Scaling グループは、確かめていません
- `AUTO` ポリシーの階層化は、移行の完了を待っていません

---

## FSx for ONTAP で加わる選択肢

EBS は、1 台のインスタンスにつなぐブロックデバイスです。FSx for ONTAP をブロック（iSCSI、NVMe/TCP）で使う場合も、同じ形になります。LUN の中身は、S3 API で読まれることはありません。LUN を置いたボリュームにも階層化ポリシーは設定できます。NetApp の技術文書 TR-4695 は、ONTAP 一般について、SAN では容量層に 2 分到達できないとホストに読み取りエラーが返ると書いています。FSx for ONTAP では、容量プールへの経路を利用者が止められないので、この条件は再現できません。

FSx for ONTAP を NFS（または SMB）で使う場合は、次の 2 つが加わります。

| 選択肢 | 何が変わるか | 東京で確認したこと | 向かない場合 |
|---|---|---|---|
| 容量プールへの階層化 | ボリュームの階層化ポリシーに従い、データが SSD から容量プールへ移る。`AUTO` なら、冷却期間を過ぎた読まれないデータが移る。マルチ AZ の単価は、SSD $0.300 / GB-月に対し、容量プール $0.0476 / GB-月 | 2026-12-04 に、階層化ポリシー `ALL` のボリュームを NFS と LUN で 1 つずつ作り、乱数の 1 GiB を書いた。書き込みの直後の取得で、容量プールの使用量は NFS が 0.94 GB、LUN が 1.07 GB で、しばらくすると両方とも 1 GiB の全量になった。読み戻した SHA-256 は、書いた元のファイルと一致した。`AUTO` の移行は、冷却期間 2 日の満了から 24〜48 時間とドキュメントにある | 同じデータを繰り返し読む場合。容量プールから読むと、1,000 件あたり $0.00037 のリクエスト料金がかかり、SSD より遅くなることがある。階層化しても、SSD の確保容量を小さくしない限り、SSD の料金は下がらない |
| S3 Access Points | 同じボリュームのファイルを、S3 API（`GetObject`、`PutObject`、`ListObjectsV2` など）で読み書きできる。データはボリュームに置いたままで、NFS と同時に使える | NFS で書いた 26 バイトのファイルを S3 Access Points で読み、SHA-256 が NFS 側と一致した。S3 API で書いたオブジェクトが、NFS で同じ内容のファイルとして見えた（所有者は root、グループは daemon）。S3 Access Points の作成から `AVAILABLE` まで 31.2 秒 | S3 の全機能を使う場合。Versioning、Lifecycle、Object Lock、Event Notifications などは使えない |

データをファイルとして置けるなら、階層化と S3 Access Points の要否で、EBS のマルチ AZ ボリュームと FSx for ONTAP のどちらを選ぶかが変わりえます。1 台のホストが使うデータでも、NFS にすると、読まれないデータの保管料金を下げる経路と、S3 API で読む分析やサーバーレスの処理の経路が加わります。データベースのようにブロックデバイスを前提にするアプリケーションでは、S3 Access Points は使えません。階層化は使えますが、上の読み取りエラーの条件を先に確かめます。

---

## 月額の算術

東京リージョンの公開単価で、1 台のホストが 1,024 GiB を使う場合のストレージ部分を計算しました。

- EBS の単価は、2026-11-01 有効のものを、2026-12-01 に AWS Price List API で取得しました。AWS の料金表の GB は 1024³ バイトで、容量の GiB にそのまま掛けています
- FSx for ONTAP の単価も、2026-11-01 有効のものを、2026-12-01 に AWS Price List API で取得しました
- `gp3` に含まれる 3,000 IOPS と 125 MiB/s の範囲に収まるため、追加の料金はかかりません

| 構成 | 計算 | 月額 |
|---|---|---|
| EBS のシングル AZ `gp3` | 1,024 × $0.096 | $98.30 |
| EBS のマルチ AZ `gp3` | 1,024 × $0.192 | $196.61 |
| FSx for ONTAP マルチ AZ 第 2 世代の最小構成 | SSD 1,024 × $0.300 + スループット容量 384 × $3.148 | $1,516.03 |

- この表は公開単価を使った算術で、実際の請求額ではありません
- FSx for ONTAP のスループット容量 384 MBps と EBS の 125 MiB/s は、単位が異なり、性能の水準も違います。月額の差は、同じ性能に対する差ではありません
- FSx for ONTAP は、GB 単価が EBS より高く、スループット容量が別に加わります。同じデータを複数のコピーで持つ場合、階層化する場合、重複排除と圧縮を使う場合は、総額が入れ替わることがあります。このノートでは、その条件を試算していません。EBS が安くなくなる境目は、[EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)にまとめています

---

## 選び方

| 要件 | 選ぶもの | 理由 |
|---|---|---|
| 1 台のホストの起動ディスクを、AZ 障害に備えたい | EBS のマルチ AZ ボリューム | FSx for ONTAP は起動ディスクにできません |
| 1 台のホストのデータ領域を、AZ 障害に備えたい。切り替えを、人が実行するか、自分で組んだ自動化で実行してよい | EBS のマルチ AZ ボリューム | 1 GiB から作れ、操作が EC2 の API だけで済みます |
| 1 台のホストのデータ領域を、AZ 障害に備えたい。切り替えの検知と実行を、自分で組まずにサービス側へ任せたい | FSx for ONTAP マルチ AZ | EBS のマルチ AZ ボリュームでは、障害の検知、`FailoverVolumes` の呼び出し、standby 側の AZ のインスタンスの用意を、自分で実装し運用する必要があります。FSx for ONTAP の自動フェイルオーバーは、通常 60 秒未満と AWS ドキュメントにあります。スループット容量の変更に伴う切り替えの間、iSCSI の書き込みは 0 回の失敗で、最長 10.1 秒止まりました |
| 複数のホストが同じデータを同時に使い、AZ をまたぐ | FSx for ONTAP マルチ AZ | EBS のマルチ AZ ボリュームは、Multi-Attach に対応していません |
| 同じデータを NFS、SMB、S3 Access Points でも出す | FSx for ONTAP（NFS または SMB） | EBS はブロックだけです。LUN の中身は S3 API に出ません |
| 読まれないデータの保管料金を下げたい | FSx for ONTAP（NFS または SMB）と容量プールへの階層化 | マルチ AZ の容量プールは $0.0476 / GB-月です。SSD の確保容量を小さくする前提です |
| Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使う | FSx for ONTAP | EBS の Snapshot はボリューム単位の EC2 の機能です。EBS には Volume Clones（ボリュームの即時の複製）があり、東京で作った複製は 3.9 秒でした。SnapMirror のように、ボリュームを別のファイルシステムへ継続して複製する機能は、読んだページでは見つけていません |
| Auto Scaling グループやスポットインスタンスから、AZ 障害に備えたストレージを使う | FSx for ONTAP（NFS または SMB でマウント） | EBS のマルチ AZ ボリュームは、Auto Scaling グループにもスポットインスタンスにも対応していません。FSx for ONTAP の NFS は、スポットインスタンス（1 回限りの要求）と、Auto Scaling グループのオンデマンドのインスタンスの両方から、NFSv4 でマウントし、書いたファイルを読み戻せました |
| 1 台用で、容量が小さく、費用を最小にしたい | EBS | 1,024 GiB で比べると、FSx for ONTAP マルチ AZ 第 2 世代の最小構成（月額約 $1,516）は、EBS のマルチ AZ `gp3`（約 $197）の約 7.7 倍です。差額は容量で変わります。マルチ AZ が要らないなら、使った容量に課金される `gp3a` も選択肢になります（[EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md)） |

1 台のホストでブロックだけを使う場合に、判断が分かれるのは、切り替えを自動にしたいかどうかです。EBS のマルチ AZ ボリュームでは、AZ 間の複製を AWS が管理します。ただし、切り替えの判断と実行は、利用者が行います。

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
7. `aws ec2 failover-volumes` に、現在の active の AZ を指定して、マルチ AZ ボリュームを切り替えます
8. `aws ec2 describe-volumes` で、active の AZ が入れ替わるまでの時間を測ります
9. 検証後に、ボリュームとインスタンスを削除します

手順 4 から 6 の書き込みと複製の状態の記録は、[`examples/ebs-multi-az/`](../../../../../examples/ebs-multi-az/README.md) のスクリプトにあります。FSx for ONTAP の iSCSI の側は、LUN、igroup、LUN マップを ONTAP REST API で作り、ホストから iSCSI でログインして、`dm-multipath` で経路をまとめます。LUN の作成とマルチパスの接続を行うスクリプトは、[`examples/block-storage/`](../../../../../examples/block-storage/README.md) にあります。マルチパスのデバイス（`/dev/mapper/<WWID>`）に、手順 6 と同じ `dd` を実行します。NFS の側は、ボリュームを NFS でマウントし、ファイルに対して同じ `dd` を実行します。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| EBS のマルチ AZ ボリュームがあれば、FSx for ONTAP マルチ AZ は不要 | 接続するホストが 1 台でブロックだけなら、そのとおりです。複数ホストの共有、自動の切り替え、ファイルの同時提供が要るなら、FSx for ONTAP を選びます |
| EBS のマルチ AZ ボリュームは AZ 障害で自動で切り替わる | 自動では切り替わりません。`FailoverVolumes` を呼ぶのは利用者です |
| EBS のマルチ AZ ボリュームはシングル AZ と同じ速さで書ける | 東京の同一条件で、1 回の同期書き込みが約 0.91 ms から約 2.60 ms に増えました |
| FSx for ONTAP マルチ AZ は EBS のマルチ AZ ボリュームより書き込みが遅い | この測定（NFS、キュー深度 1）では、約 1.86 ms と、EBS のマルチ AZ の約 2.60 ms より短い結果でした。プロトコルが違うので、一般化はできません |
| 使った容量に課金される `gp3a` は、マルチ AZ にも使える | 作成を拒否されました |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| マルチ AZ ボリュームの提供開始、`gp3` と `io2`、RPO 0 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-multi-az-volumes/) |
| 動作、手動のフェイルオーバー、非対応の機能、Snapshot の扱い、書き込み時間の説明 | [EBS ユーザーガイド](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) |
| マルチ AZ ボリュームの料金の考え方、GB の定義 | [Amazon EBS の料金](https://aws.amazon.com/ebs/pricing/) |
| FSx for ONTAP の HA ペア、AZ 間の同期複製、自動フェイルオーバー、NFS と SMB での IP の維持、iSCSI のマルチパス | [FSx for ONTAP の可用性と耐久性](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| 階層化ポリシー、冷却期間、容量プールへ移る時期 | [FSx for ONTAP のボリュームの容量](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) |
| S3 Access Points の S3 API と NFS の併用 | [S3 Access Points でデータにアクセスする](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/accessing-data-via-s3-access-points.html) |
| S3 Access Points で使えない S3 の機能 | [S3 Access Points の制約](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-point-for-fsxn-restrictions-limitations-naming-rules.html) |
| FSx for ONTAP 第 2 世代の最小 SSD とスループット容量 | [FSx for ONTAP のクォータ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| `gp3a` / `io2a` | [AWS: Amazon EBS announces Adaptive Volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-adaptive-volumes/) |
| Volume Clones | [AWS: Amazon EBS now supports Volume Clones](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-ebs-volume-clones-instant-volume-copies/) |
| 全ボリュームタイプでの TRIM | [AWS: Amazon EBS adds TRIM support for all volume types](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-trim-command-all-volume-types/) |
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
