---
title: 階層化ポリシー All のボリュームで、capacity pool の読み取りが 7 時間以上 0 のままだった観測と、その読み方
lifecycle: [design, operate]
domains: [performance, cost]
evidence: documented
source: https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf
lang: ja
---
# 階層化ポリシー All のボリュームで、capacity pool の読み取りが 7 時間以上 0 のままだった観測と、その読み方

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

## 結論

**階層化ポリシー `All` のボリュームで、書き込みから 7 時間以上 NFS で読み続けても、Amazon CloudWatch の `CapacityPoolReadOperations`（ボリュームが capacity pool から読んだ操作の数）は 0 のままでした。** capacity pool は、階層化されたコールドデータを置く低コストの層です。このとき測った読み取りの遅延は、capacity pool から読んだ値ではないので、コールドデータの読み取り性能として使えません。

この観測は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループット容量 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-26 に 1 回だけ取りました。以降、このファイルシステムを「この検証用ファイルシステム」と呼びます。

読み取りが SSD 層のどこから出たかは、区別できていません。説明は 2 つあります。

1. NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 114〜116 ページと 381 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）は、階層化したあとも SSD 層に残ったブロックが読み取りに使われると書いています。
2. AWS の Performance ページは、ファイルサーバーが読み取りをメモリと NVMe の 2 層でキャッシュすると書いています。この検証用ファイルシステムの構成では、メモリは 16 GB、NVMe キャッシュはありません。観測で書いたデータ（359.1 MB）は、メモリに収まる大きさです。

capacity pool から読んでいるかどうかは、次の 2 つで見分けます。

