---
title: S3 Access Points とコピーツールの検証環境は、1 つのテンプレートと 2 つのスクリプトで約 20 分で作り直せる
lifecycle: [build, operate]
domains: [data-utilization, cost]
evidence: verified
verified_on: 2026-12-07
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: ja
---

# S3 Access Points とコピーツールの検証環境を作り直して消す手順

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の S3 Access Points、サーバー側コピー、コピーツールの測定に使った環境を、[`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) の CloudFormation テンプレート 1 つとスクリプト 3 つ（作成 2 つ、削除 1 つ）で作り直せます。作成、ONTAP の設定、マウント、Access Point 経由の書き込み、削除までを 1 回通して確かめました。

テンプレートは、使い捨てのファイルシステムを作るだけでなく、すでに動いているファイルシステム、SVM、ボリュームの上にも作れます（既存のファイルシステム、既存の SVM、既存のボリュームの 3 つの形）。形の選び方、デプロイと撤去は[運用者向けの手引き](s3ap-copy-env-operator-guide.md)、テンプレートとスクリプトの読み方と変更後の確認は[開発者向けの手引き](s3ap-copy-env-developer-guide.md)、作られた S3 Access Point の使い方は[利用者向けの手引き](s3ap-copy-env-user-guide.md)にあります。
自分の環境の値（VPC、サブネット、名前の接頭辞）を決めて実行するための情報は、英語の [examples README](../../../../../examples/s3-access-points-copy/README.md) にまとめています。決める値、実行順、期待する出力、失敗時の見方です。このノートは、その導線と、検証用環境と本番の違いを書きます。

## このノートで学べること

- 測定に使った構成（第 1 世代 Single-AZ、SSD 1024 GiB、128 MBps、UNIX と NTFS のボリューム、Linux クライアント、バケット 3 つ）を、どのファイルが作るか
- CloudFormation で作れないもの（ワークグループの SMB サーバー、ローカルユーザー、共有、名前マッピング、NTFS ボリューム側の S3 Access Points）を、どの順で足すか
- 1 時間あたりの費用の見積り（2026-12-07、`ap-northeast-1`、約 $0.48）
- 削除の順番と、ボリュームの最終バックアップを残さないための理由
- 1 回通した所要時間と、通して見つかった不具合（5 件。作成側 3 件、削除側 2 件。修正済み）
- 使う前に決める値、2 つのシークレットの中身、2 つの Access Point のファイルシステムユーザーとネットワーク起点
- 別のパターン（archive-verify-delete）の試験台として使うときに、どの値をどこから取るか
- 既存のファイルシステム、既存の SVM、既存のボリュームの上に作るときの値と、それぞれで通した結果、撤去が取り除く範囲
- 検証用環境を本番へ持ち込むときに、別に決めること

## このノートが答えないこと

- 測定値そのもの。値は[サーバー側コピーの用途](s3-access-points-server-side-copy-use-cases.md)、[NFS と SMB での読み出し](s3-access-points-write-read-over-nfs-versions.md)、[S3 Files との連携](s3-files-and-access-points-bridged-by-copy.md)にあります
- 第 2 世代、Multi-AZ、Active Directory に参加した SVM（確認していません。AD は [`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/) が別に扱います）
- `ap-northeast-1` 以外のリージョン（確認していません）
- 本番の設計。違いは「検証用環境と本番の違い」で挙げるだけで、本番の値は決めません

## 前提レベル

intermediate

## 本文

