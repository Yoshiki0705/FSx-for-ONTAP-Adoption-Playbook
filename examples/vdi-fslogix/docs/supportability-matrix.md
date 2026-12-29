# サポート範囲の整理（AWS・Microsoft・NetApp の公式情報）

調査日: 2026-12-12。AWS、Microsoft、NetApp の公式ドキュメントを読んだ結果で、試験の前に行いました。実機の結果は[テストマトリクス](test-matrix.md)と[最終報告](final-report.md)にあります。「他の測定記録」は、このプロジェクトの別のリポジトリが過去に実機で測った記録を指します。

## 区分の定義

| 区分 | 意味 | 根拠の要件 |
|---|---|---|
| 公式記載 | ベンダーの公式ドキュメントに文として書かれている | 出典 ID と取得日 |
| 記載なし | 対象ドキュメントの全文を検索し、該当語が 0 件だった | `scripts/doc-fulltext-search.sh` の出力（記録（非公開）） |
| 他の測定記録 | 同じ作者の別リポジトリが実機で測った記録 | リポジトリ名とファイル（第 12 章） |
| 推論 | 公式記載から導いた解釈。記載そのものではない | 導出元を併記 |
| 未確認 | 一次情報も測定もない | 確認方法を併記 |

「動作する」と「サポートされる」は別です。この文書では、ベンダーが対応範囲として書いた文だけを「公式記載のサポート」と呼びます。全文検索で 0 件の項目は「サポートされない」を意味せず、「対応を述べた文がない」を意味します。

## 結論の要約

1. **FSx for ONTAP を FSLogix の保存先にする構成について、AWS・NetApp・Microsoft のどのドキュメントにも対応を述べた文がありません。** AWS の ONTAP ガイドと NetApp の SMB 関連 5 文書（全文）で FSLogix は 0 件でした。Microsoft が個別の手順書を持つ NetApp 系ストレージは Azure NetApp Files だけです。
2. **Microsoft の要件は「SMB を話し、Windows 標準の SMB クライアントで動くこと」です。** FSLogix は独自の SMB クライアントを持たず、ストレージの設計指針も出していません（MS1、MS3）。FSx for ONTAP と FSx for Windows のどちらも SMB 3.1.1 まで話せますが、FSLogix の保存先として対応することを AWS が述べた文は見つかっていません。
3. **継続的可用性（CA）共有の扱いが 3 社で食い違っています。** NetApp の KB は、ONTAP の CA 共有を Hyper-V over SMB、SQL Server over SMB、Azure NetApp Files 上の FSLogix に限定しています（NA1）。FSx for ONTAP ガイドには CA 共有の記載がありません。Microsoft は ANF で FSLogix に CA 有効を推奨しています（MS5）。
4. **2026 年 4 月以降の Windows の Kerberos 既定変更と、Windows Server 2025 の SMB 署名要求は、どちらも検証の前提を変えます。** Microsoft 365 Apps の Windows Server 2022 上のメインストリームサポートは 2026 年 10 月に終了しており（MS17）、Outlook を使う検証のセッションホストは Windows Server 2025 にする必要があります（MS17）。そのため全クライアントを Windows Server 2025 に揃えます。

## 1. FSLogix の保存先としての位置づけ

| 項目 | Microsoft | AWS | NetApp | 区分 | 検証 ID |
|---|---|---|---|---|---|
| 保存先に求める条件 | SMB をサポートし、Windows 標準の SMB クライアントで動作すること。SMB のバージョンには縛られない。SMB 提供側とクライアントが Multichannel をネゴシエートできれば FSLogix も利用する（MS3） | FSx for ONTAP: FSLogix 0 件。FSx for Windows: FSLogix 0 件（AW2、AW3 全文） | FSLogix 0 件（SMB 関連 5 文書全文） | Microsoft 側は公式記載。AWS・NetApp は記載なし | B-1〜B-5 |
| ストレージ設計の責任 | 「FSLogix はストレージの設計指針を提供しない」（MS1） | — | — | 公式記載 | — |
| 製品別の手順書 | Azure NetApp Files の手順書がある（MS5）。FSx for ONTAP を名指しするページは、取得した FSLogix 関連 7 ページ、AVD の保存先比較 1 ページ、Web 検索 3 回、AWS ドキュメント検索 2 回で見つからなかった | FSx for Windows と FSLogix の手順は AWS ブログに 2 本ある（AW15、AW16）。ガイド本体には記載なし | ANF 上の FSLogix への言及のみ（NA1） | AWS ブログは手順の例であり、サポート表明ではない | B-1 |
| コンテナーの構成 | プロファイルコンテナー 1 つに Office のデータも含める構成が推奨。ODFC は他のローミング製品との併用など、分けたい理由がある場合のみ（MS2、MS6） | — | — | 公式記載 | B-1、B-12 |
| ODFC の中身 | Outlook、Outlook の個人設定、SharePoint、OneDrive など。大半はリモートのサーバーから再生成できる（MS2） | — | — | 公式記載 | D 系 |
| 冗長構成 | 高可用性のために Cloud Cache は必須ではない。高可用なストレージを標準コンテナーで使う構成も許容（MS6） | — | — | 公式記載 | B-10 |
| AV 除外 | `.VHD`、`.VHDX`、`.lock`、`.meta`、`.metadata` を SMB 共有上で除外する（MS1） | — | — | 公式記載 | B-1 |
| 容量の余白 | 空きを 30% 以上確保。コンテナーのサイズはログオン時間に影響しない（MS6） | — | — | 公式記載 | B-16 |
| ACL | `CREATOR OWNER` に Modify（サブフォルダーとファイルのみ）、管理者グループに Full Control、ユーザーに共有直下の Modify（MS4） | — | — | 公式記載 | A-7、B-1 |

