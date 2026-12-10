---
title: S3 Access Point の権限設計 — 評価順序と、絞り込みを担う 2 つの層
lifecycle: [design, build, operate]
domains: [security-governance, data-utilization]
evidence: verified
verified_on: 2026-08-18
ontap_version: 9.18.1P3D1
region: ap-northeast-1
lang: ja
---

# S3 Access Point の認可は 2 層のどちらで絞るか？

アクセスポイントポリシーは絞り込みになりません。明示的な拒否とファイルシステム権限の 2 層で絞ります。

<!-- lang-switcher:start -->
🌐 [日本語](access-point-authorization-layers.md) | [English](../../../../en/domains/security-governance/notes/access-point-authorization-layers.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->

## このノートで学べること

- アクセスポイントポリシーの `Allow` を狭くしても絞り込みにならず、明示的な拒否が絞り込みを担うこと
- AWS 側の認可（Layer 1）とファイルシステム側の権限（Layer 2）が独立して評価されること
- バケットから Access Point への取り込み（`CopyObject`）で NTFS ボリュームに作ったファイルの所有者、ACL、ONTAP の監査の記録が、`PutObject` と同じ形になること（ワークグループの SVM と AD 参加の SVM の両方）
- Access Point のユーザーに LDAP の UNIX ユーザーを使えること（`nsswitch` に `ldap` が要ること、LDAP を止めてもデータ操作が続いたこと）、UNIX ボリュームでも NFSv4 の監査 ACE があれば ONTAP の監査に記録されること
- OIDC でサインインした呼び出し元の ID が、CloudTrail には残り、ファイル側（ONTAP の監査とファイルの所有者）には残らないこと
- S3 Access Grants の対象に、FSx for ONTAP の Access Point を指定できなかったこと

## このノートが答えないこと

- クロスアカウントや NTFS ボリュームでのポリシー評価の再現性
- `Deny` に `s3:*` を書いたときのロックアウトの実測

## 前提レベル

advanced

## 本文

<a id="s3-access-point-の権限設計--評価順序と絞り込みを担う-2-つの層"></a>

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — セキュリティ・ガバナンス](../README.md)

---

### 結論

**Amazon FSx for NetApp ONTAP の S3 Access Point に「バケットポリシー」はありません。** 裏に S3 バケットが無いため、`put-bucket-policy` の対象が存在しません。設定するのは **アクセスポイントポリシー**（IAM リソースポリシー）です。

このアクセスポイントは **2 つの層を順に通ります。** 層ごとに評価するものが違い、**絞り込みを担う位置も層ごとに違います。**

| 層 | 何を評価するか | この層で絞り込みを担うもの |
|---|---|---|
| **Layer 1 — AWS 側の IAM 認可** | 呼び出し元のプリンシパルと、`s3:` のアクション | **明示的な拒否**（`Deny`） |
| **Layer 2 — ファイルシステム側の権限** | AP に固定した ID（UNIX ユーザーまたは Windows ユーザー）が、そのボリュームのファイルに対して持つ権限 | **mode bits / ACL** |

**両方を通らなければデータには届きません。** そして **層をまたいだ引き算は起きません。** Layer 1 で許可された操作が Layer 2 で拒否されることも、その逆もあります。

Layer 1 の中では、設計を誤らせやすい点が 1 つあります。**同一アカウント内では、アクセスポイントポリシーに書いた `Allow` を狭くしても、それが絞り込みにはなりません。**

**これは FSx for ONTAP 固有の挙動ではありません。** AWS のポリシー評価では、同一アカウントのリクエストは identity-based ポリシーと resource-based ポリシーを **結合**して判定します。どちらかが許可すれば通ります。アクセスポイントポリシーは resource-based ポリシーなので、**呼び出し元の権限だけでも通る**ということです。

| 評価される順序 | このノートに効く点 |
|---|---|
| 0. **ネットワーク origin のチェック** | VPC origin の AP では、束縛先 VPC の VPC エンドポイント経由でなければ**ポリシー評価の前に**拒否されます |
| 1. 既定は**暗黙的な拒否** | 何も書かなければ通りません |
| 2. **明示的な拒否が 1 つでもあれば拒否で確定** | **Layer 1 で絞る手段はこれです** |
| 3. Organizations の RCP / SCP | アカウントの外側から止められます |
| 4. identity-based と resource-based（**同一アカウントは結合 / クロスアカウントは両方**） | **`Allow` を狭く書くことは、絞ることではありません** |
| 4'. **VPC エンドポイントポリシー** | VPC エンドポイントを経由する場合、**そのポリシーも許可していなければ通りません**。既定では全許可なので、絞った場合だけ効きます |

> **VPC エンドポイントポリシーは見落としやすい層です。** 既定が「全 S3 アクション / 全リソースを許可」
> なので、絞っていない環境では存在に気づきません。**エンドポイントポリシーを絞ったあとに AP を
> 追加すると、AP の ARN が許可対象に入っておらず `AccessDenied` になります。** この層は AWS の
> ドキュメント記載で、本ノートでは実測していません。

評価順序の全体像と、症状から落ちた段を逆引きする表は
[S3 Access Point 経由のリクエストはどう判定されるか](../../../reference/decision-trees/access-point-authorization.md)
にあります。**このノートは、その各ステップを実環境で確認した結果とポリシーの書き方を扱います。**

Layer 1 で絞りたいなら**明示的な拒否を書く**ことになります。**その書き方に落とし穴があります。** `NotPrincipal` で例外を作る形は、**除外したはずの主体まで拒否しました。** 推奨は `Condition` の `StringNotEquals` に `aws:PrincipalArn` を使う形です。

> **Evidence**: `verified`（検証日 2026-08-17 および 2026-08-18、`ap-northeast-1`、ONTAP `9.18.1P3D1`）。
> Layer 1 は UNIX セキュリティスタイルのボリューム、Internet origin と VPC origin の 3 つの AP、
> IAM ユーザー / `AssumeRole` したロール / EC2 インスタンスロール / **別組織のアカウントの
> プリンシパル**の 4 主体で実測。Layer 2 と監査は、検証用 SVM に UNIX / NTFS の 2 ボリュームと
> ローカル UNIX ユーザー / ローカル Windows ユーザーを用意して実測しました。
> **1 点だけ実測できていません。** `aws:SecureTransport` の拒否分岐は構造的に到達不能でした
> （[理由](#deny-分岐に到達しない-awssecuretransport)）。ポリシー本文の JSON は検証で実際に適用した
> ものを、アカウント ID とネットワーク ID だけプレースホルダに置き換えて掲載しています。

---

### 設定する対象

| 論点 | 内容 |
|---|---|
| 設定するもの | アクセスポイントポリシー（IAM リソースポリシー）。**バケットポリシーではありません** |
| 作成時の設定経路 | Amazon FSx コンソール、または `CreateAndAttachS3AccessPoint` の `S3AccessPoint.Policy` |
| 既存 AP の変更経路 | **S3 側**（`aws s3control put-access-point-policy` / `delete-access-point-policy`）。Amazon FSx 側に変更 API はありません |
| 必要な権限 | `s3:PutAccessPointPolicy` |
| Block Public Access | **常に有効で、変更できません** |
| ポリシーの上限 | 20 KB（後述の[実測](#正規化後で判定されるポリシーサイズの上限)を併せて読んでください） |

**変更経路が Amazon FSx と S3 に分かれている点が運用に効きます。** AP 自体は Amazon FSx の API で作り、ポリシーだけは S3 の API で回します。IaC を書くときも、テンプレートで作った AP のポリシーを後から S3 側で書き換えると、テンプレートと実環境が乖離します。

---

### Layer 1 — 結合で評価されることの帰結

**「AP ポリシーに書いた範囲しか通らない」という前提で設計すると、実際には広く通ります。** 次の 5 行はすべて、評価ステップ 4 の「同一アカウントは結合」から予測できる結果です。**予測どおりになることを確認した記録として読んでください。**

| ポリシー | 呼び出し元 | 操作 | 結果 | どのステップで説明されるか |
|---|---|---|---|---|
| なし | IAM ユーザー | `GetObject` | 成功 | 4（identity-based だけで許可が成立） |
| なし | IAM ユーザー | `ListObjectsV2` | 成功 | 同上 |
| ロールのみ `Allow`（`GetObject`, `ListBucket`） | IAM ユーザー（**未記載**） | `GetObject` | **成功** | 4（AP ポリシーに無くても identity-based にある） |
| 同上 | ロール | `GetObject` | 成功 | 4 |
| 同上 | ロール | `PutObject`（**`Action` 未記載**） | **成功** | 4（`Action` も結合で決まる） |

呼び出し元の identity-based ポリシーが許可していれば通ります。**AP ポリシーは「追加で許可する場所」であって、「ここまでに絞る場所」ではありません。**

**絞る位置はステップ 2 です。** 明示的な拒否は最初に評価され、当たった時点で以降を見ません。だから「`Allow` を狭くする」ではなく「明示的な拒否を書く」が絞る操作になります。

> **セキュリティに関する補足**: 「AP を作って読み取りだけ `Allow` したから、この AP 経由では書けない」は
> 成立しません。管理者権限を持つ主体は、そのまま書けます。**書けなくしたいなら明示的な拒否を書くか、
> Layer 2 側で書き込みを持たない ID を AP に固定してください。** 後者の仕組みは
> [S3 Access Point は全リクエストを 1 つの ID で認可する](../../data-utilization/notes/reaching-data-without-copies.md)
> にあります。

---

### Layer 1 で絞る — 明示的な拒否の 2 つの書き方（`NotPrincipal` は避ける）

**`Deny` + `NotPrincipal` は、例外に指定した主体まで拒否しました。** 何を列挙すれば例外が成立するかを測った結果が次の表です。

| `NotPrincipal` に列挙したもの | IAM ユーザー | `AssumeRole` したロール |
|---|---|---|
| IAM ユーザーの ARN のみ | **拒否** | 拒否 |
| IAM ユーザーの ARN + **アカウント ARN** | 成功 | 拒否 |
| ロール ARN + アカウント ARN | 拒否 | **拒否** |
| assumed-role セッション ARN + アカウント ARN | 拒否 | **拒否** |
| ロール ARN + セッション ARN（アカウント ARN なし） | 拒否 | **拒否** |
| ロール ARN + セッション ARN + **アカウント ARN** | 拒否 | 成功 |

読み取れることが 2 つあります。

1. **アカウント ARN（`arn:aws:iam::<account>:root`）の併記が必要です。** 主体の ARN だけを書いても例外になりません。最初の行が、それを示すコントロールです。
2. **ロールの場合はロール ARN と assumed-role セッション ARN の両方が必要です。** そしてセッション名は `AssumeRole` の呼び出し時に決まり、**`NotPrincipal` はワイルドカードを受け付けません。** つまり「このロールの、任意のセッション」を表現できません。

だから **ロールを対象にする設計では `NotPrincipal` は使えません。** 推奨は次の形です。

| 形 | セッション名への依存 | 判定 |
|---|---|---|
| `Deny` + `NotPrincipal` | セッション名を固定しないと成立しません | 使わない |
| `Deny` + `Condition` `StringNotEquals` `aws:PrincipalArn` | **依存しません** | **こちらを使う** |

`aws:PrincipalArn` は assumed-role セッションに対して **ロールの ARN** に解決されます。3 つの異なるセッション名（`s3ap-verify` / `other-session` / `ci-run-12345`）で確認し、いずれも同じ判定になりました。

> **セキュリティに関する補足**: `Deny` の `Action` に `s3:*` を書き、`Resource` を AP の ARN にすると、
> `s3:PutAccessPointPolicy` と `s3:DeleteAccessPointPolicy` も同じ ARN を対象とするため、**ポリシーの
> 管理操作まで拒否してロックアウトする恐れがあります。** 本ノートの例はいずれもデータ操作
> （`GetObject` / `PutObject` / `DeleteObject` / `ListBucket`）に限定しています。**この
> ロックアウトは実測していません。** 復旧に AP の作り直しが必要になる可能性があるため、意図的に
> 試していません。

---

### 設定例 — 6 パターン

**アカウント ID は `123456789012`、VPC / エンドポイント ID と組織 ID はプレースホルダです。** リージョンは検証環境と同じ `ap-northeast-1` のままにしています。

#### ① 特定のロールだけへの読み取り許可

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowPipelineRoleReadOnly",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ]
    },
    {
      "Sid": "DenyAnyPrincipalOutsideTheAllowList",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {
        "StringNotEquals": {
          "aws:PrincipalArn": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"
        }
      }
    }
  ]
}
```

**`Deny` の側が本体です。** 上半分だけにすると、前節の表のとおり他の主体がそのまま通ります。

実測: 指定ロールは成功、指定していない IAM ユーザー（管理者権限）は `AccessDenied`。

#### ② 書き込みの許可

①の `Allow` の `Action` に `s3:PutObject` を足し、`Deny` 側はそのままにします。**`Deny` の `Action` から `s3:PutObject` を外さないでください。** 外すと、許可した主体以外も書けます。

| 用途 | `Allow` の `Action` |
|---|---|
| 読み取り専用のパイプライン | `s3:GetObject`, `s3:ListBucket` |
| 出力先として使う | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` |
| 世代を消す運用がある | 上記 + `s3:DeleteObject` |

**書き込みを止める硬い方法は、AP に紐づくファイルシステム ID を読み取り専用にすることです。** ポリシー 1 行の変更で書けるようになる状態を避けたい場合はそちらを使います。

