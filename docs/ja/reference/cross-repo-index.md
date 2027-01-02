---
title: プロジェクト間の引用索引 — どの主張をどのリポジトリから引いているか
lifecycle: [assess, design]
domains: [performance, block-storage, data-utilization]
evidence: documented
source: https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files
lang: ja
---

# プロジェクト間の引用索引

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

---

## 結論

**このリポジトリは、実測環境を持つ他のプロジェクトの数値を引用します。転記はしますが、再測定はしません。**

同じ実装や同じ測定を 2 か所に置くと、片方だけが更新されて古い側が新しい側を上書きします。だから **分担は「環境を持っているプロジェクトが数値を持ち、このリポジトリは判断の指針を持って引用する」** です。

**そして引用は静かに腐ります。** 引用先のファイルが移動しても、主張が撤回されても、こちら側の記述は何も変わらないまま残ります。**だから引用を表にして、引用先に主張がまだ存在するかをゲートで検証します。**

| ゲート | 何を検証するか | ネットワーク |
|---|---|---|
| `make cross-repo` | 本文に現れる sibling repo へのリンクが下の表に載っているか。表の行の引用元ファイルが実在し、実際にそのリンクを含むか。**公開している [probe 登録簿](../../agent/cross-repo-probe-contract.txt) がこの表と一致するか** | 不要 |
| `make cross-repo-external` | 引用先のパスが今も存在し、**確認する文字列**がまだ含まれているか | 必要 |

---

## 分担の原則

| 種類 | どこが持つか | このリポジトリの役割 |
|---|---|---|
| 性能の実測値 | 測定環境を作ったプロジェクト | 条件付きで引用し、設計判断に翻訳する |
| 業種別ユースケースの実装 | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | [業種別リソースマップ](industry-resource-map.md) から索引し、読む順序を示す |
| 監査ログの外部連携 | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | 何が見えて何が見えないかを書く |
| サイバーレジリエンスの実装パターン | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | 選択肢の比較と判断基準 |
| コンテナ（ECS / EKS、EC2 / Fargate）のデータストア連携パターンの実装。コンテナ化への派生、ストレージ構成の検証、ECS on EC2 のマウント手順の 3 領域 | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | ドライバ選択とボリューム数の上限（[Kubernetes のブロック PV はボリューム数の上限に当たる](../domains/block-storage/notes/kubernetes-block-volumes-and-the-volume-limit.md)）と、実行環境から到達形態を決める合流点（[コンテナから FSx for ONTAP をデータストアにできるか](decision-trees/container-datastore-selection.md)）を持つ |
| S3 Access Points をクライアントツールから使う手順、チェックリスト、互換性マトリクス、測定記録 | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | S3 Access Points の仕様と上限、端末から届く条件（[端末から S3 Access Points に届くには何が要るか](../domains/client-access/notes/what-an-endpoint-needs-to-reach-s3-access-points.md)）を持つ。ツール別の確認結果は持たない |
| 最小構成を動かす手順 | **このリポジトリ**（[`examples/`](../../../examples/)） | 保守する |
| エビデンス階層と公開物の規約 | **このリポジトリ**（[`AGENTS.md`](../../../AGENTS.md)） | 保守する |

**sibling repo 側の規約をここから一方的に変えることはしません。** 変更案は Issue で出します。逆方向の変更依頼も同じで、[cross-repo finding](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/new?template=cross-repo-finding.yml) のテンプレートがあります。

機能の分担をサイバーレジリエンスの軸で 1 枚にまとめたものは、[サイバーレジリエンス機能マップ](cyber-resilience-capability-map.md)にあります。どの Spoke が NIST CSF 2.0 のどの機能を担うかを示し、詳細は各 Spoke のドキュメントへ送ります。

---

## 引用表

**この表の形式はゲートが読みます。** 列を増やす・順序を変える・行を表の外に書くと `make cross-repo` が失敗します。

