# Domain — 性能 (Performance)

---

スループット設計、レイテンシ、キャッシュ、共有帯域の挙動を扱います。数値は必ず測定環境とセットで読んでください。

---

## 読む順序

**手元に「思ったより遅い」という数字があるなら、チューニングの前に切り分けです。**

| 順 | 読むもの | 何が分かるか |
|---|---|---|
| 1 | [手元のスループット値は何を測ったのかを判定する](../../reference/decision-trees/measured-throughput-triage.md) | 4 か所ある上限のどこに当たっているか。**当たっている場所によって打つ手が正反対になります** |
| 2 | [スループットを上げる手段の比較](../../reference/comparison/throughput-levers.md) | 6 つの手段の効く量とコストの向き。**最も大きく動いたのは追加料金のない手段でした** |
| 3 | [単一接続で測った値はストレージの性能ではない](notes/a-single-connection-measures-the-client.md) | 実測値と、その全測定条件 |
| 4 | [性能実測の所在マップ](../../reference/performance-evidence-map.md) | プロトコル・論点ごとに、どの Spoke のどの文書に結果があるか。性能値は書かず所在だけを索引 |

**性能要件をこれから書くなら、3 を先に読んでください。** 「MB/s」だけの要件は決まりません。

---

## このモジュールが扱う問い

