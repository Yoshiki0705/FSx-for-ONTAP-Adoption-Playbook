# 自分の AWS アカウントで検証環境を作る手順

VDI のユーザープロファイル（FSLogix）やホームフォルダーを、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）と Amazon FSx for Windows File Server（以下 FSx for Windows）のどちらに置くかを決めるには、同じ条件で両方を動かして比べるのが確実です。ただ、Active Directory、2 つのファイルシステム、SMB 共有、NTFS のアクセス権、クライアントをそろえるだけで、手作業では 1 日かかります。この手順書は、その環境を設定ファイル 1 つとコマンド 3 つで作り、終わったら 1 つのコマンドで消すためのものです。

**対象の読者**: FSLogix、Citrix、Omnissa Horizon、Amazon WorkSpaces などで VDI を運用している、または導入を検討していて、プロファイルの保存先として FSx for ONTAP と FSx for Windows を自分の環境で試したい人。AWS のコンソールと AWS CLI を使ったことがあれば足ります。CloudFormation や ONTAP の経験は要りません。

**この手順書で分かること**: 作られるもの、変える設定値とその理由、構築と削除のコマンド、本番に取り入れるときに検証用の設定から何を変えるか、構築でつまずいた点とその対処。

**確かめた範囲**: 東京リージョン（ap-northeast-1）で、2026 年 12 月 12 日に 1 回構築しました。その環境に `post-deploy.sh` の全手順を流し、すべて成功して、既存の共有と設定が変わらないことを確認しました。テンプレートは、稼働中のスタックに対する変更セットで、01〜04 にリソースの変更がないことを確認しました。05 は UserData の変更として表示されたため、変更セットを実行していません。`deploy.sh` は、稼働中の 01〜04 に 2 回流しました。1 回目は `Prefix` タグの追加で全リソースがその場で更新され（置き換えなし）、2 回目は 5 スタックとも「No changes」でした。2026 年 12 月 14 日に、元の環境を `teardown.sh` で削除し、別の `PREFIX` で `deploy.sh`（約 74 分）、`post-deploy.sh`（約 5 分）、`teardown.sh`（約 36 分、終了コード 0）を通しました。この作り直しでは、RDS SAL の購読は作っていません。05 のスタックの変更セットと、別のリージョンでの構築は、まだ実行していません。

## 1. 作られるもの

すべて新しい VPC の中に作ります。既存の VPC、ディレクトリ、ファイルシステムには触れません。

| スタック | 中身 | 作成にかかった時間（2026-12-12、東京、各 1 回。`deploy.sh` を作る前に、同じテンプレートを `aws cloudformation deploy` で手動で作ったときのスタックのイベントの時刻から計算） |
|---|---|---|
| `<prefix>-01-network` | VPC、パブリックサブネット 1 つ、プライベートサブネット 2 つ（2 つの AZ）、NAT ゲートウェイ、S3 ゲートウェイエンドポイント、セキュリティグループ 3 つ、インスタンス用の IAM ロール、成果物用の S3 バケット、管理者パスワードのシークレット 2 つ | 2.9 分 |
| `<prefix>-02-directory` | AWS Managed Microsoft AD（Standard）と、VPC の DHCP オプション | 31.3 分 |
| `<prefix>-03-fsx-ontap` | FSx for ONTAP のファイルシステム（第 1 世代、Multi-AZ） | 16.2 分（02 と並行して作る） |
| `<prefix>-03b-ontap-svm` | AD に参加した SVM 1 つと、NTFS のボリューム 6 つ | 4.1 分 |
| `<prefix>-04-fsx-windows` | FSx for Windows のファイルシステム（Multi-AZ、AD に参加） | 38.2 分（03b と並行して作る） |
| `<prefix>-05-compute` | Windows Server 2025 の EC2 インスタンス 7 台（管理用 1、DFS 名前空間用 2、セッションホスト 2、負荷生成 2）。すべて起動時に AD に参加する | 1 分未満。AD への参加と SSM への登録は、スタックの完了後に各インスタンスの起動処理で進む。`aws ssm describe-instance-information` で 7 台が `Online` になるまで待つ |

構築後の設定（`scripts/post-deploy.sh`）は、CloudFormation では作れないものを作ります。

