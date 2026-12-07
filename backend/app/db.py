import logging
import os
import secrets
import time
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pymongo import MongoClient
from redis import Redis
from redis.exceptions import RedisError, ConnectionError as RedisConnectionError
from .config import DATABASE_URL, MONGO_URL, REDIS_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=20, max_overflow=30)
Session = sessionmaker(engine, expire_on_commit=False)
mongo = MongoClient(MONGO_URL, serverSelectionTimeoutMS=2000, tz_aware=True)[
    os.environ.get("MONGO_DATABASE", "labpulse")
]


class ResilientRedis:
    """Short circuit repeated cache attempts after a transport/DNS failure."""

    def __init__(self, client):
        self.client = client
        self.unavailable_until = 0

    def __getattr__(self, name):
        method = getattr(self.client, name)

        def call(*args, **kwargs):
            if time.monotonic() < self.unavailable_until:
                raise RedisConnectionError("cache circuit temporarily open")
            try:
                return method(*args, **kwargs)
            except RedisError:
                self.unavailable_until = time.monotonic() + 3
                raise

        return call


cache = ResilientRedis(
    Redis.from_url(
        REDIS_URL, decode_responses=True, socket_connect_timeout=1, socket_timeout=1
    )
)
log = logging.getLogger("labpulse")


class Base(DeclarativeBase):
    pass


def session():
    with Session() as db:
        yield db


def invalidate():
    try:
        cache.delete("dashboard:summary")
    except Exception as exc:
        log.warning("cache_invalidation_failed %s", type(exc).__name__)


def mongo_indexes():
    for name, key in [
        ("telemetry_events", "event_id"),
        ("equipment_profiles", "equipment_id"),
        ("alert_events", "alert_id"),
        ("diagnostic_events", "diagnostic_id"),
    ]:
        mongo[name].create_index(key, unique=True)
    mongo.telemetry_events.create_index([("equipment_id", 1), ("timestamp", -1)])
    mongo.alert_events.create_index(
        [("status", 1), ("severity", 1), ("created_at", -1)]
    )
    mongo.alert_events.create_index([("equipment_id", 1), ("created_at", -1)])
    mongo.alert_events.create_index(
        "dedup_key", unique=True, partialFilterExpression={"active": True}
    )


@contextmanager
def reservation_lock(equipment_id):
    key = f"lock:reservation:{equipment_id}"
    token = secrets.token_hex(24)
    acquired = False
    try:
        try:
            acquired = cache.set(key, token, nx=True, ex=5)
        except Exception:
            log.warning("reservation_lock_degraded_using_database")
        # A busy or expired Redis lock never replaces the PostgreSQL constraint.
        yield
    finally:
        if acquired:
            try:
                cache.eval(
                    "if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) else return 0 end",
                    1,
                    key,
                    token,
                )
            except Exception:
                log.warning("reservation_unlock_degraded_ttl_will_expire")
