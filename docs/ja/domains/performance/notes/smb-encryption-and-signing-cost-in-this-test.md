---
title: SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった。既定値は FSx for ONTAP と FSx for Windows で違う
lifecycle: [design, build]
domains: [performance, security-governance]
evidence: verified
verified_on: 2026-12-30
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# SMB の暗号化と署名は、ファイルの I/O の性能をどれだけ下げるか？

この検証の負荷では、暗号化と署名をどちらも外した場合と、暗号化を要求した場合の差は ±7% 以内でした。比べる前に、両サービスで既定の保護の状態が違うことに気をつけてください。

## このノートで学べること

- SMB の暗号化と署名を外したときと、暗号化を要求したときの、DiskSpd の 8 種類の負荷の値の比
- Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）と Amazon FSx for Windows File Server（以下 FSx for Windows）の、SMB の暗号化と署名の既定値の違い

## このノートが答えないこと

- ファイルサーバーやクライアントの CPU が上限に近い負荷での差。測った負荷では、どちらの CPU も上限に達していません（理由: 範囲外）
- 第 2 世代と第 3 世代の FSx for ONTAP での差。第 1 世代だけを測りました（理由: 範囲外）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

### 結論

**この負荷では、SMB の暗号化の有無は、性能の比較やサービスの選択を左右する大きさではありませんでした。** ただし既定の状態は両サービスで違います。そのまま 2 つのサービスの値を比べると、サービスの差に、暗号化の有無の差が混ざります。比べる前に、両サービスの保護の状態をそろえてください。

> **区分**: `verified` — 検証日 2026-12-12〜13、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3）と FSx for Windows の `MULTI_AZ_1`、SSD 1,024 GiB、SMB 3.1.1、Multichannel 有効。クライアントは m6in.2xlarge（Windows Server 2025）1 台、DiskSpd 2.3.0。各条件 1 回の実測です。値の全体は [`examples/vdi-fslogix/docs/performance-results.md`](../../../../../examples/vdi-fslogix/docs/performance-results.md) の「SMB の暗号化と署名の影響」にあります。

---

### 既定の保護の状態

既定のまま、Windows Server 2025 のクライアント（既定の SMB クライアントの設定）から両サービスに接続し、`Get-SmbConnection` の `Signed` と `Encrypted` を読みました（2026-12-12、2 台で各 1 回）。

| サービス | サーバー側の既定 | 接続の結果 |
|---|---|---|
| FSx for ONTAP | `smb_encryption` も `smb_signing` も false（ONTAP REST の `/api/protocols/cifs/services` の `security`） | Windows Server 2025 のクライアントが署名を要求するので、署名だけが付いた |
| FSx for Windows | `EncryptData` が True（`Get-FSxSmbServerConfiguration`） | 暗号化された |

Windows Server 2025 は、既定で送信の SMB 署名を要求します（[SMB の署名の動作の制御](https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-signing)）。そのため、クライアントを既定のまま使うと、FSx for ONTAP 側も署名なしにはなりませんでした。

---

### 暗号化と署名の有無による差

| 測定 | スループットキャパシティ | SMB の保護 |
|---|---|---|
| A | 256 MBps | 暗号化も署名もなし |
| B（A の対照） | 256 MBps | 暗号化あり |
| C | 512 MBps | 署名だけ（暗号化を外した） |

A と B の比（暗号化も署名もなし ÷ 暗号化あり）は、次のとおりです。テストは 8 種類（4 KiB ランダム書き込み、8 KiB ランダム読み取り、64 KiB と 1 MiB のシーケンシャル、8 KiB ランダムの読み書き混在、20 プロセスの同時 I/O、キュー深度 8）で、測定は各 300 秒です。

| サービス | 比べられたテスト | 比 |
|---|---|---|
| FSx for ONTAP | 4 KiB ランダム書き込み、64 KiB と 1 MiB のシーケンシャル書き込み、読み書き混在、キュー深度 8 | 0.93〜1.04 |
| FSx for Windows | 上に加えて 8 KiB ランダム読み取りと 20 プロセス | 1.00〜1.03 |

比べられなかったテストもあります。

- FSx for ONTAP の 8 KiB ランダム読み取り、1 MiB のシーケンシャル読み取り、20 プロセス: 片方の回だけ、読み取りがキャッシュから返った（`DiskIopsUtilization` が 3% と 100% で、条件がそろわなかった）
- FSx for Windows の 1 MiB のシーケンシャル読み取り（566 と 276 MB/s）: 両方の回で `FileServerDiskThroughputUtilization` が 100% で、256 MBps のディスクのスループットのバーストの残りの差と切り分けられなかった

**比べられたテストでは、暗号化と署名の有無による差は ±7% 以内でした。** C（署名だけ）は、スループットキャパシティが A と B と違うため、この比には入れていません。

#### 2026-12-30 の測り直し（4 条件、同じ 128 MBps）

署名だけの影響を暗号化と分けるため、同じスループットキャパシティで 4 条件を順に測りました。FSx for ONTAP は既存の第 1 世代 `SINGLE_AZ_1`（128 MBps、ONTAP 9.19.1P4D3、ほかの作業と共有のファイルシステム）に作った SVM、FSx for Windows は新しく作った `MULTI_AZ_1`（SSD 1,024 GiB、128 MBps）です。クライアントは m6in.2xlarge 1 台（Windows Server 2025）、テストは上と同じ 8 種類で、各 120 秒、準備運転 30 秒、各条件 1 回です。

