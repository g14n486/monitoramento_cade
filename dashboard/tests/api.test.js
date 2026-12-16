import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtemp, rename, rm } from 'node:fs/promises';
import { DatabaseSync } from 'node:sqlite';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { serveApi } from '../server/api.js';
import { SCREEN_CONTRACT } from '../server/consolidated-base.js';
import { SCREEN_SCHEMA } from './base-fixture.js';

function writeBase(path, cases, { contract = SCREEN_CONTRACT } = {}) {
  const database = new DatabaseSync(path);
  database.exec(SCREEN_SCHEMA);
  database.prepare("INSERT INTO tela_meta VALUES ('contrato', ?)").run(contract);
  const insert = database.prepare("INSERT INTO tela_caso VALUES (?, 2026, ?, 'ac', '', '', '', NULL, NULL, NULL, 0, ?)");
  for (const number of cases) insert.run(number, number.toLowerCase(), JSON.stringify({ processo: number }));
  database.close();
}

async function startServer(t, basePath) {
  const api = serveApi(basePath);
  const server = createServer((request, response) => api(request, response, () => { response.writeHead(418); response.end('next'); }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => { api.close(); server.close(); });
  const origin = `http://127.0.0.1:${server.address().port}`;
  const ask = (route, body) => fetch(`${origin}/api/${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) });
  return { origin, ask };
}

async function folder(t) {
  const dir = await mkdtemp(join(tmpdir(), 'cade-base-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return dir;
}

test('a route answers in JSON from the consolidated base', async t => {
  const dir = await folder(t);
  writeBase(join(dir, 'consolidado.sqlite3'), ['A', 'B']);
  const { ask } = await startServer(t, join(dir, 'consolidado.sqlite3'));
  const response = await ask('cases', { q: '' });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.deepEqual((await response.json()).rows.map(row => row.processo).sort(), ['A', 'B']);
});

test('after the base is replaced whole, the next request reads the new one', async t => {
  const dir = await folder(t);
  const path = join(dir, 'consolidado.sqlite3');
  writeBase(path, ['A']);
  const { ask } = await startServer(t, path);
  assert.equal((await (await ask('cases', {})).json()).total, 1);
  writeBase(join(dir, 'novo.sqlite3'), ['A', 'B', 'C']);
  await rename(join(dir, 'novo.sqlite3'), path);
  assert.equal((await (await ask('cases', {})).json()).total, 3);
});

test('without the base the API says it is unavailable, and an unknown route or a GET is refused', async t => {
  const dir = await folder(t);
  const { ask, origin } = await startServer(t, join(dir, 'consolidado.sqlite3'));
  const missing = await ask('cases', {});
  assert.equal(missing.status, 503);
  assert.match((await missing.json()).erro, /indisponível/);
  writeBase(join(dir, 'consolidado.sqlite3'), []);
  assert.equal((await ask('inexistente', {})).status, 404);
  assert.equal((await fetch(`${origin}/api/cases`)).status, 405);
  assert.equal((await fetch(`${origin}/api/cases`, { method: 'POST', body: '{' })).status, 400);
});

test('the base file itself is never served: the screen tables are what leaves the server', async t => {
  const dir = await folder(t);
  const path = join(dir, 'consolidado.sqlite3');
  writeBase(path, ['A']);
  const { origin, ask } = await startServer(t, path);
  assert.equal((await fetch(`${origin}/api/base`)).status, 405);
  assert.equal((await ask('base', {})).status, 404);
});

test('a base written under another screen contract is refused, saying which one the dashboard reads', async t => {
  const dir = await folder(t);
  const path = join(dir, 'consolidado.sqlite3');
  writeBase(path, ['A'], { contract: '2' });
  const { ask } = await startServer(t, path);
  const refused = await ask('cases', {});
  assert.equal(refused.status, 503);
  assert.match((await refused.json()).erro, /contrato 2.*contrato 3/);
});

test('a request outside the API goes on to the next handler', async t => {
  const dir = await folder(t);
  const { origin } = await startServer(t, join(dir, 'consolidado.sqlite3'));
  assert.equal((await fetch(`${origin}/index.html`)).status, 418);
});
