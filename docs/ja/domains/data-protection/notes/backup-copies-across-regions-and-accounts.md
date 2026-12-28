---
title: バックアップコピーはリストアするまでファイルシステムを持たない — 別リージョン・別アカウントへ届く経路と、その境界
lifecycle: [design, operate]
domains: [data-protection, cost]
evidence: verified
verified_on: 2026-08-28
region: ap-northeast-1 → ap-northeast-3
ontap_version: 9.17.1P7D1
deployment_type: SINGLE_AZ_1
lang: ja
---

# Amazon FSx for NetApp ONTAP のバックアップコピーだけで復旧できるか？

バックアップコピーの保管に宛先ファイルシステムは不要です。復旧時は保管先のファイルシステムと SVM が必要です。

## このノートで学べること

- 別リージョン・別アカウントへのバックアップコピー経路と、バックアップと同じリージョンにあるファイルシステムへ新規ボリュームとしてリストアする制約
- バックアップコピーと SnapMirror の RPO、RTO、切り戻し経路、平常時コストの違い

## このノートが答えないこと

- 別アカウントと未検証リージョンにおける実測値
- 本番規模の RTO、増分転送、請求済み転送料

## 前提レベル

intermediate

## 本文

<a id="バックアップコピーはリストアするまでファイルシステムを持たない"></a>

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ保護](../README.md)

---

### 結論

**Amazon FSx for NetApp ONTAP のバックアップを、別リージョンと別アカウントへコピーできるようになりました。** 2026 年 8 月のアップデートで、それ以前は「ファイルシステムと同じリージョン・同じアカウントでバックアップを作成しリストアする」ことしかできませんでした。

設計上の意味はコピーができること自体ではなく、**コピー先にファイルシステムを持たなくてよくなったこと**です。従来、別リージョンにデータを置く手段は SnapMirror で、そのためにコピー先でファイルシステムを起動し続ける必要がありました。バックアップコピーは保存だけなら宛先のファイルシステムを要求せず、**必要になったときに作れば足ります**。

ただし**リストアの制約は変わっていません。** バックアップは、それが保存されているリージョンのファイルシステムにしかリストアできません。別リージョンに置いたバックアップからリストアするには、そのリージョンにファイルシステムと SVM が必要です。「コピーで DR が完結する」ではなく「**平常時に持つものが減った**」という差です。

