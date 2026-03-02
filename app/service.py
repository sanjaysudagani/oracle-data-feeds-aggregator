from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timezone
import logging
import threading
import time
from statistics import median

from app.config import Settings
from app.metrics import (
    AGGREGATE_REQUESTS_TOTAL,
    CACHE_HITS_TOTAL,
    PROVIDER_LATENCY_MS,
    PROVIDER_REQUESTS_TOTAL,
)
from app.models import ProviderQuote, ServiceConfig, SymbolConfig
from app.providers import ProviderError, get_provider_adapter


logger = logging.getLogger(__name__)


class AggregatorError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class QuoteCache:
    def __init__(self, ttl_seconds: float) -> None:
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str], tuple[float, ProviderQuote]] = {}

    def get(self, provider_name: str, symbol: str) -> ProviderQuote | None:
        key = (provider_name, symbol)
        with self._lock:
            cached = self._entries.get(key)
            if cached is None:
                return None
            stored_at, quote = cached
            if time.monotonic() - stored_at > self.ttl_seconds:
                self._entries.pop(key, None)
                return None
            return quote.with_cached()

    def set(self, provider_name: str, symbol: str, quote: ProviderQuote) -> None:
        with self._lock:
            self._entries[(provider_name, symbol)] = (time.monotonic(), quote)

    def size(self) -> int:
        with self._lock:
            return len(self._entries)


