---
title: Azure NetApp Files が同じファイルデータに用意する 3 つの入口と、Amazon FSx for NetApp ONTAP で対応する機能
lifecycle: [assess, design]
domains: [data-utilization]
evidence: documented
source: https://learn.microsoft.com/en-us/azure/azure-netapp-files/object-rest-api-introduction
lang: ja
---

# Azure NetApp Files の 3 つの入口と FSx for ONTAP の対応する機能

Azure NetApp Files（ANF）は、同じファイルデータに、オブジェクト、キャッシュ、Blob の 3 つの入口を用意しています。Amazon FSx for NetApp ONTAP（FSx for ONTAP）では、S3 Access Points と FlexCache が近い役割を持ちます。違いは、設計の前提と制約にあります。

## このノートで学べること

- ANF の Object REST API、キャッシュボリューム、Blob access points が、それぞれ何を入口にし、何を条件にするか（Microsoft Learn の 2026-12-22 時点の記載）
- 3 つの入口に、FSx for ONTAP の S3 Access Points と FlexCache のどれが近いか。何が対応せず、何が比べられないか
- Microsoft Fabric と Foundry IQ からデータを読むとき、一次情報の記載が読み取れる範囲

## このノートが答えないこと

- ANF での実機の挙動。**このリポジトリは ANF で何も測っていません**（性能、遅延、整合、認可の実挙動）
- FSx for ONTAP の S3 Access Points を OneLake ショートカットや Foundry IQ から読めるか。このリポジトリは扱っていません
- どちらのサービスを選ぶべきか。データの所在と読む側のサービスで決まる設計の選択で、優劣の話ではありません

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)

---

### 結論

ANF は、1 つのボリュームのデータを、NFS / SMB と並べて 3 通りの入口から読ませられます。

1. **Object REST API のバケット。** ボリューム内のディレクトリを S3 互換のバケットとして見せます。OneLake ショートカットは、このバケットを読む利用先の 1 つです。
2. **キャッシュボリューム。** オンプレミスなどの ONTAP ボリュームを Origin とし、Azure に読み取りの近いキャッシュを置きます。
3. **Blob access points。** ANF のバケットを、ストレージアカウントの読み取り専用コンテナーとして見せます。

FSx for ONTAP の側では、1 は S3 Access Points、2 は FlexCache が近い機能です。3 に対応する機能は、このリポジトリの資料にありません。

