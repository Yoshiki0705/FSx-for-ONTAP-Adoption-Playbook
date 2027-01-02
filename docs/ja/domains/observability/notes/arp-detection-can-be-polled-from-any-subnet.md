---
title: ARP/AI の検知は、EMS を読みに行く Lambda で優先サブネットの外から通知でき、初動の調査を AWS Ops Agent に任せられる
lifecycle: [design, build, operate]
domains: [observability, data-protection]
evidence: verified
verified_on: 2027-01-02
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja
---

# ARP/AI の検知を、優先サブネットにリレーを置かずに通知できるか？

できました。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の EMS に通知を送らせる代わりに、別のサブネットの AWS Lambda が ONTAP REST API で EMS を読みに行き、ARP/AI の検知イベント `callhome.arw.activity.seen` を見つけたら Amazon SNS へ発行しました。同じ関数が AWS Ops Agent（旧称 AWS DevOps Agent）の Webhook へ送ると、Ops Agent が調査を始め、約 3 分 20 秒で結論を出しました。

## このノートで学べること

- EMS の通知（push）を使わずに、EMS の読み取り（pull）で ARP/AI の検知を通知する構成と、その実機の結果
- AWS Ops Agent の Webhook から始まる調査が、何を調べ、何を調べられなかったか
- 認証の失敗、二重通知、TLS、プロンプトインジェクションへの備え
- ONTAP を読める状態にした 2 回目の調査で、調べられた範囲がどう変わったか
- ダミーデータの暗号化で ARP/AI の実際の検知を起こし、通知と調査までを通した結果と、後片付けの手順
- Multi-AZ のフェイルオーバー、止めていた間、認証の失敗をまたいだ Lambda の読み取り
- 検知が続けて出たときの Ops Agent の調査の数と作業時間、Webhook の間隔を空ける設定
- 同じ構成を作り直すための CloudFormation テンプレートと関数（[`examples/arp-ems-pull-ops-agent/`](../../../../../examples/arp-ems-pull-ops-agent/README.md)）

## このノートが答えないこと

- どの EMS イベントが検知を示すか。[ARP/AI の検知を通知する EMS イベントのノート](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md)にあります

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 可観測性](../README.md)

---

### 結論

**EMS を読みに行く形にすると、通知の経路は優先サブネットの制約を受けません。** [EMS 通知の到達範囲のノート](ems-notifications-stay-in-the-preferred-subnet.md)のとおり、EMS が送る通知は優先サブネットの宛先にしか到達しません。一方、Lambda から管理エンドポイントへの HTTPS の接続は、優先サブネットと別のサブネット（別の AZ）から成立し、`GET /api/support/ems/events` で検知イベントを読めました。読んだ結果を SNS と AWS Ops Agent へ送るのは Lambda なので、その先は VPC の通常の経路（この検証では NAT ゲートウェイ）で出ます。

**通知そのものは AI エージェントに任せず、決まった処理で出します。** AWS Ops Agent は、通知を受けたあとの調査に使います。この検証では、Ops Agent はイベントが PoC の仮のイベントであることを、実在しないボリューム名、攻撃時のスナップショットの不在、AWS CloudTrail の時刻の一致から判定しました。

> **区分**: `verified` — 検証日 2026-12-31（UTC）、`ap-northeast-1`、第 1 世代の `SINGLE_AZ_1`、SSD 1,024 GiB、128 MBps、ONTAP 9.19.1P4D3。検証用のファイルシステムに、既存の VPC とサブネットを使う CloudFormation のスタックを作り、試験後に削除しました。各手順 1 回の観測です。

---

### 構成

| 区間 | 送信元 → 宛先 | 方法 |
|---|---|---|
| 1 | Amazon EventBridge Scheduler → Lambda | 5 分ごと（`rate(5 minutes)`）。再試行は 0 回 |
| 2 | Lambda（優先サブネットと別のサブネット）→ 管理エンドポイント | HTTPS（443）で `GET /api/support/ems/events?message.name=callhome.arw.activity.seen`。認証情報は Secrets Manager の fsxadmin |
| 3 | Lambda → Amazon SNS | 新しいイベント 1 件につき 1 通 |
| 4 | Lambda → AWS Ops Agent の Webhook | HMAC で署名したインシデント（優先度 HIGH）。Webhook の URL とシークレットは Secrets Manager |
| 5 | AWS Ops Agent → AWS の API | 読み取り専用の Agent Space の権限で、FSx for ONTAP の API、スナップショット、CloudTrail を調べる |

前回読んだイベントの位置（ノードごとの `index`）は、AWS Systems Manager の Parameter Store に保存します。

---

### 検証した環境

| 項目 | 値 |
|---|---|
| ファイルシステム | 第 1 世代、`SINGLE_AZ_1`、SSD 1,024 GiB、128 MBps、ONTAP 9.19.1P4D3 |
| 優先サブネット | ap-northeast-1a のプライベートサブネット |
| Lambda のサブネット | ap-northeast-1c のプライベートサブネット（優先サブネットと別のサブネット、別の AZ）。デフォルトルートは NAT ゲートウェイ |
| Lambda | Python 3.13、メモリ 256 MB、予約同時実行数 1 |
| 管理エンドポイントの指定 | DNS 名 `management.<ファイルシステム ID>.fsx.ap-northeast-1.amazonaws.com` |
| EMS の通知先 | 0 件（`GET /api/support/ems/destinations`）。仮のイベントが他の受け手へ配信されないことを先に確かめました |

