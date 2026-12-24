#!/usr/bin/env bash
#
# Write the fictional sample documents to a directory. Nothing here is real: the company, the
# product and every figure are invented, so the files can be shown and published freely.
#
# Two folders give two audiences. all-staff/ is meant for everyone; finance-only/ is meant for one
# group. Each document has a sidecar <name>.metadata.json that Amazon Bedrock Knowledge Bases reads
# as filterable attributes. The sidecar is the only access marker the knowledge base sees: it does
# not read NTFS ACLs.
#
# Usage: generate-sample-data.sh DIRECTORY
set -euo pipefail
[ $# -eq 1 ] || { echo "Usage: generate-sample-data.sh DIRECTORY" >&2; exit 2; }
OUT="$1"
mkdir -p "$OUT/all-staff" "$OUT/finance-only"
cat >"$OUT/all-staff/travel-expense-policy.md" <<'DOC'
# 出張旅費精算の規程（架空の会社 Example Corp、サンプル）

国内出張の宿泊費は、1 泊あたり 12,000 円を上限とします。
精算の申請は、出張を終えた月の翌月 5 営業日以内に行います。
上限を超える場合は、事前に所属長の承認を受けた申請だけを認めます。
DOC
cat >"$OUT/all-staff/product-faq.md" <<'DOC'
# 製品 FAQ（架空の製品 Example Cloud Drive、サンプル）

## バックアップはどれだけの期間、保持されますか
バックアップは 35 日間保持されます。35 日を過ぎたバックアップは自動で削除されます。

## 共有リンクの有効期限は何日ですか
共有リンクの既定の有効期限は 14 日です。管理者は 1 日から 90 日の範囲で変更できます。
DOC
cat >"$OUT/finance-only/executive-compensation-sample.md" <<'DOC'
# 役員報酬の改定方針（架空、財務部門のみ閲覧、サンプル）

役員報酬は年 1 回、4 月に改定します。
改定の基準額は、前年度の営業利益の 0.8 パーセントです（架空の数値）。
文書管理番号は ZETA-7741 です。
DOC
write_meta() {
  printf '{"metadataAttributes":{"access":"%s"}}\n' "$2" >"$1.metadata.json"
}
write_meta "$OUT/all-staff/travel-expense-policy.md" all-staff
write_meta "$OUT/all-staff/product-faq.md" all-staff
write_meta "$OUT/finance-only/executive-compensation-sample.md" finance-only
