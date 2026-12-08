import json
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4


@contextmanager
def collection_log(config, args):
    run_id = args.observation_key
    if getattr(args, "case", None):
        context = "cases/" + "".join(character for character in args.case if character.isdigit())
    else:
        periodo = f"{args.start}_{args.end}" if args.start else "todas_as_datas"
        context = f"searches/{periodo}/{args.case_type or 'todos_os_tipos'}"
    directory = config["paths"]["logs"] / "sei" / context
    directory.mkdir(parents=True, exist_ok=True)
    attempt = uuid4().hex
    logger = logging.getLogger("cade_collection")
    logger.setLevel(config["logging"]["level"])
    handler = logging.FileHandler(directory / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{args.command}_{attempt[:8]}.log", encoding="utf-8")

    class LineFormatter(logging.Formatter):
        def format(self, record):
            return json.dumps(dict(timestamp=datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                                   level=record.levelname, run_id=run_id, attempt_id=attempt,
                                   command=args.command, event=record.getMessage()), ensure_ascii=False)

    handler.setFormatter(LineFormatter())
    logger.addHandler(handler)
    try:
        yield logger
    finally:
        logger.removeHandler(handler)
        handler.close()
