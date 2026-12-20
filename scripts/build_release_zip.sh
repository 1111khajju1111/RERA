#!/usr/bin/env bash
# Build a clean distribution ZIP from committed files only (no .git, no caches, no .env, no build output).
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:-../csp-main-final.zip}"
git diff --quiet && git diff --cached --quiet || { echo "Commit your changes first." >&2; exit 1; }
git archive --format=zip --prefix=csp-main/ -o "$out" HEAD
# safety checks
if unzip -l "$out" | grep -E '(^|/)\.git/|__pycache__|\.pyc$|(^|/)\.env$|node_modules/|\.next/|test-results/|tsbuildinfo' ; then
  echo "Unexpected files in archive" >&2; exit 1
fi
echo "Wrote $out ($(unzip -l "$out" | tail -1 | awk '{print $2}') files)"
