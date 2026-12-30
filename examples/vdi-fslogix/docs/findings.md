# 課題の整理

FSx for ONTAP と FSx for Windows File Server を同じ条件で動かす中で見つけた課題です。F-001〜F-010 は試験の前に行った文書の調査で、その後の実機の結果は[テストマトリクス](test-matrix.md)と[最終報告](final-report.md)を正とします。F-011 以降は、構築と試験の中で見つけたものです。各課題の実行ログは、アカウントのリソース ID を含むため公開していません。

## 区分

| 区分 | 内容 |
|---|---|
| A | 設定・設計の問題（こちらの設定の誤り） |
| B | ドキュメント不足 |
| C | 正式なサポート範囲が不明 |
| D | 再現可能な製品不具合の疑い |
| E | 機能改善要望 |
| F | 性能・費用の改善余地 |

製品不具合（D）と判断する前に、設定の誤り（A）と既知の制限を確認します。この時点で D の課題はありません。

## 一覧

| ID | 区分 | タイトル | 対象 |
|---|---|---|---|
| F-001 | C | FSx for ONTAP を FSLogix のコンテナーの保存先にする構成のサポート範囲が、どの文書にもない | FSx for ONTAP |
| F-002 | C | CA 共有を FSx for ONTAP の FSLogix 用の共有に付けてよいかが、文書にない | FSx for ONTAP |
| F-003 | B | FSx for ONTAP のガイドに SMB Multichannel の設定手順がない | FSx for ONTAP |
| F-004 | B | DataSync の `SecurityDescriptorCopyFlags` の対象範囲が、2 つの文書で食い違っている | DataSync、FSx for ONTAP |
| F-005 | B | FSx for ONTAP のガイドに、DFS の名前空間のターゲットとして使う場合と DFS-R の扱いの記載がない | FSx for ONTAP |
| F-007 | C | Kerberos の暗号化タイプ（2026 年 4 月の Windows の既定変更）に対する両サービスの既定値が、AWS の文書にない | FSx for ONTAP、FSx for Windows |
| F-008 | C | Windows Server 2025 の SMB 署名の既定（要求）に対する両サービスの扱いが、AWS の文書にない | FSx for ONTAP、FSx for Windows |
| F-009 | B | 第 2 世代の容量プールの単価が、Price List API に独立した行としてない | FSx for ONTAP |
| F-010 | E | フェイルオーバーの試験に、構成を変えずに実行できる操作がほしい | FSx for ONTAP、FSx for Windows |

## F-001 FSLogix の保存先としてのサポート範囲

- **区分**: C。対象は FSx for ONTAP（FSx for Windows のガイドも同じ）。
- **構成情報**: 文書の調査のため、構成によらない。
- **再現手順**: `scripts/doc-fulltext-search.sh` を実行して、各文書の FSLogix の件数を数える。
- **期待結果**: ガイドに、FSLogix の保存先として使えるか、使うときの前提（AD への参加、CA 共有の要否、Multichannel）が書かれている。
- **実際の結果**: FSx for ONTAP ユーザーガイド 0 件、FSx for Windows ユーザーガイド 0 件、NetApp の SMB 文書 5 件すべて 0 件。Microsoft は、手順書を持つ NetApp 系ストレージが Azure NetApp Files だけ。FSx for Windows と FSLogix の手順は AWS ブログに 2 本ある。
- **関連ドキュメント**: [サポート範囲の整理](supportability-matrix.md)の AW2、AW3、AW15、AW16、MS3、MS5、NA1。
- **原因の仮説**: AWS は SMB の汎用提供として扱い、アプリケーション別の対応を文書化していない。仮説であり、確認はしていない。
- **未確認事項**: 実機で B-1〜B-8 が動くか。AWS がサポートする構成として扱うか。

## F-002 CA 共有の扱い

- **区分**: C。対象は FSx for ONTAP。
- **構成情報**: 共有 `profiles_ca`（CA あり）と `profiles`（CA なし）。
- **再現手順**: 文書の全文検索。B-9 と B-10 で、CA の有無による再接続とフェイルオーバーの挙動を比較する。
- **期待結果**: FSx for ONTAP の文書に、CA 共有の対象用途と、FSLogix に付けてよいかが書かれている。
- **実際の結果**: ONTAP ガイドの CA 共有は 0 件（ワークグループモードで CA 共有が非対応という記述だけ）。NetApp の KB は、ONTAP の CA 共有を Hyper-V over SMB、SQL Server over SMB、ANF 上の FSLogix に限定し、汎用の共有に付けると性能面の問題が出うるとする。Microsoft は ANF で FSLogix に CA を推奨している。
- **関連ドキュメント**: NA1、MS5、MS18、AW2。
- **原因の仮説**: KB の「ANF 上の FSLogix」という記述が、FSx for ONTAP を含むのか、ANF だけを指すのかが決まっていない。
- **未確認事項**: FSx for ONTAP で FSLogix に CA を付けた場合の NetApp と AWS のサポートの扱い。実機の挙動。

## F-003 SMB Multichannel の設定手順

- **区分**: B。対象は FSx for ONTAP。
- **構成情報**: 第 2 世代 Multi-AZ。
- **再現手順**: 文書の確認。Z-3 で、新しい SVM の `is-multichannel-enabled` を読み、有効にして新規接続で反映されることを確認する。
- **期待結果**: ガイドに、手順、必要な権限（advanced）、既存の接続には反映されないこと、既定が無効であることが書かれている。
- **実際の結果**: 性能のページに「設定できる」とあり、手順は NetApp の文書へのリンクだけ。他の測定記録（S3-Burst-on-ONTAP-Files）は、新規 SVM では既定で無効であること、有効化が新規接続にのみ及ぶことを測っている。
- **関連ドキュメント**: AW4、NA3。
- **原因の仮説**: ONTAP の仕様を NetApp の文書に委ねている。
- **未確認事項**: `fsxadmin` で advanced の操作が必要な範囲。第 2 世代 Multi-AZ での既定値。

## F-004 DataSync の `SecurityDescriptorCopyFlags`

- **区分**: B。対象は DataSync と FSx for ONTAP。
- **構成情報**: FSx for Windows から FSx for ONTAP への SMB 転送。
- **再現手順**: A-17。3 つの値（`OWNER_DACL`、`OWNER_DACL_SACL`、`NONE`）でタスクを実行し、所有者と ACL を比較する。
- **期待結果**: メタデータの文書（AW13）のとおり、FSx for ONTAP（SMB）への転送で所有者、DACL、SACL がコピーされる。
- **実際の結果**: AW13 は対象に FSx for ONTAP（SMB）を含める。AW14（API リファレンス）は、この値が使われるのは SMB と FSx for Windows の間、または FSx for Windows 同士の転送だけと書いている。
- **実機の結果**（2026-12-12、A-17、各 1 回、1,101 件）: FSx for ONTAP（SMB）を転送先にしたタスクで、3 つの値はどれも効いた。`NONE` は所有者が `BUILTIN\Administrators`、DACL が継承した Everyone に変わり、SACL はコピーされなかった。`OWNER_DACL` は所有者と DACL（明示の拒否、継承の無効化、CREATOR OWNER を含む）を保ち、SACL だけコピーしなかった。`OWNER_DACL_SACL` はすべて保った。属性と作成・更新の時刻は 3 つとも保たれた。AW13 の記述どおりで、AW14 の「FSx for Windows との間だけ」という記述とは合わない。
- **関連ドキュメント**: AW13、AW14。
- **原因の仮説**: API リファレンスの記述が、FSx for ONTAP の SMB 対応より前の内容のまま残っている。確認していない。
- **未確認事項**: なし（FSx for Windows を転送元にした組み合わせについて）。
- **要望**: API リファレンスの対象範囲の記述を直す依頼を、2026-12-29 に AWS へ出した。

