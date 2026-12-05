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

## 結論

**接続するホストが 1 台で、ブロックだけを AZ 障害に備えて持ちたいなら、Amazon EBS のマルチ AZ ボリューム（2026-11 に提供開始）が素直です。** 起動ディスクにも使え、1 GiB から作れます。東京リージョンの gp3 で 1,024 GiB なら月額約 $196.61（ストレージのみ）で、FSx for ONTAP マルチ AZ 第 2 世代の最小構成（月額約 $1,516.03）の約 13% です。

**FSx for ONTAP マルチ AZ が必要になるのは、次の 4 つのどれかに当てはまるときです。**

1. 同じデータを複数のホストが同時に使う（EBS のマルチ AZ ボリュームは Multi-Attach に対応していません）
2. AZ 障害で、人が操作せずに切り替わってほしい（EBS は `FailoverVolumes` を呼ぶ手動操作で、自動では切り替わりません）
3. 同じデータを NFS・SMB・S3 Access Points でも出す
4. Snapshot・FlexClone・SnapMirror を、ストレージ側の機能として使う

**FSx for ONTAP にも制約があります。** 第 2 世代 マルチ AZ の最小構成は月額約 $1,516.03 から、起動ディスクにはできず、ブロックで使うときはクライアント側のマルチパスを自分で構成します。

**4 KiB の同期書き込みの時間では、EBS のマルチ AZ ボリュームと FSx for ONTAP マルチ AZ のどちらを選ぶかは決まりません。** 東京の同一クライアントで、キュー深度 1 で測った 3 ラウンドの平均は、次のとおりです。

| 書き込み先 | 1 回の書き込みの時間 |
|---|---|
| EBS シングル AZ `gp3` | 約 0.91 ms |
| EBS マルチ AZ `gp3` | 約 2.60 ms |
| FSx for ONTAP マルチ AZ の iSCSI（マルチパス 2 経路） | 約 1.85 ms |
| FSx for ONTAP マルチ AZ の NFS | 約 1.86 ms |

