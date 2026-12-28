# 性能試験の結果（E-4、E-9）

FSx for ONTAP と FSx for Windows に、同じ DiskSpd の負荷を同じ順序で 3 回ずつかけた結果です。VDI のプロファイルコンテナーに近い 1 つの大きなファイルへの I/O と、ユーザーごとのファイルへの同時の I/O で、どこが先に上限に達するかを確かめるために測りました。

ここにある数値は、この検証環境で 1 回ずつ 3 回測った値で、サービスの一般的な性能値ではありません。同じ構成でも、ファイルの大きさ、並列度、キャッシュの状態で変わります。

## 1. 測定の条件

| 項目 | 値 |
|---|---|
| 測定日 | 2026-12-12〜13（UTC） |
| リージョン | ap-northeast-1 |
| FSx for ONTAP | 第 1 世代 Multi-AZ、SSD 1,024 GiB（SSD IOPS 3,072）、スループットキャパシティ 512 MBps |
| FSx for Windows | Multi-AZ、SSD 1,024 GiB（SSD IOPS 3,072）、スループットキャパシティ 512 MBps |
| SMB | 3.1.1、両サービスとも暗号化を要求、Multichannel 有効 |
| クライアント | load01（m6in.2xlarge、Windows Server 2025）1 台。NTttcp で測ったクライアントのネットワークの上限は 3,042.667 MB/s（E-2） |
| DiskSpd | 2.3.0。1 テストあたり準備運転 60 秒、測定 300 秒。`-Sh`（クライアントとサーバーの書き込みキャッシュを使わない）。書き込みのデータは圧縮できない乱数（`-Z1M`） |
| 順序 | ONTAP 1 回目、Windows 1 回目、Windows 2 回目、ONTAP 2 回目、ONTAP 3 回目、Windows 3 回目（ABBA）。サービスを切り替えるたびに 600 秒待った |
| 作業ファイル | 1 ファイルのテストは 20 GiB の 1 ファイル。複数のテスト（`multi`、`logon`）は、プロセスごとに 1 GiB のファイルを 1 つ |

キャッシュを通す「-cached」のテストも流しましたが、比較には使いません。理由は[課題の整理](findings.md)の F-022 にあります。

## 2. テストの内容

| テスト | ブロックサイズ | パターン | 書き込みの割合 | キューの深さ × スレッド | プロセス数 |
|---|---|---|---|---|---|
| rw4k | 4 KiB | ランダム | 100% | 8 × 4 | 1 |
| rr8k | 8 KiB | ランダム | 0% | 8 × 4 | 1 |
| sw64k | 64 KiB | シーケンシャル | 100% | 4 × 2 | 1 |
| mix70 | 8 KiB | ランダム | 30% | 8 × 4 | 1 |
| mix30 | 8 KiB | ランダム | 70% | 8 × 4 | 1 |
| sr1m | 1 MiB | シーケンシャル | 0% | 4 × 2 | 1 |
| sw1m | 1 MiB | シーケンシャル | 100% | 4 × 2 | 1 |
| qd1、qd4、qd8、qd32 | 8 KiB | ランダム | 30% | 1、4、8、32 × 4 | 1 |
| multi20、multi40、multi80 | 8 KiB | ランダム | 30% | 1 × 1 | 20、40、80 |
| logon20、logon40 | 半数は 64 KiB のシーケンシャルな読み取り、半数は 8 KiB のランダム（読み取り 90%） | — | — | 1 × 1 | 20、40 |

`logon` は、多数のユーザーのログオンが重なったときのプロファイルの読み込みを、ファイルの I/O で近似したものです。FSLogix の実際のログオンの測定は B-16 と C-2 で行います。

## 3. 結果

値は IOPS（読み書きの合計）です。sw64k、sr1m、sw1m は MB/s（読み書きの合計）です。「中断」は、DiskSpd が「測定の開始前に中断された」と記録し、値がない回です。変動係数は、値のある回の標準偏差を平均で割った値です。

