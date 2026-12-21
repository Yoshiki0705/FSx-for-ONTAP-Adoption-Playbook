---
title: S3 Files のバケットと FSx for ONTAP のボリュームをサーバー側コピーでつなぐと、属性は既定では写らず、反映の待ちは方向で約 1.5 秒と約 60 秒に分かれる
lifecycle: [design, operate]
domains: [data-utilization]
evidence: verified
verified_on: 2026-11-30
region: ap-northeast-1
lang: ja
---

# S3 Files のバケットと FSx for ONTAP のボリュームをサーバー側コピーでつなぐと、何が写り、どれだけ待つか

## 結論

データの正本を Amazon S3 のバケットに置き Amazon S3 Files でファイルとして読む構成と、正本を Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のボリュームに置き S3 Access Points で S3 API から読む構成は、S3 Access Points のサーバー側コピーで、選んだファイルだけを行き来させられます。2026-11-25 に東京リージョンで 1 回ずつ（反復は下の表）確かめた結果は次のとおりです（バケットからボリュームへのコピーの所要時間と、メタデータの追加の確認は 2026-11-30）。

- ボリュームの Access Point からバケットへ `CopyObject` したファイルは、S3 Files のマウントで p50 約 1.5 秒（64 B）、p50 約 1.1 秒（8 MiB）で読めました
- S3 Files で書いたファイルがバケットに出るまでは p50 約 64 秒で、S3 Files のエクスポートの待ち（約 60 秒）がそのまま乗ります。その後のバケットからボリュームへのコピーにかかった時間は、この測定では記録していません。別に 2026-11-30 に測った、汎用バケットから Access Point への `CopyObject` は、64 B で 71〜281 ms、1 GiB で 11.6〜19.8 秒でした（下の表）。逆向き（ボリュームからバケット）の 64 B の `CopyObject` は 21 回とも 0.07〜0.35 秒でした
- バケットからボリュームへ `CopyObject` したときの `Content-Type` とユーザー定義のメタデータは、Access Point の `HeadObject` で返りました。`file-owner`、`file-group`、`file-permissions` を付けても、NFS で見る所有者とモードは変わりませんでした（2026-11-30）
- ファイルの所有者とモードは、既定では写りません。S3 Files 側では `root:root`、`0644`、FSx for ONTAP 側では Access Point に設定したファイルシステムユーザーになります。バケットへ写すときに S3 Files のメタデータ（`file-owner`、`file-group`、`file-permissions`）を付ければ、S3 Files 側の所有者とモードは指定した値になりました

コピーはファイル単位の複製です。どちらを正本にするかを決め、もう片方は写しとして扱います。

![上の段は、Amazon EC2 が Amazon S3 Files に書いたファイルが約 64 秒（実測）でバケットへエクスポートされ、CopyObject で S3 Access Points を通して FSx for ONTAP のボリュームへ写る流れ。下の段は、ボリュームのファイルを S3 Access Points からバケットへ CopyObject し、約 1.0〜1.5 秒で S3 Files から EC2 が読める流れ](../../../../_assets/images/s3files-s3ap-copy-bridge.svg)

図の内容は下の表と同じです（[暗い背景の版](../../../../_assets/images/s3files-s3ap-copy-bridge-dark.svg)、[English](../../../../_assets/images/s3files-s3ap-copy-bridge-en.svg)）。

## 背景

S3 Files と FSx for ONTAP の S3 Access Points は、どちらも同じデータをファイルと S3 API の両方で扱えます。違いは正本の位置で、S3 Files はバケット、FSx for ONTAP はボリュームです。2026-11 までは、両方を使う組織が一方から他方へファイルを渡すには、クライアントでファイルを読み出して書き直す必要がありました。S3 Access Points のサーバー側コピーで、バケットと Access Point の間をクライアントを通さずに写せるようになりました（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/s3-access-points-server-side-copy-fsx/)）。

| 組み合わせ | 正本 | ファイルとして読む | S3 API で読む | 向く場面 |
|---|---|---|---|---|
| 1. FSx for ONTAP と S3 Access Points | ボリューム | NFS（v3、v4.x）、SMB | ボリュームに付けた Access Point | NAS の利用者がいて、同じデータを分析や AI のサービスにも読ませたい |
| 2. S3 バケットと S3 Files | バケット | NFSv4.1 / 4.2（AWS 上の Linux） | バケット | データがすでにバケットにあり、Linux のアプリにファイルとして読ませたい |
| 3. 1 と 2 をサーバー側コピーでつなぐ | 用途ごとに決める | 両方 | 両方 | 2 つの正本の間で、選んだファイルだけを渡したい |

