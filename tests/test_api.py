from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    providers_path = tmp_path / "providers.json"
    symbols_path = tmp_path / "symbols.json"

    providers_path.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "name": "provider-a",
                        "type": "static",
                        "base_url": "",
                        "enabled": True,
                        "request_timeout_seconds": 1,
                    },
                    {
                        "name": "provider-b",
                        "type": "static",
                        "base_url": "",
                        "enabled": True,
                        "request_timeout_seconds": 1,
                    },
                    {
                        "name": "provider-disabled",
                        "type": "static",
                        "base_url": "",
                        "enabled": False,
                        "request_timeout_seconds": 1,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    symbols_path.write_text(
        json.dumps(
            {
                "symbols": [
                    {
                        "symbol": "BTC-USD",
                        "providers": {
                            "provider-a": {
                                "price": 100,
                                "bid": 99,
                                "ask": 101,
                                "volume": 10,
                            },
                            "provider-b": {
                                "price": 110,
                                "bid": 100,
                                "ask": 111,
                                "volume": 11,
                            },
                            "provider-disabled": {"price": 999},
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("FEED_PROVIDERS_PATH", str(providers_path))
    monkeypatch.setenv("FEED_SYMBOLS_PATH", str(symbols_path))
    monkeypatch.setenv("CACHE_TTL_SECONDS", "60")

    return TestClient(create_app())


def test_health_endpoint(test_client: TestClient) -> None:
    response = test_client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured_providers"] == 3
    assert payload["configured_symbols"] == 1


def test_providers_endpoint_lists_provider_configs(test_client: TestClient) -> None:
    response = test_client.get("/providers")
    assert response.status_code == 200
    providers = response.json()["providers"]
    assert providers[0]["name"] == "provider-a"
    assert providers[0]["type"] == "static"


def test_symbols_endpoint_lists_supported_symbols(test_client: TestClient) -> None:
    response = test_client.get("/symbols")
    assert response.status_code == 200
    assert response.json()["symbols"][0]["symbol"] == "BTC-USD"


def test_feeds_endpoint_returns_raw_quotes(test_client: TestClient) -> None:
    response = test_client.get("/feeds/BTC-USD")
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider_count"] == 2
    assert payload["quotes"][0]["provider"] == "provider-a"


def test_aggregate_endpoint_returns_median_price(test_client: TestClient) -> None:
    response = test_client.get("/aggregate/BTC-USD")
    assert response.status_code == 200
    payload = response.json()
    assert payload["aggregate_price"] == 105.0
    assert payload["best_bid"] == 100.0
    assert payload["best_ask"] == 101.0


def test_aggregate_uses_cache_on_second_request(test_client: TestClient) -> None:
    first_response = test_client.get("/aggregate/BTC-USD")
    second_response = test_client.get("/aggregate/BTC-USD")
    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["quotes"][0]["cached"] is True


def test_unknown_symbol_returns_404(test_client: TestClient) -> None:
    response = test_client.get("/aggregate/ADA-USD")
    assert response.status_code == 404
    assert "Unknown symbol" in response.json()["detail"]


def test_metrics_endpoint_returns_prometheus_output(test_client: TestClient) -> None:
    response = test_client.get("/metrics")
    assert response.status_code == 200
    assert "oracle_aggregator_provider_requests_total" in response.text


def test_state_endpoint_includes_recent_requests(test_client: TestClient) -> None:
    test_client.get("/aggregate/BTC-USD")
    response = test_client.get("/state")
    assert response.status_code == 200
    payload = response.json()
    assert payload["cache_entries"] == 2
    assert payload["recent_requests"]
