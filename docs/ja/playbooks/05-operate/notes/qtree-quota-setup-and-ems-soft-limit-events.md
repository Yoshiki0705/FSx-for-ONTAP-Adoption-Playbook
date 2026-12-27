---
title: qtree 単位の容量制限は Quota のルール作成、有効化、resize の順で設定し、FSx for ONTAP のイベントカタログには soft limit 超過の EMS メッセージがある
lifecycle: [operate]
domains: [observability, cost]
evidence: documented
source: https://docs.netapp.com/us-en/ontap-cli/volume-quota-on.html
ontap_version: 9.19.1P4D3
lang: ja
---

# qtree 単位の容量制限は Quota のルール作成、有効化、resize の順で設定し、FSx for ONTAP のイベントカタログには soft limit 超過の EMS メッセージがある

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）で、qtree やユーザーの単位に容量とファイル数を制限する Quota の設定手順と、しきい値の超過を EMS（Event Management System）で知る方法を、NetApp と AWS の文書、2023 年時点の NetApp の資料、実機の読み取りから整理します。

## 結論

- 設定は、Quota のポリシーの作成、SVM への割り当て、ルールの作成、`volume quota on` による有効化、`volume quota report` による確認の順に進めます。ルールを削除したあとにも resize が要ります（資料の記述）。
- ルールを足すと、影響範囲によってはボリュームの全スキャンを伴う初期化が要り、その間 Quota は無効になります。resize は全スキャンをしません。デフォルト Quota を置くと、以降の変更は resize で済むと資料は書いています。資料は 2023 年時点（ONTAP 9.10.1 など）の記述です。
- 制限は、重複排除や圧縮のあとのサイズではなく、実データのサイズに基づきます。効率化で物理容量が減っても Quota の使用量は減らない、という読み方になります。この読み方は出典の文からの読み取りで、実機では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。
- 2022 年 8 月時点（ONTAP 9.10.1）の資料は、FSx for ONTAP では Quota のしきい値超過を EMS のログで検知できないと書いています。2026-12-27 に読んだ ONTAP 9.19.1P4D3 のイベントカタログには、`quota.softlimit.exceeded` と `quota.softlimit.normal` があります。
- カタログにあることは、通知が使えることの証拠ではありません。しきい値を超えたときに `event log show` へ出るか、通知の宛先まで到達するかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## Quota で制限する単位

ONTAP の Quota のターゲットは、user、group、qtree の 3 つです（NetApp の文書「Learn about ONTAP quota targets and types」、2026-12-27 に全文を読みました）。

| ターゲット | 種類（type） | 適用先 | 注意 |
|---|---|---|---|
| ユーザー | user quota | 特定のボリューム、または qtree | ターゲットは UNIX のユーザー名か UID、Windows 2000 より前の形式のユーザー名、Windows の SID |
| グループ | group quota | 特定のボリューム、または qtree | ONTAP は Windows の ID に基づく group quota を適用しない |
| qtree | tree quota | 特定のボリューム | 他のボリュームの qtree には影響しない |
| 二重引用符（`""`） | デフォルト quota | type の値が指す種類（user、group、tree） | 現行の NetApp の文書は二重引用符で書く。2023 年の資料は `*` と書く |

資料（2023 年時点）は、ボリュームのトップディレクトリ（qtree と同列のディレクトリ）には制限をかけられないことがあると書き、Quota を使うなら NFS や SMB の export を qtree 単位で行うことを勧めています。資料はこれを、ディレクトリ単位の Quota を設定できる点として、FSx for Windows と対比しています。FSx for Windows の機能は、この文書では扱いません。

## 設定の手順

実機の読み取りの環境は、2026-12-27、東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、fsxadmin、advanced 権限、1 回です。検証用 SVM の 9 本のボリュームすべてで `volume quota show` の State が off、`volume quota policy show` のポリシーは `default`（最終変更 2026-06-30）だけでした。fsxadmin のロールでは `volume quota` が all です。この環境では Quota をまだ有効にしておらず、Quota のルールも作っていません（変更操作のため）。

