---
title: FSx for Windows から FSx for ONTAP へ SMB でコピーすると、DataSync は設定した範囲だけ、robocopy は /COPYALL /B で所有者・DACL・SACL を保った
lifecycle: [migrate]
domains: [multiprotocol-identity, security-governance]
evidence: verified
verified_on: 2026-12-12
region: ap-northeast-1
ontap_version: 9.19.1P4D3
deployment_type: MULTI_AZ_1
lang: ja
---

# FSx for Windows から FSx for ONTAP へ SMB でコピーすると、何が保たれるか？

DataSync は `SecurityDescriptorCopyFlags` に指定した範囲だけを保ち、`NONE` では所有者と DACL がコピー先の既定に置き換わりました。robocopy は `/COPYALL /DCOPY:DAT /B` で、所有者、DACL、SACL、属性、時刻のすべてが一致しました。

## このノートで学べること

- DataSync の `SecurityDescriptorCopyFlags` の 3 つの値（`NONE`、`OWNER_DACL`、`OWNER_DACL_SACL`）で、コピー先の所有者、DACL、SACL がどう変わるか
- robocopy の `/COPYALL /DCOPY:DAT /B` で、同じ 1,101 件の所有者、DACL、SACL が保たれたこと
- DataSync の FSx for ONTAP のロケーションで、SMB の版を `SMB3` に固定するとタスクが失敗し、`AUTOMATIC` では成功したこと

## このノートが答えないこと

- 転送の速度と、大量のファイルでの所要時間。測ったのは約 1,000 ファイル、合計 39,390 バイトです
- コピー元がオンプレミスのファイルサーバーや自己管理の Windows のときの結果。コピー元は FSx for Windows でした
- `SMB2` を指定したときの挙動と、`SMB3` が失敗した理由。確かめていません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 03 — 移行](../README.md)

---

### 結論

**SMB のコピーで SACL まで保つには、DataSync は `OWNER_DACL_SACL`、robocopy は `/COPYALL` を指定します。** どちらも、コピーを実行するアカウントに、コピー先の SVM で十分な権限が要ります。

> **区分**: `verified` — 検証日 2026-12-12、`ap-northeast-1`、FSx for ONTAP 第 1 世代 `MULTI_AZ_1`（HA ペア 1 組、256 MBps、SSD 1,024 GiB）、ONTAP 9.19.1P4D3。各設定 1 回の実測です。生のログはアカウントのリソース ID を含むため、公開していません。DataSync と robocopy のコピー先は AD に参加した SVM の SMB 共有です。

| ツールと指定 | 所有者 | DACL | SACL | 属性、作成・更新の時刻 |
|---|---|---|---|---|
| DataSync `NONE` | `BUILTIN\Administrators` に置き換わった | 継承した Everyone に置き換わった | コピーされなかった | 保たれた |
| DataSync `OWNER_DACL` | 保たれた | 保たれた（明示の拒否、継承の無効化、CREATOR OWNER を含む） | コピーされなかった | 保たれた |
| DataSync `OWNER_DACL_SACL` | 保たれた | 保たれた | 保たれた | 保たれた |
| robocopy `/COPYALL /DCOPY:DAT /MIR /B` | 保たれた | 保たれた | 保たれた | 保たれた |

---

### 実測の条件

コピー元は FSx for Windows の共有に作った 100 フォルダー × 10 ファイル（合計 1,101 件）で、次の 5 種類の ACL を持たせました。

| フォルダー | ACL の型 |
|---|---|
| d000〜d059 | 継承だけ |
| d060〜d069 | 特定のユーザーへの明示の拒否（読み取り）を子へ継承 |
| d070〜d079 | 継承を無効にし、グループと管理者に明示の許可 |
| d080〜d089 | CREATOR OWNER。ファイルの所有者を特定のユーザーに変更 |
| d090〜d099 | 監査（SACL）。Everyone の成功と失敗を継承 |

7 番目のファイルごとに隠し属性、11 番目ごとに読み取り専用を付け、作成と更新の時刻は過去の固定値にしました。

DataSync はエージェントなしで、FSx for Windows から FSx for ONTAP へ、3 つのタスク（値ごとに 1 つ）を順に実行しました。ロケーションのユーザーは、ディレクトリの管理者アカウント（`AWS Delegated FSx Administrators` のメンバー）です。このグループを SVM の `BUILTIN\Administrators` に加えてありました。robocopy は、Windows の管理用ホストで SYSTEM として、両方の共有をこの管理者アカウントでマップして実行しました。

---

### DataSync での結果

3 つのタスクとも、1,101 件を転送して検証も成功しました（39,390 バイト、タスクの所要時間は約 7〜9 秒）。コピー元との比較は、所有者、DACL、SACL、継承の保護フラグ、属性、作成・更新の時刻を、1 件ずつ読み取って行いました。

| 値 | 差が出た項目 |
|---|---|
| `NONE` | 所有者 1,101 件、DACL 1,101 件、SACL 110 件、継承の保護フラグ 10 件。属性と時刻は 0 件 |
| `OWNER_DACL` | SACL 110 件だけ |
| `OWNER_DACL_SACL` | 0 件 |

