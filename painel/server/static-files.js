// The built dashboard (dist/) as static files, for server/start.js. Only GET and HEAD; a path that would leave the folder,
// or a file that is not there, goes on to the next handler.
import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import { extname, join, resolve, sep } from 'node:path';

const CONTENT_TYPES = Object.freeze({
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.wasm': 'application/wasm'
});

export function serveStatic(folder) {
  const root = resolve(folder);
  return async (request, response, next) => {
    if (!['GET', 'HEAD'].includes(request.method)) return next();
    const path = fileFor(root, request.url);
    const found = path && await stat(path).catch(() => null);
    if (!found?.isFile()) return next();
    response.writeHead(200, {
      'Content-Type': CONTENT_TYPES[extname(path)] || 'application/octet-stream',
      'Content-Length': found.size
    });
    if (request.method === 'HEAD') return response.end();
    createReadStream(path).pipe(response);
  };
}

function fileFor(root, url) {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(url, 'http://painel').pathname);
  } catch {
    return null;
  }
  const path = resolve(join(root, pathname.endsWith('/') ? `${pathname}index.html` : pathname));
  return path === root || path.startsWith(root + sep) ? path : null;
}
