# 検証アーキテクチャ

このページは、`infrastructure/` のテンプレートが作る環境の設計と、その理由です。構築の手順は[構築の手順](getting-started.md)にあります。

## 1. 設計の方針

目的は、FSx for ONTAP と FSx for Windows File Server について、DFS、FSLogix、VDI、Outlook キャッシュの動作と、性能、可用性、運用、費用を同じ条件で比べることです。サービスの優劣は結論にしません。結論にするのは、各構成でどこが限界になったか、動いたか動かなかったか、その差が何に由来するかです。

| 規則 | 内容 | 理由 |
|---|---|---|
| P1 同じ場所 | 同一リージョン（既定は ap-northeast-1）、同一の AZ の組（1a と 1c）。優先サブネットは両方とも 1a | AZ をまたぐ通信と遅延の差を入れない |
| P2 同じクライアント | 全クライアントを同じ AMI の Windows Server 2025、同じインスタンスタイプで揃える | Microsoft 365 Apps が Windows Server 2025 を対象とする。クライアントの差を入れない |
| P3 同じ容量 | SSD 容量 1,024 GiB、追加 IOPS なし（既定は ONTAP 3,072、Windows 3,072） | 容量と IOPS の既定を揃える |
| P4 スループットキャパシティの対応 | 第 1 世代 Multi-AZ の ONTAP は 128、256、512、1,024、2,048 MBps を選べ、Windows の選択肢と 256、512、1,024、2,048 が一致する。機能検証期は両方 256 MBps、性能比較期は両方 512 MBps、任意のペア B は両方 1,024 MBps。AWS の文書の表では、Tokyo の第 1 世代 Multi-AZ は 256 MBps でネットワークの基準 300 MBps とバースト 1,250 MBps、512 MBps で基準 625 とバースト 1,250 MBps、1,024 MBps で基準 1,500 MBps。Windows は 256 で基準 300 とバースト 1,250、512 で基準 600 とバースト 1,250、1,024 で基準 1,500。設定値は揃うが、基準値の差と、ディスク側の仕様（ONTAP 第 1 世代の SSD IOPS 上限は Tokyo で 80,000）の差は結果表に併記する | 設定値を揃え、残る差を結果に残す |
| P5 データ削減 | 性能試験用のボリュームは、ONTAP の storage efficiency（重複排除、圧縮、コンパクション）を無効にし、DiskSpd は非圧縮の乱数データ（`-Z`）で書く。機能試験用のボリュームは既定のまま | FSx for Windows の重複排除と圧縮は既定で無効。効果は測定結果が得られた範囲だけ反映する |
| P6 キャッシュ | ONTAP の NVMe キャッシュ（第 1 世代 Multi-AZ は、AWS の文書の Tokyo の表に NVMe キャッシュの列がある）の状態を記録する。作業セットは「キャッシュに収まる」と「収まらない」の両方を測る。NVMe キャッシュの無効化を推奨する注記は第 2・第 3 世代向けで、第 1 世代のこの構成には当てはまらない | キャッシュで見えている性能と、ディスクの性能を混ぜない |
| P7 同じ SMB 設定 | SMB 3.1.1、署名は Windows Server 2025 の既定（要求）、暗号化なし、Multichannel は両方で有効、MTU 9,001 | 差が出たとき、設定の差でないことを示す |
| P8 同じ負荷と順序 | 同じ DiskSpd のバイナリとパラメーター。実行順は ONTAP と Windows を交互に入れ替える（A→B、B→A） | 時間帯とキャッシュの偏りを取り除く |
| P9 二系統の計測 | クライアント側（DiskSpd の出力と Windows のパフォーマンスカウンター）と、CloudWatch（`AWS/FSx`）の両方 | クライアント、ネットワーク、ファイルシステムの限界を切り分ける |

## 2. 構成図

```mermaid
flowchart TB
  subgraph VPC["VPC (ap-northeast-1)"]
    subgraph PUB["public-a"]
      NAT["NAT Gateway"]
    end
    subgraph A["private-a (AZ 1a)"]
      DC1["Managed AD DC1"]
      MG["mgmt01"]
      DN1["dfsn01"]
      RD["rdsh01 / rdsh02"]
      LD["load01 / load02"]
      FO1["FSx for ONTAP preferred"]
      FW1["FSx for Windows preferred"]
    end
    subgraph C["private-c (AZ 1c)"]
      DC2["Managed AD DC2"]
      DN2["dfsn02"]
      FO2["FSx for ONTAP standby"]
      FW2["FSx for Windows standby"]
    end
  end
  RD -- "SMB 445" --> FO1
  RD -- "SMB 445" --> FW1
  LD -- "SMB 445" --> FO1
  LD -- "SMB 445" --> FW1
  DN1 -. "DFS referral" .-> RD
  FO1 <-- "HA pair" --> FO2
  FW1 <-- "sync replication" --> FW2
  RD -- "Kerberos, LDAP, DNS" --> DC1
  NAT --> Internet(("Internet: Microsoft 365"))
```

