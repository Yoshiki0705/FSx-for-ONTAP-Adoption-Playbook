# 前提条件

このページは、`scripts/deploy.sh` を実行する前に、自分のアカウントとリージョンで確かめることをまとめています。構築の手順は[構築の手順](getting-started.md)にあります。

## 1. リージョンと AZ

| 項目 | 内容 |
|---|---|
| リージョン | Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の第 1 世代 Multi-AZ と、Amazon FSx for Windows File Server（以下 FSx for Windows）の Multi-AZ、AWS Directory Service が、すべて提供されているリージョン。検証は ap-northeast-1（東京）で行った |
| FSx for ONTAP の世代 | 検証は第 1 世代（`MULTI_AZ_1`）。東京は、AWS の文書の提供表で第 1 世代と第 2 世代が提供され、第 3 世代の記載はなかった（2026-12 時点） |
| AZ | 2 つ。AZ の名前（`ap-northeast-1a` など）と、AZ の ID（`apne1-az4` など）の対応はアカウントごとに違う。ファイルシステムのサブネットは、同じアカウントの 2 つの AZ に置く |
| 認証 | AWS CLI v2 が IAM Identity Center（SSO）でサインインできる。長期のアクセスキーは使わない。セッションの有効期間より長い試験の途中で失効したら、`aws sso login` を実行し直す。`scripts/lib/common.sh` は、失効を検出すると同じ呼び出しを待って再試行する |

## 2. 手元のツール

| ツール | 用途 |
|---|---|
| bash（macOS 標準の 3.2 で可） | `scripts/*.sh` の実行 |
| AWS CLI v2 と `session-manager-plugin` | AWS の操作と、Session Manager のポートフォワード |
| Python 3 | `perf_summary.py` などの集計 |
| `cfn-lint`、`shellcheck`（任意） | テンプレートとスクリプトを変更するときの検査 |

## 3. クォータ

既定の上限で足りるかを、構築の前に Service Quotas で確認します。この構成は、次の数を追加します。

| 項目 | この構成で追加する数 |
|---|---|
| VPC | 1 |
| Elastic IP | 1（NAT ゲートウェイ） |
| AWS Managed Microsoft AD | 1 |
| FSx for ONTAP のファイルシステム | 1（スループットキャパシティ 256〜1,024 MBps、SSD 1,024 GiB） |
| FSx for Windows のファイルシステム | 1（スループットキャパシティ 256〜1,024 MBps、SSD 1,024 GiB） |
| EC2 の標準オンデマンド vCPU | 実行中の最大で約 40 |

## 4. ライセンスと利用条件

| 項目 | 必要なこと |
|---|---|
| Windows Server（EC2） | ライセンス込みの AMI を使う。追加費用は EC2 の時間単価に含まれる |
| 同時 RDP が 3 セッション以上 | RDS のライセンスが要る。AWS License Manager のユーザー単位サブスクリプション（[RDS SAL の設定手順](rds-sal-setup.md)）、CAL、または猶予期間のいずれか |
| FSLogix の利用資格 | Microsoft 365 E3/E5 など、Microsoft の一覧にあるライセンスのいずれか |
| セッションホストの OS | Windows Server 2025（Microsoft 365 Apps のサポート対象）。この構成は全クライアントを 2025 にそろえている |
| インターネット接続 | Microsoft 365 の認証と Microsoft 365 Apps のインストールに使う。NAT ゲートウェイが担う（FSLogix と DiskSpd は S3 に置いたものを取得するので、NAT を要しない） |

## 5. 必要な IAM 権限

実行するロールが持つべき操作の範囲です。`<prefix>` は `config/env` の `PREFIX` です。

| 区分 | 操作 | 範囲 |
|---|---|---|
| 実行者（構築・削除） | `cloudformation:*` | スタック名 `<prefix>-*` |
| 同上 | `ec2:` の VPC、サブネット、ルートテーブル、NAT ゲートウェイ、Elastic IP、セキュリティグループ、インスタンス、ボリューム、タグ、VPC エンドポイント（S3 ゲートウェイ）の作成・変更・削除 | `config/env` のタグが付いたもの |
| 同上 | `ds:CreateMicrosoftAD`、`ds:DeleteDirectory`、`ds:Describe*` | 新しいディレクトリのみ |
| 同上 | `fsx:CreateFileSystem`、`CreateStorageVirtualMachine`、`CreateVolume`、`Update*`、`Delete*`、`Describe*`、`TagResource` | タグ付きのリソースのみ |
| 同上 | `iam:CreateRole`、`PutRolePolicy`、`AttachRolePolicy`、`PassRole`、`CreateInstanceProfile`、`DeleteRole` ほか | パス `/<prefix>/` のロールのみ |
| 同上 | `ssm:SendCommand`、`StartSession`（ポートフォワードを含む）、`GetCommandInvocation`、`CreateAssociation` | タグ付きのインスタンス |
| 同上 | `secretsmanager:CreateSecret`、`GetSecretValue`、`DeleteSecret` | `<prefix>/` 配下のシークレット |
| 同上 | `s3:CreateBucket`、`PutObject`、`GetObject`、`DeleteObject`、`DeleteBucket` | バケット `<prefix>-*` |
| 同上 | `datasync:Create*`、`StartTaskExecution`、`Describe*`、`Delete*` | DataSync を使う試験だけ |
| 同上 | `cloudwatch:GetMetricData`、`PutMetricData`、`logs:*` | `<prefix>` の名前空間とロググループ |
| 同上 | `license-manager:*` とサービスリンクロールの作成（`iam:CreateServiceLinkedRole`） | RDS SAL を選んだ場合のみ。License Manager のサービスリンクロールは、初回の購読で作られる |
| 同上 | `pricing:GetProducts`、`ce:GetCostAndUsage` | 費用の追跡 |
| EC2 のインスタンスロール（新規） | `AmazonSSMManagedInstanceCore`、`AmazonSSMDirectoryServiceAccess`、`CloudWatchAgentServerPolicy` | — |
| 同上 | `secretsmanager:GetSecretValue`、`s3:GetObject`、`s3:PutObject`、`fsx:Describe*`、`cloudwatch:GetMetricData` | 管理者のシークレット、検証用バケットの接頭辞、読み取りのみ |
