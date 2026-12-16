[Documentação](README.md) › Vocabulário de classificação

# Vocabulário de classificação: todos os termos que classificam documentos e trechos

Este é o levantamento de 14/12/2026. Ele lista cada conjunto de termos que o sistema usa para dar um tipo a um documento, a um trecho, a um fato ou a uma pessoa. Para cada conjunto, diz onde o termo nasce no código, onde fica gravado e em que língua está escrito. Os achados estão na seção final.

- A lista completa de tipos de documento, gatilhos e eventos não está repetida aqui. Ela sai do código pelo `case-timeline-builder docs`: [gatilhos](case-timeline-builder/triggers.md), [eventos](case-timeline-builder/events.md), [variáveis e perfis](case-timeline-builder/variables.md).
- **Convenção (decidida em 14/12/2026):** os valores gravados do builder em diante (builder, IA, consolidado) são em português, e uma coisa tem um nome só em todos os pacotes. A coleta fica em inglês, como as suas tabelas e colunas: ela registra a página do SEI, e traduzi-la seria migrar dados duráveis. Nomes de código (identificadores, ids de gatilho como `movement.*`) continuam em inglês.
- `tests/test_vocabulary_between_packages.py` confere as palavras que a consolidação copia do builder (ela não pode importá-lo).
- As contagens são da base viva de 14/12/2026: 10 processos e 1.810 documentos. Um termo com zero ocorrências em 10 processos não está morto: pode faltar só o caso que o usa.

## 0. Coleta (`sei-collector`), em inglês

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Categoria do andamento | `unit_transfer`, `document_registered`, `document_signed`, `unit_reopened`, `case_archived`, `document_moved`, `document_cancelled`, `external_access_granted`, `external_access_revoked`, `document_published`, `restricted_appendix_created`, `process_annexed`, `process_detached`, `other` | `portal/movement_analyzer.py` (`_CATEGORY_RULES`; vence a primeira regra) | `case_movements.event_category` |
| Relação entre processos | `linked` (linha de processo na lista de protocolos), `restricted_appendix`, `document_moved`, `annexed` | `portal/case_page_parser.py`, `portal/movement_analyzer.py` | `related_cases.relation_type` |
| Acesso ao protocolo | `public`, `restricted`, `missing_url`, `related_case` | `portal/case_page_parser.py` | `case_protocols.access_status` |
| Acesso externo | `granted`, `revoked` | `portal/movement_analyzer.py` | `case_external_accesses.access_status` |
| Situação do processo | `active`, `archived` (pela regex de arquivamento, ainda sem amostra real; uma "Reabertura do processo" depois a desfaz) | `portal/movement_analyzer.py` (`_final_case_status`) | `cases.case_status` |

## 1. Builder (`case-timeline-builder`), em português e inglês

### O documento

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Tipo de documento (`document_kind`) | 62 tipos. Vêm **só do título**, pelo primeiro gatilho de título que casa: `email`, `certidao`, `oficio`, `despacho_sg`, `nota_tecnica`, `voto`, `certidao_julgamento`… | `triggers/documents.py`; lista em [gatilhos](case-timeline-builder/triggers.md) | `case_timeline_documents.document_kind`, `case_timeline_entries.document_kind` |
| Estado do texto | `ok`, `sem_camada_de_texto`, `formato_nao_suportado`, `ilegivel`, `nao_lido` | `extraction/document_text.py`, `storage/extraction_storage.py` | `case_timeline_documents.text_status` |
| Prova por página | `encontrado`, `nao_encontrado`, `sem_camada_de_texto` (a mesma constante do estado do texto), `pagina_inexistente`, `sem_pagina` | `extraction/document_proof.py` | saída do `proof` |
| Papel do autor (pela unidade) | `externo`, `superintendencia_geral`, `tribunal`, `dee`, `procuradoria`, `apoio_administrativo`, `outro_orgao`, `desconhecido` | `domain/author_roles.py` (prefixo da unidade) | `case_timeline_documents.author_role`, `case_timeline_document_signatures.role`, view `v_case_timeline_document_authorship` |
| Por que ler o documento | `identificacao_das_partes`, `consultoria_economica`, `escritorio_de_direito`, mais os conjuntos de peças da parte e de decisão | `extraction/reading_table.py`, `extraction/search_scope.py` (`FILING_DOCUMENT_KINDS`, `DECISION_DOCUMENT_KINDS`) | tabela de leitura por perfil |

