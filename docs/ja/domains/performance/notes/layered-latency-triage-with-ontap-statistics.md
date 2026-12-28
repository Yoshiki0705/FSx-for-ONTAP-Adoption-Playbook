---
title: 遅い読み書きは、ONTAP の qos statistics volume latency show で、ディスク、capacity pool、QoS の上限などの列に分けて読める
lifecycle: [operate]
domains: [performance]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/qos-statistics-volume-latency-show.html
lang: ja
---

# 遅い読み書きは、ONTAP の qos statistics volume latency show で、ディスク、capacity pool、QoS の上限などの列に分けて読める

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、Amazon CloudWatch の指標から「このボリュームが遅い」と分かったあと、時間をどこで使っているかを知りたい読者に向けたノートです。ONTAP CLI の `qos statistics volume latency show` は、ボリュームの I/O 1 回あたりの平均遅延を、ディスク（Disk）、capacity pool（階層化されたデータを置く低コストの層。列名は Cloud）、QoS の上限（QoS Max）などの列に分けて表示します。このノートは、列の意味、値が大きいときに疑うもの、関連するコマンドと必要な権限を、NetApp と AWS の文書に沿って整理します。

## このノートで学べること

- `qos statistics volume latency show` の各列が何の遅延か、値が大きいときに何を疑うか
- 層ごとに統計を見るコマンドの使い分けと、実機で動いた権限、`statistics show-periodic` が非推奨であること

## このノートが答えないこと

- N-Blade、D-Blade、Network などの列の値を、ネットワークのどの区間の遅延かに結びつけること。NetApp のコマンドリファレンスは列の定義だけを書いており、対応づける根拠がないためです
- `statistics show-periodic` の `total recv`、`disk read`、`data sent` から、capacity pool と SSD のどちらから読んでいるかを判定する方法。階層化ポリシーを `All` にしたあとのローカルキャッシュからの読み取りの扱いは、ノート「[階層化ポリシー All のボリュームで、capacity pool の読み取りが 7 時間以上 0 のままだった観測と、その読み方](tiering-local-cache-hides-capacity-pool-reads.md)」の範囲です
- 各列の値の大小から性能の良し悪しを決める基準（負荷をかけた測定をしていないため）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

