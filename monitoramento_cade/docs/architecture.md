[Documentação](README.md) › Arquitetura

# Arquitetura da coleta

## Pacotes (workspace `uv`)

Oito pacotes (etapas e metodologia em [methodology.md](methodology.md)): quatro **bibliotecas** abaixo de toda etapa e quatro pacotes de **etapa**, numerados como as etapas da [metodologia](methodology.md). Um pacote por momento do processo, não por número: a auditoria (etapa 2) é um comando do builder sobre as mesmas regras, e a execução do modelo (etapa 4) é a pasta `runner/` da etapa de IA, que prepara as perguntas, as responde e confere as respostas. Nenhum nome repete o que o projeto já diz (`cade-`) nem o que a pasta já diz: as tabelas `case_timeline_*` e `case_ai_*` ficam com os nomes antigos, porque renomeá-las pede migrar a base.

| Pacote | Camada | Papel |
|---|---|---|
| `run-toolkit` | biblioteca | configuração, `ExpectedError`/`ConfigurationError`, gravação atômica, relógio, saída JSON, versão do código, `[leitura]`; só o que mais de uma etapa usa (o log da execução ficou na coleta) |
| `document-text` | biblioteca | texto do portal e das peças: decodificação dos bytes, comparação sem acento, árvore HTML tolerante, texto e posições de um PDF ou HTML (`pdftotext`, `pypdfium2`) e o depósito `<data>/textos` que os guarda |
| `case-store` | biblioteca (depende de `run-toolkit`) | esquema, banco, modelos, repositórios, consultas, identificadores |
| `dictionaries` | biblioteca (depende das três acima) | as tabelas que pessoas editam (`dict/*.csv`) lidas e conferidas, as versões delas na base e as sugestões que uma pessoa aceita ou rejeita |
| `sei-collector` | etapa 0: coleta | `portal/` fala com o SEI; `collection/` orquestra execuções |
| `timeline-builder` | etapas 1 e 2: construção por regra e auditoria | gatilhos, eventos, participações, partes e o resumo de cada caso, cada fato com o documento que o prova; `mentions` audita o que as regras leem |
| `ai-reading` | etapas 3 e 4: preenchimento assistido e execução do modelo | pacotes de contexto (por documento e dossiês de citação), pacotes de **leitura por documento** (`by_document/`), conferência das respostas e promoção confirmada por pessoa; `runner/` (comandos `pending` e `run`) chama o modelo pelo CLI do Claude Code (`claude -p`, Haiku por padrão) e grava as respostas, com tudo o que o CLI mede, cada leitura por documento numa pasta própria (`<data>/leituras/`): só arquivos, sem base |
| `consolidation` | etapa 5: consolidação | lê as tabelas do builder e do `ai-reading` por SQL e escreve `consolidado.sqlite3` (fichas, evidência, execução, leituras por documento, a ficha do processo que o SQL faz delas e as tabelas `tela_*` do painel); sem importar o código deles |

A seção `[leitura]` do `config.toml` é lida pela etapa de IA (pacotes e `runner/`) e pela consolidação, por isso o carregador fica no `run-toolkit` (`reading_settings.py`). Fluxo e tabelas da leitura por documento: [leitura_por_documento.md](leitura_por_documento.md).

```text
sei-collector
├─ cli.py / commands.py          argumentos e execução
├─ errors.py                     erros do portal (pausa, desafio, parse) e quais a execução sobrevive
├─ portal/                       tudo que toca o SEI e não conhece execuções
│   ├─ http_client.py            HTTP educado, pausas, desafios        ├─ search_query.py / search_parser.py / search_windows.py
│   ├─ traffic.py                tráfego por tipo, sessão e descanso
│   ├─ http_models.py            requisição/resposta neutras           ├─ case_page_parser.py   autuação, protocolos, andamentos
│   └─ page_cache.py / dates.py / movement_analyzer.py
└─ collection/                   orquestra (importa `portal/`, nunca o contrário)
    ├─ collector.py              uma execução                          ├─ discovery.py        pesquisa paginada + checkpoints
    ├─ case_collection.py        página do caso (cache → rede → base)  ├─ document_collection.py / document_storage.py
    ├─ document_scope.py         tipos de peça fora do download
    └─ case_reparse.py / progress.py
```

Regras (verificadas por `tests/test_package_boundaries.py`): `run-toolkit` e `document-text` não importam nenhum outro pacote do projeto; `case-store` importa só `run-toolkit`; `dictionaries` importa só as bibliotecas e nenhuma rede; uma etapa não importa outra, com uma exceção listada no teste: o `ai-reading` usa do `timeline-builder` só o vocabulário (`domain.*`), as tabelas (`timeline_tables`, `entry_storage`, `extraction_storage`) e `state_as_of`, que é o caminho do `record` quando uma pessoa confirma um valor; `timeline-builder` não importa coletor nem rede (`requests`, `httpx`, `urllib`, `http`, `socket`); `ai-reading` não importa coletor, consolidação, rede nem cliente de modelo; dentro dele, `runner/` não importa nenhum pacote do projeto além de `run-toolkit` (lê `[ai_runner]` do `config.toml`), nem `sqlite3` (fala com o modelo só pelo processo `claude`), e só `cli.py` chega a `runner/`; as pastas do builder e do `ai-reading` estão em camadas, e toda pasta nova precisa entrar na lista; `consolidation` não importa nenhuma outra etapa nem rede (as tabelas são o contrato); em `sei-collector`, `portal/` não importa `collection/`. A lista exata de pacotes também é testada.

