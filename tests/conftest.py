"""Fixtures compartilhadas para os testes automatizados da GearFlow API."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gearflow.config import Settings
from gearflow.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Cria cliente HTTP isolado com banco SQLite temporario por teste."""
    db_file = tmp_path / "test_gearflow.db"
    settings = Settings(
        database_url=f"sqlite:///{db_file}",
        payment_max_retries=2,
        payment_retry_base_delay=0.0,
        circuit_breaker_failure_threshold=3,
        circuit_breaker_recovery_timeout=30.0,
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client
