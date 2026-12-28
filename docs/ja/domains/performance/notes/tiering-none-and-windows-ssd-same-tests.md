---
title: 階層化ポリシー None の FSx for ONTAP は、同じ 21 本のテストで FSx for Windows の SSD より多くの IOPS を出し、書き込みキャッシュの直後の低下は出なかった
lifecycle: [assess, design]
domains: [performance, cost]
evidence: verified
verified_on: 2026-12-26
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---
# 階層化ポリシー None の FSx for ONTAP と FSx for Windows の SSD を、同じテストで比べるとどうなるか？

同じ日、同じ 256 MBps、同じクライアントの組で測ると、階層化ポリシー `None` の FSx for ONTAP は、FSx for Windows の SSD より、ランダム I/O と順次の書き込みで高い値でした。FSx for Windows の SSD は、書き込みキャッシュを通した書き込みの直後に 923 IOPS へ下がり、FSx for ONTAP は 4,345 IOPS でした。

## このノートで学べること

- Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の階層化ポリシー `None`（データを SSD だけに置く設定）と、Amazon FSx for Windows File Server（以下 FSx for Windows）の SSD を、同じ日に同じ 21 本のテストで測った IOPS、MB/s、遅延の中央値
- 階層化ポリシー `All` と FSx for Windows の HDD（[別のノート](tiering-all-and-hdd-compared-with-ssd.md)の値）を並べた 5 列の全値の表
- 書き込みキャッシュを通した書き込みの直後に、I/O が下がる構成と下がらない構成

## このノートが答えないこと

- 階層化ポリシー `Auto` を SMB で 21 本のテストにかけた値（理由: 予算と時間。`Auto` は SSD の使用率が 50% を超えるまでデータを移さず、最小の SSD 1,024 GiB でも約 512 GiB を書いて冷却期間を待つ必要があります。`Auto` の測定済みの挙動は[別のノート](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)にあります）
- FSx for ONTAP が SSD の IOPS（3,072）を超えた分の内訳（理由: 技術的に難しい。fsxadmin からは、ノードのキャッシュの統計が見えません）
- 各条件を 2 回以上繰り返した分散（理由: 時間。各 1 回です）
- FSx for Windows の SSD で、どのテストが低下するかを決める条件（理由: 技術的に難しい。マネージドサービスの内部の動作は見えません）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

### 結論

**階層化ポリシー `None` の FSx for ONTAP は、21 本のうち、FSx for Windows の SSD（同じ日）が測れたテストのほとんどで、より高い IOPS または MB/s でした。** 例外は、書き込みキャッシュありのテストです。順次の書き込み 64 KiB（`sw64k-cached`）は、FSx for Windows の SSD が 8,764 IOPS、階層化ポリシー `None` が 3,510 IOPS でした。`mix70-cached` と `mix30-cached` は、階層化ポリシー `None` で完了した I/O が 0 件でした。

**FSx for Windows の SSD は、同じ順序の 21 本を 2 回測ると、低下するテストが回ごとに違いました。** 12-21 の回は 8 KiB ランダム（キュー深度 1〜32）が約 3,100 IOPS で、12-26 の回は約 920 IOPS でした。FSx for ONTAP は、書き込みキャッシュの直後に、同じ型の低下を出しませんでした（各 1 回）。

**FSx for ONTAP（階層化ポリシー `None`）の値は、条件で大きく変わりました。** このノートの値は、256 MBps、60 秒、1 回の測定です。同じテストを 512 MBps、300 秒、3 回の平均で測った値とは、1 桁違うものがあります（「測定の条件による値の変化」の節）。

> **区分**: `verified` — 検証日 2026-12-26、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3、SSD 1,024 GiB、256 MBps、`v_perf` ボリュームの階層化ポリシーは `none`）と FSx for Windows の `MULTI_AZ_1`（SSD 1,024 GiB、256 MBps）。クライアントは m6in.2xlarge（Windows Server 2025）を 1 サービスにつき 1 台、DiskSpd 2.3.0、SMB 3.1.1。各条件 1 回の実測で、一般的な上限ではありません。

---

### 測定の構成

