"""Configuracoes centrais da aplicacao GearFlow."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Parametros de configuracao carregados via variaveis de ambiente."""

    app_name: str = "GearFlow API"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./gearflow.db"
    payment_max_retries: int = 2
    payment_retry_base_delay: float = 0.05
    circuit_breaker_failure_threshold: int = 3
    circuit_breaker_recovery_timeout: float = 30.0
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Constroi a instancia de configuracao a partir do ambiente atual."""
    return Settings(
        app_name=os.getenv("GEARFLOW_APP_NAME", "GearFlow API"),
        app_version=os.getenv("GEARFLOW_APP_VERSION", "1.0.0"),
        database_url=os.getenv("GEARFLOW_DATABASE_URL", "sqlite:///./gearflow.db"),
        payment_max_retries=int(os.getenv("GEARFLOW_PAYMENT_MAX_RETRIES", "2")),
        payment_retry_base_delay=float(os.getenv("GEARFLOW_PAYMENT_RETRY_DELAY", "0.05")),
        circuit_breaker_failure_threshold=int(os.getenv("GEARFLOW_CB_FAILURE_THRESHOLD", "3")),
        circuit_breaker_recovery_timeout=float(os.getenv("GEARFLOW_CB_RECOVERY_TIMEOUT", "30.0")),
        log_level=os.getenv("GEARFLOW_LOG_LEVEL", "INFO"),
    )