---

### 実機の結果

| 時刻（UTC） | 操作 | 結果 |
|---|---|---|
| 17:02:19 | 証明書の SHA-256 を読む（認証情報は送らない） | 別のサブネットから TLS の接続が成立 |
| 17:03:13 | `inspect`（版、通知先、フィルター） | HTTP 200。認証が通り、通知先 0 件 |
| 17:03:28 | 1 回目の `poll` | 検知イベント 0 件。基準を記録し、何も送らない |
| 17:03:29 | `event generate -message-name callhome.arw.activity.seen`（REST の CLI パススルー） | EMS に 1 件記録 |
| 17:03:51 | 2 回目の `poll` | 1 件を検出。SNS が MessageId を返し、Webhook は HTTP 200 |
| 17:03:51.98 | AWS Ops Agent | 優先度 HIGH の調査（INVESTIGATION）を作成 |
| 17:07:12 | AWS Ops Agent | 調査を完了（作成から約 3 分 20 秒） |
| 17:07:17 | スケジュールによる `poll` | 新しいイベントなし。送信なし |

SNS の `NumberOfMessagesPublished` は、この 1 時間で合計 1 でした。スケジュールの実行が同じイベントを二重に送らなかったことを示します。`ALLOW_TEST_EVENT` を `false` に戻したあとの `generate_test` は、関数が拒否しました。

---

### AWS Ops Agent の調査が調べたこと

Webhook の本文のうち、調査に渡るのは `title`、`description`、`priority`、インシデントの参照だけです。`data` に入れた値は渡りません（[Invoking Ops Agent through Webhook](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-invoking-devops-agent-through-webhook.html)、2026-12-31 に確認）。そこで、検知の要点と「読み取り専用で調べる」という指示を `description` に入れました。

| 項目 | 調査の記録 |
|---|---|
| 結論 | PoC が `event generate` で作った仮のイベントで、実際の検知ではない |
| 根拠 | イベントの SVM 名とボリューム名がファイルシステムに存在しない。スナップショット 241 件に `Anti_ransomware_attack_backup` がない（定期の `Anti_ransomware_periodic_backup` は別のボリュームに 2 件）。FSx for ONTAP の書き込み系の API 呼び出しがない。Lambda が認証情報を読んだ時刻とイベントの時刻が同じ秒 |
| 調べられなかったこと | ONTAP の EMS、ボリュームごとの ARP の状態、ONTAP 側のスナップショット一覧（ONTAP への読み取り手段がない）。S3 Access Points のデータイベント（CloudTrail の検索では見えない）。Parameter Store の状態。関数のコード |
| 対処として出した結論 | 変更は不要。実際の検知なら、既存のボリュームに `Anti_ransomware_attack_backup` のスナップショットが伴う |

Ops Agent は、調べられなかったことを調査の記録に自分で列挙しました。

### ONTAP を読める状態での 2 回目の調査

1 回目に挙がった「ONTAP への読み取り手段がない」を埋めるため、ONTAP REST API を読み取り専用で呼ぶ MCP サーバーを Agent Space につなぎ（[読み取り専用の MCP サーバーのノート](ops-agent-reads-ontap-through-a-readonly-mcp-server.md)）、同じ日の 18:31（UTC）に PoC のスタックを作り直して、同じ手順を繰り返しました。

| 時刻（UTC） | 操作 | 結果 |
|---|---|---|
| 18:35:32 | 1 回目の `poll` | 1 回目の試験の仮のイベントが EMS に 1 件残っていた。基準として記録し、送らなかった |
| 18:35:35 | `event generate` | EMS に 1 件記録 |
| 18:35:56 | 2 回目の `poll` | 新しい 1 件だけを検出し、SNS と Webhook（HTTP 200）へ送った |
| 18:35:58 | AWS Ops Agent | 調査を作成 |
| 18:39:53 | AWS Ops Agent | 調査を完了（約 3 分 55 秒） |

| 項目 | 調査の記録 |
|---|---|
| ONTAP から得た根拠 | ONTAP REST が `SVM probesvm does not exist`（code 2621462）を返した。ARP が有効なボリュームは 1 つだけで、そのボリュームには定期の `Anti_ransomware_periodic_backup` しかない。重大度 alert の EMS には、仮のイベント 2 件のほかに、別の SVM の LDAP の警告 `secd.strong.auth.required` が 2 件あった |
| 結論 | 1 回目と同じく、PoC の仮のイベント。1 回目の試験のイベントも同じスタックの以前の配置によるものと判定した |
| 調べられなかったこと | Parameter Store の状態、関数のコード、CloudTrail のデータイベント。ONTAP への読み取り手段の不在は、一覧から消えた |

LDAP の警告は、仮のイベントとは関係のない、実在の EMS イベントです。ONTAP を読める状態の調査は、依頼した範囲の外にある異常も拾いました。

