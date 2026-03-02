from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram


PROVIDER_REQUESTS_TOTAL = Counter(
    "oracle_aggregator_provider_requests_total",
    "Total upstream provider requests made by the oracle aggregator",
    ["provider", "outcome"],
)
CACHE_HITS_TOTAL = Counter(
    "oracle_aggregator_cache_hits_total",
    "Total cache hits in the oracle aggregator",
    ["provider"],
)
AGGREGATE_REQUESTS_TOTAL = Counter(
    "oracle_aggregator_aggregate_requests_total",
    "Total aggregate requests handled by symbol and outcome",
    ["symbol", "outcome"],
)
PROVIDER_LATENCY_MS = Histogram(
    "oracle_aggregator_provider_latency_ms",
    "Latency for successful provider requests",
    ["provider"],
    buckets=(5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000),
)
CONFIGURED_PROVIDERS = Gauge(
    "oracle_aggregator_configured_providers",
    "Number of configured price feed providers",
)
CONFIGURED_SYMBOLS = Gauge(
    "oracle_aggregator_configured_symbols",
    "Number of configured symbols",
)


def set_configuration_counts(provider_count: int, symbol_count: int) -> None:
    CONFIGURED_PROVIDERS.set(provider_count)
    CONFIGURED_SYMBOLS.set(symbol_count)
