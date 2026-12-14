[Documentação](README.md) › [case-consolidation](case-consolidation/README.md) › Base para o painel

# Base de dados para o painel

Referência: `fix_missing_closing_parenthesis_syntaxerror.html` (Vue 3 + ECharts). **Os números dele são simulados**: usamos só a lista de dados de que ele precisa, nunca os valores.

## Como a base é montada por etapa

| Etapa | Preenche | Para o painel |
|---|---|---|
| 1 coleta (`sei-collector`) | `cases`, `case_protocols`, `case_movements`, `case_interested_parties` | contagens, datas, unidades, partes |
| 2 builder (`case-timeline-builder build`) | `case_timeline_*` e, no fim de cada processo e na mesma transação, `case_timeline_case_summary` | uma linha por processo; views `v_dash_*` |
| 3 auditoria (`mentions`, `dict/`) | dicionários de escritórios e consultorias | nomes reconhecidos |
| 4 preenchimento assistido (`case-timeline-ai-filler`) | `case_ai_proposals`, depois `promote` | campos que exigem leitura (sumário de conduta, preocupações) |

A tabela-resumo e as views são derivadas: `build` as refaz, e as views são recriadas a cada execução. Desconhecido é `NULL`, nunca `0` nem `falso` (P-20); `complexo` só vale `1` ou `NULL`.

## Mapa: métrica do painel → fonte → situação

| Bloco / métrica | Fonte | Situação |
|---|---|---|
| 1 Total de ACs, sumário × ordinário, fluxo por ano | `v_dash_case_flow` (`rite`, `opened_on`) | disponível |
| 1 Registros por processo | `protocol_count`, `movement_count` | disponível |
| 1 Decidido × em tramitação | `phase`, `closed_on`, `closing_basis` | disponível (só o que há evidência de encerramento) |
| 1 Processos com parecer; 6 Reuniões por mês | `meeting_document_count`, `v_dash_meetings_monthly` (listas de presença) | disponível |
| 2 Participação, atividade e entrada/permanência das consultorias | `v_dash_consultancy_activity`, `v_dash_engagement_by_case`, `v_dash_consultancy_by_year` | disponível |
| 3 Carteira dos escritórios e matriz escritório × consultoria | `v_dash_firm_portfolio`, `v_dash_partnership` (mesma parte, mesmo processo) | disponível |
| 4 Requerentes recorrentes × escritórios | `v_dash_requerentes_by_firm` | disponível |
| 4 Setor (CNAE) | `declared_sector_cnae` (o setor que o **Edital** declara, não o CNAE de todas as empresas do grupo) + `dict/setores_cnae.csv` (21 seções, 87 divisões, do IBGE/Concla) | disponível quando há Edital com a frase "Setor econômico envolvido … (CNAE …)" |
| 4 Natureza da operação | `operation_nature` (Edital: "Natureza da operação: …") | disponível quando há Edital |
| 5 Duração mediana por rito | `v_dash_duration_by_rite` | disponível (dias entre autuação e encerramento provado) |
| 5 Prazo legal | `dict/prazos_legais.csv`: só 240 dias (Lei 12.529/2011, art. 88, § 2º) e 330 (§ 2º + § 9º, II); a base legal é obrigatória. **Os 30 dias do sumário não foram confirmados na regra atual e ficam de fora** | parcial (ordinário) |
| 5 Tempestividade | exige as suspensões de prazo, não coletadas | lacuna |
| 5 Fatores de alongamento (emenda, terceiro interessado) | eventos existem em parte; falta consolidar | lacuna parcial |
| 5 Complexo / DEE | `complexo` (declaração), `dee_involved` (unidade DEE) | disponível |
| 7 Base processual (linha por processo) | `v_dash_case_header` | disponível, menos `setor`, `prazoLegal`, `tempestividade`, `papel` |
| Dossiê: andamentos, documentos relevantes | `case_movements`, `case_timeline_documents` | disponível |
| Dossiê: etapa X de N, `progressPct`, "faltam Y" | contraria P-24 | não calculado: guardamos as etapas alcançadas com data; o painel apresenta |
| Dossiê: resumo de conduta, preocupações, argumentos iniciais | leitura de documentos | etapa 4 (propostas, não coluna calculada) |

`export_dashboard_data` (`case_timeline_builder.dashboard_export`) devolve esses blocos no formato dos arrays do painel. `gaps` é calculado: um bloco é lacuna enquanto a sua fonte está vazia (`setores`, `natureza_da_operacao`, `prazos_legais`), mais o que nenhuma etapa coleta ainda (`tempestividade`, `fatores_de_alongamento`, `resultado_da_decisao`).

## Decisões de modelagem e desempenho

- Uma tabela-resumo por processo evita recalcular, a cada consulta, o que o builder já decidiu; índices em `(rite, opened_on)` e `opened_on`.
- As agregações ficam em views, sem duplicar dado. Os planos (`EXPLAIN QUERY PLAN`) usam os índices de participações; numa cópia com ~7.400 processos e ~45 mil participações as views rodam em dezenas de milissegundos.
- A mediana usa `ROW_NUMBER()`/`COUNT() OVER`, sem extensões.
- Os prazos legais e os setores são tabelas de referência (`case_timeline_legal_deadlines`, `case_timeline_cnae_sections`) regravadas a cada `build` a partir de `dict/`; o prazo legal só entra com a norma que o fixa.

## Camadas analíticas (schema 11)

