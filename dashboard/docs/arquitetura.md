# Organização da aplicação Vue

O Vite carrega `src/main.js`, que registra os componentes e monta a aplicação Vue 3 no elemento `#app`. O template fica em `index.html`. Nesse template interpretado pelo navegador, use nomes de componentes em kebab-case com fechamento explícito, como `<ui-icon></ui-icon>`.

| Local | Responsabilidade e convenção |
| --- | --- |
| `src/components/` | Componentes visuais reutilizáveis. Arquivos e componentes recebem o mesmo nome em PascalCase, como `EChartBox.js`. |
| `src/composables/` | Estado reativo e comportamento da interface. Nomeie arquivo e função com o prefixo `use` e camelCase, como `useCaseArchive.js`. |
| `src/analytics/` | Cálculos e transformação de registros para os indicadores. |
| `src/database.js` | Pedidos da interface ao servidor (`POST api/<rota>`). |
| `server/` | Servidor: abre a base consolidada só para leitura (`consolidated-base.js`), responde às rotas (`queries.js`, `api.js`) e, em produção, serve `dist/` (`start.js`). |

O painel lê a base consolidada onde o `monitoramento_cade/config.toml` diz (`[consolidacao] base`, hoje `../data/consolidado.sqlite3`), o mesmo caminho em que o `case-consolidation` a grava; quando ela é refeita, a consulta seguinte já lê a nova. Para publicar, execute `npm test` e `npm run build` e rode `npm start` (ou a imagem Docker) com a base montada.