### O caso

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Classe e perfil | `AC`, `PP`, `IA`, `PA`, `APAC`, `CONSULTA`, `TCC` → perfis `ac`, `pp`, `ia`, `pa`, `apac`, `consulta`, `desconhecido` | `triggers/case_type.py` (tipo cadastral), `domain/case_profiles.py` | `case_timeline_case_summary.case_class` |
| Rito, complexidade, fase | `sumario`, `ordinario`, `sem_prova` (rito não provado); `classe`, `rito`, `complexidade`, `fase` como atributos | `domain/event_vocabulary.py`, `events/state_intervals.py` | eventos e intervalos |
| Fundamento do encerramento | `arquivamento`, `encerramento`, `transito_em_julgado` | `domain/event_vocabulary.py` (`CLOSING_BASES`) | `case_timeline_case_summary.closing_basis` |
| Variável | 20 variáveis (`classe_processual`, `rito`, `resultado`, `processos_vinculados`…) | `domain/variables.py`; ver [variáveis](case-timeline-builder/variables.md) | `case_timeline_entries.variable` |

### O fato

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Tipo de evento | 22 tipos, de gatilho de título ou andamento (`publicado_no_dou`, `julgado_pelo_tribunal`…) e de regra de texto (`rito_pedido`, `rito_adotado`, `rito_convertido`, `complexidade_declarada`, `decisao_superintendencia_geral`, `decisao_tribunal`, `sessao_sem_decisao`…) | `domain/event_vocabulary.py`, gatilhos, `events/sinais_de_texto.csv` (14 regras) | `case_timeline_events.event_type` |
| Resultado da decisão | lista fechada `OUTCOMES`: `aprovado_sem_restricoes`, `impugnado_ao_tribunal`, `aprovado_com_acc`, `condenacao`, `tcc_homologado`, `embargos_julgados`; e `pedido_de_vista_ou_adiamento` para a sessão sem decisão. O catálogo recusa outro valor | `domain/event_vocabulary.py`; usada em `events/sinais_de_texto.csv` | `case_timeline_events.to_value`; `ficha_documento.resultado` |
| De onde veio o fato (`source_kind`) | `tipo_cadastral`, `titulo_do_documento`, `andamento`, `texto_do_documento`, `cabecalho_do_caso`, `participacao`, `derivado`, iguais na entrada e no evento | `domain/source_records.py` (`SourceKind`) | `case_timeline_events.source_kind`; `case_timeline_entries.source_kind` |
| Estado da regra | `observado`, `hipotese`, `suspenso` | `domain/trigger.py` (`TriggerStatus`) | `trigger_status`, `extractor_status` |
| Força da prova | `direto`, `indicio` | `domain/evidence_strength.py` | `evidence_strength` de eventos e participações |
| Base da data | `documento`, `coleta`, `andamento`, `autuacao` | `entries/entry_builder.py` | `date_basis` |
| Estado da entrada | `preenchido`, `a_preencher` | `entries` | `case_timeline_entries.status` |

### O trecho

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Tipo de valor extraído | `cnpj`, `cnae`, `setor_declarado`, `natureza_da_operacao`, `oab`, `valor_monetario`, `processo_citado`, `documento_sei_citado` (11 extratores) | `extraction/values/extractors.py` | `case_timeline_observations.kind` |
| A quem o valor se refere | `mesma_linha`, `mesmo_paragrafo`, `nenhuma` | `extraction/values/attribution.py` | `case_timeline_observations.subject_basis` |
| Classe do processo citado | as classes acima, mais `desconhecido`. O fundamento (`class_basis`) é **o rótulo literal do texto** ("Atos de Concentração", "PA"…), ou `lista: <rótulo>` quando a classe foi herdada de um número anterior da mesma enumeração | `extraction/values/citation_mentions.py` | `case_timeline_citation_mentions` |
| Tipo de citação | `citado`, `relacionado` | `extraction/values/citations.py` | `processo_relacao.relation_type` (consolidado) |
| Assunto do trecho | `mercado_relevante` e os demais assuntos dos dicionários (`rito_sumario`, `conversao_de_rito`, `instauracao`, `tcc`, `leniencia`…) | `dict/termos_de_analise.csv`, `dict/termos_de_rito.csv`, `dict/termos_de_fases.csv` | `case_timeline_topic_passages.subject` (só os de análise) |
| Verificação | `formato.digito_verificador`, `formato.cnae_inexistente`, `formato.cnae_divisao_inexistente`, `contexto.processo_no_trecho`, `contexto.outra_empresa_no_trecho`; resultado `apoia` ou `alerta` | `checks/format_checks.py`, `checks/context_checks.py` | `case_timeline_checks` |

