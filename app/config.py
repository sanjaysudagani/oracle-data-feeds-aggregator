from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app.models import ProviderConfig, ServiceConfig, SymbolConfig


load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    service_name: str
    host: str
    port: int
    log_level: str
    cache_ttl_seconds: float
    providers_path: Path
    symbols_path: Path


def load_settings() -> Settings:
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "oracle-data-feeds-aggregator"),
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        cache_ttl_seconds=float(os.getenv("CACHE_TTL_SECONDS", "15")),
        providers_path=_resolve_path("FEED_PROVIDERS_PATH", "config/providers.json"),
        symbols_path=_resolve_path("FEED_SYMBOLS_PATH", "config/symbols.json"),
    )


def load_service_config(settings: Settings) -> ServiceConfig:
    providers = _load_providers(settings.providers_path)
    symbols = _load_symbols(settings.symbols_path)

    providers_by_name: dict[str, ProviderConfig] = {}
    symbols_by_name: dict[str, SymbolConfig] = {}

    for provider in providers:
        if provider.name in providers_by_name:
            raise ValueError(f"Duplicate provider found: {provider.name}")
        providers_by_name[provider.name] = provider

    for symbol in symbols:
        if symbol.symbol in symbols_by_name:
            raise ValueError(f"Duplicate symbol found: {symbol.symbol}")
        symbols_by_name[symbol.symbol] = symbol

    return ServiceConfig(
        providers_by_name=providers_by_name,
        symbols_by_name=symbols_by_name,
    )


def _resolve_path(env_name: str, default_value: str) -> Path:
    raw_value = os.getenv(env_name, default_value)
    path = Path(raw_value)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def _load_providers(path: Path) -> list[ProviderConfig]:
    payload = _read_json(path)
    items = payload.get("providers", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise ValueError(
            "Provider configuration must be a list or an object with a providers key"
        )

    providers: list[ProviderConfig] = []
    for item in items:
        providers.append(
            ProviderConfig(
                name=str(item["name"]),
                provider_type=str(item["type"]),
                base_url=str(item.get("base_url", "")).strip(),
                enabled=bool(item.get("enabled", True)),
                request_timeout_seconds=float(item.get("request_timeout_seconds", 10)),
                notes=str(item.get("notes", "")),
            )
        )
    return providers


def _load_symbols(path: Path) -> list[SymbolConfig]:
    payload = _read_json(path)
    items = payload.get("symbols", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise ValueError(
            "Symbol configuration must be a list or an object with a symbols key"
        )

    symbols: list[SymbolConfig] = []
    for item in items:
        symbols.append(
            SymbolConfig(
                symbol=str(item["symbol"]),
                providers={str(key): value for key, value in item["providers"].items()},
                notes=str(item.get("notes", "")),
            )
        )
    return symbols


def _read_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
