# Dashboard operation

The dashboard is a Vue application with a small node server. The server opens the consolidated base that monitoramento_cade
writes (`consolidado.sqlite3`) read-only, with `node:sqlite`, and answers the screen's queries as JSON; the browser receives
only what it shows. ECharts renders interactive plots.

## Run and build

With Node 22.13 or newer and npm, from `dashboard/`:

```sh
npm install
npm test
npm run dev        # Vite, with the API mounted (server/api.js)
npm run build
npm start          # dist/ and the API in one process (server/start.js)
```

`src/` contains Vue components, analytics and styles; `src/database.js` asks the server. `server/` contains the API
(`api.js`), the routes (`queries.js`), the opening of the base (`consolidated-base.js`), the settings read from `../monitoramento_cade/config.toml` (`settings.js`) and the
production entry (`start.js`, `static-files.js`). `tests/` uses an in-memory base with the screen tables (`base-fixture.js`).

## The data source

The base is the path `[consolidacao] base` names in `monitoramento_cade/config.toml` (relative to that file; today
`../data/consolidado.sqlite3`, outside the repository), the same setting case-consolidation writes to, or the path in
`CONSOLIDADO`. `[painel] porta` and `porta_dev` set the production and dev ports (`PORT` overrides the first); a taken port
is an error, never a silent move to the next one. `case-consolidation build` replaces the file whole (a rename); the server reopens the base when the file on
disk is no longer the one it opened, so the next request reads the new base. There is no copy to publish.

| Request | Answer |
| --- | --- |
| `POST /api/<route>` with JSON parameters | JSON; routes `dashboard`, `cases`, `case-totals`, `related-cases`, `company-cases`, `dossier` |

Errors are JSON `{ "erro": … }`: 400 (parameters not JSON), 404 (unknown route or case), 405 (wrong method), 503 (no base, or a base
whose `tela_meta` contract is not the one `server/consolidated-base.js` reads). The base file itself is never served.

## User views

- Overview shows historical volumes, annual or half-year trends, class composition and the class/procedure flow.
- Market shows the report's annual law-firm, adviser and sector rankings.
- Archive shows dossier counts and collection coverage by year.
- Tables exposes report sections with pagination and expandable records.
- Case search supports normalized substring queries and opens document dossiers and official source links.

Collection coverage and historical analytical indicators can have different dates and populations.

## Read contract (contract 3)

The screen tables are written by `case-consolidation build` in monitoramento_cade, into the consolidated base itself
(`tools/atualizar_painel.sh` rebuilds without collecting). `tela_meta.contrato` is `3`.

| Table | Columns | Payload |
| --- | --- | --- |
| `tela_meta` | `chave, valor` | `contrato`, `data_extracao` (last page read by the collector), `gerado_em` |
| `tela_relatorio` | `secao, ordem, rotulo, valor` | `valor` is JSON; counts of the collected base, with `metodologia_contagem` |
| `tela_caso` | `processo, ano, busca, classe, rito, situacao, status, declarado_complexo, com_parecer_economico, tem_terceiro_interessado, dee, registro` | filters use the columns; `registro` is JSON read only for the rows answered |
| `tela_caso_nome` | `tipo, nome, processo` | one row per sector (`setor`), law firm (`escritorio`) or consultancy (`consultoria`) of a case |
| `tela_documento`, `tela_andamento`, `tela_etapa`, `tela_evento` | keyed by `processo`, each with an index led by it | the dossier, read when it opens |

Meaning of the values:

- `situacao` is `encerrado` (final judgment or archiving proven), `em_tramitacao`, or empty: nothing proves either.
- `declarado_complexo` and `com_parecer_economico` are 1 or NULL, never 0: an absence of record is not a "no".
  `tem_terceiro_interessado` is NULL (no source yet).
- `duracao_dias` exists only for a case with proven closing. There is no legal deadline or "on time" rate.
- Stages are `alcancada` (with date, base `direto` or `indicio`, unit and proving document) or `sem_registro`. There is no
  "current" stage and no progress estimate. Stage dates need not follow the stage order.
- Names are the collected ones ("LCA Consultores"). A highlight by short name ("LCA") matches a name that it begins as
  whole words (`namesMatch`); the query turns it into the exact `case_tags` values before filtering.
- `andamentos` are the SEI movements. `tela_andamento` omits the signer's login, the name and e-mail of whoever got
  external access, and any other e-mail; the consolidation tables keep them, and never leave the server.

The server opens the base read-only and sets `PRAGMA query_only=ON`. Queries use bound parameters.
`CONSOLIDADO=../../data/consolidado.sqlite3 npm test` runs every route against the real base and prints its times.
