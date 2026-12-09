---
title: エンドユーザーがデータに届く経路は 4 つあり、ブラウザだけがマネージドで埋まっていない
lifecycle: [assess, design, build]
domains: [data-utilization, multiprotocol-identity, security-governance]
evidence: documented
source: https://docs.aws.amazon.com/transfer/latest/userguide/fsx-s3-access-points.html
lang: ja
---

# エンドユーザーがデータに届く経路は何通りか？

4 つです。ファイル共有・ファイル転送・ブラウザ 2 種で、ブラウザだけマネージドで埋まっていません。

## このノートで学べること

- エンドユーザーがデータに届く 4 経路（NFS/SMB・SFTP 等・ブラウザ 2 種）と、それぞれマネージドで埋まる範囲が違うこと
- ブラウザ経路の認可が 3 層になり、3 層目（ファイルシステムユーザー）が見落とされやすいこと

## このノートが答えないこと

- ブラウザ × FSx for ONTAP にマネージドサービスが無いことの証明（確認できていないだけ、サービスは追加される）
- Transfer Family 経由の制約（rename / append / VPC 起点の拒否）の、自環境での再現。1 回の実測（SFTP のみ）は[制約ノート](../../../domains/data-utilization/notes/s3-access-point-constraints.md#transfer-family-経由の制約と-1-回の実測)にあります

## 前提レベル

intermediate

## 本文

<a id="エンドユーザーがデータに届く経路は-4-つある"></a>

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 02 — 設計](../README.md)

---

### 結論

**「誰がどうやってこのファイルを開くのか」を、ボリューム設計と同時に決めてください。**
FSx for ONTAP のデータにエンドユーザーが届く経路は 4 つあり、**マネージドサービスで埋まっている
範囲がそれぞれ違います。** ブラウザ経路だけは、FSx for ONTAP を対象にした場合に自分で組む必要が
あります。

| 経路 | エンドユーザーが使うもの | AWS 側の実体 | 組む量 |
|---|---|---|---|
| **ファイル共有プロトコル** | エクスプローラ / Finder / マウント | FSx for ONTAP の NFS / SMB。追加サービス不要 | なし |
| **ファイル転送プロトコル** | SFTP / FTPS / FTP クライアント | AWS Transfer Family + FSx for ONTAP S3 AP | 設定のみ |
| **ブラウザ（FSx for ONTAP 上のデータ）** | Web ブラウザ | **該当するマネージドサービスは確認できていません** | 自分で組む |
| **ブラウザ（S3 バケット上のデータ）** | Web ブラウザ | Transfer Family web apps（IAM Identity Center + S3 Access Grants） | 設定のみ |