### A pessoa

| Conjunto | Termos | Onde nasce | Onde fica |
|---|---|---|---|
| Relação do terceiro | `representacao`, `assessoria_economica`, `mencao` | `extraction/third_parties/participations.py` | `case_timeline_participations.relation` |
| Papel do terceiro | `outorgado`, `substabelecido`, `peca_da_parte`, `autor_do_parecer`, `citado`, `mencionado` | `representation.py`, `participations.py`, `mention_roles.py` | `case_timeline_participations.role` |
| Como a parte foi achada | `outorgante`, `titulo`, `candidatas`, `mesmo_documento`, `mesmo_paragrafo`, `indeterminado`; e `instrumento`, `apelido`, `pessoa`, `nome`, `dominio` | `participations.py` | `party_basis`, `matched_by` |
| Origem e papel da parte | origem `interessado`, `outorgante`. Papel `requerente`, `denunciante`, `representada`, `denunciante_ou_representada`, `advogado`, `a_classificar` | `extraction/parties/parties.py`, `interested_parties.py` (`ROLE_BY_PROFILE`), `party_roles.py` (legenda do despacho) | `case_timeline_parties.role` e `role_basis`; `case_timeline_party_roles.role` |
| Tipo de terceiro (dicionário) | `escritorio_de_direito`, `consultoria_economica` | `domain/dictionaries.py` | `dict/*.csv` |

## 2 e 3. Preenchimento por IA (`case-timeline-ai-filler`)

| Conjunto | Termos | Onde nasce |
|---|---|---|
| Esquemas de resposta | `rito`, `complexidade`, `representadas`, `jurisprudencia` (função `precedente_de_merito`…, assunto, uso `segue`/`distingue`/`apenas_menciona`), `conferencia` | `answers/answer_schemas.py` |
| Lacunas (cloze) | autor `superintendencia_geral`/`tribunal` (os que decidem)/`parte`/`outro`; papel da consultoria `autor_do_parecer`/`citada_pela_parte`/`citada_pelo_cade`/`outra_mencao`; dono do CNAE `principal`/`secundaria`/`do_grupo_economico`/`mercado_relevante`; quem assina `advogado_de_terceiro`… | `cloze/questions/*.py` |
| Estado da proposta | `valida`, `nome_fora_das_partes`, `rejeitada`, `sem_resposta`, `promovida` | `storage/proposal_tables.py` |
| Leitura por documento: família e órgão | família `ac`, `condutas`, `apac_consulta`, `geral` (art. 48); órgão `sg`, `tribunal`, `procade`, `dee`, `parte`, `outro` (do papel do autor) | `leitura/vocabulario.py` |
| Leitura por documento: nível | `completo`, `partes`, `atos`, `curto`, `metadados` (este não vai ao modelo) | `leitura/nivel_por_tipo.csv` |
| Leitura por documento: campos e atos | campos `objeto`, `rito`, `rito_convertido`, `declarado_complexo`, `decisao_resultado`, `recomendacao_sg`, `medida_preventiva`, `prorrogacao_prazo_ac`, `conduta`…; desfechos = os do builder mais `aprovado_com_restricoes`, `reprovado`, `arquivado`, `instaurado_ia`, `instaurado_pa`, `consulta_respondida`…; atos `edital_publicado`, `aprovacao_sem_restricoes_sg`, `impugnacao_sg`, `avocacao`, `julgamento_tribunal`, `transito_em_julgado`… | `leitura/vocabulario.py` |

## 4. Base consolidada (`case-consolidation`)

