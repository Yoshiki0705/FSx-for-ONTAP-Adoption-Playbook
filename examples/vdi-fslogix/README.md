# VDI の FSLogix プロファイルを、FSx for ONTAP と FSx for Windows で同じ条件で動かす検証環境

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）と Amazon FSx for Windows File Server（以下 FSx for Windows）に、FSLogix のプロファイルコンテナーやホームフォルダーを置いたときの、ログオン、障害時の挙動、性能を、同じ条件で測るための環境です。CloudFormation のテンプレート、構築後の設定と試験のスクリプト、手順が入っています。設定ファイル 1 つと数個のコマンドで作り、1 つのコマンドで消せます。サービスの優劣は目的にしていません。各構成で何が限界になり、何が動き、何が動かなかったかを記録するための環境です。

対象の読者は、FSLogix、Citrix、Omnissa Horizon、Amazon WorkSpaces などで VDI を運用している、または導入を検討していて、プロファイルの保存先を自分のアカウントで試したい人です。AWS のコンソールと AWS CLI を使ったことがあれば足ります。

このディレクトリは、解説記事で使った環境の構築と測定の手順と、その結果の記録です。記事は、ここを「検証の記録」として参照します。

## 確かめた範囲

- 東京リージョン（ap-northeast-1）で、2026 年 12 月 12 日に構築し、`post-deploy.sh` の全手順を流して、すべて成功しました（ONTAP 9.19.1P4D3、FSx for ONTAP は第 1 世代 Multi-AZ）
- `deploy.sh` を稼働中の 01〜04 のスタックに 2 回流し、1 回目は `Prefix` タグの追加（全リソースがその場で更新、置き換えなし）、2 回目は変更なしを確かめました
- 測定は、操作ごとに 1 回です。回数と条件は、各スクリプトの出力と記録で確かめてください
- 2026 年 12 月 14 日に、元の環境を `teardown.sh` で削除し、別の `PREFIX` で最初から作り直しました。`deploy.sh`（約 74 分）、`post-deploy.sh`（約 5 分）、管理用ホストから両方の SMB サーバーへのファイルの作成・読み取り・削除、`teardown.sh`（約 36 分、終了コード 0）が通りました。この作り直しでは、RDS SAL の購読は作っていません（AWS Marketplace の画面の操作が要るため）
- まだ実行していないもの: 05 のスタックの変更セット、別のリージョンでの構築
- このリポジトリに置くときに、次の 3 点を変えました。環境を作り直しての再実行はしていません。確かめたのは、bash と PowerShell の構文の解析と、静的検査（shellcheck、cfn-lint、PSScriptAnalyzer）です。
  - 資格情報から SecureString を作る呼び出しを、`scripts/lib/secure-string.ps1` の関数にまとめた（呼び出す API は同じ）
  - `run-as-user.ps1` と `f10-vhdx-check.ps1` に、静的検査への対応を入れた（理由つきの抑止属性と、使っていない代入の削除）
  - `01-network.yaml` と `03-fsx-ontap.yaml` のネットワークの範囲の既定値を外した（`deploy.sh` が `config/env` から渡す）

コマンドは、このディレクトリ（`examples/vdi-fslogix/`）を起点にした相対パスで書いています。
詳細と所要時間は[構築の手順](docs/getting-started.md)にあります。

## 結果の記録

| 文書 | 内容 |
|---|---|
| [最終報告](docs/final-report.md) | DFS 名前空間、FSLogix、障害時の挙動、性能、移行、費用の結果の要約。実施しなかった試験とその理由 |
| [テストマトリクス](docs/test-matrix.md) | 試験ごとの目的、操作、合格条件、実測結果、判定 |
| [性能試験の結果](docs/performance-results.md) | DiskSpd の負荷を、FSx for ONTAP と FSx for Windows を A→B→B→A の順（ABBA）に入れ替えて 3 回ずつかけた結果、上限に達したところ、SMB の暗号化と署名の影響 |
| [課題の整理](docs/findings.md) | 文書の不足や食い違い、構築と試験で見つけた挙動（F-001〜F-029） |
| [サポート範囲の整理](docs/supportability-matrix.md) | AWS、Microsoft、NetApp の公式ドキュメントが FSLogix、CA 共有、DFS、SMB について述べていること（2026-12-12 に読んだ範囲） |
| [テスト計画](docs/test-plan.md) | 試験の範囲、順序、実行規則、原因の切り分け、障害注入の方針 |
| [費用見積もり](docs/cost-estimate.md) | 7 日間の見積もりと、タグ別の実際の費用 |
| [利用イメージ](docs/adoption-scenarios.md) | VDI 製品ごとに、何をファイルサーバーに置き、この結果がどこまで当てはまるか |

