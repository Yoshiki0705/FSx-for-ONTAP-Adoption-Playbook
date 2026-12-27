---
title: ファイルシステムの管理と SVM の管理は別のエンドポイントとユーザーで、fsxadmin が実行できるコマンドは security login role show で一覧できる
lifecycle: [operate]
domains: [security-governance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html
ontap_version: 9.19.1P4D3
lang: ja
---

# ファイルシステムの管理と SVM の管理は別のエンドポイントとユーザーで、fsxadmin が実行できるコマンドは security login role show で一覧できる

Amazon FSx for NetApp ONTAP の ONTAP CLI は、ファイルシステムの単位（`fsxadmin`）と SVM の単位（`vsadmin`）で接続先もユーザーも別です。`fsxadmin` で実行できるコマンドは、`security login role show` で一覧できます。

## このノートで学べること

- ファイルシステムの管理エンドポイントと SVM の管理エンドポイントが別のアドレスで、ユーザーも別であること
- `fsxadmin` で実行できるコマンドの一覧の取り方と、行の読み方
- `fsxadmin` の CLI から SVM の文脈へ切り替える `vserver context` の位置づけ
- 2023 年の資料の記述と、現行の AWS の文書・実機の読み取り結果の差

## このノートが答えないこと

- `fsxadmin` のロックと復旧（[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md) で扱っています）
- パスワードの変更やロックの解除の手順。このノートは実行を勧めません
- 管理面を守る制御の全体像（[管理面の保護は 1 つの設定ではなく複数の制御の組み合わせで決まる](admin-plane-protection-depends-on-several-controls.md) で扱っています）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — セキュリティ・ガバナンス](../README.md)

---

### 結論

- 接続先は 2 つあります。ファイルシステムの管理エンドポイントには `fsxadmin`、SVM の管理エンドポイントには `vsadmin` で SSH 接続します。アドレスは別です
- `fsxadmin` で実行できるコマンドは、`security login role show -role fsxadmin -access !none` で一覧できます。AWS の文書の出力例は 378 件です
- `fsxadmin` で入った CLI から SVM の文脈へ入るコマンドは `vserver context` です。fsxadmin のロールの一覧には `vserver context` の行があり、アクセスの水準は all でした（2026-12-27、実機の読み取り）。実行そのものは試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- SVM の作成時に `vsadmin` のパスワードを指定しなかった場合にロックされた状態になるかは、2023 年の資料の記述です。現行の AWS の文書に記載はなく、実機でも試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- ロールごとのコマンドと API の一覧は、`security login role show-ontapi` で読めます。`fsxadmin` で実行できました

> **Evidence**: `documented`。出典は AWS の文書（2026-12-27 に全文を読んだ）、NetApp のコマンドリファレンス、2023 年時点の NetApp の資料です。実機の読み取りの結果は、環境を明記したうえで該当の節に書いています。

---

### 2 つの管理エンドポイント

ONTAP CLI は、ファイルシステム（ONTAP のクラスタに相当）の単位と SVM の単位の 2 通りで使えます。接続は、ファイルシステムと同じ VPC の EC2 から行います。出典は AWS の文書「Managing FSx for ONTAP resources using NetApp applications」の「Using the NetApp ONTAP CLI」です。

| 管理の単位 | ユーザー | 接続先 | どこで見つけるか | パスワードの設定 |
|---|---|---|---|---|
| ファイルシステム | `fsxadmin` | ファイルシステムの管理エンドポイント（SSH） | コンソールのファイルシステムの Administration タブ。DNS 名と IP アドレスの両方がある | 作成時か、ファイルシステムの更新。クイック作成ではパスワードが未設定なので、ログインの前に設定が要る |
| SVM | `vsadmin` | SVM の管理エンドポイント（SSH） | コンソールの Storage virtual machines の詳細ページの Endpoints。DNS 名と IP アドレスの両方がある | 作成時か、SVM の更新（AWS の「Updating storage virtual machines (SVM)」の手順） |

