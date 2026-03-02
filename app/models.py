from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    provider_type: str
    base_url: str
    enabled: bool = True
    request_timeout_seconds: float = 10.0
    notes: str = ""

    def sanitized(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.provider_type,
            "enabled": self.enabled,
            "request_timeout_seconds": self.request_timeout_seconds,
            "notes": self.notes,
            "base_url": self.base_url,
        }


@dataclass(frozen=True)
class SymbolConfig:
    symbol: str
    providers: dict[str, dict[str, Any]]
    notes: str = ""

    def sanitized(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "providers": sorted(self.providers.keys()),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class ServiceConfig:
    providers_by_name: dict[str, ProviderConfig]
    symbols_by_name: dict[str, SymbolConfig]


@dataclass(frozen=True)
class ProviderQuote:
    provider: str
    symbol: str
    price: float
    bid: float | None
    ask: float | None
    volume: float | None
    timestamp: str
    source: str
    cached: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def with_cached(self) -> "ProviderQuote":
        return ProviderQuote(
            provider=self.provider,
            symbol=self.symbol,
            price=self.price,
            bid=self.bid,
            ask=self.ask,
            volume=self.volume,
            timestamp=self.timestamp,
            source=self.source,
            cached=True,
            metadata=self.metadata,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "symbol": self.symbol,
            "price": self.price,
            "bid": self.bid,
            "ask": self.ask,
            "volume": self.volume,
            "timestamp": self.timestamp,
            "source": self.source,
            "cached": self.cached,
            "metadata": self.metadata,
        }
