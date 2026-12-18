import json
import logging
from typing import Any

import redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class CacheClient:
    """Resilient Redis wrapper that fails open so emergency flows never break if Redis is down."""

    def __init__(self) -> None:
        settings = get_settings()
        self._client: redis.Redis | None = None
        try:
            self._client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
        except Exception as exc:
            logger.warning("Redis client init failed; caching disabled: %s", exc)
            self._client = None

    def get_json(self, key: str) -> Any | None:
        if not self._client:
            return None
        try:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:
            logger.debug("Redis get skipped for %s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        if not self._client:
            return
        try:
            self._client.setex(key, ttl_seconds, json.dumps(value, default=str))
        except Exception as exc:
            logger.debug("Redis set skipped for %s: %s", key, exc)

    def delete_prefix(self, prefix: str) -> None:
        if not self._client:
            return
        try:
            keys = list(self._client.scan_iter(match=f"{prefix}*"))
            if keys:
                self._client.delete(*keys)
        except Exception as exc:
            logger.debug("Redis delete_prefix skipped for %s: %s", prefix, exc)


cache_client = CacheClient()
