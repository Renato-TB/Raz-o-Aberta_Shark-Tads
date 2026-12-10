"""Testes da Calculadora Oficial (CBS 10,4% + IBS 0,1%) e do Radar do Regime."""

from __future__ import annotations

import pytest

from backend.app.core.exceptions import ValidationError
from backend.app.domain.tax_rules import (
    calcular_aliquota_efetiva_simples,
    comparar_simples_puro_vs_hibrido,
)


def test_simulacao_10000_em_2027_retorna_cbs_1040_ibs_10_e_header(client):
    resp = client.post(
        "/api/v1/impostos/simular",
        json={
            "data_fato": "2027-01-15",
            "valor_reais": 10000.0,
            "ncm": "25232910",
            "cst": "000",
            "c_class_trib": "000001",
            "salvar_historico": True,
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("x-warning-dados-simulados") == "true"
    body = resp.json()
    assert body["status_calculo"] == "CALCULO_SIMULADO"
    assert body["cbs_centavos"] == 104_000           # R$ 1.040,00
    assert body["ibs_estadual_centavos"] == 500      # R$ 5,00
    assert body["ibs_municipal_centavos"] == 500     # R$ 5,00
    assert body["ibs_total_centavos"] == 1_000       # R$ 10,00
    assert body["total_com_impostos_centavos"] == 1_105_000
    assert "<IBSCBS>" in body["xml_nfe"]
    assert "<pCBS>10.40</pCBS>" in body["xml_nfe"]


def test_simulacao_2026_ano_teste_aliquota_0_9_e_0_1(client):
    resp = client.post(
        "/api/v1/impostos/simular",
        json={
            "data_fato": "2026-12-09",
            "valor_reais": 10000.0,
            "ncm": "25232910",
            "salvar_historico": False,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status_calculo"] == "CALCULO_OFICIAL"
    assert body["cbs_centavos"] == 9_000   # 0,9% = R$ 90,00
    assert body["ibs_total_centavos"] == 1_000  # 0,1% = R$ 10,00


def test_simples_fator_r_e_recusa_mei():
    # Fator R >= 28% -> Anexo III
    anexo_iii = calcular_aliquota_efetiva_simples(
        rbt12_centavos=36_000_000,
        folha12_centavos=12_000_000,  # 33.33%
        atividade="SERVICOS",
        crt=1,
    )
    assert anexo_iii["anexo"] == "ANEXO_III"

    # Fator R < 28% -> Anexo V
    anexo_v = calcular_aliquota_efetiva_simples(
        rbt12_centavos=36_000_000,
        folha12_centavos=3_600_000,  # 10%
        atividade="SERVICOS",
        crt=1,
    )
    assert anexo_v["anexo"] == "ANEXO_V"

    # Recusa MEI (CRT 4)
    with pytest.raises(ValidationError, match="MEI"):
        comparar_simples_puro_vs_hibrido(
            faturamento_mes_centavos=1_000_000,
            compras_creditaveis_centavos=500_000,
            rbt12_centavos=36_000_000,
            folha12_centavos=7_200_000,
            crt=4,
        )
