"""Configurações centrais do Razão Aberta."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BASE_DIR / "data"
FRONTEND_DIR = BASE_DIR / "frontend"


@dataclass(frozen=True)
class Settings:
    """Configurações imutáveis carregadas de variáveis de ambiente com defaults seguros."""

    app_name: str = "Razão Aberta"
    app_version: str = "1.0.0"
    db_path: Path = Path(os.getenv("RAZAO_DB_PATH", str(DATA_DIR / "razao_aberta.db")))
    rfb_local_url: str = os.getenv(
        "RFB_LOCAL_URL", "http://localhost:8080/api/calculadora"
    )
    rfb_piloto_url: str = os.getenv(
        "RFB_PILOTO_URL",
        "https://piloto-cbs.tributos.gov.br/servico/calculadora-consumo/api",
    )
    brasilapi_base_url: str = "https://brasilapi.com.br/api"
    ibge_base_url: str = "https://servicodados.ibge.gov.br/api/v1/localidades"
    bcb_sgs_base_url: str = "https://api.bcb.gov.br/dados/serie/bcdata.sgs"
    auth_secret: str = os.getenv(
        "RAZAO_AUTH_SECRET", "razao-aberta-chave-local-demonstracao-2026"
    )
    modo_banca_default: bool = os.getenv("RAZAO_MODO_BANCA", "false").lower() == "true"


settings = Settings()
