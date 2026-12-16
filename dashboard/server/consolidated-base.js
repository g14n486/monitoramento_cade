// The consolidated base (consolidado.sqlite3), opened read-only where monitoramento_cade writes it. `case-consolidation build`
// replaces the file whole (a rename), so the base is reopened whenever the file on disk is no longer the one opened: a request
// never reads a base that was replaced, and never a half-written one. A base written under another screen contract
// (tela_meta, set by case-consolidation's screen/schema.py) is refused: its columns would not mean what the queries expect.
import { statSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';

export const SCREEN_CONTRACT = '3';

export class BaseUnavailableError extends Error {}

// What the queries need of a base: the rows of a parameterized SELECT. Writing is refused.
export function baseFromDatabase(database) {
  database.exec('PRAGMA query_only=ON');
  return {
    rows: (sql, parameters = []) => database.prepare(sql).all(...parameters),
    close: () => database.close()
  };
}

export function openConsolidatedBase(path) {
  let opened = null; // { identity, base }

  function close() {
    opened?.base.close();
    opened = null;
  }

  function current() {
    const identity = fileIdentity(path);
    if (!identity) {
      close();
      throw new BaseUnavailableError(`Base consolidada indisponível: ${path} não existe. Rode a consolidação (tools/atualizar_painel.sh em monitoramento_cade).`);
    }
    if (opened?.identity !== identity) {
      close();
      const base = baseFromDatabase(new DatabaseSync(path, { readOnly: true }));
      refuseOtherContract(base, path);
      opened = { identity, base };
    }
    return opened.base;
  }

  return { path, rows: (sql, parameters) => current().rows(sql, parameters), close };
}

function refuseOtherContract(base, path) {
  const contract = screenContractOf(base);
  if (contract === SCREEN_CONTRACT) return;
  base.close();
  throw new BaseUnavailableError(`Base consolidada em ${path} está no contrato ${contract ?? 'nenhum'}; o painel lê o contrato ${SCREEN_CONTRACT}.`
    + ' Atualize o painel ou refaça a base (tools/atualizar_painel.sh em monitoramento_cade).');
}

function screenContractOf(base) {
  try {
    return base.rows("SELECT valor FROM tela_meta WHERE chave = 'contrato'")[0]?.valor ?? null;
  } catch {
    return null; // no tela_meta: not a base with screen tables
  }
}

function fileIdentity(path) {
  try {
    const { ino, mtimeMs, size } = statSync(path);
    return `${ino}:${mtimeMs}:${size}`;
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  }
}
