---
title: ARP/AI の検知は、EMS を読みに行く Lambda で優先サブネットの外から通知でき、初動の調査を AWS Ops Agent に任せられる
lifecycle: [design, build, operate]
domains: [observability, data-protection]
evidence: verified
verified_on: 2027-01-01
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
- 同じ構成を作り直すための CloudFormation テンプレートと関数（[`examples/arp-ems-pull-ops-agent/`](../../../../../examples/arp-ems-pull-ops-agent/README.md)）

## このノートが答えないこと

- 誤検知と判定しないまま、攻撃時のスナップショットが残ったボリュームを削除できるか（確かめる条件は[測っていないこと](#測っていないこと)の表）
- Multi-AZ のフェイルオーバーをまたいで、別のサブネットの Lambda が `/api/support/ems/events` を読み続けられるか。別の検証の記録は[この節](#multi-az-のフェイルオーバーをまたいだ管理エンドポイントへの読み取り記録)にあり、Lambda での確かめる条件は[測っていないこと](#測っていないこと)の表にあります
- AWS Ops Agent の調査の実際の請求額と、互いに関連のない検知を続けて送ったときの調査の数。単価、同時調査数、トリアージの規則は、[公開情報の節](#aws-ops-agent-の料金同時調査数トリアージの公開情報)にあります。残りの確かめる条件は[測っていないこと](#測っていないこと)の表にあります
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

fsxadmin の権限は、データ用の SVM に対する `security anti-ransomware volume` 配下がすべて許可されていました。Multi-Admin Verify の状態は、fsxadmin では読めませんでした（HTTP 403）。

### 安全のための設計

| 設計 | 理由 |
|---|---|
| ONTAP が HTTP 401 か 403 を返したら、状態に `auth_failed` を書き、以後の実行は認証情報を送る前に止まる。SNS に 1 通送る | 古いパスワードで 5 分ごとに認証を繰り返すと、fsxadmin がロックされうる |
| 初回の `poll` は基準を記録するだけで送らない | EMS に残っている過去の検知を、配置した時点で通知し直さない |
| TLS は証明書の SHA-256 で固定する | このリポジトリの既存の検証スクリプト（`examples/arp-ems-mail-notification/`）は、証明書の検証を無効にして接続していた。無効にしたままにせず、証明書の取り替えを検出する。管理エンドポイントの証明書が既定の信頼ストアで検証できるかは確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| EMS の値は `[A-Za-z0-9_.:@/-]` の 64 文字までに削ってから通知に入れる | ARP の情報には攻撃者が付けたファイル名や拡張子が入りうる。Webhook の本文は AI エージェントが読む |
| Lambda と Scheduler の再試行は 0 回、予約同時実行数は 1 | 1 回の失敗が複数回の認証にならない。状態の書き込みが競合しない |
| 検知 1 件ごとに、削った値を JSON の 1 行でこの関数のロググループに書き、description にロググループ名と `incidentId` を書く | Webhook は title と description しか調査に渡さない。細かい値は、調査がログの検索で読む |
| `generate_test` は `ALLOW_TEST_EVENT` が `true` のときだけ動く | 本番の配置で仮の検知を作れない |

`auth_failed` の動作は、共有の検証用ファイルシステムの fsxadmin をロックするおそれがあるため、実機では試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### Multi-AZ のフェイルオーバーをまたいだ管理エンドポイントへの読み取り記録

この節は、pull の Lambda を Multi-AZ で動かした結果ではありません。別の検証（[EMS 通知の到達範囲のノートの Multi-AZ の節](ems-notifications-stay-in-the-preferred-subnet.md#multi-az-でノードごとに到達した範囲)）が、フェイルオーバーの前後に管理エンドポイントの DNS 名へ fsxadmin で REST を呼び続けた記録を残しています。Multi-AZ で読み取りが続くかについて、その記録が示す範囲を書きます。

条件は次のとおりです。検証日 2026-12-29（UTC）、`ap-northeast-1`、第 1 世代 `MULTI_AZ_1`、1024 GiB。スループット容量を 512 から 256 MBps へ変えてフェイルオーバーを起こし、管理 LIF は 12:54 ごろに `-02` へ、13:06 ごろに `-01` へ戻りました。呼び出し元は Lambda ではなく、優先サブネットの EC2 です。呼んだのは ONTAP REST の CLI パススルー（`/api/private/cli/network/interface` と `/api/private/cli/event/log`）で、このノートの `/api/support/ems/events` ではありません。ONTAP の版はこの日の記録では取っていません。1 回ずつの観測です。

| 観測 | 結果 |
|---|---|
| 読み取り | 12:44〜13:46 の 35 回の記録のすべてで成功した。管理 LIF が動いた直後の 2 回を含む |
| 認証 | HTTP 401 も 403 も出なかった |
| 管理 LIF のないノードのイベント | 管理 LIF が `-01` にあり、イベントが `-02` に記録された 4 回（フェイルオーバーの前）も、管理エンドポイントから読めた |
| 失敗したもの | `event config modify` は、管理 LIF が動いた直後の 2 回、`Node ... on ring "Management" is offline`（HTTP 500）で失敗し、約 2 分以内に通った。停止中のノードを指定した `event notification destination check` も HTTP 500 だった。接続エラーは、この確認で 2 回 |

読み取りは 35 回とも通り、失敗したのは設定の変更と、ノードを指定した確認だけでした。このノートの関数は、HTTP 401 と 403 のときだけ `auth_failed` で止まり、それ以外の HTTP エラーでは読んだ位置を保存せずに終わります（コードを読んだ範囲で、動かしてはいません）。そのため、フェイルオーバーの直後に HTTP 500 が返っても、止まらず、次の読み取りで同じ位置からやり直す設計です。

この記録が答えていないことは次のとおりです。Lambda が別のサブネットから読めるか、`/api/support/ems/events` が同じ挙動か、管理 LIF が動いている間に出た ARP の検知が取りこぼされないか。確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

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

- 料金: この検証の調査は、経過時間で 3 分 20 秒から 4 分 28 秒でした。作業時間が経過時間と同じなら、1 回あたり約 1.7 から 2.2 ドルです。請求額ではなく、単価からの計算です。Amazon CloudWatch の `AWS/AIDevOps` の `ConsumedInvestigationTime`（`ap-northeast-1`）には、実際の検知の調査が動いた 2027-01-01 02 時台（UTC）に、合計 254 秒（約 2.1 ドル）が記録されていました。その時間帯の調査がこの 1 件だけだったかは、照合していません（確かめる条件は[測っていないこと](#測っていないこと)の表）
- 同時調査数とトリアージ: この関数は、検知イベント 1 件ごとに Webhook を 1 回呼びます。同じ内容の仮のイベントを続けて送ると 1 つの調査にまとまりました（次の節）。互いに関連のない検知では、別々の調査になりえます（確かめる条件は[測っていないこと](#測っていないこと)の表）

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

この試験の途中で関数を更新し、検知 1 件ごとに、削った値を JSON の 1 行としてこの関数のロググループに書き、Webhook の description にロググループ名と `incidentId` を書くようにしました（`handler.py`）。更新後の 1 件（5 件目）を受けた調査は、`query_cloudwatch_logs` でこの関数のロググループを `incidentId` で検索し、`poll` が記録した行を見つけました。ただ、最初の調査も、参照がないまま同じロググループを自分で見つけていました。参照の効果だけを切り分けた試験は、していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

この結果から、検知が続けて出たときの通知は、件数ぶんの調査にならず、20 分以内なら 1 つの調査にまとまることが分かります。ただし、これは同じ内容の仮のイベントの結果です。

---

### 通知（push）と読み取り（pull）の選び方

| 観点 | EMS の通知（push） | EMS の読み取り（pull、このノート） |
|---|---|---|
| 置く場所 | 優先サブネットにリレーかプロキシ。Multi-AZ では両方のサブネット | 管理エンドポイントへ HTTPS で接続できる任意のサブネット |
| 検知から通知までの時間 | EMS が送る時点 | 読み取りの間隔（この検証では最大 5 分）が加わる |
| 認証情報 | ONTAP 側の設定だけで、AWS 側に持たない | 関数が ONTAP の認証情報を持つ。fsxadmin より狭いロールは試していない |
| 管理エンドポイントの負荷 | なし | 読み取りの間隔ごとに 1 回の REST 呼び出し |
| フェイルオーバー | 通知先の切り替えが要る（[EMS 通知の到達範囲のノート](ems-notifications-stay-in-the-preferred-subnet.md)） | 管理エンドポイントの DNS 名で読む。Multi-AZ の別の検証では、フェイルオーバーの前後も読み取りが成功した（[この節](#multi-az-のフェイルオーバーをまたいだ管理エンドポイントへの読み取り記録)）。この関数での確認は未了（確かめる条件は[測っていないこと](#測っていないこと)の表） |

すでに優先サブネットにリレーがあり、数分の遅れも避けたいなら push が合います。優先サブネットに受け手を置けない、または Multi-AZ の切り替えを運用で持ちたくないなら pull が合います。

---

### 測っていないこと

| 測っていないこと | 理由 | 確かめる条件 |
|---|---|---|
| 誤検知と判定しないまま、攻撃時のスナップショットが残ったボリュームを削除できるか | 範囲外（共有のファイルシステムで削除できない状態を作らないため、判定を先にした） | 専用のファイルシステムで検知を起こし、`clear-suspect` をせずに `DeleteVolume` を呼び、応答とライフサイクルを見る |
| 攻撃時のスナップショットの `expiry_time` がロックの期限か | 時間 | 誤検知と判定する前後で、そのスナップショットを ONTAP から削除して、応答を比べる |
| Multi-AZ のフェイルオーバーをまたいだ、この関数の `poll` | 範囲外（この関数は Single-AZ だけで試した。Multi-AZ の読み取りは別の検証の記録だけ） | Multi-AZ のファイルシステムで、別のサブネットの Lambda を 2 分ごとに動かし、スループット容量の変更でフェイルオーバーとフェイルバックを起こして、その間と直後の `poll` の結果を見る（計画と費用の見積りは Issue #656） |
| フェイルオーバー中に出た ARP の検知の取りこぼし | 範囲外 | 上の検証の途中で `event generate` を管理 LIF の移動の前後に出し、SNS に届いた件数と比べる |
| `poll` を止めていた間のイベントの通知 | 範囲外 | `poll` を 10 分止め、その間に `event generate` で数件出して再開し、SNS の件数を見る |
| `auth_failed` の動作 | 共有の fsxadmin をロックするおそれ | 専用のファイルシステムか、読み取り専用の ONTAP ユーザーで、誤ったパスワードを 1 回だけ与える |
| SNS のメール配信 | 範囲外（購読を作っていない） | トピックにメールを購読させ、2 回目の `poll` のあとに受信を見る |
| AWS Ops Agent の調査の実際の請求額 | 請求データを読んでいない（単価は公開ページで確認済み） | 請求データで、調査を実行した日の AWS Ops Agent の行を見て、CloudWatch の `ConsumedInvestigationTime` と、調査ごとの作業時間に突き合わせる |
| 互いに関連のない検知を続けて送ったときの調査の数と同時調査数（既定 3） | 範囲外（同じ内容の仮のイベントだけ送った） | 別々のボリュームと別のノードで実際の ARP/AI の検知を起こして続けて送り、調査の数と各インシデントの判定（リンク、スキップ、続行）を見る |
| 20 分を超えて 2 回目の検知を送ったとき | 範囲外（17 分 54 秒後の 1 回だけ試した） | 最初の調査の 20 分後より後に `generate_test` と `poll` を実行し、新しい調査になるかを見る |
| description のロググループの参照の効果 | 範囲外（参照がなくても、最初の調査は同じロググループを見つけた） | ロググループが見つかりにくい構成（別のアカウントのログなど）で、参照がある場合とない場合を 1 回ずつ調べる |
| 管理エンドポイントの証明書を既定の信頼ストアで検証できるか | 範囲外（ピン留めで足りた） | 関数の TLS を既定の検証に切り替え、`fingerprint` と同じ接続が証明書の検証で失敗するかを見る |
| fsxadmin より狭い ONTAP のロール | 時間 | `/api/support/ems/events` の読み取りだけを許すロールを作り、`poll` が通り、`generate_test` が拒否されるかを見る |

---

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