#### ③ 特定の VPC エンドポイント経由への限定

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowInstanceRoleRead",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AppInstanceRole"},
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ]
    },
    {
      "Sid": "DenyUnlessThroughTheExpectedVpcEndpoint",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {
        "StringNotEquals": {"aws:SourceVpce": "vpce-0123456789abcdef0"}
      }
    }
  ]
}
```

**実測した AP は `NetworkOrigin` が `Internet`（`VpcConfiguration` は null）です。** 到達経路は VPC 内の EC2 から **S3 ゲートウェイエンドポイント**経由でした。同一クライアントで条件値だけを変えて両側を取っています。

| 条件の値 | VPC 内の EC2 から（ゲートウェイエンドポイント経由） | VPC 外から |
|---|---|---|
| 実在するゲートウェイエンドポイントの ID | `ListBucket` / `GetObject` ともに成功 | 拒否 |
| 存在しないエンドポイントの ID | **拒否** | — |

**下の行がコントロールです。** これが無いと、上の行の成功が「値が一致したから」なのか「Internet origin では条件が評価されないから」なのかを区別できません。**同じ EC2 から、条件値だけを存在しない ID に変えると拒否されました。** つまり `aws:SourceVpce` は**実際にゲートウェイエンドポイントの ID で埋まっています。**

呼び出し元サブネットのルートテーブルには **IGW のデフォルトルートと S3 プレフィックスリストのルートの両方**があり、S3 宛てにはプレフィックスリスト側がより具体的な一致になります。

> **`Internet` origin は「ゲートウェイエンドポイントからは到達しない」わけではありません。** 上記は
> Internet origin の AP に対する実測です（2026-08-17 に測定し、2026-08-18 にコントロールを足して再現）。
> **到達可否を決めるのは origin の種別ではなく、呼び出し元サブネットのルーティングです。**
> AWS も、Internet origin で `aws:SourceVpc` を使うには VPC エンドポイントが必要（キーが埋まらないため）と
> 明記しています（[出典](#参照した一次情報)）。
>
> **ゲートウェイエンドポイントは、VPC の外から入ってくるトラフィックを経路制御しません。** VPN /
> Direct Connect / Transit Gateway / ピア接続で入る呼び出し元を**私設経路に限定する場合**は、
> インターフェイスエンドポイントが必要です。オンプレミスからのアクセスだけが `AccessDenied` になる場合、
> 原因はここである可能性が高いです。これは AWS のドキュメント記載です。

**`NetworkOrigin` による制限とは別の仕組みです。** `NetworkOrigin` は作成後に変更できませんが、この条件はポリシーなので後から変えられます。**VPC origin は、`aws:SourceVpc` が束縛先 VPC と一致しないリクエストを拒否する明示的な拒否と同等に振る舞います**（AWS のドキュメント記載）。同じ結果をポリシーで書くこともできますが、その場合は書き手が拒否文を維持する責任を持ちます。

#### ④ 組織内への限定

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowReadFromInsideTheOrganization",
      "Effect": "Allow",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-exampleorgid"}}
    },
    {
      "Sid": "DenyAnyPrincipalOutsideTheOrganization",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {"StringNotEquals": {"aws:PrincipalOrgID": "o-exampleorgid"}}
    }
  ]
}
```

**`Principal: "*"` と条件キーの組み合わせです。** 主体を列挙しないので、アカウントが増えても書き換えが要りません。

実測: 別組織のアカウントのプリンシパルは拒否されました。**同じ明示的クロスアカウント許可を与えて `Deny` 文だけを外した AP では、同じプリンシパルが成功します。** つまり拒否はこの条件文によるものです。詳細は [クロスアカウントのデータアクセスは成立する](#クロスアカウントデータアクセスの成立) を参照してください。

#### ⑤ 平文通信の拒否

```json
{
  "Sid": "DenyUnencryptedTransport",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": [
    "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
    "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
  ],
  "Condition": {"Bool": {"aws:SecureTransport": "false"}}
}
```

**この 1 文だけは、効いていることを実測できませんでした。** 理由は次節にあります。多層防御として書く分には無害ですが、**「これがあるから平文は止まっている」という説明の根拠にはできません。**

#### ⑥ プレフィックスへの限定

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowRoleReadWriteWithinOnePrefix",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/incoming/*"
    },
    {
      "Sid": "AllowRoleListOnlyThatPrefix",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
      "Condition": {"StringLike": {"s3:prefix": "incoming/*"}}
    },
    {
      "Sid": "DenyAnyObjectOutsideThatPrefix",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "NotResource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/incoming/*"
    },
    {
      "Sid": "DenyListWithoutThatPrefix",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
      "Condition": {"StringNotLike": {"s3:prefix": "incoming/*"}}
    }
  ]
}
```

**オブジェクトの制限は `NotResource`、一覧の制限は `s3:prefix` で、別々に書く必要があります。** `s3:prefix` は `ListBucket` にしか効きません。

実測（`incoming/` を検証用のプレフィックスに読み替えています）:

| 呼び出し元 | 操作 | 対象 | 結果 |
|---|---|---|---|
| ロール | `GetObject` | プレフィックス内 | 成功 |
| ロール | `GetObject` | プレフィックス外 | 拒否 |
| ロール | `PutObject` | プレフィックス内 | 成功 |
| ロール | `PutObject` | プレフィックス外 | 拒否 |
| ロール | `ListBucket` | プレフィックス指定あり | 成功 |
| ロール | `ListBucket` | プレフィックス指定なし | 拒否 |
| **IAM ユーザー（管理者権限）** | `GetObject` | プレフィックス外 | **拒否** |

最後の行が要点です。**明示的な拒否を `Principal: "*"` で書くと、管理者権限を持つ主体にも効きます。** ①〜④は「誰を通すか」の制御ですが、⑥は「何に触れるか」を絞ります。

---

### 条件キーの実測結果

| 条件キー | 何を絞れるか | 実測 |
|---|---|---|
| `aws:PrincipalArn` | 呼び出し元の ARN。セッション名に依存しません | **Allow / Deny 両側を確認** |
| `aws:SourceVpce` | 経由した VPC エンドポイント | **Allow / Deny 両側を確認** |
| `aws:PrincipalOrgID` | 組織のメンバーシップ | **Allow / Deny 両側を確認**（別組織のアカウントのプリンシパルで実測） |
| `s3:prefix` | `ListBucket` の対象範囲 | **Allow / Deny 両側を確認** |
| `aws:SecureTransport` | 通信の暗号化 | **Deny 分岐に到達しませんでした**（後述） |

#### 「リクエストに載っているとき」に限られる条件キーの比較

**条件キーが載らない経路では、`StringEquals` 側の許可は成立せず、`StringNotEquals` 側の拒否は成立します。** どちらに書くかで結果が反転するため、可用性を先に確認してください。**次の表は AWS のドキュメント記載で、本ノートの実測ではありません**（`aws:SourceVpce` が VPC エンドポイント経由で載ることだけは実測済み）。

| 条件キー | リクエストに載る条件 |
|---|---|
| `aws:SourceVpc` | **VPC エンドポイント経由のときだけ** |
| `aws:SourceVpce` | **VPC エンドポイント経由のときだけ**（経由したエンドポイントの ID） |
| `aws:VpcSourceIp` | **VPC エンドポイント経由のときだけ**。**キー名は大文字小文字を区別します** |
| `aws:SourceIp` | **VPC エンドポイントを経由しないときだけ**。経由する場合は載りません |

> **`aws:SourceIp` と `aws:VpcSourceIp` は相互排他です。** VPC エンドポイント経由のリクエストを
> 送信元 IP で絞ろうとして `aws:SourceIp` を書くと、**キーが載らないため意図した比較が行われません。**
> エンドポイント経由なら `aws:VpcSourceIp`、インターネット経由なら `aws:SourceIp` です。これは
> アクセスポイントポリシー、VPC エンドポイントポリシー、identity-based ポリシーのすべてに効きます。

#### Deny 分岐に到達しない `aws:SecureTransport`

| 試した経路 | 結果 |
|---|---|
| HTTPS（コントロール） | 成功 |
| 署名なしの HTTP リクエスト | **HTTP 307 で HTTPS へリダイレクト** |
| 署名付きの HTTP リクエスト（SDK で TLS を無効化） | **`TemporaryRedirect`（307）** |
| CLI の `--endpoint-url` を `http://` に変更 | `NoSuchBucket`。AP の ARN によるアドレッシングが壊れるため、この経路では何も検証できません |

**認可の評価に到達する前にリダイレクトされます。** AWS のドキュメントも、アクセスポイントは HTTPS のみを受け付け、HTTP リクエストには HTTPS へ上げるためのリダイレクトを返すと明記しています。つまり **`aws:SecureTransport` が `false` になる経路が、この AP には存在しません。**

#### `aws:PrincipalOrgID` 組織の内外

| 条件に書いた組織 ID | 呼び出し元 | 結果 |
|---|---|---|
| 自組織の ID | 自組織のメンバー | 成功 |
| 別の組織 ID | 自組織のメンバー（= 条件上は「外部」） | 拒否 |
| **条件なし**（明示的なクロスアカウント許可のみ） | **別組織のアカウントのプリンシパル** | **成功** |
| 自組織の ID | **別組織のアカウントのプリンシパル** | **拒否** |

**下 2 行が対になっています。** 同一ボリューム上の 2 つの AP に、**同じ明示的クロスアカウント許可**（`Principal` に相手アカウントの ARN）を与え、片方にだけ `aws:PrincipalOrgID` の `Deny` を足しました。同一クライアント・同一時刻で、条件文の有無だけが違います。

3 行目をコントロールとして置いたことに意味があります。**これが無いと、4 行目の拒否が組織条件によるものか、そもそもクロスアカウントのアクセスが成立しないためかを区別できません。**

---

### クロスアカウントデータアクセスの成立

**これも評価ステップ 4 から予測できます。** クロスアカウントは結合ではなく**両方**が必要な分岐です。今回はリソース側（AP ポリシー）が許可し、相手側の identity-based ポリシーも管理者権限で許可していたため、両方が揃って通りました。

**「同一アカウント所有が必須」は AP を作る側の制約で、AP を使う側の制約ではありません。**

| 論点 | 実際 |
|---|---|
| 別アカウントのボリュームに AP を作る | できません（ファイルシステムと AP は同一アカウント所有） |
| **別アカウント（別組織）のプリンシパルが AP 経由でデータを読む** | **できます。** AP ポリシーで許可すれば通ります（上表 3 行目で実測） |

**ここを混同すると、設計の選択肢を 1 つ落とします。** データを別アカウントに配るために「コピーを作る」「アカウントをまたげないから別の仕組みを使う」という判断に流れがちですが、**AP ポリシーで相手アカウントを許可すればコピーは不要です。** 前提条件の側は [FSx for ONTAP S3 AP は「S3 として使える」わけではない](../../data-utilization/notes/s3-access-point-constraints.md) にあります。

**そして裏返すと、意図しない共有も AP ポリシー 1 つで起きます。** 相手アカウントを `Principal` に書けば、こちらの組織の外へデータが出ます。組織の外に出したくないなら、`aws:PrincipalOrgID` の `Deny` を置くのが実測で確認できた止め方です。

---

### S3 Access Grants との併用不可（試した 2 つの形）

**S3 Access Grants の grant に FSx for ONTAP の Access Point を指定すると、試した 2 つの形のどちらも拒否されました。** 2026-12-09、ap-northeast-1 で測りました。Access Grants のインスタンスを作り、場所 `s3://` を登録しました（場所に使う IAM ロールの信頼ポリシーに `aws:SourceArn` などの条件がなく、1 回 `InvalidIamRole` になり、条件を足して成功しました）。

| 試したこと | 結果 |
|---|---|
| 対照: 汎用バケットの `t5/*` への `READ` の grant | 成功。`GetDataAccess` が `s3://<バケット>/t5/*` を返した |
| Access Point のエイリアスをバケットとして指定した grant | `InvalidAccessGrant: The requested S3 Bucket does not exist` |
| Access Point の ARN の形で指定した grant | `InvalidAccessGrant: The specified Access Grant is invalid` |
| `GetDataAccess` の対象にエイリアスを渡す | `AccessDenied`（grant がないため） |

FSx for ONTAP ユーザーガイドの [Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)、[Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html)、[Using access points with AWS services](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html)に、S3 Access Grants の記述はありません。S3 のユーザーガイドの [S3 Access Grants の concepts](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-concepts.html)が、登録できる場所に挙げるのは、既定の `s3://`、バケット、バケットの中のプレフィックスだけです（確認日 2026-12-09）。どちらのドキュメントも、FSx for ONTAP の Access Point が使えるとも使えないとも書いていません。場所の登録の段階で拒否された 2026-12-04 の測定は、[VPC 外のエージェントからデータへ届く経路](../../data-utilization/notes/agent-access-routes-after-reinvent-2026.md)にあります。この節の測定は、grant の段階の 2 つの形だけで、他の形は試していません。後始末として、grant、場所、インスタンス、ロールを削除し、`get-access-grants-instance` が `AccessGrantsInstanceNotExistsError` になることを確認しました。

---

### AP 側のパラメータ — Policy 以外は作成時に確定

Amazon FSx がこのアタッチメントに対して公開している操作は **3 つだけ**です。`CreateAndAttachS3AccessPoint`、`DescribeS3AccessPointAttachments`、`DetachAndDeleteS3AccessPoint`。**更新の操作がありません。**

