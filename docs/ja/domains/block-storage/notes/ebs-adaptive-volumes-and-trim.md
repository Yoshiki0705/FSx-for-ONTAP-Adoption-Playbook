---
title: 使った容量に課金される EBS の gp3a は、使用率が低く大きいボリュームで安くなり、小さいボリュームでは高くなる — FSx for ONTAP の比較の前提も変わる
lifecycle: [assess, design, optimize]
domains: [block-storage, cost]
evidence: verified
verified_on: 2026-12-04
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

> **区分**: `verified`（2026-12-01 と 2026-12-04、ap-northeast-1）— 作成時の既定値、TRIM の既定値、使った容量の推移、`fstrim` のあとの使った容量、Snapshot の大きさ。単価と仕様は AWS Price List API（東京リージョン、2026-11-01 有効、2026-12-01 取得）と AWS の公式ページの記載です。**下の月額は公開単価を使った算術で、実際の請求額ではありません。**

---

## 設計判断の要点

- 1,024 GiB を確保して 20% を使う場合、`gp3` は $98.30 / 月、`gp3a` は $43.66 / 月です（どちらも 3,000 IOPS、125 MiB/s。東京リージョンの公開単価）
- 1,024 GiB では、使った容量が約 865 GiB（約 85%）までなら `gp3a` のほうが安くなります。256 GiB では、約 6 GiB を超えると `gp3` のほうが安くなります。4,096 GiB では、すべて使っても `gp3a` のほうが安くなります
- `gp3a` と `io2a` は、マルチ AZ にできません。AZ 障害への備えが要るなら、`gp3` か `io2` のマルチ AZ ボリュームです
- FSx for ONTAP と比べる前提のうち、「EBS は確保したサイズに課金される」は `gp3a` で変わります。同じデータの複製と、読まれないデータの階層化は変わりません（[EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)）
- 費用を理由に FSx for ONTAP を検討していた 1 台用のボリュームは、先に `gp3a` の月額を確かめます

## 運用の要点

- ファイルを削除しても、OS が TRIM を送るまで `gp3a` の使った容量は下がりません。`fstrim` を定期的に実行します。東京の測定では、`fstrim` が成功した `gp3a` の `VolumeConsumedBytes` は、次の 1 時間ごとの値で 8.07 GiB から 2.07 GiB に下がりました
- 既存のボリュームで `TrimOnAttach` を有効にしたら、デタッチして再アタッチします
- TRIM は書き込みと同じく、プロビジョンした IOPS とスループットを使います
- `gp3a` は IOPS とスループットを指定する前提です。`gp3` の無料分より低くすると、性能が下がりえます
- `gp3` で `fstrim` が成功しても、Snapshot の縮小は `fstrim` の 130 分後まで観測できませんでした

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

### 測定の条件

| 項目 | 2026-12-01 | 2026-12-04 |
|---|---|---|
| 測ったこと | 作成時と TRIM の既定値、使った容量の推移（書き込み） | `fstrim` のあとの使った容量、Snapshot の大きさ |
| リージョン | ap-northeast-1 | ap-northeast-1 |
| インスタンス | `t3.micro` | `t3.medium`（Amazon Linux 2023） |
| ファイルシステム | XFS | XFS |
| ボリューム | 20 GiB の `gp3a`（1,000 IOPS、125 MiB/s） | 20 GiB の `gp3a` と `gp3`、10 GiB の `gp3` 3 本 |
| 読み取りの方法 | AWS の API と CloudWatch の 1 時間ごとの `VolumeConsumedBytes`。`TrimOnAttach` と `TrimState` は、AWS CLI 2.38.3 の `describe-volumes` が返さなかったので AWS SDK for Python（boto3 1.44.16）で読んだ | CloudWatch の 1 時間ごとの `VolumeConsumedBytes`（UTC）と、EBS Direct APIs のブロック数（1 ブロック 512 KiB） |

### 既定値

