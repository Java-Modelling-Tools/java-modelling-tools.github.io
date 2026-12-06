#!/usr/bin/env bash
# Rebuilds the HTML manual (static/manual/) from the LaTeX source.
#
#   tools/manual/update-manual.sh [--no-pull] [--allow-missing] [--pdf FILE] [SOURCE_DIR]
#
# SOURCE_DIR   the manual's LaTeX folder (default: ../jmt-manual, a clone of the Overleaf project)
# --no-pull    do not run `git pull` in SOURCE_DIR first
# --allow-missing  publish even if some figures could not be converted (they are left out)
# --pdf FILE   also copy this PDF (downloaded from Overleaf) to static/papers/JMT_users_Manual.pdf
#
# Needs: pandoc, python3 with PyMuPDF (pip install pymupdf), and Ghostscript (gs) for the EPS figures.
# It does not commit or push: look at `git status`, then commit and open a pull request.
# Set PYTHON to use another interpreter, and MANUAL_OUT to build somewhere else (for a trial).
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
site="$(cd "$here/../.." && pwd)"
pull=1; allow=0; pdf=""; src=""
while [ $# -gt 0 ]; do
  case "$1" in
    --no-pull) pull=0 ;;
    --allow-missing) allow=1 ;;
    --pdf) pdf="${2:?--pdf needs a file}"; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    -*) echo "unknown option $1" >&2; exit 1 ;;
    *) src="$1" ;;
  esac
  shift
done
src="$(cd "${src:-$site/../jmt-manual}" 2>/dev/null && pwd)" || { echo "manual source folder not found" >&2; exit 1; }
py="${PYTHON:-python3}"
out="${MANUAL_OUT:-$site/static/manual}"

missing=""
command -v pandoc >/dev/null || missing="$missing pandoc"
"$py" -c "import fitz" 2>/dev/null || missing="$missing PyMuPDF(pip install pymupdf)"
command -v gs >/dev/null || { [ "$allow" = 1 ] || missing="$missing ghostscript(gs; or use --allow-missing)"; }
[ -z "$missing" ] || { echo "missing:$missing" >&2; exit 1; }
[ -f "$src/main.tex" ] || { echo "$src has no main.tex" >&2; exit 1; }

if [ "$pull" = 1 ]; then
  git -C "$src" pull --ff-only
fi

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
rc=0
"$py" "$here/build.py" "$src" "$tmp/manual" || rc=$?
if [ "$rc" = 0 ] || { [ "$rc" = 2 ] && [ "$allow" = 1 ]; }; then
  rm -rf "$out"; mkdir -p "$(dirname "$out")"; mv "$tmp/manual" "$out"
  echo "built $out"
else
  echo "build failed (exit $rc); $out was not changed" >&2
  exit "$rc"
fi

if [ -n "$pdf" ]; then
  cp "$pdf" "$site/static/papers/JMT_users_Manual.pdf"
  echo "copied the PDF"
fi
echo
echo "Next: git -C $site status; review, commit and open a pull request. Merging to main deploys the site."
