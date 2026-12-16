#!/usr/bin/env bash
# One command to verify the whole workspace: lint, every test directory, the dashboard's tests (each in its own process, so same-named helpers never collide),
# and the generated documentation. Usage: tools/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."

uvx ruff check packages tests
status=0
total=0
for tests_dir in tests packages/*/tests; do
  [ -d "$tests_dir" ] || continue
  output=$(uv run python -m unittest discover -s "$tests_dir" -t "$tests_dir" 2>&1) || status=1
  echo "$tests_dir: $(echo "$output" | grep -E '^(Ran|OK|FAILED)' | tr '\n' ' ')"
  total=$((total + $(echo "$output" | sed -n 's/^Ran \([0-9]*\) tests.*/\1/p')))
done
echo "testes no total: $total"
# The dashboard's tests (node; needs `npm install` once in ../dashboard/), over a small consolidated base written here, so the
# tests that read a real base (and catch a screen table the dashboard does not know) run instead of skipping.
example_base="$(mktemp -d)"
trap 'rm -rf "$example_base"' EXIT
uv run python tools/base_de_exemplo.py "$example_base/consolidado.sqlite3"
painel_output=$(cd ../dashboard && CONSOLIDADO="$example_base/consolidado.sqlite3" npm test 2>&1) || status=1
echo "painel: $(echo "$painel_output" | grep -E '^ℹ (tests|pass|fail|skipped)' | tr '\n' ' ')"
uv run case-timeline-builder docs --check
exit $status
