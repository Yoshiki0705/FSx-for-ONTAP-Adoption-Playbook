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

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の S3 Access Points、サーバー側コピー、コピーツールの測定に使った環境を、[`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) の CloudFormation テンプレート 1 つとスクリプト 3 つ（作成 2 つ、削除 1 つ）で作り直せます。作成、ONTAP の設定、マウント、Access Point 経由の書き込みまでを 1 回通して確かめました。削除のスクリプトは、この検証では実行していません。

## このノートで学べること

- 測定に使った構成（第 1 世代 Single-AZ、SSD 1024 GiB、128 MBps、UNIX と NTFS のボリューム、Linux クライアント、バケット 3 つ）を、どのファイルが作るか
- CloudFormation で作れないもの（ワークグループの SMB サーバー、ローカルユーザー、共有、名前マッピング、NTFS ボリューム側の S3 Access Points）を、どの順で足すか
- 1 時間あたりの費用の見積り（2026-12-07、`ap-northeast-1`、約 $0.48）
- 削除の順番と、ボリュームの最終バックアップを残さないための理由
- 1 回通した所要時間と、通して見つかった不具合（3 件、修正済み）

## このノートが答えないこと

- 測定値そのもの。値は[サーバー側コピーの用途](s3-access-points-server-side-copy-use-cases.md)、[NFS と SMB での読み出し](s3-access-points-write-read-over-nfs-versions.md)、[S3 Files との連携](s3-files-and-access-points-bridged-by-copy.md)にあります
- 第 2 世代、Multi-AZ、Active Directory に参加した SVM（未確認。AD は [`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/) が別に扱います）
- `ap-northeast-1` 以外のリージョン（未確認）

## 前提レベル

intermediate

## 本文