組み合わせ 3 は、1 と 2 の制約をどちらも引き受けます。写しが増えるので、どちらを更新するかの約束と、写しを消す手順が要ります。

## 詳細

### 反映までの時間

時間は、コピーを呼ぶ API の完了から、同じ EC2 で読めるようになるまでです。0.5 秒ごとに確かめたので、値は 0.5 秒刻みに近くなります。タイムアウト（300 秒）は 0 件でした。

| # | 方向 | 大きさ | 存在が見えるまで（p50 / p90 / max） | 中身が一致するまで（p50 / p90 / max） | n |
|---|---|---|---|---|---|
| 1 | Access Point → バケット（`CopyObject`）→ S3 Files で読む | 64 B | 1.516 / 1.517 / 1.517 秒 | 1.568 / 1.575 / 1.623 秒 | 10 |
| 2 | 同上 | 8 MiB | 1.014 / 1.517 / 1.517 秒 | 1.117 / 1.601 / 1.609 秒 | 10 |
| 3 | 同上、`aws s3 cp`（マルチパートのコピー） | 1 GiB | 1.516 秒 | 6.973 秒（読み出しと SHA-256 の計算を含む） | 1 |
| 4 | S3 Files で書く → バケットの `GetObject` で読める | 64 B | min 62.033 / p50 63.578 / max 65.626 秒（n = 5 のため p90 は max と同じ） | - | 5 |

- 1 と 2 のコピーの API そのものは、64 B で p50 0.075 秒、8 MiB で p50 0.192 秒でした。1 GiB の `aws s3 cp` は 4.65 秒でした
- 4 の値は、S3 Files のドキュメントにある「60 秒間書き込みがないとエクスポートを始める」（[同期](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)）と合います。CloudWatch の `AWS/S3/Files` の `ExportAge`（Maximum）は 61.887〜65.509 秒で、クライアント側の値とほぼ一致しました
- `ImportAge`（Maximum）は 2.01〜6.895 秒でした。`ImportAge` は 1 回ごとの反映時間と対応していないので、1〜3 の対照には使っていません
- 4 で写ったオブジェクトを、バケットからボリュームの Access Point へ `CopyObject` すると、NFS でボリュームを読んだ SHA-256 が 5 件とも一致しました

#### 汎用バケットから Access Point への `CopyObject` の所要時間

2026-11-30 に、EC2（boto3）から、汎用バケットのオブジェクトを Access Point へ `CopyObject` した API の所要時間です。コピー先は 128 MBps のファイルシステムのボリュームです。各 5 回で、SHA-256 は NFS で読んで一致しました。

| 大きさ | コピー元のオブジェクト | 所要時間 |
|---|---|---|
| 64 B | 単一の PUT | 71.4〜281.0 ms（最初の 1 回が最も遅い 281.0 ms。残り 4 回は 71.4〜79.1 ms） |
| 1 GiB | 単一の PUT | 11.6〜12.1 秒 |
| 1 GiB | マルチパート（8 MiB のパート） | 18.1〜19.8 秒 |

マルチパートで書いたコピー元の方が長かった理由は、調べていません。この値は、128 MBps のファイルシステムでの 5 回ずつの観測で、コピー先の MBps を変えた場合は測っていません。

### 属性の扱い

| 方向 | コピーの指定 | 読んだ側の所有者とモード | 出典 |
|---|---|---|---|
| ボリューム → バケット → S3 Files | 既定（メタデータを写す） | `root:root`、`0644`（コピー元のファイルは 1234:5678、640） | 実測、10 + 10 件 |
| ボリューム → バケット → S3 Files | `--metadata-directive REPLACE --metadata file-owner=1234,file-group=5678,file-permissions=0100640` | `1234:5678`、`0640` | 実測、1 件（1 回の観測。再現は未確認） |
| S3 Files → バケット → ボリューム | 既定 | NFS の `stat` で `0:1`、`0644`。Access Point に設定したファイルシステムユーザー（UNIX の root）による | 実測、5 件 |
| 汎用バケット → ボリューム | `file-owner`、`file-group`、`file-permissions` のユーザー定義メタデータを付ける | NFS の `stat` で `0:1`、`644`。メタデータは `HeadObject` で返るが、所有者とモードは変わらない | 実測（2026-11-30） |
| 同上、写した後 | HeadObject のメタデータの値で、NFS から `chown` と `chmod` | `1234:5678`、`640`。ETag とメタデータは変わらない | 実測（2026-11-30） |

