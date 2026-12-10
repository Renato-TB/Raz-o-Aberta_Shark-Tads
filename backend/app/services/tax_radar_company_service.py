"""Serviços de Imposto Explicado, Radar do Regime e Gestão de Empresas/Produtos."""

from __future__ import annotations

import json
import sqlite3

from ..core.exceptions import NotFoundError, ValidationError
from ..core.money import centavos_para_float, formatar_brl, reais_para_centavos
from ..domain.tax_rules import comparar_simples_puro_vs_hibrido
from ..infrastructure.db.seed import (
    criar_plano_contas_para_empresa,
    criar_produtos_padrao_para_empresa,
)
from ..infrastructure.gateways.public_apis_gateway import consultar_cnpj, is_modo_banca
from ..infrastructure.gateways.rfb_calculator_gateway import calcular_imposto_rfb


def simular_imposto(
    conn: sqlite3.Connection,
    *,
    empresa_id: int,
    data_fato: str,
    valor_reais: float,
    produto_id: int | None = None,
    ncm: str = "25232910",
    cst: str = "000",
    c_class_trib: str = "000001",
    unidade: str = "UN",
    salvar_historico: bool = True,
) -> dict:
    """Simula CBS/IBS via gateway RFB/motor local e opcionalmente persiste na tabela de simulações."""
    empresa = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not empresa:
        raise NotFoundError("Empresa não encontrada.")

    if produto_id is not None:
        prod = conn.execute(
            "SELECT * FROM produtos WHERE id = ? AND empresa_id = ?",
            (produto_id, empresa_id),
        ).fetchone()
        if not prod:
            raise NotFoundError("Produto não encontrado.")
        ncm = prod["ncm"]
        cst = prod["cst"]
        c_class_trib = prod["c_class_trib"]
        unidade = prod["unidade"]

    base_centavos = reais_para_centavos(valor_reais)
    calc = calcular_imposto_rfb(
        data_fato=data_fato,
        municipio_ibge=int(empresa["municipio_ibge"]),
        uf=empresa["uf"],
        ncm=ncm,
        cst=cst,
        c_class_trib=c_class_trib,
        base_calculo_centavos=base_centavos,
        unidade=unidade,
        modo_banca=is_modo_banca(conn),
    )

    sim_id = None
    if salvar_historico:
        cur = conn.execute(
            """
            INSERT INTO simulacoes_tributarias (
                empresa_id, data_fato, valor_base_centavos, produto_id, ncm, cst, c_class_trib,
                regime_origem, cbs_centavos, ibs_estadual_centavos, ibs_municipal_centavos,
                aliquota_cbs, aliquota_ibs_est, aliquota_ibs_mun, status_calculo, fonte_calculo,
                memoria_calculo_json, fundamentacao_legal_json, xml_nfe
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                empresa_id,
                data_fato,
                base_centavos,
                produto_id,
                ncm,
                cst,
                c_class_trib,
                empresa["regime"],
                calc["cbs_centavos"],
                calc["ibs_estadual_centavos"],
                calc["ibs_municipal_centavos"],
                calc["aliquota_cbs"],
                calc["aliquota_ibs_est"],
                calc["aliquota_ibs_mun"],
                calc["status_calculo"],
                calc["fonte_calculo"],
                json.dumps(calc["memoria_calculo"], ensure_ascii=False),
                json.dumps(calc["fundamentacao_legal"], ensure_ascii=False),
                calc["xml_nfe"],
            ),
        )
        conn.commit()
        sim_id = int(cur.lastrowid)

    return {
        "simulacao_id": sim_id,
        "empresa_id": empresa_id,
        "municipio_ibge": int(empresa["municipio_ibge"]),
        "uf": empresa["uf"],
        "data_fato": data_fato,
        "ncm": ncm,
        "cst": cst,
        "c_class_trib": c_class_trib,
        **calc,
        "base_calculo_formatado": formatar_brl(calc["base_calculo_centavos"]),
        "cbs_formatado": formatar_brl(calc["cbs_centavos"]),
        "ibs_estadual_formatado": formatar_brl(calc["ibs_estadual_centavos"]),
        "ibs_municipal_formatado": formatar_brl(calc["ibs_municipal_centavos"]),
        "ibs_total_formatado": formatar_brl(calc["ibs_total_centavos"]),
        "total_tributos_formatado": formatar_brl(calc["total_tributos_centavos"]),
        "total_com_impostos_formatado": formatar_brl(calc["total_com_impostos_centavos"]),
    }


def listar_historico_simulacoes(conn: sqlite3.Connection, empresa_id: int, limit: int = 30) -> list[dict]:
    rows = conn.execute(
        """
        SELECT * FROM simulacoes_tributarias
        WHERE empresa_id = ?
        ORDER BY id DESC LIMIT ?
        """,
        (empresa_id, limit),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "data_fato": r["data_fato"],
            "ncm": r["ncm"],
            "cst": r["cst"],
            "c_class_trib": r["c_class_trib"],
            "base_calculo_centavos": r["valor_base_centavos"],
            "base_calculo_formatado": formatar_brl(r["valor_base_centavos"]),
            "cbs_centavos": r["cbs_centavos"],
            "cbs_formatado": formatar_brl(r["cbs_centavos"]),
            "ibs_total_centavos": r["ibs_estadual_centavos"] + r["ibs_municipal_centavos"],
            "ibs_total_formatado": formatar_brl(
                r["ibs_estadual_centavos"] + r["ibs_municipal_centavos"]
            ),
            "aliquota_cbs": r["aliquota_cbs"],
            "status_calculo": r["status_calculo"],
            "fonte_calculo": r["fonte_calculo"],
            "criado_em": r["criado_em"],
        }
        for r in rows
    ]


def comparar_radar_empresa(
    conn: sqlite3.Connection,
    *,
    empresa_id: int,
    faturamento_mes_reais: float | None = None,
    compras_creditaveis_reais: float | None = None,
    rbt12_reais: float | None = None,
    folha12_reais: float | None = None,
    atividade: str = "COMERCIO",
    ano: int = 2027,
    crt: int = 1,
) -> dict:
    """Roda o comparativo Simples Puro vs Híbrido com base nas vendas reais do livro ou valores simulados."""
    empresa = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not empresa:
        raise NotFoundError("Empresa não encontrada.")

    # Se não informado, soma Receitas de Vendas e Compras de Estoque do diário (ou usa default demonstrativo)
    if faturamento_mes_reais is None:
        row_fat = conn.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN p.tipo = 'C' THEN p.valor_centavos ELSE -p.valor_centavos END), 0) AS total
            FROM partidas p
            JOIN contas c ON c.id = p.conta_id
            JOIN lancamentos l ON l.id = p.lancamento_id
            WHERE l.empresa_id = ? AND c.codigo = '4.1.01'
            """,
            (empresa_id,),
        ).fetchone()
        faturamento_centavos = max(0, int(row_fat["total"])) or 1_000_000  # fallback R$ 10.000,00
    else:
        faturamento_centavos = reais_para_centavos(faturamento_mes_reais)

    if compras_creditaveis_reais is None:
        row_comp = conn.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN p.tipo = 'D' THEN p.valor_centavos ELSE 0 END), 0) AS total
            FROM partidas p
            JOIN contas c ON c.id = p.conta_id
            JOIN lancamentos l ON l.id = p.lancamento_id
            WHERE l.empresa_id = ? AND c.codigo = '1.1.04'
            """,
            (empresa_id,),
        ).fetchone()
        compras_centavos = max(0, int(row_comp["total"])) or 600_000
    else:
        compras_centavos = reais_para_centavos(compras_creditaveis_reais)

    rbt12_centavos = (
        reais_para_centavos(rbt12_reais)
        if rbt12_reais is not None
        else int(empresa["rbt12_centavos"])
    )
    folha12_centavos = (
        reais_para_centavos(folha12_reais)
        if folha12_reais is not None
        else int(empresa["folha12_centavos"])
    )

    comp = comparar_simples_puro_vs_hibrido(
        faturamento_mes_centavos=faturamento_centavos,
        compras_creditaveis_centavos=compras_centavos,
        rbt12_centavos=rbt12_centavos,
        folha12_centavos=folha12_centavos,
        atividade=atividade,
        ano=ano,
        crt=crt,
    )

    # Enriquecer com formatação BRL para UI direta
    comp["empresa"] = {
        "id": empresa["id"],
        "razao_social": empresa["razao_social"],
        "regime_atual": empresa["regime"],
    }
    comp["faturamento_mes_formatado"] = formatar_brl(comp["faturamento_mes_centavos"])
    comp["compras_creditaveis_formatado"] = formatar_brl(comp["compras_creditaveis_centavos"])
    comp["rbt12_formatado"] = formatar_brl(rbt12_centavos)
    comp["folha12_formatado"] = formatar_brl(folha12_centavos)
    comp["puro"]["das_formatado"] = formatar_brl(comp["puro"]["das_centavos"])
    comp["puro"]["total_tributos_formatado"] = formatar_brl(comp["puro"]["total_tributos_centavos"])
    comp["puro"]["credito_transferido_b2b_formatado"] = formatar_brl(
        comp["puro"]["credito_transferido_b2b_centavos"]
    )
    comp["hibrido"]["das_residual_formatado"] = formatar_brl(comp["hibrido"]["das_residual_centavos"])
    comp["hibrido"]["debito_cbs_ibs_formatado"] = formatar_brl(
        comp["hibrido"]["debito_cbs_ibs_centavos"]
    )
    comp["hibrido"]["credito_compras_formatado"] = formatar_brl(
        comp["hibrido"]["credito_compras_centavos"]
    )
    comp["hibrido"]["rtc_liquido_formatado"] = formatar_brl(comp["hibrido"]["rtc_liquido_centavos"])
    comp["hibrido"]["total_tributos_formatado"] = formatar_brl(
        comp["hibrido"]["total_tributos_centavos"]
    )
    comp["hibrido"]["credito_transferido_b2b_formatado"] = formatar_brl(
        comp["hibrido"]["credito_transferido_b2b_centavos"]
    )
    comp["diferenca_carga_formatado"] = formatar_brl(comp["diferenca_carga_centavos"])
    comp["ganho_credito_b2b_formatado"] = formatar_brl(comp["ganho_credito_b2b_centavos"])
    return comp


def obter_empresa_ativa(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        "SELECT * FROM empresas ORDER BY ativa DESC, id ASC LIMIT 1"
    ).fetchone()
    if not row:
        raise NotFoundError("Nenhuma empresa cadastrada.")
    return dict(row)


def listar_empresas(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM empresas ORDER BY ativa DESC, id ASC").fetchall()
    return [
        {
            **dict(r),
            "rbt12_reais": centavos_para_float(r["rbt12_centavos"]),
            "folha12_reais": centavos_para_float(r["folha12_centavos"]),
        }
        for r in rows
    ]


def criar_empresa(
    conn: sqlite3.Connection,
    *,
    razao_social: str,
    nome_fantasia: str,
    cnpj: str,
    cnae: str,
    municipio: str,
    municipio_ibge: int,
    uf: str,
    regime: str,
    rbt12_reais: float,
    folha12_reais: float,
    anexo_simples: str,
    ativar: bool = True,
) -> dict:
    if ativar:
        conn.execute("UPDATE empresas SET ativa = 0")

    cur = conn.execute(
        """
        INSERT INTO empresas (
            razao_social, nome_fantasia, cnpj, cnae, municipio, municipio_ibge,
            uf, regime, rbt12_centavos, folha12_centavos, anexo_simples, ativa
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            razao_social.strip(),
            nome_fantasia.strip(),
            cnpj.strip(),
            cnae.strip(),
            municipio.strip(),
            int(municipio_ibge),
            uf.strip().upper(),
            regime,
            reais_para_centavos(rbt12_reais),
            reais_para_centavos(folha12_reais),
            anexo_simples,
            1 if ativar else 0,
        ),
    )
    empresa_id = int(cur.lastrowid)
    criar_plano_contas_para_empresa(conn, empresa_id)
    criar_produtos_padrao_para_empresa(conn, empresa_id)
    conn.commit()
    row = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    return dict(row)


