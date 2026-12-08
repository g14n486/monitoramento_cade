import sqlite3
import sys
from contextlib import closing
from urllib.parse import urlencode, urljoin

from cade_collection.collection_catalog import CollectionCatalog, WriterLock
from cade_collection.configuration import read_settings
from .case_collection import SeiCaseCollection
from .acervo_processos import AcervoProcessos
from .reconstruir_acervo import reconstruir_acervo
from .collection_commands import emit, execute_collection_request
from .collection_logging import collection_log
from .sei_http_session import SeiHttpSession


def execute_command(args):
    try:
        config = read_settings(args.config)
        if AcervoProcessos.precisa_migrar(config["paths"]["data"]):
            pasta_catalogo = config["paths"]["cache"] / "sei/catalog"
            pasta_catalogo.mkdir(parents=True, exist_ok=True)
            with WriterLock(pasta_catalogo / "writer.sqlite3"):
                with closing(AcervoProcessos(config["paths"]["data"])):
                    pass
        with closing(AcervoProcessos(config["paths"]["data"])) as acervo:
            return executar_com_acervo(args, config, acervo)
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        emit({"erro": str(exc)}, sys.stderr)
        return 1


def executar_com_acervo(args, config, acervo):
    source = config["sources"]["sei"]
    with closing(CollectionCatalog(config["paths"]["data"], config["paths"]["cache"])) as evidence_repository:
        reconstruir_acervo(acervo, evidence_repository)
        if args.command == "cases":
            acervo.exportar_lista()
            for processo in acervo.consultar_processos(
                interessado=args.interested,
                tipo=source["case_types"].get(args.case_type, args.case_type) or "", unidade=args.unit,
                inicio=args.start.isoformat() if args.start else None,
                fim=args.end.isoformat() if args.end else None):
                emit(processo)
            return 0
        with evidence_repository.acquire_writer_lock():
            http_session = SeiHttpSession(source, evidence_repository, config["paths"]["cache"])
            if args.command == "resume-source":
                with evidence_repository.db:
                    evidence_repository.db.execute("UPDATE host_policy SET suspended='' WHERE host=?", (http_session.host,))
                emit({"fonte": http_session.host, "suspensa": False})
                return 0
            args.observation_key = evidence_repository.resume_or_start_collection(args)
            url = urljoin(source["base_url"], source["search_path"]) + "?" + urlencode(source["search_params"])
            case_collection = SeiCaseCollection(evidence_repository, http_session, url, args.observation_key,
                                  config["collection"]["inventory_max_age_hours"], getattr(args, "revisit", False), acervo=acervo)
            with collection_log(config, args) as logger:
                try:
                    status = execute_collection_request(args, config, case_collection)
                except (OSError, ValueError) as exc:
                    logger.error("interrompida %s", type(exc).__name__)
                    raise
                evidence_repository.finish_collection(args.observation_key, status)
                logger.info("encerrada codigo=%s", status)
                return status
