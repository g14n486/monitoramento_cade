# Monitoramento CADE — coleta pública do SEI

Etapa 1 do pipeline descrito em [`proposta_de_arquitetura_pipeline_cade.md`](proposta_de_arquitetura_pipeline_cade.md):
**coletar, de forma determinística e retomável, tudo o que a Pesquisa Pública do SEI/CADE expõe sobre cada processo**
e guardar em uma base SQLite única. Não há LLM, OCR nem leitura de PDF nesta etapa — isso vem depois e consumirá a base e os arquivos produzidos aqui.

## O que é coletado

| Origem no portal | Dados guardados | Tabela |
|---|---|---|
| Listagem da pesquisa | número, tipo, unidade (sigla e nome), data de inclusão, link público | `cases` |
| Autuação | id SEI, tipo, data de registro, interessados, demais atributos | `cases`, `case_interested_parties`, `case_attributes` |
| Lista de Protocolos | nº SEI, tipo de documento, data do documento, data de registro, unidade, acesso (público / restrito / processo relacionado), cancelamento, link | `case_protocols` |
| Lista de Andamentos | data/hora (ISO-8601), unidade, descrição, categoria do evento, documento citado | `case_movements` |
| Andamentos → regras | acessos externos concedidos/cancelados (advogados), apartados restritos, status (ativo/arquivado) | `case_external_accesses`, `related_cases`, `cases.case_status` |
| Documentos públicos | arquivo original (PDF/HTML/ZIP) com SHA-256, formato, tamanho, versões | `protocol_files`, `var/data/sei/documents/` |
| Operação | execuções, checkpoints de paginação, erros, pausas da fonte | `collection_runs`, `search_checkpoints`, `collection_errors`, `source_controls` |

`first_seen_at` em protocolos e andamentos registra **quando o monitor viu pela primeira vez** cada item; ele é preservado quando a página do caso é relida.
Detalhes e SQL de exemplo: [`docs/data_model.md`](docs/data_model.md).

## Instalação e testes

```sh
uv sync --locked --all-packages
uv run python -m unittest discover -s tests
```

Os testes não acessam a rede: usam trechos reais (anonimizados) do portal em `tests/fixtures/sei/` e um portal falso (`tests/support.py`).

## Uso

```sh
# Listar processos de um tipo/período e ler a página de cada caso (sem baixar anexos)
uv run sei-collector discover --type summary_merger --from 2026-11-26 --to 2026-12-08

# Mesmo escopo, baixando também as peças públicas
uv run sei-collector collect --type ordinary_merger --from 2026-01-01 --to 2026-12-08

# Um processo específico
uv run sei-collector collect 08700.011814/2026-31

# Completar o que já está na base (páginas de caso e peças que faltam), sem pesquisar de novo
uv run sei-collector collect --pending

# Consultar a base (uma linha JSON por processo, com timeline completa)
uv run sei-collector cases --interested "Mitsubishi" --type "Sumário" --from 2026-01-01 --to 2026-12-31 --unit SG

# Liberar a fonte depois de revisar um bloqueio/CAPTCHA
uv run sei-collector resume-source
```

Reler as páginas já em cache, sem acessar a rede (após corrigir um parser):

```sh
uv run sei-collector reparse [08700.011814/2026-31]
```

- `--type` aceita os apelidos de `config.toml` (`ordinary_merger`, `summary_merger`), um código do formulário ou parte do nome. Sem `--type`, **todos** os tipos do formulário (dezenas, incluindo administrativos) são percorridos — prefira sempre informar o tipo.
- Períodos são divididos em janelas de `collection.window_days` dias; cada janela é um ponto de retomada.
- Repetir o mesmo comando **retoma** a execução anterior que terminou com erro ou pausa; `--revisit` ignora o cache e relê páginas e documentos (versões novas de um arquivo são guardadas ao lado das antigas).
- `stdout` emite somente JSON (resumo da execução); progresso e erros vão para `stderr` e para o log.

## Onde ficam os dados, o cache e os logs

```text
var/
  data/
    cade.sqlite3                          # base única (SQLite STRICT, WAL, esquema versionado)
    sei/documents/<processo>/<id>_<sha>.pdf
  cache/sei/
    search_form.html                      # último formulário de pesquisa válido
    cases/<processo>/case_page.html       # página do caso (reuso por inventory_max_age_hours)
    failed_pages/<data>_<alvo>.html       # HTML que não passou no parser, para diagnóstico
  logs/sei/
    <data>_<comando>_<run>.log            # log da execução, gravado em tempo real
    latest.log -> ...                     # aponta para a execução mais recente
```

- **Logs**: biblioteca padrão `logging`; cada módulo usa `logging.getLogger(__name__)` e a execução anexa um único arquivo ao logger raiz (`tail -f var/logs/sei/latest.log`). A mesma informação fica em `collection_runs` / `collection_errors`.
- **Cache**: só HTML útil. Cookies ficam em memória; não há cabeçalhos, JSON duplicado nem bancos secundários.
- **Diagnóstico**: toda falha de leitura grava o HTML recebido em `failed_pages/` e cita o caminho na mensagem de erro (log, `collection_errors` e resumo final).

## Boas práticas com o portal

Intervalo mínimo entre requisições, `Retry-After`, orçamento de tentativas e limites de download vêm de `config.toml`. HTTP 403 ou página de desafio (CAPTCHA) **suspendem a fonte** até `resume-source`; o programa não tenta contornar o desafio.
Como o portal funciona (filtro `partialfields`, codificação, estrutura das páginas, frases dos andamentos): [`docs/sei_portal.md`](docs/sei_portal.md).

## Estrutura do repositório

| Pacote | Papel |
|---|---|
| `packages/cade-core` | independente de fonte: configuração, SQLite (esquema, repositórios, consultas), logging de execução, progresso, parsing de HTML, identificadores de processo |
| `packages/sei-collector` | tudo que é específico do SEI: cliente HTTP, consulta de pesquisa, parsers, análise de andamentos, descoberta, coleta, CLI `sei-collector` |
| `packages/case-timeline-builder` | linha do tempo do processo: variáveis que mudam no tempo, preenchidas pelos metadados e a partir de documentos específicos; CLI `case-timeline-builder` |

Linha do tempo (`case-timeline-builder`): [`docs/case-timeline-builder/README.md`](docs/case-timeline-builder/README.md). Resumo: `uv run case-timeline-builder build` · `to-fill --variable <v> --document-kind <tipo>` · `record …` · `show <processo> --as-of <data>` · `participations --entity "LCA Consultores"` · `observations --unattributed` · `dictionaries` · `docs --check`. Dicionários editáveis: [`dict/README.md`](dict/README.md) (usados por qualquer etapa).

Novas fontes (por exemplo `dou-collector`) entram como pacotes próprios que dependem de `cade-core` e escrevem na mesma base.
Arquitetura, fluxo e fronteiras entre pacotes: [`docs/architecture.md`](docs/architecture.md). Próximas etapas (triagem, texto, extração com LLM): proposta de arquitetura, seções 4 e 5.
