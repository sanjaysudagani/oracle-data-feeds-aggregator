# Oracle Data Feeds Aggregator

Python service that normalizes market data from multiple oracle-style price sources into one clean API. This project is useful for builders who want a public example of provider adapters, symbol mapping, caching, observability, and production-friendly DevOps packaging.

## Why This Project Is Useful

- collect prices from more than one source through a single API
- normalize provider-specific symbols such as `BTC-USD` and `XBTUSD`
- return both raw quotes and an aggregated median price
- reduce upstream traffic with a short in-memory cache
- expose Prometheus metrics for provider health, cache hits, and latency
- run locally, in Docker Compose, or in Kubernetes

## Included Provider Adapters

The repo includes three provider adapters:

- `coinbase-exchange`: uses the public Coinbase Exchange product ticker endpoint
- `coinbase-spot`: uses the public Coinbase Data API spot price endpoint
- `static-demo`: optional offline provider for demos, tests, and local experimentation

The sample config is ready for `BTC-USD`, `ETH-USD`, and `SOL-USD`.

## What the API Returns

### `GET /feeds/{symbol}`

Returns the raw provider quotes and any provider errors for that symbol.

### `GET /aggregate/{symbol}`

Returns:

- the normalized symbol
- successful provider quotes
- failed providers
- median price across successful quotes
- best available bid and ask when present
- provider count and cache information

## Endpoints

- `GET /health`
- `GET /state`
- `GET /providers`
- `GET /symbols`
- `GET /feeds/{symbol}`
- `GET /aggregate/{symbol}`
- `GET /metrics`

## Configuration Files

### `config/providers.json`

```json
{
  "providers": [
    {
      "name": "coinbase-exchange",
      "type": "coinbase-exchange",
      "base_url": "https://api.exchange.coinbase.com",
      "enabled": true
    },
    {
      "name": "coinbase-spot",
      "type": "coinbase-spot",
      "base_url": "https://api.coinbase.com",
      "enabled": true
    }
  ]
}
```

### `config/symbols.json`

```json
{
  "symbols": [
    {
      "symbol": "BTC-USD",
      "providers": {
        "coinbase-exchange": {"product_id": "BTC-USD"},
        "coinbase-spot": {"currency_pair": "BTC-USD"}
      }
    }
  ]
}
```

## Environment Variables

Create a local `.env` file from `.env.example`:

```env
SERVICE_NAME=oracle-data-feeds-aggregator
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=INFO
CACHE_TTL_SECONDS=15
FEED_PROVIDERS_PATH=config/providers.json
FEED_SYMBOLS_PATH=config/symbols.json
HOST_PORT=18023
PROMETHEUS_PORT=19093
GRAFANA_PORT=13003
```

What each value means:

- `SERVICE_NAME`: label returned by the API
- `APP_HOST`: bind address for FastAPI
- `APP_PORT`: application port
- `LOG_LEVEL`: application log level
- `CACHE_TTL_SECONDS`: how long successful provider quotes stay in the in-memory cache
- `FEED_PROVIDERS_PATH`: path to the provider adapter config
- `FEED_SYMBOLS_PATH`: path to the symbol mapping config
- `HOST_PORT`: local Docker Compose API port
- `PROMETHEUS_PORT`: local Prometheus port
- `GRAFANA_PORT`: local Grafana port

## Run Locally

### macOS / Linux

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main
```

### Windows (PowerShell)

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
py -m app.main
```

The API is available at `http://127.0.0.1:8000`.

## Example Requests

### Health check

```bash
curl http://127.0.0.1:8000/health
```

### List supported symbols

```bash
curl http://127.0.0.1:8000/symbols
```

### Get raw provider feeds

```bash
curl http://127.0.0.1:8000/feeds/BTC-USD
```

### Get an aggregated price

```bash
curl http://127.0.0.1:8000/aggregate/BTC-USD
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Services:

- API: `http://127.0.0.1:18023`
- Prometheus: `http://127.0.0.1:19093`
- Grafana: `http://127.0.0.1:13003` with default login `admin` / `admin`

## Run Common Commands

```bash
make install
make format
make lint
make test
make ci-local
make docker-up
make docker-down
```

## Monitoring

Prometheus scrapes `/metrics` and Grafana auto-loads a dashboard that shows:

- provider request totals by outcome
- cache hits
- aggregate request totals
- provider latency

## Kubernetes

An example manifest is included at `deploy/kubernetes/oracle-data-feeds-aggregator.yaml`. It includes:

- ConfigMaps for providers and symbols
- Deployment
- Service
- health probes

For production, move sensitive or internal provider settings to Secrets or an external config system.

## Project Structure

```text
app/
  config.py
  logger.py
  main.py
  metrics.py
  models.py
  providers.py
  service.py
config/
  providers.json
  symbols.json
deploy/kubernetes/
  oracle-data-feeds-aggregator.yaml
grafana/
  dashboards/
  provisioning/
prometheus/
  prometheus.yml
tests/
  test_api.py
.github/workflows/
  ci.yml
```

## Security Notes

- `.env` is ignored and never committed
- the service only reads public market data in the sample configuration
- no wallet keys or trading credentials are required
- the static demo adapter can be enabled for offline demos without external API traffic

## License

MIT