- Access Point の `HeadObject` は、ボリュームのファイルの所有者やモードをメタデータとして返しません。そのため、そのまま写すと S3 Files は、POSIX のメタデータがないオブジェクトの既定値（ファイルは `root:root`、`0644`）を使います（[POSIX permissions in S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-posix-permissions.html)）
- S3 Files がエクスポートしたオブジェクトには、ユーザー定義のメタデータが 8 つ付いていました。`file-owner`、`file-group`、`file-permissions`、`file-mtime`、`file-atime`、`file-btime`、`fs-id`、`user-agent` です。ドキュメントが挙げるのは前の 3 つで、残りは観測した値です
- この 8 つのメタデータは、ボリュームの Access Point へ写した後も `HeadObject` で返りました。ボリュームの UNIX の所有者とモードには反映されません
- `Content-Type` とユーザー定義のメタデータは、`CopyObject` の既定（`COPY`）でコピー元の値が保たれ、`--metadata-directive REPLACE --content-type <値>` を付けると指定した値になりました。どちらも Access Point の `HeadObject` で確かめました（2026-11-30）
- 所有者とモードを保つ必要があるファイルは、写す前にコピー元の `stat` を記録し、バケットへ写すときに上の 3 つのメタデータを付けます。ボリュームへ写す方向では、写した後に NFS で `chown` と `chmod` を付け直すと、指定した値になりました（2026-11-30）。rsync と AWS DataSync は試していません
- NTFS ボリュームの Access Point へ `CopyObject` で取り込むと、ファイルの所有者は Access Point の Windows ユーザー、ACL は取り込み先の親ディレクトリから継承された形になり、同じ 4 つのメタデータを付けても所有者、ACL、更新時刻は変わりませんでした（2026-12-09、ONTAP 9.19.1P4D3、ワークグループの SVM と AD 参加の SVM、各 3 回以上。UNIX ボリュームと同じ向きの結果）。ONTAP の監査の記録と CloudTrail の役割分担を含む測定は、[S3 Access Point の権限設計](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)にあります

### 組み合わせの選び方

| 手元の状況 | 素直な組み合わせ | 引き受けること |
|---|---|---|
| NAS の利用者（SMB、NFSv3）がいて、同じデータを S3 API のサービスにも読ませたい | 1 | 正本はボリューム。S3 API の機能は Access Point の対応表の範囲（[FSx for ONTAP S3 Access Points は S3 として使えるか](s3-access-point-constraints.md)） |
| データがバケットにあり、AWS 上の Linux から NFSv4 で読みたい | 2 | バケットにバージョニングが必須。ファイル側の書き込みがバケットに出るまで約 60 秒 |
| データレイクのバケットから、NAS の利用者に選んだファイルだけを渡したい | 3（バケット → Access Point） | 所有者はコピー先の Access Point のユーザーになる。渡した後の更新はどちらが正本かを決める |
| NAS の成果物を、S3 Files を使う Linux のアプリに渡したい | 3（Access Point → バケット） | 所有者とモードを保つには、S3 Files のメタデータを付けて写す |
| 同じデータを両方から常に更新したい | どれも合わない | コピーは同期ではありません。片方を正本にし、もう片方は読むだけにします |

> **区分**: 時間と属性は、下の環境で 2026-11-25 に測った値です。S3 Files の機能、メタデータのキー、エクスポートの待ちの記載は AWS のドキュメントに基づきます（2026-11-25 に閲覧）。性能の測定ではなく、本番の値を保証するものではありません。

### 3 つの構成の月額の費目の割合と、請求件数の仮定

