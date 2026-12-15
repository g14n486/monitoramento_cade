// The dashboard's settings come from monitoramento_cade/config.toml, the same file the collector reads:
//   [consolidacao] base   the consolidated base (relative to the config file), shared with case-consolidation
//   [painel] porta        the production server's port (server/start.js)
//   [painel] porta_dev    the dev server's port (npm run dev); a taken port is an error, never a silent switch
// CONSOLIDADO and PORT in the environment win; with CONSOLIDADO set the file may be missing (the Docker image).
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse } from 'smol-toml';

export const REPOSITORY_CONFIG = fileURLToPath(new URL('../../monitoramento_cade/config.toml', import.meta.url));
const DEFAULT_PORT = 4173;
const DEFAULT_DEV_PORT = 5173;

export class ConfigurationError extends Error {}

export function dashboardSettings({ configFile = REPOSITORY_CONFIG, environment = process.env } = {}) {
  const config = readConfig(configFile, { required: !environment.CONSOLIDADO });
  return {
    basePath: environment.CONSOLIDADO || configuredBasePath(config, configFile),
    port: environment.PORT ? portNumber(environment.PORT, 'PORT') : portNumber(config.painel?.porta ?? DEFAULT_PORT, '[painel] porta'),
    devPort: portNumber(config.painel?.porta_dev ?? DEFAULT_DEV_PORT, '[painel] porta_dev')
  };
}

function readConfig(configFile, { required }) {
  if (!existsSync(configFile)) {
    if (required) throw new ConfigurationError(`Configuração não encontrada: ${configFile}. Defina CONSOLIDADO ou crie o arquivo.`);
    return {};
  }
  try {
    return parse(readFileSync(configFile, 'utf8'));
  } catch (error) {
    throw new ConfigurationError(`Configuração inválida em ${configFile}: ${error.message}`);
  }
}

function configuredBasePath(config, configFile) {
  const base = config.consolidacao?.base;
  if (typeof base !== 'string' || !base) {
    throw new ConfigurationError(`${configFile} não define [consolidacao] base, o caminho da base consolidada.`);
  }
  return resolve(dirname(configFile), base);
}

function portNumber(value, name) {
  const port = Number(value);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new ConfigurationError(`${name} deve ser uma porta entre 1 e 65535, não ${JSON.stringify(value)}.`);
  }
  return port;
}