>
> **区分**: `verified`（検証日 2026-12-07、`ap-northeast-1`、`SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D3）。作成、ONTAP の設定、マウント、Access Point 経由の書き込みを 1 回ずつ通した結果です。**所要時間は 1 回の観測で、ばらつきは測っていません。** 削除の手順（`teardown.sh --apply --delete-secrets`）も 1 回通し、Access Point、バケット、ボリューム、SVM、ファイルシステム（バックアップは残らない）、スタック、シークレット 2 つが消えたことを読み戻しで確かめました。
>

### この環境が支える検証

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

### 費用の見積り

2026-12-07 に AWS Price List API で読んだ `ap-northeast-1` のオンデマンド価格です。第 1 世代の Single-AZ のファイルシステムの行を使いました。月額は 730 時間で割っています。

| 項目 | 単価 | 1 時間あたり |
|---|---|---|
| SSD ストレージ | $0.15 / GB-月 × 1024 GB | $0.21 |
| スループット容量 | $0.906 / MBps-月 × 128 MBps | $0.16 |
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

`--verify` を付けると、`ct_dsnfs` と `ct_src` を NFS で、`ct_ntfs` を SMB でマウントして 1 ファイルずつ書き、2 つの Access Point それぞれに PutObject、GetObject、DeleteObject を 1 回ずつ行います。

### 測定ごとに使うもの

| 測定 | 使うもの |
|---|---|
| ボリュームとバケットの間のサーバー側コピー | `<prefix>-dst-ap`、2 つの汎用バケット。クライアントから実行 |
| S3 で書いたファイルの NFS と SMB での見え方 | NFS は `<prefix>-dst-ap` と `ct_dsnfs`、SMB は `<prefix>-ntfs-ap` と `ct_ntfs` |
| 復元イベント | 出力 `BucketPlainName` のバケット。イベントはロググループ `/aws/events/<prefix>-restore` に入る |
| コピーツール | クライアントの `rclone`、`s5cmd`、`rsync`。ボリューム `ct_rsync` と `ct_dd`。DataSync タスク `<prefix>-src-to-dsnfs` |

### 削除の手順と順番

```bash
./teardown.sh --region ap-northeast-1                          # 報告のみ
./teardown.sh --region ap-northeast-1 --apply --delete-secrets
```

この節の手順は、実機で実行していません（未確認）。順番は、S3 Access Points、バケットの中身（全バージョンと削除マーカー）、ボリューム、SVM、ファイルシステム、残ったバックアップ、スタック、シークレットです。ボリュームを Amazon FSx の API で最終バックアップなしに先に消すのは、スタックにボリュームを消させると、既定でボリュームごとに最終バックアップが作られ、課金が残るためです。各手順の後に読み戻し、残っていればスクリプトは 0 以外で終わります。WORM 系の機能（SnapLock、スナップショットのロック、Object Lock、Vault Lock）は、どこにも設定していないので、削除は常にできます。

### 1 回通した結果

2026-12-07（UTC）に `ap-northeast-1` で 1 回通した結果です。パラメータは既定値で、`NamePrefix` だけを `cttest` にしました。

| 段階 | 所要時間（1 回） | 結果 |
|---|---|---|
| スタックの作成（`setup-environment.sh`） | 18 分 41 秒（11:57:02 から 12:15:43 UTC） | `CREATE_COMPLETE`。うちファイルシステムが 15 分 6 秒 |
| ONTAP の設定と確認（`setup-ontap.sh --verify`、修正後の再実行） | 41 秒 | SMB サーバー、ローカルユーザー、共有 2 つ、名前マッピングは既存と判定。NFS v4.1 で `ct_dsnfs` と `ct_src`、SMB 3.0 で `ct_ntfs` をマウントして各 1 ファイルを書いて消せた。`cttest-ntfs-ap` を作って `AVAILABLE` になるまで約 30 秒。2 つの Access Point それぞれで PutObject、GetObject、DeleteObject が成功 |
| クライアントのツール | なし | `rclone` v1.76.0、`s5cmd` v2.3.0、`rsync` 3.5.2、`nfs-utils`、`cifs-utils` が入っていた |

作り直したファイルシステムの ONTAP は 9.19.1P4D3 で、元の環境の 9.19.1P4D1 と違いました。テンプレートは ONTAP の版を指定できないので、作る日によって版が変わります。比べる前に、両方の版を書いてください。

通して見つかり、直した不具合は次の 3 件です。

1. `setup-ontap.sh` の Run Command の呼び出しが、実行するコマンドを標準入力から読んでいて、空のコマンドを送っていた。クライアントの準備完了を待つループが一致せず、25 分たっても進まなかった。コマンドを引数で渡すように直した
2. NTFS ボリュームの Access Point を AWS CLI の短縮構文で作ると、Windows ユーザー名のバックスラッシュがエスケープされたまま渡り、Access Point が `FAILED`（`Failed to lookup the provided user in ONTAP`）になった。同じ値を JSON のファイルで渡すと `AVAILABLE` になった。JSON で渡すように直した
3. Access Point が `FAILED` のままでも、PutObject が失敗しても、`setup-ontap.sh` が 0 で終わっていた。どちらでも 0 以外で終わるように直した
4. `teardown.sh` の削除待ちが、`set -o pipefail` の下で `aws ... | grep -q` を使っていた。リソースが消えた後は AWS CLI の 0 以外の終了コードがパイプの結果になり、一致を判定できず、毎回 30 分の上限まで待っていた。出力を先に受けてから比べるように直した
5. `--force-delete-without-recovery` で消したシークレットは数秒間 describe で見えるため、1 回だけの読み戻しが「残っている」と報告していた。シークレットの段階は、消えるまで繰り返し確かめるように直した

### 確認していないこと

- `ap-northeast-1` 以外のリージョンと、ONTAP 9.19.1P4D1 と 9.19.1P4D3 以外のバージョン
- 第 2 世代と Multi-AZ のファイルシステム（価格の行と `DeploymentType` のパラメータが変わります）
- AD に参加した SVM（[`examples/multiprotocol-ad/`](../../../../../examples/multiprotocol-ad/) を使います）
