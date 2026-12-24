# infrastructure

検証環境を作る CloudFormation のテンプレートです。`scripts/deploy.sh` が `config/env` の値をパラメーターとして渡し、番号の順にスタックを作ります。`cfn-lint` で検査しています。

| テンプレート | 内容 | 前提 |
|---|---|---|
| `01-network.yaml` | VPC、サブネット、NAT ゲートウェイ、S3 ゲートウェイエンドポイント、セキュリティグループ、インスタンス用の IAM ロール、成果物用の S3 バケット、管理者パスワードのシークレット | なし |
| `02-directory.yaml` | AWS Managed Microsoft AD（Standard）と、VPC の DHCP オプション | 01 |
| `03-fsx-ontap.yaml` | FSx for ONTAP のファイルシステム（第 1 世代、Multi-AZ） | 01 |
| `03b-ontap-svm.yaml` | AD に参加した SVM とボリューム | 02、03 |
| `04-fsx-windows.yaml` | FSx for Windows のファイルシステム（Multi-AZ、AD に参加） | 02 |
| `05-compute.yaml` | Windows Server 2025 の EC2 インスタンス 7 台（起動時に AD に参加） | 01、02 |

- ネットワークの範囲（`VpcCidr`、サブネット 3 つ、FSx for ONTAP のエンドポイントの範囲）には、テンプレートの既定値がありません。`config/env` の値を `deploy.sh` が渡します。例は `config/env.example` にあります
- `deploy.sh` を単独で使わずにテンプレートを直接デプロイするときは、これらのパラメーターを自分で指定してください
- スタックの分割と作成順の理由は、[アーキテクチャ](../docs/architecture.md)の「IaC の構成と削除順」にあります
- SMB 共有、NTFS のアクセス権、AD のユーザーとグループは CloudFormation で作れないので、`scripts/post-deploy.sh` が作ります
