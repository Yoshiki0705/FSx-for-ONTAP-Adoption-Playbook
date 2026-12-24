---
title: FSLogix のコンテナーを継続的可用性（CA）の共有に置くと、30 秒の切断とファイルサーバーの切り替えで、プロファイルの I/O はエラーにならなかった
lifecycle: [design, operate]
domains: [client-access, data-protection]
evidence: verified
verified_on: 2026-12-13
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# FSLogix のコンテナーを置く共有は、継続的可用性（CA）にすべきか？

CA にしてください。CA の共有では、ネットワークの 30 秒の切断とファイルサーバーの切り替えの間も、プロファイルへの I/O はエラーになりませんでした。CA のない共有では、どちらでもエラーが出ました。

## このノートで学べること

- FSLogix のプロファイルコンテナーを置く SMB 共有で、継続的可用性（CA）の有無により、切断と切り替えのときの挙動がどう変わるか
- セッションホストがクラッシュしたあと、別のホストで同じユーザーがログオンできるまでの時間

## このノートが答えないこと

- 30 秒より長い切断と、切断を繰り返したときの挙動。試していません（理由: 時間の都合）
- AWS、NetApp、Microsoft が、FSx for ONTAP の CA の共有を FSLogix の保存先として扱うかどうか。どの文書にも記載がありません（2026-12-12 に検索）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**FSLogix のコンテナーを置く共有は、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）でも Amazon FSx for Windows File Server（以下 FSx for Windows）でも、CA にします。** CA の共有では、開いたファイルのハンドルが切断と切り替えをまたいで保たれ、I/O は待たされても失敗しませんでした。

> **区分**: `verified` — 検証日 2026-12-12〜13、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3）と FSx for Windows の `MULTI_AZ_1`、スループット容量 256 と 512 MBps、SMB 3.1.1（暗号化あり）。セッションホストは Windows Server 2025、FSLogix 3.26.826.17182。各条件 1 回の実測です。環境とスクリプトは [`examples/vdi-fslogix/`](../../../../../examples/vdi-fslogix/README.md) にあります。

同じファイルシステムに、CA の共有（`profiles_ca`）と CA のない共有（`profiles`）を作り、ログオン中のユーザーのセッションから、2 秒ごとに 2 MiB の書き込みスルーの保存と読み取りを続けて比べました。

---

### ネットワークの 30 秒の切断

セッションホストのネットワークアダプターを 30 秒無効にしました（`scripts/b-series.sh <ontap|windows> b9`）。SMB が再接続するまでの時間は、両サービスとも 31〜35 秒でした。

| 共有 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| CA あり | 保存が 1 回だけ 33.7 秒待たされ、成功した。エラー 0 件 | 保存が 1 回だけ 33.3 秒待たされ、成功した。エラー 0 件 |
| CA なし | 保存と読み取りが各 15 回失敗した（「A device which does not exist was specified」など） | 保存と読み取りが各 1 回失敗した |

どちらの共有でも、再接続のあとは成功に戻り、RDP のセッションは続きました。CA のない共有での失敗の回数の差は、FSLogix がコンテナーを接続し直し始めた時刻の差と一致しました（FSx for ONTAP は切断の 1 秒後、FSx for Windows は SMB の再接続の直後）。どちらの側の動きがこの時刻を決めたかは、確かめていません。

---

### ファイルサーバーの切り替え

両方のファイルシステムのスループット容量を同時に変更し、Multi-AZ のファイルサーバーを切り替えさせました（AWS が両サービスのフェイルオーバーの試験の方法として文書化している操作です）。

| 観測 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| FSLogix のセッションの保存（CA の共有） | 最長 2.8 秒待たされ、エラー 0 件。コンテナーは切り離されなかった | 最長 2.7 秒待たされ、エラー 0 件。コンテナーは切り離されなかった |
| 1 秒ごとの I/O（CA あり） | 最長の停止 4.1 秒、エラー 0 件 | 最長の停止 5.1 秒、エラー 0 件 |
| 1 秒ごとの I/O（CA なし） | 最長の停止 6.1 秒、エラー 2 件 | 最長の停止 4.9 秒、エラー 1 件 |

