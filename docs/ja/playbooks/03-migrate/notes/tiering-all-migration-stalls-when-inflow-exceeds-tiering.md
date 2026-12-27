---
title: 階層化ポリシー All へ移すと、流入が階層化の速さを上回ったときに SSD 層が埋まって書き込みが止まる。対処は流入を絞る、スループット容量を上げる、I/O サイズを大きくする、FlexCache を挟む、の 4 つ
lifecycle: [migrate]
domains: [cost, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html
lang: ja
---

# 階層化ポリシー All へ大量のデータを移すと、なぜ途中で止まるのか？

流入が capacity pool への階層化の速さを上回ると、SSD 層が埋まって書き込みが止まります。

## このノートで学べること

- 階層化ポリシー `All` の移行先で、SSD 層が埋まって書き込みが止まる経路と、流入を階層化の速さ以下にする 4 つの対処
- 移行先の大きさの決め方と、資料に載っている移行の 3 パターンの流れと制約

## このノートが答えないこと

- 階層化の帯域制限が、どの負荷でどの値から始まるか（AWS の文書に仕組みの記述がなく、実機でも測っていません）
- 移行に必要な SSD 容量の計算式と、移行ツールごとの転送速度の見積もり

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook — 移行](../README.md)

> 区分は `documented` です。AWS の文書の記述（2026-12-27 に読んだ）と、NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月、382〜388 ページ）の記述を分けて書きます。資料の記述は 2023 年時点の ONTAP についてのもので、現行の AWS の文書と実機では確かめていません。資料由来の箇所には、その旨を付けます。実機の確認は読み取りだけで、環境は「冷却期間の置き方」の節に書きました。

---

### 結論

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、階層化ポリシー `All` のボリュームへ大量のデータを移すと、最初は進んでも一定時間後に止まる、またはエラーになることがあります。新しいユーザーデータは必ず先に SSD 層へ書かれ、その後に背景の処理で capacity pool へ移されます。書き込みの流入が階層化の速さを上回ると、SSD 層が埋まります。

資料は、対処を次の 4 つに分けています。優劣はなく、移行元とツールで使えるものが変わります。

1. 移行中だけスループット容量を上げる。
2. 流入を、スループット容量の半分以下まで絞る。
3. 1 回の I/O サイズを大きくして、OPS（1 秒あたりの操作数）を下げる。
4. FlexCache を経由して移行する。

資料の再現条件の数値は、2023 年時点の例です。資料の例は、スループット容量 128 MBps、プライマリ層 1,024、ボリュームの容量 100 TiB などです。資料はプライマリ層の単位を MiB と書いていますが、現行の最小値は 1,024 GiB なので、GiB の誤記と読みます。現行の Quotas ページ（2026-12-27 に読んだ）は、SSD 容量の最小を HA ペアあたり 1,024 GiB、スループット容量の最小を第 1 世代で 128 MBps、第 2 世代と第 3 世代の 1 HA ペアで 384 MBps としています。

---

### 起きること

AWS の文書と資料で、書いてある範囲が違います。

| 内容 | AWS の文書 | 資料（2023 年時点） |
|---|---|---|
| メタデータの置き場所 | 常に SSD 層 | 記載の範囲外 |
| 新しいユーザーデータ | 必ず先に SSD 層へ書かれ、その後に背景で階層化される | 同じ |
| 階層化の優先度 | 背景の処理で、クライアントの要求より優先度が低く、要求が続く間は絞られる | ONTAP は CIFS と NFS の処理を優先する |
| 絞られ方 | 記述なし | CPU の負荷とクライアントの OPS が高くなると、階層化は段階的に帯域を絞られる |
| 止まるまでの順 | 記述なし | (1) 段階的に帯域制限がかかる (2) プライマリ層が不足する (3) 書き込みエラー |
| 監視 | 移行中は、CloudWatch のファイルシステムのメトリクスで、SSD 層が階層化より速く埋まっていないかを見る | 記載の範囲外 |
| SSD 使用率 | 80% を超えないことを推奨する | 記載の範囲外 |

