---
title: コピー検証環境の 4 つの形は、3 つの `Existing*Id` が決め、スクリプトは出力を読み戻して動く：開発者向けの手引き
lifecycle: [build, operate]
domains: [data-utilization]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: ja
---

# S3 Access Points コピー検証環境のテンプレートとスクリプトを読んで拡張する手引き（開発者向け）

[`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) のテンプレートとスクリプトを読む人、変更する人に向けて、形ごとに作られるリソース、Conditions と Rules と出力の関係、撤去が範囲を決める出力、変更したときに回す確認を書きます。

## このノートで学べること

- 4 つの形（新規、既存のファイルシステム、既存の SVM、既存のボリューム）で、どのリソースが作られ、どれが作られないか
- 3 つのパラメーターが、どの Condition を通って、リソースと出力を切り替えるか
- Rules が止める組み合わせと、止める理由
- `teardown.sh` と `setup-ontap.sh` が、どの出力を読んで動きを変えるか
- 変更したときに回す確認の順序と、それぞれが何を見つけるか

## このノートが答えないこと

- 形の選び方、デプロイ、撤去の運用。[運用者向けの手引き](s3ap-copy-env-operator-guide.md)にあります
- 作られた S3 Access Point の呼び出し方。[利用者向けの手引き](s3ap-copy-env-user-guide.md)にあります
- 新規の形の設計判断と、1 回通した結果。[検証環境のノート](s3ap-copy-test-environment.md)にあります
- 第 2 世代、Multi-AZ のファイルシステムのための変更（確認していません）

## 前提レベル

advanced

## 本文

> **区分**: `verified`（検証日 2026-12-10、UTC、`ap-northeast-1`、ONTAP 9.19.1P4D3）。この手引きの、テンプレートとスクリプトの対応は、ファイルを読んで書きました。実機の結果は、各形を 1 回ずつ通したものです。このディレクトリに自動テストはなく、確認は手元の検査と実機の通しで取ります。

### 全体の構造

形を決めるのは、テンプレートの 3 つのパラメーター `ExistingFileSystemId`、`ExistingSvmId`、`ExistingVolumeId` が空かどうかだけです。空かどうかが Conditions になり、Conditions がリソースと出力を切り替えます。スクリプトは、形を引数から再計算せず、スタックの出力とパラメーターを読み戻して動きを決めます。

| ファイル | 形の決め方 | 読むもの |
|---|---|---|
| `fsxontap-s3ap-copy-test.yaml` | 3 つの `Existing*Id` が空か | パラメーター |
| `setup-environment.sh` | 引数の組み合わせ（テンプレートの Rules と同じ組み合わせを、CloudFormation を呼ぶ前に確かめる） | 引数、AWS の `describe` |
| `setup-ontap.sh` | スタックの出力 `SvmCreatedByStack` と `VolumesCreatedByStack` | 出力、パラメーター `AccessPointUserType` と `AccessPointUserName` |
| `teardown.sh` | スタックの出力 `FileSystemCreatedByStack`、`SvmCreatedByStack`、`VolumesCreatedByStack`、`ExistingVolumeAccessPointName` | 出力、`list-stack-resources`、ファイルシステムのタグ |
| `ontap-setup.py` | 引数 `--skip-smb` | 引数。`setup-ontap.sh` が渡す |

### 形ごとに作られるリソースの対応表

| リソース | Condition | 新規 | 既存のファイルシステム | 既存の SVM | 既存のボリューム |
|---|---|---|---|---|---|
| `FsxSecurityGroup`、`FileSystem` | `CreateFileSystem` | 作る | 作らない | 作らない | 作らない |
| `Svm` | `CreateSvm` | 作る | 作る | 作らない | 作らない |
| `ClientSecurityGroup`、`ClientRole`、`ClientInstanceProfile`、`Client` | `CreateTestVolumes` | 作る | 作る | 作る | 作らない |
| `VolumeSource`、`VolumeRsync`、`VolumeDsnfs`、`VolumeDd`、`VolumePv`、`VolumeNtfs` | `CreateTestVolumes` | 作る | 作る | 作る | 作らない |
| `AccessPointUnix`（`<NamePrefix>-dst-ap`、`VolumeDsnfs`、UNIX `root`） | `CreateTestVolumes` | 作る | 作る | 作る | 作らない |
| `AccessPointExisting`（`<NamePrefix>-ap`、`ExistingVolumeId`） | `AttachExistingVolume` | 作らない | 作らない | 作らない | 作る |
| `BucketPlain`、`BucketVersioned`、`DirectoryBucket`、`RestoreLogGroup`、`RestoreLogPolicy`、`RestoreRule` | `CreateTestVolumes` | 作る | 作る | 作る | 作らない |
| `DataSyncSourceLocation`、`DataSyncDestinationLocation`、`DataSyncTask` | `WithDataSync` | `CreateDataSync` が `true` のとき作る | `CreateDataSync` が `true` のとき作る | 作らない | 作らない |

テンプレートの外で、スクリプトが作るものがあります。

| 作るもの | 作る場所 | 新規 | 既存のファイルシステム | 既存の SVM | 既存のボリューム |
|---|---|---|---|---|---|
| SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピング | `ontap-setup.py`（`setup-ontap.sh` が Run Command で実行） | 作る | 作る | 作らない（`--skip-smb`） | 作らない |
| `ct_ntfs` の S3 Access Point `<NamePrefix>-ntfs-ap` | `setup-ontap.sh`（`create-and-attach-s3-access-point`） | 作る | 作る | `AccessPointUserType=WINDOWS` と `AccessPointUserName` を渡したときだけ | 作らない |
| SMB ユーザーのシークレット `<NamePrefix>-smb-local-user` | `setup-environment.sh` | 作る | 作る | 作らない | 作らない |
| `fsxadmin` のシークレット | `setup-environment.sh` | 作る | 作らない（既存を使う） | 作らない（既存を使う） | 作らない（既存を使う） |

DataSync が既存の SVM で作られないのは、SVM の ARN をテンプレートが作れないためです（SVM をスタックが作るときだけ `!GetAtt Svm.ResourceARN` を使えます）。

### Conditions と Rules と出力の関係

| Condition | 式 | 使う場所 |
|---|---|---|
| `CreateFileSystem` | `ExistingFileSystemId` が空 | `FsxSecurityGroup`、`FileSystem`、`Svm` の `FileSystemId`、出力 `FileSystemId`、`FileSystemCreatedByStack`、`FsxSecurityGroupId` |
| `CreateSvm` | `ExistingSvmId` が空 | `Svm`、各ボリュームの `StorageVirtualMachineId`、出力 `SvmId`、`SvmCreatedByStack`、`WithDataSync` |
| `CreateTestVolumes` | `ExistingVolumeId` が空 | クライアントの 4 リソース、ボリューム 6 つ、`AccessPointUnix`、バケット、ルール、`WithDataSync`、出力 `ClientInstanceId` など |
| `AttachExistingVolume` | `CreateTestVolumes` の否定 | `AccessPointExisting`、出力 `ExistingVolumeAccessPointName` |
| `WindowsUser`、`HasUserName`、`VpcOrigin` | `AccessPointUserType` が `WINDOWS`、`AccessPointUserName` が空でない、`AccessPointNetworkOrigin` が `VPC` | `AccessPointExisting` の `FileSystemIdentity` と `S3AccessPoint` |
| `InstallTools` | `InstallCopyTools` が `true` | クライアントのユーザーデータ |
| `WithDataSync` | `CreateTestVolumes` かつ `CreateSvm` かつ `CreateDataSync` が `true` | DataSync の 3 リソース |

3 つの `Existing*Id` が空かどうかの組み合わせは 8 通りありますが、意味があるのは 4 通りです。残りを止めるのが、Rules です。

| Rule | 条件（`RuleCondition`） | 要求するもの |
|---|---|---|
| `ExistingSvmNeedsExistingFileSystem` | `ExistingSvmId` が空でない | `ExistingFileSystemId` が空でない |
| `ExistingVolumeNeedsExistingSvm` | `ExistingVolumeId` が空でない | `ExistingSvmId`、`AccessPointUserType`、`AccessPointUserName` がどれも空でない |

Rules がなければ、`ExistingVolumeId` を渡して `AccessPointUserName` を空にしたスタックは、`unset` という名前のユーザーで `AccessPointExisting` の作成まで進み、S3 Access Point は `FAILED` になると考えられます（試していません）。Rules は、リソースを作る前に止めます。

`AccessPointExisting` の `FileSystemIdentity` には、`AccessPointUserName` が空のとき `unset` という文字列が入る分岐があります。この分岐はデプロイされません。他の形でユーザー名が空のとき、テンプレートが形として有効であり続けるための値です。ユーザー名が空のまま `AttachExistingVolume` が真になる組み合わせは、Rules が先に止めます。

出力と、それを読む者は次のとおりです。

| 出力 | 出る形 | 値 | 読む者 |
|---|---|---|---|
| `FileSystemId` | すべて | 新規なら作ったファイルシステム、それ以外は `ExistingFileSystemId` | `setup-ontap.sh`、`teardown.sh` |
| `FileSystemCreatedByStack` | すべて | `CreateFileSystem` なら `true` | `teardown.sh`（ファイルシステムの削除と、`fsxadmin` のシークレットの削除） |
| `FsxAdminSecretName` | すべて | 渡したシークレット名 | `setup-ontap.sh`（ONTAP へのログイン） |
| `SvmId` | すべて | 作った SVM、または `ExistingSvmId` | `setup-ontap.sh`、`teardown.sh` |
| `SvmCreatedByStack` | すべて | `CreateSvm` なら `true` | `setup-ontap.sh`（`--skip-smb`）、`teardown.sh`（SVM の削除） |
| `VolumesCreatedByStack` | すべて | `CreateTestVolumes` なら `true` | `setup-ontap.sh`（既存のボリュームの形の早期終了）、`teardown.sh`（ボリュームの範囲） |
| `ExistingVolumeAccessPointName` | 既存のボリューム | `<NamePrefix>-ap` | `setup-ontap.sh`（`AVAILABLE` の待ち）、`teardown.sh`（読み戻し） |
| `ClientInstanceId`、`ClientSecurityGroupId` | 既存のボリューム以外 | クライアントの値 | `setup-ontap.sh`、利用者 |
| `FsxSecurityGroupId` | 新規 | ファイルシステムのセキュリティグループ | 他のツールの受信規則 |
| `BucketPlainName`、`BucketVersionedName`、`DirectoryBucketName`、`UnixAccessPointName` | 既存のボリューム以外 | 各リソースの名前 | `teardown.sh`（バケットを空にする） |

存在しない出力は、`aws cloudformation describe-stacks --query "Stacks[0].Outputs[?OutputKey=='X'].OutputValue" --output text` で空文字列になります。`setup-ontap.sh` の `param()` は `| [0]` を使うので、存在しないパラメーターは `None` と出ます。比べるときは、空文字列と `None` の両方を扱います。

### teardown が撤去の範囲を決める出力

`teardown.sh` は、最初に出力を読み、次の変数で範囲を決めます。

| 変数 | 出どころ | 決めること |
|---|---|---|
| `FS_CREATED` | 出力 `FileSystemCreatedByStack`。出力が空で `FS_ID` があれば `true`（古いスタック）。`true` でも、ファイルシステムにタグ `Purpose=s3ap-copy-test` がなければ `false` | ファイルシステムと、残ったバックアップの削除。`fsxadmin` のシークレットの削除 |
| `SVM_CREATED` | 出力 `SvmCreatedByStack`。出力が空で `SVM_ID` があれば `true` | SVM の削除。`false` なら `kept: SVM ...` |
| `VOLS_CREATED` | 出力 `VolumesCreatedByStack`。出力が空で `SVM_ID` があれば `true` | `FS_CREATED` が `true` でないときの、ボリュームの範囲 |
| `VOLS` | `FS_CREATED` が `true` ならファイルシステムの全ボリューム。そうでなく `VOLS_CREATED` が `true` なら、`list-stack-resources` の `AWS::FSx::Volume`。どちらでもなければ空 | S3 Access Point の取り外しと、ボリュームの削除 |
| `AP_EXISTING` | 出力 `ExistingVolumeAccessPointName` | 読み戻しの対象。S3 Access Point はスタックの削除で消える |

ボリュームを `list-stack-resources` から取るのは、既存の SVM のボリュームに触れないためです。ファイルシステムをスタックが作ったときだけ、ファイルシステムの全ボリュームを対象にします。ファイルシステムごと取り除くので、手で足した SVM も取り除く必要があり、その SVM はボリュームを持つ間は削除できないためです。

削除の順序は、S3 Access Point、バケットの中身、ボリューム（最終バックアップなし）、SVM、ファイルシステム、バックアップ、スタック、シークレットです。ボリュームを Amazon FSx の API で先に取り除くのは、スタックに削除させると、ボリュームごとに最終バックアップが作られるためです。各段階で読み戻し、残っていれば 0 以外で終わります。

`setup-ontap.sh` も、出力で分岐します。

| 条件 | 動き |
|---|---|
| `VolumesCreatedByStack` が `false` | ONTAP の設定をせず、`ExistingVolumeAccessPointName` の S3 Access Point が `AVAILABLE` になるのを待つ。`--verify` は ListObjectsV2 を 1 件だけ呼ぶ。`AVAILABLE` でなければ終了コード 1 |
| `SvmCreatedByStack` が `false` | `ontap-setup.py --skip-smb`。NTFS の S3 Access Point は、パラメーター `AccessPointUserType` が `WINDOWS` で `AccessPointUserName` が空でないときだけ作る。そうでなければ `skipped S3 Access Point ...` を表示する |
| 上のどちらでもない | SMB を含む通常の設定と、`ct_ntfs` の S3 Access Point の作成 |

### 変更したときに回す確認

順序は、安く速いものから実機へです。

1. **静的検査。** `make cfn`（`cfn-lint`、`CFN_PATHS` に `examples` を含む）、`make shell`（`shellcheck --severity=style`、`SH_PATHS` に `examples` を含む）。`ontap-setup.py` は `make python` の対象（`PY_PATHS`）に入っていないので、`python3 -m py_compile examples/s3-access-points-copy/ontap-setup.py` と、実機の通しで確かめます
2. **負のテスト。** 通してはいけない入力で、止まることを見ます。
   - `setup-environment.sh` に `--existing-volume-id` だけを渡して、`--access-point-user-type` を渡さない。終了コード 2 と `--existing-volume-id needs --access-point-user-type UNIX or WINDOWS`
   - 偽のボリューム ID（形式だけ合う `fsvol-0123456789abcdef0`）と、実在の VPC とサブネットで、`aws cloudformation create-stack` を直接呼ぶ。`AccessPointUserType` を渡さない。作成の開始から数秒で `Parameter validation failed: assertion error: ExistingVolumeId needs AccessPointUserType (UNIX or WINDOWS).` になり、リソースは作られない（2026-12-10 に、3 秒で確かめた）。VPC とサブネットは、パラメーターの型が `AWS::EC2::VPC::Id` と `AWS::EC2::Subnet::Id` なので、実在の値が要ります
   - Rules は、変更セットの作成では止まりません。`aws cloudformation deploy` は変更セットを使うので、`setup-environment.sh` の事前の確認を外すと、実行の時点で止まります

3. **撤去の範囲の確認。** 新しい出力がない古いスタックに、報告のみの `teardown.sh` を流して、変更前と同じ範囲（SVM 1 回とファイルシステム）が挙がることを見ます。各形のスタックには、報告のみで `kept:` の行と、取り除くものの一覧を読みます。実機に作れない分岐（ONTAP の監査のボリュームで止まる経路）は、`aws` を差し替えたスタブで通せますが、実機の結果ではありません。実機で通すまで「スタブでだけ確かめた」と書きます。スタブを使う確認は、変更前のスクリプトで落ちることを 1 回見てから信用します
4. **実機の通し。** 形を 1 つ選び、作る前、作った後、撤去の後に、同じ一覧を取って比べます。

   ```bash
   aws fsx describe-storage-virtual-machines --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'StorageVirtualMachines[].[StorageVirtualMachineId,Name]' --output text | sort > svm-before.txt
   aws fsx describe-volumes --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'Volumes[].[VolumeId,Name]' --output text | sort > volumes-before.txt
   aws fsx describe-s3-access-point-attachments --filters Name=file-system-id,Values=fs-0123456789abcdef0 \
     --query 'S3AccessPointAttachments[].Name' --output text | tr '\t' '\n' | sort > access-points-before.txt
   aws fsx describe-backups --filters Name=file-system-id,Values=fs-0123456789abcdef0 --query 'Backups[].BackupId' --output text
   aws secretsmanager describe-secret --secret-id <fsxadmin のシークレット> --query LastChangedDate --output text
   ```

   作った後の差は、スタックのリソースだけであること、撤去の後の一覧が `diff` で作る前と同じになることを見ます。`fsxadmin` のシークレットの最終変更日が変わっていないこと、新しいバックアップがないことも見ます。2026-12-10 の通しでは、この比較で、既存のファイルシステムの差が「SVM 1 つ、ボリューム 7 つ、S3 Access Point 2 つ」だけだと確かめました

5. **文書。** examples README、[運用者向けの手引き](s3ap-copy-env-operator-guide.md)、[検証環境のノート](s3ap-copy-test-environment.md)の値の表と、撤去の範囲が、コードと一致していること。`make all`

形を足すときは、次を同じ変更で行います。パラメーターと Rules、Condition、リソースと出力、`setup-environment.sh` の事前確認、`setup-ontap.sh` と `teardown.sh` の分岐、上の確認。出力を足すときは、その出力がない古いスタックで、`teardown.sh` が変更前と同じ範囲を挙げることを確かめます。

### 確認していないこと

- 他のリージョン、ONTAP 9.19.1P4D3 以外のバージョン（理由: 予算）
- 第 2 世代、Multi-AZ のファイルシステム（理由: 範囲外。`DeploymentType` のパラメーターが変わる）
- `AccessPointNetworkOrigin=VPC` と、既存のボリュームの形の `WINDOWS`（理由: 時間）
- 自動テスト（理由: 範囲外。このディレクトリには、テストのディレクトリがなく、`TEST_DIRS` にも入っていない）

## Read next

[S3 Access Points コピー検証環境の利用者向けの手引き](s3ap-copy-env-user-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](s3ap-copy-env-developer-guide.md) | [English](../../../../en/domains/data-utilization/notes/s3ap-copy-env-developer-guide.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->
