---
title: Snapshot を削除して戻る容量は削除前に compute-reclaimable で確かめられ、autodelete の volume トリガーはボリュームの使用率 85〜98% で動く
lifecycle: [operate]
domains: [data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html
lang: ja
---
# Snapshot を削除して戻る容量は削除前に compute-reclaimable で確かめられ、autodelete の volume トリガーはボリュームの使用率 85〜98% で動く

Amazon FSx for NetApp ONTAP のボリュームが満杯に近いとき、Snapshot を消せばどれだけ空くかを、消す前に ONTAP CLI で読めます。自動削除（autodelete）の動く条件、既定のポリシーと時刻の基準、`.snapshot` が誰に見えるかも、同じ AWS の文書にあります。

## このノートで学べること

- Snapshot を削除したときに戻る容量の確かめ方と、Snapshot 予約を超えたときの挙動
- autodelete の 2 つのトリガー（`volume` と `snap_reserve`）の違い
- 組み込みの 3 つのスナップショットポリシーと、時刻の基準になるタイムゾーン
- Snapshot の領域が NFS と SMB のクライアントにどう見えるか、隠す手順
- 2023 年の NetApp の資料と、現行の AWS の文書の差

## このノートが答えないこと

- Snapshot locking（Tamperproof Snapshot）や SnapLock の設定と保持期間（[SnapLock のノート](snaplock-and-layered-ransomware-readiness.md)にあります）
- Snapshot からの復旧手順と、バックアップや SnapMirror との守れる範囲の違い（[Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md)にあります）
- スナップショットポリシーを作る操作そのもの。ポリシーの作成コマンドは説明として載せ、実行していません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

---

### 結論

- Snapshot を削除して戻る容量は、Snapshot の大きさと同じとは限りません。Snapshot は増分のためです。削除前に `volume snapshot compute-reclaimable` で確かめられます
- Snapshot が Snapshot 予約（既定 5%）の 100% を超えて使うと、プライマリ SSD の領域を使い始めます。AWS の文書は、それを防ぐ手段はないと書いています
- autodelete の `volume` トリガーは、ボリュームの使用率が 85〜98% の範囲のしきい値に達すると削除します。しきい値は小さいボリュームほど低くなります。`snap_reserve` トリガーは Snapshot の予約に収まる量を基準にします
- 組み込みの `default` ポリシーは、毎時を 6 本、毎日を 2 本、毎週を 2 本残します。時刻の基準はファイルシステムのタイムゾーンで、AWS の文書の既定は UTC です
- `.snapshot` は、既定では NFS クライアントに見えます。隠すには、ボリュームの `-snapdir-access false` を使います

> **この区分**: `documented`（AWS の 3 ページを 2026-12-27 に全文で読みました）。NetApp の資料の記述は 2023 年時点のものとして区別します。実機の読み取りは、東京リージョン、第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステムで、2026-12-27 に各 1 回、読み取りだけを実行しました。

---

### 削除で戻る容量の確認

Snapshot は前の Snapshot から変わったデータだけを持ち、ファイルシステムの SSD 容量を使います。このため、Snapshot を削除しても、その Snapshot の大きさと同じ量が戻るとは限りません（出典 A）。

戻る量は、次のコマンドで削除前に確かめられます。

```text
volume snapshot compute-reclaimable -vserver <svm_name> -volume <vol_name> -snapshot <snapshot_name>
```

AWS の文書の出力例は `A total of 667648 bytes can be reclaimed.` です。

この操作に advanced 権限が要るかは、AWS の文書に書かれていません。実機（`fsxadmin`）では、admin 権限でも advanced 権限でも実行でき、検証用ボリュームの 1 つの Snapshot で `A total of 172032 bytes can be reclaimed.` を返しました。同じ Snapshot の `volume snapshot show` の size は 168KB でした。したがって、この環境では advanced 権限は不要でした。ここで測ったのは、小さいボリュームの Snapshot 1 本だけです。大きなボリュームでの所要時間と、複数の Snapshot が連なるときの値は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 予約と spill

| 項目 | AWS の文書の記述 |
|---|---|
| Snapshot 予約の既定 | 5% |
| 予約の 100% を超えたとき | Snapshot がプライマリ SSD の領域を使い始める（Snapshot spill） |
| 超えるのを防ぐ手段 | ない |
| ディスクが満杯のときに取った Snapshot | ファイルを消しても領域は空かない。新しい Snapshot がそのデータを参照するため |
| 領域を空ける方法 | Snapshot を削除する。autodelete のポリシーで自動にするか、手動で行う |

資料（出典 D、2023 年）も、データを削除したあとに Snapshot を削除すると領域が空きになること、満杯の状態で Snapshot を取ると以降の変更差分を入れる領域がなく、データを消しても書き込めないことを説明しています。対策として autodelete を挙げています。

容量が 3 か所で数えられることは、[容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md)にあります。

---

### autodelete の 2 つのトリガー

autodelete は、ONTAP CLI で次のように設定します（出典 B）。

```text
volume snapshot autodelete modify -vserver <svm_name> -volume <vol_name> -enabled true -trigger [volume|snap_reserve]
```

| トリガー | 削除の基準 | しきい値 | 向く条件 | 制約 |
|---|---|---|---|---|
| `volume` | ボリュームの使用率 | 使用率の 85〜98% の範囲。小さいボリュームほど低く、大きいボリュームほど高い | ボリューム全体が満杯に近づいたときに、書き込み用の領域を確保したい | しきい値はボリュームの大きさで決まると書かれており、値を選べるとは書かれていない。使用率がしきい値に届くまでは削除の基準にならない |
| `snap_reserve` | Snapshot の予約に収まる量 | AWS の文書に数値の記載はない。予約の既定は 5% | Snapshot の使用量を予約の範囲に収めたい | 予約を超えて使う前に削除が動くかは、AWS の文書に書かれていない |

どちらのトリガーでも、削除した Snapshot からは復元できません。Snapshot を版として残したい用途では、`snap_reserve` 基準か無効を選ぶ立場があります。その文脈は[版を Snapshot に載せるときの 3 つの落とし穴](../../data-utilization/notes/dataset-versions-and-experiment-branches.md#版を-snapshot-に載せるときの-3-つの落とし穴)にあります。

実機の観測（検証用ボリューム 1 本、読み取りのみ）では、`volume snapshot autodelete show` が Enabled false、Trigger volume、Target Free Space 20%、Commitment try、Delete Order oldest_first、Defer Delete user_created を返しました。autodelete は既定で無効でした。有効にしたときに削除が実際に動く様子は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

資料（出典 D、2023 年）は、autodelete を、ボリュームがほぼ満杯のときに Snapshot を自動で削除するポリシーに基づく領域管理と説明しています。

---

### 既定のポリシーとタイムゾーン

AWS の文書の組み込みポリシーは 3 つです（出典 A）。すべてのボリュームに、ファイルシステムの `default` ポリシーが付きます。

| ポリシー | スケジュール | 古いものの扱い |
|---|---|---|
| `default` | 毎時を最大 6 本（毎正時の 5 分後）、毎日を最大 2 本（0 時 10 分）、毎週を最大 2 本（日曜 0 時 15 分） | 古いものから削除 |
| `default-1weekly` | 毎週の保持が 1 本。それ以外は `default` と同じ | 古いものから削除 |
| `none` | Snapshot を取らない | 該当なし |

独自のポリシーは、コンソール、AWS CLI、Amazon FSx API、ONTAP CLI、REST API で作れます。実機の `volume snapshot policy show` も、`default`（hourly 6、daily 2、weekly 2、Enabled true）、`default-1weekly`（hourly 6、daily 2、weekly 1）、`none`（Enabled false）を返しました。SVM 内にだけ作られたポリシー（5 分間隔を 12 件、保持 1 日）も 1 つ見えました。

時刻の基準は、ファイルシステムのタイムゾーンです。AWS の文書の既定は協定世界時（UTC）で、日本の時刻とは 9 時間ずれます。変更は ONTAP CLI の `timezone -timezone <time_zone>` で行います。

実機の `cluster date show` は、2 ノードとも Time zone `Asia/Tokyo +09:00` でした。この検証用ファイルシステムでは、タイムゾーンが AWS の文書の既定（UTC）から変更されています。Snapshot の名前 `hourly.2026-12-27_1005` は 10:05（日本時間）で、毎時 5 分という文書の記述と合います。変更の経緯は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### Snapshot の領域の見え方

スナップショットは、ボリュームのルートの `.snapshot` ディレクトリに保存されます。Linux と macOS のクライアントは、そこで Snapshot を見られます。Windows のクライアントは、エクスプローラーの右クリックの「以前のバージョン」タブで見られます。Snapshot の中のデータは読み取り専用です（出典 C）。

資料（出典 D、2023 年）は、NFS では各ディレクトリから `.snapshot` に入れ、CIFS（SMB）ではトップのディレクトリからだけ `~snapshot` に入れると書いています。AWS の文書（出典 C）は `.snapshot` を「ボリュームのルート」と書いており、各ディレクトリの話はありません。各ディレクトリでの見え方は、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

隠す手順と、確認の状況は次のとおりです。

| 対象 | コマンド | 確認の状況 |
|---|---|---|
| ボリューム（クライアントへの見え方） | 確認は `volume show -fields snapdir-access`、変更は `volume modify -volume <vol> -snapdir-access false` | 確認したボリュームすべてで `true`（既定）。変更は実行していない。コマンドは資料（2023 年）の記述 |
| SVM の NFS v3 | `vserver nfs show -fields v3-hide-snapshot` | `disabled` を読み取った。したがって既定では NFS クライアントに見える。変更は実行していない |
| SMB の共有 | `vserver cifs share properties add -vserver <svm> -share-name <share> -share-properties showsnapshot` | 資料（2023 年）の記述。共有が作成済みであることが前提。実行していない |

SMB の共有で `showsnapshot` を足す手順と `~snapshot` の動作は、SMB のクライアントでの確認が要ります（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 資料と現行の差

NetApp の Tech Deep Dive（Rev 3.0、2023 年 3 月）と、2026-12-27 に読んだ AWS の文書の差です。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| スケジュールの設定は、`default` ポリシーの変更か、新しいポリシーを作ってボリュームに付ける 2 つ。例は略記の `snap policy create` と `vol modify -snapshot-policy` | 略記の正式形は `volume snapshot policy create` と `volume modify`。組み込みのポリシーは `default`、`default-1weekly`、`none` の 3 つ | AWS: Protecting your data with snapshots |
| autodelete のトリガーは `volume` と `snap_reserve` | 同じ 2 つ。`volume` トリガーは使用率 85〜98% の範囲で、小さいボリュームほど低い | AWS: Creating a Snapshot autodelete policy |
| 読み取り専用のボリュームでは autodelete を有効にできない | AWS の文書にこの記述はない | 資料のみ |
| NFS は各ディレクトリから `.snapshot`、SMB はトップのディレクトリからだけ `~snapshot` | AWS の文書は `.snapshot` を「ボリュームのルート」と書き、各ディレクトリの話はない | AWS: Restoring files from snapshots |

資料の記述のうち、AWS の文書に書かれていないものは、現行の記述として採りません。

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `compute-reclaimable` の、大きなボリュームでの所要時間と、複数の Snapshot が連なるときの値 | 承認待ち | 検証用ボリューム 1 本に、複数世代の Snapshot と変更データを作る書き込みの承認 | 世代ごとに `volume snapshot compute-reclaimable` を実行し、実際に削除した後の `volume show` の使用量と比べる |
| autodelete が、しきい値に達したときに実際に削除する様子と、トリガーごとの違い | 承認待ち | 検証用ボリューム 1 本で、`volume snapshot autodelete modify -enabled true` を実行する変更操作の承認と、使用率をしきい値まで上げる書き込みの承認 | `-trigger volume` と `-trigger snap_reserve` を順に設定し、削除された Snapshot を `volume snapshot show` で数える |
| 読み取り専用ボリュームでの autodelete の有効化 | 承認待ち | DP ボリューム 1 本で `volume snapshot autodelete modify -enabled true` を実行する変更操作の承認 | 実行して、受け付けられるかとエラーの文面を記録する |
| `~snapshot` と `showsnapshot` の動作 | 範囲外 | SMB の共有を持つ SVM、Windows クライアント 1 台、共有のプロパティを変更する承認 | `vserver cifs share properties add ... -share-properties showsnapshot` を実行し、共有のルートとサブディレクトリで `~snapshot` を開く |
| 各ディレクトリからの `.snapshot` の見え方（NFS） | 範囲外 | サブディレクトリを持つボリュームを NFS でマウントしたクライアント 1 台 | サブディレクトリで `ls .snapshot` と `ls -a` を実行する |
| この検証用ファイルシステムでタイムゾーンが変更された経緯 | 範囲外 | 共有の検証用ファイルシステムの管理者から、変更の記録を得られること | `cluster date show` の値と、管理者の記録を突き合わせる |

---

### 参照した一次情報

| 記号 | 論点 | 出典 |
|---|---|---|
| A | 増分、予約と spill、組み込みポリシー、タイムゾーン、`compute-reclaimable` | [AWS: Protecting your data with snapshots](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html) |
| B | autodelete のコマンドとトリガー | [AWS: Creating a Snapshot autodelete policy](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshot-autodelete-policy.html) |
| C | `.snapshot` と「以前のバージョン」 | [AWS: Restoring files from snapshots](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/user-restore-all-clients.html) |
| D | 資料の記述（2023 年 3 月、Rev 3.0。49〜53 ページと 396 ページ） | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) |
| E | 実機の読み取り（2026-12-27、各 1 回） | このノートの本文に環境を記載 |

---

### 関連ドキュメント

- [Domain — データ保護](../README.md) — このモジュールのハブ
- [Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md) — Snapshot の個数の上限と、守れる障害の範囲
- [コンソールの SnapMirror とスナップショットポリシーは Amazon FSx API の操作で、2026-11-23 に公開された](console-snapmirror-and-snapshot-policies-use-unpublished-api-operations.md) — スナップショットポリシーを API から扱う経路
- [容量は 3 か所で数えられる](../../block-storage/notes/capacity-is-counted-in-three-places.md) — Snapshot 予約が使用量に現れる場所
- [版を Snapshot に載せるときの 3 つの落とし穴](../../data-utilization/notes/dataset-versions-and-experiment-branches.md#版を-snapshot-に載せるときの-3-つの落とし穴) — autodelete と版の保持
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

## 自環境での確認手順

次のコマンドはすべて読み取りです。Snapshot の作成、削除、ポリシーの変更はしません。ONTAP CLI に `fsxadmin` で接続して実行します。

| # | コマンド | 確認できること |
|---|---|---|
| 1 | `volume snapshot show -vserver <svm_name> -volume <vol_name>` | Snapshot の一覧と size |
| 2 | `volume snapshot compute-reclaimable -vserver <svm_name> -volume <vol_name> -snapshot <snapshot_name>` | 削除したときに戻る量 |
| 3 | `volume snapshot autodelete show -vserver <svm_name> -volume <vol_name>` | autodelete の有効・無効とトリガー |
| 4 | `volume snapshot policy show` | 使えるポリシーとスケジュール |
| 5 | `cluster date show` | ファイルシステムのタイムゾーン |
| 6 | `volume show -fields snapdir-access` と `vserver nfs show -fields v3-hide-snapshot` | `.snapshot` を見せる設定 |

手順 2 の戻る量と手順 1 の size は、一致するとは限りません。実機では 172032 バイトと 168KB でした。

### 期待結果

```text
A total of <bytes> bytes can be reclaimed.
```
