#!/usr/bin/env bash
# Build the shareable static site: every notebooks/NN_*.py -> site/NN_*/ (runs in the
# browser via WebAssembly, no server needed) + site/index.html linking them.
# Host the site/ folder anywhere static (GitHub Pages, Netlify, the Rebolt website).
# Preview locally:  python -m http.server --directory site
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
rm -rf site && mkdir site
links=""
for nb in notebooks/[0-9][0-9]_*.py; do
  name=$(basename "$nb" .py)
  marimo export html-wasm "$nb" -o "site/$name" --mode run
  title=$(grep -m1 -o 'app_title="[^"]*"' "$nb" | sed 's/app_title="\(.*\)"/\1/')
  links+="<li><a href=\"$name/\">${title:-$name}</a></li>"
done
cat > site/index.html <<HTML
<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kalymnos climbing map: work in progress</title>
<style>body{font:16px/1.5 system-ui,sans-serif;max-width:44rem;margin:3rem auto;padding:0 1rem}</style>
</head><body>
<h1>Kalymnos climbing map: work in progress</h1>
<p>A volunteer map of crags, parking and approach paths on Kalymnos and Telendos for
<a href="https://reboltkalymnos.org/">Rebolt Kalymnos</a>. Each step opens as an interactive page
(the first load takes ~20 s while it starts up in your browser).</p>
<ol>$links</ol>
<p><small>Map data © OpenStreetMap contributors (ODbL). Draft, not for navigation.</small></p>
</body></html>
HTML
echo "site/ built: $(ls site | tr '\n' ' ')"
