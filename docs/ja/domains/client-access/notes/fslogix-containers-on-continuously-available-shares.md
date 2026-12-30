---
title: FSLogix のコンテナーを継続的可用性（CA）の共有に置くと、30 秒の切断とファイルサーバーの切り替えで、プロファイルの I/O はエラーにならなかった
lifecycle: [design, operate]
domains: [client-access, data-protection]
evidence: verified
verified_on: 2026-12-29
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# FSLogix のコンテナーを置く共有は、継続的可用性（CA）にすべきか？

CA の共有では、ネットワークの 30 秒の切断とファイルサーバーの切り替えの間も、プロファイルへの I/O はエラーになりませんでした。CA のない共有では、どちらでもエラーが出ました。ただし FSx for ONTAP で FSLogix に CA の共有を使う扱いの記載は、AWS、NetApp、Microsoft のどの文書にも見つけられていません。CA を使う場合は、採用前に各社の文書で扱いを確かめてください。

## このノートで学べること

- FSLogix のプロファイルコンテナーを置く SMB 共有で、継続的可用性（CA）の有無により、切断と切り替えのときの挙動がどう変わるか
- セッションホストがクラッシュしたあと、別のホストで同じユーザーがログオンできるまでの時間

## このノートが答えないこと

- 300 秒を超える切断。試していません（理由: 時間の都合）
- AWS、NetApp、Microsoft が、FSx for ONTAP の CA の共有を FSLogix の保存先として扱うかどうか。どの文書にも記載を見つけられていません（2026-12-12 に検索し、NetApp の KB は 2026-12-30 に再確認）。FSx for Windows のユーザーガイドは CA の共有の作り方を書いていますが、FSLogix の記述は見つけられていません（2026-12-30 に確認）
- CA なしの共有での、セッションホストのクラッシュ後のロックの解放時間。測ったのは CA の共有だけです（理由: 時間）

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**CA の共有では、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）でも Amazon FSx for Windows File Server（以下 FSx for Windows）でも、開いたファイルのハンドルが切断と切り替えをまたいで保たれ、I/O は待たされても失敗しませんでした。CA なしの共有では、どちらもエラーが出ました。** ただし、NetApp の KB（オンプレミスの ONTAP 9 向け）は、CA の共有の用途を Hyper-V、SQL Server、Azure NetApp Files 上の FSLogix に限っており、FSx for ONTAP への適用は書いていません。FSx for Windows のユーザーガイドにも FSLogix の記述はありません。CA を使うかどうかは、各社の文書で扱いを確かめてから決めます。

> **区分**: `verified` — 検証日 2026-12-12〜13 と、環境を作り直した 2026-12-27（再測定。ONTAP のバージョンは確認していません。確かめる条件: 同じテンプレートで作り直し、ONTAP REST の `/api/cluster` で版を読む）、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3）と FSx for Windows の `MULTI_AZ_1`、スループットキャパシティ 256 と 512 MBps、SMB 3.1.1（暗号化あり）。セッションホストは Windows Server 2025、FSLogix 3.26.826.17182。各条件 1 回の実測です（2026-12-27 のロックの解放は各 3 回、接続し直しの始まりは各条件 2 回）。環境とスクリプトは [`examples/vdi-fslogix/`](../../../../../examples/vdi-fslogix/README.md) にあります。

同じファイルシステムに、CA の共有（`profiles_ca`）と CA のない共有（`profiles`）を作り、ログオン中のユーザーのセッションから、2 秒ごとに 2 MiB の書き込みスルーの保存と読み取りを続けて比べました。

---

### ネットワークの 30 秒の切断

セッションホストのネットワークアダプターを 30 秒無効にしました（`scripts/b-series.sh <ontap|windows> b9`）。SMB が再接続するまでの時間は、両サービスとも 31〜35 秒でした。

| 共有 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| CA あり | 保存が 1 回だけ 33.7 秒待たされ、成功した。エラー 0 件 | 保存が 1 回だけ 33.3 秒待たされ、成功した。エラー 0 件 |
| CA なし | 保存と読み取りが各 15 回失敗した（「A device which does not exist was specified」など） | 保存と読み取りが各 1 回失敗した |