---

### ARP/AI の実際の検知での通し（2027-01-01）

`event generate` の仮のイベントではなく、ARP/AI の実際の検知で同じ経路を通しました。既存の検証用ファイルシステムに検証用のボリュームを 1 つ作り（4 GiB、UNIX、スナップショットポリシーは `none`）、そのボリュームだけで ARP/AI を有効にしました。有効にする前に、そのボリュームでスナップショットのロックが無効であることを ONTAP REST で読み直しています。ダミーデータと暗号化の手順は [`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/README.md) の `p2-run` と同じです（4 KiB のテキスト 3,000 個を 30 のディレクトリに書き、120 秒待ってから `openssl enc -aes-256-cbc` で暗号化し、拡張子を `.arpx7` に変える）。マルウェアは使っていません。書き込みは優先サブネットの踏み台から NFS 4.1 で行い、pull の Lambda は 2 分ごとに動かしました。

| 時刻（UTC） | 出来事 |
|---|---|
| 01:55:14 | 検証用のボリュームで ARP/AI を有効化（ジョブで、数秒後に `enabled`） |
| 01:56:12 | ダミーデータ 3,000 個の書き込みが完了 |
| 01:58:12 | 暗号化を開始（01:59:08 に完了、56 秒） |
| 02:11:32 | EMS に `callhome.arw.activity.seen`（「POSSIBLE RANSOMWARE ACTIVITY DETECTED」、検証用のボリューム）。同じ時刻に `Anti_ransomware_attack_backup` のスナップショットが作られた。暗号化の開始から 13 分 20 秒後 |
| 02:12:29 | pull の Lambda が検出し、SNS へ発行して Webhook へ送った。同じ秒に AWS Ops Agent の調査が始まった |
| 02:16:57 | 調査が完了（約 4 分 28 秒） |

検知のイベントは、それまでの仮のイベント（ノード `-02`）と別のノード（`-01`）に記録されました。関数は前回読んだ位置をノードごとに持っているので、初めて見るノードのイベントも取りこぼしませんでした。SNS の `NumberOfMessagesPublished` は、この時間帯で 1 でした。

ARP/AI が記録した内容は次のとおりです。

| 項目 | 値 |
|---|---|
| 攻撃の可能性（`anti_ransomware.attack_probability`） | `moderate` |
| 検知の方法（`attack_detected_by`） | `file_analysis` |
| 疑わしいファイル | `.arpx7` のファイル。理由は `High Entropy`。最初の記録は暗号化を始めた 01:58:12 |
| スナップショット | 定期の `Anti_ransomware_periodic_backup` と、攻撃時の `Anti_ransomware_attack_backup`。どちらも `expiry_time` が作成の 20 日後 |

AWS Ops Agent の調査は、「運用者の試験スクリプトが起こした検知で、実際の攻撃ではない」と判定しました。根拠には、CloudTrail の SSM のコマンド履歴（ARP を有効にした時刻、暗号化の時刻、拡張子）と、MCP のツールで読んだ ONTAP の EMS、ARP の状態、スナップショットを挙げています。疑わしいファイルの判定（誤検知にするか、ボリュームを消すか）は、所有者が決めることとして残しました。

### 検知の後の後片付け

AWS Storage Blog の [ARP の記事](https://aws.amazon.com/blogs/storage/protecting-data-using-autonomous-ransomware-protection-on-amazon-fsx-for-netapp-ontap/)によると、攻撃が疑われると ARP のスナップショットはロックされ、誤検知と判定するまで削除できません。この検証では、次の順で片付けました。

| 手順 | 結果 |
|---|---|
| REST の `DELETE /api/security/anti-ransomware/suspects/{volume.uuid}?false_positive=true` | HTTP 400。`false_positive` は `Unexpected argument` |
| CLI パススルーの `POST /api/private/cli/security/anti-ransomware/volume/attack/clear-suspect`（`false_positive: true`） | 受け付けられ、非同期で実行された。その後、疑わしいファイルは 0 件、攻撃の可能性は `none` になった |
| スナップショットの一覧 | 数分後も、攻撃時のスナップショットは `expiry_time` 付きで残っていた |
| Amazon FSx の API の `DeleteVolume`（`SkipFinalBackup=true`） | 約 1 分で削除された。ONTAP 側からもボリュームが消えた |

攻撃時のスナップショットを ONTAP の REST から削除する試験も、2027-01-02 に Multi-AZ のファイルシステムで行いました（ONTAP 9.19.1P4D3、`ap-northeast-1`、各 1 回の観測）。

| 試験 | 結果 |
|---|---|
| 検知したまま（`clear-suspect` なし）で、攻撃時のスナップショットを `DELETE` | HTTP 202 で受け付けられたが、ジョブは失敗した。エラーコード 1638483「このスナップショットは、`anti_ransomware` のジョブの参照スナップショットとして使われている」 |
| `clear-suspect`（`false_positive`）の後に、同じスナップショットを `DELETE`（10:05 と 10:12） | 同じエラーコード 1638483 で失敗した |
| `clear-suspect` の前後の `expiry_time` | 判定前は検知の 20 日後（2027-01-22T09:12:47）。判定後は 2027-01-03T10:06:29（判定の約 24 時間後）に縮んだ |
| `clear-suspect` をしないまま、Amazon FSx の API の `DeleteVolume`（`SkipFinalBackup=true`） | 約 1 分で削除された |

つまり、REST からの個別の削除は判定の前後どちらでも通らず、判定は期限を約 24 時間後に縮めます。ボリュームごとの削除は、判定をしなくても通りました。

fsxadmin の権限は、データ用の SVM に対する `security anti-ransomware volume` 配下がすべて許可されていました。Multi-Admin Verify の状態は、fsxadmin では読めませんでした（HTTP 403）。

### 安全のための設計

| 設計 | 理由 |
|---|---|
| ONTAP が HTTP 401 か 403 を返したら、状態に `auth_failed` を書き、以後の実行は認証情報を送る前に止まる。SNS に 1 通送る | 古いパスワードで 5 分ごとに認証を繰り返すと、fsxadmin がロックされうる |
| 初回の `poll` は基準を記録するだけで送らない | EMS に残っている過去の検知を、配置した時点で通知し直さない |
| TLS は証明書の SHA-256 で固定する | このリポジトリの既存の検証スクリプト（`examples/arp-ems-mail-notification/`）は、証明書の検証を無効にして接続していた。無効にしたままにせず、証明書の取り替えを検出する。管理エンドポイントの証明書は、既定の信頼ストアでは検証できず（curl の検証エラー 19）、AWS が配布するリージョンごとの CA バンドル（`bundle-ap-northeast-1.pem`）では検証できた（2027-01-02、Multi-AZ のファイルシステム、認証情報なしで HTTP 401）。Lambda の配布物は `handler.py` 1 つなので、ここではピン留めを使っている |
| EMS の値は `[A-Za-z0-9_.:@/-]` の 64 文字までに削ってから通知に入れる | ARP の情報には攻撃者が付けたファイル名や拡張子が入りうる。Webhook の本文は AI エージェントが読む |
| Lambda と Scheduler の再試行は 0 回、予約同時実行数は 1 | 1 回の失敗が複数回の認証にならない。状態の書き込みが競合しない |
| 検知 1 件ごとに、削った値を JSON の 1 行でこの関数のロググループに書き、description にロググループ名と `incidentId` を書く | Webhook は title と description しか調査に渡さない。細かい値は、調査がログの検索で読む |
| `generate_test` は `ALLOW_TEST_EVENT` が `true` のときだけ動く | 本番の配置で仮の検知を作れない |

`auth_failed` の動作は、専用の Multi-AZ ファイルシステムで確かめました（[次の節](#multi-az-のフェイルオーバー停止認証の失敗をまたいだ-poll-の結果)）。

この関数は fsxadmin の認証情報を使います。EMS の読み取りだけを許すアカウントは、次の 3 つの方法がどれも拒否され、作れませんでした（2027-01-02、Multi-AZ のファイルシステム、fsxadmin）。

| 方法 | 結果 |
|---|---|
| ONTAP REST の `POST /api/security/roles` | HTTP 403（`not authorized for that command`） |
| CLI パススルーの `security login rest-role create` | HTTP 403 |
| SSH で `security login create -role readonly`（パスワードは対話で入力） | `Error: command failed: not authorized for that command` |

fsxadmin のロールの一覧（`security login role show`）には、これらのコマンドが `all` と出ますが、実行は拒否されました。そのため、Lambda に持たせる認証情報は fsxadmin になり、シークレットへのアクセスを IAM で絞る形になります。

---

### Multi-AZ のフェイルオーバーをまたいだ管理エンドポイントへの読み取り記録

この節は、Lambda ではなく EC2 から読んだ記録です。Lambda で読んだ結果は[次の節](#multi-az-のフェイルオーバー停止認証の失敗をまたいだ-poll-の結果)にあります。別の検証（[EMS 通知の到達範囲のノートの Multi-AZ の節](ems-notifications-stay-in-the-preferred-subnet.md#multi-az-でノードごとに到達した範囲)）が、フェイルオーバーの前後に管理エンドポイントの DNS 名へ fsxadmin で REST を呼び続けた記録を残しています。Multi-AZ で読み取りが続くかについて、その記録が示す範囲を書きます。

条件は次のとおりです。検証日 2026-12-29（UTC）、`ap-northeast-1`、第 1 世代 `MULTI_AZ_1`、1024 GiB。スループット容量を 512 から 256 MBps へ変えてフェイルオーバーを起こし、管理 LIF は 12:54 ごろに `-02` へ、13:06 ごろに `-01` へ戻りました。呼び出し元は Lambda ではなく、優先サブネットの EC2 です。呼んだのは ONTAP REST の CLI パススルー（`/api/private/cli/network/interface` と `/api/private/cli/event/log`）で、このノートの `/api/support/ems/events` ではありません。ONTAP の版はこの日の記録では取っていません。1 回ずつの観測です。

| 観測 | 結果 |
|---|---|
| 読み取り | 12:44〜13:46 の 35 回の記録のすべてで成功した。管理 LIF が動いた直後の 2 回を含む |
| 認証 | HTTP 401 も 403 も出なかった |
| 管理 LIF のないノードのイベント | 管理 LIF が `-01` にあり、イベントが `-02` に記録された 4 回（フェイルオーバーの前）も、管理エンドポイントから読めた |
| 失敗したもの | `event config modify` は、管理 LIF が動いた直後の 2 回、`Node ... on ring "Management" is offline`（HTTP 500）で失敗し、約 2 分以内に通った。停止中のノードを指定した `event notification destination check` も HTTP 500 だった。接続エラーは、この確認で 2 回 |

読み取りは 35 回とも通り、失敗したのは設定の変更と、ノードを指定した確認だけでした。このノートの関数は、HTTP 401 と 403 のときだけ `auth_failed` で止まり、それ以外の HTTP エラーでは読んだ位置を保存せずに終わります（コードを読んだ範囲で、動かしてはいません）。そのため、フェイルオーバーの直後に HTTP 500 が返っても、止まらず、次の読み取りで同じ位置からやり直す設計です。

---

### Multi-AZ のフェイルオーバー、停止、認証の失敗をまたいだ poll の結果

条件は次のとおりです。2027-01-02（UTC）、`ap-northeast-1`、第 1 世代 `MULTI_AZ_1`、1024 GiB、128 MBps、ONTAP 9.19.1P4D3。Lambda は、ファイルシステムのサブネットとは別のサブネットと、スタンバイ側のサブネットの 2 つ（別々の AZ）に置き、2 分ごとに `poll` を実行しました。AWS Ops Agent は、この試験のために新しく作った読み取り専用の権限の Agent Space で、SNS の通知は別のキューにも送って件数を数えました。仮のイベントは `generate_test` と EC2 からの `event generate` で作りました。各 1 回の観測です。

ファイルシステムのセキュリティグループには、Lambda のセキュリティグループからの TCP 443 を許す受信規則が要りました。それがない間は、`fingerprint` が 10 秒で接続タイムアウトになりました。共有の Single-AZ のファイルシステムは、VPC 全体からの通信を許していたので、この規則は要りませんでした。テンプレートの `FileSystemSecurityGroupId` に、ファイルシステムのセキュリティグループを指定すると、この規則を作ります。

| 試験 | 操作と時刻（UTC） | 結果 |
|---|---|---|
| フェイルオーバー | 07:33:21 にスループット容量を 128 から 256 MBps へ変更。EC2 から 10 秒ごとに読んだ管理 LIF は、07:34:28 に `-02` へ、07:46:31 に `-01` へ戻った | 2 分ごとの 07:28〜07:52 の仮のイベント 13 件が、13 件とも 1 回ずつ通知された（重複なし） |
| 失敗した `poll` | 07:34:32 | LIF が動いた約 4 秒後に、管理エンドポイントへの接続が 10 秒でタイムアウトした。失敗はこの 1 回だけで、07:36:23 から成功した |
| 置き換え中のノードのイベント | 07:34:12 に `-01` に記録された 1 件 | `-01` が置き換えられている間は読めず、07:44:23 の `poll` で通知された（10 分 11 秒後）。読んだ位置をノードごとに持つので、失われなかった |
| 止めていた間 | 08:31:51 に予約同時実行数を 0 にして 10 分間止め、08:42:05 に 1 へ戻した。その間に EC2 から 5 件 | 再開後の最初の `poll`（08:42:25）が、止める直前の 1 件と合わせて 6 件を 1 回ずつ通知した |
| 認証の失敗 | 08:46:03 にシークレットを誤ったパスワードにして `poll` | HTTP 401 で `auth_failed` になり、SNS に停止の通知が 1 通出た。2 回目の `poll` は認証情報を送らずに止まった。パスワードを戻して `auth_failed` を消すと、3 回目は通常に戻った。ONTAP へ送った誤った認証は 1 回で、fsxadmin はロックされなかった |

フェイルオーバーの間も、LIF が動いた瞬間の 1 回を除いて、`poll` は成功しました。管理 LIF の動きに合わせて、検知イベントの記録先のノードも変わり（`-02` の間は `-02`、戻ると `-01`）、ノードごとの `index` は別の数列でした。

---

### AWS Ops Agent の料金、同時調査数、トリアージの公開情報

この節は、AWS の公開ページを 2027-01-02 に読んだ内容です。この関数で確かめたことではありません。

| 項目 | 公開ページの記載 | 出典 |
|---|---|---|
| 調査の料金 | エージェントが作業に費やした時間に、1 秒単位で課金される。調査（インシデント対応）は 1 エージェント秒あたり 0.0083 ドル。アイドルや待機の間は課金されない | [AWS Ops Agent の料金](https://aws.amazon.com/ops-agent/pricing/) |
| 無料トライアルとクレジット | AWS Ops Agent を初めて使う利用者には、最初の運用タスクから 2 か月の無料トライアル（月ごとに調査 20 時間まで、など）がある。有料のサポートプランには、前月のサポート料金の一定割合のクレジットがある（Business Support+ 30%、Enterprise Support 75%、Unified Operations 100%） | 同上 |
| 同時調査数 | エージェントスペースあたり 3（既定。引き上げ可） | [クォータ](https://docs.aws.amazon.com/devopsagent/latest/userguide/quotas.html) |
| トリアージ | 新しいインシデントは、作成から 20 分以内の調査と照合され、既存の調査へのリンク、スキップ、新しい調査の開始のいずれかに分かれる。スキップは、スキルで定めた基準に一致したもの | [自律型インシデント対応](https://docs.aws.amazon.com/devopsagent/latest/userguide/production-operations-autonomous-incident-response.html) |

この検証に当てはめると、次のようになります。

- 料金: この検証の調査は、経過時間で 3 分 20 秒から 4 分 28 秒でした。作業時間が経過時間と同じなら、1 回あたり約 1.7 から 2.2 ドルです。請求額ではなく、単価からの計算です。Amazon CloudWatch の `AWS/AIDevOps` の `ConsumedInvestigationTime`（`ap-northeast-1`）には、実際の検知の調査が動いた 2027-01-01 02 時台（UTC）に、合計 254 秒（約 2.1 ドル）が記録されていました。複数の検知を続けた場合の作業時間は、後の節で測っています
- 同時調査数とトリアージ: この関数は、検知イベント 1 件ごとに Webhook を 1 回呼びます。同じ内容の仮のイベントを続けて送ると 1 つの調査にまとまりました（次の節）。実際の検知 3 件でも、20 分以内は 1 つの調査にまとまりました（後の節）

---

### 短い間に複数の検知を送った結果

条件は次のとおりです。2027-01-02（UTC）、`ap-northeast-1`、共有の第 1 世代 `SINGLE_AZ_1`（ONTAP 9.19.1P4D3）、Lambda は別の AZ のサブネットに置きました。Agent Space は、この試験のために新しく作った読み取り専用の権限のもので、汎用の HMAC Webhook を付けています。送ったのは `generate_test` の仮のイベントで、実際の検知ではありません。各 1 回の観測です。

| 操作 | 結果 |
|---|---|
| 05:47:20〜05:47:28 に `generate_test` を 4 回、05:47:53 に `poll` | 1 回の `poll` が 4 件を検出し、Webhook を 4 回呼んだ（すべて HTTP 200） |
| トリアージ | 1 件が調査（INVESTIGATION）として始まり、残り 3 件は作成から約 10 秒で、その調査に「リンク済み」になった |
| 調査 | 05:47:53 に始まり、05:50:58 に完了した（約 3 分 5 秒） |
| CloudWatch の `ConsumedInvestigationTime` | 7 秒と 243 秒で合計 250 秒（約 2.1 ドル）。経過時間より約 35% 長い |
| 17 分 54 秒後（06:05:45）に送った 5 件目 | 完了済みの調査に「リンク済み」になり、調査が再開して 06:06:57 に再び完了した。20 分の照合時間の内側。再開した分は、06:10 の時点の `ConsumedInvestigationTime` に出ていなかった |
| 新しい Agent Space の初回 | 調査とは別に、`SYSTEM_LEARNING` の「Create Agent Space Understanding Skills」が 05:48:11 に自動で始まり、06:04:14 に完了した。`ConsumedInvestigationTime` には出なかった。課金対象かは確認していない（確かめる条件: 請求データで、Agent Space を作った日の AWS Ops Agent の行を、調査の分と比べる） |

この試験の途中で関数を更新し、検知 1 件ごとに、削った値を JSON の 1 行としてこの関数のロググループに書き、Webhook の description にロググループ名と `incidentId` を書くようにしました（`handler.py`）。更新後の 1 件（5 件目）を受けた調査は、`query_cloudwatch_logs` でこの関数のロググループを `incidentId` で検索し、`poll` が記録した行を見つけました。この参照の効果は、次の節の比較で確かめています。

この結果から、検知が続けて出たときの通知は、件数ぶんの調査にならず、20 分以内なら 1 つの調査にまとまることが分かります。実際の検知でも同じでした（次の節）。

---

### 3 つのボリュームの実際の検知と、調査の数、作業時間

条件は、前の節と同じ Multi-AZ のファイルシステムです（2027-01-02、UTC）。3 つのボリューム（4 GiB、ARP/AI 有効）に、前の検証と同じ手順で、ダミーのテキストを書いて 120 秒待ち、`openssl` で暗号化しました。マルウェアは使っていません。暗号化は順に行いました。

| ボリューム | 暗号化の開始 | 検知イベント | `poll` の通知 | Ops Agent |
|---|---|---|---|---|
| arpvol1 | 08:51:30 | 09:03:50（12 分 20 秒後） | 09:04:23 | 調査を開始（09:04:23〜09:15:50） |
| arpvol2 | 08:55:46 | 09:06:52（11 分 6 秒後） | 09:08:23 | 「リンク済み」 |
| arpvol3 | 09:00:01 | 09:12:47（12 分 46 秒後） | 09:14:23 | 「リンク済み」 |

調査は、AWS CloudTrail の SSM の実行履歴から、運用者が暗号化を順に実行した試験だと判断しました。暗号化の時刻がボリュームの順に同じ間隔だったことを、攻撃が広がったのではない根拠に挙げています。攻撃時のスナップショットや疑わしいファイルの一覧は ONTAP でしか読めないとして、調べられなかったことに挙げました。

調査が始まる条件は、20 分の照合時間でした。この日の検知の通知ごとに、新しい調査になったか、リンク済みになったかを、調査の作成時刻から数えると次のとおりです。

| 通知の時刻 | 直前に作られた調査の作成から | 結果 |
|---|---|---|
| 07:28:28 | なし | 新しい調査（最初の 1 件） |
| 07:50:23、08:12:23、08:42:24、09:04:23、09:30:24、09:54:23 | 21 分 55 秒、22 分 00 秒、30 分 00 秒、21 分 59 秒、26 分 00 秒、23 分 59 秒 | どれも新しい調査になった。直前の調査が完了していても同じ |
| 20 件（07:30〜07:48 の 10 件、07:52〜08:06 の 3 件、08:42 の 5 件、09:08 と 09:14 の 2 件） | 1 分 55 秒〜19 分 56 秒、2〜16 分、同じ秒、3 分 59 秒と 9 分 59 秒 | すべて「リンク済み」になった。完了したあとの調査にリンクされたときも、調査は再開して再び完了した |

リンクされた通知ごとに、調査は作業を再開しました。CloudWatch の `ConsumedInvestigationTime` を 10 分ごとに合計すると、次のようになりました。

| 場面 | 作業時間の目安 |
|---|---|
| リンクがない調査 1 件 | 243〜349 秒（約 2.0〜2.9 ドル） |
| 20 分の間に 10 件が、時間をあけてリンクされた調査（07:28〜07:49） | 約 950 秒（約 7.9 ドル） |
| 3 件が、時間をあけてリンクされた調査（07:50〜08:07） | 約 430 秒（約 3.6 ドル） |
| 同じ秒に 5 件がリンクされた調査（08:42〜08:46） | 約 290 秒（約 2.4 ドル） |
| 2 件が、時間をあけてリンクされた調査（09:04〜09:15） | 約 490 秒（約 4.1 ドル） |
| この日の合計（調査 7 件、リンク 20 件、07:28〜09:57） | 3,065 秒（約 25.4 ドル。Ops Agent の標準単価での計算） |

Cost Explorer の `AWSDevOpsAgent` には、調査、オンデマンド、評価の使用量が時間で出ていて（2026-12-31 に調査 0.468 時間、2027-01-01 に合計 0.086 時間）、`UnblendedCost` はどちらの日も 0 でした。0 の理由（無料トライアルか、クレジットか）は確認していません（確かめる条件: Billing のクレジットの画面で、AWS Ops Agent のクレジットの適用を見る）。

リンクが増えると作業時間が増えるので、関数に、Webhook を呼ぶ間隔を空ける設定（`WEBHOOK_COOLDOWN_MINUTES`、テンプレートの `WebhookCooldownMinutes`、既定 20）を足しました。Webhook のあと、この分の間に出た検知は SNS だけに送り、次の Webhook の description に、SNS だけで送った件数を書きます。

| 試験（09:28〜09:54、UTC） | 結果 |
|---|---|
| 3 分おきに 8 件の検知を送った（09:28:35〜09:49:35） | Webhook は最初の 1 件（HTTP 200）だけで、残り 7 件は SNS だけになった。調査は 1 件（09:30:24〜09:34:53）で、作業時間は 319 秒（約 2.6 ドル）。同じ間隔で 10 件リンクされた前の例（約 950 秒）の約 3 分の 1 |
| 20 分が過ぎたあとの 1 件（09:54:06） | 新しい調査になった。作業時間は 243 秒（約 2.0 ドル） |

この設定には、Webhook を送らなかった検知が、その後に検知が出ない限り、Ops Agent に渡らないという限界があります。09:49:35 の 8 件目は、20 分の経過の数秒前に `poll` が走ったため、Webhook を送らず、次の検知の description に件数だけが入りました。SNS には全件が届いています。

### description のロググループの参照の効果

前の節の 2 つの調査を比べました。どちらも、ロググループに同じ形の行があり、調査の作成から 20 分以上あいています（09:30:24 と 09:54:23）。

| 項目 | 参照あり（09:30:24） | 参照なし（`LOG_REFERENCE=false`、09:54:23） |
|---|---|---|
| ロググループへの最初の検索 | 開始の 20 秒後。`incidentId` で絞った | 開始の 48 秒後。`START`、`END`、`REPORT` 以外の全行を時刻順に読んだ |
| ツール呼び出しの数 | 37 回 | 26 回 |
| 調査の経過時間、作業時間 | 4 分 6 秒、319 秒 | 3 分 1 秒、243 秒 |
| 結論 | 仮のイベントによる検知で、実際の攻撃ではない | 同じ |

参照の有無にかかわらず、Ops Agent は関数のロググループを自分で見つけて読みました。参照は、最初の検索を早め、`incidentId` で絞らせましたが、結論は変わらず、作業時間はかえって長くなりました（各 1 回の観測）。

---

### SNS のメール配信

条件は次のとおりです。2027-01-02（UTC）、`ap-northeast-1`、この検証用に作った SNS トピック 1 つに、Google Workspace のメールアドレス 1 つを購読させました（各 1 回の観測）。関数ではなく `aws sns publish` で、関数と同じ形の件名（`ARP/AI detection on <ファイルシステム ID>`）と JSON の本文を、60 秒おきに 3 回発行しました。

| 項目 | 結果 |
|---|---|
| 購読の確認 | 購読の要求から約 1 分で確認メールが届いた。メールのリンクは確認ボタンの画面を開くだけで、ボタンを押すまで購読は `PendingConfirmation` のまま。押した後に発行を始めた |
| 3 回の発行 | 3 通とも、受信トレイに届いた。件名と JSON の本文は、そのまま表示された。本文の末尾に、購読の解除リンクが付く |
| 発行から受信までの時間 | 1 通目は、発行の応答が 12:32:51、受信側の `Received` が 12:32:52 で、約 1 秒。2 通目と 3 通目は、受信トレイの表示（分単位）が発行と同じ分だった |

SNS のメール購読は、購読の確認に受け取る人の操作が 1 回要ります。ポーラーのトピックに運用者のメールを購読させるときは、先にこの確認を済ませます。

---

### 通知（push）と読み取り（pull）の選び方

| 観点 | EMS の通知（push） | EMS の読み取り（pull、このノート） |
|---|---|---|
| 置く場所 | 優先サブネットにリレーかプロキシ。Multi-AZ では両方のサブネット | 管理エンドポイントへ HTTPS で接続できる任意のサブネット |
| 検知から通知までの時間 | EMS が送る時点 | 読み取りの間隔（この検証では最大 5 分）が加わる |
| 認証情報 | ONTAP 側の設定だけで、AWS 側に持たない | 関数が ONTAP の認証情報を持つ。fsxadmin で作れる読み取り専用のロールはなく（REST、CLI パススルー、SSH のどれも拒否）、この関数は fsxadmin を使う |
| 管理エンドポイントの負荷 | なし | 読み取りの間隔ごとに 1 回の REST 呼び出し |
| フェイルオーバー | 通知先の切り替えが要る（[EMS 通知の到達範囲のノート](ems-notifications-stay-in-the-preferred-subnet.md)） | 管理エンドポイントの DNS 名で読む。この関数も、Multi-AZ のフェイルオーバーの前後で読み取れた。管理 LIF の移動から 4 秒後の 1 回はタイムアウトし、次の `poll` で回復した（[この節](#multi-az-のフェイルオーバー停止認証の失敗をまたいだ-poll-の結果)） |

すでに優先サブネットにリレーがあり、数分の遅れも避けたいなら push が合います。優先サブネットに受け手を置けない、または Multi-AZ の切り替えを運用で持ちたくないなら pull が合います。

---

### 測っていないこと

| 測っていないこと | 理由 | 確かめる条件 |
|---|---|---|
| `UnblendedCost` が 0 だった理由 | 請求のクレジットの画面を読んでいない | Billing のクレジットの画面で、AWS Ops Agent のクレジットの適用を見る |
| Agent Space の作成直後に自動で動く `SYSTEM_LEARNING` が課金対象か | 請求データの内訳に、この作業の行がない | Agent Space を作った日の AWS Ops Agent の使用量を、調査の分と比べる |
| 第 2 世代と第 3 世代のファイルシステムでの `poll` | 第 1 世代だけで試した（Issue #625 で追跡） | 各世代のファイルシステムで、同じ手順の `fingerprint`、`poll`、`generate_test` を実行する |

### 自分の環境で検証をなぞる手順

1. `examples/arp-ems-pull-ops-agent/deploy.sh` で、優先サブネットと別のサブネットにスタックを作る。
2. `fingerprint` で証明書の SHA-256 を読み、`TLS_SHA256` を入れて作り直す。
3. `inspect` で、EMS の通知先が仮のイベントを他へ配信しないことを確かめる。
4. `ALLOW_TEST_EVENT=true` で `poll`、`generate_test`、`poll` の順に実行し、SNS の MessageId と Webhook の HTTP 200 を見る。
5. AWS Ops Agent の Web アプリで調査の結論を読み、`ALLOW_TEST_EVENT` を `false` に戻す。
6. 試験が終わったらスタックを削除する。VPC 内の Lambda は、ネットワークインターフェースの解放に数十分かかることがあります。

---

### 関連

- [EMS 通知は優先サブネットの外へ直接は出ない](ems-notifications-stay-in-the-preferred-subnet.md) — push の経路と制約
- [EMS の経路とユースケース](ems-event-routes-by-use-case.md) — EMS を読む方法と送る方法の一覧
- [ARP/AI の検知を通知する EMS イベント](../../data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md) — `callhome.arw.activity.seen` を使う理由
- [AWS Ops Agent による読み取り専用レビュー](devops-agent-reviews-fsx-for-ontap-read-only.md) — Agent Space の作り方と、回答を API の事実と突き合わせる手順