次の手順は、NetApp のコマンドリファレンス（`volume quota on`、`volume quota resize`、2026-12-27 に全文を読みました）と、資料の 177〜181 ページに基づきます。コマンドは正式形で書きます。資料にある `quota on` や `quota resize` の短い名前は 7G 互換の形で、`vserver context <svm>` のあとに `quota on -w <vol>`、`quota resize <vol>` と実行しても同じ処理になります。

1. Quota のポリシーを作ります。SVM には `default` ポリシーが既にあるので、そこへルールを足してもかまいません。

   ```shell
   volume quota policy create -vserver <svm> -policy-name <policy>
   ```

2. 作ったポリシーを SVM に割り当てます。`default` にルールを足す場合は不要です。

   ```shell
   vserver modify -vserver <svm> -quota-policy <policy>
   ```

3. ルールを作ります。次の 2 つは、資料の例の値です。推奨値ではありません。

   ```shell
   # ユーザーごとの制限（デフォルト quota）
   volume quota policy rule create -vserver <svm> -policy-name default -volume <vol> -type user -target "" -disk-limit 300MB -soft-disk-limit 200MB -qtree ""

   # qtree ごとの制限
   volume quota policy rule create -policy-name default -volume <vol> -type tree -target "<qtree>" -qtree "" -vserver <svm> -disk-limit 200MB -file-limit 20 -threshold 10MB -soft-disk-limit 100MB -soft-file-limit 5
   ```

4. Quota を有効にします。コマンドはジョブを作って戻ります。`-foreground true` を付けると、ジョブの完了まで戻りません。

   ```shell
   volume quota on -vserver <svm> -volume <vol>
   ```

5. 結果を別のコマンドで確認します。処理はバックグラウンドで動くためです。ジョブは `job show` と `job watch-progress` で追い、完了は `job history show` で Succeeded を見ます。ルールは `volume quota policy rule show -volume <vol>`、ターゲットごとの使用量と制限は `volume quota report -vserver <svm> -volume <vol>` で読みます。

6. ルールを削除したあとも、resize で反映します。

   ```shell
   volume quota policy rule delete -vserver <svm> -policy-name <policy> -volume <vol> -type tree -target "<qtree>" -qtree ""
   volume quota resize -vserver <svm> -volume <vol>
   ```

`volume quota on` と `volume quota resize` は、クラスタ管理者と Vserver 管理者が admin 権限で使えます。Hard quota は、しきい値を超えたあとの書き込みを防ぎます。資料の例では、200MB の tree quota を設定した qtree に 181MB のファイルがある状態で、`dd` で 60MB を書くと `No space left on device` で止まります。この動作は FSx for ONTAP では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 初期化とリサイズの違い

| 操作 | 処理 | 出典 |
|---|---|---|
| `volume quota on` | 有効化のジョブを作る。ジョブはファイルシステムのスキャナーが始まった時点で終わる。ボリュームの Quota の状態は、スキャナーが全体のスキャンを終えるまで `initializing`、終えると `on` | 現行の NetApp のコマンドリファレンス |
| `volume quota resize` | 有効になっている Quota の制限としきい値の大きさを変えるジョブを作る。Quota が有効であることが前提 | 現行の NetApp のコマンドリファレンス |
| 初期化 | ルールの追加で、影響範囲によっては必要になる。ボリュームの全スキャンを行い、その間 Quota は無効 | 資料（2023 年時点） |
| resize | ルールの変更だけを反映し、ファイルシステムの全スキャンは行わない | 資料（2023 年時点） |

ジョブの完了と、Quota の状態が `on` になる時点は別です。`volume quota on` が戻った直後は `initializing` のことがあるため、制限が働く状態になったかは `volume quota show` の State で読みます。

資料は、デフォルト Quota を設定しておくと、変更時に resize で済み、初期化を避けられると書いています。資料はデフォルトのターゲットを `*` と書き、現行の NetApp の文書は二重引用符（`""`）と書いているため、この文書の例は二重引用符にしています。デフォルト Quota を置いたあとの変更が resize で済むことは、FSx for ONTAP と現行の ONTAP では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## 実データのサイズで制限されることの意味

