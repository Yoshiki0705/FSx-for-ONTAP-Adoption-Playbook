---
title: ボリュームのサイズ、論理データ、ファイル数、本数は別々の上限で、FlexVol の論理データの上限は ONTAP 9.19.1 で 1.25PB と表示された
lifecycle: [design]
domains: [performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html
ontap_version: 9.19.1P4D3
lang: ja
---

# ボリュームのサイズ、論理データ、ファイル数、本数は別々の上限で、FlexVol の論理データの上限は ONTAP 9.19.1 で 1.25PB と表示された

1 つのボリュームを大きくする手段は、ボリュームを分けることと FlexGroup にすることの 2 つです。同じ「上限」でも、サイズ、論理データ、ファイル数、ボリュームの本数は別の軸なので、混ぜて読むと判断を誤ります。

論理データは、重複排除や圧縮の前のデータの量です。NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月。[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）の 130 ページは、論理データを「圧縮前のデータサイズ」と書きます。ONTAP のコマンドリファレンス `volume efficiency show` は、`logical-data-limit`、`logical-data-size`、`logical-data-percent` のフィールド名を挙げるだけで、定義の文を書いていません。ボリュームのサイズは、ボリュームが保存できるデータの最大量で、論理データの上限とは別の設定です。

## このノートで学べること

- ボリュームを分ける場合と FlexGroup にする場合の、向く条件と制約
- Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の FlexVol と FlexGroup について、AWS が記載しているサイズ、ファイル数、本数の上限
- ボリュームの論理データの上限（`logical-data-limit`）の確認コマンドと、実機で表示された値
- 2023 年の Tech Deep Dive の記述と、現行の AWS の文書や実機の値との差

## このノートが答えないこと

- 大きなデータを書いたときの、上限付近の挙動（[測っていないこと](#測っていないこと)の表に条件を書いています）
- FlexGroup にした後の構成ボリュームへの配置の詳細（[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)が扱います）
- 1 つのディレクトリに置けるファイル数（[別ノート](directory-size-is-capped-separately-from-file-count.md)が扱います）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

> **Evidence**: `documented`。サイズ、ファイル数、本数の上限と、変換や構成ボリュームの追加の記述は、AWS のドキュメントに基づきます。論理データの上限の値は、2026-12-27 に東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、読み取りのコマンドだけを各 1 回実行して得た表示です。以降、この検証用ファイルシステムと書きます。
>
> Tech Deep Dive の記述は、130、306、312、406 ページに基づきます。2023 年時点の記述で、現行の仕様ではありません。

---

### 結論

- **ボリュームを大きくする手段は 2 つです。** ボリュームを分けてジャンクションパスで束ねる方法と、FlexGroup にする方法です。どちらにも制約があり、このノートは優劣を付けません
- **上限は軸が別です。** ボリュームのサイズ、論理データの上限、1 つの構成ボリューム（FlexGroup を構成する 1 つの FlexVol）のファイル数、ファイルシステム内のボリュームの本数は、それぞれ別の上限です
- **論理データの上限の値は、AWS の Quotas のページに書かれていません。** この検証用ファイルシステムの ONTAP 9.19.1P4D3 では、読み書きできる FlexVol 6 本が 1.25PB、構成ボリュームが 2 つの FlexGroup が 2.50PB と表示されました。Tech Deep Dive の「論理 640 TB」とは一致しません

---

### 上限の種類

表の値は、AWS の文書の表記（TiB、PiB）と、ONTAP の表示や Tech Deep Dive の表記（TB、PB）をそのまま載せています。単位の違う値は、換算せずに別の行にしています。

| 上限 | 値 | 何の上限か | 出典 |
|---|---|---|---|
| FlexVol のサイズ | 最小 20 MiB、最大 314,572,800 MiB（300 TiB） | 1 本の FlexVol の容量 | AWS: Managing FSx for ONTAP volumes |
| FlexGroup のサイズ | 構成ボリュームあたり 100 GiB 以上、最大 20 PiB | FlexGroup 全体の容量 | 同上 |
| 構成ボリュームのサイズ | 最小 100 GB、最大 300 TiB | FlexGroup を構成する 1 つの FlexVol の容量 | 同上 |
| 構成ボリュームのファイル数 | 最大 20 億 | 1 つの構成ボリュームに置けるファイルの数 | 同上 |
| ボリュームの本数（通常） | 第 2・第 3 世代は 1 HA ペアで 500、2 HA ペア以上で 1,000。第 1 世代は 500 | ファイルシステム内のボリュームの数。FlexGroup の構成ボリュームも数えます | AWS: Quotas、Managing FSx for ONTAP volumes |
| ボリュームの本数（S3 Access Points を使う場合） | 第 2・第 3 世代の 1 HA ペアで 491、2 HA ペアで 975、12 HA ペアで 903。第 1 世代で 491 | 同上 | 同上 |
| 論理データの上限（`logical-data-limit`） | AWS の文書に数値の記載はありません。この検証用ファイルシステムの表示は FlexVol で 1.25PB、構成ボリュームが 2 つの FlexGroup で 2.50PB | 1 つのボリュームが扱える論理データの量 | 実機の表示。定義は Tech Deep Dive の記述で、ONTAP のコマンドリファレンス `volume efficiency show` はフィールドの名前だけを記載 |

AWS の文書は、FlexGroup の最小サイズを「構成ボリュームあたり 100 GiB」、構成ボリュームの最小を「100 GB」と、GiB と GB の両方で書いています。2 つが同じ値かは、文書から決められません。このノートは AWS の表記のまま載せています。

AWS の Quotas のページは 2026-12-27 に全文を読み、論理データの上限の記載がないことを確認しました。ONTAP のコマンドリファレンス `volume efficiency show` も同じ日に読み、`-logical-data-limit`、`-logical-data-size`、`-logical-data-percent` がフィールドとして使えることと、ページに上限の数値がないことを確認しました。

ファイルシステムの上限の一覧は、[上限値・クォータ](../../../reference/limits/README.md)にあります。

---

### ボリュームを分けるか FlexGroup にするかの選び方

| 手段 | 向く条件 | 制約 |
|---|---|---|
| ボリュームを分ける | アプリケーションが複数のパスを扱える。または、分けたボリュームをジャンクションパスで 1 つの名前空間に束ねられる | 管理するボリュームが増える。ボリュームの本数の上限に近づく。S3 Access Points を使うと、本数の上限が下がる |
| FlexGroup | 単一のパスのまま、容量と性能を広げたい | 構成ボリュームへの配置はファイルの作成のときに決まり、置いた後は動かない（[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)）。FlexVol から変換しても既存のデータは再配置されない。構成ボリュームを足すと、既存のスナップショットは部分的なスナップショットになり、FlexGroup 全体の復元に使えなくなる（[構成ボリュームを足すときの注意](#構成ボリュームを足すときの注意)）。構成ボリュームも、ボリュームの本数に数える |

Tech Deep Dive の 406 ページは、単一のボリュームにファイルを詰め込むとマルチコアを使い切れないので、ボリュームを分けてジャンクションパスで束ね、分けられないなら FlexGroup にする、と記載しています。これは Tech Deep Dive の記述です。現行の AWS の文書では、この記述に当たる説明を確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

FlexGroup を選ぶ条件と、向かないワークロードは、[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)に NetApp の技術レポート TR-4571 の記述を整理しています。

---

### FlexVol から FlexGroup への変換

AWS のドキュメントは、次のとおり記載しています。変換のコマンドは、このノートに載せません。

- 変換は ONTAP CLI でできます。変換すると、構成ボリュームが 1 つだけの FlexGroup になります
- AWS は、データを構成ボリュームに均等に分けるため、変換ではなく、新しい FlexGroup へ AWS DataSync でデータを移すことを勧めています
- ONTAP CLI で変換するときは、変換の前に、その FlexVol のバックアップを削除します
- 変換のときに ONTAP はデータを自動で再配置しないので、構成ボリューム間で偏りが出ることがあります

NetApp の文書『Learn about converting ONTAP FlexVol volumes to FlexGroup volumes』（2026-12-27 に全文を読みました）は、次のボリュームを変換の対象外としています。SAN（LUN や NVMe の名前空間を持つボリューム）、SVM のルートボリューム、オフラインか制限状態のボリューム、SMB 1.0 を使うボリュームです。変換の進行中は、計画的な takeover と giveback、SnapMirror の操作、Quota の操作、ストレージ効率の操作、スナップショットからの復元、ボリュームの移動などを実行できません。

変換しても、ボリュームのタイプ（RW か DP）は変わりません。タイプは作成後に変えられません。

---

### 構成ボリュームを足すときの注意

FlexGroup に構成ボリュームを足す操作は、ONTAP CLI か REST API でできます。AWS のドキュメントは、次の条件を挙げています。

- すべての構成ボリュームが最大サイズ（300 TiB）に達しているときだけ足すことを勧めています
- 足すと、バランスが取れるまで、書き込みのスループットが 5〜10% 下がることがあります
- 足す数は偶数で、1 aggregate あたり 8 個以下を勧めています
- 足すと、既存のスナップショットは部分的なスナップショットになり、FlexGroup 全体の復元には使えません。個々のファイルとディレクトリの復元、新しいボリュームの作成、SnapMirror での複製には使えます

追加した構成ボリュームを削除できないことは、[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)にあります。

---

### 論理データの上限の確認

ボリュームごとの値は、次のコマンドで読めます。読み取り専用です。

```text
::> volume efficiency show -vserver <svm> -volume <volume> -fields logical-data-limit,logical-data-size,logical-data-percent
```

`logical-data-size` は現在の論理データの量、`logical-data-percent` は上限に対する割合を示すフィールドです（NetApp: volume efficiency show のフィールド名による）。

この検証用ファイルシステムの 1 つの SVM で、2026-12-27 に fsxadmin で `volume efficiency show` を読んだ結果は、次のとおりです（各 1 回、読み取りのみ）。

| ボリューム | 表示された `logical-data-limit` |
|---|---|
| 読み書きできる FlexVol 6 本（うち 1 本は効率化が `Disabled`。このほかに、効率化の行がないボリュームが 4 本ある。SVM のルートボリューム 1 本と、オフラインの読み書き可能なボリューム 3 本） | 1.25PB |
| 構成ボリュームが 2 つの FlexGroup（サイズ 200GB） | 2.50PB |
| DP ボリューム 1 本（効率化が `Disabled`、効率化のポリシーなし、論理データの量は 0B） | 4KB |

FlexGroup の値は 1.25PB の 2 倍で、構成ボリュームの数と関係すると読めます。この関係は 1 つの例からの観測で、一般化しません。

DP ボリューム 1 本が 4KB と表示された理由は、分かっていません。効率化が `Disabled` の、読み書きできる FlexVol 1 本は 1.25PB だったので、4KB の理由は効率化の状態ではなく、DP であることか、効率化のポリシーがないことと読めます。確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

ボリュームの種類（FlexGroup か FlexVol か、RW か DP か）は、同じ SVM で `volume show -fields type,is-flexgroup,size` を読んで確かめました（advanced 権限、読み取りのみ、1 回）。上の FlexGroup の値は、この 1 本のものです。この FlexGroup が構成ボリューム 2 つで作られた方法（既定か ONTAP CLI か）は、記録がありません。この検証用ファイルシステムは第 1 世代 Single-AZ（アグリゲート 1 つ）です。AWS の文書は、既定の構成ボリュームの数を、1 aggregate あたり 8 個、または HA ペアあたり 8 個と書きます（同じページの 2 か所の表現）。この FlexGroup の 2 つは、どちらの表現とも合いません。

Tech Deep Dive の 406 ページは、単一ボリュームの論理データの上限を 640 TB（重複排除、圧縮、階層化のあとでも）と記載しています。この検証用ファイルシステムの値と一致しません。

差の理由は分かっていません。NetApp の KB『重複排除とデータ圧縮がアクティブに機能していることを確認するコマンドはありますか』（2026-12-27 に読みました）に、FSx for ONTAP を対象としない ONTAP 9 の `volume efficiency show -instance` の出力例が 2 つあります。2021 年の日付の例は `Logical Data Limit: 640TB`、2025 年 1 月の日付の例は `Logical Data Limit: 1.25PB` です。KB は ONTAP の版番号もプラットフォームも書いていないので、版の違いによる変更かは決められません。

---

### Tech Deep Dive と現行の差

Tech Deep Dive の記述は 2023 年時点のものです。現行の欄は、AWS の文書（2026-12-27 に確認）か、この検証用ファイルシステムの表示だけを書いています。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| FlexVol には、物理 100 TiB（重複排除後）の上限と、論理 640 TB の上限がある（130 ページ） | AWS が書く FlexVol のサイズの最大は 300 TiB です。論理データの上限は、この検証用ファイルシステムで 1.25PB と表示されました。Tech Deep Dive の 2 つの上限が、この 2 つのどちらに当たるかは、公開された文書からは決められません | AWS: Managing FSx for ONTAP volumes、実機 |
| FlexGroup の構成ボリューム（資料の語は「メンバー」）の最大は 100 TiB（312 ページ） | 構成ボリュームの最大は 300 TiB | AWS: Managing FSx for ONTAP volumes |
| 構成ボリューム（資料の語は「メンバー」）は 1 aggregate あたり 4 個以上を推奨（312 ページ） | 既定では、1 aggregate あたり 8 個の構成ボリュームが割り当てられます | AWS: Managing FSx for ONTAP volumes |

Tech Deep Dive の 130 ページは、ほかに次の点を記載しています。

- 大きなファイルは最初から FlexGroup にすること
- FlexVol から FlexGroup へオンラインで変換できること
- QoS min は FabricPool（SSD から容量プールへデータを階層化する機能）と併用できず、QoS max は併用できること
- ボリュームは thick ではなく thin（`volume modify -space-guarantee none`）にすること

このうち、オンライン変換ができること（ONTAP CLI で変換できる）と、ボリュームが thin provisioned であることは、AWS の Managing FSx for ONTAP volumes（2026-12-27 に確認）の記述と合います。`volume modify -space-guarantee none` は設定を変えるコマンドで、2023 年の資料が示すものです。このノートは実行を勧めません。

QoS min（throughput floor）と FabricPool の併用について、NetApp の文書『Learn about ONTAP QoS throughput guarantee』（2026-12-27 に全文を読みました）は、階層化ポリシーが `none` で、クラウドにブロックがない場合に限って、throughput floor を使えると書いています。QoS max（throughput ceiling）は FabricPool と併用できます。adaptive QoS は FabricPool に対応しないと書かれています。Tech Deep Dive の「QoS min は FabricPool と併用できない」は、この条件つきで現行の文書と合います。FSx for ONTAP で、この条件のとおりに設定できるかは、実機で確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Tech Deep Dive の 306 ページの Read Reallocation（読み取りを契機にしたデフラグ）は、既定で OFF と書かれています（資料の記述で、日付は 2021 年 10 月）。この検証用ファイルシステムでも、advanced 権限で `volume show -fields read-realloc` を読むと、FlexVol 1 本で `off` でした（読み取りのコマンド、1 回）。Read Reallocation の効果は、このノートでは扱いません。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 上限に近い量を書いたときの挙動 | 予算 | 専用の FSx for ONTAP ファイルシステム 1 台と、1.25PB 分の論理データを書き込める規模の環境を用意できるかの見積もりと、その書き込みの費用と時間の承認 | 検証用ボリュームへデータを書き、`volume efficiency show -fields logical-data-size,logical-data-percent` を繰り返し読む |
| 論理データの上限に達したときのエラー | 予算 | 上の行と同じ | 上限に達するまで書き込み、失敗したときのエラーの文面と ONTAP のエラーコードを読む |
| SVM のルートボリュームが、ボリュームの本数の上限に数えられるか | 技術的に難しい | AWS が数え方を公開すること、または本数の上限に近い専用のファイルシステムで、ボリュームを 1 本ずつ増やして上限のエラーが出る本数を数えられること | AWS の Quotas と Managing FSx for ONTAP volumes に記載が見つかるまで、SVM のルートボリュームを数えた本数を余裕として見込む。公開されたら、`volume show` の本数と照らす |
| 640TB と 1.25PB の差の理由（版の違いか、プラットフォームや設定の違いか） | 技術的に難しい | 上限の変更が書かれた NetApp のリリースノートの特定、または、ONTAP のバージョンを指定してファイルシステムを作れる環境 | リリースノートで該当の版を探す。別のバージョンの環境で、同じ `volume efficiency show` を読み、値を比べる |
| DP ボリュームで `logical-data-limit` が 4KB と表示される理由 | 範囲外 | 別の DP ボリュームがあれば、読み取りのコマンドだけで比べられる。無ければ、検証用ボリュームで効率化の有効と無効を切り替える変更操作の承認（このノートでは読み取りだけを実行した） | 別の DP ボリュームで `volume efficiency show -fields type,state,logical-data-limit` を読む。変更操作が承認されたら、検証用ボリュームで効率化を有効にして、同じコマンドで値の変化を読む |
| ボリュームを分けたときのコアの使い方の差（Tech Deep Dive の「マルチコアを使い切れない」の現行での成否） | 技術的に難しい | コアの使用を観測する手段が、公開された文書から見つかっていない。確認した範囲は、このノートの出典の各ページ | なし（観測する手段が公開されたら、同じ負荷を 1 本のボリュームと分けたボリュームで比べる） |
| FSx for ONTAP で、階層化ポリシーが `none` のボリュームに QoS min を設定できるか | 範囲外 | 検証用ボリューム 1 本と、QoS のポリシーグループの作成と割り当ての承認（変更操作のため） | `qos policy-group create` で `-min-throughput` を指定したポリシーグループを作り、階層化ポリシー `none` のボリュームへ割り当てて、エラーの有無を読む。元へ戻すときは、割り当てを外してポリシーグループを削除する |

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| ボリュームのサイズの上限が、論理データの上限でもある | 別の軸です。AWS は FlexVol のサイズの最大を 300 TiB と記載し、この検証用ファイルシステムの論理データの上限は 1.25PB と表示されました |
| Tech Deep Dive の 640 TB が、今の FSx for ONTAP の論理データの上限である | 2026-12-27 のこの検証用ファイルシステムの値と一致しません。Tech Deep Dive は 2023 年時点の記述です |
| FlexGroup にすれば、ボリュームの本数の上限は関係しない | 構成ボリュームも、ファイルシステムのボリュームの本数に数えます |
| FlexVol から変換すれば、均等な FlexGroup になる | 構成ボリュームが 1 つだけの FlexGroup になり、既存のデータは再配置されません |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| FlexVol と FlexGroup のサイズ、構成ボリュームのサイズとファイル数、変換、構成ボリュームの追加、ボリュームのタイプ | [AWS: Managing FSx for ONTAP volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html)（2026-12-27 に読みました） |
| ボリュームの本数、S3 Access Points を使うときの本数、スナップショットとバックアップの上限 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)（2026-12-27 に全文を読みました） |
| `logical-data-limit`、`logical-data-size`、`logical-data-percent` のフィールド | [NetApp: volume efficiency show](https://docs.netapp.com/us-en/ontap-cli/volume-efficiency-show.html)（2026-12-27 に読みました） |
| FlexVol から FlexGroup への変換の対象外と、変換中に使えない操作 | [NetApp: Learn about converting ONTAP FlexVol volumes to FlexGroup volumes](https://docs.netapp.com/us-en/ontap/flexgroup/convert-flexvol-concept.html)（2026-12-27 に全文を読みました） |
| QoS min と FabricPool の対応 | [NetApp: Learn about ONTAP QoS throughput guarantee](https://docs.netapp.com/us-en/ontap/performance-admin/guarantee-throughput-qos-task.html)（2026-12-27 に全文を読みました） |
| `logical-data-limit` の出力例（640TB と 1.25PB） | [NetApp KB: 重複排除とデータ圧縮がアクティブに機能していることを確認するコマンドはありますか](https://kb-ja.netapp.com/on-prem/ontap/dm/Efficiency/Efficiency-KBs/Is_there_a_command_to_verify_that_deduplication_and_data_compression_are_actively_working)（2026-12-27 に読みました） |
| FlexGroup の構成ボリュームの数え方 | [NetApp: volume show](https://docs.netapp.com/us-en/ontap-cli/volume-show.html)（2026-12-27 に読みました） |
| Tech Deep Dive の 130、306、312、406 ページ | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive Rev 3.0](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（2023 年 3 月） |

---

### 関連ドキュメント

- [Domain — 性能](../README.md) — このモジュールのハブ
- [FlexGroup は新しいファイルを作るときに分散し、置いた後は動かさない](flexgroup-balances-at-file-creation-not-afterward.md) — 構成ボリュームへの配置と、変換や追加で再配置されないこと
- [ディレクトリ 1 つの大きさにはファイル数と別の上限がある](directory-size-is-capped-separately-from-file-count.md) — 1 つのディレクトリの上限
- [上限値・クォータ](../../../reference/limits/README.md) — 値と出典と検証日の一覧
- [棚卸しチェックリスト](../../../playbooks/01-assess/checklists/inventory.md) — ファイル数と最大のファイルサイズの棚卸し
- [知見の分類ポリシー](../../../evidence-policy.md)

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

## 自環境での確認手順

すべて読み取り専用です。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | Amazon FSx API でボリュームのスタイルとサイズを読む | FlexVol か FlexGroup か。サイズ |
| 2 | ONTAP CLI で `logical-data-limit` と現在の論理データの量を読む | 読んだ環境の上限と、使用の割合 |
| 3 | `describe-volumes` が返す件数のうち、FlexVol の件数と、FlexGroup ごとの `TotalConstituents` の合計を足すか、ONTAP CLI の `volume show` で、FlexGroup の構成ボリュームを含めたボリュームの数を数える | ボリュームの本数と、上限との差 |

```bash
# Amazon FSx API: volume style and size (read-only)
aws fsx describe-volumes --filters Name=file-system-id,Values=<file-system-id> --query 'Volumes[].[Name,OntapConfiguration.VolumeStyle,OntapConfiguration.SizeInMegabytes,OntapConfiguration.AggregateConfiguration.TotalConstituents]'
```

```text
::> volume efficiency show -vserver <svm> -volume <volume> -fields logical-data-limit,logical-data-size,logical-data-percent
::> volume show -fields volume-style-extended,type,size
::> volume show -is-constituent true -fields volume,size
```

### 期待結果

```text
describe-volumes の OntapConfiguration.VolumeStyle が FLEXGROUP なら FlexGroup、FLEXVOL なら FlexVol。FlexGroup は 1 件で返り、AggregateConfiguration.TotalConstituents が構成ボリュームの数。
volume efficiency show は、ボリュームごとに logical-data-limit、logical-data-size、logical-data-percent を表示する。
この検証用ファイルシステムでは、FlexVol が 1.25PB、構成ボリュームが 2 つの FlexGroup が 2.50PB だった。
読んだ値が違っても、ONTAP のバージョンや構成による差として読む。このノートの値と比べて故障とは判断しない。
```

この検証用ファイルシステムで、`aws fsx describe-volumes`（読み取りのコマンド、2026-12-27、1 回）は、FlexGroup を 1 件のボリュームとして返しました。`OntapConfiguration.VolumeStyle` が `FLEXGROUP`、`OntapConfiguration.AggregateConfiguration.TotalConstituents` が構成ボリュームの数（この検証用ファイルシステムの FlexGroup では 2）で、`Aggregates` にアグリゲートの名前が入っていました。構成ボリュームは、個別の件としては返りませんでした。

したがって、ボリュームの本数の上限（構成ボリュームも数えます）を `describe-volumes` の件数で測ると、実際より少なく出ます。FlexGroup がある場合の本数は、FlexVol の件数と、FlexGroup ごとの `TotalConstituents` の合計を足して数えます。ONTAP CLI の `volume show -is-constituent true` で数えた構成ボリュームの数と突き合わせることもできます。SVM のルートボリュームが上限に数えられるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## Read next

[FlexGroup はどこで負荷を分散し、作成後に何が動かないのか？](flexgroup-balances-at-file-creation-not-afterward.md)