| 手順 | スクリプト | 内容 |
|---|---|---|
| 10 | `scripts/remote/setup/10-ad-bootstrap.ps1` | AD のグループ（FSLogix-Users など）と試験用ユーザー val-u001〜val-u010。管理ユーザー Admin を `AWS Delegated FSx Administrators` に追加する |
| 20 | `20-ontap-shares.ps1` | FSx for ONTAP の SMB 共有 6 つ（profiles、profiles_ca、odfc、home1、home2、perf）。profiles_ca は継続的可用性（CA）の共有 |
| 25 | `25-ontap-smb-options.ps1` | SVM の SMB 暗号化と SMB Multichannel |
| 30 | `30-windows-shares.ps1` | FSx for Windows に同じ名前の共有 6 つ |
| 35 | `35-windows-share-access.ps1` | FSx for Windows の共有レベルのアクセス権と、サーバーの暗号化の設定 |
| 40 | `40-fslogix-acl.ps1` | 両サービスの profiles、profiles_ca、odfc に、Microsoft が推奨する FSLogix の NTFS アクセス権 |
| 45 | `45-ontap-admin-group.ps1` | SVM の `BUILTIN\Administrators` に `AWS Delegated FSx Administrators` を追加（DataSync と両サービスの管理を同じグループにそろえる） |
| 50 | `50-dfs-servers.ps1` | DFS 名前空間サーバー 2 台の準備（役割、ローカル管理者、ルートの共有） |
| 55 | `55-dfs-namespace.ps1` | ドメイン型の名前空間 `\\<ドメイン>\dfs` とフォルダー 3 つ（DFS-Admins のユーザーとして作成） |
| 60、61 | `60-diskspd.ps1`、`61-ntttcp.ps1` | DiskSpd と NTttcp（版と SHA-256 を固定） |
| 70 | `70-rdsh-licensing.ps1` | セッションホストを RDS SAL のライセンスサーバーに向ける（[RDS SAL の手順](rds-sal-setup.md)の後に実行） |

構成図と各設定の理由は[検証アーキテクチャ](architecture.md)にあります。

## 2. 前提条件

| 項目 | 内容 | 確認の方法 |
|---|---|---|
| AWS アカウント | 管理者に近い権限（VPC、IAM ロール、Directory Service、FSx for ONTAP と FSx for Windows、EC2、Secrets Manager、SSM、S3 を作成できる） | 必要な操作は[前提条件](prerequisites.md)の「必要な IAM 権限」 |
| 認証 | AWS CLI v2 が IAM Identity Center（SSO）でサインインできる。長期のアクセスキーは使わない | `aws sso login --profile <名前>` の後に `aws sts get-caller-identity` |
| 手元の環境 | bash（macOS 標準の 3.2 で可）、Python 3、AWS CLI v2 | `bash --version`、`python3 --version`、`aws --version` |
| クォータ | 新しい VPC 1 つ、Elastic IP 1 つ、Managed AD 1 つ、FSx for ONTAP と FSx for Windows のファイルシステム 1 つずつを追加できる | Service Quotas のコンソール。必要な数は[前提条件](prerequisites.md)の「クォータ」 |
| 費用 | 既定の設定で 7 日間、約 816 USD（東京、2026-12 の Price List API の単価） | 内訳は[費用見積もり](cost-estimate.md)。大半はファイルシステム 2 つと Managed AD の時間課金 |

## 3. 設定値

`config/env.example` を `config/env` にコピーして編集します。`config/env` は git の対象外です。シークレットは書きません（パスワードは構築時に Secrets Manager が生成します）。

```bash
cp config/env.example config/env
```

