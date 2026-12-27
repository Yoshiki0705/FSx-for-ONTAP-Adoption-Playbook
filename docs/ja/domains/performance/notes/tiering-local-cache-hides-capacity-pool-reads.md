---
title: 階層化ポリシー All のデータも、SSD に残ったブロックが読まれる間は capacity pool の読み取りが 0 になり、コールドデータの読み取り性能として使えない
lifecycle: [design, operate]
domains: [performance, cost]
evidence: documented
source: https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf
lang: ja
---
# 階層化ポリシー All のデータも、SSD に残ったブロックが読まれる間は capacity pool の読み取りが 0 になり、コールドデータの読み取り性能として使えない

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

## 結論

**階層化ポリシー `All` のボリュームでも、読み取り対象のブロックがプライマリ層（SSD）に残っていれば、そのブロックが読まれます。** このとき capacity pool からの読み取りは起きず、Amazon CloudWatch の `CapacityPoolReadOperations` は 0 のままで、読み取りの遅延は SSD の値になりえます。その値は、コールドデータの読み取り性能として使えません。

capacity pool から読んでいるかどうかは、次の 2 つで見分けます。

1. CloudWatch のボリュームのメトリクス `CapacityPoolReadOperations` を 1 分の値で見る。0 の分は、capacity pool から読まれていません
2. ONTAP の `statistics show-periodic`（advanced 権限）で、`total recv`、`disk read`、`data sent` の関係を見る

ローカルキャッシュ（SSD に残ったブロック）で読まれること自体は、性能の面では利点です。問題になるのは、コールドデータの読み取り性能を測る、または見積もるときだけです。

> **区分**: `documented`。階層化と読み取りの動作は、NetApp の資料（2023 年時点の ONTAP の記述）と AWS のユーザーガイドに基づきます。実機の観測は 1 回だけで、環境を「1 回の観測」の節に書きました。

---

## 起きていること

NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）の 114〜116 ページと 381 ページが、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の階層化されたデータの読み取りを説明しています。記述を要約します。**資料は 2023 年時点の ONTAP の説明で、現行の AWS の記述とは分けて読みます。**

- capacity pool（資料では「キャパシティ層」）のデータを読むとき、対象のブロックがプライマリ層に残っていれば、それを再利用します（114〜116 ページ）
- capacity pool から GET で取得したコールドブロックは、ランダムリードの場合だけプライマリ層に戻り、ホットデータになります。GET の単位は 4K〜256K で、4 MB オブジェクト全体を戻すとは限りません
- 4 MB オブジェクトの有効使用率が一定の割合以下になると、新しい 4 MB オブジェクトを作って元を削除します（デフラグ）
- プライマリ層に戻ったブロックは cooling scanner の対象になり、再びコールドデータになれば、再度階層化されます
- 階層化ポリシー `Auto` だけでなく `All` でも、ローカルキャッシュは使われます（381 ページ）。階層化したあとも、プライマリ層にデータが残ることがあり、残ったデータは Used に数えられません
- 資料は、プライマリ層が 1 TB なら、その 1 TB がすべて他のデータで上書きされて初めて、capacity pool 本来の読み取り性能を測れる、と書いています

現行の AWS の記述は、次のとおりです。どちらも 2026-12-27 に全文を読みました。

- [Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html): `CapacityPoolReadOperations`（ボリュームの capacity pool 層からの読み取り操作数）と `CapacityPoolReadBytes` が、CloudWatch のボリュームのメトリクスにあります。書き込みの直後に、ONTAP が整合性確認のために capacity pool を読むので、書き込みのあとにも読み取りが出ます
- [Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html): 取得ポリシーは `default`、`never`、`on-read`、`promote` の 4 つです。仕様は[FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)にあるので、ここでは繰り返しません

第 2・第 3 世代のファイルサーバーには NVMe キャッシュがあり、読みはメモリと NVMe の 2 層になります（AWS の [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) ページの表、2026-12-27 に読みました）。第 1 世代 Single-AZ（その他のリージョン）の NVMe キャッシュは、スループット 2,048 MBps で 3,600 GB、128〜1,024 MBps ではありません。第 2・第 3 世代で NVMe キャッシュが読みにどう関わるかは、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 見分け方

**CloudWatch では、`CapacityPoolReadOperations` を 1 分の値で見ます。** 0 の分は、その分の読み取りが capacity pool から読まれていません。0 より大きい分は、capacity pool からの読み取りが起きています。書き込みの直後は、上の整合性確認の読み取りで、0 にならないことがあります。

**ONTAP では、権限を advanced に上げて `statistics show-periodic` を実行します。**

```text
set -privilege advanced
statistics show-periodic -interval 2 -iterations 0 -node <node>
```

資料（381 ページ）は、ローカルキャッシュで読まれている判定を、次の 3 つの関係で示しています。

| 見るもの | ローカルキャッシュで読まれているとき | capacity pool から読んでいるとき | 出典 |
|---|---|---|---|
| CloudWatch `CapacityPoolReadOperations`（1 分値） | 0 | 0 より大きい | AWS の Volume metrics、1 回の観測 |
| `statistics show-periodic` の `total recv` | 低い（capacity pool から読んでいない） | 低くない | 資料 381 ページ |
| `statistics show-periodic` の `disk read` | 高い（SSD から読んでいる） | 資料に記述なし | 資料 381 ページ |
| `statistics show-periodic` の `data sent` | `disk read` と同程度（SSD から読んだものをそのまま返している） | 資料に記述なし | 資料 381 ページ |