| テスト | サービス | 1 回目 | 2 回目 | 3 回目 | 平均 | 変動係数 | p99 の平均（ms） |
|---|---|---|---|---|---|---|---|
| rw4k | FSx for ONTAP | 15,905 | 15,930 | 15,759 | 15,865 | 0.5% | 3.28 |
| rw4k | FSx for Windows | 3,107 | 406 | 3,106 | 2,206 | 57.7% | 59.05 |
| rr8k | FSx for ONTAP | 1,982 | 2,713 | 2,602 | 2,432 | 13.2% | 16.11 |
| rr8k | FSx for Windows | 1,663 | 1,662 | 9 | 1,111 | 70.1% | 1,182.51 |
| sw64k（MB/s） | FSx for ONTAP | 216 | 217 | 216 | 216 | 0.2% | 5.04 |
| sw64k（MB/s） | FSx for Windows | 157 | 158 | 4 | 107 | 67.7% | 44.03 |
| mix70 | FSx for ONTAP | 35,490 | 34,488 | 34,843 | 34,940 | 1.2% | 3.25 |
| mix70 | FSx for Windows | 927 | 928 | 926 | 927 | 0.1% | 49.08 |
| mix30 | FSx for ONTAP | 20,744 | 20,497 | 20,579 | 20,607 | 0.5% | 3.18 |
| mix30 | FSx for Windows | 10 | 10 | 中断 | 10 | 0.0% | 6,890.16 |
| sr1m（MB/s） | FSx for ONTAP | 1,151 | 1,151 | 1,151 | 1,151 | 0.0% | 11.71 |
| sr1m（MB/s） | FSx for Windows | 259 | 270 | 中断 | 265 | 2.2% | 36.08 |
| sw1m（MB/s） | FSx for ONTAP | 522 | 524 | 516 | 520 | 0.7% | 34.99 |
| sw1m（MB/s） | FSx for Windows | 531 | 532 | 222 | 428 | 34.1% | 36.92 |
| qd1 | FSx for ONTAP | 4,431 | 4,441 | 4,412 | 4,428 | 0.3% | 2.11 |
| qd1 | FSx for Windows | 927 | 926 | 927 | 927 | 0.1% | 9.99 |
| qd4 | FSx for ONTAP | 18,195 | 18,331 | 18,351 | 18,292 | 0.4% | 2.49 |
| qd4 | FSx for Windows | 926 | 925 | 924 | 925 | 0.1% | 27.78 |
| qd8 | FSx for ONTAP | 34,783 | 35,037 | 35,290 | 35,037 | 0.6% | 3.29 |
| qd8 | FSx for Windows | 925 | 925 | 924 | 925 | 0.1% | 49.23 |
| qd32 | FSx for ONTAP | 76,657 | 78,099 | 78,981 | 77,912 | 1.2% | 6.56 |
| qd32 | FSx for Windows | 924 | 924 | 924 | 924 | 0.0% | 164.87 |
| multi20 | FSx for ONTAP | 3,002 | 2,992 | 2,999 | 2,998 | 0.1% | 62.27 |
| multi20 | FSx for Windows | 3,114 | 3,114 | 3,114 | 3,114 | 0.0% | 37.64 |
| multi40 | FSx for ONTAP | 3,237 | 3,248 | 3,250 | 3,245 | 0.2% | 113.75 |
| multi40 | FSx for Windows | 3,114 | 3,113 | 3,113 | 3,113 | 0.0% | 76.77 |
| multi80 | FSx for ONTAP | 4,971 | 4,454 | 4,482 | 4,636 | 5.1% | 218.76 |
| multi80 | FSx for Windows | 3,094 | 3,093 | 3,093 | 3,093 | 0.0% | 128.28 |
| logon20 | FSx for ONTAP | 19,475 | 11,602 | 11,173 | 14,083 | 27.1% | 49.47 |
| logon20 | FSx for Windows | 3,260 | 3,260 | 3,260 | 3,260 | 0.0% | 35.99 |
| logon40 | FSx for ONTAP | 15,786 | 12,164 | 12,116 | 13,355 | 12.9% | 182.87 |
| logon40 | FSx for Windows | 3,183 | 3,183 | 3,183 | 3,183 | 0.0% | 75.67 |

## 4. 上限に達したところ

CloudWatch の 1 分ごとの最大値と、AWS の文書の性能表から判定しました。文書の値は、FSx for ONTAP ユーザーガイドの「Impact of throughput capacity on performance」の、東京を含む地域の第 1 世代 Multi-AZ の 512 MBps の行です（ネットワークのスループットはベースライン 625 MBps、バースト 1,250 MBps。ディスクのスループットは 512 MBps。NVMe のキャッシュは 536 GB）。

