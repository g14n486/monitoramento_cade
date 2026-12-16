# Monitoramento CADE — coleta pública do SEI

Pipeline descrito em `proposta_de_arquitetura_pipeline_cade.md` (documento de proposta, mantido fora deste repositório), em etapas (veja [`docs/methodology.md`](docs/methodology.md)):

0. **Coleta** (`sei-collector`): coletar, de forma determinística e retomável, tudo o que a Pesquisa Pública do SEI/CADE expõe sobre cada processo, em uma base SQLite única. Sem LLM e sem OCR.
1. **Construção** (`case-timeline-builder`): a partir da base e das peças baixadas (texto por `pdftotext`), monta a linha do tempo, a cronologia de fatos (mudança de rito e de classe), os papéis das partes e a atuação de advogados e consultorias, cada fato com o documento que o prova. Sem IA.
2. **Auditoria**: `mentions` e os dicionários de `dict/` para conferir o que as regras leem.
3. **Preenchimento assistido** (`case-ai-packs`): pacotes de um documento por pergunta, dossiês de citação (indícios de jurisprudência) e pacotes de **leitura por documento** no esquema das fichas; conferência das respostas e promoção confirmada por pessoa; não chama modelo nem rede.
4. **Execução do modelo** (`case-ai-runner`): responde os pacotes com `claude-haiku-5-5` pelo CLI do Claude Code e grava as respostas, com tudo o que o CLI mede, para a etapa 3 conferir; cada leitura por documento numa pasta própria. Resumo: [`docs/resumo_jurisprudencia_ia.md`](docs/resumo_jurisprudencia_ia.md).
5. **Consolidação** (`case-consolidation`): escreve a base que o painel lê, com fichas de documento e de caso, evidência e execução e, a partir das leituras por documento, a ficha do processo em SQL. Leitura por documento (construída em 16/12/2026, ainda sem leitura real): [`docs/leitura_por_documento.md`](docs/leitura_por_documento.md).

**Documentação:** comece por [`docs/README.md`](docs/README.md), a árvore de todas as páginas, da visão geral a cada etapa.

As seções abaixo detalham a etapa 0.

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
Dados para o painel: [`docs/dashboard_data_model.md`](docs/dashboard_data_model.md).

## Instalação e testes

```sh
uv sync --locked --all-packages
tools/check.sh
```

Tudo o que o código usa vem com esse `uv sync`, exceto os programas da tabela abaixo: dependências declaradas no `pyproject.toml` de cada pacote e travadas no `uv.lock`, com wheels para Linux, macOS e Windows. Nada se instala pelo gerenciador de pacotes do sistema. O OCR é um extra pesado (cerca de 300 MB, com `rapidocr` e `onnxruntime`, modelos dentro da wheel): `uv sync --locked --all-packages --extra ocr`.

Programas fora do Python que o código chama, cada um com o motivo (o teste `tests/test_external_programs.py` falha se aparecer outro):

| Programa | Por quê | Sem ele |
|---|---|---|
| `git` | proveniência: o commit que gerou cada linha | a versão do código fica desconhecida; nada quebra |
| `claude` | o acesso ao modelo, só no `case-ai-runner`; rodar é decisão do dono do projeto | a etapa do modelo não roda; as demais, sim |
| `pdftotext` | **dívida**: a leitura de PDF ainda usa o poppler do sistema; a troca pelo `pypdfium2`, já declarado, está pendente de medir que não muda o que se extrai | o PDF fica sem texto, marcado como ilegível, e nada é inventado |

Os testes ficam em cada pacote (`packages/<pacote>/tests/`), mais os de integração e de fronteira em `tests/`; `tools/check.sh` roda tudo. Eles não acessam a rede: usam trechos reais (anonimizados) do portal em `packages/sei-collector/tests/fixtures/sei/` e um portal falso (`packages/sei-collector/tests/support.py`).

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

