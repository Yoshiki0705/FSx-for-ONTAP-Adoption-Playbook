---

title: Windows の 1 台から 8 KiB〜1 MiB のファイルを 1 つずつ初めて読むと、中央値は SMB が 6.2〜13.6 ms、S3 Access Points が 40.8〜49.9 ms、S3 Standard が 34.9〜77.7 ms だった
lifecycle: [design, optimize]
domains: [performance, client-access]
evidence: verified
verified_on: 2026-12-28
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja

---

# Windows の 1 台から 8 KiB〜1 MiB のファイルを 1 つずつ初めて読むと、中央値は SMB が 6.2〜13.6 ms、S3 Access Points が 40.8〜49.9 ms、S3 Standard が 34.9〜77.7 ms だった

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

## 結論

同じ Windows クライアント 1 台から、同じ日に、同じバイト列の 8 KiB、64 KiB、1 MiB のファイルを 1 つずつ読みました。読み先は、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の同じ NTFS ボリュームを SMB で読む経路、同じボリュームを FSx for ONTAP の S3 Access Points で読む経路、Amazon S3 の汎用バケットの S3 Standard（以下 S3 Standard）の 3 つです。読み取りの並列度（同時に出す読みの数）が 1 のとき、一度も読んでいないファイルの 1 回目の読みの中央値（3 回の繰り返しの p50 の中央値）は次のとおりでした。

| サイズ | SMB | S3 Access Points | S3 Standard |
|---|---|---|---|
| 8 KiB | 6.2 ms | 40.8 ms | 34.9 ms |
| 64 KiB | 8.0 ms | 41.8 ms | 52.6 ms |
| 1 MiB | 13.6 ms | 49.9 ms | 77.7 ms |