| Conjunto | Termos | Onde fica |
|---|---|---|
| Regra de agrupamento | `anexacao_provisoria`, `um_processo_por_caso_provisorio` | `caso.grouping_rule` |
| Quem decidiu | `superintendencia_geral`, `tribunal` (os nomes do papel do autor) | `ficha_documento.decisor` |
| Fundamento do rito na ficha | `pedido`, `adotado`, `convertido` | `ficha_documento.rito_basis` |
| Situação do caso | `transito_em_julgado`, `arquivamento` (encerrado); `fase_aberta`, `encerramento` (em tramitação: a SG encerrou a instrução e o caso foi ao Tribunal); `sem_prova` | `caso.situacao_basis` |
| Etapa do caso | etapas por classe em `etapas_por_classe.csv`; base `direto` (um evento prova) ou `indicio` (só uma peça do tipo) | `etapa_modelo`, `etapa_prova`, `caso_etapa.base` |
| Categoria do documento | `peca_inicial`, `manifestacao_das_partes`, `parecer`, `parecer_economico`, `nota_tecnica`, `decisao`, `acordo`, `despacho`, `diligencia`, `reuniao`, `publicacao`, `certidao`, `representacao_processual`, `expediente`; `nao_classificado` para peça sem tipo | `categoria_por_tipo_de_documento.csv`, `painel_documento.categoria` |
| Evento próprio da consolidação | `autuacao` (autuação do processo principal, lida do cabeçalho do portal) | `caso_evento.tipo` |
| Origem da evidência | `mencao_de_citacao`, `passagem_do_tema`, `observacao:<tipo>`, `<tipo de evento>` | `evidencia.origem` |
| Conferência | estado `nao_conferida`, `sem_alerta`, `com_alerta`, `confirmada`, `contestada`, `incerta`; método `contexto`, `modelo`, `pessoa`; resultado `apoia`, `alerta`, `confirma`, `contesta`, `incerto` | `evidencia.conferencia`, `conferencia` |
| Alerta | `documento_sem_arquivo`, `texto_nao_extraido`, `regra_hipotese`, `contexto_alerta`, `conferencia_contestada`, `conferencia_incerta`, `modelos_divergem`, `proposta_desatualizada`, `oab_incompleta`, `rito_adotado_diferente_do_pedido` | `alerta_tipo` (`load_audit_flags.py`) |
| CNAE do processo | `dono_provado`, `declarado_no_edital` | `processo_cnae.origem` |
| Regra de agregação | `primeira`, `ultima`, `decisoria`, `qualquer_ato`, `uniao` | `regra_agregacao.csv`, `regra_agregacao.regra` |
| Invariante legal | tipo `rejeicao`, `lacuna`, `alerta`; uma regra por linha, com o artigo da Lei 12.529/2011 | `invariantes.csv`, `invariante` |
| Método da afirmação | `llm`, `humano` (de `dict/correcoes.csv`), `importado` (reservado ao acervo da pesquisa_cade) | `afirmacao.metodo` |
| Entidade da representação | `escritorio_de_direito`, `consultoria_economica`; origem `documento` ou `dicionario` | `representacao.entidade_tipo`, `representacao.origem` |

## Achados (14/12/2026)

### Corrigido depois do levantamento (14/12/2026)

- **`class_basis` empilhava o prefixo.** Numa enumeração longa ficava "lista: lista: … Atos de Concentração", até 8 vezes. Além disso, 60 menções sem classe tinham o fundamento "lista: " vazio, herdado de um número também sem classe. Corrigido em 6405e1e (`LOGIC_VERSION 5`). Hoje: 565 menções `desconhecido` com fundamento vazio, e 41 com `lista: <rótulo>`.
- **Valores do builder em português** (0b8522b, esquema 16, `LOGIC_VERSION 6`):
  - estado da regra e do extrator: `observado`, `hipotese`, `suspenso`;
  - estado da entrada: `preenchido`, `a_preencher`;
  - origem do fato (`source_kind`): um só vocabulário (`SourceKind`) para entradas e eventos;
  - estado do texto: `sem_camada_de_texto`, `formato_nao_suportado`, `ilegivel`. A prova da página usa a mesma constante.
