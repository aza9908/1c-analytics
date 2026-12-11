import hmac
from contextlib import asynccontextmanager
from typing import AsyncIterator

import asyncpg
from fastapi import Header, HTTPException, Request, status

from api.settings import settings


_pool: asyncpg.Pool | None = None


async def init_pool() -> None:
    global _pool
    _pool = await asyncpg.create_pool(
        dsn=settings.dsn,
        min_size=1,
        max_size=10,
        command_timeout=30,
    )


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("DB pool is not initialised")
    return _pool


@asynccontextmanager
async def db_conn() -> AsyncIterator[asyncpg.Connection]:
    pool = get_pool()
    async with pool.acquire() as conn:
        yield conn


async def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """If API_KEY is set in env, require requests to provide matching X-API-Key.
    If unset, the API is open, which is allowed only outside production
    (see check_startup_config)."""
    if not settings.api_key:
        return
    if not x_api_key or not hmac.compare_digest(
        x_api_key.encode(), settings.api_key.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid or missing X-API-Key",
        )


def check_startup_config() -> None:
    """Refuse to run an open API in production. Called from the app lifespan."""
    if settings.is_production and not settings.api_key:
        raise RuntimeError(
            "ONEC_ENV=production requires API_KEY: without it every sales and "
            "margin endpoint is readable by anyone who can reach the port."
        )