実行ログは、アカウントのリソース ID を含むため公開していません。

結果のうち、設計の判断に使えるものは次のノートにまとめています。

| ノート | 内容 |
|---|---|
| [DFS-R の複製と FSx for ONTAP・FSx for Windows](../../docs/ja/domains/client-access/notes/dfs-replication-cannot-include-fsx-file-systems.md) | DFS-R のレプリケーショングループに FSx for ONTAP の SVM と FSx for Windows の Multi-AZ を追加できなかったこと |
| [CA の共有に置く FSLogix のコンテナー](../../docs/ja/domains/client-access/notes/fslogix-containers-on-continuously-available-shares.md) | 30 秒の切断とファイルサーバーの切り替えでの、プロファイルの I/O |
| [SMB の暗号化と署名の費用](../../docs/ja/domains/performance/notes/smb-encryption-and-signing-cost-in-this-test.md) | 暗号化と署名の有無による性能の差と、両サービスの既定値 |
| [1 つのファイルへの I/O の測り方](../../docs/ja/domains/performance/notes/single-file-io-depends-on-file-count-and-prior-caching.md) | ファイルの数と直前の書き込みのキャッシュが値を変える条件 |
| [ファイルストレージの階層化とコスト](../../docs/ja/reference/comparison/file-storage-tiering-and-cost.md) | プロファイルのうち使われないデータの保管料を、FSx for ONTAP の容量プール、FSx for Windows の HDD、Amazon EFS で比べた月額 |
| [階層化ポリシー None の FSx for ONTAP と FSx for Windows の SSD](../../docs/ja/domains/performance/notes/tiering-none-and-windows-ssd-same-tests.md)、[階層化ポリシー All と FSx for Windows の HDD](../../docs/ja/domains/performance/notes/tiering-all-and-hdd-compared-with-ssd.md) | 同じ 21 本のテストでの IOPS と遅延。コールドデータの層に置いたあとの読みの遅さ |

## 作られるもの

新しい VPC の中に、AWS Managed Microsoft AD、FSx for ONTAP（第 1 世代 Multi-AZ）、FSx for Windows（Multi-AZ）、Windows Server 2025 の EC2 を 7 台（管理用 1、DFS 名前空間用 2、セッションホスト 2、負荷生成 2）を作ります。既存の VPC、ディレクトリ、ファイルシステムには触れません。構成図と各設定の理由は[検証アーキテクチャ](docs/architecture.md)にあります。

## 流れ

| 順 | コマンド | 内容 |
|---|---|---|
| 1 | `cp config/env.example config/env` を実行して編集 | リージョン、`PREFIX`、ネットワークの範囲、スループットキャパシティを決める。`config/env` は git の対象外 |
| 2 | `scripts/deploy.sh` | CloudFormation のスタック 01〜05 を作る。約 73 分 |
| 3 | `scripts/post-deploy.sh` | AD のユーザーとグループ、SMB 共有、アクセス権、DFS、DiskSpd と NTttcp を設定する |
| 4 | `scripts/b-series.sh`、`scripts/f-series.sh`、`scripts/perf.sh` | 測る（次の章） |
| 5 | `scripts/teardown.sh` | スタックを逆順に削除し、シークレットとタグ付きの残りを一覧する |

前提は[前提条件](docs/prerequisites.md)、RDS のユーザー単位ライセンスの用意は [RDS SAL の設定手順](docs/rds-sal-setup.md)にあります。

## 測定の手順