## Fluxo de uma execução

```text
CLI ─► trava de escrita (var/data/.cade.lock) ─► abre log da execução ─► retoma/cria collection_runs
  │
  ├─ discover_in_windows   formulário → janelas (tipo × período) → POST com partialfields → páginas via link "Próxima"
  │                        cada página: upsert em `cases` + checkpoint (índice, URL seguinte, total esperado)
  ├─ para cada processo    CasePageCollector: cache fresco + já na base? reutiliza
  │                        senão: baixa → parse → grava cache e base numa transação
  └─ (collect) para cada peça pública, não cancelada, de tipo no escopo e ainda não baixada: baixa → valida formato → grava arquivo → registra SHA-256

toda requisição ─► descanso se a sessão gastou o orçamento (traffic_session.json) ─► intervalo mínimo (source_controls) ─► HTTP
```

- **Falhas não derrubam a execução.** Qualquer `RECOVERABLE_ERRORS` em janela, página de caso ou documento vira linha em `collection_errors`, linha no log e item do resumo final; a coleta segue.
- **Descanso não derruba a execução.** Depois de `session_max_requests` requisições ou `session_max_mib` MiB sem descanso, o cliente dorme `session_rest_minutes` e continua. A sessão fica gravada em arquivo, então execuções seguidas a compartilham. Motivo e números em [sei_portal.md](sei_portal.md#volume-e-bloqueio).
- **Pausas da fonte derrubam a execução de propósito.** HTTP 403, desafio de acesso ou cooldown (`Retry-After`) lançam `SourcePausedError`: o estado fica em `source_controls`, a execução termina com `paused_by_source` e código de saída 1. Depois de revisar, `sei-collector resume-source`.
- **Retomada.** Um novo comando com o mesmo escopo reaproveita a execução anterior se ela terminou com erro/pausa: janelas concluídas são puladas, janelas interrompidas continuam de onde pararam, documentos já baixados não são baixados de novo.
- **Releitura da página do caso** faz *upsert* por chave natural (nº do documento, id do andamento); nada é apagado e recriado, então `first_seen_at` é preservado.

## Convenções

- **Log**: `logging.getLogger(__name__)` em cada módulo; `open_run_log` anexa um `FileHandler` ao logger raiz durante a execução e atualiza `latest.log`. Não há loggers passados como parâmetro.
- **Cache** (`var/cache/sei`): somente HTML útil — formulário, `case_page.html` por processo, `failed_pages/`, `challenges/` (página de desafio recebida) — e o estado da sessão de tráfego (`traffic_session.json`). Cookies só em memória. Escrita sempre atômica (`.part` + `rename`).
- **Dados** (`var/data`): base SQLite e arquivos originais. A base não tem JSON para entidades relacionáveis; datas são ISO-8601.
- **Erros**: exceções tipadas: `run_toolkit.exceptions` (base), `case_store.errors` (banco) e `sei_collector.errors` (portal); mensagens de parse citam o HTML guardado em `failed_pages/`. Os parsers validam contagens declaradas pelo portal (resultados da pesquisa, "N registros" das listas) e rejeitam a página se divergirem — mudança de layout vira erro visível, não dado errado.
- **Esquema**: `PRAGMA user_version` guarda a versão. Uma base de outra versão é recusada com mensagem explícita (não há migração automática; arquive a base antiga ou escreva uma migração dedicada). As tabelas do builder e do ai-reading têm versão própria (`case_timeline_meta`, `case_ai_meta`) e só guardam a migração ainda necessária (hoje, a do ai-reading da 5 e da 6 para a 7); as anteriores saíram do código depois que a base real passou por elas, e o commit 653ba80 ainda as tem.

## Como acrescentar uma fonte (ex.: DOU)

1. Criar `packages/dou-collector` dependendo das bibliotecas (acrescentar o nome em `forbidden_by_package` e em `test_no_legacy...` no teste de fronteiras).
2. Seção própria em `config.toml` (`[sources.dou]`) e dataclass em `settings.py` do pacote novo (como `sei_collector/settings.py`).
3. Reaproveitar das bibliotecas `RunRepository` (execuções, pausas por fonte), `HtmlTree` e `write_file_atomically`. O log da execução (`collection/run_log.py`) e o progresso (`collection/progress.py`) são hoje só da coleta do SEI e moram em `sei-collector`: a segunda fonte é que os leva para o `run-toolkit`, no mesmo commit que passa a usá-los (uma etapa não importa outra).
4. Tabelas novas no `schema.py` (incrementando `SCHEMA_VERSION`) ligadas a `cases.case_id` quando houver processo.

## Fora do escopo

OCR de peças digitalizadas (o texto com camada de texto já é lido por `timeline-builder`) e a tabela de atuação interna (proposta, seções 3-B, 3-C e 4). A base já traz o que essas etapas precisam: arquivos originais com hash, `document_type`, unidade, datas, cancelamento e a timeline categorizada; e `timeline-builder` lista, por variável e tipo de documento, as peças a ler (`to-fill`) e guarda o valor lido (`record`), sem presumir quem ou o que o lê.
