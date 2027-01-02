# Domain — データ保護 (Data Protection)

---

Snapshot、SnapMirror、SnapLock、バックアップ、ランサムウェア対策を扱います。「保護している」ことと「復旧できる」ことは別の主張です。

---

## 最初に読むもの

**手元にある材料から、次に読む 1 ページを決めます。** 下の「扱う問い」は目次で、これは入口です。

| 手元にあるもの | 最初に読むもの | そこで分かること |
|---|---|---|
| **Snapshot は取っている** | [Snapshot があることと復旧できることは別](notes/snapshots-are-not-a-recovery-plan.md#守れる対象) | 仕組みごとに守れる障害が違います。**Snapshot はボリュームと一緒に失われます** |
| **別リージョン・別アカウントへ退避したい** | [バックアップコピーは復元するまでファイルシステムを持たない](notes/backup-copies-across-regions-and-accounts.md) | 退避先で何が存在し、何が存在しないか。**SnapMirror との選び分けもここです** |
| **ランサムウェア対策を求められている** | [SnapLock は有効化とロックが別](notes/snaplock-and-layered-ransomware-readiness.md) | **不可逆な選択が 3 段あります。** 特権削除は満了後には使えません |
| **アカウント侵害に備える隔離先を選びたい** | [AWS Backup の論理エアギャップボールトは隔離方式の 1 つ](notes/aws-backup-air-gapped-vault-as-isolation-option.md) | **ファイルシステムのキーとボールトのキーが先に決まります。** SnapLock、Tamperproof Snapshot、SnapVault との置き場所の違いもここです |
| **既存のバックアップ製品を使っている** | [第三者バックアップ製品が届く経路は AWS の API 側ではない](notes/third-party-backup-reaches-it-by-another-route.md) | **経路が違う場合があります。** 「非対応」と「書かれていない」の区別も要ります |
| **コンソールの SnapMirror やスナップショットポリシーを自動化したい** | [コンソールの SnapMirror とスナップショットポリシーは Amazon FSx API の操作で、2026-11-23 に公開された](notes/console-snapmirror-and-snapshot-policies-use-unpublished-api-operations.md) | **AWS CLI v2 2.42.2 以降、SDK、CloudFormation から使えます。** ONTAP で作った関係も API から読めます |
| **コンソールだけで SnapMirror をつなぎたい** | [コンソールの SnapMirror は、宛先側に SVM ピアがないと関係を作れない](notes/console-snapmirror-needs-the-svm-peer-on-the-destination-side.md) | **クラスターピア、SVM ピア、関係の順です。** 関係の作成には宛先側の SVM ピアが要り、片側から作ればもう一方は数分以内に現れました（2026-12-21、1 台のファイルシステム内）。パスフレーズのシークレットにはカスタマー管理の KMS キーが要ります |
| **アクセス頻度の低いファイルを S3 Glacier 系へ移してボリュームから取り除きたい** | [S3 Glacier 系へ移して取り除く用途と連携先](../data-utilization/notes/archive-use-cases-and-integrations.md) | 取り除いたファイルは Snapshot と SnapMirror の宛先に残り、**保持している間は容量が空きません。** 実測は実装の README の「実機の通しで確かめた挙動」の節にあります（[実装](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)）。削除の後も残るコピーの一覧は [Cyber-Resilience-Patterns のページ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/data-protection/deletion-requests-and-retained-copies.md)にあります |

---

## このモジュールが扱う問い

| # | 問い | ノート |
|---|---|---|
| 1 | Snapshot ポリシーをどう設計するか | [上限と保持期間から逆算する](notes/snapshots-are-not-a-recovery-plan.md#上限と保持期間) |
| 2 | SnapMirror で何が守られ、何が守られないか | [Snapshot があることと復旧できることは別](notes/snapshots-are-not-a-recovery-plan.md#守れる対象) |
| 3 | WORM / SnapLock をどう使い、何が不可逆か | [SnapLock は有効化とロックが別](notes/snaplock-and-layered-ransomware-readiness.md) |
| 4 | 復旧手順をどう検証するか | [復元を実際に試す手順](notes/snapshots-are-not-a-recovery-plan.md#自環境での確認手順) |
| 5 | ランサムウェア対策として何が有効か | [ランサムウェア対策は層で考える](notes/snaplock-and-layered-ransomware-readiness.md#層で考えるランサムウェア対策) |
| 6 | 別リージョン・別アカウントへどう退避するか | [バックアップコピーは復元するまでファイルシステムを持たない](notes/backup-copies-across-regions-and-accounts.md) |
| 7 | バックアップコピーと SnapMirror をどう選び分けるか | [SnapMirror との選び分け](notes/backup-copies-across-regions-and-accounts.md#snapmirror-との選び分け) |
| 8 | 複製先のデータを分析基盤に読ませられるか。SnapMirror を止める必要はあるか | [SnapMirror の宛先は break せずに S3 API で読める](../data-utilization/notes/serving-a-replication-destination-over-s3.md) |
| 9 | Snapshot をデータセットの「版」として使えるか | [版を Snapshot に載せるときの 3 つの落とし穴](../data-utilization/notes/dataset-versions-and-experiment-branches.md#版を-snapshot-に載せるときの-3-つの落とし穴) |
| 10 | 既存の第三者バックアップ製品をそのまま使えるか | [第三者バックアップ製品が届く経路は AWS の API 側ではない](notes/third-party-backup-reaches-it-by-another-route.md) |
| 11 | ベンダー資料の「対応」をどう読むか。列挙に無いことは非対応か | [明示的な除外と列挙の不在の区別](notes/third-party-backup-reaches-it-by-another-route.md#明示的な除外と列挙の不在の区別) |
| 12 | コンソールの SnapMirror やスナップショットポリシーは AWS CLI から使えるか | [追加された API 操作](notes/console-snapmirror-and-snapshot-policies-use-unpublished-api-operations.md#追加された-api-操作) |
| 13 | コンソールで SnapMirror をつなぐ手順と、断られる条件は何か | [作る順序](notes/console-snapmirror-needs-the-svm-peer-on-the-destination-side.md#作る順序) |
| 14 | オンプレミスの ONTAP や既存の FSx for ONTAP 利用者は、SnapMirror・スナップショット・クローンをどの場面で使い分けるか | [3 つの出発点と 6 組のパラメーター](notes/snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md) |
| 15 | FlexClone を作る窓口は何があり、開発・テスト・実験・復旧点の検証ごとに、どれから読み始めるか。クローンを消しても親を消せない期間はどう確認して解消するか | [FlexClone を作る 4 つの窓口と、ワークロード別の選び方](notes/flexclone-creation-routes-and-workloads.md) |
| 15 | AWS Backup の論理エアギャップボールトを隔離方式として選ぶとき、何が不可逆で何を先に決めるか | [4 つの隔離方式の置き場所と制約](notes/aws-backup-air-gapped-vault-as-isolation-option.md#4-つの隔離方式の置き場所と制約) |
| 16 | 新しく作ったボリュームの ARP/AI は既定で有効か | [新規ボリュームの ARP/AI は既定で無効だった](notes/new-volumes-start-with-arp-disabled-on-first-generation.md) |
| 17 | バックアップコピーは、どの規模で常時起動の宛先より高くなるか。10 TB のリストアは何時間かかるか | [バックアップコピーの月額は約 4.8 TB で常時起動の宛先より高くなる](notes/cross-region-backup-copy-cost-model-and-recovery-details.md) |
| 17 | アクセス頻度の低いファイルを S3 Glacier 系へ移して取り除いたとき、Snapshot、SnapMirror の宛先、バックアップに何が残り、どう戻すか | [S3 Glacier 系へ移して取り除く用途と連携先](../data-utilization/notes/archive-use-cases-and-integrations.md) |
| 18 | ARP/AI の検知だけをメールなどで通知できるか。検知をどう試すか | [ARP/AI の検知は callhome.arw.activity.seen で通知する](notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md)。通知が到達する範囲は [EMS 通知は優先サブネットの外へ直接は出ない](../observability/notes/ems-notifications-stay-in-the-preferred-subnet.md)。リレーを置かずに通知する形と、実際の検知を通した結果は [EMS を読みに行く Lambda による ARP/AI の検知の通知](../observability/notes/arp-detection-can-be-polled-from-any-subnet.md) |
| 19 | Snapshot を削除すると何が戻るか。autodelete はいつ動くか。`.snapshot` を見せる設定、隠す設定、アクセスを止める設定は何が違うか | [Snapshot の削除で戻る容量は事前に確かめられ、autodelete の volume トリガーは予約を超え、かつ使用率がしきい値に達すると動く](notes/snapshot-reclaimable-space-autodelete-and-visibility.md) |
| 20 | SnapMirror で転送するとき、重複排除と圧縮の削減は保たれるか。帯域はどう制限するか | [SnapMirror は送り元の削減を保って転送し、帯域の制限は 2 通りある](notes/snapmirror-keeps-source-savings-and-has-two-throttles.md) |

---

## 構成

| ディレクトリ | 内容 |
|---|---|
| [`notes/`](notes/) | 知見の最小単位。1 ファイル = 1 論点。frontmatter に `evidence` 区分を持ちます |

---

## 読み方

各ノートの frontmatter にある `evidence` を必ず確認してください。

| 区分 | 意味 |
|---|---|
| `verified` | 記載環境で著者が再現済み。`verified_on` に検証日 |
| `documented` | ベンダー / AWS 公式ドキュメントに記載あり。`source` に出典 |
| `field-observation` | 現場で一度観測。再現確認は未実施。一般化しないこと |
| `hypothesis` | 未検証の推論 |

判断基準の詳細は [知見の分類ポリシー](../../evidence-policy.md) を参照してください。

---

## 関連

- [ライフサイクル軸で探す](../../navigation.md#ライフサイクル軸--playbooks)
- [比較マトリクス](../../reference/comparison/)
- [ナビゲーションガイド](../../navigation.md)
- [用語集](../../reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](README.md) | [English](../../../en/domains/data-protection/README.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