| テスト | FSx for ONTAP | FSx for Windows |
|---|---|---|
| multi20〜80、logon20、logon40 | SSD の IOPS（`DiskIopsUtilization` 100%）。80 プロセスで 3,072 を超えたのは、キャッシュから読まれた分と考えられる（確かめていない） | SSD の IOPS（`DiskIopsUtilization` 100%） |
| sw1m | ディスクのスループット（約 520 MB/s。文書の 512 MBps と同じ水準） | ディスクのスループット（`FileServerDiskThroughputUtilization` 100%） |
| sr1m | ネットワークのバースト（1,151 MB/s。文書のバースト 1,250 MBps に近い。20 GiB のファイルは NVMe のキャッシュに収まる） | どの指標も 100% に達していない（ディスクのスループット 53%、`DiskIopsUtilization` 41%）。上限の場所は判定できていない |
| qd32 | ファイルサーバーの CPU（`CPUUtilization` 80%） | どの指標も 100% に達していない（`DiskIopsUtilization` 30%、CPU 1%）。F-021。後の 3 回（E-6、E-7、E-7 の対照）では、暗号化の有無によらず約 3,120 IOPS で SSD の上限に達し、約 925 IOPS は再現しなかった（第 6 章） |
| qd1〜qd8、mix70、mix30 | 上限に達していない（キューの深さに比例して IOPS が上がった） | 約 925 IOPS（mix30 は 10 IOPS）で止まり、キューの深さを上げると遅延だけが伸びた。F-021。この約 925 IOPS は、後の 3 回では再現しなかった（第 6 章） |

## 5. 再現性（E-9）

計画の合格条件は、3 回の変動係数が 15% 以内です。15% を超えた項目は次のとおりです。

| テスト | サービス | 起きたこと | 原因 |
|---|---|---|---|
| logon20 | FSx for ONTAP | 1 回目だけ 19,475 IOPS で、2 回目と 3 回目は約 11,400 IOPS | 確かめていない |
| rw4k | FSx for Windows | 2 回目だけ 406 IOPS（ほかは約 3,100） | 確かめていない。F-023 |
| rr8k、sw64k、sw1m | FSx for Windows | 3 回目だけ大きく下がった（rr8k は 9 IOPS、平均の遅延 3.5 秒） | 確かめていない。F-023 |
| mix30、sr1m | FSx for Windows | 3 回目は中断で値がない | 確かめていない。F-023 |

FSx for Windows で値が下がった回は、サーバー側の `DiskIopsUtilization` が 13% 前後、CPU が 1% で、ファイルサーバーの資源は空いていました。その時間帯に、週次のメンテナンスの時間（土曜 17:30 UTC から）と、管理操作（スループットキャパシティの変更など）はありませんでした。

## 6. SMB の暗号化と署名の影響（E-6、E-7）

| 測定 | スループットキャパシティ | SMB の保護 | 1 回ずつ測ったテスト |
|---|---|---|---|
| E-6 | 512 MBps | 署名だけ（暗号化を外した） | rw4k、rr8k、sw64k、sr1m、sw1m、mix70、multi20、qd8 |
| E-7 | 256 MBps | 暗号化も署名もなし | 同じ 8 本 |
| E-7 の対照 | 256 MBps | 暗号化あり（E-4 と同じ） | 同じ 8 本 |

E-7 と対照の比（暗号化も署名もなし / 暗号化あり）は、キャッシュの状態がそろったテストで、FSx for ONTAP が 0.93〜1.04（rw4k、sw64k、mix70、qd8、sw1m）、FSx for Windows が 1.00〜1.03（rw4k、rr8k、sw64k、mix70、qd8、multi20、sw1m）でした。FSx for Windows の sr1m（566 と 276 MB/s）は、両方の回で `FileServerDiskThroughputUtilization` が 100% で、256 MBps のディスクのスループットのバーストの残りの差と切り分けられませんでした。この負荷では、暗号化と署名の有無による差は ±7% 以内です。FSx for ONTAP の rr8k、sr1m、multi20 は、片方の回だけキャッシュから読まれ（`DiskIopsUtilization` が 3% と 100%）、比べられませんでした。

FSx for Windows の 1 ファイルの mix70 と qd8 は、3 回とも約 3,120 IOPS（`DiskIopsUtilization` 100%）で、E-4 の約 925 IOPS は再現しませんでした。暗号化ありの対照でも 3,120 IOPS なので、E-4 の値は暗号化では説明できません。E-4 との違いとして分かっているのは、3 回とも Load01 の再起動の直後に始めたことです。E-6 はスループットキャパシティの変更より前に測ったので、切り替えは原因ではありません（F-021）。

値: 記録（非公開）。

## 7. 再現の手順

```bash
scripts/perf.sh series 300 60                    # ABBA × 3。この検証では約 14.5 時間
scripts/perf.sh status <run-id>                  # 進み具合
scripts/perf.sh fetch <run-id>                   # 結果を results/perf/<run-id>/ へ
scripts/perf.sh summary <run-id> > summary.csv   # 1 テスト 1 行の CSV
RUN=<run-id> python3 scripts/perf_window_metrics.py <ファイルシステムの ID> <テスト名>...   # CloudWatch
```

測定の前に、両方のスループットキャパシティを同じ値にそろえ（`scripts/throughput-change.sh 512`）、変更後の最適化が終わるのを待ちます。
