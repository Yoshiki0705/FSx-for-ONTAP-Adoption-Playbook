---
title: 階層化ポリシー All のデータは読み取りの遅延の中央値が 25〜30 ms の水準になり、FSx for Windows の HDD は約 160 IOPS で止まった。SSD と同じ 21 本のテストで測った
lifecycle: [assess, design]
domains: [performance, cost]
evidence: verified
verified_on: 2026-12-25
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# 階層化ポリシー All と FSx for Windows の HDD は、SSD と同じテストでどう違うか？

コールドデータの読み取りは遅延の中央値が 25〜30 ms の水準になり、HDD は 1 秒あたり約 160 回の I/O で止まりました。どちらも、SSD に置いた同じ構成の測定とは、値の形が違います。

## このノートで学べること

- Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の階層化ポリシー `All` のボリュームを、データが容量プールに移った状態で読んだときの IOPS と遅延
- Amazon FSx for Windows File Server（以下 FSx for Windows）の HDD が、SSD と同じテストで止まった値と、その値の根拠
- どちらも、書き込みキャッシュを通した書き込みの直後の I/O が下がるかどうか

## このノートが答えないこと

- 階層化ポリシー `Auto` と、クラウド取得ポリシーによる SSD への戻り方（理由: 範囲外）
- 1 回の読み取りが容量プールへのリクエストを何回起こすか。課金の根拠にする値は測っていません（理由: 範囲外。別の検証が扱います）
- 300 秒・準備運転 60 秒での全 21 本（理由: 費用。60 秒・15 秒に絞りました）
- 階層化が終わるまでの時間。ファイル作成の終了から測定の前の確認までの間のどこか、としか分かりません（理由: 時間）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

### 結論

**階層化ポリシー `All` は、読み取りの遅延が SSD より大きい代わりに、同時に出す I/O の数を増やすほど IOPS が伸びました。FSx for Windows の HDD は、同時に出す I/O の数を増やしても IOPS が伸びませんでした。** コールドデータをどのくらい速く読めるべきかが、選ぶときの分かれ目になります。

> **区分**: `verified` — 検証日 2026-12-25、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3、SSD 1,024 GiB、256 MBps、`v_perf` ボリュームの階層化ポリシーは `all`）と FSx for Windows の `MULTI_AZ_1`（HDD 2,000 GiB、256 MBps）。比較元は、2026-12-21 に測った FSx for Windows の SSD（1,024 GiB、256 MBps）です。クライアントは m6in.2xlarge（Windows Server 2025）、DiskSpd 2.3.0、SMB 3.1.1。各条件 1 回の実測で、一般的な上限ではありません。

---

### 階層化の状態

データを作成したあと、ONTAP の REST の `capacity_tier_footprint` で、容量プールにあるデータの量を読みました。

| 時刻（UTC、2026-12-25） | 使用量 | 容量プール | パフォーマンス層 |
|---|---|---|---|
| 16:33（作成の終了の約 26 分後、測定の前） | 100.73 GiB | 100.29 GiB | 1.10 GiB |
| 17:43（全測定の後） | 101.0 GiB | 101.32 GiB | 2.65 GiB |

**測定の間、データはほぼすべて容量プールにありました。** つまり、読み取りは、SSD に載っていない状態で測った値です。階層化が終わった時刻は、16:07 から 16:33 の間のどこかで、正確には測っていません。

---

### 21 本のテストの結果

IOPS は読み取りと書き込みの合計で、p50 は遅延の中央値です。測定は 60 秒、準備運転は 15 秒です。

| テスト | FSx for Windows の SSD | FSx for ONTAP の階層化ポリシー `All` | FSx for Windows の HDD |
|---|---|---|---|
| 4 KiB ランダム書き込み | 3,111 IOPS、p50 2.6 ms | 16,275 IOPS、p50 1.8 ms | 163 IOPS、p50 2.8 ms |
| 8 KiB ランダム読み取り（キュー深度 8、4 スレッド） | 1,441 IOPS、p50 22.2 ms | 20 IOPS、p50 1,693 ms | 中断 |
| 1 MiB の順次読み取り | 9 MB/s、p50 875 ms | 194 MB/s、p50 38.2 ms | 6 MB/s、p50 1,262 ms |
| 1 GiB のファイル 80 個への同時の I/O | 3,122 IOPS、p50 2.6 ms | 3,502 IOPS、p50 29.7 ms | 159 IOPS、p50 596 ms |
| ログオンを模した 40 ファイルの I/O | 3,177 IOPS、p50 2.7 ms | 8,539 IOPS、p50 25.4 ms | 169 IOPS、p50 238 ms |
| 8 KiB ランダム、キュー深度 1 | 3,147 IOPS、p50 2.6 ms | 73 IOPS、p50 78.6 ms | 162 IOPS、p50 5.3 ms |
| 8 KiB ランダム、キュー深度 8 | 3,117 IOPS、p50 2.6 ms | 1,695 IOPS、p50 26.0 ms | 165 IOPS、p50 88 ms |
| 8 KiB ランダム、キュー深度 32 | 3,116 IOPS、p50 2.8 ms | 7,893 IOPS、p50 25.3 ms | 167 IOPS、p50 925 ms |