どちらの共有でも、再接続のあとは成功に戻り、RDP のセッションは続きました。CA のない共有での失敗の回数の差は、FSLogix がコンテナーを接続し直し始めた時刻の差と一致しました（FSx for ONTAP は切断の 1 秒後、FSx for Windows は SMB の再接続の直後）。どちらの側の動きがこの時刻を決めたかは、確かめていません。

2026-12-27 に、CA の共有でさらに長い切断を試しました（アダプターの無効化、各 1 回）。

| 切断 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| 60 秒 | 保存が 60.4 秒待たされて成功。エラー 0 件。デタッチなし | 保存が 61.4 秒待たされて成功。エラー 0 件。デタッチなし |
| 120 秒 | 待った書き込み 1 件が 121.2 秒後に失敗し、直後の読み取りも 1 件失敗した。FSLogix が約 1 秒後にデタッチを検知して接続し直し、コンテナーは接続された状態に戻った | 保存が 121.8 秒待たされて成功。エラー 0 件。デタッチなし |
| 30 秒を 5 回 | 保存の最長 33.3 秒、エラー 0 件 | 保存の最長 33.5 秒、エラー 0 件 |

120 秒の FSx for ONTAP の失敗は、2026-12-29 の再測定で 3 回とも再現しました（下の表）。この再測定の FSx for ONTAP は Single-AZ 1（128 MBps、共有のファイルシステム）で、FSx for Windows は Multi-AZ（128 MBps）です。配置が違うので、失敗がサービスの性質か配置の違いかは分けられていません。時間切れがサーバー側かクライアント側か、値はいくつかは確かめていません。接続し直した後のデータの内容は確かめていません（確かめる条件: 同じ 120 秒の切断を 3 回以上繰り返し、クライアントの SMB のイベントログと、書いたデータのハッシュを切断の前後で記録する）。

CA のない共有の 30 秒の切断も、2026-12-27 に各条件 2 回測りました。アダプターの無効化では、FSx for ONTAP の接続し直しの始まりは切断の +5.2 秒と +1.5 秒で、2 回とも SMB の再接続より前でした。FSx for Windows は、1 回が始まりなし、1 回が再接続の 6 秒後でした。Windows ファイアウォールで送信を遮断する条件（`fw`）は、サーバーとクライアントを分ける対比を作るつもりでしたが、SMB の切断が 0.5〜1.5 秒後に記録され、対比になりませんでした。始まりを決める側は、今回も特定できていません（確かめる条件: サーバーに届かない遮断を、クライアントの外側で作る。たとえばセキュリティグループで SMB だけを止め、SMB の切断が記録されないことを確かめてから比べる）。

#### 2026-12-29 の再測定（120 秒の繰り返しと、180 秒と 300 秒）

