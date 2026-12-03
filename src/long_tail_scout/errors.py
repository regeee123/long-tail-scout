"""Error types for the scout."""


class ScoutError(Exception):
    """Base error."""


class MissingApiKeyError(ScoutError):
    """Live mode was requested without COINGECKO_API_KEY set."""


class ApiError(ScoutError):
    """The CoinGecko API returned an error after all retries."""

    def __init__(self, status: int, path: str, body: str = "") -> None:
        super().__init__(f"CoinGecko API error {status} on {path}: {body[:200]}")
        self.status = status
        self.path = path


class FixtureError(ScoutError):
    """A fixture file is missing or malformed."""
