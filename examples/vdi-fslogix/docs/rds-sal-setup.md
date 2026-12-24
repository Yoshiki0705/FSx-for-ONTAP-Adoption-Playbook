# RDS のユーザー単位ライセンス（RDS SAL）を AWS License Manager で用意する手順

Windows Server の EC2 を RD セッションホストにして、複数のユーザーが同時に接続する VDI を組むと、Remote Desktop Services（RDS）のライセンスが要ります。FSLogix のプロファイルコンテナーを使う資格の 1 つも、RDS のクライアントアクセスライセンス（CAL）またはサブスクライバーアクセスライセンス（SAL）です。この手順書は、そのライセンスを、手元に RDS CAL を持たずに、AWS Marketplace の「Win Remote Desktop Services SAL」と AWS License Manager で月単位に用意する手順を、コンソールの画面つきで示します。 <!-- allow:sales-vocabulary -->

**対象の読者**: Windows Server の EC2 で RDS や FSLogix を試したい、または本番で使いたいが、RDS CAL を持っていない、または持ち込みたくない人。

**この手順書で分かること**: 購読から、AD の登録、マネージドの RD ライセンスサーバー、ユーザーの購読、セッションホストの設定までの順序と所要時間、課金の始まりと終わり、削除の手順、つまずいた点。

**確かめた範囲**: 2026-12-12 に東京リージョンで、この検証の環境（AWS Managed Microsoft AD Standard、Windows Server 2025 のセッションホスト 2 台）に対して 1 回実行しました。セッションホストのライセンスのモードとライセンスサーバーの設定までを確かめています。2026-12-13 に、購読したユーザー 1 人（val-u003）が別の EC2 から `mstsc` で rdsh01 にログオンし、ライセンスのエラーなしでデスクトップまで進み、FSLogix のプロファイルが読み込まれることを 1 回確かめました（手順は[構築の手順](getting-started.md)の 4.1）。ライセンスのトークンが発行された記録は、まだ確かめていません。

## 1. 全体の流れ

License Manager は、RDS SAL 用にマネージドの RD ライセンスサーバーを 2 台作ります。セッションホストは、そのライセンスサーバーを Per User のモードで使います。セッションホストを、ライセンスを含む特別な AMI から起動し直す必要はありません。通常の Windows Server の EC2 で使えます（AWS のブログ「How to configure Microsoft Remote Desktop Services using user-based subscription licenses with AWS License Manager」）。

| 順 | 操作 | 場所 | 所要時間（2026-12-12、1 回） | 作られるもの |
|---|---|---|---|---|
| 1 | License Manager の権限の付与（初回だけ） | License Manager コンソール | 数秒 | サービスリンクロール `AWSServiceRoleForAWSLicenseManagerRole` |
| 2 | ユーザーベースのサブスクリプション用のロールの作成（初回だけ） | License Manager コンソール | 数秒 | サービスリンクロール `AWSServiceRoleForAWSLicenseManagerUserSubscriptionsService` |
| 3 | Marketplace で RDS SAL の製品（手順の冒頭に書いた名前）を購読 | AWS Marketplace | 購読は即時、処理中の表示は数分 | Marketplace の契約。この時点では料金はかからない |
| 4 | AD の登録 | License Manager コンソール | 数分（登録から約 3 分後の確認で完了していた。正確な時間は測っていない） | ネットワークインターフェイス（VPC のデフォルトのセキュリティグループ付き） |
| 5 | ライセンスサーバー用の資格情報のシークレットの作成 | `scripts/rds-license-secret.sh` | 数秒 | シークレット `license-manager-user-<prefix>-admin` |
| 6 | RD ライセンスサーバーの設定 | License Manager コンソール | 約 14 分 | ライセンスサーバー 2 台、ネットワークインターフェイス、セキュリティグループ、Route 53 のレコード |
| 7 | ユーザーの購読 | License Manager コンソール | 約 1 分 | ユーザーごとの購読。**ここから課金が始まる** |
| 8 | セッションホストの設定 | `scripts/post-deploy.sh 70`（2 回） | 役割の追加と再起動で約 5 分 | RD セッションホストの役割、ライセンスのポリシー |

## 2. 前提条件