# Baixar também os tipos de peça de collection.skip_document_types, se a lista tiver algum (hoje está vazia: coleta tudo)
uv run sei-collector collect --pending --all-documents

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
- `collect` baixa todas as peças. `collection.skip_document_types` permite deixar tipos de fora (a lista está vazia desde 10/12/2026: a amostra se limita na leitura, não na coleta); `--all-documents` inclui esses tipos. O resumo conta essas peças em `fora_do_escopo`.
- `stdout` emite somente JSON (resumo da execução, com o tráfego enviado ao portal em `traffic`); progresso e erros vão para `stderr` e para o log.

## Onde ficam os dados, o cache e os logs

```text
var/
  data/
    cade.sqlite3                          # base única (SQLite STRICT, WAL, esquema versionado)
    sei/documents/<processo>/<id>_<sha>.pdf
  cache/sei/
    search_form.html                      # último formulário de pesquisa válido
    cases/<processo>/case_page.html       # página do caso (reuso por case_page_refresh_days)
    cases/<processo>/historico/<sha256>.html  # cada versão distinta já vista da página do caso
    cases/<processo>/historico/capturas.tsv   # quando cada versão foi capturada (só muda quando a página muda)
    failed_pages/<data>_<alvo>.html       # HTML que não passou no parser, para diagnóstico
    challenges/<data>_<tipo>.html         # página de desafio (CAPTCHA/bloqueio) que suspendeu a fonte
    traffic_session.json                  # requisições e bytes desde o último descanso
  logs/sei/
    <data>_<comando>_<run>.log            # log da execução, gravado em tempo real
    latest.log -> ...                     # aponta para a execução mais recente
```

- **Logs**: biblioteca padrão `logging`; cada módulo usa `logging.getLogger(__name__)` e a execução anexa um único arquivo ao logger raiz (`tail -f var/logs/sei/latest.log`). A mesma informação fica em `collection_runs` / `collection_errors`.
- **Cache**: só HTML útil. Cookies ficam em memória; não há cabeçalhos, JSON duplicado nem bancos secundários.
- **Diagnóstico**: toda falha de leitura grava o HTML recebido em `failed_pages/` e cita o caminho na mensagem de erro (log, `collection_errors` e resumo final).

## Boas práticas com o portal

