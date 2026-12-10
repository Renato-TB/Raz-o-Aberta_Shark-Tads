"""Testes ponta a ponta da API REST, Modo Banca Offline, Backup e Frontend."""

from __future__ import annotations


def test_frontend_raiz_e_endpoints_principais(client):
    home = client.get("/")
    assert home.status_code == 200
    assert "Razão Aberta" in home.text

    dash = client.get("/api/v1/relatorios/dashboard")
    assert dash.status_code == 200
    assert dash.json()["resultado"]["valor_centavos"] == 500_000

    bp = client.get("/api/v1/relatorios/balanco")
    assert bp.status_code == 200
    assert bp.json()["equilibrado"] is True

    integ = client.get("/api/v1/integridade/verificar")
    assert integ.status_code == 200
    assert integ.json()["integro"] is True

    radar = client.get("/api/v1/radar/comparar")
    assert radar.status_code == 200
    assert "puro" in radar.json() and "hibrido" in radar.json()


def test_modo_banca_offline_integracoes_via_cache(client):
    # Ativa modo banca offline
    r_banca = client.post("/api/v1/sistema/modo-banca", json={"ativo": True})
    assert r_banca.status_code == 200
    assert r_banca.json()["modo_banca"] is True

    cnpj = client.get("/api/v1/integracoes/cnpj/45997418000153")
    assert cnpj.status_code == 200
    assert cnpj.json()["origem"] == "CACHE_OFFLINE"
    assert cnpj.json()["codigo_municipio_ibge"] == 3168606

    ibge = client.get("/api/v1/integracoes/ibge/MG")
    assert ibge.status_code == 200
    assert any(m["id"] == 3168606 for m in ibge.json()["municipios"])

    ncm = client.get("/api/v1/integracoes/ncm?q=cimento")
    assert ncm.status_code == 200
    assert any(item["codigo_limpo"] == "25232910" for item in ncm.json()["itens"])

    # Cadastro em 1 passo por CNPJ no modo offline
    cad = client.post(
        "/api/v1/empresas/por-cnpj",
        json={"cnpj": "45997418000153", "regime": "SIMPLES_HIBRIDO"},
    )
    assert cad.status_code == 200
    assert cad.json()["empresa"]["regime"] == "SIMPLES_HIBRIDO"


def test_backup_json_db_e_demo_reset(client):
    bkp_json = client.get("/api/v1/sistema/backup/json")
    assert bkp_json.status_code == 200
    assert len(bkp_json.json()["lancamentos"]) >= 7

    bkp_db = client.get("/api/v1/sistema/backup/db")
    assert bkp_db.status_code == 200
    assert bkp_db.content[:15] == b"SQLite format 3"

    zerar = client.post("/api/v1/sistema/demo/zerar")
    assert zerar.status_code == 200
    assert zerar.json()["equacao"]["total_lancamentos"] == 0

    carregar = client.post("/api/v1/sistema/demo/carregar")
    assert carregar.status_code == 200
    assert carregar.json()["equacao"]["ativo_centavos"] == 1_000_000
