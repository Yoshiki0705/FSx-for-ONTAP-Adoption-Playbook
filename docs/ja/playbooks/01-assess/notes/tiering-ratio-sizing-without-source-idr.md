---
title: FSx for ONTAP の非アクティブデータレポートは階層化ポリシー none のボリュームだけを報告する — 移行元で測れないときの階層化率の見積もり方
lifecycle: [assess, design, optimize]
domains: [cost, performance, observability]
evidence: verified
verified_on: 2026-12-14
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: ja
---

# FSx for ONTAP で非アクティブデータレポートを使い、階層化の割合を確認できるか？

一部だけ確認できます。Amazon FSx for NetApp ONTAP のアグリゲートは FabricPool として動いていて、非アクティブデータレポート（Inactive Data Reporting、以下 IDR）の値を読めます。ただし値が出るのは、階層化ポリシーが `none` で、31 日が過ぎた FlexVol ボリュームだけです。`auto` や `snapshot-only` のボリュームについて IDR は何も返しません。すでに容量プールへ移った割合は、IDR ではなく `volume show-footprint` か Amazon CloudWatch の階層別メトリクスで読みます。移行元の FAS / AFF で IDR を使えないときに、移行先の SSD 容量をサイジングする 4 つの方法も比べています。

## このノートで学べること

- FSx for ONTAP で IDR の値が返る条件と返らない条件（東京リージョンの実機で確認した結果）
- 階層化の割合を知るための 3 つの値（階層化できる量、すでに移った量、アグリゲート全体）の取り方
- 移行元の FAS / AFF で IDR を使えないときに、FSx for ONTAP の SSD 容量をどう見積もるか

## このノートが答えないこと

- 移行元の ONTAP で IDR を有効にする手順そのもの（[NetApp の手順](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html)を参照）
- 容量プールと SSD の単価と、それを使った費用の試算（[課金は確保量と消費量のどちらで決まるか](../../../domains/cost/notes/provisioned-versus-consumed.md)を参照）
- 重複排除・圧縮の削減率の見積もり

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 01 — 評価](../README.md)

