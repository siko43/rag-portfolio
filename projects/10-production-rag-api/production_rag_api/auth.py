"""API key validation.

Simple in-memory store of valid API keys. Each key has an associated rate limit.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ApiKey:
    key: str
    rate_limit: int  # requests per minute


class Authenticator:
    """Validates API keys and returns rate limit for valid keys."""

    def __init__(self, api_keys: dict[str, int]):
        """api_keys: {api_key_string: rate_limit_per_minute}"""
        self._keys: dict[str, ApiKey] = {
            k: ApiKey(key=k, rate_limit=v) for k, v in api_keys.items()
        }

    def validate(self, api_key: str) -> int | None:
        """Return rate limit if key is valid, None otherwise."""
        key = self._keys.get(api_key)
        return key.rate_limit if key else None
