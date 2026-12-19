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

FlexCache のうち、FSx for ONTAP を Origin、GCNV（ONTAP モード）を Cache とする向きは、別リポジトリ S3-Burst-on-ONTAP-Files に、2026-12-17 と 2026-12-18 の 2 日それぞれ 1 回の実機の測定記録があります（[FlexCache の測定結果](#flexcache-の測定結果)）。GCNV を Origin とする向き、SnapMirror、Reverse Resync は、実機の記録がなく open です。クラスターピアリングと SVM ピアリングについて、公開手順として確定した記述は、この文書にありません。ただし、FSx for ONTAP 側の作成経路（AWS の API、コンソール、CloudFormation）ごとに、GCNV と組めた観察を 1 回ずつ載せています（[ピアの作成経路の比較](#ピアの作成経路の比較)）。

同じ配置（FSx for ONTAP を Origin、GCNV を Cache）を、2026-12-18 に、より新しい ONTAP のバージョン（FSx for ONTAP 9.19.1P4D3、GCNV 9.19.1P5。2026-12-17 は FSx for ONTAP 9.18.1P6）でも測っています。各項目 1 回の観測です。この測定で分かったことは、次の 4 点です。日付は日本時間で、4 点目の測定だけは 2026-12-19 の 0 時台（UTC では 2026-12-18）に行いました。条件と数値は[FlexCache の測定結果](#flexcache-の測定結果)にあります。

- Cache の SMB で約 1 秒に広がる分は、Linux の SMB クライアント（cifs.ko）が、存在しない名前を 1 秒に 1 回しかサーバーへ問い合わせないことで説明できます。待ち受けの方法を変えると広がりが消えたので、Cache での見え方の遅れではありません。ONTAP の CIFS サーバー側の寄与が 0 であることまでは、この測定で示していません。
- write-back の Cache は、64 B の新しいファイルを 1 つずつ書く条件で、書き込みの時間を短くしませんでした。fsync（書いたデータをストレージへ確定させる OS の呼び出し）が返るまでの p50 は、write-around の Cache の約 2 倍でした。
- AWS 側のクラスタピアと SVM ピアは、AWS の API、コンソール、CloudFormation のどれでも作成でき、GCNV と組めました。AWS 側の作成に ONTAP の CLI は使いませんでした。
- 認証のないクラスタピアを作れた経路は、ONTAP の CLI（`-no-authentication true`）だけでした。そのピアが残る間は、ONTAP のピア認証の設定（`cluster peer policy` の `is-unauthenticated-access-permitted`）を、認証必須（false）に戻せませんでした。

この文書の LIF は、SVM やクラスターがネットワークに出す、ONTAP の論理的なインターフェースです。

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
> - FSx for ONTAP を Origin、GCNV（ONTAP モード）を Cache とする向きには、別リポジトリ S3-Burst-on-ONTAP-Files に、2026-12-17 に 1 回実機で測った記録があります（HA VPN 経由。NFS、SMB、S3 Access Points）。2026-12-18 には、より新しい ONTAP のバージョンで write-back、ピアの作成経路、SMB の約 1 秒の原因を測りました。内容は [FlexCache の測定結果](#flexcache-の測定結果)にあります。どちらも 1 回の観測で、一般化しません。要約は[クロスクラウドのノート](../domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md#構成ごとの確認状況)にもあります。
> - GCNV を Origin とする向きには、実機の記録がありません。
> - このリポジトリ自身の記録は、FlexCache 用の Origin ボリュームを SnapMirror 用のボリュームとは別に FSx for ONTAP 側へ用意し、SVM ピアリングの applications に `flexcache` を含めたところまでです。Cache ボリュームの所有者、Origin と Cache の個々のリソースの識別子、読み書きのモード、作成後の Cache の状態は、このリポジトリの実環境では確認していません。

>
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
| FSx for ONTAP → GCNV（ONTAP モード） | 実機で 1 回測定 | S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/fcb52268a8da28bed411bbb90124d6e91455a0b9/docs/ja/verification/flexcache-gcnv-data-path.md)。測定日は 2026-12-17 と 2026-12-18（ONTAP のバージョンが 2 日で違う。日付の基準は[FlexCache の測定結果](#flexcache-の測定結果)）、HA VPN 経由。それぞれ 1 回の観測。2026-12-18 の分は、リンク先の版には含まれない |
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

### ピアの作成経路の比較

FSx for ONTAP 側のクラスタピアと SVM ピアを作る経路は、AWS の API、コンソール、CloudFormation の 3 つあります。GCNV と組む構成で、3 つとも作成できました（2026-12-18、各経路 1 回の観測。AWS 側の作成に ONTAP の CLI は使っていません）。入力項目は、[CreateClusterPeer の API リファレンス](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateClusterPeer.html)と [`AWS::FSx::ClusterPeer`](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-clusterpeer.html)で確認しました（2026-12-18 に全文を読みました）。どちらも `AllowedSvmMode` と `PassphraseSecretArn` を含みます。CloudFormation のリファレンスでは、`AllowedSvmMode` が必須、`PassphraseSecretArn` が任意と読めます。

| 経路 | 入力と呼び出し | クラスタピアが available になるまで | GCNV 側の accept から、SVM ピアが PEERED になるまで |
|---|---|---|---|
| AWS の API（boto3） | 呼び出しは 0.3 秒で返る。クラスタピアが無い状態で SVM ピアを作ると、BadRequest が同期で返る | 作成から約 10 分 | 日本時間 16:41 の accept の後、16:43 の確認は INITIATED、16:46 の確認は PEERED（確認は分単位で、PEERED になった時刻は 16:43 から 16:46 の間） |
| コンソール | 入力項目は 3 つ。`AllowedSvmMode` の欄はなく、作成後の値は ALL。入力不足には項目ごとのメッセージが出る。作成後の失敗は、赤いフラッシュだけが出る | 約 3 分 49 秒 | 47 秒 |
| CloudFormation | GCNV 側のクラスタピアを先に作った 2 回目は、52 秒で成功した。先に作らなかった 1 回目は、SvmPeer が CREATE_FAILED（`(no access)`）になりロールバックした | 70 秒以内 | 約 5 分 |

各経路は 1 回ずつの観測で、所要時間の違いが経路による差かどうかは言えません。GCNV 側のクラスタピアを作った時刻なども、経路ごとに違います。

FSx for ONTAP のユーザーガイドは、クラスタピアが全 SVM を許可していれば、SVM ピアは承認の手順なしに有効になる、と書いています。FSx for ONTAP 側から作った SVM ピアは、この観測では GCNV 側の accept が必要でした（`AllowedSvmMode` ごとの結果は次の節）。

### AllowedSvmMode と無認証ピアの扱い

`AllowedSvmMode` の値は `ALL`、`NONE`、`SPECIFIED` です。`SPECIFIED` では `AllowedSvmIds` が必須です（API リファレンスで確認）。クラスタピアの describe は、どの値でも `AllowedSvmMode` を返しました。

次の表は、`AllowedSvmMode` ごとに SVM ピアを作った結果です（2026-12-18、各条件 1 回の観測）。

| `AllowedSvmMode` | FSx for ONTAP 側から AWS の API で作る SVM ピア | GCNV 側から ONTAP で作る SVM ピア |
|---|---|---|
| `ALL` | 作成できた | 約 10 秒で peered（承認なし） |
| `SPECIFIED`（対象の SVM を含む） | 作成できた | 約 7 秒で peered（承認なし） |
| `NONE` | 作成できた | GCNV 側が initiated、FSx for ONTAP 側が pending のまま |
| `SPECIFIED`（対象の SVM を含まない） | 作成できた | GCNV 側が initiated、FSx for ONTAP 側が pending のまま |

この観測で `AllowedSvmMode` が効いたのは、相手側の ONTAP から作る要求だけです。拒否のエラー文は出ませんでした。ONTAP から作った SVM ピアは、AWS の describe に現れませんでした。観察した時間は条件ごとに違い、`NONE` は約 5 分、`SPECIFIED`（対象の SVM を含む）は 2 分 45 秒、`SPECIFIED`（含まない）は約 20 秒でした。`ALL` は、観察した時間を記録していません。

認証のないクラスタピアについて、観測したことは次のとおりです（日本時間の 2026-12-19 0 時台、UTC では 2026-12-18。各 1 回）。

- 作れる経路は、ONTAP の CLI（FSx for ONTAP は ONTAP REST、GCNV は CLI プロキシ）の `-no-authentication true` だけでした。ピア認証の設定が false の間は、`Creation of an unauthenticated peering relationship is currently forbidden.` で拒否されます。両側のピア認証の設定を true にする必要があります。測定の開始前は、両側とも false でした。
- AWS の SDK（boto3）は、`PassphraseSecretArn` を省くと、送信前に `ParamValidationError` で拒否しました。SDK の検証を切って送ると、サービスは `BadRequest: ... Member must not be null` を返しました。CloudFormation は、省くと 4 秒で CREATE_FAILED になりました（リファレンスは任意と読めます）。GCNV の REST は、認証の項目を省くと ONTAP がパスフレーズを自動生成し、`authentication.in_use=none` は 400 でした。
- 無認証のピアは、AWS の API では `AuthenticationStatus` に State も InUse もなく、`AllowedSvmMode` は null でした。AWS の API に現れるまで 1〜2 分でした（1 回の観測）。
- ピア認証の設定を false に戻す操作は、無認証のピアが残る間、ONTAP エラー 4653209 で拒否されました。拒否文は、認証必須の設定に変えられない理由（無認証の関係が存在する）と、一覧と認証ありへの変更のコマンドを示します。

FSx for ONTAP 側のピア認証の設定を false に戻すまでに実行した、3 段の操作と結果は次のとおりです。各段の後で、ピア認証の設定を false に戻す操作を実行しました。S3-Burst-on-ONTAP-Files の検証記録は、成功した「ピア認証の設定を false に戻す操作」を 4 段目に数えて 4 段と呼びます。この表の 3 行は、その 1〜3 段です。

| 段 | 操作 | 直後に、ピア認証の設定を false に戻す操作を実行した結果 |
|---|---|---|
| 1 | Cache を削除する（unmount、offline、delete） | 拒否された |
| 2 | AWS の API で SVM ピアを削除する（約 30 秒） | 拒否された |
| 3 | AWS の API で無認証のクラスタピアを削除する（10 秒） | 成功した |

拒否される条件は、無認証のクラスタピアが残っているかどうかだけでした。GCNV 側のピア認証の設定も、無認証のピアが残る間は同じ文で拒否され、GCNV 側のピアを REST で削除すると false に戻せました。拒否文にある別の道（`cluster peer modify -auth-status-admin use-authentication` でピアを認証ありに変える）は、両側に同じパスフレーズを置く操作が要るため、実行していません。

### write-back の要件と GCNV での作り方

ONTAP のドキュメントが書いている write-back の要件は、次のとおりです。出典は、NetApp の 5 ページです。[概要](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-overview.html)と[有効化と管理の手順](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-writeback-enable-task.html)を 2026-12-18 に、[前提条件](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-prerequisites.html)、[ガイドライン](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-guidelines.html)、[アーキテクチャ](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-architecture.html)を 2026-12-19 に、それぞれ全文で読みました。

- ONTAP 9.15.1 以降（概要、前提条件）。ただし 9.15.1 は本番のワークロードに勧められておらず、Origin と Cache の両方で 9.17.1P1 以降が強く勧められています（前提条件、ガイドライン）
- 有効にするには、作成時に `-is-writeback-enabled true` を付けるか、`volume flexcache config modify` を使う。advanced 権限が要る（有効化と管理の手順）
- 削除の前に、無効にする（有効化と管理の手順）
- Origin ボリュームの空き容量が 20% 以下になると、write-around に自動で切り替わる（ガイドライン）
- NFSv3 での Origin への反映は、別の Cache からのアクセスがあったとき、またはファイルが 2 分以上アイドルのとき（最大 5 分）（アーキテクチャ）
- Cache が Origin から切断されると、Cache が書き込みの排他ロックの委任を持つファイルへの読み取りは、すべての拠点で止まります。切断が長引いたとき、管理者は Origin で委任を手動で取り消せますが、取り消すと、切断された Cache にあるそのファイルの未反映データは失われます（アーキテクチャ。ページは、手動の取り消しを、Cache と Origin の間の壊滅的な障害のときに限るよう書いています）

GCNV で ONTAP モードのプールに write-back の Cache を作るときの観測は、次のとおりです（2026-12-18、1 回の観測）。

- `gcloud netapp volumes create ... --cache-parameters ... write-back-enabled=true` は拒否されました。メッセージは `INVALID_ARGUMENT: cannot create volume in ONTAP Mode storage pool via the GCNV Create Volume API. Use the ONTAP Mode API ...` でした。
- CLI プロキシ（`gcloud netapp storage-pools execute`）では、コマンドの先頭に `set -privilege advanced;` を付けると、`volume flexcache create ... -is-writeback-enabled true` が通りました。付けないと `unable to parse command` になりました。作成は約 17 秒で、Origin 側の設定は不要でした。
- 直前に削除した同じ名前の再作成は、180 秒待つ必要がありました。

### FlexCache の構築時の TIPS

次の内容は、S3-Burst-on-ONTAP-Files の検証記録が書いている構築の順序とつまずいた点です。表の後半の 6 行は、2026-12-18 と 2026-12-19（日本時間）の測定で分かった点で、行の末尾に日付を付けました。FSx for ONTAP を Origin、GCNV を Cache とする構成の 1 回の観測で、ほかの環境へ一般化しません。

作る順序は次のとおりです。

1. プライベート サービス アクセス（範囲は /20）
2. ストレージ プール（ONTAP モード）
3. HA VPN（トンネル 4 本、BGP）。Cloud Router のカスタム アドバタイズにプライベート サービス アクセスの範囲を追加する
4. クラスタピアと SVM ピア
5. FlexCache（GCNV 側が Cache）

| 場面 | 観測した動作と、記録にある対処 |
|---|---|
| クラスタピアのパスフレーズ | AWS が発行する値ではない。AWS 側には、Secrets Manager のシークレットの ARN で渡し、同じ値を Google の Secret Manager にも置いた。GCNV 側の `-generate-passphrase` は 1 時間で失効し、値が画面に出るため採らなかった |
| GCNV 側のクラスタピアの作成 | パスフレーズ認証のクラスタピアを作る `cluster peer create` は、CLI プロキシで対話入力を要したため使えず（2026-12-17）、ONTAP REST で作った。`-no-authentication true` を付けた `cluster peer create` は、CLI プロキシで実行できた（2026-12-19 0 時台） |
| AWS 側の SVM ピアの State | API の State は、作成後しばらく INITIATED だった。その間も、ONTAP REST と GCNV の `vserver peer show` では peered だった。同日の後に、FSx for ONTAP のコンソールでは PEERED と表示された。INITIATED から PEERED に変わるまでの時間は測っていない（1 回観測） |
| Cache のサイズ | 最小サイズは 100 GB。20 GB ではジョブが失敗した |
| write-back の Cache を `gcloud` で作る | ONTAP モードのプールでは拒否された。CLI プロキシでコマンドの先頭に `set -privilege advanced;` を付けると通った（[write-back の要件と GCNV での作り方](#write-back-の要件と-gcnv-での作り方)）（2026-12-18） |
| CloudFormation でピアを作る | GCNV 側のクラスタピアを先に作る。作らずにデプロイすると、SvmPeer が CREATE_FAILED（`(no access)`）になり、ロールバックした。スタックを削除すると、FSx for ONTAP 側の SVM ピアとクラスタピアは消えるが、GCNV 側のクラスタピアは残り、REST で消す必要があった（AWS の API で消したときも同じ）。cfn-lint 1.56.2 は `AWS::FSx::ClusterPeer` を収録しておらず E3006 を返したが、`aws cloudformation validate-template` は通った（2026-12-18） |
| ピアの削除の順序 | Cache が残るまま SVM ピアを削除すると、API は受理し、非同期に ONTAP エラー 9896084 で拒否された。SVM ピアが残るままクラスタピアを削除すると、BadRequest が同期で返った。AWS 側で SVM ピアを消すと、GCNV 側の SVM ピアも消えた（2026-12-18） |
| ピア認証の設定を認証必須に戻せない | 無認証のクラスタピアが残っている。そのピアを削除すると戻せた（[AllowedSvmMode と無認証ピアの扱い](#allowedsvmmode-と無認証ピアの扱い)）（2026-12-19 0 時台） |
| Cache の SMB の待ち受けが約 1 秒に広がる | 存在しない名前を open し続けると、p50 が約 500 ms になった。`os.listdir()` で名前が出るのを確かめてから open するか、`smbclient` の `ls` を繰り返すと、数十 ms で見えた。広がりは、Linux の SMB クライアント（cifs.ko）が 1 秒に 1 回しか問い合わせないことで説明できる（[SMB の待ち受けの方法による値の違い](#smb-の待ち受けの方法による値の違い)）（2026-12-18） |
| ping が GCNV の NAS 用 LIF に通らない | セキュリティグループで、クライアント VM の範囲の ICMP を許可すると、FSx for ONTAP の NFS 用 LIF には通った。GCNV の NAS 用 LIF は、ICMP に 5 回とも応答しなかった。理由は確認していない（2026-12-18） |

### FlexCache の測定結果

転記元は、S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/fcb52268a8da28bed411bbb90124d6e91455a0b9/docs/ja/verification/flexcache-gcnv-data-path.md)です。この節の内容は、それぞれ 1 回の観測で、ほかの環境や条件へ一般化しません。この文書の証拠の区分（[証拠ポリシー](../evidence-policy.md)）は `documented` のままで、この節で引き上げません。

測定環境は、2 日で違います。2026-12-17 の Origin（FSx for ONTAP）は ONTAP 9.18.1P6 です。2026-12-18 は、FSx for ONTAP が ONTAP 9.19.1P4D3、GCNV が 9.19.1P5 です。マウントのオプションを除く環境と条件は、2026-12-17 と同じです。マウントのオプションは、2026-12-17 の分の全体を記録していないため、同じとは言えません。2026-12-18 の SMB のマウントには、`vers=3.0,cache=none` に加えて、`actimeo=1,closetimeo=1,serverino,soft` が既定で付きました。ONTAP のバージョンが違うため、2 日の値は同じ表に並べません。

日付の基準は次のとおりです。2026-12-18 以降の測定は日本時間です。無認証のクラスタピアの測定（認証必須に戻す順序の実行を含む）だけは、日本時間の 2026-12-19 0 時台（UTC では 2026-12-18）に行いました。2026-12-17 の測定は、時刻の基準を記録していません。

#### Origin への書き込みが Cache で読めるまで

条件は、上の表のとおりです（2026-12-17）。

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

SMB の値は、読み方で変わりました。Cache の SMB を、まだ無いファイル名を open し続ける方法で待ち受けると、p50 は 466〜548 ms、範囲は 29〜1,026 ms でした。`os.listdir()` で名前が出るのを確かめてから open する方法では、p50 39 ms でした。この 39 ms と、上の表の p50 48.9 ms は、別の測定回の値で、同じ条件の再測定ではありません。約 1 秒に広がる分は、Cache での見え方の遅れではなく、読む側の方法で出ています。2026-12-17 の値だけでは、原因が cifs.ko のクライアント側か、ONTAP の CIFS サーバー側かを分けられません。クライアントの再検証の間隔で説明できることは、2026-12-18 の測定で確かめました（[SMB の待ち受けの方法による値の違い](#smb-の待ち受けの方法による値の違い)）。

2 台の VM の値は、NTP で同期した時刻の突き合わせで、数 ms の誤差を見込みます。S3-Burst-on-ONTAP-Files にある、FSx for ONTAP どうしの記録（同一リージョンの VPC ピアリング、同一サブネットのクライアント）とは、経路とクライアントの条件が違うため、この表に並べません。

#### write-back の Cache の書き込み時間

条件（2026-12-18）: 同じ VM、NFSv3（`actimeo=0`）、64 B の新しいファイル、並列度 1、n=30。3 つの書き込み先を交互に測りました。fsync の列は 1 回目の実施の値で、2 回目の fsync の p50 は、3 つの書き込み先とも 1 回目との差が 0.1 ms 以内でした。「Cache に書いて Origin で読めるまで」の列は、1 回の実施だけの値です。タイムアウトは 0 件でした。

| 書き込み先 | fsync が返るまでの p50（範囲、ms） | Cache に書いて Origin で読めるまでの p50（範囲、ms） |
|---|---|---|
| write-back の Cache | 9.18（9.01〜10.16） | 59.21（57.94〜60.54） |
| write-around の Cache | 4.56（4.41〜4.71） | 50.67（49.49〜52.15） |
| Origin に直接 | 4.34（4.13〜4.51） | 該当なし（Cache を経由しない） |

open から close までの p50 は、write-back の Cache と write-around の Cache で同じ（約 28 ms）でした。

この条件（64 B の新しいファイルを 1 つずつ書く）では、write-back は書き込みの時間を短くしませんでした。fsync が返るまでの時間は、write-around より長くなりました。write-back の fsync は Origin への往復を待たないと予想しましたが、実際は待ちました。fsync が長くなった理由は確認していません。書き込みの委任を Origin から取る往復が、write-back では fsync に、write-around では close に現れる可能性がありますが、パケットを取っていないので確かめていません。

Cache に書いたファイルを、アイドルで待ってから Origin で最初に stat した時間（各待ち時間 n=2）は、30 秒後と 150 秒後が、Origin に直接書いたファイルの stat（対照）より 8〜12 ms 長く、360 秒後は対照とほぼ同じでした。各待ち時間 n=2 のため、反映の周期は決められませんでした。

#### SMB の待ち受けの方法による値の違い

条件（2026-12-18）: Cache の SMB（NTFS、workgroup、`vers=3.0,cache=none`）、同じ VM、n=30。

| 待ち受けの方法 | p50（範囲、ms） |
|---|---|
| (a) 存在しない名前を open し続ける | 498（29〜1,009） |
| (b) `os.listdir()` で名前が出るのを確かめてから open する | 41（25〜56） |
| (c) `smbclient` の `ls` を、存在するまで繰り返す | 37（9.6〜248） |

(c) の `ls` 1 回の起動の費用は、既知のファイルで p50 58 ms（53〜132）でした。費用を引くと値が負になるので、引いた値は使いません。

(a) の方法で、マウントのオプションを替えた結果は、次のとおりです。

| マウントのオプション | p50（範囲、ms） |
|---|---|
| 既定 | 532（36〜1,020） |
| `noserverino` | 518（33〜1,016） |
| `nosharesock` | 528（35〜1,028） |
| `actimeo=0,acdirmax=0` | 527（38〜1,034） |

この表の「既定」は、Cache をアンマウントして既定のオプションで再マウントしたあとの、別の実行の値です。上の表の (a) の 498 ms とは別の実行で、差は約 33 ms です。

Cache を介さない対照として、書き手を `smbclient put` にして、Origin の SMB を (a) の方法で待つと、p50 は 532 ms（17〜998）でした。同じ書き手で Cache を待つと、p50 は 483 ms（13〜1,001）でした。書き手と待ち受けが同じマウントの Origin は p50 3.7 ms でした。自分が作ったファイルがクライアントのキャッシュに入った可能性がありますが、確認していません。この行は広がりの有無を示さないので、対照としては使いません。

通信量は、存在しない名前を 10 秒間 open し続けると、約 100 万回の open に対して、`/proc/fs/cifs/Stats` の CREATE が 10 回増えました（1 秒に 1 回）。同じ区間の tcpdump は 31 行でした。1 回の open は約 9 µs で、サーバーの応答待ちではありません。

広がりは、cifs.ko（Linux の SMB クライアント）が、存在しない名前を 1 秒に 1 回しかサーバーへ問い合わせないことで説明できます。Cache を介さない Origin への対照でも同じ広がりが出て、待ち受けの方法を変えると消えました。一方、ONTAP の CIFS サーバー側の寄与が 0 であることは、この対照では分離できていません。upstream の Linux v6.1 の `fs/cifs/dir.c` にある `cifs_d_revalidate` は、存在しない名前（negative dentry）を固定の 1 秒で再検証し、`actimeo` を参照しません（2026-12-18 にソースを読みました）。VM のカーネルは Debian 6.1.0-58 で、このソースとの差分は確認していません。p50 が約 500 ms なのは、1 秒周期の半分にあたります。30 回の待ち時間は、試行ごとに約 43 ms ずつ増え、1 秒付近で折り返しました。書き手の周期（約 3.04 秒）を待ち受けの周期（1 秒）で割った余りが約 0.04 秒なので、位相が毎回少しずつずれる計算になり、この形と矛盾しません。書き手の周期を変えた確認はしていません。Cache への反映は、`listdir` か `smbclient` で待てば数十 ms で見えました。

#### 往復時間

条件（2026-12-18）: 同じ VM から、FSx for ONTAP の NFS 用 LIF と GCNV の NAS 用 LIF へ。セキュリティグループで、VM の範囲の ICMP を許可しました。

| 測定 | FSx for ONTAP の NFS 用 LIF | GCNV の NAS 用 LIF |
|---|---|---|
| ICMP の ping（100 回、間隔 0.2 秒、損失 0%） | min 3.721、avg 3.950、max 5.780 ms（mdev 0.205） | 応答なし（5 回中 0 回）。理由は確認していない |
| TCP 2049 の接続と切断の p50（n=100、2 回の実施） | 4.70 ms、4.56 ms | 1.44 ms、1.65 ms |

GCNV の NAS 用 LIF の名前は `ilbnas` で、内部ロードバランサを思わせます。TCP 接続を受ける箇所が ONTAP のノードより VM に近く、この値が ONTAP のノードまでの往復ではない可能性があります。ICMP が通らず、ONTAP のノードまでの往復は直接測れていないので、確認していません。

2026-12-17 の測定の「Origin の NFS → Cache の NFS」の p50 21.7 ms と、FSx for ONTAP への ping の avg 3.95 ms（2026-12-18）は、ONTAP のバージョンが違う日の値なので、比べません。21.7 ms に NFS の何回の往復が含まれるかは、パケットを取っていないので分かりません。

### FlexCache で測っていないこと

次の項目は、2026-12-17 と 2026-12-18 のどちらの測定でも測っていません。「理由の分類」は、測っていない理由が技術的な難しさ、時間、範囲外のどれかを示します。

| 項目 | 理由の分類 | 補足 |
|---|---|---|
| GCNV の NAS 用 LIF が ICMP に応答しない理由 | 技術的に難しい | クライアントの VM から、GCNV の NAS 用 LIF に ICMP が通りませんでした（5 回、すべて損失）。理由は確認していません。FSx for ONTAP の NFS 用 LIF には、セキュリティグループで VM の範囲を許可すると通りました |
| 往復時間の内訳（NFS の何回の往復か） | 時間 | パケットを取っていません |
| 並列度を上げた測定、大きなファイル、スループット | 範囲外 | この測定は、64 B のファイル 1 件を、並列度 1 で測りました |
| write-back の、大きなファイル、同じファイルへの繰り返しの書き込み、並列度、SMB | 時間 | write-back は、64 B の新しいファイルを 1 つずつ書く NFSv3 だけを測りました |
| write-back の、障害時の未反映データの扱い | 範囲外 | データを失う操作のため、測っていません |
| write-back の反映の周期 | 時間 | アイドルで待つ測定は、各待ち時間 n=2 でした |
| ONTAP の CIFS サーバー側の寄与が 0 であること | 時間 | 待ち受けの方法を変える対照だけで、サーバー側の寄与は分離していません。パケットの中身は取っていません |
| SMB の待ち受けで、書き手の周期を変えた位相の確認、`closetimeo` などほかのマウントのオプション | 時間 | 位相の説明は、書き手の周期（約 3.04 秒）と待ち受けの周期（1 秒）から考えたもので、確認していません |
| `cluster peer modify -auth-status-admin use-authentication` の実行 | 範囲外 | 両側に同じパスフレーズを置く操作が要ります |
| ONTAP から作った SVM ピアが AWS の describe に現れる条件 | 時間 | 最長の観察は約 5 分（`NONE`）で、その間は現れませんでした |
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
