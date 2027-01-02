# いま使っている VDI 製品から見た、FSx for ONTAP と FSx for Windows の使いどころ

Citrix、Omnissa Horizon、Amazon WorkSpaces などの VDI 製品は、ユーザーのプロファイル、Outlook や OneDrive のキャッシュ、ホームフォルダー、製品の設定ファイルを、どこかの SMB 共有に置きます。オンプレミスでは Windows のファイルサーバーや NAS が担っていた部分で、AWS に移すときは、置き場所を Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）にするか、Amazon FSx for Windows File Server（以下 FSx for Windows）にするかを決める必要があります。

**対象の読者**: 上のような製品を使っている、または導入を検討していて、プロファイルとデータの置き場所として AWS のファイルサービスを検討している人。

**この文書で分かること**: 製品ごとに、何を SMB 共有に置くか、ファイルシステムのどの共有をどの設定に書くか、この検証の結果がどこまで当てはまるか、本番の前に製品側で確かめること。

**根拠の範囲**: 製品ごとの記載は、各製品の公開ドキュメントを読んだ結果です（2026-12-12）。この検証で実際に動かしているのは、Windows Server 2025 の RDS と FSLogix だけです。Citrix、Omnissa Horizon、Parallels RAS、Nutanix Frame の環境は作っていないので、それらの製品固有の挙動は確かめていません。

## 1. VDI 製品が SMB 共有に置くもの

| 置くもの | 典型的な仕組み | この検証の共有 |
|---|---|---|
| ユーザープロファイルのコンテナー | FSLogix のプロファイルコンテナー（ユーザーごとの VHDX ファイル）、Citrix Profile Management のコンテナー | `profiles`、`profiles_ca`（継続的可用性の共有） |
| Office のキャッシュ（Outlook の OST、OneDrive、Teams） | FSLogix の ODFC コンテナー | `odfc` |
| ホームフォルダー、リダイレクトしたフォルダー | フォルダーリダイレクト、ホームドライブ | `home1`、`home2`（DFS 名前空間の下にまとめる試験に使う） |
| 製品の設定ファイル | Omnissa Dynamic Environment Manager（DEM）の設定用の共有など | 該当なし（`home1` と同じ扱いで試せる） |

FSx for ONTAP と FSx for Windows のどちらも、これらを SMB の共有として提供します。違いは、可用性の仕組み、データ保護の機能、DFS との組み合わせ方、費用の構造にあります。どこに差が出るかは、[サポート範囲の整理](supportability-matrix.md)と[テストマトリクス](test-matrix.md)の結果で示します。

## 2. 製品ごとの利用イメージ

「根拠」の列は、出典をどこまで読んだかを示します。「抜粋のみ」は検索結果の抜粋だけを見たもので、本番の設計に使う前に、製品の文書の本文で確かめてください。

