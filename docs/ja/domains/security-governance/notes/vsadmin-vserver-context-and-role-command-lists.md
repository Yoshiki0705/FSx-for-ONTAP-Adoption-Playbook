---
title: fsxadmin と vsadmin は接続先が別で、fsxadmin が使えるコマンドは security login role show で読める
lifecycle: [operate]
domains: [security-governance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html
ontap_version: 9.19.1P4D3
lang: ja
---

# fsxadmin と vsadmin は接続先が別で、fsxadmin が使えるコマンドは security login role show で読める

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の ONTAP CLI は、管理の単位が 2 つあり、接続先もユーザーも別です。ファイルシステムの単位のユーザーは `fsxadmin`、SVM（storage virtual machine。ボリュームとプロトコルの設定を持つ管理単位）の単位のユーザーは `vsadmin` です。`fsxadmin` が実行できるコマンドは、`security login role show` で一覧できます。

## このノートで学べること

- ファイルシステムの管理エンドポイントと SVM の管理エンドポイントが別のアドレスで、ユーザーも別であること
- `fsxadmin` が実行できるコマンドの一覧の取り方と、各行の読み方
- `fsxadmin` の CLI から SVM の文脈へ切り替える `vserver context` が、AWS の文書と NetApp のコマンドリファレンスのどちらに書かれているか
- NetApp の資料「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023 年 3 月。以下 Tech Deep Dive。[PDF](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)）の 282〜285 ページの記述と、現行の AWS の文書・実機の読み取り結果の差

## このノートが答えないこと

- `fsxadmin` のロックと復旧（[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md)で扱っています）
- `fsxadmin` のパスワードの変更や、ONTAP CLI での `vsadmin` のロック解除の手順。このノートは実行を勧めません
- 管理面を守る制御の全体像（[管理面の保護は 1 つの設定ではなく複数の制御の組み合わせで決まる](admin-plane-protection-depends-on-several-controls.md)で扱っています）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — セキュリティ・ガバナンス](../README.md)

---

### 結論

