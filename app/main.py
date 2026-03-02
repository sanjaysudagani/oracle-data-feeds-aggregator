from __future__ import annotations

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import uvicorn

from app.config import load_service_config, load_settings
from app.logger import configure_logging
from app.metrics import set_configuration_counts
from app.service import AggregatorError, OracleAggregatorService


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings.log_level)
    service_config = load_service_config(settings)
    set_configuration_counts(
        provider_count=len(service_config.providers_by_name),
        symbol_count=len(service_config.symbols_by_name),
    )
    service = OracleAggregatorService(settings=settings, service_config=service_config)

    app = FastAPI(
        title="Oracle Data Feeds Aggregator",
        version="1.0.0",
        description="Provider-aware market data aggregator for public crypto price feeds.",
    )
    app.state.service = service

    @app.exception_handler(AggregatorError)
    async def handle_service_error(_, exc: AggregatorError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/health")
    def health() -> dict:
        return service.health()

    @app.get("/state")
    def state() -> dict:
        return service.describe_state()

    @app.get("/providers")
    def providers() -> dict:
        return {"providers": service.list_providers()}

    @app.get("/symbols")
    def symbols() -> dict:
        return {"symbols": service.list_symbols()}

    @app.get("/feeds/{symbol}")
    def feeds(symbol: str) -> dict:
        return service.get_feeds(symbol)

    @app.get("/aggregate/{symbol}")
    def aggregate(symbol: str) -> dict:
        return service.get_aggregate(symbol)

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()


if __name__ == "__main__":
    active_settings = load_settings()
    uvicorn.run(app, host=active_settings.host, port=active_settings.port)