`statistics show-periodic` は、東京リージョンの FSx for ONTAP 第 1 世代 Single-AZ（ONTAP 9.19.1P4D3）で、`fsxadmin` のロールの advanced 権限で実行できました（2026-12-27、読み取りのみ、各 1 回）。`qos statistics` 系のコマンドも、同じ権限でアイドル時に実行できました。表の各値が実際にどう出るかは、読み取りの負荷をかけて確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 1 回の観測

測った環境は、東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、スループット 128 MBps、ONTAP 9.19.1P4D3、共有の検証用ファイルシステムで、日付は 2026-12-26 です。1 回の観測で、一般化しません。

- 階層化ポリシー `All` のボリュームに書いたデータが、ONTAP の `volume show-footprint` で、capacity pool 側（FSxFabricpoolObjectStore）に 359.1 MB、プライマリ層に 9.62 MB と表示されました
- それでも、そのボリュームの `CapacityPoolReadOperations` は、書き込みから 7 時間以上、読み取りを続けても 0 のままでした。NFS の読みと S3 Access Points の GET のどちらも同じでした。1 MiB の NFS 読みは 5〜43 ms でした
- ボリュームのオフライン・オンライン、アンマウント・マウント、別ボリュームへの 20 GiB の読み書き、ランダム読み、放置では、この状態は変わりませんでした

この観測は、資料の記述（階層化したあともプライマリ層にデータが残り、残ったデータは Used に数えられない）と矛盾しません。ただし、観測だけでは、読み取りが SSD に残ったブロックから出たことを示せません。個々のブロックの所在を見ていないためです（確かめる条件は[測っていないこと](#測っていないこと)の表）。

プライマリ層の容量分を上書きする確認（1 TiB）は、共有のファイルシステムでは他の利用者に影響するので、行っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。この観測の記録は、このリポジトリにありません。

---

## 自環境での確認手順

1. 対象のボリュームの階層化ポリシーが `All` であることと、書き込みから十分に時間がたって階層化が済んでいることを、ONTAP の `volume show-footprint` で確認する
2. 読み取りを実行しながら、CloudWatch で `CapacityPoolReadOperations` を 1 分の値で見る
3. 同じ時間に、ONTAP で `statistics show-periodic` を実行し、`total recv`、`disk read`、`data sent` を見る
4. `CapacityPoolReadOperations` が 0 で、`total recv` が低く、`disk read` が高ければ、その読みの遅延はコールドデータの値ではありません。コールドデータの読み取り性能を測るときは、`CapacityPoolReadOperations` が 0 より大きいことを確かめてから、遅延を記録します

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| プライマリ層の容量分を上書きしたあとの、本当の capacity pool の読み取り性能 | 費用と他の利用者への影響 | 専用の FSx for ONTAP ファイルシステム（SSD 1,024 GiB 以上）と、1 TiB の書き込みの費用の承認 | 階層化ポリシー `All` のボリュームに、1 TiB を別のデータで上書きしたあと、`statistics show-periodic` と CloudWatch の `CapacityPoolReadOperations` を同時に読む |
| 第 2・第 3 世代の NVMe キャッシュが読みに与える影響 | 範囲外 | 第 2 世代のファイルシステム 1 台の作成の承認 | 階層化ポリシー `All` のボリュームを作って書き込み、読み取りの遅延と `CapacityPoolReadOperations` を同時に記録する |
| GET の単位（4K〜256K）とデフラグの比率が、FSx for ONTAP で資料と同じか | 対象外 | AWS か NetApp が公開すること。`fsxadmin` では内部の統計を読めず、観測する手段がない | 公開された時点で、該当のページを全文で読み、このノートの要約と照合する |
| 表の各値（`total recv`、`disk read`、`data sent`）が、capacity pool から読んでいるときにどう出るか | 時間 | `All` のボリュームに階層化後の読み取りの負荷をかけられる期間と、読み取りのみの実行の承認 | 読み取りの負荷をかけながら、`statistics show-periodic` の 3 つの値を同時に記録する |
| 1 回の観測の再現 | 時間 | 同じ構成で、書き込みから 7 時間以上の読み取りを繰り返せる期間 | 同じ条件で書き込み、`CapacityPoolReadOperations` を 1 分値で読み続ける |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| 読み取りのときのプライマリ層の再利用、GET の単位、デフラグ、`All` でも使われるローカルキャッシュ、`statistics show-periodic` による判定（2023 年時点の ONTAP） | NetApp「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）、[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) の 114〜116 ページと 381 ページ |
| `CapacityPoolReadOperations`、`CapacityPoolReadBytes`、書き込み直後の読み取り | [AWS: Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html)（2026-12-27 に確認） |
| 取得ポリシーの 4 つの値 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)（2026-12-27 に確認） |
| 世代ごとの NVMe キャッシュ | [AWS: Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)（2026-12-27 に確認） |

---

## 関連ドキュメント

- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md): キャッシュを追い出してから読み取りを測った結果
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md): 4 つのポリシーと取得ポリシーの仕様
- [階層化ポリシー All のデータは読み取りの遅延の中央値が 25〜30 ms の水準になり、FSx for Windows の HDD は約 160 IOPS で止まった](tiering-all-and-hdd-compared-with-ssd.md): 同じテストでの比較
- [ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md): CloudWatch の統計の読み方
- [性能実測の所在マップ](../../../reference/performance-evidence-map.md): 性能の実測結果がどの文書にあるかの索引
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)
