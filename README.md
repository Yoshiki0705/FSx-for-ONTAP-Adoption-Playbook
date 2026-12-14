# Amazon FSx for NetApp ONTAP — Adoption Playbook

FSx for ONTAP を採用するか、どう構成し、どう移し、どう運用するかを判断するための知見集です。知見ごとに、測定した環境と証拠の区分（[知見の分類ポリシー](docs/ja/evidence-policy.md)）を示します。

## 対象読者

- FSx for ONTAP の採用可否や構成を判断するアーキテクト
- 移行、構築、本番投入を計画する実装担当者
- 稼働後の性能、保護、セキュリティ、コストを管理する運用担当者

## 対象外

このリポジトリは、次の作業や判断を代行しません。

- 契約条件の策定や契約手続き
- ライセンス条件の解釈
- 価格の提示や見積書の発行
- SaaS ファイル共有サービスからの移行手順
- 個別環境での採用判断や調達判断
- 法務、コンプライアンス、規制上の最終判断

このリポジトリが扱うのは、公開情報に基づく判断材料と、構築者の観測や設計上の見解です。観測と見解は、文書に書かれた事実とは分けて書きます。

## 翻訳状況

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier 1 の初回案内は 8 言語、Tier 2 のモジュールハブは日本語と English で提供します。`notes/` と `checklists/` の本文は日本語を基本とし、一部を English に翻訳しています。日本語版が技術的な正典です。

## 本番投入前の確認

- [本番投入前レビュー](docs/ja/playbooks/04-build/checklists/pre-production-review.md) — 不可逆な設定と本番前に試す項目
- [保存時の暗号化は自動、転送時は方式ごとに条件が異なる](docs/ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) — 転送時暗号化と監査の責任境界

## はじめかた

| やりたいこと | ガイド | 所要時間 |
|---|---|---|
| FSx for ONTAP が自分の課題に合うか判断する | [どの AWS ファイルストレージかを決める](docs/ja/reference/decision-trees/file-storage-selection.md) | 10 分 |
| このリポジトリの歩き方を知る | [ナビゲーションガイド](docs/ja/navigation.md) | 3 分 |
| 知見の信頼度の見かたを知る | [知見の分類ポリシー](docs/ja/evidence-policy.md) | 5 分 |

<details>
<summary><strong>その他の入口</strong></summary>