2026-12-29 の再測定（`ap-northeast-1`）は、既存の FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`（128 MBps、ONTAP 9.19.1P4D3）に作った SVM と、新しく作った FSx for Windows `MULTI_AZ_1`（SSD 1,024 GiB、128 MBps）で行いました。FSx for ONTAP は Single-AZ なので、上の Multi-AZ の値とは配置が違います。 セッションホスト 1 台（m6i.xlarge、Windows Server 2025）で、2 秒ごとの保存と読み取りを続け、アダプターを無効にしました。

| 切断 | 共有 | FSx for ONTAP | FSx for Windows |
|---|---|---|---|
| 120 秒 × 3 回 | CA あり | 3 回とも、切断の間に待った保存 1 件と読み取り 1 件が失敗した（約 122 秒待って「A device which does not exist was specified」）。FSLogix が接続し直し、その後は成功に戻った | 3 回とも、保存が 122.7〜125.2 秒待たされて成功。エラー 0 件 |
| 180 秒 | CA あり | 切断の約 125 秒後に最初の失敗。保存の失敗は 31 件 | 待った保存 1 件が、ネットワークの復帰の約 32 秒後に失敗した。失敗は 1 件 |
| 300 秒 | CA あり | 切断の約 124 秒後に最初の失敗。保存の失敗は 87 件 | 待った保存 1 件が、ネットワークの復帰の約 8 秒後に失敗した。失敗は 1 件 |
| 60 秒 | CA なし | 保存の失敗 32 件 | 保存の失敗 16 件 |
| 120 秒 | CA なし | 保存の失敗 60 件 | 保存の失敗 44 件 |

どの回も、終わったあとはコンテナーが接続された状態でした（`container_attached=True`）。読み取りの失敗の件数は、各回の保存の失敗と同じ数でした。

この表から言えるのは、次の 2 点です（FSx for ONTAP は Single-AZ 1、FSx for Windows は Multi-AZ の値です）。CA の共有でも、FSx for ONTAP では、約 2 分を超えて止まった書き込みは失敗し、切断が長いほど失敗が増えました。FSx for Windows では、120 秒までは書き込みが待って成功し、180 秒と 300 秒ではネットワークが戻った後に 1 件だけ失敗しました。約 2 分の値がどの設定で決まるかと、接続し直した後のデータの内容は確かめていません（理由: 技術的に難しい。サーバー側の時間切れの設定は、利用者の側から読めない。確かめる条件: サーバー側の SMB の時間切れにかかわる設定を読み、値を変えて同じ切断を流す）。

---

### ファイルサーバーの切り替え

両方のファイルシステムのスループットキャパシティを同時に変更し、Multi-AZ のファイルサーバーを切り替えさせました（AWS が両サービスのフェイルオーバーの試験の方法として文書化している操作です）。

| 観測 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| FSLogix のセッションの保存（CA の共有） | 最長 2.8 秒待たされ、エラー 0 件。コンテナーは切り離されなかった | 最長 2.7 秒待たされ、エラー 0 件。コンテナーは切り離されなかった |
| 1 秒ごとの I/O（CA あり） | 最長の停止 4.1 秒、エラー 0 件 | 最長の停止 5.1 秒、エラー 0 件 |
| 1 秒ごとの I/O（CA なし） | 最長の停止 6.1 秒、エラー 2 件 | 最長の停止 4.9 秒、エラー 1 件 |

上の表は、512 から 256 MBps への変更（2026-12-13、FSLogix のセッションあり）です。256 から 512 MBps への変更（2026-12-12、セッションなしの I/O の観測）でも、CA の共有はエラー 0 件、CA のない共有は切り替えのたびに開いたハンドルが失われました（FSx for ONTAP 4 件、FSx for Windows 2 件）。切り替えの後のログオンは、両サービスとも通常のプロファイルでした。ここでの切り替えは、スループットキャパシティの変更で起こした計画した切り替えで、障害の検知にかかる時間は含みません。

---

### セッションホストがクラッシュしたとき

セッションホストを停止エラーにし（`aws ec2 send-diagnostic-interrupt`）、別のホストで同じユーザーがログオンしました。CA の共有です。

| 観測 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| 停止の 8 秒後のログオン | VHDX が使用中で、60 秒の再試行の後にローカルのプロファイルになった | 2 分以内にデスクトップまで進まなかった |
| プロファイルを読み込めた時刻（2026-12-13） | 停止の 3 分 12 秒後 | 停止の 3 分 21 秒後 |
| VHDX を排他で開けるまで（2026-12-27、停止の要求から、各 3 回） | 188.6、191.4、191.5 秒 | 206.7、205.6、200.4 秒 |
| 停止の前に書いたデータ | 読めた | 読めた |

ロックが解放されるまで、2026-12-27 の測定で 188.6〜206.7 秒（約 3 分 10 秒〜3 分 27 秒）かかりました。管理用の EC2 から VHDX を 5 秒ごとに排他で開こうとして測り、各回、停止の前に共有違反（`busy`）を 13 回記録して、検出の対照を確認しています。FSx for ONTAP の時刻は 5 秒刻みの検出で、FSx for Windows の時刻は、約 180 秒かかった 1 回の開く操作の完了時刻です。解放の後のデータの読み戻しは見ていません（確かめる条件: 解放を検出した直後に、停止の前に書いたデータのハッシュを読み戻して比べる）。CA の共有の永続ハンドルを、ファイルサーバーが一定時間保持してから解放したと考えています。MS-SMB2 の Product Behavior の注記（[注記 248](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-smb2/a64e55aa-1152-48e4-8206-edd96444e7f7)、2026-12-30 に確認）は、永続ハンドルを持つオープンのリース解除の待ちを、Windows 8.1 / Windows Server 2012 R2 以降で 180 秒、永続でないオープンを 35 秒としています。FSx for Windows の約 180 秒かかった開く操作はこの値と合いますが、サーバー側の記録がないので、同じ待ちかは確かめていません。FSx for ONTAP の 188.6〜191.5 秒には、対応する記述を見つけられていません（NetApp の文書は、再接続を許す猶予を 60 秒としています: [SMB 3.0 の永続ハンドル](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/smb-30-supports-nondisruptive-operations-concept.html)）。

**運用では、クラッシュの直後に別のホストへログオンするとローカルのプロファイルになることを、手順に書いておきます。** 停止から約 3 分 30 秒（210 秒。CA の共有で測った 6 回すべてを超えた値）待ってから再ログオンする案内を入れるか、FSLogix の `PreventLoginWithFailure=1` で、ローカルのプロファイルの代わりにサインアウトの案内にします。

なお、`aws ec2 stop-instances --force` では Windows が正常に終了し、クラッシュの再現になりませんでした。

---

### AZ をまたぐ通信の 5 分間の拒否

AWS Fault Injection Service で、優先サーバーがあるサブネットへの AZ をまたぐ通信を 300 秒拒否しました（2026-12-27、各 1 回）。FSx for ONTAP の経路先と FSx for Windows の接続先は変わらず、フェイルオーバーの形跡はありませんでした。優先サーバーと同じ AZ のクライアントは、CA の有無を含む 4 つの共有でエラー 0 件でした。別の AZ のクライアントは、FSx for ONTAP で 301.6〜301.8 秒、FSx for Windows で 308.1〜313.9 秒止まり、共有ごとに書き込み 1 件が失敗しました（CA の共有を含む）。SMB のセッションは、拒否の終了の 1〜8 秒後に再確立しました。ONTAP のノードの状態は取れておらず、「HA が反応しなかった」とは言えません。クライアントから見える経路が変わらなかった、までが言えます。FIS には FSx for ONTAP や FSx for Windows を対象にするアクションがなく、測ったのは AZ そのものの障害ではありません。

---

### CA の共有の作り方とドキュメントの記載

| サービス | 作り方 | ドキュメント |
|---|---|---|
| FSx for ONTAP | ONTAP REST の共有の `continuously_available` プロパティ（`examples/vdi-fslogix/scripts/remote/setup/20-ontap-shares.ps1`） | ユーザーガイドに CA の共有の記載はありません。オンプレミスの ONTAP 9 向けの NetApp の KB は、CA の共有の用途を Hyper-V over SMB、SQL Server over SMB、Azure NetApp Files 上の FSLogix としています。FSx for ONTAP への適用は KB に書かれていません（[What are SMB Continuous Availability (CA) Shares](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares)） |
| FSx for Windows | `New-FSxSmbShare -ContinuouslyAvailable`（`30-windows-shares.ps1`） | ユーザーガイドが、`New-FSxSmbShare` の `-ContinuouslyAvailable $True` で CA の共有を作る手順と、Multi-AZ では可用性も高くなることを書いています（[Managing file shares](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-file-shares.html#create-ca-share)、2026-12-24 に確認） |

Microsoft は、Azure NetApp Files に FSLogix のコンテナーを置くときに CA を有効にするよう書いています（[Store FSLogix profile containers on Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp)）。

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1` と FSx for Windows `MULTI_AZ_1`（どちらも SSD 1,024 GiB、256 または 512 MBps）。SMB 3.1.1、暗号化あり、Multichannel 有効。セッションホスト 2 台（m6i.xlarge、Windows Server 2025、FSLogix 3.26.826.17182） |
| 構成（2026-12-29） | FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`（128 MBps、ONTAP 9.19.1P4D3）の SVM と、FSx for Windows `MULTI_AZ_1`（SSD 1,024 GiB、128 MBps）。SMB 3.1.1、暗号化あり。セッションホスト 1 台 |
| 検証日 | 2026-12-12〜13、2026-12-27、2026-12-29（UTC と日本時間が混在。再測定の時刻は UTC） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 同じファイルシステムに、CA の共有と CA のない共有を 1 つずつ作る | 比べる条件 |
| 2 | FSLogix の `VHDLocations` を片方に向け、ログオン中のセッションで書き込みと読み取りを繰り返す | 基準の I/O |
| 3 | セッションホストのネットワークアダプターを 30 秒無効にする | 切断の間のエラーの有無 |
| 4 | スループットキャパシティを変更して、ファイルサーバーを切り替えさせる | 切り替えの間のエラーの有無 |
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
