// The dashboard's API over the consolidated base, mounted by Vite (dev and preview) and by server/start.js (production):
//   POST /api/<route>  JSON parameters in, JSON answer out (routes in queries.js).
// Only the screen tables leave the server: the base file itself, whose consolidation tables keep logins and e-mails, is
// never served. Anything outside /api/ goes on to the next handler.
import { BaseUnavailableError, openConsolidatedBase } from './consolidated-base.js';
import { CaseNotFoundError, UnknownRouteError, queryBase } from './queries.js';

const API_PREFIX = '/api/';
const MAX_BODY_BYTES = 64 * 1024;

class BadRequestError extends Error {}
class MethodNotAllowedError extends Error {
  constructor(allowed) {
    super(`Use ${allowed}.`);
    this.allowed = allowed;
  }
}

const STATUS_OF = new Map([
  [BadRequestError, 400], [UnknownRouteError, 404], [CaseNotFoundError, 404], [MethodNotAllowedError, 405], [BaseUnavailableError, 503]
]);

export function serveApi(basePath) {
  const base = openConsolidatedBase(basePath);
  const handle = async (request, response, next) => {
    const route = apiRoute(request.url);
    if (route === null) return next();
    try {
      await answerRoute(request, response, base, route);
    } catch (error) {
      sendError(response, error);
    }
  };
  handle.close = base.close;
  return handle;
}

function apiRoute(url) {
  const { pathname } = new URL(url, 'http://painel');
  return pathname.startsWith(API_PREFIX) ? pathname.slice(API_PREFIX.length) : null;
}

async function answerRoute(request, response, base, route) {
  if (request.method !== 'POST') throw new MethodNotAllowedError('POST');
  const parameters = await readJson(request);
  sendJson(response, 200, await queryBase(base, route, parameters));
}

async function readJson(request) {
  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) throw new BadRequestError('Parâmetros grandes demais.');
    chunks.push(chunk);
  }
  const text = Buffer.concat(chunks).toString('utf8');
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    throw new BadRequestError('Parâmetros não são JSON.');
  }
}

function sendJson(response, status, body, headers = {}) {
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
  response.end(JSON.stringify(body));
}

function sendError(response, error) {
  const status = [...STATUS_OF].find(([type]) => error instanceof type)?.[1] ?? 500;
  if (status === 500) console.error(error);
  if (response.headersSent) return response.destroy(error);
  sendJson(response, status, { erro: error.message }, error.allowed ? { Allow: error.allowed } : {});
}
