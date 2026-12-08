# Coleta pública do SEI/Cade

Execute os comandos na raiz do projeto. O programa consulta o catálogo local, encontra a coleta pendente para o mesmo caso ou período e retoma os itens ainda sem confirmação. Depois de uma coleta completa, a próxima execução faz uma nova observação da fonte.

## Comandos

Instale o ambiente com `uv sync --locked --package cade-collection`.

Para pesquisar todos os processos disponíveis e coletar suas autuações e listas de protocolos, execute

```sh
uv run --locked --package cade-collection cade-monitor discover
```

Para coletar as peças públicas de um processo, informe seu número

```sh
uv run --locked --package cade-collection cade-monitor collect 08700.002228/2024-34
```

Para pesquisar todos os processos, coletar suas autuações e baixar as peças públicas, execute

```sh
uv run --locked --package cade-collection cade-monitor collect
```

Para escolher um período inclusivo, use

```sh
uv run --locked --package cade-collection cade-monitor collect --from 2026-11-26 --to 2026-12-08
```

A consulta padrão percorre todos os tipos publicados pelo formulário, sem recorte de datas. Primeiro salva a lista encontrada, depois visita cada URL de processo. `--type` aceita código ou trecho do nome de um tipo. As chaves `ordinary_merger` e `summary_merger` também estão disponíveis como atalhos no TOML.

`discover` também aceita `--from` e `--to`. Ao informar datas, forneça ambas. Os períodos extensos são divididos em janelas configuráveis. A restrição do período na pesquisa do SEI segue o campo do formulário. Na consulta local, o período filtra a `data_registro` extraída da autuação.

Para consultar os processos já encontrados, execute

```sh
uv run --locked --package cade-collection cade-monitor cases
```

Repita o comando após uma interrupção. A identificação da execução é interna e automática. O SQLite registra cada página e peça confirmada, a cobertura e os motivos das pendências. Para pedir uma revalidação explícita dos documentos já baixados, acrescente `--revisit` ao comando `collect`.

Para filtrar o acervo local por interessado, tipo, data de registro e unidade, execute

```sh
uv run --locked --package cade-collection cade-monitor cases --interested "Empresa" --type "Concentração" --from 2026-01-01 --to 2026-12-31 --unit SG
```

## Dados coletados

A base `data/sei/acervo.sqlite3` tem uma única tabela, `processos`. Cada número de processo ocupa uma linha, preenchida pela descoberta, pela autuação e pelos downloads. As colunas `interessados`, `protocolos` e `andamentos` guardam listas JSON.

| Colunas | Conteúdo |
| --- | --- |
| Identificação e metadados | `numero_processo`, `id_sei`, `tipo`, `codigo_tipo`, `data_registro`, `data_inclusao`, `unidade`, `url`, origem da pesquisa e indicação de autuação coletada. |
| `interessados` | Processo e nome literal de cada interessado. |
| `protocolos` | Processo, número do protocolo, `id_documento_sei`, tipo, datas do documento e do registro, unidade, URL, acesso e caminho do original baixado. |
| `andamentos` | Processo, ordem, data/hora, unidade e descrição integral exibida. |

`data_registro` vem da autuação. `data_inclusao` preserva a informação da pesquisa quando exibida. As datas estruturadas usam `AAAA-MM-DD`. `id_sei` preserva o identificador interno quando exposto pela página ou URL. Se a fonte oferece apenas um link cifrado, o campo fica vazio. `numero_processo` preserva o número público.

As listas de protocolos incluem documentos públicos, peças restritas e referências a processos relacionados. Os campos ausentes na fonte ficam vazios. Os documentos com URL pública são baixados pelo comando `collect`.

A lista completa é exportada em `data/sei/processos.jsonl`. Cada processo visitado também possui um `processo.json` com autuação, interessados, protocolos e andamentos na sua pasta.

```sql
SELECT numero_processo, id_sei, tipo, data_registro, url
FROM processos
WHERE tipo LIKE '%Concentração%'
  AND data_registro >= '2026-01-01';

SELECT p.numero_processo, pr.value->>'numero_protocolo' AS numero_protocolo,
       pr.value->>'caminho_original' AS caminho_original
FROM processos AS p, json_each(p.protocolos) AS pr;
```