この表は、21 本のうち 8 本を選んだものです。**FSx for Windows の SSD の読み取りの 2 行は、直前に書き込みキャッシュを通したテストが走る順序で測った値です。** 8 KiB ランダム読み取りは、何も実行しない状態では 3,116 IOPS でした。全 21 本の値は、検証記録にあります。

![キュー深度 1、8、32 の IOPS。SSD は約 3,100 で一定、階層化ポリシー All は 73、1,695、7,893 と伸び、HDD は約 165 で一定。](../../../../_assets/images/charts/chart-tiering-hdd-queue-depth.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-hdd-queue-depth-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-hdd-queue-depth-en.svg)）。

**読み方は 3 つです。**

1. FSx for ONTAP の階層化ポリシー `All` は、キュー深度を 1 から 32 に上げると、73 IOPS から 7,893 IOPS に伸びました。遅延の中央値は、キュー深度 4 以上で約 25〜30 ms の水準です
2. FSx for Windows の HDD は、キュー深度を 1 から 32 に上げても、IOPS は 162 から 167 で変わらず、遅延だけが 5.3 ms から 925 ms に伸びました
3. FSx for ONTAP の 8 KiB ランダム読み取り（キュー深度 8、4 スレッド）は、20 IOPS（p50 1,693 ms）まで下がりました。同じ構成の他のテストと値の形が違い、理由は確かめていません（理由: 時間）

**HDD の約 160 IOPS は、ユーザーガイドの値で説明できます。** HDD のディスクの IOPS は、1 TiB あたり基準 12、バースト 80 です（[FSx for Windows の性能](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html)、2026-12-26 に全文を確認）。2,000 GiB のバーストは約 156 IOPS で、測った 159〜169 IOPS と近い値です。バーストの残りを使い切ると、基準の約 23 IOPS（12 × 約 1.95 TiB）に下がります。この測定では、使い切るところまで続けていません。

**8 本のテストは、HDD では測れませんでした。** DiskSpd が「The test was interrupted before the measurements began」を返したのが 5 本、測定は完了したが完了した I/O が 0 件だったのが 3 本です。この 8 本の値は、表にありません（理由: 技術的に難しい。HDD の上限で完了が遅れ、DiskSpd が測定を始められなかったと考えていますが、確かめていません）。

---

### 書き込みキャッシュの直後の I/O

[別のノート](single-file-io-depends-on-file-count-and-prior-caching.md)が扱う、書き込みキャッシュを通した順次書き込みの直後に、同じファイルへ書き込みスルーのランダム I/O を出す測定（各 300 秒）を、3 つの構成で比べました。

| 測定 | FSx for Windows の SSD | FSx for ONTAP の階層化ポリシー `All` | FSx for Windows の HDD |
|---|---|---|---|
| 先に何も実行しない | 3,119 IOPS、p50 2.6 ms | 1,515 IOPS、p50 26.5 ms | 164 IOPS、p50 5.4 ms |
| 書き込みキャッシュを通した書き込みの直後 | 953 IOPS、p50 34.6 ms | 1,951 IOPS、p50 25.8 ms | 97 IOPS、p50 325 ms |
| 書き込みスルーの書き込みの直後 | 3,115 IOPS、p50 2.6 ms | 1,952 IOPS、p50 25.1 ms | 166 IOPS、p50 6.4 ms |

