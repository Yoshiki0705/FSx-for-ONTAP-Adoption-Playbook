---
title: FSx for ONTAP の ARP/AI が攻撃の可能性を検知したことは、EMS の callhome.arw.activity.seen で通知する
lifecycle: [design, build, operate]
domains: [data-protection, observability]
evidence: verified
verified_on: 2026-12-05
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja
---

# FSx for ONTAP の ARP/AI の検知だけを、EMS で通知できるか？

できました。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の ARP/AI（Autonomous Ransomware Protection）が攻撃の可能性を検知すると、EMS（Event Management System）に `callhome.arw.activity.seen`（severity `alert`）が記録されました。このイベント名だけを完全一致で含めるフィルターを作り、メールの通知先に紐づけると、検知の通知だけが配信されました。

## このノートで学べること

- 検知を示す EMS イベントと、状態変化を示すだけの EMS イベントの違い
- 既定で無効な補助 EMS（新しい拡張子、ARP の Snapshot 作成）と、その有効化
- 検知だけを通知するフィルターの作り方と、対象外のイベントが通知されないことの確かめ方
- 検証環境で検知を起こす方法と、待つべき時間（暗号化の開始から 40 分以上）

## このノートが答えないこと

- EMS の通知を、別のサブネットやインターネット上の受信先へどう送るか。[EMS 通知は優先サブネットの外へ直接は出ないノート](../../observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)にあります
- ARP/AI の検知性能、誤検知の率、検知の下限
- 第 2 世代と第 3 世代、ONTAP 9.19.1 以外の版での挙動

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

---

### 結論

