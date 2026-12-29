---
title: 本番投入前レビュー — 後から変えられない項目と、上限に当たる項目を先に確定する
lifecycle: [design, build, operate]
domains: [security-governance, performance, data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/storage-capacity-and-IOPS.html
lang: ja
---

# 本番投入前レビュー

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 04 — 構築](../README.md)

---

## このチェックリストの位置づけ

Amazon FSx for NetApp ONTAP を本番に入れる直前に確認する項目です。**目的は 2 つだけです。**

1. **後から変えられない項目**を、変えられるうちに確定する
2. **上限や閾値に当たる項目**を、当たる前に把握する

それ以外の「あとで調整できること」は意図的に含めていません。チェックリストが長いほど実行されなくなるためです。

> **Evidence**: `documented` — 閾値と挙動は AWS / ベンダーの公式ドキュメントに基づきます。
> **自環境の実測値は含みません。** 数値が判断に効く項目は、必ず自環境で測ってから確定してください。
> 手順は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) にあります。

---

## 1. 後から変えられない項目

**ここを飛ばすと、作り直し以外の選択肢がなくなります。** 最優先で確認してください。

- [ ] **SnapLock を使うかどうかを決めた**。有効化は不可逆です。「機能を有効にする」ことと「実際にロックがかかる」ことは別で、ロックを発生させるのは保持期間の設定です
- [ ] **特権削除を使うかどうかを決めた**。使う場合は同一 SVM に監査ログボリュームが必要で、**それを作った時点でボリューム・SVM・ファイルシステムが最低 6 か月削除できなくなります**（Enterprise モードでも例外なし）。使わない判断をすれば、このロックは発生しません。詳細は [不可逆な操作の承認は作業の承認とは別に取る](../../../domains/security-governance/notes/irreversible-operations-need-separate-approval.md)
- [ ] **Snapshot locking（Tamperproof Snapshot）を使うかどうかを決めた**。**SnapLock を使っていなくても有効にできます。** 有効化すると全ロック済み Snapshot の失効まで無効化できず、未期限のロック済み Snapshot があるボリュームは削除できません。**保持期間 × スケジュール頻度が 1 ボリューム 1,023 個を超えないことを計算**してください（ロック済み Snapshot には世代数の上限が適用されません）
- [ ] **Snapshot locking と階層化を同じボリュームで使う前提を確認した**。FSx for ONTAP では、Tamperproof Snapshot と SnapLock のボリュームも容量プール階層へ階層化できます（[AWS: How SnapLock works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)、[NetApp KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)）。 オンプレミスの ONTAP の文書にある FabricPool の非サポートは、オンプレミスの ONTAP の制約です。保持期間の値と対象のボリュームは、有効化の前に決めてください
- [ ] **不可逆な操作を実行する前の承認手順を決めた**。保持期間の値・最も広い影響範囲・その期間のコスト・早期解除の経路を提示してから実行する運用になっているか。自動化や AI エージェントに実行させる場合も同じです
- [ ] **ONTAP CLI / REST に到達できる資格情報の範囲を確認した**。Snapshot locking は **AWS API にパラメータがないため、IAM 条件キーやコンソール警告では止められません。** ONTAP へ到達できる資格情報は、そのまま削除ロックを作れる権限です
- [ ] **S3 Access Point の `NetworkOrigin`（`Internet` / `VPC`）を決めた**。作成後に変更できません。VPC 内で発生した通信はゲートウェイエンドポイントを使えます。VPN / Direct Connect / Transit Gateway / ピアリング経由で VPC に入る通信を私設経路に限定する場合は、インターフェイスエンドポイントが必要です
- [ ] **ボリュームのセキュリティスタイル（UNIX / MIXED / NTFS）を決めた**。これは「保存できるプロトコル」ではなく「権限評価に使うモデル」を決めます。詳細は [セキュリティスタイルが権限評価のモデルを決める](../../../domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md)
- [ ] **ボリューム名の命名規則を決めた**。使えるのは英数字とアンダースコアのみです。ハイフンを含む命名規則を全社標準にしている場合、ここで衝突します
- [ ] **SVM の NetBIOS 名を決めた**。15 文字以内、AD ドメインの短縮名とは別の名前、同一 AD 内で一意。AD 参加に失敗した名前は再利用しないでください（AD 側に計算機アカウントが残ります）