コピー先には、DataSync が作る `.aws-datasync` フォルダーが加わりました。[DataSync のメタデータの扱い](https://docs.aws.amazon.com/datasync/latest/userguide/metadata-copied.html)は、FSx for ONTAP の SMB への転送で所有者、DACL、SACL がコピーされると書いています。一方、[API リファレンスの `SecurityDescriptorCopyFlags`](https://docs.aws.amazon.com/sdk-for-cpp/latest/api/aws-cpp-sdk-datasync/html/class_aws_1_1_data_sync_1_1_model_1_1_options.html) の記述は、この値が使われるのは SMB と FSx for Windows の間、または FSx for Windows 同士の転送だけと読めます。この測定では、FSx for ONTAP のコピー先でも 3 つの値が効きました。

---

### robocopy での結果

`robocopy <コピー元> <コピー先> /COPYALL /DCOPY:DAT /MIR /B /R:1 /W:1` で、101 ディレクトリ（ルートを含む）、1,000 ファイルをコピーしました（所要時間は約 22 秒、終了コード 1）。1,101 件すべてで、所有者、DACL、SACL、保護フラグ、属性、作成・更新の時刻がコピー元と一致しました。

`/B`（バックアップモード）は、実行するホストの SeBackupPrivilege と SeRestorePrivilege に加えて、ファイルサーバー側でも、マップしたユーザーのグループ権限を使います。この測定では、そのユーザーが SVM の `BUILTIN\Administrators` に入っていました。同じ条件を[実測ノート](robocopy-rsync-datasync-into-fsx-for-ontap.md)では、コンピューターアカウントを `BUILTIN\Backup Operators` に加えて確かめています。

---

### DataSync の SMB の版

| 指定 | 結果 |
|---|---|
| `Protocol.SMB.MountOptions.Version=SMB3` | 3 つのタスクとも `SyncTaskErrorLocationNotAdded`（`mount error(95): Operation not supported`）で失敗 |
| `Version=AUTOMATIC` | 3 つとも成功。SVM の SMB 暗号化を必須にしたままコピーできた |

SVM 側では SMB 2、3、3.1 が有効でした。SVM の SMB 暗号化の必須を外しても、コピー先のフォルダーを先に作っても、`SMB3` の失敗は変わりませんでした。失敗の理由は確かめていません。SMB の版を固定する理由がなければ、`AUTOMATIC` のままにしてください。

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.19.1P4D3 |
| リージョン | ap-northeast-1 |
| 構成 | FSx for ONTAP 第 1 世代 `MULTI_AZ_1`、HA ペア 1 組、256 MBps、SSD 1,024 GiB。AD に参加した SVM。コピー元は FSx for Windows |
| データ | 100 フォルダー × 10 ファイル、合計 1,101 件、39,390 バイト。5 種類の ACL を含む |
| 検証日 | 2026-12-12（日本時間） |

> **注意**: 上記はこの環境での 1 回ずつの実測で、一般的なサービス上限や本番環境での再現を保証するものではありません。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| DataSync は既定で SACL までコピーする | `NONE` では所有者と DACL も置き換わり、`OWNER_DACL` では SACL がコピーされなかった。SACL まで要るなら `OWNER_DACL_SACL` を指定する |
| `SecurityDescriptorCopyFlags` は FSx for Windows の間でしか使えない | API リファレンスにはそう読める記述があるが、FSx for ONTAP（SMB）のコピー先でも 3 つの値が効いた |
| SMB の版は固定した方が安全 | `SMB3` に固定するとマウントできなかった。`AUTOMATIC` では、暗号化を必須にしたまま成功した |

---

## 自環境での確認手順

使い捨てのコピー先で行います。コピー元に、明示の拒否、継承の無効化、SACL を持つファイルを含めてください。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | コピー元に、5 種類の ACL を持つテストデータを作る | 保ちたい項目が、データに含まれているか |
| 2 | DataSync のタスクを、`SecurityDescriptorCopyFlags` を変えて 3 つ作り、順に実行する（SMB の版は `AUTOMATIC`） | 値ごとの保持の範囲 |
| 3 | `Get-Acl` で、コピー元とコピー先の所有者、SDDL、監査の設定を 1 件ずつ比べる | 差が出る項目の数 |
| 4 | robocopy を `/COPYALL /DCOPY:DAT /B` で実行し、同じ比較をする | robocopy でも保たれるか |

### 期待結果

- 手順 3: `NONE` は所有者と DACL が置き換わり、`OWNER_DACL` は SACL だけ差が出て、`OWNER_DACL_SACL` は差が 0 件になる
- 手順 4: 差が 0 件になる。`/B` が失敗するときは、実行アカウントのコピー先での権限を確認する

## Read next

- [rsync、robocopy、DataSync で FSx for ONTAP へコピーしたとき、何が保たれるか](robocopy-rsync-datasync-into-fsx-for-ontap.md)