> **区分**: `documented` — 各経路の対応範囲と制約を AWS 公式ドキュメントで確認しています。3 行目は
> 「無い」ことの出典を示せないため、**確認できていない**という書き方にしています。後述の
> [この記述の限界](#この記述の限界) を必ず読んでください。

---

### 設計時に決める必要がある理由

アクセス経路は、後から足せる場合と、ボリューム設計まで戻る場合に分かれます。

| 経路を後から足すとき | 戻る範囲 |
|---|---|
| NFS / SMB を追加する | SVM の設定。ボリュームはそのまま |
| Transfer Family を追加する | S3 AP の新規作成。**S3 AP には ONTAP 9.17.1 以降が必要** |
| ブラウザ経路を追加する | 認可の設計。ID ドメインが 1 つ増えます（後述） |

S3 AP を前提にする経路（Transfer Family とブラウザ経路の両方）は、**ONTAP のバージョン要件が
先に来ます。** 9.17.1 より前のファイルシステムでは、まずアップグレードの検討からになります。
詳細は [FSx for ONTAP S3 AP は「S3 として使える」わけではない](../../../domains/data-utilization/notes/s3-access-point-constraints.md) を参照してください。

---

### Transfer Family 経路の制約 — 先に詰まるクライアント側

SFTP / FTPS / FTP は「設定だけ」で済みますが、**ファイル操作の一部が使えません。** これは
サーバー側の設定ミスではなく、S3 AP 経由であることに由来します。

| 制約 | 影響 |
|---|---|
| **rename が非対応** | 一時ファイル名でアップロードして最後に rename するクライアントは失敗します |
| **append が非対応** | 追記でログを送る運用は成立しません |
| **VPC 起点の S3 AP は拒否される** | 要求は VPC ではなく Transfer Family の基盤から来ます。インターネット起点の S3 AP を使います |
| アップロードの大きさ | Transfer Family のガイドに数値はなく、FSx for ONTAP 側の上限（アップロードは 1 オブジェクト 50 GiB まで）を参照するよう書かれています。大きいファイルは自環境で試します |
| S3 AP の作成時はファイルシステムと同一リージョン・同一アカウント | 他アカウントのボリュームには作成できません。作成済み AP のクロスアカウント利用は、AP ポリシーと呼び出し元の identity-based ポリシーの両方で許可します |

**最も踏みやすいのは rename です。** WinSCP は既定で一時ファイル名を使うため、AWS のドキュメントは
`Disable transfer resume/transfer to temporary filename` を無効化する手順を明記しています。
つまり **「クライアントの既定設定では失敗する」** 経路であり、利用者への案内文にこの 1 行を
含めるかどうかで問い合わせ件数が変わります。

> S3 AP を直接 S3 API で叩く場合のサイズ上限は、単一 `PutObject` と `UploadPart` が 5 GiB、
> オブジェクト全体が 50 GiB です。Transfer Family 経由の上限は、ガイドが数値を書いていないため
> 未確認です。**どちらの経路の話かを常に明示してください。**
> 出典: [S3 AP の制約ノート](../../../domains/data-utilization/notes/s3-access-point-constraints.md)

なお、**S3 AP を後から付けても NFS / SMB の挙動は変わりません。** 既存のファイルプロトコル
アクセスはそのまま動き続けます。段階的に経路を増やせるのは、この性質があるためです。

---

### ブラウザ経路 — 3 層になる認可

ブラウザから見せる場合、認可の層が 1 つ増えます。ここを設計時に写像として決めていないと、
「特定のユーザーだけ見えない」を後から追いかけることになります。

| 層 | 何が主体か | 決めること |
|---|---|---|
| 1. ブラウザの認証 | IdP のユーザー / グループ（IAM Identity Center、Cognito、SAML / OIDC） | 誰がサインインできるか |
| 2. AWS の認可 | IAM ロールと S3 AP ポリシー | どの AP のどのプレフィックスに触れるか |
| 3. ファイルシステムの認可 | **S3 AP に紐づくファイルシステムユーザー** | ボリューム上で実際に何ができるか |

2 層目と 3 層目の評価順序、および症状からどちらで落ちたかを逆引きする手順は
[S3 Access Point 経由のリクエストはどう判定されるか](../../../reference/decision-trees/access-point-authorization.md)
にあります。

3 層目が見落とされがちです。AWS のドキュメントは、S3 AP が **dual-layer authorization model**
（AWS の IAM 権限とファイルシステムレベルの権限の組み合わせ）であり、**両方が許可しないと
リクエストは成功しない**と明記しています。さらに、アクセスポイントに紐づくファイルシステム
ユーザーが読み取り専用なら、**IAM 側が書き込みを許可していても書き込みは拒否されます。**

ここから 2 つの設計上の含意が出ます。

1. **IdP のグループを増やしても、3 層目は増えません。** 1 つの S3 AP は 1 つのファイルシステム
   ユーザー identity に紐づきます。ユーザーごとに実効権限を変えたいなら、AP を分ける設計か、
   アプリケーション層で絞る設計かを選ぶことになります。
2. **読み取り専用を保証したいなら、3 層目で担保するのが最も硬いです。** IAM だけで担保すると、
   ポリシー変更ひとつで書き込み可能になります。

> **セキュリティに関する補足**: AWS は Windows の `FileSystemIdentity` が参加済み Active Directory
> ドメインで解決できることと、名前サービスへ到達できない場合に Access Point が `MISCONFIGURED` に
> なりうることを記載しています。2 つの環境の測定では、ドメインコントローラーに届かなくなって約 3〜5 分後（2026-12-06 の環境）、または 65 秒後（2026-12-09 の別の環境）から、
> AD 参加 SVM の Access Point のデータ操作が `InvalidBucketState` で失敗し、`HeadBucket` は成功と
> `409 Conflict` を交互に返しました（[測定](../../../domains/multiprotocol-identity/notes/ad-unreachable-s3-access-point-errors.md)）。
> 疎通確認では `HeadBucket` だけに依存せず、データ操作も確認してください。

---

### ブラウザ経路を自分で組む場合の選択肢

FSx for ONTAP 上のデータをブラウザで見せる実装は、姉妹リポジトリに動くものがあります。

| 選択肢 | 向く状況 | 引き換えに負うもの |
|---|---|---|
| [Amplify Gen2 ポータル](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/amplify-portal) | サーバーレスで完結させたい。AI 処理や検索を同じ画面に載せたい | フロントエンドのコードを保守する |
| OSS のファイル共有製品 | 既製の UI と同期クライアントが要る | 実行基盤（EC2 / ECS）の運用が増える |
| 独自実装（CDK + 任意のフレームワーク） | 既存の社内ポータルに組み込みたい | 認証・認可を含めて全部自分で持つ |

**どの選択肢でも、ダウンロードとアップロードの実体には署名付き URL を使えます。** 対応表は
`Presign` を Supported としています（2026-09-14 に確認）。**ブラウザへバイト列を通さずに、短命の
URL を発行する形が取れます** — 認可の判定はアプリケーション側に残り、転送はクライアントと
S3 Access Point の間で完結します。**ただしこのリポジトリでは測っていません**（以前の対応表は
非対応と記載しており、[実測は表の変更より前です](../../../domains/data-utilization/notes/s3-access-point-constraints.md#presign-が対応に変わっていること)）。依存する前に自環境で確認してください。

**どれが優れているという話ではありません。** チームが既に持っているスキル、運用の好み、
コンプライアンス要件で決まります。3 者の比較と選び方は
[File Portal UI Options（姉妹リポジトリ）](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/file-portal-amplify-gen2.md)
にまとまっています。

既存の SaaS ファイル共有（Box / SharePoint / Google Drive など）を置き換える話でもありません。
併用も、NAS 側だけをブラウザに出す構成も成立します。**置き換えを前提に検討を始めると、
移行コストで止まります。**

---

### この記述の限界

- **「ブラウザ × FSx for ONTAP にマネージドサービスが無い」は、無いことの証明ではありません。**
  Transfer Family web apps は Amazon S3 バケットを対象としており、IAM Identity Center と
  S3 Access Grants に統合されています。FSx for ONTAP の S3 AP を対象にできるという記述は、
  本ノート作成時点の公式ドキュメントでは確認できませんでした。2026-12-04 に `us-east-1` で
  試したところ、S3 Access Grants は FSx for ONTAP の S3 Access Points（エイリアスと ARN）を
  場所として登録できませんでした（通常のバケットは登録できました。手順は
  [VPC 外のエージェントからデータへ届く経路](../../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)）。
  **サービスは追加されます。** 設計を始める前に現行のドキュメントを確認してください。
- Transfer Family 経由の制約（rename / append / VPC 起点の拒否）は公式ドキュメントの記述です。
  このリポジトリでは再現していません。別のリポジトリの 1 回の実測（SFTP のみ、各操作 1 回）は
  [制約ノート](../../../domains/data-utilization/notes/s3-access-point-constraints.md#transfer-family-経由の制約と-1-回の実測)に転記しています。**採用を決める前に、実際のクライアントで 1 度試して
  ください。** 特に rename は、クライアントの既定設定に依存します。
- 4 経路の分類は、読者が選択肢を漏らさないための整理です。分類自体に出典はありません。

---

### 出典

| 内容 | 出典 |
|---|---|
| Transfer Family と FSx for ONTAP の統合、dual-layer authorization、rename / append 非対応、VPC 起点の拒否、WinSCP の設定 | [Access your FSx for NetApp ONTAP file systems with Transfer Family](https://docs.aws.amazon.com/transfer/latest/userguide/fsx-s3-access-points.html) |
| S3 AP の認可モデルとファイルシステムユーザー identity | [Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html) |
| Transfer Family web apps の対象と構成 | [Transfer Family web apps](https://docs.aws.amazon.com/transfer/latest/userguide/web-app.html) |

---

### 関連

- [FSx for ONTAP S3 AP は「S3 として使える」わけではない](../../../domains/data-utilization/notes/s3-access-point-constraints.md) — S3 AP 側の前提条件
- [AD への依存は参加時ではなく生涯続く](../../../domains/multiprotocol-identity/notes/ad-dependency-lasts-the-lifetime.md) — 3 層目が壊れる条件
- [セキュリティスタイルが権限評価のモデルを決める](../../../domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) — ボリューム側の権限評価
- [デプロイタイプは一度しか決められない](deployment-type-is-decided-once.md) — 同じ設計フェーズの不可逆な判断
- [業種別リソースマップ](../../../reference/industry-resource-map.md) — 業種ごとの実装パターン

---

[🏠 リポジトリトップ](../../../../../README.md) | [Playbook 02 — 設計](../README.md)

## 自環境での確認手順

**経路を決める前に、要件が 4 経路のどこに当たるかを写像します。** 特にブラウザ経路は認可が 3 層になるため、設計段階で層ごとの主体を決めておきます。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | エンドユーザーが使う道具（マウント / SFTP クライアント / ブラウザ）を洗い出す | どの経路に当たるか |
| 2 | S3 AP を前提にする経路なら ONTAP バージョンが 9.17.1 以降か確認する | Transfer Family とブラウザ経路の前提 |
| 3 | ブラウザ経路なら、認可の 3 層（IdP・IAM/AP ポリシー・ファイルシステムユーザー）の主体を写像する | 3 層目の見落とし |
| 4 | Transfer Family を使うなら、実際のクライアントで rename を 1 度試す | 既定設定で失敗しないか |

**手順 3 が最も飛ばされます。** IdP のグループを増やしても 3 層目は増えません。1 つの S3 AP は 1 つのファイルシステムユーザーに紐づきます。

手順 2 の ONTAP バージョンは、次の読み取り専用コマンドで確認できます。

```bash
curl -sk -u fsxadmin "https://<management-endpoint>/api/cluster?fields=version"
```

### 期待結果

```text
version.generation.major が 9.17.1 以上なら S3 Access Points が作れ、Transfer Family とブラウザ経路の前提を満たす。
下回るならまずアップグレードの検討から。NFS / SMB 経路はバージョンに依存しない
```

このコマンドはクラスタのバージョンを読むだけで、経路にも認可にも変更を加えません。ブラウザ経路を自分で組む場合、認可の判定はアプリケーション側に残ります。

## Read next

[デプロイタイプは一度しか決められないか？](deployment-type-is-decided-once.md)
