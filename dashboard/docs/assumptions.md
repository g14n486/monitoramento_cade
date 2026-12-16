# Dashboard assumptions and limitations

1. The dashboard reads the consolidated base that monitoramento_cade writes, where it is (`[consolidacao] base` of `monitoramento_cade/config.toml`, or `CONSOLIDADO`), read-only. It never writes to it, has no collector control endpoint and imports no collector source code.
2. The screen tables (`tela_*`) are written by `case-consolidation build` into that base. A rebuilt base is read on the next request; the open page does not poll, so a reload shows it.
3. The browser receives only the rows it shows: a page of cases, the report, one dossier. The size of the base (4 MB for the 10 cases collected now, about 1 GB estimated with a few thousand) stays on the server.
4. Modern browsers support Fetch, ResizeObserver and dialog elements.
5. The dashboard needs its server (`npm run dev`, `npm run preview` or `npm start`): the screen asks `/api/*`. Opening the HTML directly from disk is unsupported.
6. Authentication and hosting access control are deployment responsibilities: the API has none.
7. Only rows of the screen tables leave the server; the base file, whose consolidation tables keep the logins and e-mails the screen omits, is never served. A base under another screen contract (`tela_meta`) is refused with 503. Source links open the official SEI at the user's request.
8. The schema and JSON fields match the documented read contract. Historical Portuguese field names and organization names remain intact.
9. Each request runs read-only SQL with bound parameters on the server. Application state in the browser is discarded when the page reloads.
10. Counts and rankings inherit the supplied report methodology. Missing data and incomplete coverage must not be treated as evidence of absence.
   A field that no case of the base fills (the `dashboard` route counts them in `cobertura`) is hidden rather than drawn as "—": the prazo KPI and column, filter options that match no case, and charts with no series (alongamento needs 5 cases on each side). The count covers the whole base, not the filtered selection, so nothing appears or vanishes as filters change. A field filled in some cases keeps its column and shows "—" where it is missing. In a dossier, what nobody read (conduct, market, arguments, requests) is left out case by case. Timeline stages "Sem registro" stay: they state that a stage has no record.
11. The analytical report and the search index come from the same build and cover the same cases: those the collector read. They are not the universe of CADE cases.
12. Each build rewrites the report and the case rows together: they never come from different collections.
13. Vue implements the interface and ECharts handles plotting. The server uses Node's built-in `node:sqlite`: no native module and no database server.
14. The first dependency installation requires registry access. Retain the resulting npm lockfile for reproducible subsequent builds.
15. LCA fonts, logo and ECharts assets are served locally. No annotation/comment feature is included.
16. Node 22.13 or newer runs the build and the server. Production is one node process (`npm start`, or the Docker image with the base mounted); no Python runtime.
17. npm tests and the production build pass. The routes and charts run against the real base in `tests/consolidated-base.test.js` (`CONSOLIDADO=…`). Docker and browser inspection remain unverified.
