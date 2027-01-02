---
title: AWS の VDI で FSx for ONTAP を使うシナリオの地図 — 各社の文書が FSLogix の保存先として書いていることと、VDI の課題に対応する ONTAP の機能
lifecycle: [assess, design]
domains: [client-access, data-protection, security-governance, cost]
evidence: documented
source: vendor documentation
lang: ja
---
# AWS の VDI で FSx for ONTAP を使うシナリオの地図

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

---

## 結論

- Microsoft、Google Cloud、NetApp の文書は、ONTAP 系のサービス（Azure NetApp Files、Google Cloud NetApp Volumes）を FSLogix のプロファイルの保存先として記載しています。AWS の FSLogix の記載は、Amazon FSx for Windows File Server（以下 FSx for Windows）を使う構成だけです。
- FSLogix のプロファイルを Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）に置く構成は、AWS の文書にも NetApp の文書にもありません。このリポジトリの検証が、その構成の障害時の挙動と I/O を測っています。
- ONTAP の機能が対応する VDI の課題は 6 つです。サインイン時の I/O、切り替え中の可用性、使われないプロファイルの保管料、ランサムウェアと AI エージェントによる変更からの戻し方、別リージョンへの複製、オンプレミスからの移行です。加えて、同じ共有のファイルを S3 Access Points で AI と分析に使えます。
- FSLogix に CA（継続的可用性）の共有を使うことは、Azure NetApp Files と Google Cloud NetApp Volumes では文書に書かれています。ONTAP と FSx for ONTAP では書かれていないので、採用の前に各社の文書で確かめます。
- AI エージェントが正規の資格情報で大量に書き換えた場合、ARP（自律型ランサムウェア対策）が止める保証はありません。戻す手段は、変更の前の時点のスナップショットと、管理者の資格情報でも消せない復元点です。

> **区分**: `documented`。各社の文書（2026-12-30 に読んだもの）と、このリポジトリの検証記録へのリンクの索引です。この地図に行があることは、その組み合わせを FSx for ONTAP で確かめたことを意味しません。確かめたかどうかは、各行の「根拠」の列とリンク先の区分を読んでください。

---

## このページの範囲

**対象の読者**: AWS で VDI（Amazon WorkSpaces、Amazon WorkSpaces Applications、EC2 上の RDS、Citrix、Omnissa Horizon）を設計していて、プロファイルとファイル共有の置き場所を決める人。オンプレミスや Azure で ONTAP と VDI を組み合わせてきて、同じ考え方を AWS で使えるかを知りたい人。

**分かること**: 各社の文書が FSLogix の保存先として何を書いているか、VDI のどの課題に ONTAP のどの機能が対応するか、AWS での根拠がどこにあるか、選ぶときに比べる制約。

**書かないこと**（理由）:

- VDI のサービス（Amazon WorkSpaces、Azure Virtual Desktop など）どうしの比較（範囲外。このページはストレージの置き場所を扱う）
- 公開事例の組織名（このリポジトリの規約。業種と規模と用途だけを書く）
- PR 記事や販売店の記事にある主張（一次資料ではない）
- 新しい測定（このページは索引。測定はリンク先の検証記録にある）

---

## 各社の文書が FSLogix の保存先として書いていること

