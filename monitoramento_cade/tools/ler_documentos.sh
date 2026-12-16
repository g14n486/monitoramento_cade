#!/usr/bin/env bash
# Leitura por documento, na ordem que o método exige (docs/leitura_por_documento.md):
#   1. as peças-âncora (as que a lei obriga: edital, parecer da SG, decisão…) são exportadas, lidas e importadas;
#   2. só então o restante é exportado, porque o escopo dele (rito sumário, arquivamento de PP) vem dos atos verificados da etapa 1;
#   3. a base consolidada e o ficha.md de cada processo são refeitos.
# Sem --executar, só mostra o que seria lido e quantas chamadas faltam (sem custo). Com --executar, chama o modelo pelo CLI do Claude Code,
# na assinatura de quem roda: é custo e envio de texto a um serviço externo. Parar no meio (limite diário) não perde nada: rodar de novo
# retoma, porque uma pasta já lida nunca volta ao modelo. Nunca coleta, e atualizar_painel.sh nunca chama este script.
# Uso: tools/ler_documentos.sh [--executar] [NÚMERO DO PROCESSO]     (CONFIG=outro.toml para um ensaio; PACOTES=pasta dos JSONL, padrão var/ai)
set -euo pipefail
cd "$(dirname "$0")/.."
config="${CONFIG:-config.toml}"
run=0
if [[ "${1:-}" == "--executar" ]]; then run=1; shift; fi
processo=("$@")
pacotes="${PACOTES:-var/ai}"
mkdir -p "$pacotes"

for etapa in ancoras restante; do
  arquivo="$pacotes/leituras-$etapa.jsonl"
  uv run case-timeline-ai-filler plan-readings --config "$config" --etapa "$etapa" "${processo[@]}"
  uv run case-timeline-ai-filler export-readings --config "$config" --etapa "$etapa" --output "$arquivo" "${processo[@]}"
  uv run case-timeline-ai-runner pending --config "$config" --packs "$arquivo" --answers "$arquivo.respostas"
  if [[ "$run" -eq 0 ]]; then
    echo "Sem --executar: nada foi enviado ao modelo. A etapa restante depende da importação das âncoras e não é mostrada." >&2
    exit 0
  fi
  uv run case-timeline-ai-runner run --config "$config" --packs "$arquivo" --answers "$arquivo.respostas"
  uv run case-timeline-ai-filler import-readings --config "$config"
done

uv run case-consolidation --config "$config" build
uv run case-consolidation --config "$config" fichas
