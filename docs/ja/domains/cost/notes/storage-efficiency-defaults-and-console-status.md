---
title: コンソールの効率化の表示が Enabled になるのは、ONTAP の設定が FSx for ONTAP の 4 つの設定と一致するときだけ
lifecycle: [design, operate]
domains: [cost]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html
lang: ja
---

# コンソールの効率化の表示が Enabled になるのは、ONTAP の設定が FSx for ONTAP の 4 つの設定と一致するときだけ

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)

---

コンソールで効率化が Disabled と表示されるボリュームがあり、移行したボリュームで効率化が働いているのか分からない、後処理の圧縮を有効にする方法が分からない、という読者に向けたノートです。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の重複排除、圧縮、コンパクションの既定と、「Storage Efficiency status」の意味を扱います。

> **区分**: `documented`。AWS の文書（Managing storage efficiencies、Volume storage capacity、SnapMirror での移行の 3 ページ。いずれも 2026-12-27 に読みました）と、NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月、[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）の記述を、分けて書きます。

> **実機の環境**: 東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドだけを実行しました（各 1 回）。以降、このファイルシステムを「この検証用ファイルシステム」と呼びます。結果は「実機での確認」の節にあります。

## このノートで分かること

- FSx for ONTAP が効率化の有効化で適用する 4 つの設定と、それぞれの適用の時期
- コンソールが Disabled と表示する条件と、Enabled に戻す 2 つの方法
- 後処理の圧縮が既定で無効な理由と、有効にする手順
- 2023 年の Tech Deep Dive の記述のうち、現行の AWS の文書と違う点

## このノートが答えないこと

- 効率化による削減量の見積もり（削減量はデータの内容で決まります。測っていません。確かめる条件は[測っていないこと](#測っていないこと)の表）
- 効率化の削減が請求をどう変えるか（[課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)に書いています）

---

## 結論

- FSx for ONTAP が効率化の有効化で適用する 4 つの設定は、次のとおりです。圧縮はインライン、重複排除はインラインと背景の両方、ボリューム横断の重複排除はなし、コンパクションはインラインです。後処理の圧縮は、この 4 つに含まれません。
- コンソール、API、AWS CLI が `Enabled` と報告するのは、AWS の文書によると、ONTAP のボリュームの設定が FSx for ONTAP の 4 つの設定と一致するときだけです。ただし、実機で `Enabled` だった RW ボリュームは、ONTAP の `compression`（後処理の圧縮）が `false` でした。AWS の文書の ONTAP CLI の手順は `-compression true` を含み、実機の `compression`（`false`）と食い違います。コンソールの `Enabled` が、ONTAP の `compression` の値を判定に使うのか、4 つの設定との一致だけで決まるのかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。AWS CLI で有効にする方法を先に使います。
- ONTAP CLI や REST API で設定を変えたボリュームと、オンプレミスの ONTAP から移したボリュームは、効率化が働いていても `Disabled` と報告されます。戻し方は 2 つあります（[戻し方](#戻し方)）。
- 後処理の圧縮（inactive data compression。SSD 上のコールドデータを後から圧縮する機能）は、性能への影響のため既定で無効です。有効にするには、ONTAP CLI で diagnostic 権限（advanced より上の権限）に入る必要があり、対象は SSD に 14 日以上置かれたデータです（[有効化の手順](#有効化の手順)）。
- 背景の効率化は、capacity pool（階層化されたデータを置く層）へ階層化されたあとのデータには行われません。SSD にいる間に得た削減は、階層化されても保たれます。

---

## 既定の効率化の設定

ONTAP はファイルを 4 KiB のデータブロックに分け、効率化はファイルでなくブロックの単位で行います。AWS の文書は、データブロックを 4 KiB、書き込みと圧縮グループの大きさを KB（8 KB、32 KB など）と書くので、このノートも、ブロックは KiB、書き込みと圧縮グループは KB と、AWS の表記に合わせて書きます。AWS は、コンソール、API、AWS CLI で効率化を有効にするよう勧めています（最適な設定が適用されるため）。

次の表は、FSx for ONTAP が適用する 4 つの設定です。AWS の「Managing storage efficiencies」ページに書かれています。

| 設定 | 既定 | 適用の時期 |
|---|---|---|
| 圧縮 | 8 KB の圧縮グループ | インライン（書き込み前にメモリ内） |
| 重複排除 | ボリューム内のみ | インラインと、変更ログをもとに一定の間隔で走る背景 |
| ボリューム横断の重複排除 | 使わない。FSx for ONTAP は対応しない | 適用しない |
| コンパクション | 4 KB に満たない部分ブロックを 1 つの 4 KB ブロックにまとめる | インライン |

次の表の設定は、4 つに含まれません。

| 設定 | 既定 | 適用の時期 | 出典 |
|---|---|---|---|
| 後処理の圧縮 | 無効 | SSD に 14 日以上置かれたデータに対して、有効にしたとき | AWS の「Volume storage capacity」ページ |

ONTAP は 4 KB の書き込みごとに重複排除を適用するので、4 KB より小さい書き込みの多い負荷では、重複排除の削減が小さくなります。データ保護（DP）ボリュームには効率化を有効にできません。ただし、複製元の読み書き可能（RW）ボリュームで得た削減は、複製先の DP ボリュームに保たれます。

---

## 階層化との関係

AWS の「Managing storage efficiencies」ページは、効率化の 2 つの時期を分けています。インラインは書き込み前にメモリ内で行い、背景は SSD 層のデータに対して定期的に行います。

- 背景の効率化と、SSD にいる間に得た削減の扱いは、結論の最後の項目のとおりです。
- 階層化ポリシーが `Auto` のとき、データは冷却期間（アクセスされない日数がこの値に達すると、コールドと判定される。既定 31 日）のあいだ SSD に置かれ、その間に背景の重複排除が定期的に走ります。頻度はデータの変化率で自動調整されます（AWS の「Volume storage capacity」ページ）。
- 階層化ポリシーが `All` のとき、データは SSD に書かれたあと、背景の処理で capacity pool へ移ります（AWS の「Volume storage capacity」ページ）。
- AWS の移行のページは、この階層化は即時ではないと書いています。
- 階層化ポリシーと取得ポリシーの測定ノートでは、`All` のボリュームに書いたデータのうち、書き込みを終えた時刻を含む 5 分間の測定点までに capacity pool へ階層化された割合が 72.7% でした。この割合は、CloudWatch の階層別の使用量のうち、capacity pool が占める割合です（東京リージョン、第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、2026-12-25。[測定](fsx-ontap-tiering-and-retrieval-policy-measured.md)）。

次の 2 つは、Tech Deep Dive の 372 ページの記述です。ONTAP 9.11.1P3 の新規ボリュームの場合で、2023 年時点です。

- `All`: インラインの重複排除と圧縮のあと SSD に書かれ、書き込み直後に読み出して capacity pool へ階層化されるので、後処理の重複排除は行われません。この記述は Tech Deep Dive のもので、現行の AWS の文書は、`All` の SSD 滞在中の効率化に触れていません。
- `Auto`: インライン処理のあと、自動の後処理の重複排除で減らされ、指定の期間（既定 31 日）SSD にとどまります。その間アクセスされないブロックは、4 KB のブロック 1,024 個（4 MB）で 1 つのオブジェクトになって capacity pool に階層化されます。このオブジェクトの大きさの記述は、現行の AWS の文書にはありません。

階層化ポリシーの選び方は[階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)に書いています。

---

## コンソールが Disabled と表示する条件と戻し方

### 条件

「Storage Efficiency status」が `Enabled` になるのは、ONTAP のボリュームの効率化の設定が、FSx for ONTAP が使う 4 つの設定と一致するときだけです。次のボリュームは設定が一致せず、効率化が働いていても `Disabled` と報告されます。

- ONTAP CLI や REST API で効率化の設定を変えたボリューム
- オンプレミスの ONTAP から移したボリューム

移行したボリュームは、表示が Disabled でも効率化が働いていることがあります。移行後に ONTAP 側の設定を読んで確かめます。手順は[自環境での確認手順](#自環境での確認手順)にあります。

### 戻し方

**実行する前に、対象のボリュームの `volume efficiency show -vserver <svm> -volume <vol> -instance` の出力を保存します。** 変わる項目を、実行の前後で比べるためです。NetApp のドキュメントによると、`volume efficiency modify -compression true` は圧縮を有効にするだけで、既存のデータは圧縮されません。既存のデータを処理するには、`volume efficiency start -scan-old-data` が別に要ります（CPU とディスクを使う処理は、この別の操作で起きます）。AWS の手順の `volume efficiency on` が既存データの処理を始めるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

方法は 2 つあります。AWS は、1 つ目を先に使うよう勧めています（最適な設定が適用されるため）。

AWS CLI で有効にします。

```bash
aws fsx update-volume --volume-id <vol-id> \
  --ontap-configuration StorageEfficiencyEnabled=true
```

ONTAP CLI で有効にし、4 つの設定を指定します。AWS の文書のコマンドです。

```text
volume efficiency on -vserver <svm> -volume <vol>
volume efficiency modify -vserver <svm> -volume <vol> -inline-dedupe true -inline-compression true -data-compaction true -compression true
```

> **注意**: このコマンドは `-compression true` を含みます。`-compression` は、NetApp のコマンドリファレンスでは後処理（背景）の圧縮の設定で、インライン圧縮を有効にする前提でもあります。そのため、AWS の文書のこのコマンドは、`compression` を `true` にし、後処理の圧縮を有効にする可能性があります。この検証用ファイルシステムで `Enabled` と報告されていたボリュームは、`compression` が `false` でした（[実機での確認](#実機での確認)）。この食い違いの理由は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。ONTAP CLI の前に、AWS CLI の方法を試します。

元へ戻すときは、保存した出力を見て、次の順に行います。権限は、`volume efficiency modify` が admin 権限で実行でき、`-compression-type` だけが advanced 権限のパラメーターです（NetApp の `volume efficiency modify`、2026-12-27 に読みました）。

1. 保存した出力の State が `Disabled` なら、`volume efficiency off -vserver <svm> -volume <vol>` で戻します。
2. 保存した出力の Storage Efficiency Mode が `efficient` なら、圧縮の設定は `volume efficiency modify -vserver <svm> -volume <vol> -storage-efficiency-mode efficient` だけで戻します。NetApp のコマンドリファレンスの書式では、`-storage-efficiency-mode` は、`-compression`、`-inline-compression`、`-compression-type` と同時に指定できません。`efficient` は auto adaptive compression を設定し、インラインの重複排除とボリューム横断の重複排除を有効にしようとします。
3. 保存した出力の Storage Efficiency Mode が `default` なら、保存した Compression、Inline Compression の値を指定し直します。Inline Compression を `true` にできるのは Compression が `true` のときだけなので、1 回の `volume efficiency modify` に両方を並べます。Compression Type も指定し直すときだけ、`set -privilege advanced` に上げ、終わったら `set -privilege admin` で戻します。
4. Inline Dedupe、Data Compaction、Cross Volume Inline Dedupe、Cross Volume Background Dedupe は、書式の上で mode と同時に指定できます。保存した値と違っていれば、`-inline-dedupe`、`-data-compaction`、`-cross-volume-inline-dedupe`、`-cross-volume-background-dedupe` で指定し直します。
5. 実行の前後で `volume efficiency show -vserver <svm> -volume <vol> -instance` を比べ、保存した出力と一致したかを読みます。

この戻し方の実行は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。`efficient` を指定し直しても、保存した出力と同じ状態（たとえば `compression` が `false` のままインライン圧縮が `true`）になるかは、手順 5 の比較で確かめます。`volume efficiency modify` は、影響として CPU を使う後処理を起動する可能性があります。フェイルオーバーや性能への影響が書かれているかは、AWS の文書で確認していません（同じ表）。設定の変更は、上の手順で元の値へ戻せる操作です。

AWS CLI で `StorageEfficiencyEnabled=true` にしたときに適用される設定は、AWS の文書が 4 つ（圧縮はインライン、重複排除はインラインと背景、ボリューム横断はなし、コンパクションはインライン）と書いています。書かれていないのは、ボリュームごとの `compression`、`compression-type`、`storage-efficiency-mode` の扱いです。実行の前後で `volume efficiency show -instance` の出力を比べて、差分を残してください。

### Cloud Volumes ONTAP から移したボリュームの注意

AWS の文書によると、圧縮の種類（ONTAP の `compression-type`。`volume efficiency show -instance` で読めます）が `secondary` のボリュームを FSx for ONTAP の設定にするには、先に既存の圧縮の削減を元に戻し（undo）、圧縮の種類を `adaptive` にして圧縮を有効にし直す必要があります。この操作は、CPU とディスクを多く使うので、本番のボリュームでは計画してから行います。

NetApp のドキュメント（Moving between secondary compression and adaptive compression、2026-12-27 に読みました）は、手順の順序を次のように書いています。効率化を無効にし、advanced 権限で `volume efficiency undo`（圧縮したデータを展開する）を実行し、admin 権限へ戻し、状態が idle になったことを確かめ、効率化を有効にし、圧縮の種類を指定して圧縮を有効にします。展開したデータを置ける空き容量が、ボリュームに要ります。展開した分は、ボリュームの使用量を増やします。Snapshot が圧縮された状態のブロックを保持している間は、その分の領域が解放されないので、実行の前に、ボリュームとファイルシステムの SSD に、展開後の大きさ以上の空きがあることを `volume show` と `df` で確かめます。

---

## 後処理の圧縮の既定と有効化

### 既定と対象

圧縮は、既定ではインラインの 8 KB の圧縮グループです。後処理の圧縮は、ワークロードへの性能の影響のため既定で無効です（AWS の「Volume storage capacity」ページ）。有効にすると、SSD 上のコールドデータを 32 KB の圧縮グループでさらに圧縮します（AWS の「Managing storage efficiencies」ページ）。CPU とディスク IOPS を使う重い処理になりうるので、AWS は有効にする前に性能への影響を評価することを勧めています。

### 有効化の手順

AWS の「Volume storage capacity」ページの手順は次のとおりです。

1. ONTAP CLI で `set -privilege diagnostic` を実行して、diagnostic 権限に入ります。NetApp のコマンドリファレンスは、advanced 権限に入るときに「NetApp の担当者に指示されたときだけ使う」という警告を出すと書いています。diagnostic 権限は、それより上の権限です。AWS の文書の手順を実行するときだけ使い、権限を上げるときの確認のプロンプトには、内容を読んでから答えます。
2. 現在の状態を読みます。`volume efficiency inactive-data-compression show -vserver <svm-name> -volume <vol-name>`
3. `volume efficiency inactive-data-compression modify -vserver <svm-name> -volume <vol-name> -is-enabled true` を実行します。
4. 終わったらすぐ `set -privilege admin` で権限を戻します。

元へ戻すときは、手順 3 の `-is-enabled true` を `false` にします。`false` は、後処理の圧縮を止めます。圧縮済みのデータが元の大きさへ戻るかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

後処理の圧縮の対象は、既定では SSD に 14 日以上置かれたデータです。`-threshold-days` で、この日数を変えられます。AWS の文書の例は、5 日アクセスされていないデータに適用するためのものです。

変更の前に、手順 2 の `show` の出力から、`Threshold`、`Threshold Upper Limit`、`Threshold Lower Limit`、`Tuning Enabled` の 4 つを控えます。この検証用ファイルシステムの 1 本では、それぞれ 14（日）、21、14、`true` でした（読み取りのみ、1 回）。戻すときは、控えた 4 つ（`-threshold-days`、`-threshold-days-max`、`-threshold-days-min`、`-tuning-enabled`）を、同じ `modify` で指定し直します。

```text
volume efficiency inactive-data-compression modify -vserver <svm-name> -volume <vol-name> -threshold-days 5 -threshold-days-min 2 -threshold-days-max 14
```

NetApp のコマンドリファレンスによると、`-threshold-days-min` と `-threshold-days-max` は、`-threshold-days` に指定できる値の範囲です。`-threshold-days` は、この範囲に収まる値にします。NetApp のリファレンスは、`-threshold-days-min` の範囲を 1 以上、`-threshold-days-max` の範囲を 60 以下と書いています（2026-12-27 に読みました）。リファレンスは、このコマンドの権限を advanced と書いています。AWS の文書は diagnostic と書いています。どちらの権限で通るかは、変更操作なので確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。このノートは AWS の文書の手順に従いますが、NetApp のリファレンスが advanced と書くので、advanced で実行できる可能性があります。diagnostic は NetApp のサポート向けの権限なので、AWS の手順を実行する必要がある場合に限って使います。

### 複製先での扱い

SnapMirror で移すと、重複排除と圧縮をかけたデータは、その状態のまま移ります（AWS の「SnapMirror での移行」ページ）。ただし、移行先の DP ボリュームの階層化ポリシーが `All` のとき、ONTAP は移行元の後処理の圧縮の削減を移行先に保ちません。保つには、階層化ポリシーを `Auto` にし、移行先で後処理の圧縮を有効にして、削減を再適用します。

有効にしたあとの削減量、CPU、ディスク IOPS への影響は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## Tech Deep Dive と現行の差

次の表は、Tech Deep Dive の記述（ONTAP 9.10.0〜9.11.1 の 2023 年時点の説明）と、現行の記述を並べたものです。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| バックグラウンドの圧縮は対応外（73〜74 ページ） | 既定で無効。diagnostic 権限で有効にできる | AWS の「Volume storage capacity」ページ |
| 温度に応じた効率化の機能（Tech Deep Dive は TSSE と呼ぶ）の説明（99 ページ） | 現行の AWS の文書に「TSSE」の語は出ない | AWS の「Managing storage efficiencies」ページ、「Volume storage capacity」ページ |
| TSSE は、アクセスの多いデータを 8 KB の単位でインライン圧縮し、14 日アクセスがないデータを 32 KB の単位で再圧縮する（99 ページ） | 32 KB の単位は inactive data compression の説明。AWS は「インラインの二次圧縮」とは書いていない | AWS の「Managing storage efficiencies」ページ |
| FSx for ONTAP での TSSE の挙動は「若干異なる」とだけ書かれている（99 ページ） | 違いの内容は、AWS の文書に書かれていない | AWS の「Managing storage efficiencies」ページ |
| インライン圧縮は、圧縮で 50% を超えて小さくなる場合だけ圧縮する。二次圧縮は 25% を超える場合だけである（76 ページ） | AWS の文書に、この割合の記述はない | AWS の「Managing storage efficiencies」ページ、「Volume storage capacity」ページ |
| ONTAP 9.5 以降は、コンパクションと組み合わせると、この閾値以下でも圧縮される（76 ページ。NetApp の TR-4476 の記述） | AWS の文書に、この組み合わせの記述はない | AWS の「Managing storage efficiencies」ページ |
| 既定の効率化の出力（`volume efficiency show`、ONTAP 9.10.0）は、Compression が Disabled、Inline Compression が Enabled、Efficiency Policy が auto（103〜105 ページ） | ONTAP 9.19.1P4D3 の実機で、背景の圧縮が false、インライン圧縮が true、ポリシーが auto（[実機での確認](#実機での確認)） | Tech Deep Dive、実機の読み取り |
| `All` は、インラインの重複排除と圧縮のあと SSD に書かれ、書き込み直後に読み出して capacity pool へ階層化される（372 ページ） | AWS の移行のページは、`All` の階層化は即時ではないと書く。「直後」がどのくらいかは、AWS の文書にない | AWS の「Migrating to Amazon FSx for NetApp ONTAP」ページ |

50% と 25% の閾値が FSx for ONTAP でも同じかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 実機での確認

この検証用ファイルシステムで、ONTAP CLI を `fsxadmin` で実行し、設定は変えていません。

- `set -privilege diagnostic` を実行して、diagnostic 権限に上げられました。後処理の圧縮を有効にする操作自体は、変更操作なので実行していません。
- advanced 権限で `volume efficiency inactive-data-compression show` を実行し、1 つの SVM の一覧を読みました。9 行のすべてで `Is-Enabled` が `false` でした。後処理の圧縮が既定で無効という記述と合います。9 行は、FlexGroup（複数の構成ボリュームでできた 1 つのボリューム）の構成ボリューム 2 本を別の行に数えた数です。次の項目の 8 本は、FlexGroup を 1 本と数えた数です。
- 同じ SVM で `volume efficiency show` を実行すると、8 本のうち 6 本が `Enabled`、2 本が `Disabled` でした。`Enabled` の 6 本は、schedule が `-`、policy が `auto` でした。NetApp のコマンドリファレンスによると、schedule の `-` は時刻のスケジュールがないことを示し、`auto` は書き込まれた新しいデータの量で効率化の処理が起動する設定です。したがって、この表示は、背景の重複排除が時刻でなく変更量で動くことを示します。
- `Disabled` の 2 本のうち 1 本は DP ボリュームでした（state が `Disabled`、schedule と policy が `-`）。DP ボリュームには効率化を有効にできないという AWS の記述と合います。もう 1 本は RW ボリュームで、policy は `auto` でした。このボリュームを `volume efficiency show -instance` で読むと（2026-12-27、admin 権限、1 回）、インライン圧縮、インラインの重複排除、コンパクション、背景の圧縮がすべて `false` でした。つまり、このボリュームは効率化の各機能が無効になっていて、`Disabled` の表示は実際の状態と一致します。
- `Enabled` の RW ボリューム 1 本を `volume efficiency show -instance` で読むと、compression が `false`（後処理の圧縮が無効）、inline-compression が `true`、compression-type が `adaptive`、inline-dedupe が `true`、data-compaction が `true`、cross-volume-inline-dedupe と cross-volume-background-dedupe が `false` でした。4 つの設定（圧縮はインライン、重複排除はインラインと背景、ボリューム横断なし、コンパクションはインライン）の記述と合います。
- NetApp のコマンドリファレンスは、インライン圧縮を有効にできるのは `-compression` が有効なときだけ、と書いています。上の観測（`compression` が `false` で、インライン圧縮が `true`）は、その記述と合いません。
- 同じボリュームの mode を advanced 権限で読むと（2026-12-27、1 回）、`storage-efficiency-mode` が `efficient` でした。NetApp のリファレンスは、`efficient` が auto adaptive compression を設定すると書いています。同じ SVM の `Enabled` でない 2 本（DP ボリュームと `Disabled` の RW ボリューム）の mode も `efficient` でした。`efficient` モードがこの組み合わせの理由かもしれませんが、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。
- 同じ RW ボリュームを、AWS CLI の `aws fsx describe-volumes` で読むと、`StorageEfficiencyEnabled` は `True` でした（読み取りのコマンド、2026-12-27 に 1 回）。ONTAP 側の `compression` が `false` でも、FSx for ONTAP は `Enabled` と報告します。`Disabled` の RW ボリュームと DP ボリュームは、`StorageEfficiencyEnabled` が `False` でした。
- `volume efficiency inactive-data-compression show` の `Status` 列に、`FAILURE` と表示された行が 3 行ありました。そのうち 1 本を `-instance` で読むと（2026-12-27、advanced 権限、1 回）、`Is Enabled` が `false`、`Progress` が `IDLE`、`Status` が `FAILURE`、`Failure Reason` が「Inactive data compression disabled on volume」でした。したがって、この `FAILURE` は、そのボリュームで後処理の圧縮が無効だから出る状態で、処理の障害ではありません。残り 2 行の `Failure Reason` は読んでいません。`Threshold` の 14 日は、AWS の文書の 14 日と一致します。
- `volume efficiency policy show` は、5 つの SVM のそれぞれに `auto`（スケジュールなし）、`default`（daily）、`inline-only` の 3 つを示しました（15 件）。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 後処理の圧縮を有効にした前後の削減量と CPU の変化。無効にしたあとに、圧縮済みのデータが元の大きさへ戻るか | 予算 | 専用の検証用ファイルシステム 1 台と、検証用ボリューム 1 本への変更操作の承認。他の検証と共用しないこと（CPU の変化が他の利用者に影響する）。`-threshold-days` で指定した日数を超える観測期間（例: 2 日以上） | diagnostic 権限で `volume efficiency inactive-data-compression modify -vserver <svm> -volume <vol> -is-enabled true -threshold-days 5 -threshold-days-min 2 -threshold-days-max 14` を実行し、前後で `volume show-space -vserver <svm> -volume <vol>` と Amazon CloudWatch の CPUUtilization を比べる。終わったら `-is-enabled false` にして、同じ値を読む |
| 圧縮の 50% と 25% の閾値が FSx for ONTAP でも同じか | 技術的に難しい | AWS か NetApp が FSx for ONTAP での値を公開すること。公開されていないので、観測する手段がない | 公開されたページを読む（実行する手順はない） |
| ONTAP CLI の手順（`-compression true` を含む）を実行すると、FSx for ONTAP の報告と ONTAP の `compression` がどうなるか。AWS の手順の `volume efficiency on` が既存データの処理を始めるか | 予算 | 専用の検証用ボリューム 1 本と、変更操作の承認 | 実行の前後で `aws fsx describe-volumes` の `StorageEfficiencyEnabled` と、`volume efficiency show -instance` を比べ、CloudWatch の CPUUtilization を記録する |
| 「戻し方」の手順 2〜5（`-storage-efficiency-mode efficient` だけの指定）で、保存した出力と同じ設定に戻るか | 予算 | 専用の検証用ボリューム 1 本と、変更操作の承認。変更前の `volume efficiency show -instance` を保存してあること | 変更前の出力を保存し、手順 2〜5 を実行して、再び `volume efficiency show -instance` を読み、差分を比べる |
| `inactive-data-compression modify` が admin、advanced、diagnostic のどの権限で通るか | 予算 | 専用の検証用ボリューム 1 本と、変更操作の承認 | admin 権限で `-is-enabled true` を実行して結果を読み、権限エラーのときだけ advanced、次に diagnostic の順に上げる。実行のたびに `set -privilege admin` で戻す |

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
   ```

   `inactive-data-compression show` は、この検証用ファイルシステムでは advanced 権限で実行しました。次の順に実行します。

   ```text
   set -privilege advanced
   volume efficiency inactive-data-compression show -vserver <svm>
   set -privilege admin
   ```

   `set -privilege advanced` は、NetApp のサポートに指示されたときだけ使う権限だという警告と、続けるかの確認（y/n）を出します。読み取りのコマンドを 1 本だけ実行して、すぐ `admin` へ戻すので、y を入力します。

3. 表示が `false`（Disabled）で、設定が 4 つの設定と一致しないなら、ボリュームが DP ボリュームか、設定を変えたか、移行したボリュームかを調べます。DP ボリュームは有効にできません。
4. 戻す前に、本番のボリュームでは、効率化の変更が性能に与える影響を評価します。圧縮の種類が `secondary` のボリュームは、先に削減を元に戻す必要があります。

---

## 参照した一次情報

| 論点 | 出典 | 読んだ日 |
|---|---|---|
| 4 つの設定、Storage Efficiency status、戻し方、`secondary` の注意、インラインと背景の違い | [AWS: Managing storage efficiencies](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html) | 2026-12-27 |
| 後処理の圧縮の既定と有効化、`All` の動作、`Auto` の動作 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) | 2026-12-27 |
| 移行先の DP ボリュームの注記 | [AWS: Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) | 2026-12-27 |
| `All` の階層化が即時でないこと | [AWS: Migrating to Amazon FSx for NetApp ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html) | 2026-12-27 |
| `-schedule` の `-` と `auto`、`-compression`、`-inline-compression`、`-storage-efficiency-mode` と他のパラメーターの排他、`-compression-type` の権限 | [NetApp: volume efficiency modify](https://docs.netapp.com/us-en/ontap-cli/volume-efficiency-modify.html) | 2026-12-27 |
| `-threshold-days`、`-threshold-days-min`、`-threshold-days-max`、権限 | [NetApp: volume efficiency inactive-data-compression modify](https://docs.netapp.com/us-en/ontap-cli/volume-efficiency-inactive-data-compression-modify.html) | 2026-12-27 |
| `secondary` から `adaptive` への切り替えの手順 | [NetApp: Moving between secondary compression and adaptive compression](https://docs.netapp.com/us-en/ontap/volumes/move-between-secondary-adaptive-compression-task.html) | 2026-12-27 |
| advanced 権限の警告 | [NetApp: set](https://docs.netapp.com/us-en/ontap-cli/set.html) | 2026-12-27 |
| 2023 年時点の記述（73〜76、99、103〜105、372 ページ） | NetApp『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月、[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)） | 2026-12-27 |
| 読み取りの結果 | この検証用ファイルシステム（ONTAP CLI と `aws fsx describe-volumes`） | 2026-12-27 |

---

## 関連ドキュメント

- [課金は「確保した量」と「使った量」に分かれる](provisioned-versus-consumed.md)
- [FSx for ONTAP の階層化ポリシーと取得ポリシーの測定](fsx-ontap-tiering-and-retrieval-policy-measured.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [Domain — コスト](../README.md)