## F-005 DFS の名前空間と DFS-R の扱い

- **区分**: B。対象は FSx for ONTAP。
- **構成情報**: ドメイン型の名前空間。フォルダーターゲットに ONTAP の共有。
- **再現手順**: A-2、A-3、A-16。
- **期待結果**: FSx for Windows のガイドと同様に、DFS の名前空間のターゲットとして使う手順と、DFS-R の可否が書かれている。
- **実際の結果**: FSx for Windows のガイドには DFS の記載が 35 行あり、Multi-AZ と Single-AZ 2 で DFS-R が使えないと明記している。FSx for ONTAP のガイドは 0 行。NetApp の KB が、ONTAP の共有を DFS ターゲットにする構成を前提にしている（NA6、NA7）。
- **関連ドキュメント**: AW8、AW9、NA6、NA7。
- **公開文書の記載**（2026-12-29 に確認）: AWS Prescriptive Guidance の [Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html) は、FSx for Windows と FSx for ONTAP が、Multi-AZ と Single-AZ の両方で DFS 名前空間に対応すると書いている。DFS-R に対応するのは FSx for Windows の Single-AZ 1 だけと書いている。FSx for ONTAP のユーザーガイドには、どちらの記載もない。
- **原因の仮説**: ONTAP の共有は標準の SMB 共有なので、DFS のターゲットにできると扱われ、ユーザーガイドに個別の記載がない。
- **要望**: FSx for ONTAP のユーザーガイドに DFS 名前空間と DFS-R の扱いを載せる依頼を、2026-12-29 に AWS へ出した。
- **未確認事項**: 移行後に一部のユーザーからフォルダーが見えなくなった事例（NA6）の原因。属性（Hidden、System）が移行ツールで付くか。
- **実機の結果**（2026-12-13、A-16）: FSx for ONTAP の SVM のコンピューターアカウントを DFS-R のレプリケーショングループに追加すると、「The member is running a down level operating system」で失敗した。SVM に DFSR サービスはない。FSx for Windows（Multi-AZ）は「The RPC server is unavailable」で失敗した（2026-12-12）。両サービスとも、DFS-R のメンバーにはできない。

## F-007 Kerberos の暗号化タイプ

- **区分**: C（仮）。実機で値を読み取ってから確定する。対象は FSx for ONTAP と FSx for Windows。
- **構成情報**: SVM `svmval01` と FSx for Windows のコンピューターオブジェクト。
- **再現手順**: Z-1。
- **期待結果**: AWS の文書に、各サービスが AD に登録する暗号化タイプと、2026 年 4 月の Windows の既定変更の影響が書かれている。
- **実際の結果**: ONTAP ガイドは、サービスアカウントに `msDS-SupportedEncryptionTypes` の設定権限を求める記述（2 行）だけ。RC4、AES の既定値の記載は 0 件。NetApp の文書は、ONTAP 9.13.1 以降は AES が既定で有効と書く一方、同じ文書内に「SMB サーバー作成時は AES が既定で無効」という段落が残っている。
- **関連ドキュメント**: MS8、NA4、AW2。
- **原因の仮説**: 未確認。実機の値を読んでから書く。
- **未確認事項**: 両サービスの実際の値。

## F-008 SMB 署名

- **区分**: C（仮）。対象は FSx for ONTAP と FSx for Windows。
- **構成情報**: Windows Server 2025 のクライアント、既定の設定。
- **再現手順**: Z-2、E-7。
- **期待結果**: AWS の文書に、署名を要求するクライアントとの接続と、性能への影響が書かれている。
- **実際の結果**: 両ガイドで SMB 署名は 0 件。Microsoft は、Windows Server 2025 が送信 SMB 署名を既定で要求し、署名に対応しないサードパーティのサーバーには `STATUS_INVALID_SIGNATURE` で接続できないと書いている（MS19）。
- **関連ドキュメント**: MS14、MS19、NA4。
- **原因の仮説**: 未確認。
- **未確認事項**: 署名の有無での接続と性能。

## F-009 第 2 世代の容量プールの単価

- **区分**: B。対象は FSx for ONTAP の料金情報。
- **構成情報**: Tokyo、Price List API の `AmazonFSx`。
- **再現手順**: `aws pricing get-products --service-code AmazonFSx --filters Type=TERM_MATCH,Field=regionCode,Value=ap-northeast-1` を実行し、`usagetype` の `CPoolStd` を含む行を調べる。
- **期待結果**: 第 2 世代 Multi-AZ と Single-AZ の容量プールの行がある。
- **実際の結果**: 第 2 世代の SSD、スループット、IOPS の行はあるが、容量プールの行は第 1 世代の行（`MAZ`、`SAZ_2N`）しかない。
- **関連ドキュメント**: AWS の料金ページと、[請求と使用状況レポートのページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/FSxONTAP-Billing.html)。後者は、容量プールの保管の使用タイプを「第 1、第 2、第 3 世代の Single-AZ（または Multi-AZ）」に共通と書き、リクエストの使用タイプも世代を分けずに載せている（2026-12-29 に確認）。
- **原因**: 容量プールの行は世代に共通で、世代ごとの行がない（上の文書の記載）。
- **未確認事項**: なし。第 2 世代の請求での使用タイプは、この検証では請求書と突き合わせていない。
- **要望**: Price List か料金ページに、この適用関係を載せる要望を 2026-12-29 に AWS へ出した。

## F-010 フェイルオーバーの試験操作