| 項目 | 内容 | この検証での状態 |
|---|---|---|
| Active Directory | AWS Managed Microsoft AD または自己管理の AD。セッションホストはドメインに参加している | AWS Managed Microsoft AD（Standard）、セッションホスト 2 台は参加済み |
| ドメインコントローラーのセキュリティグループ | VPC の CIDR（License Manager が作るネットワークインターフェイスのサブネット）から、AD 関連のポート（TCP 9389 を含む）を受け付ける | AWS Managed AD が作るセキュリティグループが、VPC の CIDR から TCP 1024〜65535 ほかを受け付けていた |
| VPC のデフォルトのセキュリティグループ | 送信が許可されている（AD の登録で作るネットワークインターフェイスに付く） | 既定のまま（送信は全許可） |
| ライセンスサーバー用のユーザー | AWS Managed AD では、Admin のグループのユーザー、またはドメインへの参加を委任されたユーザー（re:Post「How do I set up Remote Desktop Services licensing for multiple concurrent RDP users」） | `Admin` |
| 料金の承認 | 1 ユーザーあたり月 10.00 USD、日割りなし（Marketplace の製品ページ、2026-12-12）。消費税 10%（購読の画面の見積もり） | 4 ユーザーで月 40.00 USD と税 |

## 3. 手順

### 3.1 License Manager の初回の設定

License Manager の「はじめに」の画面で、ユーザーベースのサブスクリプションの「はじめに」を選ぶと、2 つの確認が続けて出ます。どちらも、文書の前提条件にあるサービスリンクロールの作成です。

1. 「IAM アクセス許可（1 回限りのセットアップ）」で「AWS License Manager に必要なアクセス許可を付与します」にチェックを入れ、「アクセス許可の付与」を選ぶ。

2. 「製品とパイプライン」の画面で、「ユーザーベースのサブスクリプションのためにサービスにリンクされたロールを作成」の同意にチェックを入れ、「作成」を選ぶ。

作られたロールは `aws iam list-roles --path-prefix /aws-service-role/` で確かめられます。

### 3.2 Marketplace での購読

「製品とパイプライン」の一覧の「Microsoft Remote Desktop Services (RDS)」の行の「AWS Marketplace でサブスクライブ」は、この検証では押しても購読の画面が開きませんでした（ブラウザのコンソールに、コンテンツセキュリティポリシーによる読み込みの拒否が出た）。その場合は、製品ページ <https://aws.amazon.com/marketplace/pp/prodview-buamtl3v3xaes> を直接開きます。

1. 製品ページで料金（「Per user / Per month」が 10.00 USD）を確かめ、「購入オプションを表示」を選ぶ。

2. 製品名を冠した「サブスクライブ」の画面で、オファー、利用規約（EULA と AWS カスタマーアグリーメント）、連絡先の情報を確かめ、「サブスクライブ」を選ぶ。

3. 「購入済み」と表示され、処理中の案内が出る。数分後に、License Manager の RDS の製品の画面で「Marketplace サブスクリプションのステータス」が「サブスクライブ済み」になる。

この時点では、ユーザーを購読させていないので、料金はかかりません。

### 3.3 AD の登録

1. RDS の製品の画面で「Active Directory を登録」を選ぶ。
2. 「AWS マネージド Active Directory」を選び、一覧から検証用のディレクトリを選んで「登録」を選ぶ。同じアカウントにほかのディレクトリがある場合は、ドメイン名で選ぶ。

3. `aws license-manager-user-subscriptions list-identity-providers` で `REGISTERED` になったことを確かめる（この検証では、登録から約 3 分後の確認で完了していた）。

### 3.4 RD ライセンスサーバーの設定

1. 資格情報のシークレットを作る。名前は `license-manager-user-` で始め、キーは `username` と `password` にする（License Manager の文書「Administrative credentials secret」）。この検証では `scripts/rds-license-secret.sh` が、ディレクトリの Admin のパスワードを、表示せずに写して作る。

   ```bash
   scripts/rds-license-secret.sh
   ```

2. RDS の製品の画面で「開始方法」を開き、「Microsoft RDS ライセンスサーバーを設定」を選ぶ。シークレットの一覧から手順 1 のシークレットを選び、「設定」を選ぶ。

3. 状態は `aws license-manager-user-subscriptions list-license-server-endpoints` で追える。この検証では、ネットワークインターフェイスの作成、ライセンスサーバーの作成、Route 53 のレコードの作成の順に進み、約 14 分で 2 台とも `PROVISIONED` と `HEALTHY` になった。製品の画面に、ライセンスサーバーのエンドポイントと IP アドレスが表示される。

### 3.5 ユーザーの購読

1. RDS の製品の画面で「ユーザーをサブスクライブ」を選ぶ。
2. ユーザー名を入力し、「ユーザーを追加」で行を足す（1 回で最大 20 人）。「次へ」を選ぶ。

3. 次の画面は、セッションホストのポリシーの案内（ライセンスサーバーのエンドポイントと Per User のモード）。この検証では手順 3.6 のスクリプトで設定する。「サブスクライブ」を選ぶ。

4. 約 1 分で、全員が `SUBSCRIBED` になる。

### 3.6 セッションホストの設定