FSLogix 自体の文書は、SMB をサポートする共有ならどれにでも置けると書いています。そのうえで、保存先の設計の指針は出していないとも書いています（[FSLogix のコンテナーの保存先](https://learn.microsoft.com/en-us/fslogix/concepts-container-storage-options)、[FSLogix の前提条件](https://learn.microsoft.com/en-us/fslogix/overview-prerequisites)）。保存先の選び方は、各クラウドとストレージの文書に分かれています。

| 文書を出している側 | 保存先として記載しているもの | 推奨や条件の記載 | CA の共有についての記載 | 出典 |
|---|---|---|---|---|
| Microsoft（Azure Virtual Desktop） | Azure Files、Azure NetApp Files、Storage Spaces Direct | ほとんどの利用者には Azure Files を推奨。Azure NetApp Files の用途は「汎用から大企業の規模まで」 | 記載なし | [Storage FSLogix profile container](https://learn.microsoft.com/en-us/azure/virtual-desktop/store-fslogix-profile) |
| Microsoft（FSLogix） | SMB の共有。Cloud Cache なら Azure のページ blob も | 表の Azure NetApp Files の用途は「最高の性能、またはオンプレミスの NetApp からの移行」。標準のコンテナーでは、FSLogix 自身は冗長性を持たず、保存先に頼る | 記載なし | [コンテナーの保存先](https://learn.microsoft.com/en-us/fslogix/concepts-container-storage-options)、[コンテナーの高可用性](https://learn.microsoft.com/en-us/fslogix/concepts-container-high-availability) |
| Microsoft（Azure NetApp Files の手順） | Azure NetApp Files の SMB ボリューム | 1 つの通常のボリュームで同時に使うプロファイルは 3,000 までにする。Kerberos が必要 | CA を有効にすることを推奨 | [Configure profile containers with Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp) |
| Google Cloud | Google Cloud NetApp Volumes の SMB の共有 | 仮想デスクトップのプロファイルの共有に使える | CA の共有は FSLogix のプロファイルと SQL Server だけが対象 | [Use cases](https://docs.cloud.google.com/netapp/volumes/docs/discover/use-cases)、[Application resilience](https://docs.cloud.google.com/netapp/volumes/docs/plan-and-prepare/application-resilience) |
| NetApp（ONTAP） | Omnissa Horizon の構成で、プロファイルの共有に FlexGroup、分散したキャッシュに FlexCache と DFS | 重複排除、圧縮、シンプロビジョニング、SnapMirror の同期を挙げる | KB は、ONTAP の CA の共有の対象を Hyper-V、SQL Server、Azure NetApp Files 上の FSLogix に限っている | [Omnissa Horizon with NetApp](https://docs.netapp.com/us-en/netapp-solutions-virtualization/euc/omnissa-netapp-architecture.html)、[NetApp KB: SMB CA shares](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares) |
| AWS（ブログと Prescriptive Guidance） | FSx for Windows | AppStream 2.0（現在の WorkSpaces Applications）と、WorkSpaces の複数リージョンの Cloud Cache の構成。大規模な VDI の移行では、SMB の共有に FSx for Windows を使える | 記載なし | [AppStream 2.0 と FSLogix](https://aws.amazon.com/blogs/desktop-and-application-streaming/use-amazon-fsx-and-fslogix-to-optimize-application-settings-persistence-on-amazon-appstream-2-0/)、[WorkSpaces の複数リージョン](https://aws.amazon.com/blogs/desktop-and-application-streaming/optimize-user-experience-in-amazon-workspaces-across-aws-regions/)、[VDI の移行のストレージ](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-vdi/storage-considerations.html) |
| AWS（FSx for ONTAP のユーザーガイド） | WorkSpaces の移動ユーザープロファイルとホームフォルダー | FSLogix は記載なし | 共有の CA の設定は記載なし | [Using Amazon WorkSpaces with FSx for ONTAP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-workspaces.html) |

この表から分かることは 3 つです。

1. ONTAP の機能を FSLogix のプロファイルの保存先に使う構成は、Azure と Google Cloud では、各社の文書に手順と条件があります。
2. AWS では、FSx for ONTAP と FSLogix の組み合わせに文書がありません。設計の材料は、このリポジトリの検証（[FSLogix の検証の要約](../../../examples/vdi-fslogix/docs/final-report.md)、[CA の共有のノート](../domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md)）と、上の表の他社の文書の条件です。
3. CA の扱いは、サービスごとに文書が違います。Azure NetApp Files と Google Cloud NetApp Volumes の記載は、FSx for ONTAP の根拠になりません。

---

## VDI の課題と ONTAP の機能の対応

左の列の課題は、VDI でプロファイルと共有を置くストレージに起きるものです。「他の環境での文書」の列は、オンプレミスと他のクラウドで、その機能を VDI に使うことを書いた文書です。「FSx for ONTAP での根拠」の列が、AWS で同じことを言える範囲です。

| VDI の課題 | 対応する ONTAP の機能 | 他の環境での文書 | FSx for ONTAP での根拠 |
|---|---|---|---|
| 始業時のサインインに I/O が集中する。FSLogix の文書の例では、1 人あたり定常 10 IOPS、サインインとサインアウトで 50 IOPS | SSD 層とキャッシュ、スループットキャパシティの変更 | Azure NetApp Files は、500 人のログオン試験と、性能の階層の選び方を載せている（[Azure NetApp Files と AVD](https://learn.microsoft.com/en-us/azure/azure-netapp-files/solutions-windows-virtual-desktop)） | 測定済み。I/O のパターン別の値とログオン時間（[性能の結果](../../../examples/vdi-fslogix/docs/performance-results.md)、[検証の要約](../../../examples/vdi-fslogix/docs/final-report.md)）。多数の同時ログオンは測っていない。S3-Burst-on-ONTAP-Files に SMB のクライアント数を変えた試験がある（[性能実測の所在マップ](performance-evidence-map.md)）が、FSLogix のサインインの I/O ではない（[測っていないこと](#測っていないこと)） |
| ファイルサーバーの切り替えや短い切断の間に、プロファイルの保存が失敗する | Multi-AZ の切り替えと CA の共有 | Azure NetApp Files と Google Cloud NetApp Volumes は、FSLogix に CA を記載 | 測定済み。CA の共有では 30 秒の切断と計画した切り替えでエラーなし、120 秒の切断では書き込みが失敗（[CA の共有のノート](../domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md)） |
| セッションホストのクラッシュ後、別のホストでプロファイルを開けない | CA の共有のロックの保持 | 記載を見つけていない | 測定済み。ロックの解放まで 188.6〜206.7 秒（6 回）、FSLogix の再試行の設定値（[検証の要約](../../../examples/vdi-fslogix/docs/final-report.md)） |
| 退職者や長期不在のプロファイルが SSD の保管料を増やす | ボリュームごとの階層化ポリシーと容量プール | FSLogix の文書は、Azure NetApp Files の用途に「オンプレミスの NetApp からの移行」を挙げる | 単価からの導出値と、容量プールの読み取りの測定（[保管料の比較](comparison/file-storage-tiering-and-cost.md)、[ボリュームごとの階層化](../domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md)） |
| 似た内容のプロファイルとイメージで容量が増える | 重複排除と圧縮 | NetApp の Horizon の構成が挙げる | 機能は文書にある（[Storage efficiency](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-efficiency.html)）。VDI のデータでの削減率は測っていない（[測っていないこと](#測っていないこと)） |
| プロファイルが壊れたとき、1 人分だけ戻したい | スナップショット | Azure NetApp Files は、`~snapshot` からの 1 人分のコピーとボリューム全体の戻しを書いている | 測定済み。スナップショットから 1 人分を戻した（各 1 回、[検証の要約](../../../examples/vdi-fslogix/docs/final-report.md)） |
| ホームフォルダーと部門の共有を、プロファイルと別に管理したい。Linux からも読みたい | 1 つの SVM に複数のボリューム、SMB と NFS の両方 | NetApp の Horizon の構成は、プロファイルの共有に FlexGroup を挙げる | 文書にある（[1 つの NTFS ボリュームの複数プロトコルでの利用](../domains/multiprotocol-identity/notes/cross-protocol-access-to-one-ntfs-volume.md)） |
| 分析や AI の読み取りが、同じファイルシステムのサインイン中の利用者の I/O を下げる | クローンに付ける QoS の最大スループット。SVM を分けても性能は分離されない | 記載を見つけていない | 測定済み（FSLogix ではない負荷）。上限なしの読みで本番の IOPS が下がり、32 MBps の上限で基準値の 77〜87% に戻った（[分析用のクローンのノート](../domains/performance/notes/clone-analytics-isolation-and-qos.md)）。サインインの集中との同時実行は測っていない（[測っていないこと](#測っていないこと)） |

---

## シナリオの一覧

各シナリオの根拠の区分と、最初に読む文書です。区分の意味は [エビデンスの方針](../evidence-policy.md) にあります。

| シナリオ | 内容 | 根拠 | 最初に読む文書 |
|---|---|---|---|
| (a) FSLogix のプロファイル | FSx for ONTAP と FSx for Windows で、障害時の保存、クラッシュ後の再ログオン、I/O、ログオン時間を比べる | 測定（各 1〜3 回。配置とスループットキャパシティは測定ごとに違う） | [検証の要約](../../../examples/vdi-fslogix/docs/final-report.md)、[VDI 製品から見た使いどころ](../../../examples/vdi-fslogix/docs/adoption-scenarios.md) |
| (b) ホームフォルダーと部門の共有 | プロファイルと同じ SVM の別のボリュームに置く。DFS 名前空間を使い続けるか、SVM の別名のパスへ移すかを決める | 測定と文書 | [DFS をやめて直接のパスへ移す手順](../domains/client-access/notes/leaving-dfs-for-direct-share-paths.md)、[DFS-R に FSx for ONTAP と FSx for Windows を加えられないこと](../domains/client-access/notes/dfs-replication-cannot-include-fsx-file-systems.md) |
| (c) 使われないプロファイルの階層化 | プロファイルは `None`、ホームフォルダーは `Auto`、退職者のプロファイルは `All` のボリュームに分ける | 導出値と測定。3 つを組み合わせた構成は測っていない（[測っていないこと](#測っていないこと)） | [保管料の比較](comparison/file-storage-tiering-and-cost.md)、[置くもの別の階層化とデータ保護](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#41-置くもの別の階層化とデータ保護の組み合わせ) |
| (d) ランサムウェアと AI エージェントによる変更への備え | 次の節の表 | 文書（ARP の通知と既定値は測定） | 下の「ランサムウェアと AI エージェントによる脅威への備え」 |
| (e) 別リージョンへの複製 | SnapMirror でプロファイルと共有を別リージョンへ複製する。FSLogix の Cloud Cache で複数の保存先へ書く方法との使い分け | 文書。Cloud Cache は測っていない（[測っていないこと](#測っていないこと)） | [データ保護の方式の比較](comparison/data-protection-methods.md)、[バックアップの別リージョンと別アカウントへのコピー](../domains/data-protection/notes/backup-copies-across-regions-and-accounts.md) |
| (f) オンプレミスの ONTAP からの移行 | SnapMirror で移す。ONTAP 以外のファイルサーバーからは DataSync か robocopy で、NTFS の ACL を保つ | 文書と測定 | [移行の方式の選び方](decision-trees/migration-method.md)、[DataSync と robocopy で NTFS のメタデータを保つ](../playbooks/03-migrate/notes/datasync-and-robocopy-keep-ntfs-metadata-into-fsx-for-ontap.md) |
| (g) 仮想マシンを並べる型の VDI のデータストア | Amazon EVS は、FSx for ONTAP を NFS、iSCSI、NVMe/TCP のデータストアとしてサポートしている | 文書（[Amazon EVS のユーザーガイド](https://docs.aws.amazon.com/evs/latest/userguide/fsx-ontap.html)）。VDI での構成は測っていない（[測っていないこと](#測っていないこと)） | [最近の更新の Amazon EVS の節](recent-updates.md) |
| (h) 共有のファイルの AI と分析での利用 | S3 Access Points で、ファイルをコピーせずに Amazon Athena や Amazon Bedrock Knowledge Bases から読む | 文書と、読み取り時間の測定 | [同じ共有のファイルの AI と分析での利用](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#42-同じ共有のファイルの-ai-と分析での利用) |

---

## ランサムウェアと AI エージェントによる脅威への備え

VDI のファイル共有には、利用者のほかに、社内で動かす AI エージェント（ファイルを要約、整理、書き換えるもの）と、侵害した資格情報を AI エージェントで使う外部の攻撃者がアクセスしえます。どちらも、通る経路は人と同じ 4 つ（SMB、S3 Access Points、ONTAP の管理面、AWS の API）です。そこで、脅威を経路ごとに分けて、止める手段と戻す手段を並べます。この表は文書から組み立てた設計の整理で、AI エージェントによる変更をこの検証で再現したものではありません（[測っていないこと](#測っていないこと)）。

| 脅威と経路 | 止める、または見つける手段 | 戻す手段 | FSx for ONTAP での文書と制約 |
|---|---|---|---|
| 侵害されたクライアントからのランサムウェアによる暗号化（SMB） | ARP（エントロピーの変化、新しい拡張子、ファイルの IOPS の急増を検知し、スナップショットを作る）。FPolicy の拡張子の拒否 | ARP が作ったスナップショット、ロックしたスナップショット | ARP は文書にある（[ARP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/ARP.html)）。第 1 世代で新しく作ったボリュームでは ARP/AI が無効だった（[測定のノート](../domains/data-protection/notes/new-volumes-start-with-arp-disabled-on-first-generation.md)）。FPolicy は AWS のブログにだけある（[ランサムウェアからの保護のブログ](https://aws.amazon.com/blogs/storage/protecting-data-against-ransomware-with-amazon-fsx-for-netapp-ontap/)） |
| 社内の AI エージェントが、正規の資格情報で多数のファイルを書き換える、消す（SMB） | エージェント専用のユーザーを作り、書き込める範囲を NTFS の ACL で限る。書き込む先を、元のデータとは別のボリュームか FlexClone にする（クローンは別の SVM に置いても性能は分離されないので、読み書きの量には QoS の上限を付ける。[クローンのノート](../domains/performance/notes/clone-analytics-isolation-and-qos.md)）。ファイルアクセスの監査で、どのユーザーが何を変えたかを記録する | 変更の前の時点のスナップショット。取得間隔が戻せる時点の細かさになる | 監査は文書にある（[File access auditing](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/file-access-auditing.html)）。ARP の検知はファイルの中身と操作の型によるので、正規の編集に見える大量の書き換えを止める保証はない（AWS の ARP のページは、資格情報を持つ管理者による操作を ARP が防がないと書いている） |
| AI エージェントが S3 Access Points から読み書きする | アクセスポイントのポリシーで操作を限る（読むだけなら書き込みの操作を許可しない）。見せる範囲ごとにアクセスポイントとファイルシステムのユーザーを分ける | スナップショット | 認可は IAM とアクセスポイントのポリシーの後、1 つのファイルシステムのユーザーで評価される（[S3 Access Points の認可の 2 層](../domains/security-governance/notes/access-point-authorization-layers.md)、[エージェントからの経路](../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)）。取り込んだ索引やベクトルストアの写しには、元のロックが及ばない |
| 管理者の資格情報（`fsxadmin`、`vsadmin`）を持つエージェントや攻撃者が、スナップショットやボリュームを消す（管理面） | エージェントに管理者の資格情報を渡さない。不可逆な操作は人の承認を挟む | ロックしたスナップショット、SnapLock Compliance のボリューム。どちらも期限まで管理者でも消せない | MAV（複数の管理者による承認）は、FSx for ONTAP のユーザーガイドに記載がない（[管理面の保護のノート](../domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md)）。ロックと SnapLock Compliance は期限まで戻せず、その間の保管料がかかる（[SnapLock の不可逆な選択](../domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md)） |
| AWS の資格情報を持つエージェントや攻撃者が、ファイルシステムやバックアップを消す（AWS の API） | IAM で Amazon FSx の削除の操作を限る。AWS CloudTrail で API の呼び出しを記録する | 別のアカウントと共有した論理エアギャップボールトのバックアップ | 論理エアギャップボールトは FSx for ONTAP に対応している（[ボリュームのバックアップ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html)、[論理エアギャップボールトという隔離の選択肢](../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)）。侵害された AWS アカウントの権限で、ロックしたスナップショットのあるボリュームを消せるかは確かめていない（[測っていないこと](#測っていないこと)） |

不可逆な操作の承認は、エージェント自身の操作にも要ります。このリポジトリでは、検証を進めていた AI エージェントが SnapLock の監査ログボリュームを作り、ファイルシステム全体が 6 か月削除できなくなりました（[AGENTS.md の不可逆な機能の節](../../../AGENTS.md#immutability-worm-features-never-enable-one-on-your-own-judgement)、[不可逆な操作の承認のノート](../domains/security-governance/notes/irreversible-operations-need-separate-approval.md)）。エージェントに許す操作の一覧から、ロック、保持期間、削除を外し、人の承認の後に人が実行する形にします。

戻せるのは、変更が始まる前に取ったスナップショットの時点です。変更が取得より前に始まっていた場合や、保持期間より後に気づいた場合は、戻す時点が残りません。プロファイル、ホームフォルダー、保存期間のある文書ごとの保護の配置は、[置くもの別の階層化とデータ保護](../../../examples/vdi-fslogix/docs/adoption-scenarios.md#41-置くもの別の階層化とデータ保護の組み合わせ) の表にあります。NIST CSF 2.0 の機能ごとの持ち場は [サイバーレジリエンス機能マップ](cyber-resilience-capability-map.md) にあります。

---

## オンプレミスと他のクラウドの公開されている構成と事例

一次資料に書かれている構成と事例です。数値は、各資料の環境での値です。

| 環境 | 内容 | 資料の種類 | 出典 |
|---|---|---|---|
| Azure | 500 人のログオン試験で、1 台の仮想マシン（D16as_v4）に約 62 人がログオンした結果から、1 つの環境で 60,000 人を支えられると見積もっている | ベンダーの試験と、それを広げた見積もり | [Azure NetApp Files と AVD](https://learn.microsoft.com/en-us/azure/azure-netapp-files/solutions-windows-virtual-desktop) |
| Azure | FSLogix のプロファイルを Azure NetApp Files に置く手順。CA の有効化、1 ボリュームあたり 3,000 プロファイル、Kerberos | 手順書 | [Configure profile containers with Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp) |
| Google Cloud | NetApp Volumes の CA の共有を FSLogix のプロファイルに使える。保守のときの I/O の一時停止は、サービスの種類ごとに数秒から 120 秒 | 仕様 | [Application resilience](https://docs.cloud.google.com/netapp/volumes/docs/plan-and-prepare/application-resilience) |
| オンプレミス | Omnissa Horizon の構成で、データストアの重複排除と圧縮、プロファイルの共有の FlexGroup、FlexCache と DFS による分散したキャッシュ | 構成の設計書 | [Omnissa Horizon with NetApp](https://docs.netapp.com/us-en/netapp-solutions-virtualization/euc/omnissa-netapp-architecture.html) |
| AWS | 物流業の約 3,500 人の VDI を移した事例。ホームフォルダーは FSx for ONTAP（容量プールを使用、2 つのリージョンを SnapMirror で 15 分ごとに複製）、Outlook のキャッシュは FSx for Windows | AWS のブログが公開した利用者の事例。FSLogix のプロファイル自体の置き場所は書かれていない | AWS Storage Blog の公開事例（組織名を出さない規約のため、リンクを省く） |

Azure の事例と試験は、Azure NetApp Files での値です。FSx for ONTAP は ONTAP を使いますが、性能の決まり方（Azure NetApp Files は性能の階層と容量の積、FSx for ONTAP はスループットキャパシティと SSD の IOPS）と、CA の扱いの文書が違います。Azure の値を FSx for ONTAP の見積もりにそのまま使えません。

---

## 選び方

AWS で FSLogix のプロファイルとファイル共有を置く選択肢は、FSx for Windows と FSx for ONTAP です。それぞれに、文書と測定から分かる向き不向きがあります。

| 観点 | FSx for Windows が合う場合 | FSx for ONTAP が合う場合 |
|---|---|---|
| 文書の裏付け | AWS の FSLogix の文書がある構成で進めたい | FSLogix の文書がないことを、自分の環境での検証で補える |
| 障害時の挙動 | 120 秒の切断でも、CA の共有の書き込みが成功した（4 回） | 計画した切り替えの書き込みの停止が、CA の共有の 2 通りで短かった（各 1 回） |
| 保管料 | データの大半が読まれ続ける。全部を SSD に置く 10 TiB の月額は、FSx for Windows が約 $3,489（使用率 100%）から約 $4,195（80% の余裕）、FSx for ONTAP が約 $4,149（導出値） | 使われないデータが多い。10 TiB の 80% を容量プールに移すと約 $1,467（導出値） |
| 保護 | シャドウコピーと AWS Backup（Vault Lock）で足りる | ロックしたスナップショット、SnapLock、ARP を組み合わせる |
| 同じデータの他の使い方 | SMB だけで使う | NFS からも読む、S3 Access Points で AI と分析に使う |
| DFS | DFS-R を使い続ける（Single-AZ 1 だけが対応） | DFS-R をやめて SnapMirror か、別名のパスへ移す |

FSx for ONTAP を選ぶときの制約は次のとおりです。

- FSLogix のプロファイルを置く構成と、CA の共有を FSLogix に使うことに、AWS と NetApp の文書がありません（上の表）。
- CA の共有でも、120 秒の切断では書き込みが失敗しました（4 回）。
- 容量プールの読み取りは、深さ 1 で 73 IOPS でした（[保管料の比較](comparison/file-storage-tiering-and-cost.md)）。プロファイルは `None` のボリュームに置きます。
- スナップショットのロックと SnapLock Compliance は、期限まで戻せません。
- MAV は AWS のユーザーガイドに記載がなく、観測は 1 環境に限られます（[MAV の観測の範囲](ontap-commands-and-apis.md#mav-の観測の範囲)）。

FSx for Windows を選ぶときの制約は次のとおりです。

- 階層化の機能がありません。
- DFS-R は Single-AZ 1 だけが対応しています。
- S3 Access Points を付けられず、Amazon Q Business と Amazon Kendra のコネクターは新規の利用者を受け付けていません（2026-12-30 に確認）。

---

## 測っていないこと

| 項目 | 理由 | 確かめる条件 |
|---|---|---|
| 多数の同時ログオン（サインインの集中） | 予算（利用者の数だけセッションホストと負荷が要る） | 想定する利用者数のセッションホストから、始業時を模したサインインを同時に起こし、ログオン時間とファイルシステムのレイテンシーを記録する |
| FSLogix の Cloud Cache | 範囲外（この検証は標準のコンテナーを対象にした） | `CCDLocations` に 2 つのファイルシステムを指定し、片方への接続を切ったときの保存とログオンを記録する |
| VDI のデータでの重複排除と圧縮の削減率 | 時間（実データに近いプロファイルの集合を用意していない） | 実データに近いプロファイルの集合をボリュームに置き、効率化の前後の使用量を比べる |
| `None`、`Auto`、`All` のボリュームを 1 つのファイルシステムで組み合わせた構成 | 時間（各ポリシーは別々に測った） | 同じファイルシステムに 3 つのボリュームを作り、プロファイル、ホームフォルダー、退職者のプロファイルを置いて、SSD と容量プールの使用量を 1 か月記録する |
| AI エージェントによる大量の書き換えを ARP が検知するか | 範囲外（ARP の検知は、別の検証で暗号化に似た書き込みで確かめた） | 正規のユーザーで、多数のファイルを暗号化ではない形（文の置換など）で書き換え、ARP の状態と EMS の通知を記録する |
| 侵害された AWS アカウントの権限で、ロックしたスナップショットのあるボリュームを消せるか | 範囲外（ロックは期限まで戻せないので、検証には使い捨てのアカウントとファイルシステムが要る） | 保持期間の値を人が指定して承認したうえで、使い捨てのアカウントのボリュームにロックしたスナップショットを作り、`DeleteVolume` の応答と数十秒後の状態を記録する |
| Amazon EVS 上の Omnissa Horizon と FSx for ONTAP のデータストア | 範囲外（この検証は SMB の共有を対象にした） | EVS の環境に FSx for ONTAP の NFS データストアを付け、Horizon の仮想デスクトップでログオン時間と I/O を測る |
| サインインの集中と、クローンへの分析の同時実行 | 範囲外（クローンの分析の測定は fio と DiskSpd の負荷で、FSLogix のサインインを含まない） | セッションホストから始業時を模したサインインを起こしながら、クローンに上限なしと上限つきで順次読みをかけ、ログオン時間を比べる |
| MAV が FSx for ONTAP で使えるか | 範囲外（FSx-for-ONTAP-Cyber-Resilience-Patterns に、1 環境、1 つの版、`fsxadmin` での観測がある。範囲は [ONTAP のコマンドと REST API の入口の MAV の観測の範囲](ontap-commands-and-apis.md#mav-の観測の範囲)） | AWS の管理経路（コンソール、AWS CLI、API）で MAV を設定できるかと、別の版の `fsxadmin` で `security multi-admin-verify` のコマンドを実行できるかを確かめる |

<!-- lang-switcher:start -->
🌐 [日本語](vdi-scenario-map.md) | [English](../../en/reference/vdi-scenario-map.md) | [🏠 リポジトリトップ](../../../README.md)
<!-- lang-switcher:end -->
