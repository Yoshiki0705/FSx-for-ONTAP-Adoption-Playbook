---
title: FSx for ONTAP の EMS 通知（メール・Syslog・Webhook）は、ファイルシステムの優先サブネットの外へ直接は出ない
lifecycle: [design, build, operate]
domains: [observability, data-protection]
evidence: verified
verified_on: 2026-12-29
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja
---

# FSx for ONTAP の EMS 通知を、別のサブネットやインターネット上のメールサーバーへ直接送れるか？

送れませんでした。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の EMS（Event Management System）が送るメール、Syslog、Webhook（REST API の通知先）は、ファイルシステムの優先サブネットにある宛先にだけ到達しました。別のサブネットやインターネット上の宛先へは、優先サブネットにリレーかプロキシを置き、そこから先は VPC の通常の経路で中継します。Multi-AZ でフェイルオーバーしている間は、到達先がスタンバイ側のサブネットに変わります。

## このノートで学べること

- EMS の通知が到達した範囲と到達しなかった範囲、その原因（クラスタ管理用の vserver に経路がなく、fsxadmin では追加できない）
- 優先サブネットに置くリレー・プロキシの構成と、そこから AWS Transit Gateway や AWS Direct Connect を経てインターネット上の受信先へつなぐ経路
- Multi-AZ のフェイルオーバー中、TLS、SMTP 認証、ホスト名指定、受信側の停止のそれぞれで起きたこと
- Multi-AZ で、ノードごとに到達した範囲と、フェイルオーバーのたびに切り替える設定
- 同じ構成を作り直すための CloudFormation テンプレートとスクリプト（[`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/)）

## このノートが答えないこと

- ARP/AI（Autonomous Ransomware Protection）の検知をどの EMS イベントで通知するか、検知をどう試すか。[ARP/AI の検知を通知する EMS イベントのノート](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md)にあります
- 第 2 世代と第 3 世代、ONTAP 9.19.1 以外の版での挙動
- AWS と NetApp の正式なサポート範囲（確認していません）
- 利用者のメール基盤（中継制限、迷惑メール判定）での受信

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 可観測性](../README.md)

---

### 結論

**EMS の通知は、ファイルシステムの優先サブネットの外へ直接は出ませんでした。** 別サブネットの宛先では TCP SYN が 1 つも観測されず、インターネット上の受信先にも到達しませんでした。外へ送るには、優先サブネットに SMTP リレーか HTTP プロキシを置きます。リレーやプロキシから先は、そのサブネットのルートテーブル（AWS Transit Gateway、NAT ゲートウェイ、AWS Direct Connect など）で中継します。Multi-AZ では、到達するのは管理 LIF のあるノードのサブネットだけなので、両方のサブネットに受け手を置き、メールサーバーとプロキシの設定をフェイルオーバーのたびに切り替えます。

> **区分**: `verified` — 検証日 2026-12-14（UTC）、`ap-northeast-1`、第 1 世代の `SINGLE_AZ_1` と `MULTI_AZ_1`、1024 GiB、ONTAP 9.19.1P4D3。検証専用の VPC を CloudFormation で作り、fsxadmin で ONTAP REST の CLI パススルー（`/api/private/cli/...`）を呼びました。各条件 1 回の観測で、試験後に VPC ごと削除しています。メールの完全一致フィルターと配信は、2026-12-04〜12-05 に同じ構成（ONTAP 9.19.1P4D1 と 9.19.1P4D3）で別に確認しています。Multi-AZ のノードごとの到達は、2026-12-29 に別に記録しました（[Multi-AZ でノードごとに到達した範囲](#multi-az-でノードごとに到達した範囲)）。

---

### 構成図

![EMS 通知の経路: 優先サブネットにある Amazon FSx for NetApp ONTAP が、同じサブネットの Amazon EC2（SMTP リレー / HTTP プロキシ）へ EMS 通知を SMTP / Syslog / HTTP で送り、リレーから AWS Transit Gateway と AWS Direct Connect を経てオンプレミスのインターネット出口へ、そこからインターネット上の SMTP サーバーや HTTPS の受信先へ中継する構成図](../../../../_assets/images/ems-notification-paths.svg)

図 1: EMS 通知が外へ出る経路（ダーク版: [ems-notification-paths-dark.svg](../../../../_assets/images/ems-notification-paths-dark.svg)）

図 1 の経路を表にすると次のとおりです。

| 区間 | 送信元 → 宛先 | プロトコル | 実機で確認したこと |
|---|---|---|---|
| 1 | FSx for ONTAP → 同じサブネットのリレー / プロキシ | SMTP（平文）、Syslog、HTTP | 到達。接続元は管理 LIF（`fsxadmin`）の IP |
| 2 | リレー / プロキシ → AWS Transit Gateway → AWS Direct Connect → オンプレミスの出口 | リレーの設定による | 検証では Transit Gateway と Direct Connect は使わず、NAT ゲートウェイでインターネットへ出しました。VPC の通常の経路なので、EMS の制約は受けません |
| 3 | 出口 → インターネット上の受信先 | SMTP（TLS 可）、HTTPS | TLS 必須の SMTP へはリレー経由で配信、HTTPS の受信先へはプロキシ経由で到達 |

![EMS 通知が到達しなかった経路: 優先サブネットの Amazon FSx for NetApp ONTAP から、別のサブネットの Amazon EC2 へは TCP SYN が観測されず、プロキシなしの AWS Lambda の関数 URL へも到達しなかったことを示す構成図](../../../../_assets/images/ems-notification-unreachable.svg)

図 2: 到達しなかった経路（ダーク版: [ems-notification-unreachable-dark.svg](../../../../_assets/images/ems-notification-unreachable-dark.svg)）

---

### 到達した範囲と到達しなかった範囲

| 宛先 | メール（SMTP） | Syslog（UDP 514） | Webhook（HTTP / HTTPS） |
|---|---|---|---|
| 優先サブネットの EC2 | 到達、配信 | 到達 | 到達 |
| 同じ VPC の別サブネットの EC2 | 到達しない。`mail_server` の設定が `Unable to validate mailserver ... Reason: Timeout was reached.` で失敗し、受信側の tcpdump で TCP 25 は 0 件 | 到達しない（0 件） | 到達しない（0 件） |
| インターネット上の受信先（NAT ゲートウェイ経由、プロキシなし） | 試していません。別サブネットに到達しない時点で、直接は到達しないと判断しました | 試していません | 到達しない。AWS Lambda の関数 URL のログが 0 件 |
| インターネット上の HTTPS の受信先（優先サブネットの Squid を `event config modify -proxy-url` に指定） | — | — | 到達。Squid のログに `CONNECT ...:443`、本文の `seq-num` と EMS の seq が一致 |

到達しなかった原因として、クラスタ管理用の vserver の経路表が空でした（`network route show` が 0 件。デフォルトルートはデータ SVM にだけあります）。`network route create` でクラスタ側に経路を足そうとすると、fsxadmin では `not authorized for that command`（HTTP 403）で拒否されました。AWS の [EMS イベントのモニタリング](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/ems-events.html) は、Syslog の宛先がファイルシステムのプライマリサブネットにある必要があると記載しています。メールと Webhook も同じ範囲に限られることを、実機で確かめました。

**`network ping -lif fsxadmin` が通っても、SMTP が到達する証拠にはなりません。** 同じ時間に別サブネットへ送った ping は到達し、SMTP の SYN は 0 件でした。疎通の確認には、`event config modify -mail-server <IP>:<ポート>` の検証（失敗すれば `Timeout was reached`）を使います。

---

### 条件ごとの挙動

| 条件 | 起きたこと | 設計への影響 |
|---|---|---|
| TLS | ONTAP は STARTTLS も暗黙 TLS も使いません。ポート 465 では `mail_server` の検証が `Timeout was reached` で失敗しました | TLS 必須の SMTP（Amazon SES など）へは、リレーを経由します。ONTAP からリレーまでは平文です |
| SMTP 認証 | TLS なしで AUTH PLAIN を受け付けるサーバーでだけ成功しました。STARTTLS の後にだけ認証できるサーバーでは、ONTAP が AUTH を送らず `554` で拒否されました。誤ったパスワードは `535` | インターネット上の送信サーバーに認証付きで送る場合も、リレーで受けて、リレーから TLS と認証を付けて送ります |
| ホスト名 | `mail_server` にホスト名を指定すると `Could not resolve hostname`。クラスタの DNS 設定と hosts テーブルの作成は fsxadmin で HTTP 403。データ SVM の DNS は EMS では使われませんでした。Amazon FSx の API にも DNS の項目はありません | SMTP サーバーとプロキシは IP アドレスで指定します。リレーの IP を固定します。Syslog の宛先では、公開 DNS で引ける VPC エンドポイントの DNS 名は受け付けられました（[EMS の経路とユースケースのノート](ems-event-routes-by-use-case.md)） |
| Multi-AZ のフェイルオーバー | 管理 LIF がスタンバイ側のノード（別の AZ）にあった約 12 分間、EMS は記録されましたが、優先サブネットのメールホストへは配信されず、フェイルバック後にも再送されませんでした。同じ間、スタンバイ側のサブネットの受け手には到達しました（2026-12-29）。Single-AZ のフェイルオーバー中は配信されました | 両方のサブネットに受け手を置きます（[Multi-AZ でノードごとに到達した範囲](#multi-az-でノードごとに到達した範囲)）。フェイルオーバー中の通知は EMS 以外（Amazon CloudWatch のメトリクスなど）でも見ます |
| 受信側の停止 | Postfix を止めている間に発生した通知は、通知履歴にも残らず、再開から 10 分待っても再送されませんでした。送信失敗を示す EMS イベントもありません | リレー・プロキシの可用性を設計します。通知の取りこぼしを前提に、ほかの監視手段を併用します |
| Webhook の受け口が HTTP 500 | 10 分間の観測で再送はありませんでした | 受け口側で失敗時の処理を持ちます |
| Syslog の TLS 宛先が応答しない | 応答しない `tcp-encrypted` の宛先がある間、ほかの Syslog 宛先への送信も止まりました（3 回観測。パケットは次の節）。メールの送信は続きました | TLS の Syslog 宛先は、応答しない状態を作らないよう監視します |
| `mail_server` の変更直後 | 受理直後のイベントが、変更前のサーバーへ送られました（1 回観測） | 変更後、15 秒ほど待ってから確認します |

SMTP の接続元は、Single-AZ では優先サブネット内の管理 LIF の IP、Multi-AZ では `EndpointIpAddressRange` にあるフローティング IP でした。リレーの受信許可は、この IP から選んだポートへの接続に絞ります。

---

---

### 応答しない TLS の Syslog 宛先がある間の UDP 送信

応答しない `tcp-encrypted` の宛先と UDP の宛先を同じ通知に紐づけたとき、UDP のパケットが ONTAP から出ない区間があることを、ONTAP 側と受信側の両方のパケットで確かめました。検証日 2026-12-17（UTC）、`ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、ONTAP 9.19.1P4D3 の 1 回の観測です。同じ現象は 2026-12-05 の 2 回でも、受信側の記録で見えています。

構成は、同じ受信側ホストに UDP 514（`udp-unencrypted`）と TCP 6514（`tcp-encrypted`）の宛先を作り、6514 は TCP 接続を受け付けても TLS の応答を返さない状態にしたものです。`arw.volume.state` を `event generate` で 3 件発生させました。

| 時刻（UTC） | 出来事 | パケットで見えたこと |
|---|---|---|
| 04:42:17 | 1 件目を発生 | UDP 1 件を送信。同時に 6514 へ TCP 接続し、ClientHello（1,615 バイト）を送信。受信側は TCP の ACK だけを返し、ServerHello を返さない |
| 04:42:37、04:43:37 | 2 件目と 3 件目を発生 | UDP のパケットは出ない |
| 04:42:17〜04:48:37 | 約 6 分間 | UDP のパケットは、ONTAP 側（`e0e`）にも受信側にも出ない。ClientHello の再送、接続の切断、リセットもない |
| 04:48:37 | 受信側が 6514 の接続を閉じた | その約 11 ミリ秒後に、2 件目の UDP を送信。同時に 6514 へ新しい接続を張り、ClientHello を再び送り、応答がないまま保持される |
| 04:49:39 | 2 本目の接続が閉じられた（受信側の試験スクリプトの終了） | その約 12 ミリ秒後に、UDP を 1 件送信（3 件目と見ているが、本文は読んでいない） |

ONTAP 側のキャプチャにも UDP がないので、止まっている場所はネットワークではなく ONTAP の送信側です。送信失敗を示す EMS イベントはなく（全 severity で確認）、通知履歴には UDP 宛先の 3 件が記録されました。履歴は送信を試みた記録で、実際に送信されたことの証拠ではありません。`event notification destination check` は、TLS の宛先に対して `Connectivity check failed` を返しました（応答しない状態で実行）。

この観測が示すのは、1 つの TLS 宛先が応答しない間、同じ ONTAP の UDP 宛先への送信も待たされることです。原因が直列の処理か、待ち時間の長さかは確認していません。第 2 世代と Multi-AZ、ほかの版は未確認です。手順は [`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) の `syslog-capture` フェーズにあります。

### Multi-AZ でノードごとに到達した範囲

Multi-AZ では、通知を送れたノードと、到達した先のサブネットが、フェイルオーバーの状態で決まりました。検証日 2026-12-29（UTC）、`ap-northeast-1`、第 1 世代 `MULTI_AZ_1`、1024 GiB です。ONTAP の版はこの日の作成分では記録していません。受け手を優先サブネット（ホスト A）とスタンバイ側のサブネット（ホスト C）に 1 台ずつ置き、スループットを 512 から 256 MBps へ変えてフェイルオーバーとフェイルバックを起こしました。約 1 分ごとに、`event notification destination check -node <ノード> -destination-name <宛先>` で、ノード別・宛先別の到達を記録しています（12:50〜13:46 の 33 回。1 回の記録に約 1〜2 分かかります）。

条件: 宛先は各ホストの HTTP（8080）と、インターネット上の AWS Lambda の関数 URL です。関数 URL へは、各ホストの Squid を `proxy_url` に指定して送りました。表の「-01」は優先サブネット側のノード、「-02」はスタンバイ側のノードです。

| 時間帯 | 管理 LIF のあるノード | 直接の到達（HTTP） | `mail_server` の検証 | プロキシ経由の関数 URL |
|---|---|---|---|---|
| フェイルオーバー前 | -01 | -01 → A だけ | A に成功、C は `Timeout was reached` | -01 から A のプロキシ経由だけ |
| フェイルオーバーの直後（12:54 の 1 回） | -02 | -02 → A と C の両方。-01 は HTTP 500 | `Node ... on ring "Management" is offline` で失敗 | `proxy_url` の変更も同じ理由で失敗 |
| フェイルオーバー中（約 12 分） | -02 | -02 → C だけ（-01 は停止中） | C に成功、A は失敗 | -02 から C のプロキシ経由だけ |
| フェイルバックの直後（13:06 の 1 回） | -01 | -01 → A と C の両方。-02 は HTTP 500 | `ring "Management" is offline` で失敗 | 変更が失敗 |
| フェイルバック後 | -01 | -01 → A だけ | A に成功、C は失敗 | -01 から A のプロキシ経由だけ |

関数 URL の受信記録は 31 件で、プロキシ経由の確認が成功した 31 回と一致しました。安定した時間帯で到達したのは、どれも 1 経路だけです。切り替えの直後の 1 回ずつは、管理 LIF の移った先のノードから両方のサブネットに到達しました。この理由は確認していません（確かめる条件: 切り替えの前後を数秒間隔で記録し、VPC のルートテーブルの更新時刻と突き合わせること）。

この記録から読み取れることは次のとおりです。

- **通知を送れたのは、管理 LIF のあるノードだけでした。** もう一方のノードからは、自分のサブネットの受け手にも TCP で到達しませんでした。そのノードが自分で記録したイベントを `event generate -node` で発生させると、UDP の Syslog だけが自分のサブネットの受け手に到達し、送信元は `EndpointIpAddressRange` の外の、VPC に経路のないアドレスでした（1 回観測）。TCP は応答が戻らないので成立しないと考えています（未確認。確かめる条件: 両方のノードと受け手でパケットを取り、SYN が出て応答が戻らないことを見ること）
- **管理 LIF のあるノードからも、到達したのは自分のサブネットだけでした（切り替えの直後を除く）。** 経路のある管理用のアドレスから送っても、もう一方のサブネットの受け手には到達しませんでした
- **`mail_server` の検証は、コマンドを実行したノードから行われたと考えています（未確認）。** 2 回目のフェイルバックのあと約 3 時間、`-node` を付けない `event generate` が、管理 LIF のない -02 で記録される状態が続きました。その間、`mail_server` の検証は A にも C にも失敗し、A へのメールも止まりました。次のフェイルオーバーとフェイルバックで解消し、再発はしていません（1 回観測。確かめる条件: 実行ノードがずれた状態で、検証の接続を ONTAP 側のパケットで見ること）

設計への影響は次のとおりです。

| 通知の種類 | 置き方 | フェイルオーバー時の操作 |
|---|---|---|
| Syslog と VPC 内の Webhook | 両方のサブネットに受け手を置き、宛先を 2 つ登録する | 不要（`proxy_url` を設定していない場合）。どちらか一方に到達する。切り替えの直後は両方に到達することがあるので、受け手の側で重複と欠落を扱う |
| メール | 両方のサブネットに SMTP リレーを置く | `mail_server` はクラスタ全体で 1 つなので、管理 LIF のあるノードのサブネットのリレーへ切り替える |
| インターネット上の Webhook | 両方のサブネットに HTTP プロキシを置く | `proxy_url` もクラスタ全体で 1 つなので、同じく切り替える。`proxy_url` は VPC 内の `http://` の宛先にも使われる |

切り替えの直後 1〜2 分は、設定の変更が `ring "Management" is offline` で失敗しました。成功するまで間隔を置いて繰り返します。切り替えのあとは、`event notification destination check -node` を両方のノードで実行し、管理 LIF のあるノードから到達することを確かめます。このコマンドは fsxadmin で実行できました。

Squid の既定の許可範囲（`localnet`）には、Multi-AZ の接続元（`EndpointIpAddressRange`、既定は 198.19.0.0/16 の範囲）が含まれません。プロキシ側で、この範囲からの接続を許可します。

---

### リレー・プロキシの置き方の選択肢

| 選択肢 | 向いている場面 | トレードオフ |
|---|---|---|
| 優先サブネットの EC2 に SMTP リレー（Postfix など） | メールで通知したい。宛先が TLS や認証を求める | リレーの EC2 の運用（パッチ、監視、可用性）が増えます。ONTAP からリレーまでは平文です |
| 優先サブネットの EC2 に HTTP プロキシ（Squid など）を置き、Webhook で送る | チャットツールやインシデント管理の受け口へ HTTPS で送りたい | プロキシの運用が増えます。本文は XML なので、受け口側で変換が要ることがあります。失敗時の再送はありません |
| 優先サブネットに Syslog の受信側を置き、そこから Amazon SNS や Amazon CloudWatch Logs へ転送する | AWS のサービスで通知や保管をまとめたい | 受信側と転送の仕組みを自分で持ちます。Syslog の宛先の制約は AWS のドキュメントに記載があります |

どれを選んでも、優先サブネットに常時動く受信側が 1 つ要ります。Multi-AZ では、スタンバイ側のサブネットにももう 1 つ要ります。

---

### 設定の手順

実機で実行したのは ONTAP REST の CLI パススルー（`/api/private/cli/...`、fsxadmin）です。対応する SSH の CLI は、NetApp の公開リファレンスに基づく記載例で、実機では実行していません。

| 順 | 目的 | 実行した REST | 対応する CLI（公開リファレンスに基づく例） |
|---|---|---|---|
| 1 | 変更前の値を記録 | `GET event/config` | `event config show` |
| 2 | SMTP サーバー（リレーの IP）と送信元を設定 | `PATCH event/config`（`mail_server`: `<IP>:<ポート>`、`mail_from`） | `event config modify -mail-server <IP>:<port> -mail-from <address>` |
| 3 | メールの宛先を作る | `POST event/notification/destination`（`name`、`email`） | `event notification destination create -name <dest> -email <address>` |
| 4 | フィルターを作り、ルールを足す | `POST event/filter`、`POST event/filter/rule/add` | `event filter create`、`event filter rule add -type include -message-name <event>` |
| 5 | 通知を紐づける | `POST event/notification`（`filter_name`、`destinations`） | `event notification create -filter-name <filter> -destinations <dest>` |
| 6 | Webhook でプロキシを使う場合 | `PATCH event/config`（`proxy_url`） | `event config modify -proxy-url http://<proxy-ip>:<port>` |

`event config` はクラスタ全体の設定で、`mail_server` を変えると全メール宛先に影響します。検証用のファイルシステムで、変更前の `mail_server=localhost` へ戻そうとしたところ `Timeout was reached` で失敗し、`-` で消去しました。既存の環境では、変更前の値を記録してから変更します。

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3（2 ノードとも同じ） |
| リージョン | `ap-northeast-1` |
| 構成 | 第 1 世代 `SINGLE_AZ_1` と `MULTI_AZ_1`、1024 GiB、128 MBps（フェイルオーバーを起こすため 256 MBps・512 MBps へ変更）。検証専用の VPC に、FS 用・メール用のサブネットとプライベートルートテーブル（NAT ゲートウェイ経由） |
| 受信側 | Postfix（25、587、認証用の 2 ポート）、HTTP 受信サーバー、Squid、AWS Lambda の関数 URL |
| 検証日 | 2026-12-14（UTC）。Multi-AZ のノードごとの到達は 2026-12-29（UTC、ONTAP の版は未記録、受け手は両方のサブネットに 1 台ずつ） |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を
> 保証するものではありません。各条件 1 回の観測です。

---

### 読者の環境での確認手順

[`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) の CloudFormation テンプレートとスクリプトで、同じ構成を作って確かめられます。既存の環境で確かめる場合は次のとおりです。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws fsx describe-file-systems --file-system-ids <fs-id> --query "FileSystems[0].[SubnetIds,OntapConfiguration.PreferredSubnetId]"` | 受信側を置くべき優先サブネット |
| 2 | 受信側を別サブネットに置き、`event config modify -mail-server <IP>:25` | `Timeout was reached` で失敗するか |
| 3 | 受信側を優先サブネットに移し、同じ設定 | 成功し、受信側に `EHLO` が記録されるか |
| 4 | `event generate -message-name callhome.arw.activity.seen -values ...` で通知を 1 件発生させる | 受信側で、件名のノード名と本文の Sequence# が EMS の seq と一致するか |
| 5 | Multi-AZ では `event notification destination check -node <各ノード> -destination-name <宛先>` | 管理 LIF のあるノードから、そのサブネットの受け手に到達するか |

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| VPC のルートテーブルで外へ出られれば、EMS のメールも外の SMTP サーバーへ送れる | **クラスタ管理用の vserver には経路がなく、fsxadmin では追加できません。** 優先サブネットの外へは出ませんでした |
| `network ping -lif fsxadmin` が通れば SMTP も通る | **ping は到達し、SMTP の SYN は 0 件でした。** `mail_server` の設定時の検証で確かめます |
| SMTP 認証を設定すれば、インターネット上の送信サーバーへ送れる | **ONTAP は STARTTLS を送りません。** STARTTLS の後にだけ認証できるサーバーでは拒否されました |
| 受信側へ配信できなかった通知は、後で再送される | **メール（受信側の停止）でも Webhook（HTTP 500）でも、10 分間の観測で再送はありませんでした** |
| Multi-AZ なら、フェイルオーバー中も通知は出る | **管理 LIF がスタンバイ側にある間、優先サブネットの受信側へは配信されませんでした。** 到達したのはスタンバイ側のサブネットの受け手だけです |
| 2 つのノードは、どちらも自分のサブネットへ通知を送れる | **TCP で送れたのは、管理 LIF のあるノードだけでした** |

---

### 関連

| ドキュメント | 関係 |
|---|---|
| [EMS を読みに行く Lambda による ARP/AI の検知の通知](arp-detection-can-be-polled-from-any-subnet.md) | 通知を送らせずに `GET /api/support/ems/events` で読む形。受け手を優先サブネットに置けないときの代わり |
| [読み取り専用の MCP サーバーで AWS Ops Agent に ONTAP を読ませる](ops-agent-reads-ontap-through-a-readonly-mcp-server.md) | EMS と経路を AI エージェントに読ませたときに分かったこと（経路 0 本を観測しても原因を取り違えた） |
| [ARP/AI の検知を通知する EMS イベント](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md) | 何を通知するか（このノートは、通知がどこまで到達するか） |
| [EMS の経路とユースケース](ems-event-routes-by-use-case.md) | 読む方法と送る方法の一覧、ユースケースごとのイベント名、CloudWatch Logs の syslog 取り込み、SNMP |
| [ONTAP 9.19.1P4 の第 1 世代では、新規ボリュームの ARP/AI は既定で無効](../../data-protection/notes/new-volumes-start-with-arp-disabled-on-first-generation.md) | 通知の前に、ボリュームごとの有効化が要ること |
| [監視経路の選択 決定木](../../../reference/decision-trees/observability-route.md) | メトリクスの収集経路（EMS の通知とは別の経路） |
| [`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) | このノートの検証環境を作り直すテンプレートとスクリプト |