AWS の文書が書いているのは、背景の処理であること、クライアントの要求が続くと絞られること、SSD 層が埋まる速さを監視すること、80% を超えないことまでです。OPS に応じて階層化が段階的に絞られる機構は、AWS の文書に書かれていません。この機構は資料の記述です（確かめる条件は[測っていないこと](#測っていないこと)の表）。

資料の説明では、FSx for ONTAP は書き込まれた量と同じ量を capacity pool へ転送します。転送が追いつかないと、プライマリ層が埋まります。

---

### 4 つの対処

資料の 383 ページの対処を表にまとめます。「出典」の列で、AWS の文書で確かめられたかを分けています。

| 対処 | 何を変えるか | 出典 | 移行ツール別の注意 |
|---|---|---|---|
| スループット容量を上げる | 移行中のスループット容量。CPU コア数が増え、帯域制限がかかるタイミングが遅れる、と資料は説明する | 資料。現行の AWS の文書では確かめていない | ツールによらない。変更はファイルシステム側の操作 |
| 流入を絞る | 転送レートを、スループット容量の半分以下にする。資料の例は 128 MBps の半分以下 | 資料。SnapMirror の `--throttle-in-kbps` は AWS の文書 | SnapMirror は関係の作成で `--throttle-in-kbps`（0 は無制限）。ほかのツールは、各ツールの転送レート制限の仕様を読む |
| I/O サイズを大きくする | NFS は ONTAP の `tcp max transfer size` を増やし、クライアントの mount オプションも変える。SMB は Large MTU を有効にして、SMB 2.1 以上でアクセスする | 資料。現行の AWS の文書では確かめていない | NFS はクライアント側の mount オプションも変更が要る |
| FlexCache を経由する | FlexCache 側（オンプレミスの ONTAP、または同じ AZ 内の別の FSx for ONTAP）で CIFS と NFS の OPS が数えられ、オリジンの階層化の速さに影響しない、と資料は説明する | 資料のみ。現行の AWS の文書では確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） | キャッシュ側のファイルシステムが追加で要る |

流入を絞る手段は、資料に 4 つあります。QoS、移行ツールの転送レート制限、途中の回線や VPN 機器、移行元の QoS で読み取り速度を落とす方法です。

I/O サイズの対処は、2026-12-27 に ONTAP 9.19.1P4D3 の実機で既定値を読みました。NFS の `tcp max transfer size` の既定は 65,536（64 KiB）でした。SMB の Large MTU の既定は有効でした。環境と条件は「冷却期間の置き方」の節に書いています。I/O サイズを変えたときに OPS がどう動くかは、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 移行先の大きさの決め方

AWS の文書が書く値だけを使います。

| 項目 | 値 | 出典 |
|---|---|---|
| メタデータが SSD 層に占める量 | ユーザーデータの 3〜7% | 移行のページ |
| 階層化前のユーザーデータの緩衝 | 見込んで SSD 層の大きさを決める（値の記載なし） | 移行のページ |
| SSD 使用率の上限 | 80% を超えない | 移行のページ、SnapMirror のページ、Quotas |
| `All` のときのプライマリ層と capacity pool | 1 対 10 を見込む | SnapMirror のページ |
| SSD 容量の最小 | HA ペアあたり 1,024 GiB | Quotas |

式は書きません。メタデータの 3〜7% と緩衝の大きさは、移行するデータの構成で変わります。階層化が追いつかない間に、どこまで SSD 層が埋まるかは、上の 4 つの対処で流入を絞った結果で決まります。移行中は、CloudWatch のファイルシステムのメトリクスで SSD 層の使用率を監視します。

---

### 移行の 3 パターンの比較

資料の 385、386、388 ページの 3 パターンを並べます。資料の記述（2023 年時点）で、現行の AWS の文書と実機では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。優劣は付けません。

| パターン | 流れ | 向く条件 | 制約 |
|---|---|---|---|
| 1 クラウドで最適化 | (1) ファイルシステムを作り、階層化ポリシー `None` でデータを受けて重複排除をかける (2) 2 つ目のファイルシステムへ SnapMirror で複製し、階層化ポリシーを `Auto` か `All` にして capacity pool を使う (3) 切り替えて 1 つ目を削除する | 重複排除をかけてから capacity pool へ送りたい | 1 つ目のファイルシステムの SSD 使用率を 80% 以下に収められること。2 つのファイルシステムの料金。重複排除の実行を待つ時間 |
| 2 階層化ポリシー `All` で受ける | (1) 階層化ポリシー `All` で受ける (2) プライマリ層から capacity pool への階層化のために、データの冷却期間を置く (3) 全量が終わるまで、データ移行と階層化のサイクルを繰り返す | SSD 層を移行データの全量より小さくしたい | 階層化を待つ時間と、サイクルの管理。流入が階層化を上回ると、このノートの症状になる |
| 3 オンプレミスで最適化 | (1) オンプレミスの ONTAP（資料の図は ONTAP Select）へ既存のファイルサーバーから移し、オンプレミスで重複排除する (2) SnapMirror で容量削減を保ったまま FSx for ONTAP へ移し、階層化ポリシーを `Auto` か `All` にする (3) 切り替える、または SnapMirror か FlexCache でデータ連携を続ける | 移行元がオンプレミスの ONTAP 環境。AWS は、この場合に SnapMirror での移行を勧める | 移行元にオンプレミスの ONTAP 環境が要る。ONTAP Select の提供状況は、現行では確認していない（確かめる条件は[測っていないこと](#測っていないこと)の表） |

AWS の SnapMirror のページは、階層化を使うなら、移行先の DP ボリュームを階層化ポリシー `All` で作り、データをすぐ capacity pool へ移して SSD 層の枯渇を防ぐ、と書きます。移行後に `Auto` へ切り替えられます。資料のパターン 1 は、1 つ目のファイルシステムの受け側を `None` にします。この 2 つが同じ受け側を指すのかは、手順の文面から読み取れません。このノートは、範囲を分けて断定しません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### SnapMirror での移行の注意

AWS の SnapMirror のページ（2026-12-27 に読んだ）の記述です。

- FSx for ONTAP はクライアントの通信を、階層化、ストレージ効率化、バックアップより優先します。移行中は SSD 層が 80% を超えないかを監視します。
- 重複排除と圧縮をかけたデータは、その状態のまま移ります。転送時間と必要な帯域が減ります。移行元のスナップショットは、移行先に保たれます。
- 移行先ボリュームの階層化ポリシーが `All` のとき、ONTAP は移行元の後処理の圧縮の削減を、移行先に保ちません。保つには、階層化ポリシーを `Auto` にし、移行先で inactive-data-compression を有効にして、削減を再適用します。
- 関係の作成で `--throttle-in-kbps` を使うと、転送レートを絞れます。0 は無制限です。

---

### 冷却期間の置き方

資料の 387 ページは、冷却期間を次のように書いています（2023 年時点の記述）。

| 階層化ポリシー | 資料の冷却期間の置き方 |
|---|---|
| `All` | 流入が階層化の速さより多ければ、capacity pool に階層化されるまで時間を置く。robocopy で移すときは、複数のサーバーで並列度を上げる |
| `None`、`Auto`、`Snapshot-only` | 後処理の重複排除が適用される 48 時間以上の間隔を空けてから、2 つ目へ SnapMirror する |

48 時間は、現行の AWS の文書で根拠を確認できていません。このノートでは `hypothesis` として扱い、設計の根拠にしません（確かめる条件は[測っていないこと](#測っていないこと)の表）。現行の AWS の文書（Volume storage capacity、2026-12-27 に読んだ）が書くのは、次の 3 つです。

- 階層化は、冷却期間が過ぎてから 24〜48 時間後に行われます。冷却期間の既定は 31 日で、2〜183 日に変えられます。
- `Auto` と `Snapshot Only` が階層化を始めるのは、SSD 使用率が 50% を超えてからです。`All` は 50% 以下でも階層化します。
- 後処理の重複排除は、SSD 層のデータに定期的に実行され、頻度はデータの変化率で自動調整されます。後処理の圧縮は既定で無効で、診断権限で有効にでき、SSD に 14 日以上置かれたデータが対象です。

資料の 48 時間と、AWS の文書の「冷却期間の後 24〜48 時間」は、別の値です。

実機の読み取りの結果です。環境は、東京リージョンの FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステムで、fsxadmin の advanced 権限、2026-12-27 に各 1 回、読み取りだけを行いました。

- `statistics show-periodic` は、fsxadmin で実行できました。階層化の帯域制限の観測に使える見込みですが、観測そのものは行っていません。
- `volume efficiency policy show` は、各 SVM に 3 つのポリシーを返しました。`auto` はコメントが ADS-auto policy で、ジョブのスケジュールがありません。`default` のスケジュールは daily です。`inline-only` もあります。
- `volume efficiency show` で読んだ `testvol01` は、スケジュールが `-`、ポリシーが `auto` でした。

48 時間という値は、スケジュール（時刻の指定）からは確認できませんでした。`auto` ポリシーの実行間隔は、読めた範囲では分かりませんでした（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 階層化の段階的な帯域制限と、OPS や CPU 負荷との関係 | 予算 | 専用の FSx for ONTAP ファイルシステム 1 台（階層化ポリシー `All`、SSD 1,024 GiB）と、流入を段階的に上げる負荷用 Amazon EC2 の費用の承認。スループット容量の変更の承認 | 流入を段階的に上げながら `statistics show-periodic` を実行し、`total sent` と `data sent` の比を読む |
| FlexCache 経由の移行の効果 | 範囲外 | 2 台目のファイルシステムの作成の承認（この検証の対象外） | 2 台目をキャッシュ側にし、オリジン側の階層化の進み方を、上の行と同じ読み取りで比べる |
| I/O サイズを大きくしたときの OPS の変化 | 範囲外 | 検証用ボリューム 1 本への変更操作の承認と、テスト用の NFS クライアント 1 台。この作業では変更操作をしていない | `tcp max transfer size` を変える前後で同じ転送を流し、`statistics show-periodic` で OPS を読む |
| 後処理の重複排除の間隔（資料の 48 時間） | 時間 | 移行後 2 日以上の観測期間 | `volume efficiency show -instance` の Last Operation Begin と End を、日をまたいで読む |
| 資料のパターン 1 の受け側と、SnapMirror の受け側（`All` の DP ボリューム）の範囲 | 範囲外 | 資料の該当ページの図と注記を、原本の PDF で全文読む。この作業ではネットワークを使えず、ページの要約だけを根拠にした | 図と注記の記述を、AWS の SnapMirror のページの手順と突き合わせる |
| ONTAP Select の現行の提供状況 | 対象外の製品 | NetApp の現行の製品ドキュメントを読む。FSx for ONTAP ではなく、オンプレミス側の製品 | 該当ページを全文で読み、読んだ日付を記す |

---

### 参照した一次情報

| 論点 | 出典 | 取得日 |
|---|---|---|
| 階層化ポリシー `All` のときの注記。メタデータが常に SSD 層にあること、新しいユーザーデータが先に SSD 層へ書かれること、背景の階層化がネットワーク資源を使うこと、SSD 層の大きさの見込み（メタデータはユーザーデータの 3〜7%）、80% の推奨、移行中の CloudWatch での監視 | [AWS: Migrating to Amazon FSx for NetApp ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html) | 2026-12-27 |
| SnapMirror での移行。クライアントの通信が優先されること、`All` のときの 1 対 10、DP ボリュームの階層化ポリシー、後処理の圧縮の扱い、`--throttle-in-kbps`、SnapMirror を勧める移行元 | [AWS: Migrating to FSx for ONTAP using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) | 2026-12-27 |
| 階層化が背景の処理であること、冷却期間の後 24〜48 時間、50% の閾値、`Auto` の推奨、後処理の重複排除と圧縮 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) | 2026-12-27 |
| SSD 容量とスループット容量の最小値、SSD 使用率の上限 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) | 2026-12-27 |
| 階層化の帯域制限の症状と原因の説明、4 つの対処、3 つの移行パターン、冷却期間の置き方（2023 年時点） | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) Rev 3.0（2023 年 3 月）382〜388 ページ | 要約を根拠にした（原本は読み直していない） |
| 既定値の読み取り（`tcp max transfer size`、SMB の Large MTU、ポリシーの一覧） | 実機。東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、各 1 回 | 2026-12-27 |

