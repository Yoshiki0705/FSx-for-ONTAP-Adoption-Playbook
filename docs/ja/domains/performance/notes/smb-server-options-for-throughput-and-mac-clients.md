---
title: SMB の性能が出ないときは、ONTAP 側で Large MTU、Multichannel、クレジットの 3 つを読み、macOS では署名と変更通知も疑う
lifecycle: [operate, optimize]
domains: [performance, client-access]
evidence: documented
source: https://docs.netapp.com/us-en/ontap/smb-admin/configure-multichannel-performance-task.html
lang: ja
---

# SMB の性能が出ないときは、ONTAP 側で Large MTU、Multichannel、クレジットの 3 つを読み、macOS では署名と変更通知も疑う

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md) | [Domain — クライアントアクセス](../../client-access/README.md)

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の SMB で、クライアントから見た性能が出ないときに、ONTAP の SMB サーバー側で読む設定をまとめます。Windows と macOS のクライアントで SMB のスループットを調べる人と、ONTAP の `vserver cifs options` の既定値を知りたい人が対象です。

根拠は、NetApp と AWS の文書、NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月、[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下 Tech Deep Dive）、Apple のサポートページ、東京リージョンの検証用ファイルシステムの読み取りです。設定を変えた測定はしていません。

---

## 結論

SMB の性能が出ないとき、ONTAP 側では次の 3 つの設定を、この順に読みます。

1. Large MTU。ネットワークの MTU（フレームの大きさ）とは別の、SMB 2.1 以降の機能で、1 回の I/O の大きさを最大 1 MB にします。NetApp のコマンドリファレンスの既定は有効です。
2. Multichannel。1 つの SMB セッションに複数の接続を持たせます。既定は無効です。
3. クレジット（`-max-credits`）。1 つの CIFS 接続で処理中にできる要求の最大数です。NetApp のコマンドリファレンスの既定は 128 です。

東京リージョンの検証用ファイルシステム（環境は下の「区分」。以降「この検証用ファイルシステム」と書きます）の SVM を 2026-12-27 に読み取ると、Large MTU は有効、Multichannel は無効で、どちらも NetApp の既定と一致しました。クレジットは 512 で、NetApp の既定 128 と違いました。Tech Deep Dive の 340 ページに載る FSx for ONTAP の出力も 512 なので、512 は FSx for ONTAP の SVM で見える値の 1 つです。FSx for ONTAP が 512 を設定しているのかは、AWS の文書に記述がなく、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

設定が既定と違うことだけでは、性能が出ない原因とは言えません。この検証用ファイルシステムでは、3 つのうち、既定と違ったのはクレジットだけです。Multichannel は、クライアントが 10G 以上の NIC を持つなど、複数の接続を使える構成で意味があります。値を読んだあとは、[手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md)で、測った値がファイルシステム、ネットワーク、クライアントなどのどの上限に当たっているかを先に決めます。その上限が SMB のサーバー側の設定でなければ、この 3 つの設定を変えても改善しません。

macOS から接続するときは、ONTAP 側の 3 つに加えて、SMB の署名（クライアント側の設定）と共有の変更通知（Change Notify）も疑います。この 2 つは Tech Deep Dive の記述で、FSx for ONTAP での再現は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

> **区分**: `documented`。NetApp と AWS と Apple の文書、Tech Deep Dive の記述に基づきます（文書は 2026-12-27 に全文を読みました）。実機の値は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）の 1 つの SVM で、2026-12-27 に読み取りのコマンドだけを実行したものです（各 1 回、設定は変えていません）。

---

## 既定値

この検証用ファイルシステムで、`fsxadmin` の advanced 権限で、読み取りだけを各 1 回実行しました。右端の列の値は、すべて 1 つの SVM のものです。

| 項目 | 既定（NetApp のコマンドリファレンス） | Tech Deep Dive の出力（395 ページ、ONTAP 9.11.0P1） | この検証用ファイルシステムの SVM |
|---|---|---|---|
| `-is-multichannel-enabled` | false | false | false |
| `-is-large-mtu-enabled` | true | true | true |
| `-smb1-enabled` | false（非推奨） | false | false |
| `-max-same-tree-connect-per-session` | 5000 | 5000 | 5000 |
| `-max-credits` | 128 | 128。340 ページの FSx for ONTAP の出力は 512 | 512 |
| `-max-mpx` | 255 | 255 | 255 |
| `-max-connections-per-session` | 32 | 32 | 32 |
| `-max-lifs-per-session` | 256 | 256 | 256 |

補足: `-max-same-tree-connect-per-session` は同じ共有への接続数の上限です。`-max-mpx` は SMB 1.0 だけに適用されます。`-max-connections-per-session` は Multichannel の接続の上限です。`-max-lifs-per-session` は、Multichannel でセッションあたりに知らせるネットワークインターフェースの上限です。

表の 8 項目のうち、`-max-credits` を除く 7 項目が NetApp の既定と一致しました。`-max-connections-per-session` と `-max-lifs-per-session` は、advanced 権限で読みました。admin 権限では `invalid argument "max-connections-per-session"` で読めません。この 2 項目を読むには、advanced 権限が要ります。

`-max-mpx` は、NetApp のコマンドリファレンスが「SMB 1.0 だけに適用される」と書いています。SMB1 は既定で無効（非推奨）なので、SMB 2 以降を使う SVM の性能の調整には使いません。

---

## Large MTU の確認

Large MTU は、SMB 2.1 以降の機能です。有効だと、CIFS の I/O の単位が最大 1 MB になり、無効だと 64 KB になる、と Tech Deep Dive の 341 ページは書いています。CIFS の操作数が多いのに性能が出ないときは、Large MTU が無効のまま通信している可能性があります。

実際の I/O の大きさは、`statistics show-periodic` の出力の列から求めます。`data sent` と `data recv` はデータポートの送受信量（KB/s）、`cifs-ops` は CIFS の毎秒の操作数です。1 回の出力で、`data sent` か `data recv` を、同じ行の `cifs-ops` で割ります。割った値が 64 KB 程度なら、1 回の I/O が 64 KB に制限されているので、Large MTU が使われていない疑いがあります（Tech Deep Dive の手順）。`statistics show-periodic` は、NetApp のコマンドリファレンスで非推奨です。読み書きの割合が混ざる値なので、読みか書きのどちらかに偏った負荷で比べます。

この Large MTU は SMB プロトコルの機能です。AWS が勧めるジャンボフレーム（FSx for ONTAP のネットワークインターフェースの既定の MTU は 9,001 バイト。AWS の「Amazon FSx for NetApp ONTAP performance」）は、データ経路のネットワークの設定で、別のものです。

設定値の読み方は、この文書の後ろにある確認手順の節に書きました。`statistics show-periodic` は、この検証用ファイルシステムの `fsxadmin` が advanced 権限で、負荷のない状態で実行できました（読み取りのコマンド、1 回）。I/O の大きさの算出は、負荷をかけた状態では実行していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## Multichannel の有効化と確認

SMB Multichannel は、ONTAP 9.4 以降の機能です。クライアントが SMB 3.0 以降で接続したときだけ使えます。SMB 3.0 以降は ONTAP の SMB サーバーで既定で有効ですが、Multichannel のオプションの既定は無効です（NetApp の「Configure ONTAP SMB Multichannel for performance and redundancy」）。

クライアントは、適切な構成を見つけると、複数のネットワーク接続を自動で検出して使います。接続の数は NIC で決まり、クライアントの NIC が 1G なら NIC ごとに 1 接続、10G 以上なら NIC ごとに最大 4 接続です（同じ NetApp のページ）。

NetApp のページの有効化の手順は、次のとおりです。

```text
set -privilege advanced
vserver cifs options modify -vserver <svm> -is-multichannel-enabled true
vserver cifs session show -vserver <svm>
set -privilege admin
```

この手順は、SVM の設定を変えます。実行する前に、次の 3 点を確かめます。

1. 現在の値を読んで控えます。`set -privilege advanced` のあと、`vserver cifs options show -vserver <svm> -fields is-multichannel-enabled,max-connections-per-session,max-lifs-per-session`（接続の上限の 2 項目は、admin 権限では読めません）
2. 影響を知ります。クライアントが Multichannel に対応していると、複数の接続を使い始め、サーバー側の接続数と、ネットワークの使用が増えます。既存のセッションに、設定がいつから反映されるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。
3. 戻す方法を決めます。控えた値で同じコマンドを実行します（`-is-multichannel-enabled false`）。

`vserver cifs session show` で、Multichannel のセッション（1 つのセッションに複数の接続 ID が現れる行）を確認します。`-max-connections-per-session`（既定 32）を増やすときは、クライアント側にも同じ既定 32 の上限があり、サーバー側と同程度に合わせる必要があります（NetApp の Multichannel のページ）。クライアント側の設定名は、そのページに書かれていないので、クライアントの OS のドキュメントで確かめます。

Multichannel を使うかどうかでの値の違いは、[単一接続で測った値はストレージの性能ではない](a-single-connection-measures-the-client.md)の測定にあります。FSx for ONTAP の SMB 3.1.1 で、Multichannel 無効の接続 1 本は 574.24 MB/s、Multichannel 有効の接続 4 本は 2,227.61 MB/s でした（条件は、そのノートの表）。

AWS の「Amazon FSx for NetApp ONTAP performance」は、EC2 のインスタンスのネットワーク帯域のページが説明する 1 つのネットワークフローあたり全二重 5 Gbps の上限を、複数のネットワークフロー（NFS の `nconnect` か SMB Multichannel）を使うと超えられる、と書いています。FSx for ONTAP で SMB Multichannel を使うときの ONTAP CLI の設定は、AWS のページが、NetApp のドキュメントへのリンクで案内しています。

---

## クレジットと `-max-mpx`

クレジットは、1 つの CIFS 接続で処理中にできる要求の最大数です。NetApp のコマンドリファレンスの `-max-credits` の既定は 128 で、この検証用ファイルシステムの SVM は 512 でした。

Tech Deep Dive の 341 ページは、性能が出ないときの調整例を、次のコマンドで書いています。

```text
set -privilege advanced
vserver cifs options modify -vserver <svm> -is-large-mtu-enabled true -is-multichannel-enabled true -max-credits 8192 -max-mpx 1024
set -privilege admin
```

このうち `-max-mpx` は、SMB 1.0 だけに適用されます（NetApp のコマンドリファレンス）。SMB 2 以降の性能の調整には関係しません。次のコマンドは、Tech Deep Dive の例から `-max-mpx` を外した形です。効果は測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

```text
vserver cifs options modify -vserver <svm> -is-large-mtu-enabled true -is-multichannel-enabled true -max-credits 8192
```

このコマンドは SVM の設定を変えます。実行する前に、次の 3 点を確かめます。

1. 現在の値を読んで控えます。`set -privilege advanced` のあと、`vserver cifs options show -vserver <svm> -fields is-large-mtu-enabled,is-multichannel-enabled,max-credits`。権限を上げると、NetApp のサポートに指示されたときだけ使う権限だという警告と、続けるかの確認（y/n）が出ます。この手順は設定値を読むだけなので、`y` を入力します
2. 影響を知ります。`-max-credits` は、この検証用ファイルシステムの SVM の値 512 から 8192 へ 16 倍になります。Multichannel を有効にすると、接続が増えます。8192 は Tech Deep Dive の調整例の値で、推奨値ではありません。既存のセッションに変更がいつから反映されるかは、確かめていません。FSx for ONTAP でこの値に変えたときの効果は、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。
3. 戻す方法を決めます。控えた 3 つの値で、同じ `vserver cifs options modify` を実行します（この検証用ファイルシステムの SVM なら `-is-large-mtu-enabled true -is-multichannel-enabled false -max-credits 512`）。検証用の SVM で効果を確かめてから、本番へ適用します。

Tech Deep Dive の 341 ページは、`-max-credits` の範囲を 2〜8192、`-max-mpx` の範囲を 2〜65535 と書いています。

Tech Deep Dive の 341 ページは、macOS から SMB でアクセスするときは、`Max Credits to Grant`（`-max-credits` の説明名）を大きくしないと性能が出ないことがある、とも書いています。これは Tech Deep Dive の記述で、FSx for ONTAP での再現は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## macOS クライアントで疑う点

Tech Deep Dive は、ONTAP 側の設定で改善しないときの次の手として、署名と変更通知の 2 つを挙げています。どちらも Tech Deep Dive とクライアント側の設定に基づく記述で、FSx for ONTAP で再現したかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

### SMB の署名

Tech Deep Dive は、署名を ONTAP 側では OFF にできないので、SMB クライアント側で変更する、と書き、macOS の場合は `/etc/nsmb.conf` を挙げています。

ONTAP の SMB サーバーには、署名を要求する設定 `-is-signing-required`（`vserver cifs security modify`、既定 false）があります（NetApp のコマンドリファレンス）。このプレイブックの別のノート[SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)では、ONTAP の `smb_signing` が false でも、Windows Server 2025 のクライアントが署名を要求したので、署名が付きました。macOS のクライアントでも同じ関係かは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

署名は、通信の改ざんを検知するための設定です。性能の切り分けのために外すときは、検証用の共有と検証用の端末に限り、組織のセキュリティの規則と、Active Directory のグループポリシーが署名を要求していないかを、先に確認します。本番の端末で外したままにしません。ONTAP 側の署名の要求は、`vserver cifs security show` の `Is Signing Required` で読めます。

### 共有の変更通知

Tech Deep Dive は、共有の設定で変更通知（Change Notify）を OFF にする手順を書いています。`changenotify` は、共有の既定の初期プロパティです（NetApp の「vserver cifs share create」）。

```text
vserver cifs share show -vserver <svm> -share-name *
vserver cifs share properties remove -vserver <svm> -share-name <share_name> -share-properties changenotify
```

2 行目は、共有の設定を変えます。実行する前に、次の 3 点を確かめます。

1. 現在の値を読んで控えます。`vserver cifs share show -vserver <svm> -share-name <share_name> -fields share-properties`
2. 影響を知ります。変更通知を外すと、変更通知に依存するアプリケーション（エクスプローラーや Finder のように、フォルダーの変更を自動で表示に反映するもの）で、更新が止まる場合があります（Tech Deep Dive と NetApp のコマンドリファレンスに記述はなく、確かめていません。確かめる条件は[測っていないこと](#測っていないこと)の表）。変更通知を使うアプリケーションの有無を、先に確かめます。
3. 戻す方法を決めます。`vserver cifs share properties add -vserver <svm> -share-name <share_name> -share-properties changenotify` で戻します。

### macOS の Multichannel

**Tech Deep Dive の記述**: 341 ページは、macOS が特定の OS のバージョンから Multichannel を既定で有効にする、と書き、Apple のサポートページを挙げています。

**Apple のページの記述**: 2026-12-27 に読んだ「SMB Multichannel の動作設定をする」（2025 年 3 月 21 日公開）には、OS のバージョンの記述がなく、既定で有効という文もありません。このページは、macOS が SMB サーバーに複数の接続を確立できること、無効にするには `/etc/nsmb.conf` に `mc_on=no` を書くこと、このファイルが既定では存在しないこと、状態を `smbutil multichannel` で読めることを書いています。

**ONTAP 側との関係**: Apple のページは、複数の接続を使うには、サーバー側が SMB Multichannel に対応している必要があると書いています。ONTAP 側の Multichannel が無効のままだと、macOS 側が対応していても、複数の接続は使われないと読めます。

端末ごとの SMB の失敗の出方は、[SMB の落ち方は端末ごとに違う](../../client-access/notes/how-smb-fails-per-endpoint.md)にあります。性能の話とは別に、macOS の端末で SMB が切れるときに読みます。

---

## 自環境での確認手順

設定の値を読むだけで、変更はしません。`set -privilege advanced` は、警告と確認（y/n）のプロンプトが出ます。読み終わったら `admin` に戻します。

```text
set -privilege advanced
vserver cifs options show -vserver <svm> -fields is-multichannel-enabled,is-large-mtu-enabled,max-credits,max-mpx,max-same-tree-connect-per-session,smb1-enabled,max-connections-per-session,max-lifs-per-session
set -privilege admin
```

Tech Deep Dive は、このコマンドを、`vserver` を省いて `cifs options show` と書いています。正式な形は `vserver cifs options show` です。

読んだ値を、上の[既定値](#既定値)の表と比べます。`-max-credits` が既定と違っていても、それだけでは問題と言えません。

---

## Tech Deep Dive と現行の文書の差

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 |
|---|---|
| 既定値の一覧（395 ページ、ONTAP 9.11.0P1）の値が、既定値の表の 8 項目の「Tech Deep Dive の出力」の列と同じ | ONTAP 9.19.1P4D3 の検証用ファイルシステムの SVM で、表の 8 項目のうち、クレジットを除く 7 項目が NetApp の既定と一致した。クレジットは 512 で、340 ページの FSx for ONTAP の出力と同じ値。FSx for ONTAP が 512 を設定しているかは、AWS の文書に記述がない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| `-max-mpx 1024` を、性能が出ないときの調整例に含める（341 ページ） | NetApp のコマンドリファレンスは、`-max-mpx` を SMB 1.0 だけに適用される設定と書いている |
| コマンドを `cifs options show`、`cifs options modify` と略して書く | 正式な形は `vserver cifs options show`、`vserver cifs options modify` |
| 署名は ONTAP 側では OFF にできない | NetApp のコマンドリファレンスは、署名の要求の設定 `-is-signing-required`（既定 false）を書いている。署名は、サーバーの設定とクライアントの要求を分けて読む |
| Multichannel は ONTAP 側で既定 OFF | 現行の NetApp のコマンドリファレンスも既定 false。ONTAP 9.4 以降で使える |
| macOS は特定の OS のバージョンから Multichannel が既定で ON | Apple のサポートページに、OS のバージョンの記述がない |

---

## 測っていないこと

この文書は、実機では設定の値を読んだだけです。次の項目は、条件が揃えば確かめられます。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `-max-credits` を変えたときの効果と、既存のセッションに変更がいつから反映されるか | 時間 | 検証用 SVM 1 つの設定変更の承認。macOS か Windows のクライアント 1 台。変更前の値を控え、終了後に戻す | 変更前の値で同じ負荷を測り、`set -privilege advanced` のあと `vserver cifs options modify -vserver <svm> -max-credits <値>` で変えて測り直し、控えた値で戻す |
| Multichannel を有効にした効果と、既存のセッションに設定がいつから反映されるか | 時間 | 検証用 SVM 1 つの設定変更の承認。SMB 3.0 以降で接続し、10G 以上の NIC を持つクライアント 1 台。変更前の値を控え、終了後に戻す | `vserver cifs options modify -vserver <svm> -is-multichannel-enabled true` のあと `vserver cifs session show -vserver <svm>` で確認し、`false` で戻す |
| macOS での、署名、クレジット、Multichannel の動作の再現 | 範囲外 | macOS 端末 1 台と、FSx for ONTAP の SMB への到達経路 | 同じ共有に接続して読み書きを測り、`/etc/nsmb.conf` の署名の設定を変えて測り直し、`smbutil multichannel` で Multichannel の状態を読む |
| 変更通知を外した効果と、外したときに更新が止まるアプリケーションの有無 | 範囲外 | macOS 端末 1 台と、検証用の共有 1 つの設定変更の承認。変更前の共有のプロパティを控える | `vserver cifs share properties remove -vserver <svm> -share-name <share_name> -share-properties changenotify` の前後で同じ負荷を測り、`add` で戻す |
| FSx for ONTAP が `-max-credits` を 512 に設定しているか | 範囲外 | AWS への確認。変更操作は要らない | AWS の文書に記述がないので、AWS のドキュメントへのフィードバックで確認する |
| 負荷をかけた状態での I/O の大きさの算出 | 時間 | `fsxadmin` で SSH 接続できる環境と、SMB の負荷をかけるクライアント 1 台 | 負荷をかけながら `statistics show-periodic` を実行し、`data sent` か `data recv` を `cifs-ops` で割る |
| 第 2 世代と他の ONTAP の版での既定値 | 予算 | 第 2 世代のファイルシステム 1 台と、その作成と削除の費用の承認 | 上の読み取りコマンドを同じ形で実行する |

---

## 出典

読んだ日は、すべて 2026-12-27 です。

- NetApp: [vserver cifs options modify](https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-options-modify.html)（ONTAP コマンドリファレンス。既定値と `-max-mpx` の適用範囲）
- NetApp: [vserver cifs security modify](https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-security-modify.html)（`-is-signing-required`）
- NetApp: [vserver cifs share create](https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-share-create.html)（`changenotify`）
- NetApp: [Configure ONTAP SMB Multichannel for performance and redundancy](https://docs.netapp.com/us-en/ontap/smb-admin/configure-multichannel-performance-task.html)
- AWS: [Amazon FSx for NetApp ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)
- Apple: [SMB Multichannel の動作設定をする](https://support.apple.com/ja-jp/HT212277)（2025 年 3 月 21 日公開）
- NetApp: 「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月）の 340〜341、395 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）
- このプレイブックの別のノート: [SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)

---

## 関連ドキュメント

- [単一接続で測った値はストレージの性能ではない](a-single-connection-measures-the-client.md)
- [スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md)
- [SMB の落ち方は端末ごとに違う](../../client-access/notes/how-smb-fails-per-endpoint.md)
- [SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)
