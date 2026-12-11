---
title: S3 Access Point を通るリクエストは、呼び出した主体に関わらず 1 人のファイルシステムユーザーとして判定される：examples/s3-access-points-copy で作った Access Point の利用者向けの手引き
lifecycle: [build, operate]
domains: [data-utilization, security-governance]
evidence: verified
verified_on: 2026-12-10
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: SINGLE_AZ_1
lang: ja
---

# S3 Access Points のコピー検証環境が作った S3 Access Point を使う手引き（利用者向け）

[`examples/s3-access-points-copy/`](../../../../../examples/s3-access-points-copy/) のテンプレートが作った S3 Access Point を、アプリケーションや手元のツールから呼び出す人に向けて、エイリアスと ARN の取り方、どのユーザーとして判定されるか、読み書きできる範囲、呼び出せる場所、監査の記録の場所を書きます。

## このノートで学べること

- 運用者から何を受け取るか。S3 Access Point の名前、エイリアス、ARN の取り方
- すべてのリクエストが、1 つのファイルシステムユーザーとして判定されること
- 読み書きできる範囲が、IAM ではなくボリュームの権限で決まること
- ネットワーク起点が `VPC` の S3 Access Point を、VPC の外から呼べないこと
- 監査の記録が、ONTAP の監査と CloudTrail の S3 データイベントに分かれて残ること

## このノートが答えないこと

- 作る、取り除く、形を選ぶ運用。[運用者向けの手引き](s3ap-copy-env-operator-guide.md)にあります
- テンプレートとスクリプトの読み方。[開発者向けの手引き](s3ap-copy-env-developer-guide.md)にあります
- S3 Access Point の認可の設計（IAM と Access Point ポリシーの書き方、拒否の層の切り分け）。[S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md)にあります
- ボリュームの権限（モードビットと ACL）の設計

## 前提レベル

basic

## 本文

> **区分**: `verified`（検証日 2026-12-10、UTC、`ap-northeast-1`、ONTAP 9.19.1P4D3）。既存のボリュームの S3 Access Point（UNIX ユーザー `pcuser`）は、ListObjectsV2 で 1 件を読むところまでを 1 回確かめました。書き込みは試していません。

### 運用者から受け取るもの

S3 Access Point は、運用者が作ります。形によって、名前とユーザーが違います。

| S3 Access Point | 作られる形 | 付くボリューム | ファイルシステムユーザー |
|---|---|---|---|
| `<NamePrefix>-dst-ap` | 新規、既存のファイルシステム、既存の SVM | 新しく作られた `ct_dsnfs`（UNIX） | UNIX の `root`（固定） |
| `<NamePrefix>-ntfs-ap` | 新規、既存のファイルシステム。既存の SVM では、Windows ユーザーを渡したときだけ | 新しく作られた `ct_ntfs`（NTFS） | Windows のユーザー（新規と既存のファイルシステムの形では、`CTSMBSRV\smbtest`） |
| `<NamePrefix>-ap` | 既存のボリューム | 運用者が指定した既存のボリューム | 運用者が指定したユーザー（`UNIX` か `WINDOWS`） |

運用者に確かめる値は、次の 4 つです。

1. 使う S3 Access Point の名前（「運用者から受け取るもの」の表の `<NamePrefix>` を含む）
2. アカウント ID とリージョン。S3 Access Point を呼べるのは、同じアカウントと同じリージョンです（制約の根拠は [FSx for ONTAP の S3 Access Points を S3 として使うときの制約](s3-access-point-constraints.md)）
3. その S3 Access Point が判定に使うファイルシステムユーザー
4. ネットワーク起点（`Internet` か `VPC`）

### エイリアスと ARN の取り方

名前を知っていれば、Amazon FSx の API で、エイリアスと ARN を読めます。

```bash
aws fsx describe-s3-access-point-attachments --names ctvol-ap \
  --query "S3AccessPointAttachments[0].S3AccessPoint"
```