> **Evidence**: `verified` — 2026-12-14、`ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、スループット容量 128 MBps、SSD 1,024 GiB、ONTAP 9.19.1P4D3 の 1 ファイルシステムで、ONTAP REST API を使って確認しました。IDR が実データの量を返すまでの 31 日間の経過（下の「31 日後の値の確認」）は、この日に始めた測定で、値が出るのは 2027-01-14 以降です。移行時のサイジングの方法は AWS と NetApp の文書に基づきます（各表に出典を付けています）。

---

### 結論

**階層化の割合として知りたい値は 3 つあり、FSx for ONTAP ではそれぞれ取り方が違います。**

| 知りたい値 | FSx for ONTAP での取り方 | 値が返る条件 |
|---|---|---|
| SSD に残っていて、階層化できるコールドデータの量 | IDR。ONTAP CLI の `volume show -fields performance-tier-inactive-user-data,performance-tier-inactive-user-data-percent` | 階層化ポリシーが `none` の FlexVol ボリュームで、31 日が過ぎたあと。`auto`・`snapshot-only`・`all` のボリュームには値が返らない |
| すでに容量プールへ移ったデータの量 | ONTAP CLI の `volume show-footprint`、または CloudWatch の `StorageUsed`（ディメンション `VolumeId` と `StorageTier`） | 階層化ポリシーを問わず返る |
| アグリゲート全体の非アクティブデータの量 | ONTAP REST API の `GET /api/storage/aggregates` の `space.block_storage.inactive_user_data` | 階層化ポリシーが `none` で、31 日が過ぎた FlexVol ボリュームの値の合計 |

**IDR が報告するのは「これから階層化できる量」で、「すでに階層化した量」ではありません。** NetApp の文書もこの区別を書いています。`auto` で動いているボリュームのコールド率を知りたいときは、IDR ではなく 2 行目の値と、その時間の推移を読みます。

**移行元で IDR を使えない場合の SSD 容量は、次の 4 つの方法のどれか、または組み合わせで見積もります。** 比較は「[移行元で測れないときの見積もり方](#移行元で測れないときの見積もり方)」の節にあります。

1. 移行元のファイルのアクセス時刻を集計する
2. 一部のデータを FSx for ONTAP へ移し、`none` のボリュームで IDR を 31 日後に読む
3. 階層化ポリシー `all` で移行し、移行後に `auto` へ変え、SSD へ戻る量を測る
4. SSD を多めに確保して始め、使用量を見てから減らす（第 2 世代と第 3 世代のファイルシステムだけ）

---

### 公開情報の調査範囲

2026-12-14 に次を調べました。**AWS の文書には、FSx for ONTAP で IDR を使う方法も、使えない旨も書かれていません。** FabricPool アグリゲートでの IDR の規則は NetApp の ONTAP 文書にあり、FSx for ONTAP で観測した動作はその規則と一致しました。

| 調べたもの | 結果 |
|---|---|
| FSx for ONTAP ユーザーガイドの PDF（全文を検索） | IDR、`performance-tier-inactive-user-data`、`show-footprint` の記載なし。「inactive」は inactive data compression の説明だけ |
| Amazon FSx API のモデル（botocore の開発ブランチ） | 非アクティブデータ・温度・コールドを表すフィールドなし |
| AWS Prescriptive Guidance「Deploying Amazon FSx for NetApp ONTAP in an enterprise environment」の PDF | 記載なし |
| AWS re:Post の Knowledge Center | 階層化ポリシーとしきい値の記事はあるが、IDR の記載なし |
| AWS Storage Blog「How to size an Amazon FSx for NetApp ONTAP file system」 | 移行元でホットとコールドの比率を調べる方法として、アクセスログとストレージ分析ツール、最終アクセス時刻、利用部門への聞き取り、FSx for ONTAP のパイロットの 4 つを挙げる。IDR は挙げていない |
| NetApp の ONTAP 文書と Knowledge Base | IDR の条件とブロック温度の仕組みを記載。条件は次の表に抜き出した |

NetApp の文書に書かれた、FabricPool アグリゲートでの IDR の規則は次のとおりです。

| 規則 | 出典 |
|---|---|
| FabricPool アグリゲートでは IDR が常に動いていて、`-is-inactive-data-reporting-enabled` は効かない | [NetApp: 非アクティブデータレポート](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html) |
| FabricPool のボリュームで IDR が報告するのは `none` のボリュームだけで、31 日以上アクセスのない量を返す。`all`・`snapshot-only`・`auto` は報告の対象外 | [NetApp: 非アクティブデータレポート](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html) |
| 期間に達するまで、値は `-` になる | [NetApp: 非アクティブデータレポート](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html) |
| クライアントの負荷がシステム資源の 90% を必要とすると、IDR は自動で止まり、クーリング日数が 0 に戻る | [NetApp: 非アクティブデータレポート](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html) |
| 書き込まれたブロックは hot として始まり、読まれないまま時間が過ぎるとコールドになる | [NetApp KB: How does FabricPool inactive data reporting work?](https://kb.netapp.com/on-prem/ontap/DM/FabricPool/FabricPool-KBs/How_does_FabricPool_inactive_data_reporting_work) |
| `volume move` で移したボリュームのブロックは、移動の完了日から冷え始める | [NetApp KB: Why data does not tier immediately after enabling FabricPool auto tiering policy on a volume migrated via volume move](https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/Why_data_does_not_tier_immediately_after_enabling_FabricPool_auto_tiering_policy_on_a_volume_migrated_via_volume_move) |

---

### 東京リージョンでの確認結果

確認に使ったのは、33 個のボリュームを持つ既存の検証用ファイルシステム 1 つです。値はすべて ONTAP REST API（`/api/private/cli/volume` と `/api/storage/aggregates`）で読みました。CLI の `volume show -fields ...` と同じ値です。

| # | 確認したこと | 結果 |
|---|---|---|
| 1 | アグリゲートの種類 | `aggr1` は FabricPool。クラウドストアの名前は `FSxFabricpoolObjectStore`、`tiering_fullness_threshold` は `50`。AWS の文書にある「SSD 使用率が 50% を超えるまで `auto` は階層化しない」というしきい値と同じ値 |
| 2 | アグリゲートの `is-inactive-data-reporting-enabled` | フィールドが返らない。`fsxadmin` で `inactive_data_reporting.enabled` を変更しようとすると HTTP 403（`not authorized for that command`） |
| 3 | `auto` のボリューム 6 個（2026-07-27 に作成した、31 日を過ぎたものを含む）と `snapshot-only` のボリューム | `performance-tier-inactive-user-data` のフィールドが返らない |
| 4 | `none` の FlexVol ボリューム（SVM のルートボリュームと、2026-10-12 に作成したボリューム） | 値が返る。1 つは 4,096 バイト、残りは 0 |
| 5 | `none` の FlexGroup ボリュームと FlexCache ボリューム | フィールドが返らない |
| 6 | この日に `none` で作成したボリューム | フィールドが返らない（NetApp の文書でいう `-` の状態） |
| 7 | 173 日前に作成した `snapshot-only` のボリュームを `none` に変更 | 変更から 2 分半後も値は返らない。確認後に元のポリシーへ戻した |
| 8 | アグリゲートの `space.block_storage.inactive_user_data` | 4,096 バイト。# 4 のボリュームの値の合計と一致 |
| 9 | 容量プールへ移った量。`snapshot-only` で 87.7 GB を使っているボリュームで、`volume show-footprint` の `volume-blocks-footprint-bin1` と CloudWatch の `StorageUsed`（`StorageTier=StandardCapacityPool`）を比較 | どちらも 1,488,797,696 バイトで一致。SSD 側は `bin0` が 32,538,243,072 バイト、CloudWatch（`StorageTier=SSD`）が 32,764,153,856 バイトで、CloudWatch のほうが 0.7% 大きい |

**# 3 から # 6 を合わせると、FSx for ONTAP の IDR は、NetApp の文書にある FabricPool の規則どおりに動いています。** 階層化ポリシーを `none` にした FlexVol ボリュームでしか IDR の値は読めません。`auto` で運用しているボリュームのコールド率を IDR で読む方法は、FSx for ONTAP にはありません。

「東京リージョンでの確認結果」の表の # 9 で使った、CloudWatch の `StorageTier` ディメンションでボリュームのデータがどちらの階層にあるかを読む方法は、[S3-Burst-on-ONTAP-Files の測定](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-cpool-read-operations-measured.md)でも、`all` のボリュームのデータが容量プールにあることの確認に使っています。その測定は置き場所の確認で、IDR は扱っていません。<!-- spoke-checked: storagetier -->

#### 31 日後の値の確認

IDR が実データの量を数えることを確かめるため、2026-12-14 17:01（日本時間）に次の測定を始めました。

| 項目 | 内容 |
|---|---|
| ボリューム | 階層化ポリシー `none`、セキュリティスタイル NTFS、20 GiB の FlexVol ボリューム |
| データ | 乱数で埋めた 128 MiB のファイルを 16 個（計 2 GiB）。重複排除と圧縮で縮まないようにした |
| 読み取り | 半分の 8 個（1 GiB）を、同じ VPC の Windows Server から SMB で毎日 1 回、全ブロックを 64 KiB 単位でランダムな順に、OS のキャッシュを通さずに読む。1 回目は 1 GiB を 27.5 秒で読んだ |
| 期待する値 | 31 日後に、`performance-tier-inactive-user-data` が約 1 GiB、割合が約 50%。値が出るのは 2027-01-14 以降 |

---

### IDR の値を移行の見積もりに使うときの注意

| 注意点 | 理由 |
|---|---|
| IDR の 31 日と、移行先で設定する cooling period をそろえて読む | `none` の IDR は 31 日で固定です。FSx for ONTAP の `auto` の cooling period は 2〜183 日で設定でき、既定は 31 日です。cooling period を 31 日以外にする予定なら、IDR の値はその日数でのコールド率ではありません |
| 移行したブロックは移行先で hot から始まる | ブロックは書き込まれた時点で hot になります。そのため、移行元の IDR が「60% がコールド」でも、`auto` の移行先で階層化が始まるのは cooling period が過ぎてからです。`volume move` については NetApp KB に記載があります。SnapMirror や AWS DataSync で書いたブロックに同じ規則が当たることは、公開文書で確認できていません |
| SSD 使用率が 50% 以下の間、`auto` は階層化しない | AWS の文書のしきい値です（# 1 の `tiering_fullness_threshold` と同じ値）。SSD を多めに確保すると、`auto` のボリュームは何も移さず、「すでに移った量」からコールド率を読めません |
| 高負荷で IDR が止まる | NetApp の文書によると、資源の 90% を使う負荷で IDR が止まり、日数が 0 に戻ります。移行元で測る場合は、測定期間の負荷も記録します |

この表の各行の出典は、「参照した一次情報」の表にあります（2026-12-14 に全文を確認）。SnapMirror と AWS DataSync については、同じ日に AWS と NetApp の文書を検索して、ブロック温度の扱いの記述を見つけられませんでした。

---

### 移行元で測れないときの見積もり方

NetApp の文書は、次の場合に移行元で IDR を使えないとしています。ONTAP 9.4 より前のリリース、ルートアグリゲート、シックプロビジョニングのボリュームを含むアグリゲート、ONTAP 9.7 より前の MetroCluster アグリゲート、Flash Pool と SnapLock のアグリゲートです。HDD アグリゲートでは ONTAP 9.6 以降で有効にできますが、既定では無効なので、有効にしてから 31 日を待つ必要があります。移行元が ONTAP 以外の NAS である場合や、移行元の設定変更の承認が取れない場合も、同じ状況になります。

そのときの見積もり方は 4 つあります。

| 方法 | 分かること | 必要な時間 | 制約 |
|---|---|---|---|
| A. 移行元のファイルのアクセス時刻を集計する | ファイル単位のホットとコールドの割合 | ファイル数に比例するスキャンの時間 | ファイル単位なので、一部のブロックだけ読まれるファイル（データベース、VM のイメージ）を表せない。アクセス時刻の更新を止めている環境、バックアップやウイルススキャンで更新される環境では、値がコールド率を表さない |
| B. 一部を FSx for ONTAP へ移し、`none` のボリュームで IDR を読む | ブロック単位のコールドの割合。FSx for ONTAP の階層化と同じ仕組みの値 | 移行後 31 日以上 | 選んだ一部が全体を代表するかは別に判断する。IDR の日数は 31 日で固定 |
| C. `all` で移行し、移行後に `auto` へ変える | SSD へ戻ってきた量。実際に読まれたデータの量 | 移行後、業務の 1 周期（月次の処理があるなら 1 か月以上） | 移行直後は読み取りが容量プールから返る。AWS の文書によると、容量プールのレイテンシは数十ミリ秒で、読み取りにリクエストの料金がかかる |
| D. SSD を多めに確保して始め、使用量を見て減らす | 実際の SSD 使用量 | 業務の 1 周期と、減らす操作の時間（数時間から数週間） | 第 2 世代と第 3 世代だけ。第 1 世代では SSD を減らせない。減らす操作の間は、元の容量と新しい容量の両方が課金される。SSD 使用率が 50% 以下なら `auto` は階層化しない |

方法ごとの補足です。

- **A**: NetApp XCP の File Analytics は、90 日アクセスのないファイルをコールドとして、件数とサイズを表示します（[NetApp XCP: Run a scan](https://docs.netapp.com/us-en/xcp/xcp-run-a-scan.html)）。90 日は FSx for ONTAP の cooling period の既定（31 日）と違うので、移行先で使う日数でも集計します。SMB の場合は、スキャンで atime を保持する設定を付けないとアクセス時刻のグラフが出ません（同じページに記載）。
- **B**: このノートの「31 日後の値の確認」と同じ手順です。データを `auto` ではなく `none` のボリュームに置くのは、`auto` のボリュームでは IDR の値が返らないためです（# 3）。
- **C**: AWS の文書は、`all` で移行する場合、ファイルのメタデータが常に SSD に残ることと、その量としてユーザーデータの 3〜7% を見込むことを書いています（[Migrating to FSx for ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html)）。`auto` に変えたあとにランダムに読まれたブロックは SSD に戻り、シーケンシャルに読まれたブロックは容量プールに残ります（[Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)）。SSD に戻った量は CloudWatch の `StorageUsed`（`StorageTier=SSD`）の推移で読めます。
- **D**: 減らす操作は、新しいアグリゲートへボリュームを 1 つずつ移す仕組みです。FlexClone ボリューム、シックプロビジョニングのボリューム、SnapLock ボリュームがあると減らせません（[Updating storage capacity and provisioned IOPS](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/increase-storage-capacity.html)）。

#### SSD 容量の見積もりに入れる項目

どの方法で割合を得ても、SSD 容量は次の項目の合計が使用率 80% 以下に収まるように確保します。80% は AWS の文書の推奨値です。

| 項目 | 見積もり方 | 出典 |
|---|---|---|
| ホットなデータ | 全データ × (1 − コールド率)。重複排除と圧縮のあとの量 | 上の A〜D |
| 容量プールに置くデータのメタデータ | 容量プールに置くデータの 3〜7%。AWS Storage Blog は、容量プールのデータ 10 GiB あたり SSD 1 GiB を勧めている | [Migrating to FSx for ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html)、[How to size an Amazon FSx for NetApp ONTAP file system](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) |
| 移行中の書き込みの一時置き場 | 新しいデータはまず SSD に書かれ、バックグラウンドの処理で容量プールへ移る。移行の書き込み速度が階層化の速度を上回ると SSD の使用量が増え続ける | [Migrating to FSx for ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html) |
| `auto` で移行する場合の全データ | 移行したブロックは hot から始まるので、cooling period が過ぎるまでは全データが SSD に残る | 上の「IDR の値を移行の見積もりに使うときの注意」 |

---

### 選び方

| 状況 | 合う方法 |
|---|---|
| 移行元が ONTAP 9.4 以降の SSD アグリゲートで、IDR の値がすでにある | 移行元の IDR。cooling period を 31 日以外にする予定なら A も使う |
| 移行元で設定を変えられないが、ファイルを読み取り専用でスキャンできる | A。データベースや VM のイメージは A では表せないので、そのボリュームだけ B か C |
| 移行までに 1 か月以上の余裕があり、代表的なデータを選べる | B |
| 移行の期限が近く、事前に測る時間がない | C。移行直後の読み取りの遅さと、リクエストの料金を受け入れられる場合 |
| 第 2 世代か第 3 世代を使い、SSD の一時的な増額を予算に入れられる | D。C と組み合わせると、`all` の移行中の一時置き場を D で確保できる |

---

### 測っていないこと

| 項目 | 理由 |
|---|---|
| 31 日後に IDR が返す値（上の「31 日後の値の確認」） | 時間。2026-12-14 に始めた測定で、値が出るのは 2027-01-14 以降 |
| 既存のボリュームを `none` に変えたあと、IDR の値が出るまでの日数（作成時と同じ 31 日か） | 時間。変更後 31 日以上を待つ必要がある |
| SnapMirror で移したブロックが移行先で hot から始まるか | 時間。確かめるには転送後 31 日以上を待つ必要がある |
| SSD 使用率が 50% を超えたときの `auto` の階層化の速度 | 範囲外。共有の検証用ファイルシステムの SSD を半分以上埋めると、同居する他の検証の階層化の挙動が変わる |
| 第 2 世代と第 3 世代での IDR の動作 | 範囲外。確認したのは第 1 世代だけ |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| IDR の条件、FabricPool のボリュームで `none` だけが報告されること、`-` の意味、90% の負荷で止まること、移行元で IDR を使えない条件 | [NetApp: 非アクティブデータレポートを使用して非アクティブな ONTAP データを分析します](https://docs.netapp.com/ja-jp/ontap/fabricpool/determine-data-inactive-reporting-task.html) |
| ブロック温度の仕組み、`volume show-footprint` で階層ごとの量を読めること | [NetApp KB: How does FabricPool inactive data reporting work?](https://kb.netapp.com/on-prem/ontap/DM/FabricPool/FabricPool-KBs/How_does_FabricPool_inactive_data_reporting_work) |
| `volume move` のあとは移動の完了日からブロックが冷え始めること | [NetApp KB: Why data does not tier immediately after enabling FabricPool auto tiering policy on a volume migrated via volume move](https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/Why_data_does_not_tier_immediately_after_enabling_FabricPool_auto_tiering_policy_on_a_volume_migrated_via_volume_move) |
| 階層化ポリシーの動作、SSD 使用率 50% / 80% / 90% / 98% のしきい値 | [AWS: Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) |
| `all` で移行するときのメタデータ 3〜7%、SSD 使用率 80% の推奨 | [AWS: Migrating to Amazon FSx for NetApp ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap.html) |
| 移行元のホットとコールドの比率を調べる 4 つの方法、容量プール 10 GiB あたり SSD 1 GiB | [AWS Storage Blog: How to size an Amazon FSx for NetApp ONTAP file system](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) |
| SSD を減らせる世代、減らす操作の仕組み・課金・所要時間・制約 | [AWS: Updating storage capacity and provisioned IOPS](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/increase-storage-capacity.html) |
| CloudWatch の `StorageUsed` の `StorageTier` ディメンション | [AWS: Monitoring with Amazon CloudWatch](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/monitoring-cloudwatch.html) |
| XCP File Analytics のコールドの定義（90 日、アクセス時刻） | [NetApp XCP: Run a scan](https://docs.netapp.com/us-en/xcp/xcp-run-a-scan.html) |

---

### 関連ドキュメント

- [Playbook 01 — 評価](../README.md) — このモジュールのハブ
- [階層化の既定値は作成方法で違う](../../06-optimize/notes/tiering-defaults-differ-by-creation-method.md) — 4 つのポリシーと、読み取ったときの挙動
- [課金は確保量と消費量のどちらで決まるか](../../../domains/cost/notes/provisioned-versus-consumed.md) — 容量プールのリクエスト料金
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 01 — 評価](../README.md)

## 自環境での確認手順

ONTAP CLI（`fsxadmin` で SSH）で読めます。どれも読み取りだけのコマンドです。

```bash
# 1. 階層化ポリシーと IDR の値。none の FlexVol で 31 日が過ぎたものだけに値が出る
volume show -fields tiering-policy,tiering-minimum-cooling-days,performance-tier-inactive-user-data,performance-tier-inactive-user-data-percent

# 2. 階層ごとの量。bin0 が SSD、bin1 が容量プール
volume show-footprint -volume <volume-name> -fields volume-blocks-footprint-bin0,volume-blocks-footprint-bin1
```

CloudWatch では、ボリューム単位の階層別の使用量を読めます。`aws cloudwatch get-metric-statistics` に、名前空間 `AWS/FSx`、メトリクス `StorageUsed`、ディメンション `FileSystemId`・`VolumeId`・`StorageTier=StandardCapacityPool`（SSD 側は `StorageTier=SSD`）・`DataType=All` を渡します。

### 期待結果

```text
1. auto と snapshot-only のボリュームは performance-tier-inactive-user-data が空欄になる。
   none で作成したばかりのボリュームも、フィールドが空欄になる（31 日が過ぎた none の FlexVol ボリュームだけに値が出る）
2. volume-blocks-footprint-bin1 の値が、CloudWatch の StandardCapacityPool の値と一致する
```

## Read next

[階層化の既定値は作成方法で同じか？](../../06-optimize/notes/tiering-defaults-differ-by-creation-method.md)
