---
title: ブロックプロトコルの選択肢は世代と HA ペア数で先に狭まる — 選ぶ前に決まっている
lifecycle: [design, assess, build]
domains: [block-storage, performance]
evidence: verified
verified_on: 2026-09-05
region: ap-northeast-1
ontap_version: 9.18.1P5
deployment_type: SINGLE_AZ_2
lang: ja
---

# ブロックプロトコルの選択肢は世代で先に狭まるか？

狭まります。世代・HA ペア数・ホスト OS の 3 条件が、選ぶ前に iSCSI か NVMe/TCP かを決めます。

<!-- lang-switcher:start -->
🌐 [日本語](protocol-choice-is-bounded-before-you-choose.md) | [English](../../../../en/domains/block-storage/notes/protocol-choice-is-bounded-before-you-choose.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->

## このノートで学べること

- iSCSI と NVMe/TCP の選択が世代（NVMe/TCP は第 2・第 3 世代のみ）・HA ペア数（6 組以下）・ホスト OS で先に狭まること
- 両者が同じ LIF を使い、NVMe/TCP のポート 4420 / 8009 が AWS のセキュリティグループ要件表に載っていないこと

## このノートが答えないこと

- iSCSI と NVMe/TCP の性能比較（含めない）
- 7 組目の HA ペア追加時に既存 LUN と接続がどうなるか（AWS ドキュメント未記載）

## 前提レベル

intermediate

## 本文

<a id="ブロックプロトコルの選択肢は世代と-ha-ペア数で先に狭まる"></a>

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — ブロックストレージ](../README.md)

---

### 結論

**iSCSI と NVMe/TCP のどちらを使うかは、選ぶ前に 3 つの条件で狭まっています。**

