#!/usr/bin/env bash
# Refaz o que o painel lê a partir do que já foi coletado: builder -> base consolidada (com as tabelas tela_*) -> ficha.md de cada processo.
# Leituras por documento já importadas (ai-reading import-readings) entram no consolidado; nenhuma é feita aqui.
# O painel lê a base consolidada onde ela está ([consolidacao] base no config.toml): não há cópia a publicar.
# Nunca coleta: ir ao portal (collect, discover) é decisão à parte, com orçamento próprio.
# Uso: tools/atualizar_painel.sh            (CONFIG=outro.toml tools/atualizar_painel.sh para um ensaio)
set -euo pipefail
cd "$(dirname "$0")/.."
config="${CONFIG:-config.toml}"
uv run timeline-builder build --config "$config"
uv run consolidation --config "$config" build
uv run consolidation --config "$config" fichas
