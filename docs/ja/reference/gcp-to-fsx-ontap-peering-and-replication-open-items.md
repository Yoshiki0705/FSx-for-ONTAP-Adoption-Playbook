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

FlexCache のうち、FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする向きは、別リポジトリ S3-Burst-on-ONTAP-Files に、2026-12-17、12-18、12-19 の 3 日それぞれ 1 回の実機の測定記録があります（[FlexCache の測定結果](#flexcache-の測定結果)）。Google Cloud NetApp Volumes を Origin とする向きは、2026-12-19 に NFS（64 B）を 1 回測った記録だけがあり、SMB、並列度、他のファイルサイズは未測定です。SnapMirror と Reverse Resync は、実機の記録がなく open です。クラスターピアリングと SVM ピアリングについて、公開手順として確定した記述は、この文書にありません。ただし、FSx for ONTAP 側の作成経路（AWS の API、コンソール、CloudFormation）ごとに、Google Cloud NetApp Volumes と組めた観察を 1 回ずつ載せています（[ピアの作成経路の比較](#ピアの作成経路の比較)）。

同じ配置（FSx for ONTAP を Origin、Google Cloud NetApp Volumes を Cache）を、2026-12-18 に、より新しい ONTAP のバージョン（FSx for ONTAP 9.19.1P4D3、Google Cloud NetApp Volumes 9.19.1P5。2026-12-17 は FSx for ONTAP 9.18.1P6）でも測っています。各項目 1 回の観測です。この測定で分かったことは、次の 4 点です。日付は日本時間で、4 点目の測定だけは 2026-12-19 の 0 時台（UTC では 2026-12-18）に行いました。条件と数値は[FlexCache の測定結果](#flexcache-の測定結果)にあります。

- Cache の SMB で約 1 秒に広がる分は、Linux の SMB クライアント（cifs.ko）が、存在しない名前を 1 秒に 1 回しかサーバーへ問い合わせないことで説明できます。待ち受けの方法を変えると広がりが消えたので、Cache での見え方の遅れではありません。サーバー側の遅延（ネットワークの往復と ONTAP の処理を含む）との切り分けは、次の 2026-12-19 の測定にあります。
- write-back の Cache は、64 B の新しいファイルを 1 つずつ書く条件で、書き込みの時間を短くしませんでした。fsync（書いたデータをストレージへ確定させる OS の呼び出し）が返るまでの p50 は、write-around の Cache の約 2 倍でした。
- AWS 側のクラスタピアと SVM ピアは、AWS の API、コンソール、CloudFormation のどれでも作成でき、Google Cloud NetApp Volumes と組めました。AWS 側の作成に ONTAP の CLI は使いませんでした。
- 認証のないクラスタピアを作れた経路は、ONTAP の CLI（`-no-authentication true`）だけでした。そのピアが残る間は、ONTAP のピア認証の設定（`cluster peer policy` の `is-unauthenticated-access-permitted`）を、認証必須（false）に戻せませんでした。

2026-12-19 には、同じ配置で次の 6 点を測っています（各項目 1 回の観測。日付と時刻は日本時間）。条件と数値は[FlexCache の測定結果](#flexcache-の測定結果)にあります。

- 認証ありのクラスタピアは、AWS の API、コンソール、CloudFormation のどれでも作れました。Google Cloud NetApp Volumes 側は ONTAP REST で作れ、CLI プロキシの `cluster peer create` は約 2 秒で `Interrupted` になりました。AWS の API が available を返したのは、AWS 側の作成から 4 分 22 秒から 12 分 19 秒後でした。ONTAP 側は Google Cloud NetApp Volumes 側の作成の 8〜12 秒後の確認で Available / ok だったので、Google Cloud NetApp Volumes 側の作成からでは 2 分 28 秒から 11 分 20 秒後（各 1 回）です。
- コールドな Cache の NFS 読み取り 1 回は 9 RPC で、応答時間の合計は p50 18.30 ms でした（64 B、並列度 1、n=30、`actimeo=0`）。
- Google Cloud NetApp Volumes を Origin、FSx for ONTAP を Cache とする NFS（64 B、並列度 1、n=30）で、Origin への書き込みが Cache で読めるまでは p50 49.5 ms でした。
- AWS Managed Microsoft AD に参加させた FSx for ONTAP と Google Cloud NetApp Volumes の SVM で、NTLMv2 と Kerberos のどちらでも、Cache と Origin に SMB でマウントできました。約 1 秒の間隔は、認証方式が変わっても同じでした。
- SMB で、約 1 秒はクライアント側の遅延（client-side latency。応答を受け取ってから次の要求を出すまでの、クライアント内部の待ち）に出ました。サーバー側の遅延（server-side latency。要求を送ってから応答を受け取るまでのうち、クライアント内部の待ちを除いたもの。ネットワークの往復と ONTAP の処理を含む）は、存在しない名前への要求で p50 0.39 ms でした（Cache、n=30）。
- 4 KiB のファイル 10,000 個の読み取りは、Google Cloud NetApp Volumes のプールの IOPS 上限（1,024）で頭打ちになった条件があり、Cache の files/s は FlexCache 自体の上限ではありません。上限を 8,192 IOPS に引き上げた同じ手順では、頭打ちが解けました。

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
| Cluster source | FSx for ONTAP または Google Cloud NetApp Volumes | `<source-cluster>` | source | 非公開の記録で確定が必要 |
| SVM source | FSx for ONTAP または Google Cloud NetApp Volumes | `<source-svm>` | source | 非公開の記録で確定が必要 |
| SnapMirror source volume | FSx for ONTAP | `<snapmirror-source-volume>` | FSx for ONTAP → Google Cloud NetApp Volumes | 手順の対象候補 |
| Google Cloud NetApp Volumes destination volume | Google Cloud NetApp Volumes | `<gcnv-destination-volume>` | destination | provider API の照合が必要 |
| Reverse destination | FSx for ONTAP | `<reverse-destination-volume>` | Google Cloud NetApp Volumes → FSx for ONTAP | DP/read-only の確認が必要 |
| FlexCache origin volume | `<provider>` | `<origin-svm>:<origin-volume>` | origin | 方向と volume type を非公開の記録で確定する。Google Cloud NetApp Volumes が origin になれるのは ONTAP-mode のみ |
| FlexCache cache volume | `<provider>` | `<cache-svm>:<cache-volume>` | cache | Google Cloud NetApp Volumes 側の作成 interface は公開資料にある。identity と owner は非公開の記録で確定が必要 |

この表の値を、既存の実リソース名から推測して埋めてはいけません。非公開の記録と provider の read-only response で一致を確認します。

## クラスターピアリング

> **Status: open**
>
> Google Cloud NetApp Volumes 側の initiate interface、FSx for ONTAP 側の acceptance interface、generated ONTAP command、passphrase の受け渡し、expiry の判定を、この文書の公開手順として確定していません。これらを確定するには、現在の Google Cloud NetApp Volumes の公開 API/CLI 仕様、FSx for ONTAP の ONTAP CLI/REST 仕様、実際の response record が必要です。

必要な解決入力

- Google Cloud NetApp Volumes replication resource の完全な resource name。
- API method、request body、非同期 Operation の完了判定。
- `hybridPeeringDetails` 相当の response fields。
- generated command の正確な syntax と passphrase prompt。
- FSx for ONTAP 側で実行する actor、selector、pre-state、post-state。
- 両クラスタで同じ peer identity、intercluster address、availability、authentication を確認する方法。

以下は**実行コマンドではありません**。不足している入力を整理する非実行テンプレートです。

```text
Google Cloud NetApp Volumes replication resource: <resource-name>
Google Cloud NetApp Volumes method: <documented-method>
FSx for ONTAP acceptance interface: <documented-cli-or-rest-interface>
Peer cluster identity: <peer-cluster>
Peer intercluster addresses: <peer-addresses>
Passphrase handoff: <approved-private-channel>
Expiry predicate: <documented-expiry-field-and-condition>
```

## SVM ピアリング

> **Status: open**
>
> Google Cloud NetApp Volumes が initiate した SVM peer request を FSx for ONTAP がどの正式インターフェースで accept するか、対象 SVM/peer SVM の exact selector、applications、両側の post-state をこの公開文書では確定していません。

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

この結果は、SVM peer と SnapMirror relationship が存在することを示します。cluster peer の `Unavailable` が残っているため、この read-only 確認だけでは end-to-end の replication 成立や Reverse Resync の実行可否を証明しません。関係の作成と Reverse Resync の記録は、[SnapMirror と Reverse Resync の実機の記録](#snapmirror-と-reverse-resync-の実機の記録)にあります。新しい relationship の作成、break、resync、FlexCache の作成には進みません。

## FlexCache

> **Status: open**（このリポジトリの実環境の記録と、Google Cloud NetApp Volumes を Origin とする向き）
>
> - FSx for ONTAP を Origin、Google Cloud NetApp Volumes（ONTAP モード）を Cache とする向きには、別リポジトリ S3-Burst-on-ONTAP-Files に、2026-12-17 に 1 回実機で測った記録があります（HA VPN 経由。NFS、SMB、S3 Access Points）。2026-12-18 には、より新しい ONTAP のバージョンで write-back、ピアの作成経路、SMB の約 1 秒の原因を測りました。2026-12-19 には、認証ありのクラスタピア、NFS の RPC の内訳、Google Cloud NetApp Volumes を Origin とする向き、Active Directory 参加の SMB、遅延の発生箇所、小さいファイルの読み取りを測りました。内容は [FlexCache の測定結果](#flexcache-の測定結果)にあります。いずれも 1 回の観測で、一般化しません。要約は[クロスクラウドのノート](../domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md#構成ごとの確認状況)にもあります。
> - Google Cloud NetApp Volumes を Origin とする向きには、S3-Burst-on-ONTAP-Files に、2026-12-19 に NFS（64 B）を 1 回測った記録があります。SMB、並列度、他のファイルサイズの記録はありません。SnapMirror は、FlexCache とは別に 1 回の記録があります（[SnapMirror と Reverse Resync の実機の記録](#snapmirror-と-reverse-resync-の実機の記録)）。
> - このリポジトリ自身の記録は、FlexCache 用の Origin ボリュームを SnapMirror 用のボリュームとは別に FSx for ONTAP 側へ用意し、SVM ピアリングの applications に `flexcache` を含めたところまでです。Cache ボリュームの所有者、Origin と Cache の個々のリソースの識別子、読み書きのモード、作成後の Cache の状態は、このリポジトリの実環境では確認していません。

>
> **Google Cloud NetApp Volumes の公開ドキュメントの範囲**（2026-11-03 に確認。[Google Cloud NetApp Volumes の公開インターフェース](#google-cloud-netapp-volumes-の公開インターフェース)）: Google Cloud NetApp Volumes の公開ドキュメントは、次の 3 点を記載しています。
>
> - Cache の作成インターフェース: `gcloud beta netapp volumes create` の `--cache-parameters`
> - 作成後の確認: `gcloud beta netapp volumes describe` が返す `cacheParameters.cacheState`
> - 削除の前提: write-back を有効にしている場合は、先に無効化する
>
> 次の「FlexCache を始める前に決める項目」の表の「Creation interface」と「Post-state query」の行は、この 3 点で埋められます。

### 向きごとの確認状況

| 向き（Origin → Cache） | 確認状況 | 根拠と範囲 |
|---|---|---|
| FSx for ONTAP → Google Cloud NetApp Volumes（ONTAP モード） | 実機で各条件 1 回測定 | S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/ja/verification/flexcache-gcnv-data-path.md)。測定日は 2026-12-17、12-18、12-19（ONTAP のバージョンとプールの性能設定が日によって違いうる。条件は[FlexCache の測定結果](#flexcache-の測定結果)）、HA VPN 経由。それぞれ 1 回の観測 |
| Google Cloud NetApp Volumes（ONTAP モード）→ FSx for ONTAP | ドキュメント記載（`documented`）と、NFS の実機 1 回（2026-12-19） | Google Cloud NetApp Volumes の公開ドキュメント（2026-11-03 に確認）。実機では、S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/ja/verification/flexcache-gcnv-data-path.md)が、2026-12-19 に NFS（64 B、並列度 1、n=30）を 1 回測っています（[Google Cloud NetApp Volumes を Origin とする向きの書き込み時間](#google-cloud-netapp-volumes-を-origin-とする向きの書き込み時間)）。SMB と SnapMirror は open |

### FlexCache の方向別図

- [FlexCache: FSx for ONTAP origin → Google Cloud NetApp Volumes cache](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache-dark.svg)）
- [FlexCache: Google Cloud NetApp Volumes origin → FSx for ONTAP cache](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache-dark.svg)）

上の 2 つの図の「Open」の印は、Cache の作成と作成後の状態を、このリポジトリの実環境では確認していないことを示します。作成インターフェースが Google Cloud NetApp Volumes の公開ドキュメントにあることとは別です。SVM ピアリングの applications に `flexcache` が含まれることだけでは、Cache の作成に成功した証拠になりません。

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

### Google Cloud NetApp Volumes の公開インターフェース

**以下は Google Cloud NetApp Volumes の公開ドキュメントが書いている範囲です（2026-11-03 に確認）。実環境で通した記録ではありません。**

| 方向（Origin → Cache） | Cache の作成 | 作成後の確認 | 削除 |
|---|---|---|---|
| FSx for ONTAP → Google Cloud NetApp Volumes | [`gcloud beta netapp volumes create`](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/create-flexcache-volume) の `--cache-parameters` に、origin の cluster 名、SVM 名、volume 名、intercluster LIF の IP を渡す | `gcloud beta netapp volumes describe` が返す `cacheParameters.cacheState` を読む。`PENDING_CLUSTER_PEERING` なら返された `cluster peer create` を、`PENDING_SVM_PEERING` なら `vserver peer create` を、origin の FSx for ONTAP 側で実行する。1 分待って読み直し、Google Cloud NetApp Volumes のドキュメントは、`PEERED` になれば作成完了としています | 通常の volume と同じ手順で削除する。write-back を有効にしている場合は、先に無効化する（[Manage FlexCache volumes](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/manage-flexcache-volume)） |
| Google Cloud NetApp Volumes（ONTAP-mode）→ FSx for ONTAP | FSx for ONTAP 側で ONTAP の `volume flexcache create` を実行する。先に [ONTAP-mode のピアリング手順](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms)でクラスタと SVM をピアリングする | FSx for ONTAP 側の `volume flexcache show`、`cluster peer show`、`vserver peer show` | ONTAP の FlexCache relationship の削除手順に従う |

Google Cloud NetApp Volumes のドキュメントは、次の条件を書いています。

- Origin ボリュームでは、アクセス時刻の更新を無効にします。
- Cache のセキュリティスタイルは、Origin と同じにします。Cache のプロトコルで決まり、Cache は NFSv4.2 に対応しません。
- Cache は目標のサイズで作成し、小さく作って後から増やすことはしません。
- 通信の前提は SnapMirror とボリューム移行と共通で、移行や外部レプリケーションのために作ったネットワーク接続とクラスタピアリングを再利用できます。
- ピアリングが `PENDING_CLUSTER_PEERING` か `PENDING_SVM_PEERING` のまま 1 時間たつと、時間切れになります。IP の誤りの修正と再開には `gcloud beta netapp volumes establish-peering` を使います。
- ONTAP-mode のボリュームは、Google Cloud console と Google Cloud CLI では作成・参照・更新・削除できません。
- FlexCache は[リリースノート](https://docs.cloud.google.com/netapp/volumes/docs/release-notes)で 2025-09-24 に allow-listed GA（許可リスト登録が要る一般提供）としています。対象プロジェクトで有効かを先に確認します。

**上の公開インターフェースの表と条件を、実行手順として読まないでください。** Google Cloud NetApp Volumes が返すコマンドの構文が FSx for ONTAP の ONTAP バージョンでそのまま通るかは、このリポジトリに実行記録がなく、open です。`describe` の出力には passphrase が含まれるので、記録に残すときは伏せます。

### ピアの作成経路の比較

FSx for ONTAP 側のクラスタピアと SVM ピアを作る経路は、AWS の API、コンソール、CloudFormation の 3 つあります。Google Cloud NetApp Volumes と組む構成で、3 つとも作成できました（2026-12-18、各経路 1 回の観測。AWS 側の作成に ONTAP の CLI は使っていません）。入力項目は、[CreateClusterPeer の API リファレンス](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateClusterPeer.html)と [`AWS::FSx::ClusterPeer`](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-clusterpeer.html)で確認しました（2026-12-18 に全文を読みました）。どちらも `AllowedSvmMode` と `PassphraseSecretArn` を含みます。CloudFormation のリファレンスでは、`AllowedSvmMode` が必須、`PassphraseSecretArn` が任意と読めます。

| 経路 | 入力と呼び出し | クラスタピアが available になるまで | Google Cloud NetApp Volumes 側の accept から、SVM ピアが PEERED になるまで |
|---|---|---|---|
| AWS の API（boto3） | 呼び出しは 0.3 秒で返る。クラスタピアが無い状態で SVM ピアを作ると、BadRequest が同期で返る | 作成から約 10 分 | 日本時間 16:41:36 の accept の 1 分 24 秒後（16:43 の確認）は INITIATED、4 分 24 秒後（16:46 の確認）は PEERED（確認は分単位で、PEERED になった時刻は 16:43 から 16:46 の間） |
| コンソール | 入力項目は 3 つ。`AllowedSvmMode` の欄はなく、作成後の値は ALL。入力不足には項目ごとのメッセージが出る。作成後の失敗は、赤いフラッシュだけが出る | 約 3 分 49 秒 | 47 秒 |
| CloudFormation | Google Cloud NetApp Volumes 側のクラスタピアを先に作った 2 回目は、52 秒で成功した。先に作らなかった 1 回目は、SvmPeer が CREATE_FAILED（`(no access)`）になりロールバックした | 70 秒以内 | 約 5 分 |

各経路は 1 回ずつの観測で、所要時間の違いが経路による差かどうかは言えません。Google Cloud NetApp Volumes 側のクラスタピアを作った時刻なども、経路ごとに違います。

FSx for ONTAP のユーザーガイドは、クラスタピアが全 SVM を許可していれば、SVM ピアは承認の手順なしに有効になる、と書いています。FSx for ONTAP 側から作った SVM ピアは、この観測では Google Cloud NetApp Volumes 側の accept が必要でした（`AllowedSvmMode` ごとの結果は次の節）。

### AllowedSvmMode と無認証ピアの扱い

`AllowedSvmMode` の値は `ALL`、`NONE`、`SPECIFIED` です。`SPECIFIED` では `AllowedSvmIds` が必須です（API リファレンスで確認）。クラスタピアの describe は、どの値でも `AllowedSvmMode` を返しました。

次の表は、`AllowedSvmMode` ごとに SVM ピアを作った結果です（2026-12-18、各条件 1 回の観測）。

| `AllowedSvmMode` | FSx for ONTAP 側から AWS の API で作る SVM ピア | Google Cloud NetApp Volumes 側から ONTAP で作る SVM ピア |
|---|---|---|
| `ALL` | 作成できた | 約 10 秒で peered（承認なし） |
| `SPECIFIED`（対象の SVM を含む） | 作成できた | 約 7 秒で peered（承認なし） |
| `NONE` | 作成できた | Google Cloud NetApp Volumes 側が initiated、FSx for ONTAP 側が pending のまま |
| `SPECIFIED`（対象の SVM を含まない） | 作成できた | Google Cloud NetApp Volumes 側が initiated、FSx for ONTAP 側が pending のまま |

この観測で `AllowedSvmMode` が効いたのは、相手側の ONTAP から作る要求だけです。拒否のエラー文は出ませんでした。ONTAP から作った SVM ピアは、AWS の describe に現れませんでした。観察した時間は条件ごとに違い、`NONE` は約 5 分、`SPECIFIED`（対象の SVM を含む）は 2 分 45 秒、`SPECIFIED`（含まない）は約 20 秒でした。`ALL` は、観察した時間を記録していません。

認証のないクラスタピアについて、観測したことは次のとおりです（日本時間の 2026-12-19 0 時台、UTC では 2026-12-18。各 1 回）。

- 作れる経路は、ONTAP の CLI（FSx for ONTAP は ONTAP REST、Google Cloud NetApp Volumes は CLI プロキシ）の `-no-authentication true` だけでした。ピア認証の設定が false の間は、`Creation of an unauthenticated peering relationship is currently forbidden.` で拒否されます。両側のピア認証の設定を true にする必要があります。測定の開始前は、両側とも false でした。
- AWS の SDK（boto3）は、`PassphraseSecretArn` を省くと、送信前に `ParamValidationError` で拒否しました。SDK の検証を切って送ると、サービスは `BadRequest: ... Member must not be null` を返しました。CloudFormation は、省くと 4 秒で CREATE_FAILED になりました（リファレンスは任意と読めます）。Google Cloud NetApp Volumes の REST は、認証の項目を省くと ONTAP がパスフレーズを自動生成し、`authentication.in_use=none` は 400 でした。
- 無認証のピアは、AWS の API では `AuthenticationStatus` に State も InUse もなく、`AllowedSvmMode` は null でした。AWS の API に現れるまで 1〜2 分でした（1 回の観測）。
- ピア認証の設定を false に戻す操作は、無認証のピアが残る間、ONTAP エラー 4653209 で拒否されました。拒否文は、認証必須の設定に変えられない理由（無認証の関係が存在する）と、一覧と認証ありへの変更のコマンドを示します。

FSx for ONTAP 側のピア認証の設定を false に戻すまでに実行した、3 段の操作と結果は次のとおりです。各段の後で、ピア認証の設定を false に戻す操作を実行しました。S3-Burst-on-ONTAP-Files の検証記録は、成功した「ピア認証の設定を false に戻す操作」を 4 段目に数えて 4 段と呼びます。この表の 3 行は、その 1〜3 段です。

| 段 | 操作 | 直後に、ピア認証の設定を false に戻す操作を実行した結果 |
|---|---|---|
| 1 | Cache を削除する（unmount、offline、delete） | 拒否された |
| 2 | AWS の API で SVM ピアを削除する（約 30 秒） | 拒否された |
| 3 | AWS の API で無認証のクラスタピアを削除する（10 秒） | 成功した |

拒否される条件は、無認証のクラスタピアが残っているかどうかだけでした。Google Cloud NetApp Volumes 側のピア認証の設定も、無認証のピアが残る間は同じ文で拒否され、Google Cloud NetApp Volumes 側のピアを REST で削除すると false に戻せました。拒否文にある別の道（`cluster peer modify -auth-status-admin use-authentication` でピアを認証ありに変える）は、両側に同じパスフレーズを置く操作が要るため、実行していません。

### write-back の要件と Google Cloud NetApp Volumes での作り方

ONTAP のドキュメントが書いている write-back の要件は、次のとおりです。出典は、NetApp の 5 ページです。[概要](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-overview.html)と[有効化と管理の手順](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-writeback-enable-task.html)を 2026-12-18 に、[前提条件](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-prerequisites.html)、[ガイドライン](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-guidelines.html)、[アーキテクチャ](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-architecture.html)を 2026-12-19 に、それぞれ全文で読みました。

- ONTAP 9.15.1 以降（概要、前提条件）。ただし 9.15.1 は本番のワークロードに勧められておらず、Origin と Cache の両方で 9.17.1P1 以降が強く勧められています（前提条件、ガイドライン）
- 有効にするには、作成時に `-is-writeback-enabled true` を付けるか、`volume flexcache config modify` を使う。advanced 権限が要る（有効化と管理の手順）
- 削除の前に、無効にする（有効化と管理の手順）
- Origin ボリュームの空き容量が 20% 以下になると、write-around に自動で切り替わる（ガイドライン）
- NFSv3 での Origin への反映は、別の Cache からのアクセスがあったとき、またはファイルが 2 分以上アイドルのとき（最大 5 分）（アーキテクチャ）
- Cache が Origin から切断されると、Cache が書き込みの排他ロックの委任を持つファイルへの読み取りは、すべての拠点で止まります。切断が長引いたとき、管理者は Origin で委任を手動で取り消せますが、取り消すと、切断された Cache にあるそのファイルの未反映データは失われます（アーキテクチャ。ページは、手動の取り消しを、Cache と Origin の間の壊滅的な障害のときに限るよう書いています）

Google Cloud NetApp Volumes で ONTAP モードのプールに write-back の Cache を作るときの観測は、次のとおりです（2026-12-18、1 回の観測）。

- `gcloud netapp volumes create ... --cache-parameters ... write-back-enabled=true` は拒否されました。メッセージは `INVALID_ARGUMENT: cannot create volume in ONTAP Mode storage pool via the GCNV Create Volume API. Use the ONTAP Mode API ...` でした。
- CLI プロキシ（`gcloud netapp storage-pools execute`）では、コマンドの先頭に `set -privilege advanced;` を付けると、`volume flexcache create ... -is-writeback-enabled true` が通りました。付けないと `unable to parse command` になりました。作成は約 17 秒で、Origin 側の設定は不要でした。
- 直前に削除した同じ名前の再作成は、180 秒待つ必要がありました。

### FlexCache の構築時の TIPS

次の内容は、S3-Burst-on-ONTAP-Files の検証記録が書いている構築の順序とつまずいた点です。行の末尾に日付を付けた行は、2026-12-18 と 2026-12-19（日本時間）の測定で分かった点です。FSx for ONTAP を Origin、Google Cloud NetApp Volumes を Cache とする構成の 1 回の観測で、ほかの環境へ一般化しません。

作る順序は次のとおりです。

1. プライベート サービス アクセス（範囲は /20）
2. ストレージ プール（ONTAP モード）
3. HA VPN（トンネル 4 本、BGP）。Cloud Router のカスタム アドバタイズにプライベート サービス アクセスの範囲を追加する
4. クラスタピアと SVM ピア
5. FlexCache（Google Cloud NetApp Volumes 側が Cache）

| 場面 | 観測した動作と、記録にある対処 |
|---|---|
| クラスタピアのパスフレーズ | AWS が発行する値ではない。AWS 側には、Secrets Manager のシークレットの ARN で渡し、同じ値を Google の Secret Manager にも置いた。Google Cloud NetApp Volumes 側の `-generate-passphrase` は 1 時間で失効し、値が画面に出るため採らなかった |
| Google Cloud NetApp Volumes 側のクラスタピアの作成 | パスフレーズ認証のクラスタピアを作る `cluster peer create` は、CLI プロキシで対話入力を要したため使えず（2026-12-17）、ONTAP REST で作った。`-no-authentication true` を付けた `cluster peer create` は、CLI プロキシで実行できた（2026-12-19 0 時台）。パスフレーズ付きのピアも、CLI プロキシでは約 2 秒で `Interrupted` になり（標準入力にパスフレーズを流しても同じ）、ONTAP REST の `authentication.passphrase` で作れた（2026-12-19） |
| AWS 側の SVM ピアの State | API の State は、作成後しばらく INITIATED だった。その間も、ONTAP REST と Google Cloud NetApp Volumes の `vserver peer show` では peered だった。FSx for ONTAP のコンソールでは PEERED と表示された。FSx for ONTAP 側から作った SVM ピアは、Google Cloud NetApp Volumes 側の accept から約 6 秒で ONTAP 側が peered になり、API が PEERED を返したのは約 13 分 40 秒後と約 10 分 54 秒後だった（各 1 回、10 秒間隔の確認、2026-12-19） |
| Cache のサイズ | 最小サイズは 100 GB。20 GB ではジョブが失敗した |
| write-back の Cache を `gcloud` で作る | ONTAP モードのプールでは拒否された。CLI プロキシでコマンドの先頭に `set -privilege advanced;` を付けると通った（[write-back の要件と Google Cloud NetApp Volumes での作り方](#write-back-の要件と-google-cloud-netapp-volumes-での作り方)）（2026-12-18） |
| CloudFormation でピアを作る | Google Cloud NetApp Volumes 側のクラスタピアを先に作る。作らずにデプロイすると、SvmPeer が CREATE_FAILED（`(no access)`）になり、ロールバックした。スタックを削除すると、FSx for ONTAP 側の SVM ピアとクラスタピアは消えるが、Google Cloud NetApp Volumes 側のクラスタピアは残り、REST で消す必要があった（AWS の API で消したときも同じ）。cfn-lint 1.56.2 は `AWS::FSx::ClusterPeer` を収録しておらず E3006 を返したが、`aws cloudformation validate-template` は通った（2026-12-18） |
| ピアの削除の順序 | Cache が残るまま SVM ピアを削除すると、API は受理し、非同期に ONTAP エラー 9896084 で拒否された。SVM ピアが残るままクラスタピアを削除すると、BadRequest が同期で返った。AWS 側で SVM ピアを消すと、Google Cloud NetApp Volumes 側の SVM ピアも消えた（2026-12-18） |
| ピア認証の設定を認証必須に戻せない | 無認証のクラスタピアが残っている。そのピアを削除すると戻せた（[AllowedSvmMode と無認証ピアの扱い](#allowedsvmmode-と無認証ピアの扱い)）（2026-12-19 0 時台） |
| Cache の SMB の待ち受けが約 1 秒に広がる | 存在しない名前を open し続けると、p50 が約 500 ms になった。`os.listdir()` で名前が出るのを確かめてから open するか、`smbclient` の `ls` を繰り返すと、数十 ms で見えた。広がりは、Linux の SMB クライアント（cifs.ko）が 1 秒に 1 回しか問い合わせないことで説明できる（[SMB の待ち受けの方法による値の違い](#smb-の待ち受けの方法による値の違い)）（2026-12-18） |
| 同じ相手クラスターへのピア | 1 つのファイルシステムは、同じ相手クラスターへのクラスタピアを 1 本しか持てない。ピアが 1 本ある状態で、同じ `PeerAddresses` の `AWS::FSx::ClusterPeer` を作ると、4 秒で CREATE_FAILED になった。先に既存のピアを削除する（2026-12-19） |
| AWS の API の状態と ONTAP 側の状態 | ONTAP 側は Google Cloud NetApp Volumes 側の作成の 8〜12 秒後に Available / ok だったが、AWS の API が available を返すまでは 4 分 22 秒、9 分 37 秒、12 分 19 秒だった。`AWS::FSx::ClusterPeer` の CREATE_COMPLETE は 10 秒台で、相手側のピア作成や available を待たない。待ち時間は AWS の API の状態で見積もる（2026-12-19） |
| Google Cloud NetApp Volumes を Origin とする向きの作成 | Google Cloud NetApp Volumes 側の Origin ボリュームの作成には `-aggregate` が要る（省くと拒否）。FSx for ONTAP 側の Cache の作成には、ONTAP REST で `aggregates` が要る（省くと code 460770）。失敗した名前は 180 秒間は再利用できない（2026-12-19） |
| Active Directory 参加の SMB | Google Cloud NetApp Volumes 側の SVM に DNS の設定が前提で（workgroup では不要）、AD のセキュリティグループに、Google Cloud NetApp Volumes のプライベート サービス アクセスの範囲からの許可が要る。1 つの SVM の CIFS サーバーは 1 つで、workgroup のサーバーを先に削除する。Kerberos は IP アドレスでは使えず、`cifs/<FQDN>` が引けるように、DNS の A レコードかクライアントの `/etc/hosts` に FQDN を書く（2026-12-19） |
| Active Directory 参加の SMB の撤去 | Google Cloud NetApp Volumes 側の CIFS サーバーの削除は、REST の DELETE ではなく、CLI の `vserver cifs delete -skip-ad-account-delete true` を使った。AD のコンピューターアカウントは残るので、AD 側で別に削除する。FSx for ONTAP 側は、AD への secure な DNS の動的更新が有効だと削除が ONTAP のエラー 655637 で失敗した。AWS の `ActiveDirectoryConfiguration` は、ONTAP の CIFS サーバーを消しても describe に残った（2026-12-19） |
| ストレージ プールの性能の変更 | IOPS とスループットをまとめて大きく上げると失敗することがある。8,192 IOPS と 512 MiB/s、4,096 IOPS と 256 MiB/s の同時指定は `resource pool is currently exhausted` で失敗した。IOPS を 2,048、4,096、8,192 と段階的に上げ、スループットを 128 MiB/s に据え置く指定は成功した。負荷の測定の前に、プールの `totalIops` と `totalThroughputMibps` を確認する（2026-12-19） |
| ping が Google Cloud NetApp Volumes の NAS 用 LIF に通らない | セキュリティグループで、クライアント VM の範囲の ICMP を許可すると、FSx for ONTAP の NFS 用 LIF には通った。Google Cloud NetApp Volumes の NAS 用 LIF は、ICMP に 5 回とも応答しなかった。理由は確認していない（2026-12-18） |

### FlexCache の測定結果

転記元は、S3-Burst-on-ONTAP-Files の[検証記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/ja/verification/flexcache-gcnv-data-path.md)です。この節の内容は、それぞれ 1 回の観測で、ほかの環境や条件へ一般化しません。この文書の証拠の区分（[証拠ポリシー](../evidence-policy.md)）は `documented` のままで、この節で引き上げません。

測定環境は、日によって違います。2026-12-17 の Origin（FSx for ONTAP）は ONTAP 9.18.1P6 です。2026-12-18 と 2026-12-19 は、FSx for ONTAP が ONTAP 9.19.1P4D3、Google Cloud NetApp Volumes が 9.19.1P5 です。2026-12-18 は、マウントのオプションを除く環境と条件が、2026-12-17 と同じです。2026-12-19 の条件は、後の各項目に書きました。マウントのオプションは、2026-12-17 の分の全体を記録していないため、同じとは言えません。2026-12-18 の SMB のマウントには、`vers=3.0,cache=none` に加えて、`actimeo=1,closetimeo=1,serverino,soft` が既定で付きました。ONTAP のバージョンとプールの性能設定が日によって違いうるため、日をまたぐ値は同じ表に並べません。2026-12-17 と 2026-12-18 のプールの IOPS 設定は、記録がありません。

日付と時刻はすべて日本時間です。無認証のクラスタピアの測定（認証必須に戻す順序の実行を含む）は、日本時間の 2026-12-19 0 時台（UTC では 2026-12-18）に行いました。

#### Origin への書き込みが Cache で読めるまで

条件は、上の表のとおりです（2026-12-17）。

| 測定条件 | 値 |
|---|---|
| 測定日 | 2026-12-17（1 回の実施） |
| Origin | FSx for ONTAP（ap-northeast-1、SINGLE_AZ_1、ONTAP 9.18.1P6） |
| Cache | Google Cloud NetApp Volumes の ONTAP モード（asia-northeast1、Flex サービスレベル、1,024 GiB のストレージ プール） |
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

SMB の値は、読み方で変わりました。Cache の SMB を、まだ無いファイル名を open し続ける方法で待ち受けると、p50 は 466〜548 ms、範囲は 29〜1,026 ms でした。`os.listdir()` で名前が出るのを確かめてから open する方法では、p50 39 ms でした。この 39 ms と、上の表の p50 48.9 ms は、別の測定回の値で、同じ条件の再測定ではありません。約 1 秒に広がる分は、Cache での見え方の遅れではなく、読む側の方法で出ています。2026-12-19 のパケットでは、この約 1 秒がクライアント側の遅延に出ました（[遅延の発生箇所](#遅延の発生箇所)）。2026-12-17 の値だけでは、原因が cifs.ko のクライアント側か、サーバー側（ネットワークの往復と ONTAP の処理）かを分けられません。クライアントの再検証の間隔で説明できることは、2026-12-18 の測定で確かめました（[SMB の待ち受けの方法による値の違い](#smb-の待ち受けの方法による値の違い)）。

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

広がりは、cifs.ko（Linux の SMB クライアント）が、存在しない名前を 1 秒に 1 回しかサーバーへ問い合わせないことで説明できます。Cache を介さない Origin への対照でも同じ広がりが出て、待ち受けの方法を変えると消えました。Origin も Cache も ONTAP の CIFS サーバーなので、待ち受けの方法を変えたこの対照だけでは、サーバー側の遅延（server-side latency）とクライアント側の遅延（client-side latency）は分けられません。2026-12-19 のパケットでの分離は[遅延の発生箇所](#遅延の発生箇所)にあります。upstream の Linux v6.1 の `fs/cifs/dir.c` にある `cifs_d_revalidate` は、存在しない名前（negative dentry）を固定の 1 秒で再検証し、`actimeo` を参照しません（2026-12-18 にソースを読みました）。VM のカーネルは Debian 6.1.0-58 で、このソースとの差分は確認していません。p50 が約 500 ms なのは、1 秒周期の半分にあたります。30 回の待ち時間は、試行ごとに約 43 ms ずつ増え、1 秒付近で折り返しました。書き手の周期（約 3.04 秒）を待ち受けの周期（1 秒）で割った余りが約 0.04 秒なので、位相が毎回少しずつずれる計算になり、この形と矛盾しません。書き手の周期を変えた確認はしていません。Cache への反映は、`listdir` か `smbclient` で待てば数十 ms で見えました。

#### 往復時間

条件（2026-12-18）: 同じ VM から、FSx for ONTAP の NFS 用 LIF と Google Cloud NetApp Volumes の NAS 用 LIF へ。セキュリティグループで、VM の範囲の ICMP を許可しました。

| 測定 | FSx for ONTAP の NFS 用 LIF | Google Cloud NetApp Volumes の NAS 用 LIF |
|---|---|---|
| ICMP の ping（100 回、間隔 0.2 秒、損失 0%） | min 3.721、avg 3.950、max 5.780 ms（mdev 0.205） | 応答なし（5 回中 0 回）。理由は確認していない |
| TCP 2049 の接続と切断の p50（n=100、2 回の実施） | 4.70 ms、4.56 ms | 1.44 ms、1.65 ms |

Google Cloud NetApp Volumes の NAS 用 LIF の名前は `ilbnas` で、内部ロードバランサを思わせます。TCP 接続を受ける箇所が ONTAP のノードより VM に近く、この値が ONTAP のノードまでの往復ではない可能性があります。ICMP が通らず、ONTAP のノードまでの往復は直接測れていないので、確認していません。

2026-12-17 の測定の「Origin の NFS → Cache の NFS」の p50 21.7 ms と、FSx for ONTAP への ping の avg 3.95 ms（2026-12-18）は、ONTAP のバージョンが違う日の値なので、比べません。21.7 ms に NFS の何回の往復が含まれるかは、パケットを取っていないので分かりません。

#### 認証ありのクラスタピアと SVM ピアの所要時間

条件（2026-12-19、日本時間）: FSx for ONTAP 9.19.1P4D3 と Google Cloud NetApp Volumes 9.19.1P5、AWS ap-northeast-1 と Google Cloud asia-northeast1、HA VPN（トンネル 4 本はすべて UP）、`AllowedSvmMode` は `ALL`、`PassphraseSecretArn` あり。各経路 1 回です（AWS の API は同じ手順で 2 回）。`is-unauthenticated-access-permitted` は、FSx for ONTAP 側と Google Cloud NetApp Volumes 側の両方で false のままです。パスフレーズは AWS が発行する値ではなく、24 文字の乱数を Secrets Manager のシークレットに保存し、Google Cloud NetApp Volumes 側に同じ値を入力しました。

| 経路 | AWS 側の作成から、AWS の API が available を返すまで | Google Cloud NetApp Volumes 側の作成から、ONTAP 側が Available / ok になるまで |
|---|---|---|
| AWS の API（1 回目） | 4 分 22 秒（10 秒間隔の確認） | 約 8 秒 |
| コンソール | 9 分 37 秒 | 約 12 秒 |
| AWS の API（2 回目、同じ手順） | 12 分 19 秒 | 10〜12 秒 |
| CloudFormation | `AWS::FSx::ClusterPeer` は 10 秒で CREATE_COMPLETE（スタック全体で 11 秒）。AWS の API が available になった時刻は、約 5 分のあいだのどこかで、その間は確認していない | Google Cloud NetApp Volumes 側を作り直した後、約 12 秒 |

- Google Cloud NetApp Volumes 側は、CLI プロキシの `cluster peer create` が約 2 秒で `Interrupted` になりました（標準入力にパスフレーズを 2 回流しても同じ）。ONTAP REST の `authentication.passphrase` を含む本文で作れ、作成後の `cluster peer show -instance` は Administrative `use-authentication`、Operational `ok`、Encryption Protocol `tls-psk` でした。
- CloudFormation では、AWS 側の作成開始の約 2 秒後に Google Cloud NetApp Volumes 側を REST で作ると、両側とも 10 分以上 unavailable / authentication pending のままでした。理由は確認していません（1 回の観測）。Google Cloud NetApp Volumes 側を削除して作り直すと、約 12 秒後に Available / ok になりました。
- ピアが 1 本ある状態で、同じ `PeerAddresses` の `AWS::FSx::ClusterPeer` を作ると、4 秒で CREATE_FAILED になりました。既存のピアは影響を受けませんでした。
- シークレットには、`fsx.amazonaws.com` に `secretsmanager:GetSecretValue` を許可し、条件に `aws:SourceAccount` を付けたポリシーがありました。ポリシーが無いときの挙動は試していません。
- SVM ピア（FSx for ONTAP 側から作成）は、Google Cloud NetApp Volumes 側の `vserver peer accept` から ONTAP 側が peered になるまで約 6 秒でした。AWS の API が PEERED を返したのは、accept の約 13 分 40 秒後と約 10 分 54 秒後でした（10 秒間隔の確認、各 1 回）。
- 読み取れるのは、認証ありのクラスタピアを 3 経路のどれでも作れたことと、AWS の API の状態が、ONTAP 側が Available / ok になった後、Google Cloud NetApp Volumes 側の作成から 2 分 28 秒から 11 分 20 秒後に available になったことです。遅れの原因、他のリージョンでの時間は、分かりません。

#### NFS 読み取りの RPC の内訳

条件（2026-12-19）: FSx for ONTAP 9.19.1P4D3（Origin）と Google Cloud NetApp Volumes 9.19.1P5（Cache）、NFSv3 `actimeo=0`、64 B の新しいファイル、並列度 1、n=30、タイムアウト 0 件、Google Compute Engine の e2-small から。書き込みは Origin の NFS 用 LIF、読み取りは Cache の NAS 用 LIF に向け、`tcpdump` と `tshark` で要求から応答までを測りました。

| 項目 | 値 |
|---|---|
| 書き終えてから Cache を読む往復全体（キャプチャなし） | p50 19.88 ms（min 19.3、p95 20.69、max 22.06） |
| 同じ方法で `tcpdump` を取りながら | p50 19.90 ms、p95 20.57 ms |
| コールドな読み取り 1 回の RPC | 9 つ（GETATTR 5、ACCESS 2、LOOKUP 1、READ 1）。応答時間の合計は p50 18.30 ms |
| LOOKUP（Cache に無い名前） | p50 8.44 ms |
| READ（64 B） | p50 4.17 ms |
| GETATTR（5 回のうち 1 回が遅い） | p50 0.19 ms、p95 4.63 ms（遅い 1 回は約 4.7 ms） |
| ACCESS | p50 0.21 ms |
| 同じファイルをすぐ再読み取り（ウォーム） | p50 2.09 ms。RPC は GETATTR のみ |

- FSx for ONTAP の Origin 側のカウンター（REST）は、Cache のコールドな読み取り 30 件の間に、total_ops が +110（1 操作あたり約 0.16 ms）でした。`nfs.*` の ops は 0 でした。
- 取れなかった統計があります。FSx for ONTAP の `flexcache_per_volume` は REST で 404、`private/cli/statistics` は 403 でした。Google Cloud NetApp Volumes の REST プロキシは 400、CLI プロキシの `statistics show` は `unable to parse command` で、Cache 側の統計は取れていません。
- 約 4.7 ms の応答は、VM から FSx for ONTAP への ping（2026-12-19 の測定の開始時に 3.2〜5.6 ms。回数は記録なし）の 1〜2 回分に近い値です。Cache から Origin への通信は VM から見えないので、数値の符合から見た推定で、確認していません。

#### Google Cloud NetApp Volumes を Origin とする向きの書き込み時間

条件（2026-12-19）: NFSv3 `actimeo=0`、64 B、並列度 1、n=30、タイムアウト 0 件。Origin は Google Cloud NetApp Volumes の UNIX ボリューム（100 GB）、Cache は FSx for ONTAP の FlexCache（100 GB）。VM は Google Cloud NetApp Volumes と同じ Google Cloud のリージョンにあります。

| 測定 | min（ms） | p50（ms） | max（ms） |
|---|---|---|---|
| Origin（Google Cloud NetApp Volumes）に書く → Cache（FSx for ONTAP）で読む | 45.3 | 49.5 | 55.1 |
| 対照: Origin（Google Cloud NetApp Volumes）に書く → 同じ Origin で読む | 1.7 | 2.1 | 2.6 |
| Cache（FSx for ONTAP）に書く → Origin（Google Cloud NetApp Volumes）で読む | 2.2 | 2.8 | 3.3 |

Cache に書く向きの 2.8 ms は、fsync が返ったあとから測り始める方法の値で、Cache から Origin への転送を含む書き込み自体の時間ではありません。対照の 2.1 ms は VM と同じ側の ONTAP への往復で、2026-12-17 の対照（Origin が VPN の先）と並べて向きの優劣を言う根拠にはなりません。値が 2 つの山（45〜46 ms と 49〜51 ms）に分かれた理由は確認していません。作成の制約は[FlexCache の構築時の TIPS](#flexcache-の構築時の-tips)にあります。

#### Active Directory 参加の SMB の検出時間

条件（2026-12-19 の 16:22〜16:37）: n=30、64 B、各条件 1 回、タイムアウト 0 件。Origin は FSx for ONTAP の NTFS ボリューム、Cache は Google Cloud NetApp Volumes の FlexCache で、どちらも AWS Managed Microsoft AD（ドメイン `corp.gcnv-test.local`）に参加しています。VM（Debian 12、カーネル 6.1.0-58）の cifs.ko から、ドメインユーザーで `vers=3.0,cache=none` でマウントしました。NTLMv2 は Security type が RawNTLMSSP、Kerberos は Kerberos で、Dialect はどちらも 0x300 です。書き手は Origin のマウントへ 64 B を 3 秒間隔で書きます。待ち受けは、(a) 存在しない名前の open の再試行、(b) `os.listdir()` で名前を確かめてから open、(c) `smbclient` の `ls` の繰り返しです。

Cache の検出時間の p50（ms）は次のとおりです。

| 待ち受け | workgroup（NTLM、ローカルユーザー） | AD 参加の NTLMv2 | AD 参加の Kerberos |
|---|---|---|---|
| (a) open の再試行 | 501.0 | 550.8 | 490.8 |
| (b) listdir | 42.2 | 39.9 | 38.0 |
| (c) smbclient | 41.0 | 46.0 | 実施せず |

- 差の向きが条件でそろわず、この測定では認証方式による一貫した差は見えませんでした。同じ条件の繰り返しはしていないので、ばらつきの幅は分かりません。
- `smbclient` は、呼び出しごとに新しい TCP 接続と SMB2 セッションを作ります。Cache 側で、1 接続のサーバー側の遅延の合計は、workgroup が p50 2.72 ms、AD 参加の NTLMv2 が p50 10.46 ms でした。増えた理由は確認していません。
- 構成の違いは、Google Cloud NetApp Volumes 側の SVM に DNS の設定が要ること、AD のセキュリティグループに Google Cloud NetApp Volumes のプライベート サービス アクセスの範囲からの許可が要ることです。許可したポートは 15 種類を一括で許可した状態でだけ確認していて、必須の最小の集合は確認していません。
- 読み取れないことは、Origin 側（FSx for ONTAP）の Kerberos、`smbclient` の Kerberos、複数ドメインと信頼関係、大きな負荷です。

#### 遅延の発生箇所

条件（2026-12-19 の 13:22:52〜13:32）: 各条件 n=30、1 回の実施。Origin は FSx for ONTAP の NTFS ボリューム（workgroup の CIFS サーバー）、Cache は Google Cloud NetApp Volumes の FlexCache（セキュリティスタイル ntfs、workgroup の CIFS）。VM から cifs.ko（`vers=3.0,cache=none`）で、書き手は 64 B を 3 秒間隔で書きます。`tcpdump`（`tcp port 445`）と `tshark` で SMB2 を解析しました。

遅延は 2 つに分けて測りました。サーバー側の遅延（server-side latency）は、VM のパケット取得点で、SMB2 の要求を送ってから応答を受け取るまでの時間のうち、クライアント内部の待ちを除いたものです。ネットワークの往復と ONTAP の CIFS サーバーの処理を含みます。クライアント側の遅延（client-side latency）は、応答を受け取ってから次の要求を出すまでの、クライアント内部の待ちで、VM の cifs.ko、smbclient、Python で発生します。この取得で分けられるのは、この 2 つです。サーバー側の遅延に含まれるネットワークの往復と ONTAP の処理は、分けていません。

| 条件 | 要求 | サーバー側の遅延 p50 / p95（ms） | クライアント側の遅延 p50 / p95（ms） | 件数 |
|---|---|---|---|---|
| Cache (a) | CREATE が NOT_FOUND | 0.39 / 4.08 | 1003.4 / 1154.8（88 件すべて 100 ms 超） | 88 |
| Cache (a) | CREATE が成功 | 13.12 / 27.13 | 0.26 / 0.41 | 60 |
| Cache (b) | CREATE が成功 | 0.35 / 13.32 | 0.15 / 0.25 | 30,732 |
| Origin (a) | CREATE が NOT_FOUND | 3.56 / 3.75 | 986.6 / 1181.8（69 件が 100 ms 超） | 81 |

- (a) の Cache で、名前が見つからない CREATE への応答は p50 0.39 ms と短く、その後、cifs.ko が次の要求を出すまでに約 1 秒（p50 1,003 ms）空きました。この間、ONTAP の CIFS サーバーには要求が送られていません。約 1 秒は、サーバー側の遅延ではなくクライアント側の遅延に出ました。
- NOT_FOUND のサーバー側の遅延は、Cache（p50 0.39 ms）が Origin（p50 3.56 ms）より短い値でした。VM は Cache と同じ Google Cloud のリージョンにあり、Origin は VPN の先にあるので、差の約 3.2 ms は往復時間の差と符合します。ただし、往復と ONTAP の処理に分けた測定はないので、差のすべてが往復によるとは言えません。
- Cache で CREATE が成功する要求（書き込み後の初回）のサーバー側の遅延は p50 13.12 ms で、Cache が Origin に問い合わせた時間を含むと推定されますが、Cache と Origin の通信は VM から見えないので、未確認です。
- 約 1 秒の間隔が `actimeo` に由来するかは、この取得では `actimeo` を変えていないので確認していません（2026-12-18 は `actimeo=0` などにしても変わりませんでした）。

#### 多数の小さいファイルの読み取り

> **性能設定に関する注意**: 2026-12-19 の Cache は、IOPS の上限が 1,024、スループットの上限が 64 MiB/s のストレージ プール上にあります。Cache の条件のうち、RPC の数 ÷ 全体の時間が 1,030〜1,043 RPC/秒で頭打ちになったものがあり、その files/s は FlexCache 自体の性能や上限として読めません。プールを 8,192 IOPS / 128 MiB/s に引き上げた同じ手順の値を、右の列に並べました。

条件（2026-12-19、各条件 1 回）: 4 KiB の乱数のファイル 10,000 個（100 ディレクトリ × 100）を FSx for ONTAP 9.19.1P4D3 の UNIX ボリュームに作り、Google Cloud NetApp Volumes 9.19.1P5 の FlexCache から NFSv3 で読みます。クライアントは e2-small です。1 ファイルずつ open、EOF までの read、close を行います（cat 相当）。コールドは、条件ごとに新しい FlexCache ボリューム（100 GB）を作って最初の pass を測った値、ウォームは同じ Cache への 2 回目の pass です。毎 pass の前に `drop_caches` を実行しました。不良ファイルは 0 でした。`actimeo=0` は `vers=3,actimeo=0,nosharecache`、既定は `vers=3,nosharecache` です。Origin は同じ操作を FSx for ONTAP に直接実行した値です。

| 属性キャッシュ | 並列度 | 場所 | files/s（プール 1,024 IOPS / 64 MiB/s） | files/s（プール 8,192 IOPS / 128 MiB/s） |
|---|---|---|---|---|
| `actimeo=0` | 1 | Cache コールド | 55.0 | 未測定 |
| `actimeo=0` | 8 | Cache コールド | 102.9（頭打ち） | 292.5 |
| `actimeo=0` | 8 | Cache ウォーム | 102.9（頭打ち） | 855.9 |
| `actimeo=0` | 8 | Origin | 196.6 | 167.9 |
| `actimeo=0` | 32 | Cache コールド | 102.9（頭打ち） | 581.5 |
| `actimeo=0` | 32 | Cache ウォーム | 102.9（頭打ち） | 855.0 |
| `actimeo=0` | 32 | Origin | 775.4 | 667.2 |
| 既定 | 1 | Cache コールド | 53.7 | 未測定 |
| 既定 | 1 | Cache ウォーム | 345.3（頭打ち） | 未測定 |
| 既定 | 8 | Cache コールド | 323.6 | 291.2 |
| 既定 | 8 | Cache ウォーム | 340.4（頭打ち） | 3,111.6 |
| 既定 | 32 | Cache コールド | 328.6 | 579.9 |
| 既定 | 32 | Cache ウォーム | 322.6（頭打ち） | 3,021.6 |
| 既定 | 32 | Origin | 2,027 | 2,108.2 |

- コールドな cat の並列 1 は、属性キャッシュの設定によらず 1 ファイルあたり p50 18.0〜18.4 ms でした。RPC は LOOKUP と READ が 10,000 回ずつで、`actimeo=0` は既定の約 3.3 倍の RPC（100,000 対 30,206）でした。差はほぼ GETATTR です。
- 1,024 IOPS で全体が 97 秒に頭打ちだった `actimeo=0` の Cache（並列 8 と 32、コールドとウォーム）は、8,192 IOPS では 11.7〜34.2 秒に縮みました。同じ手順で値だけを変えたので、頭打ちはプールの設定によると言えます。
- 8,192 IOPS でも、並列 8 から 32 のコールドの files/s は約 2 倍で、4 倍にはなりませんでした。コールドの律速は、属性キャッシュではなく Origin への往復に見えます（推定、未確認）。
- プールの引き上げは、8,192 IOPS と 512 MiB/s の同時指定が `resource pool is currently exhausted` で失敗し、IOPS だけを段階的に上げる形で成功しました。スループットは 128 MiB/s までで、計画の 512 MiB/s には届いていません。
- 読み取れないことは、Cache の files/s の絶対値、スループット、4 KiB 以外のサイズ、10,000 を超える数、並列 32 を超える並列度です。`actimeo=0` のウォームが並列 8 でも 32 でも約 855 files/s（RPC 約 8,560 / 秒）で、設定値 8,192 を超えた理由は確認していません。

### ユースケース別に見る点

S3-Burst-on-ONTAP-Files の検証記録が、ユースケースごとに整理した点の要約です。出典は NetApp と Google Cloud の公開ドキュメントとブログで、転記元が 2026-12-19 に全文を読んでいます。このリポジトリは、出典を再確認していません。

| ユースケース | 見る点 | 測定での扱い |
|---|---|---|
| 多数の小さいファイル | 1 ファイルあたりの時間、1 秒あたりのファイル数、メタデータ操作の回数、Cache のヒットとミスの差 | 4 KiB × 10,000 ファイルで測定（上の「多数の小さいファイルの読み取り」） |
| 大きなファイル | スループット、Cache のサイズ（Origin の 10〜15% と Google Cloud NetApp Volumes のドキュメントが説明）、サービスレベル別の上限、ミスのときの VPN の帯域 | 測っていない。条件だけ |
| 書いてすぐ読む場合 | 書き込みが Origin で確定してから読めるまでの時間、write-back の有無 | 64 B を NFS と SMB で測定。NetApp のドキュメントは、書いてすぐ読むユースケースに write-back が向くと説明するが、64 B の新しいファイルを 1 つずつ書く条件では確かめられていない |
| 遠隔拠点からの読み取り | Cache とクライアントの距離、初回アクセス（ミス）の遅延 | 同一リージョン内の 1 組だけ。遠隔拠点は測っていない |

出典は、NetApp の [FlexCache の概要](https://docs.netapp.com/us-en/ontap/flexcache/index.html)、NetApp の[ブログ](https://www.netapp.com/blog/transform-eda-workflows-flexcache/)（小さいファイルの多い負荷でメタデータ操作が I/O の 60〜80% を占めるという、ベンダーの一般論。この構成の測定ではない）、Google Cloud NetApp Volumes の[計画のページ](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/plan-flexcache-volumes)、NetApp の write-back の[ユースケース](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-use-cases.html)です。Google Cloud NetApp Volumes の計画のページは、Cache のサイズを Origin の 10〜15% とし、スループットの上限を容量 1 GiB あたり Premium が 64 KiB/s、Extreme が 128 KiB/s と説明しています。この測定のプールは Flex で、Flex の上限の式は確認していません。

### FlexCache で測っていないこと

次の項目は、2026-12-17、12-18、12-19 のどの測定でも測っていません。「理由の分類」は、測っていない理由が技術的な難しさ、時間、範囲外のどれかを示します。

| 項目 | 理由の分類 | 補足 |
|---|---|---|
| Google Cloud NetApp Volumes の NAS 用 LIF が ICMP に応答しない理由 | 技術的に難しい | クライアントの VM から、Google Cloud NetApp Volumes の NAS 用 LIF に ICMP が通りませんでした（5 回、すべて損失）。理由は確認していません。FSx for ONTAP の NFS 用 LIF には、セキュリティグループで VM の範囲を許可すると通りました |
| Cache と Origin のあいだの通信の中身、Google Cloud NetApp Volumes の Cache 側の ONTAP の統計 | 技術的に難しい | VM から見えません。Google Cloud NetApp Volumes の REST は 400、CLI プロキシは `unable to parse command` でした |
| 大きなファイルの読み取り、スループット | 時間 | 小さいファイル（4 KiB）の読み取りだけを測りました |
| 10,000 を超えるファイル数、4 KiB 以外のサイズ、並列 32 を超える並列度 | 時間 | 小さいファイルの読み取りは、4 KiB × 10,000 ファイル、並列 1、8、32 だけです |
| プールのスループットを 128 MiB/s 超にした条件 | 技術的に難しい | 512 MiB/s の指定が `resource pool is currently exhausted` で失敗しました |
| QoS が数える操作の種類（約 8,560 RPC/秒が、設定値 8,192 IOPS を超えた理由） | 時間 | 確認していません |
| 64 B の書き込みの見え方で並列度を上げたとき | 時間 | 64 B の測定は並列度 1 です |
| write-back での、大きなファイル、同じファイルへの繰り返しの書き込み、並列度、SMB、小さいファイルの多数の読み取り | 時間 | write-back は、64 B の新しいファイルを NFSv3 で 1 つずつ書く条件だけを測りました |
| write-back の反映の周期 | 時間 | アイドルで待つ測定は、各待ち時間 n=2 でした |
| SMB の約 1 秒の間隔が `actimeo` に由来するか、書き手の周期を変えた位相の確認、`closetimeo` などほかのマウントのオプション | 時間 | 2026-12-19 の取得では `actimeo` を変えていません。位相の説明は確認していません |
| `cluster peer modify -auth-status-admin use-authentication` の実行 | 範囲外 | 両側に同じパスフレーズを置く操作が要ります |
| API と CloudFormation で、シークレットのリソースポリシーが無いときの挙動 | 時間 | 測定時のシークレットには、ポリシーがありました |
| AWS の API が available になるまでの時間の幅（4〜12 分）の原因 | 時間 | AWS の API の状態更新の間隔は、公開文書で確認していません |
| ONTAP から作った SVM ピアが AWS の describe に現れる条件 | 時間 | 最長の観察は約 5 分（`NONE`）で、その間は現れませんでした |
| Origin 側（FSx for ONTAP）の Kerberos、`smbclient` の Kerberos、AD 参加に必要な最小のポートの集合、AD 参加後に `smbclient` のサーバー側の遅延の合計が増える理由 | 時間 | Kerberos は Cache だけを測りました。ポートは 15 種類を一括で許可した状態でだけ確認しました |
| 複数ドメインと信頼関係、AD 参加の SMB での大きな負荷 | 範囲外 | 1 つのドメインで、64 B の測定だけです |
| Google Cloud NetApp Volumes を Origin とする向きでの SMB、並列度、64 B 以外のサイズ、Cache への書き込み自体の時間（Origin への転送を含む） | 時間 | NFS の 64 B で、書き込みの完了後から測り始めた値だけです |
| 64 B の書き込みの見え方で、`actimeo` を既定値にした NFS | 範囲外 | この測定のマウントは `actimeo=0` です。小さいファイルの読み取りは、`actimeo=0` と既定の両方を測りました |
| Cache 側の FPolicy と監査 | 範囲外 | この測定の対象は、読み書きが見えるまでの時間です |
| 遠隔拠点、他のリージョン、他のサービスレベル | 範囲外 | ap-northeast-1 と asia-northeast1 の組だけです |
| SnapMirror | 範囲外 | この測定は FlexCache だけです |

## SnapMirror と Reverse Resync

### SnapMirror と Reverse Resync の実機の記録

FSx for ONTAP と Google Cloud NetApp Volumes（ONTAP モード）の間で、SnapMirror の関係を作り、Break のあとに向きを逆にして同期し直したことが 1 回あります（2026-09-29〜10-06、`ap-northeast-1` と Google Cloud、HA VPN）。Google Cloud NetApp Volumes 側の操作は、Google Cloud 側の担当者が行いました。FSx for ONTAP 側の操作と確認は、このリポジトリの作者が行いました。

| 段階 | 日付（UTC） | 操作した側 | 記録に残る結果 |
|---|---|---|---|
| SVM ピア | 2026-09-29 | Google Cloud NetApp Volumes 側が作成し、FSx for ONTAP 側で `vserver peer accept` | `vserver peer show` で `peered`、applications は `snapmirror, flexcache` |
| SnapMirror の作成と初期化 | 2026-09-29 | Google Cloud NetApp Volumes 側（宛先） | FSx for ONTAP のボリュームを送信元、Google Cloud NetApp Volumes のボリュームを宛先とする関係。FSx for ONTAP 側には、送信元としての宛先の登録が残った |
| Break と書き込み | 2026-10-06 より前 | Google Cloud NetApp Volumes 側 | 宛先のボリュームを書き込み可能にして、ファイルを置いた（Google Cloud 側の担当者の連絡による） |
| Reverse Resync | 2026-10-06 05:51 | FSx for ONTAP 側で `snapmirror resync -destination-path <FSx for ONTAP の SVM>:<ボリューム> -source-path <Google Cloud NetApp Volumes の SVM>:<ボリューム>` | 約 2 分後の `snapmirror show -instance` で、送信元が Google Cloud NetApp Volumes、宛先が FSx for ONTAP、種類 `XDP`、ポリシー `MirrorAndVault`、`Snapmirrored`、`Idle`、`Healthy true`。直近の転送は `resync`、227.3 KB、11 秒、Resync の成功 1 回 |
| その後の状態 | 2026-10-24、11-29 | FSx for ONTAP 側（読み取りだけ） | `snapmirror show`（ONTAP 9.18.1P6）と Amazon FSx の `DescribeSnapmirrorRelationships` で、同じ関係が `Snapmirrored`、正常、直近の転送は成功 |
| 撤去 | 2026-12-07 | FSx for ONTAP 側 | 送信元としての宛先の登録を外し、SVM ピアを削除した |

この記録で確かめていないことは 3 つです。Reverse Resync のあと、Google Cloud NetApp Volumes 側で書いたファイルを FSx for ONTAP 側で読んで照合していません。転送の時間と量は 1 回の値で、データは 1 MB 未満です。Google Cloud NetApp Volumes の外部レプリケーション（Standard、Premium、Extreme のサービスレベル）ではなく、ONTAP モードどうしの ONTAP の操作です。1 つ目の確かめる条件は、Reverse Resync のあとに FSx for ONTAP 側で宛先のボリュームを読み取り専用でマウントし、Google Cloud NetApp Volumes 側で書いたファイルのハッシュと一致するかを見られることです。

> **Status: 手順は未確定**
>
> FSx for ONTAP → Google Cloud NetApp Volumes の relationship create/initialize、Google Cloud NetApp Volumes 側の break/stop、Google Cloud NetApp Volumes → FSx for ONTAP の Reverse Resync について、provider control plane と ONTAP command の責任分界を公開手順として確定していません。したがって、この文書は `snapmirror resync` などの未確認コマンドを実行手順として掲載しません。

### SnapMirror と Reverse Resync の方向別図

- [SnapMirror: FSx for ONTAP → Google Cloud NetApp Volumes](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv-dark.svg)）
- [Reverse Resync: Google Cloud NetApp Volumes → FSx for ONTAP](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx.svg)（[ダークテーマ版](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx-dark.svg)）

図の矢印はデータまたは関係の向きを示します。実行前に source、destination、操作主体、post-state を非公開の記録と provider の fresh read で対応付けます。

状態確認で最低限対応させる項目

| Phase | Source | Destination | 必須確認 |
|---|---|---|---|
| initialized | `<source-system>:<source-volume>` | `<destination-system>:<destination-volume>` | source/destination、role、mirror state、relationship status、health |
| synchronized | 同上 | 同上 | `Snapmirrored` と `Idle` など、実際の ONTAP 出力に対応した predicate |
| broken | Google Cloud NetApp Volumes destination | Google Cloud NetApp Volumes destination | break 後の write-enabled/read-only state と provider state |
| reverse resync | Google Cloud NetApp Volumes | FSx for ONTAP | authoritative operation、new direction、post-state、content evidence |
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

次のコマンド形は、Cache を FSx for ONTAP に作る方向です（origin は Google Cloud NetApp Volumes の ONTAP-mode または FSx for ONTAP）。Cache を Google Cloud NetApp Volumes に作る方向では、cache volume を Google Cloud NetApp Volumes の `gcloud beta netapp volumes create` で作り（[Google Cloud NetApp Volumes の公開インターフェース](#google-cloud-netapp-volumes-の公開インターフェース)）、origin の FSx for ONTAP 側では `describe` が返す `cluster peer create` と `vserver peer create` だけを実行します。`volume flexcache create` は実行しません。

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
- [Amazon EFS と FSx for ONTAP の選び分け](comparison/efs-and-fsx-for-ontap-selection.md): 他クラウドの ONTAP との接続を、判定規則の R3 と接続範囲の表で扱います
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
