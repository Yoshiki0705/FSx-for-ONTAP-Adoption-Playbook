---
title: 確認済みの所在マップ — プロトコル・サイズ境界・AWS サービスからの利用について、実測の記録がどこにあるか
lifecycle: [assess, design]
domains: [data-utilization, multiprotocol-identity, performance]
evidence: documented
source: https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations
lang: ja
---
# 確認済みの所在マップ

[🏠 リポジトリトップ](../../../README.md) | [Reference](README.md)

---

## 結論

**SMB、NTFS、50 GiB のアップロード境界、Lambda、Athena、Bedrock などについて「確認していません」と書く前に、この表で記録の所在を引いてください。** これらの語は多くの文書に出るため、書き込み時のガード（`scripts/guard_unverified_claims.py`）は語の検索では拾えません。トピックごとの案内として、この表を指します。

**この表は場所だけを案内します。** 結果、tier、測定条件は写しません。写すと、記録側が更新されたときに古い側が新しい側を上書きします。記録を読んで、その文書が書いている tier と範囲を自分の文に引いてください。性能の数値は [性能実測の所在マップ](performance-evidence-map.md)、引用の分担は [プロジェクト間の引用索引](cross-repo-index.md) にあります。

> **区分**: `documented` — 各行は、リンク先または名前を挙げた Spoke の文書が何を記録しているかの所在です。このリポジトリでは、表のどの結果も再測定していません。表にない項目は「測っていない」ことを意味しません。Spoke の `docs/` を検索してから書いてください。

---

## トピック別の所在

Spoke は文書の相対パスを、リポジトリ名とともに書いています。リンクが付く行は、このリポジトリのノートです。

| トピック | 記録のある場所 | 記録の種類 |
|---|---|---|
| SMB での読み取り、NTFS ボリューム、`mixed` のセキュリティスタイル | [S3 Access Points で書いたファイルを NFS と SMB で読むまで](../domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md)。FSx-for-ONTAP-App-Modernization-Patterns の `docs/ja/stage-0-smb-ntfs.md` と `docs/ja/stage-1-multiprotocol.md` | Hub のノートの測定。Spoke は段階ごとの実行記録 |
| `WINDOWS` 型のファイルシステムユーザーで付けた S3 Access Points、AD 参加 SVM での到達性 | FSx-for-ONTAP-App-Modernization-Patterns の `docs/ja/stage-3-s3-access-points.md`。ノート側の整理は [AD 参加](../domains/multiprotocol-identity/README.md) | Spoke の実行記録 |
| アップロードの境界（単一 `PutObject` と `UploadPart` の 5 GiB、オブジェクト全体の 50 GiB）、マルチパート | [S3 Access Points の制約](../domains/data-utilization/notes/s3-access-point-constraints.md) | Hub のノート。実測の出典は、ノートが挙げる Spoke の検証記録 |
| Lambda からの読み書き | FSx-for-ONTAP-App-Modernization-Patterns の `docs/ja/stage-3-s3-access-points.md`。FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns の検証記録 | Spoke の実行記録 |
| Athena、Glue、EMR、Bedrock からの読み取り | FSx-for-ONTAP-Lakehouse-Integrations の `docs/en/compatibility-matrix.md` | Spoke の互換性マトリクス |
| Transfer Family（SFTP） | FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns の `benchmarks/records/2026-12-05-transfer-family-and-awscli-2-43-2.md`（英語版 `.en.md`） | Spoke の実測の記録。範囲は SFTP のみ。5 GiB 以上、FTP、FTPS、AD は未測定 |
| File Mover Express、LucidLink | FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns の `docs/other-results` | 見つからなかった項目の記録。Spoke 側が追うので、先に確かめる |
| `mixed` ボリュームに S3 Access Points を付けた形 | [SMB で運用中のボリュームに NFS を足すのに複製は要らない](../domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md)と AWS の記載。FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns の `docs/other-results` の「測らない項目と理由」 | 測らない項目の記録 |

**ここにない語は、まず Spoke の検索で確かめます。** 一覧は、見つけ損ねた実例（2026-12 初旬）を足した出発点であって、網羅ではありません。
