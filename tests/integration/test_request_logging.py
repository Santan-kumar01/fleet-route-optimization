import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.middleware.request_logging import RequestLoggingMiddleware


def create_test_application() -> FastAPI:
    application = FastAPI()
    application.add_middleware(RequestLoggingMiddleware)

    @application.get("/test-logging")
    async def test_logging():
        return {"message": "Logging works"}

    return application


def test_request_logging_records_request_details(caplog):
    application = create_test_application()

    with caplog.at_level(
        logging.INFO,
        logger="src.middleware.request_logging",
    ):
        with TestClient(application) as client:
            response = client.get("/test-logging")

    assert response.status_code == 200
    assert "Request completed" in caplog.text
    assert "method=GET" in caplog.text
    assert "path=/test-logging" in caplog.text
    assert "status_code=200" in caplog.text
    assert "duration_ms=" in caplog.text
