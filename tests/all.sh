#!/bin/sh
# Runs every test and fails if one does: sh tests/all.sh
# Needs Python, Playwright (or uv, which fetches it) and Chrome. CHANNEL=chromium uses Playwright's own browser.
cd "$(dirname "$0")/.." || exit 1
if python3 -c 'import playwright' 2>/dev/null; then run=python3; else run='uv run -q --no-project --with playwright python'; fi
log=$(mktemp -d); export log run PYTHONDONTWRITEBYTECODE=1
trap 'rm -rf "$log"' EXIT
python3 -m unittest discover -s tests || touch "$log/failed"
# A browser test prints ok and FAIL lines, and at last a list of ERRORS.
printf '%s\n' logic sync swipe filters search install admin people app look | xargs -P "${JOBS:-4}" -I{} sh -c '
  $run tests/browser/{}.py > "$log/{}" 2>&1; code=$?
  if [ $code = 0 ] && grep -q "^ERRORS \[\]" "$log/{}" && ! grep -q "^FAIL" "$log/{}"; then echo "{}: $(grep -c ^ok "$log/{}") ok"
  else touch "$log/failed"; echo "{}: FAILED"; grep -v "^ok" "$log/{}" | tail -40; fi'
if [ -e "$log/failed" ]; then echo "Something failed."; exit 1; fi
echo "All is well."
