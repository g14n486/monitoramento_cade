// Production: the built dashboard (dist/) and its API over the consolidated base, in one process.
//   npm run build && npm start   base and port from ../monitoramento_cade/config.toml ([consolidacao] base, [painel] porta);
//   PORT=8080 CONSOLIDADO=/caminho/consolidado.sqlite3 npm start overrides them.
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { serveApi } from './api.js';
import { dashboardSettings } from './settings.js';
import { serveStatic } from './static-files.js';

const { basePath, port } = dashboardSettings();
const api = serveApi(basePath);
const files = serveStatic(fileURLToPath(new URL('../dist', import.meta.url)));

const notFound = (_, response) => {
  response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  response.end('Não encontrado.');
};

const server = createServer((request, response) => api(request, response, () => files(request, response, () => notFound(request, response))));
server.listen(port, () => console.log(`Painel em http://localhost:${port}/ lendo ${basePath}`));