| 設定 | 既定値 | 変える場面 | 制約と注意 |
|---|---|---|---|
| `AWS_PROFILE` | `default` | サインインに使うプロファイルが別の名前のとき | — |
| `REGION`、`AZ_A`、`AZ_C` | `ap-northeast-1`、`1a`、`1c` | 別のリージョンで作るとき | FSx for ONTAP の第 1 世代 Multi-AZ と FSx for Windows の Multi-AZ が両方使えるリージョン。AZ は 2 つの別の AZ |
| `PREFIX` | `fsxval` | 同じアカウントに 2 つ目の環境を作るとき | 英小文字、数字、ハイフンの 2〜16 文字。スタック名、エクスポート名、シークレット名、IAM のパスに入る |
| `VPC_CIDR` とサブネット 3 つ | `config/env.example` の値 | 既存のネットワークと将来つなぐ可能性があるとき | 接続する可能性のあるネットワークと重ならない範囲。`deploy.sh` は同じ CIDR の VPC があると止まるが、一部の重なりは検出しない |
| `ONTAP_ENDPOINT_RANGE` | `config/env.example` の値 | VPC_CIDR を変えたとき | FSx for ONTAP の Multi-AZ のエンドポイントの IP の範囲。どのサブネットにも使っていない範囲。WorkSpaces と同じ VPC で使う場合は、WorkSpaces の管理通信の範囲（198.19.0.0/16）と重ねない |
| `DOMAIN_NAME`、`SHORT_NAME` | `corp.fsxval.local`、`FSXVAL` | 既存のドメインと名前が重なるとき | NetBIOS 名は 15 文字以内 |
| `ONTAP_THROUGHPUT`、`WINDOWS_THROUGHPUT` | 256 | 性能試験の段階（512 など） | 選べる値はサービスと世代で違う。両方が受け付ける値にそろえる |
| `ONTAP_STORAGE_GIB`、`WINDOWS_STORAGE_GIB` | 1024 | 容量の試験 | 両方を同じ値にする |
| `SVM_NAME`、`SVM_NETBIOS` | `svmval01`、`SVMVAL01` | 名前の規則があるとき | クライアントは `\\<SVM_NETBIOS>.<DOMAIN_NAME>\<共有>` で接続する |
| インスタンスの型 3 つ | `t3.large`、`m6i.xlarge`、`m6in.2xlarge` | 費用を下げるとき、負荷を上げるとき | 負荷生成はネットワーク帯域が大きい型にする。型を下げると、クライアント側が先に上限に達する |
| `ONTAP_SMB_ENCRYPTION`、`WINDOWS_ENCRYPT_DATA` | `true`、`true` | 暗号化なしの性能を測るとき | 既定のままでは保護の状態が違う（第 6 章） |
| `ONTAP_MULTICHANNEL` | `true` | Multichannel なしの性能を測るとき | 新しい接続にだけ反映される |
| タグ 3 つ | `fsxn-vdi-validation` ほか | 費用の集計に使うタグを変えるとき | 全スタックとそのリソースに付く。削除後の確認にも使う |

## 4. 構築の手順

| 順 | コマンド | 結果の確認 |
|---|---|---|
| 1 | `aws sso login --profile <名前>` | `aws sts get-caller-identity` がアカウントを返す |
| 2 | `scripts/deploy.sh` | 確認のプロンプトに `y` と答える。01 の後に 02 と 03 を、その後に 03b と 04 を並行して作り、最後に 05 を作る。上の表の値で合計約 73 分。各スタックが `done:` と表示される。途中で失敗したら、表示されたログとスタックのイベントを読み、原因を直して `scripts/deploy.sh <番号>` で続きから実行する |
| 3 | `scripts/post-deploy.sh` | 手順 10〜61（AD のユーザー、両サービスの共有と設定、DFS、DiskSpd と NTttcp）がそれぞれ `Success` と表示される。ログは `results/logs/build/`。セッションホストの手順 70 と 80 は、RDS SAL の購読が先に要るので、引数なしの実行には含まれない（手順 6） |
| 4 | `scripts/run-on.sh Load01 scripts/remote/checks/z2-file-ops.ps1` | 両サービスで `create/read/delete OK`、`Encrypted` が `True` |
| 5 | `scripts/run-on.sh Rdsh01 scripts/remote/checks/z1-z3-smb-security.ps1` | 両サービスの `cifs/` チケットの暗号化タイプが AES-256。`Get-SmbMultichannelConnection` に両サービスの行がある |
| 6 | [RDS SAL の設定手順](rds-sal-setup.md)の「手順」の後に、`scripts/post-deploy.sh 70` を 2 回（間にセッションホストの再起動）、続けて `scripts/post-deploy.sh 80` | 手順 70 の 2 回目で両方のセッションホストが `LicensingType=4`。手順 80 で FSLogix のバージョン `3.26.826.17182` と、Remote Desktop Users に val-u001〜val-u004 が表示される |

