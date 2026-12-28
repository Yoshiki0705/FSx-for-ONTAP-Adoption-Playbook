---
title: 階層化ポリシー All へ大量に移すと、書き込みの量が階層化の速さを上回った時点で SSD 層が埋まって止まる
lifecycle: [migrate]
domains: [cost, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html
lang: ja
---

# 階層化ポリシー All へ大量に移すと、書き込みの量が階層化の速さを上回った時点で SSD 層が埋まって止まる

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook — 移行](../README.md)

---

## 結論

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、階層化ポリシー `All` のボリュームへ大量のデータを移すと、最初は進んでも一定時間後に止まる、またはエラーになることがあります。新しいユーザーデータは必ず先に SSD 層（NetApp の資料では「プライマリ層」）へ書かれ、その後に背景の処理で capacity pool（階層化されたデータを置く低コストの層）へ移されます。移行元から書き込まれるデータの量（以下、流入）が階層化の速さを上回ると、SSD 層が埋まります。SSD 使用率が 98% 以上になると、階層化がすべて止まり、読み取りはできても書き込みはできません（AWS の「Volume storage capacity」。しきい値は[SSD 使用率のしきい値と止まったあとの対処](#ssd-使用率のしきい値と止まったあとの対処)）。

NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 382〜388 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）は、対処を次の 4 つに分けています。優劣はなく、移行元とツールで使えるものが変わります。

1. 移行中だけスループットキャパシティを上げる。
2. 流入を絞る。Tech Deep Dive の例は、スループットキャパシティ 128 MBps のとき、転送レートを 64 MBps（128 MBps の半分）以下にする。
3. 1 回の I/O サイズを大きくして、OPS（1 秒あたりの操作数）を下げる。
4. FlexCache を経由して移行する。

Tech Deep Dive が症状を再現した条件の数値は、2023 年時点の例です（383 ページ）。例は、スループットキャパシティ 128 MBps、SSD 層 1,024 MiB（Tech Deep Dive の表記）、ボリューム容量 100 TiB などです。SSD 層の単位は MiB と書かれていますが、現行の SSD 容量の最小は HA ペアあたり 1,024 GiB なので、GiB の誤りの可能性があります。

現行の Quotas ページ（2026-12-27 に読みました）は、スループットキャパシティの最小を、第 1 世代で 128 MBps、第 2・第 3 世代の 1 HA ペアで 384 MBps としています。このため、128 MBps の例は第 1 世代の値です。

> **区分**: `documented`。AWS の文書（2026-12-27 に読みました）と、Tech Deep Dive の記述を分けて書きます。Tech Deep Dive は 2023 年時点の ONTAP の説明で、382〜388 ページの文字起こし（OCR）を読みました。図の細部（矢印の向きなど）は、文字起こしからは読めません。現行の AWS の文書と実機で確かめていない部分は、[測っていないこと](#測っていないこと)の表にあります。
>
> **実機の確認**: 東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドだけを実行した結果です（各 1 回）。以降、このファイルシステムを「この検証用ファイルシステム」と呼びます。

## このノートで分かること

- 階層化ポリシー `All` の移行先で、SSD 層が埋まって書き込みが止まる経路と、流入を階層化の速さ以下にする 4 つの対処
- 移行先の大きさの決め方と、Tech Deep Dive に載っている移行の 3 パターンの流れと制約

## このノートが答えないこと

- 階層化の帯域制限が、どの負荷でどの値から始まるか（AWS の文書に仕組みの記述がなく、実機でも測っていません。確かめる条件は[測っていないこと](#測っていないこと)の表）
- 移行に必要な SSD 容量の計算式と、移行ツールごとの転送速度の見積もり

---

## 起きること

AWS の文書と Tech Deep Dive で、書いてある範囲が違います。

| 内容 | AWS の文書 | Tech Deep Dive（2023 年時点。「記載がない」は 382〜388 ページの範囲） |
|---|---|---|
| メタデータの置き場所 | 常に SSD 層 | 記載がない |
| 新しいユーザーデータ | 必ず先に SSD 層へ書かれ、その後に背景で階層化される | AWS の文書と同じ |
| 階層化の優先度 | 背景の処理で、クライアントの要求より優先度が低く、要求が続く間は絞られる | ONTAP は CIFS と NFS の処理を優先する |
| 絞られ方 | 記述なし | CPU の負荷とクライアントの OPS が高くなると、階層化は段階的に帯域を絞られる |
| 止まるまでの順 | 記述なし | (1) 段階的に帯域制限がかかる (2) SSD 層が不足する (3) 書き込みエラー |
| 監視 | 移行中は、Amazon CloudWatch のファイルシステムのメトリクスで、SSD 層が階層化より速く埋まっていないかを見る | 記載がない |
| SSD 使用率 | SSD 使用率を 80% 以下にすることを推奨する。第 2・第 3 世代では、すべての aggregate（ONTAP がディスクをまとめる単位）の平均と、個々の aggregate の使用率の、どちらにも 80% を当てはめる | 記載がない |

AWS の文書が書いているのは、背景の処理であること、クライアントの要求が続くと絞られること、SSD 層が埋まる速さを監視すること、80% を超えないことまでです。OPS に応じて階層化が段階的に絞られる機構は、AWS の文書に書かれていません。この機構は Tech Deep Dive の記述です（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Tech Deep Dive の説明では、FSx for ONTAP は書き込まれた量と同じ量を capacity pool へ転送します。転送が追いつかないと、SSD 層が埋まります。

---

## SSD 使用率のしきい値と止まったあとの対処

AWS の「Volume storage capacity」ページの「Tiering thresholds」（2026-12-27 に読みました）は、SSD 使用率ごとの動作を次のように書いています。

| SSD 使用率 | 動作 |
|---|---|
| 50% 以下 | `All` のボリュームだけが階層化される。`Auto` と `Snapshot Only` は階層化しない |
| 50% 超 | `Auto` と `Snapshot Only` が、冷却期間（既定 31 日）にもとづいて階層化する |
| 90% 以上 | `Auto` と `Snapshot Only` のボリュームで、読んだ cold データが capacity pool から SSD 層へ戻されなくなる |
| 98% 以上 | 階層化がすべて止まる。読み取りはできるが、書き込みはできない |

AWS は、SSD 使用率が 80% を超えないことを推奨しています。AWS の文書は、98% で止まったあとの回復の手順を書いていません。階層化は 98% 以上で止まるので、使用率を下げる手段（SSD 容量を増やす、データを消す）が回復の入口と読めます。SSD 容量の増やし方は、AWS の「Updating file system SSD storage and IOPS」にあります。回復の動作は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。移行中は、CloudWatch のファイルシステムのメトリクスで、80% を超えないかを見ます。

---

## 4 つの対処

Tech Deep Dive の 383 ページの対処を表にまとめます。「出典」の列で、AWS の文書で確かめられたかを分けています。

| 対処 | 何を変えるか | Tech Deep Dive の説明 | 出典 |
|---|---|---|---|
| スループットキャパシティを上げる | 移行中のスループットキャパシティ | CPU コア数が増え、帯域制限がかかるタイミングが遅れる | Tech Deep Dive のみ。現行の AWS の文書では確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| 流入を絞る | 転送レート。Tech Deep Dive の例は、スループットキャパシティ 128 MBps に対して 64 MBps 以下 | FSx for ONTAP は、書き込まれた量と同じ量を capacity pool へ転送するので、CPU 負荷を考えて、転送レートを 128 MBps の半分以下に制限する（383 ページ。半分という比の理由は、これ以上は書かれていない） | Tech Deep Dive。SnapMirror の `--throttle-in-kbps` は AWS の文書に記載がある |
| I/O サイズを大きくする | NFS は SVM の `-tcp-max-xfer-size`、SMB は Large MTU。NFS はクライアントの mount オプションも変える | 1 回の I/O を大きくすると、OPS が下がる | Tech Deep Dive。現行の AWS の文書では確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| FlexCache を経由する | 移行元とのあいだに FlexCache を置く | CIFS と NFS の OPS はキャッシュ側で数えられ、元のボリューム（オリジン）の階層化の速さに影響しない。キャッシュ側は、オンプレミスの ONTAP か、同じ AZ にある別の FSx for ONTAP | Tech Deep Dive のみ。現行の AWS の文書では確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |

次の 2 点が、対処ごとの注意です。FlexCache を経由する対処には、このノートで補う注意はありません。

- **スループットキャパシティを上げる**: 次の 4 点は、[AWS: Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html)（2026-12-27 に読みました）の記述です。
  - 変更のあいだ、ファイルサーバーが入れ替わり、Single-AZ も Multi-AZ も自動のフェイルオーバーとフェイルバックを行います。所要は通常、数分で、NFS と SMB のクライアントには透過的です。
  - 課金は、変更後の量で行われます。
  - スループットキャパシティ、SSD 容量、プロビジョニングした IOPS の更新は、合わせて 24 時間に 4 回までです。
  - メンテナンスウィンドウ中は、変更が遅れることがあります。

  移行の転送を止められる時間帯に行います。
- **流入を絞る**: 絞る手段は、Tech Deep Dive に 4 つあります。(1) FSx for ONTAP 側の QoS、(2) 移行ツールの転送レート制限、(3) 途中の回線や VPN 機器での制限、(4) 移行元のストレージの QoS による読み取り速度の抑制です。「スループットキャパシティの半分」という比は、Tech Deep Dive の 128 MBps の例の数値です。この比が他のスループットキャパシティや第 2・第 3 世代にも当てはまるかは、AWS の文書に記述がありません。

I/O サイズを大きくする対処の手順は、[I/O サイズを変える手順](#io-サイズを変える手順)にあります。

Tech Deep Dive の 387 ページには、robocopy で移すときの TIPS として、複数のサーバーで転送して並列度を上げる、という記述があります。これは転送を速くする助言で、流入を増やす向きです。流入を絞る対処とは向きが逆なので、SSD 層が階層化より速く埋まる構成では、同時には使えないと読めます。

---

## I/O サイズを変える手順

この節の操作は、設定の変更です。移行先のボリュームが属する SVM の設定を変えるので、実行前に現在値を読み、元へ戻す手順を決めてから行います。変更のコマンドは実行していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この検証用ファイルシステムで読んだ既定値は、NFS の `tcp max transfer size` が 65,536（64 KiB）、SMB の Large MTU が有効でした。

**NFS（SVM の `-tcp-max-xfer-size`）**

NetApp のドキュメント（2026-12-27 に読みました）によると、この設定は advanced 権限で変更し、範囲は 8,192〜1,048,576 バイト、4 KB（4,096 バイト）の倍数で、既定は 65,536 です。値を変えると、既存の接続の性能に影響しうる、という警告があります。静的マウントのクライアントは、unmount と remount をしないと、新しい値になりません。

`set -privilege advanced` を実行すると、NetApp のサポートに指示されたときだけ使う権限だという警告と、続けるかの確認（y/n）が出ます。この手順では、下の 5 行だけを実行して、すぐ `set -privilege admin` へ戻すので、警告を読んだうえで y を入力します。

```text
set -privilege advanced
vserver nfs show -vserver <svm> -fields tcp-max-xfer-size
vserver nfs modify -vserver <svm> -tcp-max-xfer-size 1048576
vserver nfs show -vserver <svm> -fields tcp-max-xfer-size
set -privilege admin
```

1 行目で advanced 権限に入り、2 行目で現在値を読みます。3 行目で値を変えます（例は上限の 1,048,576）。4 行目で変更を確かめ、5 行目で権限を戻します。元へ戻すときは、2 行目で控えた値（既定なら 65,536）を `-tcp-max-xfer-size` に指定します。戻したあとも、静的マウントのクライアントは unmount と remount が要ります。

**SMB（Large MTU）**

SMB 2.1 の Large MTU は、NetApp のドキュメントによると、既定で有効です（advanced 権限の `-is-large-mtu-enabled`）。この検証用ファイルシステムでも有効でした。このノートの対処としては、有効であることの確認だけで足ります。

```text
set -privilege advanced
vserver cifs options show -vserver <svm> -fields is-large-mtu-enabled
set -privilege admin
```

無効になっていたときは、現在値を控えたうえで、次の順に有効にします。この変更のコマンドは、実行していません。

```text
set -privilege advanced
vserver cifs options modify -vserver <svm> -is-large-mtu-enabled true
vserver cifs options show -vserver <svm> -fields is-large-mtu-enabled
set -privilege admin
```

元へ戻すときは、控えた値（`true` か `false`）を指定して、同じ `modify` を実行し、`set -privilege admin` で権限を戻します。SVM の SMB の設定を変えるので、実行前に、そのファイルシステムの使われ方を確認します。

I/O サイズを変えたときに OPS がどう動くかは、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## 移行先の大きさの決め方

AWS の文書が書く値だけを使います。

| 項目 | 値 | 出典 |
|---|---|---|
| メタデータが SSD 層に占める量 | ユーザーデータの 3〜7% | AWS: Migrating to Amazon FSx for NetApp ONTAP |
| 階層化が追いつくまで SSD 層に置かれるユーザーデータ（バッファー）の分 | その分を見込んで SSD 層の大きさを決める（値の記載はない） | AWS: Migrating to Amazon FSx for NetApp ONTAP |
| SSD 使用率の上限 | 80% を超えない | AWS: Migrating to Amazon FSx for NetApp ONTAP、AWS の SnapMirror のページ、Quotas |
| 移行先の SSD 層と capacity pool の容量の比 | 移行先のボリュームの階層化ポリシーを `All` にするとき、SSD 層 1 に対して capacity pool 10 を見込む。比の根拠は書かれていない | AWS: Migrating to FSx for ONTAP using NetApp SnapMirror |
| SSD 容量の最小 | HA ペアあたり 1,024 GiB | Quotas |

計算式は書きません。メタデータの 3〜7% とバッファーの大きさは、移行するデータの構成で変わります。階層化が追いつかない間に、SSD 層がどこまで埋まるかは、上の対処で流入を絞った結果で決まります。移行中は、CloudWatch のファイルシステムのメトリクスで SSD 層の使用率を監視します。

---

## 移行の 3 パターンの比較

Tech Deep Dive の 385、386、388 ページの 3 パターンを並べます。記述は 2023 年時点で、現行の AWS の文書と実機では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。優劣は付けません。

| パターン | 向く条件 | 制約 |
|---|---|---|
| パターン 1: クラウドで最適化（`None` で受ける） | 重複排除をかけてから capacity pool へ送りたい | 1 つ目のファイルシステムの SSD 使用率を 80% 以下に収められること。2 つのファイルシステムの料金。重複排除の実行を待つ時間 |
| パターン 2: クラウドで最適化（`All` で受ける） | SSD 層を移行データの全量より小さくしたい | 階層化を待つ時間と、サイクルの管理。流入が階層化を上回ると、このノートの症状になる |
| パターン 3: オンプレミスで最適化 | 移行元がオンプレミスの ONTAP 環境。AWS は、この場合に SnapMirror での移行を勧める | 移行元にオンプレミスの ONTAP 環境が要る。ONTAP Select の現行の提供状況は、このノートの範囲外 |

各パターンの流れは、次のとおりです。

- **パターン 1**
  1. ファイルシステムを作り、階層化ポリシー `None` のボリュームでデータを受けて、重複排除をかける。
  2. 2 つ目のファイルシステムへ SnapMirror で複製し、2 つ目のボリュームの階層化ポリシーを `Auto` か `All` にして capacity pool を使う。
  3. 切り替えて、1 つ目を削除する。
- **パターン 2**
  1. 階層化ポリシー `All` で受ける。
  2. 書き込みを止めて、SSD 層のデータが capacity pool へ階層化されるのを待つ。
  3. 全量が終わるまで、データ移行と階層化のサイクルを繰り返す。
- **パターン 3**
  1. オンプレミスの ONTAP（Tech Deep Dive の図は ONTAP Select）へ既存のファイルサーバーから移し、オンプレミスで重複排除する。
  2. SnapMirror で容量削減を保ったまま FSx for ONTAP へ移し、階層化ポリシーを `Auto` か `All` にする。
  3. 切り替える、または SnapMirror か FlexCache でデータ連携を続ける。

AWS の SnapMirror のページは、階層化を使うなら、移行先の DP ボリューム（SnapMirror の受け側のボリューム）を階層化ポリシー `All` で作ると書きます。データをすぐ capacity pool へ移して、SSD 層の枯渇を防ぐためです。移行後に `Auto` へ切り替えられます。

Tech Deep Dive のパターン 1（385 ページ）は、`None` のボリュームが 1 つ目のファイルシステムで移行元のデータを受け、2 つ目のファイルシステムへ SnapMirror で複製したあと、2 つ目のボリュームを `Auto` か `All` にします。AWS のページが `All` の DP ボリュームを勧めるのは、この 2 つ目の側にあたります。2 つの記述は別のファイルシステムのボリュームの設定なので、矛盾しません。

AWS の「Volume storage capacity」ページは、capacity pool へ長期に置く移行では `Auto` を勧めています。`Auto` のデータは、冷却期間にもとづいて、少なくとも 2 日間 SSD 層に置かれます。SnapMirror のページの `All` は、SSD 層の枯渇を防ぐための DP ボリュームの設定で、勧めている目的が違います。SSD 使用率を 80% 以下に収められるときは `Auto`、収められないときは `All` と読めますが、この使い分けは AWS の文書に明記されていません。

---

## SnapMirror での移行の注意

AWS の SnapMirror のページ（2026-12-27 に読みました）の記述です。

- FSx for ONTAP は、クライアントの通信を、階層化、ストレージ効率化、バックアップより優先します。移行中は、SSD 層が 80% を超えないかを監視します。
- 重複排除と圧縮をかけたデータは、その状態のまま移ります。転送時間と必要な帯域が減ります。移行元のスナップショットは、移行先に保たれます。
- 移行先ボリュームの階層化ポリシーが `All` のとき、ONTAP は移行元の後処理の圧縮（inactive-data-compression。SSD 上のコールドデータを後から圧縮する機能）の削減を、移行先に保ちません。保つには、階層化ポリシーを `Auto` にし、移行先で inactive-data-compression を有効にして、削減を再適用します。
- SnapMirror の関係（送り元と転送先のボリュームの組）の作成で `--throttle-in-kbps` を使うと、転送レートを絞れます。単位は KB/s で、0 は無制限です。

---

## 冷却期間の 2 つの意味と 48 時間の扱い

「冷却期間」は、Tech Deep Dive と AWS の文書で、別の意味に使われています。

- **Tech Deep Dive**: 移行の途中で、書き込みを止めて待つ時間です（387 ページ）。
- **AWS の文書**: データが最後にアクセスされてからコールドと判定されるまでの日数です。既定は、`Auto` で 31 日、`Snapshot Only` で 2 日です（[AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)）。

Tech Deep Dive の 387 ページは、移行先の階層化ポリシーごとに、待ち方を次のように書いています。

| 階層化ポリシー | Tech Deep Dive の待ち方 |
|---|---|
| `All` | 流入が階層化の速さより多ければ、書き込みを止めて、capacity pool への階層化が済むのを待つ |
| `None`、`Auto`、`Snapshot-only` | 最後の書き込みから 48 時間以上空けて、後処理の重複排除が済んでから、2 つ目のファイルシステムへ SnapMirror する |

48 時間は、現行の AWS の文書で根拠を確認できていません。このノートでは `hypothesis` として扱い、設計の根拠にしません（確かめる条件は[測っていないこと](#測っていないこと)の表）。Tech Deep Dive の 48 時間は、書き込みから SnapMirror を始めるまでの待ち時間です。AWS の文書の「冷却期間のあと 24〜48 時間」は、データがコールドと判定されてから階層化が行われるまでの時間です。測っている対象が違うので、比べられません。

---

## 階層化と後処理の重複排除の現行の動作と、実機の読み取り

現行の AWS の文書（Volume storage capacity、2026-12-27 に読みました）が書くのは、次の 3 つです。

- 階層化は、冷却期間が過ぎてから 24〜48 時間後に行われます。冷却期間の既定は 31 日で、2〜183 日に変えられます。
- `Auto` と `Snapshot Only` が階層化を始めるのは、SSD 使用率が 50% を超えてからです。`All` は 50% 以下でも階層化します。
- 後処理の重複排除は、SSD 層のデータに定期的に実行され、頻度はデータの変化率で自動調整されます。後処理の圧縮は既定で無効で、diagnostic 権限（NetApp のサポート向けの権限）で有効にでき、SSD に 14 日以上置かれたデータが対象です。

NetApp の `volume efficiency modify` のリファレンス（2026-12-27 に読みました）は、スケジュールに `auto` を指定すると、ボリュームへ書かれた新しいデータの量で効率化の処理が起動する、と書いています。時刻の指定ではありません。したがって、`auto` のボリュームの後処理の重複排除は、時間では決まりません。Tech Deep Dive の「48 時間以上」は、時刻の間隔として確かめる手順がなく、変更量で動く処理が終わるまでの待ちの目安と読めます。

この検証用ファイルシステムで、読み取りのコマンドだけで確認した結果です。

- `statistics show-periodic` は、`fsxadmin` の advanced 権限で実行できました。階層化の帯域制限の観測に使えるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。
- `volume efficiency policy show` は、5 つの SVM のそれぞれに 3 つのポリシーを返しました（15 件）。`auto` はコメントが `ADS-auto policy` で、ジョブのスケジュールがありません。コメントの `ADS` の意味は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。`default` のスケジュールは daily です。`inline-only` もあります。
- `volume efficiency show -vserver <1 つの SVM> -fields schedule,policy,state` は、その SVM の 8 本のボリュームを返しました。5 つの SVM のうち 1 つだけの結果です。6 本は state が `Enabled`、スケジュールが `-`、ポリシーが `auto` でした。残り 2 本は state が `Disabled` で、1 本は DP ボリュームでポリシーが `-`、もう 1 本は RW ボリュームでポリシーが `auto` でした。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 階層化の段階的な帯域制限と、OPS や CPU 負荷との関係 | 予算 | 専用の FSx for ONTAP ファイルシステム 1 台（階層化ポリシー `All`、SSD 1,024 GiB）と、流入を段階的に上げる負荷用 Amazon EC2 の費用の承認。スループットキャパシティの変更の承認 | 流入を段階的に上げながら、advanced 権限で `statistics show-periodic -node <node>` を実行し、`total sent` と `data sent` を読む。`<node>` は、`volume show -vserver <svm> -volume <vol> -fields node` で調べた、対象のボリュームのノード（HA ペアのスタンバイ側は、クライアントの負荷を反映しない）。Tech Deep Dive の 408 ページ（SnapMirror 転送の例）は、`disk read` のあとに capacity pool へ送る量を `total sent` として示すが、2 つの値の差の読み方は書いていないので、差が capacity pool への転送分かどうかも、この検証で確かめる |
| FlexCache 経由の移行の効果 | 予算 | 2 台目のファイルシステムの作成の費用の承認 | 2 台目をキャッシュ側にし、オリジン側の階層化の進み方を、オリジン側のノードの `statistics show-periodic` の `total sent` と `data sent` で比べる |
| SSD 使用率が 98% に達して止まったあとの回復の動作（SSD 容量の増加またはデータの削除のあと、階層化と書き込みがいつ再開するか） | 予算 | 専用の検証用ファイルシステム 1 台と、SSD 層を 98% 以上まで埋める書き込みの費用の承認。SSD 容量の変更の承認（更新は 24 時間に 4 回まで） | 使用率が 98% を超えたことを CloudWatch で確かめ、SSD 容量を増やすかデータを消し、書き込みの再開と階層化の再開の時刻を記録する |
| I/O サイズを大きくしたときの OPS の変化 | 予算 | 専用の検証用ファイルシステムと、テスト用の NFS クライアント 1 台の費用の承認。他の検証と共用しないこと（SVM の設定を変えるため） | `tcp max transfer size` を変える前後で同じ転送を流し、`statistics show-periodic` で OPS を読む |
| 後処理の重複排除が、書き込みから 48 時間以内に済むか | 時間 | 移行後 2 日以上の観測期間 | `volume efficiency show -instance` の Last Operation Begin と End を、日をまたいで読む |
| Tech Deep Dive の 382〜388 ページの図の細部（矢印の向き、図中の注記） | 技術的に難しい | PDF の原本の図を、人が目で読めること。文字起こしでは図の細部が読めない | 該当ページの図を読み、このノートの記述と突き合わせる |
| `volume efficiency policy show` の `auto` のコメント `ADS-auto policy` の `ADS` の意味 | 時間 | NetApp のコマンドリファレンスか製品ドキュメントに、この語の定義があること。読み取りだけで確かめられ、承認は要らない | NetApp の `volume efficiency policy` のリファレンスを全文で読み、読んだ日付を記す |
| ONTAP Select の現行の提供状況 | 範囲外 | このノートは FSx for ONTAP の移行先だけを扱う。オンプレミス側の製品の提供状況は対象にしない | 確かめない。パターン 3 を使うときは、NetApp の現行の製品ドキュメントを全文で読み、読んだ日付を記す |

---

## 参照した一次情報

| 論点 | 出典 | 読んだ日 |
|---|---|---|
| 階層化ポリシー `All` のときの注記。メタデータが常に SSD 層にあること、新しいユーザーデータが先に SSD 層へ書かれること、背景の階層化がネットワーク資源を使うこと、SSD 層の大きさの見込み（メタデータはユーザーデータの 3〜7%）、80% の推奨、移行中の CloudWatch での監視 | [AWS: Migrating to Amazon FSx for NetApp ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html) | 2026-12-27 |
| SnapMirror での移行。クライアントの通信が優先されること、`All` のときの 1 対 10、DP ボリュームの階層化ポリシー、後処理の圧縮の扱い、`--throttle-in-kbps`、SnapMirror を勧める移行元 | [AWS: Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) | 2026-12-27 |
| 階層化が背景の処理であること、冷却期間の後 24〜48 時間、50%、90%、98% の閾値、長期に置く移行での `Auto` の推奨、後処理の重複排除と圧縮、80% の推奨の対象 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) | 2026-12-27 |
| スループットキャパシティの変更のフェイルオーバー、課金、更新の回数の上限 | [AWS: Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html) | 2026-12-27 |
| SSD 容量とスループットキャパシティの最小値、SSD 使用率の上限 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) | 2026-12-27 |
| `-tcp-max-xfer-size` の範囲、既定値、変更手順 | [NetApp: Modify the NFSv3 and NFSv4 TCP maximum transfer size](https://docs.netapp.com/us-en/ontap/nfs-admin/modify-nfsv3-nfsv4-tcp-maximum-transfer-size-task.html)、[NetApp: vserver nfs modify](https://docs.netapp.com/us-en/ontap-cli/vserver-nfs-modify.html) | 2026-12-27 |
| SMB の Large MTU の既定 | [NetApp: vserver cifs options modify](https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-options-modify.html) | 2026-12-27 |
| スケジュール `auto` が書き込まれた新しいデータの量で起動すること | [NetApp: volume efficiency modify](https://docs.netapp.com/us-en/ontap-cli/volume-efficiency-modify.html) | 2026-12-27 |
| 階層化の帯域制限の症状と原因、4 つの対処、3 つの移行パターン、待ち方（2023 年時点） | NetApp『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 382〜388 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）。文字起こしを読んだ | 2026-12-27 |
| 既定値の読み取り（`tcp max transfer size`、SMB の Large MTU、ポリシーの一覧） | この検証用ファイルシステム。東京リージョン、第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、各 1 回 | 2026-12-27 |

---

## 自環境での確認手順

移行先の階層化と重複排除の設定を、読み取りだけで確認します。

| 確認したいこと | 方法 |
|---|---|
| 移行先ボリュームの重複排除のスケジュールとポリシー | `volume efficiency show` でスケジュールとポリシーを読みます |
| 重複排除のポリシーの中身 | `volume efficiency policy show` で、各ポリシーのスケジュールを読みます |
| NFS の転送サイズと SMB の Large MTU | [I/O サイズを変える手順](#io-サイズを変える手順)の読み取りのコマンドを使います。advanced 権限が要ります |
| 移行中の SSD 層の使用率 | CloudWatch のファイルシステムのメトリクスで、SSD 層の使用率が 80% を超えないかを見ます |

```bash
ssh fsxadmin@<management-endpoint> "volume efficiency show -fields schedule,policy,state"
ssh fsxadmin@<management-endpoint> "volume efficiency policy show"
```

### 期待結果

```text
volume efficiency show は、ボリュームごとに schedule、policy、state を返す。
schedule が - のボリュームは、時刻指定のスケジュールがない。
この検証用ファイルシステムの 1 つの SVM の結果: 8 本のうち 6 本が state Enabled、schedule -、policy auto。2 本が Disabled（DP ボリュームは policy -、RW ボリュームは policy auto）。
volume efficiency policy show は、SVM ごとにポリシーの一覧を返す。
```

state が `Disabled` の RW ボリュームでは、後処理の重複排除が動きません。移行先のボリュームの state は、移行の前に読んで確かめます。

2 つのコマンドは、設定を読むだけで、ボリュームにも階層化にも変更を加えません。移行後は、`volume efficiency show -instance` の Last Operation Begin と End を読みます。`auto` は書き込まれた量で起動するので、End が書き込みの完了より前のままなら、後処理の重複排除はまだ起動していません。次の工程へ進む前に、起動を待つか、起動せずに進むかを、移行計画の側で決めます。

---

## 関連ドキュメント

- [外部ツールのアーカイブと容量プール階層は代替ではなく順序を持つ](../../../domains/cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md): 容量プール階層の課金次元
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md): 4 つのポリシーの差と、移行先の階層化の扱い
- [rsync、robocopy、DataSync で FSx for ONTAP へコピーしたとき、何が保たれるか](robocopy-rsync-datasync-into-fsx-for-ontap.md): 移行ツールごとの挙動
- [切り戻せる時点はクライアントが書き始めた瞬間に閉じる](where-the-rollback-window-closes.md): 切り替えと SnapMirror の差分
- [単一接続で測った値はストレージの性能ではない](../../../domains/performance/notes/a-single-connection-measures-the-client.md): 転送の流入を測るときの注意
- [ファイルプロトコルの資料の索引](../../../reference/file-protocol-resource-map.md): 一次情報の所在

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook — 移行](../README.md)

## Read next

[切り戻せる時点はいつ閉じるか？](where-the-rollback-window-closes.md)