| 状況 | 入口 |
|---|---|
| 移行方式を選ぶ | [移行方式 決定ツリー](docs/ja/reference/decision-trees/migration-method.md) |
| 上限値やクォータを確認する | [上限値・クォータ](docs/ja/reference/limits/) |
| 選択肢のトレードオフを比べる | [比較マトリクス](docs/ja/reference/comparison/) |
| 業種から読む順序を決める | [業種別リソースマップ](docs/ja/reference/industry-resource-map.md#業種から入ったときの読む順序) |
| ワークロードから最初に読むノートを決める | [ワークロード別の入口マップ](docs/ja/reference/workload-entry-map.md) |
| 性能の実測結果がどのリポジトリのどの文書にあるかを探す | [性能実測の所在マップ](docs/ja/reference/performance-evidence-map.md) |
| 知見を追加する | [CONTRIBUTING.md](CONTRIBUTING.md) |

</details>

> **読み方**: ファイルストレージの決定木は、適合しないと分かった時点で読むのをやめられます。
> 各モジュールの README は、そのモジュールが答える問いと、対応するノートの一覧です。
> 答えが未収録の問いは `_未追加_`（未追加）と表示されます。

<details>
<summary><strong>症状別の入口と収録内容</strong></summary>

### 症状からの引きかた

**「やりたいこと」ではなく「起きていること」から入る場合はこちらです。** 全体は
[決定木の索引](docs/ja/reference/decision-trees/) と [比較の索引](docs/ja/reference/comparison/) にあります。

| 起きていること | 引くもの |
|---|---|
| **請求が想定より高い** | [請求が想定より高いとき](docs/ja/reference/decision-trees/cost-higher-than-expected.md) — 確保で課金か消費で課金かが最初の分岐 |
| **スループットが出ない** | [手元のスループット値は何を測ったのかを判定する](docs/ja/reference/decision-trees/measured-throughput-triage.md) — 4 か所ある上限のどこに当たっているか |
| **設定を変えたいが順序が分からない** | [最適化で何をどの順に変えるか](docs/ja/reference/decision-trees/what-to-change-and-in-what-order.md) — 効果の大きさではなく戻せる順 |
| **テンプレートは成功したのに構成が完成しない** | [この設定はどこから作るか](docs/ja/reference/decision-trees/where-a-setting-is-created.md) — AWS の API で作れるものと ONTAP 側にしかないもの |
| **S3 Access Point 経由のリクエストが拒否される** | [S3 Access Point 経由のリクエストはどう判定されるか](docs/ja/reference/decision-trees/access-point-authorization.md) — 症状から落ちた段を逆引きする |
| **アクセスを絞りたいが手立てが多すぎる** | [アクセスを絞る手立ての比較](docs/ja/reference/comparison/access-restriction-options.md) — 手立ては 1 つの層に並んでいません |
| **棚卸しの値が判断に使えない** | [棚卸しの値をどこから取るかの比較](docs/ja/reference/comparison/inventory-sources.md) — 設定情報から作った一覧は実態と一致しません |
| **ONTAP 側の設定にどう届かせるか決まらない** | [ONTAP 側の設定に届く経路の比較](docs/ja/reference/comparison/ontap-configuration-routes.md) — どの経路でもテンプレートの管理外に出ます |
| **ボリュームの使用量を下げたい（アクセス頻度の低いファイルを S3 Glacier 系へ移したい）** | [アーカイブレス: S3 Glacier 系へ移して取り除くアーカイブ処理の用途と連携先](docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md)（取り込み処理は[取り込んだファイルの所有者・ACL・監査](docs/ja/domains/security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)） — 取り除いたファイルは元のパスで開けなくなり、戻しを待てるデータに限られます |

---

### いま読める知見

各ノートは「1 ファイル = 1 論点」で、**一次情報の出典**と**自分の環境で確かめる手順**を必ず含みます。証拠の区分は、各ノートの冒頭（frontmatter の `evidence`）にあります。表に出る ONTAP の用語（SVM、aggregate、LIF、igroup など）は[用語集](docs/ja/reference/glossary/)で確認できます。

| 知見 | 答えていること |
|---|---|
| [容量が余っていても書けなくなる](docs/ja/playbooks/01-assess/notes/counting-bytes-is-not-counting-files.md) | AWS の文書は、648 GiB 以上のボリュームの inode の数が既定で 21,251,126 個に頭打ちになると記載しています。2026-08-06 の観測では、1 TiB と 2 TiB のボリュームで inode の数が容量に比例し、頭打ちになっていませんでした。自環境の値を確認します |
| [高ファイル数のワークロードに合うかは名前空間の形で決まる](docs/ja/playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md) | 総ファイル数では決まりません。inode・最大ディレクトリ・操作の集中を別々に見積もります |
| [FSx for ONTAP の IDR は none のボリュームだけを報告する](docs/ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) | 非アクティブデータレポートで階層化の割合を読めるのは `none` のボリュームだけです。移行元で測れないときの SSD 容量の見積もり方を 4 つ比べます |
| [デプロイタイプは一度しか決められない](docs/ja/playbooks/02-design/notes/deployment-type-is-decided-once.md) | 可用性の選択がスケールアウトの上限も決めます。Multi-AZ は HA ペア 1 組で固定です |
| [ACL 保持は権限の問題であってツールの問題ではない](docs/ja/playbooks/03-migrate/notes/preserving-acls-during-migration.md) | 既定値のまま実行すると ACL が黙って落ち、それでも「成功」で終わります |
| [切り戻せる時点はクライアントが書き始めた瞬間に閉じる](docs/ja/playbooks/03-migrate/notes/where-the-rollback-window-closes.md) | 「切り替えを戻す」操作は存在しません。差分同期は共通 Snapshot に依存します |
| [IaC の境界は API の表面で決まる](docs/ja/playbooks/04-build/notes/what-iac-cannot-reach.md) | テンプレートが成功しても構成は完成しません。ONTAP レベルの設定は届きません |
| [本番投入前レビュー](docs/ja/playbooks/04-build/checklists/pre-production-review.md) | 不可逆な設定と、本番前に実際に試しておく項目のチェックリスト |
| [監視は平均値で失敗する](docs/ja/playbooks/05-operate/notes/monitoring-fails-on-averages.md) | 閾値より先に統計値を決める理由。待機系ノードが平均を引き下げます |
| [パッチ公開後 14 日以内にウィンドウがなければメンテナンスが実施される](docs/ja/playbooks/05-operate/notes/maintenance-cannot-be-deferred.md) | SSD の使用率が 90% を超えていると、パッチ適用の間、スループットが一時的に絞られます。Multi-AZ で route table に空きがなく route が欠けていると、パッチ適用の間、接続中のクライアントが切断されます |
| [階層化の既定値は作成方法で違う](docs/ja/playbooks/06-optimize/notes/tiering-defaults-differ-by-creation-method.md) | コンソールと IaC で既定のポリシーが違います。変更は戻せる順に試します |
| [Snapshot があることと復旧できることは別](docs/ja/domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md) | 仕組みごとに守れる障害が違います。Snapshot はボリュームと一緒に失われます |
| [SnapLock は有効化とロックが別](docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) | 不可逆な選択が 3 段あります。特権削除は満了後には使えません |
| [FSx for ONTAP S3 AP は「S3 として使える」わけではない](docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md) | AP の作成は同一アカウント・同一リージョンに限定されます。クロスアカウント利用は両アカウント側の許可が必要です |
| [AWS Transform の Finalize は後片付けではなく、物理容量が最大になる工程](docs/ja/playbooks/03-migrate/notes/atx-finalize-flexclone-capacity.md) | FlexClone のスプリットで移行データ 1 本分の物理容量が一時的に必要になります |
| [S3 Access Point は全リクエストを 1 つの ID で認可する](docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md) | 元の ACL は AI / RAG のパイプラインに引き継がれません |
| [アーカイブレス: 考え方と 2 つの処理、再利用できるコード](docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) | アーカイブしたデータの所在を、利用者が意識しなくてよくする考え方です。S3 Glacier 系へ移して取り除くアーカイブ処理と、S3 のデータをファイルとして取り込む取り込み処理（[権限と監査](docs/ja/domains/security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)）を、確認と承認の付いたコード [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) にしました。取り除いたファイルは元のパスで開けず、戻しを待ちます。使う前に、ノートで自分のデータがアーカイブ処理に適しているかを確かめてください。解説記事: [全体像](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-archive-verify-delete)、[アーカイブの実測](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-archive-verify-delete-measured)、[取り込みの実測](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-ingest-file-governance) |
| [S3 から取り込んだファイルの所有者は、Access Point に結び付けたユーザーになる](docs/ja/domains/security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) | 取り込み（バケットから Access Point への `CopyObject`）で NTFS ボリューム（WINDOWS タイプの Access Point）に作ったファイルは、取り込み先の親ディレクトリの ACL を継承します。Access Point に結び付けたユーザーが親に書き込めないと、取り込みは `AccessDenied` になります。ファイルごとの権限を取り込み時に指定する手段は、測定では見つかりませんでした。UNIX ボリュームは別の結果で、ノートに書いています。ONTAP の監査は、監査を有効にして、SACL（UNIX ボリュームでは NFSv4 の監査 ACE）を付けた場所の下の操作だけを記録します（付けない親の下では 0 件でした）。記録される主体は、NTFS ボリュームでは Access Point に結び付けたユーザーの SID、UNIX ボリュームでは数値の uid と gid で、どちらでも呼び出した IAM 側の主体は残りません。呼び出した主体は、Access Point に構成した CloudTrail の S3 データイベント（既定では記録されません）に残ります。2 つの記録に共通する項目は、キーと時刻だけです。S3 Glacier の復元を待つ取り込みは、実行が復元の完了を確認した時点で承認の有効期間（既定 24 時間）が過ぎていると、復元の料金を払ってもコピーされません。実行は既定で 30 分ごとに完了を確かめるので、復元が終わってから最大 1 間隔遅れて気づきます。測定は ONTAP 9.19.1P4D3、同じアカウントのバケットからの `CopyObject` で、ワークグループのローカルユーザー、AD のユーザー、Amazon Cognito でサインインした OIDC の呼び出し元（この 1 構成だけ）を含みます |
| [保存時の暗号化は自動、転送時は方式ごとに条件が異なる。監査ログには記録されない読み取りがある](docs/ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) | 1 つのオブジェクトで SMB の監査に記録されるのは、最初の読み取りと最初の書き込みだけです。2 回目以降の読み取りは残らないので、何回読んだかは監査ログから答えられません |
| [単一接続で測った値はストレージの性能ではない](docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md) | 単一の接続で測った値は、ストレージではなくクライアント側の上限に近い値になることがあります。当たっている上限が、EC2 のフロー単位の上限か、サービス側のクライアント単位のクォータかで、値の意味が変わります。値は S3-Burst-on-ONTAP-Files の実測からの引用で、このリポジトリでは再測定していません |
| [スループットは 1 つの設定値では決まらない](docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md) | 第 2 世代 Single-AZ は最大 12 HA ペアです。ブロックプロトコルを使うファイルシステムは 6 HA ペア以下です。FlexVol は 1 HA ペアの aggregate に配置されます |
| [ディレクトリ 1 つの大きさにはファイル数と別の上限がある](docs/ja/domains/performance/notes/directory-size-is-capped-separately-from-file-count.md) | NetApp の Technical Report（以下 TR）は、ONTAP 一般の値として、ディレクトリ 1 つの既定の大きさ 320 MB で、通常の名前なら 4,341,758 個、日本語名なら 2,129,918 個と記載します。FSx for ONTAP での挙動は未確認です |
| [FlexGroup は新しいファイルを作るときに分散し、置いた後は動かさない](docs/ja/domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md) | NetApp の TR は、ONTAP 一般では、置き場所が作成時に決まり、FlexVol から変換しても既存データは再配置されないと記載します。AWS は AWS DataSync での移行を推奨しています。TR の値は FSx for ONTAP では一部未確認です |
| [ボリュームの操作時間メトリクスから p99 は出せない](docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md) | read/write/metadata の時間合計 ÷ 回数合計は平均です。ほかの系列には別の統計と次元があります |
| [課金は「確保した量」と「使った量」に分かれる](docs/ja/domains/cost/notes/provisioned-versus-consumed.md) | 階層化には読み書きのリクエスト課金が伴います。重複排除は請求を下げません |
| [ボリュームのセキュリティスタイルが権限評価のモデルを決める](docs/ja/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) | ID マッピングを止めても NTFS スタイルの SMB アクセスは止まりません |
| [AD への依存は参加時ではなく生涯続く](docs/ja/domains/multiprotocol-identity/notes/ad-dependency-lasts-the-lifetime.md) | 資格情報の失効は平常時に無症状で、次のメンテナンスで顕在化します |
| [SMB を提供できない SVM がある](docs/ja/domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) | 原因は作成時期ではなく CIFS サーバーの削除です。ONTAP REST で作り直せば戻ります |
| [監査宛先の枯渇はアクセスを止める](docs/ja/domains/security-governance/notes/audit-log-space-and-client-access.md) | 止まるのは満杯になった瞬間ではなく、観測できない緩衝が吸収し切った時点です。書き込み失敗を直接示す EMS（`adt.dest.directory.full` など）は、利用者から参照できません |
| [ブロックプロトコルの選択肢は世代と HA ペア数で先に狭まる](docs/ja/domains/block-storage/notes/protocol-choice-is-bounded-before-you-choose.md) | NVMe/TCP は第 2 世代のみ。iSCSI と同じ LIF を使い、ポート 4420 は要件表に載っていません |
| [LUN の並べ方が決めているのは復旧の粒度](docs/ja/domains/block-storage/notes/lun-layout-decides-recovery-granularity.md) | 1 LUN 1 ボリュームは一律の推奨構成ではありません。`lun move` は無停止で WWID も変わりません |
| [容量は 3 か所で数えられる](docs/ja/domains/block-storage/notes/capacity-is-counted-in-three-places.md) | 1,024 GiB の確保で aggregate は 907 GiB。予約付き LUN は書き込み 0 でも容量を食います |
| [パスはフェイルオーバーの仕組みそのもの](docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md) | 手順どおりに作ると 1 LUN に 16 パス。接続スクリプトは冪等ではありません |
| [LUN の Snapshot は既定で crash-consistent](docs/ja/domains/block-storage/notes/a-snapshot-of-a-lun-is-crash-consistent.md) | application-consistent のフラグは記録用で、静止は別の仕組みが行います |
| [LUN と igroup は AWS の API の外側にある](docs/ja/domains/block-storage/notes/block-objects-are-outside-the-aws-api.md) | CloudFormation の Amazon FSx のリソースは 6 種のみ。ブロックは ONTAP 側にしかありません |
| [共有ブロックが設計を変える条件](docs/ja/domains/block-storage/notes/when-shared-block-changes-the-design.md) | 単独接続で足りるなら Amazon EBS が素直です。100 万 IOPS は 10 台を束ねた値です |
| [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](docs/ja/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) | GB 単価は Amazon EBS の方が低くなります。最小構成の月額は 83% がスループット容量です |
| [Kubernetes のブロック PV はボリューム数の上限に当たる](docs/ja/domains/block-storage/notes/kubernetes-block-volumes-and-the-volume-limit.md) | 詰まるのは容量ではなくボリューム数。ドライバの選択がその天井を決めます |

</details>

---

<details>
<summary><strong>🗺️ 2 軸ナビゲーション（クリックで展開）</strong></summary>

### ライフサイクル軸 — `playbooks/`

「いま自分はどのフェーズにいるか」から引く入口です。

| # | モジュール | 扱う問い |
|---|---|---|
| 01 | [`01-assess/`](docs/ja/playbooks/01-assess/) | 現行 NAS に何があり、何が移行の制約になるか |
| 02 | [`02-design/`](docs/ja/playbooks/02-design/) | どの構成・容量・スループット・保護方式を選ぶか |
| 03 | [`03-migrate/`](docs/ja/playbooks/03-migrate/) | どの方式で、どう切り替え、どう戻すか |
| 04 | [`04-build/`](docs/ja/playbooks/04-build/) | IaC・自動化・再現可能な構築をどう組むか |
| 05 | [`05-operate/`](docs/ja/playbooks/05-operate/) | 監視・容量・障害対応・変更管理をどう回すか |
| 06 | [`06-optimize/`](docs/ja/playbooks/06-optimize/) | 性能とコストをどこまで詰めるか |

### テーマ軸 — `domains/`

「この論点を調べたい」から引く入口です。ライフサイクル横断で参照されます。

| モジュール | 扱う問い |
|---|---|
| [`data-protection/`](docs/ja/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / バックアップ・ランサム対策 |
| [`data-utilization/`](docs/ja/domains/data-utilization/) | 分析・AI/RAG・S3 API 経由のデータ活用 |
| [`security-governance/`](docs/ja/domains/security-governance/) | 暗号化・監査・権限設計・規制対応の考え方 |
| [`performance/`](docs/ja/domains/performance/) | スループット設計・レイテンシ・キャッシュ・共有帯域 |
| [`cost/`](docs/ja/domains/cost/) | 容量・ティアリング・見積もりと実測の差分 |
| [`multiprotocol-identity/`](docs/ja/domains/multiprotocol-identity/) | NFS / SMB 共存・Active Directory 連携・ID マッピング |
| [`block-storage/`](docs/ja/domains/block-storage/) | iSCSI / NVMe-oF・LUN レイアウト・マルチパス・容量の数え方 |
| [`observability/`](docs/ja/domains/observability/) | 監視経路の選定・Harvest / Prometheus・データの所在 |
| [`client-access/`](docs/ja/domains/client-access/) | Windows / WSL2 / Mac 端末からの到達経路・マウント・端末側の資格情報 |

**AWS の AI エージェント（AWS Ops Agent ほか）を運用に重ねる観点は [AI エージェントのジャンル](docs/ja/ai-agents/) にまとめています。**

### 横断リファレンス — `reference/`

| ディレクトリ | 概要 |
|---|---|
| [`decision-trees/`](docs/ja/reference/decision-trees/) | 選択フローチャート（移行方式・保護方式・プロトコル） |
| [`comparison/`](docs/ja/reference/comparison/) | 選択肢の比較マトリクス（トレードオフを対称に記載） |
| [`limits/`](docs/ja/reference/limits/) | 上限値・クォータと、その出典・検証日 |
| [`glossary/`](docs/ja/reference/glossary/) | ONTAP / AWS 用語の対訳と定義 |
| [`fsx-ontap-fit-conditions.md`](docs/ja/reference/fsx-ontap-fit-conditions.md) | 利用者のエージェント向けの適合条件・適合しない条件と、根拠に使ってはいけないもの |
| [`file-protocol-resource-map.md`](docs/ja/reference/file-protocol-resource-map.md) | ファイルプロトコルの一次情報・公開 IaC の索引と、資料間の食い違い |
| [`block-storage-resource-map.md`](docs/ja/reference/block-storage-resource-map.md) | ブロックの一次情報・公開 IaC の索引と、資料間の食い違い |
| [`industry-resource-map.md`](docs/ja/reference/industry-resource-map.md) | 業種から入ったときの読む順序と、公開事例・実装パターン・設計ノートの横断索引 |
| [`cross-repo-index.md`](docs/ja/reference/cross-repo-index.md) | プロジェクト間の引用索引。どの主張をどのリポジトリから引いているか |

### ハンズオン開催 — `workshop-studio/`

| ディレクトリ | 概要 |
|---|---|
| [`workshop-studio/`](docs/ja/workshop-studio/) | AWS Workshop Studio の公開ワークショップを持ち時間に収めるための実測値と取捨選択 |

</details>

<details>
<summary><strong>📁 モジュールの共通構造（拡張のしかた）</strong></summary>

`playbooks/` と `domains/` の各モジュールは **同一の内部構造**を持ちます。新しいモジュールを足すときは `_template/` をコピーしてください。

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # モジュールのハブ
├── notes/             # 知見の最小単位。1 ファイル = 1 論点
│   └── <slug>.md      # YAML frontmatter 必須
└── checklists/        # 現場で使うチェックリスト
    └── <slug>.md
```

`notes/` の各ファイルは YAML frontmatter でメタデータを持ちます。これは AI エージェントと Web クローラーが構造として解釈できるようにするためです。

```yaml
---
title: SnapMirror の初期同期でスループットが出ない場合の切り分け
lifecycle: [migrate]          # playbooks 軸のタグ
domains: [performance]        # domains 軸のタグ
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # evidence: verified のとき必須
ontap_version: 9.17.1P7D1     # 検証時のバージョン（該当する場合）
region: ap-northeast-1        # 検証リージョン（該当する場合）
lang: ja
---
```

`evidence` の 4 段階は、読者が「どこまで信頼して使えるか」を判断するための区分です。詳細は [知見の分類ポリシー](docs/ja/evidence-policy.md) を参照してください。

</details>

<details>
<summary><strong>📚 事例の扱い（匿名化ポリシー）</strong></summary>

`case-studies/` には技術支援の現場で得た知見を載せますが、**公開できない情報は一切含めません**。

| 載せないもの | 代わりに書くもの |
|---|---|
| 企業名・組織名・部門名 | 業種と規模帯（例: 製造業 / 数百 TB 規模） |
| 具体的なホスト名・IP・アカウント ID | プレースホルダー（`10.0.x.x`、`123456789012`） |
| 実際の構成図そのまま | 論点が伝わる範囲に抽象化した構成 |
| 担当者名・レビュアー名 | 役割ベースの表記（例: ストレージ運用担当の観点） |
| サポートケース番号・内部チケット ID | 「ベンダーに確認済み（追跡中）」 |

事例は「何が問題で、どう判断し、結果どうなったか」を **一般化された教訓**として書きます。テンプレートは [`case-studies/_template/`](docs/ja/case-studies/_template/) にあります。公開前チェックは `make audit` で自動化されています。

</details>

<details>
<summary><strong>🌐 多言語ポリシー（8 言語）</strong></summary>

翻訳コストと鮮度を両立させるため、**3 ティア**に分けています。

| ティア | 対象 | 言語 |
|---|---|---|
| Tier 1 | ルート `README`、`docs/<lang>/` の主要ガイド | 8 言語すべて |
| Tier 2 | 各モジュールの `README` | 日本語 + English |
| Tier 3 | `notes/`、`checklists/` の個別ファイル | 日本語（English は任意） |

対応言語: 日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Tier 1 は **セクション構成と数が言語間で一致**していることを CI で検査します（`make i18n-check`）。翻訳しないもの: ファイルパス、コマンド、バッジ URL、アンカー ID、製品名・技術用語（ONTAP、SnapMirror、FlexCache、SnapLock、S3 Access Point など）。

</details>

<details>
<summary><strong>🤖 AI エージェント / クローラー向け</strong></summary>

このリポジトリは人間の読者と機械の読者の双方を想定しています。

| ファイル | 用途 |
|---|---|
| [`llms.txt`](llms.txt) | LLM 向けのリポジトリ全体マップ（[llmstxt.org](https://llmstxt.org/) 準拠） |
| [`AGENTS.md`](AGENTS.md) | コーディングエージェント向けの規約・禁止事項・検証手順 |
| `notes/*.md` の frontmatter | 機械可読なメタデータ（ライフサイクル / テーマ / 証跡レベル / 検証日） |
| [`reference/limits/`](docs/ja/reference/limits/) | 上限値を出典・検証日付きで構造化 |

**知見を引用する側への注意**: `evidence: hypothesis` や `field-observation` のノートは検証済みの事実ではありません。frontmatter の `evidence` を必ず確認してください。

</details>

<details>
<summary><strong>🔧 コントリビュート・ローカル検証</strong></summary>

```bash
make help          # 利用可能なターゲット一覧
make lint          # Markdown lint + frontmatter スキーマ検証
make i18n-check    # Tier 1 ドキュメントの言語間パリティ検査
make audit         # 公開前チェック（命名 / 中立性 / 個人情報 / 内部 ID）
make links         # リンク切れ検査
make all           # 上記すべて
```

Issue / Pull Request を歓迎します。執筆規約は [CONTRIBUTING.md](CONTRIBUTING.md)、
知見の分類基準は [知見の分類ポリシー](docs/ja/evidence-policy.md) を参照してください。

</details>

---

## 関連リポジトリ — 判断の場所と実装の場所

このリポジトリを **Hub**、下の表のリポジトリを **Spoke**（関連リポジトリ）と呼びます。**Hub は、どの構成を選ぶか、何が不可逆か、どの値がどの条件で測られたかを書きます。Spoke は、テンプレート、スクリプト、測定の生データ、配備の手順を持ちます。** 同じことを 2 か所に書くと片方だけが更新され、古い側が新しい側を上書きするため、役割を分けています。

**FSx for ONTAP を使うと決めて、実際に組む段階に入ったら、Spoke を読みます。** 組む前に、その構成でよいかを確かめたいときは、Hub に戻ります。下の表は、状況から読む Spoke を引きます。

**Spoke のコードは、配備する前に読み、コミットを固定してください。** 各 Spoke は別々に更新され、Hub は中身を保証しません。Hub からのリンクは既定ブランチ（`main`）を指すので、読んだ時点と配備する時点で内容が変わりえます。テンプレートと Lambda のコードを自分で読み、配備するコミットを決めて、同じコミットを取得します。Spoke のテンプレートは、配備した自分のアカウントの権限で、リソース（IAM ロールを含むことがあります）を作ります。作るものを配備の前に確かめます。コンテナイメージを使う Spoke は、その手順に従って、イメージの出所を確かめます。

**Hub が検査するのは、引用した主張が引用先に残っているかどうかだけです。** Hub が Spoke から引いた主張は、[引用索引](docs/ja/reference/cross-repo-index.md)の表に載せ、引用した文を特徴づける文字列が引用先のファイルにまだあるかを検査します。引用先のコードの安全性、正しさ、配備できることは、検査していません。

| 状況 | 読む Spoke | Spoke にあるもの |
|---|---|---|
| **正本は Amazon S3、利用は読み取り中心** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | この構成を採るかの決定木（5 分岐）と、**ファイルプロトコルの性能実測**、ブロック（iSCSI / NVMe/TCP）と S3 Access Points の実測。Hub の性能記述の多くは、ここからの引用です（[引用索引](docs/ja/reference/cross-repo-index.md)） |
| **S3 Access Point でデータを出し、サーバーレスで処理する** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | 処理パターンの実装、ファイルシステムに対する運用パターン、S3 Access Points 経由のレイテンシ実測。パターンの数は、そちらの README が正です。アーカイブレス（ファイルを S3 Glacier 系へ移し、整合性チェックと承認の後に取り除くアーカイブ処理と、S3 から取り込む取り込み処理）の再利用できるコードは [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) です。使う前に、Hub の[用途と連携先のノート](docs/ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md)で自分のデータがアーカイブ処理に適しているかを確かめます |
| **AI / RAG で使い、元の ACL を効かせたい** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | Amazon Bedrock と AWS CDK による実装。**権限を別の索引に再構成して検索時に判定する**形です（[単一 ID 認可の制約](docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md)を読んでから） |
| **散在するエッジ / IoT のデータを集めてから分析したい** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | ONTAP に集約してから S3 Access Point 経由で Bedrock / Athena / SageMaker。**IoT 固有の差分だけを持ちます。ストレージ層の選択は、Hub の文書を参照します。** |
| **ランサムウェア対策をどの層で持つか** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP、FPolicy による事象駆動の対応、SnapLock と Tamperproof Snapshot による不変性の設定、AWS Backup の論理エアギャップ ボールト、FlexClone と SnapMirror による復旧の手順、サードパーティ製品との統合 |
| **監視の経路を決めた** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | 監査ログ、EMS イベント、FPolicy のファイル操作を監視基盤へ転送する実装、メトリクスとアラートの実装、S3 Access Points 読み取りの階層別実測（[経路の比較](docs/ja/reference/comparison/observability-routes.md)で選んでから） |
| **分析基盤に載せる** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Databricks / Snowflake / Athena / Glue / EMR との統合 |
| **VMware から移す** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | Amazon EC2 と FSx for ONTAP への移行手順 |
| **ECS / EKS のコンテナのデータストアにする** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | ECS on EC2 の NFS/SMB マウント、EKS on EC2 の NetApp Trident 永続ボリューム、Fargate の S3 Access Points 経由の 5 構成と CloudFormation テンプレート。**ドライバ選択やボリューム数の上限といった一般的な ONTAP 知見は、Hub の文書を参照します。** |
| **データを FSx for ONTAP に置いたまま、アプリケーションをモダナイズする** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | データを FSx for ONTAP に残したままレガシーアプリケーションをモダナイズするパターン集（言語に依存しない範囲）。現在、実機で確認した実例は .NET の 1 本（Windows 上の .NET Framework から Linux 上の .NET への移行、一部サーバーレス）で、手順と CloudFormation テンプレートを提供します |
| **FSx for ONTAP の S3 Access Points を、クライアントツール（AWS CLI、rclone、Mountpoint for Amazon S3、MCP クライアント等）から使う** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | ツール別の手順、手動チェックリスト、互換性マトリクス、測定記録。**現状は確認前の雛形で、測定値はありません。** S3 Access Points の仕様と上限は、Hub の文書を参照します。 |

**両方を通す順序がある場合は、決定ツリー側に書いてあります。**
例として [ファイルストレージの決定木](docs/ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) は、
終端 5 から先を扱わないことと、Spoke の決定木へ渡す順序を明示しています。
[コンテナから FSx for ONTAP をデータストアにできるか](docs/ja/reference/decision-trees/container-datastore-selection.md) も同様に、
実行環境とドライバを決めたうえで、5 構成の実装を持つ Spoke へ渡します。

---

## 免責

本リポジトリは個人が整理した技術情報であり、所属組織の公式見解ではありません。
ガバナンスや規制対応に関する記述は**一般的な設計上の考慮事項**であり、法務・コンプライアンス上の判断ではありません。ベンチマーク値は記載された検証環境での実測であり、一般的なサービス上限や本番環境での再現を保証するものではありません。

本リポジトリの日本語版が技術的な正典です。他言語版は機械支援による翻訳で、公開前のネイティブレビューを経ていません。内容が食い違う場合は日本語版が優先します。誤りを見つけた場合は [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) でお知らせください。

## ライセンス

MIT — [LICENSE](LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](README.md) | [English](docs/en/README.md) | [한국어](docs/ko/README.md) | [简体中文](docs/zh-CN/README.md) | [繁體中文](docs/zh-TW/README.md) | [Français](docs/fr/README.md) | [Deutsch](docs/de/README.md) | [Español](docs/es/README.md)
<!-- lang-switcher:end -->
