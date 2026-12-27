---
title: FSx for ONTAP のコンソールが効率化を Enabled と表示するのは、ONTAP の設定が FSx for ONTAP の管理する 4 項目と一致するときだけで、後処理の圧縮は既定で無効になっている
lifecycle: [design, operate]
domains: [cost]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html
lang: ja
---

# Amazon FSx for NetApp ONTAP の効率化は、ONTAP の設定が FSx for ONTAP の 4 項目と一致するときだけ Enabled と表示される

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)

---

コンソールで効率化が Disabled と表示されるボリュームがあり、移行したボリュームで効率化が働いているのか分からない、後処理の圧縮を有効にする方法が分からない、という読者に向けたノートです。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の重複排除、圧縮、コンパクションの既定と、「Storage Efficiency status」の意味を扱います。

> **区分**: `documented`。AWS の文書（出典 A〜C、2026-12-27 に読んだ）と、NetApp の資料（2023 年時点の記述）を出典にします。「実機での確認」の節だけが、1 つの環境での 1 回の読み取りです。

## このノートで学べること

- FSx for ONTAP が効率化の有効化で適用する 4 項目と、それぞれの適用の時期
- コンソールが Disabled と表示する条件と、Enabled に戻す 2 つの方法
- 後処理の圧縮が既定で無効な理由と、有効にする手順の要点
- 2023 年の資料の記述のうち、現行の AWS の文書と違う点

## このノートが答えないこと

