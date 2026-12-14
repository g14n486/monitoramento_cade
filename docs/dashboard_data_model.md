[Documentação](README.md) › [case-consolidation](case-consolidation/README.md) › Base para o painel

# Base de dados para o painel

Referência: o painel `~/Projects/monitoramento_cade_dashboard` (Vue 3, sql.js, ECharts), que lê um arquivo SQLite no navegador. Os números das telas atuais dele são em parte simulados: usamos só a lista de dados de que ele precisa, nunca os valores. Levantamento campo a campo: [levantamento_painel_e_base.md](levantamento_painel_e_base.md).

## De onde o painel lê (desde 14/12/2026)

A fonte é a base consolidada (`consolidado.sqlite3`), por views `painel_*`. Todas são chaveadas por `processo`, o número formatado do processo principal do caso. Os campos têm os nomes do registro de caso do painel (`mapCaseRecordToRow`).

| View | Uma linha por | Campos |
|---|---|---|
| `painel_caso` | caso | `classe`, `rito`, `data_autuacao`, `ano`, `situacao` e `situacao_basis`, `status` ("Encerrado", "Em tramitação" ou "Sem prova de encerramento": sem ele o painel mostra todo caso como em tramitação), `data_encerramento`, `duracao_dias`, `data_decisao` e `resultado` (o desfecho vigente de `caso_resultado`), `declarado_complexo`, `dee`, `processo_url`, `n_documentos`, `ultimo_andamento_em` e `ultimo_andamento_unidade` |
| `painel_caso_lista` | nome numa lista do caso | `lista` = `partes`, `escritorios` (representação), `consultorias` (assessoria econômica) ou `setores` (só o setor **declarado no edital**; os CNAEs das partes ficam em `processo_cnae`) |
| `painel_documento` | peça | `sei`, `titulo`, `tipo`, `categoria` (do tipo da peça, por `categoria_por_tipo_de_documento.csv`; nunca por palavras do título), `data`, `unidade` (aprovadora, senão redatora), `papel_do_autor`, `situacao_do_texto`, `documento_url`, `processo_origem` |
| `painel_andamento` | andamento real do portal | `data` e hora, `unidade`, `categoria`, `descricao`, peça citada. Sem as remessas entre unidades (ficam em `processo_andamento`) |
| `painel_evento` | fato datado que vale | tipo, data, atributo e valor, peça, página, trecho, força da prova. Sem os invalidados e sem o tipo cadastral datado no dia da coleta |
| `painel_etapa` | etapa da classe do caso | `etapa`, `orgao`, `descricao`, `alcancada_em`, `base` (`direto` ou `indicio`), peça e unidade |

Regras:

- **Desconhecido é `NULL`, nunca `0` nem falso** (P-20). `tem_terceiro_interessado` (nenhum papel diz "terceiro interessado" ainda), `status_prazo` e `no_prazo` (prazo legal não calculado) e `resumo` (nenhum resumo é escrito dos documentos) vêm `NULL` em todo caso. `duracao_dias` só existe com encerramento provado; `declarado_complexo` é `1` ou `NULL`.
- **Sem progresso estimado** (P-24). Etapa sem prova fica sem data; o painel não deve calcular "etapa X de N", percentual nem "faltam Y dias".
- **Andamentos são os reais.** O painel não precisa fabricá-los a partir das datas das peças.
- **Agregados só com o N.** Não há universo conhecido (a descoberta por período não rodou), então participação percentual e ranking não têm denominador.

### O que ainda falta para o painel ler direto

- O painel lê hoje o contrato `report` / `cases` / `documents` com JSON. Falta um passo `publish` que monte esse arquivo a partir das views acima, com teste de contrato. A forma dos `report` (séries por mês, matrizes) é decisão desse passo.
- As descrições dos andamentos trazem logins de usuários do SEI e nomes em linhas de acesso externo. O texto é público no portal; se ele entra no arquivo publicado é escolha do passo de publicação.

### Superado

As views `v_dash_*` do builder e `export_dashboard_data` (`case_timeline_builder.dashboard_export`) foram a primeira tentativa, sobre a base de processamento. Ficam até se decidir removê-las; não recebem campos novos. A tabela abaixo é o mapa delas, mantido para registro.

| Bloco / métrica | Fonte (builder) | Situação |
|---|---|---|
| Total de ACs, sumário × ordinário, fluxo por ano | `v_dash_case_flow` | substituído por `painel_caso` |
| Participação das consultorias, carteira dos escritórios | `v_dash_consultancy_activity`, `v_dash_firm_portfolio`, `v_dash_partnership` | `caso_participacao`, `painel_caso_lista` |
| Requerentes recorrentes × escritórios | `v_dash_requerentes_by_firm` | `parte` e `caso_participacao` |
| Duração mediana por rito | `v_dash_duration_by_rite` | `painel_caso.duracao_dias` |
| Prazo legal | `dict/prazos_legais.csv` (240 e 330 dias, com a norma) | não levado ao consolidado |
| Tempestividade, fatores de alongamento | exigem as suspensões de prazo, não coletadas | lacuna |

## Decisões de modelagem e desempenho (camada do builder)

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

