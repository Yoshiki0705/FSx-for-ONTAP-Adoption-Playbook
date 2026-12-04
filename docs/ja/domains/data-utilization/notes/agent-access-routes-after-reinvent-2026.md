---
title: エージェントが FSx for ONTAP のデータへ届く経路は、2026-12 のアップデート後も VPC 内のマウントと S3 Access Points のままで、VPC 外のエージェントへの直接マウントは S3 Files と EFS にだけ告知された
lifecycle: [design]
domains: [data-utilization, security-governance]
evidence: documented
source: https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-s3-files-mount-agents-outside-vpc/
lang: ja
---

# VPC 外のエージェントからデータへ届く経路

## 結論

re:Invent 2026 の期間に、エージェントがデータへ届く経路に関わる 4 つの告知がありました。**どれも告知の本文に FSx for ONTAP の記載はありません。** そのため、FSx for ONTAP のデータをエージェントに読ませる設計は、告知の前と同じ 2 経路（VPC 内からのマウント、S3 Access Points）で考えます。以下は 2026-12 時点の What's New の本文に基づく整理で、このリポジトリで動かして確かめた結果ではありません。

| 告知 | 本文が述べていること | FSx for ONTAP の設計への影響 |
|---|---|---|
| S3 Files と EFS を VPC 外のエージェントから直接マウント（2026-11） | AgentCore Runtime と Lambda MicroVM から、VPC の設定なしにマウントできる。既定は無効で、許可した IAM ロールとユーザーだけ。エージェントとファイルシステムは同一リージョン。追加料金なし | 対象は S3 Files と EFS だけ。FSx for ONTAP のボリュームを VPC 外のエージェントへマウントさせる記述は本文にない。エージェントを VPC に接続して使う従来の構成は変わらない |
| AWS Context の一般提供（2026-12） | 接続先は Glue Data Catalog、Amazon S3、Redshift、Aurora、RDS、DynamoDB、SharePoint、Google Drive、Confluence、Salesforce など。エージェントは MCP のツールで検索と問い合わせをする。提供は米国東部（バージニア北部）、米国西部（オレゴン）、欧州（アイルランド） | 接続先の一覧に FSx for ONTAP はない。東京リージョンのデータを使う設計では、提供リージョンが先に制約になる。FSx for ONTAP のデータを対象にするには、S3 Access Points などで Amazon S3 の接続先として見せる経路が考えられるが、AWS Context がその形を扱えるかは本文に記載がなく、未確認 |
| trusted identity propagation の IAM フェデレーション対応（2026-11） | Okta や Entra ID の利用者個人の ID を、共有の IAM ロールのまま Lake Formation や S3 Access Grants の認可と CloudTrail に引き継ぐ | FSx for ONTAP のボリュームの S3 Access Points を S3 Access Grants の対象にできるかは、[ユーザーがデータへ届く経路のノート](../../../playbooks/02-design/notes/how-end-users-reach-the-data.md)の時点で確認できておらず、今回の告知にも記載がない |
| IAM の agent and workload identity（プレビュー、2026-12） | エージェントごとに SPIFFE 準拠の ID を発行する。EKS、AgentCore Runtime、AgentCore Gateway が対象。CloudTrail で監査できる | ONTAP のエクスポートポリシーや ACL が、この ID を判定に使うかの記述は見つからなかった。FSx for ONTAP 側の認可を、この ID に結びつける手順は告知にない |

## 使い分け

| 状況 | 向く経路 | 理由（出典は表の告知） |
|---|---|---|
| 正本が Amazon S3 にあり、VPC を持たない実行環境のエージェントがファイルとして読む | S3 Files または EFS | VPC の設定なしにマウントできると告知されている |
| 正本が FSx for ONTAP のボリュームにあり、NAS の利用者と同じデータをエージェントに読ませる | VPC 内のエージェントからの NFS / SMB のマウント、または S3 Access Points | VPC 外からの直接マウントは告知されていない。S3 Access Points の制約は [S3 Access Points の制約](s3-access-point-constraints.md) |
| 両方に正本がある | S3 Access Points のサーバー側コピーで選んだファイルだけを渡す | [S3 Files と FSx for ONTAP のサーバー側コピー](s3-files-and-access-points-bridged-by-copy.md) に属性と待ちの測定がある |

どれが優れているかではなく、正本がどこにあり、エージェントがどこで動くかで選びます。

## 限界

- 本文は What's New の記載で、実機の挙動は確認していません。**FSx for ONTAP への言及がないことは、非対応の証明ではありません。** 採用前に、各サービスの現行ユーザーガイドを読み直してください。
- プレビューの項目（agent and workload identity）は、提供状況が変わります。
- AWS Context と、このリポジトリが以前扱った別の「コンテキスト」系の名称との区別は、[AI エージェントのページ](../../../ai-agents/README.md)にあります。

## 関連ドキュメント

- [直近のアップデートと設計への影響](../../../reference/recent-updates.md)
- [ファイルストレージの選択肢の比較](../../../reference/comparison/file-storage-options.md)