## Arquivos por contexto

As raízes são definidas no [config.toml](config.toml) e resolvidas a partir da pasta desse arquivo. Passe `--config caminho/config.toml` após o subcomando para usar outra instalação.

```text
var/
  data/sei/
    acervo.sqlite3
    processos.jsonl
    cases/<numero-do-processo>/
      processo.json
  cache/sei/
    cases/<numero-do-processo>/inventory_snapshots/<sha256>.html
    cases/<numero-do-processo>/documents/<numero-sei>/<sha256>.pdf
    unprocessed/<sha256>
    document_downloads/<arquivo-em-transferencia>.part
    catalog/collection.sqlite3
    search_sessions/<contexto-da-busca>/<assinatura>.cookies
  logs/sei/
    cases/<numero-do-processo>/<instante>_collect_<tentativa>.log
    searches/<periodo>/<tipo>/<instante>_discover_<tentativa>.log
```

O estado técnico de retomada fica no cache. A base em `data` expõe os processos e seus registros de negócio. O formulário e as listagens HTML são descartados após a leitura. O cache guarda os processos encontrados e a próxima página para retomada. Os arquivos brutos e as transferências parciais ficam no cache. Os caminhos de originais já confirmados em instalações anteriores continuam válidos.

Na abertura de uma instalação anterior, o código transfere os catálogos técnicos para o cache e reconstrói os registros disponíveis nos snapshots preservados. Os catálogos anteriores ficam em `cache/sei/catalog/previous_layout`.

Os comandos retornam 0 em sucesso, 1 em caso de pendência ou falha e 2 para argumentos inválidos. HTTP 429 e 503 com prazo de espera persistem a próxima consulta permitida. Bloqueios e CAPTCHA suspendem a fonte. O comando `resume-source` permite liberar a fonte após conferir o acesso.

## Código e verificação

O workspace segue a estrutura do [guia de monorepos com uv](https://pydevtools.com/handbook/how-to/how-to-set-up-a-python-monorepo-with-uv-workspaces/). A raiz virtual define os membros, um único `uv.lock` e uma única `.venv`. Cada pacote tem seu próprio `pyproject.toml`, código em `src/` e testes.

```text
pyproject.toml
uv.lock
config.toml
packages/
  cade-collection/
    pyproject.toml
    src/cade_collection/
      cli.py
      command_execution.py
      collection_commands.py
      case_collection.py
      acervo_processos.py
      autuacao.py
      reconstruir_acervo.py
      collection_catalog.py
      configuration.py
      sei_http_session.py
      sei_parsing.py
      snapshot_capture.py
      collection_logging.py
      exceptions.py
    tests/
  cade-shared/
    pyproject.toml
    src/cade_shared/
      atomic_files.py
      html_tree.py
      http_models.py
      process_numbers.py
    tests/
```

`cade-collection` contém toda a etapa de coleta, incluindo configuração, acesso ao SEI, descoberta, autuação, protocolos, captura de documentos, acervo consultável e retomada. Depende de `cade-shared` por uma origem local `workspace = true`.

`cade-shared` oferece componentes importáveis pelas próximas etapas. Seus módulos têm responsabilidades explícitas e funcionam independentemente do coletor.

| Módulo compartilhado | Uso |
| --- | --- |
| `atomic_files` | Gravar bytes ou copiar arquivos com promoção atômica no destino. |
| `html_tree` | Ler HTML e recuperar texto ou elementos por classe CSS. |
| `http_models` | Representar requisições e respostas, inclusive downloads temporários. |
| `process_numbers` | Validar, normalizar e formatar números de processo. |

Para instalar todos os membros, execute

```sh
uv sync --locked --all-packages
```

Para instalar apenas a coleta com suas dependências, execute

```sh
uv sync --locked --package cade-collection
```

Execute os testes de cada membro a partir da raiz

```sh
uv run --locked --package cade-shared python -m unittest discover -s packages/cade-shared/tests -v
uv run --locked --package cade-collection python -m unittest discover -s packages/cade-collection/tests -v
```

O projeto seleciona Python 3.12 por padrão e aceita 3.12 a 3.14.
# monitoramento_cade