| スクリプト | 測るもの | 使い方 |
|---|---|---|
| `scripts/b-series.sh` | RDP でのログオン、プロファイルの作成と復元、ネットワークの切断、同時利用 | `scripts/b-series.sh <ontap\|windows> [phase ...]`。フェーズは `b1-b8 b9 b12 b16 c1-c2 b11`。60 分の `c4` は単独で実行する |
| `scripts/f-series.sh` | セッション中の障害（フェイルオーバー、クライアントの再起動、セッションホストの停止とクラッシュ、DFS 名前空間サーバーの停止、ドメインコントローラーと DNS の障害） | `scripts/f-series.sh <phase> [ontap\|windows]`。フェーズは `f1f2`、`f4`、`f5`、`f5crash`、`f6`、`f7`（ドメインコントローラーへの到達不能）、`f8`（DNS の障害）、`f10`（全コンテナーの読み取り専用の確認） |
| `scripts/throughput-change.sh` | 両方のファイルシステムのスループットキャパシティを同じ値に変え、その間の I/O の挙動を記録する。AWS は、この操作を両サービスのフェイルオーバーの試験の方法として文書化している | `scripts/throughput-change.sh <MBps>` |
| `scripts/perf.sh` | DiskSpd の負荷マトリクス。FSx for ONTAP と FSx for Windows を A→B→B→A の順（ABBA）に入れ替えて 3 回ずつ測る | `scripts/perf.sh series 300 60`（測定 300 秒、準備運転 60 秒）。全マトリクスは 1 回あたり約 2 時間 20 分 |
| `scripts/remeasure-m4.sh` | SMB の保護の 4 条件（暗号化あり、署名だけ、保護なし、暗号化ありの繰り返し）で、同じ 8 本の DiskSpd を両サービスに流す。条件ごとに `Signed` と `Encrypted` を読み、期待どおりのときだけ測る | `scripts/remeasure-m4.sh`（全条件、約 4 時間半）か `scripts/remeasure-m4.sh sign none` |
| `scripts/remote/checks/q012-snapshot-enum.ps1` | FSx for Windows のシャドウコピーの一覧（`FSCTL_SRV_ENUMERATE_SNAPSHOTS`）を、ハンドルのアクセス、呼び出しの API、出力の大きさの組で取り、返ったトークンの `@GMT` のパスで開く（F-027） | `SCRIPT_ARGS="Share=home1 Run=1" scripts/run-on.sh Mgmt01 scripts/remote/checks/q012-snapshot-enum.ps1 <ログ>`。終わったら `Cleanup=1` |

どれも `results/` 以下にログを残します。`results/` は git の対象外です。残したい結果は、削除の前に別の場所へ移してください。ユーザー `val-u001`〜`val-u004` だけが RDS SAL を購読しているので、セッションホストへのログオンはこの 4 人に限り、同時のセッションは 2 つ以下にします。

## ディレクトリの構成

| 場所 | 内容 |
|---|---|
| `config/` | `env.example`（設定値のひな形） |
| `infrastructure/` | CloudFormation のテンプレート 6 本（01 ネットワーク、02 ディレクトリ、03 FSx for ONTAP、03b SVM とボリューム、04 FSx for Windows、05 計算資源）と[説明](infrastructure/README.md) |
| `scripts/` | 構築、構築後の設定、試験、削除のスクリプト。`lib/` は共通の関数、`remote/` はインスタンスの上で実行する PowerShell |
| `docs/` | 構築の手順、アーキテクチャ、前提条件、RDS SAL の設定手順と、上の結果の記録 |

## 費用の目安

既定の設定で 7 日間動かす見積は、約 816 USD です（東京、2026-12-12 に AWS Price List API で取得した単価、オンデマンド）。内訳の大半は、FSx for Windows（約 413 USD）、EC2（約 184 USD）、FSx for ONTAP（約 172 USD）、AWS Managed Microsoft AD（約 25 USD）です。

実際に動かした 1 日（2026-12-13、コスト配分タグ別の費用）は 168.53 USD で、1 時間あたり約 7.0 USD です（2027-01-03 に取り直した値。2026-12-14 に取得したときは、反映が終わっておらず 131.39 USD でした）。見積の 1 時間あたり 4.86 USD より高い理由は、見積が EC2 の台数を時期で分けていたのに対し、実際は試験を並べて回すために 7 台を同じ時間に動かしたことと、性能比較でスループットキャパシティを上げた時間があったことです。1 日分の 1 回の値で、費用の保証ではありません。

RDS のユーザー単位ライセンスは、Marketplace の課金でタグが付かず、この見積に含めていません（4 ユーザーで月 40 USD と税）。Cost Explorer では、AWS Marketplace の課金として 2026-12-14 に 40.0 USD が記録されています（2027-01-03 に確認）。

## 本番に取り入れるときの注意

この環境は、比べやすさと消しやすさを優先した設定です。Active Directory、暗号化、共有のアクセス権、バックアップ、ネットワークを、本番では見直します。検証用の設定から何を変えるかは、[構築の手順](docs/getting-started.md)の「本番に取り入れるときの読み替え」にあります。

`scripts/remote/` の一部は、ONTAP の管理用 REST API を、証明書の検証を省略して呼びます（VPC の中だけの通信）。同じ呼び方を本番へ持ち込まないでください。