この図の内容は、次の表と第 3 章以降の表に同じ情報があります。

| 置き場所 | リソース |
|---|---|
| public-a（`PUBLIC_SUBNET_CIDR`） | NAT ゲートウェイ 1 つ |
| private-a（`PRIVATE_SUBNET_A_CIDR`、AZ 1a） | Managed AD の DC 1、管理ホスト `mgmt01`、DFS 名前空間サーバー `dfsn01`、セッションホスト `rdsh01`／`rdsh02`、負荷クライアント `load01`／`load02`、FSx for ONTAP の優先ファイルサーバー、FSx for Windows の優先ファイルサーバー |
| private-c（`PRIVATE_SUBNET_C_CIDR`、AZ 1c） | Managed AD の DC 2、DFS 名前空間サーバー `dfsn02`、FSx for ONTAP のスタンバイ、FSx for Windows のスタンバイ |
| 通信 | クライアントからファイルシステムへ SMB（TCP 445）。クライアントから AD へ Kerberos、LDAP、DNS。NAT 経由でインターネット（Microsoft 365 の認証と Office のインストール、FSLogix と DiskSpd の取得は S3 に置いたものを使い、NAT を要しない） |

## 3. ネットワーク

| 項目 | 内容 |
|---|---|
| VPC | 接続する可能性のあるネットワークと重ならない範囲にする（`config/env` の `VPC_CIDR`。例は `config/env.example`） |
| サブネット | public-a、private-a、private-c の 3 つ（`PUBLIC_SUBNET_CIDR`、`PRIVATE_SUBNET_A_CIDR`、`PRIVATE_SUBNET_C_CIDR`） |
| 経路 | private は NAT ゲートウェイへ。S3 のゲートウェイエンドポイントを併設 |
| FSx for ONTAP の Multi-AZ エンドポイント | 浮動 IP のアドレス範囲を VPC 内の未使用の範囲で指定する。private のルートテーブルを FSx for ONTAP に関連付ける。既定の 198.19.0.0/16 は WorkSpaces の管理通信の範囲と重なるため使わない |
| セキュリティグループ | クライアント用、ファイルシステム用、AD 用、管理用の 4 つ。参照によるルールで、`0.0.0.0/0` からの受信は作らない。ファイルシステムと AD の間は DNS（53）、Kerberos（88、464）、LDAP（389、636）、SMB（445）、RPC（135 と動的ポート）、NTP（123）を許可。ONTAP の管理（443、22）は管理ホストからのみ |
| 管理アクセス | EC2 は Session Manager。ONTAP の REST と CLI は、管理ホスト上、またはローカルから SSM のポートフォワード（`AWS-StartPortForwardingSessionToRemoteHost`）で到達する。パスワードはローカルに残さず、Secrets Manager から取る |
| MTU | 9,001（ジャンボフレーム）。クライアントも合わせる |

## 4. ID 基盤

| 項目 | 内容 |
|---|---|
| ディレクトリ | AWS Managed Microsoft AD Standard、ドメイン `corp.fsxval.local`、NetBIOS `FSXVAL`。DC は 1a と 1c の 2 台 |
| ユーザー | `val-u001`〜`val-u010`。グループ `FSLogix-Users`、`DFS-Admins`、`Val-Admins` |
| ドメイン参加 | EC2 は SSM Association（`AWS-JoinDirectoryServiceDomain`）。インスタンスロールに `AmazonSSMDirectoryServiceAccess` |
| ONTAP の SVM | `svmval01`、NetBIOS 名 `SVMVAL01`（ドメインの短い名前と別にする）。OU は `OU=Computers,OU=FSXVAL,DC=corp,DC=fsxval,DC=local`、ファイルシステム管理者グループは `Domain Admins` |
| FSx for Windows | Managed AD に参加。管理者グループは既定の `AWS Delegated FSx Administrators` |
| Kerberos 暗号化タイプ | 構築直後に、SVM と FSx for Windows のコンピューターオブジェクトの `msDS-SupportedEncryptionTypes` と、ONTAP の `advertised-enc-types` を読み取って記録する。値は変更しない |

## 5. FSx for ONTAP の構成（記録項目）

作成後に、各項目の実測値を `results/environment/` に保存します。ONTAP のバージョンは作成するまで確定しないため「作成時に記録」とします。