>
> **区分**: `verified`（検証日 2026-12-07、`ap-northeast-1`、`SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D3）。作成、ONTAP の設定、マウント、Access Point 経由の書き込みを 1 回ずつ通した結果です。**所要時間は 1 回の観測で、ばらつきは測っていません。** 削除の手順（`teardown.sh --apply --delete-secrets`）も 1 回通し、Access Point、バケット、ボリューム、SVM、ファイルシステム（バックアップは残らない）、スタック、シークレット 2 つが消えたことを読み戻しで確かめました。
>
> **この区分に入らないもの**: この版で足した、値の調べ方の `aws` コマンド、ONTAP の設定値を読むコマンド、出力 `FsxSecurityGroupId`、`ontap-setup.py` が出す `volume UUID:` の行は、2026-12-07 の通しの後で足しました。静的検査（`cfn-lint`、`shellcheck`、関数を差し替えた呼び出し）は通しましたが、実機では実行していません。
>

> **2026-12-21 の観測**: 2026-12-21 には、検証したアカウントで、Access Point をコピー元、汎用バケットをコピー先とする `CopyObject` と `UploadPartCopy` が、試した 9 条件のすべてで `403 AccessDenied` になりました。バケットから Access Point へのコピーと、同じ Access Point の中のコピーは成功しました。条件と、代わりに通った方法は[別のノート](access-point-to-bucket-copy-denied.md)にあります。

### この環境を使う検証

| ノート | 必要なもの |
|---|---|
| [S3 Access Points のサーバー側コピーの用途](s3-access-points-server-side-copy-use-cases.md) | Access Point 付きの UNIX ボリューム、汎用バケット（バージョニング + SSE-KMS のもの、EventBridge 通知のもの）、ディレクトリバケット |
| [S3 Access Points で書いたファイルを NFS と SMB で読む](s3-access-points-write-read-over-nfs-versions.md) | UNIX と NTFS のボリューム、ワークグループの SMB サーバー、ローカルの SMB ユーザー、ボリュームごとの Access Point、`nfs-utils` と `cifs-utils` を入れた Linux クライアント |
| [S3 Files と Access Points のコピー連携](s3-files-and-access-points-bridged-by-copy.md) | Access Point 付きの UNIX ボリューム、汎用バケット |
| [アーカイブ用ツールの選択肢の比較](../../../reference/comparison/archive-tiering-library-options.md) | クライアントの `rclone` と `s5cmd`、2 つのボリュームの間の DataSync タスク |

これらのノートの測定値は、次の構成で取りました。作り直した環境でも同じ構成になります。ONTAP のバージョン、スループット、クライアントのどれかが違えば、測る値も変わります。違いを書いてから比べてください。

| 項目 | 値 |
|---|---|
| ファイルシステム | 第 1 世代 `SINGLE_AZ_1`、SSD 1024 GiB、128 MBps、ONTAP 9.19.1P4D1（作り直した環境は 9.19.1P4D3 で作成された） |
| SVM | `ctdstsvm`（ルートボリュームは UNIX） |
| UNIX ボリューム | `ct_src`、`ct_rsync`、`ct_dsnfs`、`ct_dd`、`ct_pv`（各 20 GiB、効率化あり、スナップショットポリシーなし、階層化なし） |
| NTFS ボリューム | `ct_ntfs`（1 GiB、効率化なし、スナップショットポリシー `default`） |
| Access Point | `ct_dsnfs` に UNIX ユーザー `root`、`ct_ntfs` に Windows ユーザー `CTSMBSRV\smbtest` |
| SMB | ワークグループ `CTSMB` のサーバー `CTSMBSRV`、ローカルユーザー `smbtest`、共有 `ct_dsnfs` と `ct_ntfs`、名前マッピング `CTSMBSRV\smbtest` から `root` |
| クライアント | Amazon Linux 2023、`t3.large`、gp3 の 30 GiB と 12 GiB、SSH キーなし（Systems Manager で接続）、`nfs-utils`、`cifs-utils`、`amazon-efs-utils`、`rclone` 1.76.0、`s5cmd` 2.3.0 |
| バケット | 汎用 2（SSE-S3 と EventBridge 通知のもの、バージョニングと SSE-KMS のもの）、ディレクトリバケット 1 |

作り直した環境が元の構成と違う点は、次の 4 つです。

| 元の構成 | 作り直した構成 | 理由 |
|---|---|---|
| 自動バックアップを 30 日保持 | 既定は 0 日（`AutomaticBackupRetentionDays` で変更） | 使い捨てのファイルシステムは、削除後にバックアップを残さないため |
| コピー元 `ct_src` は別の共有ファイルシステムのボリューム | 同じファイルシステムのボリューム `ct_src` | 別のファイルシステムは、この環境の一部ではなかったため |
| データ保護用の `ct_smdst` | 作らない | SnapMirror の関係がなく、データを持っていなかったため |
| 共有の Systems Manager 用ロール | スタックが作るロール | 共有のロールは再現できず、スタックの削除で一緒に消せるため |

### 前提

- VPC とサブネット 1 つ。サブネットは Systems Manager のエンドポイント（NAT ゲートウェイか、`ssm`、`ssmmessages`、`ec2messages` のインターフェイスエンドポイント）へ到達できること。`InstallCopyTools=true` のときは、`rclone` と `s5cmd` のダウンロードのためにインターネットへも到達できること
- AWS CLI v2、`python3`、上記のリソースを作れる権限

### 使う前に決める値

`setup-environment.sh` と `setup-ontap.sh` は、手元のマシンで自分の AWS 認証情報を使って実行します。実行の前に、次を決めます。値の調べ方のコマンドと例は、[examples README の「Values to decide before you run」](../../../../../examples/s3-access-points-copy/README.md#values-to-decide-before-you-run)にあります。

| 値 | 渡し方 | 決め方 |
|---|---|---|
| リージョン | `--region` | 測定は `ap-northeast-1`。ほかのリージョンは確認していません |
| VPC とサブネット | `--vpc-id`、`--subnet-id` | 既存の VPC と、その VPC の中のサブネット 1 つ。ファイルシステムとクライアントが同じサブネットに入るので、ファイルシステムはそのサブネットのアベイラビリティゾーンに置かれます。テンプレートはネットワークを作らず、セキュリティグループだけを作ります |
| 名前の接頭辞とスタック名 | `--name-prefix`（既定 `copytest`）、`--stack-name`（既定 `s3ap-copy-test`） | 接頭辞は 3〜21 文字の小文字、数字、ハイフンで、英字で始めます。シークレット、Access Point、EventBridge のルール、ロググループの名前に入るので、同じアカウントとリージョンに 2 つ目の環境を作るときは、別の接頭辞と別のスタック名にします |
| ディレクトリバケットの AZ ID | `--param DirectoryBucketAzId=<ID>`（既定 `apne1-az4`） | リージョンでディレクトリバケットを使えるアベイラビリティゾーンの ID。サブネットのゾーンと同じでなくて構いません |
| 既存のファイルシステム | `--existing-file-system-id fs-...`、`--fsxadmin-secret <名前>` | 指定しないと、ファイルシステムを新しく作ります。指定すると、そのファイルシステムに SVM を 1 つ足し、ボリュームと S3 Access Points をその SVM に作ります。ファイルシステムとそのセキュリティグループは作りません。SVM の空き（スループットキャパシティ 128 MBps の HA ペア 1 組では最大 6）、同じ VPC、クライアントを通すセキュリティグループ、そのファイルシステムの `fsxadmin` のパスワードが入ったシークレットが前提です。スループットキャパシティは他の SVM と共有するので、時間やスループットの測定には向きません（[examples README の「Using an existing file system, SVM or volume」](../../../../../examples/s3-access-points-copy/README.md#using-an-existing-file-system-svm-or-volume)） |
| 既存の SVM | さらに `--existing-svm-id svm-...` | その SVM に、検証用のボリューム 6 つ、`ct_dsnfs` の S3 Access Point（UNIX、`root`）、クライアントなどを作ります。SVM の SMB サーバー、ローカルユーザー、共有、名前マッピングは作りません。DataSync のタスクも作りません。`ct_ntfs` の S3 Access Point は、`--access-point-user-type WINDOWS` と `--access-point-user-name`（その SVM の SMB サーバーに実在するユーザー）を渡したときだけ作ります |
| 既存のボリューム | さらに `--existing-volume-id fsvol-...`、`--access-point-user-type UNIX`/`WINDOWS`、`--access-point-user-name <名前>` | その既存ボリュームに、S3 Access Point `<NamePrefix>-ap` を 1 つだけ作ります。ボリューム、クライアント、バケット、ルール、DataSync、ONTAP の設定は作りません。`--subnet-id` と `--fsxadmin-secret` は、この形でも渡します |
| S3 Access Point のユーザーとネットワーク起点（既存のボリューム） | `--access-point-user-type`、`--access-point-user-name`、`--access-point-network-origin Internet`/`VPC`（既定 `Internet`） | **ユーザーは既存のボリュームで必須で、既定値はありません。** S3 Access Point を通るリクエストは、呼び出した IAM の主体に関わらず、結び付けた 1 つのファイルシステムユーザーとして、ボリュームの権限で判定されます。既定を `root` にすると、利用者が意識しないまま、ボリュームの全ファイルを読み書きできる S3 Access Point ができるため、誰として読ませるかを作る人に選ばせます。ユーザーは SVM に実在する必要があり、作成後に変えられません。ネットワーク起点も作成後に変えられず、変えるにはスタックを削除して作り直します（[運用者向けの手引き](s3ap-copy-env-operator-guide.md)） |
| スループット、バックアップ、任意の機能 | `--param ThroughputCapacity=`、`AutomaticBackupRetentionDays=`、`InstallCopyTools=`、`CreateDataSync=` | 既定は 128 MBps、バックアップ 0 日、ツールの導入あり、DataSync あり。測定と同じ値は 128 MBps です |

サブネットには経路が 2 つ要ります。

- クライアントから Systems Manager へ。NAT ゲートウェイか、`ssm`、`ssmmessages`、`ec2messages` のインターフェイスエンドポイントです
- クライアントからインターネットまたは Amazon S3 へ。パッケージの取得と、ボリュームとバケットの間のコピーに使います

2026-12-07 の通しがどの経路を使ったかは、記録していません。`--verify` の PutObject などは、クライアントではなく、スクリプトを実行したマシンから呼びます。そのマシンから Amazon S3 への経路が要ります。

### 費用の見積り

2026-12-07 に AWS Price List API で読んだ `ap-northeast-1` のオンデマンド価格です。第 1 世代の Single-AZ のファイルシステムの行を使いました。月額は 730 時間で割っています。

| 項目 | 単価 | 1 時間あたり |
|---|---|---|
| SSD ストレージ | $0.15 / GB-月 × 1024 GB | $0.21 |
| スループットキャパシティ | $0.906 / MBps-月 × 128 MBps | $0.16 |
| SSD IOPS | 1 GB あたり 3 IOPS（3072）まで含まれ、超えた分だけ課金 | $0 |
| `t3.large`（Linux） | $0.1088 / 時間 | $0.11 |
| 合計 | | 約 $0.48 |

gp3 の 42 GiB、シークレット 2 つ、バケットは含めていません。DataSync は、タスクを実行したときだけ課金されます。ファイルシステムは停止できないので、削除が終わるまで課金が続きます。

### 作成の手順

```bash
cd examples/s3-access-points-copy
./setup-environment.sh --vpc-id vpc-0123456789abcdef0 --subnet-id subnet-0123456789abcdef0 \
  --region ap-northeast-1
