from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.exception_handlers import register_exception_handlers


def create_test_application() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    @application.get("/test-http-error")
    async def test_http_error():
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Resource not found")

    @application.get("/test-validation")
    async def test_validation(value: int):
        return {"value": value}

    @application.get("/test-unexpected-error")
    async def test_unexpected_error():
        raise RuntimeError("Sensitive internal details")

    return application


def test_http_exception_returns_standard_error_response():
    application = create_test_application()

    with TestClient(application) as client:
        response = client.get("/test-http-error")

    assert response.status_code == 404
    assert response.json() == {
        "success": False,
        "detail": "Resource not found",
        "error": {
            "code": "HTTP_ERROR",
            "message": "Resource not found",
        },
    }


def test_validation_exception_returns_standard_error_response():
    application = create_test_application()

    with TestClient(application) as client:
        response = client.get("/test-validation", params={"value": "invalid"})

    assert response.status_code == 422

    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"
    assert data["error"]["message"] == "Request validation failed."
    assert data["error"]["details"]


def test_unexpected_exception_hides_internal_details():
    application = create_test_application()

    with TestClient(
        application,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/test-unexpected-error")

    assert response.status_code == 500
    assert response.json() == {
        "success": False,
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        },
    }
    assert "Sensitive internal details" not in response.text
