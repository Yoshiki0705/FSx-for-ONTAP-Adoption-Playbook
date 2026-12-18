---
title: GCP と Amazon FSx for NetApp ONTAP のピアリングとレプリケーション未解決項目
lifecycle: [design, migrate, build]
domains: [data-protection, security-governance]
evidence: documented
source: https://cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview
lang: ja
---

# GCP と Amazon FSx for NetApp ONTAP のピアリングとレプリケーション未解決項目

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

## 結論

この文書は、Google Cloud NetApp Volumes と Amazon FSx for NetApp ONTAP のクラスターピアリング、SVM ピアリング、SnapMirror、Break、Reverse Resync について、公開手順として確定できていない項目を記録します。ここにある操作は、一次資料と実環境の証拠が揃うまで実行可能なコマンドとして扱いません。

FlexCache のうち、FSx for ONTAP を Origin、GCNV（ONTAP モード）を Cache とする向きは、別リポジトリ S3-Burst-on-ONTAP-Files に、1 回の実機の測定記録があります（[FlexCache の測定結果](#flexcache-の測定結果)）。GCNV を Origin とする向き、SnapMirror、Reverse Resync は、実機の記録がなく open です。クラスターピアリングと SVM ピアリングの公開手順も、この文書では確定していません。

## はじめかた

| 段階 | 目的 | 主な担当 | 必要な証拠 | 停止条件 |
|---|---|---|---|---|
| 1 | 対象と方向の確定 | GCP / AWS 担当 | source/destination の記録した値 | 方向が一致しなければ停止 |
| 2 | Provider interface の確定 | GCP / AWS 担当 | API/CLI の公式仕様 | interface が不明なら open |
| 3 | Peer state の双方向確認 | GCP / AWS 担当 | 両側の fresh read | 片側だけなら停止 |
| 4 | Replication state の確認 | ストレージ担当 | source/destination/role/state | state が矛盾すれば停止 |
| 5 | Sample data の確認 | GCP Linux 担当 | private run record | 証拠不足なら open |

## 対象トポロジー

| 役割 | Provider | Resource | Direction | 状態 |
|---|---|---|---|---|
| Cluster source | FSx for ONTAP または GCNV | `<source-cluster>` | source | 非公開の記録で確定が必要 |
| SVM source | FSx for ONTAP または GCNV | `<source-svm>` | source | 非公開の記録で確定が必要 |
| SnapMirror source volume | FSx for ONTAP | `<snapmirror-source-volume>` | FSx for ONTAP → GCNV | 手順の対象候補 |
| GCNV destination volume | GCNV | `<gcnv-destination-volume>` | destination | provider API の照合が必要 |
| Reverse destination | FSx for ONTAP | `<reverse-destination-volume>` | GCNV → FSx for ONTAP | DP/read-only の確認が必要 |
| FlexCache origin volume | `<provider>` | `<origin-svm>:<origin-volume>` | origin | 方向と volume type を非公開の記録で確定する。GCNV が origin になれるのは ONTAP-mode のみ |
| FlexCache cache volume | `<provider>` | `<cache-svm>:<cache-volume>` | cache | GCNV 側の作成 interface は公開資料にある。identity と owner は非公開の記録で確定が必要 |

この表の値を、既存の実リソース名から推測して埋めてはいけません。非公開の記録と provider の read-only response で一致を確認します。

## クラスターピアリング

> **Status: open**
>
> GCNV 側の initiate interface、FSx for ONTAP 側の acceptance interface、generated ONTAP command、passphrase の受け渡し、expiry の判定を、この文書の公開手順として確定していません。これらを確定するには、現在の Google Cloud NetApp Volumes の公開 API/CLI 仕様、FSx for ONTAP の ONTAP CLI/REST 仕様、実際の response record が必要です。

必要な解決入力

- GCNV replication resource の完全な resource name。
- API method、request body、非同期 Operation の完了判定。
- `hybridPeeringDetails` 相当の response fields。
- generated command の正確な syntax と passphrase prompt。
- FSx for ONTAP 側で実行する actor、selector、pre-state、post-state。
- 両クラスタで同じ peer identity、intercluster address、availability、authentication を確認する方法。

以下は**実行コマンドではありません**。不足している入力を整理する非実行テンプレートです。

```text
GCNV replication resource: <resource-name>
GCNV method: <documented-method>
FSx for ONTAP acceptance interface: <documented-cli-or-rest-interface>
Peer cluster identity: <peer-cluster>
Peer intercluster addresses: <peer-addresses>
Passphrase handoff: <approved-private-channel>
Expiry predicate: <documented-expiry-field-and-condition>
```

## SVM ピアリング

> **Status: open**
>
> GCNV が initiate した SVM peer request を FSx for ONTAP がどの正式インターフェースで accept するか、対象 SVM/peer SVM の exact selector、applications、両側の post-state をこの公開文書では確定していません。

`peered` を片側で表示しただけでは完了としません。両側で次の値を fresh read し、同一 run ID に記録する必要があります。

- local SVM identity
- peer SVM identity
- peer cluster identity
- applications（SnapMirror / FlexCache など）
- peering state
- ownership and dedicated-role match

片側の read が取れない、identity が記録した値と違う、applications が不足する場合は replication に進みません。

### 実環境の read-only 状態

> **Evidence: verified**（2026-09-28、`ap-northeast-1`、ONTAP 9.18.1P6）
>
> 対象 SVM は `running` で、SVM peer は `peered`、applications は `snapmirror, flexcache` でした。一方、対応する cluster peer は `Unavailable` でした。既存の SnapMirror relationship は `Snapmirrored`、`Idle`、`Healthy true` でした。

この結果は、SVM peer と SnapMirror relationship が存在することを示します。cluster peer の `Unavailable` が残っているため、この read-only 確認だけでは end-to-end の replication 成立や Reverse Resync の実行可否を証明しません。新しい relationship の作成、break、resync、FlexCache の作成には進みません。

## FlexCache

> **Status: open**（このリポジトリの実環境の記録と、GCNV を Origin とする向き）
>
> - FSx for ONTAP を Origin、GCNV（ONTAP モード）を Cache とする向きには、別リポジトリ S3-Burst-on-ONTAP-Files に、2026-12-17 に 1 回実機で測った記録があります（HA VPN 経由。NFS、SMB、S3 Access Points）。内容は [FlexCache の測定結果](#flexcache-の測定結果)にあります。1 回の観測で、一般化しません。要約は[クロスクラウドのノート](../domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md#構成ごとの確認状況)にもあります。
> - GCNV を Origin とする向きには、実機の記録がありません。
> - このリポジトリ自身の記録は、FlexCache 用の Origin ボリュームを SnapMirror 用のボリュームとは別に FSx for ONTAP 側へ用意し、SVM ピアリングの applications に `flexcache` を含めたところまでです。Cache ボリュームの所有者、Origin と Cache の個々のリソースの識別子、読み書きのモード、作成後の Cache の状態は、このリポジトリの実環境では確認していません。

> **GCNV の公開ドキュメントの範囲**（2026-11-03 に確認。[GCNV の公開インターフェース](#gcnv-の公開インターフェース)）: GCNV の公開ドキュメントは、次の 3 点を記載しています。
>
> - Cache の作成インターフェース: `gcloud beta netapp volumes create` の `--cache-parameters`
> - 作成後の確認: `gcloud beta netapp volumes describe` が返す `cacheParameters.cacheState`
> - 削除の前提: write-back を有効にしている場合は、先に無効化する
>
> 次の「FlexCache を始める前に決める項目」の表の「Creation interface」と「Post-state query」の行は、この 3 点で埋められます。

### 向きごとの確認状況

| 向き（Origin → Cache） | 確認状況 | 根拠と範囲 |
|---|---|---|
| FSx for ONTAP → GCNV（ONTAP モード） | 実機で 1 回測定 | S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/8a360f2b0889cab0715619d2c57598f27a57920a/docs/ja/verification/flexcache-gcnv-data-path.md)。測定日は 2026-12-17、HA VPN 経由。1 回の観測 |
| GCNV（ONTAP モード）→ FSx for ONTAP | `documented` | GCNV の公開ドキュメント（2026-11-03 に確認）。実機の記録はなく、open |

### FlexCache の方向別図

- [FlexCache: FSx for ONTAP origin → GCNV cache](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache-dark.svg)）
- [FlexCache: GCNV origin → FSx for ONTAP cache](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache-dark.svg)）

上の 2 つの図の「Open」の印は、Cache の作成と作成後の状態を、このリポジトリの実環境では確認していないことを示します。作成インターフェースが GCNV の公開ドキュメントにあることとは別です。SVM ピアリングの applications に `flexcache` が含まれることだけでは、Cache の作成に成功した証拠になりません。

### FlexCache を始める前に決める項目

次の表は、読者が自分の構成で埋めるテンプレートです。`<…>` は読者が置き換える値で、この文書はこれらの値を持ちません。FlexCache を始める前に、すべての行を決めます。

| 項目 | 置き換える値 |
|---|---|
| Origin provider / cluster / SVM / volume | `<origin-provider>` / `<origin-cluster>` / `<origin-svm>` / `<origin-volume>` |
| Cache provider / cluster / SVM / volume | `<cache-provider>` / `<cache-cluster>` / `<cache-svm>` / `<cache-volume>` |
| Origin/cache direction | `<origin-to-cache-direction>` |
| Volume type and security style | `<origin-volume-type>` / `<cache-volume-type>` / `<security-style>` |
| Client protocol | `<nfs-or-smb>` |
| Creation interface | `<documented-gcnv-or-ontap-interface>` |
| Post-state query | `<documented-cache-state-query>` |

作成後は、Origin と Cache の識別子、Cache の状態、SVM ピアの状態、内容を読んだ結果を、別々に確認します。Cache の作成・変更・削除は、作成者、対象のリソース、現在の状態、依存関係、逆操作を、運用者の手元の記録で確認できない場合は実行しません。FlexCache は S3 Access Points と同じ経路ではないので、Cache ボリュームへの NFS/SMB のアクセス経路を別に確認します。

### GCNV の公開インターフェース

**以下は GCNV の公開ドキュメントが書いている範囲です（2026-11-03 に確認）。実環境で通した記録ではありません。**

| 方向（Origin → Cache） | Cache の作成 | 作成後の確認 | 削除 |
|---|---|---|---|
| FSx for ONTAP → GCNV | [`gcloud beta netapp volumes create`](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/create-flexcache-volume) の `--cache-parameters` に、origin の cluster 名、SVM 名、volume 名、intercluster LIF の IP を渡す | `gcloud beta netapp volumes describe` が返す `cacheParameters.cacheState` を読む。`PENDING_CLUSTER_PEERING` なら返された `cluster peer create` を、`PENDING_SVM_PEERING` なら `vserver peer create` を、origin の FSx for ONTAP 側で実行する。1 分待って読み直し、GCNV のドキュメントは、`PEERED` になれば作成完了としています | 通常の volume と同じ手順で削除する。write-back を有効にしている場合は、先に無効化する（[Manage FlexCache volumes](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/manage-flexcache-volume)） |
| GCNV（ONTAP-mode）→ FSx for ONTAP | FSx for ONTAP 側で ONTAP の `volume flexcache create` を実行する。先に [ONTAP-mode のピアリング手順](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms)でクラスタと SVM をピアリングする | FSx for ONTAP 側の `volume flexcache show`、`cluster peer show`、`vserver peer show` | ONTAP の FlexCache relationship の削除手順に従う |

GCNV のドキュメントは、次の条件を書いています。

- Origin ボリュームでは、アクセス時刻の更新を無効にします。
- Cache のセキュリティスタイルは、Origin と同じにします。Cache のプロトコルで決まり、Cache は NFSv4.2 に対応しません。
- Cache は目標のサイズで作成し、小さく作って後から増やすことはしません。
- 通信の前提は SnapMirror とボリューム移行と共通で、移行や外部レプリケーションのために作ったネットワーク接続とクラスタピアリングを再利用できます。
- ピアリングが `PENDING_CLUSTER_PEERING` か `PENDING_SVM_PEERING` のまま 1 時間たつと、時間切れになります。IP の誤りの修正と再開には `gcloud beta netapp volumes establish-peering` を使います。
- ONTAP-mode のボリュームは、Google Cloud console と Google Cloud CLI では作成・参照・更新・削除できません。
- FlexCache は[リリースノート](https://docs.cloud.google.com/netapp/volumes/docs/release-notes)で 2025-09-24 に allow-listed GA（許可リスト登録が要る一般提供）としています。対象プロジェクトで有効かを先に確認します。

**上の公開インターフェースの表と条件を、実行手順として読まないでください。** GCNV が返すコマンドの構文が FSx for ONTAP の ONTAP バージョンでそのまま通るかは、このリポジトリに実行記録がなく、open です。`describe` の出力には passphrase が含まれるので、記録に残すときは伏せます。

### FlexCache の構築時の TIPS

次の内容は、S3-Burst-on-ONTAP-Files の検証記録が書いている、構築の順序と、つまずいた点です。FSx for ONTAP を Origin、GCNV を Cache とする構成の 1 回の観測で、ほかの環境へ一般化しません。

作る順序は次のとおりです。

1. プライベート サービス アクセス（範囲は /20）
2. ストレージ プール（ONTAP モード）
3. HA VPN（トンネル 4 本、BGP）。Cloud Router のカスタム アドバタイズにプライベート サービス アクセスの範囲を追加する
4. クラスタピアと SVM ピア
5. FlexCache（GCNV 側が Cache）

| 場面 | 観測した動作と、記録にある対処 |
|---|---|
| クラスタピアのパスフレーズ | AWS が発行する値ではない。AWS 側には、Secrets Manager のシークレットの ARN で渡し、同じ値を Google の Secret Manager にも置いた。GCNV 側の `-generate-passphrase` は 1 時間で失効し、値が画面に出るため採らなかった |
| GCNV 側のクラスタピアの作成 | CLI プロキシの `cluster peer create` が対話入力を要するため使えず、ONTAP REST で作った |
| AWS 側の SVM ピアの State | API の State は、作成後しばらく INITIATED だった。その間も、ONTAP REST と GCNV の `vserver peer show` では peered だった。同日の後に、FSx for ONTAP のコンソールでは PEERED と表示された。INITIATED から PEERED に変わるまでの時間は測っていない（1 回観測） |
| Cache のサイズ | 最小サイズは 100 GB。20 GB ではジョブが失敗した |

### FlexCache の測定結果

転記元は、S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/8a360f2b0889cab0715619d2c57598f27a57920a/docs/ja/verification/flexcache-gcnv-data-path.md)です。この節の内容は 1 回の観測で、ほかの環境や条件へ一般化しません。この文書の `evidence` は `documented` のままで、この節で引き上げません。

| 測定条件 | 値 |
|---|---|
| 測定日 | 2026-12-17（1 回の実施） |
| Origin | FSx for ONTAP（ap-northeast-1、SINGLE_AZ_1、ONTAP 9.18.1P6） |
| Cache | GCNV の ONTAP モード（asia-northeast1、Flex サービスレベル、1,024 GiB のストレージ プール） |
| 接続 | HA VPN（トンネル 4 本、BGP） |
| ファイルと回数 | 64 B のファイル、並列度 1、n=30、タイムアウト 0 件 |
| マウントと認証 | NFSv3（`actimeo=0`）。SMB は workgroup のローカルユーザーの NTLM（Active Directory なし） |
| 測った時間 | Origin への書き込みが Cache で読めるまで |

| 書く側 → 読む側 | p50（ms） | 範囲（ms） | 読み方 | クロック |
|---|---|---|---|---|
| Origin の NFS → Cache の NFS | 21.7 | 21.3〜23.6 | 書いた直後から読む | 同一 VM |
| S3 Access Points（UNIX の root）→ Cache の NFS | 12.5 | 8.7〜24.4 | 先に待ち受ける | 2 台の VM |
| Origin の SMB → Cache の SMB | 48.9 | 38.9〜49.7 | 書いた直後から読む | 同一 VM |
| S3 Access Points（`WINDOWS` の識別情報、NTFS）→ Cache の SMB | 25 | 20〜38 | 先に待ち受け、ディレクトリ一覧で名前を確かめる | 2 台の VM |

SMB の値は、読み方で変わりました。Cache の SMB を、まだ無いファイル名を open し続ける方法で待ち受けると、p50 は 466〜548 ms、範囲は 29〜1,026 ms でした。`os.listdir()` で名前が出るのを確かめてから open する方法では、p50 39 ms でした。この 39 ms と、上の表の p50 48.9 ms は、別の測定回の値で、同じ条件の再測定ではありません。約 1 秒に広がる分は、Cache での見え方の遅れではなく、読む側の方法で出たものと、転記元の検証記録は書いています。原因が cifs.ko のクライアント側か、ONTAP の CIFS サーバー側かは、転記元の検証記録でも切り分けていません。

2 台の VM の値は、NTP で同期した時刻の突き合わせで、数 ms の誤差を見込みます。S3-Burst-on-ONTAP-Files にある、FSx for ONTAP どうしの記録（同一リージョンの VPC ピアリング、同一サブネットのクライアント）とは、経路とクライアントの条件が違うため、この表に並べません。

### FlexCache で測っていないこと

次の項目は、転記元の検証記録でも測っていません。「理由の分類」は、測っていない理由が技術的な難しさか、範囲外かを示します。

| 項目 | 理由の分類 | 補足 |
|---|---|---|
| 往復時間の内訳 | 技術的に難しい | クライアントの VM から、FSx for ONTAP の NFS 用 LIF と GCNV の NAS 用 LIF のどちらにも、ICMP が通りませんでした（5 回、すべて損失）。FSx for ONTAP 側は、セキュリティグループが ICMP を許可していた範囲が GCNV のプライベート サービス アクセスの範囲だけで、VM の範囲を許可していなかったことが原因として分かります。GCNV 側の LIF が ICMP に応答しない理由は確認していません |
| 並列度を上げた測定、大きなファイル、スループット | 範囲外 | この測定は、64 B のファイル 1 件を、並列度 1 で測りました |
| `actimeo` を既定値にした NFS | 範囲外 | この測定のマウントは `actimeo=0` です |
| Cache 側の FPolicy と監査 | 範囲外 | この測定の対象は、読み書きが見えるまでの時間です |
| Active Directory 参加の SMB | 範囲外 | この測定の SMB は workgroup のローカルユーザーです |
| GCNV を Origin とする向き、SnapMirror | 範囲外 | この測定は、FSx for ONTAP を Origin、GCNV を Cache とする FlexCache だけです |
| 他のリージョン | 範囲外 | ap-northeast-1 と asia-northeast1 の組だけです |

## SnapMirror と Reverse Resync

> **Status: open**
>
> FSx for ONTAP → GCNV の relationship create/initialize、GCNV 側の break/stop、GCNV → FSx for ONTAP の Reverse Resync について、provider control plane と ONTAP command の責任分界を公開手順として確定していません。したがって、この文書は `snapmirror resync` などの未確認コマンドを実行手順として掲載しません。

### SnapMirror と Reverse Resync の方向別図

- [SnapMirror: FSx for ONTAP → GCNV](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv-dark.svg)）
- [Reverse Resync: GCNV → FSx for ONTAP](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx-dark.svg)）

図の矢印はデータまたは関係の向きを示します。実行前に source、destination、操作主体、post-state を非公開の記録と provider の fresh read で対応付けます。

状態確認で最低限対応させる項目

| Phase | Source | Destination | 必須確認 |
|---|---|---|---|
| initialized | `<source-system>:<source-volume>` | `<destination-system>:<destination-volume>` | source/destination、role、mirror state、relationship status、health |
| synchronized | 同上 | 同上 | `Snapmirrored` と `Idle` など、実際の ONTAP 出力に対応した predicate |
| broken | GCNV destination | GCNV destination | break 後の write-enabled/read-only state と provider state |
| reverse resync | GCNV | FSx for ONTAP | authoritative operation、new direction、post-state、content evidence |
| final | 記録した値と一致 | 記録した値と一致 | relationship state とファイル内容を別々に合格判定 |

`healthy`、`transfer-state`、`mirrorState` などの名称は、各 provider の実際の response field と対応付けてから使用します。推測した field 名や、別の関係の `Available`/`ok` を対象関係の証拠にしません。

## Mutation 操作の承認手順

この節は、read-only state が合格した後に別の承認を取って実行する手順です。2026-09-28 の read-only 確認では cluster peer が `Unavailable` だったため、ここにある mutation は実行していません。

### SnapMirror relationship の作成と初期化

事前条件は、source / destination cluster と SVM の peering、destination volume の `DP`、記録した値と一致する source / destination path、policy と schedule の選択、owner、rollback、transfer window です。NetApp の手順でも、relationship 作成前に cluster と SVM が peered であることを要求し、作成後に `snapmirror show` で確認します（[Create an ONTAP SnapMirror replication relationship](https://docs.netapp.com/us-en/ontap/data-protection/create-replication-relationship-task.html)）。

```text
# destination cluster で実行する。値は記録した値から置き換える。
snapmirror create \
  -source-path <source-svm>:<source-volume> \
  -destination-path <destination-svm>:<destination-volume> \
  -type XDP \
  -schedule <approved-schedule> \
  -policy <approved-policy>

snapmirror show -destination-path <destination-svm>:<destination-volume>

# relationship が作成済みで、source / destination / role が一致した場合だけ
# destination cluster または destination SVM で初期化する。
snapmirror initialize \
  -source-path <source-svm>:<source-volume> \
  -destination-path <destination-svm>:<destination-volume>
```

`Snapmirrored`、`Idle`、`Healthy true` などの期待値は、対象 relationship の実際の出力に対応付けます。cluster peer が `Unavailable`、identity が不一致、destination が `DP` でない、active transfer がある場合は STOP です。

### 外部レプリケーションの stop、resume、reverse

Google Cloud NetApp Volumes の外部 replication は SnapMirror を使用し、create、stop、resume、reverse、delete を提供します。ただし、外部 ONTAP 側が管理する状態は ONTAP の `snapmirror show` で確認する必要があります（[External replication overview](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview)、[Manage your external replications](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/manage-external-replication)）。

```bash
set -euo pipefail
export GCP_PROJECT_ID="<gcp-project-id>"
export GCP_REGION="<gcp-region>"
export GCNV_VOLUME="<gcnv-volume>"
export REPLICATION_NAME="<replication-name>"

gcloud config set project "$GCP_PROJECT_ID"
gcloud netapp volumes replications list \
  --volume="$GCNV_VOLUME" --location="$GCP_REGION"
```

`hybridReplicationUserCommands` が返る場合は、そこに含まれる ONTAP command をそのまま非公開の記録に保存します。source、destination、SVM、cluster、方向を placeholder から推測して書き換えません。

- **Stop**: Google Cloud 側で stop を要求し、外部 ONTAP destination の場合は `snapmirror show` で `Snapmirrored` / `Idle` を確認してから、返された `snapmirror break` を実行します。
- **Resume**: Google Cloud 側で resume を要求し、返された `snapmirror resync` を新しい方向と一致させて実行します。
- **Reverse**: 先に replication を stop し、Google Cloud 側で reverse を開始します。新しい destination が ONTAP なら、Google Cloud が返す `hybridReplicationUserCommands` の `snapmirror resync`、schedule、modify command だけを実行します。
- **Delete**: replication が stopped であること、outdated SnapMirror connection がないこと、最後の replication である場合の cluster peer cleanup 承認が揃った場合だけ実行します。

現在の `cluster peer Unavailable` 状態では、上記のいずれも実行しません。

### FlexCache relationship の作成

AWS の FlexCache 手順は、intercluster LIF、cluster peering、SVM peering、cache volume 作成、`volume flexcache show` の順序です。異なるネットワーク間では必要な経路と intercluster TCP 11104 / 11105 を事前に確認します（[Creating a FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-flexcache.html)）。NetApp の現行手順でも、cluster peer、SVM peer、`volume flexcache create`、`volume flexcache show` の順で扱います（[Create ONTAP FlexCache volumes](https://docs.netapp.com/us-en/ontap/flexcache/create-volume-task.html)）。

次のコマンド形は、Cache を FSx for ONTAP に作る方向です（origin は GCNV の ONTAP-mode または FSx for ONTAP）。Cache を GCNV に作る方向では、cache volume を GCNV の `gcloud beta netapp volumes create` で作り（[GCNV の公開インターフェース](#gcnv-の公開インターフェース)）、origin の FSx for ONTAP 側では `describe` が返す `cluster peer create` と `vserver peer create` だけを実行します。`volume flexcache create` は実行しません。

```text
# cluster peer が Available で、intercluster LIF と経路を確認した後だけ実行する。
cluster peer create -address-family ipv4 -peer-addrs <origin-intercluster-lif-1>,<origin-intercluster-lif-2>

# cache SVM 側。application は flexcache とする。
vserver peer create \
  -vserver <cache-svm> \
  -peer-vserver <origin-svm> \
  -peer-cluster <origin-cluster> \
  -applications flexcache

# origin 側の accept は、provider の正式な手順と actor が確定した場合だけ実行する。
vserver peer accept \
  -vserver <origin-svm> \
  -peer-vserver <cache-svm> \
  -local-name <cache-local-name>

# cache SVM 上で作成する。write-back は別承認が必要。
volume flexcache create \
  -vserver <cache-svm> \
  -volume <cache-volume> \
  -auto-provision-as flexgroup \
  -size <cache-size> \
  -origin-vserver <origin-svm> \
  -origin-volume <origin-volume>

volume flexcache show
```

`cluster peer show` が `Available`、SVM peer が `peered`、application が `flexcache`、origin/cache identity と security style が記録した値と一致し、逆操作が記録されるまで STOP です。現在は cluster peer が `Unavailable` なので、FlexCache 作成には進みません。

### Rollback と破壊操作の境界

relationship を削除する前に、active transfer がないこと、client access を停止したこと、owner が承認したこと、inverse operation と post-state が非公開の記録にあることを確認します。Reverse Resync の公開手順は、common snapshot、source / destination の切り替え、update、quiesce、break、delete、release、original relationship の resync までを順序付けています（[Reactivate the original ONTAP source volume](https://docs.netapp.com/us-en/ontap/data-protection/reactivate-original-source-volume-task.html)）。

- `snapmirror break`、`snapmirror delete`、`snapmirror release` は active transfer 中に実行しません。
- shared VPN、route、security group、SVM、volume、cluster peer は run-created と証明できなければ削除しません。
- rollback の実行結果は、AWS console / AWS CLI と ONTAP CLI の両面で読み戻します。

## 48 ファイル結果の扱い

> **Status: open**
>
> 会話中には 48 ファイル、SHA-256 48/48、FAILED 0、欠落 0、DP read-only の観測があります。しかし、この公開文書から参照できる run ID、環境、日付、fixture 方式、元の manifest を含む retained record がありません。したがって、ここでは verified result として確定しません。

verified に昇格するために必要な記録

- `sample_run_id`
- GCP client、region、protocol、NFS source/export
- AWS file system、SVM、volume、region
- measurement date
- total files = 48
- hash success = 48
- failed = 0
- missing = 0
- extra = 0
- DP/read-only result
- original manifest or reproducible fixture specification

## 片付け境界

この文書は peering、replication、volume、SVM、VPN、Cloud Router、VGW、route、security rule の削除を実行しません。cleanup には次を要求します。

1. 非公開の記録にある owner と exact resource identity を、fresh read して照合する。
2. shared/pre-existing resource は leave in place とする。
3. active transfer、dependency、peer relationship が残る場合は停止する。
4. destructive operation ごとに直前の確認と個別承認を取る。
5. provider の inverse operation と post-state を記録する。

## Related documents

- [GCP / FSx for ONTAP preflight and sample validation](gcp-to-fsx-ontap-preflight-and-sample-validation.md)
- [Evidence policy](../evidence-policy.md)
- [Localization workflow](../../agent/localization.md)
- [Data protection](../domains/data-protection/)
- [S3 Access Points の制約](../domains/data-utilization/notes/s3-access-point-constraints.md)
- [Google Cloud: external replication overview](https://cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview)
- [Google Cloud: ONTAP communication prerequisites](https://cloud.google.com/netapp/volumes/docs/migrate/ontap/prerequisites-ontap-netapp-volumes)
- [Google Cloud: Create a FlexCache volume](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/create-flexcache-volume)
- [Google Cloud: Manage FlexCache volumes](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/manage-flexcache-volume)
- [Google Cloud: Peer clusters and SVMs](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms)
- [NetApp TR-4743: ONTAP FlexCache and FlexGroup technical reports](https://docs.netapp.com/us-en/ontap-technical-reports/nas-containers.html)
- [NetApp TR-4015: data protection and disaster recovery technical reports](https://docs.netapp.com/us-en/ontap-technical-reports/data-protection-disaster-recovery.html)
- [AWS Blog: scalable replication with FSx for ONTAP and SnapMirror](https://aws.amazon.com/blogs/storage/highly-scalable-solution-design-to-replicate-data-using-amazon-fsx-for-netapp-ontap-and-snapmirror/)

<!-- lang-switcher:start -->
🌐 [日本語](gcp-to-fsx-ontap-peering-and-replication-open-items.md) | [English](../../en/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md) | [🏠 リポジトリトップ](../../../README.md)
<!-- lang-switcher:end -->