> **区分**: `verified`（検証日 2026-08-28）。`ap-northeast-1` から `ap-northeast-3` へのコピーと、
> コピー先でのリストア・内容照合までを実測しました。**別アカウントへのコピーは実測していません**（`documented`）。
> 内訳は [何を実測し、何を実測していないか](#実測した範囲と実測していない範囲) にあります。

![東京から大阪へのバックアップコピー。FSx for ONTAP の CopyBackup と AWS Backup のコピールールが別経路であること、リストアはどちらも宛先の既存ファイルシステムと SVM を要すること、大阪側は復旧時までファイルシステムを持たないことを示す図](../../../../_assets/images/backup-copy-cross-region.svg)

（ダークテーマ: [`backup-copy-cross-region-dark.svg`](../../../../_assets/images/backup-copy-cross-region-dark.svg)）

図の内容はこの後の表と本文でも述べています。要点は 3 つで、**大阪側は復旧するときまでファイルシステムを持たない**こと、**FSx for ONTAP の `CopyBackup` と AWS Backup のコピールールは別の機構**であること、**リストア先はバックアップが保存されているリージョンに限られ、それは 2 経路で共通**であることです。

---

### 変わった点

| 経路 | 以前 | 現在 | 手段 |
|---|---|---|---|
| 同一リージョン・同一アカウント | 可 | 可 | FSx for ONTAP のコンソール / CLI / API |
| **別リージョン・同一アカウント** | **不可**（下の注を参照） | **可** | FSx for ONTAP のコンソール / CLI / API (`CopyBackup`) |
| **別リージョン**（AWS Backup 経由） | **不可** | **可**（オンデマンド / ポリシーベース） | **AWS Backup** |
| **別アカウント**（fan-in / fan-out） | **不可** | **可** | **AWS Backup + AWS Organizations** |

> **「以前」の行には別の読みがあります。** NetApp Community の
> [Cross-Region and Cross-Account Backup for Amazon FSx for NetApp ONTAP](https://community.netapp.com/community/discussion/468353/cross-region-and-cross-account-backup-for-amazon-fsx-for-netapp-ontap)
> は、同一アカウント内のクロスリージョン `CopyBackup` を**以前から可能**としています。この表が「不可」と
> しているのは、次の 3 点に基づきます。ONTAP ユーザーガイドの
> [2026-07-05 時点のアーカイブ](https://web.archive.org/web/20260705094204/https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html)
> には下位ページに **Copying backups が存在せず**（あるのは Copying tags to backups）、本文はリストア先を
> 同一リージョンに限っていること。ONTAP ガイドの `copy-backups.html` に Internet Archive の
> スナップショットが 1 件も無いこと。FSx for ONTAP 側の What's New が「以前は同一リージョン・同一アカウントで
> 作成しリストアできた」と書いていること。
>
> **確認できないのは、launch 前に `CopyBackup` API が ONTAP のバックアップを受理したかどうかです。**
> この API は FSx for ONTAP 専用ではなく、FSx for Windows File Server と FSx for Lustre では以前から
> クロスリージョンコピーに対応しています。**ドキュメントの沈黙と API の拒否は別**なので、ここは `unverified` として置きます。
> いずれの読みでも、**AWS Backup 経由のクロスリージョンコピーと、あらゆるクロスアカウントコピーが
> 2026 年 8 月 27 日から**という点は変わりません。

**別アカウントへのコピーは FSx for ONTAP の API だけでは行えません。** AWS Backup を経由し、アカウントの境界は AWS Organizations のポリシーで定義されます。fan-in は複数の本番アカウントから 1 つの隔離アカウントへ集約する形、fan-out は 1 つの本番アカウントから複数の隔離アカウントへ配る形です。

同一アカウントの別リージョンコピーは `USER_INITIATED` 種別で作られ、コピー元を指す `SourceBackupId` と `SourceBackupRegion` を保持します。

> **What's New は出ていますが、ONTAP ユーザーガイドの Document History には項目がありません。**
> Document History だけを追うと取りこぼします。[直近のアップデート](../../../reference/recent-updates.md)
> はこの経緯から出典の範囲を広げています。

---

### リストアの制約の不変

ここを混ぜると設計を誤ります。**変わったのは「バックアップをどこに置けるか」で、「どこへリストアできるか」は同じです。**

| 主張 | 現在の状態 |
|---|---|
| バックアップを別リージョンへ置ける | **できるようになった** |
| バックアップを別アカウントへ置ける | **できるようになった**（AWS Backup 経由） |
| バックアップが保存されているリージョン以外のファイルシステムへリストアできる | **できません**（従来どおり） |
| リストア先は新規ボリュームになる | **従来どおり。** 既存ボリュームへの上書きリストアという経路はありません |

3 行目と 4 行目は公式ドキュメントに現在も明記されています。したがって別リージョンで復旧するときの手順は「**コピー済みバックアップがある + そのリージョンにファイルシステムと SVM を作る + 新規ボリュームとしてリストアする**」になります。宛先ファイルシステムを平常時に持たない選択をした場合、**その作成時間が RTO に加算されます**（実測では 20 分、後述）。

---

### 実測 — 東京から大阪へ

#### 環境

| 項目 | 値 |
|---|---|
| コピー元 | `ap-northeast-1`、第 1 世代 `SINGLE_AZ_1`、1,024 GiB SSD、128 MBps |
| コピー先 | `ap-northeast-3`、同構成を検証用に新規作成 |
| ソースボリューム | FlexVol RW 1 GiB、階層化 `NONE`、ストレージ効率 無効 |
| データ | 5 ファイル 9.4 MiB（1 KiB / 1 MiB / 8 MiB / 37 B テキスト / UTF-8 名 4 KiB）、入れ子ディレクトリ、シンボリックリンク、`0640` のファイル 1 つ |
| KMS | 各リージョンの既定キー（`aws/fsx`）。カスタムキーは未使用 |
| クライアント | 各リージョンに `t3.micro`（Amazon Linux 2023）1 台、NFS でマウント |

`ap-northeast-3` で `SINGLE_AZ_1` が受理されたため、第 1 世代の最小構成（128 MBps）で検証できました。第 2 世代しか作れないリージョンでは最小スループットが 384 MBps になり、待機コストが約 1.9 倍になります。

#### 所要時間

| 工程 | 所要 |
|---|---|
| バックアップのリージョン間コピー（1 回目） | 7 分 15 秒 |
| バックアップのリージョン間コピー（2 回目） | 6 分 01 秒 |
| コピー先ファイルシステムの作成 | 約 20 分 |
| コピー済みバックアップからのリストア（`CREATED` まで） | 13 分 21 秒 |

**この数値は 9.4 MiB のデータに対するものです。** 所要時間は固定的なオーバーヘッドが支配していて、データ量に比例する部分はほとんど見えていません。**自環境の RTO の根拠には使えません。** 公式ドキュメントはバックアップからのリストアを「数分から数時間」としており、サイズ依存であることを明記しています。

#### 確認できたこと

| # | 確認したこと | 結果 |
|---|---|---|
| 1 | 同一アカウントでの別リージョンコピー | 成功。`SourceBackupId` / `SourceBackupRegion` を保持 |
| 2 | **ソースボリュームが既に削除済み**のバックアップのコピー | **成功。** ボリュームが存在しなくてもコピーできます |
| 3 | コピー後・リストア後の内容一致 | **sha256 が 5 ファイルすべて一致。** `0640` のパーミッション、シンボリックリンクの向き先、UTF-8 ファイル名も保持 |
| 4 | コピーが特定時点の像であること | バックアップ取得**後**に追加した 2 MiB のファイルは、リストアされたボリュームに存在しませんでした |
| 5 | コピー中のソースバックアップ削除 | 拒否。`BadRequest ... is being copied, can't be deleted` |
| 6 | リストア中のボリューム削除 | リストアがキャンセルされ、ボリュームは削除されました |

2 行目は運用上の含意があります。**ボリュームを消してしまった後でも、残っているバックアップを別リージョンへ退避できます。**

#### コンソールから操作したときに気づく 4 点

CLI と同じ操作をコンソールで通したときに、画面側にしか現れない挙動がありました（2026-08-28 実測）。

| # | 挙動 | 影響 |
|---|---|---|
| 1 | **コピー画面の「送信先リージョン」の既定は同一リージョン** | 別リージョンへ送るには明示的な変更が必要です。既定のまま確認するとリージョン内コピーになります |
| 2 | 宛先リージョンを変えると、**表示される KMS キー ID が宛先リージョンの既定キーに変わる** | 「増分の条件は同一 KMS キー」が**宛先リージョンのキー**を指すことが画面で確認できます |
| 3 | リストアダイアログで、ファイルシステムに加えて **SVM が必須**（未選択だと赤い「必須」表示） | 「リストア先にファイルシステムが必要」だけでは足りません。**SVM も必要**です |
| 4 | **リストアボリュームのサイズの既定が 1 TiB** | ソースが 1 GiB でも 1 TiB が入っています。**1,024 GiB の宛先ではこれで容量を使い切ります** |

4 番が事故になりやすい箇所です。コンソールはジャンクションパス・ボリューム名・ストレージ効率はバックアップ元の値を初期選択しますが、**サイズだけは元の値ではありません。**

もう 1 点、リストアダイアログには **SnapLock を有効にする選択肢があります。** WORM は不可逆で影響範囲が対象ボリュームより広いため、この画面から有効にしないでください（[不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)）。

#### リストア中の表示 — `RW` ではなく `DP`

**リストア中のボリュームは `OntapVolumeType` が `DP` として返り、完了時に `RW` へ変わります。**

`CREATED` になった直後の値を読んで `DP` と記録し、「リストアすると読み取り専用ボリュームになる」と解釈しかけました。クライアントから書き込みを試すと**成功**し、読み直すと `RW` でした。`OntapVolumeType: RW` を明示したもう 1 回のリストアでも、`CREATING` の間は `DP` と返っていました。

| 状態 | `OntapVolumeType` |
|---|---|
| リストア中（`CREATING`） | `DP` |
| リストア完了後（`CREATED`） | `RW` |

**この値を監視や自動化の判定に使う場合、リストア中に読むと `DP` を見ます。** DP ボリュームはバックアップ対象外なので、「リストア直後に自動でバックアップを取る」処理を素朴に組むと、判定が状態に依存して揺れます。判定するなら `Lifecycle` が `CREATED` になったことを先に確認してください。

**コンソールでも同じ値が表示されます。** リストア中のボリューム詳細は「ライフサイクルの状態: 作成」と「ONTAP ボリュームタイプ: `DP`」を並べて表示し、フォームで Read-Write (RW) を選んでいてもこうなります。さらに**詳細画面は自動更新されません。** リストアが完了しても、再読み込みするまで `DP` のまま表示されていました。目視確認だけで判断すると、完了を見落とします。

#### リストアされたボリュームの属性差

| 属性 | ソース | リストア後 | 備考 |
|---|---|---|---|
| `SizeInBytes` | 1 GiB | 1 GiB | リストア時に指定した値 |
| `VolumeStyle` | `FLEXVOL` | `FLEXVOL` | ボリュームスタイルはリストア時に変更できません（`documented`） |
| `StorageEfficiencyEnabled` | `false` | `true`（CLI で省略時）/ `false`（明示時） | **引き継がれないのではなく、`create-volume-from-backup` で省略したときの既定が `true`**。訂正あり（下記） |
| `SecurityStyle` | `UNIX` | API 応答では空 | NFS 経由のパーミッション動作は UNIX として正しく、フィールドのみ空。**CLI とコンソールの 2 経路で同じ結果。ただしソースボリュームは同一で、他のセキュリティスタイルでは未確認** |
| `TieringPolicy` | `NONE` | `NONE` | リストア時に指定した値 |

> **訂正**: 当初この表は「`StorageEfficiencyEnabled` は引き継がれませんでした」と記載していました。**誤りです。**
> コンソールからリストアすると、この項目は**バックアップ元の値（`無効`）が初期選択され**、そのまま `false` で
> リストアされました。最初の観測で `true` になったのは、CLI の `--ontap-configuration` でこのフィールドを
> 省略したためです。**リストアの挙動ではなく、API 呼び出しで省略したときの既定値**でした。
> リストアを CLI で組む場合は明示してください。

**ストレージ効率はリストア後に再確認してください。** 省略すると容量前提が変わります。

- cyber リポジトリの[復旧の測定結果](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/ja/recovery-measurement-results.md#先行記録との関係)は、この記録を、測定の土台にする先行記録として挙げています。値はそちらに写されていません。

---

### 実測 — AWS Backup 経由のクロスリージョンコピーとリストア

2026-08-29（JST）に、同じ東京→大阪の経路を **AWS Backup** で実測しました。バックアッププランに
コピールールを付けた形と、オンデマンドのバックアップ + コピージョブの両方を通しています。ソースは
専用に作った 1 GiB の FlexVol（9,458,747 バイト、5 ファイル、シンボリックリンク・入れ子・UTF-8 名・
`0640` を含む）、宛先は検証用に作成した第 1 世代 `SINGLE_AZ_1` です。

| 工程 | 所要 |
|---|---|
| オンデマンドのバックアップジョブ | **4 分 02 秒** |
| オンデマンドのコピージョブ（東京 → 大阪） | **8 分 35 秒** |
| プラン起動のバックアップジョブ | **30 分 06 秒**（うち約 24 分は開始ウィンドウの待ち） |
| コピールールによる自動コピージョブ | **6 分 31 秒** |
| AWS Backup コンソールからのリストア | **16 分 16 秒** |
| 宛先ファイルシステムの作成 | 約 22 分 |

確認できたこと。

1. **コピールールは指示なしで発火します。** プランが起動し、コピージョブが自動で走り、
   大阪のバックアップボールトにリカバリポイントが増えました。
2. **リストア先は宛先リージョンの既存ファイルシステムと SVM で、できるのは新規ボリュームです。**
   ドロップダウンには大阪のファイルシステムと SVM しか出てきません。`CopyBackup` 経由と同じ制約です。

![AWS Backup のリストア画面。「File system」と「Storage virtual machine」が未選択で、上部の「File system ID」にはコピー元のファイルシステム ID が表示されている](../../../../_assets/images/png/awsbackup-copies/b04-restore-form-empty.png)

上の画面の「File system ID」はコピー元を指しています。宛先は下の「File system」で別に選びます。
コンソール表示が英語なのは撮影時の設定によるもので、他の画面（FSx for ONTAP 側）は日本語表示です。
3. **内容は一致しました。** 5 ファイルの sha256 がすべて一致し、シンボリックリンクの参照先、`0640`、
   UTF-8 のファイル名、入れ子ディレクトリ、mtime が保たれていました。
4. **リカバリポイントはコピー元のリソース ARN を保持します。** 大阪のボールトに並ぶリソース ID は
   東京のファイルシステムとボリュームを指し、リストア画面の「File system ID」も**コピー元**を表示します。

運用の判断に効く挙動が 4 つあります。

| 挙動 | 影響 |
|---|---|
| **プラン起動のジョブは `CREATED` で待つ** | 60 分の開始ウィンドウのうち約 24 分待ちました。「スケジュール時刻にバックアップができている」前提のランブックは、その分ずれます |
| **リストア画面の「ストレージ効率を有効化」は既定でオン** | ソースが無効でも `StorageEfficiencyEnabled: true` で戻りました。FSx for ONTAP 側のリストア画面はソースの値を初期選択するので、2 つのコンソールで挙動が違います |
| **`SecurityStyle` が空で戻る** | ソース `UNIX` に対して `null`。[属性差](#リストアされたボリュームの属性差) で 1 回だけ観測していた事象が、AWS Backup 経由でも再現しました |
| **`BackupSizeInBytes` は 0、リストアの進捗は 16 分間 `0.00%`** | どちらも監視やアラートの根拠には使えません |

撤収でひとつ引っかかりました。**`EXPIRED` になったリカバリポイントが消えるまでボールトは削除できません。**
`delete-recovery-point` の後も約 6 分間 `EXPIRED` として一覧に残り、その間 `delete-backup-vault` は
「contains recovery points」で拒否しました。基になる FSx for ONTAP のバックアップはその時点でまだ `AVAILABLE` でした。
撤収を自動化するならポーリングが必要です。

> **別アカウントへのコピーは実測していません**（`documented`）。AWS Organizations が前提のため、
> この検証は同一アカウント内に限っています。

#### 別アカウントコピーに必要な CMK — 判断はファイルシステム作成前

**AWS Backup が完全に管理していないリソースタイプでは、AWS 管理キーでの別アカウントコピーがサポートされません。** AWS 管理キーのキーポリシーは変更できず、アカウント間で共有できないためです（[Encryption for backups in AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/encryption.html)、`documented`）。FSx for ONTAP はこの「完全には管理されていない」側にあたります。

**この検証はその条件を満たしていません。** 宛先ボールトを既定のまま作ったため、キーは `alias/aws/backup`（`KeyManager: AWS`、2026-08-29 に `describe-key` で確認）でした。**それでもクロスリージョンコピーは成功しました**（`verified`）。ドキュメントの一般記述より緩い挙動なので、別アカウントとクロスリージョンを同じ条件で語れません。

| 経路 | 使ったキー | 結果 |
|---|---|---|
| クロスリージョンコピー（同一アカウント） | ソース FS も宛先ボールトも既定（`aws/fsx` / `aws/backup`） | **成功**（`verified`、2026-08-29） |
| クロスアカウントコピー | AWS 管理キーでは不可 | **未実測。** ドキュメントとしてサポート外（`documented`） |

**設計上の帰結**: ファイルシステムの KMS キーは作成時に決まり、`update-file-system` にキーを変更する引数はありません（AWS CLI で確認、`verified`）。**別アカウントコピーを将来行う可能性があるなら、CMK はファイルシステムを作る前に決める判断になります。** 宛先側では既定のボールトが使えません（キーを共有できないため、`documented`）。

#### 個別に列挙されたリージョンの例外

[AWS Backup feature availability](https://docs.aws.amazon.com/aws-backup/latest/devguide/backup-feature-availability.html) に例外が並んでいます（`documented`、2026-08-29 参照）。

| 例外 | 対象 |
|---|---|
| クロスリージョンコピー**非対応** | 中東（バーレーン）、中東（UAE）。FSx for ONTAP / Lustre / Windows File Server / OpenZFS |
| クロスリージョン**および**クロスアカウントコピー**非対応** | アジアパシフィック（ニュージーランド）、中国（北京）、中国（寧夏）。FSx for ONTAP |

> **中国リージョンは読み分けが必要です。** AWS Backup のドキュメント履歴には同じ 2026 年 8 月 27 日付で
> 「中国リージョンでクロスアカウントバックアップコピーと管理に対応」という項目も並びますが、これは
> AWS Backup 全体の話で、**FSx for ONTAP は上表のとおり中国リージョンでは対象外**です。

---

### FlexGroup の扱い

公式ドキュメントの制約は「**FlexGroup ボリュームのバックアップの*コピー*には対応しない**」です。バックアップの作成ではなくコピーに掛かっています。

検証中に FlexGroup ボリューム（単一コンスティチュエント、1 アグリゲート、113 GiB プロビジョン）へ `CreateBackup` を実行したところ、**API は受理し、約 30 秒後に非同期で `FAILED`** になりました。メッセージは理由を示しません。

```text
Backup failed. Please delete the backup and try again.
```

対照として、同一セッション・同一資格情報で FlexVol RW ボリュームのバックアップは成功しています。したがって権限や資格情報の問題ではありません。

**ただしこれは 1 ボリュームでの 1 回の観測で、再現確認は未実施です。** 「FlexGroup のバックアップは作成できない」という一般化はしません。公式ドキュメントは FlexGroup バックアップの**リストア**について挙動を記述しており（HA ペア数が異なる場合にコンスティチュエントを追加する）、作成できない前提とは読めません。別途「**SnapLock の FlexGroup ボリューム**はバックアップできない」とだけ明記されています。

実務上の含意は 1 つです。**`AVAILABLE` な FlexGroup バックアップが得られなかったため、ドキュメントに書かれたコピー制約そのものは踏めませんでした。** FlexGroup を DR 設計に含める場合、自環境で作成側から確認してください。

---

### 残っている制約

| 制約 | 内容 |
|---|---|
| パーティション | 商用リージョン間、中国（北京・寧夏）間、GovCloud（US-East・US-West）間はそれぞれ可。**セット同士は跨げません** |
| 同一リージョンコピー | 任意のリージョンで可 |
| ソースの状態 | `AVAILABLE` であること |
| コピー中のソース削除 | 不可。**宛先が利用可能になってから削除できるまでに短い遅延があります** |
| 同時コピー数 | 1 ボリューム・1 宛先リージョン・1 KMS キーあたり 5 件 |
| アカウント単位の同時コピー数 | 1,000 件。超過分は拒否されます |
| FlexGroup | バックアップのコピーは非対応 |
| 別アカウントコピー | 中国（北京・寧夏）では非対応 |
| 初回コピー | 別リージョンへの初回は必ずフルコピー。以降は同一 KMS キーかつ既存コピーを保持している限り増分 |

最後の行は**コスト設計に効きます。** 宛先のコピーをすべて削除すると、次のコピーはフルに戻ります。「古い世代を掃除したらコピー時間と転送量が跳ねた」という形で現れます。

増分になること自体は今回**確認できていません。** 9.4 MiB と 11.4 MiB のコピーで所要時間は 7 分 15 秒と 6 分 01 秒で、この規模では固定オーバーヘッドに埋もれます。

---

### 本番に入れるときに決めること

**経路が成立することと、運用に載ることは別です。** 実測で経路は通りましたが、本番投入には以下を決める必要があります。

#### `CopyBackup` における定期実行の仕組みの不在

公式ドキュメントは FSx for ONTAP の `CopyBackup` を "**manually** copy volume backups" と記述しています。**コンソール / CLI / API から都度実行する形で、スケジューラを持ちません。**

| 経路 | 定期化の形 | 別アカウント |
|---|---|---|
| FSx for ONTAP の `CopyBackup` | **なし。** 自前の自動化（EventBridge Scheduler → Lambda など）が必要 | 不可 |
| AWS Backup のバックアッププラン | バックアップルールにコピー先を設定 | **可**（Organizations 前提） |

自前で組む場合、**`create-backup` の完了を待たずに `copy-backup` を呼ぶと失敗します**（ソースが `AVAILABLE` である必要があります）。

**`AUTOMATIC` タイプの自動バックアップをコピーできるかは未確認です。** What's New は「新規および既存のバックアップ」と書いていますが、種別への明示がありません。自動バックアップを退避の起点にする設計なら、1 世代で確認してから組んでください。

#### CloudFormation で宣言できるリストア

**`AWS::FSx::Volume` には `BackupId` プロパティがあります**（「新しいボリュームを作るのに使うバックアップの ID」）。ファイルシステム・SVM・バックアップからのリストアを 1 テンプレートで書けるため、**宛先リージョンに未デプロイのテンプレートを置いておく**形が取れます。平常時の課金はゼロで、復旧時は 1 回のデプロイになります。

**この形は本リポジトリではデプロイ検証していません**（CLI で同じ順序を通しただけです）。**デプロイ検証していない復旧テンプレートは復旧手順ではありません。** 一度デプロイして所要時間を計ってから手順書に載せてください。

#### リストアの性能に効く条件

| 条件 | 内容 | 区分 |
|---|---|---|
| SSD 容量 | リストアされるデータは**まず SSD 層に書かれます**。空きが尽きるとリストアは一時停止し、空きができると自動再開します | `documented` |
| 世代 | **第 2 世代はリストア中でも読み取り可能**（メタデータのロード後）。**第 1 世代は完了待ち** | `documented` |
| 背景処理の優先度 | バックアップとリストアは**クライアント I/O より優先度が低く**、未使用のスループットキャパシティを使います | `documented` |
| FlexVol の配置 | FlexVol の `AggregateConfiguration` は常に 1 aggregate で、その aggregate は 1 HA ペアに属します。大きなボリュームのリストア先は世代と容量で決まります | `documented` |

3 行目には運用上の含意があります。**業務のピークにバックアップを重ねると、どちらも遅くなります。**

#### 別の問題としてのアプリケーション整合性

**バックアップはボリュームのポイントインタイムのコピーで、アプリケーションの静止点を取る仕組みではありません。** データベースを載せている構成で「別リージョンへコピーしているので DR は済んでいる」と読むと、リストアできてもデータベースが起動しない可能性があります。DB 側のバックアップ、またはバックアップ前の静止処理と組み合わせてください。

#### 隔離が成立する条件

**コピーを別アカウントへ置いても、それだけでは削除耐性は得られません。** 隔離が成立するのは、**宛先アカウントの IAM や vault のポリシーが削除を防いでいる場合だけ**です。保持期間中の削除禁止そのものは WORM 系の機能（Object Lock、SnapLock、Vault Lock）の領域で、**いずれも不可逆なため有効化は別の承認を要します**（[不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)）。

一方で、**リストアが必ず新規ボリュームになることはインシデント対応では利点です。** 侵害されたボリュームを保全したまま、別ボリュームへリストアして業務を再開できます。

#### 意図しないリージョンへコピーさせないガード

データの所在に要件がある場合、**`aws:RequestedRegion` の条件キーで `fsx:CopyBackup` の宛先を限定**してください。運用ルールだけでの担保は成立しません。

---

### レプリケーションとコピーは別の操作

選び分けの前に語を揃えます。「別リージョンにデータを持つ」を指して**レプリケーション**と**コピー**が混ざって使われますが、宛先に何が残るかが違います。

| | SnapMirror の**レプリケーション** | AWS Backup / `CopyBackup` の**コピー** |
|---|---|---|
| 宛先に置かれるもの | **ボリューム**（宛先 SVM 上の `DP` ボリューム） | **バックアップ（リカバリポイント）。** ボリュームはありません |
| ソースの変更 | **追従します**（スケジュールごとに差分転送） | **追従しません**（取得時点の像） |
| 宛先を使うには | 関係を break して昇格 | **リストアが必要で、できるのは新規ボリューム** |
| 関係の継続 | **続きます** | **続きません**（1 回ごとに独立した成果物） |
| RPO を決めるもの | レプリケーションのスケジュール（5 分まで） | バックアップの間隔（目安 60 分） |
| スタンバイ系からアクティブ系へのデータの切り戻し | 逆向きに `snapmirror resync` | **経路がありません** |

**AWS 側の語も分かれています。** AWS Backup のコンソールとドキュメントはこの操作を一貫して「コピー」と呼び、画面にも Copy jobs / Copy rule / `Copy type` と出ます（`verified`、2026-08-29）。FSx for ONTAP 側の API 名も `CopyBackup` です。レプリケーションは、Amazon S3 のクロスリージョンレプリケーションのように**宛先が実体として追従する機構**に使われる語です。

したがって「AWS Backup でクロスリージョンレプリケーションする」は、宛先に追従するボリュームがあるように読めます。ありません。逆に SnapMirror を「バックアップ」と呼ぶのもずれます。宛先は追従するので、**ソースで消したファイルは次の転送のあと宛先の最新状態からも消えます**（宛先の Snapshot に残る範囲は別）。世代を残すのは Snapshot か SnapVault の役割です。

> **SnapVault はさらに別の機構です。** 世代を宛先に貯める関係で、SnapMirror と同じ転送基盤を使いますが目的が違います。**バックアップコピーは ONTAP の SnapVault 関係を作るものではありません。**

---

### SnapMirror との選び分け

**どちらかが優れているという関係ではありません。** 公式ドキュメントに RPO / RTO の目安が示されており、守る対象が違います。

| 観点 | バックアップコピー | SnapMirror |
|---|---|---|
| 向いている状況 | オフラインコピーの保管が要件（コンプライアンス、隔離） | 別リージョンでの可用性確保が要件（DR） |
| RPO の目安 | **60 分**（`documented`） | **5 分**まで短縮可（`documented`） |
| RTO の目安 | **数分〜数時間**（サイズ依存、`documented`） | **一桁分**（`documented`） |
| 平常時に必要なもの | 宛先のファイルシステムは不要 | **宛先のファイルシステムを起動し続ける** |
| 宛先の書き込み | リストアするまで書き込み対象がありません | 宛先は読み取り専用。関係を break すると書き込み可能 |
| 復旧の形 | **新規ボリュームとしてリストア。** 元のボリュームには戻りません | 関係を break して宛先を昇格 |
| スタンバイ系からアクティブ系への切り戻し経路 | **バックアップコピーには戻す経路がありません。** 復旧側で運用を継続するか、改めて逆向きにコピーします | 関係を削除して DR 側から `snapmirror resync` で逆向きに再同期（`documented`） |
| トレードオフ | 復旧に宛先ファイルシステムの作成時間が乗る（実測 20 分）。RPO はバックアップ間隔ぶん粗い | 宛先の容量とスループットを常時支払う。クラスタ間ピアリングが必要で **NAT 非対応** |
| 前提条件 | ソースは `AVAILABLE` な RW ボリュームのバックアップ | クラスタ間ピアリングと経路設計 |

**スタンバイ系からアクティブ系へデータを切り戻せるかどうかが、最も大きな差です。** SnapMirror は関係を逆向きに張り直して切り戻せます。バックアップコピーはリストアしかなく、できるのは新しいボリュームです。切り戻しを手順として持ちたい場合、バックアップコピーはその代替になりません。

> **`snapmirror resync` の注意点**: ユーザー作成の Snapshot は resync では複製されません。
> XDP 関係では `preserve` パラメータが使えます（`documented`）。

両方を使う構成も成立します。**SnapMirror で可用性を、バックアップコピーで隔離された保管を担う**という分担です。この場合、SnapMirror の宛先は `DP` ボリュームでバックアップ対象外なので、**バックアップは複製元で取り、そのバックアップをコピーします**（[Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md#バックアップできないボリュームの存在)）。

#### 「宛先を常時起動するほうが高い」の規模による逆転

**上表の「宛先の容量とスループットを常時支払う」を、常に不利なトレードオフとして読まないでください。** データ量が一定を超えると、常時起動のほうが月額が下がります。単価の構造がそうなっています（`documented`）。

| 要素 | 効き方 |
|---|---|
| **容量プール Standard の単価は、バックアップストレージの単価より低い** | 常時起動側の GB あたりが安くなる。ただし **Single-AZ に限った差で、Multi-AZ ではほぼ同額になります** |
| **バックアップは世代数ぶん積み上がる** | 保持世代 × 変更率のぶん、課金対象が論理データ量を超える |
| **確保課金に最小値がある**（SSD 容量・スループットキャパシティ） | 常時起動側に固定費としての最小金額ができる。**`All` 階層化にしても最小金額の考慮は必要で、メタデータが SSD に残るため最小 SSD 容量は確保したままです** |

固定費としての最小金額を、GB あたりの差で割った量が逆転点です。**それを下回る規模ではバックアップコピーが安く、上回る規模では常時起動が安くなります。** どちらの側でも RPO / RTO と切り戻し経路は上表のままなので、**規模が大きい環境では「RPO 分単位を選ぶと高くなる」という前提が成り立ちません。**

**逆転点は確保したスループットで動きます。** 最小金額のうちスループットが占める分が大きいため、**待機系に本番相当のスループットを積むと逆転点は上がり、最小に寄せると下がります。** 「常時起動は高い / 安い」を単独で言えないのはこの依存があるためで、比較するときは**データ量とスループットの組み合わせ**で並べてください。

最小金額を決める最小値は次のとおりです（`documented`、[Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)）。

| 制約 | 値 |
|---|---|
| 最小 SSD 容量 | 1,024 GiB / HA ペア |
| 最小スループットキャパシティ（第 1 世代） | 128 MBps |
| 最小スループットキャパシティ（第 2 世代・1 HA ペア） | **384 MBps** |

**第 2 世代は最小スループットが 3 倍で、単価も第 1 世代より高いため、同じ「最小構成」でも最小金額が大きく変わります。**

**バックアップと DR の待機系という用途では、第 1 世代を選ぶ理由があります。** スループットの刻みが違うためです（`documented`、[Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html)）。

| | 第 1 世代 | 第 2 世代（1 HA ペア） |
|---|---|---|
| 選べるスループット | 128 / 256 / 512 / 1,024 / 2,048 / 4,096 MBps（4,096 は 4 リージョンのみ） | 384 / 768 / 1,536 / 3,072 / 6,144 MBps |

**待機系のスループットは本番の負荷ではなく、レプリケーションの転送量とフェイルオーバ直後の読み取りで決まります。** 第 1 世代は 128 MBps から始めて刻めますが、第 2 世代はその用途に 384 MBps を下限として支払います。

> **デプロイタイプは作成後に変更できません**（`documented`）。第 1 世代（`SINGLE_AZ_1`）から第 2 世代（`SINGLE_AZ_2`）へ移るには、バックアップからのリストアか、SnapMirror / AWS DataSync での移行が必要です。**待機系を作る前に世代を決めてください。**

**ただし規模が大きいと、この判断は逆になります。** リストアの所要時間が効くためです（下記）。

#### リストア所要時間の容量比例と、スループットキャパシティという上限

AWS はリストアのレートを **大きいファイル中心で 250 MBps、小さいファイル中心で 100 MBps** と公開しています（`documented`、[Backup and restore performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html)）。前提が 2 つあり、どちらも所要時間を長い側に振ります。

| 前提 | 効き方 |
|---|---|
| **複数の同時リストアを合わせた値** | 単発 1 本がこのレートで走るとは書かれていません |
| **バックアップとリストアは背景処理で、未使用のスループットキャパシティしか使わない** | **スループットキャパシティがそのまま上限になります。** 128 MBps のファイルシステムで 250 MBps は出ません |

したがって `min(公開レート, スループットキャパシティ)` が上限で、**クライアント I/O がある時間帯はさらに遅くなります。** 数 TB を超えると時間単位、数十 TB では日単位になります。**小さいファイル中心のデータセットは 100 MBps が先に効くため、スループットを上げても縮みません。**

> **10 TB 以上の実測値は公開情報の中に見つけられませんでした**（`unverified`）。AWS ブログ、re:Post、ナレッジセンター、公式ドキュメントを対象に探し、**容量と所要時間の両方を明記した実測の公開例はありませんでした**（2026-08-29 時点）。所要時間が RTO に効く環境では、**本番相当の容量とファイル構成で自分で測るしかありません。**

**この所要時間が「待機系は第 1 世代で足りる」を覆す場合があります。** 第 2 世代は**リストア中でも読み取りできます**（メタデータのロード後）。メタデータはバックアップデータの **1〜7%**（小さいファイルほど多い）と記載されているため、**大容量でも先にマウントして読み始められます。** 第 1 世代はリストア完了まで読めません（`documented`）。

| データ量と RTO | 選択 |
|---|---|
| 数 TB 以下、または RTO が日単位 | 第 1 世代（最小金額が安い） |
| **10 TB 以上で RTO が時間単位** | **第 2 世代。** リストア中読み取りが最小金額の差を正当化します |
| 分単位の RPO / RTO | どちらでもなく SnapMirror（宛先ボリュームが既に存在します） |

#### 「平常時ゼロ」が引き換えにしているもの

**宛先ファイルシステムを平常時に持たない構成では、スループットキャパシティと SSD 容量の課金が発生しません。** 月額では明確な利点です。**引き換えになるのは、同じ作業がフェイルオーバの瞬間に集まることです。**

| # | 作業 | 状態 |
|---|---|---|
| 1 | 宛先リージョンにファイルシステムを作成 | **20 分**（実測、`SINGLE_AZ_1`、128 MBps） |
| 2 | SVM を作成 | 数分 |
| 3 | バックアップからボリュームをリストア | **13 分 21 秒**（`CopyBackup` 経由）/ **16 分 16 秒**（AWS Backup 経由、いずれも 9 MB） |
| 4 | エクスポートポリシー・SMB 共有の再作成 | **リストアされるのはボリュームだけです。** 共有設定は引き継がれません |
| 5 | SMB を使う場合、SVM の AD 参加 | **新しい SVM なので改めて参加させます** |
| 6 | クライアントの向き先の切り替え | **新しいファイルシステムは DNS 名も IP も別です。** CNAME の張り替えかクライアント側の再マウントが必要です |

**1 と 3 は待てば終わりますが、4〜6 は人が判断して操作する作業で、しかも障害の最中に発生します。** SnapMirror 構成では 1〜3 が不要で、5 も宛先 SVM が参加済みです。**残るのは 6 と、関係の break・昇格だけ**です。

**4〜6 は事前に自動化できます**（リストアを CloudFormation で宣言する、共有作成をスクリプト化する、DNS を CNAME にしておく）。**ただし「自動化できる」と「障害時に動くと確認済み」は別の主張です。** 平常時に一度通してください。

> **単価はこのドキュメントに載せません。** 料金は改定されるため、
> [FSx for ONTAP 料金ページ](https://aws.amazon.com/fsx/netapp-ontap/pricing/) と
> [AWS Backup 料金ページ](https://aws.amazon.com/backup/pricing/) で現在値を確認してください。
> 課金対象の分類と、階層化が常に安くならない理由は
> [課金は「確保した量」と「使った量」に分かれる](../../cost/notes/provisioned-versus-consumed.md) にあります。

**AWS Backup を経由してもバックアップストレージの単価は変わりません。** FSx for ONTAP は AWS Backup が完全に管理するリソースタイプではないため、**ストレージ課金は AWS Backup ではなく FSx for ONTAP 側に出ます**（`documented`、[Metering, costs, and billing for AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/metering-and-billing.html)）。論理エアギャップボールトを使う場合だけ、ストレージと転送のすべてが AWS Backup 側に出ます。

#### 経路によるリージョン間転送料の扱いの差

**AWS Backup 経由のコピーには転送料の項目があります。** AWS Backup の料金ページは、Amazon FSx を含む Resource Group 3 について、**通常のボールトと論理エアギャップボールトで転送単価は同じ**としています（`documented`）。

**ネイティブの `CopyBackup` にクロスリージョン転送料が発生するかは確認できていません**（`open`）。FSx for ONTAP の料金ページにあるデータ転送の説明は、FSx for ONTAP S3 Access Points 経由のアクセスに限定されています。料金ページに `CopyBackup` の項目がないことは無料の根拠にならず、汎用の AWS Data Transfer SKU が存在することも `CopyBackup` への適用を確定しません。

EBS スナップショットのクロスリージョンコピーでは AWS Data Transfer の課金が発生し、AWS Storage Blog は Cost Explorer で `USW2-USE1-AWS-Out-Byte` を「EC2 - Other」として追う手順を示しています（`documented`、[Effectively track AWS data transfer costs for cross-region Amazon EBS Snapshot Copy](https://aws.amazon.com/blogs/storage/effectively-track-aws-data-transfer-costs-for-cross-region-amazon-ebs-snapshot-copy/)）。これは EBS の直接資料であり、FSx for ONTAP の `CopyBackup` に同じ課金を適用する根拠にはしません。

`CopyBackup` の転送料は請求内訳との照合まで未確定です。クロスリージョン構成の見積もりでは断定せず、実際の請求で `UsageType` とサービス区分を確認してください。

> **転送料の請求先について、AWS の 2 つの記述が食い違っています。** FSx for ONTAP は完全に管理されるリソースタイプではないので、この差がそのまま効きます。
>
> | 出典 | 記述 |
> |---|---|
> | [AWS Backup Developer Guide](https://docs.aws.amazon.com/aws-backup/latest/devguide/metering-and-billing.html) | 完全に管理されないリソースタイプでは **宛先アカウント** に転送料が出る |
> | [AWS Backup 料金ページ](https://aws.amazon.com/backup/pricing/) | 転送料は **データを送り出すアカウント**（コピー元）に課金される |
>
> **どちらが正しいかは確認できていません**（`open`）。クロスアカウント構成でコストの帰属を設計に織り込む場合は、**実際の請求で確かめてください。**

**待機系を `All` 階層化で安く保つ場合の引き換えを書いておきます。** `All` は読まれたブロックを SSD に引き戻さないため、**フェイルオーバ直後の読み取りは容量プールから始まり、SSD 前提の本番と同じ性能にはなりません**（`documented`）。待機中の月額と、切り替え直後の性能のどちらを取るかという判断です。

---

### 国内 DR という観点

**大阪リージョンへのコピーは、国内にデータを留めたまま別リージョンへ退避する構成になります。**

| 論点 | 内容 |
|---|---|
| データの所在 | 東京・大阪の双方が国内。データ所在地の要件を国内で満たせます |
| 平常時のコスト | バックアップストレージのみ。大阪の消費量課金は $0.050/GB-月（2026-07-01 時点の料率） |
| 復旧時に必要なもの | 大阪にファイルシステムと SVM。**作成時間が RTO に乗ります**（実測 20 分） |
| 世代の可用性 | 大阪では `SINGLE_AZ_1` が作成できました（2026-08-28 実測）。第 2 世代の提供状況はリージョンで異なるため、**復旧手順を書く前に確認してください** |
| トレードオフ | SnapMirror より RPO / RTO が粗くなります。分単位の RPO が要件なら宛先ファイルシステムを常時持つ判断になります |

> **データ所在地の要件をどう満たすかは設計上の論点で、法令・規制の適合判断ではありません。**
> 規制要件の解釈は所管部門と規制当局の領域です。

---

### 選び方

**上から順に確認してください。** 答えが決まった時点で必要な構成が決まります。

| # | 確認項目 | 判断への影響 |
|---|---|---|
| 1 | 別リージョンに置く目的は保管か可用性か | 保管ならバックアップコピー、可用性なら SnapMirror が起点になります |
| 2 | 許容できる RPO は分単位か時間単位か | 分単位なら SnapMirror。バックアップコピーの目安は 60 分です |
| 3 | 復旧時にファイルシステム作成時間を許容できるか | 許容できないなら宛先を常時持つ構成になります |
| 4 | 本番へ切り戻す手順が必要か | 必要なら SnapMirror。**バックアップコピーに切り戻し経路はありません** |
| 5 | 別アカウントへの隔離が必要か | 必要なら **AWS Backup と AWS Organizations** が前提です |
| 6 | 対象に FlexGroup が含まれるか | コピー非対応。**作成側の挙動も自環境で確認してください** |
| 7 | 宛先の世代を掃除する運用があるか | すべて削除すると次のコピーがフルに戻ります |
| 8 | リストアを実際に試したか | **試していなければ RTO は推測値です** |

---

### 判断フロー

```mermaid
graph TD
    A[別リージョンに備える] --> P{復旧時に優先するのは<br/>保管コストか待機時間か}
    P -->|平常時の宛先 FS を不要にする| B[バックアップコピー]
    P -->|宛先 FS を常時起動して待機する| S[SnapMirror]

    B --> B1[平常時は宛先 FS 不要]
    B1 --> B2["復旧時に FS と SVM を作る<br/>作成時間が RTO に乗る"]
    B2 --> B3["新規ボリュームとしてリストア<br/>元のボリュームには戻らない"]

    S --> S1[宛先 FS を常時起動]
    S1 --> S2["break して宛先を昇格"]
    S2 --> S3["resync で本番へ切り戻せる"]

    A --> ACC{別アカウントへ隔離}
    ACC -->|必要| AB["AWS Backup + AWS Organizations<br/>FSx for ONTAP の API 単体では不可"]

    B3 --> T[リストアを実際に試す]
    S3 --> T
    T --> RTO[ここで初めて RTO を名乗れる]
```

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| 別リージョンへコピーできるようになったので、そこから直接リストアできる | **リストア先はバックアップが保存されているリージョンのファイルシステムに限られます。** そのリージョンに作る必要があります |
| コピーがあれば宛先にファイルシステムは一切不要 | 保管には不要、**リストアには必要**です。作成時間が RTO に乗ります |
| バックアップコピーがあれば SnapMirror は不要 | RPO / RTO と切り戻しが違います。**バックアップコピーに切り戻し経路はありません** |
| FSx for ONTAP の API だけで別アカウントへコピーできる | 別アカウントは **AWS Backup + AWS Organizations** 経由です |
| ソースボリュームを消したらバックアップもコピーできない | **削除済みボリュームのバックアップもコピーできました**（実測） |
| コピーはリアルタイムに追従する | 特定時点の像です。取得後に追加したファイルは含まれません（実測） |
| リストアすると読み取り専用ボリュームになる | **リストア中に `DP` と返るだけ**で、完了後は `RW` です（実測） |
| リストアすればソースと同じ属性で戻る | `SecurityStyle` は API 応答で空になります。`StorageEfficiencyEnabled` は **CLI で省略すると `true`** になります（実測） |
| コンソールの既定値をそのまま確認すれば安全 | **ボリュームサイズの既定が 1 TiB** です（ソースが 1 GiB でも）。確認前に必ず見てください（実測） |
| リストアボリュームの状態はコンソールで追える | **詳細画面は自動更新されません。** 完了しても再読み込みするまで `DP` / 作成中のまま表示されました（実測） |
| コピーは常に増分 | 別リージョンへの初回はフルです。宛先のコピーをすべて削除すると次もフルに戻ります |
| 小さいデータで測った所要時間が RTO の根拠になる | 固定オーバーヘッドが支配します。**サイズ依存の部分は見えていません** |
| コピーは定期実行できる | **`CopyBackup` は手動のみ**です。定期化は AWS Backup か自前の自動化になります |
| 別アカウントへ置けば削除されない | **コピーは削除できます。** 隔離は宛先側の権限設計で成立します |
| ボリュームバックアップがあればデータベースも復旧できる | ボリュームのポイントインタイムです。**アプリケーションの静止点は別途必要**です |
| 復旧手順は CLI を並べれば足りる | リストアは `AWS::FSx::Volume` の `BackupId` で宣言できます。**デプロイ検証していないテンプレートは手順ではありません** |

---

### 実測した範囲と実測していない範囲

| 項目 | 区分 |
|---|---|
| 同一アカウントの別リージョンコピー、削除済みボリュームのバックアップのコピー、内容一致、特定時点性、コピー中のソース削除拒否、リストア中のボリューム削除 | **実測**（2026-08-28、`ap-northeast-1` → `ap-northeast-3`） |
| リストア中の `OntapVolumeType` が `DP` になること（CLI・コンソールの両方で確認） | **実測**（同上） |
| コンソール側の 4 点（同一リージョン既定 / KMS キーの切り替わり / SVM 必須 / サイズ既定 1 TiB）と、詳細画面が自動更新されないこと | **実測**（2026-08-28、コンソール） |
| `StorageEfficiencyEnabled` が CLI で省略時に `true` になること（引き継がれないのではない） | **実測**（CLI とコンソールの 2 経路で確認。当初の記述を訂正） |
| `SecurityStyle` が API 応答で空になること | **2 経路で同じ結果。ただしソースボリュームは同一で、他のセキュリティスタイルでは未確認** |
| FlexGroup のバックアップ作成が非同期で失敗すること | **一度のみの観測。再現確認は未実施。一般化しません** |
| 別アカウントへのコピー、fan-in / fan-out | **未実測。** 公式ドキュメントの記載のみ |
| コピーが増分になること | **未実測。** この規模では所要時間から判定できません |
| 中国・GovCloud のパーティション制約、同時コピー数の上限 | **未実測。** 公式ドキュメントの記載のみ |
| リージョン間データ転送料の請求内訳 | **未確認。** 請求書との照合を行っていません |
| SnapMirror の逆向き再同期による切り戻し | **未実測。** 公式ドキュメントとブログの記載のみ |

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| 別リージョン・別アカウントへのコピーが可能になったこと、それ以前は同一リージョン・同一アカウントに限られていたこと | [AWS What's New: FSx for NetApp ONTAP now supports copying backups across AWS Regions and accounts](https://aws.amazon.com/about-aws/whats-new/2026/08/fsx-ontap-cross-region-backup-copy/) |
| AWS Backup 経由の別リージョン・別アカウントコピー、ポリシーベースとオンデマンドの両方 | [AWS What's New: AWS Backup adds cross-Region and cross-account backup support for FSx for NetApp ONTAP](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-backup-amazon-fsx-netapp-cross-account-region/) |
| コピーの経路、パーティション制約、同時コピー数、FlexGroup のコピー非対応、初回フル / 以降増分、`fsx:CopyBackup` の IAM 記述 | [AWS: Copying backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/copy-backups.html) |
| CLI / コンソールでのコピー手順、バックアップコピーと SnapMirror の選び分け、RPO 60 分 / 5 分と RTO の目安 | [AWS: Copying backups within the same AWS account](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/copying-backups-same-account.html) |
| リストア先がバックアップと同一リージョンに限られること、リストアは新規ボリュームになること、SnapLock FlexGroup がバックアップ対象外であること、リストア・バックアップのスループット目安 | [AWS: Protecting your data with volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html) |
| リストアがボリューム作成 API であること | [AWS: CreateVolumeFromBackup](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateVolumeFromBackup.html) / [Restoring a backup to a new volume](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/to-restore-backups.html) |
| FlexVol の `AggregateConfiguration` が常に 1 aggregate で、各 aggregate が 1 HA ペアに属すること | [AWS: AggregateConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_AggregateConfiguration.html) |
| リストアが SSD 層優先であること、SSD 不足で一時停止すること、第 2 世代はリストア中に読めること、バックアップ / リストアが背景処理であること | [AWS: Protecting your data with volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html) |
| `AWS::FSx::Volume` の `BackupId` でバックアップから新規ボリュームを作れること | [AWS CloudFormation: AWS::FSx::Volume](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-volume.html) |
| AWS Backup のバックアッププランでコピー先リージョンを指定できること | [AWS Backup: Creating backup copies across AWS Regions](https://docs.aws.amazon.com/aws-backup/latest/devguide/cross-region-backup.html) |
| SnapMirror の切り戻し手順（関係の削除と `snapmirror resync`） | [AWS Storage Blog: Implementing HA and DR for SQL Server Always-On FCI](https://aws.amazon.com/blogs/storage/implementing-ha-and-dr-for-sql-server-always-on-failover-cluster-instance-using-amazon-fsx-for-netapp-ontap/) |
| `snapmirror resync` でユーザー作成 Snapshot が複製されないこと | [AWS re:Post: Why does the snapshot policy stop working after snapmirror resync?](https://repost.aws/knowledge-center/fsx-ontap-snapmirror-resync) |
| 大阪リージョンの SSD・スループット・バックアップストレージ料率、容量プール Standard が Single-AZ ではバックアップストレージより低く Multi-AZ ではほぼ同額になること、東京と大阪が同額であること | AWS Price List API（`AmazonFSx`、`ap-northeast-1` / `ap-northeast-3`、effective 2026-07-01、2026-08-29 取得） |
| AWS Backup が完全に管理しないリソースタイプではストレージ課金が各サービス側に出ること、論理エアギャップボールトでは AWS Backup 側に出ること、転送料の請求先を「宛先アカウント」としていること | [AWS Backup: Metering, costs, and billing](https://docs.aws.amazon.com/aws-backup/latest/devguide/metering-and-billing.html) |
| 転送単価が通常のボールトと論理エアギャップボールトで同じこと、転送料の請求先を「データを送り出すアカウント」としていること（上記と食い違う点） | [AWS Backup 料金](https://aws.amazon.com/backup/pricing/) |
| EBS スナップショットのクロスリージョンコピーに AWS Data Transfer の課金が発生すること、その使用タイプが `*-AWS-Out-Byte` で「EC2 - Other」に出ること。FSx for ONTAP の `CopyBackup` への適用は確定しないこと | [AWS Storage Blog: Effectively track AWS data transfer costs for cross-region Amazon EBS Snapshot Copy](https://aws.amazon.com/blogs/storage/effectively-track-aws-data-transfer-costs-for-cross-region-amazon-ebs-snapshot-copy/) |
| リストアのレート（大きいファイル 250 MBps / 小さいファイル 100 MBps）、バックアップのレート、背景処理として未使用スループットのみを使うこと、第 2 世代はリストア中に読めること、メタデータがバックアップデータの 1〜7% であること | [AWS: Protecting your data with volume backups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html) |
| S3 リクエストとデータ転送の課金説明が FSx for ONTAP S3 Access Points 経由のアクセスに限定されていること | [AWS: FSx for ONTAP 料金](https://aws.amazon.com/fsx/netapp-ontap/pricing/) |
| 第 1 世代・第 2 世代で選べるスループット値、デプロイタイプが作成後に変更できないこと | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| フルマネージドバックアップと、容量プールに向けた SnapVault の GB 単価の比較 | [AWS Prescriptive Guidance: Choose the right SMB file storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/storage-fsx-smb.html) |
| `All` 階層化が読まれたブロックを SSD に引き戻さないこと、メタデータが常に SSD に残ること | [AWS Storage Blog: How to size an FSx for ONTAP file system](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) |

---

### 関連ドキュメント

- [Domain — データ保護](../README.md) — このモジュールのハブ
- [Snapshot があることと復旧できることは別](snapshots-are-not-a-recovery-plan.md) — 各仕組みの守備範囲
- [SnapLock は有効化とロックが別](snaplock-and-layered-ransomware-readiness.md) — 不可逆な選択
- [データ保護方式の比較](../../../reference/comparison/data-protection-methods.md) — 方式の選定と、[レプリケーションとコピーの違い](../../../reference/comparison/data-protection-methods.md#レプリケーションとコピーは別の操作)を 4 方式の表の中で見る場合
- [直近のアップデートと設計への影響](../../../reference/recent-updates.md) — このアップデートの位置づけ
- [課金は「確保した量」と「使った量」に分かれる](../../cost/notes/provisioned-versus-consumed.md) — バックアップの課金特性
- [バックアップコピーの月額は約 4.8 TB で常時起動の宛先より高くなる](cross-region-backup-copy-cost-model-and-recovery-details.md) — このノートが載せない単価の算術と、復旧の全コマンド
- [知見の分類ポリシー](../../../evidence-policy.md)

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 小さい RW ボリュームでバックアップを取り、別リージョンへコピーする | 経路と権限（`fsx:CopyBackup` とソースリージョンへのアクセス） |
| 2 | コピー先にファイルシステムと SVM を作り、リストアする | **復旧に必要な工程の全体像と、その所要時間** |
| 3 | リストア前後で sha256 とパーミッションを比較する | データと権限が保たれているか |
| 4 | リストア中に `OntapVolumeType` を読む | 自動化が過渡状態をどう見るか |
| 5 | 同じ宛先へ 2 回目のコピーを行い、所要時間と転送量を比較する | 増分になっているか。**本番相当のデータ量で行ってください** |
| 6 | 宛先のコピーをすべて削除してから再度コピーする | フルコピーに戻ることと、その時間 |
| 7 | 検証リソースを削除し、削除できたことを API で確認する | 撤収手順。**残ると宛先の課金が続きます** |

手順 2 が要点です。**コピーの成功はバックアップが届いたことしか示しません。** 復旧できることは別の確認項目です。

バックアップコピーのメタデータは、次の読み取り専用コマンドで確認できます。

```bash
aws fsx describe-backups \
  --backup-ids <backup-id> \
  --query 'Backups[0].{Lifecycle:Lifecycle,SourceBackupId:SourceBackupId,SourceBackupRegion:SourceBackupRegion}' \
  --output json
```

### 期待結果

```json
{
  "Lifecycle": "<lifecycle>",
  "SourceBackupId": "<source-backup-id-or-null>",
  "SourceBackupRegion": "<source-region-or-null>"
}
```

`SourceBackupId` と `SourceBackupRegion` は、コピーではないバックアップでは `null` になりえます。
この確認で分かるのはバックアップのライフサイクルとコピー元メタデータだけです。
**内容、リストア可否、RTO、増分性、別アカウント、整合性、請求を証明するものではありません。**

## Read next

[SnapLock は有効化とロックが別](snaplock-and-layered-ransomware-readiness.md)