## 2. SMB の機能と提供範囲

| 項目 | AWS（FSx for ONTAP） | AWS（FSx for Windows） | NetApp（ONTAP 一般） | Microsoft | 区分 | 検証 ID |
|---|---|---|---|---|---|---|
| 対応する SMB バージョン | 2.0、3.0、3.1.1（AW6） | — | ONTAP は全バージョンに対応。2.0 以降が既定で有効（NA2） | — | 公式記載 | A-6 |
| CA 共有（`continuously-available`） | 記載なし（0 件）。ワークグループモードでは SMB3 Witness、CA 共有、SQL over SMB、フォルダーリダイレクト、ローミングプロファイル、GPO、VSS が非対応と明記（AW2）。AD 参加時に対応する、という読みはこの否定文からの推論 | 対応。Multi-AZ では高可用、Single-AZ では耐久性のみで高可用ではない（AW10）。ガイドは SQL Server 用途を説明 | SMB 3.0 以降で対応、有効化が必要（NA2）。対応用途は Hyper-V over SMB、SQL Server over SMB、ANF 上の FSLogix。汎用ファイル共有に付けると性能面の問題が出うる、`homedirectory`、`branchcache`、アクセスベース列挙、属性キャッシュは併用しない（NA1） | ANF は FSLogix に CA 有効を推奨（MS5）。ANF の CA 対象は FSLogix（ODFC を含む）、Citrix App Layering、MSIX app attach、Windows 上の SQL Server に限定（MS18） | ONTAP 一般は公式記載。FSx for ONTAP での提供範囲は、AWS ガイドに記載なし、他の測定記録もなし（第 12 章） | B-9、B-10 |
| 永続ハンドル、Witness、透過フェイルオーバー | 記載なし（永続ハンドル 0 件。Witness は上記の非対応列挙のみ） | Witness の記載あり（6 行）。永続ハンドルは 0 件 | SMB 3.0 以降で対応（NA2）。Witness は TCP 40001 の開放が必要（NA1） | — | ONTAP 一般は公式記載。FSx for ONTAP での提供範囲は、AWS ガイドに記載なく、FSx-for-ONTAP-App-Modernization-Patterns と S3-Burst-on-ONTAP-Files の記録にも扱いがない。**ONTAP 一般の仕様を FSx for ONTAP の仕様とはみなさない** | B-9 |
| SMB Multichannel | 性能ページに「設定できる」とあり、手順は NetApp の文書へのリンク（AW4） | 対応。単一クライアントで全体の性能を使い切れる（AW3） | ONTAP 9.4 以降。`vserver cifs options modify -is-multichannel-enabled true`（advanced 権限）、SMB 3.0 以降が前提（NA3） | SMB 提供側とクライアントがネゴシエートできれば FSLogix も利用（MS3） | 公式記載。FSx for ONTAP での実測は S3-Burst-on-ONTAP-Files にある（次行） | E-3 |
| 同上の実測 | 新規 SVM は既定で無効。有効化は新規接続にのみ及び、`LanmanWorkstation` の再起動で 4 チャネルになった。RSS 対応 NIC 1 枚で 1 MiB 逐次読みが約 3.9 倍（574→2,228 MB/s） | — | — | — | 他の測定記録: S3-Burst-on-ONTAP-Files（2026-09-05、09-06）。環境と数値は第 12 章の出典を参照 | E-3 |
| 1 フローの上限 | EC2 は 1 フローあたり全二重 5 Gbps。複数フロー（`nconnect`、SMB Multichannel）で超える（AW4） | — | — | — | 公式記載。S3-Burst-on-ONTAP-Files でも同じ範囲（約 500〜590 MB/s）を確認 | E 系 |
| SMB 暗号化 | 既定は無効。SVM または共有単位で必須にできる。128／256 ビットはクライアントが決める（AW2） | 対応（詳細は別章） | AES-128-CCM は 3.0、AES-128-GCM は 3.1.1（NA2） | — | 公式記載 | E-6 |
| SMB 署名 | 記載なし（0 件） | 記載なし（0 件） | 対応。`vserver cifs security` の設定項目（NA4） | Windows Server 2025 は送信（クライアント側）の SMB 署名を既定で要求する。Windows 11 24H2 は送信と受信の両方。署名に対応しないサードパーティのサーバーには `STATUS_INVALID_SIGNATURE` で接続できない。署名の効果を保つため、Kerberos を使い、IP アドレスと CNAME で接続しないことを推奨する（MS19）。MS14 は Windows Server 2025 でも送信と受信の両方と書いており、2 ページで受信の扱いが違う（検証の接続は送信のみで、影響しない） | AWS は記載なし。NetApp と Microsoft は公式記載。姉妹リポジトリ 14 件に SMB 署名の記録なし | A-6、E-7 |
| Kerberos の暗号化タイプ | SVM を自己管理 AD に参加させるサービスアカウントに、コンピューターオブジェクトの `msDS-SupportedEncryptionTypes` を設定する権限を要求（AW2）。RC4 と AES の既定値の記載は 0 件 | 記載なし（0 件） | ONTAP 9.13.1 以降は AES が既定で有効。9.12.1 は手動で、`-advertised-enc-types` の既定は rc4 と des。同じ文書内に「SMB サーバー作成時、AES は既定で無効」という段落も残っている（NA4） | 2026 年 4 月の Windows 更新で、暗号化タイプが未設定（null）のオブジェクトの既定が AES-SHA1 になる。AES-SHA1 に対応しない SMB ストレージは認証に失敗しうる（MS8） | 公式記載。FSx for ONTAP と FSx for Windows の実際の設定値は、姉妹リポジトリ 14 件の検索（Kerberos の暗号化タイプ、RC4、`msDS-SupportedEncryptionTypes`、`advertised-enc-types`、`is-aes-encryption-enabled`）でも記録が見つからなかったので、実機で読み取る | A-6（K-1） |