| 項目 | FSx for ONTAP（階層化ポリシー None） | FSx for Windows（SSD） |
|---|---|---|
| ファイルシステム | 第 1 世代 `MULTI_AZ_1`、SSD 1,024 GiB（3,072 IOPS）、256 MBps | `MULTI_AZ_1`、SSD 1,024 GiB（3,072 IOPS）、256 MBps |
| 階層化の確認 | 測定の前後に ONTAP の REST で `capacity_tier_footprint` を読み、どちらも 0（容量プールにデータなし） | 階層なし |
| 対象ファイル | 20 GiB の 1 ファイルと 1 GiB × 80 | 同じ |
| 21 本のテスト | 60 秒の測定、準備運転 15 秒、各 1 回。12-21 の SSD の測定（A2）と同じ順序 | 同じ |
| 書き込みキャッシュの直後の測定 | 300 秒の測定、準備運転 60 秒、各 1 回 | 同じ |

FSx for ONTAP と FSx for Windows のクライアントは別の EC2 で、同時に実行しました。ファイルシステムは別なので、互いの結果に影響しません。ファイルの作成後、600 秒待ってから測りました。

---

### 21 本のテストの結果

IOPS は読み取りと書き込みの合計で、p50 は遅延の中央値です。「中断」は、DiskSpd が「The test was interrupted before the measurements began」を返し、結果を出さなかったものです。「I/O 0 件」は、測定は完了したが、完了した I/O が 0 件だったものです。理由は確かめていません。

| テスト | FSx for Windows の SSD（12-26） | FSx for Windows の SSD（12-21） | FSx for ONTAP の階層化ポリシー `None` | FSx for ONTAP の階層化ポリシー `All`（12-25） | FSx for Windows の HDD（12-25） |
|---|---|---|---|---|---|
| rw4k | 3,112 IOPS、p50 2.6 ms | 3,111 IOPS、p50 2.6 ms | 16,394 IOPS、p50 1.9 ms | 16,275 IOPS、p50 1.8 ms | 163 IOPS、p50 2.8 ms |
| rw4k-cached | 1,018 IOPS、p50 0.3 ms | 3,503 IOPS、p50 0.3 ms | 16,384 IOPS、p50 1.9 ms | 15,740 IOPS、p50 1.8 ms | I/O 0 件 |
| rr8k | 2,157 IOPS、p50 14.8 ms | 1,441 IOPS、p50 22.2 ms | 3,491 IOPS、p50 9.1 ms | 20 IOPS、p50 1,693 ms | 中断 |
| sw64k | 347 IOPS（22 MB/s）、p50 23.0 ms | 2,517 IOPS（157 MB/s）、p50 3.2 ms | 3,498 IOPS（219 MB/s）、p50 2.2 ms | 2,866 IOPS（179 MB/s）、p50 2.2 ms | 中断 |
| sw64k-cached | 8,764 IOPS（548 MB/s）、p50 0.4 ms | 8,740 IOPS（546 MB/s）、p50 0.5 ms | 3,510 IOPS（219 MB/s）、p50 2.2 ms | 2,900 IOPS（181 MB/s）、p50 2.2 ms | I/O 0 件 |
| mix70 | 963 IOPS、p50 34.4 ms | 952 IOPS、p50 34.5 ms | 34,185 IOPS、p50 2.0 ms | 2,735 IOPS、p50 2.3 ms | 中断 |
| mix70-cached | 10,080 IOPS、p50 0.2 ms | 4,697 IOPS、p50 0.7 ms | I/O 0 件 | 1,284 IOPS、p50 0.3 ms | 中断 |
| mix30 | 9 IOPS、p50 3,501 ms | 9 IOPS、p50 3,501 ms | 20,636 IOPS、p50 2.0 ms | 3,922 IOPS、p50 25.7 ms | 中断 |
| mix30-cached | 7,397 IOPS、p50 0.2 ms | 3,677 IOPS、p50 0.8 ms | I/O 0 件 | I/O 0 件 | 538 IOPS、p50 124 ms |
| sr1m | 中断 | 9 MB/s、p50 875 ms | 248 MB/s、p50 11.1 ms | 194 MB/s、p50 38.2 ms | 6 MB/s、p50 1,262 ms |
| sw1m | 219 MB/s、p50 36.4 ms | 44 MB/s、p50 137 ms | 482 MB/s、p50 15.0 ms | 263 MB/s、p50 19.4 ms | I/O 0 件 |
| sw1m-cached | 363 MB/s、p50 5.7 ms | 644 MB/s、p50 10.7 ms | 494 MB/s、p50 14.9 ms | 318 MB/s、p50 15.9 ms | 117 MB/s、p50 2.3 ms |
| multi20 | 3,114 IOPS、p50 2.6 ms | 3,071 IOPS、p50 2.6 ms | 23,268 IOPS、p50 2.0 ms | 684 IOPS、p50 30.7 ms | 166 IOPS、p50 112 ms |
| multi40 | 3,111 IOPS、p50 2.7 ms | 3,117 IOPS、p50 2.6 ms | 33,221 IOPS、p50 2.1 ms | 1,763 IOPS、p50 29.0 ms | 165 IOPS、p50 418 ms |
| multi80 | 3,124 IOPS、p50 2.7 ms | 3,122 IOPS、p50 2.6 ms | 46,416 IOPS、p50 2.7 ms | 3,502 IOPS、p50 29.7 ms | 159 IOPS、p50 596 ms |
| logon20 | 3,314 IOPS、p50 2.7 ms | 3,269 IOPS、p50 2.7 ms | 11,461 IOPS、p50 2.1 ms | 6,108 IOPS、p50 23.6 ms | 166 IOPS、p50 7.2 ms |
| logon40 | 3,217 IOPS、p50 2.7 ms | 3,177 IOPS、p50 2.7 ms | 16,459 IOPS、p50 2.2 ms | 8,539 IOPS、p50 25.4 ms | 169 IOPS、p50 238 ms |
| qd1 | 930 IOPS、p50 5.9 ms | 3,147 IOPS、p50 2.6 ms | 3,170 IOPS、p50 1.9 ms | 73 IOPS、p50 78.6 ms | 162 IOPS、p50 5.3 ms |
| qd4 | 916 IOPS、p50 18.5 ms | 3,116 IOPS、p50 2.6 ms | 3,497 IOPS、p50 1.9 ms | 539 IOPS、p50 30.3 ms | 164 IOPS、p50 5.4 ms |
| qd8 | 917 IOPS、p50 35.9 ms | 3,117 IOPS、p50 2.6 ms | 3,793 IOPS、p50 1.9 ms | 1,695 IOPS、p50 26.0 ms | 165 IOPS、p50 88.1 ms |
| qd32 | 919 IOPS、p50 140 ms | 3,116 IOPS、p50 2.8 ms | 4,154 IOPS、p50 1.9 ms | 7,893 IOPS、p50 25.3 ms | 167 IOPS、p50 925 ms |

