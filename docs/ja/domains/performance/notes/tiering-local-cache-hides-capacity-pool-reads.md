---
title: 階層化ポリシー All のボリュームで、capacity pool の読み取りが 7 時間以上 0 のままだった観測と、その読み方
lifecycle: [design, operate]
domains: [performance, cost]
evidence: field-observation
source: https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf
lang: ja
---
# 階層化ポリシー All のボリュームで、capacity pool の読み取りが 7 時間以上 0 のままだった観測と、その読み方

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

## 結論

**階層化ポリシー `All` のボリュームに書き込んだデータを、書き込みの完了から 7 時間以上あとに NFS で読み続けても、Amazon CloudWatch の `CapacityPoolReadOperations`（ボリュームが capacity pool から読んだ操作の数）は 0 のままでした。** capacity pool は、階層化されたコールドデータを置く低コストの層です。このとき測った読み取りの遅延は、capacity pool から読んだ値ではないので、コールドデータの読み取り性能として使えません。

同じ検証用ファイルシステムで 2026-12-25 に測った `All` の読み取り遅延（[階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）とは、結果が食い違っています。その測定の時間帯の `CapacityPoolReadOperations` を、2026-12-27 に CloudWatch の 1 分値で読み直しました。7 つの操作のうち 6 つの 1 分間は、`All` と `never` のボリュームで 68〜467 回の読み出しがあり、画像を読む操作の 1 分間だけ 0 でした。2 日の結果が分かれた理由は分かっていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

**同じ仕様で新しく作った専用のファイルシステムでは、最初の読み取りから capacity pool を読みました（2026-12-28、1 回の測定）。** `All` のボリュームに 40 MiB のファイル 240 本を書き、約 4 分で階層化が済んだ直後の読み取りで、`CapacityPoolReadOperations` が 0 より大きくなりました。SSD 層を別のデータで上書きする操作は要りませんでした。このファイルシステムで、capacity pool から読んだときの値は次のとおりです（条件と対照は[新しいファイルシステムでの測定](#新しいファイルシステムでの測定)）。

| 読み方 | capacity pool から（`All`） | SSD から（`None`、対照） |
|---|---|---|
| NFS、4 KiB ランダム読み取り、1 本ずつ順に（20 ファイル、各 200 回）の遅延の平均 | 39.4 ms | 中央値 0.81 ms |
| NFS、1 MiB 単位の順次読み取り（20 ファイル、各 40 MiB）の速度の平均 | 123 MB/s | 390 MB/s |
| S3 Access Points、64 KiB の範囲指定 `GetObject`（20 オブジェクト、各 20 回）の遅延の平均 | 114 ms | 50 ms |
| S3 Access Points、40 MiB の `GetObject`（20 オブジェクト）の速度の平均 | 72 MB/s | 94 MB/s |

7 時間以上 0 のままだった観測は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループット容量 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-26 に 1 回だけ取りました。以降、このファイルシステムを「この検証用ファイルシステム」と呼びます。新しく作った専用のファイルシステムは「専用のファイルシステム」と呼んで、区別します。

この検証用ファイルシステムの読み取りが、SSD 層に残ったブロックと、ファイルサーバーのメモリキャッシュのどちらから出たかは、区別できていません。専用のファイルシステムで同じことが起きなかった理由も分かっていません。説明は 2 つあります。

1. NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 114〜116 ページと 381 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）は、階層化したあとも SSD 層に残ったブロックが読み取りに使われると書いています。
2. AWS の Performance ページは、ファイルサーバーが読み取りをメモリと NVMe の 2 層でキャッシュすると書いています。この検証用ファイルシステム（128 MBps）は、メモリが 16 GB で、NVMe キャッシュがありません。観測の終わりのデータ量は、capacity pool 側 359.1 MB と SSD 層 9.62 MB の合計約 369 MB で、16 GB に収まります。そのため、読み取りがメモリから出た可能性を除けません。

capacity pool から読んでいるかどうかは、次の 2 つで見分けます。

1. Amazon CloudWatch のボリュームのメトリクス `CapacityPoolReadOperations` を、1 分ごとの値で見る。0 の分は、capacity pool から読まれていません。
2. ONTAP の `statistics show-periodic`（権限レベル advanced。`set -privilege advanced` で切り替える）で、`total recv`、`disk read`、`data sent` の 3 つの列を同時に見る（読み方は[見分け方](#見分け方)）。

SSD 層やキャッシュから読まれることは、読み取りの遅延の面では利点です。問題になるのは、コールドデータの読み取り性能を測る、または見積もるときだけです。

> **区分**: `field-observation`。`CapacityPoolReadOperations` が 0 のままだった観測は、東京リージョンの検証用ファイルシステムでの 1 回です。書いた総量は 376,569,856 バイトです。CloudWatch の 5 分値と 1 時間値、30 分おきの NFS の読み取り 12 回の時刻と遅延（5.4〜43.4 ms）は、非公開の検証記録に残しています。再現していません。階層化と読み取りの動作の説明は、Tech Deep Dive（2023 年時点の ONTAP の記述）と AWS のユーザーガイドに基づきます（`documented`）。

---

## Tech Deep Dive と AWS の記述

Tech Deep Dive は 2023 年時点の ONTAP の説明です。現行の AWS の記述とは分けて読みます。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の階層化されたデータの読み取りについて、次のように書いています。

- capacity pool（Tech Deep Dive の用語では「キャパシティ層」）のデータを読むとき、対象のブロックが SSD 層（Tech Deep Dive の用語ではプライマリ層）に残っていれば、そのブロックを読み取りに使います（114〜116 ページ）。
- 階層化ポリシー `Auto` だけでなく `All` でも、階層化したあとに SSD 層へデータが残り、読み取りに使われることがあります（381 ページ）。Tech Deep Dive はこの動作を「階層化のローカルキャッシュ機能」と呼びます。
- Tech Deep Dive は、残ったデータが「Used」に数えられないと書いています。どの画面やコマンドの Used かは、書かれていません。
- 階層化ポリシー `Auto` の読み取りでは、capacity pool から GET（S3 のオブジェクト取得）で取得したコールドブロックが、ランダムリードのときだけ SSD 層に戻ってホットデータになります（115 ページ）。
- `All` は、読んでもコールドのままで SSD 層へ書き戻さないと、AWS の Volume storage capacity ページが書いています。
- capacity pool は 4 MB のオブジェクトで保存されます。GET で取得する大きさは 4 KB〜256 KB（Tech Deep Dive の表記は 4K〜256K）で、4 MB のオブジェクト全体を戻すとは限りません。オブジェクトの中の有効なブロックの割合が一定以下（Tech Deep Dive は割合を示していません）になると、ONTAP は新しい 4 MB オブジェクトを作って元のオブジェクトを削除します（デフラグ。115 ページ）。
- SSD 層に戻ったブロックは、一定期間アクセスされないとコールドと判定する処理（cooling scanner）の対象になり、再びコールドになれば、再度階層化されます（116 ページ）。
- Tech Deep Dive は、測りたいデータの階層化が済んだあと、SSD 層の容量（1,024 GiB。Tech Deep Dive は 1 TB と書く）と同じ量の別のデータを書いて、測りたいデータを SSD 層から追い出して初めて、capacity pool 本来の読み取り性能を測れる、と書いています（381 ページ）。

現行の AWS の記述は、次のとおりです。

- [Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html): `CapacityPoolReadOperations` と `CapacityPoolReadBytes` が、CloudWatch のボリュームのメトリクスにあります。書き込みの直後は、ONTAP が整合性確認のために capacity pool を読むので、書き込みのあとにも読み取りが出ます。
- [Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html): `All` は、データを読んでもコールドのままで SSD 層へ書き戻さない、と書いています。取得ポリシーは `default`、`never`、`on-read`、`promote` の 4 つです。仕様は[FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)にあるので、ここでは繰り返しません。
- [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html): ファイルサーバーの読み取りキャッシュは、メモリと NVMe の 2 層です。NVMe キャッシュの容量は、世代、リージョン、スループット容量で変わります。第 1 世代 Single-AZ のファイルシステムのうち、米国東部（オハイオ、バージニア北部）、米国西部（オレゴン）、欧州（アイルランド）以外のリージョン（東京を含む）では、NVMe キャッシュ（3,600 GB）があるのはスループット容量 2,048 MBps のときだけです。128〜1,024 MBps には NVMe キャッシュがありません。メモリは、128 MBps で 16 GB です。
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

`set -privilege advanced` を実行すると、NetApp のサポートに指示されたときだけ使う権限だという警告と、続けるかの確認（y/n）が出ます。この手順では、読み取りのコマンド 1 本だけを実行して、すぐ `set -privilege admin` へ戻すので、y を入力します。`<node>` は、対象のボリュームを載せたアグリゲートを持つノードです。`volume show -vserver <svm> -volume <vol> -fields node` で調べます。HA ペアのもう 1 台（スタンバイ）の値は、クライアントの読み取りの負荷を反映しません。`-node` を省くと、NetApp のコマンドリファレンスによれば `cluster:summary`（クラスタ全体の合計）が表示されます。`-iterations 30` は、2 秒間隔で 30 回（約 60 秒）表示して止まります。途中で止めるときは Ctrl-C を押します。終わったら `set -privilege admin` で権限を戻します。

Tech Deep Dive の 381 ページは、SSD 層に残ったブロックで読まれている判定を、次の 3 つの列で示しています。数値の閾値は書かれていません（表の「低い」「高い」「同程度」は、Tech Deep Dive の言葉で、閾値を示していません）。

| 列 | 何の値か（NetApp のコマンドリファレンス） | Tech Deep Dive が、SSD 層に残ったブロックで読まれていると判定する値 |
|---|---|---|
| `total recv` | 物理ポートで受信した通信量（KBps） | 低い。capacity pool から読んでいないため |
| `disk read` | ディスクから読んだ量（KBps） | 高い。SSD から読んでいるため |
| `data sent` | データポートで送信した通信量（KBps） | `disk read` と同程度。SSD から読んだデータを、そのままクライアントへ返しているため |

`statistics show-periodic` は、この検証用ファイルシステムで、`fsxadmin` のロールの advanced 権限で実行できました。読み取りのコマンドだけを、2026-12-27 に各 1 回実行しました。3 つの列が、capacity pool から読んでいるときにどう出るかは、読み取りの負荷をかけて確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 1 回の観測

この検証用ファイルシステムで、2026-12-26 に、階層化ポリシー `All` のボリュームへデータを書いて読みました。1 回の観測で、一般化しません。

- 階層化が進んだあとに ONTAP の `volume show-footprint` を見ると、capacity pool 側（ONTAP の表示名は `FSxFabricpoolObjectStore`）が 359.1 MB、SSD 層が 9.62 MB でした。
- そのボリュームの `CapacityPoolReadOperations` は、書き込みの完了から 7 時間以上あとに始めた読み取りの間、0 のままでした（書き込み中の値は読んでいません）。NFS の読みと、FSx for ONTAP の S3 Access Points の GET のどちらも同じでした。1 MiB の NFS 読みの遅延は、1 回ずつ 5〜43 ms でした。
- ボリュームのオフラインとオンライン、アンマウントとマウント、別のボリュームへの 20 GB 以上の読み書き、ランダム読み、放置のどれでも、`CapacityPoolReadOperations` が 0 のままである状態は変わりませんでした。

この観測は、Tech Deep Dive の記述（階層化したあとも SSD 層にデータが残り、読み取りに使われる）と矛盾しません。ただし、観測だけでは、読み取りが SSD 層に残ったブロックから出たことを示せません。個々のブロックの所在を見ていないためです。ファイルサーバーのメモリキャッシュから出た可能性も、区別できていません。`volume show-footprint` の SSD 層の 9.62 MB には、SSD 層に残ったブロックは含まれない可能性があります（Tech Deep Dive の 381 ページは、残ったデータが「Used」に数えられないと書いています）。確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

2026-12-25 の測定（[階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）では、別のボリュームへ 20 GB 以上（リンク先の表記）を書いて読み戻し、ファイルサーバーのキャッシュを追い出してから、`All` のボリュームを読みました。動画 3 本の各 4 か所を 1 MiB ずつ読む 12 回の読み取りは、全体で 1,748.9 ms（1 回の測定）でした。テキスト 2 本を 64 KiB でランダムに 200 回読む読み取りは、全体で 5,690.0 ms（1 回の測定）でした。この 2 つの操作の 1 分間には、2026-12-27 に読み直した `CapacityPoolReadOperations` で capacity pool の読み出しがあったので、capacity pool から読んだ値と考えています。2 つの結果の差の理由は分かっていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Tech Deep Dive の例と同じ 1,024 GiB を別のデータで上書きして、測りたいデータを SSD 層から追い出す確認は、他の検証と共用のこのファイルシステムでは、他の利用者の性能に影響するので、行っていません。代わりに、専用のファイルシステムを作って測りました（次の節）。

---

## 新しいファイルシステムでの測定

2026-12-28 に、測定のためだけに新しいファイルシステムを作り、測ったあとに削除しました。1 回の測定で、一般化しません。

| 項目 | 値 |
|---|---|
| ファイルシステム | 東京リージョン（ap-northeast-1a）、第 1 世代 Single-AZ（`SINGLE_AZ_1`）、SSD 1,024 GiB、スループット容量 128 MBps。他のデータを置かない |
| ボリューム | `kvc_data`（階層化ポリシー `All`）、`kvc_ssd`（`None`、SSD から読む対照）、`kvc_flush`（`All`、SSD 層を上書きするためのボリューム）。ストレージ効率化は無効 |
| データ | 乱数で作った 40 MiB のファイル 240 本を、`kvc_data` と `kvc_ssd` に同じ名前で書いた。どのファイルも、測定の中で最初に読むまで一度も読んでいない |
| クライアント | 同じサブネットの Amazon EC2 m6i.large（Amazon Linux 2023）1 台 |
| NFS | NFS 4.1。`rsize` と `wsize` の要求は 1 MiB で、SVM の既定（`tcp-max-xfer-size` 65,536）により 64 KiB で決まった。読み取りは `O_DIRECT` |
| S3 Access Points | `kvc_data` と `kvc_ssd` に 1 つずつ付けた。ファイルシステムの ID は UNIX の `root`。インターネットからのアクセスを許すネットワーク設定（既定）で、`GetObject` はクライアントのインスタンスロールで署名した |

測定の流れと、そのとき capacity pool から読まれたかは、次のとおりです。capacity pool から読まれたかは、`kvc_data` の 1 分ごとの `CapacityPoolReadOperations` と `CapacityPoolReadBytes`（Amazon CloudWatch）で確かめました。`kvc_ssd` の `CapacityPoolReadOperations` は、測定の間ずっと 0 でした。

| 段階 | 起きたこと |
|---|---|
| 書き込みと階層化 | 240 本（9.4 GiB）を約 76 秒で書いた。約 4 分後には、`kvc_data` の capacity pool 側の `StorageUsed` が 9,600 MiB、SSD 層が 210 MiB になった |
| 最初の確認の読み取り | 階層化の直後に、1 本を順次読み取り、1 本を 4 KiB でランダムに読んだ。その 1 分間の `CapacityPoolReadBytes` は 43,125,216 バイトで、読んだ量（約 42.7 MB）とほぼ同じだった |
| SSD 層の上書き | `kvc_flush` に乱数のデータを 80 MB/s に絞って 100 GiB 書いた。書き終えたときの SSD の使用率は 5.26%。100 GiB の時点の確認の読み取りは、最初の確認の値と同じ水準だった（4 KiB のランダム読み取りの平均 32.7 ms と 36.0 ms） |
| 主な読み取り | 4 つの読み方で、まだ読んでいないファイルを 20 本ずつ読んだ。値は[結論](#結論)の表 |
| 10 分後の読み直し | 主な読み取りで最初に読んだ 5 本を、同じ読み方でもう一度読んだ |

最初の確認の読み取りで capacity pool から読んだので、Tech Deep Dive の例の 1,024 GiB の上書きは、100 GiB で打ち切りました。この専用のファイルシステムでは、上書きをしなくても、capacity pool の読み取りを測れたからです。1,024 GiB をすべて上書きしたときに値が変わるかは、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

読んだ量と、capacity pool から読まれた量は、合計で合いました。最初の確認の読み取りから最後までの `kvc_data` の `CapacityPoolReadBytes` の合計は約 2,031 MB でした。一方、`kvc_data` を最初に読んだすべての読み取りと、NFS での読み直しを足した量は約 2,020 MB です。CloudWatch の 1 分の区切りは、クライアントが記録した時刻と最大で 1 分ずれていたので、1 分ごとではなく、時間の幅をとった合計で比べました。

1 回の capacity pool の読み取りの大きさ（`CapacityPoolReadBytes` を `CapacityPoolReadOperations` で割った値）は、4 KiB のランダム読み取りの間は約 4 KiB、順次読み取りの間は、NFS でも S3 Access Points の 40 MiB の `GetObject` でも約 160 KB でした。Tech Deep Dive が書く GET の単位（4 KB〜256 KB）の範囲に入っています。

10 分後の読み直しでは、NFS と S3 Access Points で結果が分かれました。

| 読み方 | 10 分後の読み直し（5 本） | capacity pool から読まれたか |
|---|---|---|
| NFS（1 MiB 単位の順次読み取りと、4 KiB ランダム読み取り） | 4 KiB の遅延の平均 34.0 ms、順次読み取りの速度の平均 162 MB/s（対照は 0.71 ms と 537 MB/s） | 読まれた。その 1 分間の `CapacityPoolReadBytes` 約 209 MB は、NFS の読み直しの量（約 214 MB）とほぼ同じ |
| S3 Access Points（40 MiB の `GetObject` と、64 KiB の範囲指定 `GetObject`） | 64 KiB の遅延の平均 49.4 ms、40 MiB の速度の平均 88 MB/s（対照は 53.1 ms と 83 MB/s） | 読まれなかった。S3 Access Points の読み直しの量（約 216 MB）は、ボリュームの読み取り（`DataReadBytes`）には出たが、`CapacityPoolReadBytes` は約 1.5 MB だった |

`All` のボリュームは、読んだデータをコールドのまま残し、SSD 層へ書き戻さないと、AWS の Volume storage capacity ページが書いています。`kvc_data` の SSD 層の `StorageUsed` も、測定の前後で 210 MiB から 217 MiB に増えただけでした。そのため、S3 Access Points の読み直しがどこから返ったかは、CloudWatch の値からは分かりません。この専用のファイルシステムには `fsxadmin` のパスワードを設定せず、ONTAP の CLI を使っていないので、`volume show-footprint` と `statistics show-periodic` も読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この節の値は、EFS の測定とはクライアントも読み方も違うので、EFS の値とは並べません。EFS、FSx for ONTAP、S3 標準を同じ読み方で並べた値は、[同じ 7 つの読み方での比較](cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md#測定の組み合わせ)にあります。

> **区分**: `field-observation`。専用のファイルシステムで 1 回測りました。読み取りごとの時刻と値、1 分ごとの CloudWatch の値は、非公開の検証記録に残しています。リソースは、測定のあとにすべて削除したことを読み戻して確かめました。

---

## 自環境での確認手順

1. 第 2・第 3 世代のファイルシステムでは、NVMe キャッシュが有効かを、ONTAP の `system node external-cache show -node * -fields is-enabled` で読み、測定の記録に残す。
2. 対象のボリュームの階層化ポリシーが `All` であることと、書き込みから十分に時間がたって階層化が済んでいることを、ONTAP の `volume show-footprint` で確認する。
3. 読み取りを実行しながら、CloudWatch で `CapacityPoolReadOperations` を 1 分ごとの値で見る。
4. 同じ時間に、ONTAP で `statistics show-periodic` を実行し、`total recv`、`disk read`、`data sent` を見る（コマンドと権限の戻し方は[見分け方](#見分け方)）。
5. `CapacityPoolReadOperations` が 0 のままで、`disk read` が `data sent` と同程度なら、その読みの遅延は、SSD 層かキャッシュから読んだ値の可能性があり、コールドデータの値としては使えません。`total recv` の列は、capacity pool から読んでいるときの値を測っていないので（確かめる条件は[測っていないこと](#測っていないこと)の表）、判定には使いません。
6. コールドデータの読み取り性能を測るときは、`CapacityPoolReadOperations` が 0 より大きいことを確かめてから、遅延を記録します。
7. 読んだ量と `CapacityPoolReadBytes` の合計を、数分の幅で比べます。CloudWatch の 1 分の区切りは、クライアントの時刻と最大で 1 分ずれます。
8. 他のデータを置いたファイルシステムで capacity pool の読み取りが 0 のままなら、他のデータを置かない新しいファイルシステムで同じ手順を試します。専用のファイルシステムでは、最初の読み取りから capacity pool を読みました（[新しいファイルシステムでの測定](#新しいファイルシステムでの測定)）。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| SSD 層の容量分（1,024 GiB）をすべて別のデータで上書きしたときに、専用のファイルシステムの値が変わるか | 予算 | 専用の FSx for ONTAP ファイルシステム（SSD 容量 1,024 GiB 以上）と、1,024 GiB の書き込みの費用の承認。他の検証と共用しないこと（共用すると、他の利用者の性能に影響する）。専用のファイルシステムでは、100 GiB の上書きの前後で値が変わらなかったので、100 GiB で打ち切った | 階層化ポリシー `All` のボリュームに、SSD の使用率を見ながら 1,024 GiB を別のデータで上書きしたあと、[新しいファイルシステムでの測定](#新しいファイルシステムでの測定)と同じ 4 つの読み方で、まだ読んでいないファイルを読む |
| 専用のファイルシステムで、S3 Access Points の 10 分後の読み直しがどこから返ったか | 時間 | `fsxadmin` のパスワードを設定した専用のファイルシステムで、ONTAP の CLI が使えること | S3 Access Points で読んだ直後と 10 分後に、`volume show-footprint` と `statistics show-periodic` を読み、`CapacityPoolReadOperations` と並べる。NFS で読んだファイルと比べる |
| 第 2・第 3 世代で NVMe キャッシュが有効なとき、`All` のボリュームの読みがどう出るか | 予算 | 第 2 世代のファイルシステム 1 台の作成の費用の承認 | 階層化ポリシー `All` のボリュームを作って書き込み、NVMe キャッシュの有効と無効のそれぞれで、読み取りの遅延と `CapacityPoolReadOperations` を同時に記録する |
| GET の単位（4 KB〜256 KB）とデフラグの割合が、FSx for ONTAP で Tech Deep Dive と同じか | 時間 | `fsxadmin` が読める統計のオブジェクトのうち、探していない名前に、capacity pool（FabricPool）への GET を数えるカウンターがあること。探した範囲では見つかっていない（[統計オブジェクトの探索結果](#統計オブジェクトの探索結果)の節）。探索は読み取りのコマンドだけで、変更の承認は要らない | `statistics catalog object show` で名前を読み、`statistics catalog counter show -object <名前>` でカウンターを読む。見つかれば、capacity pool への読み取りを起こした直後に `statistics show -object <名前>` で読み、操作数とバイト数から 1 操作あたりの大きさを求めて、[階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)の CloudWatch の値（1 操作あたり約 4.4 KB と約 56 KB）と比べる。見つからなければ、CloudWatch の `CapacityPoolReadOperations` と `CapacityPoolReadBytes` の比だけが手段になる |
| 3 つの列（`total recv`、`disk read`、`data sent`）が、capacity pool から読んでいるときにどう出るか | 時間 | `All` のボリュームに、階層化後の読み取りの負荷をかけられる期間。他の利用者の性能に影響しない小さなボリュームで行えること | 読み取りの負荷をかけながら、`statistics show-periodic` の 3 つの値を同時に記録する |
| 2026-12-26 の観測で、読み取りが SSD 層に残ったブロックとファイルサーバーのメモリキャッシュのどちらから出たか | 技術的に難しい | メモリキャッシュのヒットと capacity pool への GET を分けて数えるカウンターが、`fsxadmin` で読めること。探した範囲では見つかっていない（[統計オブジェクトの探索結果](#統計オブジェクトの探索結果)の節）。NVMe キャッシュのヒットは `ext_cache_obj` で数えられるが、この検証用ファイルシステムの構成（128 MBps）には NVMe キャッシュがないので、この観測の切り分けには使えない | 条件が満たされたら、読み取りの前後でそのカウンターと `disk read` を記録し、キャッシュを追い出す操作（別のボリュームへの 20 GB 以上の読み書き）の前後を比べる |
| 2026-12-26 の観測と、2026-12-25 の測定と、2026-12-28 の専用のファイルシステムの測定の差の理由 | 時間 | 同じ構成で、書き込みから 7 時間以上、読み取りを繰り返せる期間。3 回のうち、capacity pool を読まなかったのは、他の検証と共用のファイルシステムの 2026-12-26 だけ | 同じ条件で書き込み、`CapacityPoolReadOperations` を 1 分ごとの値で読み続ける。キャッシュを追い出す操作の前後でも読む。共用のファイルシステムと専用のファイルシステムで、同じ手順を繰り返す |

---

## 統計オブジェクトの探索結果

統計のオブジェクトの探索は、この検証用ファイルシステムで 2026-12-27 に、advanced 権限で `statistics catalog object show` と `statistics catalog counter show` を各 1 回、読み取りのコマンドだけで行いました。`fsxadmin` のロールが `statistics show -object` で許可する名前から、次の名前を探しました。

| 探した名前 | 結果 |
|---|---|
| `object_store*` | 9 件。すべて `object_store_server` 系（`object_store_server`、`object_store_server_bucket`、`object_store_server_user_agents` と、それぞれの `:node` と `:vserver`）。NetApp の説明は「S3 クライアントが S3 プロトコルで使う Object Store Server の活動」で、FabricPool（capacity pool）への読み書きの統計ではない |
| `bufcache`、`buf_bufstats`、`buf_qtype`、`waflremote`、`readahead` | どれも「There are no entries matching your query.」で、該当のオブジェクトがない |
| `ext_cache`、`ext_cache_obj` | 存在する。WAFL External Cache（NVMe のキャッシュ）の統計で、`ext_cache_obj` のカウンターに `hit`、`miss`、`hit_percent`、`disk_reads_replaced` などがある。第 1 世代の 128 MBps には NVMe キャッシュがない（AWS の Performance ページ）ので、この検証用ファイルシステムでは意味を持たない。NVMe キャッシュのある構成で意味を持つ |
| `volume` オブジェクトのカウンター | `cloud` や `bin1` を含む名前のカウンターはない |

capacity pool への GET を数えるカウンターは、探した範囲では見つかっていません。メモリキャッシュのヒットを数えるカウンターも、探した範囲では見つかっていません。したがって、手段がないとは言えません。探していない名前が、ロールの許可の一覧にほかにも載っているからです。

---

## 参照した一次情報

| 論点 | 出典 | 読んだ日 |
|---|---|---|
| 読み取りのときの SSD 層の再利用、GET の単位、デフラグ、`All` でも使われるローカルキャッシュ、3 つの列による判定（2023 年時点の ONTAP） | NetApp『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 114〜116 ページと 381 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)） | 2026-12-27 |
| `CapacityPoolReadOperations`、`CapacityPoolReadBytes`、書き込み直後の読み取り | [AWS: Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html) | 2026-12-27 |
| `All` は読んでもコールドのまま。取得ポリシーの 4 つの値 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) | 2026-12-27 |
| 世代とリージョンごとの NVMe キャッシュとメモリの容量 | [AWS: Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) | 2026-12-27 |
| NVMe キャッシュの既定、無効化と確認のコマンド | [AWS: Managing the NVMe cache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/nvme-cache.html) | 2026-12-27 |
| `statistics show-periodic` の列の定義、非推奨、`-node` を省いたときの `cluster:summary` | [NetApp: statistics show-periodic](https://docs.netapp.com/us-en/ontap-cli/statistics-show-periodic.html) | 2026-12-27 |
| HA ペアごとにアクティブなファイルサーバーが 1 台であること | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) | 2026-12-27 |
| 統計のオブジェクトとカウンターの探索結果 | この検証用ファイルシステム（`statistics catalog object show`、`statistics catalog counter show`。advanced 権限、各 1 回） | 2026-12-27 |
| 新しいファイルシステムでの読み取りの値と、capacity pool の読み取りの操作数とバイト数 | 専用のファイルシステム（[新しいファイルシステムでの測定](#新しいファイルシステムでの測定)。1 回） | 2026-12-28 |

---

## 関連ドキュメント

- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md): ファイルサーバーのキャッシュを追い出してから `All` を読んだ結果（2026-12-25）
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md): 4 つのポリシーと取得ポリシーの仕様
- [階層化ポリシー All のデータの読み取り遅延と FSx for Windows の HDD の比較](tiering-all-and-hdd-compared-with-ssd.md): 同じ条件のテストで `All` の読み取り遅延を比べた結果。`All` の遅延の中央値は 25〜30 ms の水準
- [ボリュームの操作時間メトリクスから p99 は出せない](what-you-cannot-read-from-cloudwatch.md): CloudWatch の統計の読み方
- [性能実測の所在マップ](../../../reference/performance-evidence-map.md): 性能の実測結果がどの文書にあるかの索引
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)
