---
title: パスはフェイルオーバーの仕組みそのもの — セッション数は既定でも上限でもなく、実測で決める値
lifecycle: [build, operate, design]
domains: [block-storage, performance]
evidence: verified
verified_on: 2026-09-05
region: ap-northeast-1
ontap_version: 9.18.1P5
deployment_type: [SINGLE_AZ_2, MULTI_AZ_2]
lang: ja
---

# パスはフェイルオーバーの仕組みそのものか？

そのものです。I/O の継続はホスト側の multipath が担い、セッション数は既定ではなく実測で決めます。

<!-- lang-switcher:start -->
🌐 [日本語](paths-are-the-failover-mechanism.md) | [English](../../../../en/domains/block-storage/notes/paths-are-the-failover-mechanism.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->

## このノートで学べること

- ブロックのフェイルオーバーはホスト側 multipath が担い、パス数は LIF 本数 × セッション数で 2〜24 本に変わること
- iSCSI は無停止（1,161 サンプル中失敗 0）、NVMe/TCP は AL2023 の既定カーネルで 423.8 秒断という実測

## このノートが答えないこと

- ネイティブ multipath が有効なカーネルでの NVMe/TCP フェイルオーバー時の断（未測定）
- ブロックの性能値（測ったのはフェイルオーバー時の I/O 継続とパス数の数え方のみ）

## 前提レベル

advanced

## 本文

<a id="パスはフェイルオーバーの仕組みそのもの"></a>

[🏠 リポジトリトップ](../../../../../README.md) | [Domain: ブロックストレージ](../README.md)

---

### 結論

ブロックストレージでは、ファイルサーバーが切り替わったときに I/O を継続させる仕組みはホスト側の multipath です。ストレージ側は複数のパスを見せるところまでで、どれを使うかを決めるのはホストです。この分界線がファイル共有との一番大きな違いです。

そして **パス数は既定では決まりません。どのセッション数を選んだかで 2 本から 24 本まで動きます。**

Linux では 8 セッションの手順は `(Optional)` と明記されています。AWS の Linux 手順で `node.session.nr_sessions` を 8 にする段は、「EC2 の単一クライアント上限 5 Gbps を超えるスループットが必要な場合」という条件付きの任意手順です。適用せずに接続すると 2 パスでした（[クイックスタート](../quickstart.md)の実測）。適用すると LIF 2 本 × 8 セッション = 16 パスです。

Windows では 8 が手順に埋め込まれた既定値です。AWS が公開しているスクリプトは `$RecommendedConnectionCount = 8` を持ち、ポータル 2 つに対して回すので 16 セッションになります。AWS 自身が公開している構成チェックスクリプトの成功例も、2 ノードにまたがる 16 セッションを正常な状態として表示します。

**この 16 パスは NetApp の推奨に反しません。** ONTAP の SAN 構成ドキュメントは「ホストからクラスタの各ノードへのパスは 8 を超えないこと」としており、1 HA ペア（2 ノード）で 1 ノードあたり 8 パスはこの範囲です。

「1 LUN に 4 パス超」という別の記載があり、これは適用範囲が違います。NetApp の Linux SAN ホスト構成ドキュメントの当該記述は ASA / AFF / FAS 構成についてのもので、FSx for ONTAP はこのいずれでもありません。FSx for ONTAP に対する 4 パスの推奨は、確認した範囲では公開されていません。

さらに **接続手順は冪等ではありません。** Windows で 8 接続のループを同じポータルに対してもう一度回すと、セッションが 16 から 24 に、パスも 24 本に増えました。警告は出ません。

> **区分**: `verified`（検証日 2026-09-05、`ap-northeast-1`、`SINGLE_AZ_2` および `MULTI_AZ_2` の第 2 世代 1 HA ペア、ONTAP 9.18.1P5、Amazon Linux 2023 と Windows Server 2022）。対象はパス数・ALUA の分かれ方・冪等でないこと・各既定値・フェイルオーバー時の I/O 継続と所要時間。
> フェイルオーバーは Multi-AZ 環境で 1 回測りました。結果は [実測したフェイルオーバー](#実測したフェイルオーバー) にあります。iSCSI は無停止、NVMe/TCP は 423.8 秒の断でした。
> 性能値は含めません。自環境での確認手順は [自環境での確認手順](#自環境での確認手順) にあります。

---

### パス数が決まる仕組み

FSx for ONTAP の 1 つの SVM には iSCSI の LIF が 2 本あります。検証環境では `iscsi_1`（ノード -01）と `iscsi_2`（ノード -02）で、どちらも `data_iscsi` と `data_nvme_tcp` の両方を持っていました。NFS と SMB は別の LIF です。

この 2 本は SVM 単位です。2 つ目の SVM を作ると、そちらにも `iscsi_1` と `iscsi_2` ができました。SVM を絞らずに LIF を数えると本数を誤ります。

パス数は次の積になります。

```text
パス数 = LIF の本数 × 1 LIF あたりのセッション数
```

| 設定 | 検証結果 | AWS の手順での位置づけ |
|---|---|---|
| LIF 2 本、セッション数の既定（1） | 2 パス | Linux で任意手順を適用しない場合 |
| LIF 2 本、8 セッション | 16 パス | Linux では `(Optional)`、Windows ではスクリプトの既定値 |
| 上に 8 接続のループをもう 1 回 | 24 パス | 手順の想定外。冪等でないことによる |

AWS が 8 という数を出している根拠は帯域です。1 セッションあたり最大 625 MBps、8 セッションで 40 Gbps / 5,000 MBps とし、「最上位のスループットキャパシティ 4,000 MBps を賄える」と書かれています。

ただしこの算術は、同じ手順が張るパスの本数と合いません。手順の文は「8 sessions per initiator per ONTAP node in each availability zone」で、SVM は両ノードに iSCSI LIF を持つため `nr_sessions=8` で張られるのは 16 本です（上の表のとおり）。一方 40 Gbps は 8 × 5 Gbps で、16 × 5 Gbps ではありません。どちらの数え方を指すのかは、この記述からは決まりません。このノートで「8 セッション」と書いているのは `nr_sessions` の値で、パスの本数はその 2 倍です。プロビジョニングする本数が 2 倍違うので、**`nr_sessions` に入れる値を決める前にどちらの数え方かを確定してください。**

**この 4,000 MBps という数値と、現行のクォータの記載が一致していません。** クォータのページは第 2 世代の上限を Multi-AZ 6,144 MBps、Single-AZ 73,728 MBps としています。したがって第 2 世代で上限近くまで使う場合、8 という数の根拠をそのまま流用できません。

ただし Single-AZ の 73,728 MBps を iSCSI の上限として扱うと過大です。[Provisioning iSCSI for Windows](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/mount-iscsi-windows.html) は iSCSI が使えるのを 6 HA ペア以下のファイルシステムに限っており、73,728 MBps は 12 HA ペアの値です。iSCSI の文脈で意味のある上限は 6 × 6,144 = 36,864 MBps です（両ページを 2026-09-08 に確認）。プロトコルの可用範囲がスループットの上限より先に制約になります。

> セッション数は自分の構成から計算してください。1 セッションあたり 625 MBps を目安に、必要なスループットを満たす本数を出します。**手順に書かれた 8 をそのまま使わないでください。** 8 の根拠として挙げられている 4,000 MBps は、[クォータ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html)の第 2 世代の値と一致しません（両ページを 2026-09-05 に確認）。

---

### ALUA の優先度と、それが意味すること

検証環境の `multipath -ll` は次の形でした。

```text
3600a09806c5742304b5d2f656c533466 dm-1 NETAPP,LUN C-Mode
size=20G features='3 queue_if_no_path pg_init_retries 50' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 8 本
`-+- policy='service-time 0' prio=10 status=enabled
  |- 8 本
```

| 表示 | 意味 |
|---|---|
| `hwhandler='1 alua'` | ALUA が有効。ONTAP は iSCSI と FC で ALUA、NVMe で ANA を使います |
| `prio=50 status=active` | LUN を所有するノードへのパス。通常の I/O はここを通ります |
| `prio=10 status=enabled` | HA パートナー経由のパス。所有ノードが落ちたときに使われます |
| `queue_if_no_path` | 全パスが落ちたとき、エラーを返さずキューに溜めます |
| `policy='service-time 0'` | NetApp が推奨するパスセレクタ |

Windows では同じものが `TPG_State` として現れました。Active/Optimized（TPG_Id 1000）が 8 本、Active/Unoptimized（TPG_Id 1001）が 8 本、負荷分散は `Round Robin with Subset`、ALUA は `Implicit Only` です。

両方のプラットフォームで、優先度の高いパスと低いパスが同数になりました。これは LIF が 1 ノードに 1 本ずつあることの帰結です。

---

### ホスト側で変える必要がある既定値

既定のままでは AWS の想定と違う挙動になります。検証環境で確認した既定値です。

| 項目 | 既定値 | AWS の指示 |
|---|---|---|
| Linux `node.session.timeo.replacement_timeout` | 120 | 5 |
| Windows `LoadBalancePolicy` | None | RR（round robin） |
| Windows `PathVerificationState` | Disabled | Enabled |
| Windows `PDORemovePeriod` | 20 | NetApp Windows Host Utilities が変更 |
| Windows `DiskTimeoutValue` | 60 | 同上 |

`replacement_timeout` の 120 秒は、パスが落ちてから I/O をエラーにするまでの待ち時間です。5 に変えることで切り替わりが速くなります。**変えないままだと、切り替わったつもりで 2 分待つ構成になります。**

Windows の `Set-MPIOSetting` は「Settings changed, reboot required」を返しました。設定は再起動後に反映されます。**構築手順に再起動を入れておかないと、設定したつもりで反映されていない状態になります。**

`MSFT2005 / iSCSIBusType_0x9` は、`Enable-MSDSMAutomaticClaim -BusType iSCSI` を実行した時点で `Get-MSDSMSupportedHW` に載っていました。AWS が指示する `New-MSDSMSupportedHW` は、自動クレームを有効にしてあれば既に満たされています。

---

### multipath.conf の置き方

AWS は `mpathconf --enable --with_multipathd y` を指示します。検証環境ではこれが 334 バイトの `/etc/multipath.conf` を作りました。

NetApp のドキュメントは 0 バイトの `/etc/multipath.conf` を推奨しています。空のファイルを置くと、NetApp がコンパイル済みで持っている推奨値が読み込まれます。

検証環境では、334 バイトのファイルがあっても NetApp の推奨値どおりに動いていました（`service-time 0`、`queue_if_no_path`、`group_by_prio` 相当の 2 グループ構成）。334 バイトの内容が推奨値を上書きしなかった、というのがこの環境での結果です。ただし 2 つの指示は違うものなので、どちらに従ったかを記録してください。

NetApp が挙げている推奨値のうち、確認できたものと確認していないものを分けます。

| 値 | 検証環境で確認できたか |
|---|---|
| `path_selector "service-time 0"` | 確認（`policy='service-time 0'`） |
| `no_path_retry queue` | 確認（`features='3 queue_if_no_path ...'`） |
| 優先度でのパスグループ分け | 確認（prio 50 / 10 の 2 グループ） |
| `dev_loss_tmo infinity`、`fast_io_fail_tmo 5`、`polling_interval 5`、`path_checker tur`、`detect_prio yes` | 確認していません |

---

### パス数の設計

「多いほうが安全」ではありません。2 つの公式記載を並べます。

| 出典 | 記載 |
|---|---|
| NetApp: Multipathing | 1 ノードあたり 8 パスを超えないこと。LUN あたり reporting node ごとに最低 2 パス。Selective LUN Map、portset、igroup、FC ゾーニングでパス数を制限すること |
| NetApp: SAN host multipathing（プラットフォーム非依存） | ホストからクラスタの各ノードへのパスは 8 を超えないこと |
| NetApp: Linux SAN host configuration | ASA / AFF / FAS 構成では 1 LUN に 4 パス超は不要で、4 本超は障害時に問題を起こしうる。FSx for ONTAP はこのいずれでもありません |
| AWS: Provisioning iSCSI | 1 ノード・1 AZ あたり 8 セッション（Linux では `(Optional)`、Windows ではスクリプトの既定値） |

「1 ノードあたり 8 パス」と「1 LUN あたり 4 パス」は別の数え方で、しかも適用範囲が違います。前者はプラットフォーム非依存の ONTAP SAN 構成ドキュメントの記載で、1 HA ペアで 8 セッションにすると 1 ノードあたり 8 パス、この上限の内側です。後者は ASA / AFF / FAS 構成についての記載で、FSx for ONTAP を対象に含めていません。

したがって「AWS の手順は NetApp の推奨に反する」とは言えません。確認した範囲では、FSx for ONTAP に対して 1 LUN あたり 4 パスを推奨する記載は見つかりませんでした。

決めるべきことは残ります。セッション数は必要な帯域から決める値で、既定でも上限でもありません。

ただし帯域を除数で割ってセッション数を出す形は、実測に耐えませんでした。AWS の手順が置いている
除数は 1 セッションあたり 625 MBps（EC2 の 1 フローあたり 5 Gbps）で、これを使う算術は次の形です。

```text
必要セッション数 = 必要帯域 ÷ 625 MBps
上限            = min(1 ノードあたり 8 パス, クライアントの帯域 ÷ 625 MBps)
```

この形は外れます。外れる向きはデプロイで変わります。[S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) リポジトリ（以下「引用元」）でブロックの実測が入ったことで確かめられました
（下記）。1,135 MB/s の位置に出たデプロイでは、1 本のときは必要なセッション数を多く見積もり、
16 本のときは予想の 5 分の 1 しか出ません。591 MB/s の位置に出たデプロイでは、1 本は除数の
94.6〜94.7% で、16 本は予想の約 4 割でした（16 × 625 MBps に対する割合で、I/O を運んだのは 16 本のうち 8 本です）。どちらの位置になるかを決める要因は、
[下記](#ブロックの値がデプロイごとに-2-つの位置に出たこと)のとおり引用元も確認していません。したがって
**この式は本数を決める道具として使えません。** 上限側（1 ノードあたり 8 パス）は構成上の制約なので
そのまま残りますが、必要数の側は自分の構成で測って決めることになります。

単一クライアントで容量を使い切ることも前提にできません。この関係は [単一接続で測った値はストレージの性能ではない](../../performance/notes/a-single-connection-measures-the-client.md) にあります。

#### 除数の出どころと、実測との関係

625 MBps という除数そのものには出典があります。iSCSI と NVMe/TCP のブロック手順が、セッションを
増やす節の前置きとして同じ値を書いています。[iSCSI](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/mount-iscsi-luns-linux.html) と [NVMe/TCP](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/provision-nvme-linux.html) の両方に
"the Amazon EC2 single client maximum of 5 Gbps (~625 MBps)" とあります（2026-09-07 に確認）。
つまり「AWS が 625 MBps と書いている」は `documented` です。

除数は出典があり、そして実測と一致しません。2 つは両立します。

| 前提 | 状態 |
|---|---|
| 線形性（n セッションが 1 セッションの n 倍になるか） | 成立しません（実測）。iSCSI で 1 → 2 は逐次スループットが 1 バイトも動かず、2 → 16 で読みが 1.74 倍・書きが 2.17 倍になりました。これは 1,135 MB/s の位置に出たデプロイの値です（1 → 2 は 2 つのデプロイで測っていて、どちらも 1,135 MB/s の位置でした）。591 MB/s の位置のデプロイでは 1 → 2 を測っていません |
| 除数が実測と一致するか | どちらのプロトコル群でも一致しません。ファイルは除数を下回り、ブロックは 1,135 MB/s の位置のデプロイで 1.82 倍上回り、591 MB/s の位置のデプロイでは下回りました（下記） |
| 同じ構成を別のデプロイで測り直すと同じ値になるか | なりません（実測）。NVMe/TCP の多重度 1 が 591.64 → 1,135.88 の 1.92 倍に動きました。同じデプロイの中では NVMe/TCP の接続を 4 回やり直しても変わらず、デプロイごとに 2 つの位置のどちらかに出ます。どちらになるかを決める要因は、引用元も確認していません（下記）|

**「AWS が 625 MBps と書いている」と「625 MBps で測れた」は別の主張です。** 前者は `documented`、
後者は偽です。

#### 除数と実測の差（ファイルプロトコルとブロック）

同一ファイルシステム・同一クライアント型・同一測定器で測ったファイルプロトコルの単一接続は、
625 MBps に届いていません。

| 引用元の実測 | 625 MBps に対して |
|---|---|
| NFSv4.1 単一接続 591.62 MB/s | 94.7% |
| SMB 3.1.1 単一チャネル 574.24 MB/s | 91.9% |

##### ブロックの値がデプロイごとに 2 つの位置に出たこと

このノートは以前、「ブロックが同じ位置に来るなら 625 で割る形は必要セッション数を約 5% 少なく出す」
と書き、割って出た数の `nr_sessions` に 1 を足すよう指示していました。
ブロックが測られ、この前提は測ったデプロイによって成り立ったり成り立たなかったりしたので、
指示は撤回します。

引用元は多重度 1 の値を 4 つのデプロイで測っていて、値は約 591 MB/s（4.73 Gbps）と約 1,135 MB/s
（9.08 Gbps）の 2 つの位置に出ています
（[引用元の整理](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md#1-接続の値がデプロイごとに-2-つの位置に出ること)）。

| 引用元の節（実測日、測ったプロトコル） | iSCSI 1 セッション | NVMe/TCP I/O キュー 1 | 位置 | 625 MBps に対して |
|---|---|---|---|---|
| F-1（2026-09-12、iSCSI のみ） | 1,135.18 | 測っていない | 9.08 Gbps | 181.6% |
| F-2（2026-09-13、NVMe/TCP のみ） | 測っていない | 591.64 | 4.73 Gbps | 94.7% |
| F-4（2026-09-15、両方） | 1,135.19 | 1,135.88 | 両方 9.08 Gbps | 181.6% / 181.7% |
| F-5（2026-09-15、両方） | 591.27 | 591.65 | 両方 4.73 Gbps | 94.6% / 94.7% |

単位は MB/s、1 MiB 逐次読みです。ブロックの値は、ファイル側の単一接続と同じ位置に出るデプロイと、
その約 2 倍の位置に出るデプロイがありました。ファイル側の NFSv4.1 単一接続 591.62 MB/s
（= 4.73 Gbps、625 MBps の 94.7%）は低い位置と同じです。同じデプロイの中では iSCSI と NVMe/TCP が
同じ位置に出て（F-4 で両方 9.08 Gbps、F-5 で両方 4.73 Gbps）、F-5 のデプロイでは NVMe/TCP の接続を
4 回やり直しても 591.65 MB/s のままでした。

したがって、以前の指示は使わないでください。前提が成り立つのは 591 MB/s の位置のデプロイだけで、
1,135 MB/s の位置のデプロイでは、除数で割った数にセッションを足すと、測った値では 1 本で足りる
ところに 2 本以上を張ることになります。

そして「では減らせばよい」でもありません。引用元は F-1 のデプロイで、算術そのものが両方向に外れると
記録しています。16 本のときの値は、F-1 のデプロイでは予想の 5 分の 1、F-5 のデプロイでは約 4 割
（4,025.39 MB/s。F-1 の 1,970.43 MB/s の 2.04 倍）でした。F-5 では、16 本のうち I/O を運んだのは
optimized グループの 8 本だけで（引用元の記録）、約 4 割は 16 × 625 MBps に対する割合です。
除数は上振れも下振れもするので、
倍率を当てはめて別の除数を作る形も成立しません。

同じデプロイの中では、プロトコルの差は再現しませんでした。F-4 の差は 0.06%、F-5 の 591.27 対 591.65 も
0.06% です。引用元の 2 つのデプロイでは、プロトコルの選択は単一接続のスループットを動かしませんでした。
選ぶ理由は別の軸に置いてください。

どちらの位置に出るかを決める要因は、引用元も確認していません。配置、インスタンス、ENA の構成の
いずれも切り分けていないと記録しています。F-5 の節は、4.73 Gbps と 9.08 Gbps が、documented とする
単一フローの 5 Gbps と 10 Gbps の位置にあたると書いています（10 Gbps 側の AWS の記載は、このリポジトリでは
確認していません）。ただし、どちらの位置に置かれるかを決めるものは別の問いです。F-1 の節が高い位置の値の
候補として挙げた、世代の新しいインスタンスの 1 フロー上限と、5 Gbps という記述の適用条件も、
検証されていません。**原因を前提にした設計をしないでください。**

##### 要求パラメータと交渉結果が同じ多重度 1 が、別のデプロイで測り直すと別の位置に出たこと

上の表の F-2 の NVMe/TCP は 591.64 MB/s でした。4.73 Gbps で、documented な 5 Gbps の
位置にあり、同環境の NFS 単一接続（591.62）とも一致していました。1 MiB / 64 KiB の読み書き
4 通りすべてが 591.5〜591.7 に収まっており、経路のどこか 1 本の上限に当たっている形でした。

別のデプロイで測り直した F-4 では 1,135.88 になりました。1.92 倍です。要求したパラメータと
交渉結果は同じ（`--nr-io-queues=1`、NCQA/NSQA ともに 1、コントローラ 1 本）で、引用元は当時、
4 KiB ランダム読みが 3 構成で約 4% 以内、`connect-all` の逐次読みが 0.007% で一致したことを
対照に挙げていました。

その後の F-5 で、引用元の読みは変わりました。さらに別のデプロイで NVMe/TCP の I/O キュー 1 は
591.65 MB/s で、同じデプロイの iSCSI 1 セッションも 591.27 MB/s でした。引用元は 591.64 を
「単一フローの階層であって、NVMe/TCP の性質ではなかった」とし、
「1 接続の値はプロトコルではなくデプロイの性質である」と記録しています。1.92 倍は、高い位置の
デプロイと低い位置のデプロイを並べたものでした。iSCSI の 1 本がファイル側の約 2 倍を運んだことも、同じ 2 つの位置
（9.08 Gbps 対 4.73 Gbps）の比です。引用元は、この差について書いていた「なぜかは確認していない」を
「どちらの階層になるかを決めるものは確認していない」に狭めています。

原因は確認されていません。引用元が切り分けていないのは配置、インスタンス、ENA の構成です。
F-4 の節に候補として挙がっていた「接続したポータルが optimized 側かどうか」は、F-5 の低い位置の
デプロイの内側では 1 MiB 逐次読みの値を動かしませんでした（optimized 側の LIF で 591.66、
non-optimized 側の LIF で 591.65 MB/s）。デプロイ間の位置を決めたかどうかは、この対照からは分かりません。

設計上の意味はこちらのほうが大きいです。「ブロックの多重度 1 は除数の位置に来る」は、
F-2 で得られていた値と整合していました。それでも別のデプロイでは 1.92 倍の位置に出ました。同じデプロイの
中では動かないので、1 点測った値は、そのデプロイの位置を表すだけです。つまり
**他のデプロイで測った単一接続のブロックの値は、自環境の計画の入力になりません。** 除数と一致したことも、
除数を超えたことも、別のデプロイでは入れ替わりえます。

> **範囲が動かないことは、測っていないことの証拠になりません。** 引用元の単一接続の 3 行
> （500〜592 MB/s）は「似た値が別の原因で出ている」ことだけを答える表で、主旨に合わない実測は
> 同じ表に入りません。ブロックの値がそこに載っていないのは、測られていないからではなく
> 載せない判断があるからです。こちらはその判断に
> probe を張っています。範囲そのものに張ると、判断が撤回されても沈黙します
> （[probe の沈黙が意味しないこと](../../../reference/cross-repo-index.md#probe-の沈黙が意味しないこと)）。

パスの刻みは変わりません。`nr_sessions` はノードあたりの値で、SVM は両ノードに iSCSI LIF を
持つので、`nr_sessions` を 1 動かすとパスは 2 本動きます。本数を決め直すときの単位はこれです。

> **この実測をそのまま見積りに使えない範囲があります。** 引用元が挙げている条件を転記します。
> raw device の値であって、LUN 上にファイルシステムを作った構成の実測ではありません。
> 窓は 300 秒でバーストを含み、ベースラインではありません。つまり 2 つの位置のどちらの値も
> 持続値として扱えません。1,135 MB/s の位置について言えるのは、「除数より上に出たデプロイがあった」
> までです。
>
> この差は小さくありません。ファイル側の実測では、バースト中とバースト枠が尽きたあとで
> 2.0 倍の段差が付き、落ちるまでが約 27 分でした。低下はなだらかではなく階段です。
> 大きさ・時間・回復の傾き、および上位の指定値では枠そのものが無くなることは
> [ベンチマークを壊すバーストとクレジット](../../performance/notes/what-you-cannot-read-from-cloudwatch.md#段差の大きさと落ちるまでの時間)
> にあります。300 秒の窓で採った値がどちら側かは、この節では判定していません。

> **Evidence**: 除数は `documented`（上記 2 ページ、2026-09-07）。ファイル側の 5〜8% の差と、
> ブロック側の 2 つの位置（1,135 MB/s の位置で 1.82 倍、591 MB/s の位置で 94.6〜94.7%）は、どちらも
> [引用元の測定結果](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md)の転記です。
> 引用元の `main` を 2026-10-15 に確認しました。% と倍率は、転記した値を 625 MBps で割った算術です。
> 測定条件は上の枠と引用元にあります（第 2 世代 `SINGLE_AZ_2`、6,144 MBps ×1 HA ペア、`c5n.9xlarge`、
> `ap-northeast-1`、raw device、窓 300 秒。ONTAP は F-1 が 9.18.1P5、F-4 と F-5 が 9.18.1P6 で、
> F-2 の節には版の記載がありません）。**このリポジトリでの再測定は含みません。**
> 2 つの位置を決める要因は、引用元が F-5 の節で「確認していない」と記録しています（引用元の未測定表の
> 項目ではありません）。4 つのデプロイの観測なので、どちらの位置にどれだけの割合で出るかは、このノートの
> 判断として「分からない」と書いています。

そして決めた数と理由を設計文書に書き残してください。手順書に「8」と固定値で書くと、次に読む人がなぜ 8 なのかを判断できません。

Selective LUN Map は既定で有効でした。検証環境の LUN マップは reporting node として所有ノードと HA パートナーの 2 ノードを列挙していました。1 HA ペアの構成ではこれが全ノードです。HA ペアが複数ある構成では、これがパス数を抑える仕組みになります。

#### ブロック性能の実測記事 3 本の読み分けと、導出した応答時間

2026-09-30 に公開した 3 本のブログ記事（セッション数とキュー数、マルチパスの確認、数値は何で動くか）は、ブロックプロトコルの実測を読者別に分けた組で、読む順序はありません。3 本目の記事は、元の版が持っていた読者別の表、応答時間の導出値、1 回の読みの大きさの注意を、字数の制限のため本文から外しました。このノートに記録します。

| 記事 | 内容 | 想定した読者 | リンク |
|---|---|---|---|
| A | セッション数とキュー数 | これからマウントする人 | [Hatena](https://hakobiya.hatenablog.com/entry/fsxn-block-sessions-and-queues)、[dev.to](https://dev.to/aws-builders/moving-on-premises-block-storage-to-aws-the-divide-by-625-mbps-sizing-approach-comes-out-wrong-31pc) |
| B | マルチパスが使えるかの確認 | 手順どおりに進めて詰まった人 | [Hatena](https://hakobiya.hatenablog.com/entry/fsxn-block-multipath-on-al2023)、[dev.to](https://dev.to/aws-builders/amazon-fsx-for-netapp-ontap-nvmetcp-assumes-rhel-93-why-multipathing-fails-on-amazon-linux-2023-1afl) |
| C | 数値は何で動くか | 数値を測る人・引用する人 | [Hatena](https://hakobiya.hatenablog.com/entry/fsxn-block-what-moves-the-numbers)、[dev.to](https://dev.to/aws-builders/why-amazon-fsx-for-netapp-ontap-block-performance-differed-by-about-2x-on-the-same-specified-35pi) |

読者の分け方は、元の記事の表の記述です。このリポジトリの他の文書に同じ分類はありません。

##### 応答時間の導出値（実測ではありません）

元の記事は、1 MiB 逐次読みの 3 つのスループットについて応答時間を保存していません。VDBENCH の出力にあった値を保存しておらず、測定環境も撤去済みです。測定は 512 スレッド固定、`iorate=max`（無制限）でした。この条件では、応答時間は `512 ÷ IOPS` の恒等式になります。引用元の測定結果は、この式の確認として、導出 216.6 ms に対して実測 216.588 ms（512 スレッド、2,363.91 MB/s）という一致を記録しています。

| 元の記事の測定値（1 MiB 逐次読み） | 測った条件 | 導出した応答時間 |
|---|---|---|
| 1,288.87 MB/s | 同じテンプレート・同じ交渉結果（キュー 4）で作った 3 つの環境の 1 つ目 | 約 397 ms |
| 3,407.60 MB/s | 3 つ目の環境で、1 つの接続の中で測った 3 回のうちの 2 回目 | 約 150 ms |
| 546.02 MB/s | 崩れていない状態から、4 KiB ランダム書きを 300 秒当てたあと | 約 937 ms |

導出の手順は次のとおりです。1 回の読みが 1 MiB なので、IOPS は MB/s の数値と同じ値（MB/s を MiB/s として扱う）になり、`512 ÷ 1,288.87 ≒ 0.397 秒` のように求めます。IOPS への換算の手順は、元の記事に書かれていた式からこのノートで計算したもので、**3 つの応答時間はいずれも導出値です。** 実測の応答時間は、スレッド数を 512、1,024、2,048 に振った 3 行（216.588、433.283、860.258 ms）だけです。

##### 1 回の読みの大きさとワークロードの関係

元の記事は、ディスク読み取り 1 回の大きさ（引用元の測定結果で `d_io` と呼ぶ値）について、次の注意を書いていました。1 MiB 逐次読みの区間では 88 KiB か 11.7 KiB、4 KiB ランダム読みの区間では 4〜5 KiB になります。比べるときは、クライアント側の 1 回の大きさを揃えてください。揃えないと、配置の差とワークロードの差が混ざります。

- 88 KiB と 11.7 KiB は、引用元の測定結果に記録があります（87〜89 KiB から 11.7 KiB への変化）。
- 4〜5 KiB は、**2026-09-30 の記事の記述です。記録は残っておらず**、測定値として扱いません。

##### 参考にした記録と、このノートに含めないもの

- 元の記事の図（同じ指定値で作った 2 つのファイルシステムに、同じ条件で測るクライアントを 1 台ずつつなぐ図）の説明文は、図がこのリポジトリにないため、ここには写していません。
- 上の記述は、引用元の [S3-Burst-on-ONTAP-Files の測定結果](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md) の転記と、記事自身の記述です。このリポジトリでの再測定は含みません。

---

### 冪等でない接続手順

Windows で 8 接続のループを 1 つのポータルに対してもう一度実行すると、セッションが 16 から 24 に増えました。パス数も 24 になり、Active/Optimized 8 本と Active/Unoptimized 16 本という非対称な形になりました。

エラーも警告も出ません。`Connect-IscsiTarget` は既存セッションを検出せず、要求された数だけ追加します。

帰結が 2 つあります。

| 帰結 | 内容 |
|---|---|
| 手順書の再実行で増える | 構築手順を 2 回流すと、パス数が想定の 2 倍になります |
| 状態から逆算できない | 「8 セッション」と書いた手順書は、現在いくつあるかを確認してから実行しないと意味を持ちません |

**構築手順には、実行前のセッション数の確認と、必要なら切断を入れてください。** AWS が提供している検証スクリプト `CheckiSCSI.ps1` はセッション数とノード分散と MPIO の状態を確認します。

---

### NVMe/TCP のパスがカーネル構成に依存すること

Amazon Linux 2023 では NVMe/TCP のネイティブ multipath が有効になっていませんでした。

検証環境のカーネル（`6.18.44-99.149.amzn2023.x86_64`）は `CONFIG_NVME_MULTIPATH is not set` でした。帰結です。

| 観測 | 内容 |
|---|---|
| `/sys/module/nvme_core/parameters/multipath` | 存在しません。`nvme_core` が組み込みで、この設定が無効なためです。AWS の手順が指示する確認ステップが実行できません |
| `nvme list-subsys` | 1 つの subsystem に 2 本の live な TCP コントローラ。ここまでは想定どおり |
| `nvme list` | 同じ namespace が `/dev/nvme2n1` と `/dev/nvme3n1` の 2 デバイスとして見えました。`wwid` は両方同一 |
| subsystem の `iopolicy` | 属性が存在しません |

AWS の手順は RHEL 9.3 を前提にしています。そこではネイティブ multipath が有効です。**同じ手順を Amazon Linux 2023 で実行すると、1 つの namespace が 2 つのディスクとして見え、片方だけを使うと、もう片方への切り替えは起きません。**

これは「NVMe/TCP が使えない」ではありません。接続は成立しています。multipath が成立していないだけです。自環境のカーネルで `CONFIG_NVME_MULTIPATH` を確認してください。

#### 未設定がこの 1 カーネルに限らないこと

当方が測ったのは 1 系統ですが、引用元のリポジトリが 3 系統で同じ結果を確認しています。
`al2023-ami-kernel-default-x86_64` が返すカーネルの config を `amazonlinux` リポジトリのパッケージから
取り出し、6.1.186-228.374 / 6.12.103-127.188 / 6.18.48-107.148 のすべてが未設定でした
（2026-09-15 確認、[引用元の検証状況](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification-status.md)）。

それでも「AL2023 では常に無効」とは書けません。カーネルのビルド設定はいつでも変わりえます。
[自環境での確認手順](#自環境での確認手順)の手順 9 を構築前に実行してください。3 系統で同じだった
ことは、確認を省ける根拠ではなく、確認が空振りしにくいという意味です。

#### ネイティブ multipath が有効なカーネルでの挙動（引用）

当方はこの構成を持っていません。以下は引用元の実測の転記で、このリポジトリの
検証ではありません。同一ファイルシステム・同一 namespace・同一充填データに対し、
`CONFIG_NVME_MULTIPATH=y` のクライアント（Rocky Linux 9.7、kernel 5.14.0-611.5.1.el9_7）と
AL2023 を並べた対照です。違いはカーネルの ANA 対応だけです。

| 観測 | ANA が有効なカーネル | AL2023（上の表） |
|---|---|---|
| `/sys/module/nvme_core/parameters/multipath` | `Y` を返す。AWS の手順の確認ステップが成立する | ファイルが存在しない |
| デバイスノード | 2 つのコントローラが 1 デバイスに統合される | 同じ `wwid` で 2 デバイス |
| ANA の状態 | `optimized` / `non-optimized` を報告する | 属性が存在しない |
| subsystem の `iopolicy` | `queue-depth`。手順が確認を指示する `round-robin` ではない | 属性が存在しない |
| 逐次読み | optimized 単独に対し 23% 高い | 未測定 |

`iopolicy` の値は読者がつまずく点です。AWS の手順は `round-robin` であることの確認を指示し、
出力例もそうなっています。実測は `queue-depth` で、設定したのは `nvme-cli` 2.16-1.el9 が入れる
udev 規則 `71-nvmf-netapp.rules` です（カーネルの既定は `numa`）。**手順どおりに構成しても、
手順が「違う」と呼ぶ値が出ます。** 性能差はこの構成で 0.5% だったので、選び直す理由ではなく、
期待値の読み替えの話です。

> **区分**: `documented`（引用元の実測の引用）。当方は再測定していません。
> 条件と各点の値は
> [引用元の検証状況](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification-status.md)
> と
> [引用元の測定結果](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md)
> にあります。4 KiB ランダム読みは 2 本目が足し合わさらず、書き込みと `round-robin` / `numa` での
> 値は未測定と明記されているので、このリポジトリの判断もそこまでにしています。

---

### 実測したフェイルオーバー

ホスト側から誘発する試みは 2 回失敗しました。

| 試み | 結果 |
|---|---|
| Windows のファイアウォールで 1 つのポータル宛の TCP 3260 を outbound で遮断 | パス数は 16 のまま。確立済みの iSCSI セッションは影響を受けませんでした |
| そのポータルへの接続に対する `Disconnect-IscsiTarget` | セッション数は 16 のまま |

**誘発できる方法は 1 つだけです。スループットキャパシティの変更です。** `storage failover takeover` は使えません。FSx for ONTAP は HA の状態を `fsxadmin` に見せておらず、`storage failover show` は空のテーブルを返します。そして第 2 世代は変更と変更の間に 6 時間の間隔が必要です。短命の検証環境では実質 1 回しか測れませんが、制約は「1 環境 1 回」ではなく「6 時間空ける」です。

Multi-AZ の環境で 384 → 768 MBps に変更し、iSCSI と NVMe/TCP の両方に負荷を掛けた状態で 1 秒間隔の 4 KiB の direct write を記録しました。

> 記録に残していないこと: 書き込みを出した道具、対象が生デバイスかファイルか、そして NVMe 側がどちらのデバイスノードを掴んでいたか。3 つ目はこの結果の説明そのもの（アプリが 2 つのうち片方に紐づき、切り替え先を持たない）に関わるため、**同じ手順を踏んでも同じ数字が出るとは限りません。**

| 対象 | サンプル数 | 失敗 | 最も遅い 1 回 | 断の長さ |
|---|---|---|---|---|
| iSCSI の LUN（`dm-multipath` 経由） | 1,161 | 0 | 2.101 秒 | なし |
| NVMe/TCP の namespace（デバイスノード 1 つ、カーネルのネイティブ multipath 無効） | 752 | 11 | 412.741 秒 | 423.8 秒（下の時系列 07:29:33 → 07:36:37 からの算出値。観測値は左の 412.741 秒） |

同時に走らせていた PostgreSQL の負荷は止まらず、約 390 万行まで進みました。

時系列です。

| 時刻（UTC） | 出来事 |
|---|---|
| 07:27:40 | スループットキャパシティの変更を要求 |
| 07:28:10 → 07:28:31 の間 | NFS / SMB の floating アドレスの `/32` ルートのターゲットが 1a の ENI から 1c の ENI に書き換わる |
| 07:28:46 | ANA が反転。1c 側の LIF が `optimized`、1a 側が `non-optimized` に。要求から約 66 秒 |
| 07:28:48 → 07:29:11 | `dm-multipath` が追従。片方のパスグループが `prio=0` になり、やがて落ちる |
| 07:29:26 | 両プロトコルで唯一の遅い書き込み。iSCSI 2.101 秒、NVMe/TCP 2.201 秒 |
| 07:29:33 | `nvme3`（1a 側 LIF のコントローラ）が `connecting` に。進行中の NVMe の書き込みがブロック |
| 07:29:41 → 07:36:20 | ノード -01 の置き換えの間、`nvme3` は `connecting` のまま |
| 07:36:22 | iSCSI が 2 つのパスグループに復帰 |
| 07:36:27 → 07:36:37 | `nvme3` が `live` に戻り、ANA は `change` を経て `non-optimized`。NVMe の書き込みが再開 |
| 07:39:26 → 07:39:52 の間 | floating アドレスの `/32` ルートが 1a の ENI に戻る（フェイルバック） |
| 07:49:38 | 変更が完了。要求から約 22 分 |

スループットキャパシティの変更は単なるフェイルオーバーではありません。AWS はファイルサーバーを直列に置き換えると記載しており、順序は「フェイルオーバー → フェイルバック → 2 台目の置き換え」です。だから全体で 22 分かかり、ノード 1 台が不在の時間が約 7 分になりました。

文書の「通常 60 秒未満」は障害の検知から待機側の昇格までと範囲が明記されています。ここで測った約 66 秒は API の要求からで、起点が違います。要求の受付とオーケストレーションが前に入り、スループットキャパシティの変更には検知すべき障害もありません。2 つを対応付けられないので、対応付けません。66 秒は要求から ANA 反転までの実測値として読んでください。

同じ AWS のページは、この処理に伴うフェイルオーバーとフェイルバックを「通常は数分」と書いています。実測は 22 分でした。

#### iSCSI と NVMe/TCP で結果が分かれた理由

iSCSI は透過的でした。`dm-multipath` が 2 本目のパスに切り替え、エラーは 1 度も出ず、コストは約 2.1 秒の停止だけでした。AWS がスループットキャパシティのページで iSCSI を透過的と書いている内容と一致します。

**NVMe/TCP は透過的ではありませんでした。** ただし原因は FSx for ONTAP 側ではなくホストのカーネル構成です。

| 段階 | 起きたこと |
|---|---|
| 原因 | Amazon Linux 2023 のカーネルが `CONFIG_NVME_MULTIPATH` 無効でビルドされている |
| 帰結 1 | 1 つの namespace が同じ `wwid` を持つ 2 つのデバイスノードとして現れる |
| 帰結 2 | アプリケーションはそのうち片方に紐づく。切り替える先が存在しない |
| 観測 | コントローラが落ちた側のデバイスへの書き込みが 412.741 秒ブロックしたのちエラーになり、以後もコントローラが戻るまで失敗 |

AWS が NFS / SMB / iSCSI を名指しして NVMe/TCP を名指ししていない理由が、ここに現れています。

「NVMe/TCP はフェイルオーバーできない」ではありません。ネイティブ multipath が有効なカーネルなら 2 つのコントローラが 1 つのデバイスにまとまり、ANA に従って切り替わります。当方はこの構成での断を測っていません。確認したのは AL2023 の既定のカーネルでは切り替わらないことです。

統合そのものは引用元が測っています（[ネイティブ multipath が有効なカーネルでの挙動](#ネイティブ-multipath-が有効なカーネルでの挙動引用)）。ただし測られているのは統合と読み取りで、フェイルオーバー時の断ではありません。上の 412.741 秒に対応する値は、どちらのリポジトリにもまだありません。

**NVMe/TCP を使うなら、カーネルの `CONFIG_NVME_MULTIPATH` を構築前に確認してください。** 無効なら、iSCSI を選ぶか、ネイティブ multipath が有効なディストリビューションを選ぶ判断になります。

なお AWS の NVMe/TCP の手順は controller loss timeout を 1800 秒に指示しています。検証環境の断が 423.8 秒だったことと合わせると、この値はコントローラが戻るまで待つための設定です。待てるかどうかはアプリケーション側の要件です。

LIF を管理面から落とす方法は試していません。Amazon FSx for ONTAP が管理する LIF の状態を変更する操作であり、検証の副作用が読み切れないため行いませんでした。

---

### よくある誤解

| 誤解 | 実際 |
|---|---|
| フェイルオーバーはストレージ側が面倒を見る | I/O を継続させるのはホスト側の multipath です |
| multipath は任意 | AWS のドキュメントは自動フェイルオーバーのために必須としています |
| パスは多いほうが安全 | 多いほど良くはありません。ONTAP は 1 ノードあたり 8 パスを超えないこととしています。ASA / AFF / FAS 構成では 1 LUN あたり 4 パス超が障害時に問題を起こしうるとされています（**FSx for ONTAP はこのいずれでもありません**） |
| AWS の手順に従うと NetApp の推奨に反する | **反しません。** 1 HA ペアで 8 セッションは、1 ノードあたり 8 パスというプラットフォーム非依存の上限の内側です |
| AWS の 8 セッションが常に正しい | 8 は「必要な帯域から決める値」です。根拠として書かれている 4,000 MBps は現行のクォータの第 2 世代上限と一致しません。自分の構成から計算してください |
| iSCSI の LIF は 1 ファイルシステムに 2 本 | SVM 単位で 2 本です。SVM を増やすと増えます |
| iSCSI と NVMe/TCP は別の LIF を使う | 同じ LIF が両方の service を持っています |
| 接続スクリプトは何度流しても同じ | **冪等ではありません。** 16 → 24 に増えました |
| Windows の MPIO 設定は実行した時点で反映される | **再起動が必要と警告されます** |
| `mpathconf --enable` が NetApp 推奨の設定を作る | NetApp は 0 バイトのファイルを推奨しています。`mpathconf` は 334 バイトを作りました |
| NVMe/TCP なら multipath は自動 | Amazon Linux 2023 ではカーネルで無効です。同じ namespace が 2 デバイスに見えます |
| `/sys/module/nvme_core/parameters/multipath` を見れば分かる | AL2023 にはこのファイルがありません。ANA が有効なカーネルでは `Y` が返り、手順の確認は成立します（引用） |
| 手順どおりなら `iopolicy` は `round-robin` になる | `nvme-cli` 2.16-1.el9 が入れる udev 規則が `queue-depth` を設定します（引用）。カーネルの既定は `numa` で、手順の値はどちらでもありません |
| フェイルオーバーは iSCSI でも I/O エラーになる | 1,161 サンプルで失敗 0 でした。約 2.1 秒の停止のみ |
| NVMe/TCP も iSCSI と同様に透過的 | **AL2023 では透過的ではありませんでした。** 423.8 秒の断です。原因はカーネルの `CONFIG_NVME_MULTIPATH` 無効 |
| NVMe/TCP はフェイルオーバーできない | カーネル構成の問題です。ANA が有効なカーネルで 2 コントローラが 1 デバイスに統合されることは引用元が測っています（引用）。ただしその構成での断は、どちらのリポジトリにも実測がありません |
| `storage failover takeover` でフェイルオーバーを試せる | `storage failover show` が空テーブルを返します。誘発手段はスループットキャパシティの変更だけです |
| スループットキャパシティの変更 = 60 秒未満のフェイルオーバー | 全体で約 22 分でした（同じページは「通常は数分」と記載）。ファイルサーバーを直列に置き換えるためです。文書の 60 秒未満は検知から昇格までの範囲で、実測の 66 秒は要求からなので対応しません |

---

### 検証環境

| 項目 | 値 |
|---|---|
| ONTAP バージョン | 9.18.1P5 |
| リージョン | `ap-northeast-1` |
| デプロイタイプ | パス数・ALUA・冪等性・既定値は `SINGLE_AZ_2`。フェイルオーバーの実測は `MULTI_AZ_2`（どちらも第 2 世代、1 HA ペア） |
| スループットキャパシティ | 384 MBps |
| Linux クライアント | Amazon Linux 2023、kernel 6.18.44-99.149.amzn2023.x86_64 |
| Windows クライアント | Windows Server 2022 Datacenter |
| iSCSI LIF | 2 本（SVM あたり、ノードごとに 1 本） |
| 検証日 | 2026-09-05 |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を保証するものではありません。パス数は LIF 本数とセッション数の設定で変わります。

---

### 参照した一次情報

| 論点 | 出典 |
|---|---|
| multipath が自動フェイルオーバーに必要であること、`replacement_timeout` を 5 にすること、`mpathconf --enable`、1 ノード・1 AZ あたり 8 セッション、WWID が `3600a0980` + serial hex であること | [AWS: Provisioning iSCSI for Linux](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/mount-iscsi-luns-linux.html) |
| Windows の MPIO 機能、`New-MSDSMSupportedHW`、`Set-MPIOSetting`、round robin、ポータルあたり 8 接続、`CheckiSCSI.ps1` | [AWS: Provisioning iSCSI for Windows](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/mount-iscsi-windows.html) |
| NVMe/TCP の手順、`nvme connect-all -l 1800`、`/sys/module/nvme_core/parameters/multipath` の確認、前提クライアントが RHEL 9.3 であること、iSCSI と NVMe/TCP が同じ LIF を使うこと | [AWS: Provisioning NVMe/TCP for Linux](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/provision-nvme-linux.html) |
| ONTAP が iSCSI で ALUA、NVMe で ANA を使うこと。1 ノードあたり 8 パスを超えないこと。LUN あたり最低 2 パス。Selective LUN Map と portset でパスを絞ること | [NetApp: Multipathing](https://docs.netapp.com/us-en/ontap/san-config/host-support-multipathing-concept.html) |
| 0 バイトの `/etc/multipath.conf` が推奨であること、推奨パラメータの一覧、ASA / AFF / FAS 構成で 1 LUN に 4 パス超が問題を起こしうること（FSx for ONTAP はこのいずれでもありません） | [NetApp: Linux SAN host configuration](https://docs.netapp.com/us-en/ontap-sanhost/hu-ol-9x.html) |
| Selective LUN Map が新しい LUN マップで既定で有効であること | [NetApp: Selective LUN Map](https://docs.netapp.com/us-en/ontap/san-admin/selective-lun-map-concept.html) |
| スループットキャパシティの変更に伴うフェイルオーバーが NFS / SMB / iSCSI に透過的であること。ファイルサーバーが直列に置き換わること。フェイルオーバーの試験手段がスループットキャパシティの変更であること | [AWS: Managing throughput capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-throughput-capacity.html) |
| フェイルオーバーの契機が 4 つあること、通常 60 秒未満で完了すること、透過的な対象として NFS と SMB のみを挙げていること（上のページは iSCSI も挙げています） | [AWS: Availability, durability, and deployment options](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/high-availability-AZ.html) |
| 第 2 世代のスループット上限（Multi-AZ 6,144 MBps、Single-AZ 73,728 MBps） | [AWS: Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| NVMe/TCP が iSCSI に比べ MPIO の構成を単純にすること | [AWS: FSx for ONTAP supports NVMe-over-TCP](https://aws.amazon.com/about-aws/whats-new/2024/07/amazon-fsx-netapp-ontap-nvme-over-tcp) |

---

### 関連ドキュメント

- [Domain: ブロックストレージ](../README.md)：このモジュールのハブ
- [Multi-AZ が動かすのはアドレスではなくルート](multi-az-moves-a-route-not-an-address.md)：フェイルオーバーで書き換わるものと、動かないアドレス
- [igroup の外側にある 2 つの制御](igroups-are-not-the-only-access-control.md)：portset でパス数を絞る方法
- [ブロックプロトコルの選択肢は世代と HA ペア数で先に狭まる](protocol-choice-is-bounded-before-you-choose.md)：LIF とポートの前提
- [LUN と igroup は AWS の API の外側にある](block-objects-are-outside-the-aws-api.md)：3 つ目の制御面としてのホスト
- [LUN の並べ方が決めているのは復旧の粒度](lun-layout-decides-recovery-granularity.md)：Selective LUN Map と `lun move`
- [スループットは 1 つの設定値では決まらない](../../performance/notes/where-throughput-is-determined-and-shared.md)：8 セッションの根拠になっている帯域
- [ブロックストレージ横断リソースマップ](../../../reference/block-storage-resource-map.md)：資料間の食い違いの一覧
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain: ブロックストレージ](../README.md)

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | `network interface show -vserver <svm> -data-protocol iscsi` で LIF の本数を確認する（SVM を指定すること） | パス数の計算の片方 |
| 2 | `iscsiadm --mode session \| wc -l` と `multipath -ll` を並べて記録する | セッション数とパス数の関係 |
| 3 | `multipath -ll` の prio 値でグループが 2 つに分かれているかを確認する | ALUA が有効か |
| 4 | `grep replacement_timeout /etc/iscsi/iscsid.conf` | 既定は 120。5 にするかを判断する |
| 5 | `wc -c /etc/multipath.conf` | 0 バイトか、`mpathconf` が作った内容か。どちらに従ったかを記録する |
| 6 | Windows で `Get-MSDSMGlobalDefaultLoadBalancePolicy` と `(Get-MPIOSetting).PathVerificationState` | 既定は None と Disabled |
| 7 | Windows で `mpclaim -s -d 0` を実行し、パス総数と Active/Optimized の内訳を記録する | パス数と ALUA |
| 8 | 接続スクリプトを2 回流し、セッション数が増えるかを確認する | 冪等でないこと |
| 9 | `grep CONFIG_NVME_MULTIPATH /boot/config-$(uname -r)` | NVMe/TCP で multipath が成立するか |
| 10 | NVMe/TCP 接続後、`nvme list` で同じ `wwid` のデバイスが複数出ていないかを確認する | multipath が成立していない兆候 |
| 11 | `lun mapping show -fields reporting-nodes` | Selective LUN Map が絞っている範囲 |
| 12 | 検証環境でスループットキャパシティを変更し、両プロトコルに負荷を掛けた状態で 1 秒間隔の direct write の成否と所要時間を記録する | フェイルオーバー時に I/O が継続するか。第 2 世代は変更間に 6 時間空ける必要があるので、やり直しはその後になります |
| 13 | 同時に `nvme ana-log` とコントローラの `state` を 2 秒間隔で記録する | ANA が反転した時点 |

手順 8 と 12 は**検証環境で行ってください。** 手順 8 は本番でパス数を倍にします。**手順 12 はプローブを先に動かし、記録先を確認してから変更を要求してください。** やり直しは 6 時間後です。

手順 1 の LIF 本数は、次の読み取り専用コマンドで確認できます（SVM を指定する）。

```bash
ssh <svm-management-endpoint> network interface show -vserver <svm> -data-protocol iscsi
```

### 期待結果

```text
ノードごとに 1 本ずつ、SVM あたり 2 本の iSCSI LIF が返る。パス数 = LIF 本数 × セッション数。
nr_sessions を 1 動かすとパスは 2 本動く（SVM は両ノードに LIF を持つため）
```

このコマンドは LIF を読むだけで、LIF にもセッションにも変更を加えません。フェイルオーバーの実測（手順 12）は、第 2 世代ではスループットキャパシティの変更間に 6 時間空ける必要があります。

Cyber Resilience Patterns リポジトリの[復旧時間と復旧点の目標のガイド](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/ja/recovery-objectives-guide.md#復旧の層ごとの特徴と実測の所在)は、この文書を、復旧の層ごとの実測の所在として挙げています。値はそちらに写されていません。

## Read next

[LUN の Snapshot は既定で何を保証するか？](a-snapshot-of-a-lun-is-crash-consistent.md)
