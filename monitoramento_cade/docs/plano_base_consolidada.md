[Documentação](README.md) › Plano da base consolidada

# Plano: base consolidada por fichas

> **Registro de 10/12/2026, superado em parte.** O painel lê a base consolidada pelas tabelas `tela_*`, na própria base, sem passo de publicação (15/12/2026). O estado atual está na [arquitetura](architecture.md) e em [case-consolidation](case-consolidation/README.md).

Estado em 10/12/2026, **passos 1, 2, 4 (parcial) e 6 executados** (veja a seção 7). Responde às críticas: a base não se navega, a coleta suja a visão, as colunas internas (`attribute`, `to_value`) não dizem nada a quem lê, falta registrar como cada valor foi obtido (código, modelo) e o produto deve ser uma **ficha do caso consolidada pelas fichas dos documentos**, não uma linha do tempo. Nada foi mudado ainda.

## 1. Diagnóstico medido (base real: 6 processos, 6,4 MB)

**Desempenho não é o problema.** As views respondem em milissegundos. Índices, cache e particionamento ficam fora deste plano: o problema é a forma do modelo.

| Problema | Evidência |
|---|---|
| Três camadas num arquivo só | 35 tabelas e 26 views: coleta (`collection_runs`, `search_checkpoints`, `run_window_cases`, `source_controls`, `collection_errors`, `protocol_files`), processamento (`case_timeline_*`, `case_ai_*`) e leitura (`v_dash_*`) lado a lado |
| A coleta suja também **por coluna** | `case_protocols` mistura catálogo (`sei_document_id`, `document_type`, `document_date`) com controle (`current_file_path`, `current_file_sha256`, `downloaded_at`, `first_seen_at`); `cases` traz `case_page_cache_path`, `search_url`, `case_page_sha256` |
| Formato interno do motor exposto | `case_timeline_events` é um log genérico (`event_type`, `attribute`, `from_value`, `to_value`): `attribute` é deduzível do `event_type` (só 1 tipo foge), `from_value` está preenchido em 3 de 84 linhas, `to_value = sim` em `complexidade_declarada` repete o evento; o "histórico de rito" do caso de 2021 tem 5 linhas "ordinario" que são **confirmações**, não mudanças |
| Um fato, muitas linhas | LCA: 94 linhas `assessoria_economica` em 6 documentos e 342 `mencao`. O que se quer é **dois booleanos por documento** |
| Colunas constantes | `trigger_status`, `invalidated_*`, `movement_ref` em `case_timeline_events`; `build_id`, `invalidated_*` em `case_timeline_entries` (2.207 linhas, valor em `value_json`); `page = 1` em `case_timeline_party_roles` |
| Proveniência incompleta | `case_timeline_builds` guarda `logic_hash` e `dictionaries_hash`, mas **não o commit do código**; `case_ai_proposals.model` é texto livre ("claude-sonnet-5-5 (nesta sessão, …)"), impossível de comparar ou reproduzir |
| Grão errado no topo | `cases` é **processo SEI**, não caso. `related_cases` tem 15 ligações (9 `restricted_appendix`, 5 `document_moved`, 1 `linked`), e **nenhum** dos processos ligados está na base: hoje todo caso teria um processo só |
| Mercado relevante | só `case_timeline_topic_passages` (229 páginas, 43 documentos): diz **onde** se discute, não **qual** mercado o CADE adotou |

## 2. Arquitetura proposta: três bases, uma por camada

```
coleta.sqlite3          ->  processamento.sqlite3        ->  consolidado.sqlite3
(o que o SEI mostrou,       (regras, observações,            (fichas: o que o painel
 arquivos, execuções         pacotes e respostas de IA,       e os modelos leem)
 da coleta, erros)           execuções do builder)
```

- **Arquivos separados**, unidos por `ATTACH` no processamento. Prefixo de nome não resolve a navegação; arquivo separado resolve. O painel abre **só** `consolidado`.
- No Postgres, cada arquivo vira um **schema** (`coleta`, `processamento`, `consolidado`) no mesmo banco: o desenho não muda.
- **Trade-off:** o SQLite não garante chave estrangeira entre arquivos. Aceitável porque `consolidado` é **derivado**: apagado e refeito a cada execução, ele não tem migração e não acumula inconsistência. O que precisa durar (decisões humanas, respostas de IA) fica no processamento.
- **Portabilidade:** o código usa `json_extract`, `julianday`, `strftime`, `group_concat`, `INSERT OR IGNORE/REPLACE`. Tudo bem no processamento; o `consolidado` deve ser escrito só com SQL comum (tabelas simples, sem JSON nas colunas de filtro), para virar Postgres sem reescrita.