テスト名は、名前の末尾が `-cached` のものが書き込みキャッシュあり、それ以外が書き込みスルーです。`rw4k` は 4 KiB のランダム書き込み、`rr8k` は 8 KiB のランダム読み取り、`mix70` は 8 KiB で読み取り 70%、`mix30` は読み取り 30%、`sr1m` と `sw1m` は 1 MiB の順次の読み取りと書き込み、`multi` は 1 GiB のファイルへの同時の I/O の本数、`logon` はログオンを模した 20 人または 40 人、`qd` は 8 KiB ランダム（書き込み 30%）のキュー深度です。

---

### ランダム I/O と順次の書き込みの値

**ランダム I/O の 4 種類（`rw4k`、`rr8k`、`mix70`、`mix30`）すべてで、階層化ポリシー `None` は FSx for Windows の SSD（12-26）の IOPS を上回りました。** 図は対数軸です。

![4 種類のランダム I/O の IOPS（対数軸）。階層化ポリシー None は 16,394、3,491、34,185、20,636。FSx for Windows の SSD は 12-26 の測定で 3,112、2,157、963、9。](../../../../_assets/images/charts/chart-tiering-none-random-io.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-none-random-io-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-none-random-io-en.svg)）。

**多数のファイルへの同時の I/O では、階層化ポリシー `None` の IOPS がファイルの数とともに伸び、FSx for Windows の SSD は約 3,100 で止まりました。**

