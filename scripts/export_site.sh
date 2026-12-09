#!/usr/bin/env bash
# Build the shareable static site: notebooks/map.py -> site/ (one page that runs in the
# browser via WebAssembly, no server needed; first load takes ~20 s).
# Host the site/ folder anywhere static (GitHub Pages, Netlify, the Rebolt website).
# Preview locally:  python -m http.server --directory site
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
rm -rf site
marimo export html-wasm notebooks/map.py -o site --mode run
rm -f site/CLAUDE.md  # marimo template for its AI assistant; not part of the page