出力の `Alias` がエイリアス、`ResourceARN` が ARN です。ARN の形は `arn:aws:s3:<リージョン>:<アカウント ID>:accesspoint/<名前>` で、オブジェクトは末尾に `/object/<キー>` を付けます。エイリアスは `<名前>-<ランダムな文字列>-ext-s3alias` の形です。どちらも、S3 API でバケット名を渡す引数に使えます（[AWS の説明](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/referencing-access-points-for-fsxn.html)）。

```bash
aws s3api list-objects-v2 --bucket arn:aws:s3:ap-northeast-1:123456789012:accesspoint/ctvol-ap --max-keys 1
```

エイリアスを設定ファイルなどに埋め込んだ場合、S3 Access Point を作り直すと、エイリアスが変わります。名前を変えて作り直せば、ARN も変わります。運用者が作り直したら、設定を更新します。

IAM の側では、呼び出すロールやユーザーのポリシーが、ARN の 2 つの形（`accesspoint/<名前>` とオブジェクトの `accesspoint/<名前>/object/*`）に、必要な S3 のアクションを許可している必要があります。このテンプレートは、S3 Access Point に Access Point ポリシーを付けません。テンプレートが作るクライアントのロールは、検証用に、`<NamePrefix>-*` の S3 Access Point に `s3:*` を許可しています。アプリケーションのロールは、必要なアクションだけに絞ります。

### すべてのリクエストが 1 つのユーザーとして判定されること

S3 Access Point を通るリクエストは、呼び出した IAM の主体が誰であっても、S3 Access Point に結び付けた 1 つのファイルシステムユーザーとして、ボリュームの権限で判定されます。アプリケーション A のロールで呼んでも、アプリケーション B のロールで呼んでも、ボリュームの中では、同じユーザーが読み書きしたことになります。

- IAM のポリシーは、呼び出せるか（入口）を決めます。ボリュームの中で何に触れるかは、決めません
- ファイルシステムユーザーは、S3 Access Point を作る時点で決まり、作成後に変えられません。変えるには、S3 Access Point を作り直します
- そのため、呼び出す側ごとに触れる範囲を分けたいなら、S3 Access Point とそのユーザーを分けます（呼び出し側のロールを分けるだけでは、ボリュームの中の範囲は分かれません）

### 読み書きできる範囲の決まり方

読み書きできる範囲は、そのファイルシステムユーザーが、ボリュームのファイルに対して持つ権限です。UNIX のボリュームではモードビット、NTFS のボリュームでは ACL で決まります。IAM で `s3:*` を許可しても、ボリュームの権限を超えては、読み書きできません。

| ユーザー | 実測 | 条件 |
|---|---|---|
| UNIX の `root` | 所有者が 1234:5678、モード 640 のファイルを読めて、取り除けた | 別のパターン（archive-verify-delete）の README に記録された 1 回の測定 |
| UNIX の非 root（uid 65534） | `root` が所有する、モード 755 のディレクトリで、DeleteObject が `AccessDenied` になった | 同じ README の 1 回の測定 |
| UNIX の `pcuser` | ボリュームのルート（uid 0、gid 0、モード 755）に対する ListObjectsV2 が、1 件を返して成功した。書き込みは試していない | 2026-12-10、既存のボリューム 2 GiB、1 回 |
| NTFS の Windows ユーザー | PutObject で作ったファイルの所有者は、S3 Access Point の Windows ユーザーで、継承された ACL が 1 つ付いた | 2026-11-30 の測定。[S3 Access Points で書いたファイルを NFS と SMB で読む](s3-access-points-write-read-over-nfs-versions.md)に記録 |

`pcuser` の行から、ルートのモード 755 では、`pcuser` はルートに書けないと考えられます。書き込みは試していないので、確かめていません。

`<NamePrefix>-dst-ap` は、`root` として、新しく作った `ct_dsnfs` の全体に触れます。検証用のボリュームなので問題ありませんが、本番のデータのボリュームに同じ構成を作るなら、`root` を選びません。

### ネットワーク起点と呼び出せる場所

ネットワーク起点は、S3 Access Point の作成時に決まり、作成後に変えられません。確かめるには、`aws s3control get-access-point --account-id <アカウント ID> --name <S3 Access Point の名前> --query NetworkOrigin` を使います。

