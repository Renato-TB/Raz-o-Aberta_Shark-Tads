"""Testes de Balanço Patrimonial, DRE, Razão por conta e Dashboard."""

from __future__ import annotations

from backend.app.infrastructure.db.database import db_session
from backend.app.services.accounting_service import registrar_fato
from backend.app.services.reports_service import (
    balanco_patrimonial,
    dashboard_e_indicadores,
    dre,
    razao_conta,
)


def test_cenario_demo_lucro_5000_e_caixa_5000(isolated_db):
    with db_session(isolated_db) as conn:
        dash = dashboard_e_indicadores(conn, 1)
        bp = balanco_patrimonial(conn, 1)
        dre_res = dre(conn, 1)

        assert dash["disponibilidades"]["caixa_centavos"] == 500_000  # R$ 5.000,00
        assert dre_res["resultado_liquido_centavos"] == 500_000       # R$ 5.000,00
        assert dre_res["status_resultado"] == "LUCRO"
        assert bp["equilibrado"] is True
        assert bp["ativo"]["total_centavos"] == 1_000_000             # R$ 10.000,00
        assert bp["total_passivo_pl_centavos"] == 1_000_000
        assert dash["indicadores"]["ipca_12m_pct"] > 0
        assert dash["indicadores"]["selic_anual_pct"] > 0


def test_cenario_prejuizo_e_filtro_datas_dre(isolated_db):
    with db_session(isolated_db) as conn:
        registrar_fato(
            conn,
            empresa_id=1,
            fato_tipo="PAGAMENTO_DESPESA",
            data="2026-12-10",
            valor_reais=7000.0,
            forma_pagamento="CAIXA",
            tipo_despesa="ADMINISTRATIVA",
            descricao_extra="Despesa extraordinária",
            produto_id=None,
            incluir_impostos_por_fora=False,
        )
        dre_total = dre(conn, 1)
        assert dre_total["resultado_liquido_centavos"] == -200_000  # -R$ 2.000,00
        assert dre_total["status_resultado"] == "PREJUÍZO"

        # Filtro apenas até 2026-12-08 mantém o lucro original de R$ 5.000,00
        dre_antes = dre(conn, 1, data_inicio="2026-12-01", data_fim="2026-12-08")
        assert dre_antes["resultado_liquido_centavos"] == 500_000
        assert dre_antes["status_resultado"] == "LUCRO"


def test_razao_conta_caixa_saldo_progressivo(isolated_db):
    with db_session(isolated_db) as conn:
        conta_caixa = conn.execute(
            "SELECT id FROM contas WHERE empresa_id = 1 AND codigo = '1.1.01'"
        ).fetchone()
        razao = razao_conta(conn, 1, int(conta_caixa["id"]))
        assert razao["saldo_final_centavos"] == 500_000
        assert len(razao["movimentos"]) >= 4
        assert razao["movimentos"][-1]["saldo_centavos"] == 500_000