## 3. O consolidado: caso → processo → documento

### `caso`
`id_case`, nome curto, classe principal, setor (lista de CNAEs), rito e complexidade **vigentes**, `lca_participou`, datas de abertura e encerramento. É **agregação** das fichas de documento.

### `processo`
`id_sei_process`, `id_case`, classe, tipo cadastral, abertura, encerramento.

### `ficha_documento` (uma linha por documento)

| Coluna | Origem hoje |
|---|---|
| `id_case`, `id_sei_process`, `id_sei_document`, `document_type`, `document_date`, `autor_da_peca` | catálogo + `author_role` |
| `rito`, `complexidade` | evento do documento (só se **este** documento afirma) |
| `cnaes` (tabela filha `ficha_documento_cnae`; view com a lista) | observações `cnae` |
| `lca_mencionada`, `lca_parecer` | `participations` (`mencao`, `assessoria_economica`) colapsadas |
| `mercado_relevante_mencionado` + páginas | `topic_passages` (até existir a leitura por IA) |
| `processos_citados` (filha) | `citation_mentions` |
| `excerpt` | **não** uma coluna única: ver `evidencia` |

Um único `excerpt` não prova ao mesmo tempo rito, CNAE e LCA. Por isso a ficha guarda **valores**, e a prova vai para uma tabela longa ao lado.

### `evidencia` (uma linha por campo provado)
`id_sei_document`, `campo`, `valor`, `pagina`, `trecho`, `id_execucao`. É o "registro temporal" que você quer manter: ordenando as fichas por data, a evolução sai sozinha (o rito em cada data, quando apareceu a complexidade, quando a LCA entrou), sem uma tabela de linha do tempo à parte.

### `execucao` (como o valor foi obtido)
`id_execucao`, `metodo` (`regra`, `llm`, `humano`), `git_commit` + `codigo_alterado` (working tree sujo), `logic_hash`, `dictionaries_hash`, `modelo` (id exato, ex. `claude-haiku-5-5`), `prompt_version`, `effort`, `revisor`, `executado_em`. Toda linha de `evidencia` aponta para uma execução: dá para revalidar a metodologia de uma data passada, reprocessar só o que veio de um modelo e comparar dois modelos sobre os mesmos documentos.

## 4. O que fica de fora do consolidado

- Toda a base de controle da coleta e as colunas de controle de `cases`/`case_protocols`.
- `case_timeline_events`, `case_timeline_entries`, `observation_candidates` (20.307 linhas), `state_intervals`: continuam no processamento como motor; o consolidado lê o resultado.
- As views `v_case_timeline_*` de depuração.

## 5. Passos (ordem sugerida)

1. **Proveniência primeiro** (pequeno, vale sozinho): `git_commit` e flag de código alterado em `case_timeline_builds`; `case_ai_proposals` com modelo exato, `effort` e versão do runner em colunas, não texto livre.
2. **Separar a coleta em `coleta.sqlite3`**, incluindo as colunas de controle de `cases` e `case_protocols`; o catálogo (processo, documento, tipo, data) fica acessível ao processamento por `ATTACH`.
3. **Criar `consolidado.sqlite3`** com `caso`, `processo`, `ficha_documento` (+ filhas), `evidencia` e `execucao`, gerado ao fim do `build`. Começar com as colunas que já existem (rito, complexidade, CNAEs, LCA, mercado relevante mencionado, citações).
4. **Migrar o painel**: o painel passa a ler um arquivo publicado do consolidado; as `v_dash_*` saem.
5. **Agrupamento em `id_case`**, quando houver processos ligados na base (hoje nenhum dos 15 ligados foi coletado).
6. **IA mais barata**, independente do resto: não perguntar rito e complexidade quando uma regra já provou o valor no caso (cerca de 38 de 47 pacotes); enxugar o texto fixo dos dossiês de jurisprudência (o texto dos documentos é 8% do que se envia).
7. **Mercado relevante como valor**: só depois de 3 e 4, como campo da ficha preenchido por IA com trecho literal e `id_execucao`, para acompanhar a evolução do que o CADE adotou.

## 6. Decisões suas

- **O que junta processos num caso:** decidido em 14/12/2026, a princípio, só a anexação (`annexed`), com a regra `anexacao_provisoria`. Antes se cogitava `restricted_appendix`; `document_moved` é incerto; citação nunca junta.
- **Quais documentos ganham ficha:** todos os 1.571, ou só os tipos relevantes? (495 são e-mails, 259 certidões.)
- **O "etc." da ficha:** que outras colunas (partes, advogados, valor da operação, resultado)?
- **Por onde começar.**