| 記録項目 | 計画値 |
|---|---|
| ファイルシステム世代 | 第 1 世代（`MULTI_AZ_1`） |
| Single-AZ／Multi-AZ | Multi-AZ。優先サブネットは private-a、スタンバイは private-c |
| HA ペア数 | 1（Multi-AZ は 1 ペアに固定） |
| SSD 容量 | 1,024 GiB（最小） |
| Provisioned IOPS | 自動（SSD 1 GiB あたり 3 IOPS で 3,072）。追加なし |
| スループットキャパシティ | 機能検証期 256 MBps、性能比較期 512 MBps（Windows と同じ値）。任意のペア B は 1,024 MBps |
| ONTAP バージョン | 作成時に記録（`fsxadmin` で `version`、または REST） |
| SVM 設定 | `svmval01`、ルートボリュームのセキュリティスタイルは NTFS、AD 参加 |
| SMB 設定 | SMB 3.1.1、署名は既定、暗号化なし、Multichannel 有効（`is-multichannel-enabled`）、`advertised-enc-types` は読み取りのみ。CA 共有は共有単位で付ける |
| ボリューム設定 | 次章の表。ボリューム単位で StorageEfficiency、階層化、スナップショットポリシーを記録 |
| 階層化ポリシー | `NONE`（容量プールを使わない）。FSLogix と Outlook のデータに階層化の効果を前提としないため。階層化の費用効果は、測定した場合だけ反映する |
| バックアップ | 自動バックアップは無効（保持日数 0）。削除時の最終バックアップも作らない |
| NVMe キャッシュ | 既定の状態を記録する（無効化の再測定はしない。理由は P6） |

## 6. FSx for Windows File Server の構成（記録項目）

| 記録項目 | 計画値 |
|---|---|
| デプロイメントタイプ | `MULTI_AZ_1`（Multi-AZ）。優先サブネットは private-a |
| ストレージタイプ・容量 | SSD、1,024 GiB |
| IOPS | 自動（3,072）。追加なし |
| スループットキャパシティ | 機能検証期は 256 MBps、性能比較期は 512 MBps（オンラインで変更。変更自体がフェイルオーバーの試験になる） |
| Active Directory | AWS Managed AD（`corp.fsxval.local`） |
| 共有 | 既定の `share` に加え、PowerShell Remoting（FSx for Windows のリモート管理）で作成 |
| 重複排除・シャドウコピー | 既定（無効）のまま。有効化は別の試験として扱う |
| バックアップ | 自動バックアップ保持 0 日。削除時の最終バックアップなし |

## 7. ボリュームと共有の割り当て

FSx for Windows は 1 つの NTFS ボリューム（`D:`）にフォルダーとして共有を作ります。ONTAP は共有ごとにボリュームを分けられます。この構造の違いは結果に影響しうるため（CA 共有は共有単位、階層化と efficiency はボリューム単位）、結果表に併記します。

| 用途 | ONTAP | Windows |
|---|---|---|
| FSLogix プロファイル（CA なし） | ボリューム `v_prof`（NTFS、300 GiB）、共有 `profiles` | `D:\profiles` を共有 `profiles` |
| FSLogix プロファイル（CA あり） | ボリューム `v_prof_ca`、共有 `profiles_ca`（`continuously-available`） | 共有 `profiles_ca`（CA あり） |
| ODFC | ボリューム `v_odfc`、共有 `odfc` | 共有 `odfc` |
| DFS のターゲット | ボリューム `v_home1`、`v_home2`、共有 `home1`、`home2` | 共有 `home1`、`home2` |
| 性能試験 | ボリューム `v_perf`（NTFS、300 GiB、efficiency 無効）、共有 `perf` | 共有 `perf` |

ONTAP のボリュームは thin provisioning です。データの合計が SSD の 80%（約 820 GiB）を超えないように計画します。

## 8. 計算資源

| 名前 | 台数 | インスタンスタイプ | OS | 配置 | 用途 |
|---|---|---|---|---|---|
| mgmt01 | 1 | t3.large | Windows Server 2025 | private-a | AD と DFS の管理ツール、ONTAP 管理（SSH と REST のクライアント）、FSx for Windows のリモート管理、検証結果の収集 |
| dfsn01、dfsn02 | 2 | t3.large | Windows Server 2025 | private-a、private-c | DFS 名前空間サーバー（ドメイン型） |
| rdsh01、rdsh02 | 2 | m6i.xlarge（4 vCPU、16 GiB） | Windows Server 2025 | private-a | FSLogix のセッションホスト（RDS）。Microsoft 365 Apps（共有コンピューターのライセンス認証） |
| load01、load02 | 2 | m6in.2xlarge（8 vCPU、32 GiB、最大 40 Gbps） | Windows Server 2025 | private-a | DiskSpd の負荷クライアント。性能試験の間だけ起動する |

EC2 のネットワーク帯域は 1 フロー 5 Gbps（約 600 MB/s）で頭打ちになります。性能試験では SMB Multichannel を両方で有効にし、クライアントの限界を確認してから、ファイルシステムの限界を読みます。