1. Amazon CloudWatch のボリュームのメトリクス `CapacityPoolReadOperations` を、1 分ごとの値で見る。0 の分は、capacity pool から読まれていません。
2. ONTAP の `statistics show-periodic`（advanced 権限）で、`total recv`、`disk read`、`data sent` の 3 つの列を同時に見る（読み方は[見分け方](#見分け方)）。

SSD 層やキャッシュから読まれること自体は、性能の面では利点です。問題になるのは、コールドデータの読み取り性能を測る、または見積もるときだけです。

> **区分**: `documented`。階層化と読み取りの動作は、Tech Deep Dive（2023 年時点の ONTAP の記述）と AWS のユーザーガイドに基づきます。実機の観測は 1 回だけで、一般化しません。

---

## 資料と AWS の記述

Tech Deep Dive は 2023 年時点の ONTAP の説明です。現行の AWS の記述とは分けて読みます。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の階層化されたデータの読み取りについて、次のように書いています。

- capacity pool（資料の用語では「キャパシティ層」）のデータを読むとき、対象のブロックが SSD 層（資料の用語ではプライマリ層）に残っていれば、そのブロックを読み取りに使います（114〜116 ページ）。
- 階層化ポリシー `Auto` だけでなく `All` でも、階層化したあとに SSD 層へデータが残り、読み取りに使われることがあります（381 ページ）。資料はこの動作を「階層化のローカルキャッシュ機能」と呼びます。
- 資料は、残ったデータが「Used」に数えられないと書いています。どの画面やコマンドの Used かは、資料に書かれていません。
- 階層化ポリシー `Auto` の読み取りでは、capacity pool から GET（S3 のオブジェクト取得）で取得したコールドブロックが、ランダムリードのときだけ SSD 層に戻ってホットデータになります（115 ページ）。`All` では、AWS のユーザーガイドによれば、読んでも戻りません。
- capacity pool は 4 MB のオブジェクトで保存されます。GET で取得する大きさは 4K〜256K で、4 MB のオブジェクト全体を戻すとは限りません。オブジェクトの中の有効なブロックの割合が一定以下（資料は割合を示していません）になると、ONTAP は新しい 4 MB オブジェクトを作って元のオブジェクトを削除します（デフラグ。115 ページ）。
- SSD 層に戻ったブロックは、一定期間アクセスされないとコールドと判定する処理（cooling scanner）の対象になり、再びコールドになれば、再度階層化されます（116 ページ）。
- 資料は、測りたいデータの階層化が済んだあと、SSD 層の容量（資料の例は 1 TB）と同じ量の別のデータを書いて、測りたいデータを SSD 層から追い出して初めて、capacity pool 本来の読み取り性能を測れる、と書いています（381 ページ）。

現行の AWS の記述は、次のとおりです。

- [Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html): `CapacityPoolReadOperations`（ボリュームの capacity pool からの読み取り操作数）と `CapacityPoolReadBytes` が、CloudWatch のボリュームのメトリクスにあります。書き込みの直後は、ONTAP が整合性確認のために capacity pool を読むので、書き込みのあとにも読み取りが出ます。
- [Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html): `All` は、データを読んでもコールドのままで SSD 層へ書き戻さない、と書いています。取得ポリシーは `default`、`never`、`on-read`、`promote` の 4 つです。仕様は[FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)にあるので、ここでは繰り返しません。
- [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html): ファイルサーバーの読み取りキャッシュは、メモリと NVMe の 2 層です。NVMe キャッシュの容量は、世代、リージョン、スループット容量で変わります。第 1 世代 Single-AZ で、米国東部（オハイオ、バージニア北部）、米国西部（オレゴン）、欧州（アイルランド）以外のリージョン（東京を含む）は、スループット容量が 2,048 MBps のときだけ NVMe キャッシュが 3,600 GB あり、128〜1,024 MBps には NVMe キャッシュがありません。メモリは 128 MBps で 16 GB です。
- [Managing the NVMe cache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/nvme-cache.html): 第 2・第 3 世代は、NVMe キャッシュが既定で有効です。ノードごとに、`system node external-cache modify -node * -is-enabled false` で無効にでき、`system node external-cache show -node * -fields is-enabled` で状態を読めます。HA ペアを追加すると、新しいノードは有効で始まります。

---

## 見分け方

**Amazon CloudWatch では、`CapacityPoolReadOperations` を 1 分ごとの値で見ます。** 0 の分は、その分の読み取りが capacity pool から出ていません。0 より大きい分は、capacity pool からの読み取りが起きています。書き込みの直後は、上の整合性確認の読み取りで、0 にならないことがあります。

**ONTAP では、advanced 権限で `statistics show-periodic` を実行します。** NetApp のコマンドリファレンス（2026-12-27 に読みました）は、このコマンドを非推奨とし、将来の ONTAP から削除されうると書いています。代わりに `statistics show` の表形式を使うよう案内しています。読み取りだけのコマンドで、権限の変更はセッションの表示範囲を変えるだけです。

```text
set -privilege advanced
statistics show-periodic -interval 2 -iterations 30 -node <node>
set -privilege admin
```

`<node>` は、`cluster show` で調べたノード名です。`-iterations 30` は、2 秒間隔で 30 回（約 60 秒）表示して止まります。途中で止めるときは Ctrl-C を押します。終わったら `set -privilege admin` で権限を戻します。

Tech Deep Dive の 381 ページは、SSD 層に残ったブロックで読まれている判定を、次の 3 つの列で示しています。数値の閾値は書かれていません。

| 列 | 何の値か（NetApp のコマンドリファレンス） | 資料が、SSD 層に残ったブロックで読まれていると判定する値 |
|---|---|---|
| `total recv` | 物理ポートで受信した通信量（KBps） | 低い。capacity pool から読んでいないため |
| `disk read` | ディスクから読んだ量（KBps） | 高い。SSD から読んでいるため |
| `data sent` | データポートで送信した通信量（KBps） | `disk read` と同程度。SSD から読んだデータを、そのままクライアントへ返しているため |

`statistics show-periodic` は、この検証用ファイルシステムで、`fsxadmin` のロールの advanced 権限で実行できました。読み取りのコマンドだけを、2026-12-27 に各 1 回実行しました。`qos statistics` 系のコマンドも、同じ権限でアイドル時に実行できました。3 つの列が、capacity pool から読んでいるときにどう出るかは、読み取りの負荷をかけて確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 1 回の観測

測った環境は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループット容量 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）です。2026-12-26 に、階層化ポリシー `All` のボリュームへデータを書いて読みました。1 回の観測で、一般化しません。

- 階層化が進んだあとに ONTAP の `volume show-footprint` を見ると、capacity pool 側（ONTAP の表示名は `FSxFabricpoolObjectStore`）が 359.1 MB、SSD 層が 9.62 MB でした。書いたデータの総量の記録は残っていません。
- そのボリュームの `CapacityPoolReadOperations` は、書き込みから 7 時間以上、読み取りを続けても 0 のままでした。NFS の読みと、FSx for ONTAP の S3 Access Points の GET のどちらも同じでした。1 MiB の NFS 読みは 5〜43 ms でした。
- ボリュームのオフラインとオンライン、アンマウントとマウント、別のボリュームへの 20 GiB の読み書き、ランダム読み、放置のどれでも、`CapacityPoolReadOperations` が 0 のままである状態は変わりませんでした。

この観測は、Tech Deep Dive の記述（階層化したあとも SSD 層にデータが残り、読み取りに使われる）と矛盾しません。ただし、観測だけでは、読み取りが SSD 層に残ったブロックから出たことを示せません。個々のブロックの所在を見ていないためです。ファイルサーバーのメモリキャッシュから出た可能性も、区別できていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

同じ検証用ファイルシステムの 2026-12-25 の測定とは、結果が食い違っています。2026-12-25 には、別のボリュームへ 20 GB 以上を書いて読み戻し、ファイルサーバーのキャッシュを追い出してから、`All` のボリュームを読みました。動画 3 本を 4 か所ずつシークした読み（1 MiB × 12）は 1,748.9 ms、テキスト 2 本のランダムな 64 KiB × 200 の読みは 5,690.0 ms で、コールドデータの値でした。2026-12-25 の測定では、`CapacityPoolReadOperations` を読んでいません。2 つの結果の差の理由は分かっていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

SSD 層の容量分（1,024 GiB）を別のデータで上書きする確認は、他の検証と共用のファイルシステムでは、他の利用者の性能に影響するので、行っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。観測の実行時の出力は、記録を残していません。

---

## 自環境での確認手順

1. 第 2・第 3 世代のファイルシステムでは、NVMe キャッシュが有効かを、ONTAP の `system node external-cache show -node * -fields is-enabled` で読み、測定の記録に残す。
2. 対象のボリュームの階層化ポリシーが `All` であることと、書き込みから十分に時間がたって階層化が済んでいることを、ONTAP の `volume show-footprint` で確認する。
3. 読み取りを実行しながら、CloudWatch で `CapacityPoolReadOperations` を 1 分ごとの値で見る。
4. 同じ時間に、ONTAP で `statistics show-periodic` を実行し、`total recv`、`disk read`、`data sent` を見る（コマンドと権限の戻し方は[見分け方](#見分け方)）。
5. `CapacityPoolReadOperations` が 0 のままで、`disk read` が `data sent` と同程度なら、その読みの遅延は、SSD 層かキャッシュから読んだ値の可能性があり、コールドデータの値としては使えません。`total recv` の列は、capacity pool から読んでいるときの値を測っていないので（確かめる条件は[測っていないこと](#測っていないこと)の表）、判定には使いません。
6. コールドデータの読み取り性能を測るときは、`CapacityPoolReadOperations` が 0 より大きいことを確かめてから、遅延を記録します。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| SSD 層の容量分を別のデータで上書きしたあとの、capacity pool 本来の読み取り性能 | 予算 | 専用の FSx for ONTAP ファイルシステム（SSD 容量 1,024 GiB 以上）と、1,024 GiB の書き込みの費用の承認。他の検証と共用しないこと（共用すると、他の利用者の性能に影響する） | 階層化ポリシー `All` のボリュームに、1,024 GiB を別のデータで上書きしたあと、`statistics show-periodic` と `CapacityPoolReadOperations` を同時に読む |
| 第 2・第 3 世代で NVMe キャッシュが有効なとき、`All` のボリュームの読みがどう出るか | 予算 | 第 2 世代のファイルシステム 1 台の作成の費用の承認 | 階層化ポリシー `All` のボリュームを作って書き込み、NVMe キャッシュの有効と無効のそれぞれで、読み取りの遅延と `CapacityPoolReadOperations` を同時に記録する |
| GET の単位（4K〜256K）とデフラグの割合が、FSx for ONTAP で Tech Deep Dive と同じか | 技術的に難しい | AWS か NetApp が公開すること。`fsxadmin` では内部の統計を読めず、観測する手段がない | 公開された時点で、該当のページを全文で読み、このノートの要約と照合する |
| 3 つの列（`total recv`、`disk read`、`data sent`）が、capacity pool から読んでいるときにどう出るか | 時間 | `All` のボリュームに、階層化後の読み取りの負荷をかけられる期間 | 読み取りの負荷をかけながら、`statistics show-periodic` の 3 つの値を同時に記録する |
| 2026-12-26 の観測で、読み取りが SSD 層に残ったブロックとファイルサーバーのメモリキャッシュのどちらから出たか | 技術的に難しい | ブロックごとの所在を ONTAP が公開していること。現在は、`fsxadmin` で読める統計に、その項目が見当たらない | 読み取りの前後で `disk read` を記録し、キャッシュを追い出す操作（別のボリュームへの 20 GiB 超の読み書き）の前後を比べる |
| 2026-12-26 の観測と、2026-12-25 の測定の差の理由 | 時間 | 同じ構成で、書き込みから 7 時間以上、読み取りを繰り返せる期間 | 同じ条件で書き込み、`CapacityPoolReadOperations` を 1 分ごとの値で読み続ける。キャッシュを追い出す操作の前後でも読む |

---

## 参照した一次情報

| 論点 | 出典 | 読んだ日 |
|---|---|---|
| 読み取りのときの SSD 層の再利用、GET の単位、デフラグ、`All` でも使われるローカルキャッシュ、3 つの列による判定（2023 年時点の ONTAP） | NetApp『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 114〜116 ページと 381 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)） | 2026-12-27 |
| `CapacityPoolReadOperations`、`CapacityPoolReadBytes`、書き込み直後の読み取り | [AWS: Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html) | 2026-12-27 |
| `All` は読んでもコールドのまま。取得ポリシーの 4 つの値 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) | 2026-12-27 |
| 世代とリージョンごとの NVMe キャッシュとメモリの容量 | [AWS: Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) | 2026-12-27 |
| NVMe キャッシュの既定、無効化と確認のコマンド | [AWS: Managing the NVMe cache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/nvme-cache.html) | 2026-12-27 |
| `statistics show-periodic` の列の定義、非推奨 | [NetApp: statistics show-periodic](https://docs.netapp.com/us-en/ontap-cli/statistics-show-periodic.html) | 2026-12-27 |

---

## 関連ドキュメント

- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md): ファイルサーバーのキャッシュを追い出してから `All` を読んだ結果（2026-12-25）
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md): 4 つのポリシーと取得ポリシーの仕様
- [階層化ポリシー All のデータの読み取り遅延と FSx for Windows の HDD の比較](tiering-all-and-hdd-compared-with-ssd.md): 同じテストでの比較。All の遅延の中央値は 25〜30 ms の水準
- [ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md): CloudWatch の統計の読み方
- [性能実測の所在マップ](../../../reference/performance-evidence-map.md): 性能の実測結果がどの文書にあるかの索引
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)