| いま使っている、または検討している製品 | ファイルシステムに置くものと、書く設定 | この検証の結果が当てはまる範囲 | 本番の前に製品側で確かめること | 根拠 |
|---|---|---|---|---|
| Windows Server の RDS と FSLogix | FSLogix の `VHDLocations` に、ファイルシステムの `profiles` 共有の UNC を書く（第 3 章） | B 系、C 系、F 系の結果が参考になる（Windows Server 2025、同時 2 セッション以下、各 1〜数回の条件） | RDS の利用者数に合った CAL または SAL。FSLogix の利用資格 | 本検証 |
| Citrix Virtual Apps and Desktops と FSLogix | FSLogix の設定は RDS と同じ。Citrix Profile Management と同じセッションで両方を有効にしない | FSLogix のコンテナーの作成、ロック、切断と復旧（B 系、F 系）。Citrix のブローカー、再接続、セッションの切り替えは含まない | 同じユーザーの複数セッションの扱い（VHD ベースのコンテナーは同時書き込みに対応しない）。切断したセッションが残るホストとは別のホストへブローカーが再接続させると、VHDX が使用中のため、2 台同時のログオンと同じくローカルのプロファイルになる。この検証は、同じセッションへ戻る RDP の再接続だけを確かめた。ブローカーの再接続の設定と、切断したセッションの自動ログオフの時間を設計で決める | 抜粋のみ（CI-1〜CI-3） |
| Citrix Profile Management（UPM） | UPM のストアにファイルシステムの共有の UNC を書く | 当てはまらない（UPM は検証しない）。SMB の Kerberos、署名、暗号化の結果（Z 系）は共通 | UPM のストアに必要な NTFS のアクセス権（Citrix の文書） | 抜粋のみ |
| Omnissa Horizon と FSLogix | FSLogix の設定は RDS と同じ | B 系、F 系（Horizon 固有の部分を除く） | Horizon の FSLogix 統合の手順書の前提 | 抜粋のみ（OM-1） |
| Omnissa Dynamic Environment Manager | 設定用とプロファイル用の 2 つの共有をファイルシステムに作る。設定用の共有を DFS の名前空間の下に置く構成がある | A 系（DFS 名前空間）。FSx for Windows の Multi-AZ は DFS レプリケーション（DFS-R）に対応しない（[DFS-R のノート](../../../docs/ja/domains/client-access/notes/dfs-replication-cannot-include-fsx-file-systems.md)） | DFS-R を前提にした構成か、名前空間だけで足りるか | 抜粋のみ（OM-2） |
| Amazon WorkSpaces Personal | ローミングプロファイルとホームフォルダーをファイルシステムに置く（FSx for ONTAP のガイドに手順がある）。FSLogix の Cloud Cache を使う AWS のブログもある | Z 系、A 系。FSx for ONTAP の Multi-AZ のエンドポイントの範囲は、WorkSpaces の管理通信の範囲（198.19.0.0/16）と重ねない | WorkSpaces Pools は 2026-07-31 から新規の受け付けを止め、2027-12-31 にサポートを終える（AWS の文書）。新規は Personal で検討する | AW2、AW6（FSx for ONTAP のガイドの本文）、AW23（本文） |
| Amazon WorkSpaces Applications（旧 AppStream 2.0） | FSx for Windows と FSLogix を組み合わせる手順の AWS のブログがある。FSx for ONTAP のガイドは WorkSpaces Applications を対応クライアントに挙げている | B 系の FSLogix の結果を参考にできる（WorkSpaces Applications の環境は作っていない） | フリートのインスタンスからファイルシステムへの経路と AD の参加 | AW6（本文）、AW15（抜粋のみ） |
| Parallels RAS | FSLogix の保存先を管理画面で設定する。高可用性の構成として、複数の SMB 共有の前に DFS 名前空間を置く構成を挙げている | A 系（DFS 名前空間の前置き）、B 系 | 保存先の一覧にファイルシステムが載っていないため、製品のサポート範囲 | 抜粋のみ（PA-1、PA-2） |
| Nutanix Frame | ファイルサーバーの選択肢に FSx for Windows を挙げている。プロファイルは FSLogix ほか複数の製品を使える | FSLogix を使う構成に限り B 系 | FSx for ONTAP は文書に載っていないため、製品のサポート範囲。出典が 2020 年なので現行の仕様 | NU-1（本文、2020 年） |
| オンプレミスの Windows ファイルサーバーからの移行 | DFS 名前空間の UNC（`\\<ドメイン>\dfs\home`）を変えずに、参照先をファイルシステムに切り替える | A 系（A-3、A-4 の UNC の維持、A-17 の DataSync によるコピー） | 既存のファイルの NTFS のアクセス権と、共有の設定の移し方（A-19）。切り替えの前に TTL を短くし、書き込みを止めて差分をコピーする（A-3〜A-14 の結果、[F-017](findings.md)） | 本検証 |

