#!/usr/bin/env bash
# Download vendor user-guide PDFs and count lines that match each search term.
# "Not documented" claims in docs/supportability-matrix.md rest on the 0 counts printed here.
# PDF text carries ligatures (fi, fl, ff), so a plain grep misses words such as "profile".
# The text is normalised first. Output: TSV on stdout, one row per (document, term).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CACHE="$ROOT/results/environment/doc-cache"
mkdir -p "$CACHE"

# name|url
DOCS=(
  "aws-ontap-user-guide|https://docs.aws.amazon.com/pdfs/fsx/latest/ONTAPGuide/ONTAPGuide.pdf"
  "aws-windows-user-guide|https://docs.aws.amazon.com/pdfs/fsx/latest/WindowsGuide/WindowsGuide.pdf"
  "netapp-manage-smb-with-cli|https://docs.netapp.com/us-en/ontap/pdfs/sidebar/Manage_SMB_with_the_CLI.pdf"
  "netapp-manage-smb-servers|https://docs.netapp.com/us-en/ontap/pdfs/sidebar/Manage_SMB_servers.pdf"
  "netapp-smb-server-support|https://docs.netapp.com/us-en/ontap/pdfs/sidebar/SMB_server_support.pdf"
  "netapp-deploy-smb-services|https://docs.netapp.com/us-en/ontap/pdfs/sidebar/Deploy_SMB_server_based_services.pdf"
  "netapp-hyperv-sql-over-smb|https://docs.netapp.com/us-en/ontap/pdfs/sidebar/SMB_configuration_for_Microsoft_Hyper_V_and_SQL_Server.pdf"
)

# label|extended regex (case-insensitive)
TERMS=(
  "FSLogix|fslogix"
  "profile container|profile container"
  "continuously available|continuously[ -]available"
  "persistent handle|persistent handle"
  "Outlook|outlook"
  "Citrix|citrix"
  "VDI|\\bVDI\\b"
  "DFS namespace or replication|DFS[ -]?N\\b|DFS namespace|DFS[ -]?R\\b|DFS replication|namespace root"
  "Multichannel|multichannel"
  "Witness|witness"
  "SMB signing|smb signing|signing required|is-signing-required"
  "RC4|\\bRC4\\b"
  "SupportedEncryptionTypes|SupportedEncryptionTypes"
  "roaming profile|roaming profile"
)

printf 'document\tsha256\tterm\tmatching_lines\n'
for d in "${DOCS[@]}"; do
  name="${d%%|*}"; url="${d#*|}"
  pdf="$CACHE/$name.pdf"; txt="$CACHE/$name.txt"
  [ -s "$pdf" ] || curl -sSL -o "$pdf" "$url"
  if ! file "$pdf" | grep -q 'PDF document'; then
    printf '%s\t-\tDOWNLOAD-FAILED\t-\n' "$name"; continue
  fi
  pdftotext -layout "$pdf" - | sed -e 's/ﬁ/fi/g' -e 's/ﬂ/fl/g' -e 's/ﬀ/ff/g' -e 's/ﬃ/ffi/g' -e 's/ﬄ/ffl/g' > "$txt"
  sum="$(shasum -a 256 "$pdf" | cut -c1-12)"
  for t in "${TERMS[@]}"; do
    label="${t%%|*}"; re="${t#*|}"
    n="$(grep -ciE -- "$re" "$txt" || true)"
    printf '%s\t%s\t%s\t%s\n' "$name" "$sum" "$label" "$n"
  done
done
