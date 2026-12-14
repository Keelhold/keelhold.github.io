#!/bin/sh
# Offline quality check for the site. Run from anywhere: tools/check.sh
# Needs: html-validate, pa11y (npm), lychee, vale, codespell (brew). Exits non-zero if any check fails.
set -u
cd "$(dirname "$0")/.."
pages=$(find . -name '*.html' -not -path './node_modules/*' -not -path './.git/*' | sort)
fail=0
step() { printf '\n== %s\n' "$1"; }
step "html-validate"; html-validate --config tools/htmlvalidate.json $pages || fail=1
step "lychee (local links and #fragments only, offline)"; lychee --offline --include-fragments --index-files index.html --root-dir "$(pwd)" --no-progress $pages || fail=1
step "codespell"; codespell --skip='*.woff2,*.png,*.webp,*.ico,*.svg,*.json' $pages robots.txt sitemap.xml || fail=1
step "vale (generated-sounding phrases, em dashes, British spelling)"; vale --config tools/vale.ini $pages || fail=1
step "no inline scripts or styles (JSON-LD data blocks allowed)"
if grep -n -E '<style|style="|<script>|<script [^>]*>[^<]|on(click|load)=' $pages | grep -v 'application/ld+json'; then fail=1; else echo ok; fi
if command -v pa11y >/dev/null; then
  step "pa11y (WCAG 2 AA)"
  python3 -m http.server 8971 --bind 127.0.0.1 >/dev/null 2>&1 & srv=$!; sleep 1
  for p in $pages; do u=${p#.}; u=${u%index.html}; pa11y --standard WCAG2AA "http://127.0.0.1:8971$u" || fail=1; done
  kill $srv
fi
step "result"; [ $fail -eq 0 ] && echo PASS || echo FAIL
exit $fail
