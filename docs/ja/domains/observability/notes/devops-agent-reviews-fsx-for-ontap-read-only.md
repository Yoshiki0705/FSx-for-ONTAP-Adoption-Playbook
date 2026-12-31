---
title: AWS Ops Agent（旧称 AWS DevOps Agent）は FSx for ONTAP の読み取り専用レビューに使えるが、回答は API の事実と突き合わせてから使う
lifecycle: [operate, optimize]
domains: [observability, security-governance]
evidence: field-observation
lang: ja
---

# AWS Ops Agent に FSx for ONTAP を読ませると何が分かるか

読み取り専用の権限で 1 つのファイルシステムをレビューさせると、アラームの抜け、状態が異常なボリュームと SVM、バックアップの不在まで拾えました。ただし最初の返答は別のファイルシステムの内容でした。

## このノートで学べること

- 読み取り専用の Agent Space を作り、固定の質問 7 本を回して回答を保存する手順（`examples/devops-agent/`）
- 回答を事実と突き合わせる 5 つの規則と、1 回の実行で見つかった食い違い

## このノートが答えないこと

- 同じ質問を繰り返したときの回答の安定性（1 回の実行のみ）
- 実際の障害が含まれる週の評価（EVALUATION）が出す推奨の質（確かめる条件は[測っていないこと](#測っていないこと)の表）
- 利用時間あたりの料金。この検証のアカウントでは `GetAccountUsage` が利用時間 0 を返し、料金は確認していません（確かめる条件は[測っていないこと](#測っていないこと)の表）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 可観測性](../README.md)

---

### 結論

**読み取り専用の AWS Ops Agent は、アラーム・バックアップ・SVM の状態のレビューを人の手より速く出しますが、回答の冒頭を API の事実と照合するまでは使えません。** 1 回の実行（2026-12-31、ap-northeast-1、FSx for ONTAP の 1 ファイルシステム）で、最初の返答はファイルシステム名、ボリューム数、存在しない CloudWatch メトリクスを誤っていました。最終の返答は実機と一致しました。

これは 1 回の観測です。再現は確認していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

### 検証した環境

| 項目 | 値 |
|---|---|
| 実施日 | 2026-12-31 |
| リージョン | ap-northeast-1 |
| 対象 | 1 ファイルシステム、SINGLE_AZ_1、SSD 1,024 GiB、128 MB/s、SVM 5、ボリューム 35 |
| エージェントの権限 | AWS 管理ポリシー `AIDevOpsAgentAccessPolicy`（読み取り専用） |
| 実行 | チャット 8 件（うち 7 件は固定プロンプト）、調査タスク 1 件 |

### 実機と照合できた指摘

`ground-truth.sh` で FSx for ONTAP と CloudWatch の API から取った値と比べました。

| エージェントの指摘 | 実機の値 | 一致 |
|---|---|---|
| ボリュームは 35 本、SVM は 5 つ | 35 本、5 つ | 一致 |
| CloudWatch アラームが 0 件 | 0 件 | 一致 |
| `s3burst_origin_vol` が MISCONFIGURED（FlexCache の origin がオフライン） | 同じライフサイクル状態と同じメッセージ | 一致 |
| `fsxsvm02` が Active Directory に別の経路で参加済みで、FSx for ONTAP から再参加できない | SVM のライフサイクル詳細に同じ趣旨のメッセージ | 一致 |
| FSx for ONTAP のバックアップが 0 件 | 0 件 | 一致 |
| KMS キーは AWS 管理キー | `KeyManager` が `AWS` | 一致（予備回答の「カスタマー管理キー」は誤り） |
| スナップショットポリシーが `none` のユーザーデータ用ボリュームは 8 本 | ポリシーが `none` のボリュームは 12 本（ルートボリュームを含む） | 数が違う。数え方の定義を答えていない |

### 食い違いと、その対処

1. **最初の返答が別のファイルシステムの内容でした。** 名前が実機と違い、ボリュームが 4 本とされ、`MemoryUtilization` など `list-metrics` に存在しない指標が挙がりました。後の返答で実データに置き換わりました。対処: 各プロンプトに「最初に describe 系 API を呼び、見つけた名前・構成・ボリューム数を書く」を入れ、`ground-truth.sh` の出力と比べます。
2. **`DiskReadBytes` と `DiskWriteBytes` のしきい値が MB/s で書かれていました。** この 2 つは期間ごとの合計バイト数なので、期間の秒数で割る必要があります。このしきい値は `alarm_plan.py` に入れていません。
3. **キャッシュボリュームが origin に依存するという指摘は、同じファイルシステム内に origin と cache があることしか示していません。** FlexCache の対応関係は ONTAP 側で確認します。

### 使い方の規則

1. 回答の冒頭を `ground-truth.sh` の出力と比べる。
2. プロンプトで OBSERVED（API で取得）と INFERRED（推測）の区別を要求し、INFERRED は確認の手がかりとして扱う。
3. 発表の URL は開いてから引用する。この実行の 6 本は、開いた時点でタイトルが主張と一致しました。
4. `alarm_plan.py` のしきい値は出発点で、測定値ではない。ファイルシステム自身の履歴で調整してから通知先につなぐ。
5. エージェントの回答は `.private/` など追跡対象外に置く。アカウント ID とリソース ID を含みます。

### CloudWatch のアラームから調査を始める形

AWS Ops Agent は、CloudWatch のアラームが ALARM になっても、自分では調査を始めません。AWS の公開サンプル（[Automating AWS DevOps Agent investigation from Incident Detection and Response alarms](https://repost.aws/articles/ARnrvREIynRsKAdzRwYVF1_A/automating-aws-devops-agent-investigation-from-incident-detection-and-response-alarms)）と同じく、Amazon EventBridge のルールでアラームの状態変化を拾い、Lambda から `CreateBacklogTask` で調査を作りました。テンプレートは [`examples/fsx-alarm-to-ops-agent/`](../../../../../examples/fsx-alarm-to-ops-agent/README.md) にあります。

試験では、SSD の使用率（約 6.6%）より低い 1% をしきい値にして、わざと ALARM にしました（2026-12-31、ap-northeast-1、1 回）。

| 時刻（UTC） | 出来事 |
|---|---|
| 20:07:09 | 最初の版で、アラームが ALARM になった。ルールの作成完了は 20:07:37 で、この状態変化は Lambda に届かなかった |
| 20:09:42 | アラームを手で OK に戻した後、次の評価で ALARM。Lambda が調査を作成 |
| 20:12:18 | 調査が完了（約 2 分 34 秒）。「1% のしきい値で作った試験用のアラームで、容量の問題はない」と判定。読み取り専用の MCP サーバーで ONTAP の集約の値（925.3 GB 中 61.1 GB 使用）を読み、7 日間の CloudWatch の推移と合わせた |
| 20:17:34 | 直した版（アラームをルールと呼び出し許可の後に作る）を作成 |
| 20:18:21 | 最初の ALARM から Lambda が調査を作成 |

### 評価（EVALUATION）タスクの実行

評価のタスクは、説明に `goal_id` を含む JSON がないと `create-backlog-task` が `ValidationException` を返します。Agent Space には、作成時にシステムが作ったゴールが 1 つありました（`goalType` は `ONCALL_REPORT`、週次の評価、前の週の障害から予防の推奨を出す）。その `goal_id` を渡すと評価が動き、約 2 分 36 秒で終わりました（2026-12-31、1 回）。推奨は 0 件で、要約は「過去 1 週間の障害から新しい推奨は生まれなかった」でした。その週の調査は、どれも試験用のイベントで対処は不要と結論されていたので、推奨がないのは結果どおりです。

### 他の AI エージェントから MCP で呼ぶ形

AWS Ops Agent は、自身を MCP のリモートサーバー（`https://connect.aidevops.<リージョン>.api.aws/mcp`）として公開しています。AWS のドキュメントの手順どおり、`mcp-proxy-for-aws` を `--service aidevops` で起動し、手元の AWS の認証情報で SigV4 の署名を付けてつなぎました（2026-12-31、ap-northeast-1、1 回）。`tools/list` は 49 のツールを返し、`list_tasks` は Agent Space のタスク一覧を返しました。

49 のツールには、`create_agent_space`、`create_asset`、`update_asset`、`create_investigation` のように書き込みを伴うものが含まれます。他の AI エージェントにつなぐときは、エージェント側で使うツールを読み取りのものに絞るか、Web アプリで `read` のスコープのアクセストークンを作って使います（[Authentication and security](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-devops-agent-remote-servers-authentication-and-security.html)）。

### 続きの検証

- [EMS を読みに行く Lambda による ARP/AI の検知の通知](arp-detection-can-be-polled-from-any-subnet.md) — Webhook から AWS Ops Agent の調査を始める構成
- [読み取り専用の MCP サーバーで AWS Ops Agent に ONTAP を読ませる](ops-agent-reads-ontap-through-a-readonly-mcp-server.md) — ONTAP 側の事実を調査に入れる構成と、Skill の有無で変わった回答

### サービス名と識別子

AWS Ops Agent は、2026-12 まで AWS DevOps Agent という名前でした。What's New の 2026-12 の告知は「formerly known as AWS DevOps Agent」と書いています（[ドメインの専門知識の追加](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-ops-agent-adds-domain-expertise/)）。変わったのは表示名で、識別子は旧称のままです。CLI と SDK のサービス名は `devops-agent`、エンドポイントとサービスプリンシパルは `aidevops`、管理ポリシーは `AIDevOpsAgentAccessPolicy` です。このノートのファイル名と `examples/devops-agent/` も識別子として残しています。

### CLI の制約

AWS CLI 2.38 は `send-message` を表示しません。`create-chat` までは CLI で通りますが、質問の送信は boto3 の `send_message` を使います。回答は 2 段階で届きます。サブエージェントの完了前に出る予備の返答と、完了後の最終の返答です。`ask.py` は最終の返答が一定時間変わらなくなるまで待ちます。

### 測っていないこと

| 測っていないこと | 確かめる条件 |
|---|---|
| 同じ質問を繰り返したときの回答の安定性 | 同じプロンプトを同じ構成に 3 回以上送り、`ground-truth.sh` との一致項目を回ごとに比べる |
| 実際の障害が含まれる週の評価が出す推奨の質 | 実際の障害の調査が 1 件以上ある週に、同じゴールで評価を実行し、`list-recommendations` の内容を確かめる |
| 利用時間あたりの料金 | `get-account-usage` の利用時間が 0 でなくなってから、同じ期間の Cost Explorer の Ops Agent の行と突き合わせる |

### 自環境での確認手順

1. `examples/devops-agent/setup.sh` を実行して Agent Space を作る。IAM ロールを 2 つ作ります。
2. `ground-truth.sh <fs-id>` の出力を保存する。
3. `ask.py` でプロンプトを 1 本送り、回答の冒頭を手順 2 の出力と比べる。
4. 終わったら `teardown.sh <space-id> --roles` で削除する。