### 4.1 RDP でのログオンの試験（B 系列）

FSLogix のプロファイルコンテナーは、ユーザーが RDP でセッションホストにログオンしたときに作られます。そのため B 系列は、load02 を利用者の PC に見立て、そこから `mstsc` でログオンします。スクリプトは `scripts/remote/b/` にあります。

| 順 | コマンド | 内容 |
|---|---|---|
| 1 | `SCRIPT_ARGS="Location=\\<SVM の SMB 名>\profiles_ca" scripts/run-on.sh Rdsh01 scripts/remote/b/fslogix-config.ps1`（Rdsh02 も同じ） | FSLogix の `VHDLocations` を試験する共有に向ける。FSx for Windows を試すときは `\\<FSx for Windows の DNS 名>\profiles_ca` |
| 2 | `scripts/run-on.sh Load02 scripts/remote/b/driver-autologon.ps1`、続けて load02 を再起動 | load02 のコンソールに val-u010 が自動でサインインする |
| 3 | `SCRIPT_ARGS="User=val-u003 Host=rdsh01 Seconds=600" scripts/run-on.sh Load02 scripts/remote/b/rdp-logon.ps1` | val-u010 のデスクトップで `mstsc` が起動し、試験ユーザーでログオンする。`Seconds` の後に `mstsc` を閉じる（セッションは切断の状態で残る） |
| 4 | `scripts/run-on.sh Rdsh01 scripts/remote/b/session-status.ps1` | セッションの一覧と、FSLogix のイベント（25 = プロファイルの読み込み） |
| 5 | `SCRIPT_ARGS="User=val-u003" scripts/run-on.sh Rdsh01 scripts/remote/b/session-logoff.ps1` | サインアウトし、FSLogix がコンテナーを切り離す（イベント 31） |
| 6 | 試験の終わりに `SCRIPT_ARGS="Disable=1" scripts/run-on.sh Load02 scripts/remote/b/driver-autologon.ps1` | 自動サインインを解除し、レジストリのパスワードを消す |

試験ごとの判定材料は、次のスクリプトで集めます。

| スクリプト | 実行先 | 記録する内容 |
|---|---|---|
| `b/evidence.ps1`（`User=`、`SinceMinutes=`、任意で `Marker=write` か `read`） | セッションホスト | 一時プロファイルかどうか、コンテナーが接続されているか（`container_attached`）、認証の成功（イベント 1149）からシェルの開始（イベント 22）までの秒数、FSLogix のイベントとログのエラー、SMB クライアントの切断と再接続のイベント、SMB の接続の状態。`Marker` はプロファイルの中のファイルに乱数を書くか読む |
| `b/container-files.ps1`（`Location=`、`User=`） | Mgmt01 | ユーザーのコンテナーのフォルダーにあるファイル（ロックや一時ファイルが残っていないか） |
| `checks/a13-open-files.ps1` | Mgmt01 | 両サービスで開いているファイル（VHDX を誰が開いているか） |
| `b/nic-blip.ps1`（`Seconds=`、記録の読み出しは `Read=1`） | セッションホスト | ネットワークアダプターを指定の秒数だけ無効にして戻す。SSM も切れるので、20 秒後に動くタスクで実行する。戻らなかったときのために、起動時にアダプターを有効にするタスクも登録する（EC2 の再起動で戻る） |
| `b/b11-restore.ps1`（`Target=ontap` か `windows`、`Action=snapshot`、`corrupt`、`restore`、`cleanup`） | Mgmt01 | スナップショットの作成、VHDX の先頭 1 MiB の破壊、SMB の以前のバージョンのパス（`@GMT-...`）からの復元と所要時間。FSx for Windows のシャドウコピーはフェイルオーバーの整合性確認を長くするので、F 系列の前に `cleanup` で消す |
| `scripts/b16-logon-times.sh <ラベル> <ユーザー> <ホスト> [回数]` | 手元 | ログオンを繰り返し、秒数と FSLogix の `loadProfile time` を CSV（`results/b/`）に書く。初回はコンテナーを作るので、1 回目を慣らしとして除く |

ODFC のコンテナーは、`fslogix-config.ps1` に `Odfc=1` を足すと同じ場所に作られます。`Odfc=0` で無効に戻します。