- 接続先は 2 つあります。ファイルシステムの管理エンドポイントには `fsxadmin`、SVM の管理エンドポイントには `vsadmin` で SSH 接続します。アドレスは別です
- `fsxadmin` が実行できるコマンドは、`security login role show -role fsxadmin -access !none` で一覧できます。AWS の文書の出力例は 378 行です
- `fsxadmin` で入った CLI から SVM の文脈へ入るコマンドは `vserver context` です。NetApp のコマンドリファレンスは、クラスター管理者が admin 権限で使い、そのセッションの間だけ、指定した SVM のユーザー（既定は `vsadmin`）の文脈になる、と書いています
- `fsxadmin` のロールの一覧には `vserver context` の行があり、アクセスの水準は all でした
- この検証用ファイルシステムの 1 つの SVM で 1 回試した範囲では、`fsxadmin` の admin 権限で `vserver context` を実行でき、パスワードを求められずにプロンプトが SVM のものに変わり、`exit` で戻りました。その SVM の `vsadmin` のパスワードを設定していたかは読んでいません。NetApp のコマンドリファレンスは、このコマンドにパスワードを渡す引数がないと書きます。したがって、`fsxadmin` を持つ人は `vsadmin` のパスワードなしで SVM の文脈に入れると考えて設計し、別の SVM と別の状態は未確認として扱います（確かめる条件は[測っていないこと](#測っていないこと)の表。観測は[SVM の文脈への切り替え](#svm-の文脈への切り替え)）
- Tech Deep Dive は、SVM の作成時に `vsadmin` のパスワードを指定しないと `vsadmin` がロックされた状態になる、と書いています。現行の AWS の文書は、パスワードを指定しないと `vsadmin` では管理できない、と書くだけで、ロックには触れていません。実機でも試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- `security login role show-ontapi` を引数なしで実行すると、全ロールのコマンドと ONTAPI（ONTAP の旧来の管理 API）の操作名の対応を読めます。この出力にアクセスの水準の列はありません。コマンドごとの水準は `security login role show` で読みます

> **Evidence**: `documented`。出典は AWS の文書（2026-12-27 に全文を読んだ）、NetApp のコマンドリファレンス（`vserver context`、`volume quota on`。2026-12-27 に読んだ）、Tech Deep Dive です。実機の読み取りの結果は、環境を明記したうえで該当の節に書いています。

**実機の環境**: 東京リージョンの検証用ファイルシステム（第 1 世代 Single-AZ、スループットキャパシティ 128 MBps、ONTAP 9.19.1P4D3。他の検証と共用）で、2026-12-27 に読み取りのコマンドだけを実行しました（各 1 回）。以降は「この検証用ファイルシステム」と呼びます。読み取りは `fsxadmin` で、advanced 権限に切り替えて実行し、終わりに `set -privilege admin` で admin 権限へ戻しました。`security login role show` は admin 権限でも実行できますが、記録は advanced 権限で取りました。両方の権限で出力は同じ 415 行（`-access !none`）でした。

---

### 2 つの管理エンドポイント

ONTAP CLI は、ファイルシステム（ONTAP のクラスターに相当）の単位と SVM の単位の 2 通りで使えます。接続は、ファイルシステムと同じ VPC の EC2 から行います。出典は AWS の文書「Managing FSx for ONTAP resources using NetApp applications」の「Using the NetApp ONTAP CLI」です。

| 管理の単位 | ユーザー | 接続先 | どこで見つけるか | パスワードの設定 |
|---|---|---|---|---|
| ファイルシステム | `fsxadmin` | ファイルシステムの管理エンドポイント（SSH） | コンソールのファイルシステムの Administration タブ。DNS 名と IP アドレスの両方がある | 作成時か、ファイルシステムの更新。クイック作成ではパスワードが未設定なので、ログインの前に設定が要る |
| SVM | `vsadmin` | SVM の管理エンドポイント（SSH） | コンソールの Storage virtual machines の詳細ページの Endpoints。DNS 名と IP アドレスの両方がある | 作成時か、SVM の更新（AWS の「Updating storage virtual machines (SVM)」の手順） |

- `fsxadmin` の管理の範囲は、ファイルシステム全体（すべての SVM とボリューム）です。ONTAP のクラスター管理者の役を担いますが、使える ONTAP CLI のコマンドは一部だけです
- ONTAP の REST API を `fsxadmin` で使うときは、AWS の文書が 2 つの方法を示しています。TLS の検証を無効にする方法と、AWS の認証局（リージョンごとの証明書バンドル）を信頼する方法です。TLS の検証を無効にすると、接続先が本物かを確かめられなくなります。検証用の環境以外では、認証局を信頼する方法を選びます
- NetApp のツールで作成・変更したリソースがコンソールや AWS CLI に反映されるまで、数分かかることがあります。Amazon FSx が定期的に ONTAP と同期するためです

---

### fsxadmin で実行できるコマンドの一覧

AWS の文書は、`fsxadmin` で使えるコマンドの一覧を次のコマンドで見る手順を示しています。AWS の文書の例のプロンプトは admin 権限のものなので、このコマンドに advanced 権限は要りません。

```text
security login role show -role fsxadmin -access !none
```

AWS の文書の出力例は 378 行（`378 entries were displayed.`）です。この行数は文書の出力例の値で、ONTAP の版によって変わりえます。出力の各行は、コマンド（またはコマンドのディレクトリ）と、`fsxadmin` のアクセスの水準の組です。

| 例の行（アクセスの水準） | `fsxadmin` が実行できる範囲 |
|---|---|
| `application`（all） | `application` 以下のコマンドを実行できる |
| `cluster date show`（readonly） | 表示だけ実行できる。変更はできない |
| `event catalog show`（readonly） | 表示だけ実行できる。変更はできない |
| `event config`（all） | `event config` 以下のコマンドを実行できる |
| `debug network tcpdump`（`-ipspace !Cluster` つき、all） | 引数に条件が付いた行。条件に合う引数だけ実行できる |

アクセスの水準は、all と readonly のほか、`-access !none` の指定で一覧から除かれる none があります。none の行は、`fsxadmin` が実行できないコマンドです。条件つきの行は、コマンドの後ろに引数の条件が付きます。同じコマンドで一覧を取る手順は[管理面の保護のノート](admin-plane-protection-depends-on-several-controls.md)にもあり、そのノートは、管理面を守る各制御の設定コマンドがこの一覧にあるかを照合するために使っています。

**実機の読み取り**（この検証用ファイルシステム、`fsxadmin`、各 1 回）:

- `security login role show -role fsxadmin` は `-access` の条件なしで実行でき、498 行を表示しました。水準別の行数は、all が 289、readonly が 126、none が 83 です
- `-access !none` に当たるのは、none を除いた 415 行（289 + 126）です。AWS の文書の例は 378 行で、37 行少ないです
- 条件の違い: AWS の例は admin 権限の画面で、ONTAP の版もファイルシステムの世代も書かれていません。この検証用ファイルシステムは ONTAP 9.19.1P4D3 で、記録は advanced 権限で取りました
- 権限は原因ではありません。admin 権限で同じコマンドを実行しても 415 行でした（2026-12-27、各 1 回）
- 残る原因の候補は、ONTAP の版の違いと、AWS の例を取ったファイルシステムの世代の違いです。どちらかは確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- 出力に `vserver context` の行があり、アクセスの水準は all でした

---

### SVM の文脈への切り替え

ファイルシステムの管理エンドポイントへ `fsxadmin` で入った CLI から、SVM 管理者の文脈へ切り替える方法が、Tech Deep Dive の 282 ページにあります。コマンドは次の 2 つです。

```text
ssh fsxadmin@<management-ip>
vserver context -username vsadmin -vserver <svm-name>
```

| 出典 | 書かれていること |
|---|---|
| NetApp のコマンドリファレンス `vserver context` | クラスター管理者が admin 権限で使う。指定した SVM とユーザー名（既定は `vsadmin`）の文脈でログインし、以降のコマンドはその SVM の文脈で実行される。文脈はその CLI（または Web UI）のセッションの間だけ有効で、`exit` で元の文脈へ戻る。パスワードを渡す引数はない |
| NetApp のコマンドリファレンス `volume quota on` | 使用例に、7G 互換のコマンド（旧来の短い形式のコマンド）として、`vserver context vs0` で SVM の文脈に入り、そのあと `quota on -w vol1` を実行する例がある |
| Tech Deep Dive（282 ページ） | 管理エンドポイントの IP は、ファイルシステム（`fsxadmin`）と SVM（`vsadmin`）で別。`fsxadmin` で入った CLI から SVM 管理者の文脈へ切り替えられる |
| AWS の文書 | `vserver context` の記載はない。SVM の管理は、SVM の管理エンドポイントへ `vsadmin` で SSH 接続する方法だけを書いている |

この検証用ファイルシステムでは、`fsxadmin` のロールの一覧に `vserver context`（all）の行がありました。ロールに行があることと、実行して SVM の文脈に入れることは、別の確認なので、実行も確かめました（admin 権限、各 1 回）。

1. `vserver context -vserver <svm> -username vsadmin` を実行すると、`Info: Use 'exit' command to return.` と表示され、プロンプトが `<svm>::>` に変わりました。パスワードは求められませんでした
2. その文脈で `volume show -fields size` を実行すると、その SVM のボリュームだけが表示されました
3. `exit` を実行すると、クラスターのプロンプトに戻りました

文脈の切り替えは、そのセッションの間だけ有効で、SVM の設定は変えません（NetApp のコマンドリファレンス）。この観測は、1 つの SVM での 1 回です。`vsadmin` のパスワードを設定していない SVM でも同じように入れるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この 1 回の観測と、NetApp のコマンドリファレンスの記述（`vserver context` はクラスター管理者が使い、引数は `-vserver` と `-username` だけ）から、次のように考えます。

- 観測したこと: 1 つの SVM で、パスワードを求められずに文脈へ入れました
- リファレンスの記述: パスワードを渡す引数がありません。したがって、`vsadmin` のパスワードの設定の有無に関わらず入れる設計と読めますが、パスワードのない SVM では試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- 設計への影響: `vsadmin` のパスワードを分けて管理しても、`fsxadmin` の持ち主から SVM を隔てる制御になると期待しません。SVM 単位の管理者を `fsxadmin` から分離したい場合の制御は、`fsxadmin` の資格情報の管理と、その接続の記録に置きます
- 注意: 文脈の中で実行したコマンドは `vsadmin` の権限で動き、設定を変えうるので、この手順は文脈の中で `volume show` などの読み取りのコマンドだけを打つ前提です

---

### vsadmin のパスワードとロック

AWS の文書は、SVM の作成時に `vsadmin` のパスワードを指定しなかった場合を、次のように書いています（Creating storage virtual machines と Updating storage virtual machines、2026-12-27 に読んだ）。

- 作成時に「パスワードを指定しない」（既定）を選ぶと、`fsxadmin` では ONTAP CLI と REST API で管理できるが、`vsadmin` では管理できない
- `vsadmin` のパスワードは、いつでも設定できる。AWS が提供する経路は、コンソールの Update administrator password と、`aws fsx update-storage-virtual-machine --svm-admin-password` の 2 つ

ロックされた状態になるかと、ロックの解除については、この 2 ページに記載がありません。パスワードの設定が必要なときは、まず AWS のこの経路を使います。ONTAP CLI で変更した設定は、コンソールと AWS CLI に反映されるまで数分かかることがあります（AWS の文書の記述。[2 つの管理エンドポイント](#2-つの管理エンドポイント)の節にも書いています）。

Tech Deep Dive（283 ページ）は、次のように書いています。

- SVM の作成時に管理者のパスワードを指定しないと、`vsadmin` にはロックがかかっている
- `fsxadmin` の権限でパスワードを設定し、ロックを解除すると、あとからログインできる

| コマンド | 内容 | 確認の状況 |
|---|---|---|
| `security login password -vserver <svm> -username vsadmin` | `vsadmin` のパスワードを設定する | Tech Deep Dive の記述で、実行していません。このノートは実行を勧めません。AWS の経路があるためです |
| `security login unlock -vserver <svm> -username vsadmin` | `vsadmin` のロックを解除する | Tech Deep Dive の記述で、実行していません。このノートは実行を勧めません。AWS の文書に記載がないためです |
| `security login show -vserver <svm>` | アカウントごとの Acct Locked を読む | この検証用ファイルシステムで実行（読み取りのみ） |

この検証用ファイルシステムの SVM 1 つで `security login show` を実行すると、`vsadmin` は http、ontapi、ssh の 3 つのアプリケーションで Acct Locked が no でした。この SVM の `vsadmin` はロックされていません。この SVM のパスワードをどう設定したかは読んでいないので、Tech Deep Dive の記述が現行の版でも成り立つかは、この結果からは決まりません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

`fsxadmin` のロックと復旧は、[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md)が扱っています。`vsadmin` が同じロックの挙動かは、そのノートの[未確認](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md#未確認)の節に、未確認の項目として、確かめる条件とともに書かれています。

---

### ロールごとのコマンドの一覧

Tech Deep Dive（285 ページ）は、一覧の取り方を 2 つ挙げています。

| コマンド | 読めるもの | 確認の状況 |
|---|---|---|
| `security login role show` | 各ロールで実行できるコマンドと、アクセスの水準 | この検証用ファイルシステムで、`fsxadmin` から実行（読み取りのみ） |
| `security login role show-ontapi` | ユーザーの権限に関係なく、すべての ONTAPI の操作名と、対応するコマンド | この検証用ファイルシステムで、`fsxadmin` から引数なしで実行した（読み取りのみ）。AWS の文書には記載がない |

`security login role show-ontapi` を、引数なしで `fsxadmin` から実行できました。表示は「ONTAPI の操作名」と「対応するコマンド」の 2 列で、1158 組でした（`1158 entries were displayed.`）。この出力にアクセスの水準の列はありません。

コマンドごとの水準は `security login role show -role fsxadmin` で読みます。例えば、`volume quota` は all、`statistics show-periodic` は readonly です。`fsxadmin` のロールの一覧には、`security login role show-ontapi` 自体が readonly で載っています。

AWS の文書は `show-ontapi` に触れていません。`vsadmin` で実行できるかは、このノートでは扱っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### Tech Deep Dive と現行の差

Tech Deep Dive は ONTAP 9.10 系の記述です。現行の記述は、AWS の文書または実機の読み取りで確かめたものだけを書きます。

| Tech Deep Dive の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| ONTAP 9.10.1 のコマンド 2,095 個のうち、FSx for ONTAP 9.10.0 で使えるのは 1,045 個 | 数え方が違うので、並べて比べません。Tech Deep Dive の 1,045 は、コマンドごとに Yes か No を付けた表の Yes の数です。AWS の文書の例の 378 行と、この検証用ファイルシステムの 415 行は、どちらも `security login role show -role fsxadmin -access !none` の出力の行数です（条件の違いは「実機の読み取り」の節に書きました） | Tech Deep Dive の 284 ページ、AWS の文書、実機の読み取り |
| SVM の作成時にパスワードを指定しないと `vsadmin` がロックされた状態になり、`security login unlock` で解除する | AWS の文書は、パスワードを指定しないと `vsadmin` で管理できないと書き、ロックには触れていない。この検証用ファイルシステムの SVM 1 つでは、`vsadmin` は Acct Locked が no | Tech Deep Dive の 283 ページ、AWS の文書、実機の読み取り |
| `fsxadmin` で入った CLI から `vserver context` で SVM の文脈へ切り替えられる | AWS の文書に記載がない。NetApp のコマンドリファレンスは、クラスター管理者が admin 権限で使うコマンドと書く。`fsxadmin` のロールの一覧には `vserver context`（all）の行がある。この検証用ファイルシステムでは、admin 権限で実行でき、SVM のプロンプトに変わって、`exit` で戻った | Tech Deep Dive の 282 ページ、NetApp のコマンドリファレンス、実機の読み取り |

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `vsadmin` のパスワードを設定していない SVM でも、`vserver context` で SVM の文脈に入れるか | 範囲外 | SVM の作成は変更操作なので、承認を得ていない。条件は、パスワードを指定せずに作った検証用 SVM 1 つ（次の行の項目と同じ SVM） | その SVM で `vserver context -vserver <svm> -username vsadmin` を実行し、プロンプトの変化を読み、`exit` で戻る。文脈の切り替えは設定を変えない |
| SVM の作成時にパスワードを指定しないと、`vsadmin` がロックされた状態になるか | 範囲外 | SVM の作成は変更操作なので、承認を得ていない。条件は、検証用 SVM を 1 つ作る承認。作成後の SVM 数が、AWS の Quotas の表にある SVM の上限（スループットキャパシティごとの値）に収まること | コンソールで「パスワードを指定しない」を選んで SVM を作り、`security login show -vserver <svm> -username vsadmin` の Acct Locked を読む。終わりに SVM を削除する |
| AWS の Update administrator password が、ロックされた `vsadmin` を使える状態にするか。ONTAP の `security login unlock` が必要か | 範囲外 | 上の項目で作った SVM を使う変更操作なので、承認を得ていない。条件は、上の項目の SVM で `vsadmin` が Acct Locked の状態であること | AWS の Update administrator password でパスワードを設定し、`vsadmin` で SSH 接続できるか、Acct Locked が no に変わるかを読む |
| 378 行と 415 行の差（37 行）の原因 | 技術的に難しい | 権限は原因でないと確認済み（admin 権限でも 415 行）。AWS が出力例を取得した ONTAP の版と世代を公開していない。条件は、AWS が版を公開するか、別の世代・別の ONTAP の版のファイルシステムで同じコマンドの行数を得られること | 別の世代か別の ONTAP の版のファイルシステムで、`security login role show -role fsxadmin -access !none` を実行して行数を数え、415 行と比べる |
| `vsadmin` で `security login role show-ontapi` を実行できるか | 範囲外 | NetApp のコマンドリファレンス（2026-12-27 に読んだ）は、このコマンドをクラスター管理者と SVM 管理者が admin 権限で使えると書く。`vsadmin` のロールが実際に許すかは、パスワードを設定済みの `vsadmin` を持つ SVM 1 つで確かめる（読み取りのみ） | SVM の管理エンドポイントへ `vsadmin` で SSH 接続し、`security login role show-ontapi` を実行する |

---

### 参照した一次情報

| 論点 | 出典（読んだ日はいずれも 2026-12-27） |
|---|---|
| 2 つの管理エンドポイント、`fsxadmin` で使えるコマンドの一覧、REST API の TLS、同期の遅延 | [Managing FSx for ONTAP resources using NetApp applications](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html)（AWS） |
| SVM の作成時にパスワードを指定しない場合 | [Creating storage virtual machines (SVM)](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/creating-svms.html)（AWS） |
| `vsadmin` のパスワードの設定の経路 | [Updating storage virtual machines (SVM)](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/updating-svms.html)（AWS） |
| `vserver context` の利用条件と引数 | [vserver context](https://docs.netapp.com/us-en/ontap-cli/vserver-context.html)（NetApp の ONTAP コマンドリファレンス） |
| `security login role show-ontapi` を使える利用者と権限の水準 | [security login role show-ontapi](https://docs.netapp.com/us-en/ontap-cli/security-login-role-show-ontapi.html)（NetApp の ONTAP コマンドリファレンス） |
| `vserver context` の使用例（7G 互換のコマンド） | [volume quota on](https://docs.netapp.com/us-en/ontap-cli/volume-quota-on.html)（NetApp の ONTAP コマンドリファレンス） |
| `fsxadmin` から SVM の文脈への切り替え（282 ページ）、`vsadmin` のロック（283 ページ）、コマンドの数（284 ページ）、ロールごとのコマンドの一覧（285 ページ） | [Amazon FSx for NetApp ONTAP Tech Deep Dive](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf)（NetApp、Rev 3.0、2023 年 3 月） |

---

### 関連ドキュメント

- [Domain — セキュリティ・ガバナンス](../README.md) — このモジュールのハブ
- [fsxadmin はロックされる。REST では原因が判別できず、復旧はパスワード再設定に限られる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md) — `fsxadmin` のロックと復旧
- [管理面の保護は 1 つの設定ではなく複数の制御の組み合わせで決まる](admin-plane-protection-depends-on-several-controls.md) — `fsxadmin` で設定できる制御の照合
- [権限設計 — 管理者の分離](what-the-platform-gives-and-what-stays-yours.md#権限設計--管理者の分離) — SVM 単位の作業に `vsadmin` を使う理由

## 自環境での確認手順

**この手順は読み取りだけです。** パスワードの変更、ロックの解除、SVM の作成はしません。`vserver context` で SVM の文脈に入ったあとは `vsadmin` の権限で動くので、読み取りのコマンド（`volume show -fields size`）だけを実行します。文脈の切り替え自体は、そのセッションの間だけ有効で、設定を変えません。権限の切り替えは要りません（AWS の文書の例のプロンプトは admin 権限です）。この検証用ファイルシステムでの読み取りは、advanced 権限で実行し、終わりに `set -privilege admin` で戻しました。

| # | 手順 | 読むもの |
|---|---|---|
| 1 | ファイルシステムの管理エンドポイントへ `fsxadmin` で SSH 接続し、`security login role show -role fsxadmin -access !none` を実行する | 行数と、各行のアクセスの水準（all、readonly、条件つき） |
| 2 | 手順 1 の出力に `vserver context` の行があるかを読む。続けて `vserver context -vserver <svm> -username vsadmin` を実行し、プロンプトが変わることと、`volume show -fields size` がその SVM のボリュームだけを返すことを読み、`exit` で戻る | `fsxadmin` のロールに `vserver context` があるか。SVM の文脈に入れるか（設定は変わらない） |
| 3 | `security login show -vserver <svm>` を実行する | `vsadmin` の http、ontapi、ssh ごとの Acct Locked |
| 4 | `security login role show-ontapi` を引数なしで実行する | ONTAPI の操作名と、対応するコマンドの組（アクセスの水準の列はない） |

### 期待結果

手順 1 の行数は、ファイルシステムの世代と ONTAP の版で変わります。AWS の文書の例は 378 行、この検証用ファイルシステム（ONTAP 9.19.1P4D3）は 415 行でした。手順 3 の Acct Locked は、パスワードを設定した SVM では no です。`401` や接続失敗は、パスワードの誤りかロックのどちらかなので、[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md)の切り分けに従ってください。手順 4 は、この検証用ファイルシステムでは 1158 組を表示しました。
