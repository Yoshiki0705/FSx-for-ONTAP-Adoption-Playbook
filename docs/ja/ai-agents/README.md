# ジャンル — AWS の AI エージェントを FSx for ONTAP に使う

[🏠 リポジトリトップ](../../../README.md)

---

AWS のマネージド AI エージェント、Kiro などの開発・個人向けエージェント、Amazon FSx for NetApp ONTAP のデータを使うための連携基盤（Amazon Bedrock Knowledge Bases、MCP など）を、FSx for ONTAP の設計・構築・運用に**どう使うか**を扱うジャンルです。エージェントごとに 1 サブディレクトリへ分岐し、そこに知見を貯めます。Kiro シリーズは、サーフェスごとの実行場所と MCP／Knowledge の組み合わせを [Kiro シリーズの連携](kiro/README.md) にまとめます。

**このジャンルが扱うのは「エージェントの適合判断と使い方」で、FSx for ONTAP そのものの技術知見ではありません。** ストレージ側の知見は [テーマ軸](../navigation.md#テーマ軸--domains) と [ライフサイクル軸](../navigation.md#ライフサイクル軸--playbooks) にあります。ここは、そのストレージ運用にエージェントを重ねるときの判断を書きます。

---

## このジャンルの前提

**ここに書くのは、著者が公式ドキュメントで確認したエージェントの仕様と、それを FSx for ONTAP 運用のどこで使えるかの判断です。** 2 つの確度が混ざるので、各ページで分けて書きます。

| 何を書くか | 確度の扱い |
|---|---|
| エージェントの仕様（何ができ、どの信号源を見るか） | 公式ドキュメントに出典。`documented` 相当 |
| FSx for ONTAP 運用への適合判断（どこで使えるか、どの指標を見るべきか） | **著者環境での実測ではない。本文で「未検証」と明示する** |

このジャンルは `docs/ja/domains/` の 9 テーマとは独立した器なので、`notes/` ディレクトリは使いません（frontmatter スキーマの対象外にするため）。証拠区分はページ本文と冒頭の但し書きで示します。判断基準の考え方は [知見の分類ポリシー](../evidence-policy.md) に準じます。

---

## 収録エージェント

現時点で確認した AWS のマネージド AI エージェントを中心に、Kiro などの開発・個人向けエージェントと連携基盤を並べます。AI Modernization Flow だけは aws-samples のサンプルで、マネージドサービスではありません。**提供状態は変わるので、各行の調査日と出典を確認してください。** AWS Security Agent の行は機能ごとに状態が分かれたため 2026-11-04 に再確認し、2026-12-01 の告知を追記しました。Kiro シリーズのサーフェス別の版と条件は 2026-12-19 に確認し、[対応状況](kiro/current-status.md)へ分けました。

読み方は 2 つの軸で決めます。「そのエージェントが何をするか（役割）」と、「FSx for ONTAP がそのエージェントにどう関わるか（関わり方）」です。役割は AWS 全体に対するもので、関わり方は FSx for ONTAP との接点の種類を表します。

| エージェント / 基盤 | 役割（何をするか） | FSx for ONTAP の関わり方 | 提供状態（2026-09 調査） | 収録 |
|---|---|---|---|---|
| AWS Ops Agent（旧称 AWS DevOps Agent） | 本番運用のインシデントを調査・予防する | **監視対象**（CloudWatch メトリクス経由。ONTAP REST は MCP を自作） | GA | [AWS Ops Agent（旧称 AWS DevOps Agent）を FSx for ONTAP 運用に使う](devops-agent/README.md) |
| AWS FinOps Agent | コストの異常を調査し、最適化の余地を示す | **コスト対象**（Cost Explorer などの課金データ経由） | Public Preview | [AWS FinOps Agent を FSx for ONTAP のコスト運用に使う](finops-agent/README.md) |
| Amazon Quick | ファイルを使う AI アシスタント・レポートを生成する | **データソース**（S3 Access Points 経由でナレッジベース化） | GA | [Amazon Quick を FSx for ONTAP のデータソースにする](quick/README.md) |
| Amazon Bedrock Knowledge Base | RAG・生成 AI にナレッジを供給する | **データソース**（S3 Access Points 経由。実装で検証済み） | GA | [Bedrock Knowledge Base のデータソースに FSx for ONTAP を使う](bedrock-knowledge-base/README.md) |
| AWS Continuum for penetration testing（旧称 AWS Security Agent） | アプリのセキュリティを検証する（Continuum の一部） | **アプリ経由**（FSx for ONTAP を使うアプリのコードのみ。管理面は見ない） | 機能ごとに異なる（2026-11-04 確認、2026-12-01 の告知を追記）。侵入テスト: GA / コード脆弱性: GA（2026-10-22〜） / 継続的な侵入テストと脅威モデリング: GA（2026-12-01 告知、15 リージョン） / コードスキャンと設計レビュー: 2026-11-04 時点で Preview、2026-12-01 の告知には記載なし | [AWS Continuum for penetration testing（旧称 AWS Security Agent）はアプリを検証し、FSx for ONTAP の設定は検証しない](security-agent/README.md) |
| AWS Transform | コード・ワークロードを移行・変換する | **移行先**（移行先ストレージに FSx for ONTAP を選択可） | GA | [移行の項へ](#aws-transform-の既存ページへの集約) |
| AI Modernization Flow（以降 AIMF） | AI エージェントに決められた段階でアプリケーションコードを移行させるワークフロー | **アプリ移行の相棒**（マネージド AWS エージェントではなく、アプリのコードを移すワークフロー。データ側をこのリポジトリが受け持つ） | サンプル（aws-samples、2026-10 確認） | [AI Modernization Flow はアプリ側を移し、このリポジトリがデータ側を受け持つ](ai-modernization-flow/README.md) |
| Amazon Bedrock Managed Agents (OpenAI) | OpenAI harness ベースのエージェント runtime | 直接の接点は薄い（AgentCore 上の runtime） | Limited Preview | _対象外_ |
| Kiro シリーズ（IDE / CLI / Web / Mobile / Crew） | ソフトウェア開発エージェントと個人向けエージェント | **MCP / Knowledge**（NFS／SMB、S3 Access Points、ONTAP REST、Bedrock Knowledge Base） | サーフェスごとに異なる（2026-12-19 確認） | [Kiro シリーズから FSx for ONTAP のデータを使う](kiro/README.md) |

**「関わり方」の 6 類型**:

- **監視対象** — エージェントが FSx for ONTAP の稼働・コストを外から観測する。FSx for ONTAP はエージェントの調査対象で、データソースではない
- **データソース** — FSx for ONTAP 上のファイルをエージェントが読み、ナレッジベースにする。S3 Access Points 経由で成立する
- **MCP / Knowledge** — エージェントが、ファイル、S3 Access Points、ONTAP REST API、ローカル／Bedrock の索引をツールとして呼ぶ。Kiro シリーズが該当する
- **アプリ経由** — FSx for ONTAP を使うアプリのコードや設計だけが対象で、ストレージ管理面には届かない
- **移行先** — 移行の宛先として FSx for ONTAP を選ぶ。運用に重ねる対象ではない
- **アプリ移行の相棒** — マネージドな AWS エージェントではなく、アプリのコードを移すワークフロー。アプリ側を相棒が移し、そのデータを FSx for ONTAP でどう扱うかをこのリポジトリが受け持つ。AIMF が該当する

AI Modernization Flow（AIMF）は、既存の 5 類型のどれにもきれいに当てはまりません。AWS Transform は「移行先」ですが、AIMF が移すのはアプリケーションの**コード**で、FSx for ONTAP はそのデータ側の相手方です。しかも AIMF はマネージドな AWS エージェントではなく、Kiro / Claude Code を実行基盤にする MIT-0 のワークフローです。そのため、既存の 5 類型とは別の関係として「アプリ移行の相棒」を 1 つ加え、AIMF をそこに置きます。詳細は [AIMF の位置づけページ](ai-modernization-flow/README.md)にあります。

**収録欄の表記**:

- `_未追加_` — このジャンルで深掘りページを書く対象だが、まだ書いていない
- `_対象外_` — 存在は記録するが、現時点では FSx for ONTAP との接点が薄く、深掘りページを設けない
- 「移行の項へ」— このジャンル内に新規ページを作らず、既存の移行ドキュメントへ繋ぐ（後述）

**エージェントの基盤系は、データ経路に直接関わる Bedrock Knowledge Bases と、AgentCore・AWS Context・AWS Agent Registry などの実行・統治基盤に分けて扱います。** Bedrock Knowledge Bases はデータソースとして上の表に残し、実行・統治基盤は独立した表や個別ページで扱います。Kiro Crew はクライアントと実行基盤の両面を持つため、Kiro シリーズのページで実行場所と Knowledge を分けて扱います。

---

## やりたいことから選ぶ入口

**エージェントによって使える場面が違います。** 手元の状況から、どのエージェントのページを先に読むかを決めます。

| 手元にあるもの | 先に読むエージェント | 理由 |
|---|---|---|
| **本番稼働中で、インシデント対応を速くしたい** | [AWS Ops Agent（旧称 AWS DevOps Agent）](devops-agent/README.md) | インシデント検知・原因分析・予防が用途。CloudWatch アラームを起点に動く |
| **コストの異常を追い、最適化したい** | [AWS FinOps Agent](finops-agent/README.md) | コストの継続監視と異常調査が用途 |
| **FSx for ONTAP 上のファイルをレポート・分析に使いたい** | [Amazon Quick](quick/README.md) | S3 Access Points 経由でファイルをナレッジベース化できる |
| **FSx for ONTAP 上のファイルを RAG・生成 AI のナレッジにしたい** | [Amazon Bedrock Knowledge Bases](bedrock-knowledge-base/README.md) | S3 Access Points 経由でデータソースにできる。実装で検証済み |
| **Kiro IDE／CLI／Web／Crew からファイルや RAG を使いたい** | [Kiro シリーズ](kiro/README.md) | 実行場所ごとに、ファイルマウント、MCP、ローカル Knowledge、Bedrock Knowledge Base を選ぶ |
| **VMware / サーバーを移行し、移行先を FSx for ONTAP にしたい** | [移行ドキュメント](#aws-transform-の既存ページへの集約) | 移行の知見は既存ページにある |
| **アプリのセキュリティを継続検証したい** | [AWS Continuum for penetration testing（旧称 AWS Security Agent）](security-agent/README.md) | オンデマンド侵入テストが用途。ストレージの設定は検証しない |
| **アプリのコードを規律あるワークフローで移行し、データは FSx for ONTAP に置いたままにしたい** | [AI Modernization Flow](ai-modernization-flow/README.md) | アプリ側を AIMF が移し、データ / ストレージ側をこのリポジトリが受け持つ分担 |

各エージェントの詳細な適合判断は、それぞれのページにあります。

---

## AWS Transform の既存ページへの集約

AWS Transform と FSx for ONTAP の関係（移行先ストレージ種別としての対応、Finalize の物理容量、コンテナ化のスコープ）は、このジャンルで新しく書かず、**既存の移行ドキュメントへ繋ぎます。** 同じ内容を 2 か所に置くと片方が古くなるためです。

| 知りたいこと | 読むページ |
|---|---|
| AWS Transform が FSx for ONTAP をサポートした範囲と状態 | [直近のアップデート — AWS Transform が FSx for ONTAP をサポート](../reference/recent-updates.md#aws-transform-が-fsx-for-ontap-をサポートga-2026-08) |
| Finalize で物理容量が最大になる工程 | [AWS Transform の Finalize は後片付けではなく、物理容量が最大になる工程](../playbooks/03-migrate/notes/atx-finalize-flexclone-capacity.md) |
| コンテナ化と永続ストレージの関係 | [コンテナから FSx for ONTAP をデータストアにできるか](../reference/decision-trees/container-datastore-selection.md) |
| 移行の実装（Spoke リポジトリ） | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) |

---

## 新しいエージェントを足すとき

1. `docs/ja/ai-agents/<agent-slug>/README.md` を作る（`devops-agent/` を雛形にする）
2. H1 の直下に一言サマリ（何をするエージェントで、FSx for ONTAP とどう関わるか）を 1 行置く
3. ページ冒頭に「仕様は出典付き / 適合判断は未検証」の但し書きを置く
4. 上の「収録エージェント」表の `_未追加_` を実リンクに置き換え、「関わり方」を 6 類型のどれかで書く。提供状態と版は、変動が速い場合は `current-status.md` に分ける
5. **未検証の数値（しきい値・上限・価格）を焼き込まない。** 出典が付けられない数値は「どの指標を見るか」の観点に留める
6. 命名規約（初出は Amazon FSx for NetApp ONTAP、以降 FSx for ONTAP）を守る
7. `make audit` `make links` `make lint` を通す

**細目が増えたら、`<agent-slug>/README.md` と同階層に `<slug>.md` を足します。** observability のような `notes/` 分割が要るほど育った段階で、ディレクトリ構造を見直します。

---

## 関連

- [ナビゲーションガイド](../navigation.md)
- [知見の分類ポリシー](../evidence-policy.md)
- [テーマ軸で探す](../navigation.md#テーマ軸--domains) — FSx for ONTAP そのものの知見

---

[🏠 リポジトリトップ](../../../README.md)
