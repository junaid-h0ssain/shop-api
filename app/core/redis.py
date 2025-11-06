import redis
from app.core.config import settings

# Create Redis connection
redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    decode_responses=True
)


def get_redis():
    """
    Get Redis client instance.
    """
    return redis_client


async def ping_redis() -> bool:
    """
    Check Redis connection health.
    """
    try:
        return redis_client.ping()
    except Exception:
        return False