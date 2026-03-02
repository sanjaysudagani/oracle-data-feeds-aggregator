from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx

from app.models import ProviderConfig, ProviderQuote


class ProviderError(Exception):
    pass


class ProviderAdapter:
    def fetch_quote(
        self,
        provider: ProviderConfig,
        symbol: str,
        provider_params: dict[str, Any],
    ) -> ProviderQuote:
        raise NotImplementedError


class CoinbaseExchangeAdapter(ProviderAdapter):
    def fetch_quote(
        self,
        provider: ProviderConfig,
        symbol: str,
        provider_params: dict[str, Any],
    ) -> ProviderQuote:
        product_id = str(provider_params["product_id"])
        url = f"{provider.base_url}/products/{product_id}/ticker"
        payload = _get_json(url=url, timeout_seconds=provider.request_timeout_seconds)
        return ProviderQuote(
            provider=provider.name,
            symbol=symbol,
            price=float(payload["price"]),
            bid=float(payload["bid"]),
            ask=float(payload["ask"]),
            volume=float(payload["volume"]),
            timestamp=str(payload["time"]),
            source=url,
            metadata={"product_id": product_id},
        )


class CoinbaseSpotAdapter(ProviderAdapter):
    def fetch_quote(
        self,
        provider: ProviderConfig,
        symbol: str,
        provider_params: dict[str, Any],
    ) -> ProviderQuote:
        currency_pair = str(provider_params["currency_pair"])
        url = f"{provider.base_url}/v2/prices/{currency_pair}/spot"
        payload = _get_json(url=url, timeout_seconds=provider.request_timeout_seconds)
        data = payload["data"]
        return ProviderQuote(
            provider=provider.name,
            symbol=symbol,
            price=float(data["amount"]),
            bid=None,
            ask=None,
            volume=None,
            timestamp=_utc_now_iso(),
            source=url,
            metadata={"currency_pair": currency_pair},
        )


class StaticAdapter(ProviderAdapter):
    def fetch_quote(
        self,
        provider: ProviderConfig,
        symbol: str,
        provider_params: dict[str, Any],
    ) -> ProviderQuote:
        price = float(provider_params["price"])
        bid_value = provider_params.get("bid")
        ask_value = provider_params.get("ask")
        volume_value = provider_params.get("volume")
        return ProviderQuote(
            provider=provider.name,
            symbol=symbol,
            price=price,
            bid=float(bid_value) if bid_value is not None else None,
            ask=float(ask_value) if ask_value is not None else None,
            volume=float(volume_value) if volume_value is not None else None,
            timestamp=_utc_now_iso(),
            source="static-config",
            metadata={"mode": "offline-demo"},
        )


PROVIDER_ADAPTERS: dict[str, ProviderAdapter] = {
    "coinbase-exchange": CoinbaseExchangeAdapter(),
    "coinbase-spot": CoinbaseSpotAdapter(),
    "static": StaticAdapter(),
}


def get_provider_adapter(provider_type: str) -> ProviderAdapter:
    adapter = PROVIDER_ADAPTERS.get(provider_type)
    if adapter is None:
        raise ProviderError(f"Unsupported provider type: {provider_type}")
    return adapter


def _get_json(url: str, timeout_seconds: float) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise ProviderError(f"Failed to fetch provider data from {url}: {exc}") from exc


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
