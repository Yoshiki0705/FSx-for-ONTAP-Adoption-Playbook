---
title: ONTAP の容量は、df が空きを、volume show-footprint が階層ごとの使用量を数え、論理容量の表示が used と空きの基準を変える
lifecycle: [operate, optimize]
domains: [cost, block-storage]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/volume-show-footprint.html
lang: ja
---
# ONTAP の容量は df が空きを、volume show-footprint が階層ごとの使用量を数え、論理容量の表示が used と空きの基準を変える

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)

---

## 結論

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の容量は、見たいことごとにコマンドを使い分けます。

- ボリュームがアグリゲート（aggregate。SSD の領域をまとめた単位）で使う領域の内訳と、階層（パフォーマンス層と容量プール層。容量プール層はオブジェクトストア側の階層）ごとの使用量は `volume show-footprint` です（bin0 がパフォーマンス層、bin1 が容量プール層の使用量）。
- アグリゲートの空きは `df -A`、ボリュームの空きは `df -V` です。
- 論理容量の表示（`is-space-reporting-logical`）は、ボリュームの used と空きを論理サイズ（重複排除と圧縮の前のサイズ）を基準に見せます。Tech Deep Dive には、SSD（プライマリ層）を小さく作り、そこへ 30 TB のシンプロビジョニングのボリュームを作った事例があります。データを書いていないのに、used が 27.6 TB と表示されました。`is-space-reporting-logical` を `true` にすると、used は 252 GB になります。プライマリ層の大きさは、Tech Deep Dive の 397 ページが 1024MiB、398 ページが 1024GiB と書き、一致しません。このオプションは既定で無効です。この検証用ファイルシステムでは、オンラインの読み書き可能なボリューム 8 本が、表示と制限の両方とも `false` でした。オフラインの 3 本は値が表示されませんでした（`-`）。

