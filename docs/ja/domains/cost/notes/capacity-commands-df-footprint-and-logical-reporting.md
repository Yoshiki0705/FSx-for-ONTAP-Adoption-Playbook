---
title: ONTAP の容量表示は、df が空き、volume show-footprint が階層ごとの使用量を数え、論理容量の表示は書いていないデータの used の見え方を変える
lifecycle: [operate, optimize]
domains: [cost, block-storage]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/volume-show-footprint.html
lang: ja
---
# ONTAP の df、volume show-footprint、論理容量の表示が数えているもの

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)

---

## 結論

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の容量は、見たいことごとにコマンドを使い分けます。

- ボリュームがアグリゲートで使う領域の内訳と、階層（パフォーマンス層と capacity pool）ごとの使用量は `volume show-footprint` です。
- アグリゲートの空きは `df -A`、ボリュームの空きは `df -V` です。
- 論理容量の表示（`is-space-reporting-logical`）は、書いていない thin ボリュームの used の見え方を変えます。既定は無効で、2026-12-27 に読んだ検証用ファイルシステムのボリュームも、表示と制限の両方が `false` でした。

> **区分**: `documented`。NetApp の ONTAP のドキュメントと AWS の文書、NetApp の資料（2023 年時点）が根拠です。実機の読み取りの結果は、該当の箇所に環境を書きました。

実機の環境は、東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム 1 台、`fsxadmin`、advanced 権限、2026-12-27、各コマンド 1 回の読み取りです。変更操作はしていません。

`capacity-is-counted-in-three-places` ノートは、ブロックストレージの容量が SSD から LUN まで 3 か所で数えられることを持ちます。このノートは、その数え方を ONTAP のどのコマンドで読むかを持ち、数え方の説明は重ねません。

---

## 見たいことごとのコマンド

| 見たいこと | コマンド | 何を数えるか | 出典と確認の状況 |
|---|---|---|---|
| 階層ごとのボリュームの使用量 | `volume show-footprint -vserver <svm> -volume <vol>` | ボリュームがアグリゲートで使う領域の内訳。bin0 がパフォーマンス層、bin1 がクラウド層（capacity pool） | NetApp のドキュメントと、NetApp の資料の 117 ページ。実機で 1 回実行 |
| アグリゲートの空き | `df -A -h <aggr>` | アグリゲートの kbytes、used、avail、capacity。`.snapshot` の行を別に持つ | NetApp の資料の 118 ページ。実機で 1 回実行 |
| アグリゲートの領域の内訳 | `storage aggregate show-space`（資料は `aggr show-space` と書く） | アグリゲートの領域の内訳 | 資料の記述のみ。出力は読んでいない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| ボリュームの空き | `df -V -h` | `/vol/<name>/` と `/vol/<name>/.snapshot` の行ごとの kbytes、used、avail、capacity | 資料の 118 ページ。実機で 1 回実行 |
| ボリュームの論理的な使用量（CloudWatch） | `StorageUsed`（`StorageTier` と `DataType` の組み合わせ） | ボリュームの論理的な使用量。`Snapshot` の使用量にはスナップショットの予約（既定でボリュームの大きさの 5%）を含む | AWS の文書（Volume metrics）。実機の読み取りでは使っていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| 論理容量の表示と制限の設定 | `volume show -fields is-space-reporting-logical,is-space-enforcement-logical` | 表示と制限のオプションの設定値 | NetApp のドキュメント。実機で 1 回実行、確認したすべての読み書き可能なボリュームで両方 `false` |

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
| bin0、bin1 | bin0 がパフォーマンス層（SSD）、bin1 がクラウド層（オブジェクトストア）の使用量 | bin1 には、クラウド層へ移す前にステージされているブロックを含む |
| `Footprint Data Reduction by …`、`Total Footprint Data Reduction`、`Effective Total after Footprint Data Reduction` | 適応圧縮、コンパクション、クラウド層への移動による削減と、削減後の合計 | 請求ではなく ONTAP 内の使用量の話。課金の単位は[課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)にある |
| `Total Footprint` | ほかの行の合計 | |

資料の 117 ページは、階層化を見る例を示します（プライマリが 4、capacity pool が 96 の内訳）。これは 2023 年の資料の例で、このノートの実機の値ではありません。`CapacityPoolReadOperations` など、階層からの読みを数える CloudWatch の指標とは別の話です。

### 実機の読み取り

検証用ボリューム 1 本の `volume show-footprint`（読み取りのみ、2026-12-27、上記の環境）です。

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

重複排除と圧縮の削減の行は `-` でした。このボリュームはデータが少なく、メタデータと遅延解放ブロックが `Volume Data Footprint` を上回っています。bin1 が 0B なので、capacity pool に移ったデータがあるボリュームの内訳は、この読み取りでは見ていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

同じ環境の `df -A` は、`aggr1` の行が 903,622,004 KB（used 88,091,224、avail 815,530,780、capacity 10%）、`aggr1/.snapshot` の行が 47,559,052 KB（used 36）でした。2 行の kbytes を足すと 951,181,056 KB で、1,048,576 で割ると約 907.1 です。`volume show-footprint` の `Containing Aggregate Size` の 907.1GB と一致しました。`df -A` のアグリゲートの行には、`.snapshot` の行の分が入っていません。これは 2 つの出力の数値を並べた計算で、1 つのファイルシステムの 1 回の読み取りです。

---

## 論理容量の表示

NetApp のドキュメント（ページの日付は 2026-05-04）によると、ONTAP 9.4 以降は、ボリュームで使われた論理容量と残りの容量をユーザーに見せられます。ONTAP 9.5 以降は、ユーザーが使う論理容量を制限できます。どちらも既定で無効です。

