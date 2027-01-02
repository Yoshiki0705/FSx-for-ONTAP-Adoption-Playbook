---
title: FSx for ONTAP の EMS を監視と自動化に使うとき、読み方・送り方・受け口はユースケースで決まり、実機で使えた経路は限られる
lifecycle: [design, build, operate]
domains: [observability, data-protection]
evidence: verified
verified_on: 2027-01-02
region: ap-northeast-1
lang: ja
---

# FSx for ONTAP の EMS イベントを、どの経路で受けて何につなげばよいか？

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の EMS（Event Management System）は、ONTAP の中で起きたこと（容量、認証、レプリケーション、ランサムウェア検知など）をイベントとして記録します。このノートは、EMS を読む方法・外へ送る方法・受け口を一覧にし、ユースケースごとにどれを選ぶかを整理します。一覧の各行には、出典（AWS と NetApp のドキュメント）と、fsxadmin で実機を操作した結果を並べました。

## このノートで学べること

- EMS と、Amazon FSx の API 側のイベント（AWS CloudTrail、Amazon CloudWatch のメトリクス）の違い
- EMS を読む方法と送る方法の一覧と、それぞれを fsxadmin で使えたかどうか
- ユースケース（容量、ランサムウェア検知、認証、レプリケーション、可用性）ごとのイベント名と経路
- イベントを受けた後の操作（Snapshot、FlexClone、SnapMirror）を、Amazon FSx の API で行う形

## このノートが答えないこと

- 通知が届く範囲（優先サブネット）、TLS、SMTP 認証、再送の有無の詳細。[EMS 通知は優先サブネットの外へ直接は出ないノート](ems-notifications-stay-in-the-preferred-subnet.md)にあります
- ARP/AI の検知の試し方。[ARP/AI の検知を通知する EMS イベントのノート](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md)にあります
- 第 2 世代と第 3 世代での挙動（測っていません。[測っていないこと](#測っていないこと)。検証環境のテンプレートは選べるようにしてあります）
- AWS と NetApp の正式なサポート範囲。メールと REST API（Webhook）の通知先がサポート対象かは、AWS に問い合わせ中です

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 可観測性](../README.md)

---

### 結論

**EMS は ONTAP の中のイベントで、Amazon FSx の API には出てきません。** イベントを外へ出す経路のうち、fsxadmin で実機を操作して使えたのは、Syslog、メール、REST API（Webhook）の通知先と、EMS の REST API での読み取りでした。SNMP トラップの通知先は作れませんでした。AWS のサービスだけでつなぐなら、Syslog を Amazon CloudWatch Logs の syslog 取り込み（VPC エンドポイント）へ送る形が、実機で動きました。イベントを受けた後の Snapshot、FlexClone、SnapMirror の操作は、Amazon FSx の API で行えます。

> **区分**: `verified` — 検証日 2026-12-29（UTC）、`ap-northeast-1`、第 1 世代の `SINGLE_AZ_1` と `MULTI_AZ_1`。ONTAP の版は記録していません（作成時の既定）。検証専用の VPC を CloudFormation で作り、fsxadmin で ONTAP REST API を呼びました。各条件 1 回の観測で、試験後に VPC ごと削除しています。通知の到達範囲と ARP の検知は 2026-12-01〜12-17 の別の試験です（関連ノート）。表の「ドキュメント」の列は、2026-12-29 に読んだ公開ページの記載で、実機の確認とは別のものです。

---

### EMS と、Amazon FSx の API 側のイベントの違い

| 種類 | 何が記録されるか | どこで読むか | 例 |
|---|---|---|---|
| EMS | ONTAP の中のイベント（ボリュームの容量、認証の失敗、SnapMirror の失敗、ランサムウェア検知） | ONTAP CLI、ONTAP REST API、EMS の通知先 | `monitor.volume.full`、`callhome.arw.activity.seen` |
| Amazon FSx の API の呼び出し | Amazon FSx の API が呼ばれた記録（ボリュームの作成、スループット容量の変更） | AWS CloudTrail。CloudTrail のイベントは Amazon EventBridge のルールで拾えます | `CreateVolume`、`UpdateFileSystem` |
| Amazon CloudWatch のメトリクス | 容量、スループット、IOPS などの数値 | Amazon CloudWatch | `StorageUsed` など |

