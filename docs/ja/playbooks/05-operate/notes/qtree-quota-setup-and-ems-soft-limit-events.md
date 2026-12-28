---
title: qtree の Quota はポリシー、ルール、有効化の順に設定し、soft limit 超過の EMS メッセージは FSx for ONTAP のイベントカタログにある
lifecycle: [operate]
domains: [observability, cost]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/volume-quota-on.html
ontap_version: 9.19.1P4D3
lang: ja
---

# qtree の Quota はポリシー、ルール、有効化の順に設定し、soft limit 超過の EMS メッセージは FSx for ONTAP のイベントカタログにある

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、qtree（ボリュームの下に作る特殊なディレクトリ）やユーザーの単位に容量とファイル数を制限する Quota の設定手順と、制限の超過を EMS（Event Management System。ONTAP のイベント通知の仕組み）で知る方法を、NetApp と AWS の文書、NetApp の資料『Amazon FSx for NetApp ONTAP Tech Deep Dive』Rev 3.0（2023 年 3 月）の 174〜181 ページ（[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)。以下、Tech Deep Dive）、実機の読み取りから整理します。

## 結論

- 設定は、Quota のポリシーの作成、SVM への割り当て、ルールの作成、`volume quota on` による有効化、`volume quota report` による確認の順に進めます。
- ルールの変更を反映する方法は、変更の種類で分かれます。上限の変更と、デフォルトのルールがあるターゲットへのルールの追加と削除は、`volume quota resize` で反映できます。一度もルールがなかったターゲットへのルール追加と、デフォルトのルール自体の追加は、`volume quota off` のあと `volume quota on` で再初期化します（NetApp の文書、2026-12-27）。
- 制限は、重複排除や圧縮などのストレージ効率を勘定に入れない、実データのサイズに基づきます（NetApp の文書）。効率化で物理容量が減っても、Quota の使用量は減りません。
- 制限の超過の通知は、2 種類あります。hard limit（超えると書き込みが止まる上限）に達したときのイベントは `wafl.quota.*`、soft limit（超えても書き込みは続く上限）を超えたときのイベントは `quota.softlimit.*` です（NetApp の文書）。FSx for ONTAP のイベントカタログに、`quota.softlimit.exceeded` と `quota.softlimit.normal` があることは、この検証用ファイルシステム（環境は[設定の手順](#設定の手順)）のイベントカタログを読んで確かめました。`wafl.quota.*` は、カタログに `wafl.quota.qtree.exceeded` と `wafl.quota.qtree.correct`（どちらも NOTICE）の 2 件だけがありました（2026-12-27、1 回）。
- Tech Deep Dive（176 ページ）は、2022 年 8 月時点（ONTAP 9.10.1）では、FSx for ONTAP で Quota のしきい値超過を EMS のログで検知できないと書いています。現行のカタログにメッセージがあることは、通知が使えることの証拠ではありません。soft limit を超えたときに `event log show` へ出るか、通知の宛先まで届くかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## このノートが答えないこと

- Amazon FSx for Windows File Server の Quota との機能の比較。Tech Deep Dive の 174 ページに比較の記述がありますが、このノートは FSx for ONTAP だけを扱います
- 上限付近の書き込みの挙動、クライアントのエラーの文面（確かめる条件は[測っていないこと](#測っていないこと)の表）

## Quota で制限する単位

ONTAP の Quota のターゲットは、user、group、qtree の 3 つです（NetApp の文書「Learn about ONTAP quota targets and types」、2026-12-27 に全文を読みました）。

| ターゲット | 種類（type） | 適用先 | 注意 |
|---|---|---|---|
| ユーザー | user quota | 特定のボリューム、または qtree | ターゲットは UNIX のユーザー名か UID、Windows 2000 より前の形式のユーザー名、Windows の SID |
| グループ | group quota | 特定のボリューム、または qtree | ONTAP は Windows の ID に基づく group quota を適用しない |
| qtree | tree quota | 特定のボリューム | 他のボリュームの qtree には影響しない |
| 二重引用符（`""`） | デフォルト quota | type の値が指す種類（user、group、tree） | 現行の NetApp の文書は二重引用符で書く。Tech Deep Dive は `*` と書く |

Tech Deep Dive（174 ページ）は、ボリュームのトップディレクトリ（qtree と同列のディレクトリ）には制限をかけられないことがあると書き、Quota を使うなら NFS や SMB の export を qtree 単位で行うことを勧めています。

### 制限値の 3 種類

Quota の制限値は、次の 3 種類です（NetApp のコマンドリファレンス `volume quota policy rule create`、2026-12-27 に読みました）。

| 制限値 | パラメータ | 超えたとき |
|---|---|---|
| hard limit | `-disk-limit`、`-file-limit` | 追加の書き込みやファイル作成ができなくなる |
| threshold（しきい値） | `-threshold` | コンソールのメッセージ、EMS のイベント、SNMP トラップが出る。書き込みは止まらない |
| soft limit | `-soft-disk-limit`、`-soft-file-limit` | threshold と同じ通知（コンソールのメッセージ、EMS のイベント、SNMP トラップ）が出る。soft limit は、使用量が下回ったときにも通知される。threshold は、下回ったときには通知されない |

値の大小には制約があります。ディスク容量では、soft disk limit ≦ threshold ≦ disk limit です。ファイル数では、soft file limit ≦ file limit です。

## 設定の手順

実機の読み取りの環境は、東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）です。2026-12-27 に、fsxadmin で、読み取りのコマンドだけを各 1 回実行しました。以降、この検証用ファイルシステムと書きます。

この検証用ファイルシステムの SVM のうち、読んだ 1 つの SVM では、9 本のボリュームすべてで `volume quota show` の State が off でした。`volume quota policy show` のポリシーは `default`（最終変更 2026-06-30）だけでした。`fsxadmin` のロールの一覧では、`volume quota` のアクセスの水準が all（変更を含むすべての操作を実行できる）です。この検証用ファイルシステムでは Quota をまだ有効にしておらず、Quota のルールも作っていません（有効化とルールの作成は変更操作で、承認を得るまで実行しません）。

次の手順は、NetApp のコマンドリファレンス（`volume quota on`、`volume quota resize`、`volume quota policy rule create`、2026-12-27 に全文を読みました）と、Tech Deep Dive の 177〜181 ページに基づきます。コマンドは正式形で書きます。Tech Deep Dive にある `quota on` と `quota resize` は、Data ONTAP 7G（ONTAP 9 より前の版）由来の短い形のコマンド（7G 互換）です。`vserver context <svm>` で SVM の文脈に入ったあと、`quota on -w <vol>` と `quota resize <vol>` を実行しても、同じ処理になります。

1. Quota のポリシーを作ります。SVM には `default` ポリシーが既にあるので、そこへルールを足してもかまいません。その場合は、以降の `<policy>` を `default` に読み替え、手順 2 は要りません。

   ```shell
   volume quota policy create -vserver <svm> -policy-name <policy>
   ```

2. 作ったポリシーを SVM に割り当てます。

   ```shell
   vserver modify -vserver <svm> -quota-policy <policy>
   ```

   `vserver modify -quota-policy` は、SVM のすべてのボリュームに適用するポリシーを替えます。同じ SVM に Quota を有効にしているボリュームがあるときは、実行の前に次を読んで控えます。

   - `volume quota show -vserver <svm>` で各ボリュームの State を読む
   - `volume quota policy show -vserver <svm>` と `volume quota policy rule show -vserver <svm>` で、現在のポリシーとルールを読む

   空のポリシーを割り当てたあとで、Quota を有効にしている別のボリュームを `volume quota off` と `on` で再初期化すると、そのボリュームの制限が外れると読めます。NetApp の文書が、強制の対象を SVM に割り当てたポリシーのルールと書いているためで、実機では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。既存のルールを引き継ぐには、既存のポリシー（`default` など）にルールを足します。

3. ルールを作ります。次の 2 つは Tech Deep Dive の例をもとにした値で、推奨値ではありません。qtree のルールについて、Tech Deep Dive の例は threshold が 10MB で、soft disk limit の 100MB を下回ります。この値は、NetApp のコマンドリファレンスの制約（soft disk limit ≦ threshold）に反しますが、Tech Deep Dive の 178 ページと 180 ページには、この値のルールが作成されて表示されています。このノートは、制約に合う値の 150MB にしました。

   ```shell
   # ユーザーごとの制限（デフォルト quota）
   volume quota policy rule create -vserver <svm> -policy-name <policy> -volume <vol> -type user -target "" -disk-limit 300MB -soft-disk-limit 200MB -qtree ""

   # qtree ごとの制限
   volume quota policy rule create -vserver <svm> -policy-name <policy> -volume <vol> -type tree -target "<qtree>" -disk-limit 200MB -file-limit 20 -threshold 150MB -soft-disk-limit 100MB -soft-file-limit 5
   ```

   tree quota のルールには `-qtree` を指定しません（コマンドリファレンスは、tree 型には適用しないパラメータと書きます）。

4. Quota を有効にします。コマンドはジョブを作って戻ります。`-foreground true` を付けると、ジョブの完了まで戻りません。ジョブは、ファイルシステムのスキャナーが始まった時点で終わります。

   ボリュームの Quota の状態は、スキャナーが全体のスキャンを終えるまで `initializing` で、終えると `on` になります。スキャンはファイルシステム全体を走査するので、既存のデータが多いボリュームほど `initializing` が長引くと考えられます。この時間と負荷は、測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

   ```shell
   volume quota on -vserver <svm> -volume <vol>
   ```

5. 結果を、別のコマンドで確認します。処理はバックグラウンドで動くので、ジョブは `job show` と `job watch-progress` で追い、完了は `job history show` で Succeeded を見ます。ルールは `volume quota policy rule show -volume <vol>`、ターゲットごとの使用量と制限は `volume quota report -vserver <svm> -volume <vol>` で読みます。

6. ルールを変更または削除したあとは、条件に合う方法で反映します。デフォルトの tree quota（`-target ""`）が有効なボリュームで qtree のルールを削除するなら、`volume quota resize` で反映できます。デフォルトがないボリュームでは、`volume quota off` のあとに `volume quota on` で再初期化します。resize で反映しきれない変更があると、ONTAP は警告を出します。

   `volume quota policy rule delete` は、tree 型でも `-qtree` を求めるので、`""` を指定します。作成のとき（手順 3）は省略します。

   ```shell
   volume quota policy rule delete -vserver <svm> -policy-name <policy> -volume <vol> -type tree -target "<qtree>" -qtree ""
   volume quota resize -vserver <svm> -volume <vol>
   ```

`volume quota on` と `volume quota resize` は、クラスタ管理者と Vserver 管理者が admin 権限で使えます。Tech Deep Dive の例では、200MB の tree quota を設定した qtree に 181MB のファイルがある状態で、`dd` で 60MB を書くと `No space left on device` で止まる、と書かれています。クライアントに出るエラーの文面は、NFS のバージョンと OS で変わりえます。この動作は FSx for ONTAP では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

### 変更操作の現在値の確認と戻し方

上の手順のコマンドは、設定を変える操作です。実行する前に現在の状態を読み、実行したあとに戻せるようにします。

| 操作 | 実行前に現在値を読むコマンド | 元へ戻すコマンド | 影響 |
|---|---|---|---|
| ポリシーの作成と SVM への割り当て | `volume quota policy show -vserver <svm>`、`vserver show -vserver <svm> -fields quota-policy` | `vserver modify -vserver <svm> -quota-policy <元のポリシー>`。作ったポリシーは `volume quota policy delete` で削除 | ポリシーを割り当てても、ルールの反映には `quota on` か `resize` が要る（NetApp のコマンドリファレンス） |
| ルールの作成 | `volume quota policy rule show -vserver <svm> -volume <vol>` | `volume quota policy rule delete`（手順 6）と、反映のための resize か再初期化 | 反映の前は、ルールは制限として働かない |
| `volume quota on` | `volume quota show -vserver <svm> -volume <vol>` | `volume quota off -vserver <svm> -volume <vol>` | ボリュームの全スキャンが走り、スキャンが終わるまで State が `initializing` で、制限は働かない。不可逆ではない |
| `volume quota off` のあとに `on`（再初期化） | 同上 | 同上 | off の間は制限が働かない。on のあとは、全スキャンが終わるまで制限が働かない |
| `volume quota resize` | 同上 | 変更前の値のルールへ戻して、もう一度 resize | 全スキャンはしない（Tech Deep Dive の記述） |

手順 3 の 1 つ目の例（`-target ""` のデフォルトの user quota）は、`volume quota on` のあと、そのボリュームを使うすべてのユーザーに 300MB の hard limit を適用します。既存のデータが 300MB を超えるユーザーは、有効になったあと追加の書き込みが止まります。有効にする前に、クライアントの `du` などで、ユーザーごとの使用量を確かめます。

hard limit に達したターゲットには、追加の書き込みができません。使用量がすでに設定値以上のターゲットに hard limit を設定すると、有効になったあと、そのターゲットへの追加の書き込みが止まると読めます（hard limit の定義からの読み取りで、実機では確かめていません。確かめる条件は[測っていないこと](#測っていないこと)の表）。設定する前に、対象の qtree の使用量を、クライアントの `du` などで確かめます。

## 初期化とリサイズの違い

| 操作 | 処理 | 出典 |
|---|---|---|
| `volume quota on` | 有効化のジョブを作る。ジョブはファイルシステムのスキャナーが始まった時点で終わる。ボリュームの Quota の状態は、スキャナーが全体のスキャンを終えるまで `initializing`、終えると `on` | NetApp のコマンドリファレンス（2026-12-27） |
| `volume quota resize` | 有効になっている Quota の制限としきい値の大きさを変えるジョブを作る。Quota が有効であることが前提 | NetApp のコマンドリファレンス（2026-12-27） |
| `volume quota resize` が全スキャンをしないこと | ファイルシステムの全スキャンはしない。Quota 用のデータベースのスキャンは実行される | Tech Deep Dive の 179 ページ |
| 再初期化（`volume quota off` のあとに `on`） | 一度もルールがなかったターゲットへのルール追加、qtree のセキュリティスタイルの変更、複数ユーザーのターゲットのユーザーの増減、大きな変更で必要。ボリュームの全スキャンを行い、その間 Quota は有効にならない | NetApp の文書「Learn about ONTAP quota resizing and reinitialization」（2026-12-27） |
| resize で反映できる変更 | 既存ルールの上限の変更、デフォルトのルールがあるターゲットへのルールの追加と削除、複数ユーザーのルールの統合。再初期化より速い | 同上 |

ジョブの完了と、Quota の状態が `on` になる時点は別です。`volume quota on` が戻った直後は `initializing` のことがあるため、制限が働く状態になったかは `volume quota show` の State で読みます。

NetApp の文書の例は、デフォルトの tree quota がないボリュームです。そのボリュームで、新しい qtree に tree quota を追加する変更と、デフォルトのユーザー quota を追加する変更は、どちらも再初期化が要ります。デフォルトの tree quota があるボリュームで、新しい qtree に tree quota を追加する変更は、resize で反映できます。

Tech Deep Dive の「デフォルト Quota を設定しておくと、変更のときに resize で済む」は、デフォルトのルールがあるターゲットへのルールの追加と削除を resize で反映できることを指すと読みます。デフォルトの追加そのものは再初期化が要ります。Tech Deep Dive は、デフォルトのターゲットを `*`、現行の NetApp の文書は `""` と書くので、このノートの例は二重引用符にしています。FSx for ONTAP で resize が `initializing` に戻らないかは、読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 実データのサイズで制限されることの意味

NetApp の文書「Difference in space usage displayed by ONTAP quota reports and UNIX clients」（2026-12-27 に全文を読みました）は、Quota がユーザーが制御できる部分だけを数え、重複排除や圧縮などのストレージ効率を勘定に入れない、と書きます。ディレクトリ、ACL、スナップショットの領域も数えません。qtree に 200MB の制限を置いたなら、効率化が働くデータでも、200MB 分のデータを書いた時点が上限になります。

同じ文書は、`df` の見え方も書きます。Quota を有効にして使用量を追跡している qtree では、`df` の used は `volume quota report` の値に一致します。tree quota に hard limit があれば、`df` の total は hard limit、avail は hard limit との差になります。hard limit がないとき、または、ONTAP 9.9.1 以降でボリューム全体の空きが qtree の Quota の残りより小さいときは、total は、qtree の Quota の使用量とボリュームの空きから合成した値になります。

実機の `volume quota report` の使用量と、物理容量の使用量を比べた結果は、このノートにありません（確かめる条件は[測っていないこと](#測っていないこと)の表）。物理容量の側の数え方は、[容量は 3 か所で数えられる](../../../domains/block-storage/notes/capacity-is-counted-in-three-places.md)にまとめています。

## エクスプローラーの Used と Free の見え方

Tech Deep Dive（174 ページ）は、qtree に Quota をかけた SMB 共有をネットワークドライブにすると、エクスプローラーの Used と Free は Quota のサイズに基づいて表示されると書いています。例外として、次の 2 つがどちらも成り立つときは、Quota の空き容量が正しく表示されません。

1. FlexVol をシンプロビジョニング（使った分だけ容量を消費する設定）で作っている（Tech Deep Dive は、FabricPool で階層化する構成もこれに当たると書いています。FabricPool は、SSD から容量プールへデータを階層化する機能）
2. FlexVol を載せているアグリゲート（ボリュームを置く SSD の領域）の空き容量が、Quota のサイズより小さい

このとき、SMB 共有の空き容量として、アグリゲートの空き容量が表示されます。NFS の `df` の見え方は、上の NetApp の文書にあります。SMB のエクスプローラーの見え方は、Tech Deep Dive の記述だけで、FSx for ONTAP では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## EMS による通知

EMS は、ONTAP の中で起きた出来事をイベントとして記録し、通知する仕組みです。Quota の通知は、EMS と SNMP トラップの両方に送られます（NetApp の文書「ONTAP quota notifications」、2026-12-27 に全文を読みました）。

| 起きること | EMS のイベント |
|---|---|
| tree quota の hard limit に達した | `wafl.quota.qtree.exceeded` |
| ボリュームの user quota の hard limit に達した | `wafl.quota.user.exceeded`（Windows のユーザーは `.win` を付けた名前） |
| qtree の user quota の hard limit に達した | `wafl.quota.userQtree.exceeded`（Windows のユーザーは `.win` を付けた名前） |
| ボリュームの group quota の hard limit に達した | `wafl.quota.group.exceeded` |
| qtree の group quota の hard limit に達した | `wafl.quota.groupQtree.exceeded` |
| soft limit（threshold を含む）を超えた | `quota.softlimit.exceeded` |
| soft limit を下回った（threshold には、この通知がない） | `quota.softlimit.normal` |

hard quota の通知は、`volume quota modify` で止めたり、頻度を変えたりできます。soft quota の通知は設定できません。threshold は、超えたときだけ通知し、下回ったときは通知しません（soft limit は、超えたときと下回ったときの両方を通知します）。通知には、qtree の名前ではなく ID が入ります。`volume qtree show -id` で名前を引きます。

次の表の実機の行は、この検証用ファイルシステムで、fsxadmin、advanced 権限、読み取りのみ、各 1 回で得た結果です。

| 確認の内容 | 結果 | 出典（資料、AWS の文書、実機の読み取り） |
|---|---|---|
| Quota のしきい値超過を EMS で検知できるか（2022 年 8 月時点、ONTAP 9.10.1） | Tech Deep Dive は、FSx for ONTAP では EMS のログで検知できないので、ほかの手段で監視する必要があると書く | 資料の記述（Tech Deep Dive の 176 ページ） |
| soft quota の警告の例 | `quota.softlimit.exceeded`（Threshold exceeded for tree 1 on volume …）と `quota.softlimit.normal`（Soft block limit returned to normal for tree 1 on volume …）。soft limit を下回ったときも通知される（threshold は下回ったときに通知されない） | 資料の記述（Tech Deep Dive の 176 ページ） |
| FSx for ONTAP で使える EMS メッセージの範囲 | 一部だけ。一覧は `event catalog show`、ログは fsxadmin の `event log show`。既定では EMERGENCY、ALERT、ERROR の重大度だけが表示され、NOTICE と INFORMATIONAL は `-severity` を付けて見る | AWS の文書の記述（「Monitoring FSx for ONTAP EMS events」、2026-12-27 に全文を読みました） |
| 現行のイベントカタログ（`set -privilege advanced` のあと `event catalog show -message-name quota.*`） | 15 件が表示された。`quota.softlimit.exceeded` と `quota.softlimit.normal` が含まれ、重大度はどちらも NOTICE、SNMP トラップの種類は Built-in | 実機の読み取り（この検証用ファイルシステム） |
| soft limit を超えたときに `event log show` へ出るか、通知先に届くか | 確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表） | 実機では実施していない項目 |

15 件の内訳は次のとおりです。

| 重大度 | メッセージ |
|---|---|
| NOTICE（9 件） | `quota.softlimit.exceeded`、`quota.softlimit.normal`、`quota.resize.start`、`quota.resize.stop`、`quota.push.rules.start`、`quota.push.rules.complete`、`quota.scan.start`、`quota.scan.complete`、`quota.scan.cancel` |
| ERROR（4 件） | `quota.inconsistent`、`quota.reinit.required`、`quota.parse.error`、`quota.scan.abort` |
| INFORMATIONAL（2 件） | `quota.intr.boot.fschk`、`quota.upgrade` |

この 1 回の読み取りで分かるのは、`quota.*` のイベントがカタログにあることだけです。Tech Deep Dive は検知できないと書き、現行のカタログには soft limit のメッセージがあります。カタログにあることは、通知が使えることの証拠ではありません。

soft limit の 2 件と `wafl.quota.qtree.exceeded`、`wafl.quota.qtree.correct` の重大度は NOTICE です。`event log show` は既定で EMERGENCY、ALERT、ERROR だけを表示するため（NetApp のコマンドリファレンス `event log show` と AWS の文書、2026-12-27）、`-severity NOTICE` などを付けないと、この 4 件は表示されません。FSx for ONTAP がこのイベントを実際に記録するかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

hard limit に達したときのイベントは、`quota.*` ではなく `wafl.quota.*` です。上の `event catalog show -message-name quota.*` は `wafl.quota.*` に一致しないので、`event catalog show -message-name wafl.quota.*` を別に実行しました（この検証用ファイルシステム、2026-12-27、1 回）。

表示されたのは、tree quota の `wafl.quota.qtree.exceeded` と `wafl.quota.qtree.correct` の 2 件（どちらも NOTICE）だけでした。上の表の `wafl.quota.user.exceeded`、`wafl.quota.userQtree.exceeded`、`wafl.quota.group.exceeded`、`wafl.quota.groupQtree.exceeded` は、このカタログにありませんでした。

このため、user quota と group quota の hard limit を EMS の通知だけで監視する設計は、通知されることを確かめるまで採りません。通知されるかは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Syslog への転送は、`event notification destination create` と `event notification create` で設定します。AWS の文書によると、Syslog の宛先は IP アドレスで指定し（ホスト名は不可）、ファイルシステムが使うプライマリサブネットにある必要があります。優先サブネットの外へ直接は出ない実測は、[EMS 通知は優先サブネットの外へ直接は出ない](../../../domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)に記録しています。

## 測っていないこと

次の項目は、この文書の作成時には実行していません。各項目に、確かめるために揃える条件と手順を書きます。次の項目は、変更操作の承認が要るので、この作業の範囲外としました。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| Quota の有効化後の状態遷移（`initializing` から `on`）と、ルールの動作 | 範囲外 | 本番のデータを持たない検証用ボリューム 1 本へ、Quota のルールを作って `volume quota on` を実行する承認 | `volume quota policy rule create` でルールを作り、`volume quota on -vserver <svm> -volume <vol> -foreground true` を実行して、`volume quota show` の State と `volume quota report` を読む |
| FSx for ONTAP で、デフォルト Quota を置いたあとの resize が `initializing` に戻らないこと | 範囲外 | 上の行の条件に加え、デフォルト Quota を有効にした状態でルールを足す承認 | デフォルト Quota を置いて有効にし、ルールを足して `volume quota resize` を実行し、State が `initializing` に戻らないかを `volume quota show` で見る |
| 容量超過の書き込みが止まること、クライアントのエラーの文面 | 範囲外 | 上の行の条件に加え、検証用ボリュームで容量を超える書き込みを行う承認と、NFS クライアント 1 台 | qtree に 200MB の tree quota を設定し、181MB のファイルを置いたうえで、`dd if=/dev/zero of=<mount>/<qtree>/<file> bs=1M count=60` を実行して出力を読む |
| soft limit を超えたときの `event log show` への出力 | 範囲外 | 検証用ボリューム 1 本への Quota のルール作成、有効化、soft limit を超える書き込みの承認 | soft limit を超えたあとで `event log show -message-name quota.softlimit* -severity NOTICE` を実行し、`-severity` を付けない場合との差も読む |
| `vserver modify -quota-policy` で空のポリシーを割り当てたあと、Quota を有効にしている別のボリュームを再初期化すると制限が外れること | 範囲外 | 検証用 SVM 内の検証用ボリューム 2 本と、ポリシーの割り当てと Quota の有効化の承認 | 1 本目で Quota を有効にし、空のポリシーを割り当てて、`volume quota off` と `on` のあとに `volume quota report` を読む。終わったら元のポリシーへ割り当て直す |
| user quota と group quota の hard limit のイベントが、FSx for ONTAP のカタログにない理由と、通知されるか | 範囲外 | 検証用ボリューム 1 本への Quota のルール作成、有効化、user quota の hard limit を超える書き込みの承認 | `event catalog show -message-name wafl.quota.user*` を再実行して件数を読み、hard limit を超える書き込みのあとで `event log show -message-name wafl.quota.* -severity NOTICE` を読む |
| 通知が宛先まで届くか | 範囲外 | 上の行の条件に加え、Syslog の宛先 1 つ（IP アドレスで指定でき、ファイルシステムのプライマリサブネット内にあるもの）の用意 | `event notification destination create` と `event notification create` で `quota.softlimit.exceeded` を宛先へ結び、soft limit を超えたあとに受信側のログを読む |
| FSx for ONTAP の実機で、同一内容のファイルを書いたときの `volume quota report` と `volume show -fields used` の差 | 範囲外 | 重複排除や圧縮が働くデータを置ける検証用ボリューム 1 本と、Quota の有効化の承認 | 同一内容のファイルを書き、`volume quota report` の使用量と `volume show -fields used` の値を比べる |
| SMB（エクスプローラー）の Used と Free の見え方 | 範囲外 | Windows クライアント 1 台と、qtree に Quota を設定した SMB 共有、アグリゲートの空き容量より大きい Quota のサイズを設定する承認 | 共有をネットワークドライブにして、エクスプローラーの Used と Free を `volume quota report` の値と比べる |

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| Quota のターゲットと種類 | [NetApp: Learn about ONTAP quota targets and types](https://docs.netapp.com/us-en/ontap/volumes/quota-targets-types-concept.html)（2026-12-27 に全文を読みました） |
| 制限値の 3 種類と大小の制約、tree quota の `-qtree` | [NetApp: volume quota policy rule create](https://docs.netapp.com/us-en/ontap-cli/volume-quota-policy-rule-create.html)（2026-12-27 に読みました） |
| 有効化、resize | [NetApp: volume quota on](https://docs.netapp.com/us-en/ontap-cli/volume-quota-on.html)、[volume quota resize](https://docs.netapp.com/us-en/ontap-cli/volume-quota-resize.html)（2026-12-27 に読みました） |
| resize と再初期化の条件 | [NetApp: Learn about ONTAP quota resizing and reinitialization](https://docs.netapp.com/us-en/ontap/volumes/quota-resize-reinitialization.html)（2026-12-27 に読みました） |
| Quota の通知とイベント名 | [NetApp: ONTAP quota notifications](https://docs.netapp.com/us-en/ontap/volumes/quota-notifications-concept.html)（2026-12-27 に読みました） |
| Quota の勘定の対象と `df` の見え方 | [NetApp: Difference in space usage displayed by ONTAP quota reports and UNIX clients](https://docs.netapp.com/us-en/ontap/volumes/space-display-quota-report-unix-client-concept.html)（2026-12-27 に読みました） |
| `event log show` の既定の表示 | [NetApp: event log show](https://docs.netapp.com/us-en/ontap-cli/event-log-show.html)（2026-12-27 に読みました） |
| FSx for ONTAP の EMS イベント | [AWS: Monitoring FSx for ONTAP EMS events](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/ems-events.html)（2026-12-27 に全文を読みました） |
| 2023 年時点の記述（174〜181 ページ） | [NetApp: Amazon FSx for NetApp ONTAP Tech Deep Dive Rev 3.0](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（2023 年 3 月） |

## 関連ドキュメント

- [EMS 通知は優先サブネットの外へ直接は出ない](../../../domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)（Syslog、メール、Webhook の宛先の制約と、リレーを置く構成の実測）
- [容量は 3 か所で数えられる](../../../domains/block-storage/notes/capacity-is-counted-in-three-places.md)（物理容量の側の数え方）
- [Playbook 05 運用のモジュール README](../README.md)（このモジュールが扱う問いの一覧）