> **区分**: `documented`。列とコマンドの説明は NetApp の ONTAP コマンドリファレンス、性能の特性は AWS の FSx for ONTAP ユーザーガイドに基づきます（どちらも 2026-12-27 に全文を読みました）。NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月、[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下 Tech Deep Dive）の記述は、2023 年時点の記述として分けて書きます。

実機での確認は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドだけを実行したものです（各 1 回、負荷のない時間帯）。以降、この環境を「この検証用ファイルシステム」と書きます。

---

### 結論

遅延の層を分けるコマンドは、`qos statistics volume latency show` です。ボリュームごとに、I/O 1 回あたりの平均遅延を、合計（Latency）と、N-Blade、Cluster、D-Blade、Disk、QoS Max、QoS Min、NVRAM、Cloud、FlexCache などの列に分けて表示します（[NetApp: qos statistics volume latency show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-volume-latency-show.html)）。

このノートが読み方を書く列は、Disk、Cloud、QoS Max、QoS Min、FlexCache、Cluster、SM Sync、Susp CP の 8 つです。N-Blade、D-Blade、Network などの列は、NetApp の定義だけを書きます。

CloudWatch のボリュームの操作時間のメトリクスは、期間の平均を返し、どの層で時間を使ったかは分かりません（[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)）。CloudWatch で遅いと分かったボリュームについて、次にこのコマンドで、どの列が合計の大半を占めているかを読みます。

---

### 層ごとの遅延の読み方

値は I/O 1 回あたりの平均で、単位はマイクロ秒（us）かミリ秒（ms）です。結果は合計の遅延の順に並び、各回の先頭に全ボリュームの平均の行（`-total-`）が出ます（NetApp のコマンドリファレンス）。

次の表は、NetApp のコマンドリファレンス（以下「NetApp」）と、AWS の「Amazon FSx for NetApp ONTAP performance」（以下「AWS」）の記述に沿って、列を読みます。

| 列 | NetApp の定義 | 大きいときに疑うもの | 根拠 |
|---|---|---|---|
| Latency | I/O 1 回あたりの合計の遅延 | 下の列のどれが合計の大半を占めるかを見る | NetApp |
| Cluster | クラスタ内でつながったノード間の遅延 | ノード間の転送で時間を使っている | NetApp |
| Disk | Storage サブシステムの遅延 | キャッシュにないデータを SSD から読んでいる。AWS は、SSD の IOPS がキャッシュにないデータを読むときだけ使われると書いている | NetApp、AWS |
| QoS Max | QoS ポリシーグループの上限（ceiling）による遅延 | 上限に当たっている（[QoS の上限とバースト](qos-ceiling-burst-use-cases.md)） | NetApp |
| QoS Min | QoS ポリシーグループの下限（floor）に関連する遅延 | 下限を設定したワークロードがあるかを、`qos policy-group show` で確かめる。下限を設定していないボリュームでこの列が大きい理由は、NetApp の定義にない | NetApp |
| Cloud | オブジェクトストアの操作の遅延 | capacity pool から読んでいる。AWS は、capacity pool の遅延が数十ミリ秒、SSD がサブミリ秒と書いている | NetApp、AWS |
| FlexCache | FlexCache の操作の遅延 | 元のボリューム（オリジン）への読みを待っている | NetApp |
| SM Sync | SnapMirror Synchronous の操作の遅延 | そのボリュームに SnapMirror Synchronous の関係があるかを、`snapmirror show` で確かめる。同期の転送先への書き込みの待ちが入るかは、NetApp の定義になく、確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） | NetApp |
| Susp CP | CP（consistency point。書き込みをディスクへ確定する処理）に関連する理由で、WAFL（ONTAP のファイルシステム層）で待たされた I/O の遅延 | CP に関連する待ちが長い。原因（書き込みの量など）は、この列からは読めない | NetApp |
| Network | ネットワークのキューの遅延 | 定義だけを書く。ネットワークのどの区間かは、このノートでは扱わない | NetApp |
| NVRAM、VA、AVSCAN、Susp Other | NVRAM の転送、ボリュームのアクティベーション、ウイルススキャン、CP に関連しない理由で WAFL で待たされた I/O の遅延 | 定義だけを書く。値の読み方は、このノートでは扱わない | NetApp |

N-Blade、D-Blade、WAFL Resp の 3 列は、NetApp の定義が「サブシステムの遅延」「D-Blade の応答キューの遅延」と書くだけで、何が遅いのかを定義から読めません。このノートは、値の読み方を書きません。NetApp の例の出力では、合計 110.35 ms のうち 110.02 ms が N-Blade の列に出ています。この内訳は、このコマンドからは読めません。

Disk 列で疑う読み取りは、ファイルサーバーのメモリと NVMe のキャッシュにないデータの読み取りです。NVMe のキャッシュは、スループットキャパシティが小さい構成にはありません。AWS の performance ページの Single-AZ の表で、NVMe caching の列が「–」なのは、第 1 世代で 1,024 MBps 以下、第 2・第 3 世代で 768 MBps 以下です。この検証用ファイルシステム（128 MBps）は、この範囲に当たります。

主な引数は、`-node`（省略するとクラスタ全体）、`-rows`（表示する上位の数。既定 10、範囲 1〜20）、`-vserver` と `-volume`、`-iterations`（省略すると中断するまで繰り返す）、`-refresh-display`、`-show-flexgroup-as-constituents`（FlexGroup を構成ボリュームごとに表示するか）です。`-rows` と `-vserver` は同時に指定できません（この検証用ファイルシステムで `-vserver` と `-rows` を指定すると、エラーになりました）。

---

### コマンドの使い分け

| 見たいこと | コマンド | NetApp の記述の権限 | この検証用ファイルシステムで動いた権限 |
|---|---|---|---|
| ボリュームごとの遅延の内訳 | `qos statistics volume latency show` | admin（クラスタ管理者） | admin のまま動いた（列は advanced のときと同じ） |
| ノードの CPU、ネットワーク、ディスクの流れ | `statistics show-periodic` | advanced（非推奨） | advanced で動いた |
| QoS による遅延 | `qos statistics latency show`、`qos statistics performance show` | admin（クラスタ管理者） | advanced で動いた。admin では実行していない |
| ワークロードごとの IOPS、スループット、リクエストサイズ、読み取り比率、同時実行数 | `qos statistics workload characteristics show -iterations 1` | admin（クラスタ管理者） | admin で動いた。列は Workload、ID、IOPS、Throughput、Request Size、Read、Concurrency |
| aggregate、volume、vserver ごとの統計 | `statistics aggregate show`、`statistics volume show`、`statistics vserver show`（いずれも `-iterations 1`） | admin（`statistics aggregate show` と `statistics vserver show` はクラスタ管理者、`statistics volume show` はクラスタ管理者と Vserver 管理者） | 3 つとも admin で動いた。列は下の表 |
| lif ごとの統計 | `statistics lif show` | admin（クラスタ管理者と Vserver 管理者） | advanced で動いた（列は「実機での確認」の節）。admin では実行していない |
| QoS の CPU とディスクの使用 | `qos statistics resource cpu show -node <node>`、`qos statistics resource disk show -node <node>` | admin（クラスタ管理者） | admin で動いた。`-node` が必須（省略すると `"node" is a required field` で失敗する） |

「NetApp の記述の権限」の列は、各コマンドの NetApp のコマンドリファレンスの Availability の行です（2026-12-27 に読みました）。`qos statistics` と `statistics aggregate`、`statistics volume`、`statistics vserver`、`statistics lif` のコマンドは、いずれも admin 権限で使えると書かれています。advanced で動いたと書いたコマンドは、advanced が要るのではなく、advanced のまま実行しただけです。

Tech Deep Dive は、これらのコマンドの例として `statistics show-periodic -interval 2 -node <node>` と `statistics aggregate show -interval 5 -iterations 10` を挙げています。このうち `statistics show-periodic` は、現行の ONTAP で、`-interval 2 -iterations 2 -node <node>` の形で実行できました。`statistics aggregate show` は `-iterations 1` で実行できました（「実機での確認」の節）。`statistics lif show` は `-iterations 1` で実行できました（「実機での確認」の節）。Tech Deep Dive の例の引数（`-interval` など）は、実行していません。

`statistics aggregate show`、`statistics volume show`、`statistics vserver show` が、この検証用ファイルシステムで返した列は、次のとおりです。Bps はバイト毎秒、Latency の単位（us）はマイクロ秒です。

| コマンド | 返した列 |
|---|---|
| `statistics aggregate show` | Aggregate、Node、Total Ops、Read Ops、Write Ops、Read (Bps)、Write (Bps)、Latency (us) |
| `statistics volume show` | Volume、Vserver、Aggregate、Total Ops、Read Ops、Write Ops、Other Ops、Read (Bps)、Write (Bps)、Latency (us) |
| `statistics vserver show` | Vserver、Total Ops、Read Ops、Write Ops、Other Ops、Read (Bps)、Write (Bps)、Latency (us) |

`statistics aggregate show` の一覧には、ノードのルートアグリゲート 2 つ（名前は `aggr0_` で始まる）と、データ用のアグリゲート 1 つが出ました。

`qos statistics resource cpu show -node <node>` の列は Policy Group と CPU でした。`qos statistics resource disk show -node <node>` の列は Policy Group、Disk、Number of HDD Disks、Number of SSD Disks で、`Number of SSD Disks` の欄は 5 でした。NetApp のコマンドリファレンスは、このコマンドがハードディスクだけに対応すると書き、列名を Number of HDD Disks としています。この欄が SSD の本数を表すかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

権限は、2 つの別の仕組みで決まります。1 つ目は、コマンドが要求する権限レベル（admin か advanced）です。NetApp は、`qos statistics volume latency show` を admin の権限レベルのコマンドとして書いています。2 つ目は、`fsxadmin` のロールが各コマンドに許すアクセスです。この検証用ファイルシステムの `fsxadmin` のロールは、`qos` のディレクトリ全体を `all` で許可しています。`qos statistics` の各コマンドは、これに含まれます。

advanced の権限レベルが要るコマンドは、権限を上げて実行し、終わったら admin に戻します。権限を上げると、NetApp のサポートに指示されたときだけ使う権限だという警告と、続けるかの確認（y/n）が出ます。この手順では、読み取りのコマンド 1 本だけを実行して、すぐ `set -privilege admin` へ戻すので、`y` を入力します。

```console
::> set -privilege advanced
::*> statistics show-periodic -interval 2 -iterations 2 -node <node>
::*> set -privilege admin
```

`<node>` は、遅いボリュームを載せたアグリゲートを持つノードの名前です。`volume show -vserver <svm> -volume <vol> -fields node` で調べます（ノード名の一覧は `cluster show`）。AWS の Quotas のページは、HA ペアごとにアクティブなファイルサーバーが 1 台と書いています（脚注 7）。HA ペアのもう 1 台（スタンバイ）を指定すると、クライアントの読み取りの負荷を反映しない値が出ます。`-node` を省くと、NetApp のコマンドリファレンスによれば `cluster:summary`（クラスタ全体の合計）が表示されます。

`qos statistics volume latency show` は、admin の権限レベルのコマンドで、この検証用ファイルシステムでも admin のまま実行できました（列は advanced のときと同じです）。権限を上げる必要はありません。

```console
::> qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10
```

---

### `statistics show-periodic` の列と非推奨の注意

NetApp のコマンドリファレンスは、`statistics show-periodic` を非推奨とし、将来の ONTAP から削除されるかもしれないこと、代わりに tabular 形式の `statistics show` を使うことを書いています（[NetApp: statistics show-periodic](https://docs.netapp.com/us-en/ontap-cli/statistics-show-periodic.html)）。使えるのは、クラスタ管理者と Vserver 管理者の advanced 権限です。

| 列 | 意味（NetApp のコマンドリファレンスの定義） |
|---|---|
| cpu avg、cpu busy | CPU の使用 |
| total ops、nfs-ops、cifs-ops | 毎秒の操作の数 |
| pkts recv、pkts sent | 物理ポートのパケット数（毎秒） |
| total recv、total sent | 物理ポートのネットワーク通信量（KB/s） |
| data busy、data recv、data sent | データポートの使用の割合と通信量（KB/s） |
| cluster busy、cluster recv、cluster sent | クラスタポートの使用の割合と通信量（KB/s） |
| disk read、disk write | ディスクの読み書き（KB/s） |

主な引数は、`-node`、`-interval`（既定 1 秒）、`-iterations`（既定 0 で、中断するまで続く）、`-summary` です。このコマンドは、この検証用ファイルシステムの `fsxadmin` で実行できました（「実機での確認」の節）。tabular 形式の `statistics show -object` に、`statistics show-periodic` の列を読めるオブジェクトは、見つかっていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### CloudWatch と組み合わせた調べ方

AWS は、FSx for ONTAP の性能が、ネットワーク I/O、ファイルサーバーのキャッシュの大きさ、ディスク I/O の 3 つの特性で決まると書いています（[AWS: Amazon FSx for NetApp ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)）。このコマンドの Disk 列は、ストレージサブシステムの遅延で、読み取りでは、キャッシュにないデータを読む時間が主に入ります。Cloud 列は、capacity pool（オブジェクトストア）の操作の遅延です。

遅い読み書きを調べる順序は、次のとおりです。

1. 手元の値が何を測ったかを、[手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md)で切り分けます。
2. ファイルシステムとボリュームの上限の位置を、[スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md)で確かめます。
3. CloudWatch で遅いボリュームを見つけます（[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)）。
4. そのボリュームを、`qos statistics volume latency show` で層に分けます。
5. QoS Max の列が大きいなら、[QoS の上限とバースト](qos-ceiling-burst-use-cases.md)で上限の設定を見直します。

---

### Tech Deep Dive と現行の文書の差

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 現行の記述の出典 |
|---|---|---|
| `set advanced` で使える `statistics show-periodic` を、性能を見るコマンドとして紹介（330 ページ）。`qos statistics volume latency show` の例も 336 ページにある（列は Network、Cluster、Data、Disk など） | `statistics show-periodic` は非推奨で、将来の ONTAP から削除されうる。tabular 形式の `statistics show` を使う。`qos statistics volume latency show` の現行の列は、Network、D-Blade、N-Blade などを含み、336 ページの列と違う | NetApp: statistics show-periodic、qos statistics volume latency show（2026-12-27 に読んだ） |

---

### 実機での確認

環境: この検証用ファイルシステム（東京リージョン `ap-northeast-1`、第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3）。`fsxadmin` で、2026-12-27 に読み取りのコマンドだけを実行しました（各 1 回）。

- `set -privilege advanced` のあと、`statistics show-periodic -interval 2 -iterations 2 -node <node>` が動きました。列は cpu avg、cpu busy、cpu total、total ops、nfs-ops、cifs-ops、fcache ops、pkts recv と sent、total recv と sent、data busy、data recv と sent、cluster busy、cluster recv と sent、disk read と write でした。cpu total と fcache ops 以外は、NetApp のコマンドリファレンスの列の名前と同じです
- advanced 権限と admin 権限のどちらでも、`qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 1` が動きました。列は Workload、ID、Latency、N-Blade、Cluster、D-Blade、Disk、QoS Max、QoS Min、NVRAM、Cloud、FlexCache、SM Sync、VA、AVSCAN、Network、Susp CP、Susp Other、WAFL Resp で、NetApp のコマンドリファレンスと同じでした
- advanced 権限で、`qos statistics volume latency show -vserver <svm> -iterations 1 -rows 3` を実行すると、`Field "-rows" cannot be used with field "-vserver".` のエラーになりました
- advanced 権限で、`qos statistics latency show -iterations 1`（列は Policy Group から WAFL Resp）と `qos statistics performance show -iterations 1`（Is Adaptive? と Is Shared? の列を含む）も動きました
- admin 権限で、`qos statistics workload characteristics show -iterations 1`、`statistics aggregate show -iterations 1`、`statistics volume show -iterations 1`、`statistics vserver show -iterations 1` が動きました。`qos statistics resource cpu show` と `qos statistics resource disk show` は、`-node` を付けないと `"node" is a required field` で失敗し、`-node <node>` を付けると動きました。列は「コマンドの使い分け」の節に書きました
- advanced 権限で `statistics lif show -iterations 1` が動きました。列は LIF、Vserver、Recv Packet、Recv Data (Bps)、Recv Errors、Sent Packet、Sent Data (Bps)、Sent Errors、Current Port でした。Current Port の `e0e` がデータとクラスタ間の LIF、`e0a` が管理用の LIF で、Tech Deep Dive の 334 ページ（2021 年の出力）の記述（`e0e` が利用者の使う LIF、`e0a` と `e0b` が内部動作用）と一致しました。
- advanced 権限で、`statistics catalog object show` と `statistics catalog counter show` を読みました。`fsxadmin` のロールが `statistics show -object` で許可した名前のうち、`buf_bufstats`、`buf_qtype`、`waflremote`、`readahead` は「There are no entries matching your query.」で、この検証用ファイルシステムのカタログにありませんでした。`ext_cache`（WAFL External Cache、NVMe のキャッシュ）と `ext_cache_obj` はあり、`ext_cache_obj` のカウンターには `hit`、`miss`、`hit_percent`、`disk_reads_replaced` などがあります。`volume` オブジェクトに、名前に `cloud` や `bin1` を含むカウンターはありませんでした。capacity pool への GET を数えるカウンターは、探した範囲では見つかっていません。第 1 世代の 128 MBps には NVMe キャッシュがない（AWS の Performance のページ）ので、`ext_cache_obj` が意味を持つのは NVMe キャッシュのある構成です
- `security login role show -role fsxadmin` の出力で、`fsxadmin` のロールが各コマンドに許すアクセスを読みました。`statistics show-periodic`、`statistics aggregate`、`statistics lif`、`statistics volume show` は `readonly` でした。`statistics show -object` は、対象のオブジェクトを限った一覧で `readonly` でした。`qos` のディレクトリ全体は `all` で許可されていました

負荷のない時間帯の値です。cpu avg は 8% と 21%、`qos statistics volume latency show` の `-total-` は 0 ms、`qos statistics performance show` の `_System-Work`（ONTAP の内部ワークロード名）は 107 IOPS、6.13 KB/s、0 ms でした。値の大小は解釈に使いません。1 回の観測です。再現の確認は、[測っていないこと](#測っていないこと)の表の最初の行にあります。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 負荷をかけたときの各列の値と、実機での再現 | 予算 | 専用のクライアント 1 台と、一定の負荷（fio など）を実行する承認 | 負荷の最中に `qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10` を読み、合計の大半を占める列を記録する。同じ手順を 2 回以上繰り返す |
| SM Sync 列に、同期の転送先への書き込みの待ちが入るか | 予算 | SnapMirror Synchronous の関係を持つボリュームを置ける検証用ファイル 2 つの作成と、費用の承認 | 書き込み負荷の最中に `qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10` を読み、SM Sync 列が 0 から変わるかを記録する |
| `qos statistics resource disk show` の `Number of SSD Disks` の欄が、ノードの SSD の本数を表すか | 時間 | `fsxadmin` で読み取りのコマンドを実行できること。変更の承認は要らない | `qos statistics resource disk show -node <node>` の欄の値を読み、同じノードのディスクの本数と比べる |
| `statistics show-periodic` の `disk read` などに相当する値を読める、tabular 形式の `statistics show -object <オブジェクト>` のオブジェクト | 時間 | `fsxadmin` のロールが許可した一覧のうち、探したのは `object_store*`（S3 クライアント向けの `object_store_server` 系の 9 件だけ）、`bufcache`、`buf_bufstats`、`buf_qtype`、`waflremote`、`readahead`（いずれも該当なし）、`ext_cache*`（NVMe キャッシュ。128 MBps の構成には対象がない）。残りの名前は `statistics catalog counter show -object <名前>` で読めること。読み取りだけで、変更の承認は要らない（2026-12-27、各 1 回） | 条件が満たされたら、そのオブジェクトで `statistics show -object <オブジェクト>` を実行し、列と値を `statistics show-periodic` の `disk read` などと比べる。それまでは `statistics show-periodic` を使う |

---

### 参照した一次情報

2026-12-27 に、次の NetApp のコマンドリファレンスの各ページの Availability の行まで読みました。

- [qos statistics latency show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-latency-show.html)、[qos statistics performance show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-performance-show.html)、[qos statistics workload characteristics show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-workload-characteristics-show.html)
- [qos statistics resource cpu show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-resource-cpu-show.html)、[qos statistics resource disk show](https://docs.netapp.com/us-en/ontap-cli/qos-statistics-resource-disk-show.html)
- [statistics aggregate show](https://docs.netapp.com/us-en/ontap-cli/statistics-aggregate-show.html)、[statistics volume show](https://docs.netapp.com/us-en/ontap-cli/statistics-volume-show.html)、[statistics vserver show](https://docs.netapp.com/us-en/ontap-cli/statistics-vserver-show.html)、[statistics lif show](https://docs.netapp.com/us-en/ontap-cli/statistics-lif-show.html)
- [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)（脚注 7、HA ペアごとのアクティブなファイルサーバー）

---

### 関連ドキュメント

- [Domain — 性能](../README.md) — このカテゴリの目次
- [ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md) — CloudWatch で読めること
- [スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md) — 上限の位置と共有の単位
- [QoS の上限とバーストは、どのワークロードに効くのか](qos-ceiling-burst-use-cases.md) — QoS Max の列が大きいときの次の手
- [手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md) — 4 か所ある上限の切り分け
- [可観測性](../../observability/README.md) — 性能の数値をどの経路で取るかの選定
- [性能実測の所在マップ](../../../reference/performance-evidence-map.md) — 性能の実測がどの文書にあるか
- [知見の分類ポリシー](../../../evidence-policy.md)

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

## 自環境での確認手順

すべて読み取りです。設定を変える手順は含みません。遅いと分かっているボリュームについて、admin 権限のまま遅延の内訳を 10 回読み、ボリュームを載せたノードの名前を調べます。続いて advanced 権限でそのノードの流れを 5 回読み、最後に admin 権限へ戻します。

```console
::> qos statistics volume latency show -vserver <svm> -volume <vol> -iterations 10
::> volume show -vserver <svm> -volume <vol> -fields node
::> set -privilege advanced
::*> statistics show-periodic -interval 2 -iterations 5 -node <node>
::*> set -privilege admin
```

### 期待結果

`qos statistics volume latency show` は、各回の先頭に `-total-` の行、続いて対象のボリュームの行を表示し、Latency と、N-Blade から WAFL Resp までの列に us か ms の値が入ります。合計の大半を占める列を、上の「層ごとの遅延の読み方」の表と照らします。`statistics show-periodic` は、cpu avg から disk write までの列を 2 秒ごとに 5 行表示します。

## Read next

[ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md)