マルチ AZ どうしの差は約 0.75 ms です。どちらもシングル AZ の EBS よりは長くなります。FSx for ONTAP のシングル AZ（第 2 世代、2026-12-04 に測定）は、NFS が約 0.31 ms、iSCSI が約 0.39 ms でした。マルチ AZ との差は約 1.5 ms で、EBS のマルチ AZ が足す約 1.5〜1.7 ms と同じ大きさです。AZ 間の複製が時間を足す点は、どちらのサービスでも同じです。キュー深度を 32 まで上げると、EBS は IOPS が約 3,000 で頭打ちになり、FSx for ONTAP マルチ AZ は約 15,000 まで伸びました。選び方を分けるのは、共有するホストの数、切り替えを誰が行うか、最小構成の月額、プロトコル、必要な IOPS です。測定の条件は[測定の範囲と条件](#測定の範囲と条件)に書きます。

**FSx for ONTAP では、EBS にない 2 つの選択肢があります。** 読まれないデータを SSD より安い容量プールへ移す階層化（ブロックとファイルのどちらのボリュームでも設定できる）と、同じファイルを S3 API で読み書きする S3 Access Points（NFS と SMB のボリュームだけ）です。[FSx for ONTAP で加わる選択肢](#fsx-for-ontap-で加わる選択肢)にまとめます。

> **区分**: 測定値は `verified`（2026-12-01、ap-northeast-1、1 環境・各 3 回）、仕様と単価は AWS 公式ドキュメントと Price List API の記載です。**単価の計算は公開単価を使った算術であって、本番の見積りではありません。**

---

## 用語

| 用語 | 意味 |
|---|---|
| EBS マルチ AZ ボリューム | 作成時に standby の AZ を指定し、書き込みを 2 つの AZ に同期して保存する EBS ボリューム（`gp3` / `io2`）。standby 側では、フェイルオーバーするまで読み書きもマウントもできません |
| `FailoverVolumes` | EBS マルチ AZ ボリュームの active と standby の AZ を入れ替える API。呼ぶのは利用者です |
| FSx for ONTAP マルチ AZ | 1 組の HA ペアのファイルサーバーを 2 つの AZ に置き、書き込みを AZ 間で同期複製するデプロイタイプ |
| スループット容量 | FSx for ONTAP のファイルシステムに指定する処理能力で、MBps 単位。料金の軸です |
| SVM | FSx for ONTAP のファイルシステムの中に作る、NFS や iSCSI の接続先を持つ論理サーバー |
| 同期書き込み | 保存先に記録されてから完了を返す書き込み。測定では `dd` の `oflag=direct,dsync` で 4 KiB ずつ書きました |
| マルチパス | 1 つの LUN に複数のネットワーク経路でつなぎ、障害時に経路を切り替える仕組み。Linux では `dm-multipath` が担います |
| 容量プール | FSx for ONTAP の、SSD より安い容量課金の保管層。ボリュームごとの階層化ポリシーで、読まれないデータが移ります |

---

## 構成の比較

| 観点 | EBS マルチ AZ ボリューム（`gp3` / `io2`） | FSx for ONTAP マルチ AZ |
|---|---|---|
| 提供するもの | ブロックデバイス | NFS・SMB・iSCSI・NVMe/TCP・S3 Access Points |
| 同時に使えるホスト | 1 台（Multi-Attach 非対応） | 複数 |
| AZ 障害時のデータ | 2 つの AZ に同期。**RPO 0** と文書化 | 2 つの AZ のファイルサーバーに同期して複製と文書化。RPO の数値は、確認したページに見つかっていません |
| AZ 障害時の切り替え | **手動**。利用者が障害を検知して `FailoverVolumes` を呼ぶ。呼んだあとのストレージの切り替えは、10 秒未満（99%）を目標に設計 | **自動**。障害の検知から standby の昇格まで、通常 60 秒未満と文書化。NFS と SMB のクライアントは同じ IP のまま継続 |
| 切り替えのあとに利用者がすること | 新しい active 側の AZ で、インスタンスの用意、マウント、アプリの起動、トラフィックの向け直し | iSCSI と NVMe/TCP は、クライアント側のマルチパスが経路を切り替える。NFS と SMB は操作不要 |
| 起動ディスク | **可** | 不可 |
| 最小の構成 | 1 GiB から | SSD 1,024 GiB とスループット容量 384 MBps（第 2 世代） |
| 非対応の機能 | Multi-Attach、Fast Snapshot Restore、ボリュームコピー、TRIM、AWS Fault Injection Service、Auto Scaling グループ、スポットインスタンス | ブロックに固有の制約（HA ペア数の上限など）は[ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md)にあります |
| 既存ボリュームからの変更 | **その場では変換できない。** Snapshot から作り直す | デプロイタイプは作成後に変えられない |
| Snapshot | マルチ AZ の設定は Snapshot と AMI に引き継がれない | 確保済み SSD 容量を消費 |
| 課金 | シングル AZ の 2 倍（`gp3` ストレージ $0.192 / GB-月） | ファイルシステム単位（SSD $0.300 / GB-月 + スループット容量 $3.148 / MBps-月） |

出典はこの節の末尾の[参照した一次情報](#参照した一次情報)にあります。

**リージョンをまたぐ DR は、別の仕組みで組みます。** EBS のマルチ AZ ボリュームは、同じリージョンの 2 つの AZ に複製する機能です。AWS Elastic Disaster Recovery は、2026-11-30 から EBS のマルチ AZ ボリュームに対応し、`FailoverVolumes` のあとも、同じソースサーバーの複製を standby 側のインスタンスから続けます（[AWS DRS のドキュメント](https://docs.aws.amazon.com/drs/latest/userguide/ebs-multi-az.html)。ルートボリュームとエージェントのファイルのボリュームが、standby 側へ接続されている必要があります）。FSx for ONTAP は、SnapMirror で別のリージョンのファイルシステムへ複製します。どちらも、このノートでは測っていない組み合わせです。

---

## 書き込みレイテンシの測定

### 測定環境

| 項目 | 値 |
|---|---|
| リージョン・日付 | ap-northeast-1、2026-12-01 |
| クライアント | EC2 `t3.small` 1 台、Amazon Linux 2023、`apne1-az4`。4 つの書き込み先を同じインスタンスから測定 |
| EBS シングル AZ | `gp3` 13 GiB、3,000 IOPS、125 MiB/s、`apne1-az4` |
| EBS マルチ AZ | `gp3` 12 GiB、3,000 IOPS、125 MiB/s、active `apne1-az4`、standby `apne1-az1`。この実行では、測定中の複製の状態を記録していません（下の 3 回目の実行で確かめました） |
| ボリュームの大きさが違う理由 | 同じインスタンスに接続した 2 つのボリュームを、OS から見たサイズで見分けるため。性能は、どちらも 3,000 IOPS、125 MiB/s の指定値 |
| FSx for ONTAP のファイルシステム | `MULTI_AZ_2`（第 2 世代マルチ AZ）、HA ペア 1 組、SSD 1,024 GiB、スループット容量 384 MBps、preferred `apne1-az4`、standby `apne1-az1`。ONTAP のバージョンは、この実行では記録していません（2026-12-04 の測定は 9.19.1P4D1） |
| FSx for ONTAP の iSCSI | 20 GiB のボリューム（階層化 `NONE`、重複排除と圧縮なし）に 10 GiB の LUN（`os_type` は `linux`）。SVM の iSCSI エンドポイント 2 つへログインし、`dm-multipath` で 2 経路（ALUA の active が 1、enabled が 1）。`/etc/multipath.conf` は空のファイルで、ONTAP の既定値を使用 |
| FSx for ONTAP の NFS | 20 GiB の別ボリューム（階層化 `AUTO`、冷却期間 2 日、重複排除と圧縮なし）を NFSv4.1 でマウント。事前に 16 MiB を書いたファイルへ `conv=notrunc` で上書き |
| 負荷 | 4 KiB の同期書き込みを 3,000 回、1 本ずつ順に（キュー深度 1）。ブロックはデバイスへ直接 |
| 繰り返し | 3 ラウンド。各ラウンドで 4 つの書き込み先を同じ順に測定 |

### 結果

1 回の書き込みにかかった時間です。`dd` の所要時間を 3,000 で割りました。

| 書き込み先 | ラウンド 1 | ラウンド 2 | ラウンド 3 | 3 ラウンドの平均 |
|---|---|---|---|---|
| EBS シングル AZ `gp3` | 0.914 ms | 0.904 ms | 0.901 ms | 0.906 ms |
| EBS マルチ AZ `gp3` | 2.698 ms | 2.543 ms | 2.546 ms | 2.596 ms |
| FSx for ONTAP マルチ AZ（iSCSI、マルチパス 2 経路） | 1.852 ms | 1.854 ms | 1.845 ms | 1.850 ms |
| FSx for ONTAP マルチ AZ（NFSv4.1） | 1.866 ms | 1.862 ms | 1.846 ms | 1.858 ms |

- EBS のマルチ AZ ボリュームは、同じ `gp3` のシングル AZ より、1 回の同期書き込みが約 1.7 ms 長くなりました。EBS のドキュメントは、マルチ AZ の書き込み時間を、シングル AZ の書き込み時間に AZ 間の往復時間と少しの複製の処理を足した値と説明しています。
- FSx for ONTAP では、iSCSI と NFS の差が 0.01 ms 未満でした。この条件では、プロトコルの違いは書き込みの時間にほとんど表れていません。
- 同じ日の別の実行（同じ構成の別のファイルシステム、NFS だけ、3 ラウンド）では、NFS が 1.971〜1.984 ms でした。ファイルシステムを作り直すと、0.1 ms 程度は変わりえます。
- 3 回目の実行（同じ構成の EBS の 2 構成だけ、3 ラウンド）では、測定の前に 4 分間マルチ AZ ボリュームへ書き込み、測定中は 5 秒ごとに複製の状態を取得しました。測定区間の 6 回の取得はすべて `in-sync` / `ready` でした。値は、シングル AZ が 0.891〜0.895 ms、マルチ AZ が 2.523〜2.528 ms で、上の表と一致します。

### 追加の測定（2026-12-04）

2026-12-01 の測定で足りなかった項目を、別の環境で測りました。クライアントは EC2 `t3.medium`（`apne1-az4`、Amazon Linux 2023）、FSx for ONTAP は第 2 世代で、マルチ AZ（`MULTI_AZ_2`）とシングル AZ（`SINGLE_AZ_2`）を同じ大きさ（SSD 1,024 GiB、スループット容量 384 MBps）で 1 つずつ作りました。ONTAP のバージョンは 9.19.1P4D1 です。EBS は `gp3` と `io2` をどちらも 3,000 IOPS で作りました。

**FSx for ONTAP のシングル AZ との比較（4 KiB のランダム書き込み、`fio`、`direct=1`）。** 値は 1 秒あたりの書き込み回数（IOPS）で、キュー深度 1 の行は 1 回あたりの平均の時間を併記します。`dd` の同期書き込み 3,000 回では、シングル AZ が NFS 0.31 ms、iSCSI 0.385〜0.392 ms、マルチ AZ が NFS 1.867 ms、iSCSI 1.854〜1.868 ms でした。

| 書き込み先 | キュー深度 1 | 4 | 16 | 32 |
|---|---|---|---|---|
| EBS シングル AZ `gp3` | 1,099（0.898 ms） | 3,149 | 3,054 | 3,059 |
| EBS マルチ AZ `gp3` | 382（2.588 ms） | 1,572 | 3,149 | 3,052 |
| FSx for ONTAP マルチ AZ の NFS | 538（1.828 ms） | 2,041 | 8,135 | 15,592 |
| FSx for ONTAP マルチ AZ の iSCSI | 491（1.980 ms） | 2,128 | 8,362 | 14,552 |
| FSx for ONTAP シングル AZ の NFS | 3,106（0.301 ms） | 10,493 | 21,019 | 31,726 |
| FSx for ONTAP シングル AZ の iSCSI | 2,186（0.432 ms） | 8,366 | 25,312 | 27,650 |

- EBS の 2 つのボリュームは、3,000 IOPS を指定して作りました。キュー深度 16 以上で約 3,050〜3,150 になるのは、その指定値に達したためで、ボリュームタイプの上限ではありません。マルチ AZ のボリュームは、キュー深度を 1 から 16 まで上げて指定値に届きました。キュー深度 1 では、シングル AZ の約 35% です。
- FSx for ONTAP のマルチ AZ とシングル AZ の差は、キュー深度 1 で約 1.5 ms でした。マルチ AZ の値は、ファイルシステムの IOPS の上限ではなく、AZ 間の往復時間で決まっています。キュー深度を上げると差は縮み、キュー深度 32 の NFS ではマルチ AZ がシングル AZ の約半分でした。
- キュー深度 1 のランダム読み取りは、EBS `gp3` が約 1,670 IOPS（0.59 ms）、FSx for ONTAP が 3,155〜4,950 IOPS（0.18〜0.30 ms）でした。FSx for ONTAP のほうが短いのは、ファイルサーバーのキャッシュを経由するためと考えられます。キャッシュの影響は切り分けていません。

**`io2` と Adaptive Volumes。** 同じクライアントで、`dd` の同期書き込み（キュー深度 1）を測りました。

| ボリューム | 1 回の書き込みの時間 |
|---|---|
| `gp3` シングル AZ | 約 0.90 ms |
| `gp3` マルチ AZ（active `apne1-az4`、standby `apne1-az1`） | 2.54 ms |
| `gp3` マルチ AZ（active `apne1-az4`、standby `apne1-az2`） | 2.42 ms |
| `io2` シングル AZ | 0.34 ms |
| `io2` マルチ AZ | 2.03 ms |
| `gp3a` | 0.90 ms |
| `io2a` | 0.35 ms |

`ping` の往復時間は、`apne1-az4` から `apne1-az1` が最小 1.646 ms・平均 1.766 ms、`apne1-az2` が最小 1.311 ms・平均 1.356 ms でした。マルチ AZ の差（`gp3` で 1.5〜1.7 ms、`io2` で 1.7 ms）は、この往復時間と、EBS のドキュメントが示す式（シングル AZ の時間に AZ 間の往復時間と少しの複製の処理を足す）に合います。standby の AZ の組み合わせで、約 0.1 ms 変わりました。

**フェイルオーバー時の I/O の停止時間。**

- EBS マルチ AZ: active 側のインスタンス A が書き込みを続け、standby 側の AZ のインスタンス B が同じボリュームを読み続けている状態で、`FailoverVolumes` を呼びました。A の最後の成功した書き込みは、呼び出しの終了の 0.057 秒前、B の最初の成功した読み取りは、その 1.8 秒後でした。呼び出しの開始から B の最初の成功した読み取りまでは 2.8 秒です。A は、その後ずっと `errno=121` を返しました（切り替えのあと、元の active 側のインスタンスは使えない）。時刻は各インスタンスの時計の値です。EBS では B 側のインスタンスを、利用者があらかじめ用意しておく必要があります。
- FSx for ONTAP マルチ AZ: ONTAP の REST API からテイクオーバーを起動する経路は、FSx for ONTAP の `fsxadmin` では使えませんでした（`/private/cli/storage/failover/takeover` は 404）。代わりに、スループット容量を 384 MBps から 768 MBps へ変更しました。AWS のドキュメントは、この変更で HA ペアがフェイルオーバーとフェイルバックを行うと説明しています。変更の完了までに約 23 分かかりました。この間、NFS・iSCSI・NVMe/TCP の 3 つのクライアントが同じ時間、書き込みを続けました。書き込みがエラーで返ったのは NVMe/TCP の 7 回だけで、NFS と iSCSI は 0 回でした。最も長く書き込みが止まった時間は、NFS が 45.9 秒、iSCSI が 10.1 秒、NVMe/TCP が 10.1 秒でした（NVMe/TCP は 1 回あたりの時間が約 20〜30 ms と長いため、書き込み回数が少ない）。残りの停止は、NFS が 4.1 秒前後、iSCSI と NVMe/TCP が 0.4〜0.9 秒でした。**このテストは、ONTAP のノードの障害ではなく、スループット容量の変更に伴うフェイルオーバーとフェイルバックです。** AZ 障害のときの停止時間は測っていません。AZ 障害そのものを、検証用の環境で起こせないためです。AWS のドキュメントの「通常 60 秒未満」と、今回の最大 45.9 秒は、矛盾しません。

**NVMe/TCP。** マルチ AZ もシングル AZ も、`dd` と `fio` のどちらでも、1 回の I/O に約 20〜30 ms かかりました（マルチ AZ のランダム書き込み、キュー深度 1 で 33 IOPS・29.9 ms、キュー深度 32 で 1,595 IOPS・20 ms）。クライアントの条件を変えて確かめました。

| 変えた条件 | 結果 |
|---|---|
| 2 つの経路、ラウンドロビン、キュー深度ベースの経路選択、1 経路だけ | 書き込み約 20 ms（1 経路だけは約 30 ms） |
| I/O キューの数を 1、TCP の autocorking を無効、quickack、アイドル後のスロースタートを無効 | 変化なし |
| Amazon Linux 2023 のカーネル 6.1、6.12、6.18 | どれも書き込み約 20 ms、読み取り約 10 ms |
| 8 ジョブを並べる | 400 IOPS、約 20 ms |

`ss` が示す TCP の往復時間は 25.8 ms だったのに対し、LIF への `ping` は 0.287 ms でした。クライアントのカーネルと TCP の設定を変えても変わらないので、時間はサーバー側の応答にかかっていると考えられます。**原因は切り分けていません。** AWS のドキュメントが NVMe/TCP の対象として挙げる RHEL 9.3 は、この環境のサブネットからパッケージのリポジトリへ届かないので、試していません。この結果は、今回の環境と ONTAP 9.19.1P4D1 の条件での測定値で、NVMe/TCP 一般の性能ではありません。

### 測定の範囲と条件

- 測定のクライアントは 1 台、AZ の組み合わせは `apne1-az4` から `apne1-az1` と `apne1-az2` の 2 つです。AZ の組み合わせで AZ 間の往復時間は変わります。別の検証（[東京で 3 通りの AZ の組を測った記事](https://dev.classmethod.jp/articles/ebs-multi-az-volumes-az-pair-latency/)）では、`apne1-az1` と `apne1-az2` の間の往復時間が平均 0.55 ms で、ほかの 2 組（約 1.5 ms）より短く、`gp3` のマルチ AZ が足す時間も約 0.65 ms と、ほかの組（約 1.4〜1.5 ms）より短い結果でした。AZ 名と AZ ID の対応はアカウントごとに違うので、AZ ID で指定し、自分の環境で測ります。
- 2026-12-01 の測定は 1 つのファイルシステム、2026-12-04 の測定は別に作った 2 つのファイルシステムです。同じ構成でも、ファイルシステムを作り直すと 0.1 ms 程度は変わりえます。
- EBS のキュー深度の測定は、3,000 IOPS を指定したボリュームです。結果は、その指定値の範囲での値です。
- FSx for ONTAP のフェイルオーバーは、スループット容量の変更に伴う 2 回のフェイルオーバーとフェイルバックです。ノードの障害と AZ 障害は再現していません。

---

## EBS マルチ AZ ボリュームで確認した動作

東京リージョン、2026-12-01、10 GiB の `gp3`、active `apne1-az4`、standby `apne1-az1` です。

| 確認した動作 | 結果 |
|---|---|
| 作成から `available` まで | 8.5 秒 |
| 複製の状態 | インスタンスに接続せず書き込まない間は、150 秒たっても `ReplicationDataState` と `FailoverReadiness` が `insufficient-data` のまま。インスタンスへ接続して書き込みが始まってから 93.7 秒で `in-sync` / `ready` |
| `FailoverVolumes` | `SourceActiveAvailabilityZone` の指定が必須。呼び出しから 2.2 秒で `describe-volumes` が示す active の AZ が入れ替わった（対象は 1 ボリューム、インスタンスに接続したまま）。アプリの I/O が再開するまでの時間は、2026-12-04 に別のインスタンスで測り、書き込みの最後の成功から standby 側の最初の読み取りの成功まで 1.8 秒でした（[追加の測定](#追加の測定2026-12-04)） |
| Multi-Attach の有効化 | 拒否（`InvalidParameterCombination`） |
| `CopyVolumes` | 拒否（`UnsupportedOperation`） |
| シングル AZ のボリュームのその場での変換 | 拒否（`InvalidParameterValue`） |
| `gp3a` との組み合わせ | 作成を拒否（`UnknownVolumeType`）。`gp3a` のシングル AZ での作成は成功 |

---

## FSx for ONTAP で加わる選択肢

EBS のマルチ AZ ボリュームは、SSD に置いたブロックデバイスです。FSx for ONTAP マルチ AZ には、次の 2 つが加わります。**階層化はブロック（LUN）とファイルのどちらのボリュームにも設定できます。S3 Access Points は、NFS と SMB のボリュームのファイルだけが対象です。** LUN の中身は S3 API に出ません（[LUN の中身はファイルプロトコルに現れない](lun-contents-do-not-reach-file-protocols.md)）。

| 選択肢 | 使えるボリューム | 何が変わるか | 確認したこと | 向かない場合 |
|---|---|---|---|---|
| 容量プールへの階層化 | ブロック（LUN）とファイルの両方。階層化ポリシーはボリューム単位 | 階層化ポリシーに従い、データが SSD から容量プールへ移ります。`AUTO` なら、冷却期間を過ぎた読まれないデータが移ります。東京リージョンのマルチ AZ の単価は、SSD $0.300 / GB-月に対し、容量プール $0.0476 / GB-月です（2026-11-01 有効、Price List API、2026-12-01 取得） | 2026-12-04 に、階層化ポリシー `ALL` のボリュームを NFS と LUN で 1 つずつ作り、乱数の 1 GiB を書きました。書き込みの直後の取得で、容量プールの使用量は NFS が 0.94 GB、LUN が 1.07 GB で、しばらくすると両方とも 1 GiB の全量になりました。読み戻した SHA-256 は、書いた元のファイルと NFS・LUN の両方で一致しました。`AUTO` の移行（冷却期間 2 日の満了から 24〜48 時間とドキュメントにあります）は待っていません。階層化した LUN の読み取りエラー（右の TR-4695 の記述）は、FSx for ONTAP では容量プールへの経路を利用者が止められず、再現できません | 同じデータを繰り返し読む場合（容量プールの読み取りに 1,000 件あたり $0.00037 のリクエスト料金がかかり、SSD より遅くなりえます）。SSD の確保容量を小さくしない場合（SSD は確保した容量に課金されます）。LUN のデータを階層化する場合は、容量層に 2 分届かないとホストに読み取りエラーが返ると、NetApp の TR-4695 が ONTAP 一般について書いています（[階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)。FSx for ONTAP で同じ条件になるかは、確認する手段がありません） |
| S3 Access Points | NFS と SMB のボリューム | 同じボリュームのファイルを、S3 API（`GetObject`、`PutObject`、`ListObjectsV2` など）で読み書きできます。データはボリュームに置いたままで、NFS と同時に使えます | NFS で書いた 26 バイトのファイルを S3 Access Points で読み、SHA-256 が NFS 側と一致しました。S3 API で書いたオブジェクトが、NFS で同じ内容のファイルとして見えました（所有者は root、グループは daemon）。作成から `AVAILABLE` まで 31.2 秒でした | S3 の全機能を使う場合。Versioning、Lifecycle、Object Lock、Event Notifications などは使えません（[S3 Access Points の前提条件と S3 との差分](../../data-utilization/notes/s3-access-point-constraints.md)） |

**データをファイルとして置けるアプリケーションなら、S3 Access Points の要否で選択が変わりえます。** 1 台のホストが使うデータでも、NFS にすると、S3 API で読む分析やサーバーレスの処理から、同じデータを複製せずに使えます。データベースのようにブロックデバイスを前提にするアプリケーションでは、S3 Access Points は使えません。階層化は使えますが、上の読み取りエラーの条件を先に確かめます。

---

## 月額の算術

東京リージョンの公開単価（EBS と FSx for ONTAP のどちらも 2026-11-01 有効・2026-12-01 に AWS Price List API で取得。FSx for ONTAP の値は [EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)の単価表と同じ）で、**1 台のホストが 1,024 GiB を使う場合のストレージ部分**を計算します。IOPS とスループットは、`gp3` に含まれる 3,000 IOPS と 125 MiB/s の範囲です。

| 構成 | 計算 | 月額 |
|---|---|---|
| EBS シングル AZ `gp3` | 1,024 × $0.096 | $98.30 |
| EBS マルチ AZ `gp3` | 1,024 × $0.192 | **$196.61** |
| FSx for ONTAP マルチ AZ 第 2 世代の最小構成 | SSD 1,024 × $0.300 + スループット容量 384 × $3.148 | **$1,516.03** |

**FSx for ONTAP の SSD は GB 単価でも EBS より高く、スループット容量が別に乗ります。** FSx for ONTAP が総額で入れ替わる条件は、同じデータの複製の数や、階層化・重複排除・圧縮で変わります。条件の式は [EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)にあります。

**使った容量だけに課金される `gp3a` / `io2a`（2026-11）は、シングル AZ の EBS を安くしますが、マルチ AZ には使えません。** 詳しくは [EBS の Adaptive Volumes と TRIM](ebs-adaptive-volumes-and-trim.md) にあります。 東京の `gp3a` は、保存量が 500 GB までは $0.096 / GB-月、超えた分は $0.072 です。`gp3` と違い、3,000 IOPS と 125 MiB/s の無償分は付かず、IOPS とスループットは指定した値に課金されます。

---

## 選び方

| 要件 | 選ぶもの | 理由 |
|---|---|---|
| 1 台のホストの起動ディスクを AZ 障害に備えたい | EBS マルチ AZ ボリューム | FSx for ONTAP は起動ディスクにできません |
| 1 台のホストのデータ領域を AZ 障害に備えたい。切り替えを、人が実行するか、自分で組んだ自動化で実行してよい | EBS マルチ AZ ボリューム | 1 GiB から作れ、操作が EC2 の API だけで済みます |
| 1 台のホストのデータ領域を AZ 障害に備えたい。切り替えの検知と実行を、自分で組まずにサービス側へ任せたい | FSx for ONTAP マルチ AZ | EBS では、障害の検知、`FailoverVolumes` の呼び出し、スタンバイ AZ のインスタンスの用意を、自分で実装し運用する必要があります。FSx for ONTAP では、スループット容量の変更に伴うフェイルオーバーとフェイルバックの間、iSCSI の書き込みは 0 回の失敗で、最長 10.1 秒止まりました（[追加の測定](#追加の測定2026-12-04)）。EBS は、切り替えの呼び出しから 2.8 秒で standby 側が読めましたが、検知と呼び出しは利用者の仕事です |
| 複数のホストが同じデータを同時に使い、AZ をまたぐ | FSx for ONTAP マルチ AZ | EBS のマルチ AZ ボリュームは Multi-Attach に対応していません |
| 同じデータを NFS または SMB でも出す | FSx for ONTAP | EBS はブロックだけです |
| 同じデータを S3 Access Points でも出す | FSx for ONTAP（NFS または SMB） | EBS はブロックだけです。LUN の中身は S3 API に出ません |
| 読まれないデータの保管料金を下げたい。データ量が SSD の最小構成（1,024 GiB）より十分に大きい | FSx for ONTAP と容量プールへの階層化 | 容量プールの単価はマルチ AZ で $0.0476 / GB-月です。`ALL` ポリシーで 1 GiB が容量プールへ移り、読み戻した内容が一致したことを確かめました（上の表）。SSD の確保容量を小さくする設定は、利用者が決めます |
| Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使う | FSx for ONTAP | EBS の Snapshot はボリューム単位の EC2 の機能です。EBS には Volume Clones（ボリュームの即時の複製）があり、東京で作った複製は 3.9 秒でした。SnapMirror のように、ボリュームを別のファイルシステムへ継続して複製する機能は、読んだページでは見つけていません |
| Auto Scaling グループやスポットインスタンスから、AZ 障害に備えたストレージを使う | EBS のマルチ AZ ボリュームは使えない。FSx for ONTAP の NFS か SMB が候補 | EBS のマルチ AZ ボリュームは、どちらにも対応していません。FSx for ONTAP の NFS は、2026-12-04 に、スポットインスタンス（1 回限りの要求）と Auto Scaling グループのオンデマンドのインスタンスの両方から、NFSv4 でマウントし、書いたファイルを読み戻せました。スポットとオンデマンドを混ぜた Auto Scaling グループは試していません |
| 1 台用で、容量が小さく、費用を最小にしたい | EBS | 1,024 GiB で比べると、FSx for ONTAP マルチ AZ 第 2 世代の最小構成（月額約 $1,516）は、EBS マルチ AZ gp3（約 $197）の約 7.7 倍です。差額は容量で変わります |

**1 台のホストでブロックだけを使う場合に、判断が分かれるのは、切り替えを自動にしたいかどうかです。** EBS のマルチ AZ ボリュームでは AZ 間の複製を AWS が管理しますが、切り替えの判断と実行は利用者が行います。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws ec2 describe-availability-zones` で、使う AZ の ID（`apne1-az4` など）を調べる | AZ 名と AZ ID の対応はアカウントごとに違います |
| 2 | `create-volume` に `--availability-zone-id` と `--multi-availability-zone-configuration 'ConfigurationType=multi-az-1,StandbyAvailabilityZones=[{AvailabilityZoneId=<standby の AZ ID>}]'` を指定する | マルチ AZ ボリュームが作れること |
| 3 | 同じ型のシングル AZ ボリュームを作り、2 つのボリュームを active の AZ のインスタンスへ接続する | 比べる対象 |
| 4 | マルチ AZ ボリュームへ数分間書き込む（例: `dd if=/dev/zero of=/dev/<デバイス> bs=1M count=2048 oflag=direct` を繰り返す） | 複製の状態が進むこと。書き込まない間は `insufficient-data` のままでした |
| 5 | `describe-volume-status` の `MultiAvailabilityZoneStatusDetails` が `in-sync` / `ready` になるまで待つ | 切り替えが可能になった時刻 |
| 6 | 2 つのボリュームのそれぞれで、`dd if=/dev/zero of=/dev/<デバイス> bs=4k count=3000 oflag=direct,dsync` の所要時間を 3,000 で割る | 1 回の同期書き込みの時間。測定中も `describe-volume-status` を読み、`in-sync` のままか確かめます |
| 7 | `failover-volumes` で、現在の active の AZ を指定して切り替える | `describe-volumes` で AZ が入れ替わるまでの時間 |
| 8 | 検証後に、ボリュームとインスタンスを削除する | 課金の停止 |

**検証用のボリュームでだけ実行してください。** 手順 4 と 6 は、書き込み先のデバイスの内容を上書きします。AWS CLI は、`failover-volumes` を含むバージョンが必要です（2.38.3 には含まれていませんでした）。測定のスクリプトは [`examples/ebs-multi-az/`](../../../../../examples/ebs-multi-az/README.md) にあります。この手順で再現できるのは EBS の 2 構成だけです。FSx for ONTAP は、ボリュームを NFS でマウントし、ファイルに対して同じ `dd` を実行します。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| EBS のマルチ AZ ボリュームがあれば、FSx for ONTAP マルチ AZ は不要 | **接続するホストが 1 台でブロックだけなら、そのとおりです。** 複数ホストの共有、自動の切り替え、ファイルの同時提供が要るなら、FSx for ONTAP のほうです |
| EBS のマルチ AZ ボリュームは AZ 障害で自動で切り替わる | **自動では切り替わりません。** `FailoverVolumes` を呼ぶのは利用者です |
| EBS のマルチ AZ ボリュームはシングル AZ と同じ速さで書ける | 東京の同一条件で、1 回の同期書き込みが約 0.9 ms から約 2.5 ms に増えました |
| FSx for ONTAP マルチ AZ は EBS のマルチ AZ ボリュームより書き込みが遅い | この測定（NFS、キュー深度 1）では、約 2.0 ms と、EBS マルチ AZ の約 2.5 ms より短い結果でした。プロトコルが違うので、一般化はできません |
| 使った容量に課金される `gp3a` は、マルチ AZ にも使える | 作成を拒否されました |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| EBS マルチ AZ ボリュームの提供開始、`gp3` と `io2`、RPO 0 | [AWS: Amazon EBS now supports multi-Availability Zone volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-multi-az-volumes/) |
| 動作、手動のフェイルオーバー、非対応の機能、Snapshot の扱い、リージョンの除外 | [AWS: Amazon EBS Multi-AZ volumes](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) |
| EBS マルチ AZ ボリュームと `gp3a` / `io2a` の料金の考え方 | [AWS: Amazon EBS pricing](https://aws.amazon.com/ebs/pricing/) |
| `gp3a` / `io2a` | [AWS: Amazon EBS announces Adaptive Volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-adaptive-volumes/) |
| Volume Clones | [AWS: Amazon EBS now supports Volume Clones](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-ebs-volume-clones-instant-volume-copies/) |
| 全ボリュームタイプでの TRIM | [AWS: Amazon EBS adds TRIM support for all volume types](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-trim-command-all-volume-types/) |
| FSx for ONTAP の HA ペア、AZ 間の同期複製、自動フェイルオーバー（通常 60 秒未満）、NFS と SMB での IP の維持、iSCSI のマルチパス | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| FSx for ONTAP 第 2 世代の最小 SSD とスループット容量 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| 東京の単価（EBS） | AWS Price List API（`AmazonEC2`、`ap-northeast-1`、有効日 2026-11-01、取得 2026-12-01） |

---

## 関連ドキュメント

- [ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md) — 共有の意味と最小構成の違い
- [共有ブロックが設計を変える条件](when-shared-block-changes-the-design.md) — AZ をまたぐ要件の行
- [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](when-ebs-stops-being-the-cheaper-answer.md) — 単価の内訳と入れ替わる条件
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)
