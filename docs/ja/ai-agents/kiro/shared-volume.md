# 1 つの FSx for ONTAP ボリュームを Kiro シリーズと AI サービスで共有する設計

> Kiro IDE、Kiro CLI、Shared Kiro Crew が同じボリュームを正本にし、Amazon Bedrock や AWS Quick などの AWS サービスも、そのボリュームを S3 API で読む構成の整理です。個人の開発もチームの開発も、ファイルの置き場所は 1 か所にそろえます。

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)

---

## このページの但し書き

| 内容 | 確度 |
|---|---|
| Shared Kiro Crew の仕組み、S3 Access Points で読める AWS サービス、Snapshot・FlexClone・SnapMirror の性質 | 公式資料に出典あり（本ページ末尾）。各節に出典を付けています |
| Kiro IDE／CLI／Crew から S3 Access Points の MCP ツールでファイルを取得、Remote SSH ホストでの NFS マウント | 2026-12-19 に、このリポジトリで実行して確認。範囲は [検証結果](README.md#検証結果と対象外の範囲) |
| **同じボリュームを個人の Kiro と Shared Kiro Crew のホストが同時にマウントして開発する運用** | **この構成のまま通して動かしてはいません。** 構成要素ごとの確認と公式資料からの設計です |
| AWS Quick から FSx for ONTAP を読む経路 | このリポジトリで実測済み（2026-08-07、`ap-northeast-1`、1 回。測定時の名称は Amazon Quick で、2026-11-09 に AWS Quick へ改称。[実測記録](../../workshop-studio/eda-s3-access-points-90min/measured-timings.md)） |

## 構成

![個人の Kiro IDE／CLI と Shared Kiro Crew のホストが NFS／SMB で同じ FSx for ONTAP ボリュームをマウントし、同じボリュームを S3 Access Points 経由で Amazon Bedrock Knowledge Bases、AWS Quick、Athena などが読む。ボリュームには Snapshot、FlexClone、SnapMirror によるデータ保護が付く。](../../../_assets/images/kiro-shared-volume-source-of-truth.svg)

図の流れを文で書きます。

1. 個人の Kiro IDE や Kiro CLI は、ローカルの端末か Remote SSH ホストから、ボリュームを NFS／SMB でマウントして作業します。
2. Shared Kiro Crew は、チームで 1 台のホスト（例: Amazon EC2）で動きます。メンバーは Kiro Crew のデスクトップアプリからそのホストへ接続します。作業のファイルは、そのホストがマウントした同じボリュームに置きます。
3. 同じボリュームに S3 Access Points を付けると、Amazon Bedrock Knowledge Bases、Athena、Glue、Lambda などが S3 API で同じファイルを読みます。ファイルを S3 バケットへコピーする手順は要りません。
4. ボリュームの保護（Snapshot、FlexClone、SnapMirror）は ONTAP の機能で、Kiro 側の設定とは独立しています。

## Shared Kiro Crew の前提と、正本を 1 つにしやすい理由

Shared Kiro Crew は、1 台のホストで動く Crew をチームで共有する仕組みです。公式資料の記述は次のとおりです（[Shared Kiro Crew](https://kiro.dev/docs/crew/shared-crews/)、[紹介ブログ](https://kiro.dev/blog/crew-for-teams/)）。

| 項目 | 公式資料の記述 | ストレージ設計への意味 |
|---|---|---|
| 実行場所 | ホストはユーザーが用意する（EC2、サーバー、クラウドデスクトップなど）。Crew 専用のマシンまたは OS アカウントを推奨 | 作業ディレクトリは、ホストにマウントしたボリューム上に置ける。ホストのローカルディスクだけに閉じない設計にできる |
| 共有される範囲 | メモリ、スキル、スケジュール、webhook、接続したツールと権限、セッション | チームで同じ状態を使う。ファイルも同じ場所を使えば、個人ごとのコピーが分かれない |
| アクセス権 | 追加した全員が、同じ OS アカウント、同じファイル、同じ認証情報で動く。メンバー別の分離はこの版にはない | ファイル ACL で人ごとに分けたい場合は、Shared Kiro Crew ではなく個人の Kiro と組み合わせる |
| 前提 | IAM Identity Center とクレジットプール | 利用者の ID 管理は Kiro 側。ボリュームの認可は ONTAP（UNIX／NTFS）側で別に設計 |
| 利用者の帰属 | セッション、メッセージ、承認に操作した人の名前が付く | ファイルの変更者は OS アカウント単位。誰が書いたかを ONTAP の監査で追うには別の設計が必要 |

Kiro Crew 自体の状態（メモリ、スキル、セッション）の保存先は、公式資料の範囲ではホストの `~/.kiro/crew` です。**この保存先を FSx for ONTAP のボリュームへ置く運用の可否は、公式資料に記述がなく、試してもいません。** 作業のファイルを正本にする設計と、Crew の内部状態を正本にする設計は分けて考えてください。

## 同じボリュームを共有して得られる利点

利点ごとに、根拠の種類を並べます。「公式資料」は出典の記述、「このリポジトリで確認」は日付を付けた実行結果です。

| 利点 | 内容 | 根拠 |
|---|---|---|
| 個人とチームで同じファイルを使う | 個人の Kiro と Shared Kiro Crew が同じパスを見る。個人の端末と Crew のホストで別々にリポジトリや資料の複製を持たない | NFS／SMB のマウントは公式資料。Remote SSH ホストでの NFS はこのリポジトリで確認（2026-12-19） |
| S3 API でも同じファイルを読める | NFS／SMB で書いたファイルを、S3 Access Points の `GetObject` で読める。逆に S3 API で書いたファイルを NFS／SMB で読める | 公式資料（[Accessing your data via Amazon S3 access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/accessing-data-via-s3-access-points.html)）。MCP 経由の取得はこのリポジトリで確認（Kiro IDE／CLI／Crew、74 バイトで本文一致） |
| コピーなしで複数の AWS サービスに使う | Bedrock Knowledge Bases、Athena、Lambda、Glue、EMR Serverless、CloudFront、Transfer Family が、バケットへコピーせずに同じデータを使う。更新の同期ジョブを元データの側に持たない | 公式資料（[Using access points with AWS services](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html)）。従来型の Knowledge Base への取り込みはこのリポジトリで確認（2026-12-04、1 回） |
| 元データの更新が S3 API の読み取りに直接出る | S3 Access Points は元のファイルを読むので、読み取りは常に今のボリュームの内容になる | 公式資料の記述（データはファイルシステムに残る）。S3 API で書いた新しいファイルを NFS で読めるまで p50 1.5〜8.0 ms（2026-11-30、各 30 回）。NFSv3 の新しいディレクトリで約 28 秒、UNIX ボリュームの SMB の上書きで 120 秒見えない例外がある（[実測記録](../../domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md)）。NFS で書いて S3 API で読む向きは遅延なしで見えた（[実測記録](../../workshop-studio/eda-s3-access-points-90min/measured-timings.md)） |
| 開発用の複製を、データをコピーせずに作れる | FlexClone は、データのコピーをせずに作るので、ファイルシステムの性能への影響も小さいと AWS のブログが述べている。Kiro に触らせる実験用の複製を、本番の正本と分けて作れる | 公式資料（[AWS Storage Blog: FlexClone](https://aws.amazon.com/blogs/storage/run-containerized-applications-efficiently-using-amazon-fsx-for-netapp-ontap-and-amazon-eks/)）。API で作ったクローン（約 1 GiB の親）は、ボリュームが `CREATED` になるまで 43.7〜55.3 秒で、通常のボリューム（44.5〜49.5 秒）と差がなかった。S3 Access Points を同時に付けると使えるまで 62.3〜70.9 秒、`CREATED` の後に付けると合計 68.5〜70.6 秒（各 3 回、2026-12-20、`ap-northeast-1`）。ONTAP 側で作ると数百〜千数百秒以上（[実測記録](../../domains/data-utilization/notes/a-console-clone-attaches-s3-access-points-in-minutes.md)） |
| 誤削除と誤編集からの復旧 | ボリュームの Snapshot から戻せる。AI エージェントが書き込んだファイルも同じ範囲で保護される | 公式資料（[Protecting your data](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/protecting-data.html)） |
| 別の場所への複製 | SnapMirror で別のファイルシステムやリージョンへボリュームを複製できる。Kiro や AI サービスの設定とは独立 | 公式資料（[Replicating your data using NetApp SnapMirror](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/scheduled-replication.html)） |
| 認可を 2 段階で絞れる | S3 Access Points は、IAM のポリシーと、Access Point に紐づくファイルシステムユーザーの 2 段階で認可する。NFS／SMB 側の ACL とは別に、AI サービス向けの読み取り範囲を絞れる | 公式資料。FSx for ONTAP の Access Point ポリシーでエージェントの ID を条件にした許可と拒否は、このリポジトリで確認（2026-12-04、1 回） |

## AI サービスごとの利用経路と確認済みの範囲

| サービス | 読み方 | 確認の範囲 |
|---|---|---|
| Kiro IDE／CLI／Crew | NFS／SMB のマウント、または S3 Access Points を呼ぶ MCP サーバー | このリポジトリで確認（[検証結果](README.md#検証結果と対象外の範囲)）。Kiro Web／Mobile は対象外 |
| Amazon Bedrock Knowledge Bases | S3 Access Points のエイリアスをデータソースに指定 | 従来型の Knowledge Base は取り込みと `Retrieve` を確認（2026-12-04、`us-east-1`）。**Managed Knowledge Base の S3 コネクタは同じエイリアスで `FAILED`**。詳細は [記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md) |
| AWS Quick | S3 integration から S3 Access Points を指定。Quick 側のアカウント設定で Amazon S3 へのアクセスを有効にしておく（IAM やアクセスポイントのポリシーでは代わりにならない。[記録](../../workshop-studio/eda-s3-access-points-90min/facilitation-risks.md)） | 1,954 ファイルで、作成 API は 16.4 秒で `ACTIVE`、画面上の同期完了は 11.5〜14.1 分、同期後の質問は 54 秒以内に回答。件数が集計 CSV と一致（2026-08-07、`ap-northeast-1`、1 回。[実測記録](../../workshop-studio/eda-s3-access-points-90min/measured-timings.md)）。AD 参加の SVM と、ファイル ACL を絞った Access Point は確認していない |
| Athena、Glue、Lambda、EMR Serverless | S3 Access Points のエイリアスを S3 の場所として指定 | 公式チュートリアルの記述。Athena は Glue のテーブル経由で確認（2026-12-04） |
| AWS Context、Lake Formation、S3 Access Grants | 利用者単位の認可を使う経路 | Access Grants は Access Point を場所に登録できず、Lake Formation の払い出す認証情報でも Access Point を読めませんでした（2026-12-04） |

## コピーなしが指す範囲と、別に作られるデータ

AWS のブログと公式資料が「コピーせずに」と書いているのは、**元のファイルを S3 バケットなどへ複製しない**という意味です。AI サービスが作る派生データは別に存在します。

| 派生データ | 作られる場所 | 設計で決めること |
|---|---|---|
| Bedrock Knowledge Bases の本文、チャンク、埋め込み | ベクトルストア（例: Amazon S3 Vectors） | 保存先のリージョン、暗号化、削除。元ファイルの権限は引き継がれない |
| AWS Quick のナレッジベースと索引 | AWS Quick 側 | 同上。公式ブログは正本の移動が不要になる点を述べており、索引の扱いは別 |
| Kiro CLI／Kiro Crew のローカル Knowledge | 実行ホストのディスク | 元ファイルの更新後に `/knowledge update` や定期走査が必要。ホストの削除時に索引も消える |
| Kiro Crew のメモリとセッション | Crew ホスト | 正本のファイルとは別。バックアップ方針を別に決める |

データの鮮度が元のファイルと同じになるのは、**S3 API や NFS／SMB で元のファイルを直接読む経路**です。Knowledge Base や Quick の索引を通す経路では、同期または再取り込みの後に反映されます。鮮度の要件があるデータは、直接読む経路と索引を通す経路を分けて選んでください。

## 同じボリュームを共有する運用の注意

| 注意 | 理由と対処 |
|---|---|
| 同じファイルの同時更新 | 2 台の NFSv4.1 クライアントで測りました（2026-12-20、`ap-northeast-1`、[実測記録](../../domains/data-utilization/notes/two-nfs-clients-sharing-one-volume.md)）。ロックは他方を `EAGAIN` で止め、解放後に待っていた側が取得するまで約 16 秒かかりました。`O_APPEND` の同時追記では片方の書き込みが残りませんでした。一時ファイルに書いて `rename` する置き換えは、壊れた中身を読ませませんでした |
| 新しいファイルが他のクライアントに見えるまで | 既定のマウントでは約 29〜59 秒かかりました（3 回）。`lookupcache=none` では即時でした（1 回）。Kiro Crew が作ったファイルを、個人の端末が名前を指定して開くまでに、この待ちが入ります。[実測記録](../../domains/data-utilization/notes/two-nfs-clients-sharing-one-volume.md) |
| Git のリポジトリを置く場合 | 別々の作業ツリーでは 30 回ずつの同時 commit がすべて成功しました。同じ作業ツリーを 2 台から使うと、半数以上の commit が `index.lock` などで失敗しました。作業ツリーを人ごと・エージェントごとに分け、統合は Git のブランチで行います。[実測記録](../../domains/data-utilization/notes/two-nfs-clients-sharing-one-volume.md) |
| Kiro Crew のデータディレクトリ（`KIROCREW_HOME`） | Kiro Crew 0.16.1 の Gateway を、ボリューム上のディレクトリで起動できました（1 ホスト、サインインなし）。`tasks.db` はネットワークのファイルシステムを検出して WAL を使わない設定になり、ほかの SQLite（`memory.db`、`knowledge.db`）は WAL のままでした。SQLite は WAL をネットワークのファイルシステムで使えないと説明しています。Gateway は 1 台のホストの 1 つだけにします。[実測記録](../../domains/data-utilization/notes/two-nfs-clients-sharing-one-volume.md) |
| Shared Kiro Crew の権限 | 全メンバーが同じ OS アカウントで動くので、ボリューム上の同じ UNIX／NTFS 権限になります。個人ごとの ACL が要る資料は、Shared Kiro Crew のホストにマウントしない設計が安全です |
| AI エージェントの書き込み | Snapshot の間隔より短い時間の変更は戻せません。エージェントが書く領域は、読み取り専用の正本とは別のボリュームや FlexClone に分ける案があります。クローンは別の SVM に置いても性能を分離しないので、エージェントの読み書きが本番に影響する場合は QoS の上限を付けます（[分析用のクローンのノート](../../domains/performance/notes/clone-analytics-isolation-and-qos.md)） |
| 不可逆な保護機能 | SnapLock、Snapshot の保持期間ロックなどは、保持期間を明示した人の指示がない限り有効にしません。[AGENTS.md の方針](../../../../AGENTS.md) に従います |

## 測っていないこと

| 項目 | 理由の分類 |
|---|---|
| 個人の Kiro と Shared Kiro Crew のホストが同じボリュームを同時にマウントして開発する通し | 利用者の操作が要る（Shared Kiro Crew の作成は AWS コンソールの操作と、IAM Identity Center、クレジットプールが要る）。ホスト側の確認（2 台の NFS クライアント、Kiro Crew のデータディレクトリ）は済み |
| Kiro がファイルを書き換える方式（一時ファイルを経由するか、直接書くか） | 技術的に難しい（Kiro へのサインインが要り、EC2 では確かめていない） |
| Kiro Crew の会話、メモリ検索、再起動後の状態の保持（データディレクトリをボリュームに置いたとき） | 技術的に難しい（Kiro へのサインインが要り、EC2 では確かめていない） |
| Kiro Web／Mobile からの直接マウント | 技術的に不可（FSx for ONTAP を直接マウントする API が確認できない。[記録](../../domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md)） |
| AWS Quick で、AD 参加の SVM と、ファイル ACL を絞った Access Point を指定した結果 | 技術的に難しい（AWS コンソールでの設定の許可が要る。AD の SVM は、ドメインコントローラーの EC2 が停止中で、別のプロジェクトのもの） |
| Snapshot からの復旧時間 | 範囲外。この設計の判断に数値は要らず、AWS の公式資料の記述を引くにとどめる |

## 関連ドキュメント

- [Kiro シリーズから FSx for ONTAP のデータを使う](README.md) — 4 つの経路と検証結果
- [Kiro シリーズのプライベートネットワーク設計](private-networking.md) — 閉域網での通信経路
- [AWS Quick を FSx for ONTAP のデータソースにする](../quick/README.md)
- [Bedrock Knowledge Bases のデータソースに FSx for ONTAP を使う](../bedrock-knowledge-base/README.md)
- [AI エージェントのデータアクセス経路を決める](../../reference/decision-trees/ai-agent-service-data-access.md)
- [Kiro 公式: Shared Kiro Crew](https://kiro.dev/docs/crew/shared-crews/) / [紹介ブログ](https://kiro.dev/blog/crew-for-teams/)
- [AWS: Amazon S3 Access Points で FSx for ONTAP のデータにコピーなしでアクセス（公式ブログ）](https://aws.amazon.com/blogs/storage/enable-zero-copy-access-to-aws-services-on-amazon-fsx-for-netapp-ontap-with-amazon-s3-access-points/)
- [AWS: Amazon FSx for NetApp ONTAP now integrates with Amazon S3](https://aws.amazon.com/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/)

---

[🏠 リポジトリトップ](../../../../README.md) | [Kiro シリーズの連携](README.md)
