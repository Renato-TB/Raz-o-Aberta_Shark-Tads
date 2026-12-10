"""Conectores de APIs públicas (BrasilAPI, IBGE, Banco Central) com cache SQLite."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import httpx

from ...core.config import settings
from ...core.exceptions import NotFoundError, ValidationError


def _ler_cache(conn: sqlite3.Connection, chave: str) -> dict | None:
    row = conn.execute(
        "SELECT chave, fonte, resposta_json, obtido_em FROM cache_api WHERE chave = ?",
        (chave,),
    ).fetchone()
    if row is None:
        return None
    return {
        "chave": row["chave"],
        "fonte": row["fonte"],
        "dados": json.loads(row["resposta_json"]),
        "obtido_em": row["obtido_em"],
    }


def _salvar_cache(conn: sqlite3.Connection, chave: str, fonte: str, dados: Any) -> None:
    conn.execute(
        """
        INSERT INTO cache_api (chave, fonte, resposta_json, obtido_em)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(chave) DO UPDATE SET
            fonte = excluded.fonte,
            resposta_json = excluded.resposta_json,
            obtido_em = CURRENT_TIMESTAMP
        """,
        (chave, fonte, json.dumps(dados, ensure_ascii=False)),
    )
    conn.commit()


def is_modo_banca(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT valor FROM configuracoes WHERE chave = 'modo_banca'"
    ).fetchone()
    return bool(row and row["valor"] == "true")


def set_modo_banca(conn: sqlite3.Connection, ativo: bool) -> bool:
    conn.execute(
        """
        INSERT INTO configuracoes (chave, valor) VALUES ('modo_banca', ?)
        ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor
        """,
        ("true" if ativo else "false",),
    )
    conn.commit()
    return ativo


def consultar_cnpj(conn: sqlite3.Connection, cnpj: str) -> dict:
    """Consulta CNPJ na BrasilAPI com cache automático e suporte total ao Modo Banca."""
    digitos = "".join(ch for ch in cnpj if ch.isdigit())
    if len(digitos) != 14:
        raise ValidationError("CNPJ deve conter 14 dígitos.")

    chave = f"cnpj:{digitos}"
    banca = is_modo_banca(conn)

    if not banca:
        try:
            resp = httpx.get(
                f"{settings.brasilapi_base_url}/cnpj/v1/{digitos}",
                timeout=3.5,
            )
            if resp.status_code == 200:
                dados = resp.json()
                normalizado = {
                    "cnpj": digitos,
                    "razao_social": dados.get("razao_social") or dados.get("nome_fantasia") or "",
                    "nome_fantasia": dados.get("nome_fantasia") or "",
                    "cnae_fiscal_descricao": dados.get("cnae_fiscal_descricao") or "",
                    "codigo_municipio_ibge": int(dados.get("codigo_municipio_ibge") or 3168606),
                    "municipio": dados.get("municipio") or "",
                    "uf": dados.get("uf") or "MG",
                    "opcao_pelo_simples": bool(dados.get("opcao_pelo_simples")),
                    "opcao_pelo_mei": bool(dados.get("opcao_pelo_mei")),
                }
                _salvar_cache(conn, chave, "BrasilAPI_CNPJ_LIVE", normalizado)
                return {**normalizado, "origem": "LIVE_API", "em_cache": False}
        except Exception:
            pass

    cached = _ler_cache(conn, chave)
    if cached:
        return {
            **cached["dados"],
            "origem": "CACHE_OFFLINE" if banca else "CACHE_FALLBACK",
            "em_cache": True,
            "obtido_em": cached["obtido_em"],
        }

    raise NotFoundError(
        f"CNPJ {digitos} não encontrado no cache offline."
        if banca
        else f"Não foi possível consultar o CNPJ {digitos} na BrasilAPI nem no cache."
    )


def listar_municipios_ibge(conn: sqlite3.Connection, uf: str) -> dict:
    """Consulta municípios de uma UF via API IBGE Localidades com cache."""
    uf_norm = uf.strip().upper()
    if len(uf_norm) != 2:
        raise ValidationError("UF deve conter 2 letras (ex.: MG).")

    chave = f"ibge:municipios:{uf_norm}"
    banca = is_modo_banca(conn)

    if not banca:
        try:
            resp = httpx.get(
                f"{settings.ibge_base_url}/estados/{uf_norm}/municipios",
                timeout=3.5,
            )
            if resp.status_code == 200:
                lista = [{"id": int(m["id"]), "nome": m["nome"]} for m in resp.json()]
                _salvar_cache(conn, chave, "IBGE_LOCALIDADES_LIVE", lista)
                return {"uf": uf_norm, "municipios": lista, "origem": "LIVE_API"}
        except Exception:
            pass

    cached = _ler_cache(conn, chave)
    if cached:
        return {
            "uf": uf_norm,
            "municipios": cached["dados"],
            "origem": "CACHE_OFFLINE" if banca else "CACHE_FALLBACK",
        }
    return {"uf": uf_norm, "municipios": [], "origem": "VAZIO"}


def buscar_ncm(conn: sqlite3.Connection, termo: str) -> dict:
    """Busca códigos NCM por descrição ou código na BrasilAPI com cache."""
    q = termo.strip().lower()
    if not q:
        cached = _ler_cache(conn, "ncm:default")
        return {
            "termo": "",
            "itens": cached["dados"] if cached else [],
            "origem": "CACHE_OFFLINE",
        }

    chave = f"ncm:{q}"
    banca = is_modo_banca(conn)

    if not banca:
        try:
            resp = httpx.get(
                f"{settings.brasilapi_base_url}/ncm/v1",
                params={"search": q},
                timeout=3.5,
            )
            if resp.status_code == 200:
                raw = resp.json()[:20]
                itens = [
                    {
                        "codigo": item.get("codigo", ""),
                        "codigo_limpo": "".join(c for c in item.get("codigo", "") if c.isdigit()),
                        "descricao": item.get("descricao", ""),
                    }
                    for item in raw
                ]
                _salvar_cache(conn, chave, "BrasilAPI_NCM_LIVE", itens)
                return {"termo": q, "itens": itens, "origem": "LIVE_API"}
        except Exception:
            pass

    cached = _ler_cache(conn, chave)
    if cached:
        return {
            "termo": q,
            "itens": cached["dados"],
            "origem": "CACHE_OFFLINE" if banca else "CACHE_FALLBACK",
        }

    # Busca aproximada dentro do cache padrão
    padrao = _ler_cache(conn, "ncm:default")
    if padrao:
        filtrados = [
            it
            for it in padrao["dados"]
            if q in it["descricao"].lower() or q in it["codigo_limpo"]
        ]
        if filtrados:
            return {"termo": q, "itens": filtrados, "origem": "CACHE_OFFLINE"}

    return {"termo": q, "itens": [], "origem": "CACHE_OFFLINE"}


def obter_indicadores_bcb(conn: sqlite3.Connection) -> dict:
    """Obtém IPCA (série 433) e Selic (série 11) do Banco Central com cache."""
    banca = is_modo_banca(conn)
    origem = "CACHE_OFFLINE" if banca else "CACHE_FALLBACK"

    def _buscar_serie(serie: int, cache_key: str, fonte_live: str) -> tuple[list[dict], str]:
        nonlocal origem
        if not banca:
            try:
                resp = httpx.get(
                    f"{settings.bcb_sgs_base_url}.{serie}/dados/ultimos/12",
                    params={"formato": "json"},
                    timeout=3.5,
                )
                if resp.status_code == 200:
                    dados = resp.json()
                    _salvar_cache(conn, cache_key, fonte_live, dados)
                    return dados, "LIVE_API"
            except Exception:
                pass
        cached = _ler_cache(conn, cache_key)
        return (cached["dados"] if cached else []), origem

    ipca_series, orig_ipca = _buscar_serie(433, "bcb:ipca_433", "BCB_SGS_433_LIVE")
    selic_series, orig_selic = _buscar_serie(11, "bcb:selic_11", "BCB_SGS_11_LIVE")

    # Acumulado 12 meses composto para IPCA: prod(1 + r/100) - 1
    fator_ipca = 1.0
    for item in ipca_series:
        try:
            fator_ipca *= 1.0 + float(str(item["valor"]).replace(",", ".")) / 100.0
        except (KeyError, ValueError):
            continue
    ipca_12m_pct = round((fator_ipca - 1.0) * 100.0, 2)

    # Selic diária -> anualizada (252 dias úteis)
    selic_anual_pct = 12.25
    if selic_series:
        try:
            ultima_diaria = float(str(selic_series[-1]["valor"]).replace(",", ".")) / 100.0
            selic_anual_pct = round(((1.0 + ultima_diaria) ** 252 - 1.0) * 100.0, 2)
        except (KeyError, ValueError):
            pass

    return {
        "ipca_12m_pct": ipca_12m_pct,
        "selic_anual_pct": selic_anual_pct,
        "ipca_serie": ipca_series,
        "selic_serie": selic_series,
        "origem": "LIVE_API" if (orig_ipca == "LIVE_API" or orig_selic == "LIVE_API") else origem,
    }


def listar_feriados(conn: sqlite3.Connection, ano: int) -> dict:
    """Lista feriados nacionais via BrasilAPI com cache."""
    chave = f"feriados:{ano}"
    banca = is_modo_banca(conn)

    if not banca:
        try:
            resp = httpx.get(
                f"{settings.brasilapi_base_url}/feriados/v1/{ano}",
                timeout=3.5,
            )
            if resp.status_code == 200:
                dados = resp.json()
                _salvar_cache(conn, chave, "BrasilAPI_Feriados_LIVE", dados)
                return {"ano": ano, "feriados": dados, "origem": "LIVE_API"}
        except Exception:
            pass

    cached = _ler_cache(conn, chave)
    return {
        "ano": ano,
        "feriados": cached["dados"] if cached else [],
        "origem": "CACHE_OFFLINE" if banca else "CACHE_FALLBACK",
    }
