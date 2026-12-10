"""Fixtures compartilhadas para testes isolados do Razão Aberta."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core import config as core_config
from backend.app.infrastructure.db import database as db_module
from backend.app.infrastructure.db.database import apply_schema, db_session
from backend.app.infrastructure.db.seed import seed_database
from backend.app.main import create_app


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cria um banco SQLite temporário limpo e aponta settings.db_path para ele."""
    db_file = tmp_path / "test_razao.db"
    new_settings = core_config.Settings(db_path=db_file, modo_banca_default=True)
    monkeypatch.setattr(core_config, "settings", new_settings)
    monkeypatch.setattr(db_module, "settings", new_settings)

    # Também atualiza referência nos módulos que importaram `settings` diretamente
    from backend.app import main as main_mod
    from backend.app.api.v1 import router as router_mod
    from backend.app.infrastructure.db import seed as seed_mod
    from backend.app.infrastructure.gateways import public_apis_gateway as pub_mod

    monkeypatch.setattr(main_mod, "settings", new_settings)
    monkeypatch.setattr(router_mod, "settings", new_settings)
    monkeypatch.setattr(seed_mod, "settings", new_settings)
    monkeypatch.setattr(pub_mod, "settings", new_settings)

    with db_session(db_file) as conn:
        apply_schema(conn)
        seed_database(conn, carregar_demo=True)

    return db_file


@pytest.fixture()
def client(isolated_db: Path) -> TestClient:
    """Retorna TestClient configurado contra o banco isolado."""
    app = create_app()
    with TestClient(app) as tc:
        yield tc
