---
title: 1 台のホストが AZ をまたいで使うブロックは EBS マルチ AZ が素直で、FSx for ONTAP Multi-AZ は共有・自動切り替え・ファイル提供で分かれる
lifecycle: [assess, design]
domains: [block-storage, cost, performance, data-protection]
evidence: verified
verified_on: 2026-12-01
region: ap-northeast-1
lang: ja
---
# EBS マルチ AZ ボリュームと FSx for ONTAP Multi-AZ の使い分け

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)

---

## 結論

**接続するホストが 1 台で、ブロックだけを AZ 障害に備えて持ちたいなら、Amazon EBS のマルチ AZ ボリューム（2026-11 に提供開始）が素直です。** 起動ディスクにも使え、1 GiB から作れます。東京リージョンの gp3 で 1,024 GiB なら月額約 $196.61（ストレージのみ）で、FSx for ONTAP Multi-AZ 第 2 世代の最小構成（月額約 $1,516.03）の約 13% です。

**FSx for ONTAP Multi-AZ が必要になるのは、次の 4 つのどれかに当てはまるときです。**

1. 同じデータを複数のホストが同時に使う（EBS のマルチ AZ ボリュームは Multi-Attach に対応していません）
2. AZ 障害で、人が操作せずに切り替わってほしい（EBS は `FailoverVolumes` を呼ぶ手動操作で、自動では切り替わりません）
3. 同じデータを NFS・SMB・S3 Access Points でも出す
4. Snapshot・FlexClone・SnapMirror を、ストレージ側の機能として使う

**FSx for ONTAP にも制約があります。** 第 2 世代 Multi-AZ の最小構成は月額約 $1,516.03 から、起動ディスクにはできず、ブロックで使うときはクライアント側のマルチパスを自分で構成します。

