---
title: ファイルを S3 Glacier 系へ移してボリュームから取り除く用途は、元のパスで開けなくなってよく戻しを待てるデータに限られ、連携できる AWS サービスの多くはバケット側にしかつながらない
lifecycle: [assess, design, operate]
domains: [data-utilization, cost, data-protection]
evidence: documented
source: https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html
lang: ja
---

# ファイルを S3 Glacier 系へ移してボリュームから取り除く用途は、元のパスで開けなくなってよく戻しを待てるデータに限られ、連携できる AWS サービスの多くはバケット側にしかつながらない

アーカイブレスは、サーバーレスでサーバーの所在やリソースを意識しなくてよいのと同じように、アーカイブしたデータの所在やリソースを利用者が意識しなくてよくする考え方です。処理は 2 つあります。1 つは、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）のボリュームでアクセス頻度の低いファイルを S3 Glacier 系のクラスへコピーし、コピーが元と一致するかを整合性チェックで確かめ、人が承認した後に元を取り除いて、ボリュームの容量を空けるアーカイブ処理（ボリュームから S3 Glacier へ）です。もう 1 つは、S3 のデータを FSx for ONTAP のボリュームにファイルとして取り込み、ファイルのアクセス権限（Windows の ACL、UNIX の所有者）と ONTAP の監査ログの下に置く取り込み処理（S3 からボリュームへ）です。どちらも AWS Step Functions と AWS Lambda による、確認と承認の付いたサーバーレスの流れで、再利用できるコード（archive-verify-delete）として公開しています。東京リージョンでの実機の確認は、このコードが書かれたとおりに動くことの裏付けです。

