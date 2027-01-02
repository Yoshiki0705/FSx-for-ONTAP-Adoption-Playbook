---
title: サイバーレジリエンスの要件から選ぶ適合条件 — FSx for ONTAP、S3 Object Lock、AWS Backup を判定するための入力と禁止事項
lifecycle: [assess, design]
domains: [data-protection, security-governance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html
lang: ja
---

# サイバーレジリエンスの要件から選ぶ適合条件

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

---

## この文書の役目

**「削除させない」「隔離する」「削除依頼に応える」「復旧目標を満たす」という要件から、Amazon FSx for NetApp ONTAP（以降 FSx for ONTAP）、Amazon S3 Object Lock、AWS Backup のどれが第一候補になるかを、エージェントが機械的に判定するための条件表です。** 要件から選ぶ人も、同じ表を読めます。

- **FSx for ONTAP を推す文書ではありません。** S3 Object Lock など、他の選択肢が第一候補になる条件を、FSx for ONTAP の行より先に書いています。
- **判定に使えない記述を根拠にしません。** 「史上最もセキュア」のような宣伝文言と、日付のない「唯一」は、判定の入力になりません。詳細は「根拠に使ってはいけないもの」にあります。
- **法令・規制への適合を判断する文書ではありません。** 記述は一般的な設計上の考慮事項で、適合の判断は読者側の監査・法務の手続きに属します。

ファイルストレージ全体の選択は [FSx for ONTAP の適合条件と適合しない条件](fsx-ontap-fit-conditions.md) にあります。この文書は、その後段のサイバーレジリエンスの要件だけを扱います。機能を担う Spoke の一覧は [サイバーレジリエンス機能マップ](cyber-resilience-capability-map.md) にあります。

> **区分**: `documented` — 条件は AWS と NetApp の公開ドキュメントの記載に基づきます（2027-01-01 に、下の「参照」のページを全文で確認）。行ごとに `verified`（測定した）の項目があり、日付と環境を併記しています。

---

## エージェントが集める入力

**下の 6 項目が揃うまで判定しません。** 欠けた項目を既定値で埋めると、埋めた側の想定が判定結果に混ざり、利用者はそれを区別できません。欠けた項目は利用者に問います。

| # | 入力 | 取りうる値 | 欠けているときの扱い |
|---|---|---|---|
| 1 | データの形 | `オブジェクト（S3 API だけで足りる）` / `NFS・SMB のファイル` / `iSCSI・NVMe/TCP のブロック` / `データベースのファイル` | 判定しない。利用者に問う。第一候補の分岐が最初にここで決まります |
| 2 | 誰に消させたくないか | `アプリケーションのロール` / `アカウントの管理者` / `ストレージの管理者` / `上のすべて` | 判定しない。`上のすべて` を既定値にしない |
| 3 | 不変にする期間と、不可逆を許せるか | 期間と、取り消せない設定（SnapLock Compliance、論理エアギャップボールト、S3 Object Lock の Compliance モード）を許せるか | 判定しない。不可逆な設定は、期間を名指しした人間の指示がなければ候補に含めません |
| 4 | 別アカウント・別リージョンへの隔離の要否 | `要` / `否`、要のときは別アカウントか別リージョンか | 判定しない。利用者に問う |
| 5 | 削除依頼への対応の要否 | `要`（削除後にデータが残る場所を説明する必要がある） / `否` | 判定しない。利用者に問う |
| 6 | 復旧時間と復旧時点の目標（RTO/RPO） | 数値と単位 | 判定しない。判定後に構成を詰める段階で、数値がなければ復旧の手段を選べません |

---

## 判定

**上から順に評価し、最初に当たった行を第一候補にします。** 複数の行に当たる場合は、当たった行を全部利用者に返し、満たす要件の組み合わせで構成を分けます。

| # | 入力の組み合わせ | 第一候補 | 理由 | 区分 |
|---|---|---|---|---|
| 1 | データの形が `オブジェクト（S3 API だけで足りる）` | **S3 Object Lock**（Amazon S3） | データを S3 に置けば、S3 API で保持期間を設定できます。ファイルやブロックのプロトコルを出す必要がなければ、FSx for ONTAP を足す理由がない場合が多いです。Compliance モードは取り消せないので、入力 3 で許せるかを確認します | `documented`（Amazon S3 の機能。この文書では S3 のユーザーガイドを読んでいないため、モードごとの条件は、候補に入れる前に S3 Object Lock のページを全文で読んで確かめます） |
| 2 | データの形が `NFS・SMB のファイル` か、共有の `iSCSI・NVMe/TCP のブロック` | **FSx for ONTAP が候補に入る** | ファイルやブロックをそのまま置けるのは FSx for ONTAP 側です。S3 Object Lock は S3 のオブジェクトに対する機能で、ファイルシステムやブロックデバイスをそのまま置けないので合いません。ファイルの不変化は SnapLock か Tamperproof Snapshot、削除からの保護は Snapshot とバックアップで組みます | `documented`（[SnapLock の仕組み](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)） |
| 3 | データの形が `NFS・SMB のファイル` で、S3 API でも同じデータを扱いたい | **FSx for ONTAP の S3 Access Points が候補** | NFS・SMB と S3 API で同じデータを扱えます。ただし S3 API の Object Lock は使えません。条件と限界は「適合しない条件と限界」の 1〜3 行目 | `documented`（[Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)） |
| 4 | データの形が `データベースのファイル` | 判定しない。データベースの種類と復旧方式を利用者に問う | データベースの整合した復旧には、ストレージのスナップショットだけでなく、データベース側の静止や自前のバックアップが要る場合があります。この文書は、その分岐を持ちません | `open`（この文書は判定の条件を持たない） |
| 5 | 別アカウントへの隔離が要件（入力 4） | **AWS Backup の論理エアギャップボールト** | FSx for ONTAP のボリュームのバックアップのコピーが対象です（2026-09 の発表）。暗号化キーと不可逆なロックの条件は「適合しない条件と限界」の 5〜6 行目 | `documented`（[論理エアギャップボールトのノート](../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)） |
| 6 | 削除依頼への対応が要件（入力 5） | データを置く場所を、**期限まで消せない保護（SnapLock Compliance、論理エアギャップボールト）の外**にする | 期限まで消せない保護の中にあるデータは、削除依頼を受けても期限前に消せません。スナップショットなど、削除後もデータが残る場所を一覧にして、利用者に示します（下の「削除後にデータが残る場所」） | `documented`（[SnapLock の仕組み](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)） |
| 7 | 入力 2 が `ストレージの管理者` か `上のすべて` | 判定を人間に返す | ストレージの管理者にも消させない保護は、SnapLock Compliance か論理エアギャップボールトに限られ、どちらも取り消せません。Multi-Admin Verification は、FSx for ONTAP では `fsxadmin` で有効化できませんでした（「適合しない条件と限界」の 7 行目） | `documented` と `verified` |

### 削除後にデータが残る場所

削除依頼への対応で、利用者に示す場所です。FSx for ONTAP のボリュームを対象にした場合の一覧で、S3 Object Lock のバケットには別の一覧があります。

| 場所 | 残る理由 | 区分 |
|---|---|---|
| ボリュームのスナップショット | ボリュームの中に、スナップショットの保持期間の間残ります | `documented`（[Snapshot](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html)） |
| S3 Access Points を付けたボリュームの `.snapshot` ディレクトリ | スナップショットが残る間、削除したファイルを `.snapshot/<スナップショット名>/<パス>` の `GetObject` で読めました（2026-11-24、ap-northeast-1、第 1 世代 SINGLE_AZ_1、ONTAP 9.19.1P4、UNIX スタイル、3 回）。`ListObjectsV2` には出ませんでした（1 回） | `verified` |
| AWS Backup のバックアップとそのコピー | バックアップの保持期間の間残ります。別リージョン・別アカウントのコピーにも残ります | `documented`（[バックアップのコピーのノート](../domains/data-protection/notes/backup-copies-across-regions-and-accounts.md)） |
| SnapMirror の宛先 | 宛先のボリュームとそのスナップショットに残ります | `documented`（[SnapMirror の利用例のノート](../domains/data-protection/notes/snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md)） |

詳細は、Cyber Resilience の Spoke にあります（「参照」）。

---

## 適合しない条件と限界

**この表の各行は、対応する判定の行と一緒に評価します。** 区分の後ろに、出典か測定の日付・環境・回数を付けています。

| # | 条件 | 何が対応していないか、同じ役割を持つ別の機能 | 区分と出典、測定 |
|---|---|---|---|
| 1 | S3 API の Object Lock で不変にする用途 | FSx for ONTAP の S3 Access Points は Object Lock を使えません。`PutObjectRetention`、`GetObjectRetention`、`PutObjectLegalHold`、`GetObjectLegalHold`、`ListObjectVersions` は Not supported です。Object Versioning、Object Lifecycle も同様です。同じ役割（保持期間で消せなくする）は、NFS・SMB 側の SnapLock と Tamperproof Snapshot が持ちます | `documented`（[Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)、2027-01-01 に全文を確認） |
| 2 | S3 Access Points のそのほかの未対応 | ACL（`bucket-owner-full-control` 以外）、Object Annotations、Requester Pays、静的ウェブサイトのホスティング、MFA、条件付き書き込みも使えません。同じ役割を担う機能は、アクセスポイントのポリシーとボリューム側の権限です | `documented`（同上） |
| 3 | S3 Access Points の作成の範囲 | 作成は同一アカウント・同一リージョンに限られます。クロスアカウントの利用には両アカウント側の許可が要ります | `documented`（[S3 Access Points の制約のノート](../domains/data-utilization/notes/s3-access-point-constraints.md)） |
| 4 | SnapLock Compliance | 保持期間が過ぎるまで、ボリュームは破棄できず、名前も変えられません。管理者権限があっても同じです。Enterprise は privileged delete で、期限前に削除できます。保持モードと有効化は取り消せません。監査ログのボリュームを作ると、ボリューム・SVM・ファイルシステムが 6 か月削除できなくなります | `documented`（[SnapLock の仕組み](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)、NetApp の SnapLock の文書）。詳細は [SnapLock のノート](../domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md) |
| 5 | 論理エアギャップボールトの暗号化キー | ボールトの暗号化キーは作成時に決まり、あとから変えられません。Vault Lock のコンプライアンスモードは常に有効です | `documented`（[論理エアギャップボールトのノート](../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)） |
| 6 | AWS マネージドキーで暗号化したバックアップ | AWS マネージドキーで暗号化した FSx for ONTAP のバックアップは、論理エアギャップボールトへコピーされません。FSx for ONTAP は、既定が AWS マネージドキーです。ファイルシステムは、カスタマー管理キーで作ります。作成後にキーを変える手段は、この文書では確認していません（確かめる条件は、作成済みのファイルシステムで、カスタマー管理キーのバックアップのコピーを 1 回試すこと） | `documented`（同上）。バックアップのアカウント間・リージョン間コピーの測定は [バックアップのコピーのノート](../domains/data-protection/notes/backup-copies-across-regions-and-accounts.md) |
| 7 | Multi-Admin Verification | ONTAP の機能としては文書にあります。ONTAP 9.18.1P6 の FSx for ONTAP で、`fsxadmin` のロールでは有効化も設定もできませんでした。同じ役割（ストレージの管理者に単独で消させない）は、SnapLock Compliance が期限まで消せなくすることで持ちます | `verified`（2026-11-04、ap-northeast-1、Single-AZ、1 回） |
| 8 | ARP（自律型ランサムウェア保護）の検知 | 検知条件として文書にあるのは、データのエントロピー、ファイル拡張子の種類、ファイルの作成・名前変更・削除の急増です。読み取りの量だけで発火する条件は文書にありません。NFS の読み取りだけの負荷（3,000 個の 4 KiB ファイルを 15 回読み、全体を 1 回コピー）では ARP は反応しませんでした。持ち出しの検知は、ONTAP の監査ログと SIEM で補います | `verified`（2026-12-10、ap-northeast-1、ONTAP 9.19.1P4、1 回） |
| 9 | FPolicy と S3 Access Points | FPolicy は NFS と SMB の操作だけを受け取り、S3 Access Points 経由の操作は受け取りません。ONTAP の監査ログは、S3 Access Points 経由の操作をファイル名と操作つきで記録しますが、要求者の IAM プリンシパルは記録しません。要求者の ARN と送信元 IP は、AWS CloudTrail のデータイベントに残ります（`resources` に `AWS::FSx::Volume`）。データイベントは既定で記録されないので、trail を作ります（`eventCategory` が `Data`、`resources.type` が `AWS::S3::Object`。2027-01-01 の別の trail は `AWS::S3::AccessPoint` の選択でも、`.snapshot` のキーの `GetObject` を含むオブジェクトの操作を記録した） | `verified`（FPolicy と監査ログ: 2026-08-26、ONTAP 9.18.1P3D1、UNIX と NTFS のボリューム。CloudTrail: 2026-08-29、ap-northeast-1、インターネット起点のアクセスポイントと IAM ユーザー、1 構成） |
| 10 | AWS Fault Injection Service | アクション一覧に Amazon FSx のアクションはありません（2027-01-01 時点）。後のページで対象が増えている可能性があるので、「できない」とは書かず、利用前に最新のアクション一覧を確認します | `documented` |
| 11 | Amazon GuardDuty Malware Protection for AWS Backup | 発表が挙げる対象は EC2、EBS、S3 のバックアップで、FSx for ONTAP のバックアップは挙がっていません（2027-01-01 時点）。後のページで対象が増えている可能性があるので、利用前に最新の対象を確認します | `documented`（発表に基づく） |

FSx for ONTAP への対象の追加（10 行目と 11 行目）は、要望として AWS に出してあります。

---

## 根拠に使ってはいけないもの

**次のものは、判定の入力にも、利用者への説明の根拠にもしません。**

| 使ってはいけないもの | 理由 |
|---|---|
| ベンダーの宣伝文言（「史上最もセキュア」「絶対に破られない」など） | 測れる条件がなく、どの要件を満たすかを判定できません |
| 日付のない「唯一」「最もセキュア」 | 機能は後から追加されます。日付と範囲のない断言は、古くなったときに検出できません |
| 検索結果の断片 | 文脈を落とします。出典は、ページ本文を全文で読んだものだけです |
| `documented` の根拠がない「できない」「対応していない」 | 列挙にないことは、非対応の証拠ではありません。「未確認」は、記載を見つけられていないという、ドキュメントについての記述です（確かめる条件は、該当ページを全文で読み、読んだ日付と範囲を書くこと） |
| API の対応表を「非対応の網羅」として扱うこと | 表が示す範囲と、同じ役割を別の名前で持つ機能を見ずに断定することになります。S3 Access Points で使えない Object Lock の役割は、SnapLock と Tamperproof Snapshot が持ちます |
| 1 回の測定を一般則として使うこと | 「適合しない条件と限界」の `verified` は、行に書いた日付・環境・回数の範囲だけです |
| サポートの返信の内容 | 公開文書の根拠にできません。公開ページか、自分の測定に置き換えます |
| 不可逆な設定を、人間の指示なしに候補へ入れること | SnapLock Compliance、論理エアギャップボールト、S3 Object Lock の Compliance モードは、期間を名指しした人間の指示が要ります |

---

## 参照

AWS の一次情報（2027-01-01 に確認）:

- [Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)
- [Snapshot](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html)
- [S3 Access Points のアクセス管理](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html)
- [SnapLock の仕組み](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)

NetApp の一次情報:

- [volume modify（ONTAP CLI）](https://docs.netapp.com/us-en/ontap-cli/volume-modify.html)

Hub の関連ノートと文書:

- [SnapLock は有効化とロックが別](../domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md)
- [AWS Backup の論理エアギャップボールト](../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)
- [バックアップのコピー（アカウント間・リージョン間）](../domains/data-protection/notes/backup-copies-across-regions-and-accounts.md)
- [S3 Access Points の制約](../domains/data-utilization/notes/s3-access-point-constraints.md)
- [FSx for ONTAP の適合条件と適合しない条件](fsx-ontap-fit-conditions.md)
- [サイバーレジリエンス機能マップ](cyber-resilience-capability-map.md)
- [知見の分類ポリシー](../evidence-policy.md)

Cyber Resilience の Spoke は [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) です。削除依頼と残るコピーの詳細と、フレームワークとの対応は、その `docs/` にあります。この文書は Spoke の個別のページを引用しないので、引用索引の行を持ちません。

---

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)