**ARP/AI の検知の通知には `callhome.arw.activity.seen` を使います。** `arw.volume.state` は ARP の有効化・無効化のときに出る状態変化のイベントで、検知では出ません。`callhome.arw.activity.seen` は FSx for ONTAP の EMS カタログにありますが、AWS の [ARP の EMS アラートの一覧](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/EMS-ARP.html)には載っていません（2026-12-14 に確認）。AWS Storage Blog の [ARP の記事](https://aws.amazon.com/blogs/storage/protecting-data-using-autonomous-ransomware-protection-on-amazon-fsx-for-netapp-ontap/)は、検知の確認に `event log show -message-name callhome.arw.activity.seen` を使う例を載せています。

> **区分**: `verified` — 検証日 2026-12-01〜2026-12-05（UTC）、`ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、1024 GiB、128 MBps、ONTAP 9.19.1P4D1 と 9.19.1P4D3。ダミーデータだけを置いた検証用のボリュームで、fsxadmin で ONTAP REST の CLI パススルー（`/api/private/cli/...`）を呼びました。CloudFormation で同じ構成を 2 回作り直し、各回 3 ボリュームで検知と配信を確認しています。マルウェアは使っていません。

---

### ARP 関連の EMS イベント

| イベント名 | Severity | いつ出たか | 通知に使うか |
|---|---|---|---|
| `callhome.arw.activity.seen` | alert | ARP/AI が攻撃の可能性を検知したとき。検知した 13 ボリュームすべてで出ました | **検知の通知に使う** |
| `arw.volume.state` | notice | ボリュームの ARP を有効化・無効化したとき | 状態変化の記録。検知では出ません |
| `arw.vserver.state` | notice | SVM の ARP の状態が変わったとき（SVM の作成時にも出ました） | 状態変化の記録 |
| `arw.new.file.extn.seen` | notice | 新しい拡張子を観測したとき。**既定では無効** | 補助。有効化が要ります |
| `arw.snapshot.created` | notice | ARP が Snapshot を作ったとき（定期と攻撃時）。**既定では無効** | 補助。有効化が要ります |
| `arw.analytics.*`（5 種） | error / notice | 検証では 1 件も出ませんでした。`event generate` は `probability`、`high.entropy`、`suspects` の 3 種を deprecated（code 983148）として拒否しました | 使いません |

補助 EMS を無効にしたままでも、検知時に `callhome.arw.activity.seen` は出て、攻撃時の Snapshot（`Anti_ransomware_attack_backup`）も作られました。Snapshot の一覧と EMS は別の記録です。補助 EMS は、`security anti-ransomware volume event-log modify` で有効にします（NetApp の [ARP/AI のパラメータの管理](https://docs.netapp.com/us-en/ontap/anti-ransomware/manage-parameters-arpai.html)）。

---

### 検知だけを通知するフィルター

| 順 | 実行した REST（fsxadmin） | 対応する CLI（NetApp の公開リファレンスに基づく例） |
|---|---|---|
| 1 | `POST event/filter`（`filter_name`） | `event filter create -filter-name <filter>` |
| 2 | `POST event/filter/rule/add`（`type`: include、`message_name`: `callhome.arw.activity.seen`） | `event filter rule add -filter-name <filter> -type include -message-name callhome.arw.activity.seen` |
| 3 | `POST event/filter/test` | `event filter test -filter-name <filter>` |
| 4 | `POST event/notification`（`filter_name`、`destinations`） | `event notification create -filter-name <filter> -destinations <dest>` |

ルールを足した後の `event filter show` は 2 行でした。1 行目が追加した include、2 行目がフィルター末尾の暗黙の exclude `*` です。明示的な exclude は要りません。`event filter test` は追加前 0 件、追加後 1 件でした。

対象外のイベントが通知されないことは、同じ時間帯に EMS へ記録された対象外の ARP イベント 4 種（`arw.volume.state`、`arw.snapshot.created`、`arw.new.file.extn.seen`、`arw.vserver.state`）が、約 11 分間の観測で配信されなかったことで確かめました（`event generate` で発生させ、EMS への記録を確認したものだけを数えています）。メールの通知先の作り方と、通知が到達する範囲の制約は [EMS 通知は優先サブネットの外へ直接は出ないノート](../../observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)にあります。

---

### 検証環境で検知を起こす方法

NetApp と AWS の公開ドキュメントに、ARP/AI の検知を試すための専用コマンドは見つかりませんでした（2026-12-14 に [NetApp の ARP/AI の説明](https://docs.netapp.com/us-en/ontap/anti-ransomware/learn-about-arpai.html) と AWS の ARP のページを確認）。`event generate` で `callhome.arw.activity.seen` を発生させると通知経路は確かめられますが、ARP/AI の検知そのものではありません。検知は、ダミーデータを暗号化して起こしました。

| 条件 | 結果 |
|---|---|
| テキストのダミーファイルを `openssl enc -aes-256-cbc` で新しいファイルへ暗号化し、元を削除し、新しい拡張子に変える（標準の条件は 3,000 ファイル、各 4 KiB、約 12 MB） | 13 ボリュームすべてで検知。`attack_detected_by=file_analysis`、`attack_probability=moderate` |
| 件数と合計サイズを変える（100 件・約 4 MB 〜 3,000 件・1.2 GB） | どれも検知しました。件数とサイズのどちらでも、検知の有無は分かれませんでした |
| 暗号化の開始から `callhome.arw.activity.seen` までの時間 | 8 分 23 秒〜17 分 30 秒（観測値。検知性能の評価ではありません） |
| 拡張子を変えず、中身だけを上書きで暗号化する（合計 6,500 件・約 1.3 GB） | 5 時間 36 分観測して検知しませんでした。`high_entropy_data_write_peak_percent=99` は記録されましたが、`attack_probability` は `none` のままでした。理由は確認していません |
| 暗号化の後、4〜6.5 分だけ観測する | 検知しませんでした。同じ条件を約 10 分観測すると検知したので、観測時間が足りなかったと判断しています |

**暗号化を始めてから 40 分以上観測してから「検知しなかった」と判断します。** 検証では、ARP の有効化の直後から検知しました（9.19 の `security anti-ransomware volume enable` には学習モードを選ぶ引数がなく、有効化後の状態は `enabled` でした）。

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D1（2026-12-01〜12-04）、9.19.1P4D3（2026-12-05） |
| リージョン | `ap-northeast-1` |
| 構成 | 第 1 世代 `SINGLE_AZ_1`、1024 GiB、128 MBps。検証用のボリューム（4 GiB、UNIX スタイル、NFSv4.1 でマウント） |
| 受信側 | 同じサブネットの EC2 上の Postfix。受理後に Maildir へ配信し、IMAP で読めることを確認 |
| 検証日 | 2026-12-01〜2026-12-05（UTC） |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を
> 保証するものではありません。検知までの時間は条件ごとに 1 回の観測です。

---

### 読者の環境での確認手順

検知を起こす手順は、ダミーデータだけのボリュームで行います。本番のボリュームでは行いません。[`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) の `scripts/arp_detection_test.py` は、空のディレクトリにだけダミーファイルを作り、`--yes` を付けたときだけ暗号化します。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `event catalog show -message-name callhome.arw*` | 自分の版のカタログにイベントがあるか |
| 2 | 上の表の手順で、`callhome.arw.activity.seen` だけを含むフィルターと通知を作り、`event filter test` | 対象が 1 件だけか |
| 3 | `event generate -message-name callhome.arw.activity.seen -values ...` | 通知経路が通るか（検知そのものではない） |
| 4 | 検証用のボリュームで ARP を有効にし、ダミーデータを暗号化して拡張子を変える | 40 分以内に `callhome.arw.activity.seen` が EMS に記録され、通知されるか |
| 5 | `security anti-ransomware volume show` と `volume snapshot show` | `attack_probability` と攻撃時の Snapshot |

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| `arw.volume.state` を通知すれば、検知が分かる | **状態変化のイベントで、検知では出ません。** 検知は `callhome.arw.activity.seen` です |
| AWS の ARP の EMS 一覧に載っているイベントだけが使える | **`callhome.arw.activity.seen` は一覧にありませんが、カタログにあり、検知で出ました** |
| 新しい拡張子や Snapshot 作成の EMS は、有効化すれば最初から出る | **既定では無効です。** `event-log modify` で有効にします |
| 数分待って検知しなければ、ARP/AI は動いていない | **検知まで 8〜18 分かかりました。** 40 分以上観測してから判断します |
| 中身を暗号化すれば必ず検知される | **拡張子を変えない上書きは、5 時間 36 分で検知しませんでした** |

