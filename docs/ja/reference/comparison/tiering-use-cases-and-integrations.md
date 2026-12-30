---
title: 階層化の使いどころと連携先 — オンプレミスの ONTAP、FSx for ONTAP、Amazon EFS は、コールドデータを移す目的、読んだデータを高速な層へ戻す範囲、つなげる AWS サービスが違う
lifecycle: [assess, design, migrate, optimize]
domains: [cost, data-utilization, performance]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/managing-storage-capacity.html
lang: ja
---

# 階層化の使いどころと連携先

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

---

## 結論

**コールドデータを安い層へ移す仕組みは、オンプレミスの ONTAP（FabricPool）、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の容量プール、Amazon EFS の IA と Archive のどれにもあります。移す単位と、読んだデータを高速な層（EFS は Standard、FSx for ONTAP は SSD）へ戻す範囲が違います。** 高速な層へ戻すと、次からの読み取りは速くなり、戻した分は高速な層の保管料になります。 この文書は、どの場面で使われているか、どの AWS サービスと組み合わせるかを、公開資料から整理します。

| 仕組み | 移す単位 | 資料が挙げる用途 | 読んだデータを高速な層へ戻す範囲 |
|---|---|---|---|
| オンプレミスの ONTAP の FabricPool | 4 KB のブロックを集めた 4 MB のオブジェクト | フラッシュの容量回収（スナップショット、VM バックアップ、VM テンプレート）、保管用のボリューム | ランダムな読みは該当ブロックだけが戻り、順次の読みはコールドのまま |
| FSx for ONTAP の容量プール | ブロック（ONTAP の階層化。容量プールへの書き込み 1 回の平均は 2.93〜4.23 MB と測定。NetApp の文書は 4 MB のオブジェクト） | 移行時の SSD 不足の回避、SSD 容量の見積もり、ストレージ効率が高いワークロード、拠点のファイル共有 | Auto と取得ポリシー default では、測定した範囲で読んだ部分だけが戻りました。All と never は戻りません。測定値は [下記](#このリポジトリの測定値との対応) |
| Amazon EFS の IA・Archive | ファイル | IA は四半期に数回しか読まれないデータ、Archive は年に数回以下しか読まれないデータ（EFS ユーザーガイド） | 既定では戻らず、最初のアクセスで戻す設定にするとファイル全体が戻ります |

![図: 上段は、オンプレミスの NetApp ONTAP から SnapMirror で複製された Amazon FSx for NetApp ONTAP が、コールドブロックを容量プールへ移す流れ。中段は、同じボリュームを Amazon S3 Access Points から Amazon Bedrock Knowledge Bases と Amazon Athena が読む流れ（公開資料の記述）。3 段目は、Amazon EC2 が使う Amazon EFS が、コールドデータのファイルを IA と Archive へ移す流れ。4 段目は、FSx for ONTAP のボリュームが Tamperproof スナップショットと SnapLock（WORM）で守ったまま容量プールへ階層化でき、AWS Backup の論理エアギャップボールトへバックアップをコピーする流れ（公開資料の記述）](../../../_assets/images/tiering-use-cases-map.svg)

図の内容は上の表と本文と同じです（[暗い背景の版](../../../_assets/images/tiering-use-cases-map-dark.svg)、[English](../../../_assets/images/tiering-use-cases-map-en.svg)）。1 段目の FSx for ONTAP と容量プール、3 段目は測定した経路です。1 段目のオンプレミスからの SnapMirror の複製と、2 段目は測定していません（[測っていないこと](#測っていないこと)）。2 段目のボリュームは 1 段目と同じでも別でもかまいません。4 段目は公開資料の記述で、Tamperproof スナップショットと SnapLock の階層化は[FSx for ONTAP を新しく始める組織の使いどころ](#fsx-for-ontap-を新しく始める組織の使いどころ)に、論理エアギャップボールト（AWS Backup がバックアップを本番のアカウントとは別に管理し、削除や変更から守る保管先）は[論理エアギャップボールトの選び方](../../domains/data-protection/notes/aws-backup-air-gapped-vault-as-isolation-option.md)にあります。階層化したデータを S3 Access Points で読む組み合わせは測っていません。

**この表だけでは、どれを選ぶかは決まりません。** 移す単位の違いは、読み方が決まっている場面で月額と遅延の両方に出ます。知りたいことごとの入口は次のとおりです。オンプレミスの使い方は「[オンプレミスの ONTAP での使いどころ](#オンプレミスの-ontap-での使いどころ)」、FSx for ONTAP の新規と既存は 2 つの節、AWS のサービスとの連携は「[AWS のサービスと SaaS との対応](#aws-のサービスと-saas-との対応)」、測定値は「[このリポジトリの測定値との対応](#このリポジトリの測定値との対応)」、判断の順序は「[選び方](#選び方)」です。

> **区分**: `documented`。公開資料を 2026-12-26 に全文で読んだ範囲です。設計上の考慮を整理したもので、法務やコンプライアンスの判断、規制への適合の判断ではありません。「測定値」と書いた箇所は、このリポジトリの別のノートが東京リージョンで測った値の引用で、この文書では新たに測っていません（[測っていないこと](#測っていないこと)）。事例の数値（削減率、移行時間）は資料の記述で、再現していません。

**用語**: 「コールドデータ」は、しばらく読まれていないデータです（EFS はファイル単位、ONTAP はブロック単位で判定します）。「ホットデータ」は、よく読まれるデータです。「取得ポリシー」は、FSx for ONTAP のボリュームの `cloud-retrieval-policy` の設定で、コールドデータを読んだときに SSD へ戻すかどうかを決めます。「Spoke」は、この Hub と並ぶ、用途別の公開リポジトリです。

---

## 調べた範囲と調べ方

**調べたのは、次の 4 つの問いです。** 公式文書、AWS の公式ブログ、NetApp の公式文書を、検索結果の抜粋ではなく本文で読みました。

1. オンプレミスの ONTAP を使う組織は、この機能をどの用途で使っているか
2. FSx for ONTAP を新しく始める組織と、すでに使っている組織は、どの用途で使うと想定されているか
3. AWS 上のどのシステムやサービスと組み合わせると想定されているか
4. Amazon EFS の IA・Archive は、AWS の公式文書でどの用途に向けて説明されているか（[Managing storage lifecycle](https://docs.aws.amazon.com/efs/latest/ug/lifecycle-management-efs.html)、2026-12-26 に全文）

**事例の数が少ないことは、この文書の範囲です。** 事例として読めたのは、AWS Partner のテレコム向け SaaS の 1 件と、匿名の製造業の移行 1 件、拠点のファイル共有の構成例 1 件です。それ以外は、各社が書いた「想定される用途」の記述で、実際の利用件数は分かりません。

---

## オンプレミスの ONTAP での使いどころ

**FabricPool は、AFF と、SSD だけの FAS のアグリゲートを性能層にして、オブジェクトストアをコールドデータの置き場にする機能です。** ブロック単位で動くので、ファイルでも LUN でも使えます。アプリケーションは移動を意識しません（[NetApp の概念説明](https://docs.netapp.com/us-en/ontap/concepts/fabricpool-concept.html)）。

| 用途 | 向くポリシー | 資料の記述 | 注意点 |
|---|---|---|---|
| スナップショットと、スナップショットを使うバックアップの容量回収 | Snapshot-Only | VM のバックアップと、アクティブなファイルシステムと共有しないブロックを移す | オンプレミスの ONTAP では、復元時にコールドブロックが性能層へ戻ります。FSx for ONTAP では取得ポリシーが never のとき戻りません |
| 使われていない VM、VM テンプレート、データストアのコールドデータの部分 | Auto | `tiering-minimum-cooling-days` でコールドと見なす日数を決める | 遅延に敏感なアプリケーションでは、戻りの速度が影響します |
| 二次データ（保護用、規制上の保管）のボリューム | All | ほとんど読まれない保管用のボリュームに向く | VMware のデータストアには勧められていません。書いたデータがすぐ移るためです。復旧で全件を読むときは、コールドデータの層から読むので遅くなります。FSx for ONTAP の All は読んでも SSD へ戻りません。このリポジトリの測定では、容量プールにある小さなファイル 20,000 個の走査が、1 回目に約 550 秒でした（Auto のボリューム 3 本、取得ポリシー default・never・on-read の範囲。All では測っていません。2 回目の約 11 秒はキャッシュの値で、復旧時間の見積もりには使えません（[測っていないこと](#測っていないこと)）。[測定ノート](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)） |
| SAN（FC、iSCSI）のデータ | プライベートなオブジェクトストア | SAN のタイムアウトは 60〜120 秒で、再接続しません。パブリッククラウドの到達性は保証できないので、プライベートクラウドを勧めています | パブリックな S3 を使うかは、停止しても許容できるかで決めます |

出典は、[FlexPod の FabricPool の説明](https://docs.netapp.com/us-en/flexpod/hybrid-cloud/cloud-fabricpool_fabricpool.html)（2026-12-26 に全文）です。この説明が挙げる動作は次のとおりです。

- 4 KB のブロック 1,024 個を集めて、4 MB のオブジェクトにする。大きさは変えられない
- コールドブロックが読まれてホットになると、要求されたブロックだけが戻る。オブジェクトやファイル全体は戻らない
- ランダムな読みは戻り、アンチウイルスのような順次の読みはコールドのまま残る
- 既定では、性能層の使用率が 50% を超えたときだけ移す。70% を超えると、コールドデータを性能層へ書き戻さずに直接読む（この 70% は ONTAP 9.7 より前の値で、9.7 以降は 90% です。[階層化ポリシーの比較](tiering-policies.md) の TR-4598 の記述）
- 暗号化は AES-256-GCM を性能層から保ち、オブジェクトストアへの経路は TLS 1.2

**これらのしきい値は ONTAP 本体の既定値です。** FSx for ONTAP の SSD 使用率のしきい値は別にあります（[階層化ポリシーの比較](tiering-policies.md)）。

**非アクティブデータレポート（IDR）で、移す前にコールドデータの量を見積もれます。** 既定の 31 日でコールドデータを数えます。実際に移る量は、ボリュームのポリシーで変わるので、IDR の値と一致するとは限りません。

---

## FSx for ONTAP を新しく始める組織の使いどころ

| 場面 | 資料が書く内容 | 確認する点 |
|---|---|---|
| 大きなデータの移行 | 書いたデータは、いったん SSD に入ってから移ります。書く速さが移る速さを超えると、移行が止まり、SSD が 98% を超えると階層化も止まります。Cloud Write は、容量プールへ直接書く機能です | NFS だけが対象です。ボリュームの階層化ポリシーは All、バージョンは 9.14.1P5 以上です。SnapMirror の送信元や宛先にはできず、既存のバックアップがあるボリュームでは有効にできません。無効にしたあとは、バックアップを有効にします。SMB の移行は SSD へ書かれます。インラインの重複排除と圧縮は効きますが、SSD 上のバックグラウンドの重複排除と圧縮は効かないので、下の効率の例とは同じになりません |
| SSD の大きさの見積もり | コールドデータとホットデータの比率（例として 80 対 20）で、SSD を小さく見積もります。容量プールに置くデータ 10 GiB ごとに、メタデータ用の SSD を 1 GiB 見込みます | 比率が分からないときは、Snapshot-only から始めます |
| ストレージ効率が高いワークロード | ファイル共有、バックアップ、ソースコードのリポジトリ、メディア、EDA、ビッグデータの前処理、ゲノム解析。効率の例は、ホームディレクトリで圧縮と重複排除の合計 65%、仮想マシンで 70%、データベースで 65〜70%、EDA で 75% | 例の数値で、測定ではありません。自身の環境で得られるデータの効率化機能の期待値は、検証で確認しましょう |
| 拠点（支店）のファイル共有 | Multi-AZ の FSx for ONTAP を中心に、拠点側へ FlexCache を置きます。構成例では、SSD と容量プールの比率を 30 対 70、スループットを 256 MBps、容量を 100 TB で見積もっています | FlexCache のライトバックは、書き込み元と書き込み先の遅延が 8 ms を超えるあたりから効果が出ると、資料は書いています。ONTAP 9.15.1 以上が条件です |

出典: [AWS Storage Blog: Cloud Write](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/)、[AWS Storage Blog: サイジング](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/)、[AWS Storage Blog: 拠点のファイル共有](https://aws.amazon.com/blogs/storage/how-a-customer-reduced-storage-tco-by-28-with-amazon-fsx-for-netapp-ontap/)（いずれも 2026-12-26 に全文）。

**匿名の製造業の移行が 1 件あります。** ONTAP 以外の移行元から、300 TB を超えるデータを移す事例で、階層化の完了を待って何度も止めたために約 2 週間かかっていたものが、Cloud Write で約 2 日（85% 短縮）になったと、AWS のブログが書いています。条件（ファイル数、ネットワーク、手順）は書かれていないので、自分の移行に当てはめる値としては使えません。移行元が ONTAP のときは、SnapMirror で移し、宛先のボリュームを All にする方法も同じブログが挙げています。**移行中は、CloudWatch で SSD の使用量を見張ります。** SSD が埋まると階層化が止まると、サイジングのブログが書いています。止まる原因（流入が階層化の速さを上回る）と対処、移行のパターンは [階層化 All での移行が止まる条件](../../playbooks/03-migrate/notes/tiering-all-migration-stalls-when-inflow-exceeds-tiering.md) にあります。

**FSx for ONTAP では、Tamperproof スナップショットと SnapLock を使うボリュームも、容量プール階層へ階層化できます。** AWS のユーザーガイドは、SnapLock の種別に関係なく、すべての SnapLock ボリュームで容量プールへの階層化に対応すると書いています（[How SnapLock works](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/how-snaplock-works.html)、2026-12-30 に確認）。NetApp の KB は、オンプレミスの ONTAP では、オブジェクトストアへ階層化したデータを改ざんできないものとして扱えないので、Tamperproof スナップショットを階層化しないボリューム（階層化ポリシー `none`、階層化したブロックなし）に限ると書いています。同じ KB は、FSx for ONTAP では ONTAP とオブジェクトストアが完全にマネージドで利用者が触れられないため、SnapLock Compliance と Tamperproof スナップショットに対応できると書いています（[NetApp の KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)）。 WORM で守るデータを容量プール階層に置けるので、保護したデータの保管料を下げられます。保持期間は有効にしたあと短くできないので、値と対象のボリュームを決めてから有効にします。

---

## FSx for ONTAP をすでに使っている組織の使いどころ

- **ボリュームの階層化ポリシーを見直す。** 作り方によって既定のポリシーが違います（[作成方法ごとの既定値](../../playbooks/06-optimize/notes/tiering-defaults-differ-by-creation-method.md)）。既定が Snapshot-only のままのボリュームは、アクティブなデータが SSD に残ります。変更したあとは、Amazon FSx の UpdateVolume API の応答だけで済ませず、ONTAP 側のボリュームの設定を読み戻して反映を確かめます。取得ポリシーを on-read にしたボリュームでは、階層化ポリシーを all に変える操作を ONTAP が拒否したのに、UpdateVolume は成功を返した例を測定しました。見直しの成否は、SSD の使用率、容量プールへ移った割合、コールドデータを読んだ遅延の 3 つで見ます。Spoke の FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns は、ポリシーと cooling period の見直し案を出す運用ツール（OPS3 Tiering Optimizer）を載せています。この文書では動かしていません。
- **コールドデータの読み出しを前提にした設計にする。** 読んだときに SSD へ戻るかどうかは、ポリシーと取得ポリシーで決まります（[階層化ポリシーの比較](tiering-policies.md)、[測定ノート](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)）。読み取りの性能を測るときは、階層化後も SSD 層に残ったブロックが読み取りに使われることに注意します（[階層化のローカルキャッシュ](../../domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md)）。
- **Tamperproof スナップショットの保持期間を、有効にする前に決める。** FSx for ONTAP では、階層化するボリュームでも Tamperproof スナップショットを使えます（[NetApp の KB](https://kb.netapp.com/on-prem/ontap/DP/SnapLock/SnapLock-KBs/Why_is_TPS_supported_on_fabricpool_volumes_in_FSx_but_not_on-prem_ONTAP)）。 オンプレミスの ONTAP の文書にある「FabricPool のボリュームでは使えない」という制約は、オンプレミスの ONTAP のものです。ロックは期限まで解除できないので、保持期間とスナップショットの数を決めてから有効にします。
- **S3 Access Points で、同じボリュームを AWS のサービスへ見せる。** データを S3 へコピーせずに使えます。ただし、使えない操作があります（[S3 Access Points の制約](../../domains/data-utilization/notes/s3-access-point-constraints.md)）。
- **アーカイブ用のクラスへ移す。** 階層化とは別の仕組みで、元のパスで開けなくなります（[アーカイブの用途と連携](../../domains/data-utilization/notes/archive-use-cases-and-integrations.md)、[階層化とアーカイブは順序の関係](../../domains/cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)）。 なお、東京リージョンの検証用ファイルシステムでは、2026-12-21 以降、S3 Access Points を送り元にして汎用バケットへコピーするサーバー側のコピー（`CopyObject`、`UploadPartCopy`）が 403 `AccessDenied` になりました。2026-12-08 までは同じ構成で通っていました。原因は特定できておらず、公開の告知も見つかっていません。クライアントで `GetObject` してから `PutObject`（大きいファイルはマルチパート）で書く方法は通り、SHA-256 は一致しました。サーバー側のコピーに頼る設計では、この方法を代わりの経路として用意します。

---

## AWS のサービスと SaaS との対応

**S3 Access Points をボリュームに付けると、S3 を入口にするサービスが、コピーなしでボリュームのファイルを読み書きできます。** ユーザーガイドが手順を載せているのは、次の 7 つです（2026-12-26 に全文）。

| 連携先 | 使い方（ユーザーガイドの説明） | 向く利用者 |
|---|---|---|
| Amazon Athena | NFS や SMB の共有に置かれたファイルを、AWS Glue Data Catalog を介して SQL で照会する | データ分析の担当 |
| AWS Lambda | ファイルに対してサーバーレスで処理する。サムネイルの生成、文書の文字抽出、音声の文字起こし | アプリケーションの開発者 |
| AWS Glue | Apache Spark、Python シェル、Ray で変換し、結果を同じボリュームへ書く | データエンジニア |
| Amazon Bedrock Knowledge Bases | ボリューム上の文書を根拠にした RAG を作る | 生成 AI を作る担当 |
| Amazon EMR Serverless | クラスターなしで PySpark と Spark SQL を動かす | データエンジニア |
| Amazon CloudFront | ボリュームの動画を HLS で配信する | メディアの制作担当 |
| AWS Transfer Family | ボリュームを SFTP、FTPS、FTP の窓口として社外へ見せる | 外部とファイルを交換する担当 |

**アクセスポイントの作り方には、あとから変えられない設定があります。** 接続元のネットワーク（VPC に限定するか）は、作ったあとに変更できません（[S3 Access Points の制約](../../domains/data-utilization/notes/s3-access-point-constraints.md)）。連携先がその接続元から届くかを、先に確かめます。たとえば Athena のチュートリアルは、Athena が VPC の外のマネージドな基盤から S3 にアクセスするため、接続元が internet のアクセスポイントを前提にしており、VPC に限定したアクセスポイントは Athena の要求を拒否すると書いています（[Athena のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-query-data-with-athena.html)、2026-12-26 に確認）。公開側の連携（Transfer Family で社外へ見せる、RAG の根拠にする）では、対象にするデータの分類とアクセス権を先に決めます。権限は、AWS 側（IAM とアクセスポイントのポリシー）と、ファイルシステム側のユーザーの両方で許可される必要があります。読み取りの記録は、要求元の IAM プリンシパルを CloudTrail のデータイベントで残す設計にします。

**このほかに、AWS が告知で挙げている連携先があります。** Amazon SageMaker での学習、Amazon Quick Suite の知識ベース、S3 と連携するサードパーティのサービスです（[AWS News Blog](https://aws.amazon.com/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/)）。告知は連携できると書いていますが、個々のサードパーティ製品での確認結果は書いていません。

**コンテナ（Amazon EKS）からは、Trident という CSI ドライバーで使います。** 学習したモデルを SnapMirror でオンプレミスから FSx for ONTAP へ複製し、推論の Pod が 1 つのボリュームを共有する構成を、AWS のブログが示しています（[Hybrid ML inferencing](https://aws.amazon.com/blogs/storage/hybrid-ml-inferencing-on-amazon-eks-with-amazon-fsx-for-netapp-ontap-and-on-premises-netapp/)）。Pod の起動が 1 回目の 228 秒から、2 回目以降は約 101 秒になった値は、そのブログの測定です。短くなったのは、モデルのダウンロードと CUDA カーネルのコンパイルを省けた分で、残りの時間は GPU ノードの用意（約 31 秒）とモデルの GPU メモリへの読み込み（約 67 秒）です。1.5B のモデルと g6.4xlarge の 1 構成の値です。モデルを置くボリュームの階層化ポリシーは、そのブログに書かれていません。All や Auto のボリュームにモデルを置くと、コールドデータになったあとの最初の読みが遅くなる可能性があります（この組み合わせは測っていません）（[測っていないこと](#測っていないこと)）。

**AWS Partner の事例が 1 件あります。** テレコム向けの SaaS を提供するパートナーが、運用データを NFS で書く EKS 上のサービスと、Athena で照会する分析で、同じボリュームを S3 Access Points で共有し、分析用の S3 バケットの複製をなくして、分析用のストレージの量を 20% 減らしたと書いています（[AWS Storage Blog](https://aws.amazon.com/blogs/storage/how-mycom-optimized-its-saas-data-fabric-with-amazon-s3-access-points-and-amazon-fsx-for-netapp-ontap/)）。この事例のアクセスポイントは VPC に限定されており、読む側（AWS Glue のクローラー）は、ファイルシステムと同じサブネットの VPC 接続を通します。Athena がこの構成でどう読むかは、事例のブログに書かれていません。上の Athena のチュートリアルの前提（internet のアクセスポイント）と合わせて、自分の構成で確かめます。1 事例の構成なので、マルチテナントの設計へは一般化していません。

> **階層化との関係**: 容量プールに移ったデータを S3 Access Points から読むときの遅延と課金は、読んだ資料に書かれていません。調べた Spoke（FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns、FSx-for-ONTAP-Cyber-Resilience-Patterns）にも、この組み合わせの記録は見つかりませんでした。そこで、遅延を、測定のためだけに作った東京リージョンのファイルシステム（第 1 世代 Single-AZ、128 MBps）で 2026-12-28 に 1 回測りました。容量プールから読んだことを `CapacityPoolReadBytes` で確かめた値は、64 KiB の範囲指定 `GetObject` の遅延の平均が 114 ms（SSD 上の同じデータは 50 ms）、40 MiB の `GetObject` の速度の平均が 72 MB/s（SSD 上は 94 MB/s）でした（20 オブジェクトずつ。[測定の条件](../../domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md#新しいファイルシステムでの測定)）。課金は測っていません。理由は「[測っていないこと](#測っていないこと)」にあります。<!-- spoke-checked: aws-service -->

### EFS に置いたデータを AI と分析のサービスで使う手段

**Amazon EFS には、FSx for ONTAP の S3 Access Points のように、ファイルシステムのファイルを S3 API で読み書きさせる機能はありません。** EFS のユーザーガイド、Amazon Bedrock Knowledge Bases のデータソースの一覧（[Create a managed knowledge base](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-create.html)）、AWS の What's New を、2026-12-28 に探した範囲です。EFS の「アクセスポイント」は、NFS でマウントするときの入口で、S3 API の入口ではありません。取れる手段は次の 4 つです。

| 手段 | できること | 考慮事項 |
|---|---|---|
| EFS をマウントできるサービスから読む | AWS Lambda、Amazon ECS、Amazon EKS、Amazon SageMaker の学習ジョブ（[FileSystemDataSource](https://docs.aws.amazon.com/sagemaker/latest/APIReference/API_FileSystemDataSource.html)）、Amazon Bedrock AgentCore の Runtime（EFS のアクセスポイントを指定してマウントする。[What's New](https://aws.amazon.com/about-aws/whats-new/2026/05/amazon-bedrock-agentcore-runtime/)） | S3 を入口にするサービス（Athena、Bedrock Knowledge Bases の S3 データソースなど）からは読めない |
| AWS DataSync で S3 バケットへコピーする | S3 を入口にするサービスで使える（[DataSync で EFS から S3 へ転送する手順](https://repost.aws/knowledge-center/datasync-transfer-efs-s3)） | データが 2 か所になる。コピー先の保管料と DataSync の料金、反映までの遅れ、権限を 2 か所で管理する手間 |
| データの正本を S3 に移し、ファイルとしては Amazon S3 Files で使う | 同じデータを S3 API とファイルの両方で使える。S3 Files は EFS の技術で作られ、S3 のバケットをファイルシステムとしてマウントする（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/)） | データの移行が要る。ファイルとして書いた内容が S3 に反映されるまでの時間と、S3 Files の課金がかかる（[S3 Files と S3 Access Points の比較](../../domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md)） |
| Bedrock Knowledge Bases のカスタムコネクターで取り込む | EFS の文書を、API で知識ベースへ直接取り込む | 取り込みの処理を自分で作り、ファイルの更新を追う |

データを 2 か所に置かずに、NFS（または SMB）と S3 API の両方で同じファイルを使いたい場合は、データを FSx for ONTAP へ移して S3 Access Points を付ける手段もあります。この場合は、移行の作業と、FSx for ONTAP の最小構成の月額（SSD 1,024 GiB とスループットキャパシティ）がかかります。どれを選ぶかは、S3 API で読むサービスがどれだけあるか、コピーの反映の遅れを許せるか、データを移せるかで決まります。

---

## このリポジトリの測定値との対応

東京リージョンで 1〜2 回測った値で、区分は `verified` です。EFS は Regional、Elastic、NFSv4.1。FSx for ONTAP は Single-AZ 第 1 世代、128 MBps、ONTAP 9.19.1P4D3、取得ポリシーは default です。1 行だけ引用するときは、この環境を添えてください。測っているものが行ごとに違う（先頭の 1 バイトまでの時間、64 KiB を読み終えるまでの時間）ので、行どうしの数値は比べません。

| 判断 | 測定値 | ノート |
|---|---|---|
| EFS の IA・Archive へ移る時間 | 書いてから約 24 時間後（AFTER_1_DAY 設定。23 時間 49 分では変わらず、24 時間 4 分で移動） | [EFS の測定](../../domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) |
| EFS でコールドデータのファイルを最初に読む遅延（東京、Regional、Elastic、1 回） | 先頭の 1 バイトまで 77.6〜119.2 ms（Standard は約 3 ms） | 同上 |
| 最初のアクセスで戻す設定のとき | 256 MiB のファイルを 1 MiB だけ読んでも、ファイル全体（約 268 MB）が Standard へ戻る | 同上 |
| FSx for ONTAP の All で容量プールへ移る割合 | 書いた直後 72.7%、続けて 96.3%（Auto の対照は 100% SSD のまま） | [FSx for ONTAP の測定](../../domains/cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md) |
| FSx for ONTAP でコールドデータの 64 KiB を読む遅延（Single-AZ 第 1 世代、128 MBps、Auto、取得ポリシー default） | 80〜86 ms（2 回）。キャッシュを捨てたあとの再読み込みは 2.4〜4.8 ms | 同上 |

上の表の行は、それぞれ別の測定の値です。このリポジトリの階層化の読み取りの測定は 5 組あり、クライアントと読み方が組ごとに違います。同じデータ、同じ種類のクライアント、同じ 7 つの読み方で、EFS の IA と Archive、FSx for ONTAP の容量プール、S3 Standard を並べた値と、どの組どうしなら並べてよいかは、[同じ 7 つの読み方での比較](../../domains/performance/notes/cold-reads-efs-fsx-ontap-s3-standard-same-seven-operations.md)にあります。その比較では、時間の順序が読み方ごとに入れ替わりました。

- 52.8 MB の CSV の中ほどを 8 MiB 読む: EFS の IA と Archive が 155.7〜158.3 ms、S3 Standard が 281.1 ms、FSx for ONTAP が 810.2 ms
- 小さな文書 500 個を 1 個ずつ読む: 1 個あたり FSx for ONTAP が 22.4 ms、S3 Standard が 37.8 ms、EFS の IA と Archive が 42.9〜44.5 ms

---

## 選び方

読み方を先に決めると、次のように絞れます。

1. **コールドデータが、同じファイルの一部だけ読まれる**（大きなファイル、アーカイブされた書類の一部）: FSx for ONTAP の取得ポリシーが default の Auto では、測定した範囲で、読んだ部分だけが戻りました（1 構成、2 回）。EFS の最初のアクセスで戻す設定は、ファイル全体が戻りました。どちらも、自分のデータで 1 回測って確かめます。
2. **小さなファイルが大半を占める**: EFS の IA・Archive は 128 KiB 未満のファイルを 128 KiB として扱うので、保管料が下がる量が小さくなります。測定は [EFS の測定](../../domains/cost/notes/efs-tiering-transition-and-read-behavior-measured.md) にあります。
3. **移行の途中で SSD が足りなくなりそう**: FSx for ONTAP の Cloud Write の条件（NFS、All、9.14.1P5 以上）を確かめます。
4. **S3 を入口にするサービスで同じデータを使いたい**: FSx for ONTAP は S3 Access Points で対応します。EFS のデータを S3 API で読むには、S3 へのコピー（DataSync など。スケジュール実行は最短 1 時間）が要ります。S3 Files は、S3 バケットを正本にしてファイルとして読む仕組みで、向きが逆です。出典と測定値は [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md) の鮮度の節にあります。鮮度の違いは [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md) にあります。
5. **SAN のデータをパブリックなオブジェクトストアへ移す**: 停止したときに許容できるかを、先に決めます。
6. **FSx for ONTAP が要らない場合**: NFSv4 系の Linux だけで足り、ONTAP の機能（SnapMirror、FlexClone、ONTAP のスナップショット）を使わず、コールドデータの割合が大きいときは、Amazon EFS の月額が低くなります。[ファイルストレージの階層化とコスト](file-storage-tiering-and-cost.md) の試算では、頻繁に読まれる割合が 20% 以下で EFS が低く（20% で約 $1,372 と約 $1,467）、50% 以上で FSx for ONTAP が低くなりました（50% で FSx for ONTAP が約 $2,472、EFS が約 $2,908）。前提は 10 TiB、東京、Multi-AZ の単価（EFS は Regional）、頻繁に読まれる部分を月に 4 回すべて読むことで、読み書きの量は仮置きです。遅延の測定は Single-AZ 第 1 世代で行ったので、この試算の構成とは別です。

**どの選択肢にも制約があります。** FSx for ONTAP は、SSD の最小の確保量（1,024 GiB）、取得ポリシーの設定、SSD 使用率のしきい値を設計に含める必要があります。EFS は、戻り方の設定（最初のアクセスで戻す、戻さない）が月額と遅延の両方を動かし、128 KiB 未満のファイルは 128 KiB として課金されます。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| 容量プールのデータを S3 Access Points から読んだときの課金と、容量プールの読み出し操作数との対応 | 技術的に難しい | 請求の明細が、ファイルシステムとボリュームの単位で、時刻つきで出ること。今の請求は日次でアカウント全体の値 | 専用のアカウントで 1 日に 1 種類の読みだけを行い、Cost Explorer の使用量と CloudWatch の操作数を比べる |
| EFS の IA・Archive と、FSx for ONTAP の容量プールの暗号化 | 範囲外 | この文書は階層化の動作を扱う。暗号化を比べる文書を別に作ること | 各サービスのユーザーガイドの暗号化のページを読む |
| 上の事例の削減率と移行時間の再現 | 範囲外 | 事例と同じ規模と条件（ファイル数、ネットワーク）を用意できること | 事例のブログの条件で、移行の時間と削減率を測る |
| AWS Partner や SaaS 製品ごとの連携結果 | 対象外の製品 | 製品ごとに、連携を試す環境と利用の許諾があること | 製品のドキュメントの手順で、S3 Access Points のエイリアスを接続先にして読む |
| オンプレミスの ONTAP から S3 へ階層化したときの遅延と費用 | 範囲外 | この文書は FSx for ONTAP と EFS の判断を扱う。オンプレミスの ONTAP と回線があること | FabricPool の接続先を S3 にして、コールドデータの読み取りと請求を記録する |
| FabricPool のしきい値（50%、9.7 以降の 90%）の FSx for ONTAP での挙動 | 時間 | 専用のファイルシステムで、SSD の使用率を 50% と 90% の前後に変えられること | 使用率を変えながら、階層化と読み戻しの量を CloudWatch で読む。FSx for ONTAP の値は [階層化ポリシーの比較](tiering-policies.md) にある |

---

## 参照した一次情報

| 出典 | 使った内容 | 確認日 |
|---|---|---|
| [ONTAP FabricPool の概念](https://docs.netapp.com/us-en/ontap/concepts/fabricpool-concept.html) | ブロック単位の動作、ファイルと LUN の両方に使えること | 2026-12-26（全文） |
| [FlexPod の FabricPool](https://docs.netapp.com/us-en/flexpod/hybrid-cloud/cloud-fabricpool_fabricpool.html) | ポリシー別の用途、4 MB のオブジェクト、50% と 70%（ONTAP 9.7 より前）のしきい値、SAN の注意、暗号化 | 2026-12-26（全文） |
| [AWS Storage Blog: Cloud Write](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/) | 移行の事例、Cloud Write の条件 | 2026-12-26（全文） |
| [AWS Storage Blog: サイジング](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) | コールドデータの量の見積もり、SSD の見込み、ワークロード別の効率 | 2026-12-26（全文） |
| [AWS Storage Blog: 拠点のファイル共有](https://aws.amazon.com/blogs/storage/how-a-customer-reduced-storage-tco-by-28-with-amazon-fsx-for-netapp-ontap/) | FlexCache と 30 対 70 の見積もり構成 | 2026-12-26（全文） |
| [S3 Access Points と AWS サービス](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html) | 連携先 7 件 | 2026-12-26（全文） |
| [AWS News Blog: S3 との統合](https://aws.amazon.com/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/) | 連携先の告知 | 2026-12-26（全文） |
| [AWS Storage Blog: Hybrid ML inferencing](https://aws.amazon.com/blogs/storage/hybrid-ml-inferencing-on-amazon-eks-with-amazon-fsx-for-netapp-ontap-and-on-premises-netapp/) | EKS、Trident、SnapMirror の構成と測定 | 2026-12-26（全文） |
| [AWS Storage Blog: AWS Partner の SaaS の事例](https://aws.amazon.com/blogs/storage/how-mycom-optimized-its-saas-data-fabric-with-amazon-s3-access-points-and-amazon-fsx-for-netapp-ontap/) | パートナーの事例 | 2026-12-26（全文） |

---

## 比較時点

2026-12-26 時点の情報です。**機能とバージョンの条件は変わります。** 設計に使う前に各出典の現行版を確認してください。

---

## 関連ドキュメント

- [比較マトリクス](README.md): このディレクトリのハブ
- [階層化ポリシーの比較](tiering-policies.md)
- [ファイルストレージの階層化とコスト](file-storage-tiering-and-cost.md)
- [Amazon EFS と FSx for ONTAP の選び分け](efs-and-fsx-for-ontap-selection.md)
- [業種別のリソースマップ](../industry-resource-map.md)
- [ワークロード別の入口](../workload-entry-map.md)
- [書き込みが読めるようになるまでの時間](../../domains/data-utilization/notes/how-long-until-a-write-is-visible.md)
- [知見の分類ポリシー](../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../README.md) | [Reference](../README.md) | [比較マトリクス](README.md)

<!-- lang-switcher:start -->
🌐 [日本語](tiering-use-cases-and-integrations.md) | [English](../../../en/reference/comparison/tiering-use-cases-and-integrations.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