## 9. 監視と証拠の採取

| 対象 | 採取するもの | 保存先 |
|---|---|---|
| ファイルシステム（CloudWatch `AWS/FSx`） | `DataReadBytes`、`DataWriteBytes`、`DataReadOperations`、`DataWriteOperations`、`MetadataOperations`、`DiskIopsUtilization`、`FileServerDiskThroughputUtilization`、`NetworkThroughputUtilization`、`CPUUtilization`（利用可能な範囲） | `results/metrics/` |
| クライアント | DiskSpd の出力（JSON または XML）、パフォーマンスカウンター（`\SMB Client Shares(*)`、`\LogicalDisk`、`\Network Interface`、`\Processor`）、`Get-SmbConnection`、`Get-SmbMultichannelConnection`、`Get-SmbOpenFile` | `results/logs/<試験の名前>/` |
| FSLogix | `C:\ProgramData\FSLogix\Logs\Profile\*.log`、イベントログ `Microsoft-FSLogix-Apps/Operational` と `/Admin`、`frx list` | `results/logs/<試験の名前>/` |
| Windows | `Microsoft-Windows-SMBClient/Connectivity`、`/Operational`、`/Security`、System、Application、`klist` の出力 | `results/logs/<試験の名前>/` |
| ONTAP | `vserver cifs session show`、`vserver cifs session file show`、`vserver cifs options show`、`vserver cifs security show`、`event log show`（ONTAP REST の対応する項目） | `results/logs/<試験の名前>/` |
| DFS | `dfsutil client`、`dfsutil cache referral`、`Get-DfsnFolderTarget` | `results/logs/<試験の名前>/` |
| 画面 | 管理コンソールの画面が必要な項目のみ。アカウント ID とリソース ID を伏せる | `results/screenshots/` |

すべてのファイルに、実行日時（UTC）と構成の識別子（ファイルシステム ID と ONTAP バージョンなど）を含めます。

## 10. IaC の構成と削除順

CloudFormation を使います。テンプレートは `infrastructure/` にあり、`cfn-lint` で検査しています。全テンプレートが `Prefix` パラメータ（既定 `fsxval`）を持ち、スタック名、エクスポート名、シークレット名、IAM のパスに使います。`Prefix` を変えると、同じアカウントとリージョンに 2 つ目の環境を作れます。構築、構築後の設定、削除は `scripts/deploy.sh`、`scripts/post-deploy.sh`、`scripts/teardown.sh` で行い、設定値は `config/env` の 1 か所に置きます（[構築の手順](getting-started.md)）。

| スタック | 内容 | 作成にかかった時間（2026-12-12、各 1 回） |
|---|---|---|
| `<prefix>-01-network` | VPC、サブネット、NAT、ルート、S3 エンドポイント、セキュリティグループ、IAM ロール、S3 バケット、管理者パスワードのシークレット 2 つ | 2.9 分 |
| `<prefix>-02-directory` | Managed AD、DHCP オプション | 31.3 分 |
| `<prefix>-03-fsx-ontap` | FSx for ONTAP のファイルシステム | 16.2 分 |
| `<prefix>-03b-ontap-svm` | SVM（AD 参加）、ボリューム 6 つ | 4.1 分 |
| `<prefix>-04-fsx-windows` | FSx for Windows のファイルシステム | 38.2 分 |
| `<prefix>-05-compute` | EC2 7 台。ドメインへの参加は UserData（AWS Tools for PowerShell でシークレットを読み、`Add-Computer` を実行） | 1 分未満（AD 参加と SSM 登録はその後） |

SVM とボリュームを 03 から 03b に分けたのは、ファイルシステムの作成（AD を必要としない）を、AD の作成と並行して進めるためです。
CloudFormation で作れないもの（SMB 共有、共有のアクセス権、SMB の暗号化と Multichannel、NTFS のアクセス権、AD のユーザーとグループ）は `scripts/remote/setup/` のスクリプトで作り、`post-deploy.sh` が順に実行します。DFS の名前空間は `post-deploy.sh` の手順 55 で作ります。スタックの外で作るシークレットは `<prefix>/test-users`（試験用ユーザーの共通パスワード）だけです。
削除は `scripts/teardown.sh` が、スタックを番号の逆順に削除します。

## 11. タグ

すべてのリソースに次のタグを付けます。削除の対象はこのタグで絞ります。

| キー | 値 |
|---|---|
| `Project` | `fsxn-vdi-validation`（`config/env` で変更できる） |
| `Purpose` | `validation` |
| `Teardown` | `required` |
| `Phase` | `functional`、`performance`、`failover` のいずれか |
| `Owner` | 実施者の IAM Identity Center ユーザー |
