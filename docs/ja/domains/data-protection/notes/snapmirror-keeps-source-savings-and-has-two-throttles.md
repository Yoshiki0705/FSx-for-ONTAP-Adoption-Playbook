---
title: SnapMirror は送り元の重複排除と圧縮の削減を保ったまま転送し、帯域の制限は関係ごとの設定とクラスタ全体のグローバルスロットルの 2 通りで行う
lifecycle: [migrate, operate]
domains: [data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html
lang: ja
---

# SnapMirror は送り元の重複排除と圧縮の削減を保ったまま転送し、帯域の制限は関係ごとの設定とクラスタ全体のグローバルスロットルの 2 通りで行う

Amazon FSx for NetApp ONTAP への SnapMirror 移行や複製で、転送量と帯域をどう見積もり、どう絞るかを決める読者に向けたノートです。重複排除と圧縮の削減は、送り元の読み書き可能（RW）ボリュームで得た分が転送先に保たれます。帯域の制限は、1 つの関係だけを絞る方式と、クラスタのすべての SnapMirror と SnapVault の転送を絞る方式があり、併用できます。

## このノートで学べること

- 転送で削減が保たれる範囲と、保たれない場合（移行先の階層化ポリシーが `All` のとき）
- 帯域制限の 2 方式の設定場所、単位、効く範囲
- Mbps から KB/s への換算
- 2023 年時点の資料の記述と、現行の AWS と NetApp の文書の差

## このノートが答えないこと

- 転送時間や必要な帯域の見積もり。資料の例は 1 回の例で、一般化できません。
- 実機で削減が保たれるかの実測と、グローバルスロットルの設定変更（[測っていないこと](#測っていないこと)の表に条件を書きました）

## 結論

- 重複排除と圧縮された状態のまま移るので、転送時間と移行に必要な帯域が減ります（出典 A）。送り元で得た削減は、転送先の DP ボリュームに効率化を有効にできなくても保たれます（出典 B）。
- 保たれない場合があります。転送先の階層化ポリシーが `All` のとき、送り元の後処理の圧縮の削減は転送先に保たれません（出典 A）。
- 帯域制限は 2 方式です。関係ごとの制限は、その関係だけを絞ります。グローバルスロットルは、ノードごとに、すべての SnapMirror と SnapVault の転送の受信か送信の帯域を絞ります。併用でき、関係ごとの合計がグローバルの値を超えるとグローバルが効きます（出典 D）。
- 単位はどちらも KB/s で、ビット毎秒ではありません。100 Mbps は 12,500 KB/s です。

## 転送で保たれる削減と、保たれない場合

AWS の文書は、SnapMirror で移すと重複排除・圧縮されたデータがその状態のまま移り、転送時間と必要な帯域が減ると記載しています。移行元のスナップショットも移行先に保たれます（出典 A）。

| 場合 | 削減の扱い | 出典 |
|---|---|---|
| 送り元の RW ボリュームで得た削減 | 複製先の DP ボリュームに保たれる。DP ボリュームには効率化を有効にできない | B |
| 送り元の後処理の圧縮の削減で、転送先の階層化ポリシーが `All` | 転送先に保たれない | A |
| 同じ場合で、転送先を `Auto` にし、転送先で inactive-data-compression を有効にして削減を再適用する | 再適用すれば保てる | A |
| capacity pool へ階層化された後のデータ | 背景の効率化は行われない。SSD にいる間に得た削減は階層化後も保たれる | B |

FSx for ONTAP は、クライアントの通信を、階層化・ストレージ効率化・バックアップより優先します。移行中は SSD 層の使用率が 80% を超えないかを監視します（出典 A）。

複製の間隔は最短 5 分ごとにできます。ただし RPO、RTO、性能を考えて決めます。SnapMirror は初回の転送のあと、変更されたブロックだけを転送します（出典 C）。

## 帯域制限の 2 方式

| 方式 | 設定する場所 | 単位 | 範囲 | 出典 |
|---|---|---|---|---|
| 関係ごと | AWS CLI の `--throttle-in-kbps`（関係の作成時。`0` は無制限）、ONTAP CLI の `snapmirror create ... -throttle` | KB/s | その関係だけの最大帯域 | A |
| グローバル | ONTAP の `options` コマンドで `replication.throttle.enable`、`replication.throttle.incoming.max_kbs`、`replication.throttle.outgoing.max_kbs` | KB/s | ノードごと。クラスタ全体の、すべての SnapMirror と SnapVault の転送 | D |

関係ごとの制限は、ONTAP CLI で `-throttle unlimited` も指定できます（出典 A）。作成後に AWS CLI で帯域を変えられるかは、出典 A に書かれていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

グローバルスロットルのオプションは次のとおりです（出典 D）。

| オプション | 意味 |
|---|---|
| `replication.throttle.enable` | `on` か `off`。`off` にすると全ノードで無効になる |
| `replication.throttle.incoming.max_kbs` | 移行先のクラスタで、受信の合計の上限（KB/s） |
| `replication.throttle.outgoing.max_kbs` | 移行元のクラスタで、送信の合計の上限（KB/s） |

値の推奨の最小は 4 KB/s、最大は 2 TB/s です。既定は無制限で、値 `0` はグローバルスロットルが無効の意味です（出典 D）。

2 方式の併用について、出典 D は次のとおり記載しています。関係ごとのスロットルが効き、関係ごとの転送の合計がグローバルの値を超えると、グローバルが効きます。同期（synchronous）の関係が同期状態（In-Sync）のときはグローバルスロットルの影響を受けませんが、初期化と、同期が外れたあとの非同期の転送の段階では影響を受けます。そのため、同期の関係との併用は勧められていません。

## 単位の換算

制限値の単位は KB/s です。回線の帯域はビット毎秒で言うことが多く、そのまま書くと 8 倍の差が出ます。

| 回線の帯域 | KB/s | 備考 |
|---|---|---|
| 100 Mbps | 12,500 | 100 ÷ 8 = 12.5 MB/s。出典 D の換算例 |
| 1 Gbps | 125,000 | 1,000 Mbps ÷ 8 = 125 MB/s（計算） |

`100` と書くと 100 KB/s で、約 0.8 Mbps です。100 Mbps に絞るつもりで `100` を入れる誤りを避けるため、設定前に KB/s へ換算した値を読み直します。資料（出典 E）の例にある `20000000`（20,000,000 KB/s）は約 20 GB/s なので、実質的に制限しない値の例です。

## ノードごとに適用される意味

グローバルスロットルは、ノードごとに適用されます。出典 D の例では、送信を 100 MBps に設定すると、クラスタの各ノードの送信帯域が 100 MBps になります。

第 2・第 3 世代の複数 HA ペアの構成で、ファイルシステム全体の転送の合計が設定値の倍数になりうるかは、この文書では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。設定値の意味は、ファイルシステム全体の合計ではなく、ノード 1 つの上限として読みます。

## 資料の記述との差

NetApp の「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03、出典 E）は、2023 年時点（ONTAP 9.x）の記述です。現行の AWS と NetApp の文書と、次の点が異なります。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| 移行元と移行先で効率化の設定が違うと、効果が転送中に失われる型と保たれる型に分かれる、という表（100〜106 ページ） | この表は現行の AWS の文書にない。移行先は DP ボリュームで効率化を有効にできない（出典 B）ので、表がそのまま当たるかは判定できない | A、B、E |
| 関係ごとのスロットル（`snapmirror modify -throttle`）を ONTAP 8.3 以前の方式とする（393 ページ） | 現行の ONTAP のドキュメントは、関係ごとのスロットルとグローバルスロットルを併用できるものとして記載している。AWS の文書にも `snapmirror create -throttle` と `--throttle-in-kbps` がある | A、D、E |
| 初回転送 82.58 GB、38 分 45 秒、節約 117.5 GB が移行先にも現れる（100〜102 ページ） | 2021 年の資料の 1 回の例。一般化できない | E |
| 9.11.1P3 の FSx for ONTAP でグローバルスロットルを設定できた（393 ページ） | 現行の版（ONTAP 9.19.1P4D3）での設定可否は、下の「実機での読み取り」の範囲まで。設定の変更は試していない | E |

## 実機での読み取り

東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、fsxadmin、advanced 権限、2026-12-27、各 1 回、読み取りのみの結果です。

- `options -option-name replication.throttle.enable` は「There are no entries matching your query.」を返しました。
- `replication.throttle.incoming.max_kbs` と `replication.throttle.outgoing.max_kbs` は、オプションとして表示され、値は `-`（未設定）でした。

したがって、2 つの `max_kbs` オプションは fsxadmin から読め、この環境では未設定でした。設定できるかは変更操作になるので試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 自環境での確認手順

読み取りだけで、現状を確認できます。ONTAP CLI（fsxadmin、advanced 権限）で実行します。

```text
options -option-name replication.throttle.enable
options -option-name replication.throttle.incoming.max_kbs
options -option-name replication.throttle.outgoing.max_kbs
snapmirror show -instance
volume show -fields tiering-policy
```

`snapmirror show -instance` の出力で、関係ごとの Throttle の値を読みます。移行先ボリュームの階層化ポリシーが `All` なら、後処理の圧縮の削減が保たれない場合に当たります。設定を変えるコマンドは、検証用のファイルシステムで承認を得てから実行します。

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 転送で削減が保たれることの実測 | 範囲外（AWS の文書の記述による） | 重複排除・圧縮済みのデータを置いた検証用のボリュームと、転送先の検証用ファイルシステム。関係の作成と片付けの承認 | 転送の前後に、移行元と移行先で `volume show -fields` を使い、使用量と削減量を比べる |
| グローバルスロットルを fsxadmin が現行の版で設定できるか | 技術的に難しくない。設定の変更が要るので承認待ち（費用ではなく共有のファイルシステムへの影響） | 専用の検証用ファイルシステムで `options -option-name replication.throttle.enable on` を実行する承認と、実行後に元の状態（`enable` が無効、`max_kbs` が未設定）へ戻す手順の合意 | advanced 権限で `replication.throttle.enable` を `on` にし、`outgoing.max_kbs` に値を入れて読み戻し、元の状態へ戻す |
| 作成後に AWS CLI で関係の帯域を変えられるか | 時間 | 検証用の SnapMirror 関係 1 本への変更操作の承認 | AWS CLI のリファレンスで関係の更新操作に帯域の項目があるかを読み、あれば検証用の関係で実行する |
| 複数 HA ペアで、転送の合計が設定値の倍数になるか | 範囲外 | 第 2・第 3 世代の複数 HA ペアのファイルシステムの作成の承認と、費用の見積もり | 複数ノードから同時に転送を流し、ファイルシステム全体の転送量を CloudWatch で読む |
| 資料の効率化の型の表が FSx for ONTAP の移行先に当たるか | 対象外（公開されていない） | 移行先の効率化の内部の挙動は公開されておらず、観測する手段は削減量の比較に限られる | 1 行目の手順と同じ |

## 出典

2026-12-27 に全文を読みました。

| 記号 | 出典 |
|---|---|
| A | [Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html)（AWS） |
| B | [Managing storage efficiencies](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/manage-vol-SE.html)（AWS） |
| C | [Replicating your data using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)（AWS） |
| D | [Use ONTAP SnapMirror global throttling](https://docs.netapp.com/us-en/ontap/data-protection/snapmirror-global-throttling-concept.html)（NetApp の ONTAP のドキュメント） |
| E | NetApp「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）の 100〜102、106、393 ページ。[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) |

## 関連ドキュメント

- [SnapMirror、スナップショット、クローンの使い分けと ONTAP のパラメーター](snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md)
- [コンソールの SnapMirror は、宛先側に SVM ピアがないと関係を作れない](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)
- [切り戻せる時点はクライアントが書き始めた瞬間に閉じる](../../../playbooks/03-migrate/notes/where-the-rollback-window-closes.md)