- 並列度 1 では、3 サイズとも SMB の中央値が最も短く、S3 側（S3 Access Points と S3 Standard）の約 1/4〜1/7 でした。SMB の値は「ファイルを開く、全部読む、閉じる」の時間で、S3 側は `GetObject` の開始から本文の読み終わりまでです。測っている区間が違うので、この差は経路の差だけではありません（[読み 1 回の定義](#読み-1-回の定義)）。
- 並列度 32 の 1 MiB は、3 つとも 113.0〜132.7 ms の範囲でした（SMB 132.7 ms、S3 Access Points 120.8 ms、S3 Standard 113.0 ms）。スループットは SMB が 247.8 MB/s、S3 Access Points が 203.2 MB/s、S3 Standard が 209.4 MB/s でした。
- 並列度 32 以上の SMB の 8 KiB と 64 KiB は、比較に使いません。ハーネスの SMB の IOPS が DiskSpd の 0.8〜1.25 倍に入った対照が 4 組中 2 組だけで、これらのセルは読み取り/秒が横ばいになったためです（[比較から除外したセル](#比較から除外したセル)、[対照 C1 の結果](#対照-c1-の結果)）。
- S3 Access Points と S3 Standard の差は、サイズで向きが変わりました。並列度 1 で、8 KiB は S3 Access Points が 5.9 ms 長く、64 KiB と 1 MiB は S3 Access Points が 10.8 ms と 27.8 ms 短い値でした。
- 同じ日の午前に、別のクライアント 1 台（同じ型、同じサブネット）で S3 Standard と S3 Standard-IA を測った値は、[別の表](#午前の-s3-standard-と-s3-standard-ia)にあります。S3 Standard の値は、午後の測定と 6 セルすべてで p50 が 1.3 ms 以内で一致しました。

> **区分**: `verified`。東京リージョン（ap-northeast-1）の 1 つのファイルシステムで、2026-12-28 に 1 日だけ測りました。各セルは 3 回の繰り返しです。一般的なサービスの上限や保証値ではありません。優劣の判定でもありません。SMB のユーザーごとのアクセス権と、S3 Access Points のファイルシステムユーザー 1 つによる認可は、形が違い、この測定は認可の違いを測っていません。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

---

## この測定が足すもの

読み取り性能の測定は、すでにこのリポジトリと [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) にあります。この測定が足すのは、次の組み合わせです。

- **同じ Windows クライアント、同じバイト列、同じ日に、SMB と S3 Access Points と S3 Standard を並べた値。** S3-Burst-on-ONTAP-Files の [S3 Access Points と S3 バケットの比較](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-iops-concurrency.md)は、Linux 1 台から S3 Access Points と S3 バケットを同じコードと同じ時計で測った記録で、SMB を含みません。同じ S3-Burst-on-ONTAP-Files の [SMB の測定](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md)は、Windows と VDBENCH のスループットと IOPS で、S3 を含みません。このリポジトリの [FSLogix の構築例](../../../../../examples/vdi-fslogix/README.md)の DiskSpd による測定も SMB だけです。
- **8 KiB と 64 KiB のファイルを 1 つずつ読む時間。** 既存の S3 Access Points の読み取りの記録は、1 MiB 以上のオブジェクトか、並列度を上げたスループットと IOPS が中心です。
- **Active Directory に参加した SVM の NTFS ボリュームで、WINDOWS の識別をもつ S3 Access Points の読み取り時間。** 同じ構成のエラーの挙動は [AD の DC に届かないときの S3 Access Points のエラー](../../multiprotocol-identity/notes/ad-unreachable-s3-access-point-errors.md)にあります。遅延の値はありませんでした。
- **[Linux の 1 台から S3 Standard を NFS と同じ 7 つの読み方で読んだ測定](cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md)とは、クライアントも読み方も違います。** この測定は Windows で、1 ファイル 1 オブジェクトの読みと、1 つの大きなファイルの中のランダム読みです。両者の値は並べません。

この測定が答えないことは、書き込み、capacity pool に置いたデータの読み取り、Multi-AZ、インターネット経由のクライアント、FSLogix のプロファイルコンテナ（VHDx）の動作です。FSLogix の VHDx は SMB で使い、S3 から使えません。この測定で読んだのは、同じ共有に置いた通常のファイルです。

---

## 検証環境

| 項目 | 値 |
|---|---|
| リージョン、測定日 | ap-northeast-1、2026-12-28（時刻は UTC） |
| ファイルシステム | FSx for ONTAP 第 1 世代 Single-AZ（SINGLE_AZ_1）、スループットキャパシティ 128 MBps、SSD 1,024 GiB、ONTAP 9.19.1P4D3。検証用の既存のファイルシステムを使い、構成は変更していない |
| ボリューム（SMB と S3 Access Points） | 新しい NTFS ボリューム 1 本（50 GiB）、階層化ポリシー `None`（SSD のみ）、ストレージ効率化なし、スナップショットポリシーなし。SMB と S3 Access Points は、このボリュームの同じ種類のファイルを読む |
| SVM | Active Directory のドメインに参加した SVM。ONTAP の S3 サーバーも FPolicy もない（[SVM の事前確認](#svm-の事前確認)） |
| SMB | SMB 3.1.1、署名なし、暗号化なし |
| S3 Access Points | WINDOWS の識別（SMB の測定と同じドメインユーザー）、ネットワーク起点は VPC。`Bucket` にはアクセスポイントの ARN を指定した |
| S3 Standard | 東京の汎用バケット 1 つ、SSE-S3、バージョニングなし。S3 のゲートウェイ型 VPC エンドポイント経由 |
| クライアント | EC2 m6i.xlarge（4 vCPU）1 台、ファイルシステムと同じ AZ とサブネット、Windows Server 2022、ドメイン参加 |
| 測定のユーザー | 非特権のドメインユーザー `s3ab_reader`（Domain Users のみ）。SMB と S3 Access Points で同じ。Domain Admins のメンバーは権限評価の一部を迂回するので使わない（S3-Burst-on-ONTAP-Files の[記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md)に従った） |
| ハーネス | Python 3.12.8、boto3 1.35.99、1 プロセス（[examples/smb-s3-read/](../../../../../examples/smb-s3-read/README.md)）。リトライ無効、接続プールの数は並列度、`time.perf_counter` で計測、パーセンタイルは nearest-rank。SMB は `CreateFileW` に `FILE_FLAG_NO_BUFFERING`（クライアントのキャッシュを使わない）を付けて開く |
| データ（トラック W） | 1 ファイル 1 オブジェクト。8 KiB、64 KiB、1 MiB を各 12,000 個。中身は非圧縮の乱数で、3 つの読み先で同一のバイト列。SMB と S3 Access Points は同じボリュームの別のファイル（重ならない範囲）を読む。ボリュームのファイルは S3 Access Points の `PutObject` で書いた |
| データ（トラック R） | 1 GiB のファイル 20 個から、サイズの境界にそろえたランダムなオフセットを読む（固定の乱数の種）。SMB と S3 Access Points のみ |
| 並列度 | 1、4、32、80（S3 Standard は 1 と 32 のみ） |
| 1 セルの読み | トラック W は 1,000 回、トラック R は並列度 32 で 2,000 回、並列度 1 で 500 回（1 回の繰り返しのみ） |
| 読みの回 | 1 回目（そのセルの 1,000 個を初めて読む）と 2 回目（直後に同じ 1,000 個を読む）。S3 Standard は 1 回目のみ |
| 繰り返しと順序 | 3 回。トラック W の読み先の順序は、1 回目と 3 回目が SMB、S3 Standard、S3 Access Points、2 回目が S3 Access Points、SMB、S3 Standard。各ブロックの前に 150 秒の読まない時間を置いた |
| 統計 | セルごとの p50、p90、MB/s、読み取り/秒。表には 3 回の繰り返しの中央値を示す。n=3 なので平均や標準偏差は出さない。n=1,000 の p99 は上から 10 番目の値で、表に載せない |
| エラー | 全 186 セルで 0（HTTP 503 の `SlowDown` も 0） |
| 照合 | 読み先ごとに 600 個の SHA-256 が一致。トラック R の `Range` 読みは、SMB と S3 Access Points で 30 か所が一致 |
| リクエスト指標 | S3 のリクエスト指標は有効にしていない。S3 の値はすべてクライアントで測った時間 |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を保証するものではありません。

### 読み 1 回の定義

- **SMB（トラック W）**: ファイルを開き、全バイトを 1 回で読み、閉じるまで。開閉の時間を含む。
- **S3 Access Points と S3 Standard（トラック W）**: `get_object` の開始から、本文（`Body.read()`）を読み終えるまで。TLS と署名の時間を含み、接続は再利用される。
- **トラック R**: SMB はファイルを開いたまま `ReadFile` した時間（開閉を含まない）。S3 は `Range` 付きの `get_object`。
- 先頭バイトまでの時間も記録したが、定義が読み先で違うので、読み先どうしの比較には使わない。

### 測定の時間帯

| 測定 | 時間帯（UTC） | 内容 |
|---|---|---|
| 午後のトラック W（1 ファイル 1 オブジェクト） | 11:28〜12:25 | 3 回の繰り返し。SMB、S3 Access Points、S3 Standard（並列度 1 と 32、1 回目のみ） |
| 午後のトラック R（1 つの大きなファイルの中のランダム読み） | 14:22〜14:38 | 3 回の繰り返し。SMB と S3 Access Points |
| 午前の測定（別のクライアント、別のバケット） | 08:52〜09:39 | S3 Standard と S3 Standard-IA の 2 つ（[午前の S3 Standard と S3 Standard-IA](#午前の-s3-standard-と-s3-standard-ia)） |

---

## 1 回目の読みの結果

条件: 上の検証環境のトラック W。一度も読んでいないファイルを、1 セル 1,000 個、3 回繰り返した。表の p50 と p90 は 3 回の中央値、MB/s は 10^6 バイト/秒。†は比較に使わないセル（[比較から除外したセル](#比較から除外したセル)）。

| サイズ | 並列度 | SMB p50 / p90（ms） | SMB MB/s | S3 Access Points p50 / p90（ms） | S3 Access Points MB/s | S3 Standard p50 / p90（ms） | S3 Standard MB/s |
|---|---|---|---|---|---|---|---|
| 8 KiB | 1 | 6.2 / 6.8 | 1.2 | 40.8 / 45.6 | 0.2 | 34.9 / 51.8 | 0.2 |
| 8 KiB | 4 | 9.1 / 10.1 | 3.3 | 41.9 / 47.4 | 0.7 | 測定なし | 測定なし |
| 8 KiB | 32 | 66.5 / 93.8 † | 3.6 † | 52.2 / 68.9 | 3.0 | 46.4 / 79.0 | 3.0 |
| 8 KiB | 80 | 164.1 / 191.5 † | 3.5 † | 81.5 / 170.0 † | 2.2 † | 測定なし | 測定なし |
| 64 KiB | 1 | 8.0 / 8.9 | 7.6 | 41.8 / 46.6 | 1.4 | 52.6 / 66.1 | 1.2 |
| 64 KiB | 4 | 10.5 / 11.8 | 23.3 | 41.3 / 47.9 | 5.8 | 測定なし | 測定なし |
| 64 KiB | 32 | 77.4 / 100.9 † | 25.3 † | 56.1 / 68.8 | 23.1 | 58.3 / 82.5 | 20.8 |
| 64 KiB | 80 | 191.1 / 225.3 † | 26.1 † | 88.5 / 188.8 | 16.2 | 測定なし | 測定なし |
| 1 MiB | 1 | 13.6 / 14.5 | 76.1 | 49.9 / 59.8 | 19.2 | 77.7 / 97.2 | 12.8 |
| 1 MiB | 4 | 23.8 / 31.5 | 170.3 | 50.6 / 58.5 | 76.4 | 測定なし | 測定なし |
| 1 MiB | 32 | 132.7 / 163.9 | 247.8 | 120.8 / 146.6 | 203.2 | 113.0 / 140.0 | 209.4 |
| 1 MiB | 80 | 341.5 / 390.1 | 239.6 | 300.7 / 1,171.7 † | 124.8 † | 測定なし | 測定なし |

並列度 1 の p50 は、3 回の繰り返しの最小〜最大で次の範囲でした。SMB は 6.2〜6.3 ms（8 KiB）、8.0〜8.1 ms（64 KiB）、13.2〜14.2 ms（1 MiB）。S3 Access Points は 40.7〜42.7、40.3〜41.9、49.6〜51.9 ms。S3 Standard は 34.4〜35.3、52.0〜53.6、74.9〜78.9 ms です。

観測:

1. 並列度 1 と 4 の S3 側の p50 は、サイズごとにほぼ同じでした（S3 Access Points の 1 MiB で 49.9 ms と 50.6 ms）。MB/s は並列度にほぼ比例して伸びました（19.2 → 76.4 MB/s）。
2. 並列度 32 の 1 MiB で、3 つの読み先の p50 の差は 20 ms 以内でした。並列度 80 では、S3 Access Points の p50 が 300.7 ms まで伸び、MB/s は並列度 32 より下がりました。このセルは、3 回のうち 1 回でクライアントの CPU が 80% を超えています。
3. SMB の 1 MiB の MB/s は、並列度 32 で 247.8 MB/s、並列度 80 で 239.6 MB/s と横ばいでした。ファイルシステムのスループットキャパシティは 128 MBps です。AWS の[性能のページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)は、第 1 世代 Single-AZ の 128 MBps（US East、US West、欧州の一部を除くリージョンの表）で、ネットワークのバーストを最大 1,250 MBps と書いています（2026-12-28 に全文を読んだ）。このバーストが 247.8 MB/s の原因かどうかは、この測定では確かめていません。1 分粒度の `NetworkThroughputUtilization` の最大は 63.9〜71.9% でした。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

### 2 回目の読み

条件: 1 回目の全セルの直後に、同じ 1,000 個を同じ順で読んだ。S3 Standard は 2 回目を測っていない。†は比較に使わないセル。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

| サイズ | 並列度 | SMB p50 / p90（ms） | SMB MB/s | S3 Access Points p50 / p90（ms） | S3 Access Points MB/s |
|---|---|---|---|---|---|
| 8 KiB | 1 | 6.1 / 6.6 | 1.7 | 41.6 / 48.4 | 0.2 |
| 8 KiB | 4 | 8.5 / 9.3 | 5.1 | 42.3 / 46.4 | 0.7 |
| 8 KiB | 32 | 46.5 / 65.2 † | 5.2 † | 51.3 / 70.6 | 2.0 |
| 8 KiB | 80 | 114.5 / 139.8 † | 5.1 † | 75.2 / 208.5 | 2.3 |
| 64 KiB | 1 | 7.4 / 8.3 | 8.3 | 42.8 / 48.5 | 1.4 |
| 64 KiB | 4 | 10.4 / 11.4 | 24.3 | 41.8 / 47.0 | 5.6 |
| 64 KiB | 32 | 76.7 / 103.0 † | 25.3 † | 55.4 / 76.6 | 15.1 |
| 64 KiB | 80 | 178.5 / 216.6 † | 27.3 † | 72.4 / 150.6 | 16.4 |
| 1 MiB | 1 | 12.8 / 13.9 | 79.6 | 49.6 / 56.6 | 19.5 |
| 1 MiB | 4 | 20.2 / 29.3 | 193.2 | 49.4 / 58.1 | 76.3 |
| 1 MiB | 32 | 129.6 / 162.2 | 254.7 | 118.4 / 191.9 | 163.6 |
| 1 MiB | 80 | 334.4 / 387.0 | 244.6 | 311.0 / 1,153.4 † | 122.6 † |

観測: 並列度 1 では、1 回目と 2 回目の p50 が SMB で 6.2 → 6.1 ms（8 KiB）、S3 Access Points で 40.8 → 41.6 ms とほぼ変わりませんでした。SMB の 8 KiB・並列度 32 は 66.5 → 46.5 ms と短くなりましたが、このセルは†です。ONTAP のキャッシュ、クライアントの接続やメタデータの再利用、読み取りの順序のどれが原因かは、この測定では区別できません。

### 比較から除外したセル

次のセルは、読み先どうしの比較に使いません。

- **SMB の 8 KiB と 64 KiB の並列度 32 と 80（1 回目、2 回目とも）。** 対照 C1（1 つのファイルを開いたままの条件）では、ハーネスの SMB の読みは 31,000 回/秒以上でした。1 ファイル 1 回ずつ開閉するこの条件では 386〜630 回/秒で横ばいになりました。クライアントの CPU は、一部の繰り返しで 80% を超えています（セルに重なる 5 秒区間の重み付き平均による近似。5 秒ごとの記録よりセルが短いため）。横ばいの原因がハーネスの上限なのか、SMB の開閉の処理なのかは分けられていません。どちらの場合も、読み先の性能の値としては読みません。
- **S3 Access Points の 1 MiB・並列度 80（1 回目、2 回目）と 8 KiB・並列度 80（1 回目）。** 5 秒ごとの CPU の記録で 80% を超えた繰り返しを含む（1 MiB の 2 回目は 3 回すべて、最大 98.4%）。
- **S3 側の並列度 32 のセル。** 80% は超えなかったが、重み付き 56〜76% で余裕が小さい。値は残すが、このクライアントの値として読む。
- 判定の方法: 5 秒ごとの CPU（psutil の全体の平均）のうち、セルの開始 5 秒後から終了までに入った点が 80% を超えたセルを「クライアントが律速」とした。並列度 32 と 80 の大半のセルは 2〜10 秒で終わり、点が入らないため、上の重み付き平均で近似した。

S3 側の読み取り/秒は、並列度 32 と 80 で約 240〜430 回/秒でした。S3-Burst-on-ONTAP-Files の[記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-iops-concurrency.md)は、c5n.9xlarge（Linux）で小さい読み取りが約 600 req/s で頭打ちになったと書いています。4 vCPU の Windows 1 台で動く 1 プロセスの Python が、それより低い値の原因だと考えています（未確認）。並列度 32 以上の値は S3 の上限ではなく、このクライアントの値として読みます。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

---

## 対照 C1 の結果

ハーネスの SMB の読みが、DiskSpd と同じ IOPS を返すかを確かめる対照です。測る前に、合格条件を「ハーネスの IOPS が DiskSpd の 0.8〜1.25 倍」と決めました。

条件: 同じ 1 GiB のファイル 1 本の 8 KiB ランダム読み。DiskSpd は `-b8K -r -w0 -o8 -t4 -Sh -d60 -W15 -L`（キューの深さ 8 × 4 スレッド）、ハーネスは並列度 32。各 60 秒（最初の 15 秒を捨てる）。DiskSpd とハーネスを交互に 4 組。

| 組 | DiskSpd の IOPS | ハーネスの IOPS | ハーネス ÷ DiskSpd | 合否 |
|---|---|---|---|---|
| 1 | 40,528 | 31,311 | 0.77 | 範囲外 |
| 2 | 40,706 | 32,048 | 0.79 | 範囲外 |
| 3 | 42,137 | 35,963 | 0.85 | 範囲内 |
| 4 | 42,054 | 36,829 | 0.88 | 範囲内 |

- **4 組中 2 組しか合格条件を満たしませんでした。** 決めたとおり、このハーネスの SMB の IOPS は「ハーネスが律速」と読み、S3 の IOPS と並べません。
- ハーネスの p50（0.48〜0.80 ms）は DiskSpd（0.75〜0.78 ms）とほぼ同じ範囲で、IOPS だけが 12〜23% 少なかった。クライアントの CPU は 40〜46% でした。1 プロセスの Python の計測の外の処理（GIL の取り合いなど）が IOPS を下げたと考えています（未確認）。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。
- トラック W の SMB は、並列度 1 で 144 回/秒（8 KiB）、1 MiB で 73 回/秒です。C1 の 31,000 回/秒より 2 桁以上低く、C1 で見えたハーネスの IOPS の上限には達していません。並列度 1 と 4 の SMB の遅延は、比較に使います。C1 は SMB の IOPS を確かめる対照で、読み取り 1 回の遅延が正しいことの証明ではありません。
- この測定の SMB の値は、DiskSpd で測った別の値（256 MBps と 512 MBps の構成）とは並べません。スループットキャパシティとツールが違います。

---

## キャッシュの分類

ONTAP のサーバー側のメモリは制御できません。そこで、ブロック（1 つの読み先の 1 回の繰り返し）ごとに、ファイルシステムの `DiskReadBytes` を、ボリュームの `DataReadBytes` で割った比を使って分類しました。0.9 以上を「ディスクから読んだブロック」、0.1 以下を「キャッシュから返ったブロック」、その間は分類しません。S3-Burst-on-ONTAP-Files の[階層化の遅延の記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-tier-latency-in-vpc-measured.md)が、`CapacityPoolReadOperations` が 0 のバッチを capacity pool の遅延として読まないのと同じ考え方です。

条件: 1 分粒度の FSx for ONTAP の CloudWatch 指標、ブロックの開始から終了の 120 秒後までの合計（`DiskReadBytes` は読み取りの数分後に計上されるため）。約 4 MB/分の背景を除いた。

| トラック | 繰り返し | 読み先 | クライアントが読んだ量（MB） | `DiskReadBytes` ÷ `DataReadBytes` | 分類 |
|---|---|---|---|---|---|
| W（1 回目と 2 回目の合計） | 1 | SMB | 8,978 | 0.88 | 分類しない |
| W | 1 | S3 Access Points | 8,978 | 0.96 | ディスクから |
| W | 2 | SMB | 8,978 | 0.89 | 分類しない |
| W | 2 | S3 Access Points | 8,978 | 0.94 | ディスクから |
| W | 3 | SMB | 8,978 | 0.91 | ディスクから |
| W | 3 | S3 Access Points | 8,978 | 0.94 | ディスクから |
| R | 1 | SMB（先に読んだ） | 2,806 | 1.10 | ディスクから |
| R | 1 | S3 Access Points（後に読んだ） | 2,806 | 0.15 | 分類しない |
| R | 2 | S3 Access Points（先に読んだ） | 2,245 | 1.00 | ディスクから |
| R | 2 | SMB（後に読んだ） | 2,245 | 0.40 | 分類しない |
| R | 3 | SMB（先に読んだ） | 2,245 | 0.95 | ディスクから |
| R | 3 | S3 Access Points（後に読んだ） | 2,245 | 0.22 | 分類しない |

観測:

1. ボリュームの `DataReadBytes` は、クライアントが読んだ量にほぼ一致しました（S3 Access Points は 1.00 倍、SMB はトラック W で 1.06〜1.15 倍、トラック R で 1.00 倍）。ファイルシステム全体の `DataReadBytes` の合計は、このボリュームの合計と同じで、他のボリュームの読み取りは混ざっていません。測定中の `DataWriteBytes` は 0 でした。
2. トラック W は、6 ブロック中 4 つが「ディスクから」でした。SMB の繰り返し 1 と 2 は 0.88 と 0.89 で、分類の外ですが 0.9 に近い値です。1 回目と 2 回目は 1 分粒度では分けられず（SMB は 2 つの読みで 109〜115 秒）、読みごとの分類はしていません。S3 Access Points のブロックの `DiskReadBytes` は、1 回目と 2 回目の読みの合計（8,978 MB）に近く、2 回目の読みがキャッシュから返った形跡は指標に出ていません。
3. トラック R は、各繰り返しで先に読んだブロックが 0.95〜1.10（ディスクから）、後に読んだブロックが 0.15〜0.40（分類しない）でした。同じ位置を読む並びなので、後のブロックは先のブロックが読んだ範囲のキャッシュを使ったと考えています（未確認。キャッシュの内容を直接は見ていない）。**トラック R の読み先の比較は、先に読んだ繰り返しだけを使います。** 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。
4. `FileServerCacheHitRatio` は全ブロックで最小 100% のままで、分類の材料になりませんでした。この指標の定義は確かめていません。 確かめる条件は[測っていないこと](#測っていないこと)の表にあります。

### トラック R の結果

条件: 並列度 32、1 セル 2,000 回、3 回の繰り返し。1 GiB のファイル 20 個から 1 個を選び、サイズの境界にそろえたランダムなオフセットを読む。表は p50（ms）と MB/s。SMB は繰り返し 1 と 3 が先に読んだ（ディスクから）、S3 Access Points は繰り返し 2 が先に読んだ。

| 読み先 | サイズ | 先に読んだ繰り返し | 後に読んだ繰り返し |
|---|---|---|---|
| SMB | 8 KiB | 1.6 ms、12.0 MB/s と 1.2 ms、28.5 MB/s | 1.2 ms、63.5 MB/s |
| SMB | 64 KiB | 2.1 ms、64.5 MB/s と 1.3 ms、101.5 MB/s | 1.2 ms、153.0 MB/s |
| SMB | 1 MiB | 157.8 ms、199.9 MB/s と 145.1 ms、251.6 MB/s | 36.8 ms、591.8 MB/s |
| S3 Access Points | 8 KiB | 47.6 ms、4.0 MB/s | 47.1 ms、3.8 MB/s と 47.1 ms、4.0 MB/s |
| S3 Access Points | 64 KiB | 52.6 ms、21.0 MB/s | 52.6 ms、22.2 MB/s と 51.6 ms、23.1 MB/s |
| S3 Access Points | 1 MiB | 112.2 ms、290.7 MB/s | 113.8 ms、274.2 MB/s と 119.0 ms、269.1 MB/s |

- SMB の 1 MiB は、後に読んだ繰り返しだけ p50 が 36.8 ms、591.8 MB/s と大きく違いました。S3 Access Points は、先か後かで p50 が 7 ms 以内、MB/s が 8% 以内の差でした。SMB の 1 MiB の値は、先に読んだ 2 つの繰り返し（145.1〜157.8 ms、199.9〜251.6 MB/s）を使います。
- SMB の並列度 1（1 回の繰り返しのみ、先に読んだ）の p50 は、8 KiB が 0.9 ms、64 KiB が 1.3 ms、1 MiB が 4.3 ms でした。S3 Access Points の並列度 1（後に読んだ）は 41.1、42.3、48.2 ms です。ファイルを開いたまま読むので、トラック W の SMB（6.2〜13.6 ms）より短くなります。
- トラック R の SMB は、クライアントの CPU が最大 11% でした。

---

## 午前の S3 Standard と S3 Standard-IA

午後の測定とは別のクライアント（同じ型、同じサブネット、同じ構成の別の EC2 1 台）、別のバケット、別の時間帯（08:52〜09:39 UTC）の測定です。S3 Standard と S3 Standard-IA を交互に測りました（この実行では SMB と S3 Access Points を測れなかった。理由は[SVM の事前確認](#svm-の事前確認)）。**午後の値と同じ表には並べません。** S3 Standard の再現性の確認と、S3 Standard-IA の値のために載せます。

条件: トラック W の 1 回目、3 回の繰り返しの中央値。S3 Standard-IA は、PUT 時にストレージクラスを指定し、`head-object` で確認した。

| サイズ | 並列度 | S3 Standard p50 / p90（ms） | S3 Standard MB/s | S3 Standard-IA p50 / p90（ms） | S3 Standard-IA MB/s |
|---|---|---|---|---|---|
| 8 KiB | 1 | 36.1 / 54.4 | 0.2 | 36.5 / 55.0 | 0.2 |
| 8 KiB | 32 | 47.4 / 73.6 | 2.7 | 48.7 / 75.1 | 3.1 |
| 64 KiB | 1 | 52.2 / 67.2 | 1.2 | 37.3 / 55.3 | 1.6 |
| 64 KiB | 32 | 58.4 / 77.4 | 23.3 | 52.0 / 76.6 | 23.9 |
| 1 MiB | 1 | 77.0 / 94.3 | 13.0 | 86.9 / 105.2 | 11.7 |
| 1 MiB | 32 | 111.7 / 140.1 | 214.9 | 113.9 / 147.5 | 211.9 |

- 午前と午後の S3 Standard の p50 は、6 セルすべてで 1.3 ms 以内でした（8 KiB・並列度 1 で 36.1 と 34.9 ms、64 KiB で 52.2 と 52.6 ms、1 MiB で 77.0 と 77.7 ms）。MB/s は、8 KiB と 64 KiB の並列度 32 で 11% の差、ほかの 4 セルは 3% 以内でした。別のインスタンス、別の時間帯、別のバケットで再現しています。
- 64 KiB・並列度 1 の S3 Standard は、午前も午後も 8 KiB（約 35 ms）より約 17 ms 長い値でした。午前は S3 Standard-IA が 37.3 ms で、S3 Standard より 14.9 ms 短い値でした。2 回の測定で同じ向きに出ましたが、原因は分かっていません。
- S3 Standard と S3 Standard-IA の p50 の差は、並列度 1 で 0.4〜14.9 ms（64 KiB を除くと 0.4〜9.9 ms）でした。S3 Standard-IA には、30 日の最小保存期間と取り出しの料金があります。時間の差とは別に、料金の項目で比べる必要があります（[ファイルストレージの階層化と費用](../../../reference/comparison/file-storage-tiering-and-cost.md)）。
- 午前の 2 回目の読みは、並列度 1 で 8 KiB が約 28 ms（1 回目より約 8 ms 短い）、S3 Standard の 64 KiB が 27.2 ms（1 回目の 52.2 ms の約半分）でした。S3 には、クライアントのキャッシュがありません。短くなった原因が、S3 の内部か、接続の再利用や名前解決などクライアントの側かは分けられていません。

---

## SVM の事前確認

**午前の実行は、読み先の 2 つ（SMB と S3 Access Points）が作れず、S3 Standard と S3 Standard-IA だけの測定になりました。** 同じ検証用ファイルシステムの別の SVM（以下 SVM-A）に、次の既存の設定があったためです。測定を始める前に読み取りで確かめる項目として、読者の環境でも使えます。

| 事実 | 観測 | 確かめる方法 |
|---|---|---|
| ONTAP の S3 サーバーがある SVM では、S3 Access Points のアタッチメントが `FAILED` になる | `CreateAndAttachS3AccessPoint` は受け付けられた。アタッチメントは `FAILED` になり、理由は "Amazon FSx is unable to create an S3 access point because of an existing ONTAP object storage server on SVM" で始まっていた。ONTAP REST の `GET /api/protocols/s3/services` で、SVM-A に有効な S3 サーバーが 1 つあると確認した | ボリュームを作る前に、`GET /api/protocols/s3/services?svm.name=<SVM 名>` が 0 件であることを読む |
| FPolicy がある SVM では、SMB のファイル作成が `Access is denied` になりうる | SVM-A に、mandatory の FPolicy が全ボリュームの CIFS の create、write、delete、rename に付いていた。共有の ACL とボリュームのルートの NTFS ACL は許可していたが、ファイルの作成は Win32 エラー 5（`Access is denied`）になり、ディレクトリの作成は通った（`create_dir` は対象外のイベント）。この FPolicy が拒否したと考えている。FPolicy を無効にして確かめてはいない | `GET /api/protocols/fpolicy?svm.name=<SVM 名>&fields=*` が 0 件であることを読む |

<!-- spoke-checked: protocol -->

- FPolicy の 2 行目は、1 回の観測です。Spoke の記録は、FPolicy が S3 Access Points 経由の操作を受け取らないこと（[FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) の記録）を扱っています。mandatory の FPolicy が SMB のファイル作成を拒否するかは扱っていません。
- どちらも、SVM-A の既存の設定で、変更していません。SVM-A に S3 サーバーと FPolicy がある理由は、検証用ファイルシステムの共用の事情で、この測定の範囲外です。
- 午後の測定は、S3 サーバーも FPolicy もない別の SVM（SVM-B。Active Directory のドメインに参加済み）に新しいボリュームを作って、やり直しました。SVM-B の事前確認では、ONTAP のバージョンが 9.19.1P4D3 であること、S3 サーバーが 0 件、FPolicy が 0 件、CIFS が有効であることを REST で読みました。
- AD に参加した SVM の S3 Access Points は、データ操作のたびにドメインコントローラーに到達する必要があります。`HeadBucket` の成功は証拠にしません。この測定は、各ブロックの前に `ListObjectsV2` を 1 回実行し、各セルの前に既知のファイルを同じ経路で 1 回読んで確かめました。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 対象の SVM で `GET /api/protocols/s3/services` と `GET /api/protocols/fpolicy` が 0 件であることを読む。Active Directory に参加していることも確かめる | S3 Access Points のアタッチメントが `FAILED` にならず、SMB のファイル作成が拒否されない前提 |
| 2 | 新しい NTFS ボリューム（階層化ポリシー `None`）に SMB 共有と S3 Access Points（WINDOWS の識別）を作る。識別は非特権のドメインユーザー 1 つ | SMB と S3 Access Points が、同じ権限で同じファイルを読む構成 |
| 3 | 同じバイト列を、ボリュームと汎用バケットに置く。読む前に、各読み先から数百個を読み出して SHA-256 を照合する | 読み先どうしが同じデータであること |
| 4 | 測定クライアントは、ファイルシステムと同じ AZ の Windows に 1 台用意する。[ハーネス](../../../../../examples/smb-s3-read/README.md)を実行し、並列度 1 から始める | 読み先ごとの 1 回の読みの時間 |
| 5 | 先に C1（DiskSpd とハーネスの比較）を実行し、ハーネスの IOPS が DiskSpd の 0.8〜1.25 倍に入るかを確かめる | ハーネスが律速かどうか |
| 6 | 5 秒ごとのクライアントの CPU を記録し、80% を超えたセルを比較から外す | クライアントの限界を、読み先の値に混ぜない |
| 7 | ブロックごとの `DiskReadBytes` と `DataReadBytes` を、ブロックの終了後 2 分ほど待って取得する | ディスクから読んだブロックか、キャッシュから返ったブロックか |

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 午後の測定の S3 Standard-IA | 範囲外 | 午後に承認された測定は SMB、S3 Access Points、S3 Standard の 3 つ。S3 Standard-IA は午前の測定にある | 午後と同じクライアントとボリュームで、S3 Standard-IA の並列度 1 と 32 を同じ日に測る |
| S3 Standard の 2 回目の読み、並列度 4 と 80、トラック R | 時間 | SMB と S3 Access Points の 2 回目と並列度 4・80 を優先した。S3 Standard にも同じ日の時間を確保できること | 同じハーネスで、S3 Standard の残りのセルを同じ順序で実行する |
| SMB の 8 KiB と 64 KiB の並列度 32 以上 | 技術的に難しい | 1 ファイル 1 回ずつ開閉する形で、ハーネスが DiskSpd と同じ回数の読みを出せること（C1 の合格が 4 組中 2 組だったため） | DiskSpd で 8 KiB のファイルを多数開閉する形を再現できるか確かめる。できなければ、ハーネスを複数プロセスにして並列度を上げる |
| ブロックの中の 1 回目と 2 回目のキャッシュの分類 | 技術的に難しい | FSx for ONTAP の CloudWatch 指標が 1 分粒度で、SMB の 2 つの読みが 2 分以内に終わる。粒度の細かい指標を取得できること | 1 回目と 2 回目を別のブロックにして、それぞれ分類する |
| S3 のリクエスト指標との突き合わせ | 範囲外 | S3 のリクエスト指標を有効にすること。月額換算で費用がかかる | バケットにフィルターを付け、測定後 30 分待ってから `FirstByteLatency` と `TotalRequestLatency` を取得する |
| SMB の 1 MiB の MB/s が 128 MBps を上回った理由 | 技術的に難しい | ネットワークのバーストの残量を測定の前後で読めること。1 分粒度の指標しか取得していない | 同じ測定を、バーストを使い切った後に実行して値が下がるかを確かめる |
| `FileServerCacheHitRatio` の意味 | 時間 | 指標の定義を AWS のドキュメントで確かめること | File system metrics のページを全文で読み、読み取りのキャッシュ命中率かどうかを確かめる |
| 並列度 32 以上の S3 側の値が、クライアントの 1 プロセスの Python で決まっているか、ハーネスの IOPS が DiskSpd より少なかった原因 | 技術的に難しい | 同じクライアントで、ハーネスを複数プロセスにするか、より多くの vCPU のクライアントを使えること | 複数プロセスと、vCPU の多いクライアントで同じセルを測り、読み取り/秒が伸びるかを確かめる |
| トラック R で後に読んだブロックが、先に読んだブロックのキャッシュを使ったか | 技術的に難しい | キャッシュの内容を読む手段があること。この測定は、ブロックごとの `DiskReadBytes` と `DataReadBytes` の比だけを使った | 読み先の順序を入れ替え、同じ位置を読むブロックで、後に読む側の `DiskReadBytes` が小さくなるかを確かめる |
| 別の日、別のスループットキャパシティ、第 2 世代、Multi-AZ | 予算 | 別のファイルシステムを用意できること | 同じ手順を、別の構成のファイルシステムで実行する |
| 書き込み、capacity pool のデータの読み取り、インターネット経由のクライアント | 範囲外 | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) に書き込みと capacity pool の記録がある | 同じ記録の手順に従う |
| SMB のユーザーごとのアクセス権と、S3 Access Points の認可の違いによる時間の差 | 範囲外 | 複数のユーザーと権限構成を用意できること | ユーザーを変え、同じファイルを読む時間を比べる |
| 費用の実績 | 時間 | 日次の請求の実績は翌日以降に出る | Cost Explorer の日次で、測定日の EC2 と S3 を確認する |

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| SMB より S3 Access Points の方が、どのファイルの読み取りも遅い | 並列度 1 の 1 回目は、3 サイズとも SMB の中央値が短かった。並列度 32 の 1 MiB は、3 つの読み先の p50 が 20 ms 以内の差だった。トラック R では、先に読んだ SMB の 1 MiB（145.1〜157.8 ms）が、S3 Access Points（112.2〜119.0 ms）より長かった |
| この表の SMB と S3 の差は、経路の差だけである | 測っている区間が違う。SMB は開閉を含み、S3 は TLS と署名を含む。経路の内訳は分けていない |
| 並列度を上げると、SMB の小さいファイルの IOPS が頭打ちになる | 並列度 32 以上の SMB の 8 KiB と 64 KiB は、ハーネスの限界が混ざっている可能性があり、比較に使わない。サービスの性質としては読まない |
| 128 MBps のファイルシステムは、読み取りも 128 MB/s で止まる | SMB の 1 MiB は 247.8〜254.7 MB/s だった。AWS はバーストを文書化している。この測定は原因を確かめていない（[測っていないこと](#測っていないこと)） |

---

## 関連ドキュメント

- [S3-Burst-on-ONTAP-Files: S3 Access Points と S3 バケットの比較（Linux）](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-iops-concurrency.md): 同じコードと時計で S3 Access Points と S3 バケットを測った記録。書き込みの上限もここ
- [S3-Burst-on-ONTAP-Files: SMB の測定（Windows）](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md): スループットと IOPS、非特権ユーザーで測る理由
- [S3-Burst-on-ONTAP-Files: 階層化の遅延の記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-tier-latency-in-vpc-measured.md): `CapacityPoolReadOperations` で読んだ層を分類する方針
- [同じ 7 つの読み方で EFS・FSx for ONTAP・S3 Standard を読んだ測定](cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md): Linux の t3.micro、NFS と S3 API
- [階層化のローカルキャッシュ](tiering-local-cache-hides-capacity-pool-reads.md): キャッシュが読み取りの層の指標を隠すこと
- [iPhone のファイルアプリと DFS 名前空間](../../client-access/notes/ios-files-app-and-dfs-namespaces.md): SMB と S3 Access Points の両方で公開する構成
- [ファイルストレージの階層化と費用](../../../reference/comparison/file-storage-tiering-and-cost.md): S3 Standard と S3 Standard-IA の料金
- [測定用ハーネス](../../../../../examples/smb-s3-read/README.md)
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)