| 確かめたこと（2026-12-01） | 結果 |
|---|---|
| `gp3a` を IOPS の指定なしで作成 | 3,000 IOPS、125 MiB/s で作られた |
| `gp3a` を 500 IOPS で作成（ドキュメントの下限は 1,000） | エラーにならず 3,000 IOPS で作られた（2 回） |
| `io2a` を 100 IOPS で作成 | 作られた。スループットは指定しない |
| `TrimOnAttach` | `gp3a` と `io2a` は指定なしで `enabled`、`gp3` は `disabled` |
| 接続したときの `TrimState`（`gp3a`） | `enabled` |
| `gp3` から `gp3a` への変更（10 GiB、接続なし） | `modify-volume` がすぐに受け付け、15 秒後に `gp3a` になった |
| `gp3a` をマルチ AZ で作成 | EC2 の API が拒否した（`UnknownVolumeType`） |

### 使った容量の推移

段階 1〜2 は 2026-12-01 の 20 GiB の `gp3a`、段階 3〜4 は 2026-12-04 の 20 GiB の `gp3a` です。`VolumeConsumedBytes` は 1 時間ごとの値です。

| 段階 | 日付 | 操作 | ファイルシステムの使用量（`df`） | `VolumeConsumedBytes` |
|---|---|---|---|---|
| 開始 | 2026-12-01 | マウント後 | 1 GiB | — |
| 1 | 2026-12-01 | 4 GiB を書き込み | 5 GiB | 4.07 GiB |
| 2 | 2026-12-01 | 6 GiB を追加で書き込み（合計 10 GiB） | 11 GiB | 10.07 GiB |
| 3 | 2026-12-04 | 8 GiB を書き込み（75 分後まで保持） | 8,368 MiB | 約 8.07 GiB（8,665,432,064 バイト。07:00、08:00、09:00 UTC 台の 3 点） |
| 4 | 2026-12-04 | 6 GiB を削除し、`fstrim` を実行（09:09 UTC） | 2,224 MiB | 約 2.07 GiB（2,222,981,120 バイト。10:00 と 11:00 UTC 台の 2 点） |

- 書き込んだ量が、1 時間ごとの `VolumeConsumedBytes` に反映されました。`df` の使用量より約 1 GiB 小さいのは、XFS が作成時に使う領域を、`VolumeConsumedBytes` が数えていないためと考えられます。原因は切り分けていません
- 段階 4 で下がったのは、`fstrim` を実行した時間帯の次の時間帯の点です。1 時間ごとの指標なので、`fstrim` の直後には値が変わらない時間帯があります

### `fstrim` の成否と使った容量

2026-12-04 に、20 GiB の `gp3a` と `gp3` に、同じ操作をしました。8 GiB のファイルを書き、75 分後に 6 GiB のファイルを削除して `fstrim` を実行しています。

| ボリューム | 書き込み後の `df` | 削除と `fstrim` のあとの `df` | `fstrim` の結果 | `VolumeConsumedBytes`（`fstrim` の前後） |
|---|---|---|---|---|
| `gp3a` | 8,368 MiB | 2,224 MiB | 20 GiB を trim | `fstrim`（09:09 UTC）の前の 3 点（07:00、08:00、09:00 UTC 台）は 8,665,432,064 バイト（約 8.07 GiB）。10:00 UTC 台の点で 2,222,981,120 バイト（約 2.07 GiB）に下がり、11:00 UTC 台の点も同じ値 |
| `gp3` | 8,368 MiB | 2,224 MiB | 失敗（the discard operation is not supported） | 5 点とも 8,665,432,064 バイトのまま |

- `gp3` にも、`VolumeConsumedBytes` は出ました。`gp3` では `TrimOnAttach` が無効で、ゲストから見た discard の対応が 0 B のため、`fstrim` が失敗しました。`gp3a` は discard の対応が 2 TB と見えました
- **`gp3a` では、`fstrim` が成功すると、`VolumeConsumedBytes` が 6 GiB 下がりました。** `fstrim` が失敗した `gp3` は、下がりませんでした。使った容量が下がるのは、ボリュームが TRIM を受け付け、`fstrim` が成功した場合です

### Snapshot の大きさ

`gp3` の 3 つのボリューム（10 GiB）で、`fstrim` のあとの Snapshot の大きさを比べました。どれにも XFS を作っています。