- `fsxadmin` の管理の範囲は、ファイルシステム全体（すべての SVM とボリューム）です。ONTAP のクラスタ管理者の役を担いますが、使える ONTAP CLI のコマンドは一部だけです
- ONTAP の REST API を `fsxadmin` で使うときは、TLS の検証を無効にするか、AWS の認証局（リージョンごとの証明書バンドル）を信頼します
- NetApp のツールで作成・変更したリソースがコンソールや AWS CLI に反映されるまで、数分かかることがあります。FSx for ONTAP が定期的に ONTAP と同期するためです

---

### fsxadmin で実行できるコマンドの一覧

AWS の文書は、`fsxadmin` で使えるコマンドの一覧を次のコマンドで見る手順を示しています。

```text
security login role show -role fsxadmin -access !none
```

AWS の文書の出力例は 378 件（`378 entries were displayed.`）です。この件数は文書の出力例の値で、現行のファイルシステムでは数が変わりえます。各行は、コマンドとアクセスの水準の組です。

| 例の行 | 読み方 |
|---|---|
| `application`（all） | `application` 以下を実行できる |
| `cluster date show`（readonly） | 表示だけ実行できる。変更は含まない |
| `event catalog show`（readonly） | 同上 |
| `event config`（all） | `event config` 以下を実行できる |
| `debug network tcpdump`（`-ipspace !Cluster` つき、all） | 引数の条件つきの行。条件に合う引数だけ実行できる |

アクセスの水準は、all と readonly のほか、`-access !none` で除いた none があります。条件つきの行は、コマンドの後ろに引数の条件が付きます。同じコマンドで一覧を取る手順は[管理面の保護のノート](admin-plane-protection-depends-on-several-controls.md)にもあり、そこでは制御ごとの設定コマンドが一覧にあるかの照合に使っています。

**実機の読み取り**（東京リージョン、第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステム、`fsxadmin`、advanced 権限、2026-12-27、各 1 回、読み取りのみ）:

- `security login role show -role fsxadmin` が実行でき、498 件を表示しました。AWS の文書の例は `-access !none` つきで 378 件です。条件が違うので、2 つの件数は比べません
- 出力に `vserver context` の行があり、アクセスの水準は all でした

---

### SVM の文脈への切り替え

ファイルシステムの管理エンドポイントへ `fsxadmin` で入った CLI から、SVM 管理者の文脈へ切り替える方法が 2023 年の資料にあります（出典 C の 282 ページ）。コマンドは次の 2 つです。

```text
ssh fsxadmin@<management-ip>
vserver context -username vsadmin -vserver <svm-name>
```

| 出典 | 書かれていること |
|---|---|
| ONTAP のコマンドリファレンス（`volume quota on` のページ） | 使用例に、`vserver context vs0` で SVM の文脈に入り、そのあと `quota on -w vol1` の形で短いコマンドを実行する例がある（7G 互換のコマンド）。`vserver context` の引数と権限は、このページでは説明されていない |
| 2023 年の資料（282 ページ） | 管理エンドポイントの IP はクラスタ（`fsxadmin`）と SVM（`vsadmin`）で別。`fsxadmin` で入った CLI から SVM 管理者の文脈へ切り替えられる |
| AWS の文書 | `vserver context` の記載なし。SVM の管理は、SVM の管理エンドポイントへ `vsadmin` で SSH 接続する方法だけを書いている |

実機の読み取りでは、`fsxadmin` のロールの一覧に `vserver context`（all）がありました（上の節と同じ環境）。ロールに行があることと、実行して SVM の文脈に入れることは別の確認です。実行は、SVM の文脈に入る操作なので試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### vsadmin のパスワードとロック

AWS の文書は、SVM の作成時に `vsadmin` のパスワードを設定していなければ、いつでも設定できると書きます。ロックの解除については書いていません。

2023 年の資料（283 ページ）は、次のように書いています。

