---
title: ファイルストレージの階層化とコスト — EFS と FSx for ONTAP はコールドデータの保管料が下がり、FSx for Windows は下がらない。コストが連動するものが違う
lifecycle: [assess, design, optimize]
domains: [cost, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html
lang: ja
---
# Amazon EFS、FSx for ONTAP、FSx for Windows の階層化とコスト

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

---

## 結論

**使われないデータの保管料が自動で下がるのは、Amazon EFS と Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）です。Amazon FSx for Windows File Server（以下 FSx for Windows）には、その機能がありません。** FSx for Windows のユーザーガイドが書くコストの手段は、ストレージの種類（HDD か SSD）と重複排除の 2 つです（[Managing storage on FSx for Windows File Server](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html)、2026-12-26 に全文を確認）。同じ日に全文を読んだ性能のページ（[FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html)）にも、階層化の機能の記載はなく、2026-12-26 時点で見つけられていません。

| 観点 | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| コールドデータが安い層へ移るか | 移る（ファイル単位） | 移る（ブロック単位） | 移らない |
| 保管料が連動するもの | 層ごとの使った量 | SSD の確保量と、capacity pool の使った量 | ストレージの確保量（SSD か HDD） |
| 読み書きの課金 | あり（量に比例） | capacity pool の読み取りはリクエスト数 | なし |
| スループットの課金 | Elastic は読み書きした量、Provisioned は確保した量（[スループットと IOPS の課金](#スループットと-iops-の課金)） | スループットキャパシティを確保した量 | スループットキャパシティを確保した量 |
| 後から安くする手段 | ライフサイクルポリシーの変更 | 階層化ポリシーの変更（ボリュームごと） | 重複排除、SSD から HDD への作り直し |

**この違いを知らないと、「AWS のファイルストレージは、コールドデータが自動で安くなる」と思い込んで、FSx for Windows の月額を過小に見積もります。** 以下、試算と使い方の違いを順に書きます。

> **区分**: `documented`。AWS の公開ドキュメントと Price List API を 2026-12-26 に読んだ範囲です。性能の測定値は、リンク先の検証済みノートの引用で、この文書では新たに測っていません。月額は単価からの導出値で、請求額ではありません。

---

## 想像される階層化と実際の違い

**「階層化」という言葉から読者が想像する動作を、3 つのサービスに当てた表です。**

| よくある想像 | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| 使われないデータは、自動で安い層へ移る | 移る。既定は IA へ 30 日、Archive へ 90 日 | 移る。`Auto` は冷却期間（既定 31 日）の後、`All` は書いた後すぐ | 移らない。階層化の機能の記載はない |
| 安い層のデータを読むと、読んだ分だけ課金される | IA と Archive は読んだ量（GB）に課金 | capacity pool はリクエスト数に課金 | 読み取りの課金はない。確保した量だけを払う |
| 容量は使った分だけ課金される | 使った量 | SSD は確保した量、capacity pool は使った量 | 確保した量。増やすだけで、減らせない |
| 層ごとに性能が違う | IA と Archive は最初のバイトまで数十ミリ秒 | capacity pool は数十ミリ秒 | HDD は SSD より遅延が大きく、全データが同じ性能になる |
| 後から層を変えられる | ライフサイクルポリシーを変える | 階層化ポリシーをボリュームごとに変える | HDD から SSD へは変更できる。SSD から HDD へは、バックアップから新しいファイルシステムを作る |

---

## FSx for Windows に階層化がないことの意味

**コールドデータだけを安くできず、安くする単位はファイルシステム全体になります。** ユーザーガイドが書く手段は次の 2 つです。

| 手段 | 効く範囲 | 制約 |
|---|---|---|
| HDD を選ぶ | ファイルシステムの全データ | 作成時に選ぶ。HDD から SSD へは変更できるが、SSD から HDD へはバックアップから新しいファイルシステムを作る。HDD は、遅延と、ストレージ 1 単位あたりの IOPS とスループットが SSD より低い（IOPS は 1 TiB あたり基準 12、バースト 80。バーストの残りを使い切ると基準に下がる）。SSD IOPS は設定できない |
| 重複排除を有効にする | 重複した内容が多いデータ | 一般的なファイル共有で平均 50〜60% の削減がユーザーガイドに書かれている（ユーザー文書で 30〜50%、開発の成果物で 70〜80%）。ファイルサーバーのメモリと処理を使うので、スループットキャパシティにも余裕が要る |

**容量は、増やすだけで、減らせません。** 1 回の増加は現在の容量の 10% 以上で、次の増加まで 6 時間以上空きます（同じページ）。保管料は確保した量に比例するので、多めに確保すると、使わない分も課金されます。

**アクセスの量でコストが動かないのは、利点にも制約にもなります。** 読み書きの課金がないので、全件を読む再処理の月でも、費用は変わりません。一方、コールドデータが増えても、費用は下がりません。

---

## 月額の試算

**同じ 10 TiB（10,240 GiB）を置いたときの月額を、単価から組み立てた導出値です。** 請求額ではなく、課金の形の違いを見るための計算です。前提は、[Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md#月額の試算)と同じです。

- 前提: 東京、Multi-AZ（EFS は Regional）、オンデマンド。読み書きの量は出典のない仮置きで、データ全体の 20%（2 TiB）が頻繁に読まれ、その 2 TiB を月に 4 回すべて読み、月に 2 TiB（2,048 GB）を書きます（[構成パターン別の月額](#構成パターン別の月額)の A と同じ）。コールドデータ 80% は読みません
- FSx for Windows の単価は、AWS Price List API が返した 2026-12-22 公開（適用開始 2026-12-01）の版です。SSD $0.276、HDD $0.030 / GB-月、スループット $5.175 / MBps-月、バックアップ $0.050 / GB-月です。Single-AZ は、SSD $0.156、HDD $0.016、スループット $2.53 です
- スループットキャパシティは、FSx for ONTAP の第 1 世代の最小（128 MBps）にそろえて、FSx for Windows も 128 MBps にしました。ユーザーガイドが勧める最小は、10 TiB の SSD で 512 MBps、10 TiB の HDD で 128 MBps です
- 含めない費目: データ転送、バックアップの容量、重複排除による削減、EFS の計測の端数、FSx for ONTAP の capacity pool へのリクエスト課金（構成 B の書き込みで月約 $2）。性能が同等という前提は置いていません

| 構成 | EFS | FSx for ONTAP（第 1 世代） | FSx for Windows（SSD） | FSx for Windows（HDD） |
|---|---|---|---|---|
| A. 全量をすぐ読める場所に置く | 約 $4,157 | 約 $4,033 | 約 $3,489 | 約 $970 |
| B. コールドデータ 80% を安い層へ置く | 約 $1,372 | 約 $1,351 | 約 $3,489（階層がないので A と同じ） | 約 $970（A と同じ） |

構成 B の内訳（USD）は次のとおりです。階層化ポリシー `None` の行は、コールドデータも SSD に置く構成（構成 A）で、SSD は使用率 80% 以下の運用のため 12,800 GiB を確保した値です。

| 構成 | 高速な層の保管 | コールドデータの層の保管 | スループットの確保、読み書き | 合計 |
|---|---|---|---|---|
| EFS | $737 | $164 | $471 | 約 $1,372 |
| FSx for ONTAP（第 1 世代） | $768 | $390 | $193 | 約 $1,351 |
| FSx for ONTAP（第 1 世代、階層化ポリシー `None`、全量 SSD） | $3,840 | $0 | $193 | 約 $4,033 |
| FSx for Windows（SSD） | $2,826 | $0 | $662 | 約 $3,489 |
| FSx for Windows（HDD） | $307 | $0 | $662 | 約 $970 |
| FSx for ONTAP（第 1 世代、階層化ポリシー `All`、全データを capacity pool） | $307 | $487 | $193 | 約 $988 |

![6 構成の月額の積み上げ棒。EFS は約 1,372 ドル、FSx for ONTAP のコールドデータ 80% を capacity pool へ置く構成は約 1,351 ドル、階層化ポリシー None の全量 SSD は約 4,033 ドル、FSx for Windows の SSD は約 3,489 ドル、HDD は約 970 ドル、FSx for ONTAP の階層化ポリシー All で全データを capacity pool に置く構成は約 988 ドル。](../../../_assets/images/charts/chart-tiering-monthly-cost.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../_assets/images/charts/chart-tiering-monthly-cost-dark.svg)、[English](../../../_assets/images/charts/chart-tiering-monthly-cost-en.svg)）。

**FSx for Windows の SSD は、512 MBps にすると約 $5,476 です。** ユーザーガイドが勧める最小のスループットで組むと、構成 A でも FSx for ONTAP と EFS を上回ります。FSx for Windows の費用は、ストレージの確保量とスループットの確保量の和で決まります。

**全データを安い層に置く構成どうしで比べるなら、FSx for Windows の HDD の行と、FSx for ONTAP の階層化ポリシー `All` の行を並べます。** `All` の行は、SSD を第 1 世代の最小の 1,024 GiB（データ 10 TiB の約 10%）にし、10,240 GiB をすべて capacity pool に置いた値です（1,024 GiB × $0.300 + 10,240 GiB × $0.0476 + 128 MBps × $1.511）。コールドデータ 80% の行が SSD を 2,560 GiB 確保するのは、ホットデータ 20% を SSD に置くためで、`All` では要りません。

この約 $988 には、capacity pool へのリクエスト課金を含めていません。`All` では、ホットデータの読み書きも capacity pool に行きます。1 回のリクエストの大きさは、[VDI の検証](../../domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md)の `All` の測定（2026-12-25、東京、第 1 世代 Multi-AZ、256 MBps、各 60 秒を 1 回）の CloudWatch の値（`CapacityPoolReadBytes` ÷ `CapacityPoolReadOperations`）で、8 KiB のランダムな読み取りが約 8 KiB、1 MiB の順次の読み取りが約 130 KiB、書き込みが約 4 MiB でした。課金されるリクエストの数は CloudWatch の操作数と同じと仮定しています（請求とは突き合わせていません）。同じ前提（2 TiB を月に 4 回読む、2 TiB を書く）で単価から足すと、次のとおりです。FSx for Windows の HDD には、読み書きの課金がありません。

| ホットデータの読み取りの形 | 読み取り（8,192 GiB） | 書き込み（2,048 GiB、約 4 MiB / 回） | `All` の月額の合計 |
|---|---|---|---|
| 8 KiB のランダム（約 8 KiB / 回） | 約 $397 | 約 $2.46 | 約 $1,388 |
| 順次（約 130 KiB / 回、128 KiB で計算） | 約 $25 | 約 $2.46 | 約 $1,015 |

**この読み取り $0.00037、書き込み $0.0047 / 1,000 リクエストの単価は、S3 汎用バケットの S3 Standard の GET と PUT の単価と同額です。** 東京、AWS Price List API（`AmazonFSx` の `APN1-Requests.MAZ:CPoolStdRd` と `CPoolStdWr`、`AmazonS3` の `APN1-Requests-Tier2` と `APN1-Requests-Tier1`）を 2026-12-28 に読んだ値です。FSx for ONTAP の S3 Access Points で読むときの S3 リクエストの単価は、確認していません。確かめる条件は、S3 の料金ページの該当行を読むか、S3 Access Points で読んだ月の請求を見ることです。

**この表の HDD は、全データを HDD に置いた場合です。** コールドデータだけを HDD に置くことはできません。HDD の行は、全データの性能が下がる条件で成り立つ値です。この環境で測った HDD の IOPS は、約 160 で止まりました（[検証済みのノート](../../domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md)）。

### 参考: S3 汎用バケットに 10 TiB を置いた月額

読み取りの時間は、[Windows の 1 台から SMB、S3 Access Points、S3 Standard を同じサイズのファイルで読んだ記録](../../domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md)にあります。この表は費用だけです。

**S3 は SMB で読めません。** S3 API で読む別の保管先なので、SMB のクライアントや FSLogix の VHDX を置く先の選択肢ではなく、課金の形を見る参考行です。同じ前提（10,240 GiB、2 TiB を月に 4 回すべて読む、月に 2 TiB を書く、コールドデータは読まない）で、東京の S3 Standard $0.025、S3 Standard-IA $0.0138 / GB-月、GET $0.00000037、PUT $0.0000047 / リクエスト（Standard-IA の GET は $0.000001）から計算した導出値です（Price List API、2026-12-28）。リクエスト数は、読み書きの量を 1 オブジェクトの大きさで割った仮置きです。データ転送は含めません。

| 構成 | オブジェクトの大きさ | 保管 | リクエスト | 合計 |
|---|---|---|---|---|
| S3 Standard に全量 | 1 MiB | $256 | $12.96 | 約 $269 |
| S3 Standard に全量 | 128 KiB | $256 | $103.68 | 約 $360 |
| コールドデータ 80% を S3 Standard-IA へ | 1 MiB | $164 | $12.96 | 約 $177 |
| コールドデータ 80% を S3 Standard-IA へ | 128 KiB | $164 | $103.68 | 約 $268 |

- スループットキャパシティの課金はありません。ホットデータの読み書きのリクエスト課金（128 KiB で $103.68）が、1 MiB の約 8 倍になる点が、表の他の行と違う形です
- S3 Standard-IA には、30 日の最小保管期間と 128 KB の最小課金サイズがあり、読んだ量に取り出し料金（$0.01 / GB）がかかります。コールドデータを読まない前提なので、取り出し料金は 0 です。128 KiB のオブジェクトは最小課金サイズの境界です
- Standard から Standard-IA へ移すライフサイクルの遷移リクエスト（$0.00001 / リクエスト）は含めていません。コールドデータ 8,192 GiB を移す 1 回の費用は、1 MiB で約 $84、128 KiB で約 $671 です

---

## コールドデータの割合による月額の動き

**コールドデータの割合が変わると、EFS と FSx for ONTAP の月額は動き、FSx for Windows は動きません。** 同じ前提（ホットデータは月に 4 回すべて読む）で、ホットデータの割合を変えました。

| ホットデータの割合 | EFS（IA へ移した場合） | FSx for ONTAP（capacity pool へ移した場合） | FSx for Windows（SSD） | FSx for Windows（HDD） |
|---|---|---|---|---|
| 100% | 約 $5,468 | 約 $4,033 | 約 $3,489 | 約 $970 |
| 50% | 約 $2,908 | 約 $2,357 | 約 $3,489 | 約 $970 |
| 20% | 約 $1,372 | 約 $1,351 | 約 $3,489 | 約 $970 |
| 5% | 約 $604 | 約 $964 | 約 $3,489 | 約 $970 |

- EFS のホットデータの割合が 100% の行が高いのは、全量を月に 4 回読む前提で、Elastic スループットの読み取り課金（$0.04 / GB）が乗るためです
- FSx for ONTAP は、ホットデータを、SSD の使用率 80% 以下に収まる大きさ（頻繁に読まれる量 ÷ 0.8）で確保した値です。スループットの確保（約 $193）は、割合に関係なく乗ります
- 5% の行は、ホットデータが 512 GiB で、SSD は最小の 1,024 GiB を確保します（使用率 80% 以下の運用なら 640 GiB で足りますが、最小に満たないため）。このため、FSx for ONTAP は EFS との差が開きます

![ホットデータの割合が 100%、50%、20%、5% のときの月額の折れ線。EFS は 5,468 ドルから 604 ドルへ、FSx for ONTAP は 4,033 ドルから 964 ドルへ下がる。FSx for Windows の SSD は 3,489 ドル、HDD は 970 ドルで動かない。](../../../_assets/images/charts/chart-tiering-cost-by-cold-share.svg)

図の数値は、上の表と同じです（[暗い背景の版](../../../_assets/images/charts/chart-tiering-cost-by-cold-share-dark.svg)、[English](../../../_assets/images/charts/chart-tiering-cost-by-cold-share-en.svg)）。

**読者が持つデータの冷え方（最後にアクセスされた日の分布）で、この表を引き直してください。** コールドデータの割合が小さい構成では、階層化の効果が小さく、FSx for Windows の SSD が最も低い月額になる条件もあります。

### Single-AZ の月額

**Single-AZ（EFS は One Zone）にすると、FSx for ONTAP と FSx for Windows の月額は約半分になり、EFS は保管料だけが下がります。** 前提は上の Multi-AZ の試算と同じです（10 TiB、ホットデータ 2 TiB を月 4 回読む、月 2 TiB 書く、capacity pool のリクエスト課金は含めない）。単価は東京の Price List API（2026-12-29 取得）の値です。

| 項目 | EFS One Zone | FSx for ONTAP Single-AZ | FSx for Windows Single-AZ |
|---|---|---|---|
| 高速な層の保管 | Standard $0.192 / GB-月 | SSD $0.150 / GB-月 | SSD $0.156、HDD $0.016 / GB-月 |
| コールドデータの層の保管 | One Zone-IA $0.0145 / GB-月。Archive はなし | capacity pool $0.0238 / GB-月 | 階層なし |
| スループット | Elastic: 読み取り $0.04、書き込み $0.07 / GB | 第 1 世代 $0.906、第 2 世代 $2.013 / MBps-月 | $2.53 / MBps-月 |

- EFS の Price List には、One Zone 専用の Elastic の行がありません。Regional と同じ単価で計算しました
- EFS の Archive は、Regional のファイルシステムだけのストレージクラスです（[EFS storage classes](https://aws.amazon.com/efs/storage-classes/)、2026-12-29 に確認）
- EFS の One Zone の Elastic と Provisioned の上限は、読み取り 3 GiBps、書き込み 1 GiBps で、引き上げられません。Regional の Elastic は、東京で読み取り 60 GiBps、書き込み 5 GiBps です（[Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html)、2026-12-29 に確認）
- FSx for ONTAP の第 2 世代 Single-AZ の capacity pool は、Price List に専用の行がないので、$0.0238 で計算しました

値は Multi-AZ / Single-AZ の順です。

| 構成 | 月額（Multi-AZ / Single-AZ） |
|---|---|
| EFS、全量を Standard（月の読み取り 8 TiB） | 約 $4,157 / 約 $2,437 |
| EFS、コールドデータ 80% を IA | 約 $1,372 / 約 $983 |
| FSx for ONTAP、階層化ポリシー `None`、全量 SSD | 約 $4,033 / 約 $2,036 |
| FSx for ONTAP、コールドデータ 80% を capacity pool | 約 $1,351 / 約 $695 |
| FSx for ONTAP、階層化ポリシー `All` | 約 $988 / 約 $513 |
| FSx for Windows、SSD、128 MBps | 約 $3,489 / 約 $1,921 |
| FSx for Windows、HDD、128 MBps | 約 $970 / 約 $488 |

ホットデータの割合を変えた値（[コールドデータの割合による月額の動き](#コールドデータの割合による月額の動き)の表と同じ前提）は、次のとおりです。

| ホットデータの割合 | EFS | FSx for ONTAP | FSx for Windows（SSD） | FSx for Windows（HDD） |
|---|---|---|---|---|
| 100% | 約 $5,468 / 約 $3,748 | 約 $4,033 / 約 $2,036 | 約 $3,489 / 約 $1,921 | 約 $970 / 約 $488 |
| 50% | 約 $2,908 / 約 $2,020 | 約 $2,357 / 約 $1,198 | 約 $3,489 / 約 $1,921 | 約 $970 / 約 $488 |
| 20% | 約 $1,372 / 約 $983 | 約 $1,351 / 約 $695 | 約 $3,489 / 約 $1,921 | 約 $970 / 約 $488 |
| 5% | 約 $604 / 約 $465 | 約 $964 / 約 $501 | 約 $3,489 / 約 $1,921 | 約 $970 / 約 $488 |

- Single-AZ では、ホットデータが 5% の行を除いて、FSx for ONTAP が EFS より低くなりました。EFS の One Zone は保管料だけが下がり、読み書きの課金（この前提で月 $471）は Regional と同じです
- 5% の行では、EFS One Zone（約 $465）が FSx for ONTAP（約 $501）より低くなります。差は、FSx for ONTAP の SSD の最小 1,024 GiB によります
- Single-AZ と One Zone は、1 つの AZ にデータを置く構成です。EFS の可用性の SLA は、Regional が 99.99%、One Zone が 99.9% です（[EFS storage classes](https://aws.amazon.com/efs/storage-classes/)）。AZ の障害で使えなくなってよいかを、月額より先に決めます

---

## スループットと IOPS の課金

**容量の単価とアクセスの頻度だけで選ぶと、スループットの課金で月額の順序が入れ替わることがあります。** EFS と FSx for ONTAP は、スループットの課金の形が違います。単価は AWS Price List API の東京リージョンの値です（EFS は適用開始 2026-11-01、FSx for ONTAP は 2026-12-01。2026-12-28 に取得）。

| 項目 | Amazon EFS | FSx for ONTAP |
|---|---|---|
| スループットの課金の形 | 3 つのモードから選ぶ。Elastic は読み書きした量、Provisioned は確保した量、Bursting は追加の課金なし | スループットキャパシティを確保した量。使わなくても課金される |
| スループットの単価 | Elastic: 読み取り $0.04 / GB、書き込み $0.07 / GB。Provisioned: $7.20 / MiBps-月 | 第 1 世代 Single-AZ $0.906、第 1 世代 Multi-AZ $1.511、第 2 世代 Multi-AZ $3.148 / MBps-月 |
| IOPS の課金 | なし（スループットの計量に含まれる） | SSD 1 GiB あたり 3 IOPS までは追加の課金なし。超えた分は Single-AZ $0.0204、Multi-AZ $0.0408 / IOPS-月 |
| コールドデータの層の読み書き | IA は読み書き $0.012 / GB、Archive は読み書き（層への移動を含む）$0.036 / GB。Elastic では、これにスループットの課金が加わる | capacity pool の読み取り $0.00037、書き込み $0.0047 / 1,000 リクエスト |

EFS のユーザーガイド（[Amazon EFS performance specifications](https://docs.aws.amazon.com/efs/latest/ug/performance.html)、2026-12-28 に全文を確認）には、課金と性能にかかわる次の記述があります。

- Elastic は、読み書きしたデータとメタデータの量に課金されます。NFS のリクエストは、1 回あたり 4 KB か、実際の大きさの大きい方としてスループットに数えられます
- Bursting の基準のスループットは、Standard に置いた量 1 GiB あたり 50 KiBps です。IA と Archive に置いた量は、この計算に入りません
- Provisioned は、確保したスループットのうち、Standard に置いた量で決まる基準を超えた分に課金されます
- ユーザーガイドは、平均と最大の比が 5% 以下の、変動の大きい負荷に Elastic を、5% 以上の負荷に Provisioned を勧めています

**月に読み書きする量と、スループットの課金の関係は次のとおりです（単価からの導出値）。** FSx for ONTAP の列は、第 1 世代 Multi-AZ の最小の 128 MBps（128 × $1.511 = 約 $193）で、読み書きの量に関係なく同じです。

| 月に読み書きする量 | EFS Elastic（すべて読み取り） | EFS Elastic（すべて書き込み） | FSx for ONTAP 128 MBps |
|---|---|---|---|
| 1 TiB | 約 $41 | 約 $72 | 約 $193 |
| 5 TiB | 約 $205 | 約 $358 | 約 $193 |
| 20 TiB | 約 $819 | 約 $1,434 | 約 $193 |
| 100 TiB | 約 $4,096 | 約 $7,168 | 約 $193 |

- EFS Elastic の読み取りの課金が約 $193 を超えるのは、月に約 4,835 GB（約 4.7 TiB）を読んだときです。書き込みでは約 2,763 GB です
- 月 100 TiB は、1 か月にならすと平均約 42 MiB/s です。FSx for ONTAP の 128 MBps は、平均ではなく最大の要求で決まります。最大の要求が 128 MBps を超えるなら、スループットキャパシティを上げ、その分の月額が増えます（第 2 世代 Multi-AZ の 1 HA ペアは最小 384 MBps で約 $1,209）
- EFS の IA から読むと、Elastic の $0.04 / GB に IA の $0.012 / GB が加わり、$0.052 / GB になります

**EFS は、コールドデータを IA へ移すほど、Bursting と Provisioned のスループットの条件が変わります。** 10 TiB のうち 95% を IA へ移すと、Standard は 0.5 TiB で、Bursting の基準は 25 MiBps になります（すべて Standard なら 500 MiBps）。このとき Provisioned で 128 MiBps を確保すると、基準を超える 103 MiBps に課金され、約 $742 / 月です（103 × $7.20）。すべて Standard なら、基準が 128 MiBps を上回るので、この課金はかかりません。保管料は下がりますが、スループットの費用の形が変わります。

FSx for ONTAP は、スループットキャパシティがファイルシステムのすべてのボリュームで共有され、capacity pool の読み取りもこの範囲に入ります。コールドデータの割合を変えても、スループットキャパシティの料金は変わりません。

---

## 構成パターン別の月額

**保管料、スループットの課金、コールドデータへのアクセスを合わせて、4 つの使い方で試算しました。** A は Windows のクライアントが SMB で使う共有なので、FSx for ONTAP と FSx for Windows を比べ、EFS は参考値にしました。B〜D は EFS と FSx for ONTAP を比べました。 単価は[スループットと IOPS の課金](#スループットと-iops-の課金)と[月額の試算](#月額の試算)と同じ東京リージョンの値で、導出値です（請求額ではありません）。

- 前提: データ 10 TiB（1 TiB = 1,024 GB で計算）。EFS は Regional、Elastic スループット、コールドデータは IA。FSx for ONTAP は第 1 世代 Multi-AZ、コールドデータは capacity pool、SSD はよく読む量を使用率 80% 以下に収める大きさ（最小 1,024 GiB）
- capacity pool へのリクエストは、$1 以上になる A、B、D だけ含めました。B の読み取りは、1 回の読み取りの大きさを約 160 KB（専用のファイルシステムの順次読み取り）と約 56 KB（共用のファイルシステムの大きな読み）の 2 通りで計算しました
- FSx for Windows は Multi-AZ で、単価は[月額の試算](#月額の試算)と同じです（SSD $0.276、HDD $0.030 / GB-月、スループットキャパシティ $5.175 / MBps-月）。保管容量はデータ量と同じ大きさで確保しました
- 重複排除と圧縮による削減は、この表に含めません。A に削減を見込んだ値は、[ストレージ効率を見込んだ A の月額](#ストレージ効率を見込んだ-a-の月額)にあります
- 含めない費目: データ転送、バックアップ、AWS DataSync などの移行の費用

| パターン | 置き方と読み方 | 構成 | 高速な層 | コールドデータの層 | スループット | コールドデータへのアクセス | 合計 |
|---|---|---|---|---|---|---|---|
| A. 部門のファイル共有（Windows のクライアント、SMB） | よく読む 2 TiB を月 4 回読み、2 TiB 書く。最大 128 MBps | FSx for ONTAP 128 MBps | $768 | $390 | $193 | $2 | 約 $1,354 |
| | | FSx for Windows、SSD、128 MBps | SSD $2,826（全量） | — | $662 | $0 | 約 $3,489 |
| | | FSx for Windows、HDD、128 MBps | HDD $307（全量） | — | $662 | $0 | 約 $970 |
| | | （参考）EFS Elastic、Linux と macOS のクライアントが NFS で使う場合 | $737 | $164 | $471 | $0 | 約 $1,372 |
| B. 分析と RAG の全件読み | A に加えて、10 TiB を月 1 回すべて読む | EFS Elastic | $737 | $164 | $881 | $98 | 約 $1,880 |
| | | FSx for ONTAP 128 MBps | $768 | $390 | $193 | $22〜59 | 約 $1,374〜1,411 |
| C. 保管が中心 | よく読む 0.5 TiB を月 4 回読み、0.2 TiB 書く | EFS Elastic、IA | $184 | $195 | $96 | $0 | 約 $475 |
| | | EFS Elastic、Archive | $184 | $97 | $96 | $0 | 約 $378 |
| | | EFS Provisioned 128 MiBps | $184 | $195 | $742 | $0 | 約 $1,120 |
| | | FSx for ONTAP 128 MBps | $307 | $463 | $193 | $0 | 約 $964 |
| D. 大きなファイルを最大 512 MBps で読む | よく読む 3 TiB、月 50 TiB 読み、1 TiB 書く | EFS Elastic | $1,106 | $143 | $2,120 | $0 | 約 $3,369 |
| | | EFS Provisioned 512 MiBps | $1,106 | $143 | $2,606 | $0 | 約 $3,856 |
| | | FSx for ONTAP 512 MBps | $1,152 | $341 | $774 | $1 | 約 $2,268 |

- **A**: Office 文書、PDF、メールの部門の共有は、Windows のクライアントが SMB で開き、Active Directory の認証と NTFS の ACL で権限を管理する形が一般的です
- **A**: AWS の[比較ページ](https://aws.amazon.com/compare/efs-and-fsx-for-windows/)は、Windows のファイル共有に FSx for Windows を挙げています。[EFS のクォータのページ](https://docs.aws.amazon.com/efs/latest/ug/limits.html)は、Microsoft Windows からの EFS の利用をサポート対象外としています
- **A**: 削減を見込まない場合、最も低いのは FSx for Windows の HDD です。HDD は、AWS が[部門の共有とホームディレクトリ向け](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html)としている種類で、ディスクの IOPS は 1 TiB あたり基準 12、バースト 80 です。FSx for Windows の SSD は、ユーザーガイドが勧める最小の 512 MBps にすると約 $5,476 です
- **B**: EFS の行は、データを NFS で置く場合の値です。A と同じ Windows の共有を全件読むなら、比べる相手は FSx for Windows です。EFS の IA から読む分には、Elastic の $0.04 / GB に IA の $0.012 / GB が加わります。FSx for ONTAP の 128 MBps で 10 TiB を読むと約 24 時間、512 MBps なら約 6 時間です。その日だけ 512 MBps に上げる場合、月額の差（約 $580）を日割りにすると約 $19 です。スループットキャパシティ、SSD 容量、IOPS の変更は、合わせて 24 時間に 4 回までです（[Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html)）
- **C**: EFS の Provisioned は、Standard の 0.5 TiB で決まる基準（25 MiBps）を超える 103 MiBps に課金されます。Archive は Elastic スループットで使います
- **D**: EFS の Provisioned の 512 MiBps は、Standard の 3 TiB で決まる基準（150 MiBps）を超える 362 MiBps に課金されます。FSx for ONTAP の 512 MBps は、ファイルシステムのすべてのボリュームで共有します

読み取りの時間は、[同じ 7 つの読み方での比較](../../domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md)で、パターンに近い行を見ます。A は Office 文書と小さな文書、B は小さな文書とテキストのランダムな読み、D は動画のシークと CSV の 8 MiB の行です。

### 100 TiB に増やした場合

**データを 100 TiB にし、よく読む量、読み書きの量、最大の要求をすべて 10 倍にした試算です。** 単価と前提は上と同じです。

- FSx for ONTAP のスループットキャパシティは、最大の要求を満たす段階から選びました。東京リージョンの第 1 世代は最大 2,048 MBps（Multi-AZ の書き込みは最大 1,300 MBps）なので、それを超える D は第 2 世代 Multi-AZ（1 HA ペア、最大 6,144 MBps、$3.148 / MBps-月）にしました（[Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)、2026-12-28 に確認）
- Price List には第 2 世代 Multi-AZ 専用の capacity pool の行がないので、第 1 世代 Multi-AZ と同じ $0.0476 / GB-月で計算しました
- EFS の Provisioned の東京の既定の上限は、読み取り 3 GiBps、書き込み 1 GiBps です（[Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html)、2026-12-28 に確認）。D の 5,120 MiBps は、この上限を超えます
- C（保管が中心）は、最大の要求が 10 倍にならない場合（128 MBps のまま）も並べました
- FSx for Windows の 1 つのファイルシステムの保管容量は、最大 64 TiB です（[Quotas](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/limits.html)、2026-12-28 に確認）。100 TiB は、51,200 GiB と 1,024 MBps のファイルシステム 2 つに分けました。スループットキャパシティの合計は 2,048 MBps で、1 つにまとめた場合と同じ額です

| パターン | 構成 | 高速な層 | コールドデータの層 | スループット | コールドデータへのアクセス | 合計 |
|---|---|---|---|---|---|---|
| A. 部門のファイル共有（Windows のクライアント、SMB） | FSx for ONTAP 第 1 世代 2,048 MBps | $7,680 | $3,899 | $3,095 | $25 | 約 $14,699 |
| | FSx for Windows、SSD、2,048 MBps（1,024 MBps のファイルシステム 2 つ） | SSD $28,262（全量） | — | $10,598 | $0 | 約 $38,861 |
| | FSx for Windows、HDD、2,048 MBps（1,024 MBps のファイルシステム 2 つ） | HDD $3,072（全量） | — | $10,598 | $0 | 約 $13,670 |
| | （参考）EFS Elastic、NFS のクライアントの場合 | $7,373 | $1,638 | $4,710 | $0 | 約 $13,722 |
| B. 分析と RAG の全件読み | EFS Elastic | $7,373 | $1,638 | $8,806 | $983 | 約 $18,801 |
| | FSx for ONTAP 第 1 世代 2,048 MBps | $7,680 | $3,899 | $3,095 | $223〜592 | 約 $14,897〜15,266 |
| C. 保管が中心 | EFS Elastic、IA | $1,843 | $1,946 | $963 | $0 | 約 $4,751 |
| | EFS Elastic、Archive | $1,843 | $973 | $963 | $0 | 約 $3,779 |
| | FSx for ONTAP 第 1 世代 128 MBps（最大の要求が増えない場合） | $1,920 | $4,631 | $193 | $2 | 約 $6,746 |
| | FSx for ONTAP 第 1 世代 2,048 MBps（最大の要求が 1,280 MBps の場合） | $1,920 | $4,631 | $3,095 | $2 | 約 $9,648 |
| D. 大きなファイルを最大 5,120 MBps で読む | EFS Elastic | $11,059 | $1,434 | $21,197 | $0 | 約 $33,690 |
| | FSx for ONTAP 第 2 世代 6,144 MBps | $11,520 | $3,412 | $19,341 | $12 | 約 $34,286 |

10 TiB と 100 TiB で、どちらが低いかが入れ替わったのは D です。

- **A**: 削減を見込まない場合、10 TiB でも 100 TiB でも、FSx for Windows の HDD が最も低くなりました。FSx for ONTAP との差は、約 $384 と約 $1,029 です
- **A**: FSx for Windows の HDD のディスクのスループットは、1 TiB あたり基準 12 MBps、1 つのファイルシステムで最大 1 GBps です（[FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html)）。キャッシュにないデータの読み取りは、この値で決まります
- **A**: FSx for ONTAP は、最大の要求 1,280 MBps を満たすために、スループットキャパシティが 128 MBps から 2,048 MBps へ 16 倍になります。最大の要求が 1,024 MBps 以下に収まるなら、約 $13,151 です
- **B**: 10 TiB でも 100 TiB でも、FSx for ONTAP が低くなりました。EFS は、月に読む量（100 TiB では 180 TiB）に比例して課金されます。FSx for ONTAP の 2,048 MBps で 100 TiB を読むと、約 15 時間かかります
- **C**: どちらの規模でも EFS が低くなりました。FSx for ONTAP は、よく読む量の SSD（100 TiB では 6,400 GiB）と capacity pool の保管料が、EFS の IA と Archive より高い単価です。EFS の Provisioned で 1,280 MiBps を確保すると、約 $11,205 です（Standard の 5 TiB で決まる基準は 250 MiBps）
- **D**: 10 TiB では FSx for ONTAP が約 $1,101 低く、100 TiB では EFS が約 $596 低く、ほぼ同じ額になりました。FSx for ONTAP は、東京の第 1 世代の上限を超えるので第 2 世代になり、スループットキャパシティの単価が約 2 倍になります。EFS は、Provisioned では既定の上限を超えるので、Elastic で使います

EFS は、ほとんどの費目が量に比例して 10 倍になります。FSx for ONTAP は、保管料は量に比例しますが、スループットキャパシティは段階で上がり、第 1 世代の上限を超えると第 2 世代の単価になります。規模を見積もるときは、データの量だけでなく、最大の要求がどの段階に入るかを先に決めます。SSD IOPS の追加（SSD 1 GiB あたり 3 IOPS を超える分）は、この試算に含めていません。

### ストレージ効率を見込んだ A の月額

**FSx for ONTAP と FSx for Windows は、重複排除と圧縮で、データが消費する容量を減らせます。** AWS のドキュメントが示す、一般的なファイル共有での典型的な削減率は次のとおりです。

- FSx for ONTAP: 圧縮、重複排除、コンパクションで 65%（[Managing storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html)、2026-12-28 に確認）
- FSx for Windows: 重複排除で 50〜60%。Office 文書、写真、音楽、動画は 30〜50%（[FSx for Windows File Server pricing](https://aws.amazon.com/fsx/windows/pricing/)、2026-12-28 に確認）

下の表は、FSx for ONTAP を 65%、FSx for Windows を 50% として計算した値です。前提と単価は、10 TiB と 100 TiB の表と同じです。

- FSx for ONTAP: SSD と capacity pool の消費量に 0.35 を掛けました。SSD は、削減後のよく読む量を使用率 80% 以下に収める大きさです（最小 1,024 GiB）
- FSx for Windows: 確保する保管容量を半分にしました。保管容量は後から減らせないので、削減が見込みより小さいと、容量を増やす必要があります
- 重複排除には、スループットキャパシティに応じたメモリが要ります（[FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html)）

| データ量 | 構成 | 削減なし | 削減を見込んだ場合 |
|---|---|---|---|
| 10 TiB | FSx for ONTAP 128 MBps | 約 $1,354 | 約 $639 |
| | FSx for Windows、SSD、128 MBps | 約 $3,489 | 約 $2,076 |
| | FSx for Windows、HDD、128 MBps | 約 $970 | 約 $816 |
| 100 TiB | FSx for ONTAP 第 1 世代 2,048 MBps | 約 $14,699 | 約 $7,172 |
| | FSx for Windows、SSD、2,048 MBps | 約 $38,861 | 約 $24,730 |
| | FSx for Windows、HDD、2,048 MBps | 約 $13,670 | 約 $12,134 |

- 削減を見込むと、どちらの規模でも FSx for ONTAP が最も低くなります
- FSx for Windows の HDD は、月額の大半がスループットキャパシティです（10 TiB では約 $816 のうち $662）。そのため、保管容量の削減が月額に占める割合は小さくなります
- 削減率は、データの中身で変わります。docx、xlsx、PDF は、ファイル形式の中で圧縮されていることが多い形式です。この試算の削減率は、AWS のドキュメントの典型値で、この比較の試験データで測った値ではありません。自分のデータで削減率を確かめてから、どちらの構成にするかを決めます

### A の書き込み量による違い

**A の書き込みは、よく読む 2 TiB の文書が月に 1 回すべて保存し直される量（月 2 TiB、100 TiB では 20 TiB）にしました。** 書き込みの量に一般的な基準値を示す AWS のドキュメントは見つからなかったので（2026-12-28 に確認）、この値は仮置きです。月の書き込みを変えた値は次のとおりです（10 TiB、削減なし）。

| 月の書き込み | EFS Elastic（参考、NFS） | うち書き込みの課金 | FSx for ONTAP 128 MBps | FSx for Windows、HDD |
|---|---|---|---|---|
| 0.2 TiB | 約 $1,243 | $14 | 約 $1,351 | 約 $970 |
| 2 TiB | 約 $1,372 | $143 | 約 $1,354 | 約 $970 |
| 6 TiB | 約 $1,659 | $430 | 約 $1,359 | 約 $970 |
| 10 TiB | 約 $1,946 | $717 | 約 $1,364 | 約 $970 |

- EFS の Elastic は、書き込み 1 GB あたり $0.07 に課金します。FSx for ONTAP と FSx for Windows は、確保したスループットキャパシティの範囲なら、書き込みの量に課金しません。FSx for ONTAP の増分は、capacity pool への書き込みのリクエストです
- 月の書き込みが約 1.7 TiB を超えると、EFS（参考）は FSx for ONTAP を上回ります。100 TiB で月 20 TiB を書くと、EFS は約 $13,722、FSx for ONTAP は約 $14,699 です
- EFS の Elastic は、メタデータの読み書き（一覧、作成、名前の変更）も読み取りと書き込みとして課金します。データの操作は 1 回 32 KiB、メタデータの操作は 1 回 4 KiB が最小の計量です（[How Amazon EFS reports file system and object sizes](https://docs.aws.amazon.com/efs/latest/ug/metered-sizes.html)、2026-12-28 に確認）。小さなファイルの多い共有では、課金される量が書いたバイト数より大きくなります
- EFS Replication で別の EFS へ複製すると、複製先の書き込みにも課金されます（[Amazon EFS pricing](https://aws.amazon.com/efs/pricing/)）。IA へ移るデータには、IA への書き込み（1 GB あたり $0.012、Price List API、2026-12-28 取得）がかかります
- 書き込みが増えると、どのサービスでもバックアップの容量が増えます。FSx for ONTAP のスナップショットと、FSx for Windows のシャドウコピーは、ファイルシステムの容量も使います。どれもこの試算に含めていません
- 自分の共有の書き込み量は、移行前のファイルサーバーの書き込みの統計か、バックアップの増分の大きさから見積もります

### Single-AZ の構成パターン別の月額

**A〜D を Single-AZ（EFS は One Zone）でも計算しました。** 読み書きの量と最大の要求は 10 TiB と 100 TiB の表と同じで、単価は [Single-AZ の月額](#single-az-の月額)の表の値です。値は Multi-AZ / Single-AZ の順です。

| パターン | データ量 | EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|---|
| A. 部門のファイル共有 | 10 TiB | （参考、NFS）約 $1,372 / 約 $983 | 約 $1,354 / 約 $697 | SSD 約 $3,489 / 約 $1,921、HDD 約 $970 / 約 $488 |
| | 100 TiB | （参考、NFS）約 $13,722 / 約 $9,830 | 約 $14,699 / 約 $7,670 | SSD 約 $38,861 / 約 $21,156、HDD 約 $13,670 / 約 $6,820 |
| B. 分析と RAG の全件読み | 10 TiB | 約 $1,880 / 約 $1,491 | 約 $1,374〜1,411 / 約 $717〜754 | 試算なし |
| | 100 TiB | 約 $18,801 / 約 $14,909 | 約 $14,897〜15,266 / 約 $7,868〜8,237 | 試算なし |
| C. 保管が中心 | 10 TiB | 約 $475 / 約 $336 | 約 $964 / 約 $501 | 試算なし |
| | 100 TiB | 約 $4,751 / 約 $3,356 | 約 $6,746 / 約 $3,394（128 MBps のまま） | 試算なし |
| D. 大きなファイル | 10 TiB | 約 $3,369 / 約 $2,813 | 約 $2,268 / 約 $1,212 | 試算なし |
| | 100 TiB | 約 $33,690 / One Zone の上限を超える | 約 $34,286 / 約 $19,846 | 試算なし |

- Single-AZ では、C を除くすべてで FSx for ONTAP が EFS より低くなりました（A の EFS は NFS のクライアントの場合の参考値）。C の 100 TiB は、約 $3,356 と約 $3,394 でほぼ同じ額です
- C の Archive は Regional だけで使えます。Multi-AZ の Archive は 10 TiB で約 $378、100 TiB で約 $3,779 です
- D の 100 TiB は、最大の要求 5,120 MiBps が EFS One Zone の上限（読み取り 3 GiBps）を超えます。上限は引き上げられないので、Regional にするか、ファイルシステムを分けます。分けても読み書きの量は同じなので、月額は約 $28,134 です
- FSx for ONTAP の第 1 世代は、Single-AZ も東京で最大 2,048 MBps です（[Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)）。D の 100 TiB は、第 2 世代 Single-AZ の 6,144 MBps（$2.013 / MBps-月）で計算しました
- A に重複排除と圧縮の削減（FSx for ONTAP 65%、FSx for Windows 50%）を見込んだ Single-AZ の値は、10 TiB と 100 TiB の順に、FSx for ONTAP が約 $340 と約 $3,907、FSx for Windows の SSD が約 $1,123 と約 $13,169、HDD が約 $406 と約 $6,001 です

---

## 使用感の違い

**コールドデータを読んだときの待ちと、同時に出せる I/O の数が、サービスで違います。**

| 観点 | Amazon EFS | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| コールドデータを読む | IA と Archive は、最初のバイトまで数十ミリ秒 | capacity pool は数十ミリ秒。階層化ポリシー `All` を測ると、遅延の中央値は 25〜30 ms の水準（キュー深度 4 以上） | コールドデータという区分がない。HDD はユーザーガイドが 1 桁ミリ秒台の遅延と書く |
| 同時に I/O を出すと | EFS の文書にある範囲 | キュー深度に比例して IOPS が伸びた（73 から 7,893 IOPS） | SSD は SSD IOPS で止まる。HDD は約 160 IOPS で止まり、深度を増やしても伸びなかった |
| ファイル単位かブロック単位か | ファイルごとに移る | ブロックごとに移る。読んだブロックだけを SSD に戻せる（`Auto`） | 区分なし |

HDD と階層化ポリシー `All` の値は、東京リージョンで、SSD と同じテストを流した測定です（[検証済みのノート](../../domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md)）。各 1 回の測定で、一般的な上限ではありません。**ファイルかブロックかの違いは、測定で次のように現れました。** EFS は、初回アクセス時に戻す設定だと 1 MiB の部分読みでもファイル全体が Standard へ戻り、戻さない設定では IA と Archive に残りました。FSx for ONTAP の `Auto`（取得ポリシー `default`）は、64 KiB を読んだ位置だけが SSD の速さに戻り、隣はコールドのままでした。各 1〜2 回の測定です（[EFS の測定](../../domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md)、[FSx for ONTAP の測定](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）。

---

## ボリュームごとの階層化ポリシーと、同じテストでの性能

**FSx for ONTAP は階層化ポリシーをボリュームごとに選べ、FSx for Windows は全共有が同じ層です。** ホットデータは SSD、コールドデータは安い層、という配置を 1 つのファイルシステムで組めるのは、FSx for ONTAP です。

![SMB のクライアントから、FSx for ONTAP のボリューム A（階層化ポリシー None）、ボリューム B（Auto）、ボリューム C（All）と、FSx for Windows の全共有が同じ層（SSD か HDD）への接続を示した図](../../../_assets/images/fsx-tiering-per-volume.svg)

図の内容は、次の表と同じです（[暗い背景の版](../../../_assets/images/fsx-tiering-per-volume-dark.svg)、[English](../../../_assets/images/fsx-tiering-per-volume-en.svg)）。

| 観点 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| 層を選ぶ単位 | ボリューム（`None`、`Auto`、`All`、`Snapshot Only`） | ファイルシステム全体（SSD か HDD） |
| ホットデータを SSD に置く | `None` のボリューム | SSD のファイルシステム |
| コールドデータを安い層に置く | `Auto` または `All` のボリューム | 設定がない。ファイルシステムを分ける |
| 運用の項目 | ボリュームごとのポリシー、冷却期間、取得ポリシー | 層は作成時に 1 回 |

**同じ日、同じ 256 MBps、SSD 1,024 GiB で測ると、階層化ポリシー `None` の FSx for ONTAP は、FSx for Windows の SSD より高い IOPS でした。** 各 1 回の測定で、一般的な上限ではありません（[検証済みのノート](../../domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md)）。

| テスト（8 KiB など、書き込みスルー） | FSx for ONTAP（`None`） | FSx for Windows（SSD、12-26） |
|---|---|---|
| 4 KiB ランダム書き込み | 16,394 IOPS | 3,112 IOPS |
| 1 GiB のファイル 80 個への同時の I/O | 46,416 IOPS | 3,124 IOPS |
| 8 KiB ランダム、キュー深度 32 | 4,154 IOPS | 919 IOPS（12-21 の測定は 3,116 IOPS） |
| 書き込みキャッシュありの書き込みの直後 | 4,345 IOPS | 923 IOPS |

![キュー深度 1、8、32 の IOPS。FSx for Windows の SSD は 12-26 の測定で約 920 で一定、12-21 の測定で約 3,100 で一定。階層化ポリシー None は 3,170、3,793、4,154。階層化ポリシー All は 73、1,695、7,893。HDD は約 165 で一定。](../../../_assets/images/charts/chart-tiering-none-queue-depth.svg)

図の数値は、[検証済みのノート](../../domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md)の表と同じです（[暗い背景の版](../../../_assets/images/charts/chart-tiering-none-queue-depth-dark.svg)、[English](../../../_assets/images/charts/chart-tiering-none-queue-depth-en.svg)）。FSx for Windows の SSD は、同じ順序の 21 本を 2 回測ったところ、値が下がるテストが回ごとに違いました。階層化ポリシー `None` は、コールドデータも SSD に置くので、月額は構成 A の約 $4,033 です。**この配置を 1 つのファイルシステムで組む設計案**は、[別のノート](../../domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md)にあります。1 つのファイルシステムに 3 つのポリシーを同時に置いた構成は、測っていません。

---

## 選び方

**コールドデータの割合が大きいときは、階層化があるサービスで月額が下がります。割合が小さく、SMB と Windows の機能が要るときは、FSx for Windows の月額は割合に左右されません。**

| 状況 | 選択肢 | 確認すること |
|---|---|---|
| コールドデータが 5〜80% で、保管料を自動で下げたい | EFS または FSx for ONTAP | コールドデータを読む頻度（再処理、埋め込み生成）と、数十ミリ秒の待ちの許容 |
| Windows の機能（DFS-R、Windows ACL、既存の AD 運用）を中心に使う | FSx for Windows | スループットキャパシティの確保の大きさ。HDD で足りるか、SSD が要るか |
| SMB で、コールドデータの保管料も下げたい | FSx for ONTAP | 最小構成（SSD 1,024 GiB など）と、SSD の使用率 80% 以下の運用 |
| ホットデータとコールドデータが混ざり、SMB で使う | FSx for ONTAP（ボリュームごとに階層化ポリシー） | ボリュームの分け方、`Auto` が動き出す条件（SSD の使用率 50% 超）、スループットキャパシティが全ボリュームで共有されること |
| コールドデータがほぼない | 3 つとも成り立つ | 最小構成と確保量の課金（EFS は 0 から、FSx for ONTAP と FSx for Windows は確保した量から） |

**どれにも制約があります。** EFS は、読み書きの課金が量に比例し、Archive を使うと Bursting と Provisioned に戻せません。FSx for ONTAP は、最小構成の月額があり、SSD の使用率が 50% 以下だと階層化ポリシー `Auto` が動きません。FSx for Windows は、階層化がなく、容量を減らせません。どのサービスが優れているかを示すものではありません。

---

## 見積もる前の確認項目

1. **コールドデータの割合**: 最後にアクセスされた日の分布を、ファイルサーバーの監査ログやアクセス時刻から取ります。割合を決めずに、階層化の効果を見積もれません
2. **コールドデータを読む頻度と量**: 再処理、埋め込み生成、全件のウイルススキャンがあるか。EFS は読んだ GB、FSx for ONTAP はリクエスト数、FSx for Windows は 0 です
3. **必要なスループットと課金の形**: FSx for Windows と FSx for ONTAP は確保した量に課金します。EFS の Elastic は読み書きした量（読み取り $0.04 / GB、書き込み $0.07 / GB）に課金します。月に読み書きする量と最大の要求を見積もり、[スループットと IOPS の課金](#スループットと-iops-の課金)の表で引きます。EFS で IA へ移す量が多いと、Bursting と Provisioned の基準が下がります
4. **性能の下限**: FSx for Windows の HDD は、IOPS が 1 TiB あたり基準 12、バースト 80 です。バーストを使い切ると基準に下がるので、同時に出す I/O が多い共有では、SSD が要ります
5. **容量の変更**: FSx for Windows は、容量を減らせません。多めに確保する前に、増やせる速さ（1 回に 10% 以上、6 時間おき）を確かめます

---

## 測っていないこと

- EFS の請求額（アクセス料と階層化の料金）と、Standard へ戻ったファイルが再び IA へ移る時間（理由: 時間。測定した範囲は検証済みのノートにあります）
- 重複排除による削減率（理由: 範囲外。ユーザーガイドの値を引用しました）
- コールドデータを読むときの FSx for ONTAP の capacity pool の操作数と、請求されるリクエスト数の対応（理由: 時間。操作数は検証済みのノートにあり、請求の反映には日数がかかります）
- データ転送とバックアップの費用（理由: 範囲外。試算に含めていません）
- FSx for ONTAP の S3 Access Points で読むときの S3 リクエストの単価（理由: 時間。FSx for ONTAP の料金ページは S3 の料金を参照するとだけ書きます）
- 階層化ポリシー `Auto` を SMB の 21 本のテストにかけた値と、1 つのファイルシステムに 3 つのポリシーを同時に置いた構成（理由: 予算と時間）
- FSx for ONTAP の第 3 世代の月額（理由: 範囲外）

---

## 参照した一次情報

| 出典 | 使った内容 | 確認日 |
|---|---|---|
| [Managing storage on FSx for Windows File Server](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-storage-configuration.html) | ストレージの種類、HDD から SSD への変更、容量の増加のみ、重複排除の削減率 | 2026-12-26（全文） |
| [FSx for Windows File Server performance](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/performance.html) | HDD のディスクの IOPS（1 TiB あたり基準 12、バースト 80）、HDD の遅延、勧める最小のスループット | 2026-12-26（全文） |
| AWS Price List API（`AmazonFSx`、`Asia Pacific (Tokyo)`、`Windows`） | FSx for Windows の単価。2026-12-22 公開、適用開始 2026-12-01 | 2026-12-26 |
| [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md) | EFS と FSx for ONTAP の単価、階層化の仕組み、試算の前提 | 2026-12-25 |
| AWS Price List API（`AmazonFSx` と `AmazonS3`、`Asia Pacific (Tokyo)`） | FSx for ONTAP の capacity pool のリクエスト単価、S3 Standard と Standard-IA の保管と GET・PUT の単価 | 2026-12-28 |
| [Amazon EFS quotas](https://docs.aws.amazon.com/efs/latest/ug/limits.html) | Microsoft Windows からの利用はサポート対象外、Provisioned の既定の上限 | 2026-12-28 |
| [Amazon EFS and Amazon FSx for Windows（比較ページ）](https://aws.amazon.com/compare/efs-and-fsx-for-windows/) | Windows のファイル共有に FSx for Windows を挙げていること | 2026-12-28 |
| [What is FSx for Windows File Server?](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html) | HDD が部門の共有とホームディレクトリ向けであること | 2026-12-28 |
| [FSx for Windows File Server quotas](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/limits.html) | 1 つのファイルシステムの保管容量の上限（64 TiB） | 2026-12-28（全文） |
| [FSx for Windows File Server pricing](https://aws.amazon.com/fsx/windows/pricing/) | 重複排除の典型的な削減率 | 2026-12-28 |
| [Managing storage capacity（FSx for ONTAP）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html) | ストレージ効率の典型的な削減率 | 2026-12-28 |

---

## 比較時点

2026-12-26 時点の情報です。**機能と単価は変わります。** 設計に使う前に各出典の現行版を確認してください。

---

## 関連ドキュメント

- [比較マトリクス](README.md): このディレクトリのハブ
- [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md): 鮮度、復旧点、改ざん耐性を含む 2 者の比較
- [階層化ポリシーの比較](tiering-policies.md)
- [ファイルストレージの選択肢の比較](file-storage-options.md)
- [課金は「確保した量」と「使った量」に分かれる](../../domains/cost/notes/provisioned-versus-consumed.md)
- [階層化ポリシー All と FSx for Windows の HDD は、SSD と同じテストでどう違うか？](../../domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md)
- [階層化ポリシー None の FSx for ONTAP と FSx for Windows の SSD を、同じテストで比べるとどうなるか？](../../domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md)
- [1 つの FSx for ONTAP で、ボリュームごとに None、Auto、All を使い分ける設計案](../../domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md)
- [知見の分類ポリシー](../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

<!-- lang-switcher:start -->
🌐 [日本語](file-storage-tiering-and-cost.md) | [English](../../../en/reference/comparison/file-storage-tiering-and-cost.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
