from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.api.v1.router import api_router
from src.core.config import get_settings
from src.core.exception_handlers import register_exception_handlers
from src.core.logging_config import configure_logging
from src.core.rate_limiter import limiter
from src.middleware.request_logging import RequestLoggingMiddleware


configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown."""

    settings = get_settings()
    app.state.settings = settings

    yield


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.state.limiter = limiter
    application.add_exception_handler(
        RateLimitExceeded,
        _rate_limit_exceeded_handler,
    )

    register_exception_handlers(application)

    application.add_middleware(RequestLoggingMiddleware)

    application.include_router(
        api_router,
        prefix="/api/v1",
    )

    return application


app = create_application()
