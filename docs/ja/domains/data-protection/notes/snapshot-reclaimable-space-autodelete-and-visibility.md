---
title: Snapshot の削除で戻る容量は事前に確かめられ、autodelete の volume トリガーは予約を超え、かつ使用率がしきい値に達すると動く
lifecycle: [operate]
domains: [data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html
lang: ja
---
# Snapshot の削除で戻る容量は事前に確かめられ、autodelete の volume トリガーは予約を超え、かつ使用率がしきい値に達すると動く

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のボリュームが満杯に近いとき、Snapshot を消せばどれだけ空くかを、消す前に ONTAP CLI で読めます。自動削除（autodelete）が動く条件、組み込みの Snapshot ポリシーと時刻の基準、`.snapshot` ディレクトリがクライアントに見えるかどうかは、AWS のユーザーガイドの Snapshot の章と、NetApp の ONTAP CLI のリファレンスに書かれています。

## このノートで学べること

- Snapshot を削除したときに戻る容量の確かめ方と、Snapshot 予約を超えたときの挙動
- autodelete の 2 つのトリガー（`volume` と `snap_reserve`）の違いと、有効にする前に確かめる設定
- 組み込みの 3 つの Snapshot ポリシーと、時刻の基準になるタイムゾーン
- `.snapshot` ディレクトリを NFS と SMB のクライアントに見せる設定、一覧から隠す設定、アクセスを止める設定の違い
- NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月。以下 Tech Deep Dive）と、現行の AWS の文書の差

## このノートが答えないこと

- Snapshot locking（Tamperproof Snapshot）や SnapLock の設定と保持期間（[SnapLock のノート](snaplock-and-layered-ransomware-readiness.md)にあります）
- Snapshot からの復旧手順と、バックアップや SnapMirror との守れる範囲の違い（[Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md)にあります）
- Snapshot ポリシーを作る操作そのもの。ポリシーの作成コマンドは説明として載せ、実行していません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

---

### 結論

- Snapshot を削除して戻る容量は、Snapshot の大きさと同じとは限りません。Snapshot は、前の Snapshot から変わったデータだけを持つためです。削除前に `volume snapshot compute-reclaimable` で確かめられます
- Snapshot が使う領域が予約（既定はボリュームの容量の 5%）を超えると、Snapshot はプライマリ SSD の領域を使い始めます（Snapshot spill）。AWS の文書は、この spill を防ぐ手段はないと書いています
- autodelete の `volume` トリガーは、ボリュームの使用率がしきい値に達し、かつ Snapshot が予約領域を超えているときに削除を始めます。`snap_reserve` トリガーは、Snapshot の予約領域の使用率が同じしきい値に達したときに削除を始めます。しきい値はボリュームの大きさで 85〜98% になります（[autodelete の 2 つのトリガー](#autodelete-の-2-つのトリガー)の表）。削除は、空き領域が `-target-free-space`（検証用ボリュームの既定は 20%）に達するまで続きます
- 組み込みの `default` ポリシーは、毎時を 6 本、毎日を 2 本、毎週を 2 本残します。時刻の基準はファイルシステムのタイムゾーンで、AWS の文書の既定は UTC です
- `.snapshot` は、既定では NFS クライアントに見えます。一覧から隠す設定（SVM の `-v3-hide-snapshot`）と、アクセスを止める設定（ボリュームの `-snapdir-access false`）は別の設定です

> **この区分**: `documented`。AWS のユーザーガイドの 3 ページと、NetApp の ONTAP CLI のリファレンスの 5 ページを、2026-12-27 に全文で読みました。NetApp の 2023 年の資料の記述は、2023 年時点のものとして区別します。実機の読み取りは、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドを各 1 回実行しました。タイムゾーンは `cluster date show` で読みました（`timezone` は設定を変えるコマンドなので、確認には使いません）。以降、この環境を「この検証用ファイルシステム」と書きます。

---

### 削除で戻る容量の確認

Snapshot は、前の Snapshot から変わったデータだけを持ち、ファイルシステムの SSD 容量を使います。このため、Snapshot を削除しても、その Snapshot の大きさと同じ量が戻るとは限りません（AWS の「Protecting your data with snapshots」）。

戻る量は、次のコマンドで削除前に確かめられます。

```text
volume snapshot compute-reclaimable -vserver <svm_name> -volume <vol_name> -snapshots <snapshot_name>
```

AWS の文書の出力例は `A total of 667648 bytes can be reclaimed.` です。AWS の例は `-snapshot` と書いていますが、NetApp のコマンドリファレンスのパラメーター名は `-snapshots` です。この検証用ファイルシステムでは、`-snapshot` でも実行できました。

NetApp のコマンドリファレンスは、このコマンドを admin 権限で実行できると書いています。あわせて、このコマンドは CPU を多く使い、クライアントの性能と他の処理を下げることがあると書いています。1 回の指定に含められる Snapshot は 3 つまでで、ワイルドカードなどの検索演算子は使えません。業務の負荷が高い時間帯と、大きなボリュームでは、先に検証用のボリュームで所要時間を確かめます。

この検証用ファイルシステムでは、`fsxadmin` が admin 権限でも advanced 権限でも実行でき、検証用ボリュームの Snapshot 1 本で `A total of 172032 bytes can be reclaimed.` を返しました。同じ Snapshot の `volume snapshot show` の size は 168KB で、1,024 バイト単位で換算すると 172,032 バイトです。この Snapshot では、戻る量と size が同じ値でした。

上の `A total of 172032 bytes` と同じ検証用ボリューム（書き込みのほとんどない FlexVol）で、連続する毎時の Snapshot 2 本を指定した結果は、次のとおりです（各 1 回）。

| 指定した Snapshot | 戻る量（バイト） |
|---|---|
| 1 本目だけ | 159,744 |
| 2 本目だけ | 147,456 |
| 1 本目と 2 本目をカンマで区切って同時に指定 | 307,200（1 本目と 2 本目の和と同じ） |

存在しない Snapshot の名前を指定すると、`The snapshot name does not exist.` で失敗しました。毎時の Snapshot は名前に時刻が入り、ローテーションで消えます。実行の直前に `volume snapshot show` で名前を読み、その名前を指定します。

この観測は、書き込みのほとんどない 1 本のボリュームでの 1 回です。連なった Snapshot が同じブロックを共有するときに、同時に指定した値が和より小さくなるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 予約と spill

| 項目 | AWS の文書の記述 |
|---|---|
| Snapshot 予約の既定 | ボリュームの容量の 5% |
| 予約の 100% を超えたとき | Snapshot がプライマリ SSD の領域を使い始める（Snapshot spill） |
| 超えるのを防ぐ手段 | ない |
| プライマリ SSD が満杯のときに取った Snapshot | その Snapshot が、削除したファイルのデータも参照するので、ファイルを消しても領域は空かない（AWS の文書の表現は「ディスクが満杯」） |
| 領域を空ける方法 | Snapshot を削除する。autodelete のポリシーで自動にするか、手動で行う |

Tech Deep Dive も、データを削除したあとに Snapshot を削除すると領域が空くことと、満杯の状態で Snapshot を取ると以降の変更を入れる領域がなく、データを消しても書き込めないことを説明しています。対策として autodelete を挙げています。

Snapshot 予約が、ボリュームの使用量のどこに現れるかは、[容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md)にあります。

---

### autodelete の 2 つのトリガー

autodelete は、ONTAP CLI で次のように設定します（AWS の「Creating a Snapshot autodelete policy」）。

```text
volume snapshot autodelete modify -vserver <svm_name> -volume <vol_name> -enabled true -trigger volume
```

`-trigger` には `volume` か `snap_reserve` を指定します。AWS の文書は、この 2 つを角括弧で並べて書いています。

| トリガー | 削除が始まる条件（NetApp のコマンドリファレンス） | AWS の文書の記述 |
|---|---|---|
| `volume` | ボリュームの使用率がしきい値の容量に達し、かつ Snapshot の予約領域を超えているとき | ボリュームの使用済み容量のしきい値で削除する。しきい値は 85〜98% で、小さいボリュームほど低い |
| `snap_reserve` | Snapshot の予約領域の使用率が、しきい値の容量に達したとき | 予約領域に収まる量を基準に削除する |

しきい値は、ボリュームの大きさで決まり、2 つのトリガーで同じ表を使います（NetApp のコマンドリファレンス）。

| ボリュームの大きさ | しきい値 |
|---|---|
| 20 GB 未満 | 85% |
| 20 GB 以上 100 GB 未満 | 90% |
| 100 GB 以上 500 GB 未満 | 92% |
| 500 GB 以上 1 TB 未満 | 95% |
| 1 TB 以上 | 98% |

削除は、空き領域が `-target-free-space` に達するまで続きます。しきい値を選ぶ設定は、読んだ文書にありません。

#### autodelete を有効にする前の確認と戻し方

`-enabled true` は、削除した Snapshot を戻せない設定を有効にします。有効にする前に、次の 3 点を確かめます。

1. 現在の設定を読みます。`volume snapshot autodelete show -vserver <svm_name> -volume <vol_name>` が、次の項目を返します。
   - `-commitment`（NetApp のコマンドリファレンスの既定値は `try`）: `try` は、アプリケーションにロックされていない Snapshot だけを削除します。`disrupt` は、SnapMirror や Volume Move がロックした Snapshot も削除し、転送の途中なら転送が中断されます。`destroy` は、さらにボリュームクローンなどの元になった Snapshot も削除します。`disrupt` と `destroy` は、転送の中断や、クローンの元の Snapshot の削除が起きるので、このノートでは扱いません。
   - クローンの元の Snapshot: `try` では削除されません。ボリュームクローンの元になっている Snapshot があるかは、`volume clone show -vserver <svm_name> -parent-volume <vol_name> -fields parent-snapshot` で確かめます（NetApp のコマンドリファレンスの `-parent-volume` と `-parent-snapshot` による。この検証用ファイルシステムでは実行していません）。
   - `-delete-order`（`oldest_first`）: 古い Snapshot から削除します。
   - `-defer-delete`（`user_created`）: ユーザーが作った Snapshot を最後に削除します。このため、スケジュールで作られた Snapshot（hourly、daily、weekly）が、先に消えます。
   - `-target-free-space`（20%）: 空き領域がこの割合に達したら、削除を止めます。
   - `-destroy-list`（この検証用ファイルシステムの検証用ボリュームは `none`）: 自動削除で、Snapshot が裏づけるクローン（LUN、NVMe 名前空間、ファイルクローン、ボリュームクローン）も削除するかを決めます。`none` なら、これらは削除されません（NetApp のコマンドリファレンス）。ブロックストレージのボリュームでは、有効にする前に読みます。
2. 影響を知ります。有効にすると、条件に合った Snapshot が自動で消え、消えた Snapshot からは復元できません。
3. 戻す方法を決めます。`-enabled false` で自動削除を止められます。すでに削除された Snapshot は、戻りません。

Snapshot を、データセットの版（ある時点の状態）として残す用途では、自動削除で版が消えます。`snap_reserve` トリガーも、予約領域の使用率がしきい値に達すると削除するので、版が消えないとは言えません。版を残す用途のボリュームでは、autodelete を有効にしないことを、先に決めます。理由と代替は、[版を Snapshot に載せるときの 3 つの落とし穴](../../data-utilization/notes/dataset-versions-and-experiment-branches.md#版を-snapshot-に載せるときの-3-つの落とし穴)にあります。

この検証用ファイルシステムの検証用ボリューム 1 本（読み取りのみ）では、`volume snapshot autodelete show` が、Enabled が false、Trigger が volume、Target Free Space が 20%、Commitment が try、Delete Order が oldest_first、Defer Delete が user_created を返しました。このボリュームでは autodelete は無効でした。既定が無効かは、AWS の文書で確かめていません。有効にしたときに削除が実際に動く様子は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Tech Deep Dive は、autodelete を、ボリュームがほぼ満杯のときに Snapshot を自動で削除する、ポリシーに基づく領域管理と説明しています。

読み取り専用のボリューム（SnapMirror の転送先の DP ボリュームなど）では、autodelete を設定できません。NetApp のコマンドリファレンスが、このコマンドは読み書き可能（RW）の親ボリュームだけで動作すると書いています。

---

### 既定のポリシーとタイムゾーン

AWS の文書の組み込みポリシーは 3 つです（AWS の「Protecting your data with snapshots」）。すべてのボリュームに、ファイルシステムの `default` ポリシーが付きます。

| ポリシー | スケジュール | 古いものの扱い |
|---|---|---|
| `default` | 毎時を最大 6 本（毎正時の 5 分後）、毎日を最大 2 本（0 時 10 分）、毎週を最大 2 本（日曜 0 時 15 分） | 古いものから削除 |
| `default-1weekly` | 毎週の保持が 1 本。それ以外は `default` と同じ | 古いものから削除 |
| `none` | Snapshot を取らない | 該当なし |

独自のポリシーは、コンソール、AWS CLI、Amazon FSx API、ONTAP CLI、REST API で作れます。この検証用ファイルシステムの `volume snapshot policy show` は、`default`（hourly 6、daily 2、weekly 2、Enabled true）、`default-1weekly`（hourly 6、daily 2、weekly 1）、`none`（Enabled false）を返しました。これとは別に、SVM に作られた Snapshot ポリシーが 1 つ表示されました。スケジュールは 1 つ（`5min`）で、Count は 12、Retention Period 列は `1 days` でした。

NetApp のコマンドリファレンスは、`volume snapshot policy show` の Retention Period 列を SnapLock の保持期間（`-retention-periods`）と書いています。組み込みの 3 つのポリシーは `0 seconds` で、保持期間がありません。

保持期間のあるポリシーを、スナップショットのロック（Tamperproof Snapshot）が有効なボリュームに付けると、期間内の Snapshot は削除できず、このノートの削除の手順でも領域は戻りません（NetApp の文書）。この検証用ファイルシステムの 1 つの SVM では、12 本のボリュームすべてで `snapshot-locking-enabled` が `false` で、付いているポリシーは `default` か `none` だけでした（`volume show -fields snapshot-policy,snapshot-locking-enabled`、2026-12-27、1 回）。

保持期間つきのポリシー（`1 days`）は別の SVM にあり、そのポリシーを付けたボリュームがあるかは確認していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。このノートはロックの設定を扱いません（[SnapLock のノート](snaplock-and-layered-ransomware-readiness.md)）。ロックは取り消せないので、保持期間を指定した人の指示なしに有効にしません。

時刻の基準は、ファイルシステムのタイムゾーンです。AWS の文書の既定は協定世界時（UTC）で、日本の時刻とは 9 時間ずれます。変更は、ONTAP CLI の `timezone -timezone <time_zone>` で行います。変更の前に `cluster date show` で現在の値を控え、戻すときは、控えた値で同じコマンドを実行します。変更したときに、Snapshot の取得時刻とログの時刻がどう動くかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この検証用ファイルシステムの `cluster date show` は、2 ノードとも Time zone `Asia/Tokyo +09:00` でした。AWS の文書の既定（UTC）と違うので、タイムゾーンが変更されていると考えます（変更の経緯は、このノートの範囲外です）。Snapshot の名前 `hourly.2026-12-27_1005` は 10:05（日本時間）で、毎時 5 分という文書の記述と合います。

---

### Snapshot の領域の見え方

Snapshot は、ボリュームのルートの `.snapshot` ディレクトリに保存されます。Linux と macOS のクライアントは、そこで Snapshot を見られます。Windows のクライアントは、エクスプローラーの右クリックの「以前のバージョン」タブで見られます。Snapshot の中のデータは読み取り専用です（AWS の「Restoring files from snapshots」）。

Tech Deep Dive は、NFS では各ディレクトリから `.snapshot` に入れ、SMB ではトップのディレクトリからだけ `~snapshot` に入れると書いています。AWS の文書は `.snapshot` を「ボリュームのルート」と書いており、各ディレクトリの話はありません。各ディレクトリでの見え方は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

見せる設定、一覧から隠す設定、アクセスを止める設定は、別の設定です。NetApp のコマンドリファレンスの記述は、次のとおりです。

| 目的 | 設定する対象と、現在値を読むコマンド | 変更のコマンド | 元へ戻すコマンド | 効果と影響 |
|---|---|---|---|---|
| NFSv3 の一覧から `.snapshot` を隠す | SVM。`vserver nfs show -vserver <svm> -fields v3-hide-snapshot` | `vserver nfs modify -vserver <svm> -v3-hide-snapshot enabled` | `vserver nfs modify -vserver <svm> -v3-hide-snapshot disabled`（既定） | NFSv3 のマウントポイントの一覧から `.snapshot` が消える。パスを明示したアクセスは、許可されたまま |
| `.snapshot` へのクライアントのアクセスを止める | ボリューム。`volume show -vserver <svm> -volume <vol> -fields snapdir-access` | `volume modify -vserver <svm> -volume <vol> -snapdir-access false` | `volume modify -vserver <svm> -volume <vol> -snapdir-access true`（既定） | クライアントが `.snapshot` から Snapshot のファイルを取り出せなくなる。Windows の「以前のバージョン」への影響は、読んだ文書にない |
| SMB の共有で Snapshot を見せる | 共有。`vserver cifs share show -vserver <svm> -share-name <share> -fields share-properties` | `vserver cifs share properties add -vserver <svm> -share-name <share> -share-properties showsnapshot` | `vserver cifs share properties remove -vserver <svm> -share-name <share> -share-properties showsnapshot` | `showsnapshot` は、Snapshot をクライアントが表示してたどれるようにするプロパティ。Snapshot を隠す手順ではない |

SMB の共有には、別に `show-previous-versions` プロパティ（NetApp のコマンドリファレンスでは、既定で有効）があり、クライアントが以前のバージョンを表示して復元できるかを決めます。

この検証用ファイルシステムでは、読み取りだけを行いました。確認したボリュームすべてで `snapdir-access` は `true`（既定）、SVM の NFSv3 の `v3-hide-snapshot` は `disabled` でした。つまり、既定では NFS クライアントに `.snapshot` が見えます。表の変更のコマンドは、いずれも実行していません。変更するときは、先に現在値を読んで控え、効果と影響の列を確かめてから、検証用のボリュームか共有で試します。SMB の共有で `showsnapshot` を足す手順と `~snapshot` の動作は、SMB のクライアントでの確認が要ります（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### Tech Deep Dive と現行の文書の差

NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月）の 49〜53 ページと 396 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）と、2026-12-27 に読んだ AWS と NetApp の文書の差です。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 現行の記述の出典 |
|---|---|---|
| スケジュールの設定は、`default` ポリシーの変更か、新しいポリシーを作ってボリュームに付ける 2 つ。例は略記の `snap policy create` と `vol modify -snapshot-policy` | 略記の正式形は `volume snapshot policy create` と `volume modify`。組み込みのポリシーは `default`、`default-1weekly`、`none` の 3 つ | AWS の「Protecting your data with snapshots」 |
| autodelete のトリガーは `volume` と `snap_reserve` | 同じ 2 つ。`volume` トリガーは、ボリュームの使用率がしきい値に達し、かつ Snapshot が予約を超えたときに動く | NetApp の「volume snapshot autodelete modify」 |
| 読み取り専用のボリュームでは autodelete を有効にできない | 同じ。読み書き可能の親ボリュームだけで動作する | NetApp の「volume snapshot autodelete modify」 |
| NFS は各ディレクトリから `.snapshot`、SMB はトップのディレクトリからだけ `~snapshot` | AWS の文書は `.snapshot` を「ボリュームのルート」と書き、各ディレクトリの話はない | AWS の「Restoring files from snapshots」 |

Tech Deep Dive の記述のうち、AWS と NetApp の現行の文書に書かれていないものは、現行の記述として採りません。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `compute-reclaimable` の、大きなボリュームでの所要時間と、複数の Snapshot が連なり同じブロックを共有するときの値 | 時間 | 検証用ボリューム 1 本に、複数世代の Snapshot と、世代ごとに重なる変更データを作る書き込みの承認 | 世代ごとに `volume snapshot compute-reclaimable` を実行し、実際に削除した後の `volume show` の使用量と比べる |
| autodelete が、しきい値に達したときに実際に削除する様子と、トリガーごとの違い | 時間 | 検証用ボリューム 1 本で `volume snapshot autodelete modify -enabled true` を実行する変更操作の承認と、使用率をしきい値まで上げる書き込みの承認。実行前に現在の設定を控え、終了後に `-enabled false` で戻す | `-trigger volume` と `-trigger snap_reserve` を順に設定し、削除された Snapshot を `volume snapshot show` で数える |
| `~snapshot` と `showsnapshot` の動作 | 時間 | SMB の共有を持つ SVM、Windows クライアント 1 台、共有のプロパティを変更する承認 | `vserver cifs share properties add ... -share-properties showsnapshot` を実行し、共有のルートとサブディレクトリで `~snapshot` を開き、終わったら `remove` で戻す |
| `-snapdir-access false` が Windows の「以前のバージョン」に与える影響 | 時間 | SMB の共有を持つ SVM、Windows クライアント 1 台、ボリュームの設定を変更する承認 | `-snapdir-access false` にして「以前のバージョン」タブを開き、`true` に戻す |
| 各ディレクトリからの `.snapshot` の見え方（NFS） | 範囲外 | サブディレクトリを持つボリュームを NFS でマウントしたクライアント 1 台 | サブディレクトリで `ls .snapshot` と `ls -a` を実行する |
| `1 days` の保持期間のポリシーが付いたボリュームで、スナップショットのロックが有効か | 時間 | そのポリシーがある SVM で、`fsxadmin` が読み取りのコマンドを 1 回実行できること。変更の承認は要らない。ポリシーを付けたボリュームが存在すること（確認した SVM にはない） | `volume show -vserver <svm> -fields snapshot-locking-enabled,snapshot-policy` を、そのポリシーがある SVM で実行し、ポリシーを付けたボリュームの `snapshot-locking-enabled` を読む |
| タイムゾーンを変更したときの、Snapshot の取得時刻とログの時刻の動き | 時間 | 検証用ファイルシステム 1 つでタイムゾーンを変更する承認。変更前の値を控え、終了後に戻す | `timezone` で変更し、次の毎時の Snapshot の名前の時刻と `cluster date show` を読む |

## 自環境での確認手順

次のコマンドはすべて読み取りです。Snapshot の作成、削除、ポリシーの変更はしません。ONTAP CLI に `fsxadmin` で接続して実行します。

| # | コマンド | 確認できること |
|---|---|---|
| 1 | `volume snapshot show -vserver <svm_name> -volume <vol_name>` | Snapshot の一覧と size |
| 2 | `volume snapshot compute-reclaimable -vserver <svm_name> -volume <vol_name> -snapshots <snapshot_name>` | 削除したときに戻る量（CPU を多く使うので、負荷の高い時間帯を避ける） |
| 3 | `volume snapshot autodelete show -vserver <svm_name> -volume <vol_name>` | autodelete の有効・無効、トリガー、削除の順序と対象 |
| 4 | `volume snapshot policy show` | 使えるポリシーとスケジュール |
| 5 | `cluster date show` | ファイルシステムのタイムゾーン |
| 6 | `volume show -fields snapdir-access` と `vserver nfs show -fields v3-hide-snapshot` | `.snapshot` を見せる設定 |

手順 2 の戻る量と手順 1 の size は、一致するとは限りません（AWS の文書）。この検証用ファイルシステムの 1 本では、172,032 バイトと 168KB で、同じ値でした。

### 期待結果

```text
A total of <bytes> bytes can be reclaimed.
```

`<bytes>` は、指定した Snapshot 1 本（複数を指定したときは、その合計）を削除したときに戻るバイト数です。

---

## 参照した一次情報

2026-12-27 に全文を読みました。

- AWS: [Protecting your data with snapshots](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html)（Snapshot が持つ内容、予約と spill、組み込みポリシー、タイムゾーン、`compute-reclaimable`）
- AWS: [Creating a Snapshot autodelete policy](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshot-autodelete-policy.html)（autodelete のコマンドとトリガー）
- AWS: [Restoring files from snapshots](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/user-restore-all-clients.html)（`.snapshot` と「以前のバージョン」）
- NetApp: [volume snapshot compute-reclaimable](https://docs.netapp.com/us-en/ontap-cli/volume-snapshot-compute-reclaimable.html)
- NetApp: [volume snapshot autodelete modify](https://docs.netapp.com/us-en/ontap-cli/volume-snapshot-autodelete-modify.html)
- NetApp: [volume modify](https://docs.netapp.com/us-en/ontap-cli/volume-modify.html)（`-snapdir-access`）
- NetApp: [vserver nfs modify](https://docs.netapp.com/us-en/ontap-cli/vserver-nfs-modify.html)（`-v3-hide-snapshot`）
- NetApp: [vserver cifs share create](https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-share-create.html)（`showsnapshot`、`show-previous-versions`）
- NetApp: [Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) Rev 3.0（2023 年 3 月）の 49〜53 ページと 396 ページ

---

## 関連ドキュメント

- [Domain — データ保護](../README.md) — このカテゴリの目次
- [Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md) — Snapshot の個数の上限と、守れる障害の範囲
- [コンソールの SnapMirror とスナップショットポリシーは Amazon FSx API の操作で、2026-11-23 に公開された](console-snapmirror-and-snapshot-policies-use-unpublished-api-operations.md) — Snapshot ポリシーを API から扱う経路
- [容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md) — Snapshot 予約が使用量に現れる場所
- [版を Snapshot に載せるときの 3 つの落とし穴](../../data-utilization/notes/dataset-versions-and-experiment-branches.md#版を-snapshot-に載せるときの-3-つの落とし穴) — autodelete と版の保持
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)
