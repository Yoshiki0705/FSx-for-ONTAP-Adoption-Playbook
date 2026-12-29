---
title: 同じ 7 つの読み方で EFS の IA・Archive、FSx for ONTAP の容量プール、S3 Standard を読んだ時間は、読み方ごとに順序が入れ替わった
lifecycle: [design, optimize]
domains: [performance, cost]
evidence: verified
verified_on: 2026-12-28
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja
---

# 同じ 7 つの読み方で EFS の IA・Archive、FSx for ONTAP の容量プール、S3 Standard を読んだ時間は、読み方ごとに順序が入れ替わった

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)

---

## 結論

アプリの読み方を模した 7 つの操作を、Amazon EFS の IA と Archive、Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の容量プール、Amazon S3 の汎用バケットの S3 Standard（以下 S3 Standard）で、同じデータ、同じ種類のクライアント、同じ手順で読みました。7 つの操作の時間の順序は、読み方ごとに入れ替わりました。

- 大きなファイルの中ほどを 1 回で 8 MiB 読む操作は、EFS の IA と Archive が 155.7〜158.3 ms、S3 Standard が 281.1 ms、FSx for ONTAP が 810.2 ms でした。
- ランダムな 64 KiB を 200 回読む操作は、1 回あたり EFS の IA と Archive が 27.4〜29.5 ms、FSx for ONTAP が 28.5 ms、S3 Standard が 33.7 ms で、差は 1 回あたり 7 ms 以内でした。
- 小さな文書 500 個を 1 個ずつ読む操作は、1 個あたり EFS の IA と Archive が 42.9〜44.5 ms、S3 Standard が 37.8 ms、FSx for ONTAP が 22.4 ms でした。

EFS と FSx for ONTAP の値は、コールドデータの層（EFS の IA と Archive、FSx for ONTAP の容量プール）から読んだ値です。S3 Standard は、層を持たないストレージクラスから読んだ値です。EFS と FSx for ONTAP は NFS で、S3 Standard は S3 API（HTTPS）で読んでいます。どれも 1 回ずつの測定で、優劣ではなく、同じ読み方で何ミリ秒かかったかの値です。