## 3. DFS の名前空間と複製

| 項目 | Microsoft | AWS | NetApp | 区分 | 検証 ID |
|---|---|---|---|---|---|
| 名前空間サーバーの条件 | 名前空間サーバーは NTFS ボリュームを持つ Windows Server。スタンドアロン型はフェールオーバークラスターにできる。ドメイン型はクラスターリソースにできない（MS10） | — | — | 公式記載 | A-1 |
| フォルダーターゲットの定義 | 共有フォルダーまたは別の名前空間の UNC パス（MS10） | FSx for Windows: ファイルシステムの DNS 名をリンクターゲットにする手順がある（AW8）。FSx for ONTAP: ユーザーガイドに記載なし（DFS 名前空間の関連語 0 件）。AWS Prescriptive Guidance の [Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html) は、両サービスが Multi-AZ と Single-AZ の両方で DFS 名前空間に対応すると書く（2026-12-29 に確認） | ONTAP の CIFS 共有を DFS ターゲットとして使う前提の KB が 2 本ある（NA6、NA7）。ONTAP を名前空間サーバーとして使う記述は 0 件 | 公式記載（AWS Prescriptive Guidance）。ユーザーガイドへの記載の依頼を 2026-12-29 に出した | A-2、A-3 |
| ONTAP と DFS 参照 | — | — | ONTAP は DFS 参照を、シンボリックリンクと自動ノード参照の実装に使う。CIFS サーバーのオプションで DFS 対応の通知を制御できる（NA4、NA8） | 公式記載 | A-10 |
| 名前空間移行時の既知の事例 | — | — | Windows ファイルサーバーから ONTAP へ移行し DFS ターゲットを更新したところ、一部ユーザーからフォルダーが見えなくなった。フォルダーに Hidden と System 属性が付いていた。ONTAP 9.17.1P3（原因は KB 本文に書かれていない）（NA6） | 公式記載（症状のみ） | A-3、A-9 |
| DFS-R の位置づけ | Windows Server の役割サービス。複数サーバー間でフォルダーを複製する（MS11） | FSx for Windows: Multi-AZ と Single-AZ 2 では非対応と明記（AW9）。Single-AZ 1 は対応（[機能の表](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/high-availability-multiAZ.html#deployment-type-features-summary)）。複製は DataSync を案内（AW3 の FAQ） | FSx for ONTAP と ONTAP: ユーザーガイドに DFS-R の記載は 0 件。AWS Prescriptive Guidance は、DFS-R に対応するのは FSx for Windows の Single-AZ 1 だけと書く（[Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html)）。FRS（旧世代の複製サービス）は非対応と明記（NA5） | どちらも公式記載（FSx for ONTAP は AWS Prescriptive Guidance） | A-16 |
| DFS-R の代替（ONTAP） | — | SnapMirror によるファイルシステム間・リージョン間の複製に対応（AW2） | SnapMirror は ONTAP の標準機能 | 公式記載。DFS-R と SnapMirror は動作が異なる（DFS-R は双方向の複数書き込み、SnapMirror は一方向） | A-16 |

## 4. Outlook キャッシュ

| 項目 | 内容 | 区分 | 検証 ID |
|---|---|---|---|
| ネットワーク共有上の OST | Offline Folders ファイル（OST）をネットワーク共有に置いてリモートからアクセスする構成は、原則としてサポート外（MS12） | 公式記載 | D 系 |
| 例外 | Windows Server 2008 R2 以降の RDSH または VDI で Outlook を実行する場合は、(1) 高帯域・低遅延のネットワーク、(2) 1 ファイルにつきクライアント 1 つ、(3) RDSH または VDI、の 3 条件を満たせばサポート（MS12） | 公式記載 | D 系 |
| サポートの範囲 | ネットワーク経由の PST／OST による性能低下は、Microsoft は調査しない。調査に応じるのは、Outlook を動かすコンピューターに物理的に接続されたディスク、または VM にアタッチされた VHD に OST があるときだけ（MS12） | 公式記載。FSLogix のコンテナー（VHD(X) をアタッチ）が「VM にアタッチされた VHD」に当たると読めるが、FSLogix を名指しした文は取得した文書にない。推論 | D2 |
| 検索インデックス | FSLogix の Office コンテナーは OST と検索インデックスのカタログを一緒にローミングする（MS13） | 公式記載 | D2 |
| Microsoft 365 Apps の対応 OS | Microsoft 365 Apps は Windows Server 2025 でメインストリームサポートの期間中（2029 年 10 月まで）サポートされる。Windows Server 2022 はメインストリームサポートが 2026 年 10 月に終了した。その後も、CDN から直接更新する管理外のデバイスに限り、セキュリティ更新が 2028-10-10 まで続く（MS17、MS15） | 公式記載。**今日（2026-12-12）時点で、Windows Server 2022 はメインストリームサポートの対象外。** セッションホストは Windows Server 2025 を選ぶ | D2 |
| 共有コンピューターのライセンス | 共有コンピューターのライセンス認証を使えるのは、Microsoft 365 Apps for enterprise を含むプラン、または Microsoft 365 Business Premium。Business Standard など他のビジネスプランは含まれない（MS16） | 公式記載 | D2 |
| インターネット接続 | 共有コンピューターは Office のライセンスサービスにインターネット経由で接続する必要がある。トークンは 30 日で失効し、更新も接続が前提（MS16） | 公式記載 | D2 |

## 5. 性能と可用性

| 項目 | FSx for ONTAP | FSx for Windows | 区分 | 検証 ID |
|---|---|---|---|---|
| Tokyo で選べる世代 | 第 1 世代、第 2 世代。第 3 世代は Tokyo の行にない（AW4） | — | 公式記載 | — |
| 第 2 世代の上限（1 HA ペア） | 読み取り 6,144 MBps、書き込み 2,048 MBps。Multi-AZ は HA ペア 1 つ。Single-AZ は最大 12 HA ペア（AW4） | FAQ は最大 12 GB/s、35 万 IOPS（ディスク）（AW3） | 公式記載 | E 系 |
| 最小構成のスループット | 第 2 世代: 384 MBps（HA ペア 1 つ）、第 1 世代: 128 MBps（AW7） | 8 MBps から。選択肢は 8、16、32、64、128、256、512、1,024、2,048、4,608、6,144、9,216、12,288（AW3） | 公式記載 | — |
| ディスク性能の既定 | SSD 1 TiB あたり 768 MBps、3,072 IOPS（AW4） | SSD 1 TiB あたり 750 MBps、3,000 IOPS（AW3） | 公式記載 | E 系 |
| NVMe キャッシュ | 第 2・第 3 世代では、スループット律速の大きな I/O で総スループットが下がることがあり、無効化を推奨（AW4） | — | 公式記載 | E-1 |
| フェイルオーバー時間 | 通常 60 秒未満。NFS と SMB のクライアントには透過的（AW5） | 通常 30 秒未満。フェイルバックも 30 秒未満（AW11） | 公式記載 | F 系 |
| フェイルオーバーの試験方法 | スループットキャパシティの変更。ファイルサーバーを順に入れ替える（AW2） | 同左（Multi-AZ）。Single-AZ はスループットキャパシティの変更中に数分間利用できない（AW12） | 公式記載 | F-1 |
| フェイルオーバーの契機 | アクティブなファイルサーバーの障害、スループットキャパシティの変更、計画メンテナンス、AZ 障害（Multi-AZ のみ）（AW5） | — | 公式記載 | F 系 |

## 6. 移行ツール

| 項目 | 内容 | 区分 | 検証 ID |
|---|---|---|---|
| DataSync が SMB 転送でコピーするもの | タイムスタンプ（アクセス・更新・作成）、所有者の SID、標準属性、NTFS の DACL、NTFS の SACL。対象の組み合わせに「FSx for ONTAP（SMB）」が含まれる。SMB 1.0 では SACL をコピーしない（AW13） | 公式記載 | A-7、A-9 |
| `SecurityDescriptorCopyFlags` | API リファレンスは「SMB と FSx for Windows の間、または FSx for Windows 同士の転送にだけ使われる」と書く（AW14）。AW13 は FSx for ONTAP（SMB）を含めており、2 つの文書が食い違っている | 公式記載の食い違い。A-17 で、FSx for ONTAP（SMB）への転送でも 3 つの値が効くことを確認した（2026-12-12） | A-17 |
| 共有の設定と共有 ACL | DataSync のコピー対象一覧に共有の設定はない（AW13） | 記載なし。推論として、データコピーとは別の作業になる | A-8 |
| Robocopy | 公式ドキュメントはまだ読んでいない | 未確認 | A-9 |
| DataSync のエージェント | FSx for Windows から FSx for ONTAP への転送は、エージェントなしで実行できた。DataSync は各ファイルシステムの優先サブネットに ENI を作り、ロケーションに付けたセキュリティグループで接続する | 動作確認（2026-12-12、A-17） | A-17 |
| DataSync の SMB の版 | FSx for ONTAP のロケーションで `SMB3` を指定するとマウントできず、`AUTOMATIC` で成功した（F-018） | 動作確認（2026-12-12） | A-17 |
| S3 Access Points による S3 API のコピー（`CopyObject`） | S3 Access Points を付けられるのは FSx for ONTAP と FSx for OpenZFS のボリュームだけ（`CreateAndAttachS3AccessPoint` の `Type` は `ONTAP` と `OPENZFS`、FSx for ONTAP のガイド「Accessing your data via Amazon S3 access points」）。FSx for Windows から読む手段にはならない | 公式記載（2026-12-12 に確認） | — |
| S3 Access Points のコピーで残るアクセス権 | NTFS のボリュームに `CopyObject` や `PutObject` で作ったファイルの所有者は、アクセスポイントに設定した Windows のユーザーになり、ACL は親フォルダーから継承される。S3 API でファイルごとの ACL は設定できない（Hub の測定、2026-12-09、ONTAP 9.19.1P4D3、東京）。元のファイルの所有者と DACL を保つ移行には使えない | 他の測定記録 | — |
| S3 Access Points の料金 | S3 Access Points 経由のアクセスには、S3 のリクエスト料金とデータ転送料金がかかる（FSx for ONTAP の料金ページ） | 公式記載 | — |

## 7. ライセンスと利用条件

| 項目 | 内容 | 区分 |
|---|---|---|
| FSLogix の利用資格 | Microsoft 365 E3/E5、AW3/AW5、F1/F3、Business、Windows 10 Enterprise E3/E5、Education AW3/AW5、RDS CAL、RDS SAL、Azure Virtual Desktop のユーザー単位アクセスライセンスのいずれか（MS1） | 公式記載 |
| Windows Server の同時セッション | 既定で管理用の 2 セッションまで。それ以上は RDS の導入とライセンス（CAL、または AWS License Manager のユーザー単位サブスクリプション）が必要（AW18、AW17） | 公式記載 |
| AWS の RDS ユーザー単位ライセンスの単価 | 月 10 USD／ユーザーという記述が re:Post の回答にある。AWS Marketplace の掲載ページでは確認していない | 未確認（Marketplace の掲載ページで確認する） |
| FSLogix の費用 | ダウンロードと利用資格の条件は MS1 のとおり。専用の課金はない | 公式記載 |
| Citrix | ライセンスと環境がない。RDS での結果を Citrix の互換性検証として扱わない | 実施不可（理由: 製品を利用できない） |

## 9. 全文検索の記録

`scripts/doc-fulltext-search.sh` の出力から、結論に使った行を抜き出します（全件は 記録（非公開））。PDF の合字（fi、fl）を正規化してから数えています。

| 文書 | FSLogix | CA 共有 | 永続ハンドル | Outlook | Citrix | VDI | DFS 名前空間・DFS-R | SMB 署名 |
|---|---|---|---|---|---|---|---|---|
| AWS FSx for ONTAP ユーザーガイド | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| AWS FSx for Windows ユーザーガイド | 0 | 13 | 0 | 0 | 0 | 0 | 35 | 0 |
| NetApp SMB のマニュアル（CLI） | 0 | 28 | 2 | 0 | 0 | 0 | 0 | 85 |
| NetApp SMB サーバー管理 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 6 |
| NetApp SMB サーバーの対応範囲 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 1 |
| NetApp SMB サーバーベースのサービス | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NetApp Hyper-V と SQL Server over SMB | 0 | 84 | 17 | 0 | 0 | 0 | 0 | 1 |

## 10. 出典一覧

取得日はすべて 2026-12-12。「更新日」はページに表示されていた日付です。

| ID | 出典 | 更新日・備考 |
|---|---|---|
| AW1 | [How Allcargo Gati Limited migrated VDI workloads to Amazon FSx for NetApp ONTAP and FSx for Windows File Server using AWS DataSync](https://aws.amazon.com/blogs/storage/how-allcargo-migrated-vdi-workload-to-amazon-fsx-using-aws-datasync/) | 画像 URL の日付 2025-10-09 |
| AW2 | [FSx for ONTAP ユーザーガイド（PDF）](https://docs.aws.amazon.com/pdfs/fsx/latest/ONTAPGuide/ONTAPGuide.pdf) | 最終更新 2026-05-01、786 ページ |
| AW3 | [FSx for Windows File Server ユーザーガイド（PDF）](https://docs.aws.amazon.com/pdfs/fsx/latest/WindowsGuide/WindowsGuide.pdf) と [FAQ](https://aws.amazon.com/fsx/windows/faqs/) | 最終更新 2025-09-30、500 ページ |
| AW4 | [FSx for ONTAP performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) | — |
| AW5 | [Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) | — |
| AW6 | [Accessing your FSx for ONTAP data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html) | — |
| AW7 | [Quotas（ONTAP）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) | — |
| AW8 | [Using DFS Namespaces（Windows）](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/using-dfs-namespaces.html) | — |
| AW9 | [You can't configure DFS-R on a Multi-AZ or Single-AZ 2 file system](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/dfs-r.html) | — |
| AW10 | [Creating, updating, removing file shares（Windows）](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-file-shares.html) | — |
| AW11 | [Availability and durability（Windows）](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/high-availability-multiAZ.html) | — |
| AW12 | [Managing throughput capacity（Windows）](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-throughput-capacity.html) | — |
| AW13 | [Understanding how DataSync handles file and object metadata](https://docs.aws.amazon.com/datasync/latest/userguide/metadata-copied.html) | — |
| AW14 | [DataSync Options（SecurityDescriptorCopyFlags）](https://docs.aws.amazon.com/sdk-for-cpp/latest/api/aws-cpp-sdk-datasync/html/class_aws_1_1_data_sync_1_1_model_1_1_options.html) | — |
| AW15 | [Use Amazon FSx for Windows File Server and FSLogix … on Amazon AppStream 2.0](https://aws.amazon.com/blogs/desktop-and-application-streaming/use-amazon-fsx-and-fslogix-to-optimize-application-settings-persistence-on-amazon-appstream-2-0/) | — |
| AW16 | [Optimize user experience in Amazon WorkSpaces across AWS Regions](https://aws.amazon.com/blogs/desktop-and-application-streaming/optimize-user-experience-in-amazon-workspaces-across-aws-regions/) | FSLogix Cloud Cache とファイルシステム |
| AW17 | [AWS launches user-based subscription of Microsoft Remote Desktop Services](https://aws.amazon.com/about-aws/whats-new/2024/11/aws-user-based-subscription-microsoft-remote-desktop-services/) | 2024-11-14 |
| AW18 | [RDS ライセンスの設定（re:Post Knowledge Center）](https://repost.aws/es/knowledge-center/ec2-remote-desktop-services-users) | — |
| MS1 | [Prerequisites for FSLogix](https://learn.microsoft.com/en-us/fslogix/overview-prerequisites) | 2026-03-30 |
| MS2 | [Types of Containers](https://learn.microsoft.com/en-us/fslogix/concepts-container-types) | 2026-03-30 |
| MS3 | [Container storage options](https://learn.microsoft.com/en-us/fslogix/concepts-container-storage-options) | 2026-05-20 |
| MS4 | [Configure SMB Storage Permissions](https://learn.microsoft.com/en-us/fslogix/how-to-configure-storage-permissions) | 2026-03-30 |
| MS5 | [Store FSLogix profile containers on Azure NetApp Files](https://learn.microsoft.com/en-us/fslogix/how-to-configure-profile-container-netapp) | 2026-03-30 |
| MS6 | [FSLogix FAQ](https://learn.microsoft.com/en-us/fslogix/overview-faq) | 2026-11-04 |
| MS7 | [Issues with long or failed sign-ins](https://learn.microsoft.com/en-us/fslogix/troubleshooting-long-failed-signin) | 2026-03-30 |
| MS8 | [Action required: Windows Kerberos hardening (RC4) may affect FSLogix profiles on SMB storage](https://techcommunity.microsoft.com/blog/fslogix-blog/action-required-windows-kerberos-hardening-rc4-may-affect-fslogix-profiles-on-sm/4506378) | 2026-03-27 |
| MS9 | [Storage FSLogix profile container Azure Virtual Desktop](https://learn.microsoft.com/en-us/azure/virtual-desktop/store-fslogix-profile) | 2026-05-25 |
| MS10 | [DFS Namespaces overview in Windows Server](https://learn.microsoft.com/en-us/windows-server/storage/dfs-namespaces/dfs-overview) | 2025-09-15 |
| MS11 | [Distributed File System (DFS) Replication](https://learn.microsoft.com/en-us/windows-server/storage/dfs-replication/dfsr-overview) | 2026-02-16 |
| MS12 | [Limits to using pst files over LAN and WAN links（KB 297019）](https://learn.microsoft.com/en-us/troubleshoot/outlook/data-files/limits-using-pst-files-over-lan-wan) | 2025-09-11 |
| MS13 | [Dealing with Outlook search in non-persistent RDS environments](https://learn.microsoft.com/en-us/microsoft-365-apps/deploy/rds-outlook-search) | 2025-12-09 |
| MS14 | [SMB security hardening in Windows Server and Windows Client](https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-security-hardening) | 2025-09-15。本文を取得して確認 |
| MS15 | [Deploy Microsoft 365 Apps by using Remote Desktop Services](https://learn.microsoft.com/en-us/microsoft-365-apps/deploy/deploy-microsoft-365-apps-remote-desktop-services) | 2025-12-09 |
| MS16 | [Overview of shared computer activation for Microsoft 365 Apps](https://learn.microsoft.com/en-us/microsoft-365-apps/licensing-activation/overview-shared-computer-activation) | 2026-11-30 |
| MS17 | [Windows Server end of support and Microsoft 365 Apps](https://learn.microsoft.com/en-us/microsoft-365-apps/end-of-support/windows-server-support) | 2026-12-02。本文を取得して確認 |
| MS18 | [Azure NetApp Files の CA 共有の対象用途（azure-docs の include）](https://github.com/MicrosoftDocs/azure-docs/blob/main/articles/azure-netapp-files/includes/smb-continuous-availability.md) | 2025-06-23 |
| MS19 | [Control SMB signing behavior](https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-signing) | 2025-09-15。本文を取得して確認 |
| MS21 | [Try or buy a Microsoft 365 for business subscription](https://learn.microsoft.com/en-us/microsoft-365/commerce/try-or-buy-microsoft-365?view=o365-worldwide) | 2026-12-11。本文（試用に関する節）を取得して確認 |
| MS22 | [Welcome to the Microsoft 365 Developer Program](https://learn.microsoft.com/en-us/office/developer-program/microsoft-365-developer-program) と、[Microsoft 365 Personal installation fails on Windows Server 2025 with AppV error（Microsoft Q&A）](https://learn.microsoft.com/en-us/answers/questions/5816823/microsoft-365-personal-installation-fails-on-windo) | 前者は 2026-09-08、本文を取得して確認。後者は検索結果の抜粋のみで、利用者の報告であり公式の記載ではない |
| MS23 | [Microsoft Online Subscription Trial Agreement](https://www.microsoft.com/en-us/microsoft-365/legal/docid20) | 最終更新 2017 年 8 月。本文を取得して確認 |
| MS24 | [Commercial End User Trial Agreement](https://learn.microsoft.com/en-us/legal/microsoft-365/in-app-trials-terms-of-service) | 2026-09-18。本文を取得して確認 |
| NA1 | [What are SMB Continuous Availability (CA) Shares（NetApp KB）](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/What_are_SMB_Continuous_Availability_CA_Shares) | 日本語版の最終更新 2026-08-06 |
| NA2 | [Supported ONTAP SMB versions and functionality](https://docs.netapp.com/us-en/ontap/smb-admin/supported-versions-functionality-concept.html) | — |
| NA3 | [Configure SMB Multichannel for performance and redundancy](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/configure-smb-multichannel-performance-task.html) | — |
| NA4 | [Manage SMB with the CLI（PDF）](https://docs.netapp.com/us-en/ontap/pdfs/sidebar/Manage_SMB_with_the_CLI.pdf) | 検索結果の記載では 2026-11-24 生成 |
| NA5 | [SMB server support（PDF、Unsupported Windows features）](https://docs.netapp.com/us-en/ontap/pdfs/sidebar/SMB_server_support.pdf) | — |
| NA6 | [Users Unable to See Files on CIFS/SMB Share After Migration to NetApp ONTAP（KB）](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/Users_Unable_to_See_Files_on_CIFS_SMB_Share_After_Migration_to_NetApp_ONTAP) | 症状のみ、原因の記述なし |
| NA7 | [CIFS share inaccessible via DFS（KB）](https://kb.netapp.com/on-prem/ontap/da/NAS/NAS-KBs/CIFS_share_inaccessible_via_DFS) | 症状のみ |
| NA8 | [Improve client response time with SMB automatic node referrals（Auto Location）](https://docs.netapp.com/us-en/ontap/smb-admin/improve-client-response-node-referrals-concept.html) | — |

## 11. この調査の抜け

- MS14 と MS19 は、Windows Server 2025 の受信署名の扱いが違います（MS14 は送信と受信の両方、MS19 は送信のみ）。検証の接続は送信なので結果に影響しませんが、どちらが正しいかは確認していません。
- NetApp の Interoperability Matrix Tool は画面操作が必要で、FSLogix や Windows Server 2025 の対応欄は確認していません。

## 12. 他リポジトリの記録（読んだもの）

Hub（fsxn-adoption-playbook）の[検証記録の所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/4fc6302e0d4ba7ab860494afc8138c9db82806ba/docs/ja/reference/verification-evidence-locator.md)と姉妹リポジトリの検索（`spoke_search.py`、14 リポジトリ、各リポジトリの `origin/main` のコミット済み内容）を引いたうえで、次の 2 つを読みました。検索語は FSLogix、DFS、Citrix、Outlook、multichannel、continuous availability、persistent handle、VDI、Kerberos、RC4、`msDS-SupportedEncryptionTypes`、SMB signing、Witness、`advertised-enc-types`、`is-aes-encryption-enabled` です。

<!-- spoke-checked: protocol -->

| リポジトリとファイル | 記録している内容 | この検証での扱い |
|---|---|---|
| S3-Burst-on-ONTAP-Files の `docs/ja/verification-status.md` と `docs/ja/verification/perf-matrix-results.md`（コミット 85b5ce0） | FSx for ONTAP の SMB Multichannel について、既定の無効、有効化が新規接続にのみ及ぶこと、4 チャネル、1 MiB 逐次読みの倍率を、2026-09-05 と 09-06 に測定。1 フローの上限が 500〜590 MB/s の範囲に入ることも測定 | 再測定しない。E-3 では、この検証の構成で Multichannel が有効になっていることの確認と、性能比較の前提としての記録にとどめる |
| FSx-for-ONTAP-App-Modernization-Patterns の `docs/ja/stage-0-smb-ntfs.md` と `docs/ja/stage-1-multiprotocol.md`（コミット f28e0f9） | 第 1 世代 Single-AZ（1,024 GiB、128 MBps）、ONTAP 9.19.1P2 と P3、AWS Managed Microsoft AD（Standard）に参加した SVM で、NTFS ボリュームへの SMB 読み書き、NTFS ACL（modify と read・書き込み拒否）、SHA-256 の一致、Windows Server 2022 クライアントからの接続を、各 1 回測定。CIFS 共有とドメイン参加の状態は ONTAP REST で確認 | A-6（AD 認証）と A-7（NTFS ACL）の基本動作は、第 1 世代で既に動いた記録がある。この検証は第 2 世代 Multi-AZ で同じ操作を行い、差分があるときだけ所見にする |

どちらの記録も、CA 共有、永続ハンドル、Kerberos の暗号化タイプ、SMB 署名、FSLogix、DFS を扱っていません。