class OracleAggregatorService:
    def __init__(self, settings: Settings, service_config: ServiceConfig) -> None:
        self.settings = settings
        self.service_config = service_config
        self.cache = QuoteCache(settings.cache_ttl_seconds)
        self.started_at = time.time()
        self._lock = threading.Lock()
        self._provider_outcomes: Counter[str] = Counter()
        self._aggregate_outcomes: Counter[str] = Counter()
        self._recent_requests: deque[dict] = deque(maxlen=25)

    def health(self) -> dict:
        return {
            "status": "running",
            "service": self.settings.service_name,
            "configured_providers": len(self.service_config.providers_by_name),
            "configured_symbols": len(self.service_config.symbols_by_name),
            "cache_ttl_seconds": self.settings.cache_ttl_seconds,
        }

    def list_providers(self) -> list[dict]:
        return [
            provider.sanitized()
            for provider in self.service_config.providers_by_name.values()
        ]

    def list_symbols(self) -> list[dict]:
        return [
            symbol.sanitized()
            for symbol in self.service_config.symbols_by_name.values()
        ]

    def describe_state(self) -> dict:
        with self._lock:
            return {
                "service": self.settings.service_name,
                "started_at": _utc_now_iso(self.started_at),
                "uptime_seconds": round(time.time() - self.started_at, 3),
                "configured_providers": len(self.service_config.providers_by_name),
                "configured_symbols": len(self.service_config.symbols_by_name),
                "cache_entries": self.cache.size(),
                "provider_outcomes": dict(self._provider_outcomes),
                "aggregate_outcomes": dict(self._aggregate_outcomes),
                "recent_requests": list(self._recent_requests),
            }

    def get_feeds(self, symbol_name: str) -> dict:
        symbol_config = self._resolve_symbol(symbol_name)
        quotes, errors = self._fetch_quotes(symbol_config)
        outcome = "success" if quotes else "error"
        AGGREGATE_REQUESTS_TOTAL.labels(
            symbol=symbol_config.symbol, outcome=outcome
        ).inc()
        self._record_aggregate_event(
            symbol_config.symbol, outcome, len(quotes), len(errors)
        )
        if not quotes:
            raise AggregatorError(
                status_code=502,
                detail=f"No providers returned a quote for {symbol_config.symbol}",
            )
        return {
            "symbol": symbol_config.symbol,
            "quotes": [quote.to_dict() for quote in quotes],
            "errors": errors,
            "provider_count": len(quotes),
        }

    def get_aggregate(self, symbol_name: str) -> dict:
        symbol_config = self._resolve_symbol(symbol_name)
        quotes, errors = self._fetch_quotes(symbol_config)
        if not quotes:
            AGGREGATE_REQUESTS_TOTAL.labels(
                symbol=symbol_config.symbol, outcome="error"
            ).inc()
            self._record_aggregate_event(symbol_config.symbol, "error", 0, len(errors))
            raise AggregatorError(
                status_code=502,
                detail=f"No providers returned a quote for {symbol_config.symbol}",
            )

        prices = [quote.price for quote in quotes]
        bids = [quote.bid for quote in quotes if quote.bid is not None]
        asks = [quote.ask for quote in quotes if quote.ask is not None]
        aggregate_price = float(median(prices))
        best_bid = max(bids) if bids else None
        best_ask = min(asks) if asks else None

        AGGREGATE_REQUESTS_TOTAL.labels(
            symbol=symbol_config.symbol, outcome="success"
        ).inc()
        self._record_aggregate_event(
            symbol_config.symbol, "success", len(quotes), len(errors)
        )

        return {
            "symbol": symbol_config.symbol,
            "aggregate_price": aggregate_price,
            "provider_count": len(quotes),
            "failed_provider_count": len(errors),
            "best_bid": best_bid,
            "best_ask": best_ask,
            "quotes": [quote.to_dict() for quote in quotes],
            "errors": errors,
        }

    def _fetch_quotes(
        self, symbol_config: SymbolConfig
    ) -> tuple[list[ProviderQuote], list[dict]]:
        quotes: list[ProviderQuote] = []
        errors: list[dict] = []

        for provider_name, provider_params in symbol_config.providers.items():
            provider = self.service_config.providers_by_name.get(provider_name)
            if provider is None:
                errors.append(
                    {"provider": provider_name, "detail": "Provider not configured"}
                )
                self._record_provider_outcome(provider_name, "missing")
                continue
            if not provider.enabled:
                continue

            cached = self.cache.get(
                provider_name=provider.name, symbol=symbol_config.symbol
            )
            if cached is not None:
                CACHE_HITS_TOTAL.labels(provider=provider.name).inc()
                self._record_provider_outcome(provider.name, "cache_hit")
                quotes.append(cached)
                continue

            started_at = time.perf_counter()
            try:
                adapter = get_provider_adapter(provider.provider_type)
                quote = adapter.fetch_quote(
                    provider=provider,
                    symbol=symbol_config.symbol,
                    provider_params=provider_params,
                )
                latency_ms = round((time.perf_counter() - started_at) * 1000, 3)
                PROVIDER_LATENCY_MS.labels(provider=provider.name).observe(latency_ms)
                PROVIDER_REQUESTS_TOTAL.labels(
                    provider=provider.name, outcome="success"
                ).inc()
                self._record_provider_outcome(provider.name, "success")
                self.cache.set(provider.name, symbol_config.symbol, quote)
                quotes.append(quote)
            except ProviderError as exc:
                logger.warning(
                    "Provider %s failed for %s: %s",
                    provider.name,
                    symbol_config.symbol,
                    exc,
                )
                PROVIDER_REQUESTS_TOTAL.labels(
                    provider=provider.name, outcome="error"
                ).inc()
                self._record_provider_outcome(provider.name, "error")
                errors.append({"provider": provider.name, "detail": str(exc)})

        return quotes, errors

    def _resolve_symbol(self, symbol_name: str) -> SymbolConfig:
        symbol = self.service_config.symbols_by_name.get(symbol_name)
        if symbol is None:
            raise AggregatorError(
                status_code=404, detail=f"Unknown symbol: {symbol_name}"
            )
        return symbol

    def _record_provider_outcome(self, provider_name: str, outcome: str) -> None:
        with self._lock:
            self._provider_outcomes[f"{provider_name}:{outcome}"] += 1

    def _record_aggregate_event(
        self,
        symbol: str,
        outcome: str,
        quote_count: int,
        error_count: int,
    ) -> None:
        event = {
            "timestamp": _utc_now_iso(),
            "symbol": symbol,
            "outcome": outcome,
            "quote_count": quote_count,
            "error_count": error_count,
        }
        with self._lock:
            self._aggregate_outcomes[outcome] += 1
            self._recent_requests.appendleft(event)


def _utc_now_iso(timestamp: float | None = None) -> str:
    if timestamp is None:
        value = datetime.now(timezone.utc)
    else:
        value = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return value.isoformat()