> **Evidence**: `documented`。記載は Microsoft Learn と、このリポジトリの既存ノートによります。Microsoft Learn は 2026-12-22（日本時間）に全文を読みました（[参照した一次情報](#参照した一次情報)）。**ANF での実機の確認は、このリポジトリにありません。** ページは更新されるため、設計の根拠にする前に最新の記載を読んでください。

---

### ANF の 3 つの入口

| 入口 | 見え方 | 認可 | 2026-12-22 時点の状態と主な条件 |
|---|---|---|---|
| **Object REST API のバケット** | ボリューム内のディレクトリ（ボリュームのルートも可）が S3 互換のバケット。ファイルがオブジェクト | アクセスキーで認証し、バケットに設定した ID（NFS は UID / GID、SMB はユーザーアカウント）で、既存の NTFS ACL と UNIX のパーミッションを評価する。バケットの権限は読み取り専用か読み書きかを選べる | 2026-05 に GA。Key Vault での証明書と資格情報の管理は preview。空のボリュームと、キャッシュボリュームには作れない。証明書の有効期限の管理は利用者の責任 |
| **キャッシュボリューム** | 外部の ONTAP ボリュームの、頻繁に読まれるデータだけを持つ ANF 側のボリューム。NFS、SMB、dual-protocol | Origin のセキュリティ形式とパーミッションを継承する | 2026-05 に GA。REST API でだけ作成できる。Origin の ONTAP は 9.15.1 以降。ピアリングに TCP 11104 / 11105 と HTTPS、ICMP を双方向で許可する。バケット、スナップショットポリシー、バックアップなどは使えない |
| **Blob access points** | 外部のデータソースを、ストレージアカウントの読み取り専用コンテナーとして見せる。読み取りのたびにデータソースから取得し、キャッシュしない | Azure RBAC など、Blob Storage の認可 | 公開接続は Japan East で GA、ほかの 5 リージョンで preview。Private 接続は対応する全リージョンで preview。Blob の API は List Blobs、Get Blob Properties、Get Blob だけ |

#### Object REST API のバケットと OneLake ショートカット

**バケットは、ボリュームのデータを複製せず、ディレクトリの対応表として見せます。** Microsoft Learn は、バケットの権限と、ファイルシステム側の ID は別物だと書いています。

> Object REST API does not bypass or replace existing NAS access controls.

そのため、バケット経由で読める範囲は、バケットに設定した ID が、NFS / SMB の権限で読める範囲に収まります。バケットを読み取り専用にするのは、バケットの権限の設定です。サービスとして書き込めない、という意味ではありません。

OneLake からは、S3 互換のショートカットで、このバケットを読みます。Microsoft Learn の手順は、バケットのエンドポイントに届く VM にオンプレミスのデータゲートウェイを置くことを前提にしています。ゲートウェイの運用（更新、冗長化）は利用者の仕事になります。

**Foundry IQ から読む場合は、権限の扱いに範囲があります。** Foundry IQ（Azure AI Search）は、OneLake を知識ソースにできます。一方、OneLake の知識ソースのページは、ショートカットの取り込みと、権限を保った検索は別で、権限を保った検索は、preview の間、ショートカット由来の内容を除くと書いています。ANF のデータは OneLake ではショートカットとして見えるため、利用者ごとの権限で検索結果を絞る機能が ANF のデータに使えるかは、この記載からは確認できません。

#### キャッシュボリューム

**キャッシュボリュームは、ONTAP の FlexCache の技術を使い、Origin を外部の ONTAP に置きます。** 構成手順のページは、Origin の例として、オンプレミスの ONTAP、Cloud Volumes ONTAP、そして Amazon FSx for NetApp という表記を挙げています。FSx for ONTAP を Origin にする構成は、Microsoft Learn には記載がありますが、AWS のドキュメントが挙げる FlexCache の構成には含まれません（[クロスクラウドのノート](cross-cloud-analytics-without-extra-copies.md#他クラウドの-ontap-サービスとの-flexcache-の記載)）。

要件の主な点は次のとおりです。

| 項目 | 記載 |
|---|---|
| 作成 | REST API でだけ。ピアの承認に時間制限があり、クラスターピアは 30 分、SVM ピアは 12 分。過ぎると作り直し |
| 配置 | 可用性ゾーンへのデプロイが必須。委任サブネットに空き IP が 7 つ以上 |
| write-back | Origin が ONTAP 9.17.1P8 以降、9.18.1P3 以降、または 9.19.1 以降。Origin のノードに RAM 128 GB と 20 CPU 以上。Origin の使用率は 80% 未満 |
| 使えない機能 | S3 バケット、バックアップ、スナップショットポリシー、ランサムウェア対策、cool access、リージョン間レプリケーションなど |

2026-12 の What's new に、逆向きの機能として、ANF のボリュームを Origin にし、外部の ONTAP に FlexCache を置く cache origin volumes が preview として載っています。外部のキャッシュの置き場所は「オンプレミスを含む外部の ONTAP クラスター」と書かれ、FSx for ONTAP の名指しはありません。このノートでは概要のページだけを読みました。

#### Blob access points

**Blob access points は、ANF のバケットを入口にして、Blob Storage の API で読ませる機能です。** データソースに求める条件は、HTTPS の S3 互換エンドポイント、SigV4 署名、`ListObjectsV2`、`HeadObject`、`GetObject` です。2026-12-22 時点のデータソースの一覧は ANF、Qumulo、Nasuni、Commvault の 4 つで、FSx for ONTAP は含まれません。

接続の方式によって、前提が変わります。

| 接続 | 状態 | 前提 |
|---|---|---|
| 公開（インターネット経由） | Japan East で GA。Australia East、Canada Central、North Europe、South Central US、UK South で preview | データソースのエンドポイントが、インターネットから届く |
| Private（Private Link 経由） | 対応する全リージョンで preview | Private Link service、その Direct Connect（preview）、または TCP/TLS プロキシの Application Gateway を、データソースの前に置く。ストレージアカウントと同じリージョン |

構成が有効な時間ごとのアクセス料金と、Blob の操作料金がかかります。Azure Portal の画面は、Japan East だけで使えます。ほかのリージョンは REST API を使います。

---

### FSx for ONTAP で対応する機能

| ANF の入口 | FSx for ONTAP で近い機能 | 似ている点 | 違う点 |
|---|---|---|---|
| Object REST API のバケット | S3 Access Points（[制約](s3-access-point-constraints.md)、[認可の 2 層](../../security-governance/notes/access-point-authorization-layers.md)） | ボリュームのデータを複製せず、S3 API で読ませる。S3 側の認可とは別に、ファイルシステム側の ID と権限でも評価する | S3 Access Points は ONTAP 9.17.1 以降、同一アカウントと同一リージョンで作る。ファイルシステム当たりのボリューム数の上限が下がる。S3 Event Notifications は使えない。ANF のバケットは、空のボリュームと、キャッシュボリュームに作れない |
| OneLake ショートカット（ANF のバケットを読む） | このリポジトリに対応する資料がない | なし | FSx for ONTAP の S3 Access Points を OneLake から読む構成は扱っていません |
| キャッシュボリューム | FlexCache（[機構と条件](reaching-data-without-copies.md#flexcache-が効く条件)） | Origin の一部を、遠い側に置くキャッシュとして読ませる。キャッシュ側は NFS / SMB で読む | AWS のドキュメントが挙げる FlexCache の構成は 3 つで、オンプレミス ↔ FSx for ONTAP と、FSx for ONTAP 同士。FlexCache のキャッシュボリュームに S3 Access Points は付けられない |
| Blob access points | このリポジトリに対応する資料がない | なし | 読み取り専用の S3 API で、複製せずに読ませたい場合は、SnapMirror の宛先に S3 Access Points を付ける方法がある（[宛先を S3 で読む](serving-a-replication-destination-over-s3.md)）。入口の形は別物 |

#### 比べられないこと

**測定した値があるのは、FSx for ONTAP の側だけです。** ANF では、このリポジトリは何も測っていません（ANF は未測定）。FlexCache の実機の測定は、FSx for ONTAP を Origin とし、Google Cloud NetApp Volumes を Cache とする向きに 1 日 1 回ずつ 3 日と、Google Cloud NetApp Volumes を Origin とする NFS が 1 回あります（[別リポジトリの測定記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/0b56e2fd9ed7f4d86efcad8947be5d00d35fc4a2/docs/ja/verification/flexcache-gcnv-data-path.md)。結論の文は「Origin への書き込みが Cache で、NFS と SMB のどちらでも数十 ms で見えました」）。**ANF のキャッシュボリュームには、この値を当てはめられません。** 相手のサービスも、方向も、経路も違います。

---

### 選び方

どちらの機能を選ぶかは、データの所在と、読む側のサービスで決まります。表の行は、選ぶ条件の例です。

| 状況 | 検討する機能 |
|---|---|
| データが ANF にあり、読む側が Fabric（OneLake）や Foundry IQ | ANF の Object REST API のバケットと OneLake ショートカット |
| データが ANF にあり、読む側が Blob Storage の API を前提にしたサービス | ANF の Blob access points |
| オンプレミスの ONTAP のデータを、Azure の計算資源から近くで読みたい | ANF のキャッシュボリューム |
| データが FSx for ONTAP にあり、読む側が AWS のサービスやアプリケーション | FSx for ONTAP の S3 Access Points |
| オンプレミスの ONTAP のデータを、AWS の計算資源から近くで読みたい | FSx for ONTAP を Cache にする FlexCache |
| 2 つのクラウドの ONTAP サービスをまたぐ | [クロスクラウドのノート](cross-cloud-analytics-without-extra-copies.md)で、向きごとの記載と測定の範囲を確認する |

**どちらにも固有の手間があります。** ANF のバケットは、証明書の管理とデータゲートウェイの運用が要り、キャッシュボリュームには使えません。FSx for ONTAP の S3 Access Points は、ONTAP のバージョンとアカウント、リージョンの条件があり、S3 と完全には同じ挙動になりません。コピーを持つ構成も選択肢です。Qiita の記事（Azure NetApp Files の構成案、[URL](https://qiita.com/komiyasa/items/960a7c9f1d854fb6b989)）は、Office 文書のように、すでに別の場所にあるデータはその場所から取り込み、業務アプリケーションが日々読み書きする大容量のデータはコピーしない、という使い分けを述べています。この見方は記事の見解で、このリポジトリが確認した事実ではありません。

---

### 参照した一次情報

**以下は 2026-12-22（日本時間）に全文を読んだページです。**

| ページ | この項で使った記載 |
|---|---|
| [Understand Azure NetApp Files object REST API](https://learn.microsoft.com/en-us/azure/azure-netapp-files/object-rest-api-introduction) | バケット、認可、読み取り専用か読み書きか、空のボリューム、キャッシュボリュームの除外、証明書 |
| [Connect OneLake to an Azure NetApp Files volume using object REST API](https://learn.microsoft.com/en-us/azure/azure-netapp-files/object-rest-api-onelake) | データゲートウェイの前提 |
| [What's new in Azure NetApp Files](https://learn.microsoft.com/en-us/azure/azure-netapp-files/whats-new) | Object REST API とキャッシュボリュームの GA（2026-05）、Key Vault の preview、cache origin volumes の preview（2026-12） |
| [Understand cache volumes](https://learn.microsoft.com/en-us/azure/azure-netapp-files/cache-volumes) | キャッシュの仕組み、write-back の位置づけ |
| [Requirements and considerations for cache volumes](https://learn.microsoft.com/en-us/azure/azure-netapp-files/cache-requirements) | ONTAP 9.15.1、write-back の条件、使えない機能 |
| [Configure a cache volume](https://learn.microsoft.com/en-us/azure/azure-netapp-files/configure-cache-volumes) | Origin の例、ポート、ピアの時間制限 |
| [Understand cache origin volumes](https://learn.microsoft.com/en-us/azure/azure-netapp-files/cache-origin-volumes) | ANF を Origin にする向き（preview） |
| [Blob access points overview](https://learn.microsoft.com/en-us/azure/storage/blobs/blob-access-points-overview) | 読み取り専用、キャッシュなし、接続方式の状態、リージョン、料金 |
| [Data source requirements for blob access points](https://learn.microsoft.com/en-us/azure/storage/blobs/blob-access-points-data-sources) | データソースの一覧と、S3 互換エンドポイントの条件 |
| [Connect blob access points privately (preview)](https://learn.microsoft.com/en-us/azure/storage/blobs/blob-access-points-private-connectivity) | Private Link service、Direct Connect、Application Gateway |
| [What is Foundry IQ?](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/what-is-foundry-iq) | OneLake を知識ソースにできること |
| [Create an indexed OneLake knowledge source](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-onelake) | 権限を保った検索がショートカット由来の内容を除くこと（preview） |
| [OneLake shortcuts](https://learn.microsoft.com/en-us/fabric/onelake/onelake-shortcuts) | S3 互換ショートカット、ゲートウェイ経由のショートカット、ショートカットのキャッシュ |

外部の参考（一次情報ではありません）: Qiita の記事（Azure NetApp Files の構成案、2026-11-27 時点の情報）。構成の見取り図として読み、各記載は上の一次情報で確認しました。記事が一次情報に書かれていない事柄を述べている箇所は、このノートに入れていません。

---

### 関連ドキュメント

- [Domain — データ活用](../README.md) — このモジュールのハブ
- [クロスクラウド分析でコピーを増やさない](cross-cloud-analytics-without-extra-copies.md) — 他クラウドの ONTAP サービスとの FlexCache の、向きごとの記載と測定の範囲
- [S3 Access Points は S3 として使えるか](s3-access-point-constraints.md) — 前提条件と S3 との差分
- [コピーを増やさずにデータへ届く](reaching-data-without-copies.md) — SnapMirror / FlexCache / FlexClone の機構
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — データ活用](../README.md)