| パラメータ | 必須 | 制約 | 作成後に変更 |
|---|---|---|---|
| `Name` | はい | 3〜50 文字、小文字英数と `-`、先頭末尾は英数 | **できません**（作り直し） |
| `Type` | はい | `ONTAP` / `OPENZFS` | **できません** |
| `OntapConfiguration.VolumeId` | はい | `fsvol-` 形式 | **できません**（別ボリュームに向けられません） |
| `FileSystemIdentity.Type` | はい | `UNIX` / `WINDOWS` | **できません** |
| `UnixUser.Name` / `WindowsUser.Name` | どちらか | 1〜256 文字 | **できません** |
| `S3AccessPoint.VpcConfiguration.VpcId` | いいえ | `vpc-` 形式。**省略すると Internet origin** | **できません** |
| `S3AccessPoint.Policy` | いいえ | フィールド上は 1〜200,000 文字 | **できます**（S3 側の API で） |
| `ClientRequestToken` | いいえ | 1〜63 文字 | — |

**作り直しの範囲は AP 1 つ分です。** ボリュームとデータには影響しません。`DetachAndDeleteS3AccessPoint` で外して、同じ名前で作り直せます。ただし **エイリアスは変わります**（`<name>-<ランダム>-ext-s3alias` 形式）。エイリアスを設定に埋め込んでいる利用側があると、そこも直すことになります。

**`FileSystemIdentity` が変更できないことは、権限設計に効きます。** 「あとで読み取り専用の ID に差し替える」ができないため、**用途ごとに AP を分ける**のが実際の運用になります。この ID が Layer 2 の権限を決める仕組みは [S3 Access Point は全リクエストを 1 つの ID で認可する](../../data-utilization/notes/reaching-data-without-copies.md) にあります。

#### CloudFormation

```yaml
Resources:
  FsxnAnalyticsAccessPoint:
    Type: AWS::FSx::S3AccessPointAttachment
    Properties:
      Name: my-fsxn-ap
      Type: ONTAP
      OntapConfiguration:
        VolumeId: fsvol-0123456789abcdef0
        FileSystemIdentity:
          Type: UNIX
          UnixUser:
            Name: analytics-reader
      S3AccessPoint:
        VpcConfiguration:
          VpcId: vpc-0123456789abcdef0
        Policy:
          Version: "2012-10-17"
          Statement:
            - Sid: AllowPipelineRoleReadOnly
              Effect: Allow
              Principal:
                AWS: !Sub arn:${AWS::Partition}:iam::${AWS::AccountId}:role/AnalyticsPipelineRole
              Action:
                - s3:GetObject
                - s3:ListBucket
              Resource:
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap/object/*
            - Sid: DenyAnyPrincipalOutsideTheAllowList
              Effect: Deny
              Principal: "*"
              Action:
                - s3:GetObject
                - s3:PutObject
                - s3:DeleteObject
                - s3:ListBucket
              Resource:
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap/object/*
              Condition:
                StringNotEquals:
                  aws:PrincipalArn: !Sub arn:${AWS::Partition}:iam::${AWS::AccountId}:role/AnalyticsPipelineRole
```

**`Policy` をテンプレートに書けるので、AP とポリシーを 1 つのスタックで管理できます。** ただし変更経路が 2 つある点は前述のとおりです。S3 側の API で書き換えるとドリフトします。

#### AWS CLI

```bash
# 作成（ポリシーも同時に付ける）
aws fsx create-and-attach-s3-access-point \
  --name my-fsxn-ap \
  --type ONTAP \
  --ontap-configuration '{
    "VolumeId": "fsvol-0123456789abcdef0",
    "FileSystemIdentity": {"Type": "UNIX", "UnixUser": {"Name": "analytics-reader"}}
  }' \
  --s3-access-point '{
    "VpcConfiguration": {"VpcId": "vpc-0123456789abcdef0"},
    "Policy": "<JSON を文字列として渡す>"
  }'

# 既存 AP のポリシーだけを差し替える（S3 側の API）
aws s3control put-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap \
  --policy file://access-point-policy.json

# 現在のポリシーを確認する
aws s3control get-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap \
  --query Policy --output text | python3 -m json.tool

# ポリシーを外す（AP は残る）
aws s3control delete-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap
```

**`put-access-point-policy` は全置換です。** マージされません。既存のポリシーがある AP を触るときは、先に `get-access-point-policy` で退避してください。

#### 正規化後で判定されるポリシーサイズの上限

| 適用したポリシー（整形なし JSON） | 結果 |
|---|---|
| 24,620 バイト | 成功 |
| 24,861 バイト | `MalformedPolicy: Normalized policy document exceeds the maximum allowed size` |
| 33,778 バイト | 同上 |

**ドキュメント上の上限は 20 KB です。** 判定は **正規化後**の文書に対して行われるため、**手元の JSON のバイト数を予算として使えません。** 境界はポリシーの書き方で動きます。Amazon FSx の API がフィールドとして受け付ける 200,000 文字とも一致しません。**上限に近づく設計は避け、AP を分けてください。**

