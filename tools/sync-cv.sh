#!/usr/bin/env bash
# Copy the authoritative CV PDF into the site, unchanged, and report its checksum.
# The CV repository (~/Research/cv by default) is read-only from here: this script never writes to it.
set -euo pipefail
cd "$(dirname "$0")/.."
CV_DIR="${CV_DIR:-$HOME/Research/cv}"
src="$CV_DIR/main.pdf"
tex="$CV_DIR/main.tex"
[[ -f "$src" && -f "$tex" ]] || { echo "missing $src or $tex" >&2; exit 1; }
if [[ "$tex" -nt "$src" ]]; then
  echo "warning: $tex is newer than $src; rebuild the PDF in the CV repository first" >&2
fi
cp "$src" po-hung-yeh-cv.pdf
sha256sum po-hung-yeh-cv.pdf
echo "size: $(stat -c %s po-hung-yeh-cv.pdf) bytes (update the 'cv (pdf, N kB)' label in index.html if it changed)"
