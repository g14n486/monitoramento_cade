[Documentação](README.md) › Custos e tempos de processamento

# Custos e tempos de processamento

Medido em 10/12/2026 na base real: 10 processos, 1.810 peças listadas e 1.443 baixadas. As estimativas no fim projetam esses números. **O que é medido e o que é estimado está marcado em cada linha.** Os custos de IA são o equivalente em preço de API que o CLI do Claude Code informa; não são cobrança.

## O que foi medido

| Etapa | Medida | Fonte |
|---|---|---|
| Coleta, sessão descansada | 3,2 s por peça (235 peças em 12,7 min; 117 em 6,3 min; 65 em 3,6 min) | `collection_runs` |
| Coleta, bloqueio | o portal bloqueou depois de ~260 peças em ~50 min; um descanso de 30 min não bastou | [sei_portal.md](sei_portal.md#volume-e-bloqueio) |
| Coleta, orçamento atual | 100 requisições **ou** 100 MiB por sessão, depois 90 min de descanso; 5 s entre requisições | `config.toml` |
| Tamanho das peças | 2,4 GB para 1.443 arquivos (1,7 MB em média) | `var/data/sei/documents` |
| Extração de texto | ~20 ms por PDF, ~3 ms por HTML; tudo de novo em ~16 s; 0 s com o texto guardado | perfil do build |
| Texto guardado | 47 MB (2.071 arquivos, ~23 KB cada) | `var/cache/text` na medição; hoje `var/data/textos` |
| Build por regra | 8,4 a 10,7 s para 10 processos (~0,85 a 1,1 s por processo, conforme a carga da máquina) | perfil, 10/12/2026 |
| Consolidado | 0,35 s; 2,6 MB | [estagios_da_base.md](estagios_da_base.md) |
| Banco de processamento | 8,6 MB | `var/data/cade.sqlite3` |
| IA (Haiku, 3 chamadas simultâneas) | 313 pacotes em 668,7 s (2,1 s por pacote no relógio, ~6,4 s por chamada); US$ 0,30 no total, **US$ 0,00096 por pacote** | `var/ai/todos.answers.jsonl.runner.json` |
| IA, tokens por pacote | ~2.400 de cache criado (instruções do CLI, repetidas a cada chamada), ~1.090 lidos do cache, **~920 de saída** (a justificativa em texto livre) | idem |
| IA, rendimento | 204 válidas, 108 sem resposta, 1 rejeitada (65%) | `import-answers` |
| Pacotes por processo | 52 em média (313 para 6 processos: rito, complexidade, representadas, jurisprudência) | `export-packs` |

## Onde está o custo de cada etapa

- **A coleta domina tudo.** Não por processamento: pelo limite do portal. Com peças de 1,7 MB, 100 MiB dão ~59 peças por sessão (~3 min de coleta), seguidas de 90 min parados. São **~38 peças por hora, ~900 por dia**. É uma estimativa feita a partir do orçamento; o limite real do portal não é conhecido.
- **O texto custa pouco e só uma vez**, se for guardado. Ver o plano em [plano_incremental_e_relacoes.md](plano_incremental_e_relacoes.md).
- **O build é barato por processo** e refaz só o processo cujas entradas mudaram; uma regra, o dicionário ou o código novos refazem todos.
- **Na IA, a saída é a maior parte do custo.** A justificativa livre gera ~920 tokens por resposta. As perguntas de lacuna (opções fechadas, JSON curto) devem custar bem menos, mas isso ainda não foi medido.

## Estimativas

Hipóteses: **181 peças por processo** (média dos 10; desde 10/12/2026 a coleta baixa todas, sem pular tipos), 52 pacotes de IA por processo nas perguntas atuais, custo e tempo por pacote iguais aos medidos com Haiku.

| | 100 processos | 1.000 processos | Observação |
|---|---|---|---|
| Peças | 18 mil | 181 mil | |
| Coleta (primeira vez) | ~20 dias | ~200 dias | limite do portal; só cai se o portal aceitar mais volume |
| Disco das peças | ~30 GB | ~300 GB | tamanho médio de 1,7 MB; ofícios e e-mails são menores, então é um teto |
| Extração de texto (uma vez) | ~4 min | ~36 min | medido: 1.415 peças em 17 s |
| Texto e posições (`extract`, uma vez) | ~25 min | ~4 h | medido em 10/12/2026: 1.407 peças em 2 min (texto de 444 peças nunca lidas e posições de 697 PDFs); de novo, 2,6 s |
| Disco do texto e das posições | ~1 GB | ~10 GB | medido: 77 MiB para 1.407 peças, 51 MiB delas de posições |
| Build completo | ~1,7 min | ~17 min | |
| Build incremental | segundos | segundos | só os processos que mudaram; medido: 0,4 s para 10 processos sem mudança (9,9 s o completo) |
| IA, perguntas atuais | ~5,2 mil pacotes, ~US$ 5, ~3 h | ~52 mil pacotes, ~US$ 50, ~31 h | Haiku, 3 simultâneas |
| IA, relação do documento citado | ~3,5 mil pacotes, ~US$ 3,4, ~2 h | ~35 mil, ~US$ 34, ~21 h | teto: com a base maior, mais citações se resolvem sem IA (abaixo) |

**Acompanhamento depois da base histórica.** O custo diário é proporcional ao que entra, não ao tamanho da base:
- uma consulta à página de cada processo ativo, espaçada pela atividade (plano, passo 1);
- as peças novas, a ~38 por hora;
- o texto e o build só delas;
- a IA só nos pacotes novos.

Com 50 peças novas por dia, isso dá ~1,5 h de coleta e menos de 1 min do resto.

## Citações de documento SEI: o que já se resolve sem IA

Dos 684 pares (processo, documento citado) da base:
- **336 (49%)** citam uma peça do **próprio processo**. A relação já se sabe, e também o tipo de peça.
- **348** citam documentos fora da base. Só estes precisam de leitura do contexto.

À medida que a base cresce, parte desses 348 passa a ser peça de outro processo coletado, e a relação com o caso sai do cruzamento, sem modelo.