`rdp-logon.ps1` が受け付けるユーザーは、RDS SAL を購読した val-u001〜val-u004 だけです。License Manager のライセンスサーバーを使うセッションホストに、購読していないユーザーがログオンすると、そのユーザーが自動で購読され、課金が始まります（[RDS SAL の設定手順](rds-sal-setup.md)の「課金の始まりと終わり」）。load02 で自動サインインする val-u010 は購読していないので、セッションホストにはログオンさせません。

`mstsc` は、ログオンしているユーザーのデスクトップで起動する必要があります。対話なしのスケジュールタスク（セッション 0）から起動した `mstsc` は、一度も接続しませんでした。そのため load02 に val-u010 を自動でサインインさせ、そのデスクトップで動くタスクから `mstsc` を起動しています。自動サインインのパスワードはレジストリに平文で書かれます。使い捨ての試験用クライアントだけで使ってください。

ファイルシステムを使わずにログオンの手順だけを試すときは、`scripts/run-on.sh Dfsn02 scripts/remote/b/dev-share.ps1` で dfsn02 のローカルディスクに FSLogix 用の共有を作り、手順 1 の `Location` に `\\dfsn02.<ドメイン名>\fslogix-dev` を指定します。削除は `SCRIPT_ARGS="Remove=1"` を付けて同じスクリプトを実行します。

手順 3 と 4 の結果が期待と違う場合は、第 7 章のつまずきやすい点を先に読んでください。

試験の進め方は[テスト計画](test-plan.md)、各試験の手順と結果は[テストマトリクス](test-matrix.md)にあります。インスタンスに 1 本のスクリプトを送るときは `scripts/run-on.sh <インスタンス> <スクリプト>` を使います。スクリプトの先頭には、スタックの出力から作った `$Cfg`（ドメイン名、各ファイルシステムの DNS 名、シークレット名）が自動で付きます。パスワードは `$Cfg` に入らず、各スクリプトがインスタンス上で Secrets Manager から読みます。

## 5. 削除の手順

```bash
scripts/teardown.sh
```

確認のために `PREFIX` の値を入力すると、スタックを逆順に削除します。続けて、シークレット 3 つ（`<prefix>/test-users`、`<prefix>/directory-admin`、`<prefix>/fsxadmin`）を復旧期間なしで削除し、残ったバックアップとタグ付きのリソースを一覧します。AD のユーザーとグループはディレクトリと一緒に、共有とアクセス権はファイルシステムと一緒に消えます。削除すると、`results/` の外にあるものは戻せません。残したい結果、ログ、費用の記録は、削除の前に `results/` から別の場所へ移してください。

シークレットを復旧期間なしで削除するのは、復旧期間中は同じ名前のシークレットを作れず、同じ `PREFIX` での再構築が失敗するためです。削除で消えたファイルや設定は戻せません。CloudFormation は、ファイルシステムとボリュームの削除時に最終バックアップを作りました（作り直しの削除で 7 件）。バックアップは残る間、料金がかかります。`teardown.sh` は、この実行の開始後に作られた両ファイルシステムのバックアップを削除します。残したいときは `KEEP_FINAL_BACKUPS=1` を付けます。

## 6. 本番に取り入れるときの読み替え

検証の設定は、比べやすさと消しやすさを優先しています。本番では次の点を見直します。