ここに載せていない製品（Workspot、Dizzion、Kasm、Cameyo、Ericom など）は、調べていません。記載がないのは、対応しないという意味ではありません。

## 3. FSLogix の設定例

FSLogix のプロファイルコンテナーの設定は、セッションホストのレジストリ（またはグループポリシー）に書きます。値の名前と既定値は Microsoft の[設定リファレンス](https://learn.microsoft.com/en-us/fslogix/reference-configuration-settings)にあります。

| 値 | 場所 | 例 | 意味 |
|---|---|---|---|
| `Enabled` | `HKLM\SOFTWARE\FSLogix\Profiles` | `1`（DWORD） | プロファイルコンテナーを使う |
| `VHDLocations` | 同上 | `\\SVMVAL01.corp.fsxval.local\profiles_ca`（FSx for ONTAP の CA 共有）、`\\amznfsxXXXXXXXX.corp.fsxval.local\profiles_ca`（FSx for Windows）、または DFS 名前空間のパス | コンテナーを探し、なければ作る場所。必須 |
| `VolumeType` | 同上 | `vhdx` | 既定は `vhd` なので、VHDX を使うなら明示する |
| `SizeInMBs` | 同上 | `30000` | 既定の最大サイズ（MB）。大きくはできるが、小さくはできない |
| `Enabled`、`VHDLocations` | `HKLM\SOFTWARE\Policies\FSLogix\ODFC` | `\\<サーバー>\odfc` | ODFC コンテナー（Office のキャッシュ）を別の共有に置く場合 |

UNC のサーバー名は、FSx for ONTAP では `<SVM の NetBIOS 名>.<ドメイン名>`、FSx for Windows ではファイルシステムの DNS 名です。この検証の環境では、`scripts/run-on.sh` が渡す `$Cfg.SvmSmb` と `$Cfg.WinDns` がそれぞれの値です。

共有側の NTFS のアクセス権は、どの製品でも FSLogix の推奨に合わせます。この検証では `scripts/remote/setup/40-fslogix-acl.ps1` が両サービスに同じ内容で設定します。

## 4. 選ぶときの観点

他のクラウドとオンプレミスで各社の文書が FSLogix の保存先として何を書いているか、VDI の課題と ONTAP の機能の対応、AI エージェントによる変更への備えは、[AWS の VDI で FSx for ONTAP を使うシナリオの地図](../../../docs/ja/reference/vdi-scenario-map.md)にまとめています。

どちらが合うかは、要件で決まります。次の観点について、この検証で何を確かめるかと、ここまでの結果を示します。結果は 1 回から 3 回の観測で、一般的な性能値ではありません。

| 観点 | 確かめる試験 | FSx for ONTAP で確かめること | FSx for Windows で確かめること | ここまでの結果 |
|---|---|---|---|---|
| フェイルオーバーの間にプロファイルが切れないか | F 系（スループットキャパシティの変更による切り替え） | CA 共有での永続ハンドルの扱い。切り替えにかかる時間 | CA 共有での永続ハンドルの扱い。切り替えにかかる時間 | スループットキャパシティの変更による計画した切り替え（障害の検知の時間は含まない）で、1 秒ごとの I/O が止まった最長は、CA の共有で FSx for ONTAP が 2.5〜4.1 秒、FSx for Windows が 5.1〜8.1 秒、エラー 0 件。CA なしの共有は、両サービスとも開いたハンドルが失われた（[F-020](findings.md)）。FSLogix のセッションを接続したままでも、保存の最長の待ちは FSx for ONTAP が 2.8 秒、FSx for Windows が 2.7 秒、エラー 0 件（各 1 回）。FSx for ONTAP で FSLogix に CA の共有を使う扱いは、NetApp の KB（2026-12-30 に確認）が FSLogix を Azure NetApp Files の場合だけ挙げ、AWS と Microsoft の文書にも記載を見つけられていない（2026-12-12 に検索）。CA を使う場合は、採用前に各社の文書で扱いを確かめる |
| ログオンの集中に耐えるか | C 系、D1、E 系 | 同じスループットキャパシティでの遅延と IOPS | 同じスループットキャパシティでの遅延と IOPS | 多数のファイル（20〜80 個）への同時の I/O は、FSx for Windows の SSD が約 3,100 IOPS（SSD の IOPS 3,072 の付近）で頭打ちになった。FSx for ONTAP（`None`）は 80 個で 3,072 を超えた回があり、読み取りがキャッシュから返ったと考えている（確かめていない）。どちらもキャッシュに収まる作業セットの値で、収まらない本番の負荷の値としては使えない。1 つのファイルへの I/O は、FSx for ONTAP がキューの深さとともに伸び、FSx for Windows の約 925 IOPS は書き込みキャッシュの直後などの条件で出た（約 3,120 IOPS の回もある。[性能試験の結果](performance-results.md)、[F-021](findings.md)）。FSLogix の実際のログオン（同時 2 セッション以下）の 10 回の平均は、FSx for ONTAP が 1.965 秒、FSx for Windows が 2.591 秒（[最終報告](final-report.md)の第 5 章） |
| DFS 名前空間と組み合わせられるか | A 系 | 名前空間のリンク先にする手順と、エイリアスの扱い | 名前空間のリンク先にする手順。Multi-AZ では DFS-R が使えないこと（[DFS-R のノート](../../../docs/ja/domains/client-access/notes/dfs-replication-cannot-include-fsx-file-systems.md)） | 両方とも名前空間のフォルダーターゲットにでき、同じ手順で切り替えられた。FSx for Windows の Multi-AZ では DFS-R を構成できなかった（[F-005](findings.md)）。Single-AZ 1 は、ドメインの Admin ならメンバーに追加できたが、60 分待っても複製されたファイルを確認できなかった。DFS-R が AD の設定を読み直す既定の間隔も 60 分で、強制の読み直しは失敗していたので、複製できないとは言えない（1 回） |
| データ保護と復旧 | B 系の一部、運用の確認 | Snapshot、FlexClone、SnapMirror。Snapshot からのプロファイルの復元 | シャドウコピー、AWS Backup。シャドウコピーからの復元 | 壊れた VHDX を、FSx for ONTAP は Snapshot の以前のバージョンから 0.5 秒で戻せた。FSx for Windows は、2026-12-13 は戻せず、2026-12-30 にシャドウコピーの一覧を 16 バイトの要求で更新してから取ると `@GMT` のパスで開けた（[F-027](findings.md)、各 1 回）。置くもの別の、階層化と WORM の機能の組み合わせは [4.1](#41-置くもの別の階層化とデータ保護の組み合わせ) |
| 他のプロトコルとの共用 | 対象外 | NFS や iSCSI も同じファイルシステムで使える | SMB だけ | 試験の対象外（文書の記載） |
| 費用 | G 系 | 容量プールへの階層化、重複排除と圧縮の効果（E-8） | 重複排除の効果（E-8） | この検証では測っていない。10 TiB の月額の導出値は[階層化とコストの比較](../../../docs/ja/reference/comparison/file-storage-tiering-and-cost.md#月額の試算) |

両サービスとも、保存時は KMS の鍵で暗号化されます。転送中は SMB の暗号化を要求できます。この検証では両方で要求しています。どちらのサービスにも、表に書いた制約と、それぞれの文書にある制約があります。比べるときは、片方の制約だけを見ないようにしてください。

### 4.1 置くもの別の、階層化とデータ保護の組み合わせ

FSx for ONTAP では、SnapLock のボリュームと Tamperproof スナップショット（スナップショットのロック）を、容量プールへの階層化と同じボリュームで使えます。AWS のユーザーガイドは、SnapLock の種別（Compliance と Enterprise）に関係なく、すべての SnapLock ボリュームで容量プールへの階層化に対応し、SnapLock のボリュームには NFS と SMB の両方でアクセスできると書いています（[How SnapLock works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)、2026-12-30 に確認）。NetApp の KB は、オンプレミスの ONTAP では、オブジェクトストアへ階層化したボリュームで Tamperproof スナップショットを使えず、FSx for ONTAP では ONTAP とオブジェクトストアが完全にマネージドで利用者が触れられないので使える、と書いています（[NetApp KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)、2026-12-30 に確認）。このため、保管料を下げる階層化と、改ざんや削除からの保護を、同じボリュームで組み合わせられると読めます（この検証では、どちらも有効にしていません）。

FSx for Windows のユーザーガイドのデータ保護のページは、Amazon FSx のバックアップ、AWS Backup、シャドウコピー、AWS DataSync による別のファイルシステムへの複製を挙げています（[Protecting your data](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/data-protection.html)）。バックアップを WORM にするなら、AWS Backup のボールトに Vault Lock をかけます（[AWS Backup Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html)）。

どちらのサービスでも、AWS Backup のバックアップを論理エアギャップボールトに置けます。論理エアギャップボールトは、Vault Lock のコンプライアンスモードで守られ、別のアカウントと共有して、そのアカウントから復元できます（[FSx for ONTAP のユーザーガイドのボリュームバックアップのページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html)、[AWS Backup の論理エアギャップボールトのページ](https://docs.aws.amazon.com/aws-backup/latest/devguide/logicallyairgappedvault.html)）。FSx for ONTAP は 2026 年 9 月に対象になり（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-backup-air-gapped-vault-fsx-ontap/)）、FSx for Windows は 2025 年に対象になりました（[AWS Backup 2025 year in review](https://aws.amazon.com/blogs/storage/aws-backup-2025-year-in-review-advancing-recovery-resilience/)）。AWS Backup の機能の対応表（[Feature availability by resource](https://docs.aws.amazon.com/aws-backup/latest/devguide/backup-feature-availability.html)、2026-12-30 に確認）は、どちらのサービスも論理エアギャップボールトを対応と書いています。バックアッププランで、ボールトをコピー先かプライマリの対象に指定して初めてバックアップが入ります。このボールトのロックは、猶予時間が過ぎると AWS を含む誰にも外せず、保持期間が終わるまで保管料がかかります（[Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html)）。保持期間の最小（7 日以上）と最大を決めてから作り、別のアカウントからの復元に使う共有（AWS RAM か Multi-party approval）は、事故の前に用意します。採用の前に決める暗号化キーと保持期間は、[論理エアギャップボールトのノート](../../../docs/ja/domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)にあります。

![セッションホストから SMB で 2 つのファイルシステムへ接続する図。FSx for ONTAP はボリューム A（FSLogix のプロファイル、None、スナップショットのロック）、B（ホームフォルダー、Auto、スナップショットのロック）、C（保存期間のある文書、All、SnapLock Compliance）。FSx for Windows は全共有が同じ層でシャドウコピー。どちらも AWS Backup から論理エアギャップボールトへ。](../../../docs/_assets/images/vdi-data-protection.svg)

図は、下の 2 つの表と同じ内容です（[暗い背景の版](../../../docs/_assets/images/vdi-data-protection-dark.svg)、[English](../../../docs/_assets/images/vdi-data-protection-en.svg)）。

| 想定する事象（FSx for ONTAP の場合） | 戻し方 | 上の文書の記述 |
|---|---|---|
| ランサムウェアによるファイルの暗号化 | ロックしたスナップショットから戻す | ロックしたスナップショットは期限まで削除できない（NetApp Docs） |
| 正規の権限を持つ利用者や AI エージェントによる誤った削除や上書き | スナップショットから戻す | アクセス制御では止められない変更なので、変更の前の時点の写しから戻す |
| 管理者の資格情報の侵害 | ロックしたスナップショットか、SnapLock（Compliance）のファイルから戻す | どちらも保持期間が終わるまで、管理者の資格情報でも削除できない（NetApp Docs、How SnapLock works）。Enterprise は特権削除で保持期間の前に消せるので、この用途には Compliance か、ロックしたスナップショットを選ぶ |
| AWS アカウントの侵害 | 論理エアギャップボールトから、別のアカウントで復元する | ボールトは Vault Lock のコンプライアンスモードで守られ、別のアカウントと共有できる（AWS Backup のページ） |

戻せるのは、ロックした時点の内容です。暗号化や誤った上書きがスナップショットの取得より前に始まっていた場合や、保持期間より後に気づいた場合は、きれいな時点が残らず、戻せません。取得間隔が、戻せる時点の細かさ（RPO）になります。この表は FSx for ONTAP の整理です。FSx for Windows では、バックアップの保護は AWS Backup のボールトが担い、シャドウコピーは同じファイルシステム上にあるので、管理者の資格情報の侵害への備えには数えません。侵害された AWS アカウントの権限でファイルシステムやボリュームを削除できるか、ロックしたスナップショットがその削除を止めるかは、確かめていません。

表の「保護の手段」は、ユーザーガイドの記述から導いた配置案で、この検証では SnapLock も Tamperproof スナップショットも有効にしていません。

| 置くもの | 階層化ポリシーの案 | 保護の手段の案（FSx for ONTAP） | その理由 | FSx for Windows での手段 |
|---|---|---|---|---|
| FSLogix のプロファイルコンテナー（VHDX） | `None`（ログオンのたびに読む） | Tamperproof スナップショット | VHDX はサインインのたびに書き換わるので、ファイルを WORM にすると使えなくなる。ロックするのはスナップショットにする。ロックしたスナップショットは期限まで消せないので、書き換えた分の容量が期限まで SSD に残る（増え方は測っていない） | シャドウコピー、AWS Backup（Vault Lock） |
| ホームフォルダー、リダイレクトしたフォルダー | `Auto` | Tamperproof スナップショット | 利用者がファイルを更新するので、ファイルではなくスナップショットをロックする。ロックしたスナップショットは期限まで削除できないので、ファイルが暗号化されても、その時点の内容が残る | シャドウコピー、AWS Backup（Vault Lock） |
| 退職者のプロファイル、保存期間のある文書 | `All` | SnapLock の別ボリューム。管理者の資格情報の侵害まで想定するなら Compliance。Enterprise は特権削除で保持期間の前に消せるので、保持の設定を試す用途 | 書き換えないファイルなので WORM にできる。容量プールに置いたまま保護できる。ファイルは WORM に確定して初めて保護され、別のボリュームへコピーしたファイルは WORM の性質を引き継がないので、再度確定する（How SnapLock works）。Compliance は保持期間まで削除できないので、個人のデータの削除の要請に応じられる期間を、保持期間を決める前に確かめる | AWS Backup（Vault Lock）。ファイルを WORM にする機能は、上のデータ保護のページにない |

スナップショットのロックは、クラスターのコンプライアンスクロックの初期化が前提で、有効にしたボリュームでは、ロックしたスナップショットがすべて期限を過ぎるまで無効にできません（[NetApp Docs: Lock an ONTAP snapshot](https://docs.netapp.com/us-en/ontap/snaplock/snapshot-lock-concept.html)、2026-12-30 に確認）。同じページは、ロックの期間がスナップショットの保持数の上限より優先されること、ボリューム全体を戻す `volume snapshot restore` は、期限前の新しいスナップショットがあると失敗することも書いています。書き換えの多い VHDX では、保持期間と取得間隔から、期限までの変更分の容量を見積もって SSD に収め、戻す手順はファイル単位で組みます。保持期間の短縮の手段は、ページに書かれていません。

有効にする前に決めることが 3 つあります。

1. **保持期間と対象のボリューム。** SnapLock の Compliance のファイルは、保持期間が終わるまで削除できません（How SnapLock works）。ロックしたスナップショットも期限まで削除できず、期限の残るスナップショットがあるボリュームは削除できません（[NetApp Docs: Lock an ONTAP snapshot](https://docs.netapp.com/us-en/ontap/snaplock/snapshot-lock-concept.html)）。保持期間中の保管料もかかります。同じページは、オンプレミスの ONTAP の制約として、FabricPool と併用できないと書いています。FSx for ONTAP での扱いは、上の NetApp KB のとおりです。
2. **SnapLock の監査ログボリュームの要否。** Enterprise の特権削除の有効化と、Compliance のリーガルホールドには、同じ SVM に監査ログボリュームが要ります。監査ログボリュームの保持期間は最短 6 か月で、その間は、そのボリュームと SVM とファイルシステムを削除できません（同じ How SnapLock works のページ）。
3. **SSD の縮小を使わないこと。** SnapLock のボリュームがあるファイルシステムでは、SSD の容量を減らす要求が拒否されます（同じページ）。

不可逆な選択の順序は、[SnapLock は有効化とロックが別](../../../docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md)のノートにあります。

### 4.2 同じ共有のファイルの AI と分析での利用

VDI のファイルサーバーには、プロファイルのほかに、ホームフォルダーや部門の共有の文書が集まります。これらを生成 AI の検索や分析の入力にする方法は、両サービスで違います。FSLogix のプロファイル（VHDX）は、中身をファイルとして読めないので、この節の対象ではありません。

| 手段 | FSx for ONTAP | FSx for Windows |
|---|---|---|
| ファイルを S3 API で読み書きする | ボリュームに S3 Access Points を付けると、ファイルを S3 のバケットへコピーせずに、Amazon Athena、AWS Glue、AWS Lambda、Amazon Bedrock Knowledge Bases、Amazon EMR Serverless から使える（[ユーザーガイドの使い方の一覧](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html)、[Bedrock Knowledge Bases のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html)）。ただしチュートリアルは、ネットワークオリジンが internet のアクセスポイントと、S3 Vectors か OpenSearch Serverless のベクトルストアを前提にし、1 文書 50 MB を超えるファイルは取り込まれない | S3 Access Points を付けられる先は、FSx for ONTAP と FSx for OpenZFS のボリューム（[S3 Access Points のページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/accessing-data-via-s3-access-points.html)） |
| 企業内の検索と生成 AI のコネクター | 上の S3 Access Points を経由する | Amazon Q Business の FSx for Windows File Server 用のコネクター（[Amazon Q Business のページ](https://docs.aws.amazon.com/amazonq/latest/qbusiness-ug/fsx-windows-connector.html)）と Amazon Kendra のコネクター（[Amazon Kendra のページ](https://docs.aws.amazon.com/kendra/latest/dg/data-source-fsx.html)、[FSx for Windows のユーザーガイド](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/kendra-integration.html)）。どちらも公式ページの先頭に、新規の利用者を受け付けていないとある（2026-12-30 に確認。Q Business は Amazon Quick を、Kendra は Amazon Bedrock Knowledge Bases を案内している）。Amazon Quick のナレッジベースのデータソースは、S3、Web クローラー、Google Drive、SharePoint、OneDrive で、SMB の共有はない（[AWS::QuickSight::KnowledgeBase](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-quicksight-knowledgebase.html)） |
| S3 のバケットへコピーしてから使う | AWS DataSync（[DataSync のページ](https://docs.aws.amazon.com/datasync/latest/userguide/what-is-datasync.html)）。S3 Access Points で足りない場合に使う（例: バケットが必須の機能を使うとき、元の共有から切り離した写しが要るとき） | FSx for Windows で新しく始めるなら、AWS DataSync で S3 のバケットへコピーし、そのバケットを Amazon Bedrock Knowledge Bases や Amazon Athena の入力にする。SMB から S3 への転送では、NTFS の ACL などの Windows のメタデータは保たれない（[DataSync のメタデータのページ](https://docs.aws.amazon.com/datasync/latest/userguide/metadata-copied.html)、2026-12-30 に確認）ので、見せてよい範囲ごとにバケットか接頭辞を分ける |

アクセス制御の扱いも違います。FSx for ONTAP の S3 Access Points は、IAM とアクセスポイントのポリシーで要求を認可した後、アクセスポイントに結び付けた 1 つのファイルシステムのユーザー（所属グループを含む）の権限で、ファイルの操作を認可します（[S3 Access Points のページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/accessing-data-via-s3-access-points.html)）。NTFS の ACL は、そのユーザーに対して評価されます。ただし、AI サービスを使う利用者ごとには評価されないので、見せてよい範囲ごとにアクセスポイント（とそのユーザー）を分け、ナレッジベース（データソース）もアクセスポイントごとに分けます。1 つのナレッジベースに混ぜた場合に範囲が保たれるかは、確かめていません。FSx for Windows の写しを S3 のバケットに置く場合は、元の共有の ACL もロックも写しに付かないので、同じように範囲ごとに分けます。

どちらも、取り込んだ内容は検索のための索引やベクトルストアにも置かれるので、元の共有のスナップショットのロックや SnapLock は、その写しには及びません。写しは元とは別に削除や再作成が必要で、元が改ざんされた後に再び取り込むと、改ざんされた内容が写しに入ります（この動きは試していません）。

同じファイルシステムのクローンに分析をかけても、本番の性能は守られません。別の検証（第 1 世代 Single-AZ、128 MBps、ONTAP 9.19.1P4D3、各条件 3 回、作業セットはキャッシュに収まる）で、クローンへの上限なしの 1 MiB の順次読みは、本番の 8 KiB ランダムの IOPS を、NFS で 12.9k から 3.5k（同じ SVM のクローン）と 4.7k（別の SVM のクローン）、SMB で 15.1k から 7.8k と 5.9k に下げました。クローンに 32 MBps の QoS の上限を付けると、本番は基準値の 77〜87% に戻りました（[分析用のクローンのノート](../../../docs/ja/domains/performance/notes/clone-analytics-isolation-and-qos.md)）。この負荷は fio と DiskSpd で、FSLogix のプロファイルではありません。サインインの集中との同時実行は測っていません（理由: 範囲外。確かめる条件: サインインが集中する時間帯に、クローンへ分析をかけ、ログオン時間を測る）。
この検証では、S3 Access Points での読み取り時間だけを測りました（[SMB、S3 Access Points、S3 Standard の 1 回目の読み取りのノート](../../../docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md)）。Bedrock Knowledge Bases への取り込みと、利用者ごとに返る範囲は、この検証では測っていません（理由: 範囲外。確かめる条件: 範囲を分けたアクセスポイントごとに同じ共有の文書を取り込み、利用者ごとに返る範囲を比べる）。

## 5. データの移し方

Windows のファイルサーバーのデータを所有者と ACL ごと移すなら robocopy か AWS DataSync を使います。データがすでに S3 にある場合や、AWS の外のシステムと S3 API でやり取りしている場合は、FSx for ONTAP に S3 Access Points を付け、S3 API のまま読み書きする方法も選択肢です。手段ごとの違いは[データを移す手段の実測](../../../docs/ja/playbooks/03-migrate/notes/robocopy-rsync-datasync-into-fsx-for-ontap.md)にあります。

## 6. 自分の環境で試す手順

[自分の AWS アカウントで検証環境を作る手順](getting-started.md)にあります。設定ファイル 1 つ（`config/env`）で、リージョン、アドレス範囲、ドメイン名、ファイルシステムの大きさを変えられます。
