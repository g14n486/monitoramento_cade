"""What the command-line tools print: one JSON document, indented, accents kept."""

import json
import sys
from typing import TextIO


def emit_json(payload: object, stream: TextIO | None = None) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2), file=stream or sys.stdout)