- **Um literal, um lugar.** `direto` e `indicio` ficam em `domain/evidence_strength.py`. `titulo_do_documento` e as outras origens ficam em `SourceKind`.
- **Quem decide** (05839bd):
  - os eventos se chamam `decisao_superintendencia_geral` e `decisao_tribunal`;
  - `decisor` e a lacuna do rito usam `superintendencia_geral` e `tribunal`, os nomes do papel do autor;
  - a lacuna da consultoria chama a autora de `autor_do_parecer`, como as participações.
- **`resultado` tem lista fechada** (05839bd). A lista `OUTCOMES` fica no builder. O catálogo recusa uma regra de decisão com valor fora dela ou capturado do texto, e `ficha_documento.resultado` tem `CHECK`.
- **Cópias entre pacotes conferidas.** `tests/test_vocabulary_between_packages.py` compara com o builder os eventos de rito e complexidade, o decisor e os desfechos que a consolidação copia.
- **Outorgantes sem legenda viraram `a_classificar`**, com a justificativa (`LOGIC_VERSION 7`). Eram 57 partes com papel e base vazios.
- **`case_reopened` virou `unit_reopened`**, porque "Reabertura do processo na unidade" é a reabertura da tarefa numa unidade (P-09). O estado do processo (`case_status`) não mudou de regra.

### O que continua

- **A coleta segue em inglês** (`process_annexed`, `annexed`…), por convenção. O builder diz `anexo_recebido` para o mesmo fato. Isso fica como fronteira entre coleta e builder.
- **A mesma frase lida duas vezes.** A coleta (`movement_analyzer.py`) e o builder (`movement.attachment_received`/`attachment_removed`) leem "Processo X anexado/desanexado", cada um com sua regex. O mesmo vale para o arquivamento: `case_archived` na coleta e `movement.archived` no builder, com a mesma regex sem amostra real. Juntar as duas leituras exigiria o builder ler a categoria da coleta, ou a coleta exportar a regex.
- **`assessoria_economica`** ainda aparece como literal em `case_summary.py` e nas escolhas do `cli.py`, além de `participations.py`.
- **Ids de regra** como `resultado.sg_impugnacao` e `resultado.plenario_condenacao` mantêm `sg` e `plenario` no nome. São identificadores, não valores: a regra guarda o id em `trigger_id`.

### Valores fora de qualquer vocabulário

- **Colunas de "classificação" que guardam texto livre.**
  - `class_basis` guarda o rótulo literal, com 24 grafias.
  - `role_basis` guarda um prefixo (`hipotese:` ou `documento:`) seguido de prosa.
  - Servem de prova, não de vocabulário. Não devem ser agrupadas por valor.

### Quanto da classificação vem só do título

- Todos os 1.810 tipos de documento vêm do título; 24 documentos ficam sem tipo.
- 101 dos 144 eventos vêm do título (`titulo_do_documento`), 31 do texto, 9 do tipo cadastral e 3 são derivados.
- As 889 entradas `a_preencher` nascem do título. Entre elas estão as 335 de `resultado`.
- Só 14 regras leem o texto: as de rito, complexidade e desfecho.

### Registrados e nunca vistos nos 10 processos

- **Tipos de documento:** `acordao`, `ata`, `defesa`, `denuncia`, `despacho_complexidade`, `despacho_conversao`, `estudo`, `pedido_ingresso`, `recurso`, `revogacao`. São todos `hipotese`.
- **Gatilhos de andamento que preencheriam algo:**
  - `attached`/`detached`: a frase do lado do anexado, sem amostra real;
  - `archived`, `related`, `unrelated`, `split`, `access_revoked`.
- **Classes:** `APAC` e `CONSULTA`. A consulta interna coletada é corretamente recusada.
- **Valores de `CHECK`:**
  - `access_status` `restricted`/`missing_url`;
  - `source_kind` `andamento` no evento;
  - `closing_basis` `arquivamento`;
  - `rito_basis` `convertido`;
  - proposta `nome_fora_das_partes`/`promovida`;
  - conferência `confirmada`/`contestada`/`incerta`, com os métodos `modelo`/`pessoa` e os resultados `confirma`/`contesta`/`incerto`. Nenhuma conferência por pessoa ou por modelo foi gravada ainda: o gabarito está em 0 de 516.
- **Assunto:** só `mercado_relevante` é gravado em trechos. Os assuntos de rito e de fases servem de busca e não deixam rastro na base.