```bash
scripts/post-deploy.sh 70   # 1 回目: RD セッションホストの役割を入れて、30 秒後に再起動
scripts/post-deploy.sh 70   # 2 回目（再起動の後）: ライセンスサーバーと Per User のモードを設定
```

2 回目の出力で、両方のセッションホストが `LicensingType=4 (4 = Per User)` と、License Manager のライセンスサーバーのエンドポイントを返せば完了です。スクリプトは、ローカルのポリシーの「使用する RD ライセンスサーバー」と「RD ライセンスモード」と同じ値を書きます。セッションホストが多い場合は、同じ 2 つの設定を GPO で配ります（License Manager の文書「Configure Active Directory GPO for more active remote user sessions」）。

## 4. 課金の始まりと終わり

| 事象 | 課金への影響 |
|---|---|
| Marketplace での購読 | 料金はかからない |
| ユーザーの購読 | その月の 1 ユーザー分（10.00 USD）がかかる。日割りはない |
| 購読していないユーザーが、ライセンスサーバーを使うセッションホストにログオンする | 自動で購読され、課金が始まる（License Manager の文書） |
| ユーザーの購読の解除 | 発行済みのライセンスのトークンが失効するまで、課金が続く |
| ユーザーを AD から削除してから購読を解除する | その月の終わりで課金が止まる（License Manager の文書の例） |

トークンの有効期間は、License Manager の文書が 60 日、AWS のブログが 90 日と書いており、食い違っています。どちらが現在の値かは確かめていません。検証を月をまたいで続けないなら、どちらでも、月内に AD ごと削除すれば当月分で止まります。

## 5. 削除の手順

`scripts/teardown.sh` が、ディレクトリのスタックを消す前に、次の順で実行します。

1. 購読しているユーザーの購読を解除する（`stop-product-subscription`）
2. RD ライセンスサーバーのエンドポイントを削除する（`delete-license-server-endpoint`）
3. ディレクトリの登録を解除する（`deregister-identity-provider`）
4. ディレクトリのスタックを削除する（ユーザーごと AD が消える）

2026-12-14 に実行しました。セッションホストにサインインしたユーザーは状態が `AUTO_SUBSCRIBED` になり、解除は非同期（`UNSUBSCRIBING` を経て `UNSUBSCRIBED`）です。全員が `UNSUBSCRIBED` になる前に登録を解除すると「まだ購読がある」で失敗するので、`teardown.sh` は待ってから解除します。ライセンスサーバーのエンドポイントは、この検証のディレクトリに属し、削除済みでないものだけを削除します（共有のアカウントで別の作業のものを消さないため）。次の 2 つは手作業です。

| 対象 | 方法 |
|---|---|
| Marketplace の購読 | AWS Marketplace のコンソールの「サブスクリプションの管理」で RDS SAL の製品の購読を解約する。購読が残っていても、ユーザーがいなければ料金はかからない |
| サービスリンクロール 2 つ | ほかに License Manager を使わないなら、IAM のコンソールで削除できる。同じアカウントで License Manager を使っている作業がないかを先に確かめる |

## 6. つまずいた点

| 起きたこと | 原因 | 対処 |
|---|---|---|
| License Manager の製品の一覧から、購読の画面が開かない | コンソールの購読の部品の読み込みが、コンテンツセキュリティポリシーで止められた（ブラウザのコンソールのエラー） | Marketplace の製品ページを直接開く |
| RDS SAL は、ライセンスを含む AMI（Office、Visual Studio）のインスタンスでしか使えないように読める | 文書の多くが、Office と Visual Studio のインスタンスを前提に書かれている | AWS のブログと re:Post は、通常の Windows Server の RD セッションホストを、マネージドのライセンスサーバーに向けて使う構成を示している。この検証もその形 |
| 文書のシークレットの例では、ユーザー名が `Administrator` | 自己管理の AD を前提にした例 | AWS Managed AD では `Admin`、またはドメインへの参加を委任されたユーザー |
| 画面の ARN の中のリージョンが `ap-northeast-0` と写った | 画面を伏せるためのスクリプトが、ARN の中の数字をすべて 0 にしていた | 4 桁以上の数字だけを置き換えるように直した（スクリーンショットを撮る前に読み直す） |

## 7. 関連資料

- AWS License Manager ユーザーガイド「Get started with user-based subscriptions in License Manager」「Use License Manager user-based subscriptions for supported software products」（前提条件と課金）
- AWS ブログ「How to configure Microsoft Remote Desktop Services using user-based subscription licenses with AWS License Manager」
- re:Post「How do I set up Remote Desktop Services licensing for multiple concurrent RDP users in an Amazon EC2 Windows instance?」
- [自分の AWS アカウントで検証環境を作る手順](getting-started.md)
