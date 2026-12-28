---
title: フェイルオーバーで NFS は I/O が止まり、SMB は接続が切れると NetApp の 2023 年の資料は書く。AWS の文書は両方とも透過的と書く
lifecycle: [design, operate]
domains: [client-access]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html
lang: ja
---

# フェイルオーバーで NFS は I/O が止まり、SMB は接続が切れると NetApp の 2023 年の資料は書く。AWS の文書は両方とも透過的と書く

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のフェイルオーバー（アクティブなファイルサーバーが止まったとき、スタンバイのファイルサーバーが処理を引き継ぐこと）について、AWS の文書は、NFS と SMB のどちらのクライアントにも透過的だと書いています。

NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 414 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）は、NFS は I/O が止まってエラーなしで再開し、SMB は接続が切れてエラーが返ると書いています。この 2 つの記述は食い違って見えます。

このノートは、2 つを並べ、どちらが現行の挙動かは決めずに、フェイルオーバーの前に確認する項目を整理します。対象は、FSx for ONTAP を NFS と SMB で使う人です。

## このノートで学べること

- フェイルオーバーが起きる条件と、起きる範囲（HA ペアごと）
- NFS と SMB のクライアントから見えるものの違い（AWS の文書と Tech Deep Dive の記述）
- NFSv4 の lease と grace の既定値と、読み方、変えるときの手順
- SMB を止めない共有（Continuously Available）が想定する用途と、作り方

## このノートが答えないこと

- NFS と SMB の停止の長さの実測値。このノートでは測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- lease と grace を短くしたときの効果と副作用。FSx for ONTAP では測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- iSCSI と NVMe/TCP のフェイルオーバー。パスの設計は[ブロックストレージのドメイン](../../block-storage/README.md)が扱います

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**フェイルオーバーのとき、NFS と SMB のクライアントに見えるものは、Tech Deep Dive では次のように違います。**

| プロトコル | Tech Deep Dive（2023 年）の記述 |
|---|---|
| NFS | しばらく I/O に応答がなく、その後に再開する。エラーは返らない。I/O の停止は 60 秒程度 |
| SMB | I/O が中断され、エラーが返る。接続がいったん切れ、再度アクセスするとセッションが回復する |

