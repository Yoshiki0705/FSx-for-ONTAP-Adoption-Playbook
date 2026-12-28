---
title: S3 Access Points のコピー検証環境は、既存のファイルシステム・SVM・ボリュームの上にも作れる：運用者向けのデプロイと撤去の手引き
lifecycle: [build, operate]
domains: [data-utilization]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: ja
---

# 既存のファイルシステム・SVM・ボリュームに S3 Access Points のコピー検証環境をデプロイして撤去する手引き（運用者向け）

[`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) の CloudFormation テンプレートとスクリプトは、使い捨ての検証環境を作るだけでなく、すでに動いている Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のファイルシステム、SVM、ボリュームの上にも作れます。この手引きは、デプロイと撤去を行うインフラとストレージの担当者に向けて、形の選び方、形ごとの前提、パラメーター、撤去の範囲を書きます。

## このノートで学べること

- 4 つの形（新規、既存のファイルシステム、既存の SVM、既存のボリューム）のうち、どの状況でどれを選ぶか
- 形ごとに、実行の前に確かめる前提と、そのコマンド
- 形ごとのパラメーターと、テンプレートの Rules が止める組み合わせ
- 既存のボリュームの形で `AccessPointUserType` と `AccessPointUserName` を必須にした理由
- S3 Access Point のネットワーク起点を作成後に変えられないこと
- 撤去が何を取り除き、何を残すか。その範囲を何が決めるか
- 失敗したときに、どのメッセージからどこを見るか
- 既存のファイルシステムでスループットを他の SVM と共有すること

## このノートが答えないこと

- テンプレートとスクリプトの中身の読み方と変更後の確認。[開発者向けの手引き](s3ap-copy-env-developer-guide.md)にあります
- 作られた S3 Access Point を呼び出す側の使い方。[利用者向けの手引き](s3ap-copy-env-user-guide.md)にあります
- 新規の形の手順、費用の見積り、値の調べ方。[examples README](../../../../../examples/s3-access-points-copy/README.md)と、[検証環境のノート](s3ap-copy-test-environment.md)にあります
- 第 2 世代、Multi-AZ のファイルシステム、Active Directory に参加した SVM（確認していません）
- 本番の設計。この環境は検証用の構成で、本番で別に決めることは examples README の「Test environment and production」にあります

## 前提レベル

intermediate

## 本文

> **区分**: `verified`（検証日 2026-12-10、UTC、`ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、1,024 GiB、128 MBps、ONTAP 9.19.1P4D3）。既存のファイルシステム、既存の SVM、既存のボリュームの 3 つの形を、他の作業の SVM が 5 つある既存のファイルシステムで 1 回ずつ通した結果です。所要時間は各 1 回の観測で、ばらつきは測っていません。確認していないことは、末尾の「確認していないこと」にあります。

### 4 つの形の選び方

この手引きでは、テンプレートが何を新しく作り、何を既存のものとして使うかの組み合わせを「形」と呼びます。形は、既存のものを指定するパラメーターの有無で決まります。

| 状況 | 選ぶ形 | 指定するもの | スタックが作るもの | スタックが作らないもの |
|---|---|---|---|---|
| 空の環境で、ファイルシステムごと試す。時間やスループットを測る | 新規（既定） | なし | ファイルシステム、SVM、ボリューム 6 つ、S3 Access Point（UNIX、`root`）、クライアント、バケット、EventBridge ルール、ロググループ、DataSync（任意） | なし |
| 動いているファイルシステムはあるが、検証用の SVM を 1 つ足してよい | 既存のファイルシステム | `ExistingFileSystemId` | SVM と、新規の形と同じボリューム以下 | ファイルシステム、そのセキュリティグループ |
| SVM は既にあり、SMB サーバーを持つこともある。その SVM に検証用のボリュームを足してよい | 既存の SVM | さらに `ExistingSvmId` | ボリューム 6 つ、S3 Access Point（UNIX、`root`、新しいボリューム `ct_dsnfs`）、クライアントなど。DataSync は作らない | SVM、SMB サーバー、ローカルユーザー、共有、名前マッピング、SMB ユーザーのシークレット |
| データのあるボリュームが既にあり、そこへ S3 Access Point を 1 つだけ付ける | 既存のボリューム | さらに `ExistingVolumeId`、`AccessPointUserType`、`AccessPointUserName` | その既存ボリュームへの S3 Access Point 1 つ（名前 `<NamePrefix>-ap`） | ボリューム、クライアント、バケット、ルール、DataSync、ONTAP の設定のすべて |

上から下へ、スタックが触る範囲が狭くなります。選ぶ順序は次のとおりです。

1. 他の人のデータがあるボリュームに触れてよいのは、既存のボリュームの形だけです。その形は、ボリュームの中身を読み書きできる入口を 1 つ作ります。誰として読み書きさせるかを決められないなら、この形を選びません
2. 検証用のボリュームを足せる SVM があるなら、既存の SVM の形で足りるかを先に考えます。SVM の SMB サーバーとユーザーには何も作りません
3. SVM も足してよいなら、既存のファイルシステムの形です。SVM の数の上限に空きが要ります
4. 時間やスループットを測るなら、新規の形です。既存のファイルシステムでは、他の SVM とスループットキャパシティを共有します

### 形ごとの前提と確かめるコマンド

確かめるコマンドは、読み取りだけです。何も変更しません。`setup-environment.sh` が自分で確かめるものは、右の列に書きます。確かめて食い違えば、CloudFormation を呼ぶ前に終了コード 2 で止まります。ID は例です。

#### 既存のファイルシステムの形

| 前提 | 確かめるコマンド | スクリプトの確認 |
|---|---|---|
| ファイルシステムが、`--vpc-id` と同じ VPC にある | `aws fsx describe-file-systems --file-system-ids fs-0123456789abcdef0 --query 'FileSystems[0].VpcId'` | する。違えば `file system ... is not in ...` |
| SVM の空きがある | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'length(StorageVirtualMachines)'`。上限は [Maximum number of SVMs per file system](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-svms.html#max-svms) で、HA ペア 1 組、128 MBps では 6（2026-12-10 に確認） | しない。上限なら作成が失敗します |
| `SvmName`（既定 `ctdstsvm`）と同じ名前の SVM がない | `aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'StorageVirtualMachines[].Name'` | しない。あれば `--param SvmName=` で変えます |
| ファイルシステムのセキュリティグループが、クライアントを通す。TCP 111、635、2049、4045-4046、445、443 と、UDP 111、635、2049、4045-4046 | `aws fsx describe-file-systems --file-system-ids fs-0123456789abcdef0 --query 'FileSystems[0].NetworkInterfaceIds'` の各 ID に `aws ec2 describe-network-interfaces --network-interface-ids <eni-id> --query 'NetworkInterfaces[].Groups'`、続けて `aws ec2 describe-security-groups --group-ids <group-id>` | しない。テンプレートは他のファイルシステムのセキュリティグループを変えません。`--verify` が最初に失敗する場所です |
| そのファイルシステムの `fsxadmin` のパスワードが入ったシークレットがある | `aws secretsmanager list-secrets --filters Key=tag-value,Values=fs-0123456789abcdef0`。シークレットのタグか説明がファイルシステムを名指ししているものを使います | 存在だけ確かめる（`--fsxadmin-secret`）。中身は確かめない |

この形では、`StorageCapacityGiB`、`ThroughputCapacity`、`AutomaticBackupRetentionDays` を指定しても使いません。`fsxadmin` のシークレットは、作りも変えもしません。中身のパスワードが違うと、`ontap-setup.py` が最初に `HTTP 401` で止まります。同じシークレットで再実行しないでください。失敗したログインを繰り返すと、`fsxadmin` がロックされることがあります。

#### 既存の SVM の形

既存のファイルシステムの形の前提に加えて、次を確かめます。SVM の空きは要りません。

| 前提 | 確かめるコマンド | スクリプトの確認 |
|---|---|---|
| SVM が、`--existing-file-system-id` のファイルシステムにある | `aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids svm-0123456789abcdef0 --query 'StorageVirtualMachines[0].FileSystemId'` | する。違えば `SVM ... is not on ...` |
| その SVM に、`ct_src`、`ct_rsync`、`ct_dsnfs`、`ct_dd`、`ct_pv`、`ct_ntfs` と同じ名前のボリュームがない | `aws fsx describe-volumes --filters Name=storage-virtual-machine-id,Values=svm-0123456789abcdef0 --query 'Volumes[].Name'` | しない。ボリューム名は SVM の中で一意なので、同じ名前があるなら使わないでください（この衝突は試していません） |
| 新しいボリュームのエクスポートポリシーが、クライアントを通す | SVM に対して ONTAP CLI で `vserver export-policy rule show -vserver <SVM 名> -policyname <ポリシー名> -fields clientmatch,rorule,rwrule,superuser` | しない。測った SVM では通りました。通さない SVM では試していません |
| NTFS ボリュームの S3 Access Point が要るなら、その SVM に SMB サーバーと、`AccessPointUserName` のユーザーがある | ONTAP REST の `GET /api/protocols/cifs/local-users`（ワークグループのローカルユーザーの場合。VPC の中のクライアントから呼びます） | しない。ユーザーがないと S3 Access Point は `FAILED` になります |

この形のスクリプトは、SVM に SMB サーバー、ローカルユーザー、共有、名前マッピングを作りません（`ontap-setup.py --skip-smb`）。`setup-ontap.sh` の出力に、`existing SVM ...: no SMB server, local user, share or name mapping created` の行が出ます。NTFS ボリューム `ct_ntfs` の S3 Access Point は、`AccessPointUserType=WINDOWS` と `AccessPointUserName`（その SVM の SMB サーバーのユーザー）を渡したときだけ作ります。`UNIX` を渡しても、この形では使いません。UNIX の S3 Access Point は、新しく作る `ct_dsnfs` だけに、固定で `root` として付きます。SVM の既存のボリュームには付きません。

`--verify` は、新しく作った `ct_dsnfs` と `ct_src` を NFS でマウントして 1 ファイルを書いて取り除き、スタックが作ったボリュームの S3 Access Point で PutObject、GetObject、DeleteObject を 1 回ずつ行います。SMB のマウントの確認はしません。

#### 既存のボリュームの形

この形は、クライアントも新しい SVM も作らず、ONTAP にもログインしません。そのため、SVM の空き、クライアントを通すセキュリティグループ、名前の衝突は要りません。ファイルシステムが同じ VPC にあること、`fsxadmin` のシークレットが存在することは、スクリプトが確かめます（シークレットの中身は使いません）。次を確かめます。

| 前提 | 確かめるコマンド | スクリプトの確認 |
|---|---|---|
| ボリュームが、`--existing-svm-id` の SVM にある | `aws fsx describe-volumes --volume-ids fsvol-0123456789abcdef0 --query 'Volumes[0].OntapConfiguration.StorageVirtualMachineId'` | する。違えば `volume ... is not in ...` |
| `AccessPointUserName` のユーザーが、その SVM に実在する | UNIX は ONTAP REST の `name-services/unix-users`、Windows は `GET /api/protocols/cifs/local-users`（ワークグループ）。VPC の中から呼びます | しない。ないと S3 Access Point は `FAILED`（`Failed to lookup the provided user in ONTAP`）になります |
| そのボリュームに、既に S3 Access Point が付いているか | `aws fsx describe-s3-access-point-attachments --filters Name=volume-id,Values=fsvol-0123456789abcdef0 --query 'S3AccessPointAttachments[].Name'` | しない。同じボリュームに 2 つ目を作れた観測が、NTFS ボリュームで 1 回あります（examples README の「Checking who can open the files over SMB」） |
| 実行する人の権限 | `fsx:CreateAndAttachS3AccessPoint` に加えて、`s3:CreateAccessPoint`、`s3:GetAccessPoint`、`s3:PutAccessPointPolicy`、`s3:DeleteAccessPoint`（[API リファレンス](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateAndAttachS3AccessPoint.html)の記載） | しない |

`--subnet-id` と `--fsxadmin-secret` は、この形でも渡します。スタックはサブネットに何も作らず、ONTAP にもログインしませんが、テンプレートのパラメーターとスクリプトの引数が必須だからです。`--vpc-id` は、ネットワーク起点を `VPC` にするとき、その VPC として使われます。

### 形ごとの実行例

どの形も、`setup-environment.sh`、`setup-ontap.sh`、`teardown.sh` の順に使います。`--region`、`--stack-name`、`--name-prefix` は、3 つのスクリプトで同じ値を渡します。

```bash
cd examples/s3-access-points-copy
# 既存のファイルシステム
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <シークレットの名前>
# 既存の SVM（Windows ユーザーで NTFS ボリュームの S3 Access Point も作る場合）
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <シークレットの名前> \
  --existing-svm-id svm-0123456789abcdef0 \
  --access-point-user-type WINDOWS --access-point-user-name <SMB サーバーのユーザー>
# 既存のボリューム
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1 --name-prefix ctexist \
  --existing-file-system-id fs-0123456789abcdef0 --fsxadmin-secret <シークレットの名前> \
  --existing-svm-id svm-0123456789abcdef0 --existing-volume-id fsvol-0123456789abcdef0 \
  --access-point-user-type UNIX --access-point-user-name <UNIX ユーザー> \
  --access-point-network-origin Internet
# どの形でも、続けて
./setup-ontap.sh --region ap-northeast-1 --name-prefix ctexist --verify
```

`setup-ontap.sh` は、形によって動きが違います。

| 形 | ONTAP の設定 | `--verify` |
|---|---|---|
| 既存のファイルシステム | SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピングを新しい SVM に作る。NTFS ボリュームの S3 Access Point を作る | NFS と SMB のマウントで 1 ファイルを書いて取り除く。2 つの S3 Access Point で PutObject、GetObject、DeleteObject を行う |
| 既存の SVM | しない（`--skip-smb`） | NFS の確認と、スタックが作ったボリュームの S3 Access Point での PutObject、GetObject、DeleteObject。SMB のマウントはしない |
| 既存のボリューム | しない。S3 Access Point が `AVAILABLE` になるのを待つ | ListObjectsV2 を 1 件だけ呼ぶ読み取りで、既存のボリュームには何も書かない |

### パラメーター

| パラメーター | スクリプトの引数 | 既定 | 意味 |
|---|---|---|---|
| `ExistingFileSystemId` | `--existing-file-system-id` | 空（ファイルシステムを作る） | 指定すると、そのファイルシステムに SVM などを作る |
| `ExistingSvmId` | `--existing-svm-id` | 空（SVM を作る） | 指定すると、その SVM を使う。`ExistingFileSystemId` が要る |
| `ExistingVolumeId` | `--existing-volume-id` | 空（検証用ボリュームを作る） | 指定すると、そのボリュームに S3 Access Point だけを作る。`ExistingSvmId`、`AccessPointUserType`、`AccessPointUserName` が要る |
| `FsxAdminSecretName` | `--fsxadmin-secret` | 新規の形では `<NamePrefix>-fsx-ontap-fsxadmin-credentials` | 既存のファイルシステム以降の形では必須。そのファイルシステムの `fsxadmin` のパスワードが入った既存のシークレット |
| `AccessPointUserType` | `--access-point-user-type` | 空 | `UNIX` か `WINDOWS`。既存のボリュームの形では必須。既存の SVM の形では、`WINDOWS` のときだけ NTFS ボリュームの S3 Access Point を作る |
| `AccessPointUserName` | `--access-point-user-name` | 空 | 既存のボリュームの形では必須。UNIX のユーザー名、または `DOMAIN\user` か SMB サーバーのローカルユーザー。SVM に実在し、作成後に変えられない |
| `AccessPointNetworkOrigin` | `--access-point-network-origin` | `Internet` | `Internet` か `VPC`。既存のボリュームの S3 Access Point だけに効く。作成後に変えられない |
| `SvmName` | `--param SvmName=` | `ctdstsvm` | スタックが作る SVM の名前（新規と既存のファイルシステムの形） |

名前の接頭辞、リージョン、VPC、サブネット、スループットなどの共通の値は、examples README の「Values to decide before you run」にあります。

テンプレートの Rules は、次の組み合わせを、スタックの作成の時点で止めます。

| 組み合わせ | 止めるメッセージ |
|---|---|
| `ExistingSvmId` に `ExistingFileSystemId` がない | `ExistingSvmId needs ExistingFileSystemId (the file system that holds the SVM).` |
| `ExistingVolumeId` に `ExistingSvmId` がない | `ExistingVolumeId needs ExistingSvmId (the SVM that holds the volume).` |
| `ExistingVolumeId` に `AccessPointUserType` がない | `ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` |
| `ExistingVolumeId` に `AccessPointUserName` がない | `ExistingVolumeId needs AccessPointUserName.` |

偽のボリューム ID で `create-stack` を呼ぶと、作成の開始から 3 秒で `Parameter validation failed: assertion error: ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` になり、リソースは作られませんでした（2026-12-10、1 回）。変更セットの作成（`create-change-set`）はこの時点では止まらず、`CREATE_COMPLETE` になりました。止まるのは実行の時点です。`setup-environment.sh` は、この前に引数を確かめて、終了コード 2 で止めます。

### 既存のボリュームでユーザーを必須にした理由

既存のボリュームの形では、`AccessPointUserType` と `AccessPointUserName` に既定値がなく、渡さないとスクリプトもテンプレートも止まります。理由は次のとおりです。

- S3 Access Point を通るリクエストは、呼び出した IAM の主体が誰であっても、すべて Access Point に結び付けた 1 つのファイルシステムユーザーとして、ボリュームの権限（UNIX のモードビット、NTFS の ACL）で判定されます。Access Point を作る時点で、そのユーザーがボリュームの中で読み書きできる範囲が、Access Point から見える範囲になります
- 既定値を `root` にすると、利用者が意識しないまま、ボリュームの全ファイルを読み書きできる Access Point ができます。既存のボリュームには他の人のデータがあるので、誰として読ませるかを、利用者自身に選ばせます
- そのユーザーは SVM に実在している必要があります。ないと、Access Point は `FAILED`（`Failed to lookup the provided user in ONTAP`）になります。作成後に変えられません。Amazon FSx の API には、Access Point の接続を更新する操作がないためです。変えるときは、Access Point を取り除いて作り直します。エイリアスと ARN も変わります

測った SVM の既定の UNIX ユーザーは、`nobody`（65535）、`pcuser`（65534）、`root`（0）でした（ONTAP REST の `name-services/unix-users`、2026-12-10）。既存のボリュームの形の実測では、`pcuser` を使いました。ユーザーごとに何が読み書きできるかは、ボリュームの権限で決まります。呼び出し側の見え方は、[利用者向けの手引き](s3ap-copy-env-user-guide.md)にあります。

### ネットワーク起点を作成後に変えられないこと

`AccessPointNetworkOrigin` は、既存のボリュームの S3 Access Point だけに適用されます。

| 値 | S3 Access Point が受け付けるリクエスト | 確認の状況 |
|---|---|---|
| `Internet`（既定） | インターネットから。VPC の中からも、S3 のゲートウェイエンドポイントを通して呼べる | この手引きの実測で使った値。VPC の中からの呼び出しは、2026-08-17 と 2026-08-18 の別の測定で確かめた |
| `VPC` | `VpcId` の VPC からだけ。S3 のゲートウェイエンドポイントかインターフェイスエンドポイントを通る | 確かめていない |

作成後に変えられないので、変えるには、スタックを削除して作り直します。このとき、エイリアスと ARN が変わります。値は、作る前に利用者と決めます。読むには `aws s3control get-access-point --account-id <アカウント ID> --name <Access Point の名前> --query NetworkOrigin` を使います。S3 Access Point の認可が何層で決まるかは、[S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md)にあります。

### 既存のファイルシステムでのスループットの共有

既存のファイルシステムの形、既存の SVM の形では、スタックのボリュームと S3 Access Point は、そのファイルシステムのスループットキャパシティを、他の SVM と共有します。ファイルシステムの SSD ストレージとスループットキャパシティは、すでに請求されているので、スタックの費用は、クライアントとバケットなどに減ります。

- 時間やスループットの測定は、他の作業の負荷の影響を受けます。測定には、専用のファイルシステムを使います（新規の形）
- スタックの `ThroughputCapacity` は、既存のファイルシステムの形と既存の SVM の形では無視されます。ファイルシステムのスループットキャパシティを変えるかどうかは、そのファイルシステムを持つ人が決めます
- スタックの SVM が動いている間に、他の SVM の性能がどう変わるかは、測っていません<!-- spoke-checked: performance -->
- ボリュームは thin provisioning で、保存したデータの分だけ容量を使います（[Managing FSx for ONTAP volumes](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-volumes.html)、2026-12-10 に確認）。ボリュームのサイズは上限です

### 撤去の範囲

`teardown.sh` は、スタックの出力を読んで、取り除く範囲を決めます。

| 形 | 取り除くもの | 残すもの |
|---|---|---|
| 新規 | S3 Access Point、バケットの中身、ボリューム（最終バックアップなし）、SVM、ファイルシステム、残ったバックアップ、スタック | `--delete-secrets` を付けないと、2 つのシークレット |
| 既存のファイルシステム | スタックの SVM と、その上のボリューム、S3 Access Point、バケットの中身、スタック | ファイルシステム、他の SVM、`fsxadmin` のシークレット |
| 既存の SVM | スタックが作ったボリューム（`list-stack-resources` の `AWS::FSx::Volume`）と、その S3 Access Point、バケットの中身、スタック | SVM、SVM の既存のボリュームと S3 Access Point、ファイルシステム、SMB の設定、`fsxadmin` のシークレット |
| 既存のボリューム | スタックの削除で、S3 Access Point だけ | ボリュームのすべて（データを含む）、SVM、ファイルシステム |

範囲を決める出力は、次のとおりです。

- ファイルシステムを削除するのは、出力 `FileSystemCreatedByStack` が `true` で、ファイルシステムにタグ `Purpose=s3ap-copy-test` があるときだけです。タグがなければ、削除しません
- SVM を削除するのは、出力 `SvmCreatedByStack` が `true` のときだけです
- ファイルシステムごと取り除く場合を除いて、ボリュームは、スタックのリソースに載っているものだけです。既存のボリュームの形では、ボリュームを 1 つも削除しません
- 新しい出力がない古いスタックは、すべて作ったものとして扱います（従来どおり）

報告のみの実行（`--apply` なし）で、範囲を確かめます。残すものは、`kept: SVM ...`、`kept: the existing volume; the stack's S3 Access Point on it goes with the stack`、`kept: file system ... (not created by this stack), its other SVMs, and the fsxadmin secret` の行で出ます。

```bash
./teardown.sh --region ap-northeast-1 --name-prefix ctexist                        # 報告のみ
./teardown.sh --region ap-northeast-1 --name-prefix ctexist --apply --delete-secrets
```

`--delete-secrets` が取り除くのは、`<NamePrefix>-smb-local-user` が存在するときのそのシークレットと、ファイルシステムをスタックが作ったときの `fsxadmin` のシークレットです。既存のファイルシステムの形では、`fsxadmin` のシークレットは残ります。`<NamePrefix>-smb-local-user` は、既存の SVM の形、既存のボリュームの形では、スクリプトが作りません。同じ接頭辞で別の環境を作っているなら、その環境のシークレットが同じ名前で存在し、`--delete-secrets` で取り除かれます。形ごとに別の `--name-prefix` を使ってください。

ONTAP の監査のログを、Amazon FSx の API で作った別のボリュームに置いている場合は、撤去の前に監査の設定を取り除きます。手順は examples README の「Teardown」にあります。

### 失敗したときの見方

| 見えるもの | 原因 | 見るもの |
|---|---|---|
| `--existing-file-system-id needs --fsxadmin-secret`（終了コード 2） | 既存のファイルシステムに、シークレットの名前がない | `--fsxadmin-secret` を渡す |
| `secret ... not found`、`file system ... is not in ...`、`SVM ... is not on ...`、`volume ... is not in ...`（終了コード 2） | 指定した ID の組み合わせが違う | 「形ごとの前提と確かめるコマンド」のコマンドで、ID を読み直す |
| `--existing-svm-id needs --existing-file-system-id`、`--existing-volume-id needs --existing-svm-id`（終了コード 2） | 指定が足りない | 「パラメーター」の表 |
| `--existing-volume-id needs --access-point-user-type UNIX or WINDOWS`、`--existing-volume-id needs --access-point-user-name`（終了コード 2） | ユーザーを渡していない | 「既存のボリュームでユーザーを必須にした理由」 |
| スタックの作成が、SVM の作成で失敗する | SVM の数が上限、または同じ名前の SVM がある | 「形ごとの前提」の SVM の空きと名前のコマンド。`aws cloudformation describe-stack-events --stack-name <stack> --query "StackEvents[?ResourceStatus=='CREATE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text` |
| `ontap-setup.py` が `HTTP 401` で止まる | シークレットのパスワードが、そのファイルシステムの `fsxadmin` のものではない | 繰り返さない。ロックの恐れがある。シークレットの `LastChangedDate` と、ファイルシステムの作成時刻を比べる |
| `NFS mount FAILED` | ポートが閉じているか、クライアントにパッケージが入っていない。既存の SVM では、エクスポートポリシーも疑う（この場合は試していません） | クライアントで `cat /var/log/client-bootstrap.log`。「形ごとの前提」のセキュリティグループとエクスポートポリシーの行 |
| `access point ...: FAILED`（終了コード 1） | ユーザーが SVM にない、またはユーザー名の書式が違う（バックスラッシュが二重になっているなど） | `aws fsx describe-s3-access-point-attachments --names <名前> --query "S3AccessPointAttachments[0].LifecycleTransitionReason"` |
| `access point ...: MISCONFIGURED`（終了コード 1） | S3 Access Point の設定に問題がある。問題が解決すると、Amazon FSx が定期的に確かめて `AVAILABLE` に戻す | 同じコマンドの `LifecycleTransitionReason` を読み、直して `setup-ontap.sh` を再実行する |
| 既存のボリュームの `--verify` が `FAILED`（終了コード 1） | AccessDenied は、ユーザーのボリュームのルートへの権限か、ネットワーク起点が `VPC` なのに VPC の外から呼んだ | `aws s3api list-objects-v2 --bucket arn:aws:s3:<リージョン>:<アカウント ID>:accesspoint/<名前>` でエラーを読む。層の切り分けは [S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md#accessdenied-のメッセージによる層の切り分け) |
| `teardown.sh` の `STILL THERE`（終了コード 1） | 30 分の待ちの間に、リソースが消えない | `--apply` を再実行する。残っているものは取り除かれ、消えたものは飛ばされます |

クライアントが Systems Manager に登録されない、`create-secret` が失敗する、といった、形によらない失敗は、examples README の「When a step fails」にあります。

### 実測の範囲

2026-12-10（UTC）、`ap-northeast-1`。既存のファイルシステム 1 台（第 1 世代 `SINGLE_AZ_1`、1,024 GiB、128 MBps、ONTAP 9.19.1P4D3、他の作業の SVM が 5 つ）で、各形を 1 回通しました。

| 形 | 実行 | 所要時間（1 回） | 結果 |
|---|---|---|---|
| 既存のファイルシステム（`NamePrefix=ctmaru`、SVM は新規） | スタックの作成 | 3 分 57 秒（うち SVM が 2 分 2 秒） | `CREATE_COMPLETE` |
| | `setup-ontap.sh --verify` | 1 分 23 秒 | 既存のシークレットでのログイン、NFS と SMB の確認、2 つの S3 Access Point の PutObject、GetObject、DeleteObject が成功 |
| | 前後の一覧の比較（ファイルシステムの SVM、ボリューム、S3 Access Point） | 計っていない | 差は、スタックの SVM、ボリューム 7 つ（`ct_*` の 6 つと SVM のルート）、S3 Access Point 2 つだけ。`fsxadmin` のシークレットの最終変更日は変わらず、バックアップは作られなかった |
| 既存の SVM（SMB サーバーのある、AD 非参加の SVM。`NamePrefix=ctsvm`、`AccessPointUserType=WINDOWS`、`AccessPointUserName=administrator`） | `setup-environment.sh` | 3 分 38 秒 | SMB の作成の行は 0 行。NTFS ボリュームの S3 Access Point は、既存の Windows ユーザーで約 50 秒で `AVAILABLE` |
| | `setup-ontap.sh --verify` | 約 1 分 11 秒 | NFS v4.1 で `ct_dsnfs` と `ct_src` に書いて取り除けた。2 つの S3 Access Point で PutObject、GetObject、DeleteObject が成功 |
| | 撤去 | 計っていない | 報告は、スタックの 6 つのボリューム（`list-stack-resources` と一致）と S3 Access Point 2 つだけを挙げ、`kept: SVM`、`kept: file system`。実行後、SVM のボリュームの一覧（11 本）とファイルシステムの S3 Access Point の一覧（8 つ）は、作成前と同じ |
| 既存のボリューム（同じ SVM の UNIX ボリューム 2 GiB。ルートは uid 0、gid 0、モード 755。S3 Access Point なし。`NamePrefix=ctvol`、`AccessPointUserType=UNIX`、`AccessPointUserName=pcuser`、ネットワーク起点は `Internet`） | スタックの作成 | 38 秒 | 作られたリソースは `AWS::FSx::S3AccessPointAttachment` 1 つだけ |
| | `setup-ontap.sh --verify` | 計っていない | ListObjectsV2 の読み取りだけで成功（`KeyCount` 1） |
| | 撤去 | 1 分 4 秒 | 報告は `kept: SVM`、`kept: the existing volume`、`kept: file system` と、スタックの削除だけ。読み戻しで S3 Access Point とスタックが消えたことを確かめた。ボリュームの一覧と S3 Access Point の一覧は、作成前と同じ |

次の 2 つの確認も取りました。`setup-environment.sh` にボリュームだけを渡してユーザーを渡さないと、終了コード 2 で止まりました。変更前に作ったスタック（新しい出力なし、ファイルシステムを作ったもの）に報告のみの撤去を流すと、従来どおり、SVM 1 回とファイルシステムが挙がりました。

### 確認していないこと

- セキュリティグループがクライアントを通さない既存のファイルシステム（理由: 予算。テンプレートは他のファイルシステムのセキュリティグループを変えないので、専用の環境が要る）
- Active Directory に参加した既存の SVM（理由: 範囲外。SMB の設定は作らないので影響は小さいと考えるが、確かめていない。AD は [`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/) が別に扱う）
- `AccessPointNetworkOrigin=VPC` の S3 Access Point と、VPC エンドポイントを経由した呼び出し（理由: 時間。VPC エンドポイントの用意が別に要る）
- 既存のボリュームの形での Windows ユーザーの S3 Access Point（理由: 時間。実測は UNIX ユーザーだけ）
- 既存の SVM で、新しいボリュームのエクスポートポリシーがクライアントを通さない場合（理由: 時間。測った SVM では通った）
- `pcuser` での書き込み（理由: 範囲外。2026-12-10 の通しは、既存のボリュームに何も書かない設定だった。ルートのモード 755 から、ルートには書けないと考えられるが、確かめていない）

## Read next

[S3 Access Points コピー検証環境の開発者向けの手引き](s3ap-copy-env-developer-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](s3ap-copy-env-operator-guide.md) | [English](../../../../en/domains/data-utilization/notes/s3ap-copy-env-operator-guide.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->