## 7. Andamento

| Passo | Estado |
|---|---|
| 1. Proveniência e `[ai_runner]` | **feito**: `case_timeline_builds.git_commit` e `code_modified` (esquema 12); `case_ai_proposals.model_id`, `effort`, `runner_version`, `git_commit`, `code_modified` (versão 3); `run_toolkit.code_version` compartilhado; `[ai_runner]` no `config.toml`; o runner carimba modelo, esforço e versão em cada resposta. Migrações provadas numa cópia da base real (nenhuma linha perdida) |
| 2. `consolidado.sqlite3` | **feito** como pacote `case-consolidation` ([docs](case-consolidation/README.md)): 6 casos, 1.571 fichas de documento, 2.055 evidências, 38 execuções na base real; LCA em 10 documentos (6 com parecer) e mercado relevante em 43, iguais à base de processamento |
| 3. Painel lê o consolidado | **feito** (14/12/2026): views `painel_*` e `tools/atualizar_painel.sh`; as `v_dash_*` e o `export_dashboard_data` saíram. Em 15/12/2026 o painel passou a ler a própria base (tabelas `tela_*`, gravadas pelo `build`), sem a cópia de `publish`. Ver [dashboard_data_model.md](dashboard_data_model.md) |
| 4. Renomear e hierarquizar | **parcial**: `case-ai-packs` dividido em `answers/ < packs/ < storage/ < reports/` (ordem testada em `tests/test_package_boundaries.py`) e `consolidation.py` do case-ai-packs renomeado para `reports/combined_runs.py` (não confundir com o pacote `case-consolidation`). O `case-timeline-builder` já tinha a hierarquia e manteve nomes. **Falta**: renomear tabelas e views `case_timeline_*` e `v_case_timeline_*` cujo nome mente (ex.: `rite_history`), o que só vale junto com o passo 3 |
| 5. Separar a coleta | **não feito**: mexe em tabelas duráveis e na versão do esquema da coleta; só com migração provada e cópia (backup em `var/backups/cade_before_consolidado_20261210.sqlite3`) |
| 6. IA mais barata | **metade feita**: rito e complexidade não são mais perguntados quando uma regra já provou o valor em documento anterior (`caso_ja_provado_por_regra`; rito só pedido não conta). Na base real: pacotes de rito 26→14 e de complexidade 21→14. **Falta**: enxugar o texto fixo dos dossiês de jurisprudência (92% do que se envia) e juntá-los por processo citante, que muda o contrato de `import-answers` |

Nota sobre `logic_hash`: ele cobre só gatilhos, regras de texto e variáveis, **não** o código em geral; mudar o código sem mudar uma regra não o altera. É por isso que o commit (`git_commit`, `code_modified`) é gravado à parte, no build e em cada resposta de modelo. Nenhuma proposta ficou `stale` nesta rodada.

### Revisão do desenho (após a primeira entrega)

- **Entidade é linha, não coluna.** Os booleanos `lca_mencionada` e `lca_parecer` foram trocados por `participacao` e `caso_participacao` (entidade, tipo, relação, parte): quem a consultoria ou o escritório defende, se só foi mencionada ou emitiu parecer.
- **CNAE no processo**, não no documento: `processo_cnae` com só o declarado no Edital ou com dono provado; a view `caso_cnae` junta por caso.
- **`caso.situacao`**: `encerrado`, `em_tramitacao` ou `sem_prova`. A `phase` só segue instauração/arquivamento (PP, IA, PA); um AC encerrado por trânsito em julgado tem `phase` vazia.

### Segunda rodada (crítica por camada, 10/12/2026)

Os pontos de [critica_do_projeto.md](critica_do_projeto.md) estão na tabela "Andamento" daquele documento, e os estágios em [estagios_da_base.md](estagios_da_base.md). O que muda neste plano:

- **Versões:** o builder passou à **13** (`case_timeline_parties.name_key`, `case_timeline_documents.text_extractor`) e as propostas à **4** (o produtor entra na chave). Ambas foram ensaiadas numa cópia da base real e depois aplicadas, com backup em `var/backups/cade_antes_v13_ai_v4_20261210.sqlite3`.
- **Consolidado:** ganhou `parte`, `processo_relacao`, as views `caso_rito_historico` e `caso_rito_trajetoria`, `url`, `natureza_operacao`, `text_extractor`, `rito_de`, advogados em `participacao`, e divisão e seção do CNAE. A versão anterior é guardada a cada build.
- **Passo 1:** as 313 respostas de 10/12 foram importadas com o modelo exato e "runner anterior ao registro da versão".
- **Passos 3, 5 e 6:** continuam como estão acima.
