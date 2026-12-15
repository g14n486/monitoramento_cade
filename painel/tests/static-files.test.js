import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { serveStatic } from '../server/static-files.js';

async function serveFolder(t) {
  const dir = await mkdtemp(join(tmpdir(), 'cade-dist-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  await mkdir(join(dir, 'dist', 'assets'), { recursive: true });
  await writeFile(join(dir, 'dist', 'index.html'), '<!doctype html>painel');
  await writeFile(join(dir, 'dist', 'assets', 'app.js'), 'console.log(1)');
  await writeFile(join(dir, 'segredo.txt'), 'fora do dist');
  const files = serveStatic(join(dir, 'dist'));
  const server = createServer((request, response) => files(request, response, () => { response.writeHead(404); response.end(); }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  return `http://127.0.0.1:${server.address().port}`;
}

test('the root serves index.html and an asset keeps its content type', async t => {
  const origin = await serveFolder(t);
  const page = await fetch(`${origin}/`);
  assert.equal(page.headers.get('content-type'), 'text/html; charset=utf-8');
  assert.equal(await page.text(), '<!doctype html>painel');
  assert.equal((await fetch(`${origin}/assets/app.js`)).headers.get('content-type'), 'text/javascript; charset=utf-8');
});

test('a path outside the served folder or a missing file goes on to the next handler', async t => {
  const origin = await serveFolder(t);
  assert.equal((await fetch(`${origin}/..%2Fsegredo.txt`)).status, 404);
  assert.equal((await fetch(`${origin}/nada.js`)).status, 404);
});
