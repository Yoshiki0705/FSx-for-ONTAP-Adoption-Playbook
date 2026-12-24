# 決定ツリー / Decision Trees

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md)

---

複数の選択肢からどれを選ぶかを、判断順に整理した資料を置きます。
mermaid の `graph TD` で図示し、その下に表で各分岐の根拠を書きます。

Flowcharts that organize a choice between options into the order the decisions should be made.
Rendered as mermaid `graph TD`, with a table below giving the reasoning for each branch.

---

## 一覧 / Index

| 決定ツリー / Decision tree | 扱う判断 / Decision covered |
|---|---|
| [移行方式の選択](migration-method.md) | ONTAP 間か否か、ACL 保持要件、停止時間から移行方式を選ぶ / Choosing a migration method from source type, ACL requirements, and downtime tolerance |
| [S3 Access Point 経由のリクエストはどう判定されるか](access-point-authorization.md) | 二段の認可の評価順序を追い、症状から落ちた段を逆引きする / Following the two-layer authorization evaluation order, and working back from a symptom to the layer that refused |
| [SMB のユーザー管理と監査は 2 つの選択で決まる](smb-identity-and-audit.md) | ID をワークグループと AD 参加のどちらに置くか、監査を常時有効にするか。各枝が引き受ける制約を選択前に示す / Choosing between a workgroup and AD membership, and whether auditing runs continuously, with what each branch commits you to shown before the choice。**英語版あり / [English version](../../../en/reference/decision-trees/smb-identity-and-audit.md)** |
| [監視経路の選択](observability-route.md) | データの所在と粒度で先に狭まる順序をたどり、経路の選択と段階的な広げ方まで続ける / Following the order in which data residency and required granularity narrow the choice, then on to the route and how far it can be scaled |
| [ブロックプロトコルとレイアウトの選択](block-protocol-and-layout.md) | 世代・HA ペア数・ホスト OS で選択肢が先に狭まる順序をたどり、LUN のレイアウトと容量と整合性まで続ける / Following the order in which generation, HA pair count, and host OS narrow the choice, then on to LUN layout, capacity, and consistency |
| [どの AWS ファイルストレージかを決める](file-storage-selection.md) | プロトコルと正本の位置で候補が 1〜2 つに絞れる順序をたどる。**7 つの終端のうち 4 つは FSx for ONTAP に落ちません** / Following the order in which required protocol and the location of the source of truth reduce seven options to one or two. **Four of the seven terminals do not land on FSx for ONTAP** |
| [コンテナから FSx for ONTAP をデータストアにできるか](container-datastore-selection.md) | 実行環境が Fargate か EC2 かで先に決まり、ECS/EKS・共有可否・ボリューム上限・SMB 依存で Trident のドライバまで続く。**Fargate を選ぶと FSx for ONTAP は付けられません** / Following the runtime (Fargate or EC2) that decides first, on through ECS/EKS, sharing, the volume limit, and SMB dependence to the Trident driver. **Choosing Fargate removes FSx for ONTAP as an option**。**英語版あり / [English version](../../../en/reference/decision-trees/container-datastore-selection.md)** |
| [最適化で何をどの順に変えるか](what-to-change-and-in-what-order.md) | 戻せる順に試す。**5 段目の HA ペア追加だけが不可逆で、最後に来る理由は効果の小ささではありません** / Ordering changes by whether they can be undone. **Only the fifth is irreversible, and it comes last for that reason rather than for its size** |
| [この設定はどこから作るか](where-a-setting-is-created.md) | AWS の API で作れるもの、ONTAP 側にしかないもの、更新すると置き換えになるものを分ける。**テンプレートの成功は構成の完成ではありません** / Separating what the AWS API can create, what exists only on the ONTAP side, and what is replaced on update. **A successful template is not a completed configuration** |
| [請求が想定より高いとき](cost-higher-than-expected.md) | 削る場所を探す前に、その項目が確保で課金されているか消費で課金されているかを決める。**確保で課金される項目は使用量を減らしても請求が変わりません** / Deciding whether a line item is billed on what was provisioned or on what was consumed, before looking for something to cut. **Reducing usage does not change a provisioned charge** |
| [プロトコルを変えたあと「誰がこのファイルにアクセスできるか」をどこで確認するか](verifying-permissions-after-a-protocol-change.md) | いま確認に使っている手段が正本を読んでいるか射影を読んでいるかを判定し、移行後も同じ問いに答えられるかを決める。**製品名ではなく仕組みで入るので、他のファイルサーバーやストレージ製品から来た読者もそのまま使えます** / Deciding whether the mechanism you use today reads the authoritative model or a projection of it, and whether it will still answer the same question after the move. **Entered by mechanism rather than by product, so it applies whatever you are moving from** |
| [端末からデータに届く経路の選択](client-access-route.md) | 端末の種類より先に到達経路が決まっており、経路がストレージ形態を狭める順序をたどる。**パブリックインターネット経由は分岐ではなく前提として存在しません** / Following the order in which the reachability route — decided before the endpoint type — narrows which storage forms remain. **Access over the public internet is not a branch; it does not exist** |
| [ウイルス対策の適用範囲をどこまでにするか](vscan-antivirus-scope.md) | AD 参加の有無・対象プロトコル・共有の設定・スキャン不能時の扱いで構成が先に決まる順序をたどる。**終端にベンダー名は現れません** / Following the order in which AD membership, protocol, share settings, and the behaviour when scanning is unavailable settle the configuration. **No terminal names a vendor**。**英語版あり / [English version](../../../en/reference/decision-trees/vscan-antivirus-scope.md)** |
| [手元のスループット値は何を測ったのかを判定する](measured-throughput-triage.md) | 4 か所ある上限のどこに当たっているかを切り分ける。**当たっている場所によって打つ手が正反対になります** / Isolating which of four ceilings a disappointing throughput figure actually hit, because the remedy for one is a no-op for the others |
| [AI・HPC ワークロードのデータ層に FSx for ONTAP を経由させるかを決める](ai-workload-data-layer.md) | 業種ではなくワークロードの形（S3 で足りるか・POSIX か・複数ホスト同時か・ONTAP 資産の持ち込み・RAG ソース）で分岐する。**経由させない終端が 2 つあります** / Branching on workload shape rather than industry. **Two terminals do not route through FSx for ONTAP** |
| [AI エージェントのデータアクセスは製品名より先に実行場所・閉域範囲・認可単位で決まる](ai-agent-service-data-access.md) | Kiro、Quick、Bedrock Knowledge Bases、AgentCore、他社 MCP クライアントを、実行場所・接続方式・閉域範囲・認可単位で選ぶ。**製品と提供状態は別の対応表で更新する** / Choosing an AI service by runtime, access method, private scope, and authorization unit rather than by product name. **Volatile product status stays in a separate table** |

---

## 執筆ルール / Authoring rules

| ルール / Rule | 理由 / Reason |
|---|---|
| 制約の強い判断を先に置く / Put the strongest constraint first | 候補が早く絞れる / It narrows the candidates fastest |
| 分岐の根拠を表で補う / Back each branch with a table | 図だけでは「なぜその分岐か」が伝わらない / A diagram alone does not convey why |
| 「よくある誤解」を必ず入れる / Always include common misconceptions | 誤った前提での分岐が最も多い失敗 / Branching on a false premise is the most common failure |
| 推奨案の制約も書く / State the recommended option's constraints too | 一方的な推奨は判断材料にならない / A one-sided recommendation is not decision material |
| 性能を根拠にする分岐は実測の所在を [性能実測の所在マップ](../performance-evidence-map.md) で確認する / For a branch that rests on performance, check the evidence map | NFS / SMB / S3 Access Points / FlexCache は Spoke で実測済み。「未測定」と書かない / These are already measured in Spokes; do not write "not measured" |

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md)