この値は [上限値・クォータ](../../../reference/limits/README.md#fsx-for-ontap-s3-ap--アクセスポイントポリシーのサイズ--access-point-policy-size) にも記録しています。

---

### Layer 2 の前提 — ファイルシステム側に実在している必要のある固定 ID

**AP を作るときに指定する `FileSystemIdentity` は、ONTAP の SVM が名前解決できるユーザーである必要があります。** AWS 側に作るものではありません。

| ID の種類 | 何が必要か | 実測 |
|---|---|---|
| `UNIX`（SVM のローカルユーザー） | SVM が名前解決できる UNIX ユーザー | **LDAP も NIS も不要です。** SVM のローカル（`files`）に作ったユーザーで AP が `AVAILABLE` になり、読み書きが通りました |
| `UNIX`（LDAP のユーザー） | SVM の LDAP クライアントの設定と、`nsswitch` の `passwd` と `group` の両方に `ldap` が入っていること | **LDAP にだけある名前で Access Point を作れました**（2026-12-09、[下の節](#ldap-の-unix-ユーザーを-access-point-のユーザーにした測定)）。`nsswitch` から `ldap` を外すと 3/3 が `FAILED` になりました |
| `WINDOWS`（ワークグループのローカルユーザー） | SVM が名前解決できる Windows ユーザー | **AD 参加は必須ではありません。** workgroup モードの CIFS サーバーに作ったローカル Windows ユーザーで読み書きが通りました |
| `WINDOWS`（AD のドメインユーザー） | AD に参加した SVM が解決できるドメインのユーザー | ドメインユーザーの Access Point で `CopyObject` と `PutObject` が通りました（2026-12-09、[取り込みの節](#取り込みcopyobjectで作ったファイルの所有者acl監査)） |

**ここは AWS のドキュメントより広い結果です。** AWS の [Troubleshooting access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) は Windows ID について「joined Active Directory domain」の場合だけを記述しています。**workgroup モードのローカル Windows ユーザーでも成立しました。**

検証時の SVM の名前解決設定は次の状態でした。**外部のディレクトリサービスを一切参照していません。**

| 設定 | 値 |
|---|---|
| `nsswitch.passwd` / `nsswitch.group` | `["files"]` のみ |
| `ldap.enabled` | `false` |
| `nis.enabled` | `false` |

> **設計に関する補足**: 「LDAP や AD を用意しないと S3 AP は使えない」ことはありません。**一方で、
> ローカルユーザーは SVM ごとに独立します。** 複数 SVM や複数ファイルシステムで同じ ID を使い回す運用、
> および ID の棚卸しが要件になる場合は、ディレクトリサービスに寄せる判断が別に必要です。
> **その比較は本ノートでは扱いません。**

#### LDAP の UNIX ユーザーを Access Point のユーザーにした測定

**LDAP にだけ存在する UNIX ユーザーで Access Point を作れ、ファイルの所有者は LDAP の `uidNumber` と主グループ（`gidNumber`）になりました。** ユーザーを解決できないときは、作成の API がエラーを返さず、約 40 秒後に `FAILED` になります。2026-12-09（UTC）、ap-northeast-1、ONTAP 9.19.1P4D3、UNIX ボリュームで測りました。この節の測定は、frontmatter の `verified_on`（2026-08-18）とは別の検証です。

| 項目 | 内容 |
|---|---|
| LDAP サーバー | Amazon EC2 の Ubuntu 24.04（t3.small）上の OpenLDAP 2.6.10 を 1 台。スキーマは RFC 2307、ポート 389 の平文、匿名で読み取り |
| ONTAP の設定 | `POST /api/name-services/ldap`（スキーマ名は `RFC-2307`、匿名バインド）。SVM の `nsswitch.passwd` と `nsswitch.group` を `["files","ldap"]` にして読み戻した |
| ユーザー | LDAP: `ldapuser1`（uid 20001、gid 20100）、`ldapuser2`（uid 20002、gid 20200）。グループ `ldapgrp`（gid 20100）の `memberUid` は `ldapuser1` だけ。対照: SVM のローカルユーザー `localuser1`（uid 30001、gid 30100） |
| クライアント | Amazon Linux 2023。同じボリュームを NFSv3 と NFSv4.1 でマウント。NFSv4 の ID ドメインの対応づけは設定していない |
| 回数 | 記載のあるものを除き、項目ごとに 3 回 |

Access Point の作成は、解決の成否にかかわらず `CREATING` を返します。`describe-s3-access-point-attachments` で `AVAILABLE` か `FAILED` になるまで待ちます。

| 条件 | 回数 | 結果（終端までの時間） |
|---|---|---|
| LDAP と `nsswitch` を設定済み、`ldapuser1` | 3 | 3/3 `AVAILABLE`（時間を測った 2 回は 34 秒） |
| 同じ設定、`ldapuser2` | 1 | `AVAILABLE`（24 秒） |
| 対照: ローカルの `localuser1` | 3 | 3/3 `AVAILABLE`（29〜40 秒） |
| LDAP を設定する前、`ldapuser1` | 1 | `FAILED`（44 秒） |
| 対照: LDAP にもローカルにもない名前 | 3 | 3/3 `FAILED`（45 秒） |
| 数値の UID `20001` を名前として渡した | 3 | 3/3 `FAILED`（45 秒） |
| `ldapuser5` で、`nsswitch` の `passwd` と `group` から `ldap` を外した | 3 | 3/3 `FAILED`（39 秒） |
| 同じ `ldapuser5`、`files,ldap` に戻して 70 秒後 | 3 | 3/3 `AVAILABLE`（23 秒） |

失敗のとき、`LifecycleTransitionReason.Message` は `Failed to lookup the provided user in ONTAP.` でした。API リファレンスにある `OntapError` の欄は空でした。AWS の [Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html)（確認日 2026-12-09）は、UnixUser の名前を UID と GID に対応づけられる必要があること、対応づけは name service switch の設定で決まること、`passwd` と `group` の両方に有効な source（`files`、`ldap` など）が要ることを書いています。数値の UID と GID を名前の欄に渡したときの扱いは、`CreateAndAttachS3AccessPoint` の API リファレンスにも、ユーザーガイドにも書かれていません。実機では `FAILED` でした。ONTAP の `show-creds`（トラブルシューティングのページが勧める確認）は、`fsxadmin` の REST では `405 invalid operation` で使えず、名前解決は Access Point の作成の成否で確かめました。

**取り込み（`CopyObject`）と書き込み（`PutObject`）のファイルの所有者。** 各 Access Point に `CopyObject` 3 回と `PutObject` 3 回。NFSv3 の `ls -ln` で読みました。

| Access Point のユーザー | 所有者:グループ、モード（NFSv3、6/6） | NFSv4.1 での表示 |
|---|---|---|
| `ldapuser1`（LDAP のみ） | 20001:20100、644 | 65534:65534（`nobody`） |
| `ldapuser2`（LDAP のみ） | 20002:20200、644 | 65534:65534 |
| `localuser1`（SVM のローカル） | 30001:30100、644 | 65534:65534 |

グループは LDAP の `gidNumber`（ユーザーの主グループ）で、`ldapgrp` の `memberUid` は使われていませんでした。NFSv4.1 で LDAP とローカルの区別なく `nobody` になったのは、NFSv4 の ID ドメインの対応づけを設定していないためと考えています（設定した場合は測っていません）。

**モード 640 の読み取り。** `ldapuser1` の `CopyObject` で作った 3 ファイル（所有者 20001、グループ 20100）を、クライアントの root が `chmod 640` し、`setpriv` で uid と gid を切り替えて `cat` しました。

| 読み手 | NFSv3 | NFSv4.1（1 回） | S3 の `GetObject` |
|---|---|---|---|
| uid 20001、gid 20100（`ldapuser1`、許可側） | 3/3 成功 | 成功 | `ldapuser1` の Access Point で 3/3 成功 |
| uid 20002、gid 20200（`ldapuser2`） | 3/3 `Permission denied` | `Permission denied` | `ldapuser2` の Access Point で 3/3 `AccessDenied` |

**LDAP サーバーを止めても、データ操作は失敗しませんでした。** `slapd` を停止し（ポート 389 が閉じたことを `ss` で確認）、`CopyObject` と `PutObject` を 1 組にして繰り返しました。

| 条件 | 停止の長さ | プローブ | 結果 |
|---|---|---|---|
| 既定のキャッシュ（`unix-user` の `ttl=P1D`）、`ldapuser1` の Access Point | 5 分 8 秒 | 14 組（約 21 秒間隔） | 28/28 成功（0.30〜0.67 秒）。Access Point は `AVAILABLE` のまま |
| `ttl=PT1M` に変更、`ldapuser3` の Access Point（`ldapuser3` は変更の後に初めて解決） | 32 分 25 秒 | 48 組（12 秒間隔 18 組、55 秒間隔 30 組） | 96/96 成功（0.28〜0.79 秒）。`AVAILABLE` のまま |
| 停止中の Access Point の作成（既定の `ttl`、停止から約 3 分後）、解決済みの `ldapuser1` | | 1 回 | `AVAILABLE`（22 秒） |
| 同じ条件、一度も解決していない `ldapuser9` | | 1 回 | `FAILED`（43 秒） |

停止中は `MISCONFIGURED` になりませんでした（FSx for ONTAP の定期の確認の間隔は測っていません）。

**LDAP の `uidNumber` を変えても、反映されませんでした。** LDAP が稼働中に、`ldapuser3` の `uidNumber` を 20003 から 29003 に変えました。既存の Access Point の `PutObject` 3 回（5 秒後、約 1 分 20 秒後、約 3 分 50 秒後）も、`ttl=PT1M` のもとで新しく作った Access Point（約 4 分後）も、ファイルの uid は変更前の 20003 でした。2 つの結果を合わせると、リクエストごとに LDAP を引いているのではなく、作成のとき、または ONTAP のどこかのキャッシュにある値が使われていると読めます。どの層のキャッシュか、`ttl` の変更がどこに及ぶかは確かめていません（`fsxadmin` の REST にキャッシュを消す API が見つからず、ONTAP の CLI は使っていません）。

> **設計に関する補足**: LDAP の `uidNumber` の変更は、既存の Access Point にも新しい Access Point にも反映されませんでした。LDAP を ID の正本として運用する場合、変更が Access Point のファイル権限に反映される条件は、確かめていません。

---

### Layer 2 — 絞り込みを担うファイルシステム側の権限

**AP ポリシーを一切変えずに、Layer 2 だけで許可と拒否が切り替わります。** 同一の呼び出し元、同一の AP、ポリシー無しの状態で、ボリュームルートの所有者と mode bits だけを変えて対で測りました。

| ボリュームルートの `uid` / `gid` / mode bits | AP に固定した UNIX ユーザー | `PutObject` |
|---|---|---|
| `0` / `0` / `755` | `authzreader`（uid 7101） | **`AccessDenied`** |
| `7101` / `7100` / `755` | 同じ `authzreader` | **成功**（ETag 返却、`GetObject` で 12 バイト読み出し） |

**AP ポリシーは両方の行で「無し」です。** つまりこの `AccessDenied` は Layer 1 ではなく Layer 2 から返っています。

**この対測定が、2 つの層が独立していることの根拠です。** Layer 1 だけを見ていると、`AccessDenied` の原因をポリシーの中に探し続けることになります。

> **運用に関する補足**: `FileSystemIdentity` は**作成後に変更できません**（[前述](#ap-側のパラメータ--policy-以外は作成時に確定)）。
> **Layer 2 で絞る設計は、AP を作る前に決めておく必要があります。** 用途ごとに AP を分けるのが実際の
> 運用になります。

#### 非 root の ID 固定による、ポリシー無しでの書き込み停止

**AP ポリシーを付けずに、ID だけで読み取り専用になります。** root 所有・`755` のボリューム（others は `r-x`）に、非 root の UNIX ユーザー `nobody`（uid 65535）を固定した AP をポリシー無しで作り、同一の呼び出し元で測りました。

| AP に固定した ID | AP ポリシー | `GetObject` | `PutObject` |
|---|---|---|---|
| `nobody`（uid 65535） | **無し** | **成功**（598 バイト） | **`AccessDenied`** |
| `root`（uid 0、コントロール） | **無し** | 成功 | **成功** |

**同一ボリューム・同一呼び出し元・どちらもポリシー無しで、違いは ID だけです。** つまり読み取り専用は Layer 2 だけで成立します。

#### `AccessDenied` のメッセージによる層の切り分け

**3 通りの拒否が、本文で区別できます。** 同一環境で 3 つとも実測しました。

| メッセージ | 落ちた層 | 意味 |
|---|---|---|
| `Access Denied`（**それだけ**） | **Layer 2** | ファイル権限が足りません。ポリシーを探しても原因はありません |
| `... with an explicit deny in a resource-based policy` | Layer 1 | AP ポリシーの明示的な拒否に当たっています |
| `... because no identity-based policy allows the s3:GetObject action` | Layer 1 | どのポリシーも許可していません（暗黙的な拒否のまま） |

**1 行目が最も紛らわしいです。** 修飾のない `Access Denied` を見たら、**ポリシーではなくファイル権限を見てください。**

> **設計に関する補足**: 「読み取り専用の AP」には **Layer 1 で読み取り専用**（ポリシーに書き込みの
> 明示的な拒否）と **Layer 2 で読み取り専用**（ID がファイル権限を持たない）の 2 通りがあり、
> **AP の名前からは区別できません。** 実際、この検証環境の「読み取り専用」AP は非 root の ID を
> 持っていましたが、書き込みを止めていたのはポリシー側の明示的な拒否でした。**ID を非 root に
> するだけでは読み取り専用になりません** — その ID がボリュームに対して書き込み権限を持てば書けます。
> **2 つを別に決めて、別に確認してください。**

---

### 監査ログに記録される主体

**S3 AP 経由のアクセスは ONTAP のファイルアクセス監査に記録されます。** 記録される主体は **AP に固定した ID** であり、呼び出し元の IAM プリンシパルではありません。**Layer 1 と Layer 2 で主体が分離していることが、そのまま監査の限界になります。**

`WINDOWS` タイプの AP（workgroup モードのローカル Windows ユーザー）で `PutObject` と `GetObject` を実行したときの記録です。**2 回の独立した測定で同じ値を得ました。** AD 参加の SVM（ドメインユーザー）では、2026-12-09 の別の測定で、`SubjectUserSid` はドメインユーザーの SID になり、`SubjectUserName` は同じく `Not Present` でした（`CopyObject` 3 回、`PutObject` 3 回、`GetObject` 1 回。[取り込みの節](#取り込みcopyobjectで作ったファイルの所有者acl監査)）。

| フィールド | 記録された値 | 読み方 |
|---|---|---|
| `Source` | `HTTP` | S3 経由のアクセスは `CIFS` / `NFS` ではなく `HTTP` として現れます |
| `EventID` | `4656`（Create Object） / `4663`（Read Object） | `PutObject` / `GetObject` に対応します |
| `SubjectUserSid` | `S-1-5-21-…-1000` | **AP に固定したローカル Windows ユーザーの SID** |
| `SubjectUserName` | **`Not Present`** | **名前解決されません。SID だけが残ります** |
| `SubjectDomainName` | **`Not Present`** | 同上 |
| `SubjectUserIsLocal` | `false` | **実際はローカルユーザーです。この値は実態と一致しません** |
| `SubjectUnix Uid` / `Gid` | `65535` / `65535` | Windows ID 経路では UNIX 側の ID は解決されません |
| `SubjectIP` | AWS のサービス側アドレス | **呼び出し元のアドレスではありません。**1 クライアントの連続した 2 リクエストで**別の値**になりました |
| `ObjectName` | `(<ボリューム名>);/<パス>` | ボリューム名とパスが取れます |

**運用に効く点が 2 つあります。**

1. **「誰が」を ONTAP 監査ログだけで特定できません。** 残るのは AP に固定した ID の SID です。**[CloudTrail の S3 データイベント](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-monitoring-logging.html)を Access Point に構成すると、呼び出し元の IAM プリンシパルと API 操作を記録できます。** AP を用途ごとに分けておくと、この突き合わせの手間が減ります。
2. **送信元アドレスによる追跡はできません。** `SubjectIP` は AWS のサービス側アドレスで、同一セッション内でも変わります。**呼び出し元 IP で絞り込む監査要件は、この経路では満たせません。**

> **ガバナンスに関する補足**: 「S3 AP を用途別ではなく共用で 1 つ作る」設計は、AP ポリシーで
> 呼び出し元を分けられても、**ファイルアクセス監査では全員が同じ主体として記録されます。**
> ファイル単位の操作を主体別に追跡する要件がある場合は、**AP の分割が監査の粒度を決めます。**

#### この経路を見ない FPolicy

**監査は操作を記録するが、FPolicy には通知されない。** 別の機構なので答えが違い、一方が他方の
代わりにはならない。

2026-08-26、ONTAP 9.18.1P3D1 で測定した。当該リリースが受け付けるプロトコルごとに event を作り、
全 file operation を有効にし、対象ボリュームに scope を限定した構成である。

**この節の測定日は frontmatter の `verified_on` と違う。** このノートは 2026-08-18 の権限設計の検証で
作られ、FPolicy の測定は 08-26 に追記された。`verified_on` は単一値なので 2 つの検証イベントを
表現できず、**主たる検証を frontmatter が保持し、2 つ目をここに書いている。**

**手順・環境表・生の件数は
[FSx-for-ONTAP-Observability-integrations の検証記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/en/verification-results-fpolicy-s3ap-and-session.md)
にある。** ここにあるのは結論で、**方法に到達するにはそちらを読む。**

**プロトコル集合の側は後の版でも変わっていない。** `cifs` / `nfsv3` / `nfsv4` の 3 値と、
`s3` / `object` / `http` / `smb` が HTTP 400 で拒否されることを **ONTAP 9.18.1P5 で再確認した**
（[FSx-for-ONTAP-Lakehouse-Integrations の記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/main/verification-pack/fpolicy-event-source/evidence/2026-09-14/evidence-record.yaml)、
2026-09-14）。**再確認は構造の側だけである。** 通知の有無と `mandatory` での遮断は 9.18.1P5 で
測り直していないので、下の表のその 2 列は 9.18.1P3D1 の測定の継承である。

| 経路 | FPolicy 通知 | `mandatory` ポリシーによる遮断 | ONTAP 監査 | ARP の検知 |
|---|---|---|---|---|
| NFS / SMB | 発火する | **される** — `Permission denied` | 記録される | する |
| アクセスポイント経由 | **なし** | **されない** — `PutObject` / `GetObject` / `ListObjectsV2` / `DeleteObject` すべて成功 | 記録される | する |

FPolicy の event が受け付けるプロトコルは `cifs` / `nfsv3` / `nfsv4` だけで、`s3` は HTTP 400 で
拒否される。S3 経路を FPolicy の対象にする設定は存在しない。

**設計上の意味。** FPolicy を前提にしたリアルタイム制御——ランサムウェア検知、DLP、操作を拒否する
ための `mandatory` ポリシー——は、アクセスポイント経由で届く書き込みには効かない。ランサムウェアに
限れば ARP がこの経路を見ている（実測: アクセスポイント経由で書いた高エントロピーオブジェクトが
ARP の suspect として記録された。2026-08-26 / ONTAP 9.18.1P3D1 / ARP/AI。**件数と両経路の対照は
検証記録にある** — ファイルプロトコル側も同時に検知され、**経路による差は観測されていない**）。
**観測された検知理由は高エントロピーのみである。** 改名・削除のレートも検知入力に含まれるが、
閾値がサージ判定であり、同じようには効かない。遮断については、境界をアクセスポイントポリシーと
IAM の側で表現する必要がある。

**この節が効かない範囲を書いているのは、制御としての FPolicy を扱っているからである。**
**FPolicy が動く条件と、動かし続けるための運用要件は
[FPolicy が適合するかは、データをどう読むかではなく、どう書くかで決まる](../../data-utilization/notes/fpolicy-fits-by-how-writes-land.md)
にある。** 上の表の「NFS / SMB は発火する」行は、イベントソースとして成立する側の入口でもある。

ログを解析する場合の細部をもう 1 つ。`ListObjectsV2` は `Source=HTTP` ではなく `Source=S3` で、
オブジェクトではなくボリュームルートに対して記録される。`HeadObject` は 6 回発行して監査レコードが
1 件も出なかった。**この 2 つは当リポジトリの観測で、上記の検証記録には含まれない。** 一方
**ARP の件数は検証記録の側にあるので、こちらでは持たない。** 数字を 2 か所に置くと、片方が改訂された
ときに古い側が参照され続ける。

#### UNIX セキュリティスタイルのボリュームでの監査記録の不在

**SVM で監査を有効化するだけでは足りません。** UNIX の mode bits は監査の情報を持たないため、**記録の対象を指定する ACE が無い状態では 1 件も出ません。**

同一 SVM・同一の監査設定（`file_operations` 有効、形式 `xml`）で、ボリュームだけを変えて測りました。

| ボリューム | 実効セキュリティスタイル | 監査 ACE | S3 AP 経由の Put / Get | 監査レコード |
|---|---|---|---|---|
| `authz_unix_data` | `unix`（mode bits `755` のみ） | **なし** | 成功 | **0 件**（ログはヘッダのみ 77 バイト） |
| `authz_ntfs_data`（コントロール） | `ntfs` | `audit_success` あり | 成功 | **2 件**（`4656` / `4663`） |

**下の行がコントロールです。** これが無いと、0 件だった理由が「ボリュームの性質」なのか「監査の設定ミスやログの遅延」なのか区別できません。**同一セッションで NTFS 側は記録されたので、差はボリューム側にあります。**

**回避策には副作用がありました。** UNIX ボリュームに監査 ACE を付ける経路として SLAG（storage-level access guard）は使えますが、**付けた直後に S3 AP の UNIX ID 経路が `AccessDenied` になりました。**

| 操作 | Put / Get | 監査レコード |
|---|---|---|
| SLAG なし | 成功 | 0 件 |
| 監査のみの SLAG を追加 | **`AccessDenied`** | 0 件 |
| さらに `Everyone` / `full_control` の許可 SLAG を追加 | **`AccessDenied`**（変わらず） | 0 件 |
| SLAG を削除 | **成功に復帰** | 0 件 |

**両方向で確認しました。** 許可 SLAG を足しても解消しないため、「DACL が空だから拒否された」という説明は成立しません。**原因は未確認です。** SLAG が NTFS のセマンティクスで評価され、UNIX ID には評価対象の Windows 資格情報が無い、という説明が有力ですが、**検証していません。**

> **設計に関する補足**: **ファイル単位の監査が要件なら、ボリュームのセキュリティスタイルを
> 設計段階で決めてください。** UNIX スタイルのまま後から SLAG で監査を足す経路は、
> この検証ではデータ経路を壊しました（NFSv4 の監査 ACE で足す経路は壊しませんでした。
> [次の節](#unix-ボリュームの-nfsv4-監査-ace-による記録)）。監査の構成そのもの（イベント種別、ログ形式、転送）は
> [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations)
> で扱っています。**本ノートは「S3 AP 経由のアクセスで主体がどう記録されるか」だけを扱います。**

#### UNIX ボリュームの NFSv4 監査 ACE による記録

**NFSv4 の監査 ACE を付けた親の下では、UNIX ボリュームでも Access Point 経由の取り込み、書き込み、読み取りが ONTAP の監査に記録されました。監査 ACE のない親の下は 0 件でした。** 前の節の SLAG で出た `AccessDenied` は、この経路では出ませんでした。

2026-12-09（UTC）、ap-northeast-1、ONTAP 9.19.1P4D3、UNIX ボリューム（Access Point のユーザーは root）です。SVM の `v40_features.acl_enabled` と `v41_features.acl_enabled` を `true` にしました（既定は両方 `false`。読み戻しで確認）。監査は `POST /api/protocols/audit`（`file_operations`、XML）で有効にし、ログは別のボリュームへ書きました。親ディレクトリには `nfs4_setfacl -a U:fdSF:EVERYONE@:rwaDdxtTnNcCoy` で監査 ACE を付け、新しいファイルへ継承された `U:SF:EVERYONE@:rwadxtTnNcCoy` を読み戻しました。対照の親ディレクトリには監査 ACE を付けていません。SLAG は使っていません。各操作 3 回です。

| 操作（監査 ACE のある親） | 監査の記録 | `Source` | 主体 |
|---|---|---|---|
| `CopyObject` 3 回 | `4656`（Create Object）3 件 | `HTTP` | `SubjectUnix` の Uid=0、Gid=1 |
| `PutObject` 3 回 | `CopyObject` と同じ形。2 つを区別するフィールドはない | `HTTP` | 同じ |
| `GetObject` 3 回 | `4663`（Read Object）3 件 | `HTTP` | 同じ |
| NFSv3 の書き込み 3 回 | `4656`（Create Object）、`4663`（Write Object） | `NFSv3` | Uid=0、Gid=0 |
| NFSv4.1 の書き込み 3 回と、uid 20001 での書き込み 1 回 | `4656`（Open Object）、`4663`（Write Object）、`4658`（Close Object） | `NFSv4` | Uid=0 と、Uid=20001、Gid=20100 |
| NFS の読み取り（キャッシュを捨てた後）: NFSv3 6 回、NFSv4.1 3 回 | `4663`（Read Object）9 件 | `NFSv3` と `NFSv4` | Uid=0、Gid=0 |
| 監査 ACE のない親の全操作（S3 と NFS、各 3 回） | 0 件 | | |

- **主体は、Access Point のユーザーの uid と gid の数値です。** 名前は入りません。root の Access Point では Uid=0、Gid=1 で、ファイルの所有者（0:2）とは gid が違いました。IAM の呼び出し元は出ません。NTFS ボリュームでは SID が入り（前の節）、UNIX ボリュームでは数値の uid と gid が入ります
- **Access Point 経由の作成は `4656` だけで、`4663`（Write Object）が付きませんでした。** NFS 経由の作成は、`Create` と `Write` の両方が付きます。
- **NFS の読み取りは、クライアントのページキャッシュを捨てる（`echo 3 > /proc/sys/vm/drop_caches`）までは 0 件でした。** 書き込み直後の読み取りがキャッシュから返るためです。
- **SLAG の `AccessDenied` との条件の違い。** 2 つの測定は条件が重ならず、どの違いが結果を分けたかは確かめていません。SLAG の拒否の原因は、今回も確かめていません。

| 項目 | 2026-08-18（SLAG） | 2026-12-09（NFSv4 の監査 ACE） |
|---|---|---|
| ONTAP | 9.18.1P3D1 | 9.19.1P4D3 |
| 監査の対象の付け方 | SLAG（storage-level access guard） | NFSv4 の ACL の監査 ACE（`nfs4_setfacl`）。付ける前に SVM の NFSv4 ACL を有効化 |
| Access Point の `Put` / `Get` | 付けた直後に `AccessDenied` | `CopyObject`、`PutObject`、`GetObject` の 9/9 が成功 |
| 監査の記録 | SLAG を付けた状態では 0 件 | 監査 ACE のある親は記録、ない親は 0 件 |
| Access Point のユーザー | UNIX ID（ユーザー名の記録なし） | root |

### 取り込み（CopyObject）で作ったファイルの所有者・ACL・監査

**バケットから Access Point への `CopyObject`（取り込み）で NTFS ボリュームに作ったファイルは、所有者、ACL、ONTAP の監査の記録のどれも `PutObject` と区別がつきませんでした。** 2026-12-09（UTC）に、ワークグループの SVM と AD 参加の SVM で測りました。この節の測定日（2026-12-09）は、ノート冒頭の `verified_on`（2026-08-18）と別です。`verified_on` は主たる検証の日付で、取り込みの測定の日付はこの節に書きます。

この節の「取り込み」は、別のリポジトリ FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns にある [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) の、S3 バケットのオブジェクトをボリュームへコピーする向きと同じ呼び出し（`CopyObject`）です。この節の測定の大半は、`aws s3api copy-object` を直接呼んだもので、archive-verify-delete を通したのは、「POSIX メタデータ付きオブジェクトの取り込み」の節の最後の 1 回と、「復元待ちの取り込みと承認の有効期間」の節の測定です。

**測定した範囲。** 取り込みの経路は、同じアカウントの汎用バケットから `aws s3api copy-object` で Access Point のエイリアスへコピーする 1 通りだけです。

| 項目 | ワークグループの SVM | AD 参加の SVM |
|---|---|---|
| 日付、リージョン | 2026-12-09、ap-northeast-1 | 同左 |
| ONTAP | 9.19.1P4D3 | 9.19.1P4D3 |
| ファイルシステム | 第 1 世代 Single-AZ、1,024 GiB、128 MBps（SVM ごとに別のファイルシステム） | 同左（別のファイルシステム。同一環境での対比ではない） |
| SVM の CIFS サーバー | ワークグループ。ローカルユーザー 3 人 | AWS Managed Microsoft AD に参加。ドメインユーザー 2 人とグループ 2 つ |
| Access Point のユーザー | WINDOWS タイプ。ローカルユーザー | WINDOWS タイプ。ドメインユーザー |
| 回数 | 項目ごとに 3 回 | 項目ごとに 3 回以上（項目ごとの回数は表に書いた） |
| 対照 | 同じ回の `PutObject` | 同じ回の `PutObject` |
| クライアント | Windows Server 2022（SSM Run Command、SYSTEM） | 同左（ドメイン参加済み） |

#### 所有者、グループ、ACL

| 項目 | ワークグループ（3/3） | AD 参加（4/4） | 既存の `PutObject` の測定との対照 |
|---|---|---|---|
| ファイルの所有者 | Access Point のローカルユーザー（SID の末尾 -1000）。名前は `CTSMBSRV\smbtest` と引ける | Access Point のドメインユーザー（-1149）。名前は `AVDGOVD\authorized` と引ける | 同じ回の `PutObject` と同一。2026-11-30 の `PutObject`（NTFS）も、所有者は Access Point に指定した Windows ユーザー |
| グループ | `CTSMBSRV\None`（-513） | `Domain Users`（-513） | 同一 |
| DACL | 継承された Everyone フルコントロール 1 行（`(A;ID;FA;;;WD)`） | 同じ | 2026-11-30 の `PutObject` も、継承された ACE 1 行（Everyone、フルコントロール） |
| キーで暗黙に作られたディレクトリ | 所有者、グループは同じ。Everyone の継承 2 行 | 同じ | 測り比べていない |
| ONTAP REST の `file-security/permissions` | 所有者は Access Point のユーザー | 同じ。`unix uid/gid/mode` は 65535/65535/777 | Windows 側の表示と一致 |

**ファイルの中身は、コピー元と一致しました。** ボリュームのルートの ACL が Everyone のフルコントロールだったので、このときの ACL の形は、ルートから継承された結果です。次の節の測定が、継承元を変えた対照です。

#### 親ディレクトリの ACL の継承と拒否

親ディレクトリの DACL を、継承を止めて明示し、その下へ `CopyObject` しました。

| 条件 | 親の ACL | `CopyObject` | 新しい項目 |
|---|---|---|---|
| A. ワークグループ。Access Point のユーザーが ACL にいる | Administrators フルコントロール、Access Point のユーザーと別の 1 人に変更 | 6/6 成功 | 親の 3 行が継承。ファイルは `ID`、ディレクトリは `OICIID` |
| B. ワークグループ。Access Point のユーザーが ACL にいない | Administrators フルコントロール、別の 1 人だけ | 6/6 `AccessDenied` | 何も作られない。暗黙のディレクトリも作られない |
| C. ワークグループ。Access Point のユーザーを、B で ACL にいた別の 1 人（`authorized`）にした | B と同じ | 6/6 成功 | 継承された 2 行（Administrators と `authorized`）。所有者はその Access Point のユーザー |
| D. AD 参加。ドメインのグループで許可 | GrpA 変更、SYSTEM、Administrators。GrpB はなし。Access Point のユーザーは GrpA の所属 | `CopyObject` 4/4、`PutObject` 6/6 成功 | 親の 3 行が継承（ディレクトリ 5 本は `OICIID`、ファイルは `ID`）。暗黙の 2 階層も同じ |
| E. AD 参加。Access Point のユーザーが ACL にいない | GrpB だけ | `CopyObject` 3/3、`PutObject` 4/4 `AccessDenied` | 何も作られない |

- **取り込みを通すには、Access Point のユーザーが取り込み先の親の ACL に書き込み権限を持つ必要があります。** 条件 B と E がその対照です。これは Layer 2 の判定で、Access Point ポリシーとは別です
- **SMB で開く側の確認。** 条件 A のファイルを、親の ACL に変更権が載っている `authorized` と、載っていない `denied` の 2 人が SMB で開きました。`authorized` は読み取り 9/9、追記 9/9 に成功し、`denied` は読み取り 9/9、追記 9/9、親の一覧 3/3 がアクセス拒否でした（`CopyObject` と `PutObject` のファイルで同じ）。AD 参加では、許可側が読み取り、一覧、作成、追記で各 3/3 成功、許可していないドメインユーザーは同じ操作の 3/3 が拒否でした。Everyone の継承だけのファイル（対照）は、どちらのユーザーも読めました
- **ONTAP REST で独立に読んだ継承された ACE。** ディレクトリは `files+sub_folders+this_folder`、ファイルは `this_folder`、`inherited=True` で、Windows の表示と一致しました（AD 参加の測定）
- **測定の誤りが 1 件ありました。** ワークグループの確認で、許可していないユーザーの読み取りが 6/6 成功しました。直前に同じサーバーの IP アドレスへ別の資格情報で接続したままで、その接続を引き継いだ（または接続が失敗した）ためと考えています（接続の結果を捨てていたので、エラーは読んでいません）。接続を全部消して測り直すと 7/7 拒否でした。1 台の Windows クライアントから 2 人を同時に確かめるときは、サーバー名（DNS 名と IP アドレス）を分け、接続の成否を表示します
- **ドメインの `Admin` は、SVM のストレージ管理者の扱いになりませんでした。** ディレクトリの `Admin`（`AWS Delegated Administrators` の所属で、Domain Admins ではない）を ACL に入れなかった親では、一覧も読み取りもできず、`icacls` も拒否されました。親の ACL の読み取りだけは所有者として通りました

#### ONTAP の監査と CloudTrail の役割分担

ONTAP の監査は、`file_operations` と `cifs_logon_logoff`、XML 形式で、`POST /api/protocols/audit` で有効にしました。ログの出力先は別のボリュームにしました。SACL（Everyone の読み取りと書き込みの成功の監査、継承）は親ディレクトリに付けました。

| 項目 | ワークグループ（`CopyObject` 3、`PutObject` 3、`GetObject` 3） | AD 参加（`CopyObject` 3、`PutObject` 3、`GetObject` 1） |
|---|---|---|
| `CopyObject` のイベント | 4656（Create Object）、`Source=HTTP` | 同じ |
| `PutObject` のイベント | `CopyObject` と同じ形。2 つを区別するフィールドはない | 同じ。`HandleID` の形も同じ |
| `GetObject` | 4663（Read Object）、`Source=HTTP` | 同じ |
| `SubjectUserSid` | Access Point のローカルユーザーの SID（-1000） | Access Point のドメインユーザーの SID（-1149） |
| `SubjectUserName`、`SubjectDomainName` | **`Not Present`** | **`Not Present`**（AD 参加でも名前は解決されない） |
| `SubjectUserIsLocal` | `false`（実態はローカルユーザー。実態と合わない） | `false`（ドメインユーザーなので実態と合う） |
| SMB の読み取り（対照） | `Source=CIFS`、名前が解決された（`authorized` / `CTSMBSRV`） | `Source=CIFS`、名前が解決された（`authorized` / `AVDGOVD`） |
| SACL のない親の下 | 0 件（`CopyObject`、`PutObject`、SMB の読み取りのどれも） | 0 件 |
| 書き込んだデータの記録（4663 の Write） | 出なかった | 測っていない |

- **2026-08-18 の `PutObject` と `GetObject` の測定（前の節の表）と、4656 と 4663、`Source=HTTP`、SID だけで名前が `Not Present`、という形が一致しました。** `CopyObject` で新しく増えたフィールドはありません
- **`SubjectIP` は AWS 側のアドレスです。** 呼び出し元のアドレスではなく、読み取りごとに値が違いました。AD 参加の測定では、7 件で 6 種類の値でした。SMB の経路では、Windows クライアントのプライベートアドレスが記録されました。呼び出し元のアドレスを追うときは、ONTAP の監査ではなく、CloudTrail のイベントの `sourceIPAddress` を見ます。ワークグループの測定で、`sourceIPAddress` は呼び出し元の項目として読めました（値は公開しません）。VPC エンドポイント経由のときに何が入るかは、確かめていません
- **コピー元の読み取りは、ONTAP の監査に出ません。** 記録されるのは、コピー先の 4656 だけです。コピー元がバケットのとき、ONTAP は読んでいないので、当然の結果です
- **SID は AD で名前に戻せます。** Windows で `AVDGOVD\authorized` に翻訳できました。監査ログの読み手が AD に問い合わせれば名前を引けますが、ログ自体は名前を持ちません。SID と名前の対応は、ログの外にあります。ワークグループのローカルユーザーの SID は、Windows クライアントからは翻訳できず（下の `icacls` の失敗）、名前に戻せたのは ONTAP REST でした。ドメインのユーザーが削除や改名された後に名前へ戻せるかは、確かめていません。監査の記録を保全するときは、SID と名前の対応を、同じ時点のものとして別に取っておきます。ワークグループのローカルユーザーを ACL に足すときは、Windows クライアントが SID を翻訳できず、`icacls` と `Set-Acl` が失敗しました（原因は確かめていません。回避の手順は [Hub の検証環境の README](../../../../../examples/s3-access-points-copy/README.md#checking-who-can-open-the-files-over-smb) にあります）
- **ログの閉じる時刻。** `rotate-log` を呼んだ時刻と、ログのファイル名の時刻が約 50 秒ずれました。どちらのファイルに入るかは、イベントの時刻で見ます

**CloudTrail の S3 データイベントが担うのは、「どの IAM の呼び出し元が」の側です。** データイベントは既定では記録されません。Access Point に対して構成したデータイベントを、2 つの環境で読みました。

| 項目 | ワークグループの環境 | AD 参加の環境 |
|---|---|---|
| `CopyObject` の記録の数 | 実行した 36 回のうち、36 件が記録された（成功 30、`AccessDenied` 6） | 読んだ `CopyObject` の記録 122 件のすべてに、下の項目が読めた（成功 94、`AccessDenied` 3、`InvalidBucketState` 25） |
| 読み取れた項目 | `userIdentity`（SSO ロールのセッションと `onBehalfOf`）、コピー先の `requestParameters.key`、`requestParameters.x-amz-copy-source`（コピー元のバケットとキー）、`accessPointAlias`、`resources`、`errorCode` | 同じ |
| ファイルシステム側のユーザー（SID、`authorized`） | どのイベントにも出ない | 読んだデータイベント 492 件のどこにも出ない |
| `CopyObject` 1 回ごとの付随記録 | `eventName=GetObject`、ユーザーエージェント `AWS Internal` の記録が 1 件（36 件） | `invokedBy` が `AWS Internal` の `GetObject` が 1 件（122 件）。`requestParameters.Host` に Access Point の ARN |
| イベント時刻から、ログのファイルが S3 に置かれるまで | 最小 9 秒、中央値 221 秒、最大 301 秒 | 最小 10 秒、中央値 154 秒、最大 457 秒 |

**役割の分け方。** 「誰が（IAM の呼び出し元）、どのバケットのどのキーから（コピー元）、どのキーへ」は CloudTrail が持ち、「どのファイルを、どの Windows の識別（SID）で作ったか」は ONTAP の監査が持ちます。

**2 つの記録の突き合わせ方。** 突き合わせに使える項目は、オブジェクトのキーと時刻の 2 つだけです。キーは、CloudTrail の `requestParameters.key` と、ONTAP の監査の `ObjectName`（`(ボリューム名);/ボリューム内のパス` の形。例: `(ct_ntfs);/v4sacl/cp-1.txt`）を、ボリューム内のパスと Access Point のキーの対応として読みます。この対応を自動で照合する処理は作っておらず、確かめていません。時刻は、CloudTrail の `eventTime`（UTC、要求を受けた時刻）と、ONTAP の監査のイベントの時刻を比べます。ONTAP 側の時刻の基準とクロックの同期元は確かめていないので、2 つの時刻の差を自分の環境で 1 回測ってから、突き合わせの窓を決めます。1 回の `CopyObject` には、コピー元のバケット側の読み取りとして、`invokedBy` が `AWS Internal` の `GetObject` が 1 件付きます。ONTAP はコピー元を読んでいないので対応する記録がなく、突き合わせの対象にしません。

**CloudTrail の遅れは、時刻の窓ではなく、「記録がない」と結論する時期に効きます。** 表の最後の行は、イベント時刻から、ログのファイルが S3 に置かれるまでの時間で、`eventTime` 自体のずれではありません。この測定では、2 つの環境で最大 301 秒と 457 秒でした（36 件と 122 件）。457 秒は 2 環境の最大で、上限ではありません。AWS の文書は、API 呼び出しからおよそ 5 分の平均で配信し、この時間は保証されないと書いています（[How CloudTrail works](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/how-cloudtrail-works.html)、2026-12-10 確認）。要求から 15 分に満たないうちに記録が見つからないときは、記録がないのではなく、まだ届いていないだけの可能性を先に疑い、後で再照合します。15 分は測定の最大の約 2 倍にあたる設計上の余裕で、測定した値ではありません。ワークグループの CloudTrail は既存の trail を読み取りだけで使い、AD 参加の測定では、このセッション用の trail を作りました。

**`resources` に載るコピー元のキーの形に注意。** AD 参加の測定では、コピー元のキーが「コピー先の Access Point の下のオブジェクト」を指す ARN の形（`accesspoint/<Access Point 名>/object/<コピー元のキー>`）で載りました。コピー元は別のバケットなので、この ARN は実在する Access Point のキーではありません。`resources` の ARN をそのまま読みに行く自動処理を書くときは、`x-amz-copy-source` を使います。

#### OIDC でサインインした呼び出し元の ID が残る場所

**OIDC でサインインしたユーザーは、CloudTrail では IAM ロールのセッションとして現れ、OIDC の `sub` は `webIdFederationData` に残ります（データイベントを構成している場合）。ファイル側（ONTAP の監査とファイルの所有者）には出ません。** 2026-12-09（UTC）、ap-northeast-1、ONTAP 9.19.1P4D3、UNIX ボリューム、Access Point のユーザーは `localuser1` で測りました。

Amazon Cognito のユーザープール（ユーザー `oidc-allowed` と `oidc-denied`、ID トークンの有効期間 60 分）を IdP にし、IAM に OIDC プロバイダーを登録しました。IAM のロールを 2 つ作りました。ロール A は、信頼ポリシーの `aud` と `sub` が許可ユーザー（`oidc-allowed`）のトークンだけに一致し、そのユーザーだけが引き受けられます。ロール B は、`sub` が非許可ユーザー（`oidc-denied`）のトークンだけに一致し、Access Point のポリシーの対照に使いました。

| 条件 | 回数 | 結果 |
|---|---|---|
| 許可ユーザーのトークンでロールを引き受け、`CopyObject` | 3 | 引き受け 3/3 成功、`CopyObject` 3/3 成功 |
| 非許可ユーザーのトークンでロール A を引き受け | 3 | 3/3 `AccessDenied`（`Not authorized to perform sts:AssumeRoleWithWebIdentity`） |
| 対照: 許可ユーザーのトークンでロール B を引き受け（B の信頼の `sub` と違う） | 1 | `AccessDenied` |
| 対照: SSO の IAM ロールで `CopyObject` | 6 | 6/6 成功 |
| Access Point のポリシーで、ロール A だけを名指しで許可し、それ以外を `aws:PrincipalArn` で拒否。非許可ユーザーのトークンでロール B（引き受けは成功する）を引き受けて `CopyObject` | 3 | 3/3 `AccessDenied`。CloudTrail の `errorMessage` は `with an explicit deny in a resource-based policy`。ファイルは作られない |

| 記録 | 主体の種類 | OIDC の ID が残る場所 |
|---|---|---|
| CloudTrail の管理イベント `AssumeRoleWithWebIdentity`（成功 11 件） | `userIdentity.type` は `WebIdentityUser` | `userIdentity` の `identityProvider`（issuer）と `userName`（`sub`）、`responseElements` の `subjectFromWebIdentityToken` と `audience`、`roleSessionName` |
| 同、失敗した引き受け（4 回。上の表の `AccessDenied` 3 回と、対照の 1 回） | 見つからなかった（理由は未確認） | 使った trail と `lookup-events`（ap-northeast-1）のどちらにも 0 件。成功した 11 件は regional エンドポイントで記録された |
| CloudTrail のデータイベント（`CopyObject`、`GetObject`） | `type` は `AssumedRole`（`WebIdentityUser` ではない） | `sessionContext.webIdFederationData` の `federatedProvider` と `attributes`（`amr`、`aud`、`sub`）。ロール名は利用者に関係なく同じで、利用者の区別は `roleSessionName` と `sub` |
| 対照: SSO の `CopyObject` | `type` は `AssumedRole`、`onBehalfOf` に Identity Center のユーザー | `webIdFederationData` なし |
| ONTAP の監査とファイルの所有者（OIDC 6、SSO 6 の 12 回の作成） | 全部、uid 30001、gid 30100（Access Point のユーザー）、`Source=HTTP` | OIDC の `sub`、ロール、セッション名は出ない。OIDC と SSO の区別もない |

- **役割の分け方は、IAM ユーザーや SSO のときと同じです。** 「誰が」は CloudTrail、「どのファイルの ID で」は ONTAP の監査にあり、キーと時刻で突き合わせます。
- **失敗した引き受けが CloudTrail に出なかった理由は、分かっていません。** AWS の文書は、CloudTrail は認証されていない `AssumeRoleWithWebIdentity` の要求も記録するが、正当とみなせる条件を満たさない要求は記録されないことがあると書いています（[Logging IAM and AWS STS API calls](https://docs.aws.amazon.com/IAM/latest/UserGuide/cloudtrail-integration.html)、2026-12-10 確認）。この 4 回がその条件に当たるかは分かりません。成功した引き受けは記録されたので、管理イベントを記録する設定そのものは原因ではありません。同じ文書は、グローバルエンドポイントの要求の記録は us-east-1 に出ると書きます。この 4 回のエンドポイントは記録していません。別の測定（`AccessDenied` 18 回以上と `ExpiredTokenException` 20 回以上）でも、ap-northeast-1 と us-east-1 の `lookup-events` で 0 件でした。拒否された OIDC の試行の調査では、CloudTrail の管理イベントだけに頼らず、IdP 側のログも見ます。CloudTrail の trail は、このセッションが作ったものではなく、既存の trail を読み取りだけで使いました。
- **IAM の信頼ポリシーで、Cognito のグループは条件に使えませんでした。** `<issuer>:cognito:groups` と `<issuer>:groups` を書くと、`create-role` が `MalformedPolicyDocument: Conditions must be prefaced by a vendor.` で拒否しました。OIDC プロバイダーの条件キーの既定は `amr`、`aud`、`email`、`oaud`、`sub` で、この測定は `sub` で絞りました。グループで絞る場合は、ユーザープールでグループごとにアプリクライアント（`aud`）を分ける設計が考えられますが、試していません。

#### POSIX メタデータ付きオブジェクトの取り込み

コピー元に `file-owner=1234`、`file-group=5678`、`file-permissions=0100640`、`file-mtime`（2020-01-02 03:04:05 UTC）を付けて取り込みました。

| 対象 | 結果 |
|---|---|
| NTFS、ワークグループ。`MetadataDirective` の既定（COPY）3/3、REPLACE（別の値）3/3 | 6/6 エラーなし。所有者は Access Point のユーザー（-1000）、DACL は Everyone の継承 1 行、更新時刻はコピーした時刻（2020-01-02 ではない） |
| NTFS、AD 参加。COPY 3/3、`PutObject`（`--metadata` 付き）3/3、REPLACE 1/1 | 同じ。所有者はドメインユーザー、更新時刻はコピーした時刻 |
| UNIX ボリューム（ワークグループの環境の対照）。COPY 3/3 | NFS で `uid=0`、`gid=2`、モード 644、更新時刻はコピーした時刻 |
| `HeadObject`（NTFS、UNIX の両方） | 渡したメタデータをそのまま返す。ファイルの実際の所有者は返さない |

**メタデータは保存されて `HeadObject` に出ますが、ファイルの所有者、ACL、更新時刻には適用されません。** NTFS と UNIX の両方で同じでした。メタデータの保存先は読んでいません。AD 参加の NTFS では、代替データストリームを調べて、メタデータ用のストリームはありませんでした（`::$DATA` だけ）。

UNIX ボリュームの 2026-11-30 の測定（NFS の `stat` が `0:1`、`644` のままで、取り込んだあとの NFS の `chown` と `chmod` は効く。[S3 Files と Access Points のコピー連携](../../data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md#属性の扱い)）と、この結果は同じ向きです。NTFS ボリュームでは、取り込んだあとに所有者を付け直す手段を測っていません（下の「測っていないこと」）。archive-verify-delete の `reapply.sh`（`chown` と `chmod` を NFS で実行する）は、NTFS の所有者と ACL を戻さないとスクリプト自身が書いています。ワークグループの環境で、取り込みのステートマシンを 1 回通しました（5 件がすべて取り込み後の検証に成功）。所有者は Access Point のユーザー、ACL は ACL を付けた親からの継承で、`reapply.sh` は実行していません。

#### 復元待ちの取り込みと承認の有効期間

**S3 Glacier Flexible Retrieval のオブジェクトを取り込むとき、実行が復元の完了を確認した時点で承認の有効期間が過ぎていると、復元の料金を払った後でコピーされません。** 有効期間が過ぎたかの判定に使われるのは、復元が終わった時刻ではなく、実行が完了を確認した時刻です。確認は `RestorePollMinutes` の間隔（既定 30 分）ごとなので、完了から最大 1 間隔遅れます。承認の有効期間（`ApprovalValidityHours`）が、復元の完了と実行の確認の間で切れる値は、測っていません。取り込みの経路は、[archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) の、バケットから Access Point へのコピー（承認、復元の待ち、コピー、読み戻し）です。2026-12-09（UTC）、ap-northeast-1、ONTAP 9.19.1P4D3、UNIX ボリューム（root の Access Point）で測りました。256 KiB のオブジェクト 5 つ（`GLACIER`）、取り出しの種類 `Standard`、`MapConcurrency=5`、復元の確認の間隔 30 分（既定）です。承認の有効期間だけを変えた 2 つの実行を、同時に始めました。

| 項目 | `ApprovalValidityHours=1` | `ApprovalValidityHours=24` |
|---|---|---|
| 復元の要求から完了まで | 3 時間 1 分 32 秒〜3 時間 11 分 | 3 時間 3 分 38 秒〜3 時間 8 分 54 秒 |
| 実行が完了に気づいた時刻 | 承認の 3 時間 30 分後（30 分間隔の 7 回目の確認） | 同じ |
| 結果 | 5/5 が `APPROVAL_EXPIRED`。コピーなし（`bytesCopied=0`、`outcome=COMPLETED_WITH_ERRORS`） | 5/5 が `INGEST_VERIFIED`（`outcome=COMPLETED`、`bytesCopied=1,310,720`） |

- **復元は 1 時間の設定でも終わりました。** 完了の確認が承認の 3 時間 30 分後で、有効期間の 1 時間を超えていたので、コピーされませんでした。復元の料金は発生しています。
- **復元の完了から実行が気づくまで、最大 28 分 34 秒かかりました。** 確認の間隔が 30 分のためです。
- **2026-12-08 の別の実行（5 件）でも、復元の完了は 3 時間 2 分〜3 時間 13 分で、今回と同じ範囲でした。**
- **この条件では、`Standard` の復元は 3 時間台でした。** 承認の有効期間は、復元の完了を確かめるまでの時間（この測定では承認から約 3 時間 30 分）より長く設定する必要があります。`Expedited` と `Bulk`、`MapConcurrency=1` の直列は、この節の測定では測っていません。
- **承認の有効期間は、次の式で見積もった時間より長くします。** (ファイル数 ÷ `MapConcurrency`、切り上げ) × 復元の所要 + `RestorePollMinutes`。`MapConcurrency=1` では、ファイル数 × 復元の所要になります（archive-verify-delete の README の確認表）。復元の所要には、AWS の記載を使います。通常の所要で、上限の保証ではありません。S3 Glacier Flexible Retrieval は `Standard` が 3〜5 時間、`Bulk` が 5〜12 時間、S3 Glacier Deep Archive は `Standard` が 12 時間以内、`Bulk` が 48 時間以内です（[Understanding archive retrieval options](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html)、2026-12-10 確認）。archive-verify-delete の既定は、取り込みの取り出しの種類（`tier`）が `Bulk`、`ApprovalValidityHours` が 24、`MapConcurrency` が 1 です（README）。この既定では、S3 Glacier Deep Archive の `Bulk`（48 時間以内）は 24 時間に収まりません。取り出しの種類を `Standard` に変えても、S3 Glacier Flexible Retrieval のファイルが 8 つあると仮定し、この測定の最大の 3 時間 11 分を直列で 8 回待つと約 25 時間で、24 時間を超えます（この 25 時間は測定ではなく、この節の値を使った算術です。式の単位は、復元の所要を時間、`RestorePollMinutes` を分から時間に換算して足します）。archive-verify-delete の README には、戻しの流れ（取り込みではありません）で `MapConcurrency` が 1 と 4 の復元待ちを測った記録があります（条件は README 側）。
- **期限切れになったら、有効期間を延ばして取り込みをやり直します。** 復元の料金は払った後です。`ApprovalValidityHours` は削除側の承認の有効期間と共有で、上げると、承認の後に実行を止めたときに承認済みの項目が有効なままの時間も延びます（README）。期限切れの項目は、結果の JSON の `approvalExpired` と、台帳の `notCopiedReason=APPROVAL_EXPIRED` に残ります。
- **NTFS ボリュームへの 1,000 件の取り込み。** 1 KiB のオブジェクト 1,000 件（ワークグループの CIFS サーバー、`MapConcurrency=4`）は、1,000/1,000 が `INGEST_VERIFIED` で、承認の 7 秒後から 10 分 2 秒で終わりました。1 回の測定です。

#### ドメインコントローラーに届かないときの `InvalidBucketState`

AD 参加の環境で、ディレクトリのコントローラー用セキュリティグループの入力規則 18 件を取り消し、約 2 分後（1 分 54 秒）に同じ 18 件を戻して、`HeadBucket`、`CopyObject`、`ListObjectsV2`、`PutObject` を約 22 秒ごとに繰り返しました（戻したあとの後半は 14 秒ごと）。**1 回の測定で、再現は確認していません。**

| 観測 | 今回（2026-12-09、ONTAP 9.19.1P4D3） | 既存の記録（[2026-12-06、9.19.1P4D1、2 回、約 1 分ごと](../../multiprotocol-identity/notes/ad-unreachable-s3-access-point-errors.md)） |
|---|---|---|
| 規則を取り消してから、データ操作が失敗し始めるまで | 65 秒後から `CopyObject` と `PutObject` が `InvalidBucketState`。20 秒後と 42 秒後は成功 | 約 3〜5 分後（それまでは成功し続けた） |
| `ListObjectsV2` | 110 秒後まで成功、134 秒後に初めて失敗 | 失敗した |
| `HeadBucket` | 成功と `409 Conflict` が交互 | 同じ |
| 規則を戻してから回復するまで | `CopyObject` の初成功は 316 秒後、`PutObject` は 294 秒後。そのあと間欠的に失敗し、最後の失敗は `CopyObject` と `PutObject` が 1,076 秒後（約 18 分）、`ListObjectsV2` が 1,350 秒後。戻したあとの 84 回のプローブで、`CopyObject` 21 回、`PutObject` 23 回、`ListObjectsV2` 21 回が失敗 | 5 分以内に回復（2 分後の 1 回の確認では、まだ失敗） |

- **条件つきで両方を残します。** 始まりは「65 秒から約 5 分」、戻りは「5 分以内から 18 分以上」の幅があり、どちらも観測した環境の値です。違いの原因は確かめていません。環境（ONTAP のパッチ、ディレクトリ）、プローブの間隔（約 1 分と約 22 秒）、取り消していた時間の長さ（既存の記録は分単位、今回は約 2 分）が違うので、どれが効いたかは言えません
- **戻したあとの ONTAP の DC の状態（05:04 と 05:13）。** `ms_ldap` が 2 台とも `unavailable`（測定の前は `undetermined`）、`ms_dc` が 1 台 `ok`、もう 1 台 `undetermined` でした。同じ時刻に Windows クライアントからは、389、636、445、88、53 が両方のドメインコントローラーへ届き、`nltest /dsgetdc` も成功しました。LDAP の `unavailable` が間欠的な失敗の原因かどうかは確かめていません（リセット操作は試していません）
- **失敗したときの CloudTrail の記録。** `InvalidBucketState` も `AccessDenied` と同じ形で `CopyObject` の記録に残ります（25 件）

#### 測っていないこと

| 項目 | 理由の分類 |
|---|---|
| NTFS ボリュームで、取り込んだあとに NFS から所有者を付け直したときの挙動 | 範囲外（書き込みの経路が NFS の root で、NTFS の所有者に及ぼす影響は別の問い） |
| 5 GiB を超えるファイルと Fargate の経路 | 範囲外（この測定の問いと無関係） |
| 1 MiB 以上のオブジェクトの `CopyObject`（1,000 件規模は NTFS で 1 KiB のオブジェクトを 1 回測った） | 範囲外（21 バイトと 1 KiB のオブジェクトだけ） |
| 復元の `Expedited` と `Bulk`、`MapConcurrency=1` の直列の取り込み | 時間（直列は 16 時間以上） |
| EVTX 形式の監査ログ、SACL を ONTAP の `vserver security file-directory ntfs sacl` で付ける経路 | 時間（XML 形式と、Windows 側と REST で付ける SACL だけ） |
| AD 参加の SVM と同じファイルシステムでの、ワークグループとの対比 | 予算（SVM ごとに別のファイルシステムを作った） |
| DC 到達不能の再測定と、`ms_ldap` の `unavailable` を解消する操作 | 時間（1 回きりの測定として扱う） |
| AD 参加の SVM の UNIX ボリューム（AD のユーザーを UnixUser にする場合を含む） | 範囲外（Linux クライアントがドメインに参加できなかった。NFS からの読み取りは、LDAP とローカルの UNIX ユーザーで測った） |
| LDAPS、STARTTLS、バインドありの LDAP、複数の LDAP サーバー、LDAP の応答の遅延 | 時間（平文の匿名で 1 台だけ） |
| LDAP の `ttl` が効く層の特定、キャッシュの強制削除 | 技術的に難しい（`fsxadmin` の REST に該当する API が見つからず、ONTAP の CLI は使っていない） |
| 32 分より長い LDAP の停止、FSx for ONTAP の `MISCONFIGURED` への遷移の間隔 | 時間（32 分の停止では遷移しなかった） |
| OIDC のグループによる絞り込み（アプリクライアントの分離）、トークンの有効期限が切れた後の挙動、Kerberos、SAML | 時間と範囲外（OIDC は Amazon Cognito の 1 構成だけ） |
| S3 Access Grants の grant の、ほかの指定の形 | 時間（試した 2 つの形が拒否された） |

> **設計に関する補足**: 取り込み先の親ディレクトリの ACL は、取り込まれるすべてのファイルが継承します。**ファイルごとの権限を取り込み時に指定する手段は、この測定ではありませんでした。** 取り込む先のディレクトリを用途ごとに分け、先に ACL を決めておく設計になります。

---

### 判断フロー

```mermaid
graph TD
    A[S3 AP 経由のアクセスを絞りたい] --> Q1{何を絞るか}

    Q1 -->|誰が使えるか| WHO[Layer 1<br/>明示的な拒否 + Condition<br/>aws:PrincipalArn]
    Q1 -->|どこから来たか| WHERE[Layer 1<br/>明示的な拒否 + Condition<br/>aws:SourceVpce]
    Q1 -->|どの組織か| ORG[Layer 1<br/>明示的な拒否 + Condition<br/>aws:PrincipalOrgID]
    Q1 -->|どのプレフィックスか| PFX[Layer 1<br/>明示的な拒否 + NotResource<br/>+ s3:prefix]
    Q1 -->|何ができるか| WHAT{対象 Action の権限を<br/>AP に固定する ID からも除くか}

    WHAT -->|除かない: Layer 1 で制御| ACT[Layer 1<br/>明示的な拒否に対象 Action を列挙]
    WHAT -->|除く: Layer 2 でも制御| ID[Layer 2<br/>その権限を持たない ID を<br/>AP に固定する]

    WHO --> CHK[Allow を狭くするだけでは絞れない]
    WHERE --> CHK
    ORG --> CHK
    PFX --> CHK
    ACT --> CHK
    ID --> NEWAP[用途ごとに AP を分ける<br/>ID は作成後に変更できない]

    CHK --> NP{NotPrincipal を使いたい}
    NP -->|使う| WARN["ロール ARN + セッション ARN<br/>+ アカウント ARN が全部必要<br/>セッション名は固定できない"]
    NP -->|使わない| OK[Condition で書く]
    WARN --> OK
```

図の内容は前節までの表と同じです。**絞る対象ごとに条件キーを選び、いずれの場合も `Allow` を狭くするだけで終わらせない**という 2 点に集約されます。「何ができるか」を確実に止めたい場合は、Layer 1 のポリシーではなく Layer 2 の ID で担保します。

**これは「何を書くか」を選ぶための図です。** 書いたポリシーが「どう判定されるか」の順序は
[S3 Access Point 経由のリクエストはどう判定されるか](../../../reference/decision-trees/access-point-authorization.md)
にあります。**症状から原因の段を逆引きしたい場合はそちらを先に見てください。**

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 対象 AP の現ポリシーを `get-access-point-policy` で退避する | 全置換で失う内容。**ポリシーが無い場合は `NoSuchAccessPointPolicy` が返るので、戻すときは `delete-access-point-policy` です** |
| 2 | ポリシーを付けずに `GetObject` する | AP ポリシーが必須でないこと |
| 3 | ロールだけを `Allow` して、別の主体で `GetObject` する | `Allow` を狭くしても絞り込みにならないこと |
| 4 | `Deny` + `Condition aws:PrincipalArn` を足して再実行する | 絞れるようになること |
| 5 | 通るはずの主体で必ず 1 回試す | **`Deny` が意図より広く効いていないこと** |
| 6 | 退避したポリシーを戻し、`get-access-point-policy` で差分を確認する | 元に戻ったこと |

**5 を省略しないでください。** `NotPrincipal` の挙動は、拒否されるべき主体が拒否されるところまでを見ると正しく見えます。**除外したはずの主体を試して初めて、例外が成立していないことが分かります。**

**ポリシーの反映には数秒かかります。** 適用の約 6 秒後には前のポリシーの判定が返り、10〜12 秒後には安定しました。**適用直後の 1 回だけを見ると、実際とは違う結論になります。** この検証でも一度それを踏み、再実行で気づきました。

既存アクセスポイントのポリシーは、次の読み取り専用コマンドで確認できます。

```bash
aws s3control get-access-point-policy --account-id <account-id> --name <access-point-name> --query Policy --output text
```

### 期待結果

```text
<access-point-policy-json-or-NoSuchAccessPointPolicy>
```

この確認で分かるのは現在のアクセスポイントポリシーの有無と内容だけです。ポリシーを変更せず、Layer 2 のファイル権限、認可の評価結果、削除可能性は証明しません。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| FSx for ONTAP S3 AP にバケットポリシーを設定する | バケットが無いので設定できません。アクセスポイントポリシーです |
| 同一アカウント所有が必須なので、別アカウントからは読めない | **読めます。** 同一アカウント所有は AP を作る側の制約です。AP ポリシーと呼び出し元の identity-based ポリシーの両方が許可すれば、別組織のアカウントからも通ります（実測） |
| AP ポリシーを付けないと誰もアクセスできない | identity-based ポリシーが許可していればアクセスできます |
| AP ポリシーの `Allow` に書いた範囲しか通らない | 同一アカウントでは結合で評価されます。絞るには明示的な拒否が必要です |
| `Allow` の `Action` に書いていない操作はできない | できます。`Action` を狭く書いても絞り込みになりません |
| `NotPrincipal` で例外を作れる | アカウント ARN の併記が必要で、ロールはセッション ARN も必要です。**セッション名を固定できない用途では使えません** |
| `aws:SecureTransport` で平文を止めている | その分岐に到達しません。HTTP は認可前にリダイレクトされます |
| ポリシーは 20 KB まで書けるので、手元の JSON が 20 KB 以内なら通る | 判定は正規化後です。**実測では 24,861 バイトで拒否されました** |
| あとで AP のファイルシステム ID を差し替えればよい | 変更 API がありません。AP の作り直しになります |
| AP を作り直せば元に戻る | 名前は再利用できますが、**エイリアスは変わります** |
| ポリシーを変えれば `NetworkOrigin` の制限も変えられる | 別の仕組みです。`NetworkOrigin` は作成後に変更できません |
| `Internet` origin の AP は S3 ゲートウェイエンドポイントからは到達しない | **到達します**（実測）。決めるのは origin の種別ではなく**呼び出し元サブネットのルーティング**です |
| ゲートウェイエンドポイントがあれば、オンプレミスからのアクセスも私設経路を通る | 通りません。**VPN / Direct Connect / Transit Gateway / ピア接続で VPC に入るトラフィックは経路制御されません。** インターフェイスエンドポイントが必要です |
| VPC エンドポイント経由のリクエストを `aws:SourceIp` で絞れる | 絞れません。**エンドポイント経由では `aws:SourceIp` が載りません。** `aws:VpcSourceIp` を使います（両者は相互排他） |
| AP ポリシーと identity-based を直せば経路は通る | VPC エンドポイントを経由する場合、**エンドポイントポリシーも許可している必要があります。** 既定は全許可なので、絞った環境だけで効きます |
| サービスロールが自動で作った権限はそのまま使える | S3 AP のエイリアスを**バケット形式の ARN** で参照している場合があり、`AccessDenied` になります。**アクセスポイント ARN 形式**に直します |
| 「読み取り専用の AP」なら書き込みは止まっている | **どの層で止めているかは名前から分かりません。** ポリシーの明示的な拒否か、ID のファイル権限か、別に確認します |
| ID を非 root にすれば読み取り専用になる | なりません。**その ID がボリュームに書き込み権限を持てば書けます。** 止まっていることを実際に確認してください |
| `AccessDenied` はポリシーを見れば分かる | 修飾のない `Access Denied` は **Layer 2**（ファイル権限）です。ポリシーを探しても原因はありません |
| AP ポリシーに `s3:` のアクションが 1 つも無ければ、ファイルには触れられない | 触れられます。**Layer 1 と Layer 2 は独立です。** identity-based ポリシーが許可し、AP の ID がファイル権限を持てば通ります |
| UNIX ID を使うには LDAP、Windows ID を使うには AD 参加が必要 | どちらも必須ではありません。**SVM のローカルユーザー、および workgroup モードのローカル Windows ユーザーで実測しました。** LDAP のユーザーも使えますが、`nsswitch` の `passwd` と `group` に `ldap` が要ります |
| LDAP サーバーが止まると、LDAP のユーザーの Access Point は使えなくなる | 32 分の停止で、`CopyObject` と `PutObject` の 96/96 が成功しました（1 回の測定）。止まっている間に初めて解決する名前は `FAILED` になります |
| OIDC でサインインしたユーザーの ID は、ONTAP の監査やファイルの所有者に残る | 残りません。CloudTrail のデータイベントの `webIdFederationData` にだけ残り、ファイル側は Access Point のユーザーです |
| UNIX ボリュームの監査に、Access Point の呼び出し元の名前が出る | 出ません。数値の uid と gid だけが記録されます |
| 監査ログを見れば呼び出し元の IAM プリンシパルが分かる | ONTAP 監査には AP に固定した ID が残ります。呼び出し元は、Access Point に構成した CloudTrail の S3 データイベントで確認します |
| 監査ログの `SubjectIP` で呼び出し元を追える | 追えません。AWS のサービス側アドレスで、**同一セッションの連続リクエストでも変わりました** |
| 取り込み（`CopyObject`）で作ったファイルは、`PutObject` と所有者や ACL が違う | 違いませんでした。所有者は Access Point のユーザー、ACL は親ディレクトリから継承され、ONTAP の監査の記録も同じ形です。コピー元のバケットの情報は CloudTrail の `x-amz-copy-source` にだけ残ります |
| AD 参加の SVM なら、ONTAP の監査に呼び出し元のユーザー名が出る | 出ません。SID はドメインユーザーのものですが、`SubjectUserName` は `Not Present` のままです（SMB の経路では解決されます） |
| SVM で監査を有効化すれば全ボリュームで記録される | UNIX スタイルで mode bits だけのボリュームは **0 件でした。** 監査 ACE が必要です |

---

### この記述の限界

- **クロスアカウントの実測は 1 組のアカウント間で 1 回です。** 相手は AWS Organizations の別組織に属するアカウントで、呼び出し元は IAM Identity Center 経由の管理者ロールでした。**組織関係やプリンシパルの型が違う組み合わせは試していません。**
- **Layer 1 の挙動は ONTAP のバージョンに依存しません。** アクセスポイントポリシーの評価は S3 と IAM 側の話です。**一方 Layer 2 と監査の挙動は ONTAP 側に属します。** 記録したバージョン（`9.18.1P3D1`）以外での再現性は確認していません。
- **`Deny` に `s3:*` を書いた場合のロックアウトは実測していません。** 復旧に AP の作り直しが必要になる可能性があるため、意図的に試していません。
- **Layer 1 のポリシー挙動を実測したボリュームは UNIX セキュリティスタイルのみです。** Layer 2 と監査は UNIX / NTFS の両方で測りましたが、**ポリシー評価の側を NTFS ボリュームで再測していません。** 変わることは想定していませんが、確認していません。
- **SLAG を付けると UNIX ID 経路が拒否された原因は未確認です。** 現象は両方向（追加で拒否、削除で復帰）で確認していますが、**理由は検証していません。** 2026-12-09 に NFSv4 の監査 ACE を付けた測定では拒否が出ず（9/9 成功）、ONTAP のバージョン、付け方、Access Point のユーザーのどれが違いを生んだかは確かめていません。
- **LDAP の測定は、OpenLDAP 1 台、平文の匿名、ONTAP 9.19.1P4D3、1 日分です。** LDAP 停止の 32 分の間に失敗がなかったことと、`uidNumber` の変更が反映されなかったことは、どちらも 1 回の観測です。キャッシュの機構は確かめていません。
- **OIDC の測定は、Amazon Cognito のユーザープール 1 構成です。** SAML、ロールの連鎖、ほかの IdP で `sub` が残るかは測っていません。CloudTrail は既存の trail を読み取りだけで使いました。失敗した引き受けの記録が出なかった理由は未確認です（OIDC の節）。
- **2026-08-18 の測定の Windows ID の経路は、workgroup モードのローカルユーザーです。** AD 参加済み SVM での監査記録の見え方は、2026-12-09 の別の測定で確かめました（`SubjectUserName` は解決されず `Not Present`。[取り込みの節](#取り込みcopyobjectで作ったファイルの所有者acl監査)）。**取り込みの節の測定は 1 日分、ファイルシステム 2 つ、ONTAP 9.19.1P4D3 です。**
- 監査の測定は **`file_operations` イベント、XML 形式**の 1 構成です。他のイベント種別やログ形式では記録されるフィールドが異なります。
- **VPC エンドポイントポリシーの層と、条件キーの可用性の表は AWS のドキュメント記載で、本ノートでは実測していません。** 実測したのは `aws:SourceVpce` が S3 ゲートウェイエンドポイント経由で埋まることだけです。
- **インターフェイスエンドポイント経由は測っていません。** ゲートウェイエンドポイント経由のみです。オンプレミスからの経路も測っていません。
- 実測は **1 リージョン（`ap-northeast-1`）、1 ファイルシステム**での結果です。

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| 二層認可モデル、Block Public Access が変更不可、`s3:PutAccessPointPolicy` が必要、作成時と変更時の設定経路 | [AWS: Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html) |
| **認可される層の一覧（origin チェック → VPC エンドポイントポリシー → AP ポリシー → identity-based → SCP）、同一アカウントはどちらか一方の許可で足りること、`Allow` だけでは絞れないこと、条件キーの可用性と相互排他、ゲートウェイエンドポイントは VPC 外から入るトラフィックを経路制御しないこと、VPC origin が `aws:SourceVpc` の明示的な拒否と同等に振る舞うこと** | [AWS: Configuring network access for Amazon S3 access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) |
| アクセスポイント ARN の形式（`arn:aws:s3:<region>:<account-id>:accesspoint/<name>`、オブジェクトは `/object/<key>`）、エイリアスの形式と変更不可 | [AWS: Referencing access points with ARNs, aliases, or virtual-hosted-style URIs](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/referencing-access-points-for-fsxn.html) |
| **自動作成されるサービスロールがバケット形式の ARN（`arn:aws:s3:::<alias>`）を使うために `AccessDenied` になること、アクセスポイント ARN 形式に直す必要があること** | [AWS: Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) |
| AP ポリシーは 20 KB、VPC 設定は作成後に変更不可、HTTPS のみ対応で HTTP はリダイレクト、10,000 AP / アカウント / リージョン | [AWS: Access points restrictions and limitations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-restrictions-limitations-naming-rules.html) |
| AP 作成時に指定するプロパティ、ボリュームに junction path が必要 | [AWS: Creating access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-access-points.html) |
| `CreateAndAttachS3AccessPoint` のパラメータと制約 | [AWS: CreateAndAttachS3AccessPointOntapConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateAndAttachS3AccessPointOntapConfiguration.html) |
| `FileSystemIdentity` が全ファイルアクセス要求の認可に使われ、UNIX または Windows ID を取ること | [AWS: OntapFileSystemIdentity](https://docs.aws.amazon.com/fsx/latest/APIReference/API_OntapFileSystemIdentity.html) |
| identity-based と resource-based ポリシーの同一アカウント評価 | [AWS: Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) |
| Access Point 経由のリクエストを CloudTrail の S3 データイベントとして記録できること、Amazon FSx ボリュームでは `AWS::FSx::Volume` がリソースとして記録されること | [Amazon S3: Monitoring and logging access points](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-monitoring-logging.html) |
| CloudFormation のプロパティ | [AWS: AWS::FSx::S3AccessPointAttachment](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-s3accesspointattachment.html) |
| ARN 形式、二層認可の整理、トラブルシュートの手がかり | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns の認可モデル](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/s3ap-authorization-model.md) |
| Windows ID は「AD 参加済みドメイン」の場合を記述（**本ノートの実測はこれより広い**） | [AWS: Troubleshooting access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) |
| ファイルアクセス監査の構成（イベント種別、ログ形式、転送） | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) |

---

### 関連ドキュメント

- [S3 Access Point 経由のリクエストはどう判定されるか](../../../reference/decision-trees/access-point-authorization.md) — **評価順序と、症状から落ちた段への逆引き。仕組みから読むならこちらが先**
- [Domain — セキュリティ・ガバナンス](../README.md) — このモジュールのハブ
- [S3 Access Point は全リクエストを 1 つの ID で認可する](../../data-utilization/notes/reaching-data-without-copies.md) — Layer 2 の仕組みを掘り下げたノート
- [FSx for ONTAP S3 AP は「S3 として使える」わけではない](../../data-utilization/notes/s3-access-point-constraints.md) — AP を作る前の前提条件
- [エンドユーザーがデータに届く経路は 4 つある](../../../playbooks/02-design/notes/how-end-users-reach-the-data.md#ブラウザ経路--3-層になる認可) — 認可の層の全体像
- [本番投入前レビュー](../../../playbooks/04-build/checklists/pre-production-review.md) — `NetworkOrigin` を含む不可逆な項目
- [上限値・クォータ](../../../reference/limits/) — ポリシーサイズとオブジェクトサイズの実測値
- [知見の分類ポリシー](../../../evidence-policy.md)

---

## Read next

[SMB ログオン監査 — 4624 は記録される](smb-logon-audit-event-coverage.md)
