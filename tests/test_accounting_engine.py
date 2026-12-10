"""Testes do Motor Contábil: partidas dobradas, trava D=C, fatos e OT CFC 1/2026."""

from __future__ import annotations

import pytest

from backend.app.core.exceptions import UnbalancedEntryError, ValidationError
from backend.app.infrastructure.db.database import db_session, reset_schema_clean
from backend.app.infrastructure.db.seed import seed_database
from backend.app.services.accounting_service import criar_lancamento, registrar_fato


def test_trava_debito_igual_credito_com_diferenca_em_reais(isolated_db):
    with db_session(isolated_db) as conn:
        contas = conn.execute("SELECT id FROM contas WHERE empresa_id = 1 ORDER BY id LIMIT 2").fetchall()
        with pytest.raises(UnbalancedEntryError) as exc_info:
            criar_lancamento(
                conn,
                empresa_id=1,
                data="2026-12-09",
                historico="Tentativa desbalanceada",
                partidas_raw=[
                    {"conta_id": contas[0]["id"], "tipo": "D", "valor_reais": 500.0},
                    {"conta_id": contas[1]["id"], "tipo": "C", "valor_reais": 400.0},
                ],
            )
        assert exc_info.value.details["diferenca_abs_centavos"] == 10000
        assert "R$ 100,00" in exc_info.value.message


def test_rejeita_valor_zero_ou_menos_de_duas_partidas(isolated_db):
    with db_session(isolated_db) as conn:
        conta = conn.execute("SELECT id FROM contas WHERE empresa_id = 1 LIMIT 1").fetchone()
        with pytest.raises(ValidationError):
            criar_lancamento(
                conn,
                empresa_id=1,
                data="2026-12-09",
                historico="Apenas uma partida",
                partidas_raw=[{"conta_id": conta["id"], "tipo": "D", "valor_reais": 100.0}],
            )
        with pytest.raises(ValidationError):
            criar_lancamento(
                conn,
                empresa_id=1,
                data="2026-12-09",
                historico="Valor zero",
                partidas_raw=[
                    {"conta_id": conta["id"], "tipo": "D", "valor_reais": 0.0},
                    {"conta_id": conta["id"], "tipo": "C", "valor_reais": 0.0},
                ],
            )


def test_todos_os_fatos_comerciais_geram_partidas_equilibradas(isolated_db):
    reset_schema_clean(isolated_db)
    with db_session(isolated_db) as conn:
        emp_id = seed_database(conn, carregar_demo=False)

        fatos = [
            ("APORTE_CAPITAL", 5000.0, "CAIXA", "OPERACIONAL"),
            ("COMPRA_MERCADORIA", 2000.0, "PRAZO", "OPERACIONAL"),
            ("VENDA_VISTA", 1500.0, "CAIXA", "OPERACIONAL"),
            ("VENDA_PRAZO", 1000.0, "CAIXA", "OPERACIONAL"),
            ("BAIXA_CUSTO", 800.0, "CAIXA", "OPERACIONAL"),
            ("PAGAMENTO_DESPESA", 300.0, "CAIXA", "ADMINISTRATIVA"),
            ("RECEBIMENTO_CLIENTE", 400.0, "BANCOS", "OPERACIONAL"),
        ]
        for fato, valor, pgto, desp in fatos:
            res = registrar_fato(
                conn,
                empresa_id=emp_id,
                fato_tipo=fato,
                data="2026-12-09",
                valor_reais=valor,
                forma_pagamento=pgto,
                tipo_despesa=desp,
            )
            partidas = res["lancamento"]["partidas"]
            soma_d = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "D")
            soma_c = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "C")
            assert soma_d == soma_c > 0


def test_venda_2027_com_imposto_por_fora_ot_cfc_1_2026(isolated_db):
    """Confere o exemplo exato da pág. 7: D Caixa 11.050 / C Receita 10.000 / C CBS 1.040 / C IBS 10."""
    with db_session(isolated_db) as conn:
        res = registrar_fato(
            conn,
            empresa_id=1,
            fato_tipo="VENDA_VISTA",
            data="2027-01-15",
            valor_reais=10000.0,
            forma_pagamento="CAIXA",
            tipo_despesa="OPERACIONAL",
            descricao_extra="Venda 2027",
            produto_id=1,
            incluir_impostos_por_fora=True,
        )
        partidas = {(p["codigo"], p["tipo"]): p["valor_centavos"] for p in res["lancamento"]["partidas"]}
        assert partidas[("1.1.01", "D")] == 1_105_000  # R$ 11.050,00
        assert partidas[("4.1.01", "C")] == 1_000_000  # R$ 10.000,00
        assert partidas[("2.1.03", "C")] == 104_000    # R$ 1.040,00 (CBS 10,4%)
        assert partidas[("2.1.04", "C")] == 1_000      # R$ 10,00 (IBS 0,1%)
