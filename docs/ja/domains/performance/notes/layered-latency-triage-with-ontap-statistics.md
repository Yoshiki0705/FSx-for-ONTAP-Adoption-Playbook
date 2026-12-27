---
title: 遅い読み書きは、ONTAP の qos statistics volume latency show で、ネットワーク、データ、ディスク、クラウド、QoS の上限のどの層で時間を使っているかに分けて読める
lifecycle: [operate]
domains: [performance]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/qos-statistics-volume-latency-show.html
lang: ja
---

# 遅い読み書きの遅延を、どの層で使っているかに分けて読むにはどうするか？

遅延の内訳は、`qos statistics volume latency show` の列で層ごとに読めます。

## このノートで学べること

- `qos statistics volume latency show` の各列が何の層の遅延か、値が大きいときに何を疑うか
- 層ごとに統計を見るコマンドの使い分けと必要な権限、`statistics show-periodic` が非推奨であること

## このノートが答えないこと

- `statistics show-periodic` の `total recv`、`disk read`、`data sent` から、capacity pool と SSD のどちらから読んでいるかを判定する方法（階層化後のローカルキャッシュの読み方として、このノートでは扱いません）
- 各列の値の大小から性能の良し悪しを決める基準（負荷をかけた測定をしていないため）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

> **Evidence**: `documented` — 列とコマンドの説明は NetApp の ONTAP コマンドリファレンス（2026-12-27 に読んだ）、性能の特性は AWS の Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）ユーザーガイド（2026-12-27 に読んだ）に基づきます。NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）の記述は、2023 年時点の記述として分けて書きます。実機での確認は各 1 回の読み取りで、負荷のない時間帯の値です。

---

### 結論

**遅延の層を分けるコマンドは `qos statistics volume latency show` です。** ボリュームごとに、I/O 1 回あたりの平均遅延を、合計（Latency）と、N-Blade、Cluster、D-Blade、Disk、QoS の上限と下限、NVRAM、Cloud、FlexCache などの列に分けて表示します（[NetApp: qos statistics volume latency show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-volume-latency-show.html)）。

Amazon CloudWatch のボリュームの操作時間のメトリクスは、期間の平均を返し、どの層で時間を使ったかは分かりません（[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)）。CloudWatch で遅いと分かったボリュームについて、次にこのコマンドで、どの列が合計の大半を占めているかを読みます。

---

### 層ごとの遅延の読み方

出典 A は NetApp「[qos statistics volume latency show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-volume-latency-show.html)」、出典 D は AWS「[Amazon FSx for NetApp ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)」です。値は I/O 1 回あたりの平均で、単位はマイクロ秒（us）かミリ秒（ms）です。結果は合計の遅延の順に並び、各回の先頭に全ボリュームの平均の行（`-total-`）が出ます。

| 列 | 何の層か | 大きいときに疑うもの | 出典 |
|---|---|---|---|
| Latency | 合計の遅延 | 下の列のどれが合計の大半を占めるかを見る | A |
| Cluster | クラスタ内のノード間 | ノード間の転送で時間を使っている | A |
| Disk | ディスク | ファイルサーバーのメモリと NVMe のキャッシュにないデータを SSD から読んでいる。SSD IOPS は、キャッシュにないデータを読むときだけ使われる | A、D |
| QoS Max | QoS ポリシーグループの上限による遅延 | QoS ポリシーグループの上限に当たっている（[QoS の上限とバースト](qos-ceiling-burst-use-cases.md)） | A |
| QoS Min | QoS ポリシーグループの下限による遅延 | QoS ポリシーグループの下限の設定 | A |
| Cloud | オブジェクトストア | capacity pool から読んでいる。capacity pool の遅延は数十ミリ秒、SSD はサブミリ秒 | A、D |
| FlexCache | FlexCache | FlexCache の起点への読みを待っている | A |
| SM Sync | SnapMirror Synchronous | SnapMirror Synchronous の関係による遅延 | A |
| Susp CP | CP に関連する理由で WAFL で待った I/O | CP に関連する待ち | A |
| N-Blade、D-Blade、NVRAM、VA、AVSCAN、Network、Susp Other、WAFL Resp | 各列の名前の層 | このノートでは対応づけない | A |

主な引数は、`-node`（省略するとクラスタ全体）、`-rows`（表示する上位の数。既定 10、範囲 1〜20）、`-vserver` と `-volume`、`-iterations`（省略すると中断するまで繰り返す）、`-refresh-display`、`-show-flexgroup-as-constituents`（FlexGroup を構成ボリュームごとに表示するか）です（出典 A）。

---

### コマンドの使い分け

