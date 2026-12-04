---
title: 使った容量に課金される EBS の gp3a は、使用率が低く大きいボリュームで安くなり、小さいボリュームでは高くなる — FSx for ONTAP の比較の前提も変わる
lifecycle: [assess, design, optimize]
domains: [block-storage, cost]
evidence: verified
verified_on: 2026-12-01
region: ap-northeast-1
lang: ja
---
# EBS の Adaptive Volumes と TRIM

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)

---

## 結論

**2026-11 に、使った容量にだけ課金される EBS のボリュームタイプ `gp3a` と `io2a`（Adaptive Volumes）が提供され始めました。** 確保したサイズではなく、書き込まれて使われているデータの量に課金されます。

- **`gp3a` は、確保したサイズが大きく、使用率が低いボリュームで安くなります。** 東京リージョンの公開単価で、1,024 GiB を確保して 20% を使う場合、`gp3` の $98.30 / 月に対し、`gp3a` は $43.66 / 月です（どちらも 3,000 IOPS、125 MiB/s）
- **小さいボリュームでは高くなります。** `gp3a` には、`gp3` に無料で付く 3,000 IOPS と 125 MiB/s がなく、指定した IOPS（1,000 以上）とスループットに課金されます。256 GiB を 20% 使う場合でも、`gp3` の $24.58 に対し、`gp3a` は $28.92 です
- **`io2a` は、`io2` と同じ性能で、ストレージの単価が同じか低くなります。** AWS は、マルチ AZ が必要な場合を除き `io2a` を勧めています
- **`gp3a` と `io2a` は、マルチ AZ にできません。**

**FSx for ONTAP との比較の前提も変わります。** これまで「EBS は確保したサイズに課金される」ことが、FSx for ONTAP の重複排除・圧縮・階層化と並べる比較の前提でした。`gp3a` では、EBS も使った容量に課金されます。ただし、EBS は同じデータの複製を減らす機能を持たないので、同じデータを複数のボリュームに持つ場合の比較は変わりません（[EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)）。

> **区分**: `verified`（2026-12-01、ap-northeast-1）— 作成時の既定値、TRIM の既定値、使った容量の推移。単価と仕様は AWS Price List API（東京リージョン、2026-11-01 有効、2026-12-01 取得）と AWS の公式ページの記載です。**下の月額は公開単価を使った算術で、実際の請求額ではありません。**

---

## 用語

| 用語 | 意味 |
|---|---|
| Adaptive Volumes | 使った容量に課金される EBS のボリューム。`gp3a`（汎用）と `io2a`（プロビジョンド IOPS）の 2 つ |
| 使った容量 | ボリュームに書き込まれ、TRIM で解放されていないデータの量。CloudWatch の `VolumeConsumedBytes` で見えます |
| TRIM | OS が、使わなくなったブロックをストレージに伝える標準の命令。Linux では `fstrim` やマウントオプション `discard` で送ります |

---

## `gp3` と `gp3a` の課金の違い

| 項目 | `gp3` | `gp3a` |
|---|---|---|
| ストレージ | 確保したサイズに $0.096 / GB-月 | 使った容量に、500 GB まで $0.096 / GB-月、超えた分に $0.072 / GB-月 |
| IOPS | 3,000 まで無料、超えた分に $0.006 / IOPS-月 | 指定した値すべてに $0.006 / IOPS-月。指定できる下限は 1,000。東京で 500 を指定して作ると、エラーにならず 3,000 IOPS で作られました（2026-12-01、2 回） |
| スループット | 125 MiB/s まで無料、超えた分に $0.048 / MiBps-月 | 指定した値すべてに $0.048 / MiBps-月 |
| TRIM | 既定で無効（2026-11 から有効にできる） | 既定で有効 |
| マルチ AZ | 使える | 使えない |
| 既存ボリュームからの変更 | — | `gp3` から Elastic Volumes で無停止で変更できる |

単価は東京リージョンです。

---

## 月額の算術

東京リージョンの公開単価で、IOPS とスループットを `gp3` の無料分と同じ 3,000 IOPS、125 MiB/s にそろえた場合と、`gp3a` を最小の 1,000 IOPS、125 MiB/s にした場合です。ストレージ、IOPS、スループットの料金だけを含み、Snapshot は含みません。AWS の料金表の GB は 1024³ バイトなので、GiB の値をそのまま掛けています。

計算に使った式は次のとおりです。S は確保したサイズ、U は使った容量（どちらも GiB）、I は IOPS、T はスループット（MiB/s）です。

```text
gp3  = 0.096 × S + 0.006 × max(I − 3000, 0) + 0.048 × max(T − 125, 0)
gp3a = 0.096 × min(U, 500) + 0.072 × max(U − 500, 0) + 0.006 × I + 0.048 × T
```