資料（2023 年時点）は、Quota の制限が重複排除や圧縮のあとのサイズではなく、実データのサイズに基づくと書いています。この文から、重複排除や圧縮で物理容量が減っても、Quota の使用量は減らないと読めます。qtree に 200MB の制限を置いたなら、効率化が働くデータでも 200MB 分のデータを書いた時点が上限になる、という読み方です。

この読み方は、資料の 1 文からの読み取りです。実機の `volume quota report` の使用量と、物理容量の使用量を比べた結果はありません（確かめる条件は[測っていないこと](#測っていないこと)の表）。物理容量の側の数え方は、[容量は 3 か所で数えられる](../../../domains/block-storage/notes/capacity-is-counted-in-three-places.md)にまとめています。

## エクスプローラーの Used と Free の見え方

資料（2023 年時点）は、qtree に Quota をかけた SMB 共有をネットワークドライブにすると、エクスプローラーの Used と Free は Quota のサイズに基づいて表示されると書いています。例外として、FlexVol をシンプロビジョニングで作っていて（FabricPool と階層化の構成を含む）、aggregate の空き容量が Quota で設定したサイズより小さいときは、Quota の空きが正しく表示されず、aggregate の空き容量が SMB 共有の空き容量として表示されます。

これは資料の記述です。FSx for ONTAP では確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

## EMS による通知

次の表の実機の行は、2026-12-27、東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、fsxadmin、advanced 権限、各 1 回、読み取りのみで得た結果です。

| 確かめたこと | 結果 | 出典 |
|---|---|---|
| Quota のしきい値超過を EMS で検知できるか（2022 年 8 月時点、ONTAP 9.10.1） | 資料は、FSx for ONTAP では EMS のログで検知できないので、ほかの手段で監視する必要があると書く | 資料の 175〜176 ページ |
| soft quota の警告の例 | `quota.softlimit.exceeded`（Threshold exceeded for tree 1 on volume …）と `quota.softlimit.normal`（Soft block limit returned to normal for tree 1 on volume …）。しきい値を下回ったときも通知される。hard quota は、しきい値を超えると SNMP と EMS のログで通知し、以降の書き込みを防ぐ | 資料の 175〜176 ページ |
| FSx for ONTAP で使える EMS メッセージの範囲 | 一部だけ。一覧は `event catalog show`、ログは fsxadmin の `event log show`。既定では EMERGENCY、ALERT、ERROR の重大度だけが表示され、NOTICE と INFORMATIONAL は `-severity` を付けて見る | AWS の「Monitoring FSx for ONTAP EMS events」（2026-12-27 に全文を読みました） |
| 現行のイベントカタログ（`set -privilege advanced` のあと `event catalog show -message-name quota.*`） | 15 件が表示された。`quota.softlimit.exceeded` と `quota.softlimit.normal` が含まれ、重大度はどちらも NOTICE、SNMP トラップの種類は Built-in | 実機の読み取り |
| soft limit を超えたときに `event log show` へ出るか、通知先に到達するか | 確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表） | 実施していない項目 |

15 件の内訳は次のとおりです。

| 重大度 | メッセージ |
|---|---|
| NOTICE | `quota.softlimit.exceeded`、`quota.softlimit.normal`、`quota.resize.start`、`quota.resize.stop`、`quota.push.rules.start`、`quota.push.rules.complete` |
| ERROR | `quota.inconsistent`、`quota.reinit.required`、`quota.parse.error` |
| INFORMATIONAL | `quota.intr.boot.fschk`、`quota.upgrade` |
| 重大度は控えていない | `quota.scan.start`、`quota.scan.complete`、`quota.scan.abort`、`quota.scan.cancel` |

この 1 回の読み取りで分かるのは、イベントがカタログにあることだけです。

資料は検知できないとし、現行のカタログにはメッセージがあります。ただしカタログにあることは、通知が使えることの証拠ではありません。

soft limit の 2 件は重大度が NOTICE です。AWS の文書は既定の表示を EMERGENCY、ALERT、ERROR に限ると書くため、`-severity` を付けずに `event log show` を実行すると、この 2 件は表示されない可能性があります。これは文書の記述の組み合わせからの読み取りで、実機のログでは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

`quota.*` の 15 件に、hard limit を名指すメッセージ名はありません。ほかの接頭辞のメッセージは調べていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Syslog への転送は、`event notification destination create` と `event notification create` で設定します。AWS の文書によると、Syslog の宛先は IP アドレスで指定し（ホスト名は不可）、ファイルシステムが使うプライマリサブネットにある必要があります。優先サブネットの外へ直接は出ない実測は、[EMS 通知は優先サブネットの外へ直接は出ない](../../../domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)に記録しています。

## 測っていないこと

次の項目は、この文書の作成時には実行していません。各項目に、確かめるために揃える条件と手順を書きます。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| Quota の有効化後の状態遷移（`initializing` から `on`）と、ルールの動作 | 承認待ち（変更操作） | 本番のデータを持たない検証用ボリューム 1 本へ、Quota のルールを作って `volume quota on` を実行する承認 | `volume quota policy rule create` でルールを作り、`volume quota on -vserver <svm> -volume <vol> -foreground true` を実行して、`volume quota show` の State と `volume quota report` を読む |
| デフォルト Quota を置いたあとの変更が resize で済むこと、デフォルトのターゲットの綴り（`""` と `*`） | 承認待ち（変更操作） | 上の行の条件に加え、デフォルト Quota を有効にした状態でルールを足す承認 | デフォルト Quota を置いて有効にし、ルールを足して `volume quota resize` を実行し、State が `initializing` に戻らないかを `volume quota show` で見る |
| 容量超過の書き込みが `No space left on device` で止まること | 承認待ち（変更操作） | 上の行の条件に加え、検証用ボリュームで容量を超える書き込みを行う承認と、NFS クライアント 1 台 | qtree に 200MB の tree quota を設定し、181MB のファイルを置いたうえで、`dd if=/dev/zero of=<mount>/<qtree>/<file> bs=1M count=60` を実行して出力を読む |
| soft limit を超えたときの `event log show` への出力 | 承認待ち（変更操作） | 検証用ボリューム 1 本への Quota のルール作成、有効化、soft limit を超える書き込みの承認 | soft limit を超えたあとで `event log show -message-name quota.softlimit* -severity NOTICE` を実行し、`-severity` を付けない場合との差も読む |
| 通知が宛先まで到達するか | 承認待ち（変更操作） | 上の行の条件に加え、Syslog の宛先 1 つ（IP アドレスで指定でき、ファイルシステムのプライマリサブネット内にあるもの）の用意 | `event notification destination create` と `event notification create` で `quota.softlimit.exceeded` を宛先へ結び、soft limit を超えたあとに受信側のログを読む |
| 重複排除や圧縮のあとも Quota の使用量が減らないこと | 承認待ち（変更操作） | 重複排除や圧縮が働くデータを置ける検証用ボリューム 1 本と、Quota の有効化の承認 | 同一内容のファイルを書き、`volume quota report` の使用量と `volume show -fields used` の値を比べる |
| エクスプローラーの Used と Free の見え方 | 承認待ち（変更操作） | Windows クライアント 1 台と、qtree に Quota を設定した SMB 共有、aggregate の空き容量より大きい Quota のサイズを設定する承認 | 共有をネットワークドライブにして、エクスプローラーの Used と Free を `volume quota report` の値と比べる |
| `quota.*` 以外の接頭辞に、hard limit を名指すメッセージがあるか | 時間 | ONTAP の管理エンドポイントへ到達できる環境と、fsxadmin の認証情報（読み取りのみ） | `event catalog show -message-name *quota*` を実行して一覧を読む |
| FSx for Windows との Quota の機能の比較 | 範囲外 | この文書は FSx for ONTAP だけを扱うため、資料の FSx for Windows の記述は確かめる対象に含めない | 実施しない（範囲外のため） |

## 関連ドキュメント

- [EMS 通知は優先サブネットの外へ直接は出ない](../../../domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)（Syslog、メール、Webhook の宛先の制約と、リレーを置く構成の実測）
- [容量は 3 か所で数えられる](../../../domains/block-storage/notes/capacity-is-counted-in-three-places.md)（物理容量の側の数え方）
- [Playbook 05 運用のモジュール README](../README.md)（このモジュールが扱う問いの一覧）