- SVM の作成時に管理者のパスワードを指定しないと、`vsadmin` はロックされた状態になる
- `fsxadmin` の権限でパスワードを設定し、ロックを解除すると入れる

| コマンド | 内容 | 確認の状況 |
|---|---|---|
| `security login password -vserver <svm> -username vsadmin` | `vsadmin` のパスワードを設定する | 資料の記述。実行していない。実行を勧めない |
| `security login unlock -vserver <svm> -username vsadmin` | `vsadmin` のロックを解除する | 資料の記述。実行していない。実行を勧めない |
| `security login show -vserver <svm>` | アカウントごとの Acct Locked を読む | 実機で実行（読み取りのみ） |

実機の読み取り（上の節と同じ環境）では、検証用の SVM 1 つの `vsadmin` について、http、ontapi、ssh の 3 つのアプリケーションで Acct Locked が no でした。この SVM の `vsadmin` はロックされていません。この SVM のパスワードをどう設定したかは読んでいないので、資料の記述が現行の版でも成り立つかは、この結果からは決まりません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

`fsxadmin` のロックと復旧は、[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md)が扱っています。`vsadmin` が同じロックの挙動かは、そのノートでも未確認と書かれています（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### ロールごとのコマンドの一覧

2023 年の資料（285 ページ）は、一覧の取り方を 2 つ挙げています。

| コマンド | 読めるもの | 確認の状況 |
|---|---|---|
| `security login role show` | 各ロールで実行できるコマンド | 実機で実行（`fsxadmin`、読み取りのみ） |
| `security login role show-ontapi` | 権限に関係なく、すべてのコマンドと API の対応 | 実機で実行（`fsxadmin`、読み取りのみ）。AWS の文書に記載なし |

`show-ontapi` を `fsxadmin` で実行できました（引数に `readonly` を付けた形）。1158 件の ONTAPI とコマンドの対応が表示され、例として `statistics show-periodic` が readonly、`volume quota` と `volume snapshot policy` が all でした。AWS の文書は `show-ontapi` に触れていません。`vsadmin` で実行できるかは、このノートでは扱っていません。

---

### 資料と現行の差

2023 年の資料は ONTAP 9.10 系の記述です。現行の記述は、AWS の文書または実機の読み取りで確かめたものだけを書きます。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| ONTAP 9.10.1 の 2,095 のコマンドのうち、FSx for ONTAP 9.10.0 で使えるのは 1,045 | AWS の文書の出力例は 378 件（`-access !none` つき）。実機は 498 件（`-access` の条件なし、ONTAP 9.19.1P4D3）。数え方がロールの行数かコマンドのディレクトリかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表） | 資料 284 ページ、AWS の文書、実機の読み取り |
| SVM の作成時にパスワードを指定しないと `vsadmin` がロックされた状態になり、`security login unlock` で解除する | AWS の文書に記載がない。実機の検証用 SVM 1 つでは、`vsadmin` は Acct Locked が no | 資料 283 ページ、AWS の文書、実機の読み取り |
| `fsxadmin` で入った CLI から `vserver context` で SVM の文脈へ切り替えられる | AWS の文書に記載がない。ロールの一覧には `vserver context`（all）の行がある。実行は試していない | 資料 282 ページ、実機の読み取り |

---