各条件では、サーバーとクライアントの設定を変え、クライアントを再起動してから、`Get-SmbConnection` の `Signed` と `Encrypted` が下の表のとおりであることを確かめて測りました。DiskSpd のジョブの側でも、自分の接続の状態を記録しています。手順は `examples/vdi-fslogix/scripts/remeasure-m4.sh` です。

| 順 | 条件 | FSx for ONTAP の `smb_encryption` | FSx for Windows の `EncryptData` | クライアントの署名の要求 | 確かめた接続（`Signed`/`Encrypted`） |
|---|---|---|---|---|---|
| 1 | 暗号化あり | true | true | 要求する（既定） | False/True |
| 2 | 署名だけ | false | false | 要求する（既定） | True/False |
| 3 | 保護なし | false | false | 要求しない | False/False |
| 4 | 暗号化あり（1 の繰り返し） | true | true | 要求する（既定） | False/True |

1 に対する比（IOPS）は次のとおりです。4 と 1 の比は、条件を変えずに繰り返したときのずれです。

| サービス | 比べられたテスト | 保護なし ÷ 暗号化あり | 署名だけ ÷ 暗号化あり | 繰り返し ÷ 1 回目 |
|---|---|---|---|---|
| FSx for ONTAP | 8 種類のうち 7 種類 | 0.98〜1.04 | 0.96〜1.01 | 0.99〜1.01 |
| FSx for Windows | 8 種類のうち 6 種類 | 1.00〜1.04 | 1.00〜1.02 | 0.98〜1.00 |

比べられなかったテストと、その理由は次のとおりです。

- FSx for ONTAP の、キャッシュを通す読み書き混在: 同じ暗号化ありの 1 回目と 4 回目で 0.78 倍ずれ、保護の有無の差と切り分けられなかった
- FSx for Windows の 1 MiB の順次の読み取りと書き込み: 4 条件のどれでも、どちらかが止まった（読み取りが約 9 IOPS で遅延の中央値約 875 ms、または書き込みが 0 IOPS）。暗号化ありの回でも出たので、保護の有無とは別の現象。[1 つのファイルへの I/O のノート](single-file-io-depends-on-file-count-and-prior-caching.md)の、時間が延びたテストと同じ形

**署名だけの場合も、比べられたテストでは、暗号化ありとの差は ±4% 以内で、同じ条件を繰り返したときのずれ（±2%）と同じ程度でした。** FSx for ONTAP はほかの作業と共有のファイルシステムで、その作業の負荷が値に入った可能性があります。

---

### 本番での決め方

暗号化を要求するかは、性能ではなく、転送中のデータの保護の要件で決めます。FSx for ONTAP の第 1 世代は、東京リージョンでは Nitro による自動の転送中の暗号化の対象外です。第 2 世代と第 3 世代は、提供されるすべてのリージョンで対象です（[Encrypting data in transit](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/encryption-in-transit.html)、2026-12-12 に本文を確認）。対象外の構成では、SMB の暗号化を設定しない限り、クライアントと SVM の間の SMB は暗号化されません。

| 要件 | 設定 | トレードオフ |
|---|---|---|
| 転送中のデータを暗号化する | 両サービスで SMB の暗号化を要求する | 暗号化と復号の処理が、クライアントとファイルサーバーにかかる。この検証の負荷では、差は ±7% 以内だった |
| 改ざんの検出だけでよい | 署名を要求し、暗号化はしない | データの中身は、暗号化されずにネットワークを流れる |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1` と FSx for Windows `MULTI_AZ_1`（どちらも SSD 1,024 GiB、SSD IOPS 3,072、256 または 512 MBps）。クライアント 1 台（m6in.2xlarge、Windows Server 2025）。DiskSpd 2.3.0、書き込みのキャッシュを使わない（`-Sh`）、圧縮できない乱数 |
| 構成（2026-12-30） | FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`（128 MBps、共有のファイルシステム）の SVM と、FSx for Windows `MULTI_AZ_1`（SSD 1,024 GiB、128 MBps）。クライアント 1 台（m6in.2xlarge、Windows Server 2025）。DiskSpd 2.3.0、各 120 秒、準備運転 30 秒 |
| 検証日 | 2026-12-12〜13、2026-12-30（日本時間） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 既定のまま接続し、クライアントで `Get-SmbConnection` の `Signed` と `Encrypted` を読む | 両サービスの既定の保護の状態 |
| 2 | 両サービスの保護の状態をそろえる（FSx for ONTAP は SVM の `smb_encryption`、FSx for Windows は `Set-FSxSmbServerConfiguration -EncryptData`） | 比べる条件 |
| 3 | 暗号化ありとなしで同じ負荷を流し、値と `DiskIopsUtilization` を記録する | 暗号化の有無の差と、キャッシュの状態がそろったか |

```powershell
Get-SmbConnection | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted
```

### 期待結果

- 手順 1: FSx for ONTAP は `Signed` が True で `Encrypted` が False、FSx for Windows は `Encrypted` が True
- 手順 3: この検証では、CPU が上限に近くない負荷で、差は ±7% 以内だった

## Read next

- [1 つのファイルへの I/O の値は、ファイルの数と直前の書き込みのキャッシュの扱いで変わる](single-file-io-depends-on-file-count-and-prior-caching.md)
