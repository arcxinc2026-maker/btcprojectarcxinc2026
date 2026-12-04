"""
Configuration, entirely from environment variables.

No secret is ever read from a file in the repository or written to one.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    # ---- storage ----
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "").strip()
    )
    sqlite_path: str = field(
        default_factory=lambda: os.getenv("SQLITE_PATH", "/var/data/btcintel.db")
    )

    # ---- credentials (never committed) ----
    coinalyze_api_key: str = field(
        default_factory=lambda: os.getenv("COINALYZE_API_KEY", "").strip()
    )
    pushover_token: str = field(
        default_factory=lambda: os.getenv("PUSHOVER_APP_TOKEN", "").strip()
    )
    pushover_user: str = field(
        default_factory=lambda: os.getenv("PUSHOVER_USER_KEY", "").strip()
    )

    # ---- cadence ----
    #: REST poll interval for OI, funding, quotes. The brief asks for 30-60s.
    poll_seconds: int = field(default_factory=lambda: _int("POLL_SECONDS", 45))
    #: Kraken cursored tape poll. Faster, because it is a continuous read.
    kraken_poll_seconds: int = field(
        default_factory=lambda: _int("KRAKEN_POLL_SECONDS", 10)
    )
    #: CVD bucket size. 60s is the base; longer frames are rolled up later.
    cvd_bucket_seconds: int = field(
        default_factory=lambda: _int("CVD_BUCKET_SECONDS", 60)
    )

    # ---- freshness budgets (seconds) ----
    freshness_budget: dict[str, int] = field(
        default_factory=lambda: {
            "open_interest": 180,
            "funding_rate": 300,
            "mark_price": 120,
            "spot_mid_price": 120,
            "liquidations_long": 900,
            "liquidations_short": 900,
        }
    )

    # ---- toggles ----
    enable_coinbase_ws: bool = field(
        default_factory=lambda: _bool("ENABLE_COINBASE_WS", True)
    )
    enable_hyperliquid_ws: bool = field(
        default_factory=lambda: _bool("ENABLE_HYPERLIQUID_WS", True)
    )
    enable_kraken_tape: bool = field(
        default_factory=lambda: _bool("ENABLE_KRAKEN_TAPE", True)
    )

    @property
    def using_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://"))

    def redacted(self) -> dict:
        """Safe for /health: presence only, never values."""
        return {
            "storage": "postgres" if self.using_postgres else f"sqlite:{self.sqlite_path}",
            "coinalyze_key_present": bool(self.coinalyze_api_key),
            "pushover_configured": bool(self.pushover_token and self.pushover_user),
            "poll_seconds": self.poll_seconds,
            "kraken_poll_seconds": self.kraken_poll_seconds,
            "cvd_bucket_seconds": self.cvd_bucket_seconds,
            "feeds": {
                "coinbase_ws": self.enable_coinbase_ws,
                "hyperliquid_ws": self.enable_hyperliquid_ws,
                "kraken_tape": self.enable_kraken_tape,
            },
        }


settings = Settings()
