#!/usr/bin/env bash
# Re-runs the 2026-11-28 provenance check of cards 1, 2 and 10 against the local copies of their cited sources.
# (Cards 1, 2 and 10 here are cards 1, 2 and 21 in the 2026-11-29 numbering; the labels below keep the record's.)
# The copies are not committed (see the record for addresses and checksums). The script reads them from
# provenance/sources/2026-11-28/ next to it (git-ignored), or from the folder named by PROVENANCE_SOURCES.
# Needs: sha256sum (GNU coreutils), pdftotext (poppler), rg (ripgrep). Prints one line per search: the number of
# matching lines. Zero everywhere except the "control" searches means the card's numbers are not in that source.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
src="${PROVENANCE_SOURCES:-$here/sources/2026-11-28}"
if [ ! -f "$src/SHA256SUMS" ]; then
  echo "no source copies in $src: download them as the record lists, or set PROVENANCE_SOURCES" >&2
  exit 2
fi
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "== checksums"
(cd "$src" && sha256sum -c SHA256SUMS)

pdftotext -layout "$src/mit-15-053-lec6.pdf" "$tmp/lec6.txt"
pdftotext -layout "$src/ntnu-pk8207-preventive-maintenance.pdf" "$tmp/ntnu.txt"
pdftotext -layout "$src/mit-6-262-gallager-textbook.pdf" "$tmp/book.txt"
sed -e 's/<[^>]*>/ /g' -e "s/&#39;/'/g" -e 's/&quot;/"/g' -e 's/&lt;/</g' -e 's/&gt;/>/g' -e 's/&nbsp;/ /g' \
  -e 's/&amp;/\&/g' "$src/kantor-cbe30338-05.04-gasoline-blending.html" > "$tmp/kantor.txt"

count() { # label, file, pattern
  printf '%-64s %s\n' "$1" "$(rg -c -e "$3" "$2" || echo 0)"
}

echo "== card 1 vs MIT 15.053 lecture 6 (CC BY-NC-SA)"
count "control: the lecture's own LP (Max 1.2 A + .8 B ...)" "$tmp/lec6.txt" 'Max\s+1\.2 A'
count "card objective 40/30/50 on one line" "$tmp/lec6.txt" '\b40\b.*\b30\b.*\b50\b'
count "card capacities 100/80/90 on one line" "$tmp/lec6.txt" '\b100\b.*\b80\b.*\b90\b'
count "card rows 2A+B+3C, A+2B+2C, 3A+B+C" "$tmp/lec6.txt" '2\s*A\s*\+\s*B\s*\+\s*3\s*C|A\s*\+\s*2\s*B\s*\+\s*2\s*C|3\s*A\s*\+\s*B\s*\+\s*C'
count "card hours table rows 2 1 3 / 1 2 2 / 3 1 1" "$tmp/lec6.txt" '^\s*2\s+1\s+3\s*$|^\s*1\s+2\s+2\s*$|^\s*3\s+1\s+1\s*$'

echo "== card 2 vs Kantor CBE 30338 5.4 Gasoline Blending (CC BY-NC-ND)"
count "control: the page's own stream data (Reformate ... RON 100.0)" "$tmp/kantor.txt" "'Reformate'\s*:\s*\{\s*'RON'\s*:\s*100\.0"
count "card impurity fractions 0.05 / 0.01 / 0.04 together" "$tmp/kantor.txt" '0?\.05\b.*0?\.01\b.*0?\.04\b'
count "card content fractions 0.20 / 0.60 / 0.40 together" "$tmp/kantor.txt" '0?\.20?\b.*0?\.60?\b.*0?\.40?\b'
count "card spec: 40 % content and 2.5 % impurity" "$tmp/kantor.txt" '\b40\s*%.*2\.5\s*%|2\.5\s*%.*\b40\s*%'

echo "== card 10 vs NTNU PK8207 notes (no licence stated) and MIT 6.262 textbook (CC BY-NC-SA)"
count "control: NTNU notes mention cost per unit time" "$tmp/ntnu.txt" 'cost per unit time'
count "control: textbook Example 3.5.1" "$tmp/book.txt" 'Example 3\.5\.1'
for f in ntnu book; do
  count "card row .80 .15 (state 1)        in $f" "$tmp/$f.txt" '0?\.80?\s+0?\.15\b'
  count "card row .70 .20 (state 2)        in $f" "$tmp/$f.txt" '0?\.70?\s+0?\.20?\b'
  count "card row .65 .25 (state 3)        in $f" "$tmp/$f.txt" '0?\.65\s+0?\.25\b'
  count "card row .60 .40 (state 4)        in $f" "$tmp/$f.txt" '0?\.60?\s+0?\.40?\b'
done
