---
title: DFS-R のレプリケーショングループには、FSx for ONTAP の SVM も FSx for Windows の Multi-AZ も追加できなかった
lifecycle: [design, migrate]
domains: [client-access, data-protection]
evidence: verified
verified_on: 2026-12-29
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# DFS-R のレプリケーショングループに、FSx for ONTAP や FSx for Windows を追加できるか？

FSx for ONTAP の SVM と、FSx for Windows File Server の Multi-AZ と Single-AZ 2 は、追加の操作がエラーで止まりました。仕様では、FSx for Windows の Single-AZ 1 だけが DFS-R に対応します。Single-AZ 1 は、DFS の委任グループのユーザーでは追加できず、ドメインの Admin では追加できました。ただし、60 分待っても、複製されたファイルは届きませんでした（2026-12-29、1 回）。DFS-R が AD の設定を読み直す既定の間隔も 60 分で、強制の読み直しは失敗していたので、この結果は複製できないことの証拠にはなりません。

## このノートで学べること

- DFS レプリケーション（DFS-R）のグループに、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の SVM と、Amazon FSx for Windows File Server（以下 FSx for Windows）の Multi-AZ、Single-AZ 1、Single-AZ 2 を追加したときに返ったエラー
- DFS-R を使っている環境を移すときに、複製の役割をどこに置き直すか

## このノートが答えないこと

- 仕様では対応する FSx for Windows の Single-AZ 1 で、メンバーに追加した後に複製が届かなかった原因（理由: 技術的に難しい。ファイルサーバーの DFSR サービスの状態とイベントログを、利用者の側から読めなかった。60 分は、DFS-R が AD の設定を完全に読み直す既定の間隔と同じで、複製の可否の判定には足りない）
- SnapMirror や AWS DataSync で、DFS-R と同じ双方向の複製を作れるか。作れないことは仕組みの記述から分かり、試していません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**DFS-R でファイルサーバーどうしを複製している環境を、FSx for ONTAP や、FSx for Windows の Multi-AZ と Single-AZ 2 に移すときは、DFS-R の役割を持ち込めません（仕様）。** FSx for Windows の Single-AZ 1 は仕様では対応します。試験では、DFS の委任グループのユーザーでは追加できず、ドメインの Admin では追加できましたが、60 分待ってもファイルは複製されませんでした（2026-12-29、各 1 回）。この 60 分は DFS-R の設定の読み直しの既定の間隔と同じで、複製できないことの証拠にはなりません。複製の要件を、名前空間（DFS-N）と切り離して決め直してください。DFS の名前空間のフォルダーターゲットには、どちらのサービスの共有も使えました。

> **区分**: `verified` — 検証日 2026-12-12（FSx for Windows の Multi-AZ）、2026-12-13（FSx for ONTAP）、2026-12-27（FSx for Windows の Single-AZ 1 と Single-AZ 2）、2026-12-29（FSx for Windows の Single-AZ 1 の作り直し）、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3）と FSx for Windows の `MULTI_AZ_1`、AWS Managed Microsoft AD。各 1 回の実測です。環境とスクリプトは [`examples/vdi-fslogix/`](../../../../../examples/vdi-fslogix/README.md) にあります。

---

### 実測した操作と結果

DFS の委任グループに入れた試験用のユーザーで、Windows Server 2025 の名前空間サーバー（dfsn01）からレプリケーショングループを作り、メンバーを追加しました。手順は `examples/vdi-fslogix/scripts/remote/checks/a16-dfsr-attempt.ps1` です。

| 追加したメンバー | 結果 | DFSR サービス |
|---|---|---|
| dfsn01（Windows Server 2025） | 追加できた | あり |
| FSx for Windows（Multi-AZ） | 「Could not add the computer to the replication group ... The RPC server is unavailable」。続く接続と内容のパスの設定も失敗した | なし（`Get-Service DFSR` が「Cannot find any service」） |
| FSx for Windows（Single-AZ 2、2026-12-27） | 「The RPC server is unavailable」（Multi-AZ と同じ文面）。メンバーに追加できなかった | なし（`Get-Service DFSR` が「Cannot find any service」） |
| FSx for Windows（Single-AZ 1、2026-12-27） | COM クラスの取得が 80070005（アクセス拒否）で失敗。メンバーに追加できなかった | なし（同上） |
| FSx for Windows（Single-AZ 1、2026-12-29、DFS の委任グループのユーザー） | AD の計算機名でも `fs-…` の形の名前でも、リモートの COM クラスの取得で失敗した | なし（同上） |
| FSx for Windows（Single-AZ 1、2026-12-29、ドメインの Admin） | メンバーへの追加、接続、内容のパスの設定が成功した。dfsn01 をプライマリにして置いた印のファイルは、60 分待っても届かなかった。`Update-DfsrConfigurationFromAD` は失敗した（エラーの文面は、昇格した PowerShell と、宛先のローカルの Administrators のメンバーであることを確かめるよう求めるもので、dfsn01 とファイルサーバーのどちらで失敗したかは区別できない） | なし（同上） |
| FSx for ONTAP の SVM のコンピューターアカウント | 「The member is running a down level operating system」。続く接続と内容のパスの設定も失敗した | なし（同上） |

