"""Acervo consultável de processos, interessados, protocolos e andamentos."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from cade_shared.atomic_files import write_file_atomically
from .autuacao import data_iso


class AcervoProcessos:
    def __init__(self, root: Path):
        self.root = root / "sei"
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "acervo.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS processos (
                numero_processo TEXT PRIMARY KEY, id_sei TEXT, tipo TEXT, codigo_tipo TEXT,
                data_registro TEXT, data_inclusao TEXT, unidade TEXT, url TEXT NOT NULL,
                url_pesquisa TEXT, pagina_pesquisa INTEGER, ultima_checagem TEXT,
                autuacao_coletada INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS processos_tipo ON processos(tipo);
            CREATE INDEX IF NOT EXISTS processos_registro ON processos(data_registro);

        """)
        self.consolidar_listas()

    @staticmethod
    def precisa_migrar(root):
        arquivo = root / "sei/acervo.sqlite3"
        if not arquivo.exists():
            return False
        with closing(sqlite3.connect(arquivo)) as db:
            return bool(db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name IN "
                                   "('interessados','protocolos','andamentos') LIMIT 1").fetchone())

    def consolidar_listas(self):
        consultas_anteriores = {
            "interessados": "SELECT nome FROM interessados WHERE numero_processo=? ORDER BY nome",
            "protocolos": "SELECT * FROM protocolos WHERE numero_processo=? ORDER BY numero_protocolo",
            "andamentos": "SELECT * FROM andamentos WHERE numero_processo=? ORDER BY ordem",
        }
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            colunas = {row["name"] for row in self.db.execute("PRAGMA table_info(processos)")}
            tabelas = {row[0] for row in self.db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            for nome, consulta in consultas_anteriores.items():
                if nome not in colunas:
                    self.db.execute(f"ALTER TABLE processos ADD COLUMN {nome} TEXT NOT NULL DEFAULT '[]'")
                if nome not in tabelas:
                    continue
                for (numero,) in self.db.execute(f"SELECT DISTINCT numero_processo FROM {nome}"):
                    linhas = self.db.execute(consulta, (numero,))
                    itens = [row[0] if nome == "interessados" else dict(row) for row in linhas]
                    self.db.execute(f"UPDATE processos SET {nome}=? WHERE numero_processo=?",
                                    (json.dumps(itens, ensure_ascii=False), numero))
                self.db.execute(f"DROP TABLE {nome}")

    def close(self):
        self.db.close()

    def registrar_processos(self, cases):
        with self.db:
            self.db.executemany("""
                INSERT INTO processos(numero_processo,tipo,codigo_tipo,data_inclusao,unidade,url,
                                      url_pesquisa,pagina_pesquisa)
                VALUES (?,?,?,?,?,?,?,?)
                ON CONFLICT(numero_processo) DO UPDATE SET
                    tipo=CASE WHEN processos.autuacao_coletada=1 THEN processos.tipo ELSE excluded.tipo END,
                    codigo_tipo=COALESCE(excluded.codigo_tipo,processos.codigo_tipo),
                    data_inclusao=COALESCE(excluded.data_inclusao,processos.data_inclusao),
                    unidade=excluded.unidade,url=excluded.url,
                    url_pesquisa=excluded.url_pesquisa,pagina_pesquisa=excluded.pagina_pesquisa
            """, [(case["number"], case.get("case_type"), case.get("codigo_tipo"), data_iso(case.get("included")),
                   case.get("unit"), case["url"], case.get("url_pesquisa"), case.get("pagina_pesquisa")) for case in cases])

    def registrar_autuacao(self, case, inventory):
        self.registrar_processos([case])
        processo = inventory["processo"]
        number = case["number"]
        with self.db:
            self.db.execute("""UPDATE processos SET id_sei=?,tipo=COALESCE(?,tipo),
                               data_registro=COALESCE(data_registro,?),ultima_checagem=?,autuacao_coletada=1,url=? WHERE numero_processo=?""",
                            (processo["id_sei"], processo["tipo"], processo["data_registro"],
                             datetime.now(timezone.utc).isoformat(), processo["url"], number))
            anteriores = self.db.execute("SELECT protocolos FROM processos WHERE numero_processo=?", (number,)).fetchone()
            caminhos = {p["numero_protocolo"]: p.get("caminho_original") for p in json.loads(anteriores[0])}
            protocolos = [dict(p, numero_processo=number, caminho_original=caminhos.get(p["numero_protocolo"]))
                          for p in inventory["protocolos"]]
            andamentos = [dict(a, numero_processo=number, ordem=i) for i, a in enumerate(inventory["andamentos"])]
            self.db.execute("UPDATE processos SET interessados=?, protocolos=?, andamentos=? WHERE numero_processo=?",
                            (json.dumps(sorted(set(processo["interessados"])), ensure_ascii=False),
                             json.dumps(protocolos, ensure_ascii=False), json.dumps(andamentos, ensure_ascii=False), number))
        self.exportar_processo(number)

    def registrar_original(self, number, sei, path):
        with self.db:
            self.db.execute("""
                UPDATE processos SET protocolos=json_set(protocolos,
                    (SELECT '$[' || key || '].caminho_original' FROM json_each(protocolos)
                     WHERE value->>'id_documento_sei'=? LIMIT 1), ?)
                WHERE numero_processo=? AND EXISTS (
                    SELECT 1 FROM json_each(protocolos) WHERE value->>'id_documento_sei'=?)
            """, (sei, str(path), number, sei))

    def consultar_processos(self, *, interessado="", tipo="", inicio=None, fim=None, unidade="", numero=None):
        clauses, parameters = [], []
        if tipo:
            clauses.append("(p.tipo LIKE ? OR p.codigo_tipo=?)")
            parameters.extend(("%" + tipo + "%", tipo))
        if unidade:
            clauses.append("(p.unidade LIKE ? OR EXISTS(SELECT 1 FROM json_each(p.protocolos) pr "
                           "WHERE pr.value->>'unidade' LIKE ?))")
            parameters.extend(("%" + unidade + "%", "%" + unidade + "%"))
        if interessado:
            clauses.append("EXISTS(SELECT 1 FROM json_each(p.interessados) i WHERE i.value LIKE ?)")
            parameters.append("%" + interessado + "%")
        for operator, value in ((">=", inicio), ("<=", fim)):
            if value:
                clauses.append(f"p.data_registro {operator} ?")
                parameters.append(value)
        if numero:
            clauses.append("p.numero_processo=?")
            parameters.append(numero)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        found = []
        for row in self.db.execute("SELECT p.* FROM processos p" + where + " ORDER BY numero_processo", parameters):
            processo = dict(row)
            for coluna in ("interessados", "protocolos", "andamentos"):
                processo[coluna] = json.loads(processo[coluna])
            found.append(processo)
        return found

    def exportar_processo(self, number):
        processo = self.consultar_processos(numero=number)[0]
        directory = self.root / "cases" / "".join(c for c in number if c.isdigit())
        write_file_atomically(directory / "processo.json", json.dumps(processo, ensure_ascii=False, indent=2).encode())

    def exportar_lista(self):
        processes = self.consultar_processos()
        content = "\n".join(json.dumps(processo, ensure_ascii=False) for processo in processes)
        write_file_atomically(self.root / "processos.jsonl", (content + "\n").encode())
