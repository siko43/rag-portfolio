"""Rate limiting per API key.

Simple in-memory token bucket. Not suitable for multi-instance deployments;
use Redis for production.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class TokenBucket:
    rate: int  # requests per minute
    tokens: float
    last_update: float

    def __post_init__(self):
        self.tokens = float(self.rate)
        self.last_update = time.monotonic()

    def consume(self, tokens: float = 1.0) -> bool:
        """Try to consume tokens. Returns True if successful."""
        now = time.monotonic()
        elapsed = now - self.last_update
        self.last_update = now
        self.tokens += elapsed * (self.rate / 60.0)
        self.tokens = min(self.tokens, float(self.rate))
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False


class RateLimiter:
    """Rate limiter with one token bucket per API key."""

    def __init__(self):
        self._buckets: dict[str, TokenBucket] = {}

    def allow(self, api_key: str, rate: int) -> bool:
        """Return True if request is allowed, False if rate limited."""
        if api_key not in self._buckets:
            self._buckets[api_key] = TokenBucket(rate=rate, tokens=0.0, last_update=0.0)
        return self._buckets[api_key].consume()