| 条件 | 効き方 |
|---|---|
| **世代** | **NVMe/TCP は第 2・第 3 世代のみ。** 第 1 世代では作り直し以外に道がありません。第 3 世代は AWS のユーザーガイドの記載で、このノートの検証は第 2 世代です |
| **HA ペア数** | **どちらも 6 組以下のファイルシステムがサポート対象。** 7 組目追加時の遷移動作は文書化されておらず、**足した HA ペアは削除できません** |
| **ホスト OS** | **Windows Server で NVMe/TCP は ONTAP 側で非対応です。** AWS に手順が無いのはその反映で、AWS 固有の制約ではありません（[NetApp KB](https://kb.netapp.com/on-prem/ontap/da/SAN/SAN-KBs/Does_NetApp_ONTAP_SAN_support_NVMe_TCP_with_Windows_Server)） |

**世代と HA ペア数は作成後に変えられません。** プロトコルの比較を始める前にここを確認してください。

そして **プロトコルを選んでも、使う LIF は同じです。** 検証環境の `iscsi_1` と `iscsi_2` は、どちらも `data_iscsi` と `data_nvme_tcp` の両方を service として持っていました。**ポートだけが違います（3260 と 4420）。**

**そのポートが落とし穴です。** AWS のセキュリティグループの要件表に **4420 は載っていません。** iSCSI 用に書いた規則では NVMe/TCP は通らず、失敗は接続拒否ではなくタイムアウトとして現れます。

> **区分**: `verified`（検証日 2026-09-05、`ap-northeast-1`、`SINGLE_AZ_2` 第 2 世代 1 HA ペア、ONTAP 9.18.1P5）— LIF の共有、サービスの既定状態、`os_type` の受理範囲、namespace の属性。
> 世代と HA ペアの制約、ポートの要件表の内容、Windows 手順の不在は AWS ドキュメントに基づく `documented` です。
> **性能の比較は含めません。** 自環境での確認手順は [自環境での確認手順](#自環境での確認手順) にあります。

---

### 列挙に現れないプロトコル

**AWS のドキュメントが列挙するブロックプロトコルは iSCSI と NVMe/TCP の 2 つです。**
[Accessing your FSx for ONTAP data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html) と
[How Amazon FSx for NetApp ONTAP works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-it-works-fsx-ontap.html)
のいずれも、この 2 つを挙げています（2026-09-08 に確認）。

**Fibre Channel はどちらの列挙にも現れません。** ただし「非対応」と明記した記述は見つけていません。
複数の列挙に不在であることと、明示的に否定されていることは別で、**前者を後者として引用すると、
出典にない主張になります。**

**読者にとっての帰結は同じです。** FC で接続する手段が文書化されていないので、既存の FC SAN を
そのまま延伸する構成は取れません。移行するなら iSCSI か NVMe/TCP になります。

---

### 世代と HA ペア数

| 条件 | iSCSI | NVMe/TCP |
|---|---|---|
| 第 1 世代（`SINGLE_AZ_1` / `MULTI_AZ_1`） | **使える** | **使えない** |
| 第 2 世代（`SINGLE_AZ_2` / `MULTI_AZ_2`） | 使える | **使える** |
| 第 3 世代（`SINGLE_AZ_3` / `MULTI_AZ_3`、記載のみで未検証） | 使える | 使える |
| HA ペア 1〜6 組 | 使える | 第 2・第 3 世代なら使える |
| HA ペア 7 組以上 | **非サポート** | **非サポート** |

**HA ペアを 7 組以上にできるのは第 2・第 3 世代の Single-AZ だけです。** つまり「ブロックを使いながらスケールアウトの上限まで伸ばす」ことはできません。**ブロックを使う構成の HA ペア上限は 6 組です。**

**足した HA ペアは削除できません。** ブロックが必要なら、6 組をファイルシステムの上限として設計します。デプロイタイプと世代の不可逆性は [デプロイタイプは一度しか決められない](../../../playbooks/02-design/notes/deployment-type-is-decided-once.md) にあります。

**7 組目の追加中または追加後に既存 LUN と接続がどうなるかは、AWS のドキュメントに記載がありません。** 「6 組以下のファイルシステムで利用可能」と書かれているだけです。**未記載を「無効になる」「消える」「残る」のいずれにも読み替えないでください。**

---

### LIF の共有とポートの差

検証環境の LIF は次のとおりでした。

| LIF | ノード | 持っている service |
|---|---|---|
| `iscsi_1` | -01 | **`data_iscsi` と `data_nvme_tcp`** |
| `iscsi_2` | -02 | **`data_iscsi` と `data_nvme_tcp`** |
| `nfs_smb_management_1` | -01 | `data_nfs`、`data_cifs` |

**ブロック用の LIF は 1 SVM に 2 本、ノードごとに 1 本です。** そして **この 2 本は SVM 単位です。** 2 つ目の SVM を作ると、そちらにも同じ名前の `iscsi_1` / `iscsi_2` ができました。**SVM を指定せずに LIF を数えると本数を誤ります。**

**ポートは分かれています。**

| ポート | 用途 | AWS のセキュリティグループ要件表 |
|---|---|---|
| 3260 | iSCSI | **載っています** |
| 4420 | NVMe/TCP のデータ | **載っていません** |
| 8009 | NVMe/TCP の discovery | **載っていません** |

**4420 は手順ページの出力例と re:Post の前提条件にだけ現れます。** 要件表だけを見てセキュリティグループを書くと、NVMe/TCP は通りません。**そして通らないときの症状はタイムアウトなので、規則ではなくホストの問題に見えます。**

> **必要なポートは、要件表ではなく使うプロトコルの手順ページから拾ってください。** [要件表](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limit-access-security-groups.html)は TCP 3260 までで、4420 と 8009 は手順ページと re:Post 側にあります（2026-09-05 確認）。**要件表を網羅リストとして使うと、NVMe/TCP はタイムアウトします。**

---

### サービスは既定で有効

**新規に作った SVM では、iSCSI サービスも NVMe サービスも既に有効でした。**

| サービス | 検証環境での状態 |
|---|---|
| iSCSI | `enabled=true`。target IQN も払い出されていました |
| NVMe | `enabled=true`。作成しようとすると「既に存在する」と返りました |

**AWS の手順が指示するのは namespace と subsystem の作成で、サービスの有効化ではありません。** サービスがないと思って作成 API を呼ぶと、エラーになります。

---

### iSCSI と NVMe/TCP のオブジェクトの対応

**構造は同じで、名前が違います。**

| iSCSI | NVMe/TCP |
|---|---|
| LUN | namespace |
| igroup | subsystem |
| initiator の IQN | host の NQN |
| LUN マップ | subsystem マップ |
| ポート 3260 | ポート 4420（discovery 8009） |
| ALUA | ANA |

**検証環境で作った namespace の属性です。**

| 項目 | 値 |
|---|---|
| サイズ | 20 GiB |
| ブロックサイズ | **4 KiB** |
| `used` | 0（作成直後） |
| 状態 | `online` |

**AWS のドキュメントは namespace について space reservation の推奨を書いていません。** LUN については `space-allocation` の有効化を推奨していますが、namespace には対応する記載がありません。

---

### 新しい Windows 向け `os_type` の不在

**AWS は「すべての Windows バージョンで `windows_2008` を使う」と指示しています。** これは慣習ではありませんでした。

`os_type` に `windows_2022` を指定して LUN を作ろうとすると、次のエラーになりました。

```text
"windows_2022" is an invalid value for field "os_type"
```

**ONTAP 9.18.1P5 に新しい Windows の値は存在しません。** Windows Server 2022 のホストに対しても `windows_2008` を使います。**この値はブロックのオフセットと性能のためのもので、OS のバージョンを表すラベルではありません。**

Linux 側は `linux` です。igroup の `os_type` は LUN の `os_type` とは別に指定し、Windows のホスト向けには `windows` を使いました（`windows_2008` ではありません）。**LUN と igroup で受け付ける値が違います。**

---

### Windows の NVMe/TCP

**先に結論を書きます。ONTAP は Windows Server との NVMe/TCP をサポートしていません。** NetApp の KB が明示しており、Windows のサポート範囲はネイティブ NVMe ディスク（JBOD）に限られるとされています。回避策として NVMe/FC が挙げられていますが、**FSx for ONTAP は FC を提供しないので、この回避策は使えません。** Windows Server Insider Builds でのプレビューはあるものの、コマンドラインのみ・マルチパス無しという制約付きです（[NetApp KB](https://kb.netapp.com/on-prem/ontap/da/SAN/SAN-KBs/Does_NetApp_ONTAP_SAN_support_NVMe_TCP_with_Windows_Server)、2026-09-05 に確認）。

**この KB は NetApp の `on-prem/` 名前空間に置かれています。** ホスト OS のサポート可否はプラットフォームに依存しない性質だと読めますが、**FSx for ONTAP を明示的に対象としているわけではありません。** 断定の強さはここまでにとどめてください。

**そして「AWS に手順が無いのは上流の非対応の反映だ」という因果は、この KB の記述ではなく当方の推論です。** KB はサポート状況を述べているだけです。**実務上の帰結は同じで、Windows で NVMe/TCP を使う計画は立てられません。** 実際、AWS がブロックの手順として列挙しているのは 3 つです。

- Provisioning iSCSI for Linux
- Provisioning iSCSI for Windows
- Provisioning NVMe/TCP for Linux

**`provision-nvme-windows.html` はサービス概要ページにリダイレクトされます。** かつて存在した URL のようですが、現在は本文が取得できません。

**これは「Windows で NVMe/TCP が使えない」という記載ではありません。** ドキュメントが沈黙している状態です。**未記載を非対応と書き換えないでください。** ただし **手順がないものを本番の前提にはできません。** Windows ホストが含まれるなら iSCSI を選ぶのが現実的です。

---

### Linux 側のカーネル構成という前提

**Amazon Linux 2023 では NVMe/TCP のネイティブ multipath が有効になっていませんでした。** カーネル `6.18.44-99.149.amzn2023.x86_64` は `CONFIG_NVME_MULTIPATH is not set` で、**同じ namespace が 2 つのブロックデバイスとして見えました。**

**AWS の手順は RHEL 9.3 を前提にしています。** 詳細と観測結果は [パスはフェイルオーバーの仕組みそのもの](paths-are-the-failover-mechanism.md#nvmetcp-のパスがカーネル構成に依存すること) にあります。

**プロトコル選択の観点では、こう読んでください。** NVMe/TCP を選ぶなら、**ホストのカーネルで multipath が有効かどうかが、世代や HA ペア数と同じ重みの前提条件になります。**

---

### 判断フロー

```mermaid
graph TD
    S[ブロックで提供する] --> G{既存のファイルシステムか}
    G -->|新規| G2{NVMe-TCP を使いたいか}
    G2 -->|使いたい| SEL2["第 2 世代を選ぶ"]
    G2 -->|iSCSI で足りる| SELANY["世代は他の条件で決める"]
    G -->|既存の第 1 世代| ONLY["iSCSI のみ<br/>NVMe-TCP には作り直しが必要"]

    SEL2 --> HA{HA ペアを 7 組以上に<br/>増やす計画があるか}
    SELANY --> HA
    ONLY --> HA
    HA -->|ある| STOP["ブロックは使えません<br/>6 組を上限に設計し直す"]
    HA -->|ない| OS{ホスト OS に<br/>Windows が含まれるか}

    OS -->|含まれる| WIN["Windows は iSCSI<br/>NVMe-TCP の手順が未文書"]
    OS -->|Linux のみ| K{カーネルで<br/>CONFIG_NVME_MULTIPATH が<br/>有効か}
    K -->|有効| NVME["NVMe-TCP が選択肢に入る"]
    K -->|無効| K2["有効なカーネルに変えるか<br/>iSCSI を選ぶ"]

    WIN --> SG
    NVME --> SG
    K2 --> SG
    SG[選択したプロトコルの<br/>セキュリティグループ規則]
    SG --> SG1["iSCSI: 3260"]
    SG --> SG2["NVMe-TCP: 4420 と 8009<br/>要件表に載っていない"]
```

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| プロトコルは後から変えられる | **NVMe/TCP には第 2 世代以降が必要**で、第 1 世代なら作り直しです |
| NVMe/TCP は iSCSI の上位互換なのでいつでも選べる | 世代・HA ペア数・ホストのカーネル・Windows 手順の不在という 4 つの前提があります |
| iSCSI と NVMe/TCP は別の LIF を使う | **同じ LIF が両方の service を持っています** |
| iSCSI 用のセキュリティグループがあれば NVMe/TCP も通る | **ポートが違い、4420 は AWS の要件表に載っていません** |
| iSCSI サービスを有効化する手順が必要 | **新規 SVM で既に有効でした。** NVMe サービスも同様です |
| Windows Server 2022 なら `os_type` に新しい値がある | **`windows_2022` は拒否されました。** `windows_2008` を使います |
| LUN と igroup の `os_type` は同じ値 | LUN は `windows_2008`、igroup は `windows` でした |
| Windows で NVMe/TCP は使えない | **ドキュメントが沈黙しているだけです。** ただし手順がないものは本番の前提にできません |
| HA ペアを増やしてブロックの帯域を伸ばせる | **ブロック構成は 6 組以下だけがサポート対象です。** 7 組目追加時の遷移動作は文書化されていません |
| 7 組目の追加中も既存 LUN の接続は維持される | **記載がありません。** 未記載を遷移動作へ読み替えないでください |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.18.1P5 |
| リージョン | `ap-northeast-1` |
| デプロイタイプ | `SINGLE_AZ_2`（第 2 世代、1 HA ペア） |
| スループットキャパシティ | 384 MBps |
| Linux クライアント | Amazon Linux 2023、kernel 6.18.44-99.149.amzn2023.x86_64 |
| Windows クライアント | Windows Server 2022 Datacenter |
| 検証日 | 2026-09-05 |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を保証するものではありません。**`os_type` の受理範囲は ONTAP バージョンに依存します。**

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| iSCSI が HA ペア 6 組以下、NVMe/TCP が第 2・第 3 世代かつ 6 組以下であること。SVM のエンドポイントが `Nfs` / `Smb` / `Iscsi` / `Nvme` / `Management` の 5 種であること | [AWS: Accessing your FSx for ONTAP data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/supported-fsx-clients.html) |
| 6 組以下がブロックプロトコルのサポート範囲であること、追加した HA ペアが削除できないこと。7 組目追加時の既存 LUN と接続の遷移動作は未記載 | [AWS: Adding HA pairs](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/adding-HA-pairs.html) |
| デプロイタイプと世代が作成後に変更できないこと、世代ごとのスループット選択肢 | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| `os_type` に `windows_2008` を使うこと、`space-allocation` の推奨、LUN 最大 128 TB | [AWS: Creating an iSCSI LUN](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-iscsi-lun.html) |
| NVMe/TCP の namespace → subsystem → map → host NQN の順序、ポート 4420 と discovery 8009、前提クライアントが RHEL 9.3 であること、`iscsi_1` が iSCSI と NVMe/TCP の両方に使われること | [AWS: Provisioning NVMe/TCP for Linux](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/provision-nvme-linux.html) |
| セキュリティグループの受信規則の一覧に 3260 が含まれ、4420 と 8009 が含まれないこと | [AWS: Security groups](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limit-access-security-groups.html) |
| NVMe/TCP に TCP 4420 の双方向開放と第 2 世代・6 HA ペア以下が必要であること | [AWS re:Post: Use NVMe/TCP to mount FSx for ONTAP on Linux](https://repost.aws/knowledge-center/ec2-mount-fsx-ontap-nvme-tcp) |
| NVMe/TCP が iSCSI に比べ MPIO の構成を単純にすること、2024-07 の追加 | [AWS: FSx for ONTAP supports NVMe-over-TCP](https://aws.amazon.com/about-aws/whats-new/2024/07/amazon-fsx-netapp-ontap-nvme-over-tcp) |
| ONTAP が iSCSI で ALUA、NVMe で ANA を使うこと | [NetApp: Multipathing](https://docs.netapp.com/us-en/ontap/san-config/host-support-multipathing-concept.html) |

---

### 関連ドキュメント

- [Domain — ブロックストレージ](../README.md) — このモジュールのハブ
- [ブロックプロトコルとレイアウトの決定木](../../../reference/decision-trees/block-protocol-and-layout.md) — この判断を 1 枚にしたもの
- [パスはフェイルオーバーの仕組みそのもの](paths-are-the-failover-mechanism.md) — LIF 本数とパス数、AL2023 の NVMe multipath
- [LUN と igroup は AWS の API の外側にある](block-objects-are-outside-the-aws-api.md) — ポートと制御面の境界
- [デプロイタイプは一度しか決められない](../../../playbooks/02-design/notes/deployment-type-is-decided-once.md) — 世代と HA ペアの不可逆性
- [共有ブロックが設計を変える条件](when-shared-block-changes-the-design.md) — そもそもブロックにするかの判断
- [ブロックストレージ横断リソースマップ](../../../reference/block-storage-resource-map.md) — 一次情報の索引
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — ブロックストレージ](../README.md)

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 世代と HA ペア数を確認する | **NVMe/TCP が選べるか** |
| 2 | HA ペアを 7 組以上に増やす計画があるかを関係者と確認する | **計画があるならブロックは使えません** |
| 3 | ホスト OS の一覧を作り、Windows が含まれるかを確認する | NVMe/TCP を選べる範囲 |
| 4 | Linux ホストで `grep CONFIG_NVME_MULTIPATH /boot/config-$(uname -r)` | **NVMe/TCP で multipath が成立するか** |
| 5 | `network interface show -vserver <svm> -fields service-policy,address` で LIF と service を確認する | **iSCSI と NVMe/TCP が同じ LIF を使うこと** |
| 6 | セキュリティグループの受信規則に 3260 と、NVMe/TCP を使うなら 4420 があるかを確認する | **要件表に 4420 がないため、iSCSI 用の規則では通りません** |
| 7 | `vserver iscsi show` と `vserver nvme show` でサービスの状態を確認する | **既に有効なので作成する必要はありません** |
| 8 | 検証環境で `os_type` に新しい Windows の値を指定して LUN 作成を試す | **拒否されることの確認。`windows_2008` を使う根拠** |

手順 8 は**検証環境で行ってください。** 失敗する API 呼び出しを本番で試す操作です。

手順 1 の世代と HA ペア数は、次の読み取り専用コマンドで確認できます。

```bash
aws fsx describe-file-systems \
  --query 'FileSystems[].OntapConfiguration.[DeploymentType,HAPairs]'
```

### 期待結果

```text
DeploymentType が SINGLE_AZ_2 / MULTI_AZ_2 なら第 2 世代で NVMe/TCP が選べる。
HAPairs が 6 を超える計画があるならブロックは使えない（世代と HA ペア数は作成後に変えられない）
```

このコマンドはファイルシステムの構成を読むだけで、世代にも HA ペアにも変更を加えません。

## Read next

[LUN の並べ方が決めているのは何か？](lun-layout-decides-recovery-granularity.md)
