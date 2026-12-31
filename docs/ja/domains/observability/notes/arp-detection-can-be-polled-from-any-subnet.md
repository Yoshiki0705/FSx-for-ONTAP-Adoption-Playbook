---
title: ARP/AI の検知は、EMS を読みに行く Lambda で優先サブネットの外から通知でき、初動の調査を AWS Ops Agent に任せられる
lifecycle: [design, build, operate]
domains: [observability, data-protection]
evidence: verified
verified_on: 2026-12-31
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
- 同じ構成を作り直すための CloudFormation テンプレートと関数（[`examples/arp-ems-pull-ops-agent/`](../../../../../examples/arp-ems-pull-ops-agent/README.md)）

## このノートが答えないこと

- ARP/AI の実際の検知で通知されるか。試したのは `event generate` で作った仮のイベントだけです（確かめる条件は[測っていないこと](#測っていないこと)の表）
- Multi-AZ のフェイルオーバー中に読み取りが続くか（確かめる条件は[測っていないこと](#測っていないこと)の表）
- AWS Ops Agent の調査 1 回あたりの料金（確かめる条件は[測っていないこと](#測っていないこと)の表）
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

### 安全のための設計

| 設計 | 理由 |
|---|---|
| ONTAP が HTTP 401 か 403 を返したら、状態に `auth_failed` を書き、以後の実行は認証情報を送る前に止まる。SNS に 1 通送る | 古いパスワードで 5 分ごとに認証を繰り返すと、fsxadmin がロックされうる |
| 初回の `poll` は基準を記録するだけで送らない | EMS に残っている過去の検知を、配置した時点で通知し直さない |
| TLS は証明書の SHA-256 で固定する | このリポジトリの既存の検証スクリプト（`examples/arp-ems-mail-notification/`）は、証明書の検証を無効にして接続していた。無効にしたままにせず、証明書の取り替えを検出する。管理エンドポイントの証明書が既定の信頼ストアで検証できるかは確かめていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |
| EMS の値は `[A-Za-z0-9_.:@/-]` の 64 文字までに削ってから通知に入れる | ARP の情報には攻撃者が付けたファイル名や拡張子が入りうる。Webhook の本文は AI エージェントが読む |
| Lambda と Scheduler の再試行は 0 回、予約同時実行数は 1 | 1 回の失敗が複数回の認証にならない。状態の書き込みが競合しない |
| `generate_test` は `ALLOW_TEST_EVENT` が `true` のときだけ動く | 本番の配置で仮の検知を作れない |

`auth_failed` の動作は、共有の検証用ファイルシステムの fsxadmin をロックするおそれがあるため、実機では試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 通知（push）と読み取り（pull）の選び方

| 観点 | EMS の通知（push） | EMS の読み取り（pull、このノート） |
|---|---|---|
| 置く場所 | 優先サブネットにリレーかプロキシ。Multi-AZ では両方のサブネット | 管理エンドポイントへ HTTPS で接続できる任意のサブネット |
| 検知から通知までの時間 | EMS が送る時点 | 読み取りの間隔（この検証では最大 5 分）が加わる |
| 認証情報 | ONTAP 側の設定だけで、AWS 側に持たない | 関数が ONTAP の認証情報を持つ。fsxadmin より狭いロールは試していない |
| 管理エンドポイントの負荷 | なし | 読み取りの間隔ごとに 1 回の REST 呼び出し |
| フェイルオーバー | 通知先の切り替えが要る（[EMS 通知の到達範囲のノート](ems-notifications-stay-in-the-preferred-subnet.md)） | 管理エンドポイントの DNS 名で読む。フェイルオーバー中の挙動は測っていない（確かめる条件は[測っていないこと](#測っていないこと)の表） |

すでに優先サブネットにリレーがあり、数分の遅れも避けたいなら push が合います。優先サブネットに受け手を置けない、または Multi-AZ の切り替えを運用で持ちたくないなら pull が合います。

---

### 測っていないこと

| 測っていないこと | 理由 | 確かめる条件 |
|---|---|---|
| ARP/AI の実際の検知での通知 | 時間（検知まで 8〜17 分かかり、暗号化の準備が要る） | 検証用のボリュームで ARP を有効にし、ダミーデータを暗号化して、`callhome.arw.activity.seen` が次の `poll` で通知されるかを見る |
| Multi-AZ のフェイルオーバー中の読み取り | 範囲外（Single-AZ だけで試した） | Multi-AZ のファイルシステムでフェイルオーバーを起こし、その間と直後の `poll` の結果と、間に出たイベントの取りこぼしを見る |
| `auth_failed` の動作 | 共有の fsxadmin をロックするおそれ | 専用のファイルシステムか、読み取り専用の ONTAP ユーザーで、誤ったパスワードを 1 回だけ与える |
| SNS のメール配信 | 範囲外（購読を作っていない） | トピックにメールを購読させ、2 回目の `poll` のあとに受信を見る |
| AWS Ops Agent の調査 1 回あたりの料金 | 料金ページを取得できなかった | 請求データで、調査を実行した日の AWS Ops Agent の行を見る |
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