| ボリュームの種類 | 表示（reporting） | 制限（enforcement） |
|---|---|---|
| FlexVol | ONTAP 9.4 以降 | ONTAP 9.5 以降 |
| SnapMirror の宛先ボリューム | ONTAP 9.8 以降 | ONTAP 9.13.1 以降 |
| FlexGroup | ONTAP 9.9.1 以降 | ONTAP 9.9.1 以降 |
| FlexCache | オリジンの設定が使われる | 対象外 |

オプションは 2 つあり、別の設定です。`is-space-reporting-logical` は表示を、`is-space-enforcement-logical` は制限を変えます。このノートは表示を扱います。NetApp の資料は、本文でこの 2 つのオプション名を混ぜて書き、1,024 MiB と 1,024 GiB の表記も混ざっています。手順として読むときは、設定するオプションの名前と単位を、NetApp のドキュメントで確かめてください。

### 書いていないデータが used に見える事例

NetApp の資料（2023 年時点）の 397〜398 ページに、次の事例があります。シンプロビジョニングで大きなボリューム（資料の例は 30 TB）を作ると、データを書いていないのに used が大きく見えます（資料の例は 27 TB used）。`volume modify -vserver <svm> -volume <vol> -is-space-reporting-logical true` で、論理サイズを基準にした表示にします。FlexGroup は ONTAP 9.9.1 以降で、同じオプションを使えます。この数値は資料の例で、実機の値ではありません。

実機では、確認したすべての読み書き可能なボリュームで、表示と制限が `false`（既定）でした。`true` にしたときの表示は読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。設定の変更はしていません。

---

## コピーツールの容量の事前チェック

同じ資料の 398 ページは、階層化ポリシー `All` のボリュームへ移行するとき、容量の事前チェックをするコピーツール（資料の例は FreeFileSync）が、SSD が 1 TiB 級のプライマリ層では空き不足で止まる、と書きます。AWS DataSync は事前の容量チェックをしない、とも書きます。

この事例は資料の記述で、FSx for ONTAP では再現していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。ツールの優劣を述べるものではなく、事前チェックが何を基準に空きを見るかで結果が変わる、という点だけを持ち帰ります。

---

## 資料と現行の差

資料は 2023 年 3 月の版（Rev 3.0）で、ONTAP 9.11 のころの記述です。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| `aggr show-space` は、当初 FSx for ONTAP では使えなかったが、現在は使える | コマンドの正式形は `storage aggregate show-space`。実行できるかは読んでいない（確かめる条件は[測っていないこと](#測っていないこと)の表） | 資料の 117 ページ |
| `df -V` は、capacity pool 上のデータも used に含む | 現行の版の出力は読んでいない（確かめる条件は[測っていないこと](#測っていないこと)の表） | 資料の 118 ページ |

---

## 測っていないこと

各項目の確かめる条件と手順は、次の表のとおりです。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `storage aggregate show-space` の出力と、`fsxadmin` で実行できるか | 実行環境の制約 | ONTAP の管理エンドポイントに届く環境と、`fsxadmin` の認証情報（読み取りのみ。承認は不要） | `storage aggregate show-space` を実行し、出力の行を読む |
| capacity pool にデータがあるボリュームの `volume show-footprint` の内訳（bin1 の値） | 承認待ち（共有ファイルシステムへの書き込み） | 階層化ポリシー `All` のボリュームにデータを書く承認（共有ファイルシステム）と、書いたあと capacity pool へ移るまでの待ち時間 | `volume show-footprint -vserver <svm> -volume <vol>` を数回読む |
| `df -V` が capacity pool 上のデータを used に含むか（現行の版） | 承認待ち（上と同じ条件） | 上の行と同じボリューム | `df -V -h` と `volume show-footprint` を同じ時刻に読み、used と bin0、bin1 を並べる |
| `is-space-reporting-logical` を `true` にしたときの表示 | 承認待ち（変更操作） | 検証用ボリューム 1 本への `volume modify` の承認と、`false` へ戻す手順の合意 | `volume modify` で `true` にし、`df -V -h` を読み、`false` へ戻して読み直す |
| `is-space-enforcement-logical` を `true` にしたときの制限 | 承認待ち（変更操作） | 検証用ボリューム 1 本への `volume modify` の承認と、`false` へ戻す手順の合意 | 論理容量が上限を超える書き込みを試し、結果を読む |
| CloudWatch の `StorageUsed` の読み方（`StorageTier` と `DataType` の組み合わせ） | 実行環境の制約 | CloudWatch を読める権限と、読み取りの実行 | 同じボリュームの `StorageUsed` を、`df -V` と同じ時刻に読んで並べる |
| 事前チェックをするコピーツールが、階層化ポリシー `All` の移行先で止まる事例 | 予算 | SSD が小さい専用のファイルシステム 1 台の作成の承認と、事前チェックをするコピーツールの指定 | ポリシー `All` のボリュームを作り、ツールでコピーして事前チェックの結果を読む |
| DataSync と他のコピーツールの事前チェックの比較 | 範囲外 | 製品どうしの比較はこのリポジトリの対象外なので、条件は設けない | なし |

---

## 自環境での確認手順

読み取りのコマンドだけです。変更操作は含みません。

```bash
ssh fsxadmin@<management-endpoint> "set -privilege advanced; df -A -h; df -V -h; volume show-footprint -vserver <svm> -volume <vol>; volume show -vserver <svm> -fields is-space-reporting-logical,is-space-enforcement-logical"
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

## 関連ドキュメント

- [容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md)：ブロックストレージで、SSD から LUN までの差し引きを数えるノート
- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](fsx-ontap-tiering-and-retrieval-policy-measured.md)：`volume show-footprint` の出力を測定に使ったノート
- [課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)：容量の課金の単位

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)
