# Documentação

| Documento | Conteúdo |
|---|---|
| [methodology.md](methodology.md) | **comece aqui**: etapas, princípios de evidência, como se evita overfitting, como mudar o sistema, roteiro de uso e glossário |
| [architecture.md](architecture.md) | pacotes, fluxo de uma execução, fronteiras, convenções de cache/log/erro e como acrescentar uma fonte |
| [data_model.md](data_model.md) | tabelas reais da base, chaves naturais, `first_seen_at`, mapeamento para a proposta e consultas de exemplo |
| [dashboard_data_model.md](dashboard_data_model.md) | o que o painel precisa, de onde vem cada dado, o que ainda é lacuna; tabela-resumo e views `v_dash_*` |
| [plano_evolucao.md](plano_evolucao.md) | diagnóstico do modelo de dados, o que já foi feito, o que foi adiado e os próximos passos |
| [resumo_jurisprudencia_ia.md](resumo_jurisprudencia_ia.md) | resumo: indícios de jurisprudência (citações, notas de rodapé, dossiês), integração do modelo mais barato e o resultado da execução na base |
| [case-timeline-ai-filler/README.md](case-timeline-ai-filler/README.md) | segunda etapa: pacotes de contexto por documento para as linhas sem regra, conferência das respostas e promoção confirmada por pessoa |
| [case-timeline-builder/README.md](case-timeline-builder/README.md) | linha do tempo documental: variáveis que mudam no tempo, preenchidas a partir de documentos específicos (gatilhos, premissas, variáveis, decisões D-01…) |
| [sei_portal.md](sei_portal.md) | como a Pesquisa Pública do SEI se comporta (verificado em dez/2026) e o que ainda não tem amostra |

Visão do produto final (etapas de triagem, texto, LLM, RAG): `proposta_de_arquitetura_pipeline_cade.md` (mantido fora deste repositório).
Este repositório implementa a **etapa 0** daquela proposta (coleta determinística) e a base sobre a qual as demais etapas vão operar.