- 効率化による削減量の見積もり（削減量はデータの内容で決まり、このノートでは測っていません。（確かめる条件は[測っていないこと](#測っていないこと)の表））
- 効率化の削減が請求をどう変えるか（[課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)に書いています）

---

## 結論

- FSx for ONTAP が効率化の有効化で適用する設定は、圧縮はインライン、重複排除はインラインと背景の両方、ボリューム横断の重複排除はなし、コンパクションはインラインの 4 項目です。
- コンソール、API、AWS CLI が `Enabled` と報告するのは、ONTAP のボリュームの設定がこの 4 項目と一致するときだけです。ONTAP CLI や REST API で設定を変えたボリュームと、オンプレミスの ONTAP から移したボリュームは、効率化が働いていても `Disabled` と報告されます。戻し方は 2 つあります（[戻し方](#戻し方)）。
- 後処理の圧縮（inactive data compression）は、性能への影響のため既定で無効です。有効にするには ONTAP CLI で diagnostic 権限に入る必要があり、対象は SSD に 14 日以上置かれたデータです。
- 背景の効率化は、capacity pool へ階層化されたあとのデータには行われません。SSD にいる間に得た削減は、階層化されても保たれます。

---

## 既定の効率化の 4 項目

ONTAP はファイルを 4 KiB のブロックに分け、効率化はファイルでなくブロックの単位で行います。AWS は、コンソール、API、AWS CLI で効率化を有効にするよう勧めています（最適な設定が適用されるため）。

| 項目 | 既定 | 適用の時期 | 出典 |
|---|---|---|---|
| 圧縮 | 8 KB の圧縮グループ | インライン（書き込み前にメモリ内） | 出典 A |
| 重複排除 | ボリューム内のみ。ボリューム横断は対応しない | インラインと、変更ログをもとに一定の間隔で走る背景 | 出典 A |
| コンパクション | 4 KB に満たない部分ブロックを 1 つの 4 KB ブロックにまとめる | インライン | 出典 A |
| 後処理の圧縮 | 無効 | SSD に 14 日以上置かれたデータに対して、有効にしたとき | 出典 B |

ONTAP は 4 KB の書き込みごとに重複排除を適用するので、4 KB より小さい書き込みの多い負荷では、重複排除の削減が小さくなります。データ保護（DP）ボリュームには効率化を有効にできません。ただし、複製元の読み書き可能（RW）ボリュームで得た削減は、複製先の DP ボリュームに保たれます。

---

## 階層化との関係

出典 A は効率化の 2 つの時期を分けています。インラインは書き込み前にメモリ内で行い、背景は SSD 層のデータに対して定期的に行います。

- 背景の効率化は、capacity pool へ階層化されたあとのデータには行われません。
- SSD にいる間に得た削減は、階層化されても保たれます。
- 階層化ポリシーが `Auto` のとき、データは冷却期間のあいだ SSD に置かれ、その間に背景の重複排除が定期的に走ります。頻度はデータの変化率で自動調整されます（出典 B）。
- 階層化ポリシーが `All` のとき、データはすぐ capacity pool へ移ります（出典 B）。NetApp の資料（出典 D の 372 ページ、ONTAP 9.11.1P3 の新規ボリューム、2023 年時点）は、`All` ではインラインの重複排除と圧縮のあとプライマリ層に書かれ、すぐ読み出して capacity pool へ階層化されるので、後処理の重複排除は行われない（行えない）と書いています。同じ資料は、`Auto` ではインライン処理のあと自動の後処理の重複排除で減らされ、指定の期間（既定 31 日）プライマリ層にとどまり、アクセスされなければ 4 KB のブロック 1,024 個で 1 つのオブジェクトになって capacity pool に階層化される、と書いています。このオブジェクトの大きさの記述は 2023 年の資料のもので、現行の AWS の文書にはありません。

階層化ポリシーの選び方は[階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)に書いています。

---

## コンソールが Disabled と表示する条件と戻し方

### 条件

「Storage Efficiency status」が `Enabled` になるのは、ONTAP のボリュームの効率化の設定が、FSx for ONTAP が使う設定（前節の 4 項目）と一致するときだけです。次のボリュームは設定が一致せず、効率化が働いていても `Disabled` と報告されます。

- ONTAP CLI や REST API で効率化の設定を変えたボリューム
- オンプレミスの ONTAP から移したボリューム

移行したボリュームは、表示が Disabled でも効率化が働いていることがあります。移行後に ONTAP 側の設定を読んで確かめます。手順は、このノートの末尾の確認手順の節にあります。

### 戻し方

方法は 2 つあります。

AWS CLI で有効にします。

```bash
aws fsx update-volume --volume-id <vol-id> \
  --ontap-configuration StorageEfficiencyEnabled=true
```

ONTAP CLI で有効にし、4 項目を設定します。

```text
volume efficiency on -vserver <svm> -volume <vol>
volume efficiency modify -vserver <svm> -volume <vol> -inline-dedupe true -inline-compression true -data-compaction true -compression true
```

### Cloud Volumes ONTAP から移したボリュームの注意

圧縮の種類が `secondary` のボリュームを FSx for ONTAP の設定にするには、先に既存の圧縮の削減を元に戻し（undo）、`adaptive` で圧縮を有効にし直す必要があります。負荷の高い操作なので、本番のボリュームでは計画してから行います。

---

## 後処理の圧縮の既定と有効化

### 既定と対象

圧縮は、既定ではインラインの 8 KB の圧縮グループです。後処理の圧縮は、ワークロードへの性能の影響のため既定で無効です（出典 B）。有効にすると、SSD 上の冷たいデータを 32 KB の圧縮グループでさらに圧縮します（出典 A）。CPU とディスク IOPS を使う重い処理になりうるので、AWS は有効にする前に性能への影響を評価することを勧めています。

### 有効化の手順の要点

出典 B の手順は次のとおりです。

1. ONTAP CLI で diagnostic 権限に入る。
2. `volume efficiency inactive-data-compression modify -vserver <svm-name> -volume <vol-name> -is-enabled true` を実行する。

ONTAP が後処理の圧縮を行うのは、SSD に 14 日以上置かれたデータです。より早く行うには、`-threshold-days 5 -threshold-days-min 2 -threshold-days-max 14` のように変えます。この例は、5 日アクセスされていないデータに適用します。

### 複製先での扱い

SnapMirror で移すと、重複排除・圧縮されたデータはその状態のまま移ります（出典 C）。ただし、移行先の DP ボリュームの階層化ポリシーが `All` のとき、ONTAP は移行元の後処理の圧縮の削減を移行先に保ちません。保つには、階層化ポリシーを `Auto` にし、移行先で inactive-data-compression を有効にして、削減を再適用します。

有効化したあとの削減量と、CPU と IOPS への影響は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 資料と現行の差

次の表は、NetApp の「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03、出典 D）の記述と、現行の記述を並べたものです。資料の記述は 2023 年時点（ONTAP 9.10.0〜9.11.1）の説明です。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| バックグラウンドの圧縮は対応外（73〜74 ページ） | 既定で無効。diagnostic 権限で有効にできる | 出典 B |
| 「TSSE」の語で、hot データを 8 KB 単位でインライン圧縮し、cold（既定 14 日）になると 32 KB 単位で再圧縮する説明（99 ページ）。FSx for ONTAP の挙動は「若干異なる」とだけ書かれている | 現行の AWS の文書に「TSSE」の語は出ない。32 KB は inactive data compression の説明で、AWS は「インラインの二次圧縮」と書いていない | 出典 A、B |
| 圧縮は削減が 50%（二次圧縮は 25%）を超える場合のみ行う（76 ページ。NetApp の TR-4476 の記述） | AWS の文書にこの割合の記述はない | 出典 A、B |
| 既定の効率化の出力（`volume efficiency show`、ONTAP 9.10.0）は、Compression が Disabled、Inline Compression が Enabled、Efficiency Policy が auto（103〜105 ページ） | ONTAP 9.19.1P4D3 の実機で、背景の圧縮が false、インライン圧縮が true、ポリシーが auto（[実機での確認](#実機での確認)） | 出典 D、E |

50% と 25% のしきい値が FSx for ONTAP でも同じかは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 実機での確認

東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、fsxadmin、2026-12-27 に読んだ値です。各項目 1 回の観測で、読み取りと権限の昇格だけを行い、設定は変えていません。

- `set -privilege diagnostic -confirmations off` は、エラーなしで受け付けられました。権限を上げられた観測で、AWS の文書の「diagnostic 権限で実行」と矛盾しません。
- advanced 権限で `volume efficiency inactive-data-compression show` が読めました。9 本のボリュームすべてで Is-Enabled が false、Compression-Algorithm は `lzopro`、Scan Mode は `-` でした。後処理の圧縮が既定で無効という記述と合います。
- `volume efficiency show` は、8 本のうち 6 本が `Enabled`（schedule は `-`、policy は `auto`）、2 本が `Disabled` でした。schedule が `-` で policy が `auto` の表示は、背景の重複排除が時刻指定でなく変更量に応じて動くという出典 B の記述と合います。この表示の読み方は、NetApp の ONTAP の文書を読んでいないので、そこまで言い切りません。
- `Disabled` の 1 本（`vol_dr_test`）は DP ボリュームでした（state Disabled、schedule と policy が `-`、Logical Data Limit 4KB）。DP ボリュームには効率化を有効にできないという出典 A の記述と合います。もう 1 本（RW、policy は auto）の理由は読んでいません。
- RW の `testvol01` は、compression false（背景の圧縮が無効）、inline-compression true、compression-type adaptive、inline-dedupe true、data-compaction true、cross-volume-inline-dedupe false、cross-volume-background-dedupe false でした。FSx for ONTAP が有効化で適用する 4 項目と合います。
- `volume efficiency policy show` は、各 SVM に `auto`（スケジュールなし）、`default`（daily）、`inline-only` を示しました。

後処理の圧縮を有効にする操作は変更操作なので実行していません。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 後処理の圧縮を有効にした前後の削減量と CPU の変化 | 費用と共有環境への影響（変更操作） | 専用の検証用ファイルシステム 1 台、検証用ボリューム 1 本への変更操作の承認、`-threshold-days` で指定した日数を超える観測期間（例: 2 日以上） | diagnostic 権限で `volume efficiency inactive-data-compression modify -vserver <svm> -volume <vol> -is-enabled true -threshold-days 5 -threshold-days-min 2 -threshold-days-max 14` を実行し、前後で `volume show-space -vserver <svm> -volume <vol>` と Amazon CloudWatch の CPUUtilization を比べる |
| 圧縮の 50% と 25% のしきい値が FSx for ONTAP でも同じか | 対象外 | AWS か NetApp が FSx for ONTAP での値を公開すること。公開されていないので、観測する手段がない | 公開されたページを読む（実行する手順はない） |
| `Disabled` と表示される RW ボリューム 1 本（policy は auto）の理由 | 時間 | 同じファイルシステムで、fsxadmin の advanced 権限が使えること | `volume efficiency show -vserver <svm> -volume <vol> -instance` を読み、4 項目と比べる |

---

## 自環境での確認手順

1. AWS CLI で、ボリュームの表示を読みます。

   ```bash
   aws fsx describe-volumes --volume-ids <vol-id> \
     --query 'Volumes[0].OntapConfiguration.StorageEfficiencyEnabled'
   ```

2. ONTAP CLI で、実際の設定を読みます。

   ```text
   volume efficiency show -vserver <svm> -volume <vol> -instance
   volume efficiency inactive-data-compression show -vserver <svm>
   ```

3. 表示が `false`（Disabled）で、設定が 4 項目と一致しないなら、ボリュームが DP ボリュームか、設定を変えたか、移行したボリュームかを調べます。DP ボリュームは有効にできません。
4. 戻す前に、本番のボリュームでは、効率化の変更が性能に与える影響を評価します。圧縮の種類が `secondary` のボリュームは、先に削減を元に戻す必要があります。

---

## 出典

| 記号 | 出典 | 読んだ日 |
|---|---|---|
| A | [Managing storage efficiencies](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html)（AWS） | 2026-12-27 |
| B | [Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)（AWS） | 2026-12-27 |
| C | [Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html)（AWS）の DP ボリュームの注記 | 2026-12-27 |
| D | [Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（NetApp、Rev 3.0、2023-03）の 73〜76、99、103〜105、372 ページ | 2026-12-27 |
| E | 実機の読み取り（上の「実機での確認」） | 2026-12-27 |

---

## 関連ドキュメント

- [課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)
- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](fsx-ontap-tiering-and-retrieval-policy-measured.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [Domain — コスト](../README.md)