上の表は、512 から 256 MBps への変更（2026-12-13、FSLogix のセッションあり）です。256 から 512 MBps への変更（2026-12-12、セッションなしの I/O の観測）でも、CA の共有はエラー 0 件、CA のない共有は切り替えのたびに開いたハンドルが失われました（FSx for ONTAP 4 件、FSx for Windows 2 件）。切り替えの後のログオンは、両サービスとも通常のプロファイルでした。

---

### セッションホストがクラッシュしたとき

セッションホストを停止エラーにし（`aws ec2 send-diagnostic-interrupt`）、別のホストで同じユーザーがログオンしました。CA の共有です。

| 観測 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| 停止の 8 秒後のログオン | VHDX が使用中で、60 秒の再試行の後にローカルのプロファイルになった | 2 分以内にデスクトップまで進まなかった |
| プロファイルを読み込めた時刻 | 停止の 3 分 12 秒後 | 停止の 3 分 21 秒後 |
| 停止の前に書いたデータ | 読めた | 読めた |

ロックが解放されるまで約 3 分かかりました。CA の共有の永続ハンドルを、ファイルサーバーが一定時間保持してから解放したと考えています。サーバー側のハンドルの保持時間を読む手段は用意しておらず、確かめていません。

**運用では、クラッシュの直後に別のホストへログオンするとローカルのプロファイルになることを、手順に書いておきます。** 数分待ってから再ログオンする案内を入れるか、FSLogix の `PreventLoginWithFailure=1` で、ローカルのプロファイルの代わりにサインアウトの案内にします。

なお、`aws ec2 stop-instances --force` では Windows が正常に終了し、クラッシュの再現になりませんでした。

---

### CA の共有の作り方とドキュメントの記載

| サービス | 作り方 | ドキュメント |
|---|---|---|
| FSx for ONTAP | ONTAP REST の共有の `continuously_available` プロパティ（`examples/vdi-fslogix/scripts/remote/setup/20-ontap-shares.ps1`） | ユーザーガイドに CA の共有の記載はありません。NetApp の KB は、CA の共有の用途を Hyper-V over SMB、SQL Server over SMB、Azure NetApp Files 上の FSLogix としています（[What are SMB Continuous Availability (CA) Shares](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares)） |
| FSx for Windows | `New-FSxSmbShare -ContinuouslyAvailable`（`30-windows-shares.ps1`） | ユーザーガイドが、`New-FSxSmbShare` の `-ContinuouslyAvailable $True` で CA の共有を作る手順と、Multi-AZ では可用性も高くなることを書いています（[Managing file shares](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-file-shares.html#create-ca-share)、2026-12-24 に確認） |

Microsoft は、Azure NetApp Files に FSLogix のコンテナーを置くときに CA を有効にするよう書いています（[Store FSLogix profile containers on Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp)）。

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1` と FSx for Windows `MULTI_AZ_1`（どちらも SSD 1,024 GiB、256 または 512 MBps）。SMB 3.1.1、暗号化あり、Multichannel 有効。セッションホスト 2 台（m6i.xlarge、Windows Server 2025、FSLogix 3.26.826.17182） |
| 検証日 | 2026-12-12〜13（日本時間） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 同じファイルシステムに、CA の共有と CA のない共有を 1 つずつ作る | 比べる条件 |
| 2 | FSLogix の `VHDLocations` を片方に向け、ログオン中のセッションで書き込みと読み取りを繰り返す | 基準の I/O |
| 3 | セッションホストのネットワークアダプターを 30 秒無効にする | 切断の間のエラーの有無 |
| 4 | スループット容量を変更して、ファイルサーバーを切り替えさせる | 切り替えの間のエラーの有無 |
| 5 | 共有を入れ替えて手順 2〜4 を繰り返す | CA の有無による違い |

```bash
cd examples/vdi-fslogix
scripts/b-series.sh ontap b9
scripts/f-series.sh f1f2 both 256
```

### 期待結果

- 手順 3 と 4: CA の共有ではエラーが 0 件で、操作が待たされるだけになる。CA のない共有では、開いていたハンドルが失われ、エラーが出る

## Read next

- [VDI の FSLogix の比較の最終報告](../../../../../examples/vdi-fslogix/docs/final-report.md)