- **引用元** — このリポジトリ内の相対パス。その本文が引用先へのリンクを実際に含んでいること
- **確認する文字列** — 引用先にまだ存在すべき短い literal。**主張そのものを指す文字列にしてください。** 見出しやファイル名だと、主張が撤回されてもゲートが通ります
- **役割** — 発火が何を意味するか。`retraction` か `reread` のいずれかで、**他の値はゲートが拒否します。** 判定の基準は[発火の意味が 1 通りでない probe の扱い](#発火の意味が-1-通りでない-probe-の扱い)にあり、値は [probe 登録簿](../../agent/cross-repo-probe-contract.txt)として引用先へ公開されます
  > **この文字列が検出できないもの**: probe は**その文字列が引用先に存在するか**しか見ません。**引用元の中で記述が古くなり、同じファイルの本文が別のことを言っている状態は検出できません。**
  > 実例があります。`Finalize は意図的に未実施` を probe にしていた行は、引用先のステータス行にその文が残ったまま、同じファイルの本文が「承認を得て実行」に更新されていました。**ゲートは「probe 現存」と報告し続け、気づいたのは相手側から指摘を受けたときです。**
  > **引用元が自己矛盾している可能性は、ゲートでは拾えません。** 逆リンクを依頼するときなどに、引用している主張が今も本文と一致しているかを併せて訊いてください。

**この表の後半 10 行は、ゲートを入れた時点で既に存在していた引用です。** 仕組みが無かった間に積まれ、登録も検証もされていませんでした。**引用が 8 ファイル分あることに誰も気づいていなかった、というのがこのゲートの最初の成果です。**

<!-- cross-repo-table:start -->

| 引用元 | リポジトリ | パス | 確認する文字列 | 役割 | 何を引いているか |
|---|---|---|---|---|---|
| `docs/ja/playbooks/02-design/notes/the-split-decides-what-cannot-be-revisited.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/multi-tenant-design.md` | `テナント ID をパーティションキーにする` | `retraction` | マルチテナントの分離パターン。**こちらは分割で何が固定されるかを持ち、パターンの比較は持ちません** |
| `docs/ja/playbooks/02-design/notes/the-split-decides-what-cannot-be-revisited.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/design-first-decisions.md` | `取り消せない。**保持期間を明示した指示がない限り有効化しない**` | `retraction` | ボリュームを作る前に決めることの順序。**同じ問いをボリューム側から扱っている文書**です |
| `docs/ja/playbooks/02-design/notes/the-split-decides-what-cannot-be-revisited.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-security-style-inheritance.md` | `Modification of the following fields is not allowed for FlexCache volumes: security-style.` | `retraction` | Cache ボリュームのセキュリティスタイルを作成後に変更できないこと。**ONTAP が返すエラー文字列そのもの**なので、後の版が変更を許すようになれば発火します。継承そのものを指す文ではなくこちらを取るのは、**不可逆だという主張を支えているのが「変えられない」側**だからです |
| `docs/ja/playbooks/02-design/notes/the-split-decides-what-cannot-be-revisited.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-security-style-inheritance.md` | `値は Origin から来ています` | `retraction` | 継承が起きていること、およびそれを既定値との一致から切り離した対照の存在。**対照が無ければ「継承した」と「既定のままだった」が区別できません** — probe は対照から結論を述べた文を指します |
| `docs/ja/playbooks/04-build/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 委任された管理者で実行できない操作の**存在**。**一覧はそちらが持ちます。** probe は一覧の中身ではなく存在を主張する文を指すので、**項目が増減しても動きません。** 発火するのは「サポートが必要な操作はもう無い」に変わったときで、そのときこちらの記述は根拠を失います |
| `docs/ja/reference/comparison/ontap-configuration-routes.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 同じ主張を、経路の比較の側から。**どの経路を選んでも越えられない上限がある**という位置づけ |
| `docs/ja/playbooks/01-assess/README.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/adoption-guide/adoption-assessment.md` | `require metadata operations that fail on S3 AP` | `retraction` | 評価を成果物として構成する形。**適用しない条件の一覧を持っている点**が、こちらの棚卸し項目にない部分です |
| `docs/ja/playbooks/01-assess/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/poc-checklist.md` | `測ったあとに合否を決めると、出た数値が合格になる。` | `retraction` | PoC の合否基準を測定前に決めること。**測ったあとに決めると出た数値が合格になる**という主張の所在 |
| `docs/en/playbooks/01-assess/README.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/adoption-guide/adoption-assessment.md` | `require metadata operations that fail on S3 AP` | `retraction` | 同上（EN 版） |
| `docs/en/playbooks/01-assess/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/poc-checklist.md` | `測ったあとに合否を決めると、出た数値が合格になる。` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/cost/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-s3-vs-s3ap.md` | `片方にあって他方にない項目が、そのまま設計上の制約になる。` | `retraction` | S3 標準と FSx for ONTAP S3 AP の費用構造の対応。**繰り返し読むか 1 回だけかで向く選択が変わる**という判断の所在 |
| `docs/ja/domains/cost/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-performance-test-patterns.md` | `実際の請求ではない` | `retraction` | 測定環境そのものの費用。**単価の取得日とリージョンが付いていることが、この文書を引用できる理由**です |
| `docs/ja/domains/cost/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/cost-model.md` | `デプロイの月額コストを見積もる` | `retraction` | 監視 3 経路の費用比較と、見積りに必要な入力値の一覧 |
| `docs/ja/domains/cost/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/cost-validation.md` | `実際の AWS 請求データ` | `retraction` | 見積りと実請求の突き合わせ。**見積りの妥当性を確かめる側**で、見積り自体は上の行にあります |
| `docs/ja/domains/performance/notes/qos-ceiling-burst-use-cases.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/monitoring-design.md` | `QoS ポリシーグループやワークロードを識別するディメンションはありません` | `retraction` | ネイティブ CloudWatch に QoS ポリシーグループ・ワークロードを識別する次元が無いこと。だから Spoke の counter manager カスタムメトリクス収集が、より細かい単位での監視の経路になります。**Hub は誰に効くか・いつ効くかの判断を持ち、実装は Spoke を引きます。** この文が消えたら Hub の導線が根拠を失います |
| `docs/en/domains/performance/notes/qos-ceiling-burst-use-cases.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/monitoring-design.md` | `no dimension that identifies a QoS policy group or workload` | `retraction` | 同上（EN 版）。ネイティブ CloudWatch に QoS ポリシーグループ・ワークロードを識別する次元が無いこと。実装は Spoke を引きます |
| `docs/ja/domains/cost/README.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/adoption-guide/cost-estimation.md` | `scaling formulas` | `retraction` | 構成要素別の内訳と算定式。メタデータのみと全複製の比較 |
| `docs/ja/domains/cost/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/cost-measurement.md` | `Cost Explorer` | `retraction` | 実測の手順。**見積りではありません** — この区別が落ちると、実測値が見積りとして引用されます |
| `docs/en/domains/cost/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-s3-vs-s3ap.md` | `片方にあって他方にない項目が、そのまま設計上の制約になる。` | `retraction` | S3 標準と FSx for ONTAP S3 AP の費用構造の対応。**繰り返し読むか 1 回だけかで向く選択が変わる**という判断の所在（EN 版）|
| `docs/en/domains/cost/README.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-performance-test-patterns.md` | `実際の請求ではない` | `retraction` | 測定環境そのものの費用。**単価の取得日とリージョンが付いていることが、この文書を引用できる理由**です（EN 版）|
| `docs/en/domains/cost/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/cost-model.md` | `デプロイの月額コストを見積もる` | `retraction` | 監視 3 経路の費用比較と、見積りに必要な入力値の一覧（EN 版）|
| `docs/en/domains/cost/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/cost-validation.md` | `実際の AWS 請求データ` | `retraction` | 見積りと実請求の突き合わせ。**見積りの妥当性を確かめる側**で、見積り自体は上の行にあります（EN 版）|
| `docs/en/domains/cost/README.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/adoption-guide/cost-estimation.md` | `scaling formulas` | `retraction` | 構成要素別の内訳と算定式。メタデータのみと全複製の比較（EN 版）|
| `docs/en/domains/cost/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/cost-measurement.md` | `Cost Explorer` | `retraction` | 実測の手順。**見積りではありません** — この区別が落ちると、実測値が見積りとして引用されます（EN 版）|
| `docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/arp-configuration.md` | `まだ有効なボリュームを無効と表示する` | `retraction` | 説明側の 6 値だけを実装に写すと、遷移中のボリュームが有効なまま「無効」と表示されること。**こちらは文書の不一致を、そちらは実害の形を持っています。** probe は実害を述べた文を指します — `paused` という値そのものは列挙にも説明にも現れるので、**どちらの側が変わっても発火しません** |
| `docs/ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/aws-backup-logically-air-gapped-vault.md` | `AWS マネージドキーで暗号化されたファイルシステムのバックアップはボールトへコピーされない` | `retraction` | 論理エアギャップボールトへのコピーに、元のファイルシステムの CMK が要ること。**こちらの根拠は AWS の文書で、そちらの実装ガイドは同じ前提を表にしています。** 構成・RAM 共有・MPA・復元の手順はそちらが持ち、こちらは繰り返しません。そちらが記録する 1 回の観測（手動コピーの失敗）は、こちらでは使いません |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/aws-backup-logically-air-gapped-vault.md` | ``MessageCategory は `KMS_KEY_ERROR`、メッセージは`` | `retraction` | AWS マネージドキーのファイルシステムから論理エアギャップボールトへの手動コピーが失敗した 1 回の観測。主権のノートでは鍵の選択を作成前に決める理由として引く |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/aws-backup-logically-air-gapped-vault.md` | ``MessageCategory は `KMS_KEY_ERROR`、メッセージは`` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | `には、データが置かれ、送られる場所` | `retraction` | 設定プローブの出力がデプロイごとの所在（リージョン、鍵、バックアップのコピー元、SnapMirror の宛先、ピア）をまとめること |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | `には、データが置かれ、送られる場所` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `tests/test_fsx_kms_customer_key.py` | `cannot be swapped in place` | `retraction` | テンプレートが作るファイルシステムの鍵をカスタマーマネージドキーに限る検査の存在 |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `tests/test_fsx_kms_customer_key.py` | `cannot be swapped in place` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `integrations/snapmirror-flexcache-multicloud/docs/ja/research.md` | `Cross-region S3 AP re-attach RTO: ~3 分` | `retraction` | 別リージョンの SnapMirror 宛先を break して S3 Access Points をつなぎ直すまでの時間の実測 |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `integrations/snapmirror-flexcache-multicloud/docs/ja/research.md` | `Cross-region S3 AP re-attach RTO: ~3 分` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/bedrock-inference-profiles.md` | ``＝日本国内、`au.`＝豪州国内`` | `retraction` | 推論プロファイルの接頭辞が推論の地理的範囲を表すこと |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/bedrock-inference-profiles.md` | ``＝日本国内、`au.`＝豪州国内`` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docs/en/managed-kb-migration-evaluation.md` | `explicitly managing where vector data is stored` | `retraction` | ベクトルデータの置き場所を管理する要件があるときは現在の構成を残す、という判断基準 |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docs/en/managed-kb-migration-evaluation.md` | `explicitly managing where vector data is stored` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `NetApp Volume Encryption key management on FSx for ONTAP` | `retraction` | FSx for ONTAP でファイルシステムの AWS KMS キーの下に NVE を足せること（`documented`）と、FSx for ONTAP で NVE を有効にすることは試していないこと（E-062） |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `NetApp Volume Encryption key management on FSx for ONTAP` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `infrastructure/shared-backup-vault-lab/docs/verification-record.md` | `ソースリージョンの list-copy-jobs に、宛先ボールト ARN（ap-northeast-3）付きで出ました` | `retraction` | 東京から大阪の論理エアギャップボールトへのコピージョブが送信元リージョンの一覧に出た観測（E24、2026-10-12、1 回） |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `infrastructure/shared-backup-vault-lab/docs/verification-record.md` | `ソースリージョンの list-copy-jobs に、宛先ボールト ARN（ap-northeast-3）付きで出ました` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `infrastructure/shared-backup-vault-lab/docs/verification-record.md` | `クロスリージョンでも同じ共有ボールトと復旧ポイントが受け手に見えます` | `retraction` | 大阪の共有ボールトと復旧ポイントが受け手に見えたこと（V1、2026-10-12） |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `infrastructure/shared-backup-vault-lab/docs/verification-record.md` | `クロスリージョンでも同じ共有ボールトと復旧ポイントが受け手に見えます` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `integrations/snapmirror-flexcache-multicloud/docs/ja/research.md` | `稼働中の SnapMirror 宛先を ONTAP で mount すれば S3 AP で読める` | `retraction` | 稼働中の SnapMirror 宛先を break せずに S3 Access Points で読めること（SM-VAL-013、2026-09-13） |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `integrations/snapmirror-flexcache-multicloud/docs/ja/research.md` | `稼働中の SnapMirror 宛先を ONTAP で mount すれば S3 AP で読める` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `宛先のファイルシステムの転送性能と負荷を制御していないため、どの行も仮説で` | `retraction` | 同じリージョンの 2 つのファイルシステム間の SnapMirror の復旧測定 M5 の値を、宛先の転送性能と負荷を制御していないため仮説として扱うという留保。主権のノートはこの留保に沿って、M5 の値を同じファイルシステムの中の値と比べない（この文が消えれば、こちらの扱いの根拠が失われる） |
| `docs/en/domains/security-governance/notes/sovereignty-as-a-non-functional-requirement.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `宛先のファイルシステムの転送性能と負荷を制御していないため、どの行も仮説で` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `どちらの側でも使えない` | `retraction` | FlexCache の Cache 側で ARP が非対応・SnapLock が Origin / Cache のどちらにも置けないこと。**Cache 側の対応可否はこちらに置かず、この行でリンクして引く。** probe は SnapLock がどちらの側でも使えないという主張の文を指します |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `EC2 の 1 フローあたり全二重 5 Gbps` | `retraction` | FSx for ONTAP のファイルプロトコル（NFS・SMB）の単一接続が当たっているのは EC2 の 1 フロー上限であること。ブロックの単一接続には当てはめません |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `500〜592 MB/s に収まる` | `reread` | ファイルプロトコルの単一接続が 625 MBps に届かないこと。範囲の両端が単一接続の実測 3 行から出ているので、4 本目が足されれば動きます。**この行は「ブロックの 1 セッションが測られた時点で発火する見込み」と書いていました。測られましたが、発火しませんでした** — 引用先が行を足さない判断を測る前に決めていたためです（次の行の probe がその判断を指します）。**沈黙は「まだ測っていない」ではありませんでした** |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `行を足さず、範囲（500〜592 MB/s）も変えない` | `retraction` | ブロックの値を単一接続の 3 行に足さない、という測定前の判断。**上の行の probe が沈黙している理由そのものです。** これが消えたら、範囲が広がって上の probe が発火する可能性を検討してください |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `セッション数を帯域の割り算で決める形そのものが成立していない` | `retraction` | 必要セッション数を除数で割って出す算術が成立しないこと。**このノートが以前その算術に補正を足す指示を書いていた根拠を、正面から否定する主張です** |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `iSCSI の 1 本はその約 2 倍を運んだ` | `retraction` | 高い位置（1,135 MB/s）のデプロイで、ブロックの単一接続がファイル側の約 2 倍だったこと。**「ブロックが同じ位置に来るなら」という前提が成り立たないデプロイがあった根拠**で、以前の指示が逆向きになりうることの出どころです |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 → 2 では逐次スループットが 1 バイトも動かない` | `retraction` | 線形性が成立しないこと。**セッションを増やせば比例して伸びるという前提を否定します** |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続でのプロトコル差は再現しなかった` | `retraction` | iSCSI と NVMe/TCP の単一接続に差が無いこと。**プロトコルの選択を単一接続のスループットで決めない根拠** |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `環境が違ったから single が動いたのではない` | `retraction` | F-4 の節が、他のセルの一致を対照にしてこう書いていること。**このノートは、これを引用元の当時の読みとして書き、その後の F-5 で「デプロイの性質」に変わったと書いています。** この文が引用先から消えたら、引用元が食い違いを解消したということなので、「当時」の記述を「取り下げられた」に書き換えてください |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続の値はプロトコルではなくデプロイの性質である` | `retraction` | ブロックの多重度 1 の値が、プロトコルではなくデプロイごとの 2 つの位置として出ること。**このノートの「2 つの位置」の記述と、以前の指示を撤回した理由が依拠します** |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `同じデプロイの中では 2 つのプロトコルが同じ位置に出る` | `retraction` | 同じデプロイでは iSCSI と NVMe/TCP が同じ位置に出ること。**両プロトコルを測った 2 デプロイ（F-4、F-5）に限った記述**で、ノートも 2 デプロイと書いています |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `何がどちらになるかは確認していない` | `retraction` | どちらの位置になるかを決める要因を、引用元が確認していないこと。**「原因を前提にした設計をしない」というノートの指示が依拠する不在の主張**で、この文が書き換わったときに発火し、ノートの書き直しの合図になります。引用元が元の文を残したまま注記で要因を書いた場合は発火しません |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `documented な単一フローの 5 Gbps と 10 Gbps の位置にある` | `retraction` | 4.73 Gbps と 9.08 Gbps が、引用元の documented とする単一フローの 5 Gbps と 10 Gbps の位置にあたるという F-5 の節の記述。**このノートの「F-5 の節は、4.73 Gbps と 9.08 Gbps が、documented とする単一フローの 5 Gbps と 10 Gbps の位置にあたると書いています」が転記する主張**で、この文が書き換わったときに発火し、その転記を読み直す合図になります。どちらの位置になるかを決める要因は含まず、そちらは前の行の probe が指します。AWS 側の記載は守りません（10 Gbps 側は、このリポジトリでは確認していません）。引用元が元の文を残したまま注記で対応を取り下げた場合は発火しません |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `公開済みの 1,135.18 対 591.64 は、高い側のデプロイと低い側のデプロイを並べていた` | `retraction` | F-2 の 591.64 と F-4 の 1,135.88 の 1.92 倍が、高い側と低い側のデプロイを並べたものだったこと。**見出し「[要求パラメータと交渉結果が同じ多重度 1 が、別のデプロイで測り直すと別の位置に出たこと](../domains/block-storage/notes/paths-are-the-failover-mechanism.md#要求パラメータと交渉結果が同じ多重度-1-が別のデプロイで測り直すと別の位置に出たこと)」の節が、1.92 倍を測り直しでの変動ではなくデプロイ間の位置の差として書く根拠**です |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `公開値 1,970.43 の 2.04 倍である` | `retraction` | F-5 のデプロイの iSCSI 16 セッションが F-1 の 2.04 倍だったこと。**「16 本のとき予想の 5 分の 1」が F-1 のデプロイの値だと限定する根拠**です。特定の 2 点の比なので、測定が増えても書き換わりません |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `デプロイ内では 0.01 MB/s 以内に安定する` | `retraction` | F-5 のデプロイで NVMe/TCP の接続を 4 回やり直しても 591.65 MB/s で一致したこと。**位置が接続ごとの抽選ではないという記述の根拠**です |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `範囲 500〜592 MB/s は「これを超える多重度 1 の実測が無い」という意味ではない` | `retraction` | 引用先の表が動かないことが、測っていないことの証拠にならないという明示。**こちらが `500〜592 MB/s に収まる` を `reread` で引き続けられる理由**で、範囲の不変を「ブロックは未測定」と読み替えない歯止めです |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `別の上限である` | `retraction` | 近い値を同じ原因に束ねないという訂正そのもの。**ブロックの値をファイルの値で代用しない根拠。** 幅を含まないので、行が増えても動きません |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `500〜592 MB/s に収まる` | `reread` | 同じ主張の EN 版からの引用。ファイルプロトコルの単一接続が 625 MBps に届かないこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `iSCSI の 1 本はその約 2 倍を運んだ` | `retraction` | 同じ主張の EN 版からの引用。高い位置のデプロイで、ブロックの単一接続がファイル側の約 2 倍だったこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続の値はプロトコルではなくデプロイの性質である` | `retraction` | 同じ主張の EN 版からの引用。ブロックの多重度 1 の値が、プロトコルではなくデプロイごとの 2 つの位置として出ること |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `何がどちらになるかは確認していない` | `retraction` | 同じ主張の EN 版からの引用。どちらの位置になるかを決める要因を、引用元が確認していないこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `documented な単一フローの 5 Gbps と 10 Gbps の位置にある` | `retraction` | 同じ主張の EN 版からの引用。4.73 Gbps と 9.08 Gbps が、引用元の documented とする単一フローの 5 Gbps と 10 Gbps の位置にあたるという F-5 の節の記述。AWS 側の記載は守りません（10 Gbps 側は、このリポジトリでは確認していません）。元の文を残したまま注記で対応を取り下げた場合は発火しません |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `同じデプロイの中では 2 つのプロトコルが同じ位置に出る` | `retraction` | 同じ主張の EN 版からの引用。同じデプロイでは iSCSI と NVMe/TCP が同じ位置に出ること（F-4、F-5 の 2 デプロイ） |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `公開済みの 1,135.18 対 591.64 は、高い側のデプロイと低い側のデプロイを並べていた` | `retraction` | 同じ主張の EN 版からの引用。1.92 倍が高い側と低い側のデプロイを並べたものだったこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `公開値 1,970.43 の 2.04 倍である` | `retraction` | 同じ主張の EN 版からの引用。F-5 のデプロイの iSCSI 16 セッションが F-1 の 2.04 倍だったこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `デプロイ内では 0.01 MB/s 以内に安定する` | `retraction` | 同じ主張の EN 版からの引用。F-5 のデプロイで NVMe/TCP の接続を 4 回やり直しても 591.65 MB/s で一致したこと |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `ANA は 2 つのコントローラを 1 デバイスに統合し、逐次読みを 23% 上げた` | `retraction` | 同じ主張の EN 版からの引用。ANA が有効なカーネルで 2 コントローラが 1 デバイスに統合されること |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `6.1.186-228.374 / 6.12.103-127.188 / 6.18.48-107.148` | `retraction` | 同じ主張の EN 版からの引用。AL2023 のカーネル 3 系統で `CONFIG_NVME_MULTIPATH` が未設定だったこと |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `500 MiBps に一致する` | `retraction` | Amazon EFS の 499.79 MB/s は 1 フロー上限ではなくクライアント単位のクォータに一致すること。**近い値を同じ原因に束ねない。** クォータの固定値を指すので、行が増えても動きません |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `違いはキャッシュに何が残っていたか` | `retraction` | 同一構成・同一パラメータで 2 回測って 45% 振れ、違いはキャッシュに何が残っていたかだけだったこと。**probe は振れ幅ではなく原因を指します** — 振れ幅は導入部と該当節の 2 か所にあり、**こちらの記述が依拠しているのは原因の側**です |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `違いはデータを共有しているかどうかだけである` | `retraction` | 8 台・128 接続で、同じファイルを共有した場合と重ならない領域を読んだ場合の差。**probe は倍率ではなく原因の帰属を指します** — 倍率はブロック側との対比でも使われており、そちらだけが書き換わる形があります |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `既定 65,536 のままだと` | `retraction` | 既定 65,536 のままだと `rsize` が 64 KiB に切り下がるため、測定前に引き上げていること |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 の出どころが分かった` | `retraction` | チャネル数 4 の出どころがクライアント側の設定値だと記載されたこと（未測定の表、2026-09-20）。**下の行と 2 行で 1 組** |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `NIC を増やすかこの値を上げる試験は未実施` | `retraction` | チャネル数を 4 より増やす試験が未実施であること。このノートの「引用元が未測定としている範囲」の行が依拠する不在の主張で、試験が行われて行が書き換わると発火します |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-protocol-matrix-plan.md` | `コマンドラインでは渡せない` | `retraction` | 測定に使った器具と、パラメータがコマンドラインから渡せない制約 |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `書き換えの形を測る前に決めておく` | `retraction` | ブロックの値が出たときに単一接続の表をどう書き換えるかを、**測定前に** 4 通りで決めていたこと。**上の表が 3 行のまま動かない理由の所在**です |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `範囲に入ったことを原因が同じ証拠にしない` | `retraction` | 同じ範囲に収まったことを同じ上限に当たった証拠にしない、という歯止め。**引用元が EFS で 1 度誤った形**で、こちらの「似た値・別の上限」という主旨を支えています |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続の値はプロトコルではなくデプロイの性質である` | `retraction` | ブロックの多重度 1 の値が、プロトコルではなくデプロイごとの 2 つの位置として出ること。**単一接続の表にブロックの行を足さない理由の説明が依拠します** |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `同じデプロイの中では 2 つのプロトコルが同じ位置に出る` | `retraction` | 同じデプロイでは iSCSI と NVMe/TCP が同じ位置に出ること。**両プロトコルを測った 2 デプロイ（F-4、F-5）に限った記述**で、このノートの「ブロックの値をこの表に並べる条件」も 2 デプロイの値を挙げています。この文が書き換わったときに発火します。元の文を残したまま注記で書かれた場合は発火しません |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `何がどちらになるかは確認していない` | `retraction` | どちらの位置になるかを決める要因を、引用元が確認していないこと。**このノートの「決める要因が分かっていない」という記述と、未測定の表の最終行が依拠する不在の主張**で、この文が書き換わったときに発火し、ノートの書き直しの合図になります。引用元が元の文を残したまま注記で要因を書いた場合は発火しません |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `2 本目の経路に I/O を流していない` | `retraction` | ANA を持つカーネルの NVMe/TCP で、経路別のバイト数を数えると non-optimized 側へ流れていなかったこと。**「2 ノードへ分散する」という測定前の想定が実測で支持されない根拠**です |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `「3 行」→「4 行」。範囲は変えない` | `retraction` | 値が 500〜592 MB/s の内側に入る場合は、表を 4 行にして範囲を変えない、という測定前の決定。**591 MB/s の位置の値がこの場合に当たることを、このノートが書いています** |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `単一接続の 3 行は 500〜592 MB/s に収まる` | `reread` | 引用元の単一接続の表の直前にある、行数と範囲を述べた文。**「3 行」を「4 行」に書き換えても、範囲を動かしても発火します。** このノートの「2026-10-15 時点で引用元は表を 3 行のままにしている」という記述を読み直す合図です。文字列に行数を含めているのは、`500〜592 MB/s に収まる` だけだと「3 行」→「4 行」で範囲を変えない書き換え（引用元の事前決定の 1 行目）で発火しないためです |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `EC2 の 1 フローあたり全二重 5 Gbps` | `retraction` | FSx for ONTAP のファイルプロトコル（NFS・SMB）の単一接続が当たっているのは EC2 の 1 フロー上限であること。ブロックの単一接続には当てはめません（EN 版） |
| `docs/ja/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 削除したファイルが Snapshot のある間 S3 Access Points の `.snapshot` 経由で読めた実測。記憶を忘れる処理が全コピーに及ぶ必要があることの根拠 |
| `docs/en/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docker/nextjs/src/lib/agentcore/episodic-memory.ts` | `export async function deleteEpisode(` | `retraction` | エピソード記憶の削除を実装している関数の所在 |
| `docs/en/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docker/nextjs/src/lib/agentcore/episodic-memory.ts` | `export async function deleteEpisode(` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/ja/agentic-ai-on-aws.md` | `真実の源は AI の外にあります` | `retraction` | 記憶とベクトルを原本から作り直せる状態に保つという設計の前提 |
| `docs/en/domains/data-utilization/notes/agent-memory-tiers-and-forgetting.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/en/agentic-ai-on-aws.md` | `The source of truth sits outside the AI.` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `256 MiB ファイルの sha256 が親と一致` | `retraction` | クローンに付けたアクセスポイントから読んだ内容が元のボリュームと一致した実測 |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/reference/limits/s3ap-interoperability.md` | `The sha256 of a 256 MiB file matched the parent` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/pitfalls-volume-lifecycle.md` | `削除済みクローンがキューにある限り、親から見ればクローンは存在する。` | `retraction` | 分割していないクローンの削除が recovery queue に残り、元のボリュームの削除を妨げること |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/pitfalls-volume-lifecycle.md` | `削除済みクローンがキューにある限り、親から見ればクローンは存在する。` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `クローン作成で約 77 倍（193.0 秒と 2.5 秒）` | `retraction` | 小さなファイルが多いとクローン作成が遅い実測。並列の実験の数を決める根拠 |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-measurement-results.md` | `about 77 times as long for clone creation (193.0 and 2.5 seconds)` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `but does not record the requesting principal` | `retraction` | S3 Access Points 経由の操作で ONTAP の監査ログに要求者が残らないこと（E-018） |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `but does not record the requesting principal` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/evidence-ledger.json` | `AWS HealthOmics run inputs and outputs must be Amazon S3 URIs` | `retraction` | HealthOmics の run の入出力に S3 Access Points を指定できないこと（E-009） |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/evidence-ledger.json` | `AWS HealthOmics run inputs and outputs must be Amazon S3 URIs` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/guides/flexclone-serverless-patterns.md` | `共通データは物理的に 1 コピーのみ保持` | `retraction` | 研究者ごとの FlexClone で共通データを 1 コピーに保つパターンの所在 |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/guides/flexclone-serverless-patterns-en.md` | `FlexClone gives each researcher an independent writable copy` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 元のボリュームで `.snapshot` の中身がアクセスポイントから読めた実測。クローンでは未測定 |
| `docs/en/domains/data-utilization/notes/reproducible-research-datasets-for-agents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 同上（EN 版） |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `500 MiBps に一致する` | `retraction` | Amazon EFS の 499.79 MB/s は 1 フロー上限ではなくクライアント単位のクォータに一致すること。**近い値を同じ原因に束ねない。** クォータの固定値を指すので、行が増えても動きません |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `違いはキャッシュに何が残っていたか` | `retraction` | 同一構成・同一パラメータで 2 回測って 45% 振れ、違いはキャッシュに何が残っていたかだけだったこと。**probe は振れ幅ではなく原因を指します** — 振れ幅は導入部と該当節の 2 か所にあり、**こちらの記述が依拠しているのは原因の側**です |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `違いはデータを共有しているかどうかだけである` | `retraction` | 8 台・128 接続で、同じファイルを共有した場合と重ならない領域を読んだ場合の差。**probe は倍率ではなく原因の帰属を指します** — 倍率はブロック側との対比でも使われており、そちらだけが書き換わる形があります |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `既定 65,536 のままだと` | `retraction` | 既定 65,536 のままだと `rsize` が 64 KiB に切り下がるため、測定前に引き上げていること |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 の出どころが分かった` | `retraction` | チャネル数 4 の出どころがクライアント側の設定値だと記載されたこと（未測定の表、2026-09-20）。**下の行と 2 行で 1 組**（EN 版） |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `NIC を増やすかこの値を上げる試験は未実施` | `retraction` | チャネル数を 4 より増やす試験が未実施であること。このノートの「引用元が未測定としている範囲」の行が依拠する不在の主張（EN 版） |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-protocol-matrix-plan.md` | `コマンドラインでは渡せない` | `retraction` | 測定に使った器具と、パラメータがコマンドラインから渡せない制約 |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `書き換えの形を測る前に決めておく` | `retraction` | ブロックの値が出たときに単一接続の表をどう書き換えるかを、**測定前に** 4 通りで決めていたこと。**上の表が 3 行のまま動かない理由の所在**です |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `範囲に入ったことを原因が同じ証拠にしない` | `retraction` | 同じ範囲に収まったことを同じ上限に当たった証拠にしない、という歯止め。**引用元が EFS で 1 度誤った形**で、こちらの「似た値・別の上限」という主旨を支えています |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続の値はプロトコルではなくデプロイの性質である` | `retraction` | 同じ主張の EN 版からの引用。ブロックの多重度 1 の値が、プロトコルではなくデプロイごとの 2 つの位置として出ること |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `同じデプロイの中では 2 つのプロトコルが同じ位置に出る` | `retraction` | 同じ主張の EN 版からの引用。同じデプロイでは iSCSI と NVMe/TCP が同じ位置に出ること（F-4、F-5 の 2 デプロイ）。この文が書き換わったときに発火します。元の文を残したまま注記で書かれた場合は発火しません |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `何がどちらになるかは確認していない` | `retraction` | 同じ主張の EN 版からの引用。どちらの位置になるかを決める要因を、引用元が確認していないこと。この文が書き換わったときに発火します。元の文を残したまま注記で要因を書いた場合は発火しません |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `2 本目の経路に I/O を流していない` | `retraction` | 同じ主張の EN 版からの引用。「2 ノードへ分散する」という測定前の想定が実測で支持されない根拠 |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/block-protocol-matrix-plan.md` | `「3 行」→「4 行」。範囲は変えない` | `retraction` | 同じ主張の EN 版からの引用。値が 500〜592 MB/s の内側に入る場合は、表を 4 行にして範囲を変えない、という測定前の決定 |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `単一接続の 3 行は 500〜592 MB/s に収まる` | `reread` | 同じ主張の EN 版からの引用。「3 行」を「4 行」に書き換えても、範囲を動かしても発火します |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `warm と cold の差は存在しませんでした` | `retraction` | 非圧縮データで測り直すと warm / cold の差が消えたこと。**キャッシュ差という説明そのものが撤回された記録**です |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `ゼロブロックをディスクに行かずに返します` | `retraction` | 撤回の理由。**probe は結果ではなく機序を指します** |
| `docs/en/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `購入した容量を分け合うので、クライアントを増やしても合計は増えません` | `retraction` | 読み手を増やしても合計スループットが増えないこと。**弾性のサービスと逆向きだという所見の根拠**です |
| `docs/en/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `購入した 128 MBps の 4.5 倍です` | `retraction` | 読み取りが購入した設定値を大きく超えること。**設定値を読み取りの天井として使えない根拠**です |

| `docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `購入した容量を分け合うので、クライアントを増やしても合計は増えません` | `retraction` | 読み手を増やしても合計スループットが増えないこと。**弾性のサービスと逆向きだという所見の根拠**で、容量計画の単位がファイルシステムであることの実測です |
| `docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `購入した 128 MBps の 4.5 倍です` | `retraction` | 読み取りが購入した設定値を大きく超えること。**設定値を読み取りの天井として使えない根拠**です |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `warm と cold の差は存在しませんでした` | `retraction` | 非圧縮データで測り直すと warm / cold の差が消えたこと。**キャッシュ差という説明そのものが撤回された記録**で、こちらの対策表の「テストデータを非圧縮にする」がこれに依拠しています |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `ゼロブロックをディスクに行かずに返します` | `retraction` | 撤回の理由。**probe は結果ではなく機序を指します** — 比の 1.00 は再測定の値なので、機序の記述が消えれば「なぜ差が消えたか」が失われます |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `2026-09-02、専用の環境をもう一度立てて` | `retraction` | 約 450 MB/s の頭打ち（F 項目）を測った日。**日付の出どころとして段落からリンクする節**で、リージョンはこの節にも書かれていません |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-throughput-measured.md` | `8 台で 8.01 倍、1 台あたりは 785〜802 MB/s でほぼ一定` | `retraction` | Amazon S3 Files で、`c5n.2xlarge` を全台が同じファイルを読む条件で 1 → 8 台に増やすと合計が伸びた 1 回のサンプル。**1 台のプロキシ上限と台数の伸びを別の問いとして書く根拠**で、9 台以上は引用元も未測定です |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `止めているのはローカルのプロキシです` | `retraction` | Amazon S3 Files の頭打ちの位置が単一フロー上限ではなくクライアント上のプロキシの CPU だということ。**上限の置き場所の表に 1 行を足した根拠**で、対処がホストの太さでありマウントオプションではないという判断につながります |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `指定するとマウントはハングしました` | `retraction` | 非対応オプションが拒否も黙殺もされずハングすること。**「非対応」が「指定すると失敗する」ではない実例**です |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `8 ストリームで約 450 MB/s に達し、16 では伸びません` | `retraction` | 頭打ちの位置。**単一フロー上限（約 5 Gbps）に当たっていないことを示す値**で、上のプロキシ CPU の所見と対になります |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `差の 6 ms がすべて起動コストである、とまでは言えません` | `retraction` | 逆方向では CLI 起動コストを切り分けていないという留保。**20 倍を係数として持ち歩かない根拠**で、引用元が自分で置いた歯止めです |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `代表値として引くなら 8 ms です` | `retraction` | 同じ方向の 3 回の測定（7 / 8 / 14 ms）のうちどれを引くかという引用元の判断。**14 ms を代表値として引かない根拠**です |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `Origin への往復が不要になります` | `retraction` | Cache 取り込み後の読み取りが 3〜5 ms になる理由。**probe は所要時間ではなく機序を指します** — 数値は表にもあり、そちらだけが動く形があります |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3-access-point.md` | `50 GiB を超えるファイルは、ファイル側で作れば S3 側から読める` | `retraction` | 50 GiB がアップロード側だけの上限であること。**こちらが 4 か所で「この経路では扱えない」と書いていたのを直した根拠**で、逃げ道が documented であるという主張の所在です |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3-access-point.md` | `経路が生きていることを示さずに大きい側だけ測ると` | `retraction` | 同一セッションのコントロールの存在。**これが無いと「50 GiB 超だから失敗した」と「経路が壊れていた」を区別できません** — 数値ではなく対照の必要性を述べた文を指します |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3-access-point.md` | `所要時間をディスク読み取りの性能として引用してはいけない` | `retraction` | 537 秒が疎ファイルの取得であって読み取り性能ではないという留保。**引用元が自分で置いた歯止め**です |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `ファイルシステムは満杯ではなく` | `retraction` | HTTP 507 と「ファイルシステムの容量上限」が qtree のファイル数クォータを指していること。**エラー文が原因を誤って伝える形**で、対照（上限を 10 → 50 に上げると同一 PUT が通る）がこれを支えています |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `ファイル単位クローンだけがジョブを残さない` | `retraction` | ファイル単位クローンの失敗が観測できないこと。**probe は 202 という応答ではなく、対照で絞り込んだ結論を指します** — ボリューム作成とボリュームクローンは同一セッションで解決できるジョブを返しており、権限の問題ではありません |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `NFS / SMB から見えるので、収集層のボリュームを人が覗く運用では` | `retraction` | AP を付けたボリュームに現れる内部ディレクトリが NFS / SMB から見えること。**ディレクトリ名そのものは 2 か所にあるので、可視性を述べた文を指します** |
| `docs/ja/domains/multiprotocol-identity/notes/smb-errors-do-not-name-their-cause.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-share-and-identifier-reading.md` | `シークレットの存在はアカウントの存在ではない` | `retraction` | パスワード誤りとして現れるアカウント不在。**このノートの結論そのもの**です |
| `docs/ja/domains/multiprotocol-identity/notes/smb-errors-do-not-name-their-cause.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-share-and-identifier-reading.md` | `junction path は共有名ではない` | `retraction` | SMB で到達できるのは共有だけで、ボリューム作成では到達名ができないこと |
| `docs/ja/domains/multiprotocol-identity/notes/smb-errors-do-not-name-their-cause.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-share-and-identifier-reading.md` | `既定 ACL は Everyone / Full Control である` | `retraction` | 新しく作った共有が権限の測定に使えないこと。**疎通確認と権限確認を分ける根拠**です |
| `docs/ja/domains/multiprotocol-identity/notes/smb-errors-do-not-name-their-cause.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-share-and-identifier-reading.md` | `同じ環境の中で区切り文字が混在することは普通にある` | `retraction` | 名前を隣の名前から導出できないこと。**probe は規則ではなく、規則が要る理由（実際に混在した）を指します** |
| `docs/en/domains/multiprotocol-identity/notes/smb-errors-do-not-name-their-cause.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-share-and-identifier-reading.md` | `シークレットの存在はアカウントの存在ではない` | `retraction` | パスワード誤りとして現れるアカウント不在。**このノートの結論そのもの**です |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-design-guide.md` | `作成経路によって成否が変わるので、CLI で失敗しても仕様上不可能とは判断しない` | `retraction` | FlexGroup の作成が ONTAP CLI では FabricPool の互換性エラーになり Amazon FSx の API では通った、という実測から出た規則。**CLI の失敗を仕様上の不可能と読まないための歯止め**です |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-design-guide.md` | `衝突するのは経路が変わったときである` | `retraction` | S3 Access Point 経由なら 50 GiB で止まるので write-back の検証範囲（100 GB 未満）と衝突しないが、Cache 側の NFS / SMB から直接書くと止めるものが無いこと。**層をまたぐ境界どうしの噛み合わせ**で、単独のページを読んでいると気づきません |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-design-guide.md` | `リーフとその下の階層に同じ名前を使わない` | `retraction` | マニフェストの置き方が名前の衝突を生む形と、その回避規則。**キー設計の段階でしか防げないという主張の所在**です |
| `docs/ja/reference/decision-trees/measured-throughput-triage.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `何がどちらになるかは確認していない` | `retraction` | ブロックの単一接続の値が 2 つの位置に出る理由を、引用元が確認していないこと。**「理由は引用元に書かれていない」というこの決定木の記述と、「5 Gbps と 10 Gbps の位置にあたるが、どちらの位置になるかを決めるものは確認していない」という一文の後半が依拠する不在の主張**で、この文が書き換わったときに発火し、ブロックのノードを書き直す合図になります。一文の前半の「5 Gbps と 10 Gbps の位置にあたる」は次の行の probe が指します。引用元が元の文を残したまま注記で理由を書いた場合は発火しません |
| `docs/ja/reference/decision-trees/measured-throughput-triage.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `documented な単一フローの 5 Gbps と 10 Gbps の位置にある` | `retraction` | 4.73 Gbps と 9.08 Gbps が、引用元の documented とする単一フローの 5 Gbps と 10 Gbps の位置にあたるという F-5 の節の記述。**この決定木のブロックの行の「引用元の F-5 の節は、4.73 Gbps と 9.08 Gbps が、documented とする単一フローの 5 Gbps と 10 Gbps の位置にあたると書いています」が転記する主張**で、この文が書き換わったときに発火し、ブロックの行を書き直す合図になります。どちらの位置になるかを決める要因は含まず、そちらは前の行の probe が指します。AWS 側の記載は守りません（10 Gbps 側は、この決定木では確認していません）。引用元が元の文を残したまま注記で対応を取り下げた場合は発火しません |
| `docs/ja/reference/decision-trees/measured-throughput-triage.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `1 接続の値はプロトコルではなくデプロイの性質である` | `retraction` | ブロックの単一接続の値が、プロトコルではなくデプロイごとの 2 つの位置として出ること。**ブロックを「約 5 Gbps」の分岐から外し、1 つの上限として読まない根拠**です |
| `docs/ja/reference/comparison/throughput-levers.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `3,551〜5,149 MB/s` | `reread` | 接続数を上げたときの実測値と、それが追加料金なしで最も大きく動いた手段だったこと |
| `docs/ja/reference/comparison/throughput-levers.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `観測したチャネル数は 4 であり` | `retraction` | SMB Multichannel で観測したチャネル数が 4 だったこと。**サーバー側の `max_connections_per_session` が既定の 32 のままの観測**で、設定を上げても 4 で止まったという意味ではありません |
| `docs/ja/reference/comparison/throughput-levers.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 の出どころが分かった` | `retraction` | チャネル数 4 の出どころがクライアント側の設定値だと記載されたこと（未測定の表、2026-09-20）。**probe は「分かった」という主張の文を指します。** 撤回されれば、こちらの出どころの記述が根拠を失います |
| `docs/ja/reference/comparison/throughput-levers.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `NIC を増やすかこの値を上げる試験は未実施` | `retraction` | チャネル数を 4 より増やす試験が未実施であること。**未実施という不在の主張**なので `retraction` に置きます。試験が行われて行が書き換わると発火し、こちらの「未測定」「原因が確定したとは書かない」が古くなります |
| `docs/en/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-authorization-model.en.md` | `There is no subtraction across them` | `retraction` | The two authorization layers are independent, with no subtraction across them |
| `docs/en/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/en/saas-to-fsx-ontap-migration.md` | `always requires an agent and Basic mode` | `retraction` | An FSx for ONTAP destination always needs an agent and Basic mode in AWS DataSync |
| `docs/en/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/saas-to-fsx-ontap-migration.md` | `常にエージェントと Basic モードが必要です` | `retraction` | FSx for ONTAP を宛先にすると AWS DataSync でエージェントと Basic モードが必要になること |
| `docs/ja/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-authorization-model.md` | `層をまたいだ引き算は起きません` | `retraction` | IAM とファイル権限の 2 層が独立で、層をまたいだ引き算が起きないこと |
| `docs/ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/snaplock-audit-log-console-guardrails.md` | `デフォルト 0 年 / 最小 0 年 / 最大 30 年` | `retraction` | 保持期間の欄が監査ログ用ではなく、既定 0 年のまま 6 か月削除できなかった実測 |
| `docs/ja/playbooks/02-design/notes/how-end-users-reach-the-data.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/file-portal-amplify-gen2.md` | `作らずに済むかもしれません` | `retraction` | ブラウザ UI を自作する前に AWS Transfer Family で足りるかを先に判定すること |
| `docs/ja/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/saas-to-fsx-ontap-migration.md` | `常にエージェントと Basic モードが必要です` | `retraction` | FSx for ONTAP を宛先にすると AWS DataSync でエージェントと Basic モードが必要になること |
| `docs/ja/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/en/saas-to-fsx-ontap-migration.md` | `always requires an agent and Basic mode` | `retraction` | An FSx for ONTAP destination always needs an agent and Basic mode in AWS DataSync |
| `docs/ja/reference/limits/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-object-size-limits-verification.md` | `上限は正確に 50 GiB = 53,687,091,200 バイト` | `retraction` | オブジェクトサイズ上限の記載変更に対して、実際にエラーになるサイズを実測で確定したこと。**probe は確定した値そのものを指します** — 記載変更を表す `5 GB → 50 GB` は目的の節と質問の節にあり、**実測結果が変わっても動きません** |
| `docs/ja/reference/recent-updates.md` | `VMware-Migration-EC2-ONTAP` | `docs/ja/atx-fsxn-ga-verification.md` | `約 3 分後に開始し 60 秒未満で完了` | `retraction` | AWS Transform の FSx for ONTAP 対応 GA スコープの実機確認と、Finalize を承認のうえ実行した結果（split の所要時間と不可逆性）。**probe は所要時間の実測を指します** — 「承認を得て実行」はステータス行・未解消項目の表・本文の 3 か所にあり、**不可逆性の記述も 3 か所あるため pin できません** |
| `docs/ja/playbooks/03-migrate/notes/lun-copy-and-file-copy-stay-inside-one-file-system.md` | `VMware-Migration-EC2-ONTAP` | `docs/ja/atx-fsxn-ga-verification.md` | `ブートボリュームは常に EBS` | `retraction` | コピーと移行のツールの比較で、AWS Transform MGN の移行先に FSx for ONTAP を指定した実施記録として引く。データボリュームだけが FSx for ONTAP に移り、ブートボリュームは EBS に残るという範囲の所在 |
| `docs/ja/domains/block-storage/notes/when-shared-block-changes-the-design.md` | `VMware-Migration-EC2-ONTAP` | `docs/ja/tco-comparison.md` | `逆転点はスループット容量に比例します。` | `retraction` | Amazon EBS と FSx for ONTAP の単価の逆転点が必要スループットキャパシティに依存し、定数化できないこと。**probe は主張そのものを指します** — 数値はそちらのサンプル構成の定価計算であり本番の見積りではありません。逆転が定数で決まると言えなくなれば、こちらの容量帯限定の結論が根拠を失います |
| `docs/en/domains/block-storage/notes/when-shared-block-changes-the-design.md` | `VMware-Migration-EC2-ONTAP` | `docs/ja/tco-comparison.md` | `逆転点はスループット容量に比例します。` | `retraction` | 同じ主張の EN 版からの引用。Amazon EBS と FSx for ONTAP の単価の逆転点が必要スループットキャパシティに依存し、定数化できないこと |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `NFSv2 と NFSv3 は非対応` | `retraction` | Amazon EFS が NFSv3 に対応しないこと。NFSv3 が要件なら EFS が選択肢から外れる根拠 |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `NFSv4.2 は対応プロトコルとして挙げられていない` | `retraction` | Amazon EFS の NFSv4.2 非対応。**列挙に無いことが根拠**で、非対応と明記されているわけではありません |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `Windows を実行する EC2 インスタンスからの EFS のマウントは非対応` | `retraction` | Amazon EFS が Windows から使えないこと。**「EFS は SMB 非対応」の唯一の根拠でもあり、SMB 非対応を独立の主張として書かない** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | ``EFS は `nconnect` にも非対応`` | `retraction` | Amazon EFS が `nconnect` に対応しないこと |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `実効オプションではなく接続数で判定した` | `retraction` | `nconnect` の可否を実効オプションで判定できないこと。EFS でも `nconnect=16` は実効オプションに現れます |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `倍率 2.97 は **1,500 ÷ 500 = 3.0** に一致しており` | `retraction` | Amazon EFS のマウントヘルパー使用時の倍率がクォータ比に一致し、フロー数には比例しないこと |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `12,173 MiB/s = **102 Gbps**` | `retraction` | FSx for ONTAP のネットワーク上限が単一のデータ LIF ではないことの裏取り。**単一接続の値から外挿しない** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `観測したチャネル数は 4 であり` | `retraction` | SMB Multichannel で観測したチャネル数が 4 だったこと。**サーバー側の `max_connections_per_session` が既定の 32 のままの観測**で、設定を上げても 4 で止まったという意味ではありません |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 の出どころが分かった` | `retraction` | チャネル数 4 の出どころがクライアント側の設定値だと記載されたこと（未測定の表、2026-09-20）。**下の行と 2 行で 1 組** — 出どころだけを引くと、4 より増やせると読めるため |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `NIC を増やすかこの値を上げる試験は未実施` | `retraction` | チャネル数を 4 より増やす試験が未実施であること。**出どころが分かったことと、増やせると確かめたことを分ける根拠**です。試験が行われて行が書き換わると発火します |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `キャッシュの温度が揃っていない` | `retraction` | NFS 16 接続の列と SMB Multichannel の列が同条件でないこと。**この 2 列から SMB と NFS の優劣を取らない** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/performance-testing-guide.md` | `2,200 MB/s → 267 MB/s` | `retraction` | ボリューム使用率の上昇で書き込みが落ちること |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/performance-testing-guide.md` | ``測定ファイルを `rm` しても空きは戻らない`` | `retraction` | 削除では容量が戻らないこと。**上の行だけを引くと回復手順を誤るため、2 行で 1 組** |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `性能仕様表には NVMe キャッシュの列が**ありません**` | `retraction` | 性能仕様表とデプロイタイプの節が食い違っていること。**列の不在を「非対応」と読むか「記載なし」と読むかで結論が変わる** |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `ONTAP に直接聞いて決着させました` | `retraction` | 食い違いを ONTAP への直接確認で決着させたこと。**上の行だけだと「表に列が無い」で終わり、どう確定させたかが落ちるため 2 行で 1 組** |
| `docs/ja/reference/file-protocol-resource-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/errata-fpolicy-s3ap-coverage.md` | `書き込みが S3 Access Point 経由で届く場合には成り立たない` | `retraction` | FPolicy による遮断が S3 Access Point 経由の書き込みには成り立たないこと |
| `docs/ja/reference/file-protocol-resource-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/support-matrix-fsx-ontap-flexcache-s3ap.md` | `ONTAP バージョンだけでは判断できない` | `retraction` | マネージドサービス上の機能可否が ONTAP のバージョンだけでは決まらないこと |
| `docs/ja/reference/decision-trees/file-storage-selection.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/decision-trees/choosing-this-architecture.md` | `S3 Access Point のみでよい。ファンアウトは不要` | `retraction` | 利用拠点が Origin と同一なら FlexCache のファンアウトが不要であること。この決定木の終端 5 から送り出す先 |
| `docs/ja/reference/fsx-ontap-fit-conditions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `公開ドキュメントに記載を見つけられていない。「できない」ではない` | `retraction` | 供出元の「未確認」の定義。**`cannot` と読み替えないことの根拠** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `8 台の 11,194.7 MiB/s は 94 Gbps である` | `retraction` | 同じファイルを 8 台で読んだときのポート実測。**重ならない領域の表と 2 行で 1 組**  |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 台と 8 台で止まった` | `retraction` | 重ならない領域では 4 台で頭打ちになること。**同一ファイル側の行だけを引くと逆の結論になる** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `同一ファイル側の伸びは、ONTAP のメモリが重なりを供給した結果である` | `retraction` | 伸びの原因。2 つの表を片方だけ引いてはいけない理由 |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `クライアントを 4.5 倍の型に変えても 0.6% しか動かない` | `retraction` | 15 分の持続書き込みがクライアント律速ではないこと |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `SMB は NFS の 72.1%` | `retraction` | 同一環境・同一物理ポートでの NFS との比。**どちらが公表値に近いかを優劣の根拠にしない** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-multichannel-enablement.md` | `ONTAP 9 の SMB Multichannel は無効で出荷される` | `retraction` | SMB Multichannel が ONTAP で既定無効であること。**すべての SMB 数値の前提** |
| `docs/ja/reference/comparison/file-storage-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/smb-multichannel-enablement.md` | `成功したという応答は、その接続に適用された証拠ではない` | `retraction` | 有効化が既に張られた接続に届かないこと（Tree Connect） |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/cross-protocol-directions.md` | `正しい値は今回の p50 44 ms です` | `retraction` | 4 方向の反映速度と、NFS → S3 AP 方向の正しい値。**873 ms は CLI 起動コストを含む旧値で、引用してはいけない側** |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-nfs-visibility.md` | `7 ms 対 2,171 ms` | `retraction` | 同一操作の観測値がクライアントのマウントオプションで 300 倍変わること。**「反映が遅い」の原因がストレージ側とは限らない根拠** |
| `docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-measured.md` | `削除と上書きは、新規作成と同じ桁です` | `retraction` | Amazon S3 Files のファイル → S3 方向が新規作成・削除・上書きのいずれも 60 秒級であること。**片方向だけの現象ではないこと** |
| `docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `約 60 秒のバッチング窓が実在し分布も狭い` | `retraction` | S3 Files のファイル側の書き込みがバケットに出るまで約 60 秒まとめられること。**このノートの逆方向（S3 Files → ボリューム）の待ちが、コピーではなくエクスポートで決まる根拠**です |
| `docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-throughput-measured.md` | `共有エポックで同時起動` | `retraction` | クライアント台数の測定が、全クライアントを同じ時刻に一斉に始める方式であること。**台数ごとの合計を読むときの測定条件の所在**です |
| `docs/ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-s3-vs-s3ap.md` | `S3 Files 読み取り (取り込み後の読み出しとメタデータ)` | `retraction` | S3 Files の月額が費目の構成要素の合算であること。**このノートの合算値（導出値）の元になる費目の所在**です |
| `docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-measured.md` | `1,533.1 ms` | `retraction` | S3 Files で S3 API の書き込みがファイルとして読めるまでの p50。**このノートが比べる、正本をバケットに置く形の待ち**です |
| `docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/cross-protocol-directions.md` | `持続接続では SMB と NFS は同等です` | `retraction` | AD に参加した SVM で、S3 Access Points の `PutObject` を FlexCache 経由で SMB と NFS で読んだ記録（2026-08-10）。このノートの workgroup の測定とは環境が違う、という比較の外の参考 |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-operations.md` | `同一実行内の対照がすべて成功しているため、手順の誤りではありません` | `retraction` | `UploadPartCopy` の `NoSuchKey` に同一実行内の `CopyObject` 対照があること。**切り分けの手順そのもの** |
| `docs/ja/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 委任された管理者で実行できない操作が**存在すること**。**`volume rehost` が FSx for ONTAP で実行できるかは AWS が文書化していないため、この一覧が判断の出発点になります。** 一覧はそちらが持ち、**probe は一覧の中身ではなく存在を指します** |
| `docs/en/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 同じ主張の EN 版からの引用。委任された管理者で実行できない操作が**存在すること**。一覧はそちらが持ち、**probe は一覧の中身ではなく存在を指します** |

| `docs/ja/domains/data-utilization/notes/serving-a-replication-destination-over-s3.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/en/s3ap-flexcache-snapmirror-considerations.md` | `no break and no clone` | `retraction` | 稼働中の SnapMirror 宛先を break もクローンもなしに読めること。**この主張は 2026-09-13 に逆向きへ訂正された経緯があるため、probe が生きていても本文が現在の結論と一致しているかを併せて確認してください** |
| `docs/ja/domains/data-utilization/notes/serving-a-replication-destination-over-s3.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/en/s3ap-flexcache-snapmirror-considerations.md` | `PERMISSION_DENIED` | `retraction` | 宛先への書き込みがエンジン層で拒否されること。**読めることだけを引くと書けると誤読されるため、上の行と 2 行で 1 組** |
| `docs/ja/domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `solutions/flexcache/devops-cicd/README.md` | `に反映されるまで ~30 分かかる` | `retraction` | ONTAP REST API で作った FlexClone が Amazon FSx API に現れるまで約 30 分かかるという記録。**こちらは AWS 側（コンソール）で作る経路を別に観測しており、30 分を AWS 側の経路には当てはめません**。この記録が消えると、ONTAP 側で作る経路との比較の片側が失われます |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `integrations/snapmirror-flexcache-multicloud/docs/en/research.md` | `the refusal is by volume kind` | `retraction` | FlexCache の Cache Volume に S3 Access Point を取り付けられないこと。**probe はエラー文字列ではなく再確認の記述を指します** — エラー文は表と根拠欄の 2 か所にあり、片方を書き換えても発火しないためです。指しているのは**拒否がボリュームの種別によるものだ**という、この制約の非自明な部分です — マウント済みで API が RW と報告する状態でも阻まれます |
| `docs/ja/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `verification-pack/fpolicy-event-source/evidence/2026-09-14/evidence-record.yaml` | `is an invalid value for field "protocol"` | `retraction` | FPolicy の event が `s3` を受け付けないことを ONTAP 9.18.1P5 で再確認した記録。**ONTAP が返すエラー文字列そのものなので、後の版が `s3` を受け付けるようになれば発火します。** 候補集合を指す `accepted:` の行ではなくこちらを取るのは、YAML のリストが整形で改行され得るためです |
| `docs/en/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `verification-pack/fpolicy-event-source/evidence/2026-09-14/evidence-record.yaml` | `is an invalid value for field "protocol"` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `raised no FPolicy notification` | `retraction` | S3 Access Point 経由の操作が FPolicy 通知を発火しないこと、およびその測定の手順・環境表・生の件数の所在。**結論だけを持っていて方法に到達できない状態を解消するための行です** |
| `docs/en/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `raised no FPolicy notification` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `no spontaneous disconnect` | `retraction` | 72 時間の連続観測で自発的な切断が 0 件だったこと。**1 回・1 構成の測定なので、一般化していないことも併せて転記しています** |
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `Immediate (observed at 0.3 s)` | `retraction` | 通知の遅延がサブ秒であること。**こちらは桁だけを判定として書き、正確な値はこの引用先に置いています** |
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/operational-notes-fpolicy.md` | `NOT used for routing FPolicy traffic` | `retraction` | NLB を FPolicy の経路に置けず、ヘルスチェック専用になること |
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/operational-notes-fpolicy.md` | `KeepAlive messages to the FPolicy server every 120 seconds` | `retraction` | 健全性の指標が届く間隔。**訂正が入るまで桁でも引用していなかった値**で、こちらは桁だけを書いて正確な値をここから引きます |
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/operational-notes-fpolicy.md` | `The query window has to be wider than` | `retraction` | 診断の窓が KeepAlive の間隔より広くなければならないこと。**これが無いと「通知が来ない」と「窓が短い」を区別できず、健全なパイプラインを異常と報告します** |
| `docs/ja/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `no difference by path was observed` | `retraction` | ARP の検知に経路による差が無いこと。**件数をこちらから移した先**で、ファイルプロトコル側の対照を含みます |
| `docs/en/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-fpolicy-s3ap-and-session.md` | `no difference by path was observed` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/fpolicy-production-architecture-patterns.md` | `fails over to secondary servers` | `retraction` | 冗長化が ONTAP のネイティブなフェイルオーバーであること。**AWS 側のロードバランサでは代替できない根拠** |
| `docs/ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/fpolicy-production-architecture-patterns.md` | `~2 minute recovery gap` | `retraction` | 再起動時の欠落窓が分の桁であること。**取り込みに使う場合、この窓は読み込まれないファイルになります** |
| `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `27 分でバースト枠が尽き、2.0 倍の段差がつく` | `retraction` | 短い測定で採った値が使えないこと、および段差が 2.0 倍であること。**こちらは機構だけを持っていて大きさを持っていませんでした** |
| `docs/en/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `27 分でバースト枠が尽き、2.0 倍の段差がつく` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `なだらかな低下ではなく、階段である` | `retraction` | 低下が階段状で 10 秒の 1 区間で完了すること。**「試験を延ばして落ちる点を探す」手順が前提にしている形**で、なだらかな減衰だと読むと探し方が変わります |
| `docs/en/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `なだらかな低下ではなく、階段である` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `満タンから 27 分バーストでき、30 分の無負荷で満タンに戻る` | `retraction` | 消費と回復の関係。**ワークロードの形からどちらの値を見るかを決める根拠**で、間隔 30 分という境界がここから出ます |
| `docs/en/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `満タンから 27 分バーストでき、30 分の無負荷で満タンに戻る` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `再現性は傾きについて言えることで、持続時間について` | `retraction` | 27 分が 1 回の観測であること。**これが無いと持続時間を再現性のある値として引用してしまいます** — 引用元が自ら区別している範囲です |
| `docs/en/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `再現性は傾きについて言えることで、持続時間について` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `枠が無い構成では、残枠のメトリクスが 0 ではなく不在である` | `retraction` | 上位の指定値で残枠メトリクスがレコードごと出なくなること。**0 と不在を読み分ける根拠**で、不在を 0 と読むと常時枯渇のダッシュボードになります |
| `docs/en/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `枠が無い構成では、残枠のメトリクスが 0 ではなく不在である` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `ANA は 2 つのコントローラを 1 デバイスに統合し、逐次読みを 23% 上げた` | `retraction` | ANA が有効なカーネルで 2 コントローラが 1 デバイスに統合されること。**こちらが「未確認」を取り下げた根拠そのもの**で、これが消えると当方に実測が無い状態へ戻ります |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `6.1.186-228.374 / 6.12.103-127.188 / 6.18.48-107.148` | `retraction` | AL2023 のカーネル 3 系統で `CONFIG_NVME_MULTIPATH` が未設定だったこと。**当方の根拠は 1 系統だけ**なので、これが消えると「この 1 カーネルに限らない」と書けなくなります |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `を設定したのは私ではない` | `retraction` | `iopolicy` が `queue-depth` になるのは `nvme-cli` の udev 規則によることの出どころ。**手順が指示する `round-robin` との差を「読者の設定ミス」と読ませない歯止め**です |
| `docs/ja/domains/block-storage/notes/what-block-monitoring-shows.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `600 GiB を NVMe/TCP で書いたあとでも 0 件で` | `retraction` | `nvmf_lif` が行を返さないこと。**経路別バイト数を `nvmf_tcp_port` から取る、という手順の根拠**で、これが消えると 2 本目の使用を確かめる経路の記述が宙に浮きます |
| `docs/en/domains/block-storage/notes/what-block-monitoring-shows.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `600 GiB を NVMe/TCP で書いたあとでも 0 件で` | `retraction` | 同じ主張の EN 版からの引用。`nvmf_lif` が行を返さないこと |
| `docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `この 1,024 という数字が何を指しているのかは確認できていない` | `retraction` | 第 2 世代の書き込みで例外表の 1,024 MBps が何を指すか未確定であること。**引用元が判断を保留していることが、こちらが片方の記述だけで見積もらないよう書ける根拠**です |
| `docs/en/domains/performance/notes/where-throughput-is-determined-and-shared.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `この 1,024 という数字が何を指しているのかは確認できていない` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/performance/notes/directory-size-is-capped-separately-from-file-count.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/delegation-ledger.md` | `単一ディレクトリの最大サイズ（maxdir-size）の上限と、超過時の列挙コストの増大` | `retraction` | maxdir-size の知見が Hub 側の本体としてこのノートへ委ねられていること。**Spoke の委任の記録（`delegation-ledger.md`）がこの行を Spoke 側へ戻すか消せば、「委ねられた」というこちらの記述が古くなります** |
| `docs/en/domains/performance/notes/directory-size-is-capped-separately-from-file-count.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/delegation-ledger.md` | `単一ディレクトリの最大サイズ（maxdir-size）の上限と、超過時の列挙コストの増大` | `retraction` | 同上（EN 版）|
| `docs/ja/playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/delegation-ledger.md` | `高ファイル数ワークロードで FSx for ONTAP を選ぶ/選ばないの採用判断材料` | `retraction` | 高ファイル数の採用判断材料が Hub 側の本体としてこのノートへ委ねられていること。**Spoke の委任の記録（`delegation-ledger.md`）がこの行を Spoke 側へ戻すか消せば、「委ねられた」というこちらの記述が古くなります** |
| `docs/en/playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/delegation-ledger.md` | `高ファイル数ワークロードで FSx for ONTAP を選ぶ/選ばないの採用判断材料` | `retraction` | 同上（EN 版）|
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `Cache 自体は階層化できない` | `retraction` | Cache ボリュームが階層化の対象外であること。**Cache の配置先が階層化アグリゲートであることとは別の主張**で、この 2 つを分けて書いている根拠です |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `の行を、S3 Access Point の根拠に使わないこと。` | `retraction` | ONTAP S3 NAS バケット（duality）と S3 Access Points が別の機構であること。**同じ行に 2 つの機構を並べて書くときの歯止め**です |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `代表値として引くなら 8 ms です。` | `retraction` | S3 Access Points 経由の書き込みが Cache 側の NFS で見えるまでの実測の所在（`actimeo=0` の条件）。**値はこちらに転記せず、属性キャッシュの扱いが未確認であることの対照としてリンクしています** |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-security-style-inheritance.md` | `作成時に渡せず、作成後に変えられない` | `retraction` | Cache の属性が作成時に Origin から決まり、後から変えられないこと（セキュリティスタイルの例） |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/ja/s3ap-flexcache-snapmirror-considerations.md` | `キャッシュミス時の Origin 問い合わせが多段に` | `retraction` | ディレクトリ階層の深さがキャッシュミス時の往復を増やすこと。**引いているのは §1 だけです** |
| `docs/ja/domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/ja/s3ap-flexcache-snapmirror-considerations.md` | `同一 FlexGroup constituent にファイルが集中` | `retraction` | 1 つのディレクトリへの大量のファイルがコンスティチュエントの偏りになること。**作成時に配置が決まるという TR の記載と合わせて読む設計上の注意**です |
| `docs/en/domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/ja/s3ap-flexcache-snapmirror-considerations.md` | `同一 FlexGroup constituent にファイルが集中` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `つまりこの幅からバージョンの優劣は読めない。` | `retraction` | NFS の版がスループットを決めなかったという実測の所在。**値はこちらに転記していません** |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `この 1 点を根拠に本番構成を` | `retraction` | NFSv4.0 + `nconnect` が動いたことを本番構成の根拠にしないという留保。**下の行と 2 行で 1 組**です |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `v4.0 でも 16 本開き` | `retraction` | NFSv4.0 でも `nconnect` の接続が開いたという観測。**サポートの記載ではありません** |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `これは既定値での上限で、ファイルシステムの上限ではない` | `retraction` | rsize / wsize の 65536 が `tcp-max-xfer-size` の既定値によるもので、上限ではないこと。**TR-4067 の既定 64K の行と同じ方向の記述**で、これが消えると「既定値であって上限ではない」の対照が宙に浮きます |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/glossary/object-access-on-ontap.md` | `ONTAP 自身が S3 オブジェクトサーバとして専用バケットを提供する` | `retraction` | ONTAP S3 サーバと FSx for ONTAP S3 Access Points が別の機構であるという用語の整理。**TR-4814 の値を S3 Access Points に持ち込まない、という節の土台**です |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-object-size-limits-verification.md` | `はいずれも二進表記でした` | `retraction` | S3 Access Points のアップロード上限が二進表記（5 GiB / 50 GiB）であること |
| `docs/ja/reference/comparison/tiering-policies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `Cache 自体は階層化できない` | `retraction` | Cache ボリューム自体が階層化できないこと。**下の行と別の主張で、1 文に縮めない** |
| `docs/ja/reference/comparison/tiering-policies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `Cache 作成自体は 9.7 以降で可` | `retraction` | FabricPool 上の Origin に対して Cache を作れること（9.7 以降）。**上の行と別の主張**です |
| `docs/ja/reference/comparison/data-protection-methods.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/ja/s3ap-flexcache-snapmirror-considerations.md` | `稼働中の SnapMirror 宛先は、break もクローンもなしに S3 AP 経由で読める。` | `retraction` | 稼働中の SnapMirror 宛先が break もクローンもなしに S3 Access Points 経由で読めること。**「読むには break が要る」という古い前提を否定する主張**で、これが消えると宛先の読み取り提供を break なしで設計する根拠が失われます |
| `docs/ja/reference/comparison/data-protection-methods.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `3 回一致しないため上限値ではない` | `retraction` | ONTAP で作ったボリュームが AWS の API に現れるまでの時間に既知の上限が無いこと。**特定の秒数を設計に見込まない根拠**で、3 回の観測が一致しないという所見そのものを指します |
| `docs/ja/reference/comparison/data-protection-methods.md` | `VMware-Migration-EC2-ONTAP` | `docs/ja/dr-snapmirror-runbook.md` | `destination volume を break して RW 化` | `retraction` | break と昇格が DR フェイルオーバー（本番サービスの引き継ぎ）の手順であること。**この手順書を「読むのに break が要る」の根拠として引かないための位置づけ**です |
| `docs/ja/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/mav-configuration.md` | `破壊的な管理操作に対して複数の管理者の承認を要求する機能` | `retraction` | MAV が破壊的操作に複数管理者の承認を要求する機能であること。**`documented` の姉妹資料で `verified` ではなく**、`fsxadmin` で有効化できた実測記録が無いという本ノートの位置づけを支えます |
| `docs/ja/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 委任された管理者で実行できない操作の**存在**。**`fsxadmin` が ONTAP 全体の部分集合である**という本ノートの前提の所在で、一覧の中身ではなく存在を主張する文を指します |
| `docs/ja/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `シークレットの値と実際のパスワードが一致しなかった` | `retraction` | テンプレートが生成した `fsxadmin` パスワードが実効パスワードにならなかった実測。**言い換えず、本ノートはリンクで引きます** |
| `docs/en/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/mav-configuration.md` | `破壊的な管理操作に対して複数の管理者の承認を要求する機能` | `retraction` | 同上（EN 版）。MAV が破壊的操作に複数管理者の承認を要求する機能であること |
| `docs/en/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/fsxadmin-limitations.md` | `一部の操作は AWS サポートへの連絡が必要` | `retraction` | 同上（EN 版）。委任された管理者で実行できない操作の存在 |
| `docs/en/domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `シークレットの値と実際のパスワードが一致しなかった` | `retraction` | 同上（EN 版）。テンプレートが生成した `fsxadmin` パスワードが実効パスワードにならなかった実測 |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `llms.txt` | `**origin volume only**, writes always go through it` | `retraction` | エージェント向けの案内として、S3 Access Point を origin ボリュームにだけ付け、Cache 側は NFS / SMB だけで使う構成であること。**この前提が変われば、こちらの紹介文が古くなります** |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `観測したチャネル数は 4 であり` | `retraction` | プロトコル別測定の結果に SMB Multichannel の測定が含まれること。**値はこちらに転記せず、所在だけを案内します** |
| `docs/ja/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | ``26 の読み書きボリュームはすべて `encryption.enabled=false` を返し`` | `retraction` | 検証用のファイルシステムで ONTAP のボリューム暗号化が使われていなかった読み取りの結果 |
| `docs/en/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | ``26 の読み書きボリュームはすべて `encryption.enabled=false` を返し`` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `NetApp Volume Encryption key management on FSx for ONTAP` | `retraction` | NVE がボリュームごとと SVM ごとの鍵を持てること（`documented`）と、FSx for ONTAP で NVE を有効にすることは試していないこと（E-062） |
| `docs/en/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent/evidence-ledger.json` | `NetApp Volume Encryption key management on FSx for ONTAP` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 削除したファイルが Snapshot のある間 S3 Access Points から読めた実測。同意の撤回で全コピーを扱う根拠 |
| `docs/en/domains/security-governance/notes/neural-and-biometric-recordings.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/security-governance/notes/neural-and-biometric-recordings.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/ja/iot-greengrass-flexcache-integration.md` | `write-back モードではデータはまずエッジ側キャッシュの安定ストレージにコミットされる` | `retraction` | write-back で記録がまずエッジ側に置かれること |
| `docs/en/domains/security-governance/notes/neural-and-biometric-recordings.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/en/iot-greengrass-flexcache-integration.md` | `In write-back mode, data commits to stable storage at the edge cache first.` | `retraction` | 同上（EN 版） |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `docs/ja/support-matrix.md` | `Cache 側のアクセスも監査できる` | `retraction` | Origin と Cache の機能対応を 1 機能 1 行で比べる表に、FPolicy と監査の行があること |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/scope-ledger.md` | `FlexCache 配布にクラスタ / SVM ピアリング到達性と NAS 名前サービスが要る` | `retraction` | TR ごとのスコープ判定と、その構成への関連根拠の所在。Networking の行を probe にしています |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/tr-integration/delegation-ledger.md` | `クラスタ / SVM ピアリングの到達性要件と、FlexCache 配布に必要なネットワーク前提` | `retraction` | Networking TR の知見が S3-Burst 側に委ねられていること。**Spoke の委任の記録（`delegation-ledger.md`）がこの行を Hub 側へ移せば、こちらの案内が古くなります** |
| `llms.txt` | `S3-Burst-on-ONTAP-Files` | `docs/ja/deployment/onprem-terraform.md` | `クラスタピアと SVM ピアが先に必要です。` | `retraction` | FlexCache 配布の前提としてクラスタピアと SVM ピアが要ること。Spoke の委任の記録（`delegation-ledger.md`）の Networking 行が参照する節です |
| `llms.txt` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `llms.txt` | `This repository holds **implementations**.` | `retraction` | 実装を持つ側であり、仕様と上限はこちらへ委ねていること。**分担が変われば、こちらの紹介文が古くなります** |
| `llms.txt` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `llms.txt` | `matched against the user's SID / UID / GID **at query time**` | `retraction` | 文書ごとの権限メタデータを検索後に照合する構成であること |
| `llms.txt` | `FSx-for-ONTAP-Lakehouse-Integrations` | `llms.txt` | `which parts work, which do not, and what each claim rests on.` | `retraction` | 動く部分と動かない部分、その根拠を分けて持つリポジトリであること |
| `docs/ja/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/monitoring-design.md` | `収集経路の選択は行いません。` | `retraction` | 経路 1（CloudWatch）を選んだあとの実装インデックスであり、経路の選択はこちらに委ねていること。**分担が変われば、こちらの案内が古くなります** |
| `docs/ja/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/native-alternative-matrix.md` | `本リポジトリの AWS ネイティブ実装にマッピングしたもの` | `retraction` | System Manager の画面を CloudWatch メトリクスとテンプレートに対応づけた表であること |
| `docs/en/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/monitoring-design.md` | `It does not choose the collection route.` | `retraction` | 同上（EN 版）。経路 1 の実装インデックスであり、経路の選択はこちらに委ねていること |
| `docs/en/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/native-alternative-matrix.md` | `to its AWS-native equivalent implementation in this repository` | `retraction` | 同上（EN 版）。System Manager の画面と CloudWatch メトリクスとテンプレートの対応表であること |
| `docs/ja/reference/decision-trees/observability-route.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/monitoring-design.md` | `収集経路の選択は行いません。` | `retraction` | 経路 1 の出口から実装インデックスへ送ること。決定木は複製せず、こちらに 1 本だけ置く分担です |
| `llms.txt` | `FSx-for-ONTAP-Observability-integrations` | `llms.txt` | `this repository is where a chosen route is implemented.` | `retraction` | 選ばれた経路を実装する側であり、経路の選択はこちらに委ねていること。**分担が変われば、こちらの紹介文が古くなります** |
| `llms.txt` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/monitoring-design.md` | `It does not choose the collection route.` | `retraction` | CloudWatch を選んだあとの実装インデックスであること |
| `llms.txt` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/native-alternative-matrix.md` | `to its AWS-native equivalent implementation in this repository` | `retraction` | System Manager の各監視ビューを AWS ネイティブ実装に対応づけた表であること。llms.txt から入口で辿れること |
| `docs/ja/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/README.ja.md` | `作成、変更のない plan、タグの値の変更、すべてのタグの削除、削除（destroy）がすべて成功しました。` | `retraction` | 経路 1 の Terraform モジュールが実装済みで、公開した最小 IAM ポリシーだけを持つロールで作成から削除まで通ったこと。本文は版として v0.1.1 のタグと Release を示し、リンクは `main` で引いています |
| `docs/ja/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/examples/basic/iam-policy.json` | `alarm:fsxn-monitoring-*` | `retraction` | 最小 IAM ポリシーが、モジュールの名前で ARN を絞った形で公開されていること |
| `docs/ja/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/verification-results-cloudwatch-monitoring.md` | `確認項目を伴う検証の実行ではなく、1 つの環境でのサンプルです。` | `retraction` | ダッシュボードとアラーム一覧の画面が 1 環境のサンプルであること |
| `docs/en/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/README.md` | `Create, a plan with no changes, a tag value change, removal of all tags, and destroy all succeeded.` | `retraction` | 同上（EN 版）。Terraform モジュールが最小 IAM ポリシーで作成から削除まで通ったこと |
| `docs/en/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/examples/basic/iam-policy.json` | `alarm:fsxn-monitoring-*` | `retraction` | 同上（EN 版）。最小 IAM ポリシーが ARN を絞った形で公開されていること |
| `docs/en/domains/observability/README.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/verification-results-cloudwatch-monitoring.md` | `This is a sample from one environment, not a verification run with checks` | `retraction` | 同上（EN 版）。画面が 1 環境のサンプルであること |
| `docs/ja/reference/decision-trees/observability-route.md` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/README.ja.md` | `作成、変更のない plan、タグの値の変更、すべてのタグの削除、削除（destroy）がすべて成功しました。` | `retraction` | 経路 1 の出口から Terraform モジュールの日本語 README へ送ること |
| `llms.txt` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/README.md` | `Create, a plan with no changes, a tag value change, removal of all tags, and destroy all succeeded.` | `retraction` | 経路 1 の Terraform モジュールが実装済みで、最小 IAM ポリシーでの作成から削除までが確認されていること |
| `llms.txt` | `FSx-for-ONTAP-Observability-integrations` | `terraform/fsxn-monitoring-dashboard/README.ja.md` | `作成、変更のない plan、タグの値の変更、すべてのタグの削除、削除（destroy）がすべて成功しました。` | `retraction` | 同上の日本語 README。日本語の読者を 1 ホップで送るためのリンク |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-multipart-internet-origin.md` | `接続の層の失敗に見えます` | `retraction` | 5 GiB 超のパート拒否が S3 のエラーコードではなく接続エラーとして現れること。**エラーコードで分岐する処理が通信障害と誤認しうる根拠**で、拒否の数値ではなく現れ方を述べた文を指します |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `1 MiB で 131.2 MB/s、8 MiB で 129.5 MB/s で止まりました` | `retraction` | VPC origin の S3 Access Point が同じ 128 MBps 構成で書き込み時に指定値付近へ達したこと。**「S3 Access Point 経由だから指定値に届かない」とは読めない根拠**です |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/architecture.md` | `すべての HiL 環境がこうだという主張ではない。` | `retraction` | HiL テストの対応付けが worked example であり、条件を仮定したものであること。**HiL を例にした取り込み経路の比較の前提** |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-s3-vs-s3ap.md` | `テストベンチは構成を変えられない物理機器で、AWS 外にある。マウントヘルパーを入れられない` | `retraction` | HiL の試算で S3 Files を要件外とした理由。**バケットが正本のときに S3 Files で読む経路を自環境で確かめる根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/large-batch-processing-guide.md` | `DISTRIBUTED モードを使用する場合は、Step Functions の定義を以下のように変更します` | `reread` | 大量の処理で Distributed Map への移行を勧める記述が、処理の並列化のためにあること。**コピーの並列化は測っていないと書く根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `FSx-for-ONTAP-Observability-integrations` | `integrations/grafana/docs/en/cloudtrail-trigger-alternative.md` | `CloudTrail data events DO work with FSx for ONTAP S3 Access Points.` | `retraction` | Access Point 経由の操作が CloudTrail のデータイベントに記録されること。**コピーの記録の出方は測っていないと区別する根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-05-transfer-family-and-awscli-2-43-2.md` | `リネーム、一時名のアップロードからのリネーム、追記は` | `retraction` | SFTP で rename、一時名からの rename、追記が `Operation unsupported` で失敗したこと。**rename と append を Transfer Family 経由の制約として 1 回の実測で補う根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-05-transfer-family-and-awscli-2-43-2.md` | `ネットワーク起点が VPC のアクセスポイントは、Transfer Family のユーザーからは一覧もアップロードも` | `retraction` | VPC 起点の Access Point が、Transfer Family のユーザーに拒否されたこと。**インターネット起点を使う理由の実測の裏づけ** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `VPC の外のサービスを使うアクセスポイントには、この拒否を付けられません。` | `retraction` | インターネット起点のアクセスポイントに `aws:SourceVpc` の拒否を付けると、Transfer Family の SFTP からの 1 MiB と 5.5 GiB のアップロードがどちらも `Permission denied` になったこと。**VPC の外のサービスにこの拒否を付けられないという主張の所在** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `5 GiB を超えるアップロードを、5.5 GiB で 1 回確かめました。` | `retraction` | インターネット起点のアクセスポイントに対応づけた Transfer Family の SFTP で、5.5 GiB の `put` が 1 回成功したこと。**「5 GiB 以上のアップロード」を未測定の項目から外した根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-21-cross-cloud-copy-and-incomplete-upload-cleanup.md` | `指定した時間より前に始まったアップロードを一覧し、` | `retraction` | 完了していないマルチパートアップロードを `ListMultipartUploads` と `AbortMultipartUpload` だけで中止するスクリプトの記述。**Lifecycle の `AbortIncompleteMultipartUpload` が使えない代わりの片付けの所在。** 中止のあとに領域が戻る時期は含みません |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-24-client-tools-stage3.md` | `A header you provided implies functionality that is not implemented` | `retraction` | `aws s3 cp --no-overwrite` が `If-None-Match` を送り、Access Point で `NotImplemented` になったこと。**「キーが無いときだけ書く」に別の仕組みが要る根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-30-client-tools-followup.md` | `Dst hash empty - aborting Src hash check` | `retraction` | `rclone check` がハッシュを読めないまま `0 differences found` を返したこと。**`0 differences` を中身が等しい証拠にしない根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-30-client-tools-followup.md` | `アグリゲートの使用量は 8.5 分間では下がりませんでした` | `retraction` | 完了していないパートが、ファイルシステムの使用量に現れ、ボリュームの使用量に現れないこと。**中止後に領域が戻る時間は測っていない、という範囲の根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-30-client-tools-followup.md` | `は 768 回成功していた` | `retraction` | `CompleteMultipartUpload` が空き容量の不足のときに `ServiceUnavailable` と `InsufficientCapacity` で失敗した 1 回の観測。**原因を空き容量とするのは対照のない見方である根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-30-client-tools-followup.md` | `copy source is larger than the maximum allowable size` | `retraction` | s5cmd が 6 GiB を 1 回の `CopyObject` で送り、コピー元の上限で失敗したこと。**ツールごとのサーバー側コピーの指定の根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-27-client-tools-additional.md` | `InvalidArgument: FSX_ONTAP is not allowed` | `retraction` | rclone が既定で Access Point からバケットへコピーすると失敗すること。**ツールごとのサーバー側コピーの指定の根拠** |
| `docs/ja/domains/data-utilization/notes/access-point-to-bucket-copy-denied.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2027-01-01-ap-to-bucket-copy-recheck.md` | `2026-12-21 に Playbook が記録した 403 は、2027-01-01 の時点でも同じ向きで再現しました。` | `retraction` | 2027-01-01 に、別リポジトリの 1 環境で、Access Point をコピー元にした `CopyObject` と `UploadPartCopy` が再び `AccessDenied` になったこと。**12-21 の観測が 1 日限りでない根拠**で、原因と復旧時期は含みません |
| `docs/ja/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `スティッキービットがあると、ファイルの所有者でない` | `retraction` | `pcuser` のアクセスポイントで、スティッキービットのあるディレクトリの `root` 所有のファイルの上書きが `AccessDenied` になったこと。**上書きがファイルの置き換えであること（inode が変わる）と、スティッキービットの規則と合うことの所在。** ONTAP の実装は読まれていません |
| `docs/ja/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-21-cross-cloud-copy-and-incomplete-upload-cleanup.md` | `データは Cloud Storage からクライアントを通ってアクセスポイントへ送られ、S3 のバケットは経由していません。` | `retraction` | Google Cloud Storage の公開バケットの 7 ファイルを、rclone で S3 のバケットを経由せずにアクセスポイントへコピーできたこと。**rclone のバックエンドがある移行元の例として引く根拠。** 件数の多い移行、大きなファイル、認証の要る移行元は測られていません |
| `docs/ja/domains/client-access/README.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `バケットのマウント（対照）とアクセスポイントのマウントで、20 項目` | `retraction` | Mountpoint for Amazon S3 1.25.0 で、バケットとアクセスポイントのマウントの 20 項目の成否が一致したこと。**端末の表の補足で、既定のフラグと `--allow-overwrite --allow-delete` を付けたときの違いを書く根拠** |
| `docs/ja/domains/client-access/README.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-24-client-tools-stage3.md` | `を付けて送り、` | `retraction` | rclone が既定のストレージクラスを送ってコピーに失敗すること。**rclone をアクセスポイントに対して動かした記録の所在**で、端末の表の補足が rclone の確認先として指します |
| `docs/en/domains/security-governance/notes/access-point-authorization-layers.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `スティッキービットがあると、ファイルの所有者でない` | `retraction` | 同上（EN 版）。スティッキービットのあるディレクトリで、所有者でない `pcuser` のアクセスポイントによる `root` 所有のファイルの上書きが `AccessDenied` になったこと |
| `docs/en/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-21-cross-cloud-copy-and-incomplete-upload-cleanup.md` | `データは Cloud Storage からクライアントを通ってアクセスポイントへ送られ、S3 のバケットは経由していません。` | `retraction` | 同上（EN 版）。Google Cloud Storage の公開バケットの 7 ファイルを、rclone で S3 のバケットを経由せずにアクセスポイントへコピーできたこと |
| `docs/en/domains/client-access/README.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-12-06-unmeasured-items-recheck.md` | `バケットのマウント（対照）とアクセスポイントのマウントで、20 項目` | `retraction` | 同上（EN 版）。Mountpoint for Amazon S3 1.25.0 で、バケットとアクセスポイントのマウントの 20 項目の成否が一致したこと |
| `docs/en/domains/client-access/README.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-24-client-tools-stage3.md` | `を付けて送り、` | `retraction` | 同上（EN 版）。rclone をアクセスポイントに対して動かした記録の所在 |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `benchmarks/records/2026-11-24-client-tools-stage3.md` | `を付けて送り、` | `retraction` | rclone が既定のストレージクラスを送ってコピーに失敗すること。**ツールごとのサーバー側コピーの指定の根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-object-size-limits-verification.md` | `はいずれも二進表記でした` | `retraction` | ボリューム側の 50 GiB の上限が二進単位で、全体の判定が `CompleteMultipartUpload` で起きること。**コピーの大きさの上限の表の根拠** |
| `docs/ja/domains/data-utilization/notes/s3-access-points-server-side-copy-use-cases.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `docs/server-side-copy.md` | `でコピーするなら、5 GiB 以下に収まるかを先に確かめます。` | `reread` | コピー元が 5 GiB を超えると、`aws s3api copy-object` と `s5cmd cp` は単一の `CopyObject` で失敗し、`aws s3 cp` と `rclone copyto` は成功したこと（6 GiB、両方向、各 1 回）。**ツールによって 5 GiB 超の結果が分かれる根拠** |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-multipart-internet-origin.md` | `接続の層の失敗に見えます` | `retraction` | NFS 直と S3 Access Point 経由の書き込み差の記録元。**probe は 5 GiB 超パートの拒否が接続エラーとして現れるという主張を指します** |
| `docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `1 MiB で 131.2 MB/s、8 MiB で 129.5 MB/s で止まりました` | `retraction` | VPC origin の書き込みが指定値付近へ達したこと。**今回の差を NetworkOrigin に帰せない、という留保を支える別条件の記録**です |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-multipart-internet-origin.md` | `接続の層の失敗に見えます` | `retraction` | 同上（EN 版）。5 GiB 超パートの拒否が接続エラーとして現れること |
| `docs/en/domains/performance/notes/a-single-connection-measures-the-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `1 MiB で 131.2 MB/s、8 MiB で 129.5 MB/s で止まりました` | `retraction` | 同上（EN 版）。VPC origin の書き込みが指定値付近へ達したこと |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/cyber-resilience-framework-mapping.md` | `保護するのは復旧点とファイルの可用性・完全性。認可された読み取りによる持ち出しは止めない` | `retraction` | 機能マップが Protect の持ち場として引く、機能別の単一マッピング。**復旧点の保護が可用性・完全性であって機密性ではないという主張を指します。** 機能別の詳細はそちらが持ち、こちらは機能と Spoke の対応だけを置きます |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/cyber-resilience-capability-map.md` | `NIST CSF 2.0 の 6 機能それぞれについて、本リポジトリは FSx for ONTAP ワークロードに対して何を提供しているのか` | `retraction` | 6 機能すべての実装レベルの詳細を持つ既存の機能マップ。**この文書が CSF 2.0 の 6 機能を骨格に据えているという位置づけの文を指します。** こちらは指すだけで内容は写しません |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/cyber-resilience-framework-mapping.md` | `Protects the availability and integrity of files and recovery points; does not stop exfiltration through authorised reads` | `retraction` | 同上（EN 版）。機能マップが Protect の持ち場として引く、機能別の単一マッピング。復旧点の保護が可用性・完全性であって機密性ではないという主張を指します |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/en/cyber-resilience-capability-map.md` | `for each of the six NIST CSF 2.0 functions, what does this repository provide for FSx for ONTAP workloads` | `retraction` | 同上（EN 版）。6 機能すべての実装レベルの詳細を持つ既存の機能マップ。CSF 2.0 の 6 機能を骨格に据えているという位置づけの文を指します |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/cyber-resilience-programme.md` | `ソフトウェアサプライチェーンの可視化と対応、RTO/RPO と SLA/SLO/SLI、フォレンジックの 3 本の柱を 1 か所にまとめ` | `retraction` | 機能マップが 3 本の柱の全体方針の所在として引く、プログラム文書（JA）。**この文書が 3 本の柱を 1 か所にまとめるという位置づけの文を指します。** 柱ごとの内容と状態はそちらが持ち、こちらは所在だけを置きます |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/cyber-resilience-programme.md` | `This document puts three pillars in one place: software supply chain visibility and response, RTO/RPO with SLA/SLO/SLI, and forensics.` | `retraction` | 同上の英語版。日本語のページから英語版へ送るリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/cyber-resilience-programme.md` | `This document puts three pillars in one place: software supply chain visibility and response, RTO/RPO with SLA/SLO/SLI, and forensics.` | `retraction` | 同上（EN 版）。機能マップが 3 本の柱の全体方針の所在として引く、プログラム文書。3 本の柱を 1 か所にまとめるという位置づけの文を指します |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/cyber-resilience-programme.md` | `ソフトウェアサプライチェーンの可視化と対応、RTO/RPO と SLA/SLO/SLI、フォレンジックの 3 本の柱を 1 か所にまとめ` | `retraction` | 同上の日本語版。英語のページから日本語版へ送るリンク |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/supply-chain-use-cases.md` | `11 のユースケース（A1 から D1）に分けてまとめる` | `retraction` | 機能マップがサプライチェーン管理のユースケースと選択肢の所在として引く、ユースケース文書（JA）。**この文書が 11 のユースケースに分けてまとめるという位置づけの文を指します。** ユースケースの表と選択肢はそちらが持ち、こちらは所在だけを置きます |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/supply-chain-use-cases.md` | `It is organized as 11 use cases (A1 to D1).` | `retraction` | 同上の英語版。日本語のページから英語版へ送るリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/supply-chain-use-cases.md` | `It is organized as 11 use cases (A1 to D1).` | `retraction` | 同上（EN 版）。機能マップがサプライチェーン管理のユースケースと選択肢の所在として引く、ユースケース文書。11 のユースケースに分けてまとめるという位置づけの文を指します |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/supply-chain-use-cases.md` | `11 のユースケース（A1 から D1）に分けてまとめる` | `retraction` | 同上（EN 版から日本語版へ送るリンク） |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/cyber-resilience-programme.md` | `に置く構成は、そのための 1 つのパターンである` | `retraction` | 機能マップが、FSx for ONTAP を全体システムの実装パターンに置く理由の所在として引く、プログラム文書の節（JA）。**データの置き場を 1 つのパターンと位置づける文を指します。** 根拠とトレードオフはそちらが持ちます |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/cyber-resilience-programme.md` | `is one pattern for that.` | `retraction` | 同上の英語版。日本語のページから英語版へ送るリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/cyber-resilience-programme.md` | `is one pattern for that.` | `retraction` | 同上（EN 版）。データの置き場を 1 つのパターンと位置づける文を指します |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/cyber-resilience-programme.md` | `に置く構成は、そのための 1 つのパターンである` | `retraction` | 同上（EN 版から日本語版へ送るリンク） |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-objectives-guide.md` | `RTO は、起点と終点を決めないと値にならない。` | `retraction` | 機能マップが、復旧時間と復旧点の目標のガイドの所在として引く文書（JA）。**定義と測定値はそちらが持ちます**。 |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-objectives-guide.md` | `An RTO is not a value until its start and end are fixed.` | `retraction` | 機能マップが、復旧時間と復旧点の目標のガイドの所在として引く文書（EN）。**定義と測定値はそちらが持ちます**。言語をまたぐリンク |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `本番の見積りでも、他の構成の値でもない。` | `retraction` | 機能マップが、復旧の測定結果の所在として引く文書（JA）。**定義と測定値はそちらが持ちます**。 |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-measurement-results.md` | `it is not a production estimate and not a value for other configurations.` | `retraction` | 機能マップが、復旧の測定結果の所在として引く文書（EN）。**定義と測定値はそちらが持ちます**。言語をまたぐリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-objectives-guide.md` | `RTO は、起点と終点を決めないと値にならない。` | `retraction` | 機能マップが、復旧時間と復旧点の目標のガイドの所在として引く文書（JA）。**定義と測定値はそちらが持ちます**。言語をまたぐリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-objectives-guide.md` | `An RTO is not a value until its start and end are fixed.` | `retraction` | 機能マップが、復旧時間と復旧点の目標のガイドの所在として引く文書（EN）。**定義と測定値はそちらが持ちます**。 |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `本番の見積りでも、他の構成の値でもない。` | `retraction` | 機能マップが、復旧の測定結果の所在として引く文書（JA）。**定義と測定値はそちらが持ちます**。言語をまたぐリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-measurement-results.md` | `it is not a production estimate and not a value for other configurations.` | `retraction` | 機能マップが、復旧の測定結果の所在として引く文書（EN）。**定義と測定値はそちらが持ちます**。 |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/forensics-evidence-guide.md` | `揮発する証跡を先に押さえる順にする。` | `retraction` | 機能マップが、フォレンジックの証跡と証拠保全のガイドの所在として引く文書（JA）。**手順と測定値はそちらが持ちます**。probe は、手順の節の冒頭にある、証跡の保全の順序を述べた文 |
| `docs/ja/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/forensics-measurement-results.md` | `証拠保全の通しの所要時間、改ざんの検出、クローンのある Snapshot の削除の拒否` | `retraction` | 機能マップが、フォレンジックの測定結果の所在として引く文書（JA）。**手順と測定値はそちらが持ちます**。probe は、FM5 が何を測ったかを述べた概要の文 |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/forensics-evidence-guide.md` | `揮発する証跡を先に押さえる順にする。` | `retraction` | 同上（EN 版）。機能マップが、フォレンジックの証跡と証拠保全のガイドの所在として引く文書。言語をまたぐリンク |
| `docs/en/reference/cyber-resilience-capability-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/forensics-measurement-results.md` | `証拠保全の通しの所要時間、改ざんの検出、クローンのある Snapshot の削除の拒否` | `retraction` | 同上（EN 版）。機能マップが、フォレンジックの測定結果の所在として引く文書。言語をまたぐリンク |
| `docs/ja/domains/data-protection/notes/backup-copies-across-regions-and-accounts.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-measurement-results.md` | `本番の見積りでも、他の構成の値でもない。` | `retraction` | バックアップコピーの測定が、cyber リポジトリの復旧の測定結果の先行記録に挙げられていることの導線。値は写しません |
| `docs/ja/reference/comparison/data-protection-methods.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-objectives-guide.md` | `RTO は、起点と終点を決めないと値にならない。` | `retraction` | 方式比較から、復旧の層ごとの特徴と実測の所在への導線。列は写しません |
| `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ja/recovery-objectives-guide.md` | `RTO は、起点と終点を決めないと値にならない。` | `retraction` | Multi-AZ のフェイルオーバーの測定が、復旧目標のガイドに挙げられていることの導線 |
| `docs/en/domains/block-storage/notes/paths-are-the-failover-mechanism.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/en/recovery-objectives-guide.md` | `An RTO is not a value until its start and end are fixed.` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `EC2 の 1 フローあたり全二重 5 Gbps` | `retraction` | 所在マップの NFS / SMB / iSCSI / NVMe/TCP / EFS 対照の行が指す結果文書。**値は書かず所在だけを索引します** |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `この 2 つのスループットは 1 つの列に並べてはいけません` | `retraction` | 所在マップの NFS / S3 API 経路の IOPS・並列度の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-multipart-internet-origin.md` | `接続の層の失敗に見えます` | `retraction` | 所在マップの S3 Access Points 書き込みの行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/cross-protocol-directions.md` | `4 方向の反映速度を同一条件で比較し` | `retraction` | 所在マップのマルチプロトコル（反映時間）の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-nfs-visibility.md` | `この記録は FlexCache の検証ではありません` | `retraction` | 所在マップのマルチプロトコル（同一ボリュームの相互可視性）の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `差の 6 ms がすべて起動コストである、とまでは言えません` | `retraction` | 所在マップの FlexCache の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `27 分でバースト枠が尽き、2.0 倍の段差がつく` | `retraction` | 所在マップの指定値・バースト・ベースラインの行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `warm と cold の差は存在しませんでした` | `retraction` | 所在マップの Amazon S3 Files 対照の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-throughput-measured.md` | `プロセスが 1 コアを使い切っている` | `retraction` | 所在マップの Amazon S3 Files 対照（ファイルシステム性能）の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-throughput-measured.md` | `S-3 の clean な warm/cold 比較は未完了とする。` | `retraction` | 所在マップの Amazon S3 Files 対照（ファイルシステム性能）の行が、S-3 で clean な比較が取れなかったとする記述の出どころ |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-benchmark-results.md` | `各 S3 API 操作のレイテンシとスループットを実測した結果です` | `retraction` | 所在マップの S3 Access Points 読み取りレイテンシの行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/s3ap-throughput-benchmark.md` | `サイジングの参考値であり、サービス上限ではありません` | `retraction` | 所在マップの S3 Access Points 読み取りレイテンシ（プール集計・階層）と FabricPool / 階層化の行が指す結果文書 |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `verification-pack/s3ap-list-latency/evidence/2026-09-14-scale/benchmark-result.yaml` | `BENCH-S3AP-LIST-002` | `retraction` | 所在マップの ListObjectsV2 の行が指す結果証跡 |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `benchmarks/README.md` | `Max events/second before DLQ overflow` | `retraction` | 所在マップのアプリ層ベンチマーク（サイバーレジリエンス）の行が指す計測器。**結果ファイルが origin/main に無いのは、マップ側の観察（2026-10-13）であって、この文書の記述ではありません** |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `benchmarks/results/baseline-estimates.md` | `デモ環境実測（2 ドキュメント、ap-northeast-1）` | `retraction` | 所在マップのアプリ層ベンチマーク（RAG）の行が指す理論的推定値。**実測ではなく `[hypothesis]` と明記されています** |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docs/fsxn-sizing-and-performance.md` | `Permission-aware RAG システムにおける FSx for ONTAP の性能・容量設計指針を提供します` | `retraction` | 所在マップのアプリ層ベンチマーク（RAG）の行が指す設計ガイド（ドラフト） |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/README.md` | `どちらもファイル名からは区別できないので、下の表の「段階」で見てください` | `retraction` | 所在マップの「Spoke 側の段階表記」列が、S3-Burst-on-ONTAP-Files の各文書の語を取っている出どころ。**段階の語は各文書の本文ではなくこの索引の「段階」列にあります** |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `実環境で再現した。環境（ONTAP バージョン、リージョン、構成）を併記する` | `retraction` | 所在マップが「検証済み」を「実環境で再現した」と読む定義の出どころ。段階の定義表がある文書 |
| `docs/ja/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/performance-expectations.md` | `記録の側が正で、ここは索引` | `retraction` | 所在マップの入口ページの行が指す、測らずに読む期待値の要約。**自分を索引と位置づけ、記録の側が正だとする文を指します**。こちらは指すだけで値は写しません |
| `docs/ja/reference/performance-evidence-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `性能の主張ではない` | `retraction` | 所在マップのデュアルプロトコルの挙動の行が指す記録。NFS と SMB から同一 NTFS ボリュームへ入る 2 台の協調の観測で、**書き込みから読めるまでの秒数が性能の主張ではないとする注記を指します**。スループット・IOPS の結果ではありません |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `EC2 の 1 フローあたり全二重 5 Gbps` | `retraction` | 同上（EN 版）。NFS / SMB / iSCSI / NVMe/TCP / EFS 対照の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `この 2 つのスループットは 1 つの列に並べてはいけません` | `retraction` | 同上（EN 版）。NFS / S3 API 経路の IOPS・並列度の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-multipart-internet-origin.md` | `接続の層の失敗に見えます` | `retraction` | 同上（EN 版）。S3 Access Points 書き込みの行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/cross-protocol-directions.md` | `4 方向の反映速度を同一条件で比較し` | `retraction` | 同上（EN 版）。マルチプロトコル（反映時間）の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3ap-nfs-visibility.md` | `この記録は FlexCache の検証ではありません` | `retraction` | 同上（EN 版）。マルチプロトコル（同一ボリュームの相互可視性）の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-s3ap-visibility.md` | `差の 6 ms がすべて起動コストである、とまでは言えません` | `retraction` | 同上（EN 版）。FlexCache の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-capacity-burst-and-baseline.md` | `27 分でバースト枠が尽き、2.0 倍の段差がつく` | `retraction` | 同上（EN 版）。指定値・バースト・ベースラインの行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-vs-flexcache.md` | `warm と cold の差は存在しませんでした` | `retraction` | 同上（EN 版）。Amazon S3 Files 対照の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/s3files-throughput-measured.md` | `プロセスが 1 コアを使い切っている` | `retraction` | 同上（EN 版）。Amazon S3 Files 対照（ファイルシステム性能）の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/s3ap-benchmark-results.md` | `各 S3 API 操作のレイテンシとスループットを実測した結果です` | `retraction` | 同上（EN 版）。S3 Access Points 読み取りレイテンシの行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/s3ap-throughput-benchmark.md` | `サイジングの参考値であり、サービス上限ではありません` | `retraction` | 同上（EN 版）。S3 Access Points 読み取りレイテンシ（プール集計・階層）と FabricPool / 階層化の行が指す結果文書 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `verification-pack/s3ap-list-latency/evidence/2026-09-14-scale/benchmark-result.yaml` | `BENCH-S3AP-LIST-002` | `retraction` | 同上（EN 版）。ListObjectsV2 の行が指す結果証跡 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `benchmarks/README.md` | `Max events/second before DLQ overflow` | `retraction` | 同上（EN 版）。アプリ層ベンチマーク（サイバーレジリエンス）の行が指す計測器 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `benchmarks/results/baseline-estimates.md` | `デモ環境実測（2 ドキュメント、ap-northeast-1）` | `retraction` | 同上（EN 版）。アプリ層ベンチマーク（RAG）の行が指す理論的推定値 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docs/fsxn-sizing-and-performance.md` | `Permission-aware RAG システムにおける FSx for ONTAP の性能・容量設計指針を提供します` | `retraction` | 同上（EN 版）。アプリ層ベンチマーク（RAG）の行が指す設計ガイド（ドラフト） |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/README.md` | `どちらもファイル名からは区別できないので、下の表の「段階」で見てください` | `retraction` | 同上（EN 版）。「Spoke-side stage wording」列が S3-Burst-on-ONTAP-Files の各文書の語を取っている出どころ |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `実環境で再現した。環境（ONTAP バージョン、リージョン、構成）を併記する` | `retraction` | 同上（EN 版）。「検証済み」を reproduced in a real environment と読む定義の出どころ |
| `docs/en/reference/performance-evidence-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/performance-expectations.md` | `記録の側が正で、ここは索引` | `retraction` | 同上（EN 版）。入口ページの行が指す、測らずに読む期待値の要約 |
| `docs/en/reference/performance-evidence-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `性能の主張ではない` | `retraction` | 同上（EN 版）。デュアルプロトコルの挙動の行が指す記録 |
| `docs/ja/ai-agents/ai-modernization-flow/README.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-2-aimf-modern-dotnet.md` | `機能欠落の確認は REFUTED、スコープの確認は UPHELD` | `retraction` | AIMF を 1 セッションで回し、独立検証が機能欠落を REFUTED、スコープを UPHELD と判定した記録。**Hub は引用するだけで測定を持たず、この判定が撤回されれば位置づけページの「実地で回した結果」を読み直します** |
| `docs/ja/ai-agents/ai-modernization-flow/README.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/reproduce.md` | `請求書は観測していない` | `retraction` | 観測費用が `Estimated: true` で請求書ではないという費用の但し書きの所在。**Hub はこの約 21.18 USD を請求額として引用しない根拠がこの文で、消えたら費用の注記を読み直します** |
| `docs/ja/ai-agents/ai-modernization-flow/aux-pack/analysis-appendix-fragment.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `同じ ntfs ボリュームでも、SMB（Windows と cifs）は大文字小文字を区別せず、NFS は区別する。` | `retraction` | 補助パックの `MP-FSXN-1`（SMB / NFS 側）が引く大文字小文字の主張。**SMB は区別せず・NFS は区別するという所見そのものの文**で、既存の `性能の主張ではない`（可視性の所見に付く caveat）とは別の所見を指します。撤回されれば `MP-FSXN-1` の根拠が失われます |
| `docs/ja/ai-agents/ai-modernization-flow/aux-pack/analysis-appendix-fragment.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-3-s3-access-points.md` | `S3 Access Points 経由ではキーの大文字小文字を区別する` | `retraction` | 補助パックの `MP-FSXN-1`（S3 Access Points 側）が引く大文字小文字の主張。stage-3 の `case-sensitivity` 行の所見で、撤回されれば `MP-FSXN-1` の S3 Access Points 側の根拠が失われます |
| `docs/ja/ai-agents/ai-modernization-flow/aux-pack/analysis-appendix-fragment.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `逆向き（Windows が書き、Linux が読む）は SMB でも NFS でも` | `retraction` | 補助パックの `MP-FSXN-4` が引く反映の方向非対称の主張。**既存の `性能の主張ではない` は同じ可視性の所見に付いた別の一文です**（秒数が性能の主張でないという caveat）。こちらは方向非対称そのものを述べる文で、撤回されれば `MP-FSXN-4` の根拠が失われます |
| `docs/ja/ai-agents/ai-modernization-flow/aux-pack/analysis-appendix-fragment.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `どちらの組も、プロトコルをまたいで排他が効いた。` | `retraction` | 補助パックの `MP-FSXN-5` が引くクロスプロトコルの排他ロックの主張。**既存の `性能の主張ではない` は可視性の所見に付く caveat で、ロックの所見とは別の所見**です。撤回されれば `MP-FSXN-5` の根拠が失われます |
| `docs/ja/domains/multiprotocol-identity/notes/cross-protocol-access-to-one-ntfs-volume.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `NFS の open も拒否した` | `retraction` | SMB と NFS の同時アクセスの観測（ロック・名前・読めるまでの時間）の出典。**Windows の `FileShare.None` が NFS の open を拒否した所見の文**を指します。各組 1 回の計測で、撤回されればこのノートの結論を読み直します |
| `docs/en/domains/multiprotocol-identity/notes/cross-protocol-access-to-one-ntfs-volume.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `NFS の open も拒否した` | `retraction` | SMB と NFS の同時アクセスの観測（ロック・名前・読めるまでの時間）の出典。**Windows の `FileShare.None` が NFS の open を拒否した所見の文**を指します。各組 1 回の計測で、撤回されればこのノートの結論を読み直します（EN 版） |
| `docs/ja/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `子ファイルへ継承された ACE がフォルダ限定になり` | `retraction` | 未確定の項目の 6 が引く、`apply_to` を指定しない場合の失敗の形。出典側でも `hypothesis`。**出典側が実測として区分し直したか、記述を外したら読み直します** |
| `docs/en/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `子ファイルへ継承された ACE がフォルダ限定になり` | `retraction` | 未確定の項目の 6 が引く、`apply_to` を指定しない場合の失敗の形。出典側でも `hypothesis`。**出典側が実測として区分し直したか、記述を外したら読み直します**（EN 版） |
| `docs/ja/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `走査チェックを省略するユーザー権利（Bypass traverse checking）が効き` | `retraction` | 走査の権利を持たないユーザーの SMB と NFS の差の理由（`hypothesis`）。**出典側が理由を検証したか、推測を外したら読み直します** |
| `docs/en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-1-multiprotocol.md` | `走査チェックを省略するユーザー権利（Bypass traverse checking）が効き` | `retraction` | 走査の権利を持たないユーザーの SMB と NFS の差の理由（`hypothesis`）。**出典側が理由を検証したか、推測を外したら読み直します**（EN 版） |
| `docs/ja/reference/limits/README.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/environment.md` | `NetApp Release 9.19.1P2` | `retraction` | ONTAP バージョンの取得経路の表に足した 2026-10-07 の行（版を指定せずに作った第 1 世代 `SINGLE_AZ_1` の 1 回の観測）の所在 |
| `docs/ja/reference/limits/README.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `UUID を要求` | `retraction` | 管理エンドポイントへの到達方法に足した、REST のパスが UUID を要求するという `hypothesis` の所在。出典でも未測定 |
| `docs/ja/reference/comparison/ontap-configuration-routes.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `UUID を要求` | `retraction` | 同じ `hypothesis` を、経路の比較の側から指す |
| `docs/ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `SVM ルートボリュームも` | `retraction` | SnapLock でないボリュームの `snaplock.type` が `non_snaplock` を返すという、ロックがないことを確かめる値の観測 |
| `docs/agent/domain-knowledge.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/en/environment.md` | `at the domain root` | `retraction` | AWS Managed Microsoft AD の委任管理者がドメインルートの `CN=Users` に書けず、委任ツリーには書けた観測と、Windows ホストから TCP 9389 に到達しなかった観測の所在 |
| `docs/agent/domain-knowledge.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/en/stage-0-smb-ntfs.md` | `fields=discovered_servers` | `retraction` | AD 参加済み SVM のドメインコントローラー発見を確かめる REST の経路の所在 |
| `docs/ja/playbooks/04-build/notes/what-iac-cannot-reach.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/stage-0-smb-ntfs.md` | `fields=discovered_servers` | `retraction` | ライフサイクル状態の確認を補う、ドメインコントローラー発見の確認の所在 |
| `docs/en/playbooks/04-build/notes/what-iac-cannot-reach.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/en/stage-0-smb-ntfs.md` | `fields=discovered_servers` | `retraction` | 同上（EN 版） |
| `docs/ja/playbooks/04-build/checklists/pre-production-review.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/environment.md` | `TCP 9389` | `retraction` | Windows ホストから 9389 に到達しなかった観測の所在。チェックリストの 9389（SVM 側の経路）とは別の経路で、必要ポートの一覧を変える根拠ではない |
| `docs/ja/domains/data-utilization/notes/where-genomics-pipeline-data-lives.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/evidence-ledger.json` | `AWS HealthOmics run inputs and outputs must be Amazon S3 URIs` | `retraction` | HealthOmics の run の入力と出力が Amazon S3 の URI で、FSx for ONTAP の S3 Access Points を指定できる記載が AWS の文書にないこと（E-009、`documented`）。**標準の S3 アクセスポイントが同じ扱いかは、そちらでも試されていません** |
| `docs/ja/domains/data-utilization/notes/where-genomics-pipeline-data-lives.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/agent/evidence-ledger.json` | `AWS HealthOmics provides no documented mechanism to mount` | `retraction` | 利用者側のファイルシステムを run のタスクにマウントする手段の記載が見つからないこと（E-014）。**マウントできないとは断定していない点が、こちらの書き方の前提です** |
| `docs/ja/domains/data-utilization/notes/where-genomics-pipeline-data-lives.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/aws-feature-requests/lambda-healthomics-s3ap-gaps.md` | `「マウントできない」とは書きません。` | `retraction` | 上の E-014 と同じ主張を、機能要望の側の「断定していないこと」の節から。**この文が消えると、こちらの「言い切れません」が根拠を失います** |
| `docs/ja/domains/data-utilization/notes/where-genomics-pipeline-data-lives.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/aws-feature-requests/lambda-healthomics-s3ap-gaps.md` | `未実装、新パターン候補としてバックログ化` | `retraction` | S3 Access Points から標準の S3 バケットへ複製して `StartRun` を呼び、出力を書き戻す設計案が、記載時点で未実装であること。**実装されると、こちらの「記載時点では未実装」が古くなります** |
| `docs/ja/reference/fsx-ontap-fit-conditions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `観測したチャネル数は 4 であり` | `retraction` | SMB Multichannel で観測したチャネル数が 4 だったこと。**サーバー側の `max_connections_per_session` が既定の 32 のままの観測**で、設定を上げても 4 で止まったという意味ではありません |
| `docs/ja/reference/fsx-ontap-fit-conditions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `4 の出どころが分かった` | `retraction` | チャネル数 4 の出どころがクライアント側の設定値だと記載されたこと（未測定の表、2026-09-20）。**probe は「分かった」という主張の文を指します。** 撤回されれば、こちらの出どころの記述が根拠を失います |
| `docs/ja/reference/fsx-ontap-fit-conditions.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `NIC を増やすかこの値を上げる試験は未実施` | `retraction` | チャネル数を 4 より増やす試験が未実施であること。**未実施という不在の主張**なので `retraction` に置きます。試験が行われて行が書き換わると発火し、こちらの「未測定」が古くなります |
| `docs/ja/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/saas-to-fsx-ontap-migration.md` | `の可否は確認できていません。REST API と OAuth 2.0 の存在は確認済みです` | `retraction` | Citrix ShareFile のテナント全体の代理実行が、一次情報でも確認できていないこと。**こちらの「確認していないこと」の節が、一次情報の未確認をそのまま引く**と書いている箇所です。確認が取れて文が書き換わると発火し、この箇条書きが古くなります |
| `docs/en/playbooks/03-migrate/notes/saas-source-migration-scoping.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/en/saas-to-fsx-ontap-migration.md` | `could not be confirmed. The existence of the REST API and OAuth 2.0 was confirmed` | `retraction` | Citrix ShareFile のテナント全体の代理実行が、一次情報でも確認できていないこと（EN 版）。確認が取れて文が書き換わると発火し、この箇条書きが古くなります |
| `docs/ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `HA VPN 経由のクラスタ / SVM ピアリング確立・Google Cloud NetApp Volumes 側 Cache ボリューム作成・GCE からの NFS 読み取りまでを他プロジェクトで一度観測した` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする向きに、他プロジェクトで一度観測した第三者の記事があると、S3-Burst の確認状況表が記録していること。**この probe は、観測の記録の存在を指します。** S3-Burst 自身の測定は別の記録（`docs/ja/verification/flexcache-gcnv-data-path.md`）にあり、次の行で別に登録しています。確認状況表からこの文が消えるか書き換わると発火し、こちらの「他クラウドの ONTAP サービスとの FlexCache の記載」の節の、第三者の記事の項目を読み直します |
| `docs/ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `約 1 秒に広がる分は、Cache での見え方の遅れではなく` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする FlexCache の、2026-12-17 の 1 回の実機測定の記録。**この probe は、SMB で約 1 秒に広がる分を「Cache での見え方の遅れではなく、読む側の方法で出た」と切り分けた文を指します。** SMB の値をこちらが読み方の条件つきで書いている根拠なので、この文が消えるか書き換わると発火し、このノートの「他クラウドの ONTAP サービスとの FlexCache の記載」の節の、転記している測定記録の項目にある SMB の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `約 1 秒に広がる分は、Cache での見え方の遅れではなく` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする FlexCache の、2026-12-17 の 1 回の実機測定の記録。**この probe は、SMB で約 1 秒に広がる分を「Cache での見え方の遅れではなく、読む側の方法で出た」と切り分けた文を指します。** SMB の値をこちらが読み方の条件つきで書いている根拠なので、この文が消えるか書き換わると発火し、未解決項目ノートの節「FlexCache の測定結果」の SMB の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/verification/flexcache-gcnv-data-path.md` | `The extra spread of about one second is not a delay in` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする FlexCache の、2026-12-17 の 1 回の実機測定の記録。**この probe は、SMB で約 1 秒に広がる分を「Cache での見え方の遅れではなく、読む側の方法で出た」と切り分けた文を指します。** SMB の値をこちらが読み方の条件つきで書いている根拠なので、この文が消えるか書き換わると発火し、未解決項目ノート（EN 版）の節「FlexCache measurement results」の SMB の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です（EN 版の記録を引く） |
| `docs/ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `Google Cloud NetApp Volumes は条件つきで documented（2026-09-20）。ANF は未確認` | `retraction` | Google Cloud NetApp Volumes / ANF を Origin、FSx for ONTAP を Cache にする向きの記録。**Google Cloud NetApp Volumes が条件つきの documented、ANF が未確認という区分の組**で、どちらかが書き換わると、こちらの表の Google Cloud NetApp Volumes → FSx for ONTAP と ANF → FSx for ONTAP の行を読み直します |
| `docs/ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `Origin への書き込みが Cache で、NFS と SMB のどちらでも数十 ms で見えました` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする FlexCache を、HA VPN 経由で 2026-12-17 に 1 回測った記録の結論の文。**こちらの図 1 は、この 1 回の測定を根拠に、その向きの線を引いています。** 結論の文が書き換わる、または撤回されると発火し、図 1 の線とラベル（実機 1 回）、図の説明の表を読み直します |
| `docs/ja/domains/data-utilization/notes/azure-netapp-files-entrances-and-fsx-ontap-equivalents.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `Origin への書き込みが Cache で、NFS と SMB のどちらでも数十 ms で見えました` | `retraction` | FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする FlexCache を、HA VPN 経由で 2026-12-17 に 1 回測った記録の結論の文。**こちらのノートは、測定値が FSx for ONTAP の側にだけあり、ANF のキャッシュボリュームには当てはめられない、という区別の根拠として、この記録を指します。** 結論の文が書き換わる、または撤回されると発火し、「比べられないこと」の節を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `client-side latency）は p50 1,003 ms だった` | `retraction` | 2026-12-19 の 1 回の実機測定で、SMB の約 1 秒が、ONTAP の CIFS サーバー側の遅延（server-side latency）ではなく、クライアント側の遅延（client-side latency）の p50 1,003 ms に出た、という分解の文。**この probe は、client-side latency の値を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート の節「遅延の発生箇所」の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `Cache のコールドな読み取り 1 回は 9 RPC` | `retraction` | 2026-12-19 の 1 回の実機測定で、Cache のコールドな NFS 読み取り 1 回が 9 RPC だったことの文。**この probe は、RPC の回数を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート の節「NFS 読み取りの RPC の内訳」の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `Google Cloud NetApp Volumes の Origin への書き込みが FSx for ONTAP の Cache で読めるまで p50 49.5 ms` | `retraction` | Google Cloud NetApp Volumes（ONTAP モード）を Origin、FSx for ONTAP を Cache とする向きの、2026-12-19 の NFS 1 回の実機測定の文。**この probe は、Origin への書き込みが Cache で読めるまでの p50 を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート の、この向きの記述を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/verification/flexcache-gcnv-data-path.md` | `client-side latency (the delay incurred on the client side) until the next request was p50 1,003 ms` | `retraction` | 2026-12-19 の 1 回の実機測定で、SMB の約 1 秒が、ONTAP の CIFS サーバー側の遅延（server-side latency）ではなく、クライアント側の遅延（client-side latency）の p50 1,003 ms に出た、という分解の文。**この probe は、client-side latency の値を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート（EN 版） の節「遅延の発生箇所」の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です（EN 版の記録を引く） |
| `docs/en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/verification/flexcache-gcnv-data-path.md` | `One cold read on the Cache is 9 RPCs` | `retraction` | 2026-12-19 の 1 回の実機測定で、Cache のコールドな NFS 読み取り 1 回が 9 RPC だったことの文。**この probe は、RPC の回数を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート（EN 版） の節「NFS 読み取りの RPC の内訳」の記述を読み直します。数値は転記ではなく要約で、引用先の表が正です（EN 版の記録を引く） |
| `docs/en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/verification/flexcache-gcnv-data-path.md` | `A write to the Google Cloud NetApp Volumes Origin became readable on the FSx for ONTAP Cache at p50 49.5 ms` | `retraction` | Google Cloud NetApp Volumes（ONTAP モード）を Origin、FSx for ONTAP を Cache とする向きの、2026-12-19 の NFS 1 回の実機測定の文。**この probe は、Origin への書き込みが Cache で読めるまでの p50 を示す文を指します。** この文が消えるか書き換わると発火し、未解決項目ノート（EN 版） の、この向きの記述を読み直します。数値は転記ではなく要約で、引用先の表が正です（EN 版の記録を引く） |
| `docs/ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/flexcache-gcnv-data-path.md` | `Google Cloud NetApp Volumes の Origin への書き込みが FSx for ONTAP の Cache で読めるまで p50 49.5 ms` | `retraction` | Google Cloud NetApp Volumes（ONTAP モード）を Origin、FSx for ONTAP を Cache とする向きの、2026-12-19 の NFS 1 回の実機測定の文。**この probe は、Origin への書き込みが Cache で読めるまでの p50 を示す文を指します。** この文が消えるか書き換わると発火し、このノート の、この向きの記述（図 1 の Google Cloud NetApp Volumes を Origin とする線とラベル、図の説明の表）を読み直します。数値は転記ではなく要約で、引用先の表が正です |
| `docs/ja/ai-agents/security-agent/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/architecture/continuum-security-agent-and-storage.md` | `FSx for ONTAP のストレージ設定そのものを評価する機能は、AWS の文書に記載がありません` | `retraction` | Continuum と Security Agent の文書に、FSx for ONTAP のストレージ設定を評価する機能の記載が見つかっていないこと。**本ページの「管理面は見ない」の根拠の所在を、Spoke が持つ文書の調査として指します。** 記載が見つかって文が書き換わると発火し、こちらの境界の記述と、コード脆弱性が集める AWS 環境の情報の扱いを読み直します |
| `docs/ja/reference/limits/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | バージョンごとに管理者が使えるコマンドと REST API を記録する Lambda の所在。**中身はそちらが持ち、こちらは所在だけを置きます。** probe は管理者の認証情報を守る設計の 1 項目を指すので、設計が変わって文が書き換わると発火し、ロックアウト対策に関する本ページの導線を読み直します |
| `docs/ja/playbooks/05-operate/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | 問い 4（バージョン更新）の選択肢として引く、更新後の差分の記録手段。内容はそちらが持ちます |
| `llms.txt` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | LLM 向け索引の Spoke 行から、バージョンごとの管理者コマンド・REST API の記録手段への導線。内容はそちらが持ちます |
| `docs/en/playbooks/05-operate/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | 同上（EN 版） |
| `docs/ja/playbooks/05-operate/notes/admin-account-lockout-and-recovery.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | 認証情報を大量に使う処理が、最初の認証失敗で止まる設計。本ノートのロック挙動と整合する実装例の所在 |
| `docs/ja/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/ontap-command-api-snapshot.md` | `MAV は ONTAP に存在し、` | `retraction` | MAV の観測の所在。**入口ページは MAV が使えるか使えないかを書かず、観測の範囲（1 環境・1 版・`fsxadmin`）とリンクだけを置きます。** 観測が書き換わると、入口ページの MAV の節を読み直します |
| `docs/ja/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/ontap-command-api-snapshot.md` | `は、実測で確かめたためです` | `retraction` | `show-user-capability` が実行できるコマンドの一覧だと言える根拠の所在。根拠が変わると、入口ページの説明を読み直します |
| `docs/ja/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | 版ごとに管理者が使えるコマンドと REST API を記録する Lambda の所在。内容はそちらが持ちます |
| `docs/ja/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent-prompts/ontap-catalog-snapshot.md` | `このリポジトリのサンプルを、自分の VPC・シークレットに合わせて導入したい` | `retraction` | Lambda を AI エージェントに実装・導入させるプロンプトの所在 |
| `docs/en/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/ontap-command-api-snapshot.md` | `MAV は ONTAP に存在し、` | `retraction` | 同上（EN 版）。MAV の観測の所在 |
| `docs/en/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/ontap-command-api-snapshot.md` | `は、実測で確かめたためです` | `retraction` | 同上（EN 版）。`show-user-capability` が実行できるコマンドの一覧だと言える根拠の所在。根拠が変わると、入口ページの説明を読み直します |
| `docs/en/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `solutions/ontap-catalog-snapshot/README.md` | `最初の認証失敗で全体を止める` | `retraction` | 同上（EN 版）。版ごとに管理者が使えるコマンドと REST API を記録する Lambda の所在。内容はそちらが持ちます |
| `docs/en/reference/ontap-commands-and-apis.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent-prompts/ontap-catalog-snapshot.md` | `このリポジトリのサンプルを、自分の VPC・シークレットに合わせて導入したい` | `retraction` | 同上（EN 版）。Lambda を AI エージェントに実装・導入させるプロンプトの所在 |
| `docs/ja/domains/cost/notes/access-path-cost-and-performance-by-service.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/comparison/finops-s3-vs-s3ap.md` | `片方にあって他方にない項目が、そのまま設計上の制約になる。` | `retraction` | S3 標準と S3 Access Points の費用構造の対応。**AI の経路別整理が、繰り返し読むか 1 回かで cost per call が逆転する根拠として引く** |
| `docs/ja/domains/cost/notes/access-path-cost-and-performance-by-service.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/cost-measurement.md` | `Cost Explorer` | `retraction` | S3 Access Points のコスト実測手順。**見積りではない** — この区別が落ちると実測値が見積りとして引用されます |
| `docs/ja/domains/cost/notes/access-path-cost-and-performance-by-service.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/adoption-guide/cost-estimation.md` | `scaling formulas` | `retraction` | 構成要素別の内訳とスケーリング算定式。**AI の経路別整理が分析基盤に載せるときのコストの所在として引く** |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 削除したデータが Snapshot から読めた実測。予測 1 と 5 の備えの根拠 |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | ``のキーで `GetObject` すると読めた`` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/ja/agentic-ai-on-aws.md` | `真実の源は AI の外にあります` | `retraction` | 記憶と真実の源を分ける設計の所在 |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `ONTAP-Edge-to-Cloud-AI` | `docs/en/agentic-ai-on-aws.md` | `The source of truth sits outside the AI.` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | `ストレージ設定を入力に挙げた記載がありません` | `retraction` | AWS Security Agent と AWS Continuum の入力にストレージの設定がないという読み取り（E-026、推論） |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/ontap-native/adversarial-configuration-probe.md` | `ストレージ設定を入力に挙げた記載がありません` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent-prompts/adversarial-review.md` | `推測と文書の記述を分けてラベルを付ける規則` | `retraction` | 実装前の攻撃側レビューのプロンプトが推測と文書の記述を分ける規則を持つこと |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/agent-prompts/adversarial-review.md` | `推測と文書の記述を分けてラベルを付ける規則` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/architecture/continuum-security-agent-and-storage.md` | `攻撃側の観点の検査を、設計の前、リリースの前、稼働中の 3 か所に置きます` | `retraction` | 攻撃側の検査を置く 3 つの段階 |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/architecture/continuum-security-agent-and-storage.md` | `攻撃側の観点の検査を、設計の前、リリースの前、稼働中の 3 か所に置きます` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/runbooks/pentest-clone-isolation.md` | `この手順は実機で通していません` | `retraction` | 侵入テスト前後のクローン隔離の手順が実機で通されていないこと |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/runbooks/pentest-clone-isolation.md` | `この手順は実機で通していません` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/guides/flexclone-serverless-patterns.md` | `共通データは物理的に 1 コピーのみ保持` | `retraction` | 研究者ごとの FlexClone のパターンの所在 |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/guides/flexclone-serverless-patterns-en.md` | `FlexClone gives each researcher an independent writable copy` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/tech-predictions-2027-readiness-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `256 MiB ファイルの sha256 が親と一致` | `retraction` | クローンに付けたアクセスポイントから読んだ内容が元のボリュームと一致した実測 |
| `docs/en/reference/tech-predictions-2027-readiness-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/reference/limits/s3ap-interoperability.md` | `The sha256 of a 256 MiB file matched the parent` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `FSx-for-ONTAP-Observability-integrations` | `docs/ja/s3ap-monitoring-coverage-implications.md` | `**発火しない**` | `retraction` | S3 Access Point 経由の操作は FPolicy の通知が発火せず、ONTAP の監査ログに要求者が記録されないこと（ONTAP 9.18.1P3D1 の測定）。アーカイブの流れの監査で、削除の記録を CloudTrail と台帳に頼る根拠 |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `FSx-for-ONTAP-Lakehouse-Integrations` | `docs/en/compatibility-matrix.md` | `Read-only analytics (Athena/Glue/EMR/Snowflake/Bedrock) are verified.` | `retraction` | Athena、Glue、Bedrock が Access Points を読み取りで使えること。アーカイブの流れで台帳や元のボリュームを分析する連携の根拠 |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/comparison-security-layers.md` | `FSx for ONTAP S3 Access Points 経由のオブジェクトは FSX_ONTAP ストレージクラスで、対象に入らない` | `retraction` | Amazon Macie が `FSX_ONTAP` クラスのオブジェクトを対象にしないこと。移す前の分類が要る理由 |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `NTFS セキュリティスタイルのボリューム` | `retraction` | NTFS ボリュームに S3 Access Points を取り付けられた実測。このパターンの経路では確かめていない |
| `docs/ja/reference/comparison/archive-tiering-library-options.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/reference/limits/s3ap-interoperability.md` | `NTFS セキュリティスタイルのボリューム` | `retraction` | NTFS ボリュームに S3 Access Points を取り付けられた実測。このパターンの経路では確かめていない |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | `Snapshot が残っている間は、データはボリューム上に残る` | `retraction` | 消したファイルが、スナップショットの保持中は S3 Access Points で読めること（E-061）。このパターンの削除のあとでは確かめていない |
| `docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `solutions/data-lifecycle/archive-verify-delete/README.md` | `台帳やマニフェストの書き換えを、削除の前に検出します` | `retraction` | 承認の記録の署名（`ApprovalSigning`、既定は有効）が検出する範囲。既定が変わると、ノートの「既定は有効」が古くなります |
| `docs/ja/domains/data-utilization/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `solutions/data-lifecycle/archive-verify-delete/README.md` | `各ケースは 1 回だけ実行しました` | `retraction` | 測定の記録の節への案内リンク。数値は引かず、実測の回数と条件の所在だけを示します |
| `docs/en/domains/data-utilization/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `solutions/data-lifecycle/archive-verify-delete/README.en.md` | `I verified the behavior of this code with unit tests and with checks on AWS` | `retraction` | 同上（EN 版。`README.en.md` の測定の記録の節） |
| `docs/en/domains/data-protection/README.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `solutions/data-lifecycle/archive-verify-delete/README.en.md` | `After this code deleted 3 files, they remained on the destination until the next update.` | `retraction` | 取り除いたファイルが SnapMirror の宛先に残る挙動を実測した節への案内。数値は引かない |
| `docs/ja/domains/data-protection/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | `削除したファイルのデータがそのコピーから消えるための条件である` | `retraction` | 削除の後も残るコピーの一覧の所在。probe は、一覧の表の「消える条件」列を説明した文。一覧の中身はそちらが持つ |
| `docs/en/domains/data-protection/README.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/deletion-requests-and-retained-copies.md` | `The "Gone when" column is the condition under which the deleted file's data leaves that copy.` | `retraction` | 同上（EN 版） |
| `docs/ja/reference/recent-updates.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/fsx-ontap-2026-11-updates.md` | `クローンを作る 1 呼び出しだけ Lambda にした` | `retraction` | Step Functions のモデルが CloneConfiguration を受け付けない間は、クローンの作成だけ Lambda を使うこと。受け付けるようになれば前提が変わる |
| `docs/ja/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/multi-cloud-connectivity.md` | `この表は人手で維持しない。` | `retraction` | AWS Interconnect – multicloud のリージョンの組の表を、AWS のページとの差で検査していること。**検査があることを指す文**なので、検査が外れて人手の保守に戻れば発火します。**検査は差を報告するだけで、表の更新は人手です** |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/en/multi-cloud-connectivity.md` | `This table is not maintained by hand.` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `性能仕様表には NVMe キャッシュの列が**ありません**` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `ONTAP に直接聞いて決着させました` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/errata-fpolicy-s3ap-coverage.md` | `書き込みが S3 Access Point 経由で届く場合には成り立たない` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/support-matrix-fsx-ontap-flexcache-s3ap.md` | `ONTAP バージョンだけでは判断できない` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `つまりこの幅からバージョンの優劣は読めない。` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `この 1 点を根拠に本番構成を` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/protocol-matrix-efs-vs-ontap.md` | `v4.0 でも 16 本開き` | `retraction` | 同上（EN 版） |
| `docs/en/reference/file-protocol-resource-map.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification-status.md` | `これは既定値での上限で、ファイルシステムの上限ではない` | `retraction` | 同上（EN 版） |
| `docs/ja/domains/data-protection/notes/flexclone-creation-routes-and-workloads.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/fsx-ontap-2026-11-updates.md` | `クローンを作る 1 呼び出しだけ Lambda にした` | `retraction` | CI/CD でクローンを作る窓口として、Step Functions の Amazon FSx 連携が `CloneConfiguration` を受け付けない間は、Lambda から API を呼ぶこと。受け付けるようになれば、この行は書き直す |
| `docs/en/domains/data-protection/notes/flexclone-creation-routes-and-workloads.md` | `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns` | `docs/ja/fsx-ontap-2026-11-updates.md` | `クローンを作る 1 呼び出しだけ Lambda にした` | `retraction` | CI/CD でクローンを作る窓口として、Step Functions の Amazon FSx 連携が `CloneConfiguration` を受け付けない間は、Lambda から API を呼ぶこと。受け付けるようになれば、この行は書き直す |
| `docs/ja/reference/decision-trees/ai-agent-service-data-access.md` | `FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns` | `patterns/mcp/claude-desktop/README.md` | `設定ファイルの場所と書式だけを公式ドキュメントで確認しています` | `retraction` | Claude Desktop の MCP ページが、設定書式と FSx for ONTAP との実行確認を分けている根拠。選定表でも設定書式と実行結果を分ける |
| `docs/ja/reference/decision-trees/ai-agent-service-data-access.md` | `FSx-for-ONTAP-Agentic-Access-Aware-RAG` | `docs/mcp-external-tool-selection.md` | `「読み取りだけのツール」でも、検索語や URL といった引数は社外へ出ます` | `retraction` | MCP サーバーの供給元とツール選定の参照先。読み取り専用でも引数が社外へ出るという観点を、選定ツリーの MCP セキュリティから辿れるようにする |
| `docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `同一のクライアント・同一のコード・同一の時計で、2 つの書き込み先を測った記録です。` | `retraction` | Linux 1 台から S3 Access Points と S3 バケットを同じコードと時計で測った記録の所在。**SMB を含まない**ので、この測定が足すのは Windows と SMB を同じ日・同じクライアントで並べた値、という位置づけの根拠 |
| `docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/throughput-iops-concurrency.md` | `読み取りは約 600 req/s で頭打ちに` | `reread` | 小さい読み取りの req/s の上限（c5n.9xlarge、Linux）。並列度 32 以上のセルを「S3 の上限ではなく、このクライアントの値」と読む根拠。測定が増えると数値が書き換わりうるので `reread` |
| `docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/perf-matrix-results.md` | `権限評価の一部を迂回するので、代表的な値にならない` | `retraction` | Domain Admins ではなく、非特権のドメインユーザーで測る理由。**SMB と S3 Access Points の値が管理者権限で測った値ではない**という前提の所在 |
| `docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md` | `S3-Burst-on-ONTAP-Files` | `docs/ja/verification/fsx-ontap-tier-latency-in-vpc-measured.md` | `ALL ボリュームの読みが capacity pool に届いたバッチだけを、capacity pool の遅延として読む` | `retraction` | 指標で読んだ層を分類してから値を読む方針の出典。この測定のキャッシュの分類（`DiskReadBytes` と `DataReadBytes` の比）が従う考え方 |
| `docs/ja/reference/ontap-release-features-and-fsx-for-ontap.md` | `FSx-for-ONTAP-Cyber-Resilience-Patterns` | `docs/data-protection/post-quantum-cryptography.md` | `のみを提示したクライアントと確立した` | `retraction` | ONTAP 9.18.1 の SSL のポスト量子暗号アルゴリズムの行の根拠。FSx for ONTAP の管理エンドポイントの REST がハイブリッド鍵交換で確立した 1 回の測定を、そちらが測定条件と再測定の手順つきで持っています。probe はその測定結果の文を指すので、再測定で結果が変われば発火します |
| `docs/ja/reference/modernization-journey-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/design-map.md` | `このページは数値を写しません。` | `retraction` | 設計マップが、コスト・性能などの数値を写さず、リンク先の区分に従う索引であること。**Hub は設計マップへの導線を引くだけで、測定を持ちません。** この文が消えるか書き換わると発火し、旅程マップの設計マップへの導線を読み直します |
| `docs/en/reference/modernization-journey-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/en/design-map.md` | `This page copies no figures.` | `retraction` | 同上（EN 版）。設計マップが数値を写さない索引であること。Hub は引くだけで測定を持たない |
| `docs/ja/reference/workload-entry-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/ja/design-map.md` | `このページは数値を写しません。` | `retraction` | 入口マップの「データを置いたまま実行環境とプロトコルを変える」行が次に読む先として引く設計マップが、数値を写さず、リンク先の区分に従う索引であること。**Hub は設計マップへの導線を引くだけで、測定を持ちません。** この文が消えるか書き換わると発火し、入口マップの行を読み直します |
| `docs/en/reference/workload-entry-map.md` | `FSx-for-ONTAP-App-Modernization-Patterns` | `docs/en/design-map.md` | `This page copies no figures.` | `retraction` | 同上（EN 版）。入口マップの同じ行が引く設計マップが数値を写さない索引であること。Hub は引くだけで測定を持たない |
<!-- cross-repo-table:end -->

---

### probe の沈黙が意味しないこと

**probe が動かないことは「相手側で何も起きていない」ではありません。** ゲートについては真で、世界については偽です。

引用先が測定を完了しても、**文字列が動かない場合があります。**

| 相手側で起きたこと | 文字列 | こちらのゲート |
|---|---|---|
| 主張が撤回された | 消える | **発火** |
| 範囲が広がった | 変わる | **発火** |
| **測ったが、その主張の範囲内に収まった** | **不変** | **沈黙** |
| **測ったが、その表に載せない判断になった** | **不変** | **沈黙** |

**下 2 行が問題です。** 4 通りのうち 2 通りで、測定が完了しても probe は沈黙します。**つまり probe は完了の合図として使えません。**

**下から 2 行目の実例があります。** ブロックの単一接続が測られ、`500〜592 MB/s に収まる` を引く行は
**「ブロックの 1 セッションが測られた時点で発火する見込み」と書いていました。測定は完了し、probe は
沈黙しました。** 引用先が、その値を単一接続の 3 行に足さないことを**測る前に**決めていたためです。
**そして沈黙している間に、こちらの記述は誤ったままでした** — ブロックの値がファイル側と同じ位置に来る
前提で補正を足す指示を出しており、1,135 MB/s の位置のデプロイの実測は約 2 倍で、指示の向きが逆でした
（撤回は、ブロックのノートの[ブロックの値がデプロイごとに 2 つの位置に出たこと](../domains/block-storage/notes/paths-are-the-failover-mechanism.md#ブロックの値がデプロイごとに-2-つの位置に出たこと)の節にあります）。**発火の予想を書くと、
沈黙が「まだ起きていない」の確認に見えます。** 予想は書かず、沈黙の理由を指す probe を別に張る形に
変えました。

引用先のリポジトリからの指摘で判明しました。**こちらは「文がそのまま残る → 何も起きない」と書いており、それが誤りでした。** 完了は Issue で知らされる必要があり、**沈黙を「まだ測っていない」と読むと、待ち続けます。**

**そして、指摘を待つ必要はありませんでした。** 予想を書いたのが 2026-09-08 で、引用先が 4 通りの
着地点と**そのうち 2 通りで probe が発火しないこと**を書き下したのが 2026-09-10 です。**2 日後には
沈黙が設計だと読める文書が公開されていました。** こちらがそれを引かなかったので、予想は 1 週間
そのまま残りました。所在は `docs/ja/verification/block-protocol-matrix-plan.md` で、**上の表にも
登録しました。**

**手順として残すのはこれです。probe を張る前に、引用先が probe の挙動そのものを決めていないかを
読んでください。** 測定計画は結果より先に公開されます。**発火の予想は、それを読まずに書いた推測です。**

**probe が答えるのは 1 つだけです。「引いている主張がまだそこにあるか」。** 相手の進捗は答えません。

### probe が主張を名指していない 2 つの形

**「引用先に文字列が存在する」ことは、probe が機能していることではありません。** 存在したまま
何も守らなくなる形が 2 つあり、**規則が別なので互いを見つけられません。**

| 形 | 何が起きるか | 発火 |
|---|---|---|
| **見出しのみ** | 節が題を保ったまま中身が反対の所見に置き換わる | **しない** |
| **多重一致** | 2 か所以上にあり、片方を書き換えても残る | **しない** |

**この 2 集合は重なりませんでした。** 見出しのみを検出する規則を持つ側と多重一致を検出する規則を
持つ側が、それぞれ 6 件を報告し、**同じ行は 1 件もありませんでした。** つまり片方の規則しか持たない
状態は、見えない側の形については**規則が無いのと区別できません。**

判定は [`tools/probe_strength.py`](../../../tools/probe_strength.py) の 1 か所にあり、
**outbound（`make cross-repo-external`）と inbound（`make inbound-probes`）が同じ関数を読みます。**
2 つ目のコピーを作ると、両方が成功を報告しながら別の規則を強制する状態になります。

**強制の場所が方向で違います。**

| 方向 | 検査 | `make all` |
|---|---|---|
| inbound | pin されたファイルがこのツリーにあるのでオフライン | **入っています** |
| outbound | 引用先のファイルを取得するのでネットワークが必要 | **入っていません**（`make cross-repo-external` が opt-in）|

**outbound をコミットゲートに入れられないのは構造的な制約です。** 引用先のファイルはこちらに
ありません。**したがって弱い probe を登録した瞬間には止まらず、外部チェックを走らせたときに
止まります。** 登録の手順（[引用を足すときの手順](#引用を足すときの手順)）の手順 8 がその機会です。

**第 3 の形は規則で判定できません。** 1 回・本文にあっても主張を運んでいない文字列があり、
**検出器は報告しません。** `Cost Explorer` は 13 文字の製品名で、その文書が実測手順であることを
やめても残ります。**長さは基準になりません** — 8 文字でも特定の実測比を名指す文字列は強く、
13 文字の製品名は何も守りません。行ごとの判断になります。

**3 つの形は独立です。** 主張を名指していても多重一致でありえます。`0.18 倍` は特定の実測比なので
第 3 の形では強く、**2 か所にあったので再登録の対象になりました。** 片方の観点で合格したことは、
他方の観点について何も言いません。

### 引用先が自己矛盾している場合の沈黙

**上の[引用表の注記](#引用表)は、引用元がこちら側で自己矛盾する場合を扱っています。引用先が
自己矛盾する場合は別の盲点で、こちらのほうが検出できません。**

引用先のリポジトリが同じ主張について 2 つのファイルで違う値を持っているとき、**probe はどちらに
張っても沈黙します。** 正しい側に張れば文字列は存在し、誤った側に張れば**そちらの文字列も存在する**
からです。**ゲートは 2 つの値の食い違いを見ていません。**

実例があります。FPolicy の KeepAlive の間隔について、引用先の一方は測定に基づく値へ訂正済みで、
他方は訂正前の値のままでした。**桁が 1 桁違います。** 訂正済みの側に probe を張れば通り、訂正前の
側に張っても通ります。**「probe が通っているから引用先は整合している」は成り立ちません。**

| 引用先の状態 | probe |
|---|---|
| 主張が撤回された | **発火** |
| 主張が移動した | **発火** |
| **同じ主張について 2 つのファイルが違う値を持っている** | **沈黙**（どちらに張っても） |
| **引用していない別の主張が誤っている** | **沈黙** |

**したがって取れる手は 2 つだけです。** 争点になっている値を引用しない（[保留](#まだ-probe-を張れていない引用)に
検査できる解除条件つきで置く）か、逆リンクを依頼するときに**引用している主張が同じリポジトリの
他のファイルと一致しているかを併せて訊く**か。**ゲートを厚くしても解決しません。**

### 発火の意味が 1 通りでない probe の扱い

**probe が発火したら撤回、とは読めません。** 主張に幅が含まれていると、**引用先が測定を 1 本足した
だけで文字列が変わります。** ゲートは行の追加と主張の撤回を区別できないので、発火を撤回と決めて
本文を自動で直すと、**拡張を撤回として記録します。**

だから**表の 役割 列**で意味を 1 つに固定します。値は 2 つだけです。

| 役割 | 付ける条件 | 発火の読み方 |
|---|---|---|
| `reread` | probe が**引用先の測定集合の最小値・最大値**を含む（`500〜592 MB/s に収まる`、`3,551〜5,149 MB/s`）| **「該当節を読み直せ」。** 集合に 1 本足されただけで文字列は書き換わり、所見は立ったままです |
| `retraction` | それ以外 | **こちら側の記述が根拠を失った。** ただし**語は判定を指していて、原因を指していません** — 撤回・移動・文言の変更・（不在を運ぶ probe なら）不在が偽になったこと、の 4 つが同じ消え方をします |

**基準を「幅を含むか」ではなく「集合の最小値・最大値か」に絞ってあります。** 特定の 2 点の比
（`7 ms 対 2,171 ms`、`SMB は NFS の 72.1%`）や観測値そのもの（`12,173 MiB/s = **102 Gbps**`）は、
引用先が測定を足しても書き換わりません。**`reread` を広く付けると、その主張については撤回を検出
できなくなります。**

**不在の主張は第 3 の形で、意図して `retraction` に置いています。** 「性能仕様表に列がない」
「公開ドキュメントに記載がない」は、真でなくなった瞬間にこちら側の指針が変わります。**これは
警告ではなく止まるべき事象なので、`reread` には入れません。**

**そのぶん失敗出力に原因を列挙します。** 不在が偽になった場合、起きたのは**引用先が何かを
知ったこと**で撤回ではありません。**`retraction` という語だけを見ると逆に読めるので、
4 つの原因をメッセージに書いてあります。** 役割値を 3 つ目に増やすと、公開した契約を読む側で
未知の値になるため、**語彙を増やさずメッセージで解いています。**

`reread` と `retraction` に分けたのは、片方だけを残す案を却下した結果です。**「読み直せ」用だけに
すると撤回を検出できず、「撤回検出」用だけにすると幅の変化に気づけません。**

<a id="引用先が自分で検査するための-probe-登録簿"></a>

### 引用先による検査のための probe 登録簿

**probe の検査はこちらでしか走りません。** つまり引用先から見ると、**自分の文言を変えたことで
他リポジトリの根拠が消えた事実は、こちらの CI が落ちるまで見えません。** 順序が逆です。

だから登録内容を [`docs/agent/cross-repo-probe-contract.txt`](../../agent/cross-repo-probe-contract.txt)
として公開します。**この表から生成し、`make cross-repo` が一致を検証します。**

| | |
|---|---|
| 形式 | `<repo>` TAB `<引用先パス>` TAB `<役割>` TAB `<確認する文字列>`、ソート済み |
| 生成 | `python3 tools/check_cross_repo.py --write-contract` |
| 引用元の列 | **入れません。** どのファイルが引いているかはこちら側の問題で、引用先が必要なのは「黙って書き換えてはいけない文字列の集合」です |
| 重複 | 同じ文字列を 2 ファイルから引いていても 1 行になります |

**手で書かないこと。** 生成せずに書くと、それが[ゲートの説明とゲートそのものの不一致](#ゲートの説明とゲートそのものの不一致)で
起きた失敗そのものになります。**生成物であることと、比較するゲートがあることの 2 つで、はじめて
第 2 のコピーが許容できます。**

### ゲートの説明とゲートそのものの不一致

**この表が登録内容です。** 散文で probe を列挙している場所は、**ゲートが変わっても追随しません。**

実際に起きました。分担案を記載した issue の本文に probe 7 本を列挙しており、その後 2 本を差し替えた
時点で本文は現在のゲートの説明ではなくなりました。**列挙を実装だと読んだ相手が「壊れている」と
報告し、その文字列は一度も登録されていませんでした。** 直す対象はゲートではなく本文でした。

**規則: 他リポジトリへ probe の内容を散文で伝えるときは、この表への参照 1 行にする。** 現在の登録を
issue 本文や説明文へ転記すると同じ問題が再発します。**故障・撤回・未対応を他者へ報告する前に、
散文ではなく登録表を読んでください。**

**[probe 登録簿](#引用先による検査のための-probe-登録簿)はこの規則の例外ではありません。** 転記では
なく生成物で、`make cross-repo` が表との一致を検証します。**追随しないから禁止しているのであって、
内容を渡すこと自体が問題なのではありません。**

## まだ probe を張れていない引用

**引用表に載せられるのは、引用先のファイルに文字列が存在するものだけです。** 相手側の成果物が
未コミットの間は probe を張れず、**張ると `make cross-repo` が落ちます。** 落ちるのが正しい挙動なので、
「通すために probe を緩める」のではなく、ここに保留として書きます。

**保留には型が 3 つあり、解消のしかたが違います。** 型を取り違えると沈黙を進捗と読みます。

| 型 | 何を待っているか | 解消したときの動き |
|---|---|---|
| コミット待ち | 引用先の既定ブランチにファイルが現れること | 引用表へ移して probe を張る |
| **対象外** | **何も待っていません。** 転記しない方針の結果で、照合する文字列がそもそも存在しません | 解消しません。方針が変わらない限り恒久です |
| **訂正待ち** | 引用先の記述そのものが訂正されること。**ファイルは既に存在します** | 訂正の完了を確認してから引用表へ移す |

**そして「相手からの通知待ち」と書かないでください。** 通知は届かないことがあり、届かないことと
起きていないことを区別できません。**検査できる条件に書き換えられるなら、そうします。**

| 引用元 | 根拠の所在 | 型 | 検査できる解除条件 |
|---|---|---|---|
| `docs/ja/domains/observability/notes/cross-account-is-a-network-problem.md` | [Issue #71 の回答](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/issues/71)（公開 URL、恒久） | コミット待ち | **未確定。** 回答時点で約 67 件が未コミットで、**どのファイルが根拠になるかを特定できていません。** 特定できた時点で 1 行の検査に書き換えます |
| `docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md` | [Issue #162 の回答](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/issues/162#issuecomment-5563205901)（公開 URL、恒久） | 対象外 | **ありません。** 実装のファイル名・関数名を転記しない方針で、**転記しないなら probe を張る対象がありません。** 二重管理を避けた結果としてゲートの外に出ます |

**保留を 1 つの数値に絞る形は機能しました。** KeepAlive の間隔を訂正待ちとして保留した行は解消し、
引用表へ移しました。同じ引用先の他の主張（NLB の役割、欠落窓、セッションの継続）は争点ではなかった
ので probe を張ったままにしてあり、**引用先のファイル単位で保留していれば、それらの撤回も検出でき
なくなっていました。**

### 解除条件を「文字列が無いこと」で書けない理由

**上の行の解除条件は誤って設計されていました。** 「`docs/en/operational-notes-fpolicy.md` に
`6 second` が含まれないこと」と書きましたが、**訂正が入っても満たされませんでした。** 訂正が
旧値を撤回として明示的に引用しているためです。**文書は直っていて、条件だけが偽を返しました。**

| 条件の書き方 | 訂正後の挙動 |
|---|---|
| **旧値の不在**（`6 second` が無いこと） | **偽のまま。** 撤回の記述が旧値を引用します |
| **新値の存在**（訂正後の値が現れること） | **真になります** |

**訂正は履歴を残すので、不在で条件を書くと解消を検出できません。** 同じ形は probe の多重一致でも
起きています——**値について書くこと自体が、その値の出現を作ります。** 解除条件は
**訂正後の状態の存在**で書いてください。

**Issue のコメントは公開されていて消えませんが、ファイルではないので probe の対象にできません。**
つまりこの引用は、**索引に載っていても撤回を検出できない**状態です。

### 転記しない選択の考慮事項

**上の 2 行目は、相手のコミットを待っているのではありません。** 実装の詳細（ファイル名・関数名・行）を
こちらへ転記しない方針を採ったので、**照合する文字列がそもそも存在しません。**

転記すれば probe を張れます。ただし**二重管理になり、相手がリファクタリングした時点で片方が腐ります。**
どちらを選んでも失うものがあり、ここでは**腐った記述が残るより、ゲートの外にあることが記録されている
ほうがましだと判断しました。** この判断は方針であって、ゲートの不足ではありません。

### 他リポジトリがこちらを pin している probe

**この索引は outbound だけを扱います。** 逆向き——**他リポジトリがこちらのファイルの文字列を pin
している**——は別の artefact になりました。

| 向き | 追跡 | ゲート |
|---|---|---|
| outbound（こちらが他所を pin） | この索引と [probe 登録簿](../../agent/cross-repo-probe-contract.txt) | `make cross-repo` / `make cross-repo-external` |
| **inbound（他所がこちらを pin）** | [inbound probe 登録簿](../../agent/inbound-probe-contract.txt) | **`make inbound-probes`** |
| 外部から引用されている見出し | [外部参照アンカーのスナップショット](../../agent/external-anchor-contract.txt) | `make anchors` |

**inbound の検査はネットワークを使いません。** pin されているファイルがこちらのツリーにあるので、
`make all` の中に入っています。**発見のほうだけがネットワークを要します**（`make inbound-probes-refresh`）。

**inbound には「存在すること」より強い規則が要ります。**

| 状態 | 相手のゲート | 意味 |
|---|---|---|
| 1 回・本文 | 緑 | 正常 |
| **0 回** | **赤** | **こちらの編集が、相手側では主張の撤回として報告されます** |
| **2 回以上** | **緑** | **片方を書き換えても鳴りません。probe が何も守らなくなります** |
| **見出しのみ** | **緑** | 節の題が残ったまま中身が入れ替わります |

**2 行目と 3 行目の非対称が要点です。** 消すと相手が赤くなって気づけますが、**増やすと誰も気づき
ません。** そして **probe について書くこと自体が 2 回目を作ります** — 引用元のリポジトリが、まさに
この現象を文書化している最中に踏んでいます。だから
[block-to-file-routes.md](comparison/block-to-file-routes.md) の注記は文字列を引用せず、所在だけを
指しています。

**網羅は下限です。** 発見は各 sibling が**公開している probe 登録簿**を読み、sibling の一覧は本文中の
リポジトリ参照から導出します（固定の一覧を持ちません）。**probe 登録簿の不在は probe の不在では
ありません。** 公開していない sibling は artefact の末尾に unknown として並ぶので、**どこまでが
検査済みでどこからが不明かは artefact を見てください** — 件数をここに書くと更新が人手に残ります。
**現状は大半が unknown です。**

### この索引が捕まえない逆リンク

**外部から `docs/ja|en/domains/data-utilization/` へ向かうリンクが存在します**（[FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) の
8 言語 README）。**この索引は「こちらが引用しているもの」しか見ておらず、「こちらが引用されているもの」は
見ていません。** つまり**このディレクトリを動かすと、こちらのゲートは 1 つも鳴らずに相手のリンクが
切れます。** [外部から引用されているアンカー](../../../docs/agent/external-anchor-contract.txt) は
見出しを守りますが、**ディレクトリの移動は対象外**です。移動の予定はありません。

**待っているのはコミットではなくマージです。** 相手の成果物が既定ブランチ以外に載っている間、probe は「文字列が消えた」ではなく **「ファイルが存在しない」** で落ちます。**これは撤回と区別がつきません。** 既定ブランチにマージされてから引用表へ移し、probe を張ってください。

## 引用を足すときの手順

| # | 手順 | なぜ |
|---|---|---|
| 1 | 引用先の主張を読み、**条件（世代・容量・IOPS・キャッシュ・クライアント型・並列度・測定日）を確認する** | 条件のない数値は設計に使えません |
| 2 | 本文に引用先ファイルへのリンクを書く。`blob/main` のパスまで指す | 行番号を指すと編集で外れます |
| 3 | 上の表に 1 行足す。**確認する文字列は主張を指し、引用先に 1 回だけ現れ、見出しではないもの**にする | 見出しだと撤回を検出できず、2 か所にあると片方を書き換えられても発火しません |
| 4 | **役割を決める。** 集合の最小値・最大値を含むなら `reread`、それ以外は `retraction` | 発火の意味が 1 通りに読めなくなります |
| 5 | `python3 tools/check_cross_repo.py --write-contract` を実行する | **引用先が読むのは公開した probe 登録簿で、この表ではありません** |
| 6 | 条件を本文に併記する。引用先だけに置かない | 読者が引用先を開かずに誤用します |
| 7 | `make cross-repo` を実行する | リンクと表の対応、および probe 登録簿が表と一致すること |
| 8 | `make cross-repo-external` を実行する | 引用先に主張がまだあるか、**および probe が見出しのみ・多重一致でないか。** ネットワークが要るのでコミットゲートには入らず、**弱い probe が止まる唯一の機会がここです** |
| 9 | 引用先が未測定としている範囲も書く | **引用は都合のよい部分だけを取り出せます** |

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| 引用しておけば数値の責任は引用先にある | **条件を併記しない引用は、読者に誤用させます。** 責任は分かれません |
| リンクが 200 を返すなら引用は生きている | **ファイルが存在することと、主張がまだそこにあることは別です。** だから文字列で検証します |
| 同じ検証をこちらでもやれば確実 | **2 か所で測ると数字が 2 つになり、古い側が参照され続けます** |
| 分担は各リポジトリの `AGENTS.md` に書けばよい | **同じ規約を 10 か所に置くと片方だけ更新されます。** ここに一元化し、sibling には Issue に変更案を出します |
| 引用先が環境を消していたら引用できない | 引用できます。**再現手順が残っているかを確認して、それも併記してください** |

---

## 関連ドキュメント

- [性能実測の所在マップ](performance-evidence-map.md) — どの性能がどの Spoke で実測済みか。この索引が probe で指す結果文書を、プロトコル・論点から引きたいとき
- [業種別リソースマップ](industry-resource-map.md) — 業種から入ったときの索引
- [ブロックストレージ横断リソースマップ](block-storage-resource-map.md) — 一次情報の索引と資料間の食い違い
- [知見の分類ポリシー](../evidence-policy.md) — エビデンス階層の定義
- [Reference](README.md)

---

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)
