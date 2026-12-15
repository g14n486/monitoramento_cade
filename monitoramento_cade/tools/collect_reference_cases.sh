#!/usr/bin/env bash
# Coleta, um a um e com pausa entre eles, os processos de tools/reference_cases.txt (um de cada tipo).
# Uso: PAUSE_SECONDS=90 tools/collect_reference_cases.sh [--revisit]
# Para no primeiro desafio de acesso: insistir só prolonga o bloqueio. Depois de olhar a página guardada em
# var/cache/sei/challenges/ e de a fonte liberar, rode `uv run sei-collector resume-source` e este script de novo
# (o que já foi coletado vem do cache e não vai à rede).
set -u
cd "$(dirname "$0")/.."
database="var/data/cade.sqlite3"
pause="${PAUSE_SECONDS:-60}"
failed=()
first=1

suspension_reason() {
    sqlite3 "$database" "SELECT suspended_reason FROM source_controls WHERE source_name = 'sei'" 2>/dev/null
}

# A suspensão só sai com `resume-source`: sem isso, nenhum processo novo iria à rede.
reason="$(suspension_reason)"
if [ -n "$reason" ]; then
    echo "A fonte SEI já está suspensa: $reason" >&2
    echo "Abra o portal no navegador; se a pesquisa funcionar sem CAPTCHA, rode 'uv run sei-collector resume-source' e este script de novo." >&2
    exit 2
fi
while IFS=';' read -r number description; do
    number="$(echo "$number" | xargs)"
    case "$number" in ''|'#'*) continue ;; esac
    [ "$first" -eq 0 ] && sleep "$pause"
    first=0
    echo ">> $number ($(echo "$description" | xargs))"
    uv run sei-collector collect "$number" "$@" || failed+=("$number")
    reason="$(suspension_reason)"
    if [ -n "$reason" ]; then
        echo "Fonte suspensa durante $number: $reason" >&2
        echo "Parei em $number; os seguintes não foram tentados." >&2
        exit 2
    fi
done < tools/reference_cases.txt
if [ "${#failed[@]}" -gt 0 ]; then
    echo "Falharam: ${failed[*]}" >&2
    exit 1
fi
