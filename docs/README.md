# Documentação

| Documento | Conteúdo |
|---|---|
| [architecture.md](architecture.md) | pacotes, fluxo de uma execução, fronteiras, convenções de cache/log/erro e como acrescentar uma fonte |
| [data_model.md](data_model.md) | tabelas reais da base, chaves naturais, `first_seen_at`, mapeamento para a proposta e consultas de exemplo |
| [sei_portal.md](sei_portal.md) | como a Pesquisa Pública do SEI se comporta (verificado em dez/2026) e o que ainda não tem amostra |

Visão do produto final (etapas de triagem, texto, LLM, RAG): [`../proposta_de_arquitetura_pipeline_cade.md`](../proposta_de_arquitetura_pipeline_cade.md).
Este repositório implementa a **etapa 0** daquela proposta (coleta determinística) e a base sobre a qual as demais etapas vão operar.
