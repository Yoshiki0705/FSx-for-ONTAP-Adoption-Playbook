---
title: DFS-R のレプリケーショングループには、FSx for ONTAP の SVM も FSx for Windows の Multi-AZ も追加できなかった
lifecycle: [design, migrate]
domains: [client-access, data-protection]
evidence: verified
verified_on: 2026-12-27
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# DFS-R のレプリケーショングループに、FSx for ONTAP や FSx for Windows を追加できるか？

できませんでした。FSx for ONTAP の SVM も FSx for Windows File Server の Multi-AZ、Single-AZ 1、Single-AZ 2 も、追加の操作がエラーで止まり、どれにも DFSR サービスはありませんでした。

## このノートで学べること

- DFS レプリケーション（DFS-R）のグループに、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の SVM と、Amazon FSx for Windows File Server（以下 FSx for Windows）の Multi-AZ、Single-AZ 1、Single-AZ 2 を追加したときに返ったエラー
- DFS-R を使っている環境を移すときに、複製の役割をどこに置き直すか

## このノートが答えないこと

- FSx for Windows の Single-AZ 1 の追加失敗（アクセス拒否）が、権限によるか、機能の不在によるか（理由: 予算。環境は削除済みで、作り直しに費用がかかる）
- SnapMirror や AWS DataSync で、DFS-R と同じ双方向の複製を作れるか。作れないことは仕組みの記述から分かり、試していません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**DFS-R でファイルサーバーどうしを複製している環境を FSx for ONTAP や FSx for Windows に移すときは、DFS-R の役割をそのまま持ち込めません。** 複製の要件を、名前空間（DFS-N）と切り離して決め直してください。DFS の名前空間のフォルダーターゲットには、どちらのサービスの共有も使えました。

> **区分**: `verified` — 検証日 2026-12-12（FSx for Windows の Multi-AZ）、2026-12-13（FSx for ONTAP）、2026-12-27（FSx for Windows の Single-AZ 1 と Single-AZ 2）、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（ONTAP 9.19.1P4D3）と FSx for Windows の `MULTI_AZ_1`、AWS Managed Microsoft AD。各 1 回の実測です。環境とスクリプトは [`examples/vdi-fslogix/`](../../../../../examples/vdi-fslogix/README.md) にあります。

---

### 実測した操作と結果

DFS の委任グループに入れた試験用のユーザーで、Windows Server 2025 の名前空間サーバー（dfsn01）からレプリケーショングループを作り、メンバーを追加しました。手順は `examples/vdi-fslogix/scripts/remote/checks/a16-dfsr-attempt.ps1` です。

| 追加したメンバー | 結果 | DFSR サービス |
|---|---|---|
| dfsn01（Windows Server 2025） | 追加できた | あり |
| FSx for Windows（Multi-AZ） | 「Could not add the computer to the replication group ... The RPC server is unavailable」。続く接続と内容のパスの設定も失敗した | なし（`Get-Service DFSR` が「Cannot find any service」） |
| FSx for Windows（Single-AZ 2、2026-12-27） | 「The RPC server is unavailable」（Multi-AZ と同じ文面）。メンバーに追加できなかった | なし（`Get-Service DFSR` が「Cannot find any service」） |
| FSx for Windows（Single-AZ 1、2026-12-27） | COM クラスの取得が 80070005（アクセス拒否）で失敗。メンバーに追加できなかった | なし（同上） |
| FSx for ONTAP の SVM のコンピューターアカウント | 「The member is running a down level operating system」。続く接続と内容のパスの設定も失敗した | なし（同上） |

どの回も、作ったレプリケーショングループは最後に削除しました。2026-12-27 の 2 つは、32 GiB の SSD、8 MBps、同じ VPC と同じディレクトリで、DFS の委任グループのユーザーが `Target=custom` で試しました。Single-AZ 1 は、`fs-…` の形の名前で渡しました（実際の計算機名とは違う形）。名前の形が結果を変えたかは分かりません（確かめる条件: Single-AZ 1 を作り直し、AD の計算機名で同じ追加を試す）。80070005 は、サーバーに届いたうえでの拒否で、権限不足でも起きます。DFSR のサービスがないことのほうが、追加できない理由として強い証拠です。ただし、`Get-Service` の文面が権限の違いで変わるかは確かめていません。

---

### ドキュメントの記載

| サービス | 記載 |
|---|---|
| FSx for Windows | Multi-AZ と Single-AZ 2 では DFS-R を構成できないと明記しています（[You can't configure DFS-R on a Multi-AZ or Single-AZ 2 file system](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/dfs-r.html)）。Multi-AZ と Single-AZ 2 のエラーは、この記載と一致しました。Single-AZ 1 は、ユーザーガイドの全文（2026-12-27）に記述がなく、追加できなかったことが記載にない結果です（1 回） |
| FSx for ONTAP | ユーザーガイドに DFS-R の記載はありません（2026-12-12 に全文を検索）。NetApp の SMB の文書は、旧世代の複製サービス（FRS）を非対応と書いています（[SMB server support](https://docs.netapp.com/us-en/ontap/pdfs/sidebar/SMB_server_support.pdf)）。DFS-R については記載がありません |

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
| 検証日 | 2026-12-12、2026-12-13、2026-12-27（日本時間） |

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

- 手順 2: FSx for ONTAP の SVM は「The member is running a down level operating system」、FSx for Windows の Multi-AZ と Single-AZ 2 は「The RPC server is unavailable」、Single-AZ 1 は 80070005 で止まる

## Read next

- [DFS の名前空間から FSx for ONTAP の共有への直接パスへ移す手順](leaving-dfs-for-direct-share-paths.md)