| ネットワーク起点 | 呼び出せる場所 | 確認の状況 |
|---|---|---|
| `Internet` | インターネットから。VPC の中からも、S3 のゲートウェイエンドポイントを通して呼べる | VPC の中からの呼び出しは、2026-08-17 と 2026-08-18 に確かめた |
| `VPC` | 作成時に指定した VPC からだけ。S3 のゲートウェイエンドポイントかインターフェイスエンドポイントを通る。VPC の外からは呼べない | 確かめていない |

VPN、Direct Connect、Transit Gateway、ピア接続で VPC に入る呼び出し元は、ゲートウェイエンドポイントでは経路を制御されません。そのため、`VPC` 起点の S3 Access Point を、オンプレミスから呼ぶには、インターフェイスエンドポイントが要ります（AWS の記載。[S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md)に整理しています）。

### 監査の記録の場所

「誰が何をしたか」は、2 か所に分かれて残ります。片方だけでは、答えられません。

| 記録 | 残るもの | 残らないもの |
|---|---|---|
| ONTAP のファイルアクセス監査 | 操作の種類、ボリュームとパス、S3 Access Point に結び付けたユーザー（Windows ユーザーなら SID）。`Source` は `HTTP` | 呼び出した IAM の主体。呼び出し元のアドレス（記録されるのは AWS 側のアドレス） |
| CloudTrail の S3 データイベント | 呼び出した IAM の主体、API の操作、`sourceIPAddress` | ボリュームの中の、ファイルシステムユーザーとしての判定の結果 |

このテンプレートは、どちらも有効にしません。ONTAP の監査は ONTAP 側で有効にし、CloudTrail の S3 データイベントは S3 Access Point に対して構成します。既存のボリュームの形では、ONTAP の監査が既に有効かどうかを、運用者に確かめます。詳細は、権限設計のノートの [監査ログに記録される主体](../../security-governance/notes/access-point-authorization-layers.md#監査ログに記録される主体)と [ONTAP の監査と CloudTrail の役割分担](../../security-governance/notes/access-point-authorization-layers.md#ontap-の監査と-cloudtrail-の役割分担)にあります。

S3 Access Point を共用で 1 つだけ作ると、ファイルアクセス監査では、全員が同じ主体として記録されます。呼び出し側ごとにファイル単位の操作を追う要件があるなら、S3 Access Point を分けます。

### 失敗したときの見方

| 見えるもの | 見るもの |
|---|---|
| `AccessDenied` | IAM の側（Layer 1）で拒否されたか、ボリュームの権限（Layer 2）で拒否されたかを切り分ける。方法は [`AccessDenied` のメッセージによる層の切り分け](../../security-governance/notes/access-point-authorization-layers.md#accessdenied-のメッセージによる層の切り分け) |
| VPC の外からの呼び出しがタイムアウトする、または拒否される | ネットワーク起点を確かめる（「ネットワーク起点と呼び出せる場所」の表）。`VPC` 起点なら、VPC の内側から呼ぶ |
| 書き込みや取り除きだけが `AccessDenied` になり、読み取りは通る | ボリュームの権限。そのファイルシステムユーザーが、そのディレクトリに書けるかを、運用者に確かめる |
| S3 Access Point がない、または状態が `AVAILABLE` でない | 運用者に、`aws fsx describe-s3-access-point-attachments --names <名前> --query "S3AccessPointAttachments[0].[Lifecycle,LifecycleTransitionReason]"` の結果を確かめてもらう |

### 確認していないこと

- ネットワーク起点が `VPC` の S3 Access Point の呼び出し（理由: 時間。VPC エンドポイントの用意が別に要る）
- 既存のボリュームの形での Windows ユーザーの S3 Access Point（理由: 時間）
- `pcuser` での書き込み（理由: 範囲外。2026-12-10 の通しは、既存のボリュームに何も書かない設定だった）

## Read next

[S3 Access Points コピー検証環境の運用者向けの手引き](s3ap-copy-env-operator-guide.md)

<!-- lang-switcher:start -->
🌐 [日本語](s3ap-copy-env-user-guide.md) | [English](../../../../en/domains/data-utilization/notes/s3ap-copy-env-user-guide.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->