SMB の接続を切らずにフェイルオーバーを越えたい用途には、`continuously-available` のプロパティを付けた共有を使います。このプロパティを付けた共有を、以下 CA（Continuously Available）の共有と呼びます（[SMB を止めない共有](#smb-を止めない共有)）。ONTAP が CA の共有をサポートする用途は、NetApp の KB『What are SMB Continuous Availability (CA) Shares』によると、Hyper-V over SMB、SQL Server over SMB、Azure NetApp Files の FSLogix のプロファイルのコンテナーの 3 つです。同じ KB は、一般のファイル共有やホームディレクトリに付けると、メタデータの多い負荷で性能が落ちると書いています。

AWS の文書の記述は次のとおりです。

- NFS と SMB のクライアントにとって、フェイルオーバーは透過的です。エンドポイントの IP アドレスが変わらないので、クライアントのアプリケーションは手作業なしでファイルシステムの操作を再開します。
- 障害の検出からスタンバイの昇格まで、Single-AZ と Multi-AZ のどちらでも、通常は 60 秒未満です。

AWS の「透過的」と Tech Deep Dive の「SMB にエラーが返る」のどちらが現行の挙動として正しいかは、このノートでは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。Multi-AZ での 1 回の測定が[SMB のクライアントの見え方](#smb-のクライアントの見え方)にあります。

> **区分**: `documented`。AWS の User Guide（2026-12-27 に全文を確認）、NetApp の ONTAP のドキュメントと KB（同日に確認）、Tech Deep Dive（2023 年 3 月の版）に基づきます。Tech Deep Dive の記述は 2023 年時点のもので、現行の挙動とは限りません。読んだ文書の URL は[参照した一次情報](#参照した一次情報)の表にあります。東京リージョンの検証用ファイルシステム（環境は[NFSv4 の lease と grace](#nfsv4-の-lease-と-grace)の節に書きました）で読んだのは、NFSv4 の lease と grace の設定値だけです。フェイルオーバーの試験はしていません。

---

### フェイルオーバーが起きる条件と範囲

AWS の文書は、フェイルオーバーが起きる条件を 4 つ挙げています。

1. 優先（アクティブ）ファイルサーバーが使えなくなる
2. ファイルシステムのスループットキャパシティを変更する
3. 優先ファイルサーバーの計画メンテナンス
4. アベイラビリティーゾーンの障害（Multi-AZ のみ）

第 2 世代と第 3 世代で複数の HA ペアを持つ場合、フェイルオーバーは HA ペアごとに独立します。1 つのペアの優先ファイルサーバーが使えなくなると、そのペアだけがスタンバイにフェイルオーバーします。

Multi-AZ では、優先ファイルサーバーが回復すると自動でフェイルバック（優先ファイルサーバーへ処理を戻すこと）し、通常は 60 秒未満です。新しいアクティブファイルサーバーは、そのペアの読み書きの要求を自動で処理し始めます。クライアントが使うエンドポイントの IP アドレスは変わりません。

---

### NFS のクライアントの見え方

Tech Deep Dive（414 ページ）の記述は次のとおりです。

- クライアントから見ると、しばらく I/O に応答がなく、一定期間のあとに I/O が再開します。クライアントにエラーは返りません。
- FSx for ONTAP を NFS データストアとしてマウントした VMware Cloud on AWS でも、VM にエラーは返らないと書かれています。
- I/O の停止（フリーズ）は 60 秒程度です。Tech Deep Dive は NetApp の KB『NFS clients take about 1 minute to recover writing during takeover when using NFSv4』を挙げ、NFSv4 では takeover（障害や計画で、一方のノードが相手のノードの処理を引き継ぐこと）のあいだに NFS クライアントが書き込みを回復するまで約 1 分かかるとしています。

AWS の「通常は 60 秒未満」は、障害の検出からスタンバイの昇格までの区間です。Tech Deep Dive の「60 秒程度」は、クライアントから見た I/O の停止の長さです。測っている区間が違うので、2 つの数値は直接比べられません。したがって、この 2 つの数値だけでは、2 つの記述が食い違っているとも、一致しているとも言えません。

NFS の停止の長さは、このノートでは測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### SMB のクライアントの見え方

Tech Deep Dive（414 ページ）の記述は次のとおりです。

- I/O が中断され、クライアントにエラーが返ります。接続がいったん切れます。
- エクスプローラーなどで再度アクセスすると、CIFS のセッションが回復します。
- 検出から切り替わりまでは 15 秒程度で、テストの条件や障害の内容でも変わると書かれています。

Tech Deep Dive の 15 秒程度は検出から切り替わりまでの値で、AWS の「60 秒未満」は検出からスタンバイの昇格までの値です。測っている区間も条件も違うので、並べて比べません。

AWS の文書は NFS と SMB の両方を「透過的」と書きます。Tech Deep Dive の SMB の記述（エラーが返る）とは食い違って見えます。どちらが現行の挙動として正しいかは、この文書では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

別の構成の測定が、別のノートにあります。[FSLogix のコンテナーを CA の共有に置いた測定](fslogix-containers-on-continuously-available-shares.md)です。

| 項目 | 内容 |
|---|---|
| 環境 | ap-northeast-1、FSx for ONTAP 第 1 世代 Multi-AZ、ONTAP 9.19.1P4D3、SMB 3.1.1 |
| 操作 | スループットキャパシティを 512 から 256 MBps に変更した（2026-12-13、1 回）。この変更に応じて Amazon FSx がファイルサーバーを入れ替え、フェイルオーバーが起きた |
| 測り方 | FSLogix のプロファイルのコンテナーに 1 秒ごとに I/O を発行して記録した |
| CA の共有 | I/O が返らなかった最長の時間は 4.1 秒、I/O のエラーは 0 件 |
| CA のない共有 | I/O が返らなかった最長の時間は 6.1 秒、I/O のエラーは 2 件 |

この 1 回の測定では、CA のない共有でエラーが出ました。Tech Deep Dive の記述（SMB にエラーが返る）と同じ向きです。測ったのは Multi-AZ の 1 構成で、NFS は測っていません。Single-AZ と、FSLogix 以外の使い方の SMB も、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### NFSv4 の lease と grace

NFSv4 では、サーバーとクライアントの両方が、ロックなどの状態を覚えています。サーバーは、付与したロックごとに有効期間（lease）を設けます。

サーバーの処理を別のノードが引き継ぐ（takeover）か、元のノードへ戻す（giveback）あいだは、猶予の期間（grace）の中で、クライアントがロックの再取得を試みます。grace の期間内に再取得できないロックは破棄され、クライアントは新しいロックを取り直します。

lease と grace の説明は、Tech Deep Dive（415 ページ）が NetApp の技術レポート TR-3580（Data ONTAP の NFSv4 の実装を解説したもの。[PDF](https://www.netapp.com/media/16398-tr-3580.pdf)）から引いたもので、ONTAP 一般の記述です。FSx for ONTAP 固有の記述ではありません。

NetApp の ONTAP のドキュメントの説明は次のとおりです。

- lease は、ONTAP が、付与したロックをその期間はクライアントから取り上げない、と保証する期間です。短くすると、サーバーの回復が速くなります。長くすると、多数のクライアントを扱うサーバーに向きます。lease を短くすると更新が頻繁になる、という説明もあります。
- grace は、サーバーの回復中にクライアントがロックの状態を取り戻そうとする期間です。

実機で値を読んだ環境は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）です。2026-12-27 に、6 つの SVM で、読み取りのコマンドだけを各 1 回実行しました。以降、この検証用ファイルシステムと書きます。

| 項目 | NetApp のドキュメントの既定 | この検証用ファイルシステム（9.19.1P4D3） | Tech Deep Dive が示した値（414 ページ） | 変え方 |
|---|---|---|---|---|
| lease（`-v4-lease-seconds`、秒） | 30。最小は 10、最大は `-v4-grace-seconds` の値より 1 小さい値 | 6 つの SVM のすべてで 30 | 15 | `vserver nfs modify -vserver <svm> -v4-lease-seconds <秒>` |
| grace（`-v4-grace-seconds`、秒） | 45。最小は lease より 1 大きい値、最大は 90 | 5 つの SVM が 60、1 つの SVM が 45 | 30 | `vserver nfs modify -vserver <svm> -v4-grace-seconds <秒>` |

上の表の「最小」「最大」は、NetApp のコマンドリファレンス `vserver nfs modify`（2026-12-27 に読みました）の記述です。同じ設定（lease）を説明する別のページ（`Configure NFSv4 file and record locking`）には、lease の最大を grace の期間とする書き方があり、コマンドリファレンスの「grace より 1 小さい値」とは 1 の差があります。このノートは、コマンドを定義するコマンドリファレンスの記述を採ります。

この検証用ファイルシステムでは、grace が SVM によって 60 と 45 の 2 通りでした。45 は NetApp のドキュメントの既定と同じです。60 の SVM がある理由（SVM の作成時期、FSx for ONTAP の設定、誰かの変更のどれか）は分かりません。したがって、このノートは「FSx for ONTAP の grace の既定は 60 秒」とは書きません。確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

Tech Deep Dive が示した値は、切り替え時間を縮める例で、推奨値ではありません。TR-3580 は、多くの場合に lease を変えることを勧めない、と書いています（Tech Deep Dive の 415 ページに引用）。

#### 2 種類の grace

NetApp の KB『How do the NFSv4 grace periods work』は、NFSv4 の grace を 2 つに分けています（2026-12-27 に読みました）。

1. LIF（SVM のネットワークインターフェース）が別のノードへ移るとき。NFSv4 クライアントは、SVM の `-v4-grace-seconds` で決まる期間、ロックを再取得できる
2. アグリゲート（ボリュームを置く SSD の領域）が別のノードへ移るとき。ノードのオプション `locking.grace_lease_seconds` で決まる期間、NLM（NFSv3 までのロック管理の仕組み）のロックの再取得が行われる

KB は、この影響が NFSv3 のアクセスにも及ぶこと、どちらの期間も NFSv4 クライアントは新しいロックを取れないことを書いています。別の KB『NFS clients take about 1 minute to recover writing during takeover when using NFSv4』は、takeover と giveback でアグリゲートが移るとロック再取得の猶予が始まり、これは NFS のすべてのバージョンに影響すると書き、ログの例（猶予の開始から終了まで約 45 秒）を示します。

上の表の lease と grace は、SVM のオプションで、1 つ目の種類（LIF が移るとき）の猶予に当たります。NetApp の KB は、アグリゲートが移るときの猶予をノードのオプション `locking.grace_lease_seconds` が決めると書いています。

この検証用ファイルシステムで、advanced 権限で `options -option-name locking.grace_lease_seconds` を実行すると（2026-12-27、1 回）、ONTAP は「`locking.grace_lease_seconds` is not supported: use the `vserver nfs modify -v4-grace-seconds` command.」と返しました。この応答から、猶予の設定は `-v4-grace-seconds` に統合されたと読めますが、応答以外の根拠は読んでいません。このオプションを変えられるかは、変更を試していないので、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

このため、`-v4-grace-seconds` を縮めると、アグリゲートが移るときの猶予も縮む可能性があります。縮めたときに I/O の停止が縮むかは、FSx for ONTAP では測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。本番の SVM では変えません。

#### 値を読んで、変えるときの手順

読むだけなら、次の手順で足ります。NetApp のコマンドリファレンス `vserver nfs modify` は、`-v4-lease-seconds` を advanced 権限のオプション、`-v4-grace-seconds` を権限の指定のないオプション（admin 権限）と書いています。この検証用ファイルシステムでは、admin 権限の `vserver nfs show -fields v4-grace-seconds` で grace を読めました。`v4-lease-seconds` は、admin 権限では「invalid argument」になり、advanced 権限で読めました（各 1 回）。したがって、grace だけを読むなら admin 権限で足り、lease を読むときだけ advanced 権限に上げます。

> **注意**: advanced 権限は、NetApp のサポートに指示されたときに使う権限です。lease を読むためにこの権限へ上げると、入力を誤ったときに ONTAP の設定を変えるおそれがあります。このノートが勧めるのは、lease と grace を読むコマンドだけです。値を変える手順は、検証用の SVM で、現在値を控えてから実行するものとして載せています。本番の SVM では変えません。読み終えたら `set -privilege admin` で権限を戻します。

```text
::> vserver nfs show -vserver <svm> -fields v4-grace-seconds
::> set -privilege advanced
::*> vserver nfs show -vserver <svm> -fields v4-lease-seconds,v4-grace-seconds
::*> set -privilege admin
```

変えるときは、先に上のコマンドで現在の値を控え、検証用の SVM で実行します。lease の最大は grace より 1 小さい値で、grace の最小は lease より 1 大きい値です。このため、両方を小さくするときは lease、grace の順に、両方を大きくするときは grace、lease の順に変えます。逆の順にすると、一方が範囲の外の値になり、ONTAP が受け付けないと考えられます（未確認。確かめる条件は[測っていないこと](#測っていないこと)の表）。

次の例は、両方を小さくする場合です。

```text
::> set -privilege advanced
::*> vserver nfs modify -vserver <svm> -v4-lease-seconds <秒>
::*> vserver nfs modify -vserver <svm> -v4-grace-seconds <秒>
::*> set -privilege admin
```

元へ戻すときは、控えた値を同じコマンドで設定し、最後に `set -privilege admin` で権限を戻します。元の値が今の値より大きいときは、grace、lease の順に実行します。変更の影響は次のとおりです。

- 設定した SVM に LIF が移るとき、ロックを再取得できる期間と、ロックが保証される期間が変わります
- この変更が、接続中の NFS クライアントに与える影響は、FSx for ONTAP では読んでいません。値は、同じコマンドで元へ戻せます
- lease を短くすると、クライアントとサーバーのあいだの更新が増えます。クライアントの数が多い SVM では、この負荷の増加を測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- lease を grace 以上にする、grace を 90 より大きくする、といった値は、NetApp のコマンドリファレンスが定める範囲の外です

---

### SMB を止めない共有

Tech Deep Dive（414 ページ）は、フェイルオーバーで接続が切れるとデータベースや仮想基盤が止まるので、SMB 3.0 の Continuously Available（CA。接続を切らずにフェイルオーバーを越えるための共有のプロパティ）を有効にして共有を作る、と書いています。同じページに、SMB の CA は Hyper-V や SQL Server で SMB 接続する場合に使える、という注記があります。

NetApp の KB『What are SMB Continuous Availability (CA) Shares』（2026-12-27 に読みました）と、NetApp のコマンドリファレンス `vserver cifs share create`（同日に読みました）から、CA の共有について読み取れることは次のとおりです。

- KB は、ONTAP が CA の共有をサポートする用途を、Hyper-V over SMB、SQL Server over SMB、Azure NetApp Files の FSLogix のプロファイルのコンテナーの 3 つに限っています。KB は、FSx for ONTAP の FSLogix には触れていません。
- 一般のファイル共有やホームディレクトリに付けると、メタデータの多い負荷で、通常のファイル操作の性能が落ちることがあります。
- `homedirectory`、`branchcache`、アクセスベースの列挙、属性キャッシュのプロパティは、CA の共有と併用しません。
- コマンドリファレンスは、`continuously-available` をワークグループの CIFS サーバー（Active Directory に参加していない SVM）では使えず、ONTAP のウイルススキャン（VSCAN）を使う場合は CA の共有では使えないと書いています。Active Directory に参加していない SVM、またはウイルススキャンを使う SVM では、この共有を作れても、フェイルオーバーを越える動作は期待できません。
- KB は、CA の共有が使う Witness プロトコル（クライアントにノードの停止を知らせる仕組み）に、TCP 40001 を開けておく必要があると書いています。FSx for ONTAP のセキュリティグループでこのポートが必要かは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

新しい共有を作るときの例です（`<ジャンクションパス>` は、ボリュームの名前ではなく、SVM の名前空間でボリュームをマウントした位置です）。`-share-properties` は、既定のプロパティの一覧の代わりに使うと考えられます（コマンドリファレンスは置き換えとは書いていないので、未確認です。確かめる条件は[測っていないこと](#測っていないこと)の表）。そのため、既定の初期プロパティの `browsable` と `changenotify`、既定で有効な `oplocks` と `show-previous-versions` を一覧に残して、`continuously-available` を足します。

```bash
vserver cifs share create -vserver <svm> -share-name <share> -path <ジャンクションパス> -share-properties oplocks,browsable,changenotify,show-previous-versions,continuously-available
```

既存の共有に足すときの例です。先に現在のプロパティを控え、足したあとで戻せるようにします。

```bash
vserver cifs share show -vserver <svm> -share-name <share> -fields share-properties
vserver cifs share properties add -vserver <svm> -share-name <share> -share-properties continuously-available
```

元へ戻すときは、次のコマンドでプロパティを外します。

```bash
vserver cifs share properties remove -vserver <svm> -share-name <share> -share-properties continuously-available
```

足したあとの影響は 2 つです。1 つ目は、一般のファイル共有に足すと、上の性能の低下が起きえることです。2 つ目は、足す前と外した後で、すでに接続しているクライアントの扱いがどうなるかを、このノートでは読んでいないことです。プロパティを外せば元に戻せるので、不可逆ではありません。

Tech Deep Dive が例に挙げる負荷は、データベースと仮想基盤です。FSLogix のコンテナーを CA の共有に置いた測定は、[別のノート](fslogix-containers-on-continuously-available-shares.md)にあります。これは測定の記録で、NetApp のサポート範囲を示す記述ではありません。データベースや仮想基盤の負荷での動作は、このノートでは測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 試験の方法

AWS の文書は、フェイルオーバーの試験の方法として、スループットキャパシティの変更を挙げています。変更すると、ファイルサーバーが順番に入れ替わります。優先ファイルサーバーを先に入れ替えてスタンバイへフェイルオーバーし、更新が済むとフェイルバックします。進捗は、コンソール、CLI、API で見られます。

この変更は、ファイルシステムの設定と料金を変えうる操作です。実行する前に、現在のスループットキャパシティを控えます。

```bash
aws fsx describe-file-systems --file-system-ids <file-system-id> --query 'FileSystems[].OntapConfiguration.ThroughputCapacity'
```

元へ戻すには、控えた値へのスループットキャパシティの変更をもう 1 回実行します。戻す操作もフェイルオーバーの条件の 1 つなので、フェイルオーバーがもう 1 回起きます。AWS の文書（Managing throughput capacity、2026-12-27 に全文を読みました）は、スループットキャパシティ、SSD 容量、プロビジョンド IOPS の更新を合わせて 24 時間に 4 回までと定めています。試験と復元で 2 回を使うので、同じファイルシステムで同じ日に他の更新を予定しているときは、先に回数を数えます。

ファイルサーバーの入れ替えとフェイルバックは、通常数分かかると書かれています。この間のクライアントの I/O への影響は、このノートでは測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。メンテナンス時間帯にかかると、変更が待たされることがあります。試験は、本番や他の検証と共用しない専用のファイルシステムで行います。このノートでは、試験をしていません。

---

### 測っていないこと

次の表は、このノートの作成では実行しなかった項目と、実行するための条件と手順です。理由の分類は、技術的に難しい、予算、時間、対象外の製品、範囲外のどれかです。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| NFS の停止の長さ、および lease と grace を短くした効果と副作用 | 予算 | 専用の FSx for ONTAP ファイルシステム 1 台（Multi-AZ か Single-AZ）、スループットキャパシティの変更の承認と費用、NFS クライアント 1 台 | クライアントでマウントして 1 秒ごとの読み書きを続け、`aws fsx update-file-system` でスループットキャパシティを変更して、停止の長さとエラーの有無を記録する。lease と grace を変えて繰り返す |
| SMB のエラーの有無と回復の時間（Single-AZ、FSLogix 以外の使い方） | 予算 | 専用の FSx for ONTAP ファイルシステム 1 台と、スループットキャパシティの変更の承認、SMB クライアント 1 台 | CA のない共有に 1 秒ごとの読み書きを続け、スループットキャパシティを変更して、エラーの有無と回復の時間を記録する |
| データベースや仮想基盤の負荷での CA の共有の動作 | 範囲外 | 対象の負荷（SQL Server か Hyper-V）を動かせる専用の環境と、SMB 3.0 に対応したクライアント | 共有を CA で作り、`vserver cifs share show -vserver <svm> -share-name <share>` でプロパティを確認してから、スループットキャパシティを変更して負荷の動作を記録する |
| `-v4-grace-seconds` を変えたとき、アグリゲートが移るときの猶予も変わるか（`locking.grace_lease_seconds` は「not supported」を返すので、ノードのオプションとしては変えられない）。lease と grace を逆の順で変えたときの ONTAP の応答 | 範囲外 | 検証用の SVM 1 つと、`vserver nfs modify` で値を変える承認（変更操作のため） | 現在値を控え、検証用の SVM で `vserver nfs modify -v4-grace-seconds` を変え、takeover のあと、NFS クライアントの I/O が再開するまでの時間を、変更前と比べる。lease と grace を逆の順で変えて、応答を読む。終わったら控えた値へ戻す |
| CA の共有を使うときに、FSx for ONTAP のセキュリティグループで Witness の TCP 40001 が必要か | 範囲外 | CA の共有を作れる専用の FSx for ONTAP ファイルシステム 1 台と SMB 3.0 のクライアント 1 台、セキュリティグループを変える承認 | TCP 40001 を許可しない状態で、CA の共有をクライアントにマウントし、フェイルオーバーを起こして、接続が保たれるかを読む |
| `vserver cifs share create -share-properties` に指定した一覧が、既定のプロパティの一覧を置き換えるか | 範囲外 | 検証用の SVM 1 つと、共有を作る承認（変更操作のため） | 検証用の共有を `-share-properties oplocks` だけで作り、`vserver cifs share show -fields share-properties` で `browsable` と `changenotify` が残るかを読む。終わったら共有を削除する |
| grace の値の違い（NetApp のドキュメントの既定 45 秒、この検証用ファイルシステムでは SVM によって 60 秒と 45 秒）の理由 | 範囲外 | SVM を新しく作って、作成直後の `v4-grace-seconds` を読めること（SVM の作成は変更操作で、承認が要る）。または、FSx for ONTAP の既定値を示す公開文書が見つかること（確認した範囲は、AWS の『Availability, durability, and deployment options』『Monitoring FSx for ONTAP EMS events』『Managing resources with NetApp applications』、NetApp のコマンドリファレンスと KB） | 新しい SVM で `vserver nfs show -vserver <svm> -fields v4-grace-seconds` を読み、45 か 60 かを記録する。60 の SVM と 45 の SVM の作成時期は、`vserver show -fields` などで比べる |

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| SMB を止めたくないので、どの共有にも `continuously-available` を付ける | NetApp の KB は、Hyper-V、SQL Server、FSLogix の用途に限ったサポートだと書き、一般の共有に付けると性能が落ちうると書く |
| `-v4-grace-seconds` を縮めれば、フェイルオーバーの I/O 停止が縮む | NetApp の KB は、アグリゲートが移るときの猶予をノードの `locking.grace_lease_seconds` が決めると書く。ONTAP 9.19.1P4D3 のこの検証用ファイルシステムでは、このオプションを読もうとすると、`-v4-grace-seconds` を使うよう ONTAP が案内した。`-v4-grace-seconds` を縮めたときに I/O の停止が縮むかは、測っていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| フェイルオーバーの条件、範囲、60 秒未満、透過的 | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html)（2026-12-27 に全文を確認） |
| NFS と SMB の見え方、lease と grace の値、CA の共有のコマンド（414 ページ）、TR-3580 の引用（415 ページ） | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive Rev 3.0](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（2023 年 3 月） |
| スループットキャパシティの変更の回数の上限と所要時間 | [AWS: Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html)（2026-12-27 に全文を確認） |
| lease と grace の技術レポート | [NetApp: 技術レポート TR-3580（Data ONTAP の NFSv4 の実装）](https://www.netapp.com/media/16398-tr-3580.pdf) |
| `-v4-lease-seconds` と `-v4-grace-seconds` の既定、最小、最大、権限 | [NetApp: vserver nfs modify](https://docs.netapp.com/us-en/ontap-cli/vserver-nfs-modify.html)（2026-12-27 に読みました） |
| grace の 2 種類（`-v4-grace-seconds` と `locking.grace_lease_seconds`） | [NetApp KB: How do the NFSv4 grace periods work](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/How_does_the_NFSv4_grace_periods_work)（2026-12-27 に読みました） |
| takeover のロック再取得の猶予が全 NFS バージョンに影響すること | [NetApp KB: NFS clients take about 1 minute to recover writing during takeover when using NFSv4](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/NFS_clients_take_about_1_minute_to_recover_writing_during_takeover_when_using_NFSv4)（2026-12-27 に読みました） |
| CA の共有の対象の用途と、一般の共有に付けたときの性能 | [NetApp KB: What are SMB Continuous Availability (CA) Shares](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares)（2026-12-27 に読みました） |

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 管理エンドポイントに fsxadmin で接続し、advanced 権限で lease と grace を読む | 利用中の環境の値 |
| 2 | 試験をするなら、専用のファイルシステムを用意する | 本番への影響がないこと |

```bash
ssh fsxadmin@<management-ip>
set -privilege advanced
vserver nfs show -vserver <svm> -fields v4-lease-seconds,v4-grace-seconds
set -privilege admin
```

### 期待結果

- この検証用ファイルシステム（9.19.1P4D3）の 6 つの SVM では、lease は 6 つとも 30 秒、grace は 5 つが 60 秒、1 つが 45 秒でした。NetApp のドキュメントの既定は、lease が 30 秒、grace が 45 秒です。
- 読んだ値が違うときは、この環境の設定と、ONTAP の版による既定値の違いのどちらかです。理由は公開文書から決まらないので、故障とは判断しません。

## Read next

- [FSLogix のコンテナーを継続的可用性（CA）の共有に置くと、30 秒の切断とファイルサーバーの切り替えで、プロファイルの I/O はエラーにならなかった](fslogix-containers-on-continuously-available-shares.md)
- [Domain — クライアントアクセス](../README.md)
- [Playbook 05 — 運用](../../../playbooks/05-operate/README.md)