| Tabela | O que guarda | Limite honesto |
|---|---|---|
| `case_timeline_state_intervals` | classe, rito, complexidade e fase como intervalos `[valid_from, valid_to)`, gerados do próprio `state_as_of` (nunca uma segunda implementação da precedência); permite "quantos casos estavam no rito X em D" em SQL, com índice | testado contra `state_as_of` em cada data de evento e no dia anterior, também na base real |
| `case_timeline_party_companies` | a empresa da parte pela **raiz do CNPJ** (8 primeiros dígitos; matriz e filiais coincidem), só quando um CNPJ foi atribuído à parte e todos concordam | na base atual 28 de 153 partes têm raiz (18%; eram 5, 3%, antes de ler os instrumentos antes dos CNPJs). As demais são pessoas físicas (sem CNPJ), clubes cujo nome no texto difere do cadastrado e CNPJs em tabelas achatadas pelo PDF, onde nome e número se misturam e atribuir seria adivinhar. **Grupo econômico não é inferível por regra** e continua lacuna |
| `case_timeline_case_citations` | processos citados nos documentos de um caso, `relacionado` (o portal os lista) ou `citado`; sem autocitação | **um número citado não é precedente**: dizer que algo é precedente, e para quê, exige leitura |
| `case_timeline_topic_passages` | onde (documento, página) e quantas vezes um tópico analítico é discutido (`dict/termos_de_analise.csv`, hoje `mercado_relevante`); a view `v_dash_topic_timeline` dá a evolução por mês e tipo de peça | localiza a discussão; **não lê autor nem posição**. Na base: 229 páginas em 78 documentos |
| `case_timeline_documents.author_role` | de onde vem a peça, pela unidade que a registrou no SEI: `externo` (protocolo: parte ou terceiro), `superintendencia_geral`, `tribunal`, `dee`, `procuradoria`, `apoio_administrativo`, `outro_orgao`, `desconhecido` | **não separa parte de terceiro** dentro do protocolo (761 documentos), o que pede ligar a peça a uma parte; unidade nova cai em `desconhecido`, nunca é adivinhada |
| `case_timeline_document_signatures` e a view `v_case_timeline_document_authorship` (esquema 15) | quem assinou cada peça, lido dos andamentos "Assinado Documento N (tipo) por login": unidade e papel de cada assinatura, na ordem; a primeira dá a unidade **redatora**, a última a **aprovadora**. Vai para `ficha_documento` (`signatures`, `drafting_unit`, `drafting_role`, `approving_unit`, `approving_role`) | 265 de 830 assinaturas vêm de unidade diferente da que registrou a peça (Despacho Ordinatório registrado pela DIAP e assinado pela CGAA11; Nota Técnica da CGAA assinada depois pela SG). Peça protocolada pela parte não tem assinatura no SEI |
| `case_timeline_citation_mentions` | **cada** vez que um documento escreve o número de outro processo: página, posição, se está em **nota de rodapé** (e qual), a classe do processo citado pelo rótulo do texto ("Ato de Concentração nº", "Processo Administrativo nº"…, ou herdada da enumeração), o trecho literal e, para nota, a frase que a chama | o rótulo não existe em 1 de cada 2 menções (`desconhecido`); notas só quando o texto extraído as traz (11 de 17 notas técnicas com chamadas) |
| `v_case_timeline_precedent_signals` | por par (processo citante, processo citado): menções, menções em nota (e em nota de nota técnica), documentos e tipos, menções em documentos de decisão, classe dos dois e se coincidem, se o portal os relaciona, se o citado está na base, quantos casos o citam, primeira data | **indício, não conclusão**: quem diz se é precedente é a leitura (`v_case_ai_citation_assessments`) |

`CHECK`s fechados (`cited_class`, `author_role`, `rite`, `case_class`, `closing_basis`) vêm das constantes de `event_vocabulary` e de `CLASS_TO_PROFILE`; um teste garante que o DDL e o vocabulário não se afastam.

Correção: as views de requerentes somavam linhas duplicadas pelo join com participações (um processo aparecia com 12 casos ordinários). Agora contam processos distintos (`v_dash_requerente_cases`, `v_dash_requerentes`, `v_dash_requerentes_by_firm`), com teste de regressão.

### Debate do mercado relevante e jurisprudência

- **Feito**: as âncoras acima (onde, quando, em que tipo de peça). Já respondem "a discussão se concentra em quais peças e quando".
- **Não feito, de propósito**: a tese (dimensão de produto e geográfica, quem a defende, mudança de posição). É leitura: o caminho é uma variável nova no `case-timeline-ai-filler` com campos de texto livre (a conferência continuaria exigindo o trecho literal, e nada seria promovido sem pessoa). Os trechos reais são argumentos de autores diferentes (parte, terceiro, SG, voto): não cabem em lista fechada, e isso pede estender a validação de respostas. Falta também saber o autor de cada peça; hoje só há o tipo do documento.
- **Jurisprudência, por indícios**: `v_case_timeline_precedent_signals` reúne o que uma regra prova sobre cada citação (frequência, nota de rodapé de nota técnica, tipo do documento, classes, relação). O `case-timeline-ai-filler` monta um dossiê por citação e o modelo (via `case-timeline-ai-runner`) classifica a função (precedente de mérito ou procedimental, processo conexo, referência factual), a matéria e o uso; o resultado fica em `v_case_ai_citation_assessments`, como proposta conferida em código. As decisões do Tribunal como acervo próprio (outra coleta, com rede) continuam fora.
- **Adiados**: `build` incremental por `sha256`/`logic_hash` (só compensa com milhares de processos) e base de leitura separada (não há vários usuários; a camada de views e `export_dashboard_data` já é o contrato).

