# Arquitetura da coleta

## Pacotes (workspace `uv`)

Três pacotes: `cade-core` (base comum), `sei-collector` (coleta, abaixo) e `case-timeline-builder` (linha do tempo do processo: variáveis preenchidas a partir de documentos específicos; ver [case-timeline-builder/README.md](case-timeline-builder/README.md)). O fluxo entre eles é pela base SQLite: o coletor escreve, o construtor da linha do tempo lê as tabelas do coletor e escreve tabelas próprias.

```text
cade-core                      sei-collector  (depende de cade-core)
├─ config.py        TOML → dataclasses imutáveis      ├─ cli.py / commands.py        argumentos e execução
├─ database.py      SQLite, versão do esquema, trava  ├─ collector.py                orquestra uma execução
├─ schema.py        DDL STRICT + view                 ├─ discovery.py                pesquisa paginada + checkpoints
├─ case_repository  gravação de processos             ├─ search_windows.py           tipo × janelas de datas
├─ case_details_writer  filhos (upsert por chave)     ├─ search_query.py             filtro `partialfields`
├─ case_queries.py  leitura/hidratação/pendências     ├─ search_parser.py            formulário e resultados
├─ run_repository   execuções, checkpoints, pausas    ├─ case_collection.py          página do caso (cache → rede → base)
├─ run_logger.py    arquivo de log + resumo           ├─ case_page_parser.py         autuação, protocolos, andamentos
├─ progress.py      contadores em tempo real          ├─ movement_analyzer.py        regras sobre os andamentos
├─ html_tree.py     HTML tolerante → ElementTree      ├─ document_collection.py      download das peças públicas
├─ identifiers.py   número de processo                ├─ document_storage.py         gravação atômica + SHA-256
├─ http_models.py   requisição/resposta neutras       ├─ http_client.py              HTTP educado, pausas, desafios
└─ models.py        objetos de valor                  └─ page_cache.py / sei_dates.py / errors.py
```

Regras (verificadas por `tests/test_package_boundaries.py`): `cade-core` não importa nenhum coletor nem `case_timeline_builder`; um coletor não importa outro nem `case_timeline_builder`; `case-timeline-builder` não importa coletor nem rede (`requests`, `httpx`, `urllib`, `http`, `socket`); só existem os três pacotes; nenhum módulo (em qualquer subpasta) passa de 260 linhas.

## Fluxo de uma execução

```text
CLI ─► trava de escrita (var/data/.cade.lock) ─► abre log da execução ─► retoma/cria collection_runs
  │
  ├─ discover_in_windows   formulário → janelas (tipo × período) → POST com partialfields → páginas via link "Próxima"
  │                        cada página: upsert em `cases` + checkpoint (índice, URL seguinte, total esperado)
  ├─ para cada processo    CasePageCollector: cache fresco + já na base? reutiliza
  │                        senão: baixa → parse → grava cache e base numa transação
  └─ (collect) para cada peça pública não cancelada e ainda não baixada: baixa → valida formato → grava arquivo → registra SHA-256
```

- **Falhas não derrubam a execução.** Qualquer `RECOVERABLE_ERRORS` em janela, página de caso ou documento vira linha em `collection_errors`, linha no log e item do resumo final; a coleta segue.
- **Pausas da fonte derrubam a execução de propósito.** HTTP 403, desafio de acesso ou cooldown (`Retry-After`) lançam `SourcePausedError`: o estado fica em `source_controls`, a execução termina com `paused_by_source` e código de saída 1. Depois de revisar, `sei-collector resume-source`.
- **Retomada.** Um novo comando com o mesmo escopo reaproveita a execução anterior se ela terminou com erro/pausa: janelas concluídas são puladas, janelas interrompidas continuam de onde pararam, documentos já baixados não são baixados de novo.
- **Releitura da página do caso** faz *upsert* por chave natural (nº do documento, id do andamento); nada é apagado e recriado, então `first_seen_at` é preservado.

## Convenções

- **Log**: `logging.getLogger(__name__)` em cada módulo; `open_run_log` anexa um `FileHandler` ao logger raiz durante a execução e atualiza `latest.log`. Não há loggers passados como parâmetro.
- **Cache** (`var/cache/sei`): somente HTML útil — formulário, `case_page.html` por processo, `failed_pages/`. Cookies só em memória. Escrita sempre atômica (`.part` + `rename`).
- **Dados** (`var/data`): base SQLite e arquivos originais. A base não tem JSON para entidades relacionáveis; datas são ISO-8601.
- **Erros**: exceções tipadas em `cade_core.exceptions`; mensagens de parse citam o HTML guardado em `failed_pages/`. Os parsers validam contagens declaradas pelo portal (resultados da pesquisa, "N registros" das listas) e rejeitam a página se divergirem — mudança de layout vira erro visível, não dado errado.
- **Esquema**: `PRAGMA user_version` guarda a versão. Uma base de outra versão é recusada com mensagem explícita (não há migração automática; arquive a base antiga ou escreva uma migração dedicada).

## Como acrescentar uma fonte (ex.: DOU)

1. Criar `packages/dou-collector` dependendo de `cade-core` (acrescentar o nome em `forbidden_by_package` e em `test_no_legacy...` no teste de fronteiras).
2. Seção própria em `config.toml` (`[sources.dou]`) e dataclass em `cade_core/config.py`.
3. Reaproveitar `RunRepository` (execuções, pausas por fonte), `open_run_log`, `ProgressReporter`, `HtmlTree`, `write_file_atomically`.
4. Tabelas novas no `schema.py` (incrementando `SCHEMA_VERSION`) ligadas a `cases.case_id` quando houver processo.

## Fora do escopo

Leitura do texto das peças (extração de texto/OCR) e a tabela de atuação interna (proposta, seções 3-B, 3-C e 4). A base já traz o que essas etapas precisam: arquivos originais com hash, `document_type`, unidade, datas, cancelamento e a timeline categorizada; e `case-timeline-builder` lista, por variável e tipo de documento, as peças a ler (`to-fill`) e guarda o valor lido (`record`), sem presumir quem ou o que o lê.
