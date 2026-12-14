<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

[Documentação](../README.md) › [case-timeline-builder](README.md) › Verificações por tipo de caso

# Verificações por tipo de caso

Do geral para o específico: o que vale para todo caso, depois para todo AC, depois para o AC em cada estágio do rito. Cada nível herda o de cima; só se lista aqui o que o nível acrescenta. Um AC já provado ordinário não é procurado por uma conversão para ordinário.

Onde se declara: cada regra de texto diz `perfis` e `rito_vigente` em [sinais_de_texto.csv](../../packages/case-timeline-builder/src/case_timeline_builder/events/sinais_de_texto.csv) (amostras em [amostras_de_sinais.csv](../../packages/case-timeline-builder/src/case_timeline_builder/events/amostras_de_sinais.csv)); cada variável diz os perfis em [variables.md](variables.md); os níveis estão em [domain/check_levels.py](../../packages/case-timeline-builder/src/case_timeline_builder/domain/check_levels.py). O estágio do rito vem dos documentos **anteriores** ao que se lê (adoção ou conversão), nunca do tipo cadastral, que é lido na coleta.

## Índice

- [Geral: todo caso](#geral)
  - [Ato de concentração (AC)](#ac)
    - [AC sem rito provado](#ac_sem_rito)
    - [AC sumário](#ac_sumario)
    - [AC ordinário](#ac_ordinario)
  - [Conduta (PP, IA, PA)](#conduta)
  - [APAC e consulta](#outros)
- [Infraestrutura (não depende do tipo de caso)](#infraestrutura)

<a id="geral"></a>
## Geral: todo caso

Tipo cadastral, títulos e andamentos, partes, advogados, consultorias, valores extraídos e a conferência do contexto. Vale para qualquer tipo de caso, inclusive o de tipo desconhecido.

- Gatilhos de título, andamento e tipo cadastral: [triggers.md](triggers.md) e [events.md](events.md)
- Valores extraídos e busca de participações: [extraction.md](extraction.md); o que cada perfil lê: [leitura_por_perfil.csv](../../packages/case-timeline-builder/src/case_timeline_builder/extraction/leitura_por_perfil.csv)
- Conferência automática do contexto: `contexto.processo_no_trecho` e `contexto.outra_empresa_no_trecho` ([README](README.md#conferência-automática-do-contexto-checkscontext_checkspy))

| Regra de texto | Evento | Lê em | Status | Por quê |
|---|---|---|---|---|
| [`transito_em_julgado.certidao`](events.md#eventos-lidos-do-texto-dos-documentos) | `transito_em_julgado` | `certidao` | observado | Certidão de título genérico que certifica o trânsito em julgado do próprio processo (a de título específico é lida pelo título). |
| [`resultado.plenario_aprovacao_acc`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_tribunal` | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: aprovação condicionada a Acordo em Controle de Concentrações. |
| [`resultado.plenario_condenacao`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_tribunal` | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: condenação (de ao menos um representado; o resultado por parte exige ler o resto do campo). |
| [`resultado.plenario_tcc_homologado`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_tribunal` | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: homologação do Termo de Compromisso de Cessação. |
| [`resultado.plenario_embargos`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_tribunal` | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: embargos de declaração conhecidos e julgados (provimento ou não fica no trecho). |
| [`resultado.plenario_sem_decisao`](events.md#eventos-lidos-do-texto-dos-documentos) | `sessao_sem_decisao` | `certidao_julgamento` | observado | A certidão registra a sessão sem decisão (pedido de vista ou adiamento): o título sozinho não prova julgamento. |

Variáveis: [`classe_processual`](variables.md#variáveis), [`natureza`](variables.md#variáveis), [`advogados_e_escritorios`](variables.md#variáveis), [`consultorias_economicas`](variables.md#variáveis), [`terceiros_interessados`](variables.md#variáveis), [`diligencias`](variables.md#variáveis), [`reunioes`](variables.md#variáveis), [`resultado`](variables.md#variáveis), [`partes_interessadas`](variables.md#variáveis), [`situacao_de_tramitacao`](variables.md#variáveis), [`processos_vinculados`](variables.md#variáveis), [`acesso_restrito`](variables.md#variáveis), [`conclusao_e_reabertura_na_unidade`](variables.md#variáveis), [`acessos_externos`](variables.md#variáveis), [`protocolantes_externos`](variables.md#variáveis), [`documentos_cancelados`](variables.md#variáveis), [`publicacoes_oficiais`](variables.md#variáveis).

Provado por: [`GeneralTextRuleTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py), [`ChronologyFromTitlesTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py), [`StateAsOfTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py), [`test_case_timeline_trigger_registry`](../../packages/case-timeline-builder/tests/test_case_timeline_trigger_registry.py), [`test_case_timeline_text_rule_catalog`](../../packages/case-timeline-builder/tests/test_case_timeline_text_rule_catalog.py), [`test_case_timeline_reading_scope`](../../packages/case-timeline-builder/tests/test_case_timeline_reading_scope.py), [`test_case_timeline_extraction`](../../packages/case-timeline-builder/tests/test_case_timeline_extraction.py), [`test_case_timeline_party_roles`](../../packages/case-timeline-builder/tests/test_case_timeline_party_roles.py), [`test_case_timeline_party_companies`](../../packages/case-timeline-builder/tests/test_case_timeline_party_companies.py), [`test_case_timeline_author_roles`](../../packages/case-timeline-builder/tests/test_case_timeline_author_roles.py), [`test_document_signatures`](../../packages/case-timeline-builder/tests/test_document_signatures.py), [`test_stored_vocabulary`](../../packages/case-timeline-builder/tests/test_stored_vocabulary.py), [`test_decision_outcomes`](../../packages/case-timeline-builder/tests/test_decision_outcomes.py), [`test_case_timeline_relations`](../../packages/case-timeline-builder/tests/test_case_timeline_relations.py), [`test_mention_candidates`](../../packages/case-timeline-builder/tests/test_mention_candidates.py), [`test_case_timeline_dictionaries`](../../packages/case-timeline-builder/tests/test_case_timeline_dictionaries.py), [`test_case_timeline_mentions`](../../packages/case-timeline-builder/tests/test_case_timeline_mentions.py), [`test_case_timeline_citations`](../../packages/case-timeline-builder/tests/test_case_timeline_citations.py), [`test_case_timeline_citation_mentions`](../../packages/case-timeline-builder/tests/test_case_timeline_citation_mentions.py), [`test_case_timeline_topic_passages`](../../packages/case-timeline-builder/tests/test_case_timeline_topic_passages.py), [`test_case_timeline_sectors`](../../packages/case-timeline-builder/tests/test_case_timeline_sectors.py), [`test_case_timeline_entry_builder`](../../packages/case-timeline-builder/tests/test_case_timeline_entry_builder.py), [`test_case_timeline_state_intervals`](../../packages/case-timeline-builder/tests/test_case_timeline_state_intervals.py), [`test_case_timeline_summary`](../../packages/case-timeline-builder/tests/test_case_timeline_summary.py), [`test_case_timeline_context_checks`](../../packages/case-timeline-builder/tests/test_case_timeline_context_checks.py), [`test_format_checks`](../../packages/case-timeline-builder/tests/test_format_checks.py), [`test_case_timeline_real_cases`](../../packages/case-timeline-builder/tests/test_case_timeline_real_cases.py)

<a id="ac"></a>
## Ato de concentração (AC)

Rito pedido pelas requerentes e adotado pela SG ou pelo Tribunal, complexidade. Um caso de tipo desconhecido também passa por estas verificações: nada é descartado.

Herda tudo de [Geral: todo caso](#geral).

| Regra de texto | Evento | Lê em | Status | Por quê |
|---|---|---|---|---|
| [`rito_pedido.frase`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_pedido` | `formulario_notificacao`, `notificacao` | observado | As requerentes dizem em que rito a operação deve correr; é pedido, não decisão. |
| [`rito_pedido.recibo`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_pedido` | `recibo_notificacao` | observado | O recibo da notificação traz a hipótese de procedimento sumário que a parte invocou. |
| [`rito_adotado.ementa`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_adotado` | `parecer`, `despacho_sg`, `despacho_decisorio`, `nota_tecnica`, `voto`, `relatorio` | observado | A ementa do parecer, do relatório ou do voto diz o rito em que o caso foi analisado. |
| [`rito_adotado.frase`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_adotado` | `parecer`, `despacho_sg`, `despacho_decisorio`, `nota_tecnica`, `voto`, `relatorio` | observado | A SG ou o Tribunal diz em que rito o caso é aprovado, analisado ou julgado. |
| [`complexidade.declaracao`](events.md#eventos-lidos-do-texto-dos-documentos) | `complexidade_declarada` | `despacho_sg`, `despacho_decisorio` | observado | Despacho da SG que declara o caso complexo; o próprio despacho, não a citação dele em outra peça. |
| [`resultado.sg_aprovacao_sem_restricoes`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_superintendencia_geral` | `despacho_sg`, `despacho_decisorio` | observado | Dispositivo do despacho da SG que aprova o AC sem restrições (fórmula "Decido pela aprovação, sem restrições. Publique-se."). |
| [`resultado.sg_impugnacao`](events.md#eventos-lidos-do-texto-dos-documentos) | `decisao_superintendencia_geral` | `despacho_sg`, `despacho_decisorio` | observado | A SG não aprova: impugna o AC perante o Tribunal, que decide depois. |

Variáveis: [`rito`](variables.md#variáveis), [`complexidade`](variables.md#variáveis).

Provado por: [`RiteRulePrecisionTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py), [`RiteChangeTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py)

<a id="ac_sem_rito"></a>
## AC sem rito provado

Nenhum documento anterior adotou ou converteu o rito. O tipo cadastral não conta: é lido na coleta, depois de qualquer conversão, e esconderia a conversão.

Herda tudo de [Ato de concentração (AC)](#ac).

| Regra de texto | Evento | Lê em | Status | Por quê |
|---|---|---|---|---|
| [`rito_conversao.explicita`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_convertido` | `despacho_sg`, `despacho_decisorio`, `despacho_conversao`, `parecer` | hipotese | Conversão declarada de sumário para ordinário (hipótese: nenhum caso coletado a traz ainda). |

Provado por: [`test_case_timeline_rite_stages`](../../packages/case-timeline-builder/tests/test_case_timeline_rite_stages.py)

<a id="ac_sumario"></a>
## AC sumário

Um documento anterior adotou o rito sumário: ainda pode virar ordinário.

Herda tudo de [Ato de concentração (AC)](#ac).

| Regra de texto | Evento | Lê em | Status | Por quê |
|---|---|---|---|---|
| [`rito_conversao.explicita`](events.md#eventos-lidos-do-texto-dos-documentos) | `rito_convertido` | `despacho_sg`, `despacho_decisorio`, `despacho_conversao`, `parecer` | hipotese | Conversão declarada de sumário para ordinário (hipótese: nenhum caso coletado a traz ainda). |

Provado por: [`test_case_timeline_rite_stages`](../../packages/case-timeline-builder/tests/test_case_timeline_rite_stages.py)

<a id="ac_ordinario"></a>
## AC ordinário

Um documento anterior adotou o rito ordinário ou converteu para ele: a conversão para ordinário não é mais procurada.

Herda tudo de [Ato de concentração (AC)](#ac).

Não procurado neste estágio: `rito_conversao.explicita`.

Provado por: [`test_case_timeline_rite_stages`](../../packages/case-timeline-builder/tests/test_case_timeline_rite_stages.py)

<a id="conduta"></a>
## Conduta (PP, IA, PA)

Representadas e a classe em cada fase (PP → IA → PA).

Herda tudo de [Geral: todo caso](#geral).

Variáveis: [`representadas`](variables.md#variáveis).

Provado por: [`ConductTextRuleTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py), [`ProfileCoverageTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py)

<a id="outros"></a>
## APAC e consulta

Nenhuma regra própria ainda. A APAC também tem representadas, como a conduta; a consulta, só as gerais.

Herda tudo de [Geral: todo caso](#geral).

Variáveis: [`representadas`](variables.md#variáveis).

Provado por: [`ProfileCoverageTests`](../../packages/case-timeline-builder/tests/test_case_timeline_events.py)

<a id="infraestrutura"></a>
## Infraestrutura (não depende do tipo de caso)

Gravação, migrações de esquema, documentação gerada, exportação e proveniência.

Provado por: [`test_case_timeline_storage`](../../packages/case-timeline-builder/tests/test_case_timeline_storage.py), [`test_case_timeline_schema_checks`](../../packages/case-timeline-builder/tests/test_case_timeline_schema_checks.py), [`test_case_timeline_schema_v13`](../../packages/case-timeline-builder/tests/test_case_timeline_schema_v13.py), [`test_case_timeline_schema_v14`](../../packages/case-timeline-builder/tests/test_case_timeline_schema_v14.py), [`test_case_timeline_provenance`](../../packages/case-timeline-builder/tests/test_case_timeline_provenance.py), [`test_case_timeline_docs`](../../packages/case-timeline-builder/tests/test_case_timeline_docs.py), [`test_case_timeline_dashboard_export`](../../packages/case-timeline-builder/tests/test_case_timeline_dashboard_export.py), [`test_case_timeline_check_levels`](../../packages/case-timeline-builder/tests/test_case_timeline_check_levels.py), [`test_dictionary_versions`](../../packages/case-timeline-builder/tests/test_dictionary_versions.py), [`test_dictionary_suggestions`](../../packages/case-timeline-builder/tests/test_dictionary_suggestions.py), [`test_pattern_validation`](../../packages/case-timeline-builder/tests/test_pattern_validation.py), [`test_text_store`](../../packages/case-timeline-builder/tests/test_text_store.py), [`test_document_proof`](../../packages/case-timeline-builder/tests/test_document_proof.py), [`test_proof_commands`](../../packages/case-timeline-builder/tests/test_proof_commands.py), [`test_incremental_build`](../../packages/case-timeline-builder/tests/test_incremental_build.py)

