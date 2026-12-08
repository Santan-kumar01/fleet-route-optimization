from src.core.config import Settings, get_settings


def test_default_settings():
    settings = Settings(_env_file=None)

    assert settings.app_name == "Fleet Route Optimization API"
    assert settings.app_version == "1.0.0"
    assert settings.environment == "development"
    assert settings.debug is False


def test_jwt_configuration():
    settings = Settings(_env_file=None)

    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 30


def test_database_configuration():
    settings = Settings(_env_file=None)

    assert settings.database_url.startswith("postgresql+asyncpg://")


def test_settings_singleton():
    get_settings.cache_clear()

    first = get_settings()
    second = get_settings()

    assert first is second

    get_settings.cache_clear()