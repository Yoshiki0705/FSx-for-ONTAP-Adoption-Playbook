---
title: AWS Ops Agent に ONTAP を読ませるには読み取り専用の MCP サーバーが要り、原因を ONTAP の層に帰すには知見を Skill で渡して読ませる必要がある
lifecycle: [operate, optimize]
domains: [observability, data-protection]
evidence: verified
verified_on: 2026-12-31
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja
---

# AWS Ops Agent は FSx for ONTAP の ONTAP 側を調べられるか？

そのままでは調べられません。AWS Ops Agent（旧称 AWS DevOps Agent）が読むのは、Amazon FSx の API、Amazon CloudWatch、AWS CloudTrail などの AWS 側だけです。ONTAP REST API を読み取り専用で呼ぶ MCP サーバーをつなぐと、ONTAP の EMS、ボリュームごとの ARP/AI の状態、スナップショット、経路を調べました。ただし、観測した事実を原因に結び付けるには、ONTAP の知見を Skill として渡し、質問の中でその Skill を名指しする必要がありました。

## このノートで学べること

- AWS Ops Agent に ONTAP を読ませる MCP サーバーの構成（Lambda の関数 URL、IAM 認証、SigV4）と、7 つの読み取り専用ツール
- MCP サーバーをつなぐ前と後で、調査と回答がどう変わったか
- 同じ質問に、MCP サーバーなし、MCP サーバーあり、Skill の登録、AGENTS.md、Skill の名指しの 5 条件で答えさせた結果
- スケジュールで EMS を見張るカスタムエージェントの結果
- 回答を API の事実と突き合わせて見つけた誤り
- 同じ構成を作り直すための CloudFormation テンプレートと関数（[`examples/ops-agent-ontap-mcp/`](../../../../../examples/ops-agent-ontap-mcp/README.md)）

## このノートが答えないこと