![20、40、80 ファイルへの同時の I/O と、20 人、40 人のログオンの IOPS。階層化ポリシー None は 23,268、33,221、46,416、11,461、16,459。SSD は約 3,100 から 3,300。階層化ポリシー All は 684 から 8,539。HDD は約 165。](../../../../_assets/images/charts/chart-tiering-none-many-files.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-none-many-files-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-none-many-files-en.svg)）。

**順次の書き込みは、階層化ポリシー `None` が 482 MB/s（`sw1m`）と 494 MB/s（`sw1m-cached`）でした。** FSx for Windows の SSD（12-26）は、219 MB/s と 363 MB/s でした。

![1 MiB の順次 I/O の MB/s。階層化ポリシー None は 248、482、494。FSx for Windows の SSD は 12-26 の測定で、読み取りが中断、書き込みが 219、書き込みキャッシュありが 363。](../../../../_assets/images/charts/chart-tiering-none-sequential.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-none-sequential-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-none-sequential-en.svg)）。

**読み方は 3 つです。**

1. 階層化ポリシー `None` の IOPS は、SSD の IOPS（3,072）を超えました。80 個のファイルで 46,416 IOPS、遅延の中央値は 2.7 ms です。超えた分の内訳は確かめていません（理由: 技術的に難しい）
2. 階層化ポリシー `None` の同じ `mix70` は、60 秒のテストで 34,185 IOPS、300 秒のテストで 5,303 IOPS でした。FSx for ONTAP の値は、テストの長さと直前のテストで大きく動きます。理由は確かめていません（理由: 技術的に難しい）
3. 書き込みキャッシュありの 2 本（`mix70-cached`、`mix30-cached`）は、階層化ポリシー `None` で完了した I/O が 0 件でした。階層化ポリシー `All` の `mix30-cached` も同じです。理由は確かめていません（理由: 時間）

---

### FSx for Windows の SSD で出た低下

**12-26 の FSx for Windows の SSD は、8 KiB ランダムのキュー深度 1、4、8、32 の 4 本が 916〜930 IOPS で、遅延の中央値がキュー深度に比例して 5.9 ms から 140 ms に伸びました。** 12-12 の測定と同じ型です。サーバー側の資源には余裕がありました。この 4 本の間の CloudWatch の 1 分ごとの最大値は、`DiskIopsUtilization` が 24〜30%、CPU が 1〜2%、`FileServerDiskThroughputUtilization` が 2〜3% です。

![キュー深度 1、8、32 の IOPS。FSx for Windows の SSD は 12-26 の測定で約 920 で一定、12-21 の測定で約 3,100 で一定。階層化ポリシー None は 3,170、3,793、4,154。階層化ポリシー All は 73、1,695、7,893。HDD は約 165 で一定。](../../../../_assets/images/charts/chart-tiering-none-queue-depth.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-none-queue-depth-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-none-queue-depth-en.svg)）。

- 同じ順序の 21 本を、12-21 と 12-26 の 2 回測ったところ、値が極端に小さかったテストが違いました。12-21 は `mix70`（952 IOPS）、`mix30`（9 IOPS）、`sr1m`（9 MB/s）、`sw1m`（44 MB/s）です。12-26 は `mix70`（963 IOPS）、`mix30`（9 IOPS）、`sw64k`（347 IOPS）、`sr1m`（中断）、`qd1` から `qd32` です。`rw4k-cached` も、12-26 は 1,018 IOPS で、12-21 は 3,503 IOPS でした
- 低下の理由は確かめていません。書き込みキャッシュを通した書き込みの直後に、同じファイルへの書き込みスルーの I/O が約 950 IOPS になる条件は、[別のノート](single-file-io-depends-on-file-count-and-prior-caching.md)にあります
- FSx for ONTAP の階層化ポリシー `None` は、同じ順序の 21 本で、`qd1` から `qd32` が 3,170 から 4,154 IOPS で、低下したテストはありませんでした

---

### 書き込みキャッシュの直後の I/O

[別のノート](single-file-io-depends-on-file-count-and-prior-caching.md)と同じ測定（各 300 秒）を、同じ日の FSx for Windows の SSD と階層化ポリシー `None` で行いました。階層化ポリシー `All` と HDD は、[12-25 の値](tiering-all-and-hdd-compared-with-ssd.md)です。