### 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `fsxadmin` から `vserver context` を実行して SVM の文脈に入れるか | 実機の読み取りが要る（承認待ち） | `vsadmin` が使える状態の検証用 SVM 1 つと、SVM の文脈に入る操作の承認 | `vserver context -username vsadmin -vserver <svm-name>` を実行し、プロンプトと実行できるコマンドを読む |
| SVM の作成時にパスワードを指定しないと `vsadmin` がロックされた状態になるか | 変更操作が要る（承認待ち） | 検証用 SVM 1 つの作成の承認。SVM の上限 6 に近いので、他の利用者への影響の確認も要る | パスワードなしで SVM を作成し、`security login show -vserver <svm> -username vsadmin -fields is-locked` を読む |
| `security login unlock` の動作 | 変更操作が要る（承認待ち） | 上の項目で作った SVM で、ロックされた `vsadmin` がある状態と、変更操作の承認 | `security login password` と `security login unlock` を実行し、Acct Locked の読み直しで no になるかを見る |
| 資料の 1,045 件と、AWS の文書の 378 件・実機の 498 件の数え方の違い | 技術的に難しい | 資料の数え方（ロールの行数か、コマンドのディレクトリか）が公開されていない。現行の数を同じ数え方で揃える手段がない | `security login role show -role fsxadmin -access !none` の件数を数え、条件を変えた件数と並べる |
| admin 権限で `security login role show` を実行できるか | 実機の読み取りが要る | `fsxadmin` で SSH 接続できる検証用ファイルシステム 1 台（読み取りのみ。費用は追加で発生しない） | `set -privilege admin` の状態で `security login role show -role fsxadmin` を実行する |
| `vsadmin` で `security login role show-ontapi` を実行できるか | 実機の読み取りが要る | `vsadmin` が使える SVM 1 つ（読み取りのみ） | `vsadmin` で SSH 接続し、`security login role show-ontapi` を実行する |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| 2 つの管理エンドポイント、`fsxadmin` で使えるコマンドの一覧、REST API の TLS、同期の遅延（出典 A、2026-12-27 に全文を読んだ） | [Managing FSx for ONTAP resources using NetApp applications](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html) |
| `vserver context` の使用例（出典 B、2026-12-27 に読んだ） | [volume quota on](https://docs.netapp.com/us-en/ontap-cli/volume-quota-on.html) |
| `fsxadmin` から SVM の文脈への切り替え、`vsadmin` のロック、ロールごとのコマンドの一覧（出典 C、2023-03 の資料。資料の著者名は書かない） | [Amazon FSx for NetApp ONTAP Tech Deep Dive（Rev 3.0）](https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf) の 282〜285 ページ |

---

### 関連ドキュメント

- [Domain — セキュリティ・ガバナンス](../README.md) — このモジュールのハブ
- [fsxadmin はロックされる。REST では原因が判別できず、復旧はパスワード再設定に限られる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md) — `fsxadmin` のロックと復旧
- [管理面の保護は 1 つの設定ではなく複数の制御の組み合わせで決まる](admin-plane-protection-depends-on-several-controls.md) — `fsxadmin` で設定できる制御の照合
- [権限設計 — 管理者の分離](what-the-platform-gives-and-what-stays-yours.md#権限設計--管理者の分離) — SVM 単位の作業に `vsadmin` を使う理由

## 自環境での確認手順

**この手順は読み取りだけです。パスワードの変更、ロックの解除、SVM の作成はしません。** 実機の読み取りは advanced 権限で実行しました。

| # | 手順 | 読むもの |
|---|---|---|
| 1 | ファイルシステムの管理エンドポイントへ `fsxadmin` で SSH 接続し、`security login role show -role fsxadmin -access !none` を実行する | 件数と、各行のアクセスの水準（all、readonly、条件つき） |
| 2 | 手順 1 の出力に `vserver context` の行があるかを読む | `fsxadmin` のロールに `vserver context` があるか |
| 3 | `security login show -vserver <svm>` を実行する | `vsadmin` の http、ontapi、ssh ごとの Acct Locked |
| 4 | `security login role show-ontapi` を実行する | コマンドと API の対応、各行のアクセスの水準 |

### 期待結果

手順 1 は、AWS の文書の例（378 件）に近い件数を表示します。ファイルシステムの世代と ONTAP の版で数は変わります。手順 3 の Acct Locked は、パスワードを設定した SVM では no です。`401` や接続失敗は、パスワードの誤りかロックのどちらかなので、[fsxadmin はロックされる](../../../playbooks/05-operate/notes/admin-account-lockout-and-recovery.md)の切り分けに従ってください。