![3 つの条件での IOPS。FSx for Windows の SSD は、書き込みキャッシュの直後だけ 953 に下がる。FSx for ONTAP は約 1,500 から 1,950 で変わらない。HDD は 164、97、166。](../../../../_assets/images/charts/chart-tiering-after-cached-write.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../../_assets/images/charts/chart-tiering-after-cached-write-dark.svg)、[English](../../../../_assets/images/charts/chart-tiering-after-cached-write-en.svg)）。

- FSx for ONTAP は、書き込みキャッシュを通した書き込みの直後でも、直後でなくても、1,951 と 1,952 IOPS で、同じ値でした
- FSx for Windows の HDD は、SSD と同じ向きに下がりました。ただし HDD は何も実行しない状態で上限に近いので、書き込みキャッシュの影響と、HDD の書き出しの待ちとは分けられません

---

### 本番での決め方

| 要件 | 見る点 | トレードオフ |
|---|---|---|
| コールドデータを、遅延の中央値が数十ミリ秒でも読めればよい | FSx for ONTAP の階層化ポリシー `All` は、同時に出す I/O の数を増やすと IOPS が伸びる | 1 回ごとの遅延は、SSD の約 2.6 ms より大きい。読み取りのたびに容量プールへのリクエスト課金がかかる |
| 1 秒あたり約 160 回を超える I/O が要らない共有で、保管料を下げたい | FSx for Windows の HDD | 全データが同じ上限（約 160 IOPS、2 TiB のバースト）に置かれる。SSD への変更はできるが、SSD から HDD へは、バックアップから新しいファイルシステムを作る |
| 小さな I/O が多く、遅延を揃えたい | FSx for Windows の SSD | コールドデータだけを安くする手段はない。比較は[階層化とコストの比較](../../../reference/comparison/file-storage-tiering-and-cost.md)にあります |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（SSD 1,024 GiB、256 MBps、`v_perf` は階層化ポリシー `all`）、FSx for Windows `MULTI_AZ_1`（HDD 2,000 GiB、256 MBps。SSD は 2026-12-21 の 1,024 GiB）。AWS Managed Microsoft AD を使った SMB 3.1.1、暗号化あり、Multichannel 有効 |
| クライアント | m6in.2xlarge（Windows Server 2025）。FSx for ONTAP 用と FSx for Windows の HDD 用に 1 台ずつ。同時に実行 |
| 負荷 | DiskSpd 2.3.0。20 GiB の 1 ファイルと 1 GiB × 80 のファイル。書き込みスルー（`-Sh`）が基本で、`-cached` を名前に持つテストだけキャッシュを使う |
| 検証日 | 2026-12-25（UTC） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | ボリュームの階層化ポリシーを `all` にして、ファイルを作成する | 階層化の対象になること |
| 2 | ONTAP の REST で `capacity_tier_footprint` を読み、データが容量プールに移るまで待つ | 測るデータが cold の状態であること |
| 3 | 同じ DiskSpd のテストを、SSD、HDD、階層化ポリシー `All` で、書き込みキャッシュを使わずに流す | 遅延の中央値とキュー深度への伸び |

```bash
curl -sk -u fsxadmin "https://<management-endpoint>/api/storage/volumes?name=<volume>&fields=tiering,space"
```

### 期待結果

- 手順 2: `space.capacity_tier_footprint` が使用量にほぼ等しくなる
- 手順 3: この検証では、階層化ポリシー `All` が約 25〜30 ms の水準、HDD が約 160 IOPS で止まった

## Read next

- [階層化ポリシー None の FSx for ONTAP と FSx for Windows の SSD を、同じテストで比べるとどうなるか](tiering-none-and-windows-ssd-same-tests.md)
- [1 つのファイルへの I/O の値は、ファイルの数と直前の書き込みのキャッシュの扱いで変わる](single-file-io-depends-on-file-count-and-prior-caching.md)
- [階層化とコストの比較 — Amazon EFS、FSx for ONTAP、FSx for Windows](../../../reference/comparison/file-storage-tiering-and-cost.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [FSx for ONTAP の階層化ポリシーと取得ポリシーを、コールドデータの読み方別に測った結果](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md): NFS のクライアントから容量プールを読んだ測定（Single-AZ）。このノートで測っていない、容量プールへの 1 回の読み取りの大きさ（約 4.4 KB と約 56 KB）を CloudWatch で読んでいる
- [同じ 7 つの読み方で EFS、FSx for ONTAP の容量プール、S3 Standard を読んだ時間](cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md): アプリの読み方を模した操作で、容量プールから読んだ時間
