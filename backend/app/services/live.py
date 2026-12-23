"""Post-commit change hints; PostgreSQL remains the source of truth."""

import json
import logging
from typing import Literal

from redis import Redis
from redis.exceptions import RedisError

CHANNEL = "noc:changes:v1"
ChangeKind = Literal["tick", "alarm"]
logger = logging.getLogger(__name__)


def publish_change(cache: Redis, kind: ChangeKind) -> bool:
    """A notification failure must never roll back committed monitoring data."""
    try:
        cache.publish(CHANNEL, json.dumps({"kind": kind}))
        return True
    except (RedisError, OSError):
        logger.warning("Live notification unavailable; clients will resynchronize")
        return False
