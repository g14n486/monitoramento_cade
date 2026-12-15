import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { dashboardSettings, ConfigurationError } from '../server/settings.js';

function configFile(text) {
  const folder = mkdtempSync(join(tmpdir(), 'painel-config-'));
  const file = join(folder, 'config.toml');
  writeFileSync(file, text);
  return { folder, file };
}

const REPOSITORY_CONFIG = `
[consolidacao]
base = "../data/consolidado.sqlite3"

[painel]
porta = 8080
porta_dev = 5180
`;

test('the base is the one [consolidacao] names, relative to the config file, and the ports come from [painel]', () => {
  const { folder, file } = configFile(REPOSITORY_CONFIG);
  const settings = dashboardSettings({ configFile: file, environment: {} });
  assert.equal(settings.basePath, join(folder, '..', 'data', 'consolidado.sqlite3'));
  assert.equal(settings.port, 8080);
  assert.equal(settings.devPort, 5180);
});

test('without a [painel] section the ports are the usual ones', () => {
  const { file } = configFile('[consolidacao]\nbase = "consolidado.sqlite3"\n');
  const settings = dashboardSettings({ configFile: file, environment: {} });
  assert.equal(settings.port, 4173);
  assert.equal(settings.devPort, 5173);
});

test('CONSOLIDADO and PORT in the environment win over the config file', () => {
  const { file } = configFile(REPOSITORY_CONFIG);
  const settings = dashboardSettings({ configFile: file, environment: { CONSOLIDADO: '/dados/base.sqlite3', PORT: '9000' } });
  assert.equal(settings.basePath, '/dados/base.sqlite3');
  assert.equal(settings.port, 9000);
});

test('with CONSOLIDADO set the config file may be missing, as in the Docker image', () => {
  const settings = dashboardSettings({ configFile: '/nao/existe/config.toml', environment: { CONSOLIDADO: '/data/consolidado.sqlite3' } });
  assert.equal(settings.basePath, '/data/consolidado.sqlite3');
  assert.equal(settings.port, 4173);
});

test('without CONSOLIDADO a missing config file is an error that names the file', () => {
  assert.throws(
    () => dashboardSettings({ configFile: '/nao/existe/config.toml', environment: {} }),
    error => error instanceof ConfigurationError && error.message.includes('/nao/existe/config.toml')
  );
});

test('a config without [consolidacao] base is an error, not a guessed path', () => {
  const { file } = configFile('[painel]\nporta = 8080\n');
  assert.throws(() => dashboardSettings({ configFile: file, environment: {} }), /\[consolidacao\] base/);
});

test('a port that is not a whole number between 1 and 65535 is an error', () => {
  const { file } = configFile('[consolidacao]\nbase = "b.sqlite3"\n[painel]\nporta = "oitenta"\n');
  assert.throws(() => dashboardSettings({ configFile: file, environment: {} }), /\[painel\] porta/);
});
