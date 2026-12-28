---
title: SnapMirror は送り元の削減を保って転送し、帯域の制限は関係ごとの設定とグローバルスロットルの 2 通りある
lifecycle: [migrate, operate]
domains: [data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html
lang: ja
---

# SnapMirror は送り元の削減を保って転送し、帯域の制限は関係ごとの設定とグローバルスロットルの 2 通りある

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）への SnapMirror 移行や複製で、転送量と帯域をどう見積もり、どう絞るかを決める読者に向けたノートです。重複排除と圧縮の削減は、送り元の読み書き可能（RW）ボリュームで得た分が、転送先に保たれます。帯域の制限には、1 つの SnapMirror の関係だけを絞る方式と、ノード上のすべての SnapMirror と SnapVault の転送を絞る方式があり、併用できます。

このノートでは、次の語を使います。

- SnapMirror の関係: 送り元ボリュームと転送先ボリュームの 1 組です。
- DP ボリューム: データ保護（Data Protection）用の、転送先になる読み取り専用のボリュームです。
- ノード: ファイルシステムの HA ペアを構成するファイルサーバー 1 台です。
- Tech Deep Dive: NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月）です（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）。

## このノートで学べること

- 転送で削減が保たれる範囲と、保たれない場合（転送先の階層化ポリシーが `All` のとき）
- 帯域制限の 2 方式の設定場所、単位、制限がかかる範囲
- Mbps から KB/s への換算
- 2023 年の Tech Deep Dive の記述と、現行の AWS と NetApp の文書の差

## このノートが答えないこと

- 転送時間や必要な帯域の見積もり。Tech Deep Dive の例は 1 回の実行例で、一般化できません。
- 実機で削減が保たれるかの実測と、グローバルスロットルの設定変更。確かめる条件は、[測っていないこと](#測っていないこと)の表に書きました。

## 結論

- SnapMirror は、重複排除と圧縮された状態のままデータを移すので、転送時間と必要な帯域が減ります（AWS の SnapMirror 移行ガイド）。送り元で得た削減は、転送先の DP ボリュームに効率化を有効にできなくても保たれます（AWS の「Managing storage efficiencies」）。
- 転送先の階層化ポリシーが `All` のとき、送り元の後処理の圧縮の削減は、転送先に保たれません（AWS の SnapMirror 移行ガイド）。
- 帯域の制限は 2 方式です。関係ごとの制限は、その関係だけの帯域を絞ります。グローバルスロットルは、ノード 1 台ごとに、そのノードのすべての SnapMirror と SnapVault の転送の受信か送信の帯域を絞ります。2 方式は併用でき、関係ごとの帯域の合計がグローバルの値を超えると、グローバルの値が上限になります（NetApp のグローバルスロットルのページ）。
- 設定値の単位は、どちらも KB/s（キロバイト毎秒）で、ビット毎秒ではありません。100 Mbps は 12,500 KB/s です。
- 東京リージョンの検証用ファイルシステム（環境は「実機での読み取り」の節）では、グローバルスロットルを有効にするオプション `replication.throttle.enable` が表示されませんでした。`fsxadmin` が変更を許可されている `replication.throttle` 系のオプションは、受信と送信の上限の 2 つ（`replication.throttle.incoming.max_kbs` と `replication.throttle.outgoing.max_kbs`）です。この 2 つだけで制限がかかるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 転送で保たれる削減と、保たれない場合

AWS の SnapMirror 移行ガイドは、SnapMirror で移すと重複排除・圧縮されたデータがその状態のまま移り、転送時間と必要な帯域が減ると記載しています。送り元の Snapshot も、転送先に保たれます。

| 場合 | 削減の扱い | 根拠 |
|---|---|---|
| 送り元の RW ボリュームで得た削減 | 転送先の DP ボリュームに保たれる。DP ボリュームには効率化を有効にできない | AWS の「Managing storage efficiencies」 |
| 送り元の後処理の圧縮の削減で、転送先の階層化ポリシーが `All` | 転送先に保たれない | AWS の SnapMirror 移行ガイド |
| 送り元の後処理の圧縮の削減を保つため、転送先の階層化ポリシーを `Auto` にし、転送先で inactive-data-compression を有効にして削減を再適用する | 再適用すれば保てる | AWS の SnapMirror 移行ガイド |
| 転送先で capacity pool へ階層化されたあとのデータ | 背景の効率化は行われない。SSD にあった間に得た削減は、階層化後も保たれる | AWS の「Managing storage efficiencies」 |

FSx for ONTAP は、クライアントの通信を、階層化・ストレージ効率化・バックアップより優先します。移行中は、SSD 層の使用率が 80% を超えないかを監視します（AWS の SnapMirror 移行ガイド）。

SnapMirror は、初回の転送のあと、変更されたブロックだけを転送します（AWS の SnapMirror 複製ガイド）。

## 帯域制限の 2 方式

| 方式 | 設定する場所 | 単位 | 範囲 |
|---|---|---|---|
| 関係ごと（作成時） | AWS CLI の `--throttle-in-kbps`（`0` は無制限）か、ONTAP CLI の `snapmirror create ... -throttle` | KB/s | その関係だけの最大帯域 |
| 関係ごと（作成後） | AWS CLI の `update-snapmirror-relationship --throttle-in-kbps` か、ONTAP CLI の `snapmirror modify -throttle` | KB/s | その関係だけの最大帯域 |
| グローバル | ONTAP CLI の `options` コマンドで、`replication.throttle.incoming.max_kbs` と `replication.throttle.outgoing.max_kbs` を設定する | KB/s | ノード 1 台の、すべての SnapMirror と SnapVault の転送 |

AWS CLI の `--throttle-in-kbps` は、名前に `kbps` とありますが、AWS CLI のリファレンスは、単位を KB/s（キロバイト毎秒）と書いています。作成後に更新した値は、SnapMirror ポリシーのスロットル（ポリシーに設定された帯域の上限）より優先されます（AWS CLI のリファレンス、2026-12-27 に読みました）。このノートが 2 方式と呼ぶのは、関係に付ける値とグローバルスロットルです。ポリシーのスロットルは、このノートでは読んでいません。ONTAP CLI では `-throttle unlimited` も指定できます（AWS の SnapMirror 移行ガイド）。

グローバルスロットルのオプションは、次のとおりです（NetApp のグローバルスロットルのページ）。

| オプション | 意味 |
|---|---|
| `replication.throttle.enable` | NetApp のページが、グローバルスロットルを有効にするオプションとして挙げる。`on` か `off` を指定し、`off` にすると全ノードで無効になる |
| `replication.throttle.incoming.max_kbs` | 転送先のノード 1 台が、すべての SnapMirror と SnapVault の転送から受け取る合計の上限（KB/s） |
| `replication.throttle.outgoing.max_kbs` | 送り元のノード 1 台が、すべての SnapMirror と SnapVault の転送で送る合計の上限（KB/s） |

NetApp のページは、値を 4 KB/s から 2 TB/s の範囲で指定することを勧めています。既定は無制限です。値 `0` は、グローバルスロットルが無効という意味です（NetApp のグローバルスロットルのページ）。

関係ごとのスロットルの変更（`snapmirror modify -throttle`）は、Tech Deep Dive の 393 ページによると、次回の転送から反映されます。グローバルスロットルの変更は、同じページによると、すぐ有効になります。どちらも 2023 年の資料の記述で、現行の文書では確認していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

2 方式を併用したとき、関係ごとの転送の帯域の合計がグローバルの値を超えると、グローバルの値が上限になります。同期（synchronous）の関係が同期状態（In-Sync）のときは、グローバルスロットルの影響を受けません。ただし、初期化と、同期が外れたあとの非同期の転送の段階では、影響を受けます。このため、NetApp のページは、同期の関係とグローバルスロットルの併用を勧めていません。

## 単位の換算

制限値の単位は KB/s です。回線の帯域はビット毎秒で言うことが多く、そのまま書くと 8 倍の差が出ます。換算は 10 進で、1 Mbps は 125 KB/s です。

| 回線の帯域 | 設定値（KB/s） | 計算 |
|---|---|---|
| 100 Mbps | 12,500 | 100 ÷ 8 = 12.5 MB/s。NetApp のグローバルスロットルのページの換算例 |
| 1 Gbps | 125,000 | 1,000 Mbps ÷ 8 = 125 MB/s |

`100` と書くと 100 KB/s で、約 0.8 Mbps です。100 Mbps に絞るつもりで `100` を入れる誤りを避けるため、設定前に KB/s へ換算した値を読み直します。Tech Deep Dive の 393 ページは、`replication.throttle.incoming.max_kbs` に `20000000`（20,000,000 KB/s、約 20 GB/s）を設定する例を載せています。Tech Deep Dive は、この値を設定した意図を書いていません。20,000,000 KB/s は、第 1 世代のスループットキャパシティの最大値（4,096 MBps。米国東部・米国西部・アイルランド以外のリージョンは 2,048 MBps）より大きいので、第 1 世代では結果として制限にならない値です。第 3 世代の 18,432 MBps の構成では、ネットワークのベースラインが 25,000 MBps で、20 GB/s（20,000 MBps）はそれより小さいので、制限にならないとは言えません（AWS の Performance のページ、2026-12-27）。

## ノードごとに適用される意味

NetApp のグローバルスロットルのページは、グローバルスロットルがクラスタ全体のすべてのノードに適用されると書いています。ページの例では、送信を 100 MB/s（ページの表記は MBps）に設定すると、クラスタの各ノードの送信帯域が、それぞれ 100 MB/s になります。

このため、設定値は、ファイルシステム全体の合計ではなく、ノード 1 台の上限です（NetApp のページの記述）。

AWS の Quotas のページは、ファイルシステムに HA ペアごとにアクティブなファイルサーバーが 1 台あると書いています（脚注 7、2026-12-27 に読みました）。HA ペアが 1 つの構成では、グローバルスロットルが実際に効くノードは、アクティブな 1 台です。第 2・第 3 世代で複数の HA ペアがある構成では、設定値が各ノードに適用されるので、ファイルシステム全体の転送量の上限は、設定値に HA ペアの数を掛けた値まで増えると読めます。この合計は測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 設定を変える前の確認と戻し方

グローバルスロットルを設定する前に、次の 3 点を確かめます。

1. 現在の値を控える。 `options -option-name replication.throttle.outgoing.max_kbs` と `options -option-name replication.throttle.incoming.max_kbs` で現在の値を読み、`snapmirror show -instance` で既存の関係の Throttle を読みます。
2. 影響を知る。 グローバルスロットルは、同じノードで動く災害対策（DR）の複製や SnapVault の転送も絞ります。移行のために値を入れると、既存の複製の復旧時点の目標（RPO）が守れなくなることがあります。Tech Deep Dive の 393 ページは、グローバルスロットルを変更するとすぐ有効になると書いています。
3. 戻す方法を決める。 現在値が数値のときは、控えた数値を同じコマンドで書き戻します。この検証用ファイルシステムのように現在値が `-`（未設定）のときは、書き戻す数値がありません。NetApp のページは、値 `0` をグローバルスロットルが無効という意味と書くので、`0` を設定して戻します。`0` を設定したあとの表示が `-` に戻るかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

NetApp のページの手順は、権限の切り替えを書いていません。この検証用ファイルシステムの読み取りは advanced 権限で行いましたが、変更に advanced 権限が要るかは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。まず admin 権限で実行し、権限エラーになったときだけ `set -privilege advanced` で上げ、終わったら `set -privilege admin` で戻します。

## Tech Deep Dive の記述と現行の文書の差

Tech Deep Dive は、2023 年時点（ONTAP 9.x）の記述です。現行の AWS と NetApp の文書と、次の点が異なります。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 |
|---|---|
| 送り元と転送先で効率化の設定が違う場合の組み合わせを、2 つの方式に分けた表（106 ページ）。Logical Transfer（LRE）は、送り元の削減が転送中にすべて失われる方式で、転送先で再び適用できる。Logical Transfer with Storage Efficiency（LRSE）は、送り元の削減が維持される方式 | この表は、現行の AWS の文書にありません。転送先の DP ボリュームには効率化を有効にできない（AWS の「Managing storage efficiencies」）ので、表の組み合わせがそのまま当たるかは、判定できません |
| 関係ごとのスロットル（`snapmirror modify -throttle`）を、ONTAP 8.3 以前でグローバルスロットルの代わりに使う方式として説明（393 ページ） | 現行の NetApp のドキュメントは、関係ごとのスロットルとグローバルスロットルを、併用できる 2 つの方式として載せています。AWS の文書にも、`snapmirror create -throttle` と `--throttle-in-kbps` があります |
| オンプレミスの ONTAP から FSx for ONTAP への初回転送が、82.58 GB、38 分 45 秒（100〜102 ページ） | 実行例として載っている 1 回の例です。回線の帯域は書かれていません。一般化しません |
| 送り元の効率化の節約 117.5 GB が、転送先にも現れる（100〜102 ページ） | 同じ 1 回の例です。送り元のボリュームは、使用量 81.82 GB、論理使用量 199.3 GB、Throttle は無制限（unlimited）でした。一般化しません |
| ONTAP 9.11.1P3 の FSx for ONTAP で、グローバルスロットルのオプションを設定できた（393 ページ） | 現行の版（ONTAP 9.19.1P4D3）でのオプションの有無は、次の「実機での読み取り」のとおりです。393 ページの設定例の出力（`options` の一覧）にも、`replication.throttle.enable` は出ていません |

## 実機での読み取り

東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に、`fsxadmin` が advanced 権限で、読み取りのコマンドだけを実行しました（各 1 回）。

- `options -option-name replication.throttle.enable` は、「There are no entries matching your query.」を返し、オプションが表示されませんでした。
- `replication.throttle.incoming.max_kbs` と `replication.throttle.outgoing.max_kbs` は、オプションとして表示され、値は `-`（未設定）でした。
- `security login role show -role fsxadmin` の出力で、`vserver options` の変更を許可された `-option-name` は、`replication.throttle.incoming.max_kbs`、`replication.throttle.outgoing.max_kbs`、`replication.backoff_high_client_latency_threshold*`、`wafl.nvfail.always.on` でした。`replication.throttle.enable` は、この一覧にありません。

この検証用ファイルシステムでは、`replication.throttle.enable` が表示されず、`fsxadmin` のロールの変更許可の一覧にもありません。そのため、NetApp のページの手順 1（`replication.throttle.enable on`）は実行できない見込みですが、実行は試していません。2 つの `max_kbs` オプションだけで制限がかかるかは、確かめていません。`max_kbs` を設定できるかも、変更操作になるので試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 自環境での確認手順

読み取りだけで、現状を確認できます。ONTAP CLI に `fsxadmin` で接続して、実行します。

```text
set -privilege advanced
options -option-name replication.throttle.enable
options -option-name replication.throttle.incoming.max_kbs
options -option-name replication.throttle.outgoing.max_kbs
snapmirror show -instance
volume show -fields tiering-policy
set -privilege admin
```

`snapmirror show -instance` の出力で、関係ごとの Throttle の値を読みます。転送先ボリュームの階層化ポリシーが `All` なら、後処理の圧縮の削減が保たれない場合に当たります。設定を変えるコマンドは、本番のファイルシステムでは、変更の承認を得てから実行します。

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 転送で削減が保たれることの実測 | 予算 | 重複排除・圧縮済みのデータを置いた検証用のボリュームと、転送先の検証用ファイルシステム。関係の作成と片付けの承認 | 転送の前後に、送り元と転送先のそれぞれで `volume show -fields` を使い、使用量と削減量を比べる |
| `fsxadmin` が `replication.throttle.outgoing.max_kbs` を現行の版で設定でき、2 つの `max_kbs` だけで制限がかかるか。値 `0` で戻せるか。変更に advanced 権限が要るか。変更がすぐ有効になるか | 時間 | 専用の検証用ファイルシステム 1 つへの変更操作の承認 | `set -privilege advanced` のあと、控えた現在の値を確認し、`outgoing.max_kbs` に値を入れて読み戻し、控えた値へ戻して読み戻し、`set -privilege admin` で戻す |
| 複数 HA ペアで、転送の合計が設定値のノード数倍になるか | 予算 | 第 2・第 3 世代の複数 HA ペアのファイルシステムの作成の承認と、費用の見積もり | 複数のノードから同時に転送を流し、ファイルシステム全体の転送量を Amazon CloudWatch で読む |
| Tech Deep Dive の 106 ページの表（送り元の削減が失われる方式と保たれる方式）が、FSx for ONTAP の転送先に当たるか | 技術的に難しい | 転送先の効率化の内部の挙動は公開されておらず、観測できるのは削減量の比較に限られる | 転送の前後に、送り元と転送先のそれぞれで `volume show -fields` を使い、使用量と削減量を比べる |

## 出典

2026-12-27 に全文を読みました。

- AWS: [Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html)（このノートでは「AWS の SnapMirror 移行ガイド」）
- AWS: [Managing storage efficiencies](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html)
- AWS: [Replicating your data using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)（このノートでは「AWS の SnapMirror 複製ガイド」）
- AWS CLI: [update-snapmirror-relationship](https://docs.aws.amazon.com/cli/latest/reference/fsx/update-snapmirror-relationship.html)
- NetApp: [Use ONTAP SnapMirror global throttling](https://docs.netapp.com/us-en/ontap/data-protection/snapmirror-global-throttling-concept.html)（このノートでは「NetApp のグローバルスロットルのページ」）
- NetApp: 「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月）の 100〜102、106、393 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）

## 関連ドキュメント

- [SnapMirror、スナップショット、クローンの使い分けと ONTAP のパラメーター](snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md)
- [コンソールの SnapMirror は、宛先側に SVM ピアがないと関係を作れない](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)
- [切り戻せる時点はクライアントが書き始めた瞬間に閉じる](../../../playbooks/03-migrate/notes/where-the-rollback-window-closes.md)
