#!/usr/bin/env bash
# Coleta, um a um, os processos de tools/reference_cases.txt (um de cada tipo de processo).
# Uso: tools/collect_reference_cases.sh [--revisit]
# Segue para o próximo processo se um falhar e lista no final os que falharam.
set -u
cd "$(dirname "$0")/.."
failed=()
while IFS=';' read -r number description; do
    number="$(echo "$number" | xargs)"
    case "$number" in ''|'#'*) continue ;; esac
    echo ">> $number ($(echo "$description" | xargs))"
    uv run sei-collector collect "$number" "$@" || failed+=("$number")
done < tools/reference_cases.txt
if [ "${#failed[@]}" -gt 0 ]; then
    echo "Falharam: ${failed[*]}" >&2
    exit 1
fi