def criar_empresa_por_cnpj(
    conn: sqlite3.Connection,
    *,
    cnpj: str,
    regime: str,
    rbt12_reais: float,
    folha12_reais: float,
    anexo_simples: str,
) -> dict:
    dados = consultar_cnpj(conn, cnpj)
    dig = dados["cnpj"]
    cnpj_fmt = f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:14]}"
    empresa = criar_empresa(
        conn,
        razao_social=dados["razao_social"] or f"Empresa {cnpj_fmt}",
        nome_fantasia=dados.get("nome_fantasia", ""),
        cnpj=cnpj_fmt,
        cnae=dados.get("cnae_fiscal_descricao", ""),
        municipio=dados.get("municipio") or "Teófilo Otoni",
        municipio_ibge=int(dados.get("codigo_municipio_ibge") or 3168606),
        uf=dados.get("uf") or "MG",
        regime=regime,
        rbt12_reais=rbt12_reais,
        folha12_reais=folha12_reais,
        anexo_simples=anexo_simples,
        ativar=True,
    )
    return {
        "empresa": empresa,
        "dados_cnpj": dados,
    }


def ativar_empresa(conn: sqlite3.Connection, empresa_id: int) -> dict:
    row = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not row:
        raise NotFoundError("Empresa não encontrada.")
    conn.execute("UPDATE empresas SET ativa = 0")
    conn.execute("UPDATE empresas SET ativa = 1 WHERE id = ?", (empresa_id,))
    conn.commit()
    return dict(conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone())


def atualizar_regime_empresa(conn: sqlite3.Connection, empresa_id: int, regime: str) -> dict:
    if regime not in ("REGULAR", "SIMPLES_PURO", "SIMPLES_HIBRIDO"):
        raise ValidationError("Regime inválido.")
    conn.execute("UPDATE empresas SET regime = ? WHERE id = ?", (regime, empresa_id))
    conn.commit()
    row = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not row:
        raise NotFoundError("Empresa não encontrada.")
    return dict(row)