./setup-ontap.sh --region ap-northeast-1 --verify
```

`setup-environment.sh` が、fsxadmin と smbtest のパスワードを作って Secrets Manager に入れ、スタックを作ります。パスワードは画面にも CloudFormation のパラメータにも出ません。ファイルシステムの作成が所要時間のほとんどを占めます。

`setup-ontap.sh` は、クライアントに `ontap-setup.py` を Systems Manager の Run Command で送って実行します。ONTAP の管理エンドポイントは VPC の中からしか届かないためです。fsxadmin のパスワードは、クライアントが Secrets Manager から直接読み、Run Command の履歴には残りません。この段階でワークグループの SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピングを作り、続けて `ct_ntfs` の Access Point を Amazon FSx の API で作ります。NTFS 側の Access Point は、ローカルユーザーが先に存在する必要があるため、テンプレートには入れていません。どちらのスクリプトも、既にあるものは作り直さないので、途中で止まったら同じコマンドを再実行できます。

`--verify` を付けると、`ct_dsnfs` と `ct_src` を NFS で、`ct_ntfs` を SMB でマウントして 1 ファイルずつ書き、2 つの Access Point それぞれに PutObject、GetObject、DeleteObject を 1 回ずつ行います。`setup-ontap.sh` は、終了コード 0 で `==> done` を出して終わります。

期待する出力の順序は、[examples README の「Steps」](../../../../../examples/s3-access-points-copy/README.md#steps)にあります。止まったときの見方は「When a step fails」にあります。Systems Manager に接続できない、ONTAP の認証が 401 になる、Access Point が `FAILED` になる、などの場合です。

`ontap-setup.py` は、ボリュームごとに `volume UUID: <ボリューム名> <UUID>` の行も出します。ほかのツールがボリュームの UUID を求めるときに使います。

### 2 つのシークレットの中身

`setup-environment.sh` は、同じ名前のシークレットがなければ、次の 2 つを作ります。どちらも JSON `{"username": ..., "password": ...}` で、パスワードは手元のマシンで作る 24 文字の英数字です。0600 のファイルを通して書き、画面には出しません。スタックができた後で、`FileSystemId` と `Purpose=s3ap-copy-test` のタグを付けます。同じ名前のシークレットが既にあるときは、そのまま使い、中身は確かめません。

| シークレット | 中身 | 使う場所 |
|---|---|---|
| `<NamePrefix>-fsx-ontap-fsxadmin-credentials` | `fsxadmin` とそのパスワード | CloudFormation が、ファイルシステムの `fsxadmin` のパスワードとして作成時に読む（パラメータにも出力にも出ない）。クライアント上の `ontap-setup.py` が、ONTAP REST API にログインするときに読む |
| `<NamePrefix>-smb-local-user` | `smbtest` とそのパスワード | `ontap-setup.py` が、ローカルの SMB ユーザーを作るときと、`--verify` で共有をマウントするときに読む。`setup-ontap.sh` が、`ct_ntfs` の Access Point の Windows ユーザー名を取るときに読む |

どちらも `teardown.sh --delete-secrets` で消えます。付けないと、1 つあたり月 $0.40 ほどで残り（`teardown.sh` の注記による）、同じ接頭辞の次の `setup-environment.sh` が再利用します。

### 作った Access Point とファイルシステムユーザー

| Access Point | ボリューム | 作る側 | ファイルシステムユーザー | ネットワーク起点 |
|---|---|---|---|---|
| `<NamePrefix>-dst-ap` | `ct_dsnfs`（UNIX） | テンプレート | UNIX の `root` | `Internet` |
| `<NamePrefix>-ntfs-ap` | `ct_ntfs`（NTFS） | `setup-ontap.sh`（`ontap-setup.py` が SMB ユーザーを作った後） | Windows の `CTSMBSRV\smbtest` | `Internet` |

- ネットワーク起点: テンプレートも `setup-ontap.sh` も VPC の設定を渡しません。VPC の設定を渡すのは、Access Point を VPC に限定するときだけです。渡さなければ、Amazon S3 は `NetworkOrigin` を `Internet` と返します（[GetAccessPoint](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetAccessPoint.html)、2026-12-08 に確認）。2026-12-07 の通しで `NetworkOrigin` を読んではいません。読むには `aws s3control get-access-point --account-id <アカウント ID> --name <Access Point の名前> --query NetworkOrigin` を使います。
- ファイルシステムユーザーは、作成後に変えられません。Amazon FSx の API には、Access Point の接続を作る、読む、外して消す操作はありますが、更新の操作はありません（[Actions](https://docs.aws.amazon.com/fsx/latest/APIReference/API_Operations.html)、2026-12-08 に確認）。変えるときは、Access Point を消して作り直します。エイリアスと ARN も変わります。
- Windows ユーザーの名前は、AWS CLI の短縮構文ではなく JSON のファイルで渡します。短縮構文ではバックスラッシュが残り、Access Point が `FAILED` になりました（「1 回通した結果」の不具合 2）。

### archive-verify-delete で使うときの値

別のリポジトリのパターン [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) を、この環境に試験的にデプロイできます。パターンが求める値をどこから取るかは、[examples README の「Using this environment with archive-verify-delete」](../../../../../examples/s3-access-points-copy/README.md#using-this-environment-with-archive-verify-delete)の表にあります。要点は次のとおりです。

- `AccessPointAlias` と `AccessPointArn` は `<NamePrefix>-dst-ap` の値です。`VolumeUuid` は `ct_dsnfs` の UUID です
- `OntapSecretArn` は `<NamePrefix>-fsx-ontap-fsxadmin-credentials` の ARN です。`OntapManagementIp` はファイルシステムの管理エンドポイントです
- このスタックのファイルシステム用セキュリティグループは、ONTAP REST API の TCP 443 を、クライアントのグループからしか許可しません。パターンの REST 関数のセキュリティグループからの 443 を許可するには、出力 `FsxSecurityGroupId` のグループに受信規則を足します。
- ボリュームの atime の設定（`-atime-update`、`-atime-update-period`）と、エクスポートポリシーの `-superuser` は、テンプレートが設定せず、この環境で値を読んでいません。パターンの `selection=ATIME` と `reapply.sh` が依存するので、使う前に ONTAP で読みます。コマンドは README にあります。
- この環境でパターンを動かした記録はありません。

### 検証用環境と本番の違い

この環境は、作って消すのが最も簡単な選択をしています。本番では、次を別に決めます。

| この検証用環境 | 本番で別に決めること |
|---|---|
| Access Point のユーザーが `root`。SMB ユーザーを `root` に対応づけている | Access Point ごとに、どのファイルシステムユーザーで動かすか。そのユーザーが読める範囲と消せる範囲 |
| `fsxadmin` の認証情報をローテーションなしのシークレットに置く。クライアントのロールが `<NamePrefix>-` のシークレットをすべて読める | アプリケーションが使う ONTAP のアカウント、シークレットを読める人、ローテーション |
| ONTAP REST API の TLS 検証を無効にしている | リージョンごとの AWS の認証局のバンドルを信頼するか（[AWS の記載](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-resources-ontap-apps.html#netapp-ontap-api)、2026-12-08 に確認） |
| 第 1 世代の Single-AZ、自動バックアップなし、最終バックアップなしでボリュームを削除 | デプロイタイプ、バックアップの方針、保持の要件 |
| SMB の共有が Everyone にフルコントロール。接続元はクライアントのセキュリティグループ 1 つ | 共有の ACL、セキュリティグループの接続元、ネットワーク経路 |
| 監査と監視の設定がない（DataSync のログも無効） | ログ、アラーム、見る人 |
| クライアントのロールが、テスト用のバケットと `<NamePrefix>-*` の Access Point に `s3:*` | ジョブに必要な操作だけを許可するロール |
| `teardown.sh --apply --delete-secrets` がシークレットを即時削除する | 削除の承認、保持、復旧 |

### 測定ごとに使うもの

| 測定 | 使うもの |
|---|---|
| ボリュームとバケットの間のサーバー側コピー | `<NamePrefix>-dst-ap`、2 つの汎用バケット。クライアントから実行 |
| S3 で書いたファイルの NFS と SMB での見え方 | NFS は `<NamePrefix>-dst-ap` と `ct_dsnfs`、SMB は `<NamePrefix>-ntfs-ap` と `ct_ntfs` |
| 復元イベント | 出力 `BucketPlainName` のバケット。イベントはロググループ `/aws/events/<NamePrefix>-restore` に入る |
| コピーツール | クライアントの `rclone`、`s5cmd`、`rsync`。ボリューム `ct_rsync` と `ct_dd`。DataSync タスク `<NamePrefix>-src-to-dsnfs` |

### 削除の手順と順番

```bash
./teardown.sh --region ap-northeast-1                          # 報告のみ
./teardown.sh --region ap-northeast-1 --apply --delete-secrets
```

この手順は 2026-12-07 に 1 回通しました（結果は「1 回通した結果」）。取り除く範囲は、スタックが作ったものに限ります。既存のファイルシステムに作った環境では、このスタックの SVM と、その上のボリュームと Access Point だけを消し、ファイルシステム、他の SVM、`fsxadmin` のシークレットは残します（結果は「既存のファイルシステムで 1 回通した結果」）。既存の SVM に作った環境では、スタックのリソースに載っているボリュームと、その Access Point だけを消し、SVM、SVM の既存のボリューム、ファイルシステム、SMB の設定は残します（結果は「既存の SVM で 1 回通した結果」）。既存のボリュームに作った環境では、ボリュームを 1 つも消さず、スタックの削除で S3 Access Point だけが消えます（結果は「既存のボリュームで 1 回通した結果」）。ファイルシステムを消すのは、スタックの出力 `FileSystemCreatedByStack` が `true` で、ファイルシステムにタグ `Purpose=s3ap-copy-test` があるときだけです。SVM を消すのは、出力 `SvmCreatedByStack` が `true` のときだけです。新しい出力がない古いスタックは、すべて作ったものとして扱います。`--stack-name` と `--name-prefix` を変えたときは、削除でも同じ値を渡します。順番は、S3 Access Points、バケットの中身（全バージョンと削除マーカー）、ボリューム、SVM、ファイルシステム、残ったバックアップ、スタック、シークレットです。ボリュームを Amazon FSx の API で最終バックアップなしに先に消すのは、スタックにボリュームを消させると、既定でボリュームごとに最終バックアップが作られ、課金が残るためです。各手順の後に読み戻し、残っていればスクリプトは 0 以外で終わります。WORM 系の機能（SnapLock、スナップショットのロック、Object Lock、Vault Lock）は、どこにも設定していないので、保持の設定が削除を止めることはありません。ただし、順番を守らないと消せません（Access Point が付いたボリュームは、先に Access Point を消します）。`--delete-secrets` を付けないと、シークレット 2 つが残ります。

ONTAP の監査を有効にして、ログの置き場に Amazon FSx の API で作った別のボリュームを使った場合は、削除の前に監査の設定を消します。そのボリュームは、監査の設定が残っている間は削除できず（`Cannot delete the volume because it is configured to hold audit logs`）、SVM とファイルシステムの削除も止まります。2026-12-09 に、`teardown.sh` がこのボリュームを 30 分待ってから SVM の削除で終了コード 1 になりました。監査の設定は ONTAP REST の `PATCH /api/protocols/audit/<SVM の UUID>`（`enabled` を `false`）のあと `DELETE` で消し、`DELETE` は 1 回目に「Final consolidation is in progress」で 500 になり、2 回目で成功しました。`teardown.sh` は、このボリュームで待ち続けずに理由を表示して終了するように変えました（`aws` コマンドを置き換えた確認だけで、実機では未確認）。手順の全体は [Hub の検証環境の README](../../../../../examples/s3-access-points-copy/README.md#teardown) にあります。

### 1 回通した結果

2026-12-07（UTC）に `ap-northeast-1` で 1 回通した結果です。パラメータは既定値で、`NamePrefix` だけを `cttest` にしました。

| 段階 | 所要時間（1 回） | 結果 |
|---|---|---|
| スタックの作成（`setup-environment.sh`） | 18 分 41 秒（11:57:02 から 12:15:43 UTC） | `CREATE_COMPLETE`。うちファイルシステムが 15 分 6 秒 |
| ONTAP の設定と確認（`setup-ontap.sh --verify`、修正後の再実行） | 41 秒 | SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピングは既存と判定。NFS v4.1 で `ct_dsnfs` と `ct_src`、SMB 3.0 で `ct_ntfs` をマウントして各 1 ファイルを書いて消せた。`cttest-ntfs-ap` を作って `AVAILABLE` になるまで約 30 秒。2 つの Access Point それぞれで PutObject、GetObject、DeleteObject が成功 |
| クライアントのツール | なし | `rclone` v1.76.0、`s5cmd` v2.3.0、`rsync` 3.5.2、`nfs-utils`、`cifs-utils` が入っていた |

作り直したファイルシステムの ONTAP は 9.19.1P4D3 で、元の環境の 9.19.1P4D1 と違いました。テンプレートは ONTAP の版を指定できないので、作る日によって版が変わります。比べる前に、両方の版を書いてください。

通して見つかり、直した不具合は次の 5 件です。1〜3 は作成側、4 と 5 は削除側です。

1. `setup-ontap.sh` の Run Command の呼び出しが、実行するコマンドを標準入力から読んでいて、空のコマンドを送っていた。クライアントの準備完了を待つループが一致せず、25 分たっても進まなかった。コマンドを引数で渡すように直した
2. NTFS ボリュームの Access Point を AWS CLI の短縮構文で作ると、Windows ユーザー名のバックスラッシュがエスケープされたまま渡り、Access Point が `FAILED`（`Failed to lookup the provided user in ONTAP`）になった。同じ値を JSON のファイルで渡すと `AVAILABLE` になった。JSON で渡すように直した
3. Access Point が `FAILED` のままでも、PutObject が失敗しても、`setup-ontap.sh` が 0 で終わっていた。どちらでも 0 以外で終わるように直した
4. `teardown.sh` の削除待ちが、`set -o pipefail` の下で `aws ... | grep -q` を使っていた。リソースが消えた後は AWS CLI の 0 以外の終了コードがパイプの結果になり、一致を判定できず、毎回 30 分の上限まで待っていた。出力を先に受けてから比べるように直した
5. `--force-delete-without-recovery` で消したシークレットは数秒間 describe で見えるため、1 回だけの読み戻しが「残っている」と報告していた。シークレットの段階は、消えるまで繰り返し確かめるように直した

### 既存のファイルシステムで 1 回通した結果

2026-12-10（UTC）に `ap-northeast-1` で、他の作業の SVM が 5 つある既存のファイルシステム（第 1 世代 Single-AZ、1,024 GiB、128 MBps、ONTAP 9.19.1P4D3）に対して、`--existing-file-system-id` と既存のシークレットを指定して 1 回通しました（`NamePrefix=ctmaru`、`CreateDataSync=false`）。

| 段階 | 所要時間（1 回） | 結果 |
|---|---|---|
| スタックの作成 | 3 分 57 秒（うち SVM が 2 分 2 秒） | `CREATE_COMPLETE`。出力の `FileSystemCreatedByStack` は `false`。ファイルシステムとそのセキュリティグループは作られず、既存のシークレットは作り直しもタグ付けもされなかった |
| ONTAP の設定と確認（`setup-ontap.sh --verify`） | 1 分 23 秒 | 既存のシークレットでの最初のログインが成功した。新しい SVM に SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピングを作り、NFS と SMB で各 1 ファイルを書いて消せた。2 つの Access Point で PutObject、GetObject、DeleteObject が成功した |
| 削除（報告のみ、続けて `--apply --delete-secrets`） | 計っていない | 報告は、このスタックの Access Point 2 つ、`ct_*` のボリューム 6 つ、SVM だけを挙げ、ファイルシステムは「kept」と表示した。実行で、それらとスタック、バケット、SMB ユーザーのシークレットが消え、読み戻しで確かめた |

前後でファイルシステムの SVM、ボリューム、S3 Access Points を一覧にして比べました。違いは、このスタックの SVM、そのボリューム 7 つ（`ct_*` の 6 つと SVM のルート）、Access Point 2 つだけでした。ファイルシステムは `AVAILABLE` のままで、バックアップは作られず、既存の `fsxadmin` のシークレットの最終変更日は変わりませんでした。クライアントからファイルシステムへ届いたのは、そのファイルシステムのセキュリティグループが VPC の CIDR を許可していたためです。許可していないファイルシステムでは試していません。

### 既存の SVM で 1 回通した結果

2026-12-10（UTC）に `ap-northeast-1` で、同じ既存のファイルシステム（第 1 世代 Single-AZ、1,024 GiB、128 MBps、ONTAP 9.19.1P4D3、他の作業の SVM が 5 つ）の、SMB サーバーのある（AD 非参加の）SVM に対して、`--existing-svm-id`、`--access-point-user-type WINDOWS`、`--access-point-user-name administrator`（その SMB サーバーのユーザー）を指定して 1 回通しました（`NamePrefix=ctsvm`）。

| 段階 | 所要時間（1 回） | 結果 |
|---|---|---|
| スタックの作成（`setup-environment.sh`） | 3 分 38 秒（23:28:24 から 23:32:02 UTC） | 検証用のボリューム 6 つ、クライアント、バケットが作られた。SVM、DataSync のタスク、SMB ユーザーのシークレットは作られなかった |
| ONTAP の設定と確認（`setup-ontap.sh --verify`） | 約 1 分 11 秒（23:32:02 から 23:33:13 UTC） | `existing SVM ...: no SMB server, local user, share or name mapping created` が出て、SMB の作成の行は 0 行。NFS v4.1 で `ct_dsnfs` と `ct_src` に書いて取り除けた。`ct_ntfs` の Access Point は、既存の Windows ユーザーで約 50 秒で `AVAILABLE`。2 つの Access Point で PutObject、GetObject、DeleteObject が成功 |
| 削除（報告のみ、続けて実行） | 計っていない | 報告は、スタックの 6 つのボリューム（`list-stack-resources` と一致）と Access Point 2 つだけを挙げ、`kept: SVM`、`kept: file system` を表示した。実行後、その SVM のボリュームの一覧（11 本）とファイルシステムの Access Point の一覧（8 つ）は、作成前と同じだった |

### 既存のボリュームで 1 回通した結果

2026-12-10（UTC）に `ap-northeast-1` で、同じ SVM の既存の UNIX ボリューム（2 GiB。ルートは uid 0、gid 0、モード 755。Access Point なし）に対して、`--existing-volume-id`、`--access-point-user-type UNIX`、`--access-point-user-name pcuser`、ネットワーク起点は既定の `Internet` で 1 回通しました（`NamePrefix=ctvol`）。

| 段階 | 所要時間（1 回） | 結果 |
|---|---|---|
| スタックの作成 | 38 秒（23:37:23 から 23:38:01 UTC） | 作られたリソースは `AWS::FSx::S3AccessPointAttachment` 1 つだけ |
| `setup-ontap.sh --verify` | 計っていない | 読み取りだけ（ListObjectsV2、1 件）で成功（`KeyCount` 1）。ボリュームには何も書いていない |
| 削除（報告のみ、続けて実行） | 実行 1 分 4 秒（23:40:27 から 23:41:31 UTC） | 報告は `kept: SVM`、`kept: the existing volume`、`kept: file system` と、スタックの削除だけ。読み戻しで Access Point とスタックが消えたことを確かめた。ボリュームの一覧と Access Point の一覧は、作成前と同じだった |

`pcuser` での書き込みは試していません。この通しは、既存のボリュームに何も書かない設定でした。ルートのモード 755 から、`pcuser` はルートに書けないと考えられますが、確かめていません。`setup-environment.sh` にボリュームだけを渡してユーザーを渡さないと、終了コード 2 で止まりました。テンプレートの Rules は、偽のボリューム ID で `create-stack` を呼ぶと、作成の開始から 3 秒で `ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` を返して止まり、リソースは作られませんでした。変更セットの作成は止まらず、実行の時点で止まります。

### 確認していないこと

- `ap-northeast-1` 以外のリージョンと、ONTAP 9.19.1P4D1 と 9.19.1P4D3 以外のバージョン（理由: 予算。リージョンごと、版ごとに別のファイルシステムが要る）
- 第 2 世代と Multi-AZ のファイルシステム（理由: このテンプレートの範囲外。価格の行と `DeploymentType` のパラメータが変わる）
- AD に参加した SVM、新規でも既存でも（理由: 範囲外。[`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/) を使う）
- Systems Manager と Amazon S3 へ、VPC エンドポイントだけで到達するサブネット（理由: 時間。2026-12-07 の通しが使った経路は記録していない）
- ボリュームの `-atime-update-period` の値、エクスポートポリシーの `-superuser` の値、読み取りだけの権限の ONTAP REST ユーザーで足りるか（理由: 時間。この環境では読んでいない）
- 2026-12-07 の通しの中での、NTFS ボリュームへの `CopyObject` の所有者と ACL（理由: 範囲外。2026-12-09 に同じテンプレートの環境で別に測った。結果は [S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)）
- セキュリティグループがクライアントを通さない既存のファイルシステム（理由: 予算。テンプレートは他のファイルシステムのセキュリティグループを変えないので、専用の環境が要る）
- `AccessPointNetworkOrigin=VPC` の S3 Access Point と、VPC エンドポイントを経由した呼び出し（理由: 時間。VPC エンドポイントの用意が別に要る）
- 既存のボリュームの形での Windows ユーザーの S3 Access Point（理由: 時間。実測は UNIX ユーザーだけ）
- 既存の SVM で、新しいボリュームのエクスポートポリシーがクライアントを通さない場合（理由: 時間。測った SVM では通った）
- 既存のボリュームの形での、S3 Access Point を通した書き込み（理由: 範囲外。この通しは、既存のボリュームに何も書かない設定だった）