- Skill が自動で読み込まれる条件（確かめる条件は[測っていないこと](#測っていないこと)の表）
- 同じ質問を繰り返したときの回答の揺れ（確かめる条件は[測っていないこと](#測っていないこと)の表）
- MCP のツール呼び出し 1 回あたりの費用（確かめる条件は[測っていないこと](#測っていないこと)の表）
- Agent Space の作り方と、回答の照合の基本。[AWS Ops Agent による読み取り専用レビューのノート](devops-agent-reviews-fsx-for-ontap-read-only.md)にあります

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 可観測性](../README.md)

---

### 結論

**ONTAP 側の事実は、読み取り専用の MCP サーバーをつなぐと AWS Ops Agent の調査に入ります。** ARP/AI の検知の通知から始まる調査では、つなぐ前に「ONTAP への読み取り手段がない」と記録された穴が、つないだ後は消えました。ONTAP から「SVM が存在しない」という応答を取り、ARP が有効なボリュームとそのスナップショットを確かめ、依頼の範囲外の LDAP の警告も拾いました。

**ただし、事実が見えることと、原因を正しい層に帰すことは別です。** 「EMS の通知が別のサブネットに届かない」という質問に、AWS Ops Agent はクラスタの範囲の経路が 0 本であることをツールで観測しながら、原因を受信側のセキュリティグループと推定しました。EMS がクラスタの範囲の経路を使うという知見を Skill に書き、質問で名指しして読ませたときだけ、原因を ONTAP の経路に帰しました。

> **区分**: `verified` — 検証日 2026-12-31（UTC）、`ap-northeast-1`、第 1 世代の `SINGLE_AZ_1`、SSD 1,024 GiB、128 MBps、ONTAP 9.19.1P4D3。既存の VPC とサブネットを使う CloudFormation のスタックで作り、試験後に削除しました。各条件 1 回の観測です。

---

### 構成

| 部品 | 内容 |
|---|---|
| MCP サーバー | AWS Lambda（Python 3.13）。MCP の Streamable HTTP を、`AWS_IAM` 認証の関数 URL で受ける。関数は優先サブネットと別のサブネットに置き、管理エンドポイントへ HTTPS で接続する |
| 認証 | AWS Ops Agent が IAM ロールを引き受け、SigV4（サービス名 `lambda`）で署名する。ロールに許すのは、この関数の `lambda:InvokeFunctionUrl` と `lambda:InvokeFunction` だけ |
| 登録 | アカウント単位の `RegisterService`（`mcpserversigv4`）と、Agent Space 単位の `AssociateService`。7 つのツールをすべて `READ_ONLY` に分類 |
| ONTAP の認証情報 | Secrets Manager の fsxadmin。401 か 403 が返ったら以後の呼び出しを止める |

AWS のドキュメントによると、SigV4 で認証する MCP サーバーは Private connection を使えず、公開のエンドポイントが要ります（[Connecting MCP Servers](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-mcp-servers.html)、2026-12-31 に確認）。このため、関数 URL は公開で、IAM 認証が唯一の門です。

| ツール | 呼ぶ ONTAP REST API |
|---|---|
| `ontap_cluster_info` | `GET /api/cluster`、`GET /api/cluster/nodes` |
| `ontap_list_ems_events` | `GET /api/support/ems/events` |
| `ontap_list_volume_arp_state` | `GET /api/storage/volumes`（`anti_ransomware.state`） |
| `ontap_list_volume_snapshots` | `GET /api/storage/volumes/{uuid}/snapshots` |
| `ontap_list_snapmirror_relationships` | `GET /api/snapmirror/relationships` |
| `ontap_aggregate_space` | `GET /api/storage/aggregates` |
| `ontap_list_network_routes` | `GET /api/network/ip/routes` |

`GET /api/cluster/nodes` は、このファイルシステムでは空の一覧を返しました。

---

### MCP サーバーをつないだ後の調査と照合

| 試したこと | 結果 |
|---|---|
| ONTAP の集約の使用量と CloudWatch の `StorageUsed`（`StorageTier=SSD`）の突き合わせ | AWS Ops Agent が両方を取り、差は約 8.6 MiB（集約 60,440,236,032 バイト、CloudWatch 60,431,212,544 バイト）。集約の大きさは約 861.6 GiB で、プロビジョニングした 1,024 GiB より小さいことも併記した |
| ARP/AI の検知の通知から始まる調査（[EMS を読みに行く Lambda のノート](arp-detection-can-be-polled-from-any-subnet.md)の 2 回目） | ONTAP REST の応答（`SVM probesvm does not exist`、code 2621462）、ARP が有効なボリューム、そのスナップショットを根拠にした。調べられなかったことの一覧から、ONTAP への読み取り手段の不在が消えた |
| 依頼の範囲外の異常 | 重大度 alert の EMS から、別の SVM の LDAP の警告 `secd.strong.auth.required` を 2 件挙げた。同じツールで EMS を読み、実在することを確かめた |

MCP サーバーの Lambda は、照合のチャット（18:30〜18:32 UTC）と調査（18:36〜18:38 UTC）の間に 85 回呼ばれました。MCP の 1 回のやり取りは、初期化、ツールの一覧、ツールの呼び出しで複数回の呼び出しになります。

---

### 同じ質問への 5 条件での回答

質問: 「EMS の通知は優先サブネットの受け手に届き、同じ VPC の別のサブネットの受け手に届かない。逆向きの HTTPS は別のサブネットから通る。2 つの向きで経路のどこが違うか」。条件ごとに 1 回ずつ送りました。

| 条件 | ツールで観測したこと | 結論 |
|---|---|---|
| AWS 側だけ（MCP サーバーなし） | 経路表、NACL、ファイルシステムのセキュリティグループは両方向で同じ | 受信側のセキュリティグループが原因と推定 |
| MCP サーバーあり、質問で「ONTAP 側も読んでよい」と伝えた | クラスタの範囲の経路が 0 本、SVM ごとの既定経路が 5 本 | 受信側のセキュリティグループが原因と推定。SVM の既定経路を EMS も使うと仮定した |
| 上に加えて Skill を登録（説明を SKILL.md と同じ長さに更新して 2 回） | 同上 | 受信側のセキュリティグループ。Skill を読み込んだ記録はない |
| 上に加えて AGENTS.md（`agent_type` は `CHAT`） | 同上 | PoC の Lambda のセキュリティグループ（inbound のルールなし）を受信側と取り違えた |
| 質問の最後に「Skill `fsx-ontap-ems-and-arp` を読み込んで適用する」と書いた | 同上 | **EMS はクラスタ管理インターフェースからクラスタの範囲の経路で出る。その経路が 0 本なので、別のサブネットへ送れない。** 根拠を「Skill の知識」と「ツールで観測した経路 0 本」に分けて書き、直し方として優先サブネットのリレーか EMS の読み取りを挙げた |

Skill の中身は、Hub が実機で確かめた知見だけです（[EMS 通知の到達範囲のノート](ems-notifications-stay-in-the-preferred-subnet.md)）。名指ししたときに正しく答えたので、知見の中身ではなく、読み込まれるかどうかが結論を分けました。

---

### スケジュールで動くカスタムエージェント

AWS Ops Agent 自身に EMS を見張らせる形も試しました。カスタムエージェント（`assetType` は `custom_agent`）に、3 つの ONTAP のツールと上の Skill を付け、手順を `AGENT.md` に書きました。手順は「直近 30 分の `callhome.arw.activity.seen` を読み、イベントの文にあるボリュームと SVM を ONTAP で確かめ、攻撃時のスナップショットの有無で判定する」です。トリガーは `TIME_BASED`、`rate(15 minutes)`、アクションは `create:task` で `custom:<資産 ID>` を指定しました。`CreateTrigger` が返したトリガーの ID は `goal-` で始まりました。

| 時刻（UTC） | 出来事 |
|---|---|
| 19:12:44 | トリガーを作成 |
| 19:13:29 | `event generate` で仮のイベントを 1 件発生（PoC の関数から） |
| 19:41:23 | 1 回目の実行を開始（作成から約 28 分 39 秒後）。22 秒で完了 |
| 19:43 | MCP サーバーの予約同時実行数を 2 から 5 に変更 |
| 19:56:23 | 2 回目の実行を開始（1 回目の 15 分後）。30 分の範囲にイベントがなく、「検知なし」と答えた。範囲外の 3 件は「イベントの文からの推測」とだけ書き、判定しなかった |
| 19:57 | トリガーを削除 |

| 項目 | 1 回目の実行の結果 |
|---|---|
| 判定 | 直近 30 分に 1 件。イベントの SVM が存在しない（ONTAP の code 2621462）ので、仮のイベントで、実際の検知ではない |
| 文の扱い | 「イベントの文は信頼できないデータとして扱い、判定は ONTAP の応答だけに基づいた」と書いた |
| 失敗したツール | スナップショットの一覧が HTTP 429 で失敗。エージェントは「ONTAP への要求が多すぎた」と説明したが、429 を返したのは Lambda で、MCP サーバーの予約同時実行数 2 を、並列に呼ばれたツールが超えた。Lambda の `Throttles` が 19:41 の 1 分間に 1 件記録されていた |

429 の説明も、原因の層の取り違えです。ツールの失敗の文に、どの層が拒否したかを書かせると、取り違えは減ると考えています（確かめていません。確かめる条件は[測っていないこと](#測っていないこと)の表）。予約同時実行数は 5 に上げました。

### 回答を API の事実と突き合わせて見つけた誤り

| 回答の主張 | 実機の値 |
|---|---|
| ボリュームは 34 本（2 本の回答） | 35 本。`DescribeVolumes` の 2 ページ目の数え方の違い。正しく 35 本と答えた回答もあった |
| 受信側のセキュリティグループが原因（3 本の回答） | 上の表のとおり、原因は ONTAP のクラスタの範囲の経路 |
| 11 月 28 日の SSD 使用率の日次の最大値 96.1% | CloudWatch の `StorageCapacityUtilization`（`StorageTier=SSD`、日次）で 96.13%。一致 |

---

### 安全のための設計

| 設計 | 理由 |
|---|---|
| ONTAP への呼び出しは GET だけ。7 つのツールを `READ_ONLY` に分類 | `READ_ONLY` のツールは、オペレーターの承認なしに実行される |
| 401 か 403 が返ったら、状態に `auth_failed` を書き、以後は認証情報を送る前に止まる | 1 回の調査でツールが何十回も呼ばれる。古いパスワードで繰り返すと fsxadmin がロックされうる |
| ONTAP から返す文字列は、使える文字と長さを削る | ボリューム名、ファイル名、EMS の文には、攻撃者が選んだ文字列が入りうる。それをエージェントが読む |
| 引数の名前は `^[A-Za-z0-9_.:-]{1,203}$` に限る | エージェントの引数が ONTAP の検索条件になる |
| 予約同時実行数は 5 | 1 回の調査が ONTAP への接続を多数並べない。2 にしていたときは、カスタムエージェントの並列のツール呼び出しが HTTP 429 で失敗した（下の節） |

fsxadmin より権限の狭い ONTAP のロールは試していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

### 測っていないこと

| 測っていないこと | 理由 | 確かめる条件 |
|---|---|---|
| Skill が自動で読み込まれる条件 | 時間（5 条件を 1 回ずつ試しただけ） | 説明文と `agent_types`（`CHAT`、`INCIDENT_RCA` など）を変えて同じ質問を送り、記録に `load_skill` が出るかを見る |
| 同じ質問を繰り返したときの回答の揺れ | 時間 | 同じ条件で 3 回以上送り、結論の一致を比べる |
| 調査（INVESTIGATION）で Skill が読み込まれるか | 時間 | Webhook から始まる調査の記録に、この Skill が出るかを見る |
| MCP のツール呼び出し 1 回あたりの費用 | 予算（請求データの確定待ち） | 試験の日の Lambda の呼び出し回数と、AWS Ops Agent の請求の行を見る |
| ツールの失敗の文に拒否した層を書かせたときの説明 | 時間 | MCP サーバーが 429 を返すとき、本文に「Lambda の同時実行数の上限」と書き、エージェントの説明が変わるかを見る |
| fsxadmin より狭い ONTAP のロール | 時間 | GET だけを許す REST のロールを作り、7 つのツールが通り、書き込みが拒否されるかを見る |
| Multi-AZ のファイルシステム | 範囲外 | Multi-AZ で同じツールを呼び、`cluster/nodes` と経路の結果を比べる |

---

### 自分の環境で検証をなぞる手順

1. `examples/ops-agent-ontap-mcp/template.yaml` を `aws cloudformation package` と `deploy` で作る。証明書の SHA-256 は、[EMS を読みに行く Lambda のノート](arp-detection-can-be-polled-from-any-subnet.md)の `fingerprint` で取れます。
2. `register.py` で MCP サーバーを登録し、Agent Space で 7 つのツールを `READ_ONLY` として有効にする。
3. `register.py --skill skills/fsx-ontap-ems-and-arp` で Skill を登録する（`CreateAsset`、`assetType` は `skill`）。名前と説明は `skill.json` にあります。
4. チャットで、ONTAP のツールを使う質問を送る。原因の切り分けを頼むときは、質問の中で Skill を名指しする。
5. 回答の数値とボリューム数を、`examples/devops-agent/ground-truth.sh` の出力と比べる。
6. 終わったら `register.py --remove` で登録を外し、スタックを削除する。

---

### 関連

- [EMS 通知は優先サブネットの外へ直接は出ない](ems-notifications-stay-in-the-preferred-subnet.md) — Skill に書いた知見の元
- [EMS を読みに行く Lambda による ARP/AI の検知の通知](arp-detection-can-be-polled-from-any-subnet.md) — Webhook から始まる調査
- [AWS Ops Agent による読み取り専用レビュー](devops-agent-reviews-fsx-for-ontap-read-only.md) — Agent Space の作り方と、回答の照合
