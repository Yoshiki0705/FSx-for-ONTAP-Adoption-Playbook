---
title: SnapMirror・スナップショット・クローンの使われ方は 3 つの出発点に分かれ、コンソールで初めて見える ONTAP のパラメーターは 6 組ある
lifecycle: [assess, design]
domains: [data-protection, data-utilization]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html
lang: ja
---

# SnapMirror、スナップショット、クローンは、誰がどの場面で使い、何を決めればよいか？

出発点は、オンプレミスの ONTAP、これから FSx for ONTAP を使う、すでに FSx for ONTAP を使っている、の 3 つです。決めるのは、ピアリング、ポリシー、保持の 3 層です。

## このノートで学べること

- 公開されている資料から読み取れる、SnapMirror、スナップショット、クローンの使われ方（出発点ごと）
- 連携する AWS サービスと他の製品の一覧と、各連携の根拠が公式資料か、このリポジトリの実測か
- コンソールの SnapMirror、スナップショット、ピアリングの画面に出る ONTAP のパラメーター 6 組と、決め方の考え方、読むべき NetApp の資料
- 他の方式（AWS Backup、AWS DataSync、FlexCache）との選び分け

## このノートが答えないこと

- 各事例の効果の大きさ。資料にある数値は、その資料の環境での値で、引用元の記述として扱う
- コンソールの操作手順（[手順のノート](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)）
- 法令や規制への適合の判断。保存と複製の設計は、要件への適合を保証しない

## 前提レベル

intermediate

## 本文

> **区分**: `documented`（2026-11-22 に公式の資料を読んで整理）— 事例は公開された資料の記述で、このリポジトリでは再現していません。再現した部分は、各表の「このリポジトリの実測」の列に書きます。人や組織の名前は書かず、資料へのリンクで示します。

### 想定する読み手と、読む順序

| 読み手 | 最初に読む節 | 次に読むもの |
|---|---|---|
| オンプレミスの ONTAP を運用している | 出発点 1 | [コンソールの手順](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)、ONTAP のパラメーターの節 |
| これから FSx for ONTAP を使う | 出発点 2 | [第 3 世代の上限](../../performance/notes/third-generation-file-systems-and-where-the-sources-disagree.md) |
| すでに FSx for ONTAP を使っている | 出発点 3 | [クローンから S3 Access Points まで](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) |
| AI エージェント | 各表の「根拠」と「このリポジトリの実測」の列 | 一次資料のリンク |

### 出発点 1: オンプレミスの ONTAP の運用

