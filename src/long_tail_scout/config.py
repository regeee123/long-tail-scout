"""Configuration loaded from environment variables (and an optional .env file).

The API key is read ONLY from the environment. It is never written to disk,
never logged, and never embedded in reports.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (stdlib only): KEY=VALUE lines, no overrides."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Config:
    api_key: str | None
    key_kind: str  # "demo" -> x-cg-demo-api-key, "pro" -> x-cg-pro-api-key
    base_url: str
    network: str
    interval_seconds: int
    report_dir: Path
    max_pools_per_scan: int

    @property
    def key_header(self) -> str:
        return "x-cg-pro-api-key" if self.key_kind == "pro" else "x-cg-demo-api-key"


def load_config(env_file: Path | None = None) -> Config:
    _load_dotenv(env_file or Path(".env"))
    return Config(
        api_key=os.environ.get("COINGECKO_API_KEY") or None,
        key_kind=(os.environ.get("COINGECKO_KEY_KIND") or "demo").lower(),
        base_url=(
            os.environ.get("COINGECKO_BASE_URL")
            or "https://api.coingecko.com/api/v3"
        ).rstrip("/"),
        network=os.environ.get("SCOUT_NETWORK") or "solana",
        interval_seconds=int(os.environ.get("SCOUT_INTERVAL_SECONDS") or "900"),
        report_dir=Path(os.environ.get("SCOUT_REPORT_DIR") or "reports"),
        max_pools_per_scan=int(os.environ.get("SCOUT_MAX_POOLS") or "10"),
    )