| 先に実行したテスト | FSx for Windows の SSD（12-26） | FSx for ONTAP の階層化ポリシー `None` | FSx for ONTAP の階層化ポリシー `All` | FSx for Windows の HDD |
|---|---|---|---|---|
| なし | 3,118 IOPS、p50 2.6 ms | 5,303 IOPS、p50 1.9 ms | 1,515 IOPS、p50 26.5 ms | 164 IOPS、p50 5.4 ms |
| 書き込みキャッシュありの書き込み | 923 IOPS、p50 35.7 ms | 4,345 IOPS、p50 1.9 ms | 1,951 IOPS、p50 25.8 ms | 97 IOPS、p50 325 ms |
| 書き込みスルーの書き込み | 3,118 IOPS、p50 2.6 ms | 3,931 IOPS、p50 1.9 ms | 1,952 IOPS、p50 25.1 ms | 166 IOPS、p50 6.4 ms |

![3 つの条件での IOPS。FSx for Windows の SSD は 3,118、923、3,118。階層化ポリシー None は 5,303、4,345、3,931。階層化ポリシー All は 1,515、1,951、1,952。HDD は 164、97、166。](../../../../_assets/images/charts/chart-tiering-none-after-cached-write.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-none-after-cached-write-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-none-after-cached-write-en.svg)）。

- FSx for Windows の SSD は、書き込みキャッシュありの書き込みの直後だけ 923 IOPS（先に何も実行しない場合の 30%）に下がりました。12-21 の測定（別のファイルシステム）では 953 IOPS でした
- FSx for ONTAP の階層化ポリシー `None` は、直後が 4,345 IOPS で、先に何も実行しない場合（5,303 IOPS）の 82% です。書き込みスルーの書き込みの直後は 3,931 IOPS（74%）でした。FSx for Windows の SSD のような約 3 割への低下は出ませんでした。各 1 回なので、この 2 つの差（82% と 74%）の大小は分かりません

---

### 測定の条件による値の変化

同じ FSx for ONTAP（階層化ポリシー `None`）の同じテストを、別の条件で測った値と並べます。512 MBps の値は、[別のノート](single-file-io-depends-on-file-count-and-prior-caching.md)の測定（2026-12-12〜13、各 300 秒、交互の順序で 3 回の平均）です。FSx for Windows の SSD は、80 個のファイルでは両方の条件でほぼ同じ値でした。

| テスト（IOPS） | FSx for ONTAP（`None`）512 MBps、300 秒、3 回の平均 | FSx for ONTAP（`None`）256 MBps、60 秒、1 回（このノート） | FSx for Windows（SSD）512 MBps、300 秒、3 回の平均 | FSx for Windows（SSD）256 MBps、60 秒、1 回（このノート） |
|---|---|---|---|---|
| 1 GiB のファイル 80 個への同時の I/O | 4,636 | 46,416 | 3,093 | 3,124 |
| 1 ファイル、キューの深さ 1 | 4,428 | 3,170 | 927 | 930 |
| 1 ファイル、キューの深さ 32 | 77,912 | 4,154 | 924 | 919 |

違う条件は、スループットキャパシティ、テストの長さ、回数の 3 つで、どれが値を変えたかは分けていません（理由: 予算。1 つずつ変えて測り直すと、環境を数回作り直す費用がかかります）。AWS のユーザーガイドでは、スループットキャパシティが、ネットワークの IOPS の等級、メモリのキャッシュ、NVMe のキャッシュを決めます。東京の第 1 世代 Multi-AZ は、256 MBps がメモリ 32 GB と NVMe 268 GB、512 MBps がメモリ 64 GB と NVMe 536 GB です（[FSx for ONTAP の性能](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)、2026-12-26 に全文を確認）。この表は仕様で、値の差の原因だとは確かめていません。

**設計に使う値は、自分のスループットキャパシティとデータ量で測り直してください。**

![5 つのテストの IOPS（対数軸）。80 ファイルは階層化ポリシー None が 46,416、FSx for Windows の SSD が約 3,100、階層化ポリシー All が 3,502、HDD が 159。1 ファイルのキューの深さ 8 は SSD が 12-26 の測定で 917、12-21 の測定で 3,117。](../../../../_assets/images/charts/chart-tiering-overview-by-pattern.svg)

