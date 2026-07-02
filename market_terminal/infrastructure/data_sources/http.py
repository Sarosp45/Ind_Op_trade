"""Async HTTP helpers for exchange JSON endpoints."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx

from market_terminal.core.exceptions import MarketDataError


@dataclass(frozen=True, slots=True)
class HttpSourceConfig:
    """Runtime HTTP configuration for one exchange source."""

    base_url: str
    headers: Mapping[str, str]
    timeout_seconds: int
    max_retries: int


class AsyncJsonClient:
    """Small async HTTP client with retries and JSON validation."""

    def __init__(
        self,
        config: HttpSourceConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=config.base_url,
            headers=dict(config.headers),
            timeout=httpx.Timeout(config.timeout_seconds),
            follow_redirects=True,
        )

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def get_json(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        response = await self._get(path, params=params)
        try:
            payload = response.json()
        except ValueError as exc:
            raise MarketDataError(
                "Exchange response is not valid JSON.",
                details={"url": str(response.url), "status_code": response.status_code},
            ) from exc
        if not isinstance(payload, Mapping):
            raise MarketDataError(
                "Exchange JSON response must be an object.",
                details={"url": str(response.url), "status_code": response.status_code},
            )
        return payload

    async def get_text(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> str:
        response = await self._get(path, params=params)
        return response.text

    async def _get(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> httpx.Response:
        last_error: Exception | None = None
        attempts = self._config.max_retries + 1

        for attempt in range(attempts):
            try:
                response = await self._client.get(path, params=params)
                if response.status_code >= 500 and attempt < attempts - 1:
                    await asyncio.sleep(0.25 * (attempt + 1))
                    continue
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                last_error = exc
                if attempt < attempts - 1 and _can_retry(exc):
                    await asyncio.sleep(0.25 * (attempt + 1))
                    continue
                raise MarketDataError(
                    "Exchange HTTP request failed.",
                    details={
                        "path": path,
                        "params": dict(params or {}),
                        "attempts": attempt + 1,
                        "error": str(exc),
                    },
                ) from exc

        raise MarketDataError(
            "Exchange HTTP request failed after retries.",
            details={"path": path, "params": dict(params or {}), "error": str(last_error)},
        )


def _can_retry(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return False