---

### 関連ドキュメント

- [外部ツールのアーカイブと容量プール階層は代替ではなく順序を持つ](../../../domains/cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md): 容量プール階層の課金次元
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md): 4 つのポリシーの差と、移行先の階層化の扱い
- [rsync、robocopy、DataSync で FSx for ONTAP へコピーしたとき、何が保たれるか](robocopy-rsync-datasync-into-fsx-for-ontap.md): 移行ツールごとの挙動
- [切り戻せる時点はクライアントが書き始めた瞬間に閉じる](where-the-rollback-window-closes.md): 切り替えと SnapMirror の差分
- [単一接続で測った値はストレージの性能ではない](../../../domains/performance/notes/a-single-connection-measures-the-client.md): 転送の流入を測るときの注意
- [ファイルプロトコルの資料の索引](../../../reference/file-protocol-resource-map.md): 一次情報の所在

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook — 移行](../README.md)

## 自環境での確認手順

移行先の階層化と重複排除の設定を、読み取りだけで確認します。

| 確認したいこと | 方法 |
|---|---|
| 移行先ボリュームの重複排除のスケジュールとポリシー | `volume efficiency show` でスケジュールとポリシーを読みます |
| 重複排除のポリシーの中身 | `volume efficiency policy show` で、各ポリシーのスケジュールを読みます |
| NFS の転送サイズと SMB の Large MTU | `-instance` の出力から、`tcp max transfer size` と Large MTU の行を探します。advanced 権限が要ることがあります |
| 移行中の SSD 層の使用率 | CloudWatch のファイルシステムのメトリクスで、SSD 層の使用率が 80% を超えないかを見ます |

```bash
ssh fsxadmin@<management-endpoint> "volume efficiency show -fields schedule,policy,state"
ssh fsxadmin@<management-endpoint> "volume efficiency policy show"
```

### 期待結果

```text
volume efficiency show は、ボリュームごとに schedule、policy、state を返す。
schedule が - のボリュームは、時刻指定のスケジュールを持たない。
volume efficiency policy show は、SVM ごとにポリシーの一覧を返す。
```

2 つのコマンドは、設定を読むだけで、ボリュームにも階層化にも変更を加えません。48 時間の間隔を確かめるには、移行後 2 日以上の間、`volume efficiency show -instance` の Last Operation Begin と End を日をまたいで読みます。

## Read next

[切り戻せる時点はいつ閉じるか？](where-the-rollback-window-closes.md)
