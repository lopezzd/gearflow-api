"""Configuracao de engine SQLAlchemy 2.0, sessoes e health check de banco."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Classe base declarativa para todos os modelos ORM."""


def create_sqlite_engine(database_url: str) -> Engine:
    """Cria engine SQLAlchemy configurada para SQLite ou outro dialeto."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Cria fabrica de sessoes sem expire_on_commit para manter objetos utilizaveis."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Cria automaticamente todas as tabelas caso ainda nao existam."""
    from gearflow.infrastructure import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def check_db_health(session: Session) -> bool:
    """Executa consulta leve para validar conectividade com o banco."""
    try:
        session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Fornece sessao transacional por requisicao garantindo fechamento seguro."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