Intervalo mínimo entre requisições, `Retry-After`, orçamento de tentativas e limites de download vêm de `config.toml`. Depois de `session_max_requests` requisições ou `session_max_mib` MiB seguidos, a coleta **descansa** `session_rest_minutes` e continua sozinha. Foi o volume contínuo de peças que provocou o único desafio já observado. HTTP 403 ou página de desafio (CAPTCHA) **suspendem a fonte** até `resume-source`; o programa não tenta contornar o desafio (não zera cookies nem `click`, não troca IP ou User-Agent, não resolve CAPTCHA). Detalhes: [`docs/sei_portal.md`](docs/sei_portal.md#volume-e-bloqueio).
Como o portal funciona (filtro `partialfields`, codificação, estrutura das páginas, frases dos andamentos): [`docs/sei_portal.md`](docs/sei_portal.md).

## Estrutura do repositório

| Pacote | Papel |
|---|---|
| `packages/run-toolkit` | base de toda etapa: configuração (`config.toml`), erros-base, gravação atômica de arquivos, log da execução |
| `packages/cade-text` | texto do portal e das peças: decodificação dos bytes, comparação sem acento, árvore HTML tolerante, texto e posições de cada PDF ou HTML e o depósito `<data>/textos` |
| `packages/cade-dictionaries` | os dicionários editáveis de `dict/` (escritórios, consultorias, termos) lidos e conferidos, suas versões na base e as sugestões que uma pessoa decide |
| `packages/cade-case-store` | a base SQLite única: esquema, modelos, repositórios, consultas e identificadores de processo |
| `packages/sei-collector` | tudo que é específico do SEI: `portal/` (cliente HTTP, consulta, parsers, análise de andamentos, cache) e `collection/` (descoberta, coleta, progresso), CLI `sei-collector` |
| `packages/case-ai-packs` | preenchimento assistido: pacotes de contexto por documento (JSONL) para as linhas que as regras não preencheram, conferência das respostas e promoção confirmada por pessoa; CLI `case-ai-packs`; veja [`docs/case-ai-packs/README.md`](docs/case-ai-packs/README.md) |
| `packages/case-consolidation` | consolidação: lê as tabelas do builder e do case-ai-packs por SQL e escreve `../data/consolidado.sqlite3`, pasta comum com o painel, que a lê ali mesmo (fichas de documento e de caso, evidência, execução, leituras por documento e a ficha do processo); CLI `case-consolidation build` e `fichas` ([docs](docs/case-consolidation/README.md)) |
| `packages/case-ai-runner` | execução do modelo: lê os pacotes JSONL, chama `claude -p` (Haiku, sem ferramentas) e grava as respostas e o uso medido; retomável; CLI `case-ai-runner` |
| `../dashboard` | o painel web (Vue, ECharts e um servidor node): lê a base consolidada onde `[consolidacao] base` diz e responde à tela; portas em `[painel]`; `npm run dev` dentro de `../dashboard/` ([README](../dashboard/README.md)) |
| `packages/case-timeline-builder` | linha do tempo do processo: variáveis que mudam no tempo, preenchidas pelos metadados e a partir de documentos específicos; CLI `case-timeline-builder` |

Linha do tempo (`case-timeline-builder`): [`docs/case-timeline-builder/README.md`](docs/case-timeline-builder/README.md). Resumo: `uv run case-timeline-builder build` · `to-fill --variable <v> --document-kind <tipo>` · `record …` · `show <processo> --as-of <data>` · `participations --entity "LCA Consultores"` · `observations --unattributed` · `dictionaries` · `docs --check`. Dicionários editáveis: [`dict/README.md`](dict/README.md) (usados por qualquer etapa).

Novas fontes (por exemplo `dou-collector`) entram como pacotes próprios que dependem das bibliotecas (`run-toolkit`, `cade-text`, `cade-case-store` e, se lerem dicionários, `cade-dictionaries`) e escrevem na mesma base.
Arquitetura, fluxo e fronteiras entre pacotes: [`docs/architecture.md`](docs/architecture.md). Metodologia, premissas e etapas: [`docs/methodology.md`](docs/methodology.md). Próximas etapas (triagem, extração com LLM): proposta de arquitetura, seções 4 e 5.

## Scripts em `tools/`

| Script | Para quê |
|---|---|
| `check.sh` | verifica tudo: lint, testes de cada pacote, testes do painel e documentação gerada |
| `atualizar_painel.sh` | refaz o que o painel lê a partir do que já foi coletado (builder, consolidado e `ficha.md`); nunca coleta |
| `ler_documentos.sh` | leitura por documento na ordem certa (âncoras, depois o restante; importação entre as duas), depois consolidado e `ficha.md`. Sem `--executar`, só mostra o que falta; com ele, chama o modelo ([leitura por documento](docs/leitura_por_documento.md)) |
| `collect_reference_cases.sh` | coleta, um a um e com pausa, os processos de `tools/reference_cases.txt` (um de cada tipo); para no primeiro desafio de acesso. Usa o programa `sqlite3` para ler a suspensão da fonte |
| `export_case_fixture.py` | exporta um processo da base como fixture anonimizada ([amostras e fixtures](docs/case-timeline-builder/fixtures.md)) |
| `base_de_exemplo.py` | escreve uma base consolidada pequena (com as `tela_*`) a partir da semente dos testes da consolidação; o `check.sh` roda sobre ela os testes do painel que precisam de base real |
| `gabarito.py` | gabarito humano: a planilha que uma pessoa preenche (`modelo`) e o acerto do sistema contra ela (`avaliar`), por campo ([validação de padrões](docs/validacao_de_padroes.md)) |