---

## 2. 容量とスループット

- [ ] **SSD 層の使用率が 80% を超えない計画になっている**。AWS は 80% 以下を推奨しています。超えるとデータのティアリング、スループットのスケーリング、その他の保守処理が正常に機能しなくなります
- [ ] **SSD 層が 98% に達するとティアリングが完全に停止することを把握した**。使用率に応じて挙動が段階的に変わります。50% 以下では All ポリシー以外はティアリングせず、90% 以上では容量プールから SSD への読み戻しが止まり、**98% 以上でティアリング機能そのものが停止**します
- [ ] **容量プール層に置くデータのレイテンシ要件を確認した**。SSD 層はサブミリ秒、容量プール層は数十ミリ秒の水準です。レイテンシに敏感なデータをティアリング対象にしていないか確認してください
- [ ] **スループットと IOPS のプロビジョニング値を、実測に基づいて決めた**。ドキュメントの上限値ではなく、自環境のワークロードで測った値が根拠になります
- [ ] **バックグラウンド処理が遅くなる前提を織り込んだ**。FSx for ONTAP はクライアントトラフィックをバックグラウンドタスク（ティアリング、ストレージ効率化、バックアップ）より優先します。ピーク時にバックアップが想定どおり終わらない可能性を検討してください
- [ ] **上限値に当たらないことを確認した**。[上限値・クォータ](../../../reference/limits/) の各項目は検証日付きです。日付が古い項目は再確認してください
- [ ] **FlexCache の write-back を使う場合、Origin の空き容量が 20% を割らない計画になっている**。**割ると無言で write-around に戻ります。** 閾値はボリュームの報告値と**アグリゲートの物理空き容量の両方**で評価されるので、Origin をオーバープロビジョニングしていると想定より早く切り替わります。**エラーは出ず、書き込み遅延が増えることで気づきます**（[write-back を選ぶと入れ替わる制約](../../../domains/data-utilization/notes/reaching-data-without-copies.md#write-back-を選ぶと入れ替わる制約)）
- [ ] **write-back を使う場合、ONTAP の版を層ごとではなく両側で決めた**。S3 Access Point が 9.17.1 以降、write-back は **9.17.1P1 以降を Origin と Cache の両方で強く推奨**（9.15.1 は本番向けに推奨されていません）。**収集層の要件だけで版を決めると、配布側で足りません**
- [ ] **write-back を使う場合、スナップショットの間隔と書き込みのピークをずらした**。Origin でのスナップショットは、その Origin に紐づく**すべての** write-back Cache からダーティデータを回収し、書き込みが多い時間帯では複数回の再試行が必要になります

---

## 3. ID とアクセス（Active Directory を使う場合）

- [ ] **AD 参加に必要なポートが、SVM の ENI から DC へ開いている**。DNS 53、Kerberos 88 / 464、LDAP 389 / 636、SMB 445、RPC 135 と動的ポート、グローバルカタログ 3268、AD Web Services 9389、NTP 123
  - 9389 はこの SVM 側の経路の値です。Windows の管理ホストから AD Web Services への経路は別で、ドメイン参加済みの Windows EC2 1 台から 9389 に到達せず 389 / 636 には到達した例が 1 件あります（原因は未記録。ap-northeast-1、2026-10-07、AWS Managed Microsoft AD Standard。[App-Modernization-Patterns の記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns/blob/main/docs/ja/environment.md#作成後に判明した前提の不足)）。この 1 件は上のポート一覧を変える根拠になりません
- [ ] **`FileSystemAdministratorsGroup` に指定するグループを決めた**。権限が不足すると SVM の AD 参加が失敗し、`MISCONFIGURED` 状態になります
- [ ] **OU のパスを実際の AD 構成で確認した**。AWS Managed Microsoft AD はドメイン短縮名の中間 OU を作ります。中間 OU を省いたパスは、エラーにならず静かに失敗する形で現れます
- [ ] **AD が到達不能になったときの影響範囲を把握した**。AD 参加済み SVM では、AD を使う SMB 認証や Windows `FileSystemIdentity` の名前解決が DC 到達性に依存します。NFS やローカル ID を含む全データ経路が停止するという意味ではありません
- [ ] **管理者グループに属さない一般ユーザーでアクセス制御を検証した**。管理者相当のアカウントは一部の制御を素通りします

---

## 4. データ保護

- [ ] **Snapshot のスケジュールと保持期間が、復旧目標（RPO / RTO）から導かれている**。既定値をそのまま使っていないか確認してください
- [ ] **復元を実際に試した**。Snapshot が取れていることと、復元できることは別の確認項目です
- [ ] **Snapshot が消費する容量を容量計画に含めた**
- [ ] **複製（SnapMirror）を使う場合、切り替えと切り戻しの手順を文書化した**

---

## 5. 監視

- [ ] **Amazon CloudWatch のメトリクスとアラームを設定した**。少なくとも SSD 使用率、スループット、IOPS、レイテンシ
- [ ] **SSD 使用率 80% に対するアラームがある**。到達してから気づく設計になっていないか確認してください
- [ ] **性能が出ないときの切り分け手順を決めた**。プロビジョニング値に張り付いている場合はスロットリングが起きています
- [ ] **S3 Access Point を使う場合、イベント駆動の方式を決めた**。S3 Event Notifications は使えず、**FPolicy も代替になりません**（AP 経由の操作は通知されません）。Amazon EventBridge Scheduler によるポーリングか、ONTAP ネイティブ監査ログを起点にします
- [ ] **S3 Access Point を使う場合、FPolicy 前提のリアルタイム制御に穴がないか確認した**。ランサムウェア検知・DLP・`mandatory` による遮断は AP 経由の書き込みに効きません。**ランサムウェアの検知は ARP が代替になりますが、遮断は代替になりません** — ベンダーの応答手順に書き込みを拒否する段がないためです。**遮断が要件なら AP ポリシーと IAM の側で設計してください**
- [ ] **ARP の学習期間を、ONTAP の版と*ボリューム種別*の 2 軸で確認した**。**「9.16.1 以降なら学習期間なし」は FlexVol に限った話です。** [ベンダーのドキュメント](https://docs.netapp.com/us-en/ontap/anti-ransomware/index.html)の対応表は、事前学習済みモデル（ARP/AI）が **FlexVol は 9.16.1 以降、FlexGroup は 9.18.1 以降、SAN は 9.17.1 以降**、旧モデル（30 日の学習期間）が **FlexVol 9.10.1〜9.15.1、FlexGroup 9.13.1〜9.17.1、SAN 非対応**としています（2026-09-07 に全文確認）。**つまり FlexGroup で 9.16.1 / 9.17.1 を使う環境は、版が 9.16.1 以降でも旧モデルで学習期間が必要です。** 30 日の学習モードは NAS FlexVol 向けで、**9.13.1 以降は自動切替が利用できます。** 版だけで判断すると、FlexGroup の読者に誤った計画を立てさせます

---

## 6. 移行・切り替え（該当する場合）

- [ ] **移行方式を決定ツリーで確定した**。[移行方式 決定ツリー](../../../reference/decision-trees/migration-method.md)
- [ ] **切り戻し手順を、切り替え手順と同じ精度で用意した**
- [ ] **移行中の SSD 使用率を監視する準備をした**。移行はティアリングが追いつかないうちに SSD を埋めます
- [ ] **ACL / 権限の保持を、移行後にサンプル検証する手順を決めた**

---

## 不可逆な項目の一覧

**この表の項目は、決め直しに作り直しが伴います。** 設計レビューで明示的に承認を取ってください。

| 項目 | 変更できるか | 変更したい場合 |
|---|---|---|
| SnapLock の有効化 | 不可 | 新しいボリュームを作成してデータを移す |
| SnapLock の保持モード（`COMPLIANCE` / `ENTERPRISE`） | 不可 | 変更するパラメータ自体がありません。作り直す |
| **SnapLock 監査ログボリュームの作成** | **不可。しかも影響がボリューム外に及びます** | **最低 6 か月、ボリューム・SVM・ファイルシステムのいずれも削除できません。** 待つ以外の経路がありません |
| `PrivilegedDelete=PERMANENTLY_DISABLED` | 不可（終端状態） | 再有効化できません。作り直す |
| **Snapshot locking の有効化** | **全ロック済み Snapshot の失効まで不可** | **非 SnapLock ボリュームでも発生します。** 保持期間は時間単位から選べるので、**短い値を明示的に決めてから**有効にしてください |
| S3 Access Point の `NetworkOrigin` | 不可 | Access Point を作り直す |
| ボリューム名 | 不可 | 新しいボリュームを作成してデータを移す |
| ボリュームのセキュリティスタイル（通常ボリューム） | 可（ただし権限評価が変わる） | 影響範囲を確認してから変更する |
| **FlexCache の Cache ボリュームのセキュリティスタイル** | **不可。Origin の値を継承します** | **作成時に指定できず（`Unexpected argument "nas".`）、作成後に変更できません（`security-style` は FlexCache では変更不可）。** 別のスタイルにするには**別の Origin**が必要です。**変更の PATCH は job UUID を返して HTTP では成功するので、値を読み直すまで拒否だと分かりません**（[分割の単位が決めているのは、後で決め直せない範囲](../../02-design/notes/the-split-decides-what-cannot-be-revisited.md#分けても独立にならない-2-つの経路)） |
| SVM の NetBIOS 名 | 可（ただし AD 側に痕跡が残る） | 新しい名前を使う。失敗した名前は再利用しない |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| SSD 層 80% 推奨、ティアリングと保守処理への影響 | [AWS: File system storage capacity and IOPS](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/storage-capacity-and-IOPS.html) |
| 使用率ごとのティアリング挙動（50% / 90% / 98%） | [AWS re:Post: Modify storage data tiering policies](https://repost.aws/knowledge-center/fsx-ontap-modify-data-tiering) |
| 層ごとのレイテンシ水準（サブミリ秒 / 数十ミリ秒） | [AWS Storage Blog: How to size an FSx for ONTAP file system](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) |
| クライアントトラフィックがバックグラウンドタスクより優先される | [AWS: Migrating to FSx for ONTAP using SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) |
| 移行中にティアリングが追いつかない場合の挙動 | [AWS Storage Blog: Cloud Write mode for petabyte-scale migrations](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/) |
| ティアリングポリシーと容量の動的割り当て | [AWS: Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html) |
| 性能警告と推奨事項 | [AWS: Performance warnings and recommendations](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance-insights-FSxN.html) — AWS 側の URL に由来する表記です <!-- allow:naming --> |
| スループット / IOPS スロットリングの切り分け | [AWS re:Post: Troubleshoot slow performance](https://repost.aws/knowledge-center/fsx-ontap-fix-slow-performance) |

---

## 関連ドキュメント

- [Playbook 04 — 構築](../README.md) — このモジュールのハブ
- [Playbook 02 — 設計](../../02-design/) — 不可逆項目はここで確定させる
- [Playbook 05 — 運用](../../05-operate/) — 監視とインシデント対応
- [監視は平均値で失敗する](../../05-operate/notes/monitoring-fails-on-averages.md) — 監視を入れる前に統計値を決める
- [Snapshot があることと復旧できることは別](../../../domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md#自環境での確認手順) — 復元を実際に試す手順
- [上限値・クォータ](../../../reference/limits/) — 出典と検証日付きの上限値
- [知見の分類ポリシー](../../../evidence-policy.md) — `documented` の扱いと本番投入前の確認
- [ナビゲーションガイド](../../../navigation.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 04 — 構築](../README.md)