| 項目 | この検証の設定 | 本番で検討すること |
|---|---|---|
| Active Directory | 新しい AWS Managed Microsoft AD。管理に組み込みの Admin を使う | 既存の AD（自己管理を含む）に参加させる。ファイルシステムを管理する専用のグループと、権限を委任した OU を用意する。FSx for ONTAP の SVM の管理グループと、FSx for Windows の管理グループ（既定は `AWS Delegated FSx Administrators`）に、そのグループを指定する |
| 保存時の暗号化 | 両サービスとも、AWS 管理の KMS キー（`alias/aws/fsx`） | 鍵の管理を自分で行う必要があれば、カスタマー管理キーを指定する。両サービスの文書は、すべてのファイルシステムが保存時に AES-256 で暗号化されると書いている（FSx for ONTAP と FSx for Windows の「Encryption of data at rest」）。テンプレートは `KmsKeyId` を指定していないので既定のキーになる |
| 転送中の暗号化 | 両サービスとも SMB の暗号化を要求する | FSx for ONTAP の第 1 世代は、東京リージョンでは Nitro による自動の転送中の暗号化の対象外（2026-12 時点の AWS の文書）。SMB の暗号化を要求するか、署名だけにするかを、性能の要件と合わせて決める |
| 共有レベルのアクセス権 | 両サービスとも `Everyone` にフルコントロール。アクセスは NTFS のアクセス権で決める | 同じ方式にするなら、NTFS のアクセス権の設計と棚卸しを手順に入れる。共有レベルでも絞る場合は、FSLogix のコンテナー作成に必要な権限（変更）を残す |
| FSLogix の NTFS アクセス権 | Microsoft の推奨（CREATOR OWNER に変更、管理グループにフルコントロール、利用者のグループにこのフォルダーだけ変更） | 利用者のグループと管理グループを、自分の組織のグループに置き換える |
| ONTAP の管理 API の証明書 | 管理用の REST API の呼び出しで、証明書の検証を省略している（VPC の中だけの通信） | 管理エンドポイントの証明書を信頼するか、ONTAP の CLI（SSH）を使う |
| バックアップ | 自動バックアップは無効（保持日数 0）、Snapshot のポリシーはなし | 自動バックアップと Snapshot を有効にする。FSx for ONTAP は SnapMirror や FlexClone も選択肢になる |
| ネットワーク | 1 つの VPC に、NAT ゲートウェイを 1 つ | 既存の VPC やオンプレミスとの接続。Multi-AZ のエンドポイントの範囲が、接続するネットワークの経路と重ならないこと |
| 容量とスループット | 両方 1,024 GiB、256 MBps | ユーザー数とコンテナーの大きさから見積もる。FSLogix の `SizeInMBs` の既定は 30,000 MB |

## 7. つまずきやすい点

構築中に実際に起きたことと、その対処です。どれもスクリプトに反映済みです。

| 起きたこと | 原因 | 対処（反映先） |
|---|---|---|
| EC2 が AD に参加せず、SSM にも登録されなかった | Windows Server 2025 の AMI に AWS CLI が入っていないため、UserData の `aws` コマンドが失敗した | UserData で AWS Tools for PowerShell の `Get-SECSecretValue` を使う（`05-compute.yaml`） |
| `New-FSxSmbShare` が「NonInteractive mode」で失敗した | `-Credential` を省くと資格情報を対話で求める。SSM のセッションは対話できない | `-Credential $Using:cred` を渡す（手順 30） |
| FSx for Windows の共有で NTFS のアクセス権を変更できなかった（Access is denied） | 新しい共有の共有レベルのアクセス権が `Everyone` の読み取りだった。Admin が FSx for Windows の管理グループに入っていなかった | 共有を `Everyone` のフルコントロールにする（手順 35）。Admin をグループに追加し、SMB のセッションとチケットを破棄してから実行する（手順 10、40） |
| FSx for Windows のリモート管理で、変数や `Get-Help -Full` が使えなかった | エンドポイントが制限付きの言語モードで動く | 1 つのスクリプトブロックに FSx for Windows のコマンドを 1 つ。値は `$Using:` で渡す（手順 30、35） |
| ONTAP の REST の URL が空になった | PowerShell 5.1 が `"$uuid?fields=..."` の `?` を変数名の一部として読んだ | `${uuid}` と書く（手順 25） |
| 既存のクライアントで、SMB の暗号化や Multichannel の設定が反映されなかった | どちらも新しい接続にだけ反映される | 設定後にクライアントをサインアウトするか再起動する |
| 既存のスタックに `deploy.sh` を初めて流すと、変更セットでは「変更なし」だったのに全リソースが UPDATE になった | `deploy.sh` が付けるタグ（`Prefix`）が既存のリソースになかった。スタックのタグは全リソースに伝わる | タグの追加はその場の更新で、置き換えは起きなかった（2026-12-12、01〜04）。タグを変えるときは、変更セットにも同じ `--tags` を付けて確かめる |
| SSM の状態が Success でも、スクリプトの途中のエラーが見えないことがあった | Success は PowerShell の終了状態だけを表す | `ssm_run` は標準出力と標準エラーの全文を S3 経由でログに保存する。ログの `---- stderr ----` の下を確認する |
