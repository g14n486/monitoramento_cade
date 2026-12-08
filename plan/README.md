# Monitoramento do Cade

O piloto acompanha Atos de Concentração (AC) ordinários e sumários a partir do SEI/Cade. A entrega reúne processos, inventários de peças, originais públicos, texto pesquisável e fatos com evidência. O projeto é um monorepo Python com três membros em um workspace do `uv`. Cada membro tem seu próprio `pyproject.toml` e compartilha o `uv.lock` e o ambiente virtual da raiz. [Guia de monorepos Python do PyDevTools](https://pydevtools.com/handbook/how-to/how-to-set-up-a-python-monorepo-with-uv-workspaces/) · [Workspaces do uv](https://docs.astral.sh/uv/concepts/projects/workspaces/)

## Fluxo da rodada

| Comando proposto | O que faz | O que fica salvo |
| --- | --- | --- |
| `cade-monitor collect` | Consulta a base, pesquisa o SEI, lista as peças e baixa os originais públicos pendentes. | Cobertura por tipo e janela, inventário datado, versões e originais. |
| `cade-monitor process` | Lê texto nativo, aplica regras, concilia os resultados e registra lacunas. | Texto com localizadores, fatos com evidências e pendências. |
| `cade-monitor publish` | Valida cobertura, chaves, arquivos e citações. Exporta e promove a versão se passar nos controles. | Parquet, manifesto e relatório de cobertura. |
| `cade-enrich` | Em uma execução opcional, usa OCR nas páginas selecionadas e LLM nos campos ainda ambíguos. | Candidatos, pendências e identificador para a próxima publicação. |

Cada comando termina com um resumo. `collect` recebe o período e a chave de observação. `process` e `publish` usam essa chave para ler os resultados já gravados. O fluxo usa SQLite em disco local, um escritor por vez e quatro raízes de arquivos configuráveis. [Plano determinístico](deterministic_pipeline/README.md) · [Enriquecimento opcional](ai_enrichment/README.md) · [Operação](operations/pipeline_admin/README.md)

## Estrutura proposta

```text
cade-monitoring/
  pyproject.toml
  uv.lock
  .python-version
  config.toml
  packages/
    cade-core/
      pyproject.toml
      src/cade_core/
      tests/
    cade-pipeline/
      pyproject.toml
      src/cade_pipeline/
      tests/fixtures/sei/
    cade-enrichment/
      pyproject.toml
      src/cade_enrichment/
      tests/
```

| Membro | Responsabilidade | Dependência interna |
| --- | --- | --- |
| `cade-core` | Configuração, catálogo SQLite, contratos de evidência e regras puras que os dois aplicativos reusam. | — |
| `cade-pipeline` | CLI `cade-monitor`, adaptador da Pesquisa Pública do SEI, leitura nativa, conciliação, auditoria e exportação. | `cade-core` |
| `cade-enrichment` | CLI `cade-enrich`, OCR seletivo e inferência sobre as pendências da versão determinística. | `cade-core` |

## Workspace e dependências

A raiz virtual define os membros. Fixar Python 3.12 em `.python-version` e usar a mesma faixa `>=3.12,<3.13` nos três membros.

```toml
# pyproject.toml da raiz
[tool.uv.workspace]
members = ["packages/*"]
```

Para montar a estrutura, usar `uv init --lib packages/cade-core` para a biblioteca e `uv init --app --package` para cada aplicativo sob `packages/`. Manter o backend de build gerado pelo `uv` e o código em `src/`. Em cada aplicativo, declarar `cade-core` em `[project].dependencies` e resolver a biblioteca pelo workspace. Os dois aplicativos se comunicam por catálogo, arquivos e manifestos.

```toml
# Trecho de packages/cade-pipeline/pyproject.toml
[project]
name = "cade-pipeline"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = ["cade-core", "httpx", "beautifulsoup4", "pypdf", "pyarrow"]

[project.scripts]
cade-monitor = "cade_pipeline.cli:main"

[tool.uv.sources]
cade-core = { workspace = true }
```

`cade-enrichment` declara `cade-enrich = "cade_enrichment.cli:main"` em `[project.scripts]` e usa a mesma declaração de origem interna. Cada membro declara suas dependências de teste em `[dependency-groups].dev`. A partir da raiz, gerar o lockfile ao alterar uma dependência e verificar cada membro com o mesmo lockfile.

```text
uv lock
uv sync --locked --package cade-pipeline
uv run --locked --package cade-core pytest packages/cade-core/tests
uv run --locked --package cade-pipeline pytest packages/cade-pipeline/tests
uv run --locked --package cade-enrichment pytest packages/cade-enrichment/tests
```

Para desenvolver com todos os membros instalados, usar `uv sync --locked --all-packages`. Preferir a seleção por pacote para testar os comandos do piloto com suas dependências declaradas. [Seleção e sincronização de membros do uv](https://docs.astral.sh/uv/concepts/projects/workspaces/)

## Bibliotecas

| Função | Escolha inicial | Complemento quando a entrada exigir |
| --- | --- | --- |
| CLI, configuração e estado | `argparse`, `tomllib`, `pathlib`, `sqlite3` e `logging` da biblioteca padrão. | `psycopg` se houver necessidade de escrita concorrente em vários servidores. |
| Coleta | `httpx` síncrono para sessão, prazos e downloads em fluxo. `beautifulsoup4` com `html.parser` para interpretar HTML salvo. | Playwright somente se o fluxo público autorizado depender de JavaScript que o cliente HTTP não execute. Desafios de acesso suspendem a coleta. |
| Documentos | `pypdf` para PDF nativo e o mesmo parser HTML para peças web. | `python-docx` quando houver DOCX no recorte. `zipfile` para ZIP com limites. Em `cade-enrichment`, `pypdfium2` para renderizar e RapidOCR com ONNX Runtime e perfil latino para OCR em português. |
| Consulta e exportação | `pyarrow` para os Parquets e `csv` para amostras simples. | DuckDB para consultas analíticas sobre Parquet e `openpyxl` para exportação XLSX quando solicitada. |
| Verificação | `pytest`, transporte simulado de `httpx` e fixtures sanitizadas do SEI. | SDK do provedor como dependência opcional de `cade-enrichment`. |

[HTTPX](https://www.python-httpx.org/) · [pypdf](https://pypdf.readthedocs.io/en/stable/) · [PyArrow](https://arrow.apache.org/docs/python/) · [Perfis do RapidOCR](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/)

## Referências do plano

- [Fontes, campos e limites da descoberta](case_discovery.md) e [captura por processo e peça](stages/document_capture/README.md).
- [Leitura citável](stages/document_reading/README.md), [extração por modelo](stages/information_extraction/README.md), [revisão das fichas](case_review.md) e [regras de conciliação](data_integration.md).
- [Controles de liberação](stages/release_audit/README.md), [contrato das tabelas](stages/dataset_publication/README.md) e [entrega editorial posterior](stages/editorial_delivery/README.md).
- [Persistência e retomada](packages/storage_contracts/README.md), [configuração e logs](operations/pipeline_admin/README.md) e [TOML editável](config.toml).
