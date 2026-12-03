"""Structured JSON-lines logging (stdlib only).

Every log line is one JSON object so runs can be tailed, grepped and audited:
the agent's autonomy claim is only credible if its behaviour is observable.
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any, TextIO


class Logger:
    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream or sys.stdout

    def log(self, level: str, event: str, **fields: Any) -> None:
        record = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "level": level,
            "event": event,
            **fields,
        }
        self._stream.write(json.dumps(record, default=str) + "\n")
        self._stream.flush()

    def info(self, event: str, **fields: Any) -> None:
        self.log("info", event, **fields)

    def warn(self, event: str, **fields: Any) -> None:
        self.log("warn", event, **fields)

    def error(self, event: str, **fields: Any) -> None:
        self.log("error", event, **fields)


LOGGER = Logger()