どの回も、作ったレプリケーショングループは最後に削除しました。2026-12-27 の 2 つは、32 GiB の SSD、8 MBps、同じ VPC と同じディレクトリで、DFS の委任グループのユーザーが `Target=custom` で試しました。Single-AZ 1 は、`fs-…` の形の名前で渡しました（実際の計算機名とは違う形）。2026-12-29 に作り直した Single-AZ 1 では、DFS の委任グループのユーザーは名前の形によらず失敗し、ドメインの Admin は名前の形によらず追加できました。名前の形ではなく、操作したユーザーの権限で結果が変わりました。2026-12-29 の試験では、dfsn01 に DFS レプリケーションの役割を入れてから、60 分待ちました。80070005 は、サーバーに届いたうえでの拒否で、権限不足でも起きます。Single-AZ 1 は、ユーザーガイドの機能の表が DFS-R に対応すると書いているので、この失敗を機能の不在の証拠にはしません。`Get-Service` が DFSR を見つけなかったことも、委任グループのユーザーの権限で見える範囲の結果で、サービスがないことの証拠にはしていません。

---

### ドキュメントの記載

| サービス | 記載 |
|---|---|
| FSx for Windows | Multi-AZ と Single-AZ 2 では DFS-R を構成できないと明記しています（[You can't configure DFS-R on a Multi-AZ or Single-AZ 2 file system](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/dfs-r.html)）。デプロイタイプ別の[機能の表](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/high-availability-multiAZ.html#deployment-type-features-summary)は、Single-AZ 1 を DFS-R に対応としています（2026-12-29 に確認）。Multi-AZ と Single-AZ 2 のエラーは、この記載と一致しました。Single-AZ 1 は、DFS の委任グループのユーザーでは追加できず、ドメインの Admin では追加できました。複製は 60 分では確認できず、DFS-R が設定を完全に読み直す既定の間隔も 60 分なので（[Update-DfsrConfigurationFromAD](https://learn.microsoft.com/en-us/powershell/module/dfsr/update-dfsrconfigurationfromad)、2026-12-30 に確認）、この記載と食い違うとは言えません（1 回） |
| FSx for ONTAP | ユーザーガイドに DFS-R の記載はありません（2026-12-12 に全文を検索）。AWS Prescriptive Guidance の「[Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html)」は、DFS-R に対応するのは FSx for Windows の Single-AZ 1 だけと書いています。同じページは、FSx for ONTAP が Multi-AZ と Single-AZ の両方で DFS 名前空間に対応するとも書いています（2026-12-29 に確認）。FSx for ONTAP のユーザーガイドにこの扱いを載せる依頼を、2026-12-29 に AWS へ出しました。NetApp の SMB の文書は、旧世代の複製サービス（FRS）を非対応と書いています（[SMB server support](https://docs.netapp.com/us-en/ontap/pdfs/sidebar/SMB_server_support.pdf)） |

---

### 複製の置き直し

DFS-R は、複数のサーバーが同じフォルダーに書き込み、変更を双方向に複製する仕組みです（[DFS Replication の概要](https://learn.microsoft.com/en-us/windows-server/storage/dfs-replication/dfsr-overview)）。移した後に同じ形は作れないので、複製で満たしていた要件ごとに置き直します。

| DFS-R で満たしていた要件 | 置き直しの選択肢 | その選択肢のトレードオフ |
|---|---|---|
| 拠点やリージョンをまたいだ待機系 | FSx for ONTAP は SnapMirror、FSx for Windows は AWS DataSync のスケジュール実行 | どちらも一方向です。複製先は書き込みに使わず、切り替えの手順を別に用意します |
| 1 つのファイルシステムの中の可用性 | 両サービスの Multi-AZ | 同じデータを 1 つの書き込み先で持つので、DFS-R の複数書き込みの形はなくなります |
| 利用者から見たパスを変えない | DFS の名前空間のフォルダーターゲットを、移行先の共有に向ける | 名前空間サーバー（Windows Server）は残ります。参照のキャッシュの期限まで、旧ターゲットに接続が残ります |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（256 MBps、SSD 1,024 GiB、AD に参加した SVM）、FSx for Windows `MULTI_AZ_1`（256 MBps、SSD 1,024 GiB）、AWS Managed Microsoft AD（Standard）、Windows Server 2025 の名前空間サーバー 2 台 |
| 構成（2026-12-29） | FSx for Windows `SINGLE_AZ_1` と `SINGLE_AZ_2`（どちらも SSD 32 GiB、8 MBps）、新しく作った AWS Managed Microsoft AD、Windows Server 2025 の名前空間サーバー 1 台 |
| 検証日 | 2026-12-12、2026-12-13、2026-12-27、2026-12-29（日本時間） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | DFS の委任グループのユーザーで、名前空間サーバーにレプリケーショングループを作る | グループ自体を作れること |
| 2 | 移行先のファイルサーバー（SVM のコンピューターアカウント、または FSx for Windows）をメンバーに追加する | 追加できるか、どのエラーで止まるか |
| 3 | 移行先で `Get-Service DFSR` を実行する（FSx for Windows はリモート管理では実行できないので、エラーで判定する） | DFSR サービスの有無 |
| 4 | 作ったグループを削除する | 後始末 |

```powershell
New-DfsReplicationGroup -GroupName "check-rg"
Add-DfsrMember -GroupName "check-rg" -ComputerName "<SVM のコンピューター名>"
Remove-DfsReplicationGroup -GroupName "check-rg" -RemoveReplicatedFolders -Force
```

### 期待結果

- 手順 2: FSx for ONTAP の SVM は「The member is running a down level operating system」、FSx for Windows の Multi-AZ と Single-AZ 2 は「The RPC server is unavailable」。Single-AZ 1 は、仕様では追加できる（この試験では、DFS の委任グループのユーザーは 80070005 などで止まり、ドメインの Admin は追加できた）

## Read next

- [DFS の名前空間から FSx for ONTAP の共有への直接パスへ移す手順](leaving-dfs-for-direct-share-paths.md)
