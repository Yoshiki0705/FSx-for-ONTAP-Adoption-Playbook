---
title: ボリュームを分けるか FlexGroup にするかは、サイズ・論理データ・ファイル数・本数の別々の上限で決まり、ONTAP 9.19.1 の FlexVol で論理データの上限は 1.25PB と表示された
lifecycle: [design]
domains: [performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html
ontap_version: 9.19.1P4D3
lang: ja
---

# ボリュームを分けるか FlexGroup にするかは、サイズ・論理データ・ファイル数・本数の別々の上限で決まり、ONTAP 9.19.1 の FlexVol で論理データの上限は 1.25PB と表示された

1 つのボリュームを大きくする手段は、ボリュームを分けることと FlexGroup にすることの 2 つです。同じ「上限」でも、サイズ、論理データ、ファイル数、ボリュームの本数は別の軸なので、混ぜて読むと判断を誤ります。

## このノートで学べること

- ボリュームを分ける場合と FlexGroup にする場合の、向く条件と制約
- FlexVol と FlexGroup について、AWS が記載しているサイズ、ファイル数、本数の上限
- ボリュームの論理データの上限（`logical-data-limit`）の確認コマンドと、実機で表示された値
- 2023 年の NetApp の資料の記述と、現行の AWS の文書や実機の値との差

## このノートが答えないこと

- 大きなデータを書いたときの、上限付近の挙動（[測っていないこと](#測っていないこと)の表に条件を書いています）
- FlexGroup にした後の構成ボリュームへの配置の詳細（[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)が扱います）
- 1 つのディレクトリに置けるファイル数（[別ノート](directory-size-is-capped-separately-from-file-count.md)が扱います）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

> **Evidence**: `documented` — サイズ、ファイル数、本数の上限と、変換や構成ボリュームの追加の記述は、Amazon FSx for NetApp ONTAP（以降、FSx for ONTAP）の AWS のドキュメントに基づきます。論理データの上限の値は、2026-12-27 に共有の検証用ファイルシステム 1 台で 1 回だけ読んだ表示です。
> 資料の記述は、NetApp の「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）の 130、306、312、406 ページ（以下、資料）です。2023 年時点の記述で、現行の仕様ではありません。

---

### 結論

- **ボリュームを大きくする手段は 2 つです。** ボリュームを分けてジャンクションパスで束ねる方法と、FlexGroup にする方法です。どちらにも制約があり、このノートは優劣を付けません
- **上限は軸が別です。** ボリュームのサイズ、論理データの上限、1 つの構成ボリュームのファイル数、ファイルシステム内のボリュームの本数は、それぞれ別の上限です
- **論理データの上限の値は、AWS の Quotas のページに書かれていません。** 2026-12-27 の実機（ONTAP 9.19.1P4D3、第 1 世代 Single-AZ）では、FlexVol 5 本が 1.25PB、構成ボリュームが 2 つの FlexGroup が 2.50PB と表示されました。資料の「論理 640 TB」とは一致しません

---

### 上限の種類

表の値は、AWS の文書の表記（TiB、PiB）と、ONTAP の表示や資料の表記（TB、PB）をそのまま載せています。単位の違う値は、換算せずに別の行にしています。

| 上限 | 値 | 何の上限か | 出典 |
|---|---|---|---|
| FlexVol のサイズ | 最小 20 MiB、最大 314,572,800 MiB（300 TiB） | 1 本の FlexVol の容量 | AWS: Managing FSx for ONTAP volumes |
| FlexGroup のサイズ | 構成ボリュームあたり 100 GiB 以上、最大 20 PiB | FlexGroup 全体の容量 | 同上 |
| 構成ボリュームのサイズ | 最小 100 GB、最大 300 TiB | FlexGroup を構成する 1 つの FlexVol の容量 | 同上 |
| 構成ボリュームのファイル数 | 最大 20 億 | 1 つの構成ボリュームに置けるファイルの数 | 同上 |
| ボリュームの本数 | 1 HA ペアで 500、全 HA ペアで最大 1,000（第 1 世代は 500）。S3 Access Points を使う場合は、第 2・第 3 世代の 1 HA ペアで 491、2 HA ペアで 975、12 HA ペアで 903、第 1 世代で 491 | ファイルシステム内のボリュームの数。FlexGroup の構成ボリュームも数えます | AWS: Quotas、Managing FSx for ONTAP volumes |
| 論理データの上限（`logical-data-limit`） | AWS の文書に数値の記載はありません。実機の表示は FlexVol で 1.25PB、構成ボリュームが 2 つの FlexGroup で 2.50PB | 1 つのボリュームが扱える論理データの量（資料の記述。ONTAP のコマンドリファレンスはフィールドの名前だけを記載） | 実機、NetApp: volume efficiency show |

Quotas のページは 2026-12-27 に全文を読み、論理データの上限の記載がないことを確認しました。ONTAP のコマンドリファレンス「volume efficiency show」も同じ日に読み、`-logical-data-limit`、`-logical-data-size`、`-logical-data-percent` がフィールドとして使えることと、ページに上限の数値がないことを確認しました。

ファイルシステムの上限の一覧は、[上限値・クォータ](../../../reference/limits/README.md)にあります。

---

### ボリュームを分けるか FlexGroup にするかの選び方

| 手段 | 向く条件 | 制約 |
|---|---|---|
| ボリュームを分ける | アプリケーションが複数のパスを扱える。または、分けたボリュームをジャンクションパスで 1 つの名前空間に束ねられる | 管理するボリュームが増える。ボリュームの本数の上限に近づく。S3 Access Points を使うと、本数の上限が下がる |
| FlexGroup | 単一のパスのまま、容量と性能を広げたい | 構成ボリュームへの配置はファイルの作成のときに決まり、置いた後は動かない（[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)）。FlexVol から変換しても既存のデータは再配置されない。構成ボリュームを足すと、既存のスナップショットは部分的になる。構成ボリュームも、ボリュームの本数に数える |

資料の 406 ページは、単一のボリュームにファイルを詰め込むとマルチコアを使い切れないので、ボリュームを分けてジャンクションパスで束ね、分けられないなら FlexGroup にする、と記載しています。これは資料の記述です。現行の AWS の文書では、この記述に当たる説明を確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

FlexGroup を選ぶ条件と、向かないワークロードは、[別ノート](flexgroup-balances-at-file-creation-not-afterward.md)に TR-4571 の記述を整理しています。

---

### FlexVol から FlexGroup への変換

AWS のドキュメントは、次のとおり記載しています。変換のコマンドは、このノートに載せません。

- 変換は ONTAP CLI でできます。変換すると、構成ボリュームが 1 つの FlexGroup になります
- AWS は、データを構成ボリュームに均等に分けるため、変換ではなく、新しい FlexGroup へ AWS DataSync でデータを移すことを勧めています
- ONTAP CLI で変換するときは、変換の前に、その FlexVol のバックアップを削除します
- 変換のときに ONTAP はデータを自動で再配置しないので、構成ボリューム間で偏りが出ることがあります

ボリュームのタイプ（RW か DP）は、作成後に変えられません。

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

実機の観測（東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、1 つの SVM、2026-12-27、fsxadmin、読み取りのみ、各 1 回）は次のとおりです。

| ボリューム | 表示された `logical-data-limit` |
|---|---|
| FlexVol 5 本 | 1.25PB |
| 構成ボリュームが 2 つの FlexGroup（サイズ 200GB） | 2.50PB |

FlexGroup の値は 1.25PB の 2 倍で、構成ボリュームの数と関係すると読めます。この関係は 1 つの例からの観測で、一般化しません。効率化が `Disabled` のボリュームは 4KB と表示されました。理由は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

同じ環境で `volume show -fields type,is-flexgroup,size` を読み、FlexGroup が 1 本（サイズ 200GB）、ほかが FlexVol で、DP のボリュームが 1 本あることを確認しました（advanced 権限、読み取りのみ、1 回）。上の FlexGroup の値は、この 1 本のものです。

資料の 406 ページは、単一ボリュームの論理データの上限を 640 TB（重複排除、圧縮、階層化の後でも）と記載しています。実機の値と一致しません。ONTAP のバージョンによる変更と見られますが、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 資料と現行の差

資料の記述は 2023 年時点のものです。現行の欄は、AWS の文書（2026-12-27 に確認）か実機の表示だけを書いています。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| FlexVol には、物理 100 TiB（重複排除後）の壁と、論理 640 TB の壁がある（130 ページ） | AWS は FlexVol のサイズの最大を 300 TiB と記載しています。論理データの上限は、実機で 1.25PB と表示されました。どちらがどの上限に当たるかは、公開されたページでは決まりません | AWS: Managing FSx for ONTAP volumes、実機 |
| FlexGroup のメンバー（構成ボリューム）の最大は 100 TiB（312 ページ） | 構成ボリュームの最大は 300 TiB | AWS: Managing FSx for ONTAP volumes |
| メンバーは 1 aggregate あたり 4 個以上を推奨（312 ページ） | 既定では、1 aggregate あたり 8 個の構成ボリュームが割り当てられます | AWS: Managing FSx for ONTAP volumes |

資料の 130 ページは、ほかに次の点を記載しています。大きなファイルは最初から FlexGroup にすること、FlexVol から FlexGroup へオンラインで変換できること、QoS min は FabricPool と併用できず QoS max は併用できること、thick ではなく thin（`volume modify -space-guarantee none`）にすること。これらは現行の文書で照合していないので、設計の根拠にする前に現行の文書を読んでください。

資料の 306 ページの Read Reallocation（読み取りを契機にしたデフラグ）は、このノートでは扱いません。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 上限に近い量を書いたときの挙動 | 費用と時間 | 専用の FSx for ONTAP ファイルシステム 1 台と、1.25PB 級の論理データを書き込める規模かの見積もり、その書き込みの費用と時間の承認 | 検証用ボリュームへデータを書き、`volume efficiency show -fields logical-data-size,logical-data-percent` を繰り返し読む |
| 論理データの上限に達したときのエラー | 費用と時間 | 上の行と同じ | 上限に達するまで書き込み、失敗したときのエラーの文面と ONTAP のエラーコードを読む |
| 640 TB と 1.25PB の差の理由（ONTAP のバージョンによる変更か） | 技術的に難しい | ONTAP のバージョンを指定してファイルシステムを作れる環境、または、値の変更が書かれた NetApp のリリースノートの特定 | 別のバージョンの環境で、同じ `volume efficiency show` を読み、値を比べる |
| 効率化が `Disabled` のボリュームで 4KB と表示される理由 | 範囲外 | 検証用ボリューム 1 本で効率化の有効と無効を切り替える変更操作の承認（この項目は読み取りだけで実施した） | 検証用ボリュームで効率化を有効にして、同じコマンドで値の変化を読む |
| ボリュームを分けたときのコアの使い方の差（資料の「マルチコアを使い切れない」の現行での成否） | 対象外 | コアの使用を観測する手段が、公開された文書から見つかっていない。確認した範囲は、このノートの出典の各ページ | なし（観測する手段が公開されたら、同じ負荷を 1 本のボリュームと分けたボリュームで比べる） |
| Read Reallocation の現行の既定 | 範囲外 | 対象ボリュームの設定を読める読み取り権限。優先度が低いので、この項目では実施しなかった | `volume show -vserver <svm> -volume <volume> -fields read-realloc`（フィールド名は、実行前に ONTAP のコマンドリファレンスで確認する） |

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| ボリュームのサイズの上限が、論理データの上限でもある | 別の軸です。AWS は FlexVol のサイズの最大を 300 TiB と記載し、実機の論理データの上限は 1.25PB と表示されました |
| 資料の 640 TB が、今の FSx for ONTAP の論理データの上限である | 2026-12-27 の実機の値と一致しません。資料は 2023 年時点の記述です |
| FlexGroup にすれば、ボリュームの本数の上限は関係しない | 構成ボリュームも、ファイルシステムのボリュームの本数に数えます |
| FlexVol から変換すれば、均等な FlexGroup になる | 構成ボリュームが 1 つの FlexGroup になり、既存のデータは再配置されません |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| FlexVol と FlexGroup のサイズ、構成ボリュームのサイズとファイル数、変換、構成ボリュームの追加、ボリュームのタイプ | [AWS: Managing FSx for ONTAP volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html)（2026-12-27 に読みました） |
| ボリュームの本数、S3 Access Points を使うときの本数、スナップショットとバックアップの上限 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)（2026-12-27 に全文を読みました） |
| `logical-data-limit`、`logical-data-size`、`logical-data-percent` のフィールド | [NetApp: volume efficiency show](https://docs.netapp.com/us-en/ontap-cli/volume-efficiency-show.html)（2026-12-27 に読みました） |
| 資料（2023 年時点）の 130、306、312、406 ページ | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive Rev 3.0](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（2023-03） |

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
| 3 | `aws fsx describe-volumes` の件数を数える | ボリュームの本数と、上限との差 |

```bash
# Amazon FSx API: volume style and size (read-only)
aws fsx describe-volumes --filters Name=file-system-id,Values=<file-system-id>
```

```text
::> volume efficiency show -vserver <svm> -volume <volume> -fields logical-data-limit,logical-data-size,logical-data-percent
```

### 期待結果

```text
describe-volumes の OntapConfiguration.VolumeStyle が FLEXGROUP なら FlexGroup、FLEXVOL なら FlexVol。
volume efficiency show は、ボリュームごとに logical-data-limit、logical-data-size、logical-data-percent を表示する。
このノートの観測では、FlexVol が 1.25PB、構成ボリュームが 2 つの FlexGroup が 2.50PB だった。
読んだ値が違っても、ONTAP のバージョンや構成による差として読む。このノートの値と比べて故障とは判断しない
```

## Read next

[FlexGroup はどこで負荷を分散し、作成後に何が動かないのか？](flexgroup-balances-at-file-creation-not-afterward.md)