| 確保したサイズ | 使用率 | 使った容量 | `gp3` | `gp3a`（3,000 IOPS / 125 MiB/s） | `gp3a`（1,000 IOPS / 125 MiB/s） |
|---|---|---|---|---|---|
| 256 GiB | 20% | 51.2 GiB | $24.58 | $28.92 | $16.92 |
| 256 GiB | 80% | 204.8 GiB | $24.58 | $43.66 | $31.66 |
| 1,024 GiB | 20% | 204.8 GiB | $98.30 | $43.66 | $31.66 |
| 1,024 GiB | 50% | 512 GiB | $98.30 | $72.86 | $60.86 |
| 1,024 GiB | 80% | 819.2 GiB | $98.30 | $94.98 | $82.98 |
| 4,096 GiB | 20% | 819.2 GiB | $393.22 | $94.98 | $82.98 |
| 4,096 GiB | 80% | 3,276.8 GiB | $393.22 | $271.93 | $259.93 |

同じ 3,000 IOPS、125 MiB/s で比べたとき、月額が入れ替わる使った容量は次のとおりです。

| 確保したサイズ | `gp3a` のほうが安い範囲 | 入れ替わる点の使用率 |
|---|---|---|
| 256 GiB | 使った容量が約 6 GiB まで | 約 2% |
| 1,024 GiB | 使った容量が約 865 GiB まで | 約 85% |
| 4,096 GiB | すべて使っても `gp3a` のほうが安い | — |

4,096 GiB で入れ替わらないのは、500 GB を超えた分の `gp3a` の単価が `gp3` より低いためです。

AWS は、使われない領域が 250 GB を超えるか、保存するデータが 1.5 TB を超えるなら `gp3a`、そうでなければ `gp3` を選ぶよう案内しています。この案内は、`gp3a` を `gp3` の無料分と同じ 3,000 IOPS、125 MB/s で作る前提です。**この案内は、上の算術より `gp3` 寄りです。** 1,024 GiB を 80% 使う場合、使われない領域は約 205 GiB で案内では `gp3` ですが、算術では `gp3a` が月 $3.32 安くなります。差が小さい範囲では、IOPS とスループットの必要量で決めます。

---

## 東京で確かめたこと

東京リージョン、2026-12-01、AWS の API と CloudWatch で確かめました。`TrimOnAttach` と `TrimState` は、手元の AWS CLI 2.38.3 の `describe-volumes` が返さなかったので、AWS SDK for Python（boto3 1.44.16）で読みました。

| 確かめたこと | 結果 |
|---|---|
| `gp3a` を IOPS の指定なしで作成 | 3,000 IOPS、125 MiB/s で作られた |
| `gp3a` を 500 IOPS で作成（ドキュメントの下限は 1,000） | エラーにならず 3,000 IOPS で作られた（2 回） |
| `io2a` を 100 IOPS で作成 | 作られた。スループットは指定しない |
| `TrimOnAttach` | `gp3a` と `io2a` は指定なしで `enabled`、`gp3` は `disabled` |
| 接続したときの `TrimState`（`gp3a`） | `enabled` |
| `gp3` から `gp3a` への変更（10 GiB、接続なし） | `modify-volume` がすぐに受け付け、15 秒後に `gp3a` になった |
| `gp3a` をマルチ AZ で作成 | EC2 の API が拒否した（`UnknownVolumeType`） |

### 使った容量の推移

20 GiB の `gp3a`（1,000 IOPS、125 MiB/s）に XFS を作り、`t3.micro` から書き込みと削除を行いました。CloudWatch の `VolumeConsumedBytes` は 1 時間ごとの値です。

| 段階 | 操作 | ファイルシステムの使用量（`df`） | `VolumeConsumedBytes` |
|---|---|---|---|
| 開始 | マウント後 | 1 GiB | — |
| 1 | 4 GiB を書き込み | 5 GiB | 4.07 GiB |
| 2 | 6 GiB を追加で書き込み | 11 GiB | 10.07 GiB |
| 3 | 6 GiB を削除し、`fstrim` を実行 | 5 GiB | 取得できていない |

- 書き込んだ量が、1 時間ごとの `VolumeConsumedBytes` に反映されました。`df` の使用量より約 1 GiB 小さいのは、XFS が作成時に使う領域を、`VolumeConsumedBytes` が数えていないためと考えられますが、確かめていません
- 段階 3 の値は、ボリュームを `fstrim` の約 1 時間以内に削除したため、CloudWatch に出ませんでした。**`fstrim` で `VolumeConsumedBytes` が下がることは、この確認では測れていません。** ゲスト側の `df` が 5 GiB に戻ったことだけを確認しました

## TRIM の扱い

**`gp3a` と `io2a` では、使った容量を下げるのに TRIM が要ります。** ファイルを消しても、OS が TRIM を送るまで、そのブロックは使った容量に数えられます。

| 項目 | 内容 |
|---|---|
| 既定値 | `gp3a` と `io2a` は作成時から `TrimOnAttach` が有効。ほかのボリュームタイプは既定で無効 |
| 既存のボリューム | 設定を変えたあと、デタッチして再アタッチすると有効になる |
| 前提 | Nitro ベースのインスタンス |
| `gp3a` / `io2a` 以外での効果 | 削除したブロックが、以降に作る Snapshot に含まれなくなる。ボリュームの料金は、確保したサイズのまま |
| 既存の Snapshot | 変わらない |