このリポジトリの階層化の測定は 5 組あり、クライアントと読み方が組ごとに違います。数値を並べてよいのは、[測定の組み合わせ](#測定の組み合わせ)の表で「並べてよい相手」に挙げた組の間だけです。

> **区分**: `verified`。東京リージョン（ap-northeast-1）で測りました。EFS と FSx for ONTAP は 2026-12-25〜26 に各操作 1 回、S3 Standard は 2026-12-28 に 3 回です。一般的なサービスの上限や保証値ではありません。

---

## 測定の組み合わせ

このリポジトリには、階層化したデータの読み取りの測定が 5 組あります。

| 組 | 測定日（UTC） | 読んだもの | クライアント | 読み方 | 並べてよい相手 |
|---|---|---|---|---|---|
| 測定 1 | 2026-12-25〜26 | EFS の IA と Archive（3 台）、FSx for ONTAP の階層化ポリシー `All` のボリューム（容量プール） | 同じ Amazon EC2 t3.micro 1 台に、EFS と FSx for ONTAP の両方をマウントした | 7 つの操作（[7 つの操作の時間](#7-つの操作の時間)）。データは 1 回だけ作り、全部の対象に写した | 測定 1 の中と、測定 5 |
| 測定 2 | 2026-12-26 | EFS の Standard、IA、Archive | 測定 1 と同じ | 先頭の 1 バイトまでの時間、ファイル全体、1 MiB の部分読み、4 KiB のファイル 200 個 | 測定 2 の中（EFS の層どうし） |
| 測定 3 | 2026-12-25 | FSx for ONTAP の取得ポリシー別のボリューム（`default` と `on-read`） | 測定 1 と同じ | 64 KiB を 10 か所、その 64 KiB・1 MiB・8 MiB 先、100 MiB の順次読み取り | 測定 3 の中（FSx for ONTAP の取得ポリシーどうし） |
| 測定 4 | 2026-12-28 | FSx for ONTAP の SSD（`None`）と容量プール（`All`）。NFS と S3 Access Points | m6i.large（測定のためだけに作ったファイルシステム） | 4 KiB のランダム読み取り、1 MiB 単位の順次読み取り、64 KiB の範囲指定の GET、40 MiB の GET | 測定 4 の中（FSx for ONTAP の SSD と容量プール） |
| 測定 5 | 2026-12-28 | S3 Standard の汎用バケット | t3.micro（測定 1 と同じ種類の別の 1 台） | 測定 1 の 7 つの操作を、S3 API に置き換えた（[置き換えの対応](#s3-api-への置き換えの対応)） | 測定 1 |

各組のノートは次のとおりです。

- 測定 1〜3: [EFS の測定](../../cost/notes/efs-tiering-transition-and-read-behavior-measured.md)、[FSx for ONTAP の測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md)
- 測定 4: [新しいファイルシステムでの測定](tiering-local-cache-hides-capacity-pool-reads.md#新しいファイルシステムでの測定)
- 測定 5: このノート

測定 2 の EFS の先頭の 1 バイトまでの時間（77.6〜119.2 ms）と、測定 4 の FSx for ONTAP の 4 KiB のランダム読み取り（平均 39.4 ms）は、クライアントも、測っている量も違います。先頭の 1 バイトまでの時間と 4 KiB のランダム読み取りの平均を並べて、どちらが速いとは読めません。

---

## 7 つの操作の時間

表の値は、操作を始めてから終わるまでの時間（ms）です。EFS は、書き込みから約 24 時間後に IA と Archive へ移ったファイルを読みました。FSx for ONTAP は、容量プールへ移ったデータを読みました（画像の行を除く 6 つの操作は、その 1 分間に `CapacityPoolReadOperations` が 0 でないことを CloudWatch で確かめました）。S3 Standard は、書いてから約 25 分以内のオブジェクトを読みました。EFS と FSx for ONTAP は各 1 回で、S3 Standard は 3 つのプレフィックスの同時実行を 3 回繰り返し、1 回目の 3 本の中央値と、9 本全部の最小〜最大を示します。

| 操作（実際の読み方） | 読んだ量（MB） | EFS IA | EFS Archive | FSx for ONTAP `All` | S3 Standard（1 回目の中央値） | S3 Standard（9 本の最小〜最大） |
|---|---|---|---|---|---|---|
| 動画 3 本を 4 か所ずつシーク（1 MiB × 12） | 12.58 | 1,227.8 | 1,424.9 | 1,748.9 | 1,528.2 | 1,454.3〜1,625.2 |
| 52.8 MB の CSV の先頭 10% 付近の 8 MiB | 8.39 | 155.7 | 158.3 | 810.2 | 281.1 | 229.3〜313.0 |
| 101.8 MB のテキスト 2 本のランダムな 64 KiB × 200 | 13.11 | 5,481.6 | 5,895.5 | 5,690.0 | 6,747.0 | 6,689.3〜7,212.0 |
| 209.7 MB の zip から 2 MiB のメンバー 1 つ | 2.10 | 332.2 | 336.5 | 240.8 | 416.1 | 332.7〜522.5 |
| Office 文書 10 個の全体読み | 20.55 | 1,406.5 | 1,592.5 | 679.3 | 1,136.6 | 1,030.4〜1,195.5 |
| 画像 20 枚の全体読みと 50 枚の先頭 64 KiB | 19.40 | 9,555.6 | 10,282.4 | 313.2（キャッシュから読んだ値） | 6,041.1 | 5,408.1〜6,189.5 |
| 小さな文書 500 個 | 1.72 | 22,246.4 | 21,437.4 | 11,210.1 | 18,889.1 | 18,313.9〜19,894.7 |

![6 つの読み方の時間の横棒（対数目盛）。CSV の 8 MiB は EFS が 155.7〜158.3 ms で最も短く、FSx for ONTAP が 810.2 ms。Office 文書 10 個と小さな文書 500 個と zip のファイルは FSx for ONTAP が最も短い。動画のシークは EFS IA が最も短い。](../../../../_assets/images/charts/chart-cold-reads-seven-operations.svg)

図の数値は、上の表の画像以外の 6 行です（[暗い背景の版](../../../../_assets/images/charts/chart-cold-reads-seven-operations-dark.svg)、[English](../../../../_assets/images/charts/chart-cold-reads-seven-operations-en.svg)）。

- EFS IA は「1 日後に IA へ移す」設定の 1 台（FS-A）、EFS Archive は「1 日後に Archive へ移す」設定の 1 台（FS-B）です。ファイルを最初のアクセスで Standard へ戻す設定の 1 台（FS-C）の値は、[EFS の測定](../../cost/notes/efs-tiering-transition-and-read-behavior-measured.md#コーパスの操作別の層の戻り)にあります。
- 画像の行の FSx for ONTAP の 313.2 ms は、容量プールからの読みではありません。その操作の 1 分間、ボリュームの `CapacityPoolReadOperations` が 0 で、ファイルサーバーのキャッシュから読んでいました。
- 読んだ量は、7 つの操作のすべてで、3 つのサービスで同じバイト数です。

1 回あたり、1 個あたりの時間に直すと、次のとおりです（表の値を回数か個数で割った値）。

| 操作 | EFS IA・Archive | FSx for ONTAP `All` | S3 Standard（1 回目の中央値） |
|---|---|---|---|
| ランダムな 64 KiB（200 回）の 1 回あたり | 27.4〜29.5 ms | 28.5 ms | 33.7 ms |
| 小さな文書（500 個）の 1 個あたり | 42.9〜44.5 ms | 22.4 ms | 37.8 ms |
| 動画のシーク（12 回）の 1 回あたり | 102.3〜118.7 ms | 145.7 ms | 127.4 ms |

EFS の最初のアクセスで戻す設定（FS-C）を含めると、ランダムな 64 KiB の 1 回あたりは 26.8 ms から、小さな文書の 1 個あたりは 41.6 ms からになります。

---

## 読み方による値の違い

3 つのサービスは、読み方が違います。値を読むときは、次の違いを前提にします。

| 項目 | EFS | FSx for ONTAP | S3 Standard |
|---|---|---|---|
| 読んだ層 | IA と Archive（コールドデータの層） | 容量プール（コールドデータの層） | 層なし |
| 読み方 | NFSv4.1（`amazon-efs-utils` の TLS マウント） | NFSv3（`nconnect=4`） | S3 API（HTTPS、boto3） |
| 1 回の読みの単位 | NFS の読み取り。クライアントのページキャッシュは操作の前に捨てた | 同じ | 1 回の読みが 1 リクエスト。小さな文書 500 個は GET 500 回と ListObjectsV2 10 回 |
| 同時に動かしたもの | EFS 3 台の同じ操作 | FSx for ONTAP の 4 つのボリュームの同じ操作 | S3 の 3 つのプレフィックスの同じ操作 |
| 構成の上限 | Elastic スループット | スループットキャパシティ 128 MBps（第 1 世代の最小） | リクエストごと |

S3 Standard の値には、リクエストごとの HTTPS の往復が含まれます。ファイルを開く操作がないので、ファイルの大きさを知る必要がある 4 つの操作（動画、CSV、テキスト、zip）では、HeadObject を 1〜3 回送っています。EFS と FSx for ONTAP では、この部分は NFS の属性の取得にあたります。

CSV の 8 MiB の読み取りで FSx for ONTAP が 810.2 ms だったのは、容量プールから読んだ 1 回の値です。その操作の 1 分間（2026-12-25 09:41 UTC）の、ボリュームの `CapacityPoolReadOperations` は 467 回、`CapacityPoolReadBytes` は 9,936,000 バイトで、1 回あたり約 21 KB でした（2026-12-28 に CloudWatch の 1 分値で読みました）。測定 4 の専用のファイルシステムでは、順次読み取りの 1 回あたりは約 160 KB でした（[新しいファイルシステムでの測定](tiering-local-cache-hides-capacity-pool-reads.md#新しいファイルシステムでの測定)）。2 つの値が違う理由は分かっていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## S3 API への置き換えの対応

測定 1 のスクリプト（`cat_ops2.py`）の読み方を、次のように S3 API に置き換えました。乱数の種、読むファイル、読む位置と大きさは、測定 1 と同じです。

| 測定 1 の操作（NFS） | 測定 5 の操作（S3 API） |
|---|---|
| ファイルを開いて、位置を指定して読む | 範囲を指定した GetObject |
| ファイル全体を 1 MiB ずつ読む | GetObject の本文を 1 MiB ずつ読む |
| ファイルの大きさを読む（読む位置を決めるため） | HeadObject |
| ディレクトリの一覧を読む | ListObjectsV2（全ページ） |
| zip を開いて 1 つのメンバーを取り出す | 範囲を指定した GetObject で読む、シークできるオブジェクトを通して、Python の `zipfile` で取り出す |
| マウント（時間の計測の前） | S3 のクライアントを作り、HeadBucket を 1 回送る（時間の計測の前） |

データは、測定 1 と同じ生成スクリプトで作り直しました。7 つの操作が読むファイルの大きさは、6 つの操作で測定 1 と同じバイト数でした。Office 文書 10 個の合計だけは、測定 1 の 20,550,976 バイトに対して 20,550,978 バイトでした（文書の形式の中の、圧縮されたメタデータの差）。読んだ量は、7 つの操作のすべてで測定 1 と同じバイト数でした。

---

## 検証環境

| 項目 | 測定 1（EFS、FSx for ONTAP） | 測定 5（S3 Standard） |
|---|---|---|
| リージョン | ap-northeast-1 | ap-northeast-1 |
| 測定日（UTC） | 2026-12-25（FSx for ONTAP）、2026-12-26（EFS） | 2026-12-28 |
| クライアント | EC2 t3.micro 1 台、Amazon Linux 2023 | EC2 t3.micro 1 台、Amazon Linux 2023、Python 3.9.25、boto3 1.40.31。ap-northeast-1a のプライベートサブネット、S3 のゲートウェイ型 VPC エンドポイント経由 |
| 構成 | EFS は Regional、Elastic スループット、3 台。FSx for ONTAP は第 1 世代 Single-AZ、128 MBps、ONTAP 9.19.1P4D3（他の検証と共用） | 汎用バケット 1 つ、S3 Standard、既定の暗号化（SSE-S3） |
| データ | 19 種類のワークロードを模したコーパス。7 つの操作が使うのは、そのうち 7 つのディレクトリ | 同じ生成スクリプトで作った同じ 7 つのディレクトリを、3 つのプレフィックスに置いた（1 つあたり 10,259 オブジェクト） |
| 回数 | 各操作 1 回 | 3 回（表は 1 回目の中央値と、9 本の最小〜最大） |
| 操作の間隔 | EFS は 20 分、FSx for ONTAP は約 5 分（層の指標を待つため） | 60 秒（S3 には層の指標がない） |

> **注意**: 上記はこの環境での実測であり、一般的なサービス上限や本番環境での再現を
> 保証するものではありません。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 自分のアプリの読み方を、7 つの操作のどれに近いかで分ける（大きなファイルの一部、小さなファイルを多数、ランダムな小さな読み取り） | どの行の値を参考にするか |
| 2 | 同じデータを、比べたいサービスに置く。EFS と FSx for ONTAP は、コールドデータの層へ移ったことを確かめる（EFS は `StorageBytes` の IA と Archive、FSx for ONTAP は `StorageUsed` の `StandardCapacityPool`） | 読む前の状態がそろっているか |
| 3 | 同じクライアントから、同じ読み方で読む。FSx for ONTAP は、読んだ 1 分間の `CapacityPoolReadOperations` が 0 でないことを確かめる | 値が、コールドデータの層から読んだものか |
| 4 | S3 で比べるときは、リクエスト数（GET、HEAD、LIST）も記録する | 時間が、リクエストの往復の回数で決まっていないか |

適用手順の全体像は [本番に取り入れる前の確認](../../../evidence-policy.md#本番に取り入れる前の確認) を参照してください。

---

## 測っていないこと

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| S3 Standard-IA と S3 Glacier Instant Retrieval で同じ 7 つの操作を読んだ時間 | 範囲外 | この測定は、S3 Standard を同じ条件で並べることが目的。取り出しの料金がかかるストレージクラスを並べるときに、同じデータを置けること | 同じデータを各ストレージクラスに置き、同じスクリプトで 3 回読む |
| 3 つのサービスを同じ日に、同じ 1 台のクライアントから読んだ時間 | 時間 | EFS の IA と Archive への移行を待つ約 24 時間のあいだ、FSx for ONTAP と S3 のデータも置いておけること | 1 日目に 3 つのサービスへ書き、2 日目に同じクライアントから、同じ順序で読む |
| 測定 1 と測定 4 で、順次読み取りの容量プールの 1 回あたりの大きさ（約 21 KB と約 160 KB）が違う理由 | 時間 | 同じファイルシステムで、他のボリュームの読み書きがない時間帯を用意できること | 同じ 8 MiB の読み取りを、他の検証と共用のファイルシステムと専用のファイルシステムで行い、1 分ごとの `CapacityPoolReadOperations` と `CapacityPoolReadBytes` を比べる |
| 複数のクライアントから同時に読んだ時間 | 予算 | クライアントを複数台用意できること | 同じ操作を複数台から同時に実行し、操作ごとの時間を記録する |
| EFS と FSx for ONTAP を 2 回以上読んだときのばらつき | 時間 | 同じ条件で、コールドデータの層へ移ったデータを繰り返し用意できること | 層へ移るのを待ってから、同じ操作を 3 回以上読む |

---

## よくある誤解

| 誤解 | 実際 |
|---|---|
| どのサービスが速いかは、1 つの読み方で決まる | 7 つの操作の時間の順序は、読み方ごとに入れ替わった。大きなファイルの 8 MiB は EFS、小さな文書 500 個は FSx for ONTAP が短く、ランダムな 64 KiB は 1 回あたり 7 ms 以内の差だった |
| S3 Standard は層を持たないので、どの読み方でもコールドデータの層より短い | 7 つのうち、動画のシーク、CSV の 8 MiB、テキストのランダムな 64 KiB、zip の 4 つの操作では、S3 Standard の 1 回目の中央値が、EFS の IA と Archive より長かった |
| このリポジトリの EFS と FSx for ONTAP の数値は、どれでも並べて比べられる | 並べてよいのは、同じ組の測定の値だけ。[測定の組み合わせ](#測定の組み合わせ)の表で確かめる |

---

## 関連ドキュメント

- [EFS の測定](../../cost/notes/efs-tiering-transition-and-read-behavior-measured.md): 測定 1 と 2 の EFS 側。IA と Archive への移行時間、層の戻り方、課金の項目
- [FSx for ONTAP の測定](../../cost/notes/fsx-ontap-tiering-and-retrieval-policy-measured.md): 測定 1 と 3 の FSx for ONTAP 側。階層化ポリシーと取得ポリシーごとの戻り方
- [階層化のローカルキャッシュ](tiering-local-cache-hides-capacity-pool-reads.md): 測定 4。容量プールから読んだことの確かめ方
- [Windows の 1 台から SMB、S3 Access Points、S3 Standard を読んだ記録](smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md): Windows のクライアントからの初回の読み取り。このノートの NFS と S3 API の読み方とは別の測定
- [階層化の使いどころと連携先](../../../reference/comparison/tiering-use-cases-and-integrations.md): 用途ごとの選び方
- [知見の分類ポリシー](../../../evidence-policy.md)

---

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md)