| ボリューム | 書き込み | 削除 | `TrimOnAttach` | `fstrim` |
|---|---|---|---|---|
| `control` | 1 GiB | なし | 既定（無効） | 実行しない |
| `trim_on` | 4.2 GiB | 3 GiB | 有効にして接続 | 成功 |
| `trim_off` | 4.2 GiB | 3 GiB | 既定（無効） | 失敗 |

`fstrim` のあとの Snapshot の大きさは、EBS Direct APIs が返すブロック数で見ました。

| 経過 | `control` | `trim_on` | `trim_off` |
|---|---|---|---|
| `fstrim` の 5 分後 | 2,193 ブロック | 8,336 ブロック | 8,337 ブロック |
| 65 分後 | 2,193 ブロック | 8,336 ブロック | 8,337 ブロック |
| 130 分後 | 2,193 ブロック | 8,336 ブロック | 8,337 ブロック |

- **`fstrim` が成功した `trim_on` でも、`fstrim` が失敗した `trim_off` と同じ大きさで、130 分後まで変わりませんでした。** EBS のドキュメントは、TRIM で解放したブロックが以降の Snapshot に含まれなくなると説明しています。この条件（`gp3`、XFS、削除した直後の `fstrim`、経過 5 分〜130 分）では、その縮小は観測できませんでした
- `trim_on` に残るデータは約 1.2 GiB のはずですが、Snapshot は書いた量（約 4.1 GiB）のままでした

### 測定の範囲

- リージョンは東京（ap-northeast-1）のみです
- OS は Amazon Linux 2023、ファイルシステムは XFS です。RHEL 9.3 では測っていません
- `fstrim` のあとの使った容量は、20 GiB の `gp3a` 1 本で確認しました。対照は、`fstrim` が失敗する 20 GiB の `gp3` 1 本です
- Snapshot の大きさは、`fstrim` のあと 130 分までです。それより後の変化と、512 KiB の境界の影響は見ていません
- 価格は公開単価の算術で、実際の請求額ではありません

## TRIM の扱い

**`gp3a` と `io2a` では、使った容量を下げるのに TRIM が要ります。** ファイルを消しても、OS が TRIM を送るまで、そのブロックは使った容量に数えられます。

| 項目 | 内容 |
|---|---|
| 既定値 | `gp3a` と `io2a` は作成時から `TrimOnAttach` が有効。ほかのボリュームタイプは既定で無効 |
| 既存のボリューム | 設定を変えたあと、デタッチして再アタッチすると有効になる |
| 前提 | Nitro ベースのインスタンス |
| `gp3a` / `io2a` 以外での効果 | 削除したブロックが、以降に作る Snapshot に含まれなくなる。ボリュームの料金は、確保したサイズのまま |
| 既存の Snapshot | 変わらない |
| 対象外 | **マルチ AZ ボリューム**、Local Zones、Wavelength、Outposts、一部のリージョン（中東の 2 リージョンなど）、`trn2` などの一部のインスタンスファミリー |
| 解放の粒度 | 512 KiB のブロック。境界に合わない TRIM は、部分的に解放したブロックが変更済みとして、次の Snapshot に入る |
| 費用と性能 | TRIM に追加料金はない。TRIM は書き込みと同じく、プロビジョンした IOPS とスループットを使う |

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
| 2 | CloudWatch の `AWS/EBS` 名前空間の `VolumeConsumedBytes`（1 時間ごと）を、そのボリュームで読む | 使った容量。`gp3a` と `gp3` のどちらでも出ることを確かめました |
| 3 | 上の表と同じ式で、`gp3` と `gp3a` の月額を比べる | `gp3a` に変えると下がるか |
| 4 | 検証用のボリュームで、`aws ec2 modify-volume --volume-type gp3a` を実行する | 無停止で変わるか |
| 5 | デタッチと再アタッチのあと、`describe-volumes` の `Attachments[].TrimState` が `enabled` か確かめる | TRIM が効く状態か |
| 6 | ファイルを消して `fstrim` を実行し、次の 1 時間ごとの値と、その次の値を読む | 使った容量が下がるか。この測定では、`fstrim` を実行した時間帯の次の時間帯の点で下がりました |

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