| # | 問い | ノート |
|---|---|---|
| 1 | スループットはどこで決まり、どこで共有されるか | [スループットは 1 つの設定値では決まらない](notes/where-throughput-is-determined-and-shared.md) |
| 2 | プロトコル間で帯域をどう分け合うか | [プロトコル間で帯域はどう分け合われるか](notes/what-you-cannot-read-from-cloudwatch.md#プロトコル間での帯域の分け合い方) |
| 3 | レイテンシのテール（p99）をどう見るか | [ボリュームの操作時間メトリクスから p99 は出せない](notes/what-you-cannot-read-from-cloudwatch.md) |
| 4 | キャッシュが効くワークロードの条件は何か | [キャッシュが効く条件](notes/what-you-cannot-read-from-cloudwatch.md#キャッシュが効く条件) |
| 5 | ベンチマークをどう設計すれば再現できるか | [再現できるベンチマークの条件](notes/what-you-cannot-read-from-cloudwatch.md#再現できるベンチマークの条件) |
| 6 | 手元で測った値は何を測っているのか | [単一接続で測った値はストレージの性能ではない](notes/a-single-connection-measures-the-client.md) |
| 7 | 同じ構成で測った値が振れるのはなぜか | [45% の幅の正体](notes/a-single-connection-measures-the-client.md#45-の幅の正体) |
| 8 | スループットを上げる手段はどれを先に試すか | [スループットを上げる手段の比較](../../reference/comparison/throughput-levers.md) |
| 9 | 1 ディレクトリに置けるファイル数と、大きいディレクトリの列挙コストはどう決まるか | [ディレクトリ 1 つの大きさにはファイル数と別の上限がある](notes/directory-size-is-capped-separately-from-file-count.md) |
| 10 | FlexGroup はどこで負荷を分散し、作成後に何が動かないか | [FlexGroup は新しいファイルを作るときに分散し、置いた後は動かさない](notes/flexgroup-balances-at-file-creation-not-afterward.md) |
| 11 | QoS バーストのデフォルト値は FSx for ONTAP で変更できるか | [QoS バーストのデフォルト値はユーザーが変更できる](notes/qos-burst-defaults-are-user-modifiable.md) |
| 12 | QoS の上限とバーストはどのワークロードに効き、上限を設ける他の手段とどう選び分けるか | [QoS の上限とバーストは、どのワークロードに効くのか](notes/qos-ceiling-burst-use-cases.md) |
| 13 | FlexCache で読めるのに書けないとき、どこを見るか。無認証ピアはなぜ解除できないか | [FlexCache で「読めるのに書けない」ときに最初に見るところ](notes/flexcache-origin-permissions-and-peering-constraints.md) |
| 14 | 分析用のクローンを別の SVM に置くと、本番への影響は減るか。QoS の上限はどこまで戻すか | [分析用のクローンは SVM を分けても本番と同じファイルサーバーを使う](notes/clone-analytics-isolation-and-qos.md) |
| 14 | 第 3 世代はどのリージョンで作れて、上限はいくつか。公式の記載と実機は一致するか | [第 3 世代は確認した 7 リージョンのうち米国の 3 リージョンだけで作れた](notes/third-generation-file-systems-and-where-the-sources-disagree.md) |
| 15 | broadcast domain の MTU は変更できるか。世代と ONTAP の版で結果は変わるか | [第 1 世代では broadcast domain の MTU を REST と CLI のどちらでも変更できた](notes/broadcast-domain-mtu-can-be-changed-on-first-generation.md) |
| 16 | SMB の暗号化と署名を有効にすると性能はどれだけ下がるか。既定値はサービスでどう違うか | [SMB の暗号化と署名の有無による差はこの負荷で ±7% 以内だった](notes/smb-encryption-and-signing-cost-in-this-test.md) |
| 17 | 1 つのファイルへの I/O を測るとき、何が値を変えるか | [1 つのファイルへの I/O の値はファイルの数と直前の書き込みのキャッシュの扱いで変わる](notes/single-file-io-depends-on-file-count-and-prior-caching.md) |
| 18 | 階層化ポリシー All と FSx for Windows の HDD は、SSD と同じテストでどう違うか | [階層化ポリシー All のデータは読み取りの遅延の中央値が 25〜30 ms の水準になり、FSx for Windows の HDD は約 160 IOPS で止まった](notes/tiering-all-and-hdd-compared-with-ssd.md) |
| 19 | 階層化ポリシー None の FSx for ONTAP と FSx for Windows の SSD を、同じテストで比べるとどうなるか | [階層化ポリシー None の FSx for ONTAP は、同じ 21 本のテストで FSx for Windows の SSD より多くの IOPS を出し、書き込みキャッシュの直後の低下は出なかった](notes/tiering-none-and-windows-ssd-same-tests.md) |
| 20 | 遅い読み書きの遅延を、ディスク、容量プール、QoS の上限などの列に分けて読むには、どのコマンドを使うか | [遅い読み書きは、ONTAP の qos statistics volume latency show で、ディスク、容量プール、QoS の上限などの列に分けて読める](notes/layered-latency-triage-with-ontap-statistics.md) |
| 21 | 階層化ポリシー All のボリュームで、書き込みから 7 時間以上読んでも `CapacityPoolReadOperations` が 0 のままだった（1 回の観測）。読み取りが容量プール層から出ているかをどう見分けるか | [階層化ポリシー All のボリュームで、容量プールの読み取りが 7 時間以上 0 のままだった観測と、その読み方](notes/tiering-local-cache-hides-capacity-pool-reads.md) |
| 22 | SMB の性能が出ないとき、ONTAP 側のどの設定を読むか。macOS では何を疑うか | [SMB の性能が出ないときは、ONTAP 側で Large MTU、Multichannel、クレジットの 3 つを読み、macOS では署名と変更通知も疑う](notes/smb-server-options-for-throughput-and-mac-clients.md) |
| 23 | 1 つのボリュームに詰め込むか、ボリュームを分けるか FlexGroup にするか。ボリュームの論理データの上限はいくつか | [ボリュームのサイズ、論理データ、ファイル数、本数は別々の上限で、FlexVol の論理データの上限は ONTAP 9.19.1 で 1.25PB と表示された](notes/split-volumes-or-flexgroup-and-the-logical-data-limit.md) |
| 24 | EFS の IA・Archive、FSx for ONTAP の容量プール、S3 Standard を、同じ読み方で読むと時間はどう違うか。このリポジトリのどの測定どうしなら並べてよいか | [同じ 7 つの読み方で EFS の IA・Archive、FSx for ONTAP の容量プール、S3 Standard を読んだ時間は、読み方ごとに順序が入れ替わった](notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md) |
| 25 | Windows の 1 台から SMB、S3 Access Points、S3 Standard を同じサイズのファイルで読むと、1 回の読みの時間と MB/s はどう違うか。SMB の小さいファイルで、どのセルを比較から外すか | [Windows の 1 台から 8 KiB〜1 MiB のファイルを 1 つずつ初めて読むと、中央値は SMB が 6.2〜13.6 ms、S3 Access Points が 40.8〜49.9 ms、S3 Standard が 34.9〜77.7 ms だった](notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md) |

---

## FlexCache・チューニングの一次資料

| 読むもの | 何が分かるか |
|---|---|
| [FlexCache とストレージチューニングの NetApp／AWS 一次資料マップ](../../reference/netapp-primary-sources-map.md) | 設計・運用・構築で読む TR / ベストプラクティスへの導線。資料の結論は転記せず所在だけを索引 |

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
- [性能実測の所在マップ](../../reference/performance-evidence-map.md) — プロトコル・論点別に Spoke 横断で結果の所在を引く索引
- [可観測性](../observability/) — 性能の数値をどの経路で取るかの選定
- [比較マトリクス](../../reference/comparison/)
- [ナビゲーションガイド](../../navigation.md)
- [用語集](../../reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](README.md) | [English](../../../en/domains/performance/README.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