- **区分**: E（仮）。対象は FSx for ONTAP と FSx for Windows。
- **構成情報**: Multi-AZ。
- **再現手順**: F-1、F-2。文書にある試験の方法（スループットキャパシティの変更）を実行する。
- **期待結果**: 構成と課金を変えずに、フェイルオーバーを起こせる操作がある。
- **実際の結果**: 両ガイドが示す試験方法は、スループットキャパシティの変更だけ。変更には、構成の変更と、変更後の容量での課金が伴う。
- **関連ドキュメント**: AW2、AW3。
- **ほかの試験手段の調査**（2026-12-29）: FSx for ONTAP と FSx for Windows に共通の [API の操作一覧](https://docs.aws.amazon.com/fsx/latest/APIReference/API_Operations.html)に、フェイルオーバーを起こす操作はない。AWS Fault Injection Service の[アクションの一覧](https://docs.aws.amazon.com/fis/latest/userguide/fis-actions-reference.html)にも、FSx for ONTAP と FSx for Windows を対象にするアクションはない。AWS Fault Injection Service で AZ をまたぐ通信を拒否しても、フェイルオーバーは起きなかった（[CA の共有に FSLogix のコンテナーを置く試験](../../../docs/ja/domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md)、2026-12-27、1 回）。
- **原因の仮説**: なし（操作が用意されていない）。
- **未確認事項**: 同じ値への変更が受け付けられるか。
- **要望**: 構成を変えずにフェイルオーバーとフェイルバックを起こす操作の要望を、両サービスについて 2026-12-29 に AWS へ出した。

## F-011 FSx for Windows の `New-FSxSmbShare` と非対話の実行

- **区分**: C。対象は FSx for Windows のリモート管理用 PowerShell エンドポイント（`FSxRemoteAdmin`）。
- **構成情報**: Tokyo、Multi-AZ（第 1 世代）、256 MBps。実行元は Windows Server 2025 の管理用 EC2 で、SSM Run Command（`AWS-RunPowerShellScript`）から実行した。
- **再現手順**: `Invoke-Command -ConfigurationName FSxRemoteAdmin -ScriptBlock { New-FSxSmbShare -Name ... -Path ... }` を、`-Credential` を付けずに SSM Run Command から実行する。
- **期待結果**: 共有が作成される。
- **実際の結果**: 「Windows PowerShell is in NonInteractive mode. Read and Prompt functionality is not available.」で失敗した。`-Confirm:$false` を付けても同じだった。`-Force` はパラメータとして存在しない。`-Credential $Using:cred` を渡すと 6 共有すべてが作成できた（2026-12-12、1 回）。エンドポイントは制限付きの言語モードで、`Get-Help -Full`／`-Parameter` も使えなかった。
- **関連ドキュメント**: AWS「Managing file shares」の「Passing credentials to New-FSxSmbShare」節（<https://docs.aws.amazon.com/fsx/latest/WindowsGuide/managing-file-shares.html）。資格情報を渡す方法は書かれているが、渡さないと非対話の実行が失敗することは書かれていない。>
- **原因の仮説**: `New-FSxSmbShare` が、フォルダーの権限を設定するための資格情報を対話で求める。確認していない。
- **未確認事項**: `-Credential` を渡さないときに何の目的で資格情報を求めるのか。

## F-012 Windows Server 2025 の AMI と AWS CLI

- **区分**: C。対象は EC2 の Windows Server 2025 AMI（Tokyo、2026-12-12 時点の SSM パラメータが指す最新版）。
- **構成情報**: Tokyo、`/aws/service/ami-windows-latest/Windows_Server-2025-English-Full-Base`。
- **再現手順**: UserData の中で `aws secretsmanager get-secret-value` を呼ぶ。
- **期待結果**: シークレットを取得してドメインに参加する。
- **実際の結果**: `aws` コマンドが存在せず、UserData が途中で止まった。AWS Tools for PowerShell は入っていて、`Get-SECSecretValue` に置き換えると 7 台すべてがドメインに参加した。
- **関連ドキュメント**: なし。
- **原因の仮説**: AMI に AWS CLI が同梱されていない。AMI の内容一覧は確認していない。
- **未確認事項**: 同梱されるツールの公式な一覧。

## F-013 FSx for Windows の新規共有の共有レベルのアクセス権

- **区分**: C。対象は FSx for Windows の `New-FSxSmbShare`。
- **構成情報**: Tokyo、Multi-AZ（第 1 世代）、256 MBps。
- **再現手順**: `New-FSxSmbShare -Name profiles -Path D:\share\profiles -Credential ...` で共有を作り、`Get-FSxSmbShareAccess -Name profiles` を実行する。
- **期待結果**: 既定の共有 `share` と同じ `Everyone` のフルコントロール。
- **実際の結果**: 新規の共有は `Everyone` の Read（AccessRight 2）だった。既定の `share` は Full（0）。この状態では、Admin を `AWS Delegated FSx Administrators` に入れても、SMB 経由で NTFS ACL を変更できなかった（icacls が Access is denied）。`Grant-FSxSmbShareAccess -AccountName Everyone -AccessRight Full -Force` の後に変更できた（2026-12-12、1 回）。FSx for ONTAP の新規 CIFS 共有は `Everyone` のフルコントロールで作られた。
- **関連ドキュメント**: AWS「Managing file shares」。新規共有の共有レベルの既定値の記載は見つけていない（同ページを全文で確認、2026-12-12）。
- **原因の仮説**: `New-FSxSmbShare` が Windows の `New-SmbShare` と同じ既定値（`Everyone` の読み取り）を使う。確認していない。
- **未確認事項**: 既定値の公式な記載。
- **試験条件への影響**: 両サービスを NTFS ACL だけで制御する条件にそろえるため、FSx for Windows の 6 共有すべてを `Everyone` のフルコントロールに変更した。管理用ユーザー Admin は、FSx for Windows の NTFS ACL を変更するため `AWS Delegated FSx Administrators` に追加した。

## F-014 FSLogix の文書にある Kerberos の暗号化タイプの注意

- **区分**: B。対象は両サービスの SMB 認証。
- **構成情報**: FSx for ONTAP の CIFS サーバーは `advertised_kdc_encryptions` に aes_256、aes_128、rc4、des を持つ（構築時の既定値、記録（非公開））。
- **再現手順**: Z-1 で両サービスのコンピューターオブジェクトの `msDS-SupportedEncryptionTypes` と、クライアントの `klist` を記録する。
- **期待結果**: AES のチケットで接続する。
- **実際の結果**: 未実施。Microsoft の FSLogix の文書（「Configure SMB Storage Permissions」、2026-03-30 更新）は、2026 年 4 月の Windows Server の更新で Kerberos の既定の暗号化タイプが RC4 から AES-SHA1 に変わり、移行していない共有では FSLogix のコンテナーにアクセスできなくなる場合があると書いている。
- **関連ドキュメント**: <https://learn.microsoft.com/en-us/fslogix/how-to-configure-storage-permissions>
- **原因の仮説**: なし。
- **未確認事項**: 両サービスのコンピューターオブジェクトの暗号化タイプ。

## F-015 SMB の暗号化と署名の既定値の違い

- **区分**: C。対象は両サービスの SMB サーバーの既定値。
- **構成情報**: Tokyo、両サービスとも Multi-AZ（第 1 世代）、256 MBps。クライアントは Windows Server 2025（既定の SMB クライアント設定）。
- **再現手順**: 既定のまま両サービスに接続し、`Get-SmbConnection` の Signed と Encrypted、FSx for Windows の `Get-FSxSmbServerConfiguration`、ONTAP の `/api/protocols/cifs/services` の `security` を読む。
- **期待結果**: 両サービスで同じ保護の状態。
- **実際の結果**: FSx for Windows はサーバーの `EncryptData`=True が既定で、接続は暗号化された。ONTAP は `smb_encryption`=false、`smb_signing`=false が既定で、クライアントの署名要求により署名だけが付いた（2026-12-12、2 台で各 1 回）。
- **関連ドキュメント**: AWS「Encryption in transit」（FSx for Windows）と NetApp の SMB 暗号化の文書。どちらも E-6 の前に全文で読む。
- **原因の仮説**: なし（設定値の違い）。
- **未確認事項**: 暗号化と署名が性能に与える差（E-6、E-7）。
- **試験条件への影響**: 既定のままの性能比較は、暗号化ありと署名ありの比較になる。E-4 の基準の条件をどちらにそろえるかを、E 系の前に決める。

## F-016 第 1 世代の FSx for ONTAP と、東京リージョンの転送中の暗号化

- **区分**: B。対象は FSx for ONTAP の転送中の暗号化。
- **構成情報**: Tokyo、第 1 世代 Multi-AZ。クライアントは同じ VPC の EC2（m6i、m6in）。
- **再現手順**: AWS の文書「Encrypting data in transit」（FSx for ONTAP）の、Nitro による暗号化の対応表を読む。
- **期待結果**: 保存時の暗号化と同じく、転送中も追加の設定なしで暗号化される。
- **実際の結果**: 保存時は、両サービスとも KMS の鍵で暗号化される（文書。この検証の 2 つのファイルシステムは、どちらも AWS 管理キー `alias/aws/fsx` を使う）。転送中については、Nitro による自動の暗号化の対応表で、第 1 世代のリージョンの一覧に東京が入っていない（2026-12-12 に本文を読んだ）。第 2・第 3 世代は、提供されるすべてのリージョンで対応すると書かれている。そのため、東京の第 1 世代では、SMB の暗号化（または Kerberos、IPsec）を設定しない限り、クライアントと SVM の間の SMB は暗号化されない（AZ 間の通信は AWS が暗号化すると文書にある）。
- **関連ドキュメント**: <https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/encryption-in-transit.html> 、<https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/encryption-at-rest.html>
- **原因の仮説**: なし（文書の記載）。
- **未確認事項**: Nitro による暗号化の有無を、クライアント側から観測する方法。
- **試験条件への影響**: 案 a（両サービスで SMB の暗号化を要求）の根拠の 1 つ。第 2 世代で同じ比較をする場合は、Nitro による暗号化が加わるため、条件を分けて書く。

## F-017 DFS のフォルダーターゲットの切り替えで起きること

- **区分**: E（運用の知見）。対象は DFS 名前空間（ドメイン型）と、両サービスの共有。
- **構成情報**: Tokyo。名前空間サーバー 2 台（Windows Server 2025）。ルートとフォルダーの TTL は 300 秒（既定）。クライアントは rdsh01、rdsh02（SYSTEM）。
- **再現手順**: `scripts/remote/checks/a3-seed.ps1` → `a3-client-start.ps1`（rdsh02）→ `a3-switch.ps1`（`To=ontap`）→ `a11-fresh-client.ps1`（rdsh01）→ 約 5 分後に `a3-collect.ps1` → `a3-switch.ps1`（`To=windows`）→ `a3-collect.ps1`。
- **期待結果**: 新しいターゲットへ移り、データの欠落がない。
- **実際の結果**（2026-12-12、各 1 回）:
  1. 参照キャッシュを持つクライアントは、キャッシュの期限まで旧ターゲットを使い続けた。切り替えから 4 分 29 秒、切り戻しから 3 分 28 秒（どちらも TTL 300 秒の範囲）。キャッシュを消したクライアントは 11 秒で移った。
  2. 開いたままのファイルへの書き込みは、旧ターゲットが Offline になった後も旧ターゲットに続いた。
  3. データのコピーの後に旧ターゲットで作られたフォルダーは新ターゲットになく、そこへの書き込みは失敗した（約 5 分で 60 回）。
  4. Hidden と System の属性は、robocopy（`/COPY:DAT /DCOPY:DAT`）のコピーで両サービスとも保たれ、DFS 経由の一覧で欠落はなかった。
  5. 2026-12-29（1 回、利用者のセッション、TTL 300 秒）: ターゲットを FSx for Windows から FSx for ONTAP へ切り替えた後、新しく作ったファイルは、切り替えの 15 秒後と、サインアウトして入り直した後（切り替えの 2 分 45 秒後）も旧ターゲットに書かれた。切り替えの 8 分 31 秒後には新ターゲットに書かれた。サインアウトと再サインインでは、書き込み先は変わらなかった。
- **関連ドキュメント**: Microsoft の DFS 名前空間の文書（参照と TTL）。NetApp の KB（NA6、Hidden／System 属性の欠落）。
- **原因の仮説**: 1 と 2 は DFS のクライアントの仕様（参照キャッシュと、開いたハンドルは接続先を変えない）。3 は DFS がデータを複製しないことによる。
- **未確認事項**: TTL を短くしたときの移行時間。ONTAP の DFS 関連のオプション（NA4）の影響。ユーザーのセッションでの、旧ターゲットから移るまでの正確な時間（2026-12-29 は 2 分 45 秒から 8 分 31 秒の間までしか絞れていない）。
- **移行の手順への反映**: 切り替えの数日前に、フォルダーの TTL を短くする（`Set-DfsnFolder -TimeToLiveSec`）。切り替えの直前に書き込みを止め（共有を読み取り専用にする、利用者をサインアウトさせる）、差分のコピーを取ってから切り替える。旧ターゲットは削除せず Offline にして残し、切り戻しは状態の変更 1 回で行う。切り替えの後、旧ターゲットに書き込みが残っていないかを確かめる（開いたままのファイルは旧ターゲットに書き続ける）。

## F-018 DataSync の FSx for ONTAP のロケーションで SMB の版を `SMB3` に固定したときのマウントの失敗

- **区分**: C。対象は DataSync と FSx for ONTAP。
- **構成情報**: Tokyo、FSx for ONTAP 第 1 世代 Multi-AZ、ONTAP 9.19.1P4D3。SVM は AD 参加、`smb2_enabled`、`smb3_enabled`、`smb31_enabled` がすべて true（`/api/private/cli/vserver/cifs/options`）。DataSync はエージェントなし（FSx for Windows から FSx for ONTAP）。
- **再現手順**: `create-location-fsx-ontap` で `Protocol.SMB.MountOptions.Version=SMB3` を指定し、タスクを実行する。
- **期待結果**: SVM は SMB 3.0 に対応しているので、マウントできる。
- **実際の結果**: 3 つのタスクとも `SyncTaskErrorLocationNotAdded`、「mount error(95): Operation not supported」で失敗した（2026-12-12）。SVM の SMB 暗号化の必須を外しても、コピー先のフォルダーを先に作っても、同じだった。`Version=AUTOMATIC` に変えると、暗号化を必須にした状態のまま 3 つとも成功した。
- **関連ドキュメント**: DataSync の `SmbMountOptions`。`AUTOMATIC` は 2.1〜3.1.1 で交渉する推奨値、`SMB3` は 3.0.2 だけに絞る値で、サーバーが対応しない版を選ぶと Operation Not Supported になる場合がある、と書かれている。
- **原因の仮説**: SVM が 3.0.2 の交渉に応じない、または DataSync の 3.0.2 の指定と SVM の組み合わせに問題がある。確認していない。
- **未確認事項**: SVM 側で 3.0.2 の接続が拒否された理由（EMS にイベントはなかった）。`SMB2` の指定での挙動。
- **手順への反映**: `scripts/datasync-a17.sh` はロケーションを `AUTOMATIC` で作る。`SMB3` を指定する理由がなければ、既定の `AUTOMATIC` のままにする。

## F-019 サーバー名の別名で UNC を保つときの認証と DNS

- **区分**: E（運用の知見）。対象は両サービスの別名と AWS Managed Microsoft AD。
- **構成情報**: Tokyo。FSx for Windows の DNS エイリアス、FSx for ONTAP の NetBIOS エイリアス、CNAME、ドメインコントローラー 2 台。クライアントは Windows Server 2025（SYSTEM）。
- **再現手順**: `aws fsx associate-file-system-aliases` → `scripts/remote/checks/a4-aliases.ps1`（SPN なし）→ `a4-alias-access.ps1` → `a4-aliases.ps1`（`Spn=add`）→ 別名に初めてアクセスするクライアントで `a4-alias-access.ps1`。
- **期待結果**: 別名で両サービスにアクセスでき、SPN を付けると Kerberos になる。
- **実際の結果**（2026-12-12、各 1 回）:
  1. SPN がないと、両サービスとも別名でアクセスでき、認証は NTLM だった（別名の Kerberos チケットがない）。NTLM を制限しているドメインでは、この段階で失敗すると考えられる（試していない）。
  2. SPN を付けると、新しいセッションは両サービスとも Kerberos になった。既存のセッションは NTLM のまま使われ続けた。
  3. CNAME はドメインコントローラー 1 台に作られ、もう 1 台に届くまで約 4 分かかった。その間、そちらに問い合わせるクライアントは名前を解決できなかった（System error 67）。
  4. AWS Managed AD のドメインコントローラーは WinRM（CIM）での DNS の操作を受け付けず、`dnscmd`（RPC）で操作できた。
- **関連ドキュメント**: AWS「Accessing data using DNS aliases」「Cutting over operations to Amazon FSx for Windows File Server」（SPN の手順）。Microsoft は、署名の効果を保つため CNAME と IP アドレスでの接続を推奨していない（MS19）。この検証の接続は SMB の暗号化を使っている。
- **原因の仮説**: 1、2 は Kerberos の仕様（SPN がない名前にはチケットが発行されない）。3 は AD 統合ゾーンの複製の間隔。
- **未確認事項**: NTLM を制限した場合の挙動。FSx for ONTAP の NetBIOS エイリアスで、短い名前の解決に CNAME 以外（NetBIOS の名前解決サービス、DNS の検索サフィックス）が要る環境。
- **移行の手順への反映**: 別名、CNAME、SPN は切り替えの数日前に作り、すべてのドメインコントローラーで名前が解決できることを `Resolve-DnsName -Server <各 DC>` で確かめる。旧サーバーの SPN は、新しい側に付ける前に外す（1 つの SPN は 1 つのオブジェクトにしか付けられない、AWS の文書）。切り替えの後、利用者をサインアウトさせて、セッションを張り直させる。

## F-020 スループットキャパシティの変更中の I/O の停止と、CA 共有で保たれる開いたハンドル

- **区分**: E（運用の知見）。対象は両サービスの Multi-AZ のフェイルオーバー。
- **構成情報**: Tokyo、両サービスとも第 1 世代 Multi-AZ、SSD 1,024 GiB、256 → 512 MBps。SMB 3.1.1、暗号化あり。クライアントは load02（Windows Server 2025）、ユーザーは val-u002（FSLogix-Users）。
- **再現手順**: `scripts/throughput-change.sh 512`（観測用の書き込みを 1 分動かしてから、両サービスに同時に `update-file-system`）。集計は `scripts/probe_gaps.py`。
- **期待結果**: FSx for ONTAP は 60 秒未満、FSx for Windows は 30 秒未満で切り替わる（AW5 ほか）。
- **実際の結果**（2026-12-12、1 回）: どちらのサービスでも切り替えは 2 回（フェイルオーバーとフェイルバックと考えられる）。1 秒ごとの書き込みが止まった時間は、FSx for ONTAP が最長 3.3 秒、FSx for Windows が最長 8.1 秒。継続的可用性（CA）の共有では、開いたままのファイルへの書き込みは止まった後に続き、エラーは 0 件だった。CA のない共有では、切り替えのたびに開いたハンドルが失われ、ファイルを開き直す必要があった（FSx for ONTAP 4 件、FSx for Windows 2 件）。新しく開く操作は、どちらの共有でも成功した。
- **関連ドキュメント**: 両サービスのユーザーガイドの「Testing failover」、CA 共有の作り方（FSx for Windows の `New-FSxSmbShare -ContinuouslyAvailable`、ONTAP の `continuously_available`）。
- **原因の仮説**: CA 共有では永続ハンドル（persistent handle）がサーバーの切り替えをまたいで再接続される。CA のない共有では、再接続できないハンドルがある。SMB の仕様からの推測で、パケットでは確かめていない。
- **未確認事項**: FSLogix の VHDX をマウントしたままの挙動（B 系列の後の F-1、F-2）。止まった時間の内訳（DNS、SMB の再接続、サーバー側の切り替え）。
- **設計への反映**: この検証の `profiles_ca` は、FSLogix のコンテナーを置く共有を両サービスとも CA にした形で、`scripts/remote/setup/20-ontap-shares.ps1` と `30-windows-shares.ps1` が作る。CA の共有では、30 秒の切断と計画した切り替えの間も I/O はエラーにならなかった（CA なしではエラー）。ただし FSx for ONTAP で FSLogix に CA を使う扱いは、AWS、NetApp、Microsoft のどの文書にも記載を見つけられていない（F-002）。CA を使う場合は、採用前に各社の文書で扱いを確かめる。

## F-021 FSx for Windows で、1 つのファイルへの書き込みスルーの I/O が約 925 IOPS で止まった回があった

- **区分**: C（再現しない観測）。対象は FSx for Windows の SMB の書き込み。
- **構成情報**: Tokyo、両サービスとも第 1 世代 Multi-AZ、SSD 1,024 GiB、SSD IOPS 3,072、512 MBps。SMB 3.1.1、暗号化あり、Multichannel 有効。クライアントは load01（m6in.2xlarge、Windows Server 2025）、DiskSpd 2.3.0。
- **再現手順**: `scripts/perf.sh series 300 60`。対象のテストは `mix70`、`mix30`、`qd1`〜`qd32`（20 GiB の 1 ファイル、`-Sh`）と `multi20`〜`multi80`（1 GiB のファイルをプロセスごとに 1 つ、`-Sh`）。
- **期待結果**: キュー深度を上げると、ディスクの IOPS の上限（3,072）まで IOPS が上がる。
- **実際の結果**（2026-12-12〜13、両サービスとも 3 回。表は[性能試験の結果](performance-results.md)）:
  1. FSx for Windows の 1 ファイルの 8 KiB ランダム（読み 70%）は、キュー深度 1、4、8、32 のどれでも 924〜927 IOPS で、3 回の変動係数は 0.1% 以下。p99 の遅延はキュー深度とともに伸びた（10.0 ms → 164.9 ms）。そのとき `DiskIopsUtilization` は 30%、`CPUUtilization` は 1%。
  2. 書き込みを 70% にすると（`mix30`）、10 IOPS、p99 6.9 秒になった（値のある 2 回とも同じ。3 回目は中断。F-023）。
  3. 同じ書き込みスルーでも、80 ファイルに分けると約 3,100 IOPS で、`DiskIopsUtilization` は 100%（SSD IOPS の上限）。
  4. FSx for ONTAP は、1 ファイルの同じ負荷でキュー深度に比例して伸び、キュー深度 32 で平均 77,912 IOPS（p99 6.6 ms、ファイルサーバーの CPU 80%）。80 ファイルに分けた負荷では平均 4,636 IOPS（`DiskIopsUtilization` 100%）。
- **関連ドキュメント**: FSx for Windows ユーザーガイドの性能のページ（2026-12-13 に全文を確認）に、1 つのファイルへの同時の I/O の記述はない。
- **後の 3 回の測定**（2026-12-13、各 1 回）: 同じ 1 ファイルの 8 KiB ランダム（`mix70`、`qd8`）を、条件を変えて 3 回測ると、FSx for Windows はどれも約 3,120 IOPS で、`DiskIopsUtilization` が 100%（SSD の IOPS の上限）に達した。
  1. E-6: 512 MBps、SMB の暗号化を外して署名だけ
  2. E-7: 256 MBps、暗号化も署名もなし
  3. E-7 の対照: 256 MBps、E-4 と同じ暗号化あり
- **判断**: 約 925 IOPS で止まったのは E-4 の 3 回だけで、暗号化の有無では説明できない（暗号化ありの対照で 3,120 IOPS に達した）。E-4 との違いとして分かっているのは、後の 3 回はどれも負荷生成の Load01 を再起動した直後に始めたこと。E-6 はスループットキャパシティの変更（切り替え）より前に測ったので、切り替えは原因ではない。Load01 の再起動が原因かは確かめていない（理由: 時間。再起動しない Load01 で長く使ったあとに測り直す必要がある）。
- **再調査**（2026-12-21、新しい FSx for Windows Multi-AZ 256 MBps 1 台とクライアント 2 台。run は 記録（非公開）、`a2-*`、`c1-*`、`c2-*`、`c3-*`、`f021-bisect/`）: 約 925 IOPS は、Load01 の再起動では説明できず、**書き込みキャッシュ有効（DiskSpd の `-Sh` なし）の逐次書き込みの直後に、同じファイルへ書き込みスルーのランダム I/O を行うと再現した**。
  1. 新しいクライアントと新しいファイルの `mix70` と `qd8` は 3,119 IOPS（A1）。
  2. E-4 と同じ順序の 21 本（60 秒）は、`sw64k-cached` の直後の `mix70` が 952 IOPS、`mix30` が 9 IOPS（3.5 秒）、`sr1m` が 9 IOPS（A2）。14 本（300 秒）でも `mix70` 954 IOPS（C1）。
  3. 最小の再現（C2）: `sw64k-cached`（300 秒）の直後の `mix70`（300 秒）は 953 IOPS、遅延の中央値 34.6 ms で、6 分間変わらない。対照（C3）は `sw64k`（`-Sh` あり）の直後の `mix70` が 3,115 IOPS、中央値 2.6 ms。
  4. その 953 IOPS の間、`DiskIopsUtilization` 31%、`FileServerDiskThroughputUtilization` 3%、CPU 2%。資源は上限に達していない。
  5. サーバー側の状態: 別のクライアントが同じファイルへキャッシュ有効の書き込みをしている間、何もしていない Load02 の `mix70` も 3,210 から 385〜1,880 IOPS に下がり、書き込みの終了の約 6 分後に戻った（B2）。別の 1 GiB のファイルでも、書き込みの間は 1,550〜2,100 IOPS に下がり、終了直後に戻った（B3）。360 秒の書き込みの後は、1 回目 975、2 回目 2,971 IOPS で戻った（B4）。
  6. 再現できなかったこと: E-4 のキュー深度 1〜32 の 4 本が 3 回とも約 925 IOPS だった状態。C1 では、キュー深度 1〜32 は約 3,114 IOPS だった。
- **原因の仮説**: 確かめていない。サーバー側で、キャッシュ有効の書き込みの後に、ファイルごとに書き込みスルーの I/O の待ちが約 35 ms で固定される状態が起きていると読める。理由は、資源に余裕があり、別のクライアントも影響を受け、6 分間も続くため。サーバーの内部の動作は、利用者の側からは見えない。
- **未確認事項**: FSx for Windows の Single-AZ での挙動。FSLogix の VHDX の I/O が書き込みスルーかどうか。

## F-022 OS のキャッシュを通す DiskSpd の測定の扱い

- **区分**: 試験の方法の知見。
- **実際の結果**（2026-12-12）: キャッシュを通す設定（`-Sh` なし）のうち、FSx for ONTAP の `mix30-cached` と `mix70-cached` は、300 秒の間に I/O が 1 件も完了しなかった。FSx for Windows の `mix30-cached` は、DiskSpd が「測定の開始前に中断された」と記録した。FSx for Windows の `rw4k-cached` は、書き込みの回数が約 23 万回なのに、書き込んだバイト数が 0 と記録され、遅延の標準偏差が 1,511 ms だった。
- **原因の仮説**: クライアント（メモリー 32 GiB）の OS のキャッシュに 20 GiB のファイルのほぼ全体が入り、測定がファイルサーバーではなく、クライアントのキャッシュと書き戻しの挙動を見ている。I/O が 1 件も完了しなかった理由は調べていない。
- **扱い**: 「-cached」のテストは、サービスの比較に使わない。E-4 の完了後に、I/O が完了しない現象を 1 本だけ短く流し直して確かめる。

## F-023 FSx for Windows で、一部の回だけ I/O がほぼ止まった

- **区分**: C（原因不明の観測）。対象は FSx for Windows の SMB の I/O。
- **構成情報**: F-021 と同じ。
- **再現手順**: F-021 と同じ。再現するかは確かめていない。
- **期待結果**: 同じテストを繰り返すと、ほぼ同じ値になる（FSx for ONTAP は、キャッシュを通すテストと logon20 を除くすべてのテストで、変動係数が 13.2% 以下だった）。
- **実際の結果**（2026-12-12〜13）:
  1. 2 回目の `rw4k`（21:11〜21:18 UTC）が 406 IOPS で、1 回目と 3 回目の約 3,100 IOPS より大きく低かった。
  2. 3 回目の `rr8k` が 9 IOPS（平均の遅延 3.5 秒）、`sw64k` が 4.5 MB/s、`sw1m` が 222 MB/s で、1 回目と 2 回目（1,663 IOPS、157 MB/s、531 MB/s）より大きく低かった。
  3. 3 回目の `mix30` と `sr1m` は、DiskSpd が「The test was interrupted before the measurements began」と記録して値がなかった。どちらも、ほかの回の 2 倍の約 12 分で終わった。
  4. 値が下がった時間帯のサーバー側の指標は、`DiskIopsUtilization` が 13% 前後、`FileServerDiskIopsUtilization` が 2%、`CPUUtilization` が 1% で、ファイルサーバーの資源は空いていた。
  5. その時間帯に、ファイルシステムの週次のメンテナンスの時間（土曜 17:30 UTC から）と、管理操作はなかった（`describe-file-systems` の `AdministrativeActions`）。
- **関連ドキュメント**: なし（調べていない）。
- **原因の仮説**: 平均の遅延が約 3.5 秒にそろう点は、F-021 の `mix30` と同じ。クライアントとサーバーの間で、要求が一定時間待たされる状態に入ったと考えられる。確認していない。
- **未確認事項**: 同じ条件で再現するか。クライアント側の SMB のイベント（SmbClient の Connectivity と Operational のログ）。B 系列と C 系列で同じことが起きるか。

## F-024 ネットワークが 30 秒切れたときの FSLogix のコンテナーへの I/O の、CA の有無による違い

- **区分**: E（運用の知見）。対象は両サービスの `profiles`（CA なし）と `profiles_ca`（CA あり）。
- **構成情報**: F-021 と同じファイルシステム。セッションホスト rdsh02（Windows Server 2025、FSLogix 3.26.826.17182）。
- **再現手順**: `scripts/b-series.sh <ontap|windows> b9`。ログオン中のユーザーのセッションで、2 秒ごとに 2 MiB の書き込みスルーの保存と読み取りを続け、`b/nic-blip.ps1` でセッションホストのアダプターを 30 秒無効にする。
- **期待結果**: 再接続の後、プロファイルが使える。
- **実際の結果**（2026-12-13、各 1 回）: SMB の再接続までは、両サービスとも 31〜35 秒。CA の共有では、両サービスとも、切断の間の保存が 1 回だけ約 33 秒待たされ、そのまま成功した（エラー 0 件）。CA なしの共有では、切断の間の保存と読み取りが「A device which does not exist was specified」などで失敗した（FSx for ONTAP は各 15 回、FSx for Windows は各 1 回）。どちらも再接続の後は成功に戻り、RDP のセッションは続いた。
- **関連ドキュメント**: F-002、F-020。
- **詳細の値**: CA の共有で待たされた保存は、FSx for ONTAP が 33,724.1 ms、FSx for Windows が 33,275.7 ms。CA なしの共有での FSLogix の接続し直し（Profile のログの「Volume re-attach」）は、FSx for ONTAP では切断の 1 秒後（06:55:25）に始まり、SMB の再接続（06:55:55）まで続いた。FSx for Windows では、SMB の再接続（08:14:05）の直後に始まった。
- **原因の仮説**: CA の共有では、SMB の永続ハンドルにより、クライアントが同じハンドルで I/O を続けた。CA なしの共有での失敗の回数の差は、接続し直しの始まりの時刻の差と一致する。どちらがサーバーとクライアントのどの動きで決まるかは、確認していない。
- **関連する仕様**: FSLogix の `ReAttachRetryCount`（既定 60）と `ReAttachIntervalSeconds`（既定 10）。[FSLogix の設定リファレンス](https://learn.microsoft.com/en-us/fslogix/reference-configuration-settings)（2026-12-13 に確認）。
- **未確認事項**: 30 秒より長い切断。複数回の繰り返し。

## F-025 `aws ec2 stop-instances --force` では、Windows のセッションホストが正常に終了した

- **区分**: 試験の方法の知見。対象は F-5（セッションホストの強制再起動）。
- **構成情報**: rdsh01（m6i.xlarge、Windows Server 2025）。
- **再現手順**: ログオン中のセッションがある状態で `aws ec2 stop-instances --force --instance-ids <id>`。
- **期待結果**: OS が終了処理をせずに止まる（クラッシュに近い停止）。
- **実際の結果**（2026-12-13、2 回）: System のイベントログに、winlogon による電源オフの開始（1074）と、イベントログサービスの正常な停止（6006）が記録された。停止の要求から約 9〜10 秒後に、別のホストで同じユーザーがコンテナーを待たずに接続できた。両サービスで同じ。
- **扱い**: この 2 回は「正常な停止」の結果として記録する。F-5 のクラッシュに近い停止は、`aws ec2 send-diagnostic-interrupt` で Windows を停止エラーにして確かめる（`scripts/f-series.sh f5crash`、事前に `b/nmi-crash-setup.ps1`）。

## F-026 名前空間サーバーが 1 台止まったときの、参照のキャッシュがないクライアントの最初のアクセスでの 24〜82 秒の待ち

- **区分**: E（運用の知見）。対象は DFS 名前空間（ドメイン型、名前空間サーバー 2 台）。
- **構成情報**: 名前空間サーバー dfsn01 と dfsn02（EC2、Windows Server 2025）。フォルダー `ontap-home` は FSx for ONTAP、`win-home` は FSx for Windows の共有を指す。クライアントは load01（コンピューターアカウントでアクセス）。
- **再現手順**: `scripts/f-series.sh f6`。2 秒ごとに両フォルダーで作成、読み取り、削除を行い、5 回に 1 回は `dfsutil cache referral flush` で参照のキャッシュを消してから行う。その間に dfsn01 を 5 分停止する。
- **期待結果**: dfsn02 に切り替わる。
- **実際の結果**（2026-12-13、1 回）: エラーは 0 件。キャッシュを持つアクセスは停止の間も遅れなかった（停止の前の最長は 433 ms）。キャッシュを消した直後は、最初にアクセスした `ontap-home` だけが遅れ、停止の約 20 秒後に始めたアクセスが 82 秒、その後は 25.8 秒、26.0 秒、dfsn01 の起動中に 24.1 秒かかった。同じ回の `win-home` は遅れなかった（先に取得したルートの参照を使った）。
- **関連ドキュメント**: 調べていない。
- **原因の仮説**: クライアントがルートの参照を取得するとき、停止した dfsn01 への接続がタイムアウトするまで待ってから dfsn02 を使った。遅れはファイルサーバーではなく、名前空間の参照の取得で起きている。確認していない。
- **運用への反映**: 名前空間サーバーの計画停止は、利用者のサインイン前の時間帯に行う。新しいセッションのログオンの直後にフォルダーリダイレクトやドライブのマッピングで名前空間を使う構成では、ログオン時間に最大でこの待ち時間が加わりうる。

## F-027 FSx for Windows のシャドウコピーの一覧の、16 バイトの要求による更新の必要

- **区分**: C。対象は FSx for Windows のシャドウコピー。
- **構成情報**: F-021 と同じファイルシステム。クライアントは Mgmt01（Windows Server 2025）、ディレクトリの Admin で共有に接続。
- **再現手順**: `Set-FsxShadowStorage -Default` と `New-FsxShadowCopy` を実行し、`Get-FsxShadowCopies` の作成時刻から `\\<DNS 名>\profiles_ca\@GMT-yyyy.MM.dd-HH.mm.ss\...` を開く。
- **期待結果**: シャドウコピーの時点の内容が見える。FSx for ONTAP の Snapshot は、同じ方法で読めた（B-11）。
- **実際の結果**（2026-12-13、1 回）: シャドウコピーは 1 件あり、作成時刻は 10:08:42（`Get-FsxShadowCopies`）。そのパスは「The system cannot find the file specified」で見つからなかった。作成時刻の前後 15 分の各秒と、前後 14 時間の各時（±2 秒）の `@GMT` も見つからなかった。CA なしの共有 `profiles` でも同じだった。`FSCTL_SRV_ENUMERATE_SNAPSHOTS` は ERROR_INVALID_FUNCTION を返した。
- **関連ドキュメント**: FSx for Windows ユーザーガイドの「Protecting your data with shadow copies」と「Troubleshooting shadow copies」。利用者が Windows Explorer の以前のバージョンから戻せると書いている。このパスで届かない理由は書かれていない。
- **2026-12-30 の確認**（新しく作った FSx for Windows `MULTI_AZ_1`、Mgmt01 の Windows Server 2025、ディレクトリの Admin、2 回）: `scripts/remote/checks/q012-snapshot-enum.ps1` で、新しいシャドウコピーを作った直後に `FSCTL_SRV_ENUMERATE_SNAPSHOTS` を次の組で発行した。
  - ハンドルを `FILE_READ_ATTRIBUTES | SYNCHRONIZE`（0x00100080）だけで開くと、`DeviceIoControl` は win32 エラー 5、`NtFsControlFile` は `0xC0000022`（アクセス拒否）。2026-12-27〜28 の ACCESS_DENIED はこの形。
  - 読み取りを足して（0x00100081）開くと、`DeviceIoControl` は win32 エラー 1（ERROR_INVALID_FUNCTION、2026-12-13 と同じ）、`NtFsControlFile` は成功した。`DeviceIoControl` が失敗する理由は分からない。
  - 成功した組でも、65,536 バイトの要求だけでは、作ったばかりのシャドウコピーが一覧に入らなかった（1 回目は 0 件、2 回目は 1 つ前の 1 件だけ）。16 バイトの要求の後の 65,536 バイトの要求で、作ったシャドウコピーのトークンが返った。返ったトークンの `@GMT` のパスで、作成の前に置いたファイルを開けた。一覧の更新の後は、作成時刻から組み立てたパスでも開けた。
  - [MS-SMB2 の Product Behavior](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-smb2/a64e55aa-1152-48e4-8206-edd96444e7f7) の注記 383 は、`MaxOutputResponse` が 16 バイトでないと、Windows ベースのサーバーはスナップショットの一覧を更新しないと書いている。2026-12-13 の手順（`b/b11-restore.ps1`）は一覧を更新せずに作成時刻からパスを組み立てていたので、この形に当たる。
- **原因**: 上の 3 つの条件（読み取りを含むアクセス、`NtFsControlFile`、16 バイトの要求による一覧の更新）を満たさない呼び方だった。共有の設定は変えていない。
- **扱い**: 壊した val-u001 のコンテナーは `Profile_val-u001.vhdx.b11-broken` に名前を変えて残し、次のログオンで新しいコンテナーが作られるようにした。シャドウコピーのストレージは、F 系列の前に削除した（`Remove-FsxShadowStorage`）。

## F-028 FSLogix のセッションがある状態でのファイルサーバーの切り替え

- **区分**: E（運用の知見）。対象は両サービスの Multi-AZ の切り替えと、`profiles_ca` 上の FSLogix のコンテナー。
- **構成情報**: スループットキャパシティを 512 から 256 MBps に変更（両方とも 2026-12-13 12:05:13 UTC に要求、約 1 分で COMPLETED）。rdsh01 の val-u001 が FSx for ONTAP、rdsh02 の val-u002 が FSx for Windows を使い、2 秒ごとに 2 MiB の書き込みスルーの保存と読み取りを続けた。
- **再現手順**: `scripts/f-series.sh f1f2 both 256`。
- **期待結果**: 切り替えの間もコンテナーは切り離されず、操作は待たされても失敗しない。
- **実際の結果**（1 回）: 両サービスともコンテナーは切り離されず、保存と読み取りはエラー 0 件。保存の最長は FSx for ONTAP 2,820.7 ms、FSx for Windows 2,728.0 ms。同時に動かした 1 秒ごとの I/O の観測では、CA の共有はエラー 0 件（最長の停止 4.1 秒と 5.1 秒）、CA なしの共有はエラーあり（2 件と 1 件、最長 6.1 秒と 4.9 秒）。切り替えの後のログオン（F-9）は、両サービスとも通常のプロファイルだった。
- **関連ドキュメント**: F-010、F-020。
- **扱い**: 512 MBps への変更（F-020）より停止がやや長いが、変更の向きと回数が違うので比べない。

## F-029 セッションホストがクラッシュしたあと、VHDX のロックが解放されるまでの時間

- **区分**: E（運用の知見）。対象は両サービスの `profiles_ca` 上の FSLogix のコンテナー。
- **構成情報**: rdsh01 を `aws ec2 send-diagnostic-interrupt` で停止エラーにした（事前に `b/nmi-crash-setup.ps1` で NMICrashDump=1、試験の後に 0 に戻した）。スループットキャパシティ 256 MBps。
- **再現手順**: `scripts/f-series.sh f5crash <ontap|windows>`。
- **期待結果**: ロックが解放され、別のホストでログオンできる。
- **実際の結果**（各 1 回）: FSx for ONTAP では、停止の 8 秒後の rdsh02 でのログオンが VHDX の使用中で失敗し（60 秒の再試行の後、ローカルのプロファイル）、2 分 49 秒後のログオンは最初の開き直しが失敗して 3 分 12 秒後に読み込めた。ロックの解放は、停止の 2 分 50 秒後〜3 分 12 秒後。FSx for Windows では、8 秒後のログオンが 2 分以内にデスクトップまで進まず、FSLogix のイベントもなかった。2 分 37 秒後のログオンで、3 分 21 秒後に読み込めた（解放の時刻はそれ以前のどこか）。停止の前にプロファイルに書いた乱数は、両サービスとも読めた。
- **原因の仮説**: クラッシュしたクライアントの SMB のハンドルを、ファイルサーバーが一定時間保持してから解放した。CA の共有の永続ハンドルの保持時間と考えられる。確認していない（理由: 技術的に難しい。サーバー側のハンドルの保持時間を読む手段を用意していない）。
- **運用への反映**: クラッシュ直後に利用者が別のホストへログオンすると、ローカルのプロファイルになる。数分待ってから再ログオンする案内を手順に入れる。`PreventLoginWithFailure=1` にすると、ローカルのプロファイルではなくサインアウトの案内になる。
