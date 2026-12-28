---
title: バックアップコピーの月額は約 4.8 TB で常時起動の宛先より高くなり、10 TB のリストアは最小構成で下限 21 時間 42 分かかる試算になる
lifecycle: [design, operate]
domains: [data-protection, cost]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html
lang: ja
---

# Amazon FSx for NetApp ONTAP のバックアップコピーは、どの規模で常時起動の宛先より高くなるか？

約 4.8 TB で月額が逆転し、10 TB のリストアは下限 21 時間 42 分の試算です。

## このノートで学べること

- 東京から大阪へのバックアップコピーと、宛先ファイルシステムの常時起動の月額を、単価の取得日つきで比べた算術と、リストア所要時間の試算
- 復旧に使う全コマンド、IAM のポリシー例、CloudFormation のテンプレート、RTO の記入表、検証計画、復旧ランブックの骨、エラーの切り分け

## このノートが答えないこと

- 請求額と、`CopyBackup` のリージョン間転送料の請求内訳（未確認）
- 10 TB 以上のリストアの実測値と、別アカウントへのコピーの実測値

## 前提レベル

intermediate

## 本文

<a id="バックアップコピーの費用の算術と復旧の詳細"></a>
[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

---

### 結論

**バックアップコピーを持つ構成は、論理データ量が約 4.8 TB を超えると、宛先の Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のファイルシステムを常時起動する構成より月額が高くなります。** 前提は、Single-AZ 第 1 世代の最小スループット 128 MBps、日次バックアップ 30 世代、1 日の変更率 2% です。1 TB と 2 TB では、バックアップコピーのほうが安くなります。

**10 TB のリストアは、最小構成（128 MBps）で下限 21 時間 42 分です。** AWS が公開しているレートからの試算で、測った値ではありません。

このノートは、[バックアップコピーのノート](backup-copies-across-regions-and-accounts.md)が単価を載せない方針で省いている、費用の算術と復旧の詳細を記録します。**単価をここに載せる理由**は、判断の根拠になる算術を、入力の単価と取得日つきで再計算できる形に残すためです。載せる単価は現在の料金表ではありません。改定されるので、判断の前に [FSx for ONTAP の料金ページ](https://aws.amazon.com/fsx/netapp-ontap/pricing/)と [AWS Backup の料金ページ](https://aws.amazon.com/backup/pricing/)で現在値を確認してください。

> **区分**: `documented`。金額は、2026-08-29 に AWS Price List API から取得した単価（発効日 2026-07-01。転送の SKU は発効日 2026-06-01）からの計算で、導出値です。請求額でも測定値でもありません。リストアの所要時間は、AWS が公開しているレートからの試算です。コマンドは、2026-08-28（`CopyBackup` 経由）と 2026-08-29（AWS Backup 経由）に 1 回ずつ通した形で、実測は[バックアップコピーのノート](backup-copies-across-regions-and-accounts.md)にあります。**CloudFormation のテンプレートは、デプロイしていません。** 上限や最小値は、その検証の時点（2026-08-28、29）の AWS のドキュメントの記述です。

---

### 費用の算術

単価の取得結果、世代と規模による月額の差、転送料の順に並べます。

#### 単価の取得結果

2026-08-29 に AWS Price List API へ問い合わせた値です（発効日 2026-07-01）。元の記事は、東京と大阪が同額だったと記録しています（記事は「4 項目」と書き、表は 9 行です）。第 2 世代のスループットの単価は、2026-12-22 に Price List の一括ファイルを読み直すと、SKU が東京の一覧にだけあり、大阪の一覧では確認できませんでした。

| 課金対象 | 東京 / 大阪の単価 | 課金の性質 |
|---|---|---|
| SSD ストレージ（Single-AZ） | $0.150 / GB-月 | 確保した量 |
| SSD ストレージ（Multi-AZ） | $0.300 / GB-月 | 確保した量 |
| 容量プール Standard（Single-AZ） | $0.0238 / GB-月 | 消費した量 |
| 容量プール Standard（Multi-AZ） | $0.0476 / GB-月 | 消費した量 |
| バックアップストレージ | $0.050 / GB-月 | 消費した量（増分） |
| スループットキャパシティ（Single-AZ 第 1 世代） | $0.906 / MBps-月 | 確保した量 |
| スループットキャパシティ（Single-AZ 第 2 世代） | $2.013 / MBps-月（東京の値） | 確保した量 |
| 容量プールへの読み取りリクエスト | $0.00037 / 1,000 リクエスト | 消費した量 |
| 容量プールへの書き込みリクエスト | $0.0047 / 1,000 リクエスト | 消費した量 |

**AWS Backup を経由してもバックアップストレージの単価は変わりません。** FSx for ONTAP は AWS Backup が「完全に管理する」リソースタイプではないため、**ストレージ課金は AWS Backup ではなく FSx for ONTAP 側に出ます**（[Metering, costs, and billing for AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/metering-and-billing.html)）。したがって単価はネイティブ経路でも AWS Backup 経路でも $0.050 / GB-月です。**論理エアギャップボールト（LAG vault）を使う場合だけ、ストレージと転送のすべてが AWS Backup 側に出ます。**

#### バックアップストレージと容量プールの単価の比較

**$0.050 / GB-月は、Single-AZ の容量プール（$0.0238）の 2.1 倍です。** 言い換えると容量プールはバックアップストレージの **47.6%**、半額以下です。

AWS 自身も同じ比較を出しています。AWS Prescriptive Guidance は、フルマネージドのバックアップが $0.05 / GB-月であるのに対し、SnapVault を容量プールに向けた構成（SSD : 容量プール = 1 : 10）は $0.03221 / GB-月になると書いています（[Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html)、米国リージョンの例）。

> **この 47.6% は Single-AZ に限った話です。** Multi-AZ の容量プールは $0.0476 で、**バックアップストレージの 95.2% になり利点はほぼ消えます。** 「容量プールは半額以下」を Multi-AZ に持ち込むと見積もりを外します。

#### 最小構成の月額と世代による差

単価の表だけを読むと、容量プールが安いので宛先ファイルシステムを常時起動しても安いと読めますが、そうはなりません。確保課金の最小値が、常時起動側の最小金額を決めます。

| 制約 | 値 | 出典 |
|---|---|---|
| 最小 SSD 容量 | 1,024 GiB / HA ペア | [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| 最小スループットキャパシティ（第 1 世代） | 128 MBps | 同上 |
| 最小スループットキャパシティ（第 2 世代・1 HA ペア） | 384 MBps | 同上 |

Single-AZ・最小構成の月額は次のとおりです。

| 世代 | 内訳 | 最小構成の月額 |
|---|---|---|
| 第 1 世代（128 MBps） | 1,024 GiB × $0.150 + 128 MBps × $0.906 | $269.57 |
| 第 2 世代（384 MBps） | 1,024 GiB × $0.150 + 384 MBps × $2.013 | $926.59 |

**同じ「最小構成」でも世代で 3.4 倍違います。** 第 2 世代の最小スループットが 384 MBps で、その単価が第 1 世代の 2.2 倍だからです。**バックアップと DR の待機系という用途では第 1 世代を選びます**（下の「待機系に第 1 世代を選ぶ理由」）。

そして **`All` 階層化にしても、この最小金額の考慮は必要です。** メタデータは常に SSD に残るため、**最小 SSD 容量 1,024 GiB は確保したままになります。**

#### 規模による逆転と、逆転点 4.8 TB の式

**前提**: 日次バックアップ 30 世代、1 日の変更率 2%、重複排除・圧縮の効果は見込まない、Single-AZ 第 1 世代・最小スループット 128 MBps、大阪リージョンの上の単価。全 SSD 構成は SSD 使用率 80% の推奨に合わせて容量を取っています。

| 論理データ量 | バックアップコピー（宛先 FS なし） | 常時起動 + `All` 階層化 | 常時起動 + 全 SSD |
|---|---|---|---|
| 1 TB | $80 | $293 | $303 |
| 2 TB | $160 | $317 | $491 |
| 5 TB | $400 | $389 | $1,053 |
| 10 TB | $800 | $508 | $1,991 |
| 20 TB | $1,600 | $746 | $3,866 |
| 50 TB | $4,000 | $1,460 | $9,491 |

**逆転点は約 4.8 TB です（常時起動 + `All` 階層化との比較）。** 最小金額 $269.57 を、1 GB あたりの差（バックアップ 1.6 世代分 × $0.050 = $0.080 と、容量プール $0.0238 の差 $0.0562）で割った値です。

**逆転点の式（導出値）**: 逆転点 ≒ 最小金額 $269.57 ÷（バックアップ 1.6 世代分 × $0.050 − 容量プール $0.0238）です。括弧の中は、1 GB あたりの月額の差です。バックアップ側が $0.080（= 1.6 × $0.050）、容量プール側が $0.0238 で、差は $0.0562 になります。この式の結果が約 4.8 TB です。

**これが「RTO/RPO のために常時起動を選ぶ」ことの裏付けになります。** 4.8 TB を超える規模では、**常時起動の宛先ファイルシステムのほうが月額が下がり、同時に RPO 分単位・RTO 一桁分・切り戻し経路が付いてきます。** 復旧性を上げることが、ここでは月額の増加になりません。1 TB 規模では逆で、$80 と $293 の差は要件の差として説明する必要があります。

#### 待機系に第 1 世代を選ぶ理由

**バックアップと DR の待機系という用途では、第 1 世代で足ります。** 理由はスループットの刻みです。

|  | 第 1 世代 | 第 2 世代（1 HA ペア） |
|---|---|---|
| 選べるスループット | 128 / 256 / 512 / 1,024 / 2,048 MBps（東京・大阪の上限は 2,048） | 384 / 768 / 1,536 / 3,072 / 6,144 MBps |
| 最小スループットの月額 | 128 MBps × $0.906 = $115.97 | 384 MBps × $2.013 = $772.99 |

**待機系のスループットは本番の負荷ではなく、SnapMirror の転送量とフェイルオーバ直後の読み取りで決めます。** 第 2 世代はこの用途でも下限が 384 MBps になり、**スループットの行だけで 6.7 倍**になります。第 1 世代なら 128 MBps から始めて、必要になったら 256、512 と上げられます。

> **デプロイタイプは作成後に変更できません**（`documented`）。第 1 世代（`SINGLE_AZ_1`）から第 2 世代（`SINGLE_AZ_2`）へは、バックアップからのリストアか SnapMirror / AWS DataSync での移行になります。**待機系を作る前に世代を決めてください。**

#### スループット別の合計月額

上の逆転点（4.8 TB）は最小スループット 128 MBps を前提にした値です。**スループットを上げれば逆転点も上がります。** 用途に応じた組み合わせを並べます。

**前提**: Single-AZ 第 1 世代、`All` 階層化、SSD は最小の 1,024 GiB、東京・大阪の単価。バックアップコピー側は日次 30 世代・変更率 2%。容量プールのリクエスト課金は含みません。上の算術は、2026-12-22 に同じ単価から再計算して、一致を確認しました。

| 論理データ量 | 128 MBps | 256 MBps | 512 MBps | 1,024 MBps | 2,048 MBps | バックアップコピー |
|---|---|---|---|---|---|---|
| 1 TB | $293 | $409 | $641 | $1,105 | $2,033 | $80 |
| 5 TB | $389 | $505 | $736 | $1,200 | $2,128 | $400 |
| 10 TB | $508 | $624 | $855 | $1,319 | $2,247 | $800 |
| 20 TB | $746 | $862 | $1,093 | $1,557 | $2,485 | $1,600 |
| 50 TB | $1,460 | $1,576 | $1,807 | $2,271 | $3,199 | $4,000 |

太字はバックアップコピーより安い組み合わせです。**バックアップコピーの月額を下回る最大スループット**で言い換えると次のとおりです。

| 論理データ量 | バックアップコピーの月額 | その額を下回る最大スループット |
|---|---|---|
| 1〜2 TB | $80〜$160 | なし。 128 MBps でも常時起動のほうが高い |
| 5 TB | $400 | 128 MBps |
| 10 TB | $800 | 256 MBps |
| 20 TB | $1,600 | 1,024 MBps |
| 50 TB | $4,000 | 2,048 MBps（東京・大阪の第 1 世代の上限） |

**50 TB では、第 1 世代でリージョン内に取れる最大スループットを積んでも、バックアップコピーを持つより安いという結果になります。** 逆に 1〜2 TB では、どのスループットでもバックアップコピーが安く、そこは要件の差として説明する話になります。

#### 費用の見積りに入れていない項目

- 容量プールのリクエスト課金: 上の表には入れていません。単価は分かっていますが、SnapMirror が転送するバイト数からリクエスト数への換算を測っていないため、数字を作れません。`All` 階層化はすべての書き込みが容量プールに向かうので、書き込みリクエスト（$0.0047 / 1,000）は無視できない可能性があります
- リージョン間データ転送料: 経路によって扱いが違います。下の「リージョン間転送料の SKU と、無料と推論した誤り」に分けて書きました
- コピー元側のバックアップストレージ（退避先を増やしただけなので、元の費用は変わりません）
- CMK を使う場合の KMS リクエスト料
- SnapMirror のリージョン間転送料（SnapMirror は実測していません）

見積りを作るときは、変更率と世代数を自環境の実測に置き換えてください。変更率 2% は仮定で、測った値ではありません。単価も改定されます。上の数字は 2026-08-29 に取得した、2026-07-01 発効の値です。

#### リージョン間転送料の SKU と、無料と推論した誤り

**AWS Backup 経由のコピーには転送料の項目があります。** 東京から大阪へ **$0.09 / GB** です（Price List API の `AWSBackup`、`APN1-APN3-CrossRegion-WarmBytes-FSx`、2026-08-29 取得）。AWS Backup の料金ページは、Amazon FSx を含む Resource Group 3 について、**通常のボールトと論理エアギャップボールトで転送単価は同じ**としています。

**ネイティブの `CopyBackup` の転送料は、『未確認。適用される前提で見積もる』扱いです。** 「かからない可能性が高い」という見方は、次の理由で成り立ちません。

**成り立たない論拠**: バックアップは AWS 管理の S3 にあり、利用者の VPC を経由しないので、EC2 のようなリージョン間転送課金の対象にならない、という理屈です。 EBS スナップショットも同じく AWS 管理領域にあって VPC を経由しませんが、**クロスリージョンコピーには AWS Data Transfer の課金が発生します。** AWS Storage Blog は、EBS スナップショットのコピーで発生した転送料を Cost Explorer で追う手順を解説しており、**そこに出てくる使用タイプは `USW2-USE1-AWS-Out-Byte`、サービスは「EC2 - Other」、使用タイプグループは Data Transfer - Region to Region (Out)** です（[Effectively track AWS data transfer costs for cross-region Amazon EBS Snapshot Copy](https://aws.amazon.com/blogs/storage/effectively-track-aws-data-transfer-costs-for-cross-region-amazon-ebs-snapshot-copy/)）。

**「`AmazonFSx` の料金表に転送の項目が無い」という確認方法にも穴があります。** リージョン間転送は、発生元サービスの料金表ではなく `AWSDataTransfer` 側に載ります。 EBS の例がまさにそれで、EBS の料金表に「スナップショット転送」という項目は無いのに課金は発生します。

そして `AWSDataTransfer` には、**サービスを問わない汎用のリージョン間転送 SKU があります。**

| 方向 | 使用タイプ | 単価 |
|---|---|---|
| 東京 → 大阪（送出） | `APN1-APN3-AWS-Out-Bytes` | $0.09 / GB |
| 大阪 → 東京（受信） | `APN1-APN3-AWS-In-Bytes` | $0.00 / GB |

（Price List API、`AWSDataTransfer`、effective 2026-06-01、2026-08-29 取得）

**AWS Backup 側の Amazon FSx 向け SKU も同じ $0.09 / GB です。** 同一の転送単価が両方に現れているので、**根っこは同じ課金だと読むのが自然です。**

転送料について、元の記事の時点で言えたのは次の 3 点です。

| 論点 | 状態 |
|---|---|
| AWS Backup 経由のクロスリージョンコピーに転送料がかかる | 料金表に記載あり（$0.09 / GB、東京 → 大阪） |
| ネイティブ `CopyBackup` に転送料がかかるか | 『未確認。適用される前提で見積もる』。汎用の $0.09 / GB SKU が存在し、同型（EBS スナップショットコピー）では実際に課金される。請求内訳での確認はしていません |
| 「Amazon FSx の料金表に無いから無料」 | この推論は誤りです。 転送は `AWSDataTransfer` 側に載ります |

見積もりでは、初回フルコピーの容量 × $0.09 / GB を置いてください。 以降は増分なので、変更量 × $0.09 / GB です。10 TB の初回フルなら $900（導出値: 10,000 GB × $0.09）で、月額の話ではなく一度きりの費用です。確定させるには、小さいボリュームで 1 回コピーして Cost Explorer の `UsageType` を見るのが最短です。 この確認は、していません。

**転送料の請求先については、AWS の 2 つの記述が食い違っています。** FSx for ONTAP は AWS Backup が完全に管理するリソースタイプではないので、この差がそのまま効きます。

| 出典 | 記述 |
|---|---|
| [AWS Backup Developer Guide](https://docs.aws.amazon.com/aws-backup/latest/devguide/metering-and-billing.html) | 完全に管理されないリソースタイプでは、宛先アカウントに転送料が出る |
| [AWS Backup 料金ページ](https://aws.amazon.com/backup/pricing/) | 転送料はデータを送り出すアカウント（＝コピー元）に課金される |

**どちらが正しいかは、確認できていません。** クロスアカウント構成でコストの帰属を設計に織り込む場合は、**先に 1 回コピーして、どちらのアカウントに出るかを実際の請求で確かめてください。**

### リストア所要時間の試算

**元の検証で測った 13 分 21 秒（`CopyBackup` 経由）と 16 分 16 秒（AWS Backup 経由）は、9.4 MiB のボリュームの値です。** 参考値として扱ってください。AWS Backup と FSx for ONTAP のバックアップのリストア時間は、容量に比例して長くなります。

AWS はリストアのレートを公開しています（[Protecting your data with volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html) の Backup and restore performance）。

| 処理 | 大きいファイル中心 | 小さいファイル中心 |
|---|---|---|
| バックアップ作成 | 750 MBps | 100 MBps |
| リストア | 250 MBps | 100 MBps |

**この数値には 2 つの前提があります。** どちらも見積もりを長い側に振ります。

- **「複数の同時リストアを合わせて」の値です**（原文は across several concurrent restores）。単発 1 本がこのレートで走るとは書かれていません
- **バックアップとリストアは背景処理で、未使用のスループットキャパシティしか使いません。** つまり**スループットキャパシティがそのまま上限になります。** 128 MBps のファイルシステムで 250 MBps は出ません

この 2 点を入れて、`min(公開レート, スループットキャパシティ)` で試算します。**クライアント I/O がゼロという楽観的な前提での下限値**です。

| 論理データ量 | 128 MBps / 大きいファイル | 256 MBps 以上 / 大きいファイル | 小さいファイル中心（どのスループットでも） |
|---|---|---|---|
| 1 TB | 2 時間 10 分 | 1 時間 6 分 | 2 時間 46 分 |
| 5 TB | 10 時間 51 分 | 5 時間 33 分 | 13 時間 53 分 |
| 10 TB | 21 時間 42 分 | 11 時間 6 分 | 27 時間 46 分 |
| 20 TB | 43 時間 24 分 | 22 時間 13 分 | 55 時間 33 分 |
| 50 TB | 108 時間 30 分 | 55 時間 33 分 | 138 時間 53 分 |

**10 TB を最小構成（128 MBps）でリストアすると、下限で 21 時間 42 分（約 22 時間）です。** 小さいファイル中心なら 27 時間 46 分（約 28 時間）で、しかも**そこはスループットを上げても縮みません**（公開レートの 100 MBps が先に効くため）。50 TB では 4 日を超えます。

> **10 TB 以上の実測値は、公開情報の中に見つけられませんでした。** AWS のブログ、re:Post、ナレッジセンター、ドキュメントを探しましたが、**容量を明記したリストア所要時間の実測を公開している記事は見つかりませんでした。** 上の表は AWS 公開レートからの試算であり、**誰かが測った値ではありません。** 自環境で意味のある数字が要るなら、**本番相当の容量とファイル構成で 1 回測る**しかありません。

#### 第 1 世代で足りるという判断が覆る場合

**DR の待機系は第 1 世代で足りるという判断**（上の「待機系に第 1 世代を選ぶ理由」）は、**規模が大きいと逆になります。**

|  | 第 1 世代 | 第 2 世代 |
|---|---|---|
| 最小スループットの月額 | $115.97（128 MBps） | $772.99（384 MBps） |
| リストア中の読み取り | できません。 完了まで待ちます | できます（メタデータのロード後） |
| 10 TB で業務が再開できるまで | 21 時間 42 分（下限） | 6〜46 分（メタデータ 1〜7% のロード後、以降は背景でロード） |

メタデータはバックアップデータの **1〜7%**（ファイルサイズ次第で、小さいファイルほど多い）と記載されています。10 TB ならその 1〜7% だけ先に載せれば、**クライアントはマウントして読み始められます。** 未ロードのブロックへの初回アクセスは数十ミリ秒の遅延になり、以降は SSD にキャッシュされます。

**つまり、月額 $657 の差で 21 時間の停止が 30 分程度に変わる可能性があります。** 10 TB 以上のデータを持ち、RTO に時間単位の制約があるなら、**待機系にも第 2 世代を選ぶ判断が成立します。** 第 1 世代で足りるのは、**容量が小さい**か、**リストア完了まで待てる RTO** のどちらかが成り立つ場合です。

- 数 TB 以下、または RTO が日単位 → 第 1 世代
- 10 TB 以上で RTO が時間単位 → **第 2 世代のリストア中読み取りが効きます**
- どちらも SnapMirror より RTO は長い（宛先ボリュームが既にある構成には及びません）

2026-12-22 に AWS のドキュメントを読み直したところ、変わっていた点が 1 つあります。リストア中の読み取りができるのは、第 2 世代に加えて第 3 世代でした。上の表の第 2 世代の列は、2026-08-29 時点の記述です。

### IAM のポリシー例と CMK 使用時の追加の権限

コピーを要求する側は**コピー元リージョンのバックアップにアクセスできる必要があります**。公式ドキュメントの例に沿った最小形はこれです。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CopyBackupAcrossRegions",
      "Effect": "Allow",
      "Action": "fsx:CopyBackup",
      "Resource": "arn:aws:fsx:*:<自分のアカウント ID>:backup/*"
    },
    {
      "Sid": "DescribeAndRestore",
      "Effect": "Allow",
      "Action": [
        "fsx:DescribeBackups",
        "fsx:DescribeFileSystems",
        "fsx:DescribeStorageVirtualMachines",
        "fsx:DescribeVolumes",
        "fsx:CreateVolumeFromBackup",
        "fsx:TagResource"
      ],
      "Resource": "*"
    }
  ]
}
```

2 つ目のステートメントを `"Resource": "*"` にしているのは説明のための簡略形です。**本番では絞ってください。** `Describe*` 系はリソース単位の絞り込みが効かないものがありますが、`fsx:CreateVolumeFromBackup` はリストア先のファイルシステム / SVM の ARN で限定できます。宛先リージョンを固定したい場合は、`aws:RequestedRegion` の条件キーを使うのが素直です。

```json
{
  "Sid": "RestrictCopyDestination",
  "Effect": "Deny",
  "Action": "fsx:CopyBackup",
  "Resource": "*",
  "Condition": {
    "StringNotEquals": { "aws:RequestedRegion": ["ap-northeast-3"] }
  }
}
```

**データの所在に要件がある場合、この形のガードは IAM か SCP のどちらかに必ず置いてください。** 「意図しないリージョンへコピーしない」を運用ルールだけで担保するのは無理があります。

カスタマー管理キー（CMK）を使う場合、**宛先リージョンのキーに対する `kms:CreateGrant` / `kms:DescribeKey` などが追加で必要になります。この点は、元の検証が既定のキーを使ったため、確認していません。** CMK 前提で組む場合は、まず小さいボリュームで通してから本番に入れてください。

### 手順の全コマンド

東京（`ap-northeast-1`）から大阪（`ap-northeast-3`）へ通した順序です。手順 1 から 2 が平常時、手順 3 から 6 が復旧時、手順 7 から 8 が検証後の確認と片付けです。

#### 置き換える値

以下のコマンドはこの表の値だけを差し替えれば動きます。

| プレースホルダ | 意味 | 取得方法 |
|---|---|---|
| `<SRC_REGION>` | コピー元リージョン | 例 `ap-northeast-1` |
| `<DST_REGION>` | コピー先リージョン | 例 `ap-northeast-3` |
| `<SRC_VOLUME_ID>` | バックアップを取る RW ボリューム | `aws fsx describe-volumes --region <SRC_REGION> --query 'Volumes[?OntapConfiguration.OntapVolumeType==`RW`].[VolumeId,Name]' --output table` |
| `<SRC_BACKUP_ID>` | コピーするバックアップ | 下の手順 1 の出力 |
| `<DST_SUBNET_ID>` | コピー先の FS を置くサブネット | `aws ec2 describe-subnets --region <DST_REGION> --query 'Subnets[].[SubnetId,AvailabilityZone,CidrBlock]' --output table` |
| `<DST_SG_ID>` | コピー先の FS に付けるセキュリティグループ | NFS / SMB を通す SG。クライアントと同じ SG を付けて自己参照許可でも足ります |
| `<DST_FS_ID>` | コピー先のファイルシステム | 手順 4 の出力 |
| `<DST_SVM_ID>` | リストア先の SVM | 手順 5 の出力 |
| `<DST_VOLUME_SIZE_BYTES>` | リストアボリュームのサイズ（バイト） | バックアップに入っているデータ量以上が必要です。元と同じにするのが安全で、元の `SizeInBytes` をそのまま使えます。1 GiB = `1073741824` |

サイズについて 2 点。**リストア先ファイルシステムの SSD 容量が、リストアするデータ量を超えている必要があります**（リストアされるデータはまず SSD に書かれます）。それと **FlexVol は 1 つの HA ペアの範囲を超えられません。** 大きなボリュームをリストアする場合、宛先ファイルシステムの SSD 容量と世代（第 2 世代 Single-AZ なら HA ペアを増やせます）を先に決めてください。

#### 1. バックアップを作る（既にあれば飛ばして構いません）

```bash
aws fsx create-backup \
  --region <SRC_REGION> \
  --volume-id <SRC_VOLUME_ID> \
  --tags Key=Name,Value=dr-source Key=Purpose,Value=cross-region-copy \
  --query 'Backup.{Id:BackupId,Life:Lifecycle}' --output table
```

`AVAILABLE` になるまで待ちます。

```bash
aws fsx describe-backups \
  --region <SRC_REGION> --backup-ids <SRC_BACKUP_ID> \
  --query 'Backups[0].{Life:Lifecycle,Pct:ProgressPercent}' --output table
```

#### 2. コピーの実行

**`--region` は宛先、`--source-region` はコピー元**です。ここが直感と逆になりやすいところです。コピーは宛先リージョンに対して要求します。

```bash
aws fsx copy-backup \
  --region <DST_REGION> \
  --source-backup-id <SRC_BACKUP_ID> \
  --source-region <SRC_REGION> \
  --copy-tags \
  --tags Key=Name,Value=dr-copy \
  --query 'Backup.{Id:BackupId,Life:Lifecycle,Src:SourceBackupId,SrcRegion:SourceBackupRegion}' \
  --output table
```

CMK を使う場合は `--kms-key-id <宛先リージョンのキー ARN>` を足します。**増分の条件が「同一 KMS キー」なので、途中でキーを変えると次のコピーがフルに戻ります。**

進行状況はこう見ます。

```bash
aws fsx describe-backups \
  --region <DST_REGION> --backup-ids <DST_BACKUP_ID> \
  --query 'Backups[0].{Life:Lifecycle,Pct:ProgressPercent}' --output table
```

`COPYING` → `AVAILABLE` になれば完了です。元の検証では、9.4 MiB のボリュームで 7 分 15 秒でした。

**平常時の運用としては、ここまでで完結します。** 以降の手順 3〜6 は、復旧が必要になったときに実行するものです。

#### 3. 【復旧時】世代の提供状況の確認

コピー先リージョンで**どのデプロイタイプが作れるか**を先に確認してください。第 1 世代（`SINGLE_AZ_1`）が作れれば最小スループットは 128 MBps ですが、第 2 世代しか選べないリージョンでは 384 MBps が最小になり、最小構成の月額が 3.4 倍になります（$926.59 ÷ $269.57。上の「最小構成の月額と世代による差」）。

```bash
# まず第 1 世代で試し、拒否されたら第 2 世代に切り替える方針が安全です
aws fsx describe-file-systems --region <DST_REGION> --query 'FileSystems[].OntapConfiguration.DeploymentType' --output text
```

大阪では `SINGLE_AZ_1` が作成できました（2026-08-28 実測）。**リージョンによって異なるので、復旧手順書を書く前に自分の宛先リージョンで確認してください。**

#### 4. 【復旧時】コピー先でのファイルシステム作成

> **ここから課金が始まります。** 最小構成でも大阪で時間あたり約 $0.37、消し忘れると月 $270 前後です（上の最小構成の月額 $269.57 からの導出値）。訓練や検証で実行する場合は、**先に手順 8 の削除コマンドを手元に開いておいてください。** 元の検証では、後片付けの途中で `delete-file-system` のオプション指定を間違え、コマンドが失敗しているのに 8 分間ポーリングしていました。

ここが RTO に乗る 20 分です。

```bash
aws fsx create-file-system \
  --region <DST_REGION> \
  --file-system-type ONTAP \
  --storage-capacity 1024 \
  --storage-type SSD \
  --subnet-ids <DST_SUBNET_ID> \
  --security-group-ids <DST_SG_ID> \
  --ontap-configuration '{
    "DeploymentType": "SINGLE_AZ_1",
    "ThroughputCapacity": 128,
    "PreferredSubnetId": "<DST_SUBNET_ID>"
  }' \
  --tags Key=Name,Value=dr-restore-target \
  --query 'FileSystem.{Id:FileSystemId,Life:Lifecycle}' --output table
```

SSD 1,024 GiB と 128 MBps は**第 1 世代の下限**です。リストアするデータ量がこれを超える場合は先に上げてください。リストアは SSD 層に書かれるので、**SSD が足りないとリストアが一時停止します**（空きができれば自動再開します）。

#### 5. 【復旧時】SVM の作成

```bash
aws fsx create-storage-virtual-machine \
  --region <DST_REGION> \
  --file-system-id <DST_FS_ID> \
  --name dr_svm \
  --root-volume-security-style UNIX \
  --query 'StorageVirtualMachine.{Id:StorageVirtualMachineId,Life:Lifecycle}' --output table
```

SMB を使う場合はここで AD 参加の構成が必要になります。**AD 参加を復旧手順に含めるなら、その分の時間と、宛先リージョンから AD ドメインコントローラーへ到達できることを別途確認してください。** 元の検証は NFS のみです。

#### 6. 【復旧時】リストアの実行

リストアは**必ず新規ボリューム**になります。既存ボリュームへの上書きという経路はありません。

```bash
aws fsx create-volume-from-backup \
  --region <DST_REGION> \
  --backup-id <DST_BACKUP_ID> \
  --name dr_restored \
  --ontap-configuration '{
    "StorageVirtualMachineId": "<DST_SVM_ID>",
    "JunctionPath": "/dr_restored",
    "SizeInBytes": <DST_VOLUME_SIZE_BYTES>,
    "OntapVolumeType": "RW",
    "TieringPolicy": { "Name": "NONE" }
  }' \
  --query 'Volume.{Id:VolumeId,Life:Lifecycle}' --output table
```

`TieringPolicy` を `NONE` にしているのは、**リストア直後の読み取りレイテンシを安定させたい場合の推奨**が公式ドキュメントにあるためです。データ全体が SSD に載ってからアクセスする前提の設定です。容量プールへ寄せたい場合は `AUTO` などに変えてください。

`CREATED` になるまで待ちます。元の検証では、9.4 MiB で 13 分 21 秒でした。

リストア後の性能に効く条件が 3 つあります。**リストアが遅い・アクセスが遅いときはここを見てください。**

| 条件 | 内容 |
|---|---|
| SSD 容量 | リストアされるデータはまず SSD 層に書かれます。空きが尽きるとリストアは一時停止し、空きができると自動再開します |
| 世代 | 第 2 世代はリストア中でも読み取りできます（メタデータのロード後）。第 1 世代は完了待ちです。元の検証は第 1 世代で、完了まで読めませんでした |
| 背景処理としての優先度 | バックアップとリストアはクライアント I/O より優先度の低い背景処理で、未使用のスループットキャパシティを使います。本番の I/O が張り付いている時間帯は進みが遅くなります |

3 つ目は運用の含意があります。**夜間バッチが動いている時間帯にバックアップを重ねると、どちらも遅くなる可能性があります。** バックアップウィンドウは業務のピークとずらしてください。

```bash
aws fsx describe-volumes \
  --region <DST_REGION> --volume-ids <DST_VOLUME_ID> \
  --query 'Volumes[0].{Life:Lifecycle,Type:OntapConfiguration.OntapVolumeType}' --output table
```

#### 7. 内容の照合

**ここを省略すると「リストアできた」とは言えません。** そして順序が大事です。**ハッシュはバックアップを取る前に取ってください。** 後から取ると、バックアップ以降に変更されたぶんが差分として出て、コピーの問題と区別できなくなります。

元の検証では、この順序を利用して、**バックアップ取得後に 2 MiB のファイルを追加**しました。リストア後のボリュームにそのファイルが存在しないことで、コピーが特定時点の像であることを確認しています。

```bash
# コピー元で（バックアップを取る前に実行しておく）
cd /mnt/src && find . -type f -exec sha256sum {} + | LC_ALL=C sort -k2 > /tmp/before.txt

# リストア先で
cd /mnt/restored && find . -type f -exec sha256sum {} + | LC_ALL=C sort -k2 > /tmp/after.txt
diff /tmp/before.txt /tmp/after.txt && echo "MATCH"
```

パーミッションとシンボリックリンクも見ます。

```bash
find . -mindepth 1 -printf "%y %m %s %p\n" | LC_ALL=C sort -k4
```

元の検証では、5 ファイルの sha256 がすべて一致し、`0640` のパーミッション、シンボリックリンクの向き先、UTF-8（日本語）ファイル名も保持されていました。

#### 8. 検証で作ったものの削除

**検証のつもりで作った宛先ファイルシステムを消し忘れると、月 $270 前後が積み上がります。** 順序があります。

```bash
# 1. ボリューム（最終バックアップを作らせない）
aws fsx delete-volume --region <DST_REGION> --volume-id <DST_VOLUME_ID> \
  --ontap-configuration '{"SkipFinalBackup":true}'

# 2. SVM（ボリュームが消えてから）
aws fsx delete-storage-virtual-machine --region <DST_REGION> \
  --storage-virtual-machine-id <DST_SVM_ID>

# 3. ファイルシステム（SVM が消えてから）
aws fsx delete-file-system --region <DST_REGION> --file-system-id <DST_FS_ID>

# 4. コピーしたバックアップ（不要なら）
aws fsx delete-backup --region <DST_REGION> --backup-id <DST_BACKUP_ID>
```

`SkipFinalBackup` を付けないと最終バックアップが作られ、**そのバックアップ自身が次の削除を阻害します。** 検証の途中で、これで詰まったことがあります。

そして**消えたことを API で確認してください。** 元の検証では、`delete-file-system` にサポートされないオプションを渡し、**コマンドが失敗していたのに 8 分間ポーリングしていました。** 応答を読まずに待つと、課金だけが進みます。

#### 5 行の変数で通す最短の形

ここまでの手順を、置き換える値だけまとめた形にしておきます。

```bash
# 環境に合わせて 5 行だけ書き換えます
export SRC_REGION=ap-northeast-1
export DST_REGION=ap-northeast-3
export SRC_VOLUME_ID=fsvol-0123456789abcdef0
export SRC_BACKUP_ID=backup-0123456789abcdef0
export DST_BACKUP_ID=   # コピー後に埋めます

# 1) バックアップを取る
aws fsx create-backup --region "$SRC_REGION" --volume-id "$SRC_VOLUME_ID" \
  --query 'Backup.BackupId' --output text

# 2) AVAILABLE を待つ
aws fsx describe-backups --region "$SRC_REGION" --backup-ids "$SRC_BACKUP_ID" \
  --query 'Backups[0].Lifecycle' --output text

# 3) 別リージョンへコピー（--region は宛先、--source-region はコピー元）
aws fsx copy-backup --region "$DST_REGION" \
  --source-backup-id "$SRC_BACKUP_ID" --source-region "$SRC_REGION" --copy-tags \
  --query 'Backup.BackupId' --output text

# 4) コピーの完了を確認
aws fsx describe-backups --region "$DST_REGION" --backup-ids "$DST_BACKUP_ID" \
  --query 'Backups[0].{Life:Lifecycle,Src:SourceBackupId,SrcRegion:SourceBackupRegion}' --output table
```

**手順 4 で `SourceBackupId` と `SourceBackupRegion` が入っていれば、コピーとして成立しています。** 平常時の準備はここまでです。

### CloudFormation のテンプレート

復旧時に 6 手順を手で打つのは、**1 人運用でも大規模でも現実的ではありません。** ここは宣言的に持てます。

**`AWS::FSx::Volume` には `BackupId` プロパティがあります**（「新しいボリュームを作るのに使うバックアップの ID」）。つまりファイルシステム、SVM、バックアップからのリストアまでを 1 つのテンプレートで書けます。

```yaml
Parameters:
  CopiedBackupId:
    Type: String
    Description: コピー先リージョンにあるバックアップの ID

Resources:
  DrFileSystem:
    Type: AWS::FSx::FileSystem
    Properties:
      FileSystemType: ONTAP
      StorageCapacity: 1024
      StorageType: SSD
      SubnetIds: [!Ref DrSubnetId]
      SecurityGroupIds: [!Ref DrSecurityGroupId]
      OntapConfiguration:
        DeploymentType: SINGLE_AZ_1
        ThroughputCapacity: 128
        PreferredSubnetId: !Ref DrSubnetId

  DrSvm:
    Type: AWS::FSx::StorageVirtualMachine
    Properties:
      FileSystemId: !Ref DrFileSystem
      Name: dr_svm
      RootVolumeSecurityStyle: UNIX

  DrRestoredVolume:
    Type: AWS::FSx::Volume
    Properties:
      Name: dr_restored
      VolumeType: ONTAP
      BackupId: !Ref CopiedBackupId
      OntapConfiguration:
        StorageVirtualMachineId: !Ref DrSvm
        JunctionPath: /dr_restored
        SizeInBytes: 1073741824
        OntapVolumeType: RW
        TieringPolicy:
          Name: NONE
```

**このテンプレートを、デプロイせずにコピー先リージョンに置いておくのが「コールドスタンバイ IaC」の形です。** 平常時の課金はゼロで、復旧時は `deploy` 1 回。RTO は「テンプレートのデプロイ時間」に集約され、手順の抜けが起きません。

**このテンプレートは、デプロイして検証していません**（CLI で同じ順序を通しただけです）。本番の復旧手順にする前に、必ず一度デプロイして所要時間を計ってください。デプロイ検証していない復旧テンプレートは、**復旧手順ではなく下書きです。**

### RTO の記入表、検証計画の型、復旧ランブックの骨

復旧の準備を、チームで埋める 3 つの表にしたものです。

#### RTO の記入表

元の検証で測ったのは、ファイルシステム作成の 20 分とリストアの 13 分だけです。**実際の RTO はこの合計ではありません。** 自分の環境で埋めてください。

| 工程 | 元の検証の実測 | 自環境 |
|---|---|---|
| 復旧の意思決定（検知から着手まで） | 未計測 |  |
| コピー先ファイルシステムの作成 | 約 20 分 |  |
| SVM の作成 | 数分 |  |
| AD 参加（SMB を使う場合） | 未実施 |  |
| バックアップからのリストア（`CREATED` まで） | 13 分 21 秒（9.4 MiB。10 TB・第 1 世代なら試算で約 22 時間） |  |
| エクスポートポリシー / 共有の再設定 | 未計測 |  |
| クライアントの再マウント・DNS 切り替え | 未計測 |  |
| 業務側の動作確認 | 未計測 |  |

**SMB を使っている場合、AD 参加が入ります。** 宛先リージョンから AD ドメインコントローラーへ到達できることを、平常時に確認しておいてください。ここは復旧の最中に気づくと詰みます。

#### 検証計画の型

チームで動かす場合は、この形で 1 枚にしておくと合意を取りやすくなります。

| 項目 | 埋める内容 | 元の検証の場合 |
|---|---|---|
| 確認したい問い | 「別リージョンへの退避が、宛先を常時持たずに成立するか」 | 同じ |
| 成功の基準 | リストア後のデータが一致し、RTO 内訳が全工程で埋まっていること | ハッシュ一致は達成。RTO 内訳は未完（AD・再マウント未計測） |
| 所要時間 | 小規模で全経路を通すのに半日、本番相当のデータ量で 1 日 | 検証は約 1.5 時間（後片付け込み） |
| 費用の上限 | 宛先ファイルシステムの稼働時間で決まります。上限を先に決める | 3 時間・$2 を上限に設定し、実費 $0.55 |
| 関係者 | ストレージ運用、業務側（リストア先の受け入れ確認）、統制・監査、ネットワーク（宛先 VPC / AD 到達性） | 記録なし |
| Go の基準 | RTO 実測が目標を下回る / 増分が確認できる / 失敗検知が動く | 未達（増分と検知が未確認） |
| No-Go の基準 | RPO が分単位で必要 / 切り戻し手順が必須 / FlexGroup が対象 | 記録なし |

**元の検証は、この基準では「Go」と言えません。** 増分性と失敗検知が未確認で、AD を含む RTO も埋まっていません。確かめたのは「経路が成立すること」までです。

#### 復旧ランブックの骨

判断点を明示しておくと、当日に迷いません。

| # | 判断・操作 | 分岐 |
|---|---|---|
| 1 | 復旧が必要か（本番リージョンの障害か、データ損失か） | データ損失のみなら同一リージョンのリストアで足ります。別リージョンへ行く必要はありません |
| 2 | どの世代から戻すか | コピー済みバックアップの `CreationTime` を確認。コピーが追いついているかもここで見ます |
| 3 | 宛先ファイルシステムを作る | テンプレートがあるなら `deploy`。ないなら手順 4〜5 |
| 4 | SMB を使うか | 使うなら AD 参加が必要。到達性の確認をここに入れます |
| 5 | リストアする | `Lifecycle` が `CREATED` になるまで待ちます。リストア中の `OntapVolumeType` は `DP` に見えます |
| 6 | 業務側で確認 | データの一致とアプリの起動。DB は整合性の確認が別途必要 |
| 7 | 元リージョンへ戻すか | バックアップコピーに切り戻し経路はありません。 復旧側で継続するか、逆向きにコピーし直す判断になります |

### エラーの切り分け

問題が起きたら、**どの層で止まっているか**を先に決めてください。層を間違えると、動いているものを疑い続けることになります。

| 層 | 確認対象 | 主な確認内容 |
|---|---|---|
| 1. コピー元 | バックアップ | `Lifecycle` が `AVAILABLE` か。ボリューム種別が `RW` か。FlexVol か |
| 2. 権限 | IAM / KMS | `fsx:CopyBackup` があるか。コピー元リージョンのバックアップに到達できるか。CMK なら宛先キーの権限 |
| 3. コピー | 宛先の `describe-backups` | `COPYING` か `AVAILABLE` か `FAILED` か。同時コピー数の上限に当たっていないか |
| 4. リストア | 宛先のボリューム | `Lifecycle`。SSD 容量が足りているか（不足で一時停止します） |
| 5. アクセス | クライアント | エクスポートポリシー、SG、SVM の NFS / SMB エンドポイント |

実際に見たメッセージと対処です。

| メッセージ | 層 | 対処 |
|---|---|---|
| `Backup <id> is being copied, can't be deleted` | 3 | コピー完了を待ちます。完了後も削除できるまで短い遅延があります |
| `Backup failed. Please delete the backup and try again.` | 1 | 理由を示しません。FlexGroup を疑い、FlexVol で対照を取ってください |
| `Volume with type DP is not backupable.` | 1 | SnapMirror の複製先です。バックアップは複製元で取ります |
| 同時コピー数の超過による拒否 | 3 | 1 ボリューム・1 宛先リージョン・1 KMS キーあたり 5 件、アカウント単位 1,000 件。完了を待って再試行します |
| `Unknown options: --ontap-configuration`（`delete-file-system`） | 該当なし | CLI のバージョン差です。応答を読んでください。 元の検証では、これで 8 分待ちました |

**コピーが途中で失敗したときに、宛先に不完全なバックアップが残るかは確認していません。** 失敗を意図的に起こす検証をしていないためです。自動化に組み込む場合は、`FAILED` の状態を検知して削除する処理を入れておくのが安全側です（FlexGroup の失敗で作られたバックアップは、元の検証の環境では `FAILED` として残り、削除できました）。

### 既存のバックアップ製品を評価する軸と、主系と従系の分け方

製品名ではなく、この軸で聞くと比較になります。

| 軸 | 具体的に確認すること |
|---|---|
| 保護の単位 | ボリューム全体か、ファイル / ディレクトリ単位か、アプリ整合性か |
| リストアの粒度 | 1 ファイルを戻せるか。ボリュームを丸ごと戻すしかないか |
| 別リージョン・別アカウントの経路 | 製品側の機能か、AWS Backup 経由か、自前のコピーか |
| リストア先の前提 | リストア先にファイルシステムが必要か。事前に用意しておく必要があるか |
| 保持ポリシーの管理場所 | 製品側か、AWS 側か。二重管理になっていないか |
| 監視と通知 | 失敗をどこで検知するか。既存の Observability 基盤に載るか |
| 料金の計上先 | 製品のライセンスか、AWS の使用量か、両方か |

**「二重管理になっていないか」が事故になりやすい箇所です。** FSx for ONTAP の自動バックアップと製品側のポリシーが別々に世代を持っていると、片方の保持設定を変えたときに、もう片方が意図しない世代数を抱えます。バックアップは 1 ボリューム 4,091 個が上限なので、上限側から逆算してください。

**そしてストレージが二重に計上されます。** 同じデータを製品側のリポジトリと FSx for ONTAP のバックアップの両方で保持すると、保持している世代のぶんだけ両方に課金されます。併用するなら、どちらを主系にするかを決めて**世代数で差をつける**のが素直です。

| 併用の形 | 主系 | 従系 |
|---|---|---|
| ファイル単位のリストアを重視 | 既存製品で長期・多世代 | FSx for ONTAP のバックアップは短期・少世代（直近の丸ごと退避用） |
| 別リージョンの退避を重視 | FSx for ONTAP のバックアップコピーで多世代 | 既存製品は本番リージョンのファイル単位のリストアに限定 |

どちらが正しいというものではなく、**リストア要求の 9 割がどちらの粒度で来るか**で決まります。過去のリストア依頼を数えるのが一番確実です。

### 用語のミニ辞典とオンプレミスの ONTAP との対応

FSx for ONTAP を初めて触る方向けに、このノートに出てくる用語だけをまとめます。すでにご存知の方は飛ばしてください。

| 用語 | 意味 | このノートでの関わり |
|---|---|---|
| ファイルシステム | FSx for ONTAP の課金・性能の単位。SSD 容量とスループットをここで確保します | 平常時にコピー先で持たなくてよくなったのがこれです |
| SVM（Storage Virtual Machine） | ファイルシステムの中の論理的なサーバー。NFS / SMB のエンドポイントと認証設定を持ちます | リストア先の指定に必要。ファイルシステムだけではリストアできません |
| ボリューム | データを置く単位。バックアップとリストアの単位でもあります | リストアすると新しいボリュームができます |
| junction path | ボリュームを SVM の名前空間のどこにぶら下げるか（例 `/dr_restored`）。NFS でマウントするパスになります | リストア時に指定します |
| FlexVol / FlexGroup | ボリュームの型。FlexVol は 1 つの集約に載る通常のボリューム、FlexGroup は複数に分散して大容量・高並列に対応します | FlexGroup はバックアップのコピーに非対応 |
| `RW` / `DP` | ボリューム種別。`RW` は読み書き可、`DP` は SnapMirror の複製先などに使う読み取り専用 | `DP` はバックアップ対象外。リストア中は一時的に `DP` に見えます |
| 階層化（tiering） | 使われないデータを SSD から安価な容量プールへ移す仕組み。`NONE` / `AUTO` / `SNAPSHOT_ONLY` など | リストア直後の読み取り性能に影響します |
| Snapshot とバックアップ | Snapshot は同じファイルシステム内。バックアップは外に出た独立したコピー | リージョンを越えられるのはバックアップ側だけです |

#### オンプレの ONTAP を運用されている方向けの対応

| ONTAP の概念 | 今回の機能との関係 |
|---|---|
| SnapMirror | 別機能です。クラスタ間ピアリングが必要で、宛先にファイルシステムが常時必要 |
| SnapVault | 別機能です。今回のバックアップコピーは ONTAP の SnapVault 関係を作るものではありません |
| クラスタピアリング | バックアップコピーには不要です。 ここが SnapMirror との運用上の大きな差になります |
| ONTAP CLI / REST からの操作 | バックアップコピーは AWS 側の機能で、ONTAP CLI には対応するコマンドがありません。 AWS CLI / API / コンソールから操作します |
| ボリューム上に残る痕跡 | バックアップはボリューム上に `backup-<backup-id>` という名前の Snapshot を残します |

### 周辺の 3 つの事実

- **AWS Backup は、FSx for ONTAP より先に、FSx for Windows File Server、FSx for OpenZFS、FSx for Lustre の別リージョン・別アカウントのコピーに対応していました。** この内容は、[AWS Backup extends Amazon FSx support to 5 additional AWS Regions and expands cross-Region and cross-account copy to 14 AWS Regions](https://aws.amazon.com/about-aws/whats-new/2026/04/backup-extends-fsx-support/)（What's New、2026 年 4 月）に書かれています。FSx for ONTAP は、その時点では対象外でした
- **AWS Storage Assessments は、隔離のレベルを費用の軸の 1 つとして扱います。** 移行前にデータ保護の費用を見積もるとき、通常のボールトか論理エアギャップボールトかを軸にします（[AWS Storage Blog](https://aws.amazon.com/blogs/storage/planning-data-protection-before-migration-how-aws-storage-assessments-model-backup-and-disaster-recovery-costs/)、英語）
- **バックアップの種別は、2 つの経路で違います。** `describe-backups` の `Type`（値の型は `BackupType`）は、FSx for ONTAP の `CopyBackup` でコピーしたバックアップが `USER_INITIATED`、AWS Backup 経由のバックアップが `AWS_BACKUP` です

### 日付つきで食い違う 2 つの記述: 宛先ボールトの暗号化キー

次の 2 つは、読んだ日が違い、突き合わせられていません。**どちらが正しいかは、確認できていません。**

| 日付 | 内容 | 出典 |
|---|---|---|
| 2026-08-29 | 宛先ボールトを既定のまま作った（キーは `alias/aws/backup`、`KeyManager: AWS`）のに、東京から大阪へのクロスリージョンコピー（同一アカウント）は成功した。ソースのファイルシステムも既定のキー（`aws/fsx`）だった | 実測（1 回） |
| 2026-12-22 | 現在のページは、ローカルボールトはカスタマー管理キー（CMK）だけに対応し、`aws/backup` には対応しないと書いている。キーは作成後に変更できない | [AWS Backup: Encryption for backups in AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/encryption.html)（読んだ日） |

2026-08-29 の成功と、2026-12-22 に読んだページの記述の関係は、分かっていません。ページの記述に従うなら、宛先ボールトは CMK で作る前提になります。別アカウントへのコピーについては、AWS 管理キーのキーポリシーを変更できないため、AWS 管理キーでは対象外と、同じページが書いています。元の記事（2026-08-29 の検証）も、同じページの同じ趣旨の記述を引いていました。別アカウントのコピーは実測していません。

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | [Price List の一括ファイル](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonFSx/current/ap-northeast-1/index.json)から、SSD、スループットキャパシティ、容量プール、バックアップストレージの単価を引き直す | 上の単価の表が、いまも同じか |
| 2 | 自環境の論理データ量、世代数、変更率で、逆転点の式を計算し直す | 自環境でのバックアップコピーと常時起動の月額の大小 |
| 3 | 小さいボリュームで 1 回コピーし、Cost Explorer の `UsageType` を見る | `CopyBackup` のリージョン間転送料が出るか、どのアカウントに出るか |

次のコマンドは、読み取りだけで、コピー先のバックアップのメタデータを確かめます。

```bash
aws fsx describe-backups --region <DST_REGION> --backup-ids <DST_BACKUP_ID>   --query 'Backups[0].{Life:Lifecycle,Type:Type,Src:SourceBackupId,SrcRegion:SourceBackupRegion}' --output table
```

### 期待結果

```text
Life が AVAILABLE、Src と SrcRegion にコピー元のバックアップ ID とリージョンが入る
```

この確認で分かるのは、コピーが成立したことだけです。費用、リストアの所要時間、請求の帰属は分かりません。

## Read next

[バックアップコピーだけで復旧できるか](backup-copies-across-regions-and-accounts.md)
