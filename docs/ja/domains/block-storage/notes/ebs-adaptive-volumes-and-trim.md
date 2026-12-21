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

- **月額の境目は、確保したサイズで変わります。** 東京リージョンの公開単価で、IOPS とスループットを `gp3` の無料分（3,000 IOPS、125 MiB/s）にそろえた算術では、1,024 GiB を確保して 20% を使う場合、`gp3` は $98.30 / 月、`gp3a` は $43.66 / 月です。1,024 GiB では使った容量が約 865 GiB（約 85%）まで、`gp3a` が安くなります。256 GiB では、約 6 GiB を超えると `gp3` が安くなります（256 GiB を 20% 使う場合は `gp3` $24.58、`gp3a` $28.92）。4,096 GiB では、すべて使っても `gp3a` が安くなります。`gp3a` には無料の 3,000 IOPS と 125 MiB/s がなく、指定した値（IOPS は 1,000 以上）の全量に課金されます
- **使った容量が下がるには、3 つの前提がそろう必要があります。** ボリュームの `TrimOnAttach` が有効（`gp3a` と `io2a` は既定で有効、ほかは無効。変更したら再アタッチし、ルートボリュームはインスタンスの停止が要ります。別の検証（[クラスメソッド](https://dev.classmethod.jp/articles/ebs-gp3-root-volume-to-gp3a-savings/)）は、ルートボリュームの再アタッチで `DeleteOnTermination` が `true` から `false` に変わったと報告しているので、再アタッチのあとに値を確かめます）、OS が TRIM を送る設定（Amazon Linux 2023 は `fstrim.timer` が既定で有効、Windows Server 2016 以降は既定で有効）、Nitro ベースのインスタンスです
- **下がったことは `VolumeConsumedBytes`（1 時間ごと）で確かめます。** 東京の測定では、`fstrim`（09:09 UTC）の次の時間帯の点で 8.07 GiB から 2.07 GiB に下がり、`fstrim` が失敗した `gp3` は下がりませんでした（1 回の測定）。AWS Application Migration Service（AWS MGN）の FAQ は、AWS MGN が移行先の `gp3a` / `io2a` に TRIM を発行する仕組みを説明するページで、TRIM の所要時間、IOPS の消費、既存のボリュームタイプでの効果について、EBS のユーザーガイドにない記述があるため、引いています。その FAQ は、TRIM の完了に数時間かかることがあり、指標は 1 時間ごとに更新されると書いています
- **Snapshot の縮小は、`gp3` では観測できませんでした。** `gp3` で `fstrim` が成功しても、130 分後まで Snapshot のブロック数は縮まりませんでした。AWS MGN の FAQ は既存のボリュームタイプ（`gp3` など）では TRIM は現在効果がないと書き、EBS の TRIM のページは TRIM したブロックが以降の Snapshot から外れると書いており、ドキュメントの記述が一致していません。`gp3a` では、別の検証が、`fstrim` のあとに Snapshot のブロック数が 209,299 から 106,632 に減ったと報告しています（この記事の測定は `gp3` のみ）
- **性能は、`gp3a` が `gp3` と、`io2a` が `io2` と同じでした。** 3,000 IOPS を指定した東京の測定で、4 KiB のランダム書き込みの上限は、どれも約 3,050 回 / 秒でした。AWS は、マルチ AZ が必要な場合を除き `io2a` を勧めています
- **運用では、TRIM が IOPS を使うことに注意します。** AWS MGN の FAQ は、1 回の TRIM が 1 IOPS で、ボリュームあたり同時に 1 つと書いています。EBS のドキュメントは、`discard` マウントより定期の `fstrim` を勧めています。`gp3a` と `io2a` はマルチ AZ にできず、マルチ AZ ボリュームでは TRIM も使えません。AZ 障害への備えが要るなら、`gp3` か `io2` のマルチ AZ ボリュームです
- FSx for ONTAP と比べる前提のうち、「EBS は確保したサイズに課金される」は `gp3a` で変わります。同じデータの複製と、アクセス頻度の低いデータの階層化（NFS、SMB、LUN のボリュームのどれにも設定できます）は変わりません（[EBS が安くなくなる境目](when-ebs-stops-being-the-cheaper-answer.md)）。データがブロックで、接続する EC2 が 1 台で、NFS・SMB・共有・複製・階層化が要件にない場合は、費用を理由に FSx for ONTAP を検討していたボリュームでも、先に `gp3a` の月額を確かめます

> **区分**: `verified`（2026-12-01 と 2026-12-04、ap-northeast-1）— 作成時の既定値、TRIM の既定値、使った容量の推移、`fstrim` のあとの使った容量、Snapshot の大きさ。単価と仕様は AWS Price List API（東京リージョン、2026-11-01 有効、2026-12-01 取得）と AWS の公式ページの記載です。**下の月額は公開単価を使った算術で、実際の請求額ではありません。**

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

`io2a` は、`io2` と同じ IOPS の単価で、ストレージが使った容量への課金になります。東京では、500 GB まで $0.142 / GB-月、超えた分に $0.108 / GB-月です。`io2` は、確保したサイズに $0.142 / GB-月です（AWS Price List API、東京リージョン、2026-11-01 有効、2026-12-01 取得）。AWS は、マルチ AZ が必要な場合を除き、`io2` の代わりに `io2a` を使うよう案内しています。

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
| 読み取りの方法 | AWS の API と CloudWatch の 1 時間ごとの `VolumeConsumedBytes`。`TrimOnAttach` と `TrimState` は、AWS CLI 2.38.3 の `describe-volumes` が返さなかったので AWS SDK for Python（boto3 1.44.16）で読んだ。別の検証（[Amazon EBS の Adaptive Volumes（gp3a）を試してみた（クラスメソッド）](https://dev.classmethod.jp/articles/amazon-ebs-adaptive-volumes-gp3a/)）は AWS CLI 2.43.0 で `TrimState` を読んでいる | CloudWatch の 1 時間ごとの `VolumeConsumedBytes`（UTC）と、EBS Direct APIs のブロック数（1 ブロック 512 KiB） |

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

500 IOPS の指定が 3,000 IOPS になると、IOPS の課金は 3,000 IOPS 分（3,000 × $0.006 = 月 $18）になります。指定した値すべてが課金対象だからです（月額は公開単価の算術で、請求額ではありません）。`gp3a` を作ったあとは、`aws ec2 describe-volumes` で IOPS が意図した値かを確かめます。

### 使った容量の推移

段階 1〜2 は 2026-12-01 の 20 GiB の `gp3a`、段階 3〜4 は 2026-12-04 の 20 GiB の `gp3a` です。`VolumeConsumedBytes` は 1 時間ごとの値です。

| 段階 | 日付 | 操作 | ファイルシステムの使用量（`df`） | `VolumeConsumedBytes` |
|---|---|---|---|---|
| 開始 | 2026-12-01 | マウント後 | 1 GiB | — |
| 1 | 2026-12-01 | 4 GiB を書き込み | 5 GiB | 4.07 GiB |
| 2 | 2026-12-01 | 6 GiB を追加で書き込み（合計 10 GiB） | 11 GiB | 10.07 GiB |
| 3 | 2026-12-04 | 8 GiB を書き込み（75 分後まで保持） | 8,368 MiB | 約 8.07 GiB（8,665,432,064 バイト。07:00、08:00、09:00 UTC 台の 3 点） |
| 4 | 2026-12-04 | 6 GiB を削除し、`fstrim` を実行（09:09 UTC） | 2,224 MiB | 約 2.07 GiB（2,222,981,120 バイト。10:00 と 11:00 UTC 台の 2 点） |

- 書き込んだ量が、1 時間ごとの `VolumeConsumedBytes` に反映されました。`df` の使用量との差は、段階 1〜2（2026-12-01）では約 1 GiB（`VolumeConsumedBytes` が小さい）、段階 3〜4（2026-12-04）では約 0.1 GiB です（8,368 MiB に対し約 8.07 GiB、2,224 MiB に対し約 2.07 GiB）。XFS が作成時に使う領域を `VolumeConsumedBytes` が数えていないためと考えていますが、差の理由は切り分けていません
- 段階 4 で下がったのは、`fstrim` を実行した時間帯の次の時間帯の点です。1 時間ごとの指標なので、`fstrim` の直後には値が変わらない時間帯があります

### `fstrim` の成否と使った容量

2026-12-04 に、20 GiB の `gp3a` と `gp3` に、同じ操作をしました。8 GiB のファイルを書き、75 分後に 6 GiB のファイルを削除して `fstrim` を実行しています。

| ボリューム | 書き込み後の `df` | 削除と `fstrim` のあとの `df` | `fstrim` の結果 | `VolumeConsumedBytes`（`fstrim` の前後） |
|---|---|---|---|---|
| `gp3a` | 8,368 MiB | 2,224 MiB | 20 GiB を trim | `fstrim`（09:09 UTC）の前の 3 点（07:00、08:00、09:00 UTC 台）は 8,665,432,064 バイト（約 8.07 GiB）。10:00 UTC 台の点で 2,222,981,120 バイト（約 2.07 GiB）に下がり、11:00 UTC 台の点も同じ値 |
| `gp3` | 8,368 MiB | 2,224 MiB | 失敗（the discard operation is not supported） | 5 点とも 8,665,432,064 バイトのまま |

- `gp3` にも、`VolumeConsumedBytes` は出ました。`gp3` では `TrimOnAttach` が無効で、ゲストから見た discard の対応が 0 B のため、`fstrim` が失敗しました。`gp3a` は discard の対応が 2 TB と見えました
- **`gp3a` では、`fstrim` が成功すると、`VolumeConsumedBytes` が 6 GiB 下がりました。** `fstrim` が失敗した `gp3` は、8.07 GiB のまま下がりませんでした。言えるのは、この 1 回の測定で `fstrim` が失敗した `gp3` は下がらなかったことまでです。TRIM が通ったときだけ下がる、とは一般化しません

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
- **ドキュメントの記述が一致していません。** [AWS MGN ユーザーガイドの Storage questions](https://docs.aws.amazon.com/mgn/latest/ug/Storage-Related-FAQ.html)（2026-12-06 に読んだ）は、既存のボリュームタイプ（`gp3` など）では TRIM は現在効果がないと書いています。[EBS の TRIM のページ](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html)は、TRIM したブロックが以降の Snapshot から外れると書いています。この測定は MGN の FAQ の記述と合い、EBS のページの記述とは合いませんでした
- `gp3a` の Snapshot は、この記事では測っていません。別の検証は、`fstrim` のあとに Snapshot のブロック数が 209,299 から 106,632 に減ったと報告しています（[ルートボリュームを gp3 から gp3a へ変更してみた（クラスメソッド）](https://dev.classmethod.jp/articles/ebs-gp3-root-volume-to-gp3a-savings/)）

### `gp3a` と `io2a` の性能

2026-12-04 に、東京（ap-northeast-1）で、`t3.medium` に、3,000 IOPS を指定した `gp3`、`gp3a`、`io2`、`io2a` を 1 本ずつ接続して測りました。4 KiB のランダム書き込みを `fio`（`direct=1`）で行い、値は 1 秒あたりの書き込み回数です。

| ボリューム | キュー深度 1（回 / 秒） | キュー深度 4（回 / 秒） | キュー深度 16（回 / 秒） | キュー深度 32（回 / 秒） | キュー深度 1 の平均の時間 |
|---|---|---|---|---|---|
| `gp3` | 1,074 | 3,149 | 3,048 | 3,053 | 0.918 ms |
| `gp3a` | 1,060 | 3,149 | 3,047 | 3,051 | 0.929 ms |
| `io2` | 2,825 | 3,149 | 3,052 | 3,048 | 0.345 ms |
| `io2a` | 2,920 | 3,149 | 3,047 | 3,049 | 0.335 ms |

`dd` の同期書き込み（キュー深度 1）でも、`gp3` が約 0.90 ms、`gp3a` が約 0.90 ms、`io2` が約 0.34 ms、`io2a` が約 0.35 ms でした。

- `gp3a` は `gp3` と、`io2a` は `io2` と、この条件では同じ性能でした。AWS は同じ性能と案内しており、この測定は、その案内と矛盾しませんでした
- どのボリュームも、キュー深度 4 以上では、指定した 3,000 IOPS 付近（3,047〜3,149）で頭打ちになりました。この比較は、3,000 IOPS を指定した条件の値です
- 性能は、新規に作ったボリュームの値です。ほかの条件は、次の節に、測っていないこととして書きます

### 測定の範囲

- リージョンは東京（ap-northeast-1）のみです（理由: 範囲外）
- OS は Amazon Linux 2023、ファイルシステムは XFS です。RHEL 9.3 など Amazon Linux 2023 以外の OS（理由: 時間）と、XFS 以外のファイルシステム（理由: 時間）では測っていません
- `fstrim` のあとの使った容量は、20 GiB の `gp3a` 1 本で確認しました。対照は、`fstrim` が失敗する 20 GiB の `gp3` 1 本です
- Snapshot の大きさは、`gp3` で `fstrim` のあと 130 分までです。それより後の変化（理由: 時間）、512 KiB の境界に合わない TRIM の影響（理由: 時間）は測っていません。`gp3a` の Snapshot のブロック数は、別の検証の報告を引用したもので、ここでは測っていません（理由: 範囲外）
- 複数のボリュームでの `fstrim` の同時実行と、IOPS の消費は測っていません（理由: 時間）
- 3,000 IOPS 以外の指定値での性能と、Snapshot から作ったボリュームの性能は測っていません（理由: 時間）
- 価格は公開単価の算術で、実際の請求額ではありません（理由: 範囲外）

## TRIM の扱い

**`gp3a` と `io2a` では、使った容量を下げるのに TRIM が要ります。** ファイルを消しても、OS が TRIM を送るまで、そのブロックは使った容量に数えられます。

| 項目 | 内容 |
|---|---|
| 既定値 | `gp3a` と `io2a` は作成時から `TrimOnAttach` が有効。ほかのボリュームタイプは既定で無効 |
| 既存のボリューム | 設定を変えたあと、デタッチして再アタッチすると有効になる。ルートボリュームは、インスタンスを停止して再アタッチする。別の検証では、再アタッチで `DeleteOnTermination` が `true` から `false` に変わったと報告されている（[ルートボリュームを gp3 から gp3a へ変更してみた（クラスメソッド）](https://dev.classmethod.jp/articles/ebs-gp3-root-volume-to-gp3a-savings/)） |
| OS 側の設定 | Amazon Linux 2023 は `fstrim.timer` が既定で有効。Windows Server 2016 以降は既定で有効。EBS のドキュメントは、`discard` マウントより定期の `fstrim` を勧めている |
| 前提 | Nitro ベースのインスタンス |
| `gp3a` / `io2a` 以外での効果 | 削除したブロックが、以降に作る Snapshot に含まれなくなる。ボリュームの料金は、確保したサイズのまま |
| 既存の Snapshot | 変わらない |
| 対象外 | **マルチ AZ ボリューム**、Local Zones、Wavelength、Outposts、一部のリージョン（中東の 2 リージョンなど）、`trn2` などの一部のインスタンスファミリー |
| 解放の粒度 | 512 KiB のブロック。境界に合わない TRIM は、部分的に解放したブロックが変更済みとして、次の Snapshot に入る |
| 費用と性能 | TRIM に追加料金はない。TRIM は書き込みと同じく、プロビジョンした IOPS とスループットを使う。AWS MGN の FAQ は、1 回の TRIM が 1 IOPS で、ボリュームあたり同時に 1 つと書いている |

---

## FSx for ONTAP と比べるときに変わる前提

| 比べる観点 | これまでの前提 | `gp3a` での前提 |
|---|---|---|
| 使っていない領域 | EBS は確保したサイズに課金。FSx for ONTAP は、ボリュームが thin provisioning で、ファイルシステムに確保した SSD に課金 | EBS も、使った容量にだけ課金。FSx for ONTAP の SSD は、確保した容量に課金されたまま。第 2 世代と第 3 世代は、SSD の確保容量を減らせる |
| 同じデータの複製 | EBS は複製の数だけボリュームを持つ。FSx for ONTAP は FlexClone でデータをコピーしない | 変わらない。`gp3a` でも、複製の数だけ使った容量が増える |
| アクセス頻度の低いデータ | EBS は SSD のまま。FSx for ONTAP は、NFS、SMB、LUN のボリュームを容量プールへ階層化できる（階層化はボリューム単位で、ブロックのボリュームにも設定できる。LUN は、読み取りエラーの条件を先に確かめる） | 変わらない。`gp3a` には階層化はない |
| AZ 障害への備え | EBS のマルチ AZ ボリュームは `gp3` と `io2` | `gp3a` と `io2a` はマルチ AZ にできない |

**FSx for ONTAP と並べる前に、`gp3a` で費用が下がる場合があることを確かめます。** データがブロックで、接続する EC2 が 1 台で、NFS・SMB・共有・複製・階層化が要件にない場合は、費用を理由に FSx for ONTAP を検討していたボリュームでも、`gp3a` で要件を満たすことがあります。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws ec2 describe-volumes --filters Name=volume-type,Values=gp3` で、大きい `gp3` を列挙する | 候補のボリューム |
| 2 | CloudWatch の `AWS/EBS` 名前空間の `VolumeConsumedBytes`（1 時間ごと）を、そのボリュームで読む | 使った容量。`gp3a` と `gp3` のどちらでも出ることを確かめました |
| 3 | 上の表と同じ式で、`gp3` と `gp3a` の月額を比べる | `gp3a` に変えると下がるか |
| 4 | 検証用のボリュームで、`aws ec2 modify-volume --volume-type gp3a` を実行する | 無停止で変わるか |
| 5 | デタッチと再アタッチのあと、`describe-volumes` の `Attachments[].TrimState` が `enabled` か確かめる。`TrimState` を返すのは AWS CLI 2.43.0 以降（または AWS SDK）。2.38.3 は返さなかった | TRIM が使える状態か |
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
| TRIM の対象外、512 KiB 単位、追加料金なし、IOPS の消費、Snapshot からの除外 | [AWS: EBS TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html) |
| TRIM の完了に数時間かかること、1 回の TRIM が 1 IOPS、既存のボリュームタイプで TRIM は現在効果がないという記述（2026-12-06 に読んだ） | [AWS MGN: Storage questions](https://docs.aws.amazon.com/mgn/latest/ug/Storage-Related-FAQ.html) |
| 別の検証（削除と `fstrim` で `VolumeConsumedBytes` が下がる、ルートボリュームの再アタッチ、`gp3a` の Snapshot の減少） | [Amazon EBS の Adaptive Volumes（gp3a）を試してみた（クラスメソッド）](https://dev.classmethod.jp/articles/amazon-ebs-adaptive-volumes-gp3a/)、[ルートボリュームを gp3 から gp3a へ変更してみた（クラスメソッド）](https://dev.classmethod.jp/articles/ebs-gp3-root-volume-to-gp3a-savings/) |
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