---

### 関連

| ドキュメント | 関係 |
|---|---|
| [EMS 通知は優先サブネットの外へ直接は出ない](../../observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) | 通知がどこまで到達するか、リレーとプロキシの構成 |
| [EMS を読みに行く Lambda による ARP/AI の検知の通知](../../observability/notes/arp-detection-can-be-polled-from-any-subnet.md) | 優先サブネットにリレーを置かずに通知する形。実際の検知（暗号化から 13 分 20 秒）、AWS Ops Agent の調査、誤検知の判定（`clear-suspect`）とボリュームの削除 |
| [読み取り専用の MCP サーバーで AWS Ops Agent に ONTAP を読ませる](../../observability/notes/ops-agent-reads-ontap-through-a-readonly-mcp-server.md) | 検知の後の調査で、ONTAP の EMS、ARP の状態、スナップショットを AI エージェントに読ませる形 |
| [ONTAP 9.19.1P4 の第 1 世代では、新規ボリュームの ARP/AI は既定で無効](new-volumes-start-with-arp-disabled-on-first-generation.md) | 検知の前に、ボリュームごとの有効化が要ること |
| [SnapLock は有効化とロックが別](snaplock-and-layered-ransomware-readiness.md) | ARP の世代と学習期間の、版とボリューム種別による違い |
| [`examples/arp-ems-mail-notification/`](../../../../../examples/arp-ems-mail-notification/) | 検証環境を作り直すテンプレートと、検知を起こすスクリプト |