| 場面 | 仕組み | 根拠（公式の資料） | このリポジトリの実測 |
|---|---|---|---|
| クラウドへの災害復旧 | オンプレミスのボリュームを FSx for ONTAP に SnapMirror で複製し、被災時に昇格する | [AWS の移行手順](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html)、[VMware Cloud on AWS の災害復旧](https://aws.amazon.com/blogs/apn/vmware-cloud-on-aws-disaster-recovery-with-amazon-fsx-for-netapp-ontap-and-snapmirror/) | なし |
| クラウドへの移行 | 初回転送のあと差分を更新し、切り替え時に関係を解除する。重複排除と圧縮の状態は転送でも保たれ、元のスナップショットも移る | [AWS の移行手順](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/migrating-fsx-ontap-snapmirror.html) | なし |
| 仮想化基盤の災害復旧 | NFS データストアの ONTAP ボリュームを複製し、VM の登録とネットワークの対応を手順化する | [NetApp の解説](https://www.netapp.com/learn/aws-fsxo-blg-disaster-recovery-orchestrator-dro-a-scripted-solution-with-vmware-cloud-on-aws-and-amazon-fsx-for-netapp-ontap/) | なし |
| データベースの高可用性と災害復旧 | SQL Server のフェイルオーバークラスターのストレージを FSx for ONTAP にし、SnapMirror で別の場所へ複製する | [NetApp の解説](https://www.netapp.com/blog/sql-server-always-on-fci-fsx-ontap/) | なし |
| 設計業務の計算をクラウドへ広げる | SnapMirror ではなく FlexCache で、オンプレミスの元ボリュームとクラウドのキャッシュを双方向に結ぶ | [AWS の参照アーキテクチャ](https://docs.aws.amazon.com/reference-architecture-diagrams/latest/electronics-hpc/cloud-bursting-eda-fsx-netapp-ontap.html) | FlexCache の別の記録あり（[Lakehouse の対応表](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations)） |

**コンソールで変わる点:** これまで、AWS 外の ONTAP を相手にするクラスターピアと関係の作成は、ONTAP の CLI や NetApp 側の管理ツールで行う場面が中心でした（ユーザーガイドの SnapMirror の節もそう書いています）。コンソールに、相手のクラスター間 IP アドレスと `SVM 名:ボリューム名` を入れる画面ができました。AWS 外の相手への作成は、まだ実機で確かめていません。

### 出発点 2: FSx for ONTAP の新規利用

| 場面 | 仕組み | 根拠 | このリポジトリの実測 |
|---|---|---|---|
| 別リージョンへの災害復旧 | 2 つの FSx for ONTAP の間で SnapMirror。宛先は Single-AZ にして費用を抑える構成も記載されている | [AWS Storage Blog](https://aws.amazon.com/blogs/storage/cross-region-disaster-recovery-with-amazon-fsx-for-netapp-ontap) | 同一リージョン内の 2 つで、作成から転送成功まで |
| 別アカウントへの隔離したバックアップ | 本番と別のアカウントのファイルシステムに SnapMirror で複製し、バックアップ製品が管理する | [AWS Prescriptive Guidance（SAP HANA とバックアップ製品）](https://docs.aws.amazon.com/prescriptive-guidance/latest/accelerate-sap-hana-recovery-with-f-sx-for-ontap/f-sx-for-ontap-as-the-storage-solution.html) | 別アカウントは未実施 |
| 開発とテストの環境更新 | 本番ボリュームのスナップショットから FlexClone を作り、環境を短時間で更新する | [AWS Storage Blog](https://aws.amazon.com/blogs/storage/accelerate-development-refresh-cycles-and-optimize-cost-with-amazon-fsx-for-netapp-ontap-cloning/) | [コンソールのクローン](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md) |
| データベースのレプリケーションとクローン | SAP HANA や Oracle のボリュームを複製し、複製先でクローンを作る | [SAP HANA](https://aws.amazon.com/blogs/storage/replicate-and-clone-sap-hana-databases-with-amazon-fsx-for-netapp-ontap/)、[Oracle と Amazon EVS](https://repost.aws/articles/AR3bnQsABSSIS0J8pO8mIUCA/oracle-database-deployment-on-amazon-evs-and-fsx-for-netapp-ontap-best-practices) | なし |

### 出発点 3: FSx for ONTAP の既存利用

| 場面 | 使う機能 | 今回の更新で変わる点 |
|---|---|---|
| 既存の SnapMirror 関係の確認 | 一覧画面 | ONTAP に入らなくても、関係、ピア、ポリシーを AWS の画面で見られる。東京の第 1 世代でも表示された |
| スナップショットの保持の見直し | スナップショットポリシー | コンソールでポリシーを作り、ボリュームに名前で指定できる。これまでは ONTAP の CLI か REST API |
| 開発環境の更新の自動化 | クローンと S3 アクセス | AWS 側で作ると、API に現れるまでの待ちが観測されなかった（1 回） |
| 性能の増設 | 第 3 世代（HA ペアの追加、スループットの変更） | 第 3 世代は米国 3 リージョンで作成を受け付けた。既存の第 1・第 2 世代からの移行は、SnapMirror、AWS DataSync、バックアップからの復元のいずれかで、デプロイタイプは変更できない |

### アプリの作業用ボリュームを FlexClone で払い出す選択肢と、1 ボリューム固定との比較

> **区分**: `documented`（NetApp と AWS の文書を読んだ範囲。出典は節の末尾）。この節の元は、.NET アプリのモダナイゼーションを SMB・NFS・S3 Access Points の経路で検証した [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) の検証の記事です。その検証は、アプリが開くデータのボリューム（以下 appdata）を 1 つに固定し、**FlexClone は 1 つも作っていません。** 作成用のスクリプトの設計と dry-run、撤去時に FlexClone と `it_*` の Snapshot が残っていないことの確認までです。**実機でのクローンの作成と、クローン上での挙動は未実施です。** 表の「階層」の列は、文書に記述があるものが `documented`、文書に記述を確認できなかったものが `hypothesis` です。

FlexClone は、Snapshot（ある時点のボリュームの状態）のメタデータを参照して、書き込み可能な時点コピーを別のボリュームとして作る機能です。作ったコピーをクローン、クローンの元になるボリュームを元のボリュームと呼びます（NetApp の文書では parent volume。ここで元のボリュームになるのは appdata です）。クローンは元のボリュームとデータブロックを共有し、クローンに書き込むまでは、メタデータの分しか容量を使いません（[ONTAP: FlexClone ボリューム、ファイル、LUN の概念](https://docs.netapp.com/us-en/ontap/concepts/flexclone-volumes-files-luns-concept.html)）。作成直後のクローンが使う空き容量は、クローンの公称サイズのおよそ 0.5% とされています。元のボリュームとクローンのどちらに書いた新しいデータも 2 つのボリュームの間では共有されず、クローンに書いた分だけクローンの使用量が増えます（[ONTAP: FlexClone ボリュームの使用容量](https://docs.netapp.com/us-en/ontap/volumes/determine-space-used-flexclone-task.html)）。NetApp の文書は、従来のコピーに分から時間単位かかる場合があるのに対し、FlexClone はブロックを共有するので、大きなデータセットの複製を短時間で用意できる、と対比しています。

#### 文書が挙げる使いどころ

| 使いどころ | 文書の記述（言い換え） | 出典 | 階層 |
|---|---|---|---|
| 開発・テスト用の複製 | 本番のデータセットに対してアプリを試すための、一時的な書き込み可能コピーを作る用途として説明されています | [ONTAP の概念](https://docs.netapp.com/us-en/ontap/concepts/flexclone-volumes-files-luns-concept.html)、[ONTAP: テスト用のクローン](https://docs.netapp.com/us-en/ontap/task_admin_clone_data.html) | `documented` |
| 利用者やサーバーごとの複数の複製 | 同一のデータセットの複数コピー（仮想デスクトップの展開が例）。同じ Snapshot から複数のクローンを作り、複数の開発・テスト用サーバーに使う例。本番データへのアクセスを与えずに、追加の利用者へデータを使わせる用途。「開発者 1 人に 1 つ」と書いた文書は、確認できませんでした | 1 行目の 2 つ、[AWS: SAP HANA の複製](https://aws.amazon.com/blogs/storage/replicate-and-clone-sap-hana-databases-with-amazon-fsx-for-netapp-ontap/) | `documented`（開発者ごとの明記は無し） |
| 変更前のリハーサル | 本番に実行する前に、データベースの操作をクローンで試す例。アプリや Kubernetes クラスタのアップグレード前の確認。システムのアップグレードと移行の検証 | [AWS: 開発環境の更新](https://aws.amazon.com/blogs/storage/accelerate-development-refresh-cycles-and-optimize-cost-with-amazon-fsx-for-netapp-ontap-cloning/)、[AWS: EKS での複製](https://aws.amazon.com/blogs/storage/run-containerized-applications-efficiently-using-amazon-fsx-for-netapp-ontap-and-amazon-eks/)、2 行目の SAP HANA の複製 | `documented` |
| 復元や障害対応の確認 | 災害復旧（DR）のテストの用途。データの破損が起きる前の Snapshot から作ったクローンを別のサーバーにマウントして、論理的な修復を試す使い方 | 2 行目の SAP HANA の複製 | `documented` |
| CI のテストデータの払い出し | 取得できた文書に、CI での使用を明示した記述は確認できませんでした。上の「複数の複製」の延長と読めるだけです | なし | `hypothesis` |
| 時点コピーでの分析・レポート | 取得できた文書に、分析やレポートでの使用を明示した記述は確認できませんでした | なし | `hypothesis` |

出典の例は、Oracle Database（Amazon EC2、NFS）、MySQL（Amazon EKS、iSCSI）、SAP HANA です。Windows のアプリが SMB の NTFS 共有を開く構成の例は、取得した文書にありませんでした。

#### 1 ボリューム固定との比較

appdata を 1 つのボリュームに固定するのは、アプリの移行の失敗とデータ移行の失敗を混ぜず、観測した差を経路の差として読むための設計上の判断で、測定結果ではありません。固定は、作業用の複製を持たないという意味ではありません。FlexClone のクローンは、appdata とは別のボリュームで、junction path（ボリュームを SVM の名前空間につなぐパス）を別に指定して作れます（[ONTAP CLI: volume clone create](https://docs.netapp.com/us-en/ontap-cli/volume-clone-create.html)）。そのため、クローンは固定の設計と矛盾せず、固定した appdata の隣に、開発者や段階ごとの作業用ボリュームを足す位置づけになります。一方で、クローンごとに新しい junction path が増えます。大文字小文字の区別、`\` を含む名前、排他ロック、書き込み可否の判定、書き込みの可視性、root の扱いは、アクセス経路の性質です。クローンを開く経路ごとに測り直す対象です。

| 観点 | 1 ボリューム固定（元の検証で実測） | FlexClone の作業用ボリューム（`documented`、未実施） |
|---|---|---|
| 得られるもの | 差の出どころを経路に絞れます。UUID、security style、seed の sha256 は、段階 0〜3 で変わりませんでした | appdata を書き換えない、利用者や用途ごとの書き込み先を持てます |
| 経路ごとの挙動 | 5 つの挙動を測定済み（1 環境） | クローンごとの経路で測り直しが要ります。NTFS ボリュームのクローンを SMB・NFS・S3 Access Points で開いた結果は未測定です。NTFS の ACL や SMB 共有がクローンにどう引き継がれるかは、取得した文書に記述が見当たりません |
| 容量 | appdata 以外のボリュームを足さないので、追加の容量はありません | 作成直後はメタデータ分で、書いた分だけ増えます。split（クローンを元のボリュームから切り離して、独立した通常のボリュームにすること）すると、元のボリュームもクローンも、ボリュームの設定が決める全容量を要します（[ONTAP: split](https://docs.netapp.com/us-en/ontap/volumes/split-flexclone-from-parent-task.html)） |
| 元のボリュームへの依存 | なし | クローンが存在する間は、元のボリュームを削除できません（[ONTAP: FlexClone の作成](https://docs.netapp.com/us-en/ontap/volumes/create-flexclone-task.html)）。split は取り消せず、split 中は、そのクローンの新しい Snapshot を作れません |
| 削除後の残り方 | 該当なし | 別のリポジトリ（S3-Burst-on-ONTAP-Files）の 1 回の観測（2026-08-26、ONTAP 9.18.1P3D1、ap-northeast-1、UNIX スタイルの 1 GiB ボリューム）と、このリポジトリの 2027-01-02 の実測（ONTAP 9.19.1P4D3、クローン 12 本）があります。どちらも、消したクローンが回復キューに残って元のボリュームの削除が失敗し、purge で解消しました。手順と出典は[クローンを消しても親を消せない期間](flexclone-creation-routes-and-workloads.md#クローンを消しても親を消せない期間)にあります |
| ボリューム数 | 1 | FSx for ONTAP のボリューム数の上限は、ファイルシステムあたり 500（第 1 世代と、HA ペア 1 つの第 2 世代）または 1,000（HA ペア 2 つ以上の第 2 世代）で、S3 Access Points を使うと、それぞれ 491 と 975（HA ペア 2 つの場合。HA ペアが増えると減ります）です（[AWS: 上限](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)）。クローンがこの数に数えられるかは、そのページに書かれていません。2026-12-22 に読み直すと、491 と 975 は同じで、第 3 世代と HA ペア 12 組の場合（903）の行が加わっていました |
| AWS 側の見え方 | 該当なし | ONTAP 側で作った変更は、AWS のコンソール・CLI・API に反映されるまで数分かかることがあります（[AWS: ONTAP アプリでの管理](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html)）。上の「削除後の残り方」の行の別の観測では、クローンが AWS 側の一覧に出るまで 1,177 秒（20 秒間隔の観測、1 回）で、別の回は 1,258 秒でも出ていませんでした（引用で、このリポジトリでは再測定していません）。Amazon FSx のコンソールと API で作ったクローンは、作成の要求の直後から一覧に現れました（コンソールは約 7 秒、1 回。API は 1.4 秒以内、6 回）。記録は[クローンから S3 Access Points まで](../../data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md)にあります |
| 作成の窓口 | 該当なし | Amazon FSx のコンソール、AWS CLI と API（`CreateVolume` の `CloneConfiguration`）、CloudFormation、ONTAP の CLI と REST API（[ONTAP REST: ボリュームの作成](https://docs.netapp.com/us-en/ontap-restapi/post-storage-volumes.html)）です。AWS 側の窓口は 2026-11-23 の告知で加わりました（[最近の更新](../../../reference/recent-updates.md)）。元の記事は、AWS の API のボリューム作成設定にクローンを指定する項目は載っていないと書いていました。2026-12-22 に読み直すと、[CreateOntapVolumeConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateOntapVolumeConfiguration.html) は `CloneConfiguration`（読み書き可能な時点コピーとして作成）を載せています。窓口ごとの違いは[FlexClone を作る 4 つの窓口](flexclone-creation-routes-and-workloads.md)にあります |
| バックアップとの関係 | 該当なし | AWS Transform の VMware 移行の例（.NET の変換とは別の機能）では、FSx for ONTAP のバックアップが作るロック済みの Snapshot が split を妨げうるとされています（[AWS: VMware の移行](https://aws.amazon.com/jp/blogs/storage/migrate-vmware-storage-to-amazon-fsx-for-netapp-ontap-using-aws-transform/)）。データ保護関係にあるクローンは split できません |

FlexClone を更にクローンすることもできます（[ONTAP: 効率的なコピー](https://docs.netapp.com/us-en/ontap/volumes/flexclone-efficient-copies-concept.html)）。上の表のうち、NTFS ボリュームのクローンの挙動とバックアップとの関係は、確認していません。

#### FlexClone を足すか、通常のコピーで足りるかの選び方

- **向く場面**: appdata の中身を保ったまま、利用者や用途ごとに書き込める作業用のコピーが要り、コピー全体を作る時間と容量が負担になる場面です
- **別の手段も考える場面**: 作業用のコピーが少数で短期間なら、通常のコピーでも足ります。長く残して書き込みが増える場合は、クローンの使用量が増え、元のボリュームの削除が止まる期間も延びます。ボリューム数が上限に近い場合も、別の手段を考えます。ONTAP の CLI・REST API を運用に組み込めない場合は、Amazon FSx の API か CloudFormation でもクローンを作れます。バックアップからの復元（[AWS: バックアップの復元](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/to-restore-backups.html)）も、別のボリュームを作る手段です。取得した文書は、復元でブロックを共有するかを述べていません

**決められること**: appdata を 1 つに固定したまま、作業用のボリュームを FlexClone で足す進め方を採るかどうかと、採る場合に、上の表の運用上の費用（元のボリュームの削除、split、ボリューム数、AWS 側の反映）を許容できるかどうかです。

### 連携する AWS のサービスと他の製品

次の表は、「どのシステムが、どの機能の出力を、どの経路で使うか」です。**根拠の列が公式の資料なら、そのリポジトリでは実測していません。**

| 連携先の種類 | 使う機能 | データの経路 | 根拠 | このリポジトリの Spoke |
|---|---|---|---|---|
| 分析（Athena、Glue、Redshift、Quick） | S3 Access Points | S3 API でボリュームを読む | [AWS: アクセスポイントと AWS サービス](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html) | [S3AccessPoints-Serverless](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns)、[Lakehouse](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) |
| 機械学習と生成 AI（SageMaker、Bedrock） | S3 Access Points | 同上。RAG の取り込み | [AWS Machine Learning Blog](https://aws.amazon.com/blogs/machine-learning/build-rag-based-generative-ai-applications-in-aws-using-amazon-fsx-for-netapp-ontap-with-amazon-bedrock/) | [Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) |
| データ基盤の SaaS（Snowflake、Databricks） | S3 Access Points | S3 互換 API で読む | [NetApp の解説](https://www.netapp.com/blog/data-access-s3-access-points-fsx-ontap/) | [Lakehouse](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) |
| 仮想化基盤（Amazon EVS、VMware Cloud on AWS） | NFS データストア、SnapMirror | データストアとして使い、複製で災害復旧 | [Oracle と Amazon EVS](https://repost.aws/articles/AR3bnQsABSSIS0J8pO8mIUCA/oracle-database-deployment-on-amazon-evs-and-fsx-for-netapp-ontap-best-practices) | [VMware-Migration](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) |
| バックアップ製品 | スナップショット、SnapMirror | 製品がスナップショットを制御し、別アカウントへ複製 | [AWS Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/accelerate-sap-hana-recovery-with-f-sx-for-ontap/implementation.html) | [Cyber-Resilience](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) |
| コンテナ（Amazon EKS） | ボリューム、スナップショット、クローン | CSI 経由でスナップショットとクローンを作る | [AWS Storage Blog](https://aws.amazon.com/blogs/storage/run-containerized-applications-efficiently-using-amazon-fsx-for-netapp-ontap-and-amazon-eks/) | [Container-Datastore](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) |
| 監視（Amazon CloudWatch） | ファイルシステムとボリュームのメトリクス | 容量とレプリケーションの監視 | [CloudWatch の記述](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/monitoring-cloudwatch.html) | [Observability](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) |

### コンソールで初めて見える ONTAP のパラメーター

FSx for ONTAP では、これらを ONTAP の CLI や REST API で扱う場面が多く、AWS の画面で入力を求められるのは今回が初めてです。ONTAP の資料は、バージョンによる差があるので、ONTAP の版を確かめてから読んでください。

| 画面の項目 | ONTAP での意味 | 決め方の考え方 | 読む資料 |
|---|---|---|---|
| クラスターピアのパスフレーズ、クラスター間 IP | 2 つのクラスターが信頼しあうための共有の合言葉と、クラスター間通信用の LIF（インタークラスター LIF）の住所。通信は TLS の事前共有鍵で暗号化される（画面の説明） | 両側で同じパスフレーズを使う。AWS 外とつなぐときは、クラスター間 IP 宛ての通信を通す経路と許可ポートが先に要る | [NetApp: クラスターピアの作成](https://docs.netapp.com/us-en/ontap/peering/create-cluster-relationship-93-later-task.html) |
| SVM ピアのアプリケーション | その SVM 間で許す機能（SnapMirror、FlexCache、ファイルコピー、LUN コピー）。両側が同じものを許可する | 使う機能だけを許可する。後から更新できる（画面の説明） | [NetApp: ONTAP のピアリング](https://docs.netapp.com/us-en/ontap/peering/index.html) |
| SnapMirror ポリシーのコピーモード | ポリシーの種類。非同期ミラー（災害復旧）、ボールト（長期保管）、ミラーとボールトの統合（unified replication）がある | 災害復旧だけなら非同期ミラー。同じ宛先で履歴も残すなら統合型 | [NetApp: カスタムのレプリケーションポリシー](https://docs.netapp.com/us-en/ontap/data-protection/create-custom-replication-policy-concept.html)、[既定のポリシー](https://docs.netapp.com/us-en/ontap/data-protection/default-protection-policies-concept.html) |
| リテンションルール（SnapMirror ラベル、カウント） | 統合型やボールトで、宛先に残すスナップショットを、ラベルが一致するものに絞り、ラベルごとに保持数を決める | 送信元のスナップショットポリシーのラベルと、宛先のルールのラベルを一致させる。一致しないスナップショットは宛先に残らない | [NetApp: 統合レプリケーション](https://docs.netapp.com/us-en/ontap/data-protection/snapmirror-unified-replication-concept.html) |
| 転送スケジュール、スロットル、ネットワーク圧縮 | 転送の頻度（ONTAP のジョブスケジュール名）、帯域の上限（KB/s、0 は無制限）、転送中の圧縮 | 目標復旧時点（RPO）から頻度を決める。AWS 外とつなぐ回線では、スロットルと圧縮が効果を持つ。圧縮は CPU の使用が増える（画面の説明） | [NetApp: snapmirror policy create](https://docs.netapp.com/us-en/ontap-cli/snapmirror-policy-create.html) |
| スナップショットポリシーのスケジュール、プレフィックス、SnapMirror ラベル | いつ、何世代、どんな名前の接頭辞とラベルでスナップショットを作るか。スケジュール名は ONTAP のジョブスケジュール（`5min`、`hourly`、`daily` など） | 保持は「数日でローテーションする」特性を持つ。[版の保存に使うと消える](../../data-utilization/notes/dataset-versions-and-experiment-branches.md)ので、保持の用途を先に決める | [AWS: スナップショットポリシー](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/snapshots-ontap.html) |

**FSx for ONTAP 側の制約:** ユーザーガイドによると、サポートされるのはボリューム単位の SnapMirror で、SVM 単位の災害復旧（SVMDR）と同期型（StrictSync を含む）はサポートされません（2026-11-22 に読んだ）。

### 他の方式との選び分け

| 方式 | 向く場面 | その方式の制約 |
|---|---|---|
| SnapMirror | ボリューム単位で、頻繁に差分を複製する。ONTAP の相手（オンプレミス、他のクラウド、別の FSx for ONTAP）と複製する | 相手も ONTAP。ボリューム単位のみで、同期型は使えない。ピアリングの経路とポリシーの設計が要る |
| Amazon FSx のバックアップと AWS Backup | AWS で完結する世代管理。ONTAP の知識が少なくても運用できる | 複製先は AWS のバックアップの仕組みの中。ONTAP のボリュームとして直接読めない |
| AWS DataSync | ONTAP 以外の NAS からの移行、ファイル単位の同期 | ファイル単位の複製で、ボリュームのスナップショットの履歴は移らない |
| FlexCache | 元のボリュームを残したまま、遠い場所から読み取りを速くする | 複製ではなくキャッシュ。バックアップや災害復旧の代わりにならない |

**選び方:** 複製の目的が「別の場所で ONTAP のボリュームとして使い続ける」なら SnapMirror、「AWS の運用の中でまとめて世代管理する」ならバックアップ、「ONTAP 以外から移す」なら DataSync、「読み取りを近づける」なら FlexCache、と目的から選びます。

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 目的を「災害復旧」「別アカウントの隔離」「環境更新」「分析への入口」から選ぶ | 上の表のどの行が当てはまるか |
| 2 | 相手が AWS 内か、AWS 外の ONTAP かを決める | クラスターピアの 2 つの方法のどちらを使うか |
| 3 | 目標復旧時点と保持日数から、転送スケジュールとリテンションルールを決める | ポリシーの値 |
| 4 | [コンソールの手順](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)の順に作り、空のボリュームで最初の転送を確かめる | ピアリングと権限が通っていること |

### 期待結果

```text
手順 4: 関係の状態が SnapMirrored になり、転送の状態が success になる
```

## Read next

[コンソールの SnapMirror は、宛先側に SVM ピアがないと関係を作れない](console-snapmirror-needs-the-svm-peer-on-the-destination-side.md)

[FlexClone を作る 4 つの窓口と、ワークロード別の選び方](flexclone-creation-routes-and-workloads.md)