| 見たいこと | コマンド | 権限 | 出典 |
|---|---|---|---|
| ボリュームごとの遅延の内訳 | `qos statistics volume latency show` | admin（NetApp の記述） | NetApp コマンドリファレンス |
| ノードの CPU、ネットワーク、ディスクの流れ | `statistics show-periodic` | advanced。非推奨 | [NetApp: statistics show-periodic](https://docs.netapp.com/us-en/ontap-cli/statistics-show-periodic.html) |
| QoS による遅延、I/O サイズと読み取り比率 | `qos statistics latency show`、`qos statistics performance show`、`qos statistics workload characteristics show` | 資料に記述なし | 資料（2023 年時点）の 188〜189 ページ |
| aggregate、volume、vserver、lif ごとの統計 | `statistics aggregate show`、`statistics volume show`、`statistics vserver show`、`statistics lif show` | 資料に記述なし | 資料（2023 年時点）の 329〜336 ページ |
| QoS の CPU とディスクの使用 | `qos statistics resource cpu show`、`qos statistics resource disk show` | 資料に記述なし | 資料（2023 年時点）の 329〜336 ページ |

資料は、これらのコマンドの例として `statistics show-periodic -interval 2 -node <node>`、`statistics aggregate show -interval 5 -iterations 10` を挙げています。資料の引数が現行の ONTAP でも同じかは、`qos statistics latency show` と `qos statistics performance show` を `-iterations 1` で実行したことだけを確かめました（「実機での確認」の節）。ほかのコマンドの現行の引数は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

admin 権限で使うコマンドは、そのまま実行します。

```console
::> qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 100
```

advanced 権限で使うコマンドは、権限を上げて実行し、終わったら admin に戻します。

```console
::> set -privilege advanced
::*> statistics show-periodic -interval 2 -iterations 2 -node <node>
::*> set -privilege admin
```

---

### `statistics show-periodic` の列と非推奨の注意

NetApp のコマンドリファレンスは、`statistics show-periodic` を非推奨とし、将来の ONTAP から削除されるかもしれないこと、代わりに tabular 形式の `statistics show` を使うことを書いています（[NetApp: statistics show-periodic](https://docs.netapp.com/us-en/ontap-cli/statistics-show-periodic.html)）。使えるのはクラスタ管理者と Vserver 管理者の advanced 権限です。

| 列 | 意味（出典 B の定義） |
|---|---|
| cpu avg、cpu busy | CPU の使用 |
| total ops、nfs-ops、cifs-ops | 操作の数 |
| pkts recv、pkts sent | 物理ポートのパケット数（毎秒） |
| total recv、total sent | 物理ポートのネットワーク通信量（KBps） |
| data busy、data recv、data sent | データポートの使用と通信量（KBps） |
| cluster busy、cluster recv、cluster sent | クラスタポートの使用と通信量 |
| disk read、disk write | ディスクの読み書き（KBps） |

主な引数は、`-node`、`-interval`（既定 1 秒）、`-iterations`（既定 0 で、中断するまで続く）、`-summary` です。このコマンドは FSx for ONTAP の `fsxadmin` で実行できました（「実機での確認」の節）。代わりの tabular 形式の `statistics show` が `fsxadmin` で同じ値を返すかは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この列から、階層化後のローカルキャッシュとして読むか capacity pool から読むかを判定する方法は、このノートでは扱いません。

---

### CloudWatch との組み合わせ

AWS は、FSx for ONTAP の性能がネットワーク I/O、ファイルサーバーのキャッシュの大きさ、ディスク I/O の 3 つの特性で決まると書いています（[AWS: Amazon FSx for NetApp ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)）。層を分けるのは、この 3 つのどれで時間を使っているかを決めるためです。順序は次のとおりです。手元の値が何を測ったかを[手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md)で切り分け、ファイルシステムとボリュームの上限の位置を[スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md)で確かめます。次に、CloudWatch で遅いボリュームを見つけ（[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)）、そのボリュームを `qos statistics volume latency show` で層に分けます。QoS Max の列が大きいなら、[QoS の上限とバースト](qos-ceiling-burst-use-cases.md)で上限の設定を見直します。

---

### 資料と現行の差

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| `set advanced` で使える `statistics show-periodic` を、性能を見るコマンドとして紹介 | 非推奨で、将来の ONTAP から削除されうる。tabular 形式の `statistics show` を使う | NetApp: statistics show-periodic（2026-12-27 に読んだ） |
| 2021 年の出力で、LIF の Current Port の e0e が利用者向け、e0a と e0b が内部 | 現行の構成では確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） | 資料の出力のみ |

---

### 実機での確認

環境: 東京リージョン（`ap-northeast-1`）、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、`fsxadmin`、2026-12-27、各 1 回、読み取りのみ。

- `set -privilege advanced` のあと、`statistics show-periodic -interval 2 -iterations 2 -node <node>` が動きました。列は cpu avg、cpu busy、cpu total、total ops、nfs-ops、cifs-ops、fcache ops、pkts recv と sent、total recv と sent、data busy、data recv と sent、cluster busy、cluster recv と sent、disk read と write で、cpu total と fcache ops のほかは出典 B の定義と同じ名前でした
- advanced 権限で、`qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 1` が動きました。列は Workload、ID、Latency、N-Blade、Cluster、D-Blade、Disk、QoS Max、QoS Min、NVRAM、Cloud、FlexCache、SM Sync、VA、AVSCAN、Network、Susp CP、Susp Other、WAFL Resp で、NetApp のドキュメントと同じでした
- advanced 権限で、`qos statistics latency show -iterations 1`（列は Policy Group から WAFL Resp）と `qos statistics performance show -iterations 1`（Is Adaptive? と Is Shared? の列を含む）も動きました
- `security login role show -role fsxadmin` で、`statistics show-periodic`、`statistics aggregate`、`statistics lif`、`statistics volume show` が readonly で、`statistics show -object` は限られたオブジェクトの一覧で readonly でした。`qos statistics` 系の行は、この一覧を読んだ範囲では見つけませんでしたが、上のとおり実行できました

負荷のない時間帯の値です（cpu avg は 8% と 21%、disk read は 6.00 KB から 12.0 KB、`qos statistics volume latency show` の `-total-` は 0ms、`qos statistics performance show` の `_System-Work` は 107 IOPS、6.13KB/s、0ms）。値の大小は解釈に使いません。1 回の観測で、再現は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 負荷をかけたときの各列の値と、実機での再現 | 予算と時間 | 専用のクライアント 1 台と、一定の負荷（fio など）を実行する承認 | 負荷の最中に `qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10` を読み、合計の大半を占める列を記録する。同じ手順を 2 回以上繰り返す |
| `qos statistics volume latency show` が admin 権限のまま `fsxadmin` で動くか | 時間 | 検証用ファイルシステムでの読み取りの追加確認の承認 | `set -privilege admin` のあと `qos statistics volume latency show -iterations 1` を実行する |
| `qos statistics workload characteristics show`、`qos statistics resource cpu show`、`qos statistics resource disk show`、`statistics aggregate show`、`statistics volume show`、`statistics vserver show`、`statistics lif show` の現行の引数と実行の可否 | 時間 | 検証用ファイルシステムでの読み取りの追加確認の承認（advanced 権限、読み取りのみ） | 各コマンドを `-iterations 1` で実行し、列と引数のエラーの有無を記録する。`statistics vserver` が `fsxadmin` のロールにあるかを `security login role show -role fsxadmin` で読む |
| tabular 形式の `statistics show` への移行 | 範囲外 | 読み取りの追加確認の承認。`fsxadmin` のロールで readonly の `statistics show -object` は限られた一覧 | `security login role show -role fsxadmin` で許可されたオブジェクトを読み、そのオブジェクトで `statistics show -object <object>` を実行する |
| LIF の Current Port の意味が、現行の構成でも 2021 年の資料の出力と同じか | 時間 | 検証用ファイルシステムでの読み取りの追加確認の承認 | `network interface show -fields curr-node,curr-port,service-policy` を読み、ポートと用途の対応を記録する |

---

### 関連ドキュメント

- [Domain — 性能](../README.md) — このモジュールのハブ
- [ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md) — CloudWatch で読めること
- [スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md) — 上限の位置と共有の単位
- [QoS の上限とバーストは、どのワークロードに効くのか](qos-ceiling-burst-use-cases.md) — QoS Max の列が大きいときの次の手
- [手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md) — 4 か所ある上限の切り分け
- [可観測性](../../observability/README.md) — 性能の数値をどの経路で取るかの選定
- [性能実測の所在マップ](../../../reference/performance-evidence-map.md) — 性能の実測がどの文書にあるか
- [知見の分類ポリシー](../../../evidence-policy.md)

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

## 自環境での確認手順

すべて読み取りです。設定を変える手順は含みません。遅いと分かっているボリュームについて、admin 権限で遅延の内訳を 10 回読み、advanced 権限でノードの流れを 5 回読みます。

```console
::> qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10
::> set -privilege advanced
::*> statistics show-periodic -interval 2 -iterations 5 -node <node>
::*> set -privilege admin
```

### 期待結果

`qos statistics volume latency show` は、各回の先頭に `-total-` の行、続いて対象のボリュームの行を表示し、Latency と、N-Blade から WAFL Resp までの列に us か ms の値が入ります。合計の大半を占める列を、上の「層ごとの遅延の読み方」の表と照らします。`statistics show-periodic` は、cpu avg から disk write までの列を 2 秒ごとに 5 行表示します。

## Read next

[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)