[Amazon FSx の API リファレンス](https://docs.aws.amazon.com/fsx/latest/APIReference/API_Operations.html)の操作一覧（2026-12-29 に確認）には、EMS を読む操作も、EMS の通知先を作る操作もありません。EMS のイベントが Amazon EventBridge に直接届くという記載も、AWS のドキュメントには見つかりませんでした。EMS を AWS のサービスにつなぐには、下の「送る方法」のどれかを経由します。

---

### EMS を読む方法

| 方法 | ドキュメント | 実機（fsxadmin） |
|---|---|---|
| ONTAP CLI の `event log show` | AWS の [EMS イベントのモニタリング](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/ems-events.html)に記載 | 使えた（これまでの試験で利用） |
| ONTAP CLI の `event catalog show` | AWS は fsxadmin で読み取り専用と記載 | 使えた |
| ONTAP REST API の `GET /api/support/ems/events` | NetApp の [EMS の REST API](https://docs.netapp.com/us-en/ontap-restapi/support_ems_endpoint_overview.html) に記載。AWS は記載なし | 使えた |
| ONTAP REST API の `GET /api/support/ems/messages`（イベントの一覧） | 同上 | 使えた。732 件。下の「ユースケースごとのイベント名」の元にした |
| ONTAP REST API の `GET /api/support/ems/filters`、`/destinations` | 同上 | 使えた。組み込みのフィルターは `default-trap-events`、`important-events`、`no-info-debug-events` の 3 つ |
| NetApp Harvest の EMS 収集 | NetApp の [Harvest の EMS](https://netapp.github.io/harvest/latest/configure-ems/) に記載。REST の `/api/support/ems/events` を定期的に読む | 試していません |
| Ansible の `netapp.ontap` コレクション（`na_ontap_ems_destination`、`na_ontap_ems_filter` など） | Ansible のコレクションのドキュメントに記載。REST API を使う | 試していません |

REST API の `/api/support/ems/events` を読むときは、`severity` ではなく `message.severity` で絞ります。この点は姉妹リポジトリの S3 Access Points の実装（FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns の `docs/agent/pitfalls-arp-ems.md`）が ONTAP 9.18.1 で記録しています。

---

### EMS を外へ送る方法

| 方法 | ドキュメント | 実機（fsxadmin） |
|---|---|---|
| Syslog の通知先（`event notification destination create -syslog`） | AWS に記載。宛先は IP アドレスで指定し、ファイルシステムのプライマリサブネットに置くと記載 | 使えた。到達したのは優先サブネットの宛先だけ |
| Syslog の通知先を ONTAP REST API で作る（`POST /api/support/ems/destinations`、`type: syslog`） | NetApp に記載 | 使えた。フィルターも `POST /api/support/ems/filters` で作れた |
| Syslog を Amazon CloudWatch Logs の syslog 取り込みへ | CloudWatch の [syslog 取り込み](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_Syslog.html)に記載。FSx for ONTAP のページには記載なし | 使えた（下の節） |
| メールの通知先（`-email`） | NetApp に記載。AWS は記載なし | 使えた。TLS は使われず、宛先は優先サブネットの中だけ |
| REST API（Webhook）の通知先（`-rest-api-url`） | NetApp に記載。AWS は記載なし | 使えた。インターネット上の受け口へは、優先サブネットの HTTP プロキシが要った。本文は XML |
| SNMP トラップの通知先 | NetApp に記載 | **作れなかった**。`/api/support/snmp` は HTTP 403（not authorized）。`snmp` 型の通知先の作成は「The creation of "snmp" type destinations is not allowed.」で拒否された。fsxadmin のロールで `snmp` のコマンドは `none` |

**Syslog の宛先の名前について。** AWS のドキュメントは Syslog の宛先を IP アドレスで指定するとしています。実機では、Amazon EC2 のプライベート DNS 名（`ip-…compute.internal`）は「Unknown host」で拒否されました。一方で、CloudWatch Logs の VPC エンドポイントの DNS 名は受け付けられ、ログが届きました。理由は確認していません（[測っていないこと](#測っていないこと)）。VPC の内部でだけ引ける名前は使えず、公開 DNS で引ける名前は使えた、という観測です。

---

### Amazon CloudWatch Logs の syslog 取り込みへ送ったときの結果

CloudWatch Logs の syslog 取り込みは、VPC エンドポイントで Syslog を受け、ロググループに書き込みます。VPC エンドポイントは、ファイルシステムの優先サブネットに作りました。手順は CloudWatch の [syslog 取り込みの設定](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_Syslog_Setup.html)どおりで、ロググループのリソースポリシーと syslog の設定（`PutSyslogConfiguration`）を作りました。

条件: 通知先ごとに `callhome.arw.activity.seen` を `event generate` で 1 件発生させ、45 秒後にロググループを確認しました。Single-AZ で 2 回、Multi-AZ で 1 回です。

| 通知先の指定 | 転送方式（ポート） | ロググループへの到達 |
|---|---|---|
| VPC エンドポイントの IP アドレス | UDP（514） | 3 回のうち 2 回で、最初の 1 件だけ届かなかった。2 件目以降は届いた |
| VPC エンドポイントの IP アドレス | TCP（1514） | 3 回とも届いた |
| VPC エンドポイントの DNS 名 | UDP（514） | 3 回とも届いた |
| VPC エンドポイントの DNS 名 | TCP（1514） | 2 回とも届いた |
| VPC エンドポイントの DNS 名 | TLS（6514） | 2 回とも届いた |
| VPC エンドポイントの IP アドレス | TLS（6514） | 3 回とも届かず、通知履歴にも記録がなかった |

TLS は DNS 名で指定したときだけ届きました。CloudWatch Logs の TLS は AWS が管理する証明書で終端すると記載されており、ONTAP は宛先の証明書を検証すると AWS が記載しています。IP アドレスで指定すると、証明書の名前と合わないためと考えています（未確認。[測っていないこと](#測っていないこと)）。UDP はベストエフォートと CloudWatch Logs が記載しており、確実に記録したいなら TCP か TLS を選びます。

メッセージは RFC 5424 の形式で、ノード名、`notifyd`、イベント名、本文がそのまま入りました。CloudWatch Logs のメトリクスフィルター、サブスクリプションフィルター、ログのアラームへのつなぎ方は CloudWatch のドキュメントにあり、このノートの試験では試していません。

---

### ユースケースごとのイベント名

イベント名は、試験したファイルシステムの EMS のイベント一覧（`GET /api/support/ems/messages`）にあったものだけを載せます。「届いた」は、`event generate` で発生させたイベントが、そのイベント名を含むフィルターを通って Syslog の受け手に届いたことです（2026-12-29、Single-AZ、各 1 件）。`event generate` で作ったイベントの中身は仮の値で、実際の障害で ONTAP が出すイベントそのものではありません。

| ユースケース | イベント名（severity） | `event generate` から届いたか | 実際の事象で確かめたか |
|---|---|---|---|
| ランサムウェア検知 | `callhome.arw.activity.seen`（alert） | 届いた | 確かめた（ダミーデータの暗号化で 15 ボリューム） |
| ボリュームの容量 | `monitor.volume.full`（alert）、`monitor.volume.nearlyFull`（error）、`wafl.vol.full`（alert） | 届いた | 確かめた（2 GiB のボリュームを満杯にした。`monitor.volume.full` と `wafl.vol.full`。ゆっくり書くと `monitor.volume.nearlyFull` が約 1,840 MiB で出た。速く書くと出なかった）。使用率は Snapshot の予約の 5% を含み、約 95% で満杯になった |
| ボリュームの自動拡張 | `wafl.vol.autoSize.done`（notice）、`wafl.vol.autoSize.fail`（notice） | 届いた | 確かめた。`done` は自動拡張を有効にしたボリュームで何度も出た。`fail` は、書き込みで最大サイズ（1,200 MB）に達したときに「Volume cannot be grown beyond maximum growth limit」で 1 回出た（後の節） |
| クォータ | `quota.softlimit.exceeded`（notice） | 届いた | 確かめた（ツリークォータのソフト 100 MiB、ハード 200 MiB。`quota.softlimit.exceeded` と、ハードの `wafl.quota.qtree.exceeded`） |
| アグリゲートの容量 | `aggr.full`（alert）、`monitor.volume.nearlyFull`（error）、`monitor.volume.full`（alert）、`wafl.vol.full`（alert） | `aggr.full` は届いた | アグリゲートを 100% 近くまで使ったが、`aggr.full` は出なかった。代わりに `monitor.volume.nearlyFull`（93%）、`monitor.volume.full`（96%）、`wafl.vol.full` が出た（後の節） |
| 認証の問題 | `secd.cifsAuth.problem`（error）、`secd.nfsAuth.problem`（error）、`iscsi.loginFailure`（notice） | 届いた | `iscsi.loginFailure` は、存在しないターゲット名でのログインで出た。`secd.cifsAuth.problem` と `secd.nfsAuth.problem` は、試した操作では出なかった（後の節） |
| パスワードの変更 | `passwd.changed`（notice） | 届いた | fsxadmin のパスワードを Amazon FSx の API で変更したときに出た。SVM 管理者のパスワード変更では出なかった（後の節） |
| SnapMirror の失敗 | `snapmirror.copy.FailedErr`（error）、`snapmirror.src.markedCorrupt`（alert） | 届いた | 転送の失敗を 4 通り起こしたが、どちらのイベントも出なかった（後の節） |
| ARP の状態変化 | `arw.volume.state`（notice） | 届いた | 確かめた（有効化と無効化） |

#### 2027-01-02 に実際の操作で起こした結果

条件は次のとおりです。2027-01-02（UTC）、`ap-northeast-1`、ONTAP 9.19.1P4D3、第 1 世代 `SINGLE_AZ_1`（1024 GiB、128 MBps）の検証用ファイルシステム。この検証専用の SVM とボリュームを作って試し、終わったあとに削除しました。EMS の記録（`GET /api/support/ems/events`）で見ました。時刻は UTC です。各 1 回の観測です。

| 起こした操作 | 出たイベント | 出なかったイベント |
|---|---|---|
| fsxadmin のパスワードを Amazon FSx の API（`update-file-system`）で変更（13:48:52 に要求） | 37 秒後（13:49:29）に `passwd.changed`（「passwd for user 'fsxadmin' changed」） | |
| SVM 管理者（vsadmin）のパスワードを Amazon FSx の API、ONTAP REST の `PATCH /api/security/accounts`、CLI パススルーで変更 | なし（3 通りとも、変更は受け付けられた） | `passwd.changed` |
| アグリゲート（925 GB）に、約 800 GB の書き込みで使用率を 11% から 99% まで上げた（書き込みは 1 分あたり約 8 GB） | 90% 超（空きが 10% 未満）で `wafl.ca.migrate.aggr.nospace`（notice、15:47:56）、93% で `monitor.volume.nearlyFull`（error、15:53:19、本文は「Aggregate aggr1 is nearly full」）、96% で `monitor.volume.full`（alert、15:57:08、本文は「Aggregate "aggr1" is full」）、空きがなくなった書き込みで `wafl.vol.full`（alert、16:02:42、「Insufficient space on aggregate aggr1」） | `aggr.full`（アグリゲートの空きが 0.4 GB まで減っても出なかった） |
| 自動拡張の最大サイズを 1,200 MB にしたボリュームに、圧縮されないデータを 2 GB 書いた | `wafl.vol.autoSize.done`、続けて `wafl.vol.autoSize.fail`（16:15:31、「Volume cannot be grown beyond maximum growth limit」）、`monitor.volume.full`、`wafl.vol.full` | |
| 自動拡張の最大サイズを 20 GB にしたボリュームに、空きのないアグリゲートで書き込み | `wafl.vol.autoSize.done` が約 30 回、アグリゲートの空きがなくなると `wafl.vol.full` | `wafl.vol.autoSize.fail`（アグリゲートの空き不足では出なかった） |
| iSCSI で、存在しないターゲット名にログイン | `iscsi.loginFailure`（notice、「Invalid TargetName ... from Initiator ...」） | |
| iSCSI で、CHAP のパスワードを間違えてログイン | `iscsi.warning`（notice、「Authentication failed for initiator ...」） | `iscsi.loginFailure` |
| NFS で、エクスポートポリシーのクライアント不一致、Kerberos だけを許可、全拒否のポリシーにして、NFSv3 と NFSv4.1 で接続 | なし（クライアントは「access denied」などで失敗した） | `secd.nfsAuth.problem` |
| NFS のユーザー名の解決を、到達できない LDAP サーバーに向けて、非 root のユーザーでアクセス | `secd.ldap.bindDn.missing`、`secd.unixLookupFailure`、`secd.ldap.noServers`、`secd.conn.auth.failure` | `secd.nfsAuth.problem` |
| NFSv4.1 のマウントと、他の SVM の S3 の匿名アクセス（意図して起こしたものではない） | `secd.nfsAuth.noNameMap`（error、「Cannot map UNIX name to CIFS name」）。数分おきに繰り返し出た | |
| SMB で、Active Directory のユーザーを、パスワード間違い、無効化、アカウントの期限切れ、次回ログオン時のパスワード変更にして接続（クライアントのエラーは 86、86、86、1907） | なし | `secd.cifsAuth.problem` |
| SnapMirror（同じ SVM 内のボリューム）を、転送先のオフライン、転送元のオフライン、関係の解除、解除後の更新で失敗させた | なし（関係は `healthy: false`、エラー 6620145 と 6619546 になった）。更新するものがないときの `sm.xfer.no.new.snap`（informational）だけ出た | `snapmirror.copy.FailedErr`、`snapmirror.src.markedCorrupt` |

この結果から、次の点が分かります。

- アグリゲートの満杯の通知は、`aggr.full` ではなく、ボリュームと同じ名前の `monitor.volume.nearlyFull` と `monitor.volume.full` で届きます。本文の「Aggregate」で、ボリュームの満杯と見分けます。93% と 96% は、この ONTAP の設定で出た値です。アグリゲートの `full_threshold_percent` は 96 でした。
- `passwd.changed` は、SVM のパスワードの変更では出ません。fsxadmin の変更は、Amazon FSx の API 経由で出ました。
- エクスポートポリシーによる拒否と、SMB の認証の失敗は、EMS に出ません。監視するなら、クライアント側のログか、ONTAP の監査を使います。
- ファイルシステムは、検証後に元の状態へ戻しました。アグリゲートの空きの回復は、ボリュームの削除後、ボリューム復旧キューから対象のボリュームだけを消すまで進みませんでした（削除したボリュームがキューに残る間は、使用率が 99% のままだった）。

**一覧になかったイベント名**: 次の名前は、ほかの資料で FSx for ONTAP の監視例として挙がっていますが、試験したファイルシステムの一覧にはありませんでした。フィルターに入れても何も届きません。

| 用途 | 一覧になかった名前 |
|---|---|
| HA のテイクオーバー | `cf.takeover.general`、`cf.fsm.takeoverStarted`、`cf.giveback.started`、`cf.giveback.completed`、`cf.hwassist.takeover`（`*takeover*` に一致する名前も 0 件） |
| ネットワーク | `lif.down`、`lif.up`、`net.linkDown`、`net.ifgrp.link.down` |
| 管理者のログイン | `mgwd.login.failed`、`mgwd.login.succeeded` |
| ディスク | `disk.failmsg`、`raid.rg.disk.missing`、`aggr.check.failed` |
| 容量とクォータ | `sms.vol.full`、`sms.vol.nearlyFull`、`wafl.quota.softlimit.exceeded`、`wafl.quota.hardlimit.exceeded` |
| SnapMirror | `snapmirror.relationship.status`、`snapmirror.relationship.out.of.sync`、`snapmirror.relationship.transfer.failed` |
| FPolicy | `fpolicy.server.connect.error`、`fpolicy.server.connected`、`fpolicy.policy.disabled` |

イベント一覧は版で変わりえます。フィルターを作る前に、自分のファイルシステムで `event catalog show -message-name <名前>` か `GET /api/support/ems/messages?name=<名前>` を実行し、名前があるかを確かめます。HA のフェイルオーバーは、EMS ではなく Amazon FSx の側で見ます（Multi-AZ のフェイルオーバー中は EMS の通知が配信されなかった。関連ノート）。

---

### ユースケースごとの経路の選び方

```mermaid
flowchart TD
    A[EMS のイベントを使いたい] --> B{何をしたいか}
    B -->|人に知らせる| C{受け手}
    C -->|メール| M[優先サブネットの SMTP リレー]
    C -->|チャット・インシデント管理| W[REST API の通知先 + 優先サブネットの HTTP プロキシ]
    B -->|AWS で保管・分析する| L[Syslog を CloudWatch Logs の syslog 取り込みへ TCP か TLS で]
    B -->|自動で対処する| X{遅れてよいか}
    X -->|数秒で反応したい| L2[CloudWatch Logs のサブスクリプションフィルターから AWS Lambda]
    X -->|数分ごとでよい| P[AWS Lambda から REST API の /api/support/ems/events を読む]
    L2 --> F[Amazon FSx の API で Snapshot・FlexClone・SnapMirror を操作]
    P --> F
```

図と同じ内容を表にします。

| したいこと | 経路 | 実機での確認 | 注意点 |
|---|---|---|---|
| 人にメールで知らせる | EMS のメール通知 → 優先サブネットの SMTP リレー → 社内やインターネットのメールサーバー | 確かめた | ONTAP からリレーまでは平文。送れなかったメールは再送されない |
| チャットやインシデント管理の受け口へ送る | REST API の通知先 → 優先サブネットの HTTP プロキシ → HTTPS の受け口 | 確かめた | 本文は XML。HTTP 500 のとき再送されない |
| AWS で保管・検索する | Syslog → CloudWatch Logs の syslog 取り込み（VPC エンドポイントを優先サブネットに） | 確かめた（ロググループへの到達まで） | UDP は最初の 1 件が届かないことがあった。TLS は DNS 名で指定する |
| 数秒以内に自動で対処する | 上の CloudWatch Logs → サブスクリプションフィルター → AWS Lambda | 試していない（CloudWatch Logs の機能として記載あり） | Lambda から Amazon FSx の API を呼ぶ |
| 数分ごとに確認して対処する | Amazon EventBridge Scheduler → AWS Lambda（VPC 内）→ `GET /api/support/ems/events` | 読み取りは確かめた。定期実行は試していない | fsxadmin の資格情報を AWS Secrets Manager に置く。認証を繰り返して失敗すると管理ユーザーがロックされうる |
| SNMP の監視基盤へ送る | — | 作れなかった | Syslog か REST API の通知先で代える |

**自動で対処するときの操作は、Amazon FSx の API で行えます。** Snapshot の作成（`CreateSnapshot`）、Snapshot からのボリュームの復元（`RestoreVolumeFromSnapshot`）、FlexClone でのボリュームの作成（`CreateVolume` の `CloneConfiguration`）、SnapMirror の関係とポリシー（`CreateSnapmirrorRelationship`、`CreateSnapmirrorPolicy`）、クラスターと SVM のピア（`CreateClusterPeer`、`CreateStorageVirtualMachinePeer`）が API にあります（2026-12-29 に AWS SDK のモデルで確認）。Amazon FSx の API で操作すると、操作が AWS CloudTrail に残り、IAM で権限を絞れます。ONTAP REST API でしかできない操作（EMS の設定、ARP の有効化など）だけを ONTAP REST API で行います。

---

### fsxadmin のロールで EMS に関係するコマンド

`security login role show -role fsxadmin` の結果（2026-12-29、497 件のうち該当するもの）です。

| コマンド | アクセス |
|---|---|
| `event config` | all |
| `event notification`、`event notification destination`、`event notification destination check`、`event notification history` | all |
| `event generate` | all |
| `event catalog show`、`event log show` | readonly |
| `event filter` | all（`create`、`delete`、`show` などの個別の行は none。ただし REST API と CLI パススルーではフィルターを作れた） |
| `snmp`、`security snmpusers` | none |

`event filter create` の行が none なのにフィルターを作れた理由は確認していません（[測っていないこと](#測っていないこと)）。

---

### 測っていないこと

| 項目 | 確かめる条件 |
|---|---|
| `aggr.full`、`secd.nfsAuth.problem`、`secd.cifsAuth.problem`、`snapmirror.copy.FailedErr`、`snapmirror.src.markedCorrupt` が、実際の事象で出るか（上の節の操作では出なかった） | NetApp の EMS の説明（「Aggregate is full」「NFS authorization attempt fails」など）に載った条件を特定し、その条件を起こす。例: SMB の認証は、ドメインコントローラーに到達できない状態で接続する。SnapMirror は、転送先に空きがない状態で更新する |
| 第 2 世代と第 3 世代で、同じ経路と同じイベント名が使えるか | テンプレートの `DeploymentType` を `_2` か `_3` にして同じフェーズを実行する（Issue で追跡） |
| EC2 のプライベート DNS 名が拒否され、VPC エンドポイントの DNS 名が受け付けられた理由 | ONTAP が名前の解決に使う DNS サーバーを特定し、VPC の内部の名前と公開の名前をそれぞれ引けるかを確かめる |
| TLS を IP アドレスで指定すると届かなかった理由 | TLS の受け手で証明書の検証の失敗が記録されるか、ONTAP 側のパケットで TLS のハンドシェイクを見る |
| `event filter create` のロールの行が none なのにフィルターを作れた理由 | 別のロールを作って `event filter` の各行の権限を変え、作成できるかを比べる |
| CloudWatch Logs から AWS Lambda や Amazon FSx の API までの自動対処 | サブスクリプションフィルターで Lambda を起動し、Lambda から `CreateSnapshot` を呼んで Snapshot ができるかを確かめる |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 記録していません（2026-12-29 に作成したときの既定） |
| リージョン | `ap-northeast-1` |
| 構成 | 第 1 世代の `SINGLE_AZ_1` と `MULTI_AZ_1`、1024 GiB、128 MBps。検証専用の VPC（NAT ゲートウェイ経由）、受け手は同じサブネットの Amazon EC2 |
| 検証日 | 2026-12-29（UTC、`event generate` と経路の試験）、2027-01-02（UTC、実際の操作で起こしたイベント。ONTAP 9.19.1P4D3） |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を
> 保証するものではありません。各条件 1 回の観測です。

---

### 読者の環境での確認手順

[`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) の CloudFormation テンプレートとスクリプトで、同じ試験を再現できます（README の手順）。既存のファイルシステムで確かめる場合は次のとおりです。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `GET /api/support/ems/messages?name=<使いたいイベント名>&fields=name,severity,deprecated` | 自分のファイルシステムにそのイベントがあるか |
| 2 | `event filter create` と `event filter rule add -type include -message-name <名前>`、`event filter test` | フィルターが意図したイベントだけを選ぶか |
| 3 | 優先サブネットの受け手を通知先にし、`event generate` で 1 件発生させる | 受け手に届くか |
| 4 | `security login role show -role fsxadmin -cmddirname event*` | 自分の版で fsxadmin が使えるコマンド |

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| FSx for ONTAP の EMS は Amazon EventBridge に届く | **Amazon FSx の API にも AWS のドキュメントにも、そのような経路は見つかりませんでした。** Syslog などで外へ送ります |
| ONTAP の監視例にあるイベント名はそのまま使える | **HA のテイクオーバー、LIF、管理者ログインなどの名前は、一覧にありませんでした。** 先に一覧で確かめます |
| SNMP トラップで受ければよい | **fsxadmin では SNMP の通知先を作れませんでした** |
| Syslog の宛先は必ず IP アドレス | **公開 DNS で引ける VPC エンドポイントの DNS 名は使えました。** EC2 のプライベート DNS 名は拒否されました |
| 対処の操作は ONTAP REST API で行う | **Snapshot、FlexClone、SnapMirror は Amazon FSx の API で行えます。** CloudTrail に残り、IAM で絞れます |

---

### 関連

| ドキュメント | 関係 |
|---|---|
| [EMS を読みに行く Lambda による ARP/AI の検知の通知](arp-detection-can-be-polled-from-any-subnet.md) | 通知を送らせずに `GET /api/support/ems/events` で読む形。受け手を優先サブネットに置けないときの代わり |
| [読み取り専用の MCP サーバーで AWS Ops Agent に ONTAP を読ませる](ops-agent-reads-ontap-through-a-readonly-mcp-server.md) | EMS と経路を AI エージェントに読ませたときに分かったこと（経路 0 本を観測しても原因を取り違えた） |
| [EMS 通知は優先サブネットの外へ直接は出ない](ems-notifications-stay-in-the-preferred-subnet.md) | 到達範囲、TLS、SMTP 認証、Multi-AZ、再送、リレーとプロキシの構成図 |
| [ARP/AI の検知を通知する EMS イベント](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md) | 検知のイベントと、検知の試し方 |
| [監視経路の選択 決定木](../../../reference/decision-trees/observability-route.md) | メトリクスの収集経路（EMS とは別） |
| [`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) | このノートの試験を再現するテンプレートとスクリプト |