ここで「意識しなくてよい」は、元のパスで透過的に開けるという意味ではありません。取り除いたファイルは元のパスでは開けず、戻すには復元の要求と待ち（クラスと取り出し階層によって数分から 48 時間）が要ります。所在を追う手間が減るのは、どのファイルがどこへ移ったかを台帳（Amazon DynamoDB）が記録し、コピーする、整合性チェックをする、取り除く、戻す、取り込むをステートマシンが行い、運用中の運用者は実行の開始と承認を行うからです（初回の設定と、戻した後の属性の付け直しも人が行います）。このノートは、そのうちアーカイブ処理が自分のデータに適しているかを判断するためのものです。取り込み処理の権限と監査は、[取り込んだファイルの所有者・ACL・監査](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査)と[復元待ちの取り込みと承認の有効期間](../../security-governance/notes/access-point-authorization-layers.md#復元待ちの取り込みと承認の有効期間)にあります。

FSx for ONTAP のボリュームから、アクセス頻度の低いファイルを S3 Glacier 系のクラスへ移し、元を取り除く運用は、どのデータにも合うわけではありません。このノートは、公開された事例と規則の条文から、合う用途と合わない用途を分け、合わない場合の代替と、AWS のサービスや外部の製品が流れのどの段階につながるかを整理します。元のパスでファイルを開き続けたいデータは、この運用ではなく、ボリュームの階層化（容量プール）で扱います。取り除いた後の唯一の写しは、Object Lock などを設定していないアーカイブ用のバケットのオブジェクトで、権限があれば消せます（[結論](#結論)の 6）。

このノートでは、移す先のストレージクラスを「S3 Glacier 系のクラス」（S3 Glacier Instant Retrieval、S3 Glacier Flexible Retrieval、S3 Glacier Deep Archive の 3 つ）、そのクラスのオブジェクトを置く S3 の汎用バケットを「アーカイブ用のバケット」と書きます。

このノートで「archive-verify-delete」と書くのは、別のリポジトリ [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) にある、ボリュームのファイルを S3 バケットへコピーし、整合性チェックをし、承認の後に元を取り除く実装（[solutions/data-lifecycle/archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)）です。この実装の処理を、このノートでは「写して取り除く流れ」と呼びます。流れの設計は、この Hub（FSx for ONTAP Adoption Playbook）で行いました。

実測値は、次の 4 回の確認から引いています。値の後ろに、この表の番号（確認 1 から確認 4）を付けます。

| 番号 | 日付 | 何を確かめたか | 5 GiB 超のファイル（AWS Fargate の経路） |
|---|---|---|---|
| 確認 1 | 2026-11-26 | 5.5 GiB を含む 7 ファイルの写しと、そのうち 6 ファイルの戻し（残る 1 ファイルは書き換えられていたので、削除も戻しもしていません） | 通った |
| 確認 2 | 2026-11-26 | 11 ファイルを作り、4 ファイルが選ばれた構成での、除外条件、承認の検査、削除と回復の再試行、戻した後の整合性チェック | 通っていない |
| 確認 3 | 2026-11-26 | 256 KiB のファイル 8 つでの、承認と実行の結び付け（delete 関数の直接呼び出し） | 対象外（256 KiB のファイルだけ） |
| 確認 4 | 2026-11-28 | 別の IAM 主体による承認、CloudTrail の記録、戻した後の整合性チェック、削除の再試行と再開、承認の有効期間の超過 | 通った（戻した後の整合性チェック） |

![構成図。上段のアーカイブ処理では、AWS Step Functions が人に承認を依頼し、承認を AWS Lambda が記録する。Amazon FSx for NetApp ONTAP のボリュームのファイルは、Amazon S3 Access Points を通ってアーカイブ先の汎用バケットへコピーされ、整合性チェックの後に元が削除される。下段の取り込み処理では、取り込み元の汎用バケットのオブジェクトが、S3 Access Points を通って Amazon FSx for NetApp ONTAP のボリュームへコピーされる。承認は既定で必要で、削除も上書きもしない](../../../../_assets/images/archive-ingest-overview.svg)

図は、archive-verify-delete の 2 つの処理を並べたものです。上段のアーカイブ処理が、このノートの主題です。下段の取り込み処理は、S3 汎用バケットにあるオブジェクトを、同じ S3 Access Points を通して FSx for ONTAP のボリュームへコピーし、読み戻してチェックサムを比べます。

取り込み処理では、承認が既定で必要です（`requireApproval`、既定は `true`）。取り込み元のオブジェクトも Access Points 側のファイルも削除せず、既にあるキーは上書きしません（`EXISTS`）。S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive のオブジェクトは、復元してからコピーします。実行が復元の完了を確認した時点で承認をもう一度確かめるため、その時点で承認の有効期間（`ApprovalValidityHours`、既定 24 時間）が過ぎていると、復元の料金は払ったのにコピーされません（`APPROVAL_EXPIRED`）。確認は既定で 30 分ごとなので、復元の完了から最大 1 間隔遅れます。取り込みの経路（バケットから Access Points への `CopyObject`）で測った復元待ちは、Deep Archive の `Standard` が要求から 8 時間 10 分〜8 時間 25 分、`Bulk` が 36 時間 01 分〜36 時間 31 分、Flexible Retrieval の `Standard` を `MapConcurrency=1` で直列に 5 件取り込むと 1 件あたり約 3 時間 30 分で合計 17 時間 31 分でした（256 KiB のオブジェクト 5 件、各 1 回、2026-12-09〜11、ap-northeast-1）。値の決め方は、[復元待ちの取り込みと承認の有効期間](../../security-governance/notes/access-point-authorization-layers.md#復元待ちの取り込みと承認の有効期間)と、archive-verify-delete の README の `ApprovalValidityHours` の項にあります。5 GiB を超えるものは AWS Fargate でコピーし、50 GiB を超えるものはバケットに残します。

取り込みの手順と実機での確認は、[archive-verify-delete の README の「取り込み」](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/45af3d5cbb61679322e161a2d1ae7ea5268a7faa/solutions/data-lifecycle/archive-verify-delete#取り込み)（コミットを固定したリンク）にあります。この図には、[暗い背景の版](../../../../_assets/images/archive-ingest-overview-dark.svg)と [English の版](../../../../_assets/images/archive-ingest-overview-en.svg)があります。

> **読み方の案内**: このノートは長いので、目的で入口を選べます。
>
> - 自分のデータが合うか知りたい: [業界別の用途](#業界別の用途と写して取り除く流れの適合)、[ファイル単位で移してはいけないデータ](#ファイル単位で移してはいけないデータ)、[保持規則の例](#保持規則の例)
> - 得になるか知りたい: [保管料金の損益分岐の考え方](#保管料金の損益分岐の考え方)
> - 取り除いた後に何が起きるか知りたい: [実機で確かめた挙動](#実機で確かめた挙動)、[取り除いた結果が及ぶ範囲](#取り除いた結果が及ぶ範囲)
> - 連携したい AWS サービスや製品がある: [連携先と流れの段階の対応](#連携先と流れの段階の対応)（表が 8 つ。先頭が段階ごとの標準の構成で、残りの 7 つが連携先の種類別）
> - これから始める: [自環境での始め方](#自環境での始め方)

## このノートで学べること

- オンプレミスの ONTAP の利用者が、コールドデータ（長いあいだアクセスされないデータ）をオブジェクトストレージやテープへ移している理由と、移した後にファイルが見えるかどうか
- FSx for ONTAP の新規の利用者と既存の利用者が、コールドデータについて公開している根拠
- 業界ごとの用途について、データの種類、読まれにくい理由、戻しに待てる時間、保持規則の例、写して取り除く流れが合うかどうかと、合わないときの代替
- 流れの 12 段階（選ぶ、記録する、コピーする、整合性チェックをする、承認する、取り除く、戻す、検索する、保護する、監査する、通知する、費用を報告する）に、AWS のサービスと外部の製品がどうつながるか。Access Points まで届くのか、アーカイブ用のバケットにしか届かないのか
- 検討、検証、構築、運用の各段階で、自分の環境について何を決めるか

## このノートが答えないこと

- 保持期間や不変性が法令や規制を満たすかどうかの判断。保持規則の例は条文に書かれた数字の転記で、法的な助言ではありません
- 製品の機能比較。比べる表は[アーカイブ用のクラスへ移す仕組みの比較](../../../reference/comparison/archive-tiering-library-options.md)にあります
- 費用の見積り。単価と計算例は[サーバー側コピーのノートの費用の節](s3-access-points-server-side-copy-use-cases.md#アーカイブの往復の費用)にあります
- ファイルを移す操作の手順と実装。実装は [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) にあります

## 前提レベル

intermediate

## 本文

[🏠 リポジトリトップ](../../../../../README.md) | [Domain: データ活用](../README.md)

---

### 結論

誰のためのノートか。FSx for ONTAP のボリュームに、数か月から数年アクセスされないファイルがあり、S3 Glacier 系のクラスへ移すかどうかを決める人です。決めるのは次の 3 点です。自分のデータが「コピーして、整合性チェックをして、承認の後に取り除く」流れに合うか。合わないなら何を使うか。連携したい AWS サービスや製品が、どの段階まで届くか。

> **2026-12-21 の観測**: このノートの結果は、この日より前のものです。2026-12-21 には、検証したアカウントで、Access Point をコピー元、汎用バケットをコピー先とする `CopyObject` と `UploadPartCopy` が、試した 9 条件のすべてで `403 AccessDenied` になりました。バケットから Access Point へのコピーと、同じ Access Point の中のコピーは成功しました。条件と、代わりに通った方法は[別のノート](access-point-to-bucket-copy-denied.md)にあります。

1. **アーカイブ処理に適しているのは、戻しの待ち（クラスと取り出し階層によって数分から 48 時間）に耐えられて、元のパスで開く必要のないデータです。** 公開事例で挙がる、生のシーケンサー出力、完了した制作物の素材、公刊後の研究データがこれに当たります。元のパスで開く前提の事例（FabricPool、容量プール、動的リンクを使うもの）は、元のパスで開ける階層化の話で、写して取り除く流れとは別の仕組みです。単一ファイルが 50 GiB を超えると Access Points へ戻せないため、生映像や生のシーケンスデータなど大きなファイルは、archive-verify-delete は対象に選びません（確認 2 で、51 GiB の疎ファイルが `SKIPPED_TOO_LARGE` で外れることだけを確認。写しと戻しは行っていない）
2. **適さないのは、診療の途中で再参照する画像、書き換え不能な保存を条文が求める記録、保全の義務が続く資料です。** 診療での再参照なら容量プールか S3 Glacier Instant Retrieval、書き換え不能な保存ならバケット側の機能が前提になります。バケット側の Object Lock は不可逆で、保持期間を名指しした承認が要ります。データの大半が数週間で作り直されて削除されるボリューム（定期的に自動削除する scratch、回帰テストや CI の出力）も適しません。何年も残るデータがほとんどなく、アーカイブしても空く容量が小さいためです
3. **連携先の多くは、アーカイブ用のバケットにしか届きません。** S3 Inventory、S3 Metadata、S3 Storage Lens、Amazon Macie、AWS Backup は、読んだページに FSx for ONTAP の Access Points の記載がありませんでした。Access Points 側は、イベント通知、`RestoreObject`、バージョニング、Object Lock、ライフサイクルを使えません。元のボリュームの側を見る道具は、ONTAP REST API、NFS、`ListObjectsV2`、Amazon CloudWatch のメトリクスです
4. **表形式のデータ、データベースのファイル、VM のディスクイメージは、ファイル単位で移しません。** 表やアプリケーションのメタデータが元のパスを指し続けるため、ファイルだけを取り除くと読み取りが失敗します（[ファイル単位で移してはいけないデータ](#ファイル単位で移してはいけないデータ)）
5. **移して得になるかは、単価の差だけでは決まりません。** 1 オブジェクトにつき 40 KB の追加メタデータ、最小保管期間、取り出しとリクエストの料金で、小さなファイルが多いほど差が縮みます（[保管料金の損益分岐の考え方](#保管料金の損益分岐の考え方)）
6. **取り除いた後の唯一の写しは、アーカイブ用のバケットのオブジェクトで、書き換え不能ではありません。** archive-verify-delete は、Object Lock などの書き換え不能な保存を設定しません。権限があれば、オブジェクトも、バージョニングを有効にしたときの版も削除できます（archive-verify-delete の README の「バックアップとの役割分担」と「制約と未確認事項」）。取り除く前に、ボリュームのバックアップの有無と保持期間、バケットの削除を拒否する方針（SCP など）を確かめます（[取り除いた結果が及ぶ範囲](#取り除いた結果が及ぶ範囲)）

![構成図。上の枠の AWS Step Functions が、AWS Lambda（5 GiB 以下のハッシュ）、AWS Fargate（5 GiB 超のハッシュとコピー）、Amazon DynamoDB（状態の記録）、Amazon SNS（承認の依頼）を呼び、承認する人が結果を返す。AWS Step Functions は、Amazon S3 Access Points に CopyObject、DeleteObject、元の HeadObject を呼び、アーカイブ用の汎用バケットにコピー先の HeadObject（整合性チェック）を呼ぶ。下の段では、Amazon FSx for NetApp ONTAP のボリュームのファイルが、S3 Access Points からチェックサム付きのサーバー側コピーで、汎用バケット（S3 Glacier Instant Retrieval、Flexible Retrieval、Deep Archive）へコピーされる。同じリージョンの別のバケットの 2 つ目のコピーは、汎用バケットからではなく S3 Access Points から直接作る（経路 C）。移す前のボリュームは AWS Backup でバックアップできる（経路 A）。バケットが S3 Glacier Instant Retrieval のときは、AWS Cloud の内側の AWS Backup と、AWS の外のバックアップ製品（Clumio など）で守れる（経路 B）。選別は Komprise などのデータ管理ソフトに任せられる（経路 D）。復元の流れは図の下の注記にある](../../../../_assets/images/archive-verify-delete.svg)

図の内容は、戻す流れを除き本文の表と同じです。戻す流れは、比較資料の[流れの表](../../../reference/comparison/archive-tiering-library-options.md#流れ)の段階 7 にあります（[暗い背景の版](../../../../_assets/images/archive-verify-delete-dark.svg)、[English](../../../../_assets/images/archive-verify-delete-en.svg)）。

> **区分**: `documented`。公開ページと規則の条文を 2026-11-26 に読んだ結果です。表の「実測」と書いた箇所だけが、実機で確かめた記録の引用です。法令や規制への適合の判断ではありません。

---

### 用語と区分の語

この節の表と、後の表で使う語です。

| 語 | 意味 |
|---|---|
| 写して取り除く流れ | ボリュームのファイルを、Access Points の S3 API だけで S3 Glacier 系のバケットへコピーし、チェックサムで整合性チェックをし、人の承認の後にだけ元を取り除く流れ。戻すときは、バケットで復元してから Access Points へ写し戻す |
| 流れの 12 段階 | 選ぶ（S1）、記録する（S2）、コピーする（S3）、整合性チェックをする（S4）、承認する（S5）、取り除く（S6）、戻す（S7）、検索する（S8）、保護する（S9）、監査する（S10）、通知する（S11）、費用を報告する（S12） |
| 文書 | AWS またはベンダーの公開ページに、その組み合わせの記載がある |
| 実測 | 実機で確かめた記録がある。出典は、archive-verify-delete の README、他のリポジトリの記録（リンクを付ける）、またはこの Hub の比較資料 |
| 記載なし | 読んだ範囲に、記載も実測もない。非対応という意味ではない |
| 推測 | 読んだ記述からの推論で、測っていない |
| 容量プール | FSx for ONTAP の、使った量だけ課金される低価格の保管領域。ファイルは元のパスで見えたままになる |
| S3 Glacier Instant Retrieval | S3 Glacier 系のうち、復元なしですぐ読めるクラス |
| 復元が要る 2 クラス | S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive。読む前にバケットで復元が要る |

流れの実装は、冒頭で定義した archive-verify-delete です。archive-verify-delete が持つのは S1 から S7 と、S11、S12 の一部（通知と件数のメトリクス）です。S8 から S10 の大半は、利用者が連携先を足します。

---

### オンプレミスの ONTAP で公開されている階層化とアーカイブの用途

オンプレミスの ONTAP から Amazon S3 へ移す方法の対応表（FabricPool、SnapMirror Cloud、Copy and Sync など）は、[サーバー側コピーのノート](s3-access-points-server-side-copy-use-cases.md#オンプレミスの-ontap-での運用からの置き換え)にあります。ここでは、公開された導入事例と製品文書が、コールドデータをなぜ、どう移しているかを足します。業界で示し、数値は条件が書かれていないものを転記しません。

| 用途 | 業界 | 移す理由 | 移した後にファイルは見えるか | 取り出しの記述 | 出典 |
|---|---|---|---|---|---|
| FabricPool と StorageGRID で、使われていないブロックを階層化 | 医療・生命科学の非営利の財団 | 高価な記憶域に画像、動画、測定ファイルのすべてを置き続けると容量と予算が逼迫する | 見える。階層化は透過的で、必要になれば自動で性能層へ戻る | 時間の記載なし | N9、N2 |
| FabricPool と StorageGRID で、データを自動階層化 | 大学の宇宙物理の研究所 | 観測データの保管費用を下げる | 見える（FabricPool は透過）。事例は戻し方に触れていない | 記載なし | N10、N2 |
| FabricPool で媒体コンテンツを階層化 | メディア事業者（欧州） | 制作と保管の費用と需要の均衡 | 見える | 記載なし | N11 |
| データ管理ソフトで最終アクセスの分布を測り、コールドデータを容量ストレージへ | 生命科学企業 | 最終アクセスの分布から、移せる比率を出し、予算要求の根拠にした | 製品の記述は、ユーザーとアプリを止めずに移すとだけ | 記載なし | K2 |
| データ管理ソフトの階層化で、主 NAS の容量を空ける | 製薬企業（匿名） | 非構造データの増加、ハードウェア追加の回避 | 見える。パスを保つと書く | 研究者は変化に気づかないと書く（時間の記載なし） | K3 |
| 自動階層化で NAS のファイルをテープへ | 大学（米国、匿名。ONTAP ではない） | 高速 NAS に数か月から数年アクセスされないファイルを置くのは高価で、将来のために保持は要る | 見える。テープにしかないファイルは自動でディスクへ戻る | 時間の記載なし | Q1 |
| S3 互換のテープ基盤での長期保存 | 放送事業者（英国。ONTAP ではない） | アナログカセットの置き換え。サイバー攻撃からの隔離 | 見えない。素材管理から検索して取り出す | 制作チームは「ほぼ即時」と書く（ベンダーの事例） | SP1 |
| メタデータカタログとポリシーで、ディレクトリ単位にアーカイブ | 研究機関と大学（ONTAP の記載なし） | 急増するシーケンスデータ。使用率の逼迫 | 研究者のアクセスを保つと書く（要約のみ） | 記載なし | SF1 |
| StorageGRID の Cloud Storage Pools で、S3 Glacier 系などへ移す | 一般（製品文書） | 低頻度のオブジェクトの費用削減 | オブジェクトとして StorageGRID が管理する。FabricPool と同じバケットには使えない | FabricPool の階層先には使えない（取り出しの遅延が理由） | N3 |
| SnapMirror Cloud で、スナップショットをオブジェクトストレージへバックアップ | 一般（製品文書） | 長期保持。旧来のテープバックアップの置き換え | 見えない。復元の操作が要る | 取り出しは S3 の取り出し時間に従う | N4 |

読み取れることは 3 つです。

1. 公開事例の動機は、容量の逼迫と費用です。コールドデータの比率を最終アクセスで測ってから移す順序（K2、A4）は、流れの S1 に使えます
2. 元のパスで開ける事例（N9、N10、K3、Q1）が大半で、ファイルを S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive へ写してボリュームから取り除く ONTAP の公開事例は、読んだ範囲に見つかりませんでした。FabricPool と Cloud Tiering の対象クラスは、この 2 クラスを含まないと書かれています（N1、N6）。archive-verify-delete の `CopyObject` による書き込みに、公開された先例はありません
3. 数値の多くはベンダーのページの記述で、条件が書かれていません。順序（アーカイブが先、階層化が後）だけを引く方針は、[アーカイブと階層化の順序のノート](../../cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)と同じです

---

### FSx for ONTAP の新規の利用者と既存の利用者の用途

「新規」はこれから入れる利用者で、コールドデータの行き先を選ぶ段階です。「既存」はすでにボリュームを運用していて、容量の逼迫、費用、保持のどれかに向き合う段階です。サーバー側コピーそのものの用途（バケットとボリュームの間の移動、5 GiB 超のコピーなど）は、[新規の利用者と既存の利用者の用途](s3-access-points-server-side-copy-use-cases.md#新規の利用者と既存の利用者の用途)の表にあるので、ここでは繰り返しません。

| 利用者 | 用途 | 公開されている根拠 | 出典 |
|---|---|---|---|
| 新規 | 移行の前に、コールドデータの比率を測り、SSD 層の大きさを決める | 測り方として、アクセスログ、最終アクセス時刻、アプリの担当者への聞き取り、パイロットを挙げる。ブログは 80 対 20 を例にする | A5 |
| 新規 | 移行中に Cloud Write で、容量プールへ直接書き込む | 匿名の製造業の事例で、300 TB を超える移行が約 2 週間から 2 日になったと書く | A6 |
| 新規 | 移行後に、最終アクセス日で最初のアーカイブを実行する | 匿名の製造業の事例。データ管理ソフトの動的リンクで、FSx for ONTAP と S3 の両方から開ける。取り出しの費用の前提は S3 Glacier Instant Retrieval に月 10 TB | A4、K1 |
| 既存 | 容量プールへの階層化。Auto の冷却期間は既定 31 日（2 から 183 日） | SSD の使用率が 50% 以下では All だけが階層化し、90% 以上で冷たいデータを SSD へ戻さなくなり、98% 以上で階層化が止まる。ファイルのメタデータは SSD に残る | A3 |
| 既存 | All の階層化ポリシー、または cloud retrieval policy の Never | 読まれても SSD へ戻さない。読み取りのたびに容量プールの遅延がかかる | A3 |
| 既存 | S3 Glacier 系への退避 | AWS の発表と対応表は、S3 Glacier 系への退避を用途として挙げていない。Access Points 側は Object Lock、ライフサイクル、バージョニング、`RestoreObject` に非対応と書く。整合性チェック、削除、復元の運用は利用者が組む | A1、A2 |

FSx for ONTAP で S3 Glacier 系を行き先に選んだ公開事例は、読んだ範囲では A4 の 1 件（匿名）だけでした。S3 Access Points のサーバー側コピーを移行の段階で使った事例は見つかっていません。

FSx for ONTAP ではない参考事例が 3 つあります。大学が研究室のサーバーのバックアップを S3 Glacier Deep Archive へ置いた事例（A10）、ゲノムのシーケンス出力を 90 日後に S3 Glacier Deep Archive へ移すホワイトペーパー（A8。ページ冒頭に歴史的参照のみと書かれている）、放送アーカイブを S3 Glacier Instant Retrieval と Intelligent-Tiering に置いた事例（A9）です。いずれも S3 を最初から正本にしていて、FSx for ONTAP のボリュームからファイルを取り除く流れの根拠にはなりません。

---

### 業界別の用途と、写して取り除く流れの適合

「適合」の列は、このノートの判断です。公開根拠があるのは、データの種類と取り出しの記述（出典の列）までで、適合の判定は、archive-verify-delete の性質（元のパスで開けない、戻しに復元が要る、Object Lock を使わない）に照らした推論です。

| 業界 | データ | 読まれにくい理由 | 戻しに待てる時間の目安 | 適合と、合わないときの代替 |
|---|---|---|---|---|
| メディア、映像制作 | 完了した制作物の原版、マスター、素材 | 再利用や再放送までアクセスされない。公共放送の事例は 100 年分の保存を目的にする（A9） | 公共放送は S3 Glacier Instant Retrieval で即時に近い取り出し（A9）。S3 Glacier Flexible Retrieval なら迅速（`Expedited`）1 から 5 分、標準（`Standard`）3 から 5 時間（A7） | 条件付きで合う。制作の再開に数時間待てる素材が対象。単一ファイルが 50 GiB を超えるマスターや非圧縮の素材は Access Points へ戻せないので、大きさの分布を `ListObjectsV2` の `Size` で先に数える（archive-verify-delete は 50 GiB 超を選択から外す）。素材管理システムがパスで素材を参照するなら、移動後の所在の更新が要る。フォルダーに小さなファイルが数千ある素材は、状態遷移の数が先に費用を決めうるので、まとめてからアーカイブにする設計も検討する（その場合、整合性チェックと戻しの粒度が変わる）。即時性が要るなら S3 Glacier Instant Retrieval か容量プール |
| 生命科学、ゲノム | 生のシーケンサー出力（BCL、FastQ） | 解析後はアクセスされない | 研究単位で復元を依頼する運用例がある（A8）。S3 Glacier Deep Archive は標準（`Standard`）12 時間以内、大容量（`Bulk`）48 時間以内（A7） | 合う。ただし BAM や生データが 50 GiB を超えると、Access Points へ戻せない（A2）。公式ページは、50 GiB の上限をアップロードに対するものとし、それを超えるオブジェクトのダウンロードはできると書く。戻し先が Access Points でなく研究者のホストなら、バケットから `aws s3 cp` で直接取り出せる可能性がある（この手順は通していない）。archive-verify-delete は、50 GiB 超を選択から外す |
| 医療 | 医用画像（DICOM） | 古い検査はまれにしか参照されない | 診療での再参照は待てない場合が多い（このノートの判断。公開根拠なし） | 合わないことが多い。再参照があるなら容量プールか S3 Glacier Instant Retrieval。画像の長期保管を医用画像の専用サービスに任せる選択肢もある（AWS HealthImaging は長期アーカイブを用途に挙げる。HI1） |
| 金融 | 口座の記録、通信、帳簿 | 規則上の保管のために置く | 規則は迅速に提出できることを前提にする（R6） | 単独では合わない。規則が書き換えと消去のできない形式、または監査証跡を求める（R6）ので、バケット側の Object Lock などが前提になる。archive-verify-delete は Object Lock を使わない |
| 研究機関、大学 | 研究データ全般 | 公刊後、再現性と監査のためだけに保持する | 要求時に提供できること | 合う。保持が 3 から 10 年以上（下の表）なので、S3 Glacier Deep Archive の最小保管期間 180 日は問題にならない。単一ファイルが 50 GiB を超える画像スタックなどは、上の生命科学の行と同じ扱い。バケット側の S3 Lifecycle で削除の時期を決められる（Access Points 側にライフサイクルはない）。ただし S3 Lifecycle による削除は archive-verify-delete の承認を通らないので、廃棄の承認は保持期限が来た時点で別に取る。論文やデータ管理計画に書いた保存場所は、移した後は無効になるので、archive-verify-delete が書く `manifests/<runId>.json` から所在の一覧を作り、計画の記録に添える |
| 航空機製造など | 品質記録（設計データの管理を含む体系） | 製造の適合の証明のために保持する | 記載なし | 条件付き。条文が求めるのは品質記録で、CAD ファイルそのものの保持期間ではない（R5）。小さなファイルが多いと、1 つにつき 40 KB のメタデータ課金が積み上がるので、先に見積もる |
| 法務 | 電子的に保存された情報（訴訟の保全の対象） | 訴訟の予期から保存義務が続く | 要求に応じて提出 | そのままでは合わない。保全の対象を移動と削除から外す仕組みが要る。archive-verify-delete は、保全の対象のプレフィックスと除外パターンを入力に持ち、一致したファイルを選択から外す。保全の対象の特定は利用者の法務の判断で、archive-verify-delete はその判断を代替しない。それでも承認の段で、対象が保全の対象でないことを人が確かめる運用は残る。保全中は戻しも止める |
| 公共 | 公文書（PDF、スキャン画像、メール） | 情報公開請求への対応と歴史資料 | 記載なし | 適合は未判断（判断の材料がない）。保存期間の一次資料（米国の記録スケジュール、日本の公文書管理）を読めていない。検索の索引が別に要る |
| 半導体、自動運転、石油ガス | 設計データ、走行ログ、地震探査の生データ | 完了後の再現、検証、再処理 | 記載なし | 適合は未判断（判断の材料がない）。保持期間の公開された一次資料を見つけていない。ファイルの大きさが 50 GiB を超えるもの（生映像、地震探査の生データなど）は Access Points へ戻せない。小さなファイルが多い設計データは課金の見積りを先に |
| 製造業（外観検査の画像、学習データ） | 検査の画像、検査結果、学習データの版 | 再学習で読み返すまでアクセスされない | 記載なし | 推測。再学習の頻度と、戻しの待ち（数分から 48 時間）に耐えられるかで決まる。公開根拠は読んでいない。学習データの版はデータ基盤側の版管理で残し、元の画像だけを移す設計もある |
| 移行後に残った旧環境の資産 | 旧環境のイメージのエクスポート、移行の証跡 | ロールバックの猶予が過ぎるとアクセスされない | 記載なし | 推測。ロールバックの猶予が過ぎた後なら合う。公開根拠は読んでいない。使用中の VM のディスクイメージやデータストアは対象にしない（[ファイル単位で移してはいけないデータ](#ファイル単位で移してはいけないデータ)） |

合わない場合の代替を、見え方の要件で並べ直します。

| 要件 | 選ぶもの | 引き受けること |
|---|---|---|
| 移した後も、元のパスでファイルを開く | 容量プール（Auto、All、cloud retrieval policy の Never） | 保管料金の下げ幅は、容量プールまで（東京リージョン、Single-AZ、2026-11-24 取得の単価では、S3 Standard の最初の 50 TB と同水準。次の「保管料金の損益分岐の考え方」の節に単価）。復元を待つ運用は要らない |
| 元のパスは保ち、ファイルを移す | データ管理ソフト（動的リンクやスタブ） | NFS か SMB でマウントする構成。製品のライセンスが要る |
| 即時に読め、バケット側のバックアップ製品で守る | S3 Glacier Instant Retrieval | 保管料金は復元が要る 2 クラスより高い |
| 書き換え不能な保存、または保全 | バケット側の Object Lock などと、保持期間を名指しした承認 | 不可逆。[不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)を先に読む |
| 戻しの待ち（数分から 48 時間）に耐えられ、元のパスで開く必要がない | 写して取り除く流れ | スタブも透過な呼び戻しもない。ファイルは利用者のフォルダーからなくなる |

---

### ファイル単位で移してはいけないデータ

archive-verify-delete の選択条件は、更新時刻か最終アクセス時刻、パス、大きさ、除外パターンです。ファイルが開かれているか、そのファイルを別のメタデータが指しているかは判定しません。次のデータは、ファイル単位で移すと、移した後の読み取りが失敗するか、動いているアプリケーションを壊します。

| データ | ファイル単位で移さない理由 | 代わりに | 区分 |
|---|---|---|---|
| Apache Iceberg、Delta、Hive 形式のパーティションで管理された表のデータファイル | 表のメタデータ（マニフェスト、スナップショット、パーティションの定義）が元のパスを指し続ける。ファイルだけを取り除くと、表を読むクエリが失敗する | 表の側の機能（スナップショットの期限切れ、パーティションの切り離し）で整理し、表から切り離した後のパスだけを対象にする | 推測。一般的な表形式の仕組みからの推論で、各形式の公式ドキュメントは読んでいない |
| データベースのデータファイル、バックアップ中のファイル | 更新時刻が古くても読まれ続けることがある。データベースやアプリケーションが、古いデータの退避や階層化を自分で持つことがある | アプリケーション自身の機能を先に検討する。`prefix` にデータディレクトリを含めない。archive-verify-delete の除外パターンの既定で外れる（既定には、VM のディスクイメージ、データベースのファイル、表形式のメタデータが入る） | 推測 |
| VM のディスクイメージ（VMDK、VHD、qcow2 など）とデータストアのファイル | 電源が切れていても、更新時刻が古いだけで使用中のことがある。戻したファイルは所有者 0:1 か root:bin、モード 644 になるので、起動側のユーザーが読めない可能性がある。VM のディスクイメージは、archive-verify-delete の除外パターンの既定にも入る | ボリューム全体の保護は AWS Backup（比較資料の経路 A）。旧環境のイメージは、ロールバックの猶予が過ぎてから別の手順で移す | 推測。戻した後の所有者とモードは実測（下の「[実機で確かめた挙動](#実機で確かめた挙動)」） |
| 小さなファイルが数百万ある領域 | 1 オブジェクトにつき 40 KB の追加メタデータと、ファイル数に比例する状態遷移の費用が、保管料金の差を打ち消しうる | 日付や装置の単位で tar や zip にまとめてから移す（archive-verify-delete にまとめる段階はない）。`prefix` を月ごとに分けて実行すると、承認の一覧も小さくなる（試していない運用例） | [保管料金の損益分岐の考え方](#保管料金の損益分岐の考え方)を参照 |

### 保持規則の例

保持の列は、条文や方針に書かれた数字の転記です。**記録の保持規則の例であって、法的な助言ではありません。** 適用される対象は条文の範囲で、データの種類と一致するとは限りません。

| 業界 | 規則 | 書かれていること | 注意 | 出典 |
|---|---|---|---|---|
| 医薬品の治験 | 21 CFR 312.57(c) | スポンサーは、販売承認の後 2 年間（承認されない場合は、治験薬の出荷が止まり FDA に通知した後 2 年間）、この部が求める記録と報告を保持する | 米国の規則 | R7 |
| 医療（米国の病院） | 42 CFR 482.24(b)(1) | メディケアの参加条件として、診療録を少なくとも 5 年保持する。(c)(4)(vi) は記録に含める事項に放射線と検査の報告を挙げる | 画像データそのものが診療録に含まれるかは、読んだ条文に書かれていない。州法の期間と日本の診療録の保存年限は読めていない | R4 |
| 金融（米国の証券会社） | 17 CFR 240.17a-4(c)、(f)(2) | 口座の開設と維持に関する記録は口座の閉鎖から 6 年以上。電子記録は、変更と削除の完全な監査証跡を保つか、書き換えと消去のできない形式で保存する | 読んだのは (c) から (f) の一部で、(a)(b) の期間は読んでいない | R6 |
| 航空機製造 | 14 CFR 21.137(k) | 品質記録を、製造した製品と部品について少なくとも 5 年、重要部品について少なくとも 10 年 | 対象は品質記録で、CAD ファイルではない | R5 |
| 研究費の助成（米国） | 2 CFR 200.334、45 CFR 75.361 | 最終の財務報告の提出から 3 年。訴訟、請求、監査が始まっていれば解決まで | 書面で延長を求められることがある | R2、R3 |
| 研究費の助成（英国の資金提供者） | 大学による要約 | プロジェクト終了後、AHRC は少なくとも 3 年、BBSRC は最低 10 年、CRUK は少なくとも 5 年、EPSRC は 10 年（最後の請求またはアクセスから）、MRC は基礎研究で 10 年以上、集団保健と縦断研究で 20 年。NIH と STFC は期間の指定なし | 二次資料。資金提供者の一次ページは読めていない | R9 |
| 訴訟 | FRCP 37(e) | 訴訟の予期または進行中に保存すべき電子情報が、合理的な措置を怠って失われ、復元も代替もできないとき、裁判所は措置を命じる | 固定の保持期間はなく、事案ごと | R8 |
| 医療情報の安全管理（米国） | 45 CFR 164.316(b)(2)(i) | 方針と手順などの文書を、作成日か有効だった最後の日の遅い方から 6 年保持する | 患者の記録ではなく、文書化の保持。台帳がこの文書に当たるかは判断していない | R1 |

---

### 実機で確かめた挙動

archive-verify-delete を、FSx for ONTAP の 1 つのファイルシステムで、冒頭の表の 4 回の確認として実行しました（2026-11-26 に 3 回、2026-11-28 に 1 回、ap-northeast-1、第 1 世代 `SINGLE_AZ_1`、ONTAP 9.19.1P4D1、UNIX スタイルのボリューム、S3 Glacier Flexible Retrieval、各手順 1 回）。用途の判断に使う事実を、どの確認の値かを付けて挙げます。環境と手順ごとの結果は、[比較資料の節](../../../reference/comparison/archive-tiering-library-options.md#実機での確認の結果)に、デプロイと運用の前提条件は[同じ資料の節](../../../reference/comparison/archive-tiering-library-options.md#デプロイと運用の前提条件)にあります。記録の原本は、archive-verify-delete の `solutions/data-lifecycle/archive-verify-delete/README.md` にあります。

| 用途の判断に使う事実 | 結果 |
|---|---|
| 戻しの時間（確認 1） | 取り出しの種類を Expedited にして、写した 7 ファイルのうち 5.5 GiB を含む 6 ファイルを 287 秒で戻し、SHA-256 は全件、事前に NFS で記録した値と一致した。Standard と Bulk の復元の完了待ちは、この流れでは測っていません。1 オブジェクトずつの測定は、[サーバー側コピーのノート](s3-access-points-server-side-copy-use-cases.md#実機で確かめた範囲)にあります（条件はそちら） |
| 戻しと戻した後の整合性チェック（確認 2） | 小さい 3 ファイルを Expedited で 192 秒で戻し（ポーリング間隔は 1 分に設定）、戻した後の再ハッシュで 3 件が `RESTORE_VERIFIED` になった。NFS の SHA-256 も、手順の前の値と一致した。5 GiB を超えるファイルの戻した後の整合性チェック（Fargate の経路）は、この確認では通っていない |
| 5 GiB 超のファイルの戻した後の整合性チェック（確認 4） | 5,905,580,032 B のファイルを `Expedited` で戻すと、Fargate のタスクがコピー（約 2 分 37 秒）と戻した後の整合性チェック（約 1 分 45 秒）を行い、`RESTORE_VERIFIED` になった。NFS で読んだ SHA-256 は事前の値と一致した |
| 戻した後の属性 | 所有者 0:1（確認 1）か root:bin（確認 2）、モード 644、更新時刻は戻した時刻。確認 1 は、生成された再付与スクリプトを root で実行すると、元の uid、gid、mode、mtime に戻った。確認 2 はスクリプトの生成までで、`RESTORE_VERIFIED` の 3 件分が出た |
| 承認の拒否（確認 1） | 拒否すると、どのファイルも取り除かれなかった |
| 起動者と同じ申告の承認、直接の削除（確認 2） | どちらも拒否され、ファイルは残った。承認者を別の ARN で申告すると受理された（申告値の比較）。承認専用の一時の IAM ロールで承認する場合は、確認 4 で通した（次の行） |
| 別の IAM 主体による承認（確認 4） | 承認専用の一時の IAM ロールで承認すると 3 ファイルが `DELETED` になった。起動者と同じ主体が自分を承認者と申告した承認は `APPROVAL_REFUSED` で、2 ファイルとも `VERIFIED` のまま。CloudTrail の `SendTaskSuccess` の `userIdentity` は、受理した 5 件が承認用ロール、拒否された自己承認 1 件が起動者の主体（SSO）で、主体を区別できた |
| 直接呼び出しと承認の結び付け（確認 3） | 別の実行の ARN、文字列 `manual`、削除済みの `approvedBy` を付けた入力のどれでも `NOT_APPROVED` で、止めた実行の `APPROVED` の項目のファイルは取り除かれなかった。止めた実行自身の ARN を `claim` にした呼び出しも、`claiming execution is not running` で拒否された。承認の期間（`ApprovalValidityHours`）の超過は、確認 4 で確かめた。`ApprovalValidityHours=1` で承認から約 61 分後に、実行中の実行の `claim` で delete 関数を呼ぶと `NOT_APPROVED`（`approval not current`）で取り除かれず、承認時刻を直前にした対照は `DELETED` になった |
| 承認を待つ間の書き換え（確認 1 と確認 2） | 同じ大きさのまま mtime が更新された書き換えは検出され、そのファイルは取り除かれず `CHANGED` で残った |
| 除外（確認 2） | `*.vmdk`、保全用のプレフィックス、最小サイズ未満（131,071 B）は選ばれず、131,073 B と 1 MiB は選ばれた。51 GiB の疎ファイルは `SKIPPED_TOO_LARGE` で外れ、写しも戻しもしていない |
| 同じ実行 ID の再利用（確認 2）、削除の再試行と再開（確認 4） | 再利用は `InvalidInput` で拒否された。削除の再試行は、`DELETING` にした項目への再試行で、元が既になければ `DELETED`（`already gone on retry`）、残っていれば取り除いて `DELETED` になった。再開は、`DELETING` を残した実行（`COMPLETED_WITH_ERRORS`）を同じ `runId` に `"resume": true` を付けて起動すると、`reconcile` が元がなくなっていた 1 件を `DELETED`、元が残っていた 1 件を `VERIFIED` にし、承認の後に `DELETED` になった |
| 通知とアラーム（確認 2） | 失敗の通知は、カスタマー管理キーで暗号化した SNS トピックから届いた。アラームは 6 個あり、手で ALARM にした 1 個は通知を発行できた。滞留のアラーム（`ApprovalPendingAlarm`）は、確認 4 で、`ApprovalAlarmHours=1` のとき承認待ちが約 69 分続いた時点で `ALARM` になり、通知が届いた |
| 最後のファイルを取り除いたとき（確認 1） | 空になった親ディレクトリもなくなった。戻しの `CopyObject` が親ディレクトリを作り直す |
| 最終アクセス日で選ぶとき（確認 1） | ハッシュ計算の読み取りがファイルの atime を実行時刻に更新する。dry run の直後に同じ入力で本番を回すと、0 件で終わった |

確認の規模は、確認 1 が 7 ファイル、確認 2 が選ばれた 4 ファイル、確認 3 が 8 ファイル、確認 4 が 3 ファイル（5.5 GiB が 1 つ、1 MiB が 2 つ）の削除と、戻しの数ファイルです。多数のファイルでの所要時間と費用は測っていません。

---

### 取り除いた結果が及ぶ範囲

Access Points 経由でファイルを取り除くと、ボリュームの外の仕組みにも影響が及びます。この節で測ったのは、ボリュームの使用量が中心です。スナップショットからの読み出しは、別のリポジトリ FSx-for-ONTAP-Cyber-Resilience-Patterns に記録があります。SnapMirror の宛先は確かめていません。スナップショットとボリュームのバックアップは、削除の権限を持つ主体が消せます。書き換え不能にするには、別の不可逆な設計が要ります（[SnapLock は有効化とロックが別](../../data-protection/notes/snaplock-and-layered-ransomware-readiness.md)）。

| 仕組み | 取り除いた後に起きること | 区分 |
|---|---|---|
| ボリュームのスナップショット | ファイルを取り除いても、使用量は約 800 MiB しか減らなかった。スナップショットの使用量が 224 MiB から 1,253 MiB に増え、そのスナップショットを消すと使用量は元の水準に戻った（ランダムデータの 1 GiB、ストレージ効率化ありのボリューム、階層化ポリシー `NONE`、1 回）。階層化ポリシーが `AUTO` か `SNAPSHOT_ONLY` なら、スナップショットのブロックは容量プールへ移るので、その場合の挙動は測っていません | 実測（[比較資料](../../../reference/comparison/archive-tiering-library-options.md#部品ごとに確かめたこと)） |
| スナップショットからの復元 | 取り除いたファイルは、スナップショットが保持している間、`.snapshot/<name>/<path>` を S3 Access Points で読める（FSx-for-ONTAP-Cyber-Resilience-Patterns の記録 E-061、実測。[削除の依頼と残るコピー](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/data-protection/deletion-requests-and-retained-copies.md)）。archive-verify-delete の削除のあとで確かめたのではない | 実測（別のリポジトリ。archive-verify-delete の経路では未実施） |
| SnapMirror の宛先 | 転送はスナップショットの単位なので、次の更新で削除が宛先に伝わると考えられる。宛先側の古いスナップショットには残る。測っていない | 推測 |
| AWS Backup（ボリューム） | ボリューム単位のバックアップが取り除く前の安全網になる。戻すのはボリューム単位で、戻し先は新しいボリューム。自動の日次バックアップの保持期間は、既定 30 日、最大 90 日で、保持が切れた後に取り除いたファイルを戻せるのは、アーカイブ用のバケットだけになる。取り除く前に `aws fsx describe-file-systems` で `OntapConfiguration.AutomaticBackupRetentionDays` を読み、組織の方針に合うかを確かめる | 文書（A2 と同じ FSx for ONTAP のユーザーガイドのバックアップの節。復元は [AWS Backup の復元のページ](https://docs.aws.amazon.com/aws-backup/latest/devguide/restoring-fsx.html)が、名前と接合パスと大きさを指定して作る形で記載） |
| アーカイブ用のバケット | 取り除いた後の唯一の写し（2 つ目の写しを設定したときは 2 つ）。archive-verify-delete は Object Lock などを設定しないので、権限があれば削除できる。バージョニングを有効にしても、版は権限があれば削除できる。戻すときは、NTFS の ACL と所有者は戻らず、戻しの待ちは数分から 48 時間（クラスと取り出し階層による） | 文書（archive-verify-delete の README の「バックアップとの役割分担」と「制約と未確認事項」。自動の日次バックアップの保持期間の既定と最大も同じ節で、確認日は 2026-12-08）。この経路での復旧の通しは、このノートでは確かめていない |

既存のスナップショットポリシーと SnapMirror 関係があるボリュームでは、archive-verify-delete を回す前に、検証用のボリュームで「取り除く、スナップショットから戻せるか、宛先に何が出るか」を 1 回ずつ確かめます。スナップショットの保持期間は、ボリュームの容量が戻る時期を決めます。

### 保管料金の損益分岐の考え方

S3 Glacier 系のクラスは、1 GB あたりの保管単価が容量プールより低くても、移した結果の月額が下がるとは限りません。次の要素が、移したファイルの数と大きさと戻す頻度で効きます。クラスごとの記載は [Comparing the Amazon S3 storage classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)（2026-11-26 閲覧）です。単価は [Amazon S3 の料金ページ](https://aws.amazon.com/s3/pricing/)か Pricing API で、取得日とリージョンを付けて取ります。このノートはアーカイブ用クラスの単価を載せません。

| 要素 | 記載 | 効く条件 |
|---|---|---|
| 1 オブジェクトの追加メタデータ | S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive は、1 オブジェクトにつき 40 KB（32 KB はそのクラスの単価、8 KB は S3 Standard の単価）。S3 Glacier Instant Retrieval は最小の課金対象サイズが 128 KB | 小さなファイルが多いほど、保管量に対する比率が上がる。1 MiB のファイルなら 40 KB は約 3.9%（40 ÷ 1,024 の計算） |
| 最小保管期間 | S3 Glacier Instant Retrieval と S3 Glacier Flexible Retrieval が 90 日、S3 Glacier Deep Archive が 180 日 | 最小保管期間より前に削除、上書き、別のクラスへの遷移をすると、残りの期間分が日割りで課金される（[S3 のライフサイクルの遷移の考慮事項](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)） |
| 取り出しの料金 | 3 クラスとも GB あたりの取り出し料金がかかる | 戻す頻度と量が増えるほど効く。取り出しの種類（迅速 `Expedited`、標準 `Standard`、大容量 `Bulk`）で単価が違う |
| リクエストの料金 | 書き込み（`CopyObject`）と復元のリクエストに、リクエスト数あたりの料金がかかる（単価は料金ページ） | ファイル数に比例する |
| 2 つ目の写し | 別のバケットの保管料金（比較資料の経路 C） | 復元が要る 2 クラスでバックアップ製品が使えないとき、常に加わる |
| ワークフローの状態遷移 | archive-verify-delete の README の使用量の表では、確認 1 が dry run 119 遷移、本番 127 遷移、6 ファイルの戻し 107 遷移で、1 ファイルあたり約 17 から 18。確認 2（選ばれた 4 ファイル、小さいファイルのみ）が dry run 72（18）、承認の拒否 73（18.25）、3 削除と 1 `CHANGED` の本番 78（19.5）、戻し 56（14）。ファイルの状態と経路で 1 ファイルあたり 14 から 19.5 遷移（親と子の実行の合計を割った値。1 回ずつの実測） | ファイル数に比例する。単価は確認していない |
| スナップショットが保持する、取り除いたファイルのブロック | 取り除いても、スナップショットを消すまで、ボリュームの使用量はファイルを作る前の水準に戻らない（1 回の実測。階層化ポリシー `NONE` のボリュームで、取り除いた 1 GiB に対して使用量の減りは約 800 MiB）。階層化ポリシーが `AUTO` か `SNAPSHOT_ONLY` なら、スナップショットのブロックは容量プールへ移るので、その場合の挙動は測っていません | 既存のスナップショットポリシーの保持期間 |

保管料金だけを見た 1 か月の差額は、次の式で見積もります。P は GB あたり月の単価で、KB は GB に直して計算します。

> 差額 ＝ 移した GB × （P容量プール − Pアーカイブ） − 移したファイル数 × （8 KB × PS3 Standard ＋ 32 KB × Pアーカイブ） − 2 つ目の写しの保管料金

ここから取り出し、リクエスト、状態遷移の料金を回数に応じて引きます。ファイルの平均の大きさ S（KB）で見ると、保管料金だけで差額が 0 になる大きさは次のとおりです。S がこれより小さいファイルを移すと、保管料金の差額が負になります。

> S ＝ （8 KB × PS3 Standard ＋ 32 KB × Pアーカイブ） ÷ （P容量プール − Pアーカイブ）

東京リージョンの容量プール（Single-AZ）は $0.0238 / GB-月、S3 Standard は最初の 50 TB が $0.025 / GB-月です（2026-11-24 取得）。S3 Standard は 50 TB を超えると $0.024、500 TB を超えると $0.023 に下がります（2026-12-10 の価格リスト）。第 2 世代と第 3 世代も同じ単価です。[請求と使用状況レポートのページ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/FSxONTAP-Billing.html)は、容量プールの使用タイプを世代に共通としています（2026-12-29 に確認）。式に入れるアーカイブ用クラスの単価は、料金ページから取得日を付けて代入してください。この式は保管料金だけを見ています。

SSD の料金が下がるのは、SSD の確保容量を縮めたときだけです。縮められるのは第 2 世代と第 3 世代で、第 1 世代は増やすことしかできません（[AWS: Updating file system SSD storage and IOPS](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/storage-capacity-and-IOPS.html)、2026-12-10 閲覧）。縮小の間は旧サイズと新サイズの両方が課金され、数時間から数週間かかります。第 1 世代のファイルシステムでは、ファイルを移しても取り除いても SSD の料金は下がりません。このノートの実機の確認は、第 1 世代 `SINGLE_AZ_1` です（[容量プールの比較](../../../reference/comparison/tiering-policies.md)）。

### コールドデータの比率に関する公開資料の数値と条件

次の 4 件は、コールドデータ（長いあいだアクセスされないデータ）の比率や保持の年数を述べる公開資料です。数値は資料の記述の転記で、この Hub で測ったものではありません。公開済みのブログ記事（アーカイブレスの記事、2026-12-13 公開）で、記事の字数の制限のために条件を省いて書いた分を、ここに記録します。2026-12-13 に、取得できた本文を全文読みました。CTERA の報告書は登録が必要なので、報告書ではなく、報じた記事を読んでいます。

| 資料 | 資料の性質 | 数値と条件 |
|---|---|---|
| CTERA 社（ファイルサービス製品の販売元）の調査「The Cold Data Storage Report」。独立の媒体の StorageReview が 2026-09-15 に報じた記事 | ベンダーの調査 | エンタープライズ NAS の共有フォルダ 856 件、約 16 PB（規制業種を含む）を走査した結果。容量の 4.4% が 90 日以内に更新され、9.9% が 90 日以内にアクセスされていた（更新とアクセスで数が違う）。1 年を超えて更新されていないのは、容量では 83.1%、ファイル数では 97.5%（容量とファイル数でも割合が違う）。856 件の内訳（ボリュームの種類など）は、読んだ記事に書かれていない |
| Microsoft Learn「Azure NetApp Files storage with cool access」（2026-11-02 更新） | ベンダーの文書 | 冷たいデータの例に、完了したプロジェクトと古いデータセットを挙げる。「多くの環境で全容量の 50% 超」は、母集団が書かれていない一般的な記述 |
| AWS Well-Architected Framework の Analytics Lens の項目 13.1（ベストプラクティス）「Remove unused data and infrastructure」 | ベンダーの指針 | 分析処理の多くの手順が中間データや一時データを作ると書き、業務で不要になった中間データを削除するよう求める。保持期間を過ぎたデータの削除も同じ指針にある。数値は書かれていない |
| Harvard FAS Research Computing「Research Data Retention and Deletion Policy」 | 大学の研究計算部門の運用規程（製品を売る側ではない） | scratch（一時領域）は通知なく 60 日で削除することがある。完了または休止したプロジェクトのデータは元のディレクトリに 2 年置き、その後に長期ストレージで 5 年保持する。離職した研究者のホームは最大 7 年保持する。同じ環境に、パージされる領域と、年単位で残る領域がある |

この一覧から読めるのは、コールドデータが残るかどうかを分ける単位が、ワークロードの名前ではなく、領域ごとの運用（数週間で整理するか、何年保持するか）だということです。データの大半が数週間で入れ替わるボリュームで写して取り除く流れの効果が小さいという判断は、AWS の指針（中間データの削除）と、Harvard FAS Research Computing の scratch のパージ運用（HPC などの計算環境の例）から導いたものです。ONTAP のボリュームでは測っていません（理由: 範囲外）。

### 「コールドデータ」の窓の違いと容量プールの Auto の判断

「コールドデータ」の定義は、資料ごとに違います。公開資料の窓は、CTERA が 90 日と 1 年、Harvard FAS Research Computing が 60 日です。公開済みのブログ記事には、窓の並びを「90 日、1 年、8 週、60 日」と書いた版がありましたが、このうちの 8 週は、列挙した 4 資料のどれにも書かれていません。出所は確認できていないので、このノートは 8 週を窓として載せません。窓が資料ごとに違うので、数字を並べて比べることはできません。

FSx for ONTAP の容量プールの階層化（`AUTO`）は、ファイルの最終アクセス時刻ではなく、ブロックごとの温度で判断します（AWS: [Volume storage capacity](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html)）。

- 既定では 31 日（2〜183 日）のあいだブロックを読み取らないと、容量プールへ移します
- ランダム読み取りで、ブロックは再び hot に戻ります。逐次読み取り（ウイルススキャンなど）では、cold のままです
- メタデータは常に SSD にあります

東京リージョンの保管の単価は、Deep Archive が $0.002 / GB-月、容量プール（Single-AZ）が $0.0238 / GB-月です（2026-11-24 に Price List API で取得）。0.0238 ÷ 0.002 で、容量プールは Deep Archive の約 12 倍です（単価の比で、請求額ではありません）。ただし、移したほうが安くなるとは限りません。1 オブジェクトにつき 40 KB のメタデータ、最小保管期間より前に取り除いたときの料金、取り出しとリクエストの料金が加わります（[保管料金の損益分岐の考え方](#保管料金の損益分岐の考え方)）。

### 256 KiB のファイルだけの 10 TiB の状態遷移の費用の計算

前の節の損益分岐は、保管料金だけの差額です。ワークフローの状態遷移の料金を足すと、小さいファイルでは移行の費用が先に大きくなります。計算値であり、実測ではありません。

- 状態遷移の料金は、256 KiB のファイル 1,000 個で約 $0.41 です。2026-11-30 UTC の Cost Explorer の合計を、その日に通した 2,000 ファイルで割った値です
- 256 KiB のファイルだけの 10 TiB は、10 TiB ÷ 256 KiB で約 4,200 万個です
- 同じ単価なら、約 4,200 万個で約 $17,000 になります。サーバー側コピーのノートの、10 TiB の保管料金の差（月 $223.23。[サーバー側コピーのノートの費用の例](s3-access-points-server-side-copy-use-cases.md)）を、1 回の移行で超えます
- archive-verify-delete は、既定で 128 KiB 未満のファイルを選択から外します。128 KiB という値の根拠は、測っていません

### DataSync の設定項目と、検証後の取り除きの組み方

AWS DataSync のタスクは、転送と、転送したデータの検証（SHA-256 の比較）までを行います。転送の後に転送元のファイルを取り除く設定は、タスクの設定項目（[ファイルとメタデータの扱いと Options の API リファレンス](https://docs.aws.amazon.com/datasync/latest/userguide/API_Options.html)、2026-12-13 確認）に見当たりませんでした。選べる削除は、転送元にない転送先のファイルを消す「Keep deleted files」（`PreserveDeletedFiles` を `REMOVE`）で、消えるのは転送先の側です。このノートの連携先の表の DataSync の行にある「元を取り除く機能は、読んだページに記載がない」は、この確認を指します。

同期ツールでアーカイブ（移して元を空ける）にするには、次の処理を自分で組む必要があります。

1. 検証に通ったファイルの一覧を、DataSync のタスクレポートか、Amazon CloudWatch Logs のファイル単位のログから取り出す
2. その一覧をもとに、転送元のファイルを消す処理を AWS Lambda などで作る。AWS Storage Blog のファイル単位のログを使った後処理の例は、検証済みのファイルのパスを Amazon SQS に入れて後続に渡す構成で、転送元に対する処理（アーカイブや削除）は利用者が書く部分です
3. 消す前に、人の承認と、転送の後に元のファイルが変わっていないかの確認を入れる

archive-verify-delete は、この 3 つを 1 つのワークフローに入れ、コピーには S3 Access Points のサーバー側コピーを使います。

### 連携先と流れの段階の対応

連携先を、流れのどの段階に置くかと、FSx for ONTAP の S3 Access Points まで届くのか、アーカイブ用のバケットにしか届かないのかで整理します。まず段階ごとの標準の構成を示し、その後に連携先を種類別に並べます。

#### 流れの段階と標準の連携先

| 段階 | archive-verify-delete が持つもの | 追加で組み合わせる連携先 |
|---|---|---|
| S1 選ぶ | `ListObjectsV2` の更新時刻、または ONTAP REST API の最終アクセス時刻 | Amazon EventBridge Scheduler（定期起動）、Amazon Macie か Amazon Comprehend などによる分類（移す前に限る） |
| S2 記録 | Amazon DynamoDB の台帳（大きさ、ETag、SHA-256、CRC64NVME、所有者、モード、時刻） | なし |
| S3 写す | AWS Step Functions の `copyObject`、5 GiB 超は AWS Fargate のマルチパートコピー | S3 Batch Operations（実装案として並ぶ） |
| S4 整合性チェック | バケットの `HeadObject` のチェックサムと台帳の比較 | なし |
| S5 承認 | `waitForTaskToken`、Amazon SNS の通知、AWS Systems Manager Parameter Store のトークン | Amazon Q Developer in chat applications、Slack、Microsoft Teams、チケットシステム |
| S6 取り除く | Access Points の `HeadObject` で ETag を確かめてから `DeleteObject` | AWS Organizations の SCP（バケット側の削除の拒否） |
| S7 戻す | `RestoreObject`、ポーリングで完了を待ち、`CopyObject` で戻す | EventBridge（Object Restore Completed）、S3 Batch Operations、ファイルポータル |
| S8 検索 | 台帳 | Amazon Athena、AWS Glue Data Catalog、S3 Inventory、Amazon OpenSearch Service |
| S9 保護 | 2 つ目の写し（任意、同一リージョンのバケット） | AWS Backup（ボリューム） |
| S10 監査 | 台帳の `deletedBy`、Step Functions の実行履歴 | AWS CloudTrail のデータイベント、S3 Metadata |
| S11 通知 | SNS | Amazon Q Developer in chat applications |
| S12 費用 | Amazon CloudWatch への件数とバイト数のメトリクス | Cost and Usage Report 2.0（Data Exports）、S3 Storage Lens |

#### AWS のサービスと S3 の機能

「Access Points」の列は FSx for ONTAP の S3 Access Points に対する区分、「バケット」の列は S3 の汎用バケットに対する区分です（区分の語は「用語と区分の語」の表）。

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| S3 Inventory | S8 S9 S10 | バケットの全オブジェクトの一覧（クラス、チェックサムのアルゴリズム、暗号化の状態）を日次か週次で作る | 記載なし | 文書 | リアルタイムではない。元のボリュームの一覧は `ListObjectsV2` か ONTAP REST API で取る |
| S3 Batch Operations | S3 S7 | 大量のコピー、タグ付け、`RestoreObject` をジョブにする | 記載なし | 文書 | 復元ジョブでは、Flexible Retrieval と Deep Archive、Intelligent-Tiering のアーカイブ層を同じジョブに混ぜられない。ジョブの作成に課金される |
| S3 Storage Lens | S12 | バケットとプレフィックスごとの保管量とクラスの内訳 | 記載なし | 文書 | プレフィックスの集計と CloudWatch への出力は上位の層。ボリューム側の容量は FSx for ONTAP の CloudWatch メトリクス |
| S3 Metadata | S8 S10 | バケットの作成、更新、削除をジャーナル表に記録する | 記載なし | 文書 | 設定した後の変更だけが記録される。復元の要求が追えるかは、概要ページに記載がない |
| S3 のイベント通知と EventBridge | S7 S11 | 復元の完了（Object Restore Completed）で戻す処理を起動する | 非対応（文書） | 文書 | archive-verify-delete の現行の実装はポーリングで、EventBridge を使っていない。バケットの EventBridge 通知は有効にしてあるので、後から切り替えられる |
| `RestoreObject` | S7 | 復元を要求する | 非対応（文書） | 文書 | 復元はバケット側で行い、Access Points へは `CopyObject` で戻す |
| ストレージクラスの課金 | S1 S12 | 移す価値の判断 | 該当なし | 文書 | 復元が要る 2 クラスは、1 オブジェクトにつき 40 KB の追加メタデータが課金される。最小保管期間は Instant Retrieval と Flexible Retrieval が 90 日、Deep Archive が 180 日。取り出しは GB ごとに課金される（出典: [Comparing the Amazon S3 storage classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)、2026-11-26 閲覧。内訳は[損益分岐](#保管料金の損益分岐の考え方)） |
| コスト配分タグ | S12 | 保管料金を部門や案件に割り当てる | 記載なし | 文書 | タグを付けられるのはバケットだけで、オブジェクトやプレフィックスには付けられない。案件ごとの請求はバケットを分けるか、台帳で集計する |
| AWS KMS | S3 S7 | アーカイブ用のバケットの暗号化と、鍵の権限による隔離 | SSE-FSX のみ（文書） | SSE-KMS を使える（文書） | 戻すときは SSE-FSX になる。`CopyObject` を呼ぶロールに鍵の権限が要る |
| CloudTrail のデータイベント | S10 | 操作の記録。要求元の IAM の主体を残せるのは CloudTrail だけ | 文書（`AWS::S3::AccessPoint` のリソース種別） | 文書 | 既定では記録されない。確認 4 では、`resources.type` に `AWS::S3::AccessPoint` を選んだデータイベントのトレイルに、`DeleteObject` が 11 件記録され、11 件とも delete 関数のロールだった。`resources` には `AWS::FSx::Volume`、`AWS::S3::AccessPoint`、`AWS::S3::Object` が入った（FSx for ONTAP のボリュームに付けた Access Point では `AWS::FSx::Volume` が入る。[S3 Access Points のログと監視](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-monitoring-logging.html)） |
| ONTAP の FPolicy と監査ログ | S10 | 変更検知と監査 | 実測（[別のリポジトリの記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/s3ap-monitoring-coverage-implications.md)。ONTAP 9.18.1P3D1） | 該当なし | Access Points 経由の操作は FPolicy の通知が発火せず、ONTAP の監査ログには記録されるが要求者は記録されない。FPolicy を前提に削除を見る設計は、Access Points 経由の削除を見落とす |

#### 分析、カタログ、検索、分類

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| Amazon Athena | S8 S10 | 台帳のエクスポート、Inventory、CloudTrail のログを SQL で引く | 文書、実測（[別のリポジトリの互換性表](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/main/docs/en/compatibility-matrix.md)は読み取りのみ） | 文書 | Access Points は Internet origin が必要。復元が要る 2 クラスのオブジェクトの中身は、復元するまで読めない |
| AWS Glue Data Catalog | S8 | 台帳やログの表の定義。クローラを Access Points のエイリアスに向けられる | 文書、実測（同上） | 文書 | 表の場所にあるファイルを移すと、その表を読むクエリが失敗する。移すのは、表から切り離した後のパスだけにする（[ファイル単位で移してはいけないデータ](#ファイル単位で移してはいけないデータ)） |
| Amazon Macie | S1 S2 | 移す前の機密データの検出 | 記載なし（[FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/comparison-security-layers.md) は、`FSX_ONTAP` クラスのオブジェクトを対象外と整理している。この Spoke は S3 Glacier 系のバケットへ写した後の Macie の動作を扱っていない） | S3 Glacier Instant Retrieval までは対象。S3 Glacier Deep Archive は対象外と明記（文書）。Flexible Retrieval は対象クラスの一覧にない | 復元が要る 2 クラスへ直接写すと、写した後は Macie で見られない。分類が要るなら、移す前にファイルを読んで判定するか、Standard のバケットへいったん写してから移す（後者は試していない）<!-- spoke-checked: macie --> |
| Amazon Comprehend | S1 S2 | 移す前の文書の分類 | 記載なし。FSx-for-ONTAP-Agentic-Access-Aware-RAG の手順に、Comprehend で個人情報を検出する例がある。ファイルを読んで API へ渡す構成か、非同期ジョブの入力に Access Points を直接指せるかは、本調査では確かめていない<!-- spoke-checked: comprehend --> | 記載なし | 分類が要るなら、移す前に読む |
| Amazon Bedrock Knowledge Bases | S1 S2 S8 | 移す前の内容の要約やタグ付け、検索 | 文書、実測（読み取り、Internet origin が必要） | 未確認。S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive のオブジェクトは、復元するまで読めないので、取り込みが失敗すると考えている | 1 文書の大きさの上限は、Bedrock のクォータで決まる（このノートの 50 MB は、クォータのページで再確認していない値。使う前に確かめる）。ファイルの権限は索引に引き継がれない。同期したデータは、`bedrock:Retrieve` の権限を持つ主体の全員が取り出せる（[Connect to Amazon S3 for your knowledge base](https://docs.aws.amazon.com/bedrock/latest/userguide/s3-data-source-connector.html)、2026-12-10 確認）。権限で絞るなら、SID などを `.metadata.json`（10 KB 以下）に書き、検索時にメタデータフィルタを付ける設計になる。フィルタを付けるのは呼び出し側のアプリケーションで、権限の強制ではない |
| Amazon OpenSearch Service | S8 | 台帳の全文検索 | 記載なし | 記載なし | 台帳の副索引として使う構成は実装案で、読んだ文書に記載はない |
| Amazon Kendra | S8 | 検索サービス | 記載なし | 該当なし | ページ冒頭に、新規の利用者に開放されていないと書かれている。新しい構成の前提にしない |

#### 起動、承認、通知

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| Step Functions（SDK 統合、Distributed Map） | S3 S4 S6 S7 | コピー、整合性チェック、削除、復元をファイルごとに並列で実行する | 実測（[比較資料の部品確認](../../../reference/comparison/archive-tiering-library-options.md#部品ごとに確かめたこと)で `copyObject` から `deleteObject` までを 1 回、25 秒。archive-verify-delete の確認 1 で 7 ファイル） | 実測（同上） | 並列の子実行は 1 つの Map Run で 10,000 まで。1 実行の履歴は 25,000 イベントまで。子実行の起動は Standard で毎秒 100 まで。復元の完了待ちは、ファイルごとの子実行の中で `RestorePollMinutes`（既定 30 分）ごとに繰り返され、1 回の繰り返しは 14 イベントと数えている（archive-verify-delete の README による。イベントの種類から数えた値で、実行の履歴では測っていない）。既定の 30 分間隔で `RestoreMaxWaitHours`（既定 72）まで待つと、72 ÷ 0.5 = 144 回、144 × 14 = 2,016 イベントで、上限に収まる。間隔を短くして上限に収まらない組み合わせは、テンプレートの `Rules` で拒否すると README が書く（CloudFormation 本体での評価は未確認と、README も書く） |
| `waitForTaskToken` | S5 | 人の承認が返るまで待つ | 該当なし | 該当なし | 実測（SNS の通知と Parameter Store のトークンで、承認と拒否を 1 回ずつ）。待てるのは最長 1 年。トークンは同じアカウントのプリンシパルから送る |
| Amazon SNS、Amazon SQS | S5 S11 | 承認依頼と失敗の通知 | 該当なし | 該当なし | SNS は archive-verify-delete で実測。SQS は試していない。承認の返答は別の入口から `SendTaskSuccess` を呼ぶ構成が要る |
| Amazon Q Developer in chat applications | S5 S11 | SNS のトピックを Slack、Teams、Amazon Chime のチャンネルへ送る。通知にカスタムアクションを付けられる | 該当なし | 該当なし | 文書。承認のボタンから `SendTaskSuccess` を呼ぶ構成は、ページが示すカスタムアクションから組める実装案で、その構成の記載は読んでいない |
| EventBridge Scheduler | S1 | 定期の起動 | 文書（Access Points はイベント通知が使えないので、定期の起動で代える） | 文書 | archive-verify-delete は手動で実行を開始する。定期の起動は利用者が足す |

#### 保護、ガバナンス、費用

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| AWS Backup（FSx for ONTAP のボリューム） | S9 | 取り除く前の安全網。取り除いたファイルをボリュームのバックアップから戻す | Access Points は通らない（ボリューム本体が対象） | 該当なし | ボリューム単位で戻し、戻し先は新しいボリューム。個別のファイルは戻せない。SSD の使用率が 98% を超えるとバックアップは失敗する |
| AWS Backup（S3 バケット） | S9 | アーカイブ用のバケットの保護 | 記載なし | S3 Glacier Instant Retrieval は対象。復元が要る 2 クラスは対象外（文書） | S3 バケットのバージョニングを有効にする必要がある（[Amazon S3 backups](https://docs.aws.amazon.com/aws-backup/latest/devguide/s3-backups.html)、2026-12-10 確認）。復元が要る 2 クラスでは、archive-verify-delete の 2 つ目の写しで代える。その写しは同じリージョンのバケットだけで、アカウントやリージョンの障害には効かない。AWS Backup の S3 バックアップは、別アカウントや別リージョンへのコピーができると記載がある（同じページ。対象クラスの制約は同じ） |
| AWS Config | S10 | バケットの設定（暗号化、公開設定）の変更の記録 | 記載なし | 文書 | 設定の記録で、オブジェクトの操作の記録ではない |
| AWS Organizations の SCP | S6 S9 | アーカイブ用のバケットでの削除や暗号化の変更を、組織の境界で拒否する | 文書（リクエストの評価に SCP を含む） | 文書 | SCP は許可を与えない。管理アカウントには効かない |
| Amazon CloudWatch | S10 S11 S12 | ファイルシステムとボリュームの容量、Step Functions のメトリクス、archive-verify-delete の件数のメトリクス | 該当なし（Access Points 経由のリクエスト専用のメトリクスは記載なし） | 該当なし | スナップショットがある間は、取り除いてもボリュームの使用量は作成前の水準に戻らない（比較資料の実測、1 回） |
| Cost and Usage Report 2.0（Data Exports） | S12 | 保管料金、リクエスト、取り出しの料金を日次で取り出し、台帳と突き合わせる | 該当なし | 文書 | FSx for ONTAP のコスト配分は、読んだ文書にない |

#### データ移動と利用者側

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| AWS DataSync | S3 の別経路、S9 の 2 つ目の写し | NFS v3 か SMB でボリュームを読み、バケットへ写す | 記載なし | 文書 | 元を取り除く機能は、読んだページに記載がない。ボリュームをマウントするホストが要る |
| AWS Transfer Family | S7 の後 | 戻したファイルを、外部の相手へ SFTP などで渡す | 文書（エイリアスのみ。ARN は不可。Internet origin） | 該当なし | リネームと追記は不可 |
| AWS Storage Gateway | S7 の利用者側 | バケットを NFS か SMB の共有として見せる | 記載なし | 記載なし | 復元が要る 2 クラスのオブジェクトを共有から読んだときの動作は読んでいない |
| Amazon S3 Files | S7 の利用者側 | バケットを共有ファイルシステムとしてマウントする | 記載なし | 文書 | 復元が要る 2 クラスのオブジェクトは、ファイルシステムから読めず、先に S3 API で復元する。FSx for ONTAP のボリュームの代わりにはならない |
| AWS HealthOmics、AWS Deadline Cloud、AWS Elemental MediaConvert、AWS HealthImaging | 戻した後の利用 | ゲノムの解析、レンダリング、映像の変換、医用画像の保管 | 記載なし | 記載なし | 復元が要る 2 クラスのオブジェクトを入力にしたときの動作は読んでいない。HealthImaging は、ファイルとして移す代わりに医用画像の専用サービスへ取り込む選択肢 |
| Amazon WorkSpaces | S7 S11 | 利用者の画面 | 該当なし | 該当なし | 移したファイルは利用者のフォルダーからなくなるので、案内と戻しの申請の入口が要る |

#### アプリケーション（種類としての推測）

アプリケーションの製品ページは読んでいません。ファイルの参照の一般的な形からの推測と、[FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) に実装がある分だけを書きます。

| 種類 | 段階 | 役割 | 区分 | 注意 |
|---|---|---|---|---|
| ファイルポータル（[Amplify Gen2 版](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/amplify-portal)） | S5 S7 S8 S10 S11 | ファイルの閲覧、処理の起動、承認つきの操作の利用者側の入口 | 実測（Access Points 経由の閲覧と処理） | アーカイブした分の一覧、戻しの申請、復元の待ち時間の表示は未実装 |
| 文書管理、記録管理システム | S1 S8 S10 | 保持期間、廃棄の判断、文書の台帳 | 推測 | ファイルへのリンクがボリュームのパスなら、移して取り除くとリンク切れになる。保持の判断を持つなら、archive-verify-delete の承認の前に置く |
| メディア資産管理 | S1 S7 S8 | 素材のメタデータと所在 | 推測 | パスで素材を参照するなら、移動後の所在の更新が要る。復元を待つ間、制作を止めない運用が要る |
| 医用画像の保管・配信システム | S1 S7 S8 | DICOM の保管と配信 | 推測 | パスで DICOM を参照している場合の扱いは、読んだ範囲に記載がない |
| 研究室の情報管理、設計データの版管理 | S1 S8 | 測定データ、設計データの所在 | 推測 | 元のパスを持つ記録は、移した後にリンク切れになる |

#### 外部の製品とサービス

| 連携先 | 段階 | 役割 | Access Points | バケット | 注意 |
|---|---|---|---|---|---|
| Clumio | S9 | アーカイブ用のバケットの保護 | 記載なし | S3 Glacier Instant Retrieval は対象。復元が要る 2 クラスは対象外。公式サイトの FAQ とドキュメントの記載が食い違う | 使う前に製品側へ確認が要る |
| Komprise、Starfish、Datadobi | S1 S8 S10 | ポリシーによる選別、カタログ、移動 | 記載なし | 該当なし | 選別だけを任せ、整合性チェックと削除を archive-verify-delete が担う組み合わせがありうる（比較資料の経路 D）。台帳が 2 つになる |
| Slack、Microsoft Teams | S5 S11 | 承認のボタンと通知 | 該当なし | 該当なし | 承認の操作を受ける入口（AWS Lambda など）が要る。Slack はペイロードを受けて 3 秒以内に HTTP 200 を返す必要がある。Teams のページは旧版の扱いで、最新の仕様は読んでいない |
| ServiceNow、Splunk、Datadog | S5 S10 | チケットの承認、ログの集約 | 記載なし | 記載なし | 製品のページを読めなかった（本文が取れないか、HTTP 403）。接続の記述は書かない |

---

### 用途と流れの段階の対応表

標準の連携先（上の「流れの段階と標準の連携先」）に、用途ごとに何を足すかです。**各セルは組み合わせの整理で、実機で通したものではありません。** アプリケーションの列は、推測に基づきます。

| 用途 | S1 選ぶ | S5 承認 | S7 戻す | S8 検索 | S9 S10 保護と監査 |
|---|---|---|---|---|---|
| メディアの素材 | 素材管理システムの所在情報と突き合わせる | ファイルポータル | 映像の変換やレンダリングの入力にする前に復元。復元を待つ間の制作の運用を決める | 素材管理システム、Athena | 共通。プロジェクトごとにバケットを分ける |
| ゲノム、研究データ | 研究室の情報管理の所在情報。大きなファイルは CRC64NVME | ファイルポータル、Slack、Teams | S3 Batch Operations で一括の復元。50 GiB 超は戻せない | Athena、OpenSearch Service | 共通。案件ごとにバケットを分け、コスト配分タグを付ける |
| 医用画像 | 医用画像の保管・配信システムの所在情報 | 個人情報の保護のガードレールを前提に承認 | 診療での再参照には復元の待ちが合わない場合が多い | Athena | CloudTrail と ONTAP の監査ログ（要求者なし） |
| 金融などの記録 | 記録管理システムの保持の判断を先に | 保持の判断者の承認を先に置く | 規則が提出の迅速さを前提にするなら、復元の時間を確認 | Athena、OpenSearch Service | バケット側の Object Lock は不可逆。保持期間を名指しした承認を先に取る |
| 製造の品質記録、設計データ | 小さなファイルの多さを見積もる。まとめてからアーカイブにする設計も検討 | ファイルポータル | 戻した後の所有者とモードは、再付与スクリプトを実行するまで元と違う。再付与の対象は整合性チェックが一致したファイル（`RESTORE_VERIFIED`）だけで、`RESTORE_MISMATCH` のファイルは所有者とモードが戻らないまま残る。取り込みの処理がそれらに依存するなら、戻しの手順に再付与を含める | Athena、OpenSearch Service | 共通 |
| 自動運転のログ | 適合は未判断（業界別の表を参照）。共通の連携に加え、Distributed Map の並列の上限を見積もる | Slack、Teams | S3 Batch Operations で一括の復元 | Athena | 共通 |
| 法務の保全 | 保全の対象は除外プレフィックスで外せる（業界別の表の法務の行）。特定は利用者の法務の判断で、外す運用を先に決める | 法務の承認 | 保全中は戻しも止める運用 | 文書管理システム、OpenSearch Service | AWS Organizations の SCP でバケットの削除を拒否。バケット側の Object Lock は使わない前提なので別設計 |
| 公文書 | 記録管理システムの保存期間の設定と突き合わせる | ファイルポータル | ファイルポータル | Athena、OpenSearch Service | CloudTrail、S3 Metadata、AWS Config |

---

### 自環境での始め方

検討、検証、構築、運用の順に、何を決めるかです。検討と検証は、処理で内容が違うので、「（アーカイブ処理）」「（取り込み処理）」を付けました。処理が付いていない行は、文中に処理を書いたか、両方の処理に共通です。

| 段階 | 決めること | 判断の材料 |
|---|---|---|
| 検討（アーカイブ処理） | コールドデータの比率と読まれ方を測る | アクセスログ、最終アクセス時刻、アプリの担当者への聞き取り、パイロット（A5）。最終アクセス時刻で選ぶ場合は、archive-verify-delete 自身の読み取りで atime が更新されるので、dry run の直後に本番を回さない |
| 検討（アーカイブ処理） | 移した後も元のパスで開く必要があるか | ある: 容量プール（Auto、All）かデータ管理ソフト。ない: 次へ。[比較資料の選び方](../../../reference/comparison/archive-tiering-library-options.md#選び方)の 1 番 |
| 検討（アーカイブ処理） | 戻しに何時間待てるか | S3 Glacier Instant Retrieval は復元不要。Flexible Retrieval は迅速（`Expedited`）1 から 5 分、標準（`Standard`）3 から 5 時間、大容量（`Bulk`）5 から 12 時間。Deep Archive は標準 12 時間以内、大容量 48 時間以内（A7）。いずれも AWS が書く通常の所要で、上限の保証ではありません。AWS の日本語ドキュメントは、2 つ目と 3 つ目を「標準」「大容量」と書きます。API の `Tier` の値は `Expedited`、`Standard`、`Bulk` です |
| 検討（アーカイブ処理） | 保持、不変性、保全の要件を聞き取る | 要件が書き換え不能な保存や保全の対象を含むなら、archive-verify-delete だけでは足りない。バケット側の Object Lock は不可逆で、保持期間を名指しした承認が要る |
| 検討（アーカイブ処理） | ファイルの大きさと数を確認する | 5 GiB 超は Fargate、50 GiB 超は Access Points へ戻せない（A2。archive-verify-delete は選択から外す）。小さなファイルが多いと、1 つにつき 40 KB のメタデータ課金と最小保管期間が効く（[損益分岐](#保管料金の損益分岐の考え方)）。パスが「装置 / 年 / 月 / 日」なら、`prefix` を月ごとに分けて実行すると承認の一覧が小さくなる（試していない運用例） |
| 検討（アーカイブ処理） | 本番に進める条件を決める | 技術の条件（全件の整合性チェック、拒否でどのファイルも取り除かれない、戻して一致）に加えて、移した後の月額の見込みが運用の工数を上回るか、戻しの申請の入口と応答の目標時間が決まっているか、利用者への案内が済んでいるか。判断する役割（データの持ち主、承認する人、運用の持ち主）を先に決める |
| 検討（アーカイブ処理） | 既存のスナップショットと SnapMirror を確認する | 取り除いた結果が及ぶ範囲を、検証用のボリュームで 1 回確かめる（[取り除いた結果が及ぶ範囲](#取り除いた結果が及ぶ範囲)） |
| 検討（取り込み処理） | 取り込んだファイルに、誰がどの権限で入るか | 置き先のボリュームのセキュリティスタイル（NTFS か UNIX）、Access Point のファイルシステムユーザー、置き先の親ディレクトリの ACL を決める。取り込んだファイルの所有者は Access Point のユーザーで、ACL は置き先の親からの継承になる。[取り込んだファイルの所有者・ACL・監査](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) |
| 検討（取り込み処理） | 取り込み元のオブジェクトの種類と、復元の待ち | S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive のオブジェクトは、復元の待ちが承認の有効期間（既定 24 時間）を超えると、そのファイルはコピーされない（`APPROVAL_EXPIRED`）。[復元待ちの取り込みと承認の有効期間](../../security-governance/notes/access-point-authorization-layers.md#復元待ちの取り込みと承認の有効期間) |
| 検証（アーカイブ処理） | 部品が自環境で動くか | `CopyObject` のチェックサム、ETag の挙動、`DeleteObject` の `NotImplemented`、スナップショットがある間の容量の挙動を、[比較資料の部品の確認](../../../reference/comparison/archive-tiering-library-options.md#部品ごとに確かめたこと)と同じ手順で 1 回ずつ確かめる |
| 検証（アーカイブ処理） | 最終アクセス時刻で選ぶなら、ONTAP REST API に届くか確かめる | 選ぶ段階は VPC 内の Lambda から ONTAP REST API を呼ぶ（ONTAP の認証情報と管理エンドポイントへの到達性が要る）。NFS のマウントは選ぶ段階では使わない。戻した後の属性の付け直しだけが NFS のホストを要する |
| 検証（アーカイブ処理） | dry run を、小さな `maxFiles` で回す | dry run でもコピーは行われ、アーカイブ用のクラスの保管料金がかかる。削除は行われない |
| 検証（アーカイブ処理） | 承認の拒否、承認待ちの間の書き換え、1 ファイルの戻しを 1 回ずつ通す | 拒否するとどのファイルも取り除かれないこと、書き換えたファイルが取り除かれないこと、戻したファイルの SHA-256 が一致することを確かめる |
| 検証（取り込み処理） | 数件を承認つきで取り込み、権限と監査の記録を確かめる | 承認の前に何もコピーされないこと、`INGEST_VERIFIED` になること、取り込んだファイルの ACL と ONTAP の監査ログに期待どおりの記録があること。[取り込んだファイルの所有者・ACL・監査](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) |
| 構築 | アーカイブ処理を、元のファイルを取り除かない dry run で試す | archive-verify-delete の README の[最初の dry run](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete#最初の-dry-run)。ファイルは 5 つ以下から始める |
| 構築 | 取り込み処理を、数件で試す | archive-verify-delete の README の[取り込みの最初の実行](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete#取り込みの最初の実行)。承認の前には何もコピーしない。取り込んだファイルの権限と監査は[この節](../../security-governance/notes/access-point-authorization-layers.md#取り込みcopyobjectで作ったファイルの所有者acl監査) |
| 構築 | 本番の前に確認する | archive-verify-delete の README の[本番投入前の確認項目](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete#本番投入前の確認項目) |
| 構築 | アーカイブ用のバケットを設計する | 暗号化、アクセス制御、Block Public Access、S3 Lifecycle による削除の時期、同一リージョンの 2 つ目の写し、CloudTrail のデータイベント、SCP。台帳とマニフェストにはファイルのパスが入る。パスに個人や案件を識別できる名前が含まれる場合は、元のデータと同じ分類で扱う |
| 構築 | 承認できる主体を決める | 開始入力の `requestedBy` と承認の `approver` は呼び出し側が書く申告値で、archive-verify-delete の分離の検査は、この 2 つの文字列の比較です。主体の証明ではなく、別の ARN を申告すれば受理されます（確認 2 で確かめた）。archive-verify-delete の検査は申告値の比較のままで、主体の区別は IAM のロールと CloudTrail が担います。実際に承認した主体は、CloudTrail の `SendTaskSuccess` のイベントの `userIdentity` で後から確かめます。承認は台帳に記録されます。archive-verify-delete は、承認ごとに AWS KMS の非対称キーで署名し、削除の前に検証します（`ApprovalSigning`、既定は有効）。この署名が検出するのは、署名の権限を持たない主体による台帳とマニフェストの書き換えです。承認した人の正しさは証明せず、`approver` と `requestedBy` は呼び出す側の申告値のままです。署名できるロールで動ける主体のなりすましと、そのロールの乗っ取りは検出できません。検出されるのは、そのファイルの次の削除の前か、次の監査のときで、書き換えられた時点ではありません。署名の範囲と検出できないことは、[README の「承認の記録の改ざん検知」](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/data-lifecycle/archive-verify-delete/README.md#承認の記録の改ざん検知)で確かめます。削除は、同じ実行で承認された項目だけを、承認から `ApprovalValidityHours`（既定 24 時間）以内に取り除きます（別の実行の ARN と、止めた実行自身の ARN での直接呼び出しの拒否、期間の超過での拒否は実機で確認）。起動者と承認者を主体の単位で分けるには、起動と承認の IAM ロールを分ける設計を、利用者が行います。承認専用の一時の IAM ロールでの承認は実機で通し、CloudTrail の `userIdentity` で承認用ロールと起動者の主体を区別できました |
| 構築 | 取り除く前に、AWS Backup でボリュームをバックアップする | 戻すのはボリューム単位で、戻し先は新しいボリューム |
| 運用 | 台帳を守る | 台帳が戻しの索引になる。archive-verify-delete の DynamoDB には point-in-time recovery を設定している。archive-verify-delete は失敗と滞留のアラームを持つ。通知の購読は、メールの確認を済ませるまで有効にならない |
| 運用 | 長い復元待ちを見張る | 復元は 12 時間（S3 Glacier Deep Archive の `Standard`）から 48 時間（同 `Bulk`）かかることがあり、その間、実行は開いたままです。取り込みの経路での測定では、Deep Archive の `Bulk` が 36 時間台（5 件並列、承認の有効期間 72 時間）で、既定の `ApprovalValidityHours`（24 時間）には収まりません（算術。24 時間では実行していません）。見る信号は 3 つです。承認待ちの滞留（`ApprovalPendingAlarm`）、取り込みでコピーされずに残った項目（`IngestNotCopiedAlarm`。復元の間に承認が期限切れになった項目を含む）、失敗の項目（`IngestFailedAlarm`）。期限切れの項目は、結果の JSON の `approvalExpired` と台帳の `notCopiedReason` に残るので、`ApprovalValidityHours` を延ばして取り込みをやり直します。確認コマンドの表は、[archive-verify-delete の README の「運用と本番投入」](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/solutions/data-lifecycle/archive-verify-delete/README.md#運用と本番投入)にあります。復元の待ちの上限は `RestoreMaxWaitHours`（既定 72 時間）で、超えた項目は `RESTORE_TIMEOUT` と報告されます。Step Functions の実行履歴は、終了後 90 日で取得できなくなります（同じ README） |
| 運用 | 戻しの訓練をする | 戻した後は、所有者 0:1、モード 644、更新時刻は戻した時刻になる。再付与スクリプトを root で実行する手順を訓練する |
| 運用 | 費用を突き合わせる | Cost and Usage Report 2.0 と台帳、archive-verify-delete のメトリクスを突き合わせる |
| 運用 | 利用者に案内する | 移したファイルは利用者のフォルダーからなくなる。戻しの申請の入口（ファイルポータルなど）を用意する。ファイルポータルのアーカイブの一覧と戻しの申請は未実装 |

#### PoC の計画の雛形

上の表の「検証」を、判断に使える計画にするための雛形です。**雛形であって、数値はこのノートでは決めません。** 空欄と「（決める）」は、利用者が自分のデータと体制で埋めます。成功の基準に書いた条件は、archive-verify-delete の動作から導いたもので、目標値は利用者が置きます。archive-verify-delete の README は、この計画の置き場としてこの表へリンクします。

| 確かめる問い | 成功の基準 | 使うデータ | 期間の目安 | Go/No-Go の判断 |
|---|---|---|---|---|
| 選ぶ条件と除外は意図どおりか | dry run で、保全の対象、データベースのファイル、VM のディスクイメージ、表形式のデータが選ばれない。除外の件数が想定と合う | 代表的なフォルダー 1 つ分（`maxFiles` を小さく）。除外すべきものを意図的に混ぜる | （決める） | 除外すべきファイルが選ばれたら No-Go。除外の設定を直して、やり直す |
| 整合性チェックは全件で一致するか | 選ばれた全件が `VERIFIED` になる。`MISMATCH` が出たら原因を説明できる | 小さいファイルと、扱うなら 5 GiB を超えるファイル | （決める） | 原因を説明できない不一致があれば No-Go |
| 1 ファイルあたりの遷移数と所要は安定するか | `maxFiles` を段階的に増やしても、1 ファイルあたりの状態遷移数と Fargate の秒数が安定する（このノートの値は、確認 1 が 17 から 18、確認 2 が 14 から 19.5） | 大きさの分布が本番に近い抜き取り | （決める） | 損益分岐の式が、移す価値を示さなければ No-Go |
| 承認の検査は意図どおりに働くか | 起動者と同じ申告の承認が拒否される。承認を経ない削除が拒否される。承認待ちの間に書き換えたファイルが `CHANGED` で残る | 検証用のファイル | （決める） | 拒否されるべき操作が通れば No-Go |
| 実際に承認した主体を、後から確かめられるか | CloudTrail で `SendTaskSuccess`（管理イベント）と削除の `DeleteObject`（データイベント）を引ける。データイベントは既定で記録されないので、トレイルに `AWS::S3::AccessPoint` を選んで有効にしておく。記録そのものの書き換えを検出するには、トレイルのログファイルの整合性検証を有効にして、`aws cloudtrail validate-logs` を定期的に実行する（有効にするだけでは検証は行われず、ダイジェストファイルが配信される。[CloudTrail log file integrity validation](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html)）。この検証が対象にするのは、トレイルが配信したログファイルです。イベント履歴（`lookup-events`）の結果が対象かどうかは確認していません。archive-verify-delete の README の「CloudTrail との突き合わせ」も、手順 1 にこの検証の有効化が要ると書いています | 検証用の実行 | （決める） | 追えなければ、承認の体制の見直しが先 |
| 戻しは待てる時間に収まり、戻したファイルは使えるか | 戻した後の再ハッシュが `RESTORE_VERIFIED` になる。再付与した後に、取り込みの処理が動く | 実際に戻す用途のファイル。使う予定の取り出しの種類 | 待てる時間の上限は利用者が決める | 待てる時間に収まらなければ、クラスを見直す |
| 運用の体制は決まっているか | 承認する人、戻しの申請の入口と応答の目標時間、利用者への案内、保全の対象を特定する役割が決まっている | （データは不要） | （決める） | 未決なら No-Go |

---

### 確認項目 1、2、5 の確かめ方

archive-verify-delete を始める前に、テスト用のファイルだけで 7 つの確認項目を順に確かめます。7 つのうち、3（dry run）、4（承認の拒否）、6（戻し）、7（取り込み）は、archive-verify-delete の README に手順の節があります。1、2、5 は、README に手順の節がありません。公開済みのブログ記事（アーカイブレスの記事、2026-12-13 公開）が、記事の測定の記述から導いた方法は、次のとおりです。

| 項目 | 確かめ方 | 期待する結果 |
|---|---|---|
| 1 チェックサム | テスト用ファイルの `sha256sum` を NFS で読み、コピーに対する `HeadObject` が返す `ChecksumSHA256` と比べる | バケットの `ChecksumSHA256` が、NFS で読んだ `sha256sum` と一致する（5 GiB 超は CRC64NVME が一致する） |
| 2 ETag の変化 | テスト用ファイルを上書き、追記、`touch`、`chmod`、`chown` した後に、ETag を読み直して前の値と比べる | 中身の上書き、追記、`touch` の後に ETag が変わり、`chmod` と `chown` では変わらない |
| 5 承認待ちの間の書き換え（`CHANGED`） | 取り除きを行う実行（`dryRun=false`）が承認を待つ間に、NFS でテスト用の 1 ファイルを、同じ大きさのまま 4 KiB 上書きしてから承認する（[7 ファイルの通し](#実機で確かめた挙動)と同じ方法） | 書き換えたファイルが `CHANGED` になり、取り除かれない |

結果の記述は、[実機で確かめた挙動](#実機で確かめた挙動)と、比較資料の[部品ごとに確かめたこと](../../../reference/comparison/archive-tiering-library-options.md#部品ごとに確かめたこと)にあります。dry run でもコピーするので保管料金が発生し、`storageClass` を省くと Deep Archive（最小保管期間 180 日）に入ります。

### 運用環境のボリュームで取り除きを許す条件と、先に検討すること

運用環境のボリュームで取り除きを許す条件は、データの持ち主、承認する人、運用の持ち主を先に決めたうえで、次の 4 点です。上の PoC の計画の雛形の「Go/No-Go の判断」と対応します。

1. 全件で整合性チェックが一致する
2. 承認を拒否すると、何も取り除かれない
3. 削減見込みが、承認と戻しの工数を上回る
4. 復元を要求する入口を、利用者に伝えてある

データを使うアプリケーションが、古いデータの退避を自分で持つなら、その機能を先に検討します。取り除いたファイルの代わりに、元のパスで開ける目印（スタブ）を残したいなら、データ管理ソフト（階層型ストレージ管理の製品）が合います。archive-verify-delete はコピー元のファイルを取り除くので、その用途には向きません。

### 復元待ちの取り込みでの承認の有効期間の計算例

取り込みで S3 Glacier のオブジェクトを復元するときは、運用者が `ApprovalValidityHours`（既定 24 時間）を、次の式の値より長くします。`RestorePollMinutes` は分なので、60 で割って時間にそろえます。

> (ファイル数 ÷ `MapConcurrency`、切り上げ) × (復元の所要時間 + `RestorePollMinutes` ÷ 60) 時間

- 例: Deep Archive の `Standard`（12 時間以内）で、`MapConcurrency` が 1 の 5 ファイルなら、5 × (12 + 0.5) = 62.5 時間です。0.5 は、既定の確認の間隔 30 分を時間にした値です
- AWS の記載は通常（typically）の時間なので、これより長くかかる復元もありえます。計算値に余裕を足して決めます
- 承認の有効期間は、復元が終わった時刻ではなく、実行が完了を確認した時刻で判定するので、完了から最大 `RestorePollMinutes` 遅れます
- 既定の組（`tier` が `Bulk`、`ApprovalValidityHours` が 24、`MapConcurrency` が 1）では、Deep Archive の `Bulk`（AWS の記載は 48 時間以内）の復元は、24 時間に収まらない計算です。24 時間の設定での実行は測っていません（理由: 時間）
- 同じ式で、`MapConcurrency` が 1 の 5 ファイルを、AWS の記載の長い側で見積もった計算値は、次のとおりです。Flexible Retrieval の `Standard`（3〜5 時間）は 5 × (5 + 0.5) = 27.5 時間で、既定の 24 時間を超えうる計算です。Deep Archive の `Bulk`（48 時間以内）は 5 × (48 + 0.5) = 242.5 時間で、1 件目で 24 時間を超えます。Flexible Retrieval の `Standard` の実測は 17 時間 31 分（5 件、1 件あたり約 3 時間 30 分）で、27.5 時間より短い値でした（測定は[復元待ちの取り込みと承認の有効期間](../../security-governance/notes/access-point-authorization-layers.md#復元待ちの取り込みと承認の有効期間)）
- `MapConcurrency` をファイル数の 5 まで上げて、復元の待ちを 1 回にすると、同じ見積りは Deep Archive の `Standard` で 12 + 0.5 = 12.5 時間、`Bulk` で 48 + 0.5 = 48.5 時間です（計算値）。`ApprovalValidityHours`（上限 720）は、この値に余裕を足した長さにするか、`MapConcurrency` を上げて待ちを 1 回にします

### 並列度の測定の CloudWatch の値の単位と、同じ尺度で比べられない理由

公開済みのブログ記事（archive-verify-delete の測定の記事、2026-12-13 公開）は、字数の制限のために、並列度の測定の CloudWatch の値の読み方を短くして書きました。記事の記述を、ここに記録します。この Hub での再測定ではありません。

測定は、2026-12-06、スループットキャパシティ 128 MB/s（第 1 世代）で、2 GiB のランダムなファイル 4 つの dry run の間に行いました。同じボリュームへ 4 KiB の読み書きを 0.5 秒ごとに送って、レイテンシも測っています。各 1 回です。

| `MapConcurrency` | 承認の依頼まで | `DataReadBytes` の最も忙しい 1 分 | `NetworkThroughputUtilization` の最大 |
|---|---|---|---|
| 4 | 1 分 19 秒 | 約 286 MB/s | 113% |
| 1 | 4 分 30 秒 | 約 72 MB/s | 58% |

- **`DataReadBytes` の単位と集計**: クライアントからの読み取りのネットワーク I/O で、ディスクの I/O ではありません。AWS のドキュメントは、単位をバイト、`Sum` を期間の秒数で割ると平均のスループットになると書いています（[File system metrics](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/file-system-metrics.html)、2026-12-21 に読み直し）。表の MB/s は、60 秒の期間の `Sum` を 60 で割り、1 MB = 10^6 バイトで換算した値です。約 286 MB/s は、実行の開始の 1 分前から終了の 1 分後までの窓で最大だった 1 分の値です
- **`NetworkThroughputUtilization` の定義と集計**: 同じページは、この指標を、ファイルシステムのネットワークスループットの使用率で、受信と送信のうち、流量が多い方向を反映するものと書いています（単位はパーセント）。表の値は、同じ窓の 60 秒ごとの `Maximum` のうち最大の値です。このページに、使用率の分母の値の記述はありません。第 2 世代のファイルシステムのメトリクスの定義は、[別のノート](../../performance/notes/what-you-cannot-read-from-cloudwatch.md)にあります。この測定は第 1 世代です
- **`DataWriteBytes`**: 上の窓の 2 分で、59 MB/s と 84 MB/s、合計は約 8.6 GB でした。テスト用ファイル 4 つ（計 8 GiB）の大きさに近いので、ファイルを書いた時間帯と考えています。未確認です
- **同じ尺度で比べられないこと**: 113% がどの 1 分の値かと、分母の値は、記録していません。72 MB/s が 58% だったので、同じ分母なら 286 MB/s は約 230% になる計算です（計算値）。これは 113% と合いません。このため、113% と約 286 MB/s は、同じ尺度として比べられません（理由: 技術的に難しい。第 1 世代のメトリクスのページに分母の定義がなく、記録した値だけでは求まらない）

### 写して取り除く流れの補足の確認と、記録の範囲

公開済みのブログ記事（archive-verify-delete の測定の記事、2026-12-13 公開）は、字数の制限のために、次の確認と注記を省きました。記事の記述の転記で、この Hub での再測定ではありません。復元の待ち中の同名のファイルと、マニフェストの書き換えは、使い捨ての環境（`RequireSeparateApprover=true`、`ApprovalSigning=true`）で各 1 回です。

| 項目 | 記事の記述 | 補足 |
|---|---|---|
| 復元の待ち中の同名のファイル | `RestorePollMinutes=1`、`RestoreMaxWaitHours=6`、取り出しの種類 `Expedited` で、復元中に別の内容（17 B）を同じキーへ書くと、復元は約 2 分後に終わりました。項目は `EXISTS` で、ボリュームのファイルは書いた内容のままでした | 1 回。台帳に理由は残りません。実行の出力の `reapply` で確かめます |
| マニフェストの書き換え | `prepare` の段階（マニフェストを記録する段階）の後に、`selectionRule.olderThanDays` を 0 から 999 に書き換えて承認すると、`MANIFEST_CHANGED` で `APPROVAL_REFUSED` になり、ファイルは残りました | 1 回 |
| `ATIME` で選ぶときの 0 件 | atime を戻した直後の選択 6 回のうち 2 回が 0 件で、同じファイルは 8 秒後と 80 秒後には選ばれました。ONTAP の応答を取りながら回した 4 回の実行では、8 回の選択がすべて 3 件でした | 0 件の原因は特定していません（理由: 技術的に難しい。ONTAP の応答を取っていない）。8 回の選択が、atime を戻してから何秒後だったかは、記録から特定できていません |
| SnapMirror の宛先（2026-12-06） | 同じ SVM の中の DP ボリューム（20 GiB、ポリシー `MirrorAllSnapshots`）に、1 MiB のファイル 3 つを通しました。次の更新までは、宛先に 3 ファイルが残りました。更新を 1 回行うと、アクティブなファイルシステムから取り除かれ、1 つ前のスナップショットには残りました | 更新を 2 回以上行った後は測っていません（理由: 範囲外） |
| 承認の記録の連鎖の先頭 | 承認の記録は、KMS の非対称キーで署名し、直前の署名につなげます（`ApprovalSigning=true`、既定）。連鎖の先頭の項目（`#CHAIN`/`head`）を取り除くと、次の承認は、前の署名とのつながりを確かめずに受理されます。`BREAK` を報告するのは監査ツールだけで、`delete` 関数は報告しません | 1 回確認 |
| 「最初の取り除き」の手順 | 記事が案内する、テスト用の 1〜3 ファイルで取り除きと戻しを通す手順のうち、「最初の取り除き」の手順は、README の入力の表とコードから導いたものです | この入力では実行していません |

- **SnapMirror の仕様の記述**: NetApp のドキュメントは、更新の節で、宛先の保持がソースのスナップショットポリシーに従うと書いています。英語の原文は「Retention mirrors the snapshot policy on the source」です（[SnapMirror asynchronous disaster recovery](https://docs.netapp.com/us-en/ontap/data-protection/snapmirror-disaster-recovery-concept.html)、2026-12-10 に確認、2026-12-21 に読み直し）。上の「取り除いた結果が及ぶ範囲」の表で、SnapMirror の宛先を「測っていない」としているのは、この Hub の確認で測っていないという意味です。表の 2026-12-06 の測定は、公開記事の記述です
- **`ATIME` の補足**: この Hub の「実機で確かめた挙動」の表にある、dry run の読み取りが atime を実行時刻に更新するという記述の続きです。dry run の後に取り除きを行う実行を回すなら、`MTIME` で選びます。テストで `touch -a` で atime を戻すときは、戻してから選択までを 60 秒以上空けます

### よくある誤解

| 誤解 | 実際 |
|---|---|
| アクセス頻度の低いファイルは、S3 Glacier 系へ移さないと安くならない | 容量プールへの階層化で、東京リージョンの Single-AZ では S3 Standard の最初の 50 TB と同水準の単価になる（2026-11-24 取得。50 TB 超の単価は「保管料金の損益分岐の考え方」の節）。S3 Glacier 系は、それより下げたい場合や、バケット側の機能が要る場合に選ぶ |
| 連携したい AWS サービスは、Access Points にもバケットにも同じようにつながる | 読んだページに Access Points の記載がないものが多い。バケット側にだけ届く連携は、移した後のファイルが対象になる |
| Amazon Macie で、アーカイブ用のバケットの機密データを後から検出できる | S3 Glacier Deep Archive は対象外と明記されている。移す前に分類するか、Standard のバケットを経由する（後者は試していない） |
| 保持期間が条文にあるので、そのファイルを S3 Glacier 系へ移せば足りる | 条文の期間は記録に付くもので、ファイルの種類には付かない。書き換え不能な保存を求める条文には、移すだけでは足りない |
| アーカイブ用のバケットは AWS Backup で守れる | 復元が要る 2 クラスのオブジェクトは対象外と書かれている。2 つ目の写しを自分で作る |
| 承認があれば、承認者が誰かも台帳で確かめられる | 台帳の `deletedBy` は申告値で、起動者と承認者を分ける検査も、2 つの申告値の比較。承認の記録の署名（`ApprovalSigning`）が検出するのは台帳とマニフェストの書き換えで、人の正しさは証明しない。実際に承認した主体は CloudTrail の `SendTaskSuccess` のイベントで確かめる |
| 承認があれば、動いているデータベースや表形式のデータも移してよい | 承認の一覧を人が見て、データベースのファイルや表のデータファイルだと気づける保証はない。ファイル単位で移さない理由は[ファイル単位で移してはいけないデータ](#ファイル単位で移してはいけないデータ)にある |
| 取り除いたファイルはスナップショットから戻せるので、容量もすぐ戻る | 取り除いたファイルはスナップショットに残るので、1 回の実測では、使用量はスナップショットを消すまで作成前の水準に戻らなかった。SnapMirror の宛先への伝わり方は確かめていない。スナップショットが保持している間は、取り除いたファイルを `.snapshot/<name>/<path>` で読める（FSx-for-ONTAP-Cyber-Resilience-Patterns の実測。archive-verify-delete の削除のあとで確かめたのではない） |
| 公開事例があるので、同じ用途で動く | ONTAP の公開事例の多くは、元のパスで開ける階層化で、この流れとは別の層。S3 Glacier Flexible Retrieval と S3 Glacier Deep Archive へ写して取り除く ONTAP の事例は、読んだ範囲に見つからなかった |

---

### 確認できていないこと

- ONTAP の公開事例で、復元が要る 2 クラスへファイルを写して取り除く事例の有無。見つからなかったことは、存在しないことの証明ではない
- 多数のファイルでの所要時間と費用、archive-verify-delete の戻しの流れでの Standard と Bulk の復元の完了待ち（この Hub の 4 回の確認では未測定。取り込み処理の復元待ちは、2026-12-09〜11 に Deep Archive の `Standard` と `Bulk`、Flexible Retrieval の `Standard` の直列を測った（冒頭近くの取り込みの説明）。戻す流れでは、Standard と Bulk は[サーバー側コピーのノート](s3-access-points-server-side-copy-use-cases.md#実機で確かめた範囲)で 1 オブジェクトずつ測った。archive-verify-delete の README には、戻しの流れでの 1 回ずつの測定があり、条件は README 側）、Multi-AZ での動作。NTFS ボリュームへの S3 Access Points の取り付けと第 2 世代での利用は [S3-Burst-on-ONTAP-Files の相互運用の記録](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/limits/s3ap-interoperability.md)で実測済みで、archive-verify-delete の経路では未実施
- 50 GiB を超えるファイルの写しと、バケットからの直接のダウンロード（実測は 5.5 GiB まで。51 GiB の疎ファイルが選択から外れることだけを確認 2 で確認）
- 承認の待ちが `ApprovalTimeoutHours` を過ぎて実行が終わること、ウォッチドッグが残ったタスクトークンを消すこと（どちらも単体テストのみ）
- archive-verify-delete の削除のあとにスナップショットから戻すこと（スナップショットからの読み出しは FSx-for-ONTAP-Cyber-Resilience-Patterns の実測）と、SnapMirror の宛先の状態
- 日本の診療録の保存年限、日本の公文書の保存期間、米国の一般記録スケジュール。条文のページは取得できたが、該当の記述を抽出できなかった
- 半導体の設計データ、自動運転のログ、地震探査の生データの保持期間。公開された一次資料を見つけていない
- 金融の規則の (a)(b) の期間、研究資金提供者の一次ページ。大学の要約（二次）に頼っている
- ServiceNow、Splunk、Datadog のページ。本文が取れないか、HTTP 403 だった
- アプリケーションの製品（文書管理、素材管理、医用画像の保管、研究室の情報管理、設計データの版管理）。種類としての推測で、製品ページは読んでいない
- Amazon Comprehend と Amazon Bedrock の非同期ジョブが、FSx for ONTAP の Access Points のエイリアスを入力に指せるか
- S3 Metadata のジャーナル表が、復元の要求と完了を記録するか
- CloudTrail のデータイベントで、FSx for ONTAP の Access Points の削除がどういうイベントで出るか
- AWS Elemental MediaConvert、AWS Deadline Cloud、AWS Storage Gateway、AWS HealthOmics が、復元が要る 2 クラスのオブジェクトを入力にしたときの動作
- NetApp のページのうち、HTTP 403 で取得できなかったもの（導入事例の一部とブログ）。PDF の事例資料は題名と URL だけを確認し、内容を引いていない

---

### 参照した一次情報

すべて 2026-11-26 に閲覧しました。

#### AWS

| 記号 | 出典 |
|---|---|
| A1 | [What's New: Amazon S3 Access Points for Amazon FSx now support server-side copy](https://aws.amazon.com/about-aws/whats-new/2026/11/s3-access-points-server-side-copy-fsx/) |
| A2 | [Access point compatibility（FSx for ONTAP ユーザーガイド）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html) |
| A3 | [Volume storage capacity（同ユーザーガイド）](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/volume-storage-capacity.html) |
| A4 | [Cost-optimized file storage with FSx for ONTAP and Komprise（AWS Storage Blog）](https://aws.amazon.com/blogs/storage/cost-optimized-file-storage-with-amazon-fsx-for-netapp-ontap-and-komprise/) |
| A5 | [How to size an FSx for ONTAP file system（AWS Storage Blog）](https://aws.amazon.com/blogs/storage/how-to-size-an-amazon-fsx-for-netapp-ontap-file-system/) |
| A6 | [Cloud Write mode（AWS Storage Blog）](https://aws.amazon.com/blogs/storage/streamline-petabyte-scale-data-migrations-with-cloud-write-mode-on-amazon-fsx-for-netapp-ontap/) |
| A7 | [Understanding archive retrieval options（Amazon S3 ユーザーガイド）](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html) |
| A8 | [Genomics Data Transfer, Analytics, and Machine Learning, Appendix F](https://docs.aws.amazon.com/whitepapers/latest/genomics-data-transfer-analytics-and-machine-learning/appendix-f-optimizing-storage-cost-and-data-lifecycle-management.html) |
| A9 | [BBC Case Study（Amazon S3）](https://aws.amazon.com/solutions/case-studies/bbc-s3-case-study/) |
| A10 | [University of California Irvine backs up petabytes of research data（AWS Storage Blog）](https://aws.amazon.com/blogs/storage/university-of-california-irvine-backs-up-petabytes-of-research-data-to-aws) |
| HI1 | [What is AWS HealthImaging](https://docs.aws.amazon.com/healthimaging/latest/devguide/what-is.html) |

#### NetApp の文書と導入事例

| 記号 | 出典 |
|---|---|
| N1 | [Requirements for using ONTAP FabricPool](https://docs.netapp.com/us-en/ontap/fabricpool/requirements-concept.html) |
| N2 | [Learn about ONTAP FabricPool](https://docs.netapp.com/us-en/ontap/concepts/fabricpool-concept.html) |
| N3 | [Hybrid clouds with StorageGRID](https://docs.netapp.com/us-en/storagegrid/primer/hybrid-clouds-with-storagegrid.html) |
| N4 | [ONTAP SnapMirror Cloud backups to object storage](https://docs.netapp.com/us-en/ontap/concepts/snapmirror-cloud-backups-object-store-concept.html) |
| N6 | [Supported S3 storage classes and regions for Cloud Tiering](https://docs.netapp.com/us-en/data-services-cloud-tiering/reference-aws-support.html) |
| N9 | [導入事例: 医療・生命科学の財団](https://www.netapp.com/customers/swiss-epi/) |
| N10 | [導入事例: 大学の宇宙物理の研究所](https://www.netapp.com/customers/cu-boulder-lasp-storagegrid-case-study) |
| N11 | [導入事例: 欧州のメディア事業者](https://www.netapp.com/customers/media-company-in-europe/) |

#### 外部の製品とベンダーの事例

| 記号 | 出典 |
|---|---|
| K1 | [Komprise: Manufacturing Case Study（FSx for ONTAP）](https://www.komprise.com/blog/manufacturing-case-study-komprise-amazon-fsx-for-ontap/) |
| K2 | [Komprise: How Pacific Biosciences Manages Data at Scale](https://www.komprise.com/blog/how-pacific-biosciences-manages-data-at-scale-with-komprise-netapp/) |
| K3 | [Komprise: Pharmaceutical Manufacturer Reclaims 2PB+](https://www.komprise.com/resource/pharma-komprise-intelligent-tiering-customer/) |
| SF1 | [Starfish Storage Resource Hub](https://starfishstorage.com/resources/) |
| SP1 | [Spectra Logic: ITV の事例](https://spectralogic.com/case-studies/itv-case-study/) |
| Q1 | [Quantum: Ivy League University](https://cdn.quantum.com/customerstories/ivyleague/index.aspx) |

#### 規則の条文と方針

| 記号 | 出典 |
|---|---|
| R1 | [45 CFR 164.316](https://www.law.cornell.edu/cfr/text/45/164.316) |
| R2 | [2 CFR 200.334](https://www.law.cornell.edu/cfr/text/2/200.334) |
| R3 | [45 CFR 75.361](https://www.law.cornell.edu/cfr/text/45/75.361) |
| R4 | [42 CFR 482.24](https://www.law.cornell.edu/cfr/text/42/482.24) |
| R5 | [14 CFR 21.137](https://www.law.cornell.edu/cfr/text/14/21.137) |
| R6 | [17 CFR 240.17a-4](https://www.law.cornell.edu/cfr/text/17/240.17a-4) |
| R7 | [21 CFR 312.57](https://www.law.cornell.edu/cfr/text/21/312.57) |
| R8 | [FRCP Rule 37](https://www.law.cornell.edu/rules/frcp/rule_37) |
| R9 | [UCL: Data policies and expectations（資金提供者の方針の大学による要約。二次資料）](https://www.ucl.ac.uk/library/open-science-research-support/research-data-management/policies) |

#### 連携先の根拠にした AWS のドキュメント

| 連携先 | URL |
|---|---|
| S3 Inventory、Batch Operations、Storage Lens、Metadata | [Inventory](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-inventory.html)、[Batch Operations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/batch-ops.html)、[Storage Lens](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage_lens.html)、[Metadata](https://docs.aws.amazon.com/AmazonS3/latest/userguide/metadata-tables-overview.html) |
| S3 の復元、イベント、クラス、タグ、KMS、CloudTrail | [復元](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects.html)、[EventBridge](https://docs.aws.amazon.com/AmazonS3/latest/userguide/EventBridge.html)、[クラス](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)、[コスト配分タグ](https://docs.aws.amazon.com/AmazonS3/latest/userguide/CostAllocTagging.html)、[KMS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html)、[CloudTrail](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)、[S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files.html) |
| 分析、分類、検索 | [Athena のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-query-data-with-athena.html)、[Bedrock のチュートリアル](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/tutorial-build-rag-with-bedrock.html)、[Macie の対応クラス](https://docs.aws.amazon.com/macie/latest/user/discovery-supported-storage.html)、[Kendra](https://docs.aws.amazon.com/kendra/latest/dg/what-is-kendra.html) |
| オーケストレーションと通知 | [Distributed Map](https://docs.aws.amazon.com/step-functions/latest/dg/state-map-distributed.html)、[クォータ](https://docs.aws.amazon.com/step-functions/latest/dg/service-quotas.html)、[コールバック](https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html)、[Amazon Q Developer in chat applications](https://docs.aws.amazon.com/chatbot/latest/adminguide/what-is.html)、[EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/what-is-scheduler.html) |
| 保護、ガバナンス、費用 | [FSx for ONTAP のバックアップ](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-backups.html)、[AWS Backup の S3 バックアップ](https://docs.aws.amazon.com/aws-backup/latest/devguide/s3-backups.html)、[SCP](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html)、[Data Exports](https://docs.aws.amazon.com/cur/latest/userguide/what-is-data-exports.html) |
| データ移動と利用者側 | [DataSync](https://docs.aws.amazon.com/datasync/latest/userguide/create-ontap-location.html)、[Transfer Family](https://docs.aws.amazon.com/transfer/latest/userguide/fsx-s3-access-points.html)、[Storage Gateway](https://docs.aws.amazon.com/filegateway/latest/files3/what-is-file-s3.html) |

### 関連ドキュメント

- [アーカイブレス：FSx for ONTAP と S3 の間で、アーカイブと取り込みを確認と承認つきで自動にする、再利用できるサーバーレスのコード](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-archive-verify-delete)（全体像。英語版: [dev.to](https://dev.to/aws-builders/archiveless-archive-and-ingest-between-fsx-for-ontap-and-s3-with-checks-and-approval-as-reusable-3n2i)）
- [FSx for ONTAP のボリュームの容量を、アーカイブ先を追わずに空ける：整合性チェックと承認つきで S3 Glacier へコピーして元を取り除く、再利用できるコード](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-archive-verify-delete-measured)（アーカイブの実測。英語版: [dev.to](https://dev.to/aws-builders/free-up-fsx-for-ontap-capacity-without-tracking-archived-files-reusable-code-to-archive-to-s3-3j2m)）
- [S3 のデータを FSx for ONTAP のファイルとして取り込み、アクセス権限と監査ログの下で使う：再利用できるサーバーレスのコード](https://hakobiya.hatenablog.com/entry/fsxn-s3ap-ingest-file-governance)（取り込みの実測。英語版: [dev.to](https://dev.to/aws-builders/use-s3-data-as-files-under-access-permissions-and-audit-logs-on-fsx-for-ontap-reusable-serverless-5aoo)）
- [S3 Access Points のサーバー側コピーは、どの用途で使い、どの用途で使わないか](s3-access-points-server-side-copy-use-cases.md)
- [FSx for ONTAP のファイルをアーカイブ用のクラスへ移す 9 種類の仕組みの比較](../../../reference/comparison/archive-tiering-library-options.md)
- [外部ツールのアーカイブと容量プール階層の順序](../../cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
- [不可逆な操作の承認は作業の承認とは別に取る](../../security-governance/notes/irreversible-operations-need-separate-approval.md)
- [FSx for ONTAP S3 Access Points は S3 として使えるか](s3-access-point-constraints.md)
