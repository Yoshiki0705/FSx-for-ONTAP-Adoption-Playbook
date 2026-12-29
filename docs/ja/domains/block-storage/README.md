# Domain — ブロックストレージ (Block Storage)

---

iSCSI と NVMe/TCP で LUN・namespace を提供するときの設計・構築・運用を扱います。ファイル共有と違い、**整合性とパスの面倒はホスト側の責任として残ります。** その分界線がこのモジュールの中心です。

**まず動かしたい場合は [ブロックストレージを 30 分で動かす手順](quickstart.md) から。** CloudFormation 1 本と ONTAP REST を使うシェル 3 本で、LUN 1 つに iSCSI でマルチパス接続する状態まで到達します（[`examples/block-storage/`](../../../../examples/block-storage/)）。

---

## 最初に読むもの

**手元にある材料から、次に読む 1 ページを決めます。** 下の「扱う問い」は目次で、これは入口です。

| 手元にあるもの | 最初に読むもの | そこで分かること |
|---|---|---|
| **数字**（公開ベンチマークの値、自分で測った値） | [公開ベンチマークの読み方](notes/when-shared-block-changes-the-design.md#公開ベンチマークの読み方) | その数字が**何台を束ねた合計なのか**。台数を伏せた値は 1 台の性能として読めません |
| **既存の構成**（いま Amazon EBS で回している） | [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](notes/when-ebs-stops-being-the-cheaper-answer.md) | 前提が崩れる条件。**GB 単価は Amazon EBS のほうが低いです。** 境目は台数ではありません |
| **決めなければならない選択**（プロトコル、LUN の並べ方） | [ブロックプロトコルと配置の決定ツリー](../../reference/decision-trees/block-protocol-and-layout.md) | **先に狭まっている制約。** 世代と HA ペア数が選択肢を減らしたあとに残るものだけを比べます |
| **ブロックのデータをファイルや S3 API で読みたい要件** | [LUN の中身はファイルプロトコルに現れない](notes/lun-contents-do-not-reach-file-protocols.md) | **境界を越えるにはホストを 1 台経由します。** FlexClone も `volume rehost` もこの境界を動かしません |

**動かして確かめたい場合はここではなく [30 分で動かす手順](quickstart.md) から。**

---

## このモジュールが扱う問い

| # | 問い | ノート |
|---|---|---|
| 1 | iSCSI と NVMe/TCP のどちらを選ぶか。何が選択肢を狭めるか | [ブロックプロトコルの選択肢は世代と HA ペア数で先に狭まる](notes/protocol-choice-is-bounded-before-you-choose.md) |
| 2 | LUN をボリュームにどう並べるか。1 LUN 1 ボリュームは正解か | [LUN の並べ方が決めているのは復旧の粒度](notes/lun-layout-decides-recovery-granularity.md) |
| 3 | ブロックのどこまでを IaC で作れるか | [LUN と igroup は AWS の API の外側にある](notes/block-objects-are-outside-the-aws-api.md) |
| 4 | 容量はどこで二重に数えられるか。書けなくなるとどうなるか | [容量は 3 か所で数えられる](notes/capacity-is-counted-in-three-places.md) |
| 5 | パスは何本必要で、誰が面倒を見るか | [パスはフェイルオーバーの仕組みそのもの](notes/paths-are-the-failover-mechanism.md) |
| 6 | LUN の Snapshot はどこまで戻せるか | [LUN の Snapshot は既定で crash-consistent](notes/a-snapshot-of-a-lun-is-crash-consistent.md) |
| 7 | EBS で足りる場合と、共有ブロックが設計を変える場合の境目はどこか | [共有ブロックが設計を変える条件](notes/when-shared-block-changes-the-design.md) |
| 8 | Kubernetes にブロックを供給するとどこが詰まるか | [Kubernetes のブロック PV はボリューム数の上限に当たる](notes/kubernetes-block-volumes-and-the-volume-limit.md) |
| 9 | ブロックの性能値をどう読み、どう測るか | [公開ベンチマークの読み方](notes/when-shared-block-changes-the-design.md#公開ベンチマークの読み方) |
| 10 | Multi-AZ で何が変わるか。ピアリング越しに届くか | [Multi-AZ が動かすのはアドレスではなくルート](notes/multi-az-moves-a-route-not-an-address.md) |
| 11 | フェイルオーバーで I/O は止まるか。iSCSI と NVMe/TCP で違うか | [パスはフェイルオーバーの仕組みそのもの](notes/paths-are-the-failover-mechanism.md#実測したフェイルオーバー) |
| 12 | igroup 以外にアクセス制御の手立てはあるか | [igroup の外側にある 2 つの制御](notes/igroups-are-not-the-only-access-control.md) |
| 13 | 複数 LUN にまたがる DB を止めずにバックアップできるか | [LUN に載せた DB は静止させずに復旧した](notes/a-database-on-luns-recovers-without-quiescing.md) |
| 14 | ブロックの監視で何が見えるか。LUN 単位で見られるか | [ブロックの監視で見えるものと見えないもの](notes/what-block-monitoring-shows.md) |
| 15 | セキュリティグループはどのポートを開ければよいか。要件表で足りるか | [NVMe/TCP は AWS 側の面から一貫して抜けている](notes/nvme-tcp-is-thin-on-the-aws-side.md) |
| 16 | Fibre Channel は使えるか | AWS のドキュメントが列挙するブロックプロトコルは iSCSI と NVMe/TCP の 2 つで、FC は列挙に現れません。使えないと明記されているのではなく、記載がない状態です（[用語集の FC の項](../../reference/glossary/README.md)、[プロトコルの選択](notes/protocol-choice-is-bounded-before-you-choose.md#結論)） |
| 17 | とりあえず動かして確かめたい | [ブロックストレージを 30 分で動かす手順](quickstart.md) |
| 18 | いま EBS で回している構成と費用を比べたい | [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](notes/when-ebs-stops-being-the-cheaper-answer.md) |
| 19 | LUN の中身を NFS / SMB / S3 API から読めるか | [LUN の中身はファイルプロトコルに現れない](notes/lun-contents-do-not-reach-file-protocols.md) |
| 20 | ボリュームを別の SVM へ移すと何が変わり、何が失われるか | [`volume rehost` が変えるのは所有 SVM だけで、中身は変わらない](notes/volume-rehost-changes-ownership-not-contents.md) |
| 21 | FlexClone のボリュームを別の SVM へ移せるか | **split が前提です。** 容量共有は失われますが、親を触らないという性質は残ります（[FlexClone との排他と split の考慮事項](notes/volume-rehost-changes-ownership-not-contents.md#flexclone-との排他と-split-の考慮事項)） |
| 22 | 本番に影響を与えずにブロックのデータを分析したい | [ブロックからファイルへ運ぶ経路の比較](../../reference/comparison/block-to-file-routes.md) |
| 23 | AZ 障害に備える 1 台のホストのブロックは、EBS のマルチ AZ ボリュームと FSx for ONTAP マルチ AZ のどちらか | [EBS マルチ AZ ボリュームと FSx for ONTAP マルチ AZ の使い分け](notes/ebs-multi-az-volumes-and-fsx-multi-az.md) |
| 24 | 使った容量に課金される EBS の `gp3a` で、1 台用のボリュームの費用はどう変わるか | [EBS の Adaptive Volumes と TRIM](notes/ebs-adaptive-volumes-and-trim.md) |

---

## 構成

| ディレクトリ | 内容 |
|---|---|
| [`notes/`](notes/) | 知見の最小単位。1 ファイル = 1 論点。frontmatter に `evidence` 区分を持ちます |
| [`quickstart.md`](quickstart.md) | 最小構成を動かす手順。実行可能な一式は [`examples/block-storage/`](../../../../examples/block-storage/) |
| [`checklists/`](checklists/) | 現場で使うチェックリスト。→ [iSCSI を本番に出す前の確認](checklists/iscsi-cutover.md) |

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

**このモジュールの `verified` は挙動の確認であって性能値ではありません。** 検証は 384 MBps の最小構成（Single-AZ と Multi-AZ の 2 環境）で行っており、スループットや IOPS の数値は取っていません。性能値の読み方は [公開ベンチマークの読み方](notes/when-shared-block-changes-the-design.md#公開ベンチマークの読み方) にあります。

**フェイルオーバーの秒数だけは例外です。** これは性能値ではなく可用性の挙動なので測りました（[実測したフェイルオーバー](notes/paths-are-the-failover-mechanism.md#実測したフェイルオーバー)）。測定条件はノート内に全部書いてあります。

---

## 関連

- [ブロックストレージ横断リソースマップ](../../reference/block-storage-resource-map.md) — AWS / NetApp の一次情報と公開 IaC の索引
- [ブロックプロトコルとレイアウトの決定木](../../reference/decision-trees/block-protocol-and-layout.md)
- [ブロックストレージの選択肢の比較](../../reference/comparison/block-storage-options.md)
- [ブロックからファイルへ運ぶ経路の比較](../../reference/comparison/block-to-file-routes.md) — ブロックのデータをファイルとして使う場合
- [Domain — マルチプロトコル・ID](../multiprotocol-identity/) — 宛先側のセキュリティスタイルと権限評価
- [ライフサイクル軸で探す](../../navigation.md#ライフサイクル軸--playbooks)
- [ナビゲーションガイド](../../navigation.md)
- [用語集](../../reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](README.md) | [English](../../../en/domains/block-storage/README.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