---

## FSx for ONTAP と比べるときに変わる前提

| 比べる観点 | これまでの前提 | `gp3a` での前提 |
|---|---|---|
| 使っていない領域 | EBS は確保したサイズに課金。FSx for ONTAP は、ボリュームが thin provisioning で、ファイルシステムに確保した SSD に課金 | EBS も、使った容量にだけ課金。FSx for ONTAP の SSD は、確保した容量に課金されたまま。第 2 世代と第 3 世代は、SSD の確保容量を減らせる |
| 同じデータの複製 | EBS は複製の数だけボリュームを持つ。FSx for ONTAP は FlexClone でデータをコピーしない | 変わらない。`gp3a` でも、複製の数だけ使った容量が増える |
| 読まれないデータ | EBS は SSD のまま。FSx for ONTAP は容量プールへ階層化できる | 変わらない。`gp3a` には階層化はない |
| AZ 障害への備え | EBS のマルチ AZ ボリュームは `gp3` と `io2` | `gp3a` と `io2a` はマルチ AZ にできない |

**FSx for ONTAP と並べる前に、`gp3a` で 1 台用のボリュームの費用が下がる場合があることを確かめます。** 費用を理由に FSx for ONTAP を検討していた 1 台用のボリュームでは、`gp3a` で要件を満たす場合があります。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws ec2 describe-volumes --filters Name=volume-type,Values=gp3` で、大きい `gp3` を列挙する | 候補のボリューム |
| 2 | CloudWatch の `AWS/EBS` 名前空間の `VolumeConsumedBytes`（1 時間ごと）を、そのボリュームで読む | 使った容量。`gp3a` で出ることは確かめました。`gp3` で出るかは確かめていません |
| 3 | 上の表と同じ式で、`gp3` と `gp3a` の月額を比べる | `gp3a` に変えると下がるか |
| 4 | 検証用のボリュームで、`aws ec2 modify-volume --volume-type gp3a` を実行する | 無停止で変わるか |
| 5 | デタッチと再アタッチのあと、`describe-volumes` の `Attachments[].TrimState` が `enabled` か確かめる | TRIM が効く状態か |
| 6 | ファイルを消して `fstrim` を実行し、数時間後に `VolumeConsumedBytes` を読む | 使った容量が下がるか |

`gp3a` は IOPS とスループットを指定する前提です。**`gp3` の無料分より低い IOPS にすると、性能が下がりえます。** 本番の前に、Snapshot から作ったボリュームで確かめます。

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| `gp3a` は `gp3` より常に安い | 小さいボリュームでは高くなります。無料の 3,000 IOPS と 125 MiB/s がないためです |
| ファイルを消せば料金が下がる | OS が TRIM を送るまで下がりません |
| `gp3a` はマルチ AZ にできる | できません |
| `gp3a` を使えば FSx for ONTAP の重複排除や FlexClone と同じ効果がある | 使っていない領域に課金されないだけです。同じデータの複製は、その数だけ数えられます |
| FSx for ONTAP の SSD は使った分だけ課金される | ボリュームは thin provisioning ですが、SSD はファイルシステムに確保した容量に課金されます |

---

## 参照した一次情報

| 論点 | 出典 |
|---|---|
| Adaptive Volumes の提供開始、課金、TRIM の既定値、選び方の案内 | [AWS: Amazon EBS announces Adaptive Volumes](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-adaptive-volumes/)、[AWS: Amazon EBS Adaptive Volumes](https://aws.amazon.com/ebs/adaptive-volumes/) |
| `gp3a` の課金の 2 段、無料分がないこと、性能と耐久性 | [AWS: Amazon EBS General Purpose SSD volumes](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html) |
| IOPS の範囲（`gp3a` 1,000〜80,000、既定 3,000） | [AWS: ModifyVolume の Iops](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_ModifyVolume.html) |
| 料金の例、500 GB を超えた分の単価 | [AWS: Amazon EBS pricing](https://aws.amazon.com/ebs/pricing/) |
| 全ボリュームタイプでの TRIM | [AWS: Amazon EBS adds TRIM support for all volume types](https://aws.amazon.com/about-aws/whats-new/2026/11/ebs-trim-command-all-volume-types/) |
| FSx for ONTAP のボリュームの thin provisioning、第 2 世代と第 3 世代での SSD の減少 | [AWS: How FSx for ONTAP works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-it-works-fsx-ontap.html) |
| 東京の単価 | AWS Price List API（`AmazonEC2`、`ap-northeast-1`、有効日 2026-11-01、取得 2026-12-01） |

---

## 関連ドキュメント

- [EBS マルチ AZ ボリュームと FSx for ONTAP マルチ AZ の使い分け](ebs-multi-az-volumes-and-fsx-multi-az.md)
- [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](when-ebs-stops-being-the-cheaper-answer.md)
- [ブロックストレージの選択肢の比較](../../../reference/comparison/block-storage-options.md)
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Block Storage](../README.md)