**書き込みの時間では、この 2 つのどちらを選ぶかを決められません。** 東京の同一クライアントで測った 4 KiB の同期書き込みは、3 ラウンドの平均で、EBS 単独 AZ gp3 が約 0.90 ms、EBS マルチ AZ gp3 が約 2.55 ms、FSx for ONTAP Multi-AZ（NFS）が約 1.98 ms でした。EBS はブロックデバイスへ直接、FSx for ONTAP は NFS で測っているので、差が複製方式の違いかプロトコルの違いかを切り分けられません。詳しくは[測定の範囲](#測定の範囲と測っていないこと)に書きます。

> **区分**: 測定値は `verified`（2026-12-01、ap-northeast-1、1 環境・各 3 回）、仕様と単価は AWS 公式ドキュメントと Price List API の記載です。**単価の計算は公開単価を使った算術であって、本番の見積りではありません。**

---

## 用語

| 用語 | 意味 |
|---|---|
| EBS マルチ AZ ボリューム | 作成時に standby の AZ を指定し、書き込みを 2 つの AZ に同期して保存する EBS ボリューム（`gp3` / `io2`）。standby 側では、フェイルオーバーするまで読み書きもマウントもできません |
| `FailoverVolumes` | EBS マルチ AZ ボリュームの active と standby の AZ を入れ替える API。呼ぶのは利用者です |
| FSx for ONTAP Multi-AZ | 1 組の HA ペアのファイルサーバーを 2 つの AZ に置き、書き込みを AZ 間で同期複製するデプロイタイプ |
| スループット容量 | FSx for ONTAP のファイルシステムに指定する処理能力で、MBps 単位。料金の軸です |
| SVM | FSx for ONTAP のファイルシステムの中に作る、NFS や iSCSI の接続先を持つ論理サーバー |
| 同期書き込み | 保存先に記録されてから完了を返す書き込み。測定では `dd` の `oflag=direct,dsync` で 4 KiB ずつ書きました |

---

## 構成の比較

| 観点 | EBS マルチ AZ ボリューム（`gp3` / `io2`） | FSx for ONTAP Multi-AZ |
|---|---|---|
| 提供するもの | ブロックデバイス | NFS・SMB・iSCSI・NVMe/TCP・S3 Access Points |
| 同時に使えるホスト | 1 台（Multi-Attach 非対応） | 複数 |
| AZ 障害時のデータ | 2 つの AZ に同期。**RPO 0** と文書化 | 2 つの AZ のファイルサーバーに同期して複製と文書化。RPO の数値は、確認したページに見つかっていません |
| AZ 障害時の切り替え | **手動**。利用者が障害を検知して `FailoverVolumes` を呼ぶ。呼んだあとのストレージの切り替えは、10 秒未満（99%）を目標に設計 | **自動**。障害の検知から standby の昇格まで、通常 60 秒未満と文書化。NFS と SMB のクライアントは同じ IP のまま継続 |
| 切り替えのあとに利用者がすること | 新しい active 側の AZ で、インスタンスの用意、マウント、アプリの起動、トラフィックの向け直し | iSCSI と NVMe/TCP は、クライアント側のマルチパスが経路を切り替える。NFS と SMB は操作不要 |
| 起動ディスク | **可** | 不可 |
| 最小の構成 | 1 GiB から | SSD 1,024 GiB とスループット容量 384 MBps（第 2 世代） |
| 非対応の機能 | Multi-Attach、Fast Snapshot Restore、ボリュームコピー、AWS Fault Injection Service、Auto Scaling グループ、スポットインスタンス | ブロックに固有の制約（HA ペア数の上限など）は[ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md)にあります |
| 既存ボリュームからの変更 | **その場では変換できない。** Snapshot から作り直す | デプロイタイプは作成後に変えられない |
| Snapshot | multi-AZ の設定は Snapshot と AMI に引き継がれない | 確保済み SSD 容量を消費 |
| 課金 | 単独 AZ の 2 倍（`gp3` ストレージ $0.192 / GB-月） | ファイルシステム単位（SSD $0.300 / GB-月 + スループット容量 $3.148 / MBps-月） |

出典はこの節の末尾の[参照した一次情報](#参照した一次情報)にあります。

---

## 書き込みレイテンシの測定

### 測定環境

| 項目 | 値 |
|---|---|
| リージョン・日付 | ap-northeast-1、2026-12-01 |
| クライアント | EC2 `t3.small` 1 台、Amazon Linux 2023、`apne1-az4` |
| EBS 単独 AZ | `gp3` 11 GiB、3,000 IOPS、125 MiB/s、`apne1-az4` |
| EBS マルチ AZ | `gp3` 10 GiB、3,000 IOPS、125 MiB/s、active `apne1-az4`、standby `apne1-az1`。複製が `in-sync` / `ready` になってから測定 |
| ボリュームの大きさが違う理由 | 同じインスタンスに接続した 2 つのボリュームを、OS から見たサイズで見分けるため。性能は、どちらも 3,000 IOPS、125 MiB/s の指定値 |
| FSx for ONTAP | `MULTI_AZ_2`（第 2 世代 Multi-AZ）、HA ペア 1 組、SSD 1,024 GiB、スループット容量 384 MBps、preferred `apne1-az4`、standby `apne1-az1`。ボリュームは 20 GiB、セキュリティスタイル UNIX、階層化なし、重複排除と圧縮なし。ONTAP のバージョンは、ファイルシステムの削除前に取得しておらず、記録していません |
| 接続 | EBS はブロックデバイスを直接。FSx for ONTAP は SVM の NFS エンドポイントへ NFSv4.1 でマウント |
| 負荷 | 4 KiB の同期書き込みを 3,000 回、1 本ずつ順に（キュー深度 1）。FSx for ONTAP は、事前に 16 MiB を書いたファイルへ `conv=notrunc` で上書き |
| 繰り返し | 3 ラウンド。各ラウンドで 3 つの宛先を同じ順に測定 |

### 結果

1 回の書き込みにかかった時間です。`dd` の所要時間を 3,000 で割りました。

| 宛先 | ラウンド 1 | ラウンド 2 | ラウンド 3 | 3 ラウンドの平均 |
|---|---|---|---|---|
| EBS 単独 AZ `gp3` | 0.893 ms | 0.895 ms | 0.897 ms | 0.895 ms |
| EBS マルチ AZ `gp3` | 2.589 ms | 2.532 ms | 2.529 ms | 2.550 ms |
| FSx for ONTAP Multi-AZ（NFSv4.1） | 1.984 ms | 1.976 ms | 1.971 ms | 1.977 ms |

EBS のマルチ AZ ボリュームは、同じ `gp3` の単独 AZ より、1 回の同期書き込みが約 1.7 ms 長くなりました。EBS のドキュメントは、マルチ AZ の書き込み時間を、単独 AZ の書き込み時間に AZ 間の往復時間と少しの複製の処理を足した値と説明しています。AZ 間の往復時間そのものは測っていません。

別のクライアント（`t3.micro`）で EBS だけを 2 ラウンド測った別の実行でも、単独 AZ が約 0.9 ms、マルチ AZ が約 2.5 ms でした。

### 測定の範囲と測っていないこと

- **EBS はブロック、FSx for ONTAP は NFS です。** プロトコルの処理時間が含まれるので、2 つの差はストレージの複製方式の差だけを表しません。
- **FSx for ONTAP の Single-AZ を同じ条件で測っていません。** そのため、AZ をまたぐ複製が FSx for ONTAP でどれだけの時間を足すかは分かりません。
- **キュー深度 1 だけです。** 並列度を上げたときの IOPS は測っていません。EBS のドキュメントは、マルチ AZ の書き込み IOPS が単独 AZ より下がりうるとしており、キュー深度を上げて測るよう書いています。
- **iSCSI と NVMe/TCP は測っていません。**
- **`io2` は測っていません。**
- **FSx for ONTAP のフェイルオーバー時間は測っていません。** 60 秒未満は AWS ドキュメントの記載です。
- 1 つのクライアント、1 つの AZ の組み合わせ、各 3 ラウンドです。AZ の組み合わせによって AZ 間の往復時間は変わります。

---

## EBS マルチ AZ ボリュームで確認した動作

東京リージョン、2026-12-01、10 GiB の `gp3`、active `apne1-az4`、standby `apne1-az1` です。

| 確認した動作 | 結果 |
|---|---|
| 作成から `available` まで | 8.5 秒 |
| 複製の状態 | インスタンスに接続せず書き込まない間は、150 秒たっても `ReplicationDataState` と `FailoverReadiness` が `insufficient-data` のまま。インスタンスへ接続して書き込みが始まってから 93.7 秒で `in-sync` / `ready` |
| `FailoverVolumes` | `SourceActiveAvailabilityZone` の指定が必須。呼び出しから 2.2 秒で `describe-volumes` が示す active の AZ が入れ替わった（対象は 1 ボリューム、インスタンスに接続したまま）。測ったのは AZ の表示が入れ替わるまでで、アプリの I/O が再開するまでの時間は測っていない |
| Multi-Attach の有効化 | 拒否（`InvalidParameterCombination`） |
| `CopyVolumes` | 拒否（`UnsupportedOperation`） |
| 単独 AZ のボリュームのその場での変換 | 拒否（`InvalidParameterValue`） |
| `gp3a` との組み合わせ | 作成を拒否（`UnknownVolumeType`）。`gp3a` の単独 AZ での作成は成功 |

---

## 月額の算術

東京リージョンの公開単価（EBS は 2026-11-01 有効・2026-12-01 取得、FSx for ONTAP は [EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)の単価表）で、**1 台のホストが 1,024 GiB を使う場合のストレージ部分**を計算します。IOPS とスループットは、`gp3` に含まれる 3,000 IOPS と 125 MiB/s の範囲です。

| 構成 | 計算 | 月額 |
|---|---|---|
| EBS 単独 AZ `gp3` | 1,024 × $0.096 | $98.30 |
| EBS マルチ AZ `gp3` | 1,024 × $0.192 | **$196.61** |
| FSx for ONTAP Multi-AZ 第 2 世代の最小構成 | SSD 1,024 × $0.300 + スループット容量 384 × $3.148 | **$1,516.03** |

**FSx for ONTAP の SSD は GB 単価でも EBS より高く、スループット容量が別に乗ります。** FSx for ONTAP が総額で入れ替わる条件は、同じデータの複製の数や、階層化・重複排除・圧縮で変わります。条件の式は [EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)にあります。

**使った容量だけに課金される `gp3a` / `io2a`（2026-11）は、単独 AZ の EBS を安くしますが、マルチ AZ には使えません。** 東京の `gp3a` は、保存量が 500 GB までは $0.096 / GB-月、超えた分は $0.072 です。`gp3` と違い、3,000 IOPS と 125 MiB/s の無償分は付かず、IOPS とスループットは指定した値に課金されます。

---

## 選び方

| 要件 | 選ぶもの | 理由 |
|---|---|---|
| 1 台のホストの起動ディスクを AZ 障害に備えたい | EBS マルチ AZ ボリューム | FSx for ONTAP は起動ディスクにできません |
| 1 台のホストのデータ領域を AZ 障害に備えたい。切り替えを、人が実行するか、自分で組んだ自動化で実行してよい | EBS マルチ AZ ボリューム | 1 GiB から作れ、操作が EC2 の API だけで済みます |
| 1 台のホストのデータ領域を AZ 障害に備えたい。切り替えの検知と実行を、自分で組まずにサービス側へ任せたい | FSx for ONTAP Multi-AZ | EBS では、障害の検知、`FailoverVolumes` の呼び出し、スタンバイ AZ のインスタンスの用意を、自分で実装し運用する必要があります。FSx for ONTAP の自動フェイルオーバーと iSCSI のマルチパスは AWS ドキュメントの記述で、ブロックのプロトコルでもフェイルオーバーでも測っていません |
| 複数のホストが同じデータを同時に使い、AZ をまたぐ | FSx for ONTAP Multi-AZ | EBS のマルチ AZ ボリュームは Multi-Attach に対応していません |
| 同じデータを NFS または SMB でも出す | FSx for ONTAP | EBS はブロックだけです |
| 同じデータを S3 Access Points でも出す | FSx for ONTAP | EBS はブロックだけです |
| Snapshot、FlexClone、SnapMirror を、ストレージ側の機能として使う | FSx for ONTAP | EBS の Snapshot はボリューム単位の EC2 の機能で、FlexClone と SnapMirror に当たる機能は、このノートの範囲では確認していません |
| Auto Scaling グループやスポットインスタンスから、AZ 障害に備えたストレージを使う | FSx for ONTAP（NFS または SMB でマウント） | EBS のマルチ AZ ボリュームは、どちらにも対応していません。FSx for ONTAP を NFS や SMB でマウントする構成に固有の制約は、ドキュメントで見つけていません。この組み合わせは試していません |
| 1 台用で、容量が小さく、費用を最小にしたい | EBS | 1,024 GiB で比べると、FSx for ONTAP Multi-AZ 第 2 世代の最小構成（月額約 $1,516）は、EBS マルチ AZ gp3（約 $197）の約 7.7 倍です。差額は容量で変わります |

**1 台のホストでブロックだけを使う場合に、判断が分かれるのは、切り替えを自動にしたいかどうかです。** EBS のマルチ AZ ボリュームでは AZ 間の複製を AWS が管理しますが、切り替えの判断と実行は利用者が行います。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws ec2 describe-availability-zones` で、使う AZ の ID（`apne1-az4` など）を調べる | AZ 名と AZ ID の対応はアカウントごとに違います |
| 2 | `create-volume` に `--availability-zone-id` と `--multi-availability-zone-configuration 'ConfigurationType=multi-az-1,StandbyAvailabilityZones=[{AvailabilityZoneId=<standby の AZ ID>}]'` を指定する | マルチ AZ ボリュームが作れること |
| 3 | インスタンスへ接続し、`describe-volume-status` で `MultiAvailabilityZoneStatusDetails` が `in-sync` / `ready` になるまで待つ | 複製が追いつき、切り替えが可能になった時刻 |
| 4 | 同じインスタンスに、同じ型の単独 AZ ボリュームも接続する | 比べる対象 |
| 5 | `dd if=/dev/zero of=/dev/<デバイス> bs=4k count=3000 oflag=direct,dsync` の所要時間を 3,000 で割る | 1 回の同期書き込みの時間。書き込み先のデバイスの内容は消えます |
| 6 | `failover-volumes` で、現在の active の AZ を指定して切り替える | `describe-volumes` で AZ が入れ替わるまでの時間 |
| 7 | 検証後に、ボリュームとインスタンスを削除する | 課金の停止 |

**検証用のボリュームでだけ実行してください。** 手順 5 は、書き込み先のデバイスの内容を上書きします。AWS CLI は、`failover-volumes` を含むバージョンが必要です（2.38.3 には含まれていませんでした）。この手順で再現できるのは EBS の 2 構成だけです。FSx for ONTAP は、ボリュームを NFS でマウントし、ファイルに対して同じ `dd` を実行します。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| EBS のマルチ AZ ボリュームがあれば、FSx for ONTAP Multi-AZ は不要 | **接続するホストが 1 台でブロックだけなら、そのとおりです。** 複数ホストの共有、自動の切り替え、ファイルの同時提供が要るなら、FSx for ONTAP のほうです |
| EBS のマルチ AZ ボリュームは AZ 障害で自動で切り替わる | **自動では切り替わりません。** `FailoverVolumes` を呼ぶのは利用者です |
| EBS のマルチ AZ ボリュームは単独 AZ と同じ速さで書ける | 東京の同一条件で、1 回の同期書き込みが約 0.9 ms から約 2.5 ms に増えました |
| FSx for ONTAP Multi-AZ は EBS のマルチ AZ ボリュームより書き込みが遅い | この測定（NFS、キュー深度 1）では、約 2.0 ms と、EBS マルチ AZ の約 2.5 ms より短い結果でした。プロトコルが違うので、一般化はできません |
| 使った容量に課金される `gp3a` は、マルチ AZ にも使える | 作成を拒否されました |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| EBS マルチ AZ ボリュームの提供開始、`gp3` と `io2`、RPO 0 | [AWS: Amazon EBS now supports multi-Availability Zone volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-multi-az-volumes/) |
| 動作、手動のフェイルオーバー、非対応の機能、Snapshot の扱い、リージョンの除外 | [AWS: Amazon EBS Multi-AZ volumes](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) |
| EBS マルチ AZ ボリュームと `gp3a` / `io2a` の料金の考え方 | [AWS: Amazon EBS pricing](https://aws.amazon.com/ebs/pricing/) |
| `gp3a` / `io2a` | [AWS: Amazon EBS announces Adaptive Volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-adaptive-volumes/) |
| Volume Clones | [AWS: Amazon EBS now supports Volume Clones](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-ebs-volume-clones-instant-volume-copies/) |
| 全ボリュームタイプでの TRIM | [AWS: Amazon EBS adds TRIM support for all volume types](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-trim-command-all-volume-types/) |
| FSx for ONTAP の HA ペア、AZ 間の同期複製、自動フェイルオーバー（通常 60 秒未満）、NFS と SMB での IP の維持、iSCSI のマルチパス | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| FSx for ONTAP 第 2 世代の最小 SSD とスループット容量 | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| 東京の単価（EBS） | AWS Price List API（`AmazonEC2`、`ap-northeast-1`、有効日 2026-11-01、取得 2026-12-01） |

---

## 関連ドキュメント

- [ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md) — 共有の意味と最小構成の違い
- [共有ブロックが設計を変える条件](when-shared-block-changes-the-design.md) — AZ をまたぐ要件の行
- [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](when-ebs-stops-being-the-cheaper-answer.md) — 単価の内訳と入れ替わる条件
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)