> **区分**: この節の割合と金額は、料金表の単価 × 数量の計算値で、測定値でも請求額でもありません。出典は、著者が 2026-12-06 に公開した記事「[NFS・SMB と S3 API で使うファイルの正本をどこに置くか](https://hakobiya.hatenablog.com/entry/fsxn-s3files-s3ap-copy-source-of-truth)」の記述です。東京リージョンの単価は 2026-11-25 に AWS Price List API で取得した値です。割合を費目から再計算した記録は、このリポジトリにありません。費目ごとの内訳は、[S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) の費用の比較（`finops-s3-vs-s3ap.md`）の「正本の位置で分けた 3 つのパターン」にあります。

3 つの構成は、保存量が論理 20 TiB（20,480 GiB）、オブジェクトの大きさが 64 KiB と 4 MiB の 2 通り、読み書きの条件が 5 通り（保存量に対する割合と、1 か月に読む回数）の、10 通りで計算されています。正本をボリュームに置く構成は、第 1 世代の `SINGLE_AZ_1`、スループット容量 128 MBps、SSD に 10,322 GiB（使用率は約 83%）です。正本をバケットに置く構成は、64 KiB のオブジェクトの全量が S3 Files の高性能ストレージ（ファイルシステム側に持つ低遅延の保管領域）に載り、4 MiB のオブジェクトは載らない、という仮定です。この仮定は S3 Files の既定の同期設定（128 KiB 未満のファイルのデータを取り込む）に基づくもので、実際に載る割合は測っていません。

| 構成 | 条件 | 月額に占める割合 |
|---|---|---|
| 正本をボリュームに置く | 10 通りすべて | SSD の費用が 70〜87%。SSD の月額は $1,548 で、どの行も同じ |
| 正本をボリュームに置く | 64 KiB、全量を毎月書き換える 2 通り | Access Point への `PutObject` のリクエストが 16〜17% |
| 正本をバケットに置く | 64 KiB | S3 Files の高性能ストレージが 61〜93% |
| 正本をバケットに置く | 4 MiB | S3 の保管が 91〜100%（オブジェクトが高性能ストレージに載らないため） |

計算では、容量プールからの `GetObject` 1 回を、請求される容量プールの読み取りのリクエスト 1 件として数えました。4 MiB のオブジェクトを容量プールから `GetObject` で 1 回読むと、CloudWatch の操作数（`CapacityPoolReadOperations`）は 34.67〜36.73 回でした（2026-10-20、S3-Burst-on-ONTAP-Files の測定）。請求の件数が操作数に従うなら、1 回が約 35 件として請求されます。その場合、正本をボリュームに置く構成の 4 MiB、保存量の 10% を月 10 回読む条件で、読み取りのリクエストの費目は月 $0.58 から約 $20 になります。月額 $1,782 に対しては約 1% です。`GetObject` 1 回あたりの請求の件数は測っていません（理由: 予算と時間）。

## 検証環境

| 項目 | 値 |
|---|---|
| リージョン | ap-northeast-1 |
| 検証日 | 2026-11-25（UTC）。バケットからボリュームへのコピーの所要時間とメタデータは 2026-11-30（UTC） |
| 追加の測定の環境（2026-11-30） | ap-northeast-1、FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D1、UNIX スタイルのボリュームと、ファイルシステムユーザーが UNIX の root の Access Point。EC2 `t3.large`、Amazon Linux 2023、カーネル 6.18、同じサブネット、boto3 |
| コピー元のボリューム | FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4（パッチの表記は `P4`）、UNIX セキュリティスタイル。Access Point のネットワークオリジンはインターネット、ファイルシステムユーザーは UNIX の root |
| コピー先のボリューム | 別の FSx for ONTAP 第 1 世代 `SINGLE_AZ_1`、128 MBps、ONTAP 9.19.1P4D1（REST で確認）。Access Point の設定は同上。「[S3 Access Points の書き込みと NFS の読み取り](s3-access-points-write-read-over-nfs-versions.md)」の測定は、このコピー先のファイルシステムで行った |
| S3 Files | 新しく作った汎用バケット（バージョニング有効、SSE-S3）の全体をスコープにしたファイルシステム。同期設定は既定（`ON_DIRECTORY_FIRST_ACCESS`、`sizeLessThan` 131072、`daysAfterLastAccess` 30） |
| クライアント | EC2 `t3.large`、Amazon Linux 2023（カーネル 6.18.62）、`amazon-efs-utils` 4.0.0、AWS CLI 2.38.0。S3 Files は NFSv4.2（属性キャッシュ 0 秒）、FSx for ONTAP は NFSv3 でマウント |
| 測り方 | コピーの API と読み取りを同じ EC2 で実行。0.5 秒ごとに確認、タイムアウト 300 秒 |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を
> 保証するものではありません。ディレクトリへの初回アクセスの直後や、高性能ストレージから期限切れになったファイルの反映は測っていません。

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `aws s3api copy-object --bucket <S3 Files のバケット> --key check/a.bin --copy-source <Access Point のエイリアス>/check/a.bin` の後、S3 Files のマウントで `stat` と `sha256sum` を繰り返す | 写したファイルが読めるまでの時間と、所有者とモードの既定値 |
| 2 | 同じコピーに `--metadata-directive REPLACE --metadata file-owner=<uid>,file-group=<gid>,file-permissions=0100640` を付ける | S3 Files 側の所有者とモードが指定どおりになるか |
| 3 | S3 Files のマウントでファイルを書き、`aws s3api get-object` が成功するまでの時間を測る。その後、Access Point へ `copy-object` し、ボリュームを NFS で `stat` する | エクスポートの待ちと、ボリューム側の所有者 |

### 確認手順のコマンド

次のコマンドは、上の表の手順を実行できる形にした例です。この測定に使ったスクリプトそのものではありません。読む側の EC2 に、FSx for ONTAP のボリュームを `/mnt/fsx` へ、S3 Files のファイルシステムを `/mnt/s3files` へマウントしておきます。

手順 1 と 2 は、先にボリュームの Access Point へ書いたファイルを、バケットへコピーします。約 1〜1.5 秒で見え、`0:0 644`（`root:root`、モード `0644`）が返れば、S3 Files の既定値で、コピー元の所有者とモードは引き継がれていません。

```bash
head -c 64 /dev/urandom > a.bin
aws s3api put-object --bucket <Access Point のエイリアス> --key check/a.bin --body a.bin
aws s3api copy-object --bucket <S3 Files のバケット> --key check/a.bin \
  --copy-source <Access Point のエイリアス>/check/a.bin
until stat /mnt/s3files/check/a.bin >/dev/null 2>&1; do sleep 0.5; done
stat -c '%u:%g %a' /mnt/s3files/check/a.bin
```

手順 3 は、S3 Files のマウントでファイルを書き、バケットで `head-object` が成功するまでの時間を測ります。2026-11-25 の測定では p50 が約 64 秒でした。

```bash
echo test > /mnt/s3files/check/b.bin
start=$(date +%s.%N)
until aws s3api head-object --bucket <S3 Files のバケット> --key check/b.bin >/dev/null 2>&1; do sleep 1; done
echo "$(date +%s.%N) - $start" | bc
```

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

## よくある誤解

| 誤解 | 実際 |
|---|---|
| サーバー側コピーで、S3 Files とボリュームの間を同期できる | コピーは 1 回ごとのファイルの複製です。変更を追い続ける仕組みはありません |
| ボリュームから写したファイルは、S3 Files でも元の所有者とモードになる | 既定では `root:root`、`0644` になりました。S3 Files のメタデータを付けて写すと指定した値になります |
| S3 Files が付けたメタデータは、ボリュームへ写すと UNIX の属性になる | オブジェクトのメタデータとしては残りますが、NFS で見る所有者とモードは Access Point のファイルシステムユーザーで決まります |
| S3 Files で書いたファイルはすぐにボリュームへ写せる | バケットに出るまで約 60 秒かかります。写すのはその後です |
| S3 Files で編集中のファイルにバケット側から上書きコピーしても、編集は残る | S3 Files はバケットを正として扱い、編集中のファイルを `.s3files-lost+found-<ファイルシステム ID>` へ移します（[同期](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)）。S3 Files で編集するプレフィックスと、コピーで書き込むプレフィックスを分けます |

## 関連ドキュメント

- [S3 Access Points のサーバー側コピーは、どの用途で使い、どの用途で使わないか](s3-access-points-server-side-copy-use-cases.md)
- [書いた側と読む側が違うと、見えるまでの時間は方向で決まる](how-long-until-a-write-is-visible.md)
- [FSx for ONTAP S3 Access Points は S3 として使えるか](s3-access-point-constraints.md)
- [ファイルストレージの選択肢の比較](../../../reference/comparison/file-storage-options.md)
- [S3 Files と S3 Burst on ONTAP Files の比較検証（S3-Burst-on-ONTAP-Files）](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/s3files-vs-flexcache.md)