図の数値は、このノートと[階層化ポリシー All のノート](tiering-all-and-hdd-compared-with-ssd.md)の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-overview-by-pattern-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-overview-by-pattern-en.svg)）。

---

### 階層化ポリシー Auto の扱い

階層化ポリシー `Auto` を SMB の 21 本で測った値は、このノートにありません。**`Auto` は、SSD の使用率が 50% を超え、冷却期間が過ぎたデータだけを移すので、`Auto` のボリュームのうち、触れているデータは `None` と同じ SSD にあります。** SSD の使用率が 50% 以下のとき、24 時間後も SSD に 100% 残ることは、[別のノート](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)の測定（Single-AZ、128 MBps、NFSv3）で確かめられています。コールドになって移ったデータの読み取りは、階層化ポリシー `All` の値（遅延の中央値が 25〜30 ms の水準）に近い形になると考えていますが、SMB では測っていません。

---

### 本番での決め方

| 要件 | 見る点 | トレードオフ |
|---|---|---|
| 小さな I/O の遅延を揃え、IOPS の頭打ちに余裕が要る | 階層化ポリシー `None` は、同じ 256 MBps、SSD 1,024 GiB で、80 個のファイルに 46,416 IOPS、遅延の中央値 2.7 ms | SSD の保管料が、全データにかかる。コールドデータだけを安くする効果はない |
| SMB と Windows の機能を使い、IOPS が SSD の確保量（3,072）で足りる | FSx for Windows の SSD。IOPS は約 3,100 で止まり、遅延の中央値は 2.6〜2.7 ms | 書き込みキャッシュの直後などに 3 割へ下がる回があり、同じ順序でも回ごとに違った。コールドデータだけを安くする手段がない |
| コールドデータが多く、ホットデータの分は SSD の速さが要る | ボリュームごとに階層化ポリシーを分ける（[ハイブリッド構成の設計案](../../cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md)） | コールドデータの読み取りは遅延の中央値が 25〜30 ms の水準になり、読み取りごとにリクエスト課金がかかる |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（SSD 1,024 GiB、256 MBps、`v_perf` は階層化ポリシー `none`）、FSx for Windows `MULTI_AZ_1`（SSD 1,024 GiB、256 MBps）。AWS Managed Microsoft AD を使った SMB 3.1.1、暗号化あり、Multichannel 有効 |
| クライアント | m6in.2xlarge（Windows Server 2025）。FSx for ONTAP 用と FSx for Windows 用に 1 台ずつ。同時に実行 |
| 負荷 | DiskSpd 2.3.0。20 GiB の 1 ファイルと 1 GiB × 80 のファイル。書き込みスルー（`-Sh`）が基本で、`-cached` を名前に持つテストだけキャッシュを使う |
| 検証日 | 2026-12-26（UTC） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | ボリュームの階層化ポリシーを `none` にして、ファイルを作成する | データが SSD だけにあること |
| 2 | ONTAP の REST で `capacity_tier_footprint` を読み、0 であることを確かめる | 測るデータが SSD にあること |
| 3 | 同じ DiskSpd のテストを、FSx for Windows の SSD と階層化ポリシー `None` で、同じ日に、同じ順序で流す | 値の差と、低下したテスト |
| 4 | 書き込みキャッシュありの順次の書き込みの直後に、書き込みスルーのランダム I/O を 300 秒流す | 直後の低下の有無 |

```bash
curl -sk -u fsxadmin "https://<management-endpoint>/api/storage/volumes?name=<volume>&fields=tiering,space"
```

### 期待結果

- 手順 2: `space.capacity_tier_footprint` が 0 になる
- 手順 4: この検証では、FSx for Windows の SSD が 923 IOPS、階層化ポリシー `None` が 4,345 IOPS だった

## Read next

- [階層化ポリシー All と FSx for Windows の HDD を、SSD と同じテストで測った結果](tiering-all-and-hdd-compared-with-ssd.md)
- [1 つのファイルへの I/O の値は、ファイルの数と直前の書き込みのキャッシュの扱いで変わる](single-file-io-depends-on-file-count-and-prior-caching.md)
- [階層化とコストの比較 — Amazon EFS、FSx for ONTAP、FSx for Windows](../../../reference/comparison/file-storage-tiering-and-cost.md)