> **区分**: `documented`。出典は NetApp の ONTAP のドキュメント、AWS の文書、NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月。以下 Tech Deep Dive。[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）の 117〜118 ページと 397〜398 ページです。実機の読み取りの結果は、該当の箇所に環境を書きました。

**実機の環境**: 東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドだけを実行しました（各 1 回）。以降は「この検証用ファイルシステム」と呼びます。実行は `fsxadmin` で、最初の読み取りは advanced 権限に切り替えて行い、終わりに admin 権限へ戻しました。あとから、`df -A`、`df -V`、`volume show`、`storage aggregate show-space` を admin 権限のまま実行し、4 つとも実行できました。`volume show-footprint` は advanced 権限で実行し、admin 権限では実行していません。変更操作はしていません。

ブロックストレージの容量が SSD から LUN まで 3 か所で数えられることは、[容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md)が説明しています。このノートは、その数え方を ONTAP のどのコマンドで読めるかを説明します。数え方そのものの説明は、リンク先に任せます。

---

## 見たいことごとのコマンド

| 見たいこと | コマンド | 何を数えるか | 出典と確認の状況 |
|---|---|---|---|
| 階層ごとのボリュームの使用量 | `volume show-footprint -vserver <svm> -volume <vol>` | ボリュームがアグリゲートで使う領域の内訳。bin0 がパフォーマンス層（SSD）、bin1 が容量プール層 | NetApp のドキュメントと、Tech Deep Dive の 117 ページ。この検証用ファイルシステムで 1 回実行 |
| アグリゲートの空き | `df -A -h <aggr>` | アグリゲートの kbytes、used、avail、capacity。`.snapshot` の行が別に出る | Tech Deep Dive の 118 ページ。この検証用ファイルシステムで 1 回実行 |
| アグリゲートの領域の内訳 | `storage aggregate show-space`（Tech Deep Dive は `aggr show-space` と書く） | アグリゲートの領域の内訳 | Tech Deep Dive の記述。この検証用ファイルシステムで admin 権限のまま 1 回実行。出力の行は「実機の読み取り」に書く |
| ボリュームの空き | `df -V -h` | `/vol/<name>/` と `/vol/<name>/.snapshot` の行ごとの kbytes、used、avail、capacity | Tech Deep Dive の 118 ページ。この検証用ファイルシステムで 1 回実行 |
| ボリュームの論理的な使用量（CloudWatch） | `StorageUsed`（`StorageTier` と `DataType` の組み合わせ） | ボリュームの論理的な使用量。`DataType` が `Snapshot` の値は、スナップショットの予約（既定でボリュームの大きさの 5%）を含む | AWS の文書の Volume metrics（2026-12-27 に読んだ）。実機では読んでいない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| 論理容量の表示と制限の設定 | `volume show -fields is-space-reporting-logical,is-space-enforcement-logical` | 表示と制限のオプションの設定値 | NetApp のドキュメント。この検証用ファイルシステムで 1 回実行。オンラインの読み書き可能なボリューム 8 本は両方 `false`。オフラインの 3 本は値が表示されない（`-`） |

`StorageUsed` の `StorageTier` の値は `All`、`SSD`、`StandardCapacityPool` です（AWS の文書）。

---

## volume show-footprint の行の読み方

NetApp のコマンドリファレンスが説明する行のうち、容量の判断に関わるものです。

| 行 | 何を数えるか | 注意 |
|---|---|---|
| `Volume Data Footprint` | ボリュームに書かれたデータの合計。アクティブなファイルシステムのデータと、スナップショットが使うデータを含む | 予約された領域は含まない。予約ファイルがあると `volume show-space` の合計がこの行を超えうる |
| `Flexible Volume Metadata Footprint` | ボリュームのメタデータのために、アグリゲートで使うか予約した領域 | データの量とは別に増える |
| `Delayed Free Blocks` | ボリュームで解放と宣言したが、アグリゲートではまだ解放されていないブロック | 解放の処理は性能のためにまとめて行われるので、ファイルを消した直後は減らない。SnapMirror の宛先では 0 で、表示されない |
| `SnapMirror Destination Footprint` | SnapMirror の転送中に使う領域。受信データと、前の転送の遅延解放ブロックを含む | 転送の途中で一時的に増えうる |
| `Volume Guarantee` | ボリュームがアグリゲートで将来の書き込みのために予約した領域 | ボリュームの保証の種類で決まる |
| `Deduplication Footprint`、`File Operation Metadata` | 重複排除のメタファイルと、ファイルの移動とコピーに使うメタデータ | 容量の削減ではなく、機能が使う領域 |
| bin0、bin1 | bin0 がパフォーマンス層（SSD）、bin1 が容量プール層（オブジェクトストア）の使用量 | bin1 には、容量プール層へ移す前にステージされているブロックを含む |
| `Footprint Data Reduction by …`、`Total Footprint Data Reduction`、`Effective Total after Footprint Data Reduction` | 適応圧縮、コンパクション、容量プール層への移動による削減と、削減後の合計 | 請求ではなく ONTAP 内の使用量の話。課金の単位は[課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)にある |
| `Total Footprint` | NetApp のコマンドリファレンスは「この表のほかの行の合計」と書く | 実機の読み取りでは、表示された行の和と 2MB ほど合わなかった（「実機の読み取り」を参照） |

Tech Deep Dive の 117 ページは、階層化を見る例を示します。パフォーマンス層が 3.40GB（4%）、容量プール層が 79.70GB（96%）の内訳で、Total Footprint は 83.62GB です。これは 2023 年時点の例で、このノートの実機の値ではありません。`volume show-footprint` は、階層ごとの使用量を数えます。階層からの読みの回数は、CloudWatch の `CapacityPoolReadOperations` などが数えます。

### 実機の読み取り

この検証用ファイルシステムの検証用ボリューム 1 本（FlexVol）の `volume show-footprint` です（読み取りのみ、2026-12-27）。

| 行 | 値 |
|---|---|
| Volume Data Footprint | 6.54MB |
| Flexible Volume Metadata Footprint | 53.70MB |
| Delayed Free Blocks | 40.73MB |
| Volume Guarantee | 0B |
| File Operation Metadata | 4KB |
| Total Footprint | 103.0MB |
| Containing Aggregate Size | 907.1GB |
| bin0（Performance Tier） | 49.33MB（100%） |
| bin1（FSxFabricpoolObjectStore） | 0B |
| Total Metadata Footprint | 96.50MB |

重複排除と圧縮の削減の行は `-` でした。このボリュームはデータが少なく、メタデータと遅延解放ブロックが `Volume Data Footprint` を上回っています。bin1 が 0B なので、容量プール層に移ったデータがあるボリュームの内訳は、この読み取りでは見ていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

表の `Total Footprint`（103.0MB）は、`Volume Data Footprint`、`Flexible Volume Metadata Footprint`、`Delayed Free Blocks`、`File Operation Metadata` の 4 行の和（約 101.0MB）より約 2MB 大きく、bin0 の 49.33MB の約 2 倍です。NetApp のコマンドリファレンス（2026-12-27 に全文を読んだ）は、`Total Footprint` を「この表のほかの行の合計」と書き、bin0 を「アグリゲートのパフォーマンス層で使用中のボリュームの領域」と書きます。2 つの数が一致しない理由の説明は、このコマンドリファレンスにありません。この読み取りでも差の理由は読めていないので、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

同じ FlexVol の `volume show-space` を、同じ日（2026-12-27、読み取りのみ、1 回）に読みました。判断に使う 3 つの値は次のとおりです。ほかの行（`User Data`、`Deduplication`、`Filesystem Metadata` など）は、差の理由の判断に使わないので省きます。

| 項目 | 値 |
|---|---|
| `volume show-space` の `Total Physical Used Size` | 102.6MB |
| 同じ時刻の `volume show-footprint -fields total-footprint`（上の表は別の時刻の読み取りで 103.0MB） | 102.4MB |
| `volume show-space` の `Snapshot Reserve`（`Total Used` の 5.00GB はこれを含む） | 5GB |

`Total Physical Used Size`（102.6MB）と `Total Footprint`（102.4MB）は近い値です。`Total Footprint` と行の和の約 2MB の差の理由は、この読み取りでは決まりません。

同じ検証用ファイルシステムで、admin 権限のまま `df -V -vserver <svm> -volume <vol>` を実行すると、`/vol/<vol>/` と `/vol/<vol>/.snapshot` の 2 行（kbytes、used、avail、capacity、Mounted on）が返りました。`df -V` の行は kbytes、used、avail、capacity を返します。同じ FlexVol の `volume show -fields used,available,size` は、size が 100GB、available が 95.00GB、used が 1.64MB でした。available が size の 95% なのは、スナップショットの予約 5% の分と読めます（予約の既定が 5% であることは AWS の文書にあります）。

`storage aggregate show-space` は、パフォーマンス層の表に `Volume Footprints`、`Aggregate Metadata`、`Snapshot Reserve`、`Total Used`、`Total Physical Used` の行を出しました。オブジェクトストア（容量プール層）の表には `Logical Used`、`Space Saved by Storage Efficiency`、`Total Physical Used` の行を出しました（admin 権限、1 回）。

同じ検証用ファイルシステムの `df -A` は、`aggr1` の行が 903,622,004 KiB（used 88,091,224、avail 815,530,780、capacity 10%）、`aggr1/.snapshot` の行が 47,559,052 KiB（used 36）でした。2 行を足すと 951,181,056 KiB で、1,048,576 で割ると約 907.1 GiB になります。この値が、`volume show-footprint` の `Containing Aggregate Size`（ONTAP の表示は 907.1GB）と一致したので、ONTAP の表示の GB は 1,024 を単位とする値と読みます。つまり、アグリゲートの大きさは `aggr1` の行だけでは足りず、`.snapshot` の行を足した値です。これは 1 つのファイルシステムの 1 回の読み取りに基づく計算です。

---

## 論理容量の表示

NetApp のドキュメント（2026-12-27 に読んだ）によると、ONTAP 9.4 以降は、ボリュームで使われた論理容量と残りの容量をユーザーに見せられます。ONTAP 9.5 以降は、ユーザーが使う論理容量を制限できます。どちらも既定で無効です。

| ボリュームの種類 | 表示（reporting） | 制限（enforcement） |
|---|---|---|
| FlexVol | ONTAP 9.4 以降 | ONTAP 9.5 以降 |
| SnapMirror の宛先ボリューム | ONTAP 9.8 以降 | ONTAP 9.13.1 以降 |
| FlexGroup | ONTAP 9.9.1 以降 | ONTAP 9.9.1 以降 |
| FlexCache | オリジンの設定が使われる | 対象外 |

オプションは 2 つあり、別の設定です。`is-space-reporting-logical` は表示を、`is-space-enforcement-logical` は制限を変えます。このノートは表示を扱います。

Tech Deep Dive の 397 ページは、手順に `-is-space-reporting-logical true` を載せ、「参考」の欄に `-is-space-enforcement-logical true` を載せています。手順として読むときは、設定するオプションの名前を、NetApp のドキュメントで確かめてください。

### データを書いていないのに used が大きく見える事例

Tech Deep Dive の 397〜398 ページに、次の事例があります。条件は、FSx for ONTAP の SSD（プライマリ層）を小さな容量で作り、そこへ 30 TB のシンプロビジョニングのボリュームを作った場合です。プライマリ層の大きさを、397 ページは 1024MiB、398 ページは 1024GiB と書いています。データを書いていないのに、ネットワークドライブのプロパティで used が 27.6 TB と表示されます（空きは 847 GB）。SSD の容量が、ボリュームのサイズに対して小さい構成の事例です。`volume modify -vserver <svm> -volume <vol> -is-space-reporting-logical true` を実行すると、used は 252 GB、空きは 28.2 TB の表示になります。同じページの「参考」は、used の容量が既定では重複排除と圧縮のあとの物理使用量で報告され、論理サイズで容量を算出させるオプションもある、と書いています。FlexGroup は ONTAP 9.9.1 以降で、同じオプションを使えます。この数値は Tech Deep Dive の例で、実機の値ではありません。

次の変更は、このノートでは実行していません。実行するときは、事前に現在値を読み、変更後に元へ戻します。

| 手順 | コマンド | 影響 |
|---|---|---|
| 事前に現在値を読む | `volume show -vserver <svm> -volume <vol> -fields is-space-reporting-logical,is-space-enforcement-logical` | なし（読み取りのみ） |
| 有効にする | `volume modify -vserver <svm> -volume <vol> -is-space-reporting-logical true` | このボリュームの used と空きの表示の基準が変わる。データは変わらない。クライアントや監視が used の値で判断している場合は、判断が変わる |
| 元へ戻す | `volume modify -vserver <svm> -volume <vol> -is-space-reporting-logical false` | 表示が元の基準へ戻る。不可逆な変更ではない |

この検証用ファイルシステムでは、オンラインの読み書き可能なボリューム 8 本で、表示と制限が `false`（既定）でした。オフラインの 3 本は値が表示されませんでした（`-`）。`true` にしたときの表示は読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。設定の変更はしていません。

---

## コピーツールの容量の事前チェック

Tech Deep Dive の 398 ページは、階層化ポリシー `All` のボリュームへ移行するとき、容量の事前チェックをするコピーツール（例は FreeFileSync）が、SSD（プライマリ層）が 1024GiB の構成では空き不足で止まる、と書いています。398 ページは AWS DataSync について、「容量チェックをしていないようで、問題なく同期処理が行われます」と推測の形で書いています。

この事例は Tech Deep Dive の記述で、FSx for ONTAP では再現していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。この事例が示すのは、事前チェックが何を基準に空きを見るかで、移行の結果が変わる、という点だけです。

---

## Tech Deep Dive と現行の差

Tech Deep Dive は 2023 年 3 月の版（Rev 3.0）です。このノートが引くページ（117、118、397、398 ページ）に、記述の対象の ONTAP の版は書かれていません。同じ資料の 284 ページは ONTAP 9.10.1 との比較、176 ページは「2022 年 8 月時点、ONTAP 9.10.1」と、ページごとに版を書いています。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| `aggr show-space` は、当初 FSx for ONTAP では使えなかったが、現在は使える | コマンドの正式形は `storage aggregate show-space`。この検証用ファイルシステムで admin 権限のまま実行でき、パフォーマンス層とオブジェクトストア（容量プール層）の 2 つの表が出た（2026-12-27、1 回）。表の行名は「実機の読み取り」に書く | Tech Deep Dive の 117 ページ、`fsxadmin` のロールの一覧（`security login role show`） |
| `df -V` は、容量プール層上のデータも used に含めて表示する | 現行の版の出力は読んでいない（確かめる条件は[測っていないこと](#測っていないこと)の表） | Tech Deep Dive の 118 ページ |

---

## 測っていないこと

各項目の確かめる条件と手順は、次の表のとおりです。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 容量プール層にデータがあるボリュームの `volume show-footprint` の内訳（bin1 の値） | 範囲外 | 共用のファイルシステムへの書き込みは、承認を得ていない。条件は、階層化ポリシー `All` のボリュームにデータを書く承認と、書いたあと容量プール層へ移るまでの待ち時間 | `volume show-footprint -vserver <svm> -volume <vol>` を数回読む |
| `df -V` が容量プール層上のデータを used に含むか（現行の版） | 範囲外 | 上の項目と同じボリューム（書き込みの承認が要る） | `df -V -h` と `volume show-footprint` を同じ時刻に読み、used と bin0、bin1 を並べる |
| `is-space-reporting-logical` を `true` にしたときの表示 | 範囲外 | 変更操作なので、承認を得ていない。条件は、検証用ボリューム 1 本への `volume modify` の承認。元へ戻すコマンドは上の表のとおり | 上の表の手順で、事前に現在値を読み、`true` にして `df -V -h` を読み、`false` へ戻して読み直す |
| `is-space-enforcement-logical` を `true` にしたときの制限 | 範囲外 | 変更操作なので、承認を得ていない。条件は、検証用ボリューム 1 本への `volume modify` の承認と、元へ戻す手順の合意。論理容量が上限を超える書き込みはエラーになりうる | 論理容量が上限を超える書き込みを試し、結果を読む。終わりに `false` へ戻す |
| CloudWatch の `StorageUsed` の読み方（`StorageTier` と `DataType` の組み合わせ） | 時間 | CloudWatch を読める権限。読み取りだけで足りるが、この作業では実行しなかった | 同じボリュームの `StorageUsed` を、`df -V` と同じ時刻に読んで並べる |
| 事前チェックをするコピーツールが、階層化ポリシー `All` の移行先で止まる事例 | 予算 | SSD が小さい専用のファイルシステム 1 台の作成の承認と、事前チェックをするコピーツールの指定 | ポリシー `All` のボリュームを作り、ツールでコピーして事前チェックの結果を読む |
| `Total Footprint` と、表示された行の和および bin0 の差の理由 | 時間 | データ量の違うボリューム 1 本（読み取りのみ） | `volume show-space` は 1 本の FlexVol で読み済み（`Total Physical Used Size` が `Total Footprint` に近い値）。残りは、データ量の違うボリュームで `volume show-space -vserver <svm> -volume <vol>` と `volume show-footprint` を実行し、行を並べて、差の大きさがデータ量で変わるかを比べる |

DataSync と他のコピーツールの事前チェックの比較は、製品どうしの比較になるため、このノートの対象にしません。

---

## 自環境での確認手順

読み取りのコマンドだけです。変更操作は含みません。`fsxadmin` で SSH 接続し、次のコマンドを 1 行ずつ実行します。権限の切り替えは要りません。この検証用ファイルシステムでは、`df -A`、`df -V`、`volume show`、`storage aggregate show-space` が admin 権限のまま実行できました。`volume show-footprint` は advanced 権限で実行し、admin 権限では実行していません。コマンドが拒否されたときだけ、`set -privilege advanced` で切り替え、終わりに `set -privilege admin` で戻します。

```text
ssh fsxadmin@<management-endpoint>
::> df -A -h
::> df -V -h
::> volume show-footprint -vserver <svm> -volume <vol>
::> volume show -vserver <svm> -fields is-space-reporting-logical,is-space-enforcement-logical
```

### 期待結果

```text
df -A: アグリゲートの行と、.snapshot の行が出る
df -V: ボリュームごとに /vol/<name>/ と /vol/<name>/.snapshot の行が出る
volume show-footprint: Volume Data Footprint、Total Footprint、bin0 と bin1 の行が出る
is-space-reporting-logical と is-space-enforcement-logical: 既定のボリュームは false
```

出力の値は、ファイルシステムの構成とデータの量で変わります。

---

## 参照した一次情報

| 論点 | 出典（読んだ日はいずれも 2026-12-27） |
|---|---|
| `volume show-footprint` の各行の定義 | [volume show-footprint](https://docs.netapp.com/us-en/ontap-cli/volume-show-footprint.html)（NetApp の ONTAP コマンドリファレンス） |
| 論理容量の表示と制限のバージョン | [Logical space reporting and enforcement](https://docs.netapp.com/us-en/ontap/volumes/logical-space-reporting-enforcement-concept.html)（NetApp） |
| `StorageUsed`、`StorageTier`、`DataType` | [Volume metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-metrics.html)（AWS） |
| 階層の見方（117〜118 ページ）、used が大きく見える事例とコピーツール（397〜398 ページ） | [Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（NetApp、Rev 3.0、2023 年 3 月） |

---

## 関連ドキュメント

- [容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md)：ブロックストレージで、SSD から LUN までの差し引きを数えるノート
- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](fsx-ontap-tiering-and-retrieval-policy-measured.md)：`volume show-footprint` の出力を測定に使ったノート
- [課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)：容量の課金の単位

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)
