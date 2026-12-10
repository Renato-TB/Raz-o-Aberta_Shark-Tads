"""Serviço de Relatórios Contábeis: Equação A=P+PL, Balanço, DRE, Razão e Dashboard."""

from __future__ import annotations

import sqlite3
from datetime import date

from ..core.exceptions import NotFoundError
from ..core.money import centavos_para_float, formatar_brl
from ..infrastructure.gateways.public_apis_gateway import listar_feriados, obter_indicadores_bcb
from .accounting_service import listar_lancamentos
from .integrity_service import verificar_integridade


def _saldos_por_conta(
    conn: sqlite3.Connection,
    empresa_id: int,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[dict]:
    filtros = ["l.empresa_id = ?"]
    params: list = [empresa_id]
    if data_inicio:
        filtros.append("l.data >= ?")
        params.append(data_inicio)
    if data_fim:
        filtros.append("l.data <= ?")
        params.append(data_fim)

    where_lanc = " AND ".join(filtros)

    rows = conn.execute(
        f"""
        SELECT
            c.id,
            c.codigo,
            c.nome,
            c.tipo,
            c.subgrupo,
            c.natureza,
            c.codigo_referencial_rfb,
            c.is_disponibilidade,
            COALESCE(SUM(CASE WHEN p.tipo = 'D' THEN p.valor_centavos ELSE 0 END), 0) AS total_debito,
            COALESCE(SUM(CASE WHEN p.tipo = 'C' THEN p.valor_centavos ELSE 0 END), 0) AS total_credito
        FROM contas c
        LEFT JOIN partidas p ON p.conta_id = c.id
        LEFT JOIN lancamentos l ON l.id = p.lancamento_id AND {where_lanc}
        WHERE c.empresa_id = ? AND c.ativa = 1
        GROUP BY c.id
        ORDER BY c.codigo ASC
        """,
        (*params, empresa_id),
    ).fetchall()

    # Atenção: se houver filtro de datas no LEFT JOIN com l, partidas sem l correspondente
    # ainda precisam ser excluídas caso existam partidas de outros períodos!
    if data_inicio or data_fim:
        rows = conn.execute(
            f"""
            SELECT
                c.id,
                c.codigo,
                c.nome,
                c.tipo,
                c.subgrupo,
                c.natureza,
                c.codigo_referencial_rfb,
                c.is_disponibilidade,
                COALESCE(SUM(CASE WHEN p.tipo = 'D' AND l.id IS NOT NULL THEN p.valor_centavos ELSE 0 END), 0) AS total_debito,
                COALESCE(SUM(CASE WHEN p.tipo = 'C' AND l.id IS NOT NULL THEN p.valor_centavos ELSE 0 END), 0) AS total_credito
            FROM contas c
            LEFT JOIN partidas p ON p.conta_id = c.id
            LEFT JOIN lancamentos l ON l.id = p.lancamento_id AND {where_lanc}
            WHERE c.empresa_id = ? AND c.ativa = 1
            GROUP BY c.id
            ORDER BY c.codigo ASC
            """,
            (*params, empresa_id),
        ).fetchall()

    resultado = []
    for r in rows:
        debito = int(r["total_debito"])
        credito = int(r["total_credito"])
        saldo = (debito - credito) if r["natureza"] == "DEVEDORA" else (credito - debito)
        resultado.append(
            {
                "conta_id": int(r["id"]),
                "codigo": r["codigo"],
                "nome": r["nome"],
                "tipo": r["tipo"],
                "subgrupo": r["subgrupo"],
                "natureza": r["natureza"],
                "codigo_referencial_rfb": r["codigo_referencial_rfb"],
                "is_disponibilidade": bool(r["is_disponibilidade"]),
                "debitos_centavos": debito,
                "creditos_centavos": credito,
                "saldo_centavos": saldo,
                "saldo_reais": centavos_para_float(saldo),
                "saldo_formatado": formatar_brl(saldo),
            }
        )
    return resultado


def dre(
    conn: sqlite3.Connection,
    empresa_id: int,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict:
    """Demonstração do Resultado do Exercício (DRE) com filtro opcional de datas."""
    contas = _saldos_por_conta(conn, empresa_id, data_inicio, data_fim)

    receitas = sum(c["saldo_centavos"] for c in contas if c["tipo"] == "RECEITA")
    cmv = sum(c["saldo_centavos"] for c in contas if c["codigo"].startswith("5.1"))
    lucro_bruto = receitas - cmv
    despesas_operacionais = sum(
        c["saldo_centavos"]
        for c in contas
        if c["tipo"] == "DESPESA" and not c["codigo"].startswith("5.1")
    )
    resultado_liquido = lucro_bruto - despesas_operacionais

    if resultado_liquido > 0:
        status_resultado = "LUCRO"
    elif resultado_liquido < 0:
        status_resultado = "PREJUÍZO"
    else:
        status_resultado = "EQUILÍBRIO"

    linhas_detalhe = [
        {
            "ordem": 1,
            "descricao": "Receita Bruta de Vendas",
            "valor_centavos": receitas,
            "valor_formatado": formatar_brl(receitas),
            "tipo_linha": "RECEITA",
        },
        {
            "ordem": 2,
            "descricao": "(-) Custo das Mercadorias Vendidas (CMV)",
            "valor_centavos": -cmv,
            "valor_formatado": formatar_brl(-cmv),
            "tipo_linha": "DEDUCAO",
        },
        {
            "ordem": 3,
            "descricao": "(=) Lucro Bruto",
            "valor_centavos": lucro_bruto,
            "valor_formatado": formatar_brl(lucro_bruto),
            "tipo_linha": "SUBTOTAL",
        },
        {
            "ordem": 4,
            "descricao": "(-) Despesas Operacionais e Administrativas",
            "valor_centavos": -despesas_operacionais,
            "valor_formatado": formatar_brl(-despesas_operacionais),
            "tipo_linha": "DEDUCAO",
        },
        {
            "ordem": 5,
            "descricao": f"(=) Resultado Líquido do Período ({status_resultado})",
            "valor_centavos": resultado_liquido,
            "valor_formatado": formatar_brl(resultado_liquido),
            "tipo_linha": "TOTAL",
        },
    ]

    contas_resultado = [c for c in contas if c["tipo"] in ("RECEITA", "DESPESA") and c["saldo_centavos"] != 0]

    return {
        "empresa_id": empresa_id,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "receitas_centavos": receitas,
        "receitas_formatado": formatar_brl(receitas),
        "cmv_centavos": cmv,
        "cmv_formatado": formatar_brl(cmv),
        "lucro_bruto_centavos": lucro_bruto,
        "lucro_bruto_formatado": formatar_brl(lucro_bruto),
        "despesas_operacionais_centavos": despesas_operacionais,
        "despesas_operacionais_formatado": formatar_brl(despesas_operacionais),
        "resultado_liquido_centavos": resultado_liquido,
        "resultado_liquido_reais": centavos_para_float(resultado_liquido),
        "resultado_liquido_formatado": formatar_brl(resultado_liquido),
        "status_resultado": status_resultado,
        "linhas": linhas_detalhe,
        "contas_resultado": contas_resultado,
    }


def balanco_patrimonial(
    conn: sqlite3.Connection,
    empresa_id: int,
    data_fim: str | None = None,
) -> dict:
    """Balanço Patrimonial completo com prova real Ativo = Passivo + PL e selo de integridade."""
    contas = _saldos_por_conta(conn, empresa_id, None, data_fim)
    resultado_dre = dre(conn, empresa_id, None, data_fim)
    resultado_exercicio = resultado_dre["resultado_liquido_centavos"]

    ativos = [c for c in contas if c["tipo"] == "ATIVO"]
    passivos = [c for c in contas if c["tipo"] == "PASSIVO"]
    pl_contas = [c for c in contas if c["tipo"] == "PL"]

    total_ativo = sum(c["saldo_centavos"] for c in ativos)
    total_ativo_circulante = sum(
        c["saldo_centavos"] for c in ativos if c["subgrupo"] == "Ativo Circulante"
    )
    total_ativo_nao_circulante = total_ativo - total_ativo_circulante

    total_passivo = sum(c["saldo_centavos"] for c in passivos)
    total_pl_contas = sum(c["saldo_centavos"] for c in pl_contas)
    total_pl = total_pl_contas + resultado_exercicio
    total_passivo_pl = total_passivo + total_pl
    diferenca = total_ativo - total_passivo_pl
    equilibrado = diferenca == 0

    integridade = verificar_integridade(conn, empresa_id)

    pl_itens = [
        *[
            {
                "codigo": c["codigo"],
                "nome": c["nome"],
                "codigo_referencial_rfb": c["codigo_referencial_rfb"],
                "saldo_centavos": c["saldo_centavos"],
                "saldo_formatado": c["saldo_formatado"],
            }
            for c in pl_contas
        ],
        {
            "codigo": "3.9.99",
            "nome": f"Resultado do Exercício ({resultado_dre['status_resultado']})",
            "codigo_referencial_rfb": "2.03.04.01.99",
            "saldo_centavos": resultado_exercicio,
            "saldo_formatado": formatar_brl(resultado_exercicio),
        },
    ]

    return {
        "empresa_id": empresa_id,
        "data_fim": data_fim,
        "ativo": {
            "circulante_centavos": total_ativo_circulante,
            "circulante_formatado": formatar_brl(total_ativo_circulante),
            "nao_circulante_centavos": total_ativo_nao_circulante,
            "nao_circulante_formatado": formatar_brl(total_ativo_nao_circulante),
            "total_centavos": total_ativo,
            "total_formatado": formatar_brl(total_ativo),
            "contas": ativos,
        },
        "passivo": {
            "total_centavos": total_passivo,
            "total_formatado": formatar_brl(total_passivo),
            "contas": passivos,
        },
        "patrimonio_liquido": {
            "total_centavos": total_pl,
            "total_formatado": formatar_brl(total_pl),
            "resultado_exercicio_centavos": resultado_exercicio,
            "contas": pl_itens,
        },
        "total_passivo_pl_centavos": total_passivo_pl,
        "total_passivo_pl_formatado": formatar_brl(total_passivo_pl),
        "equilibrado": equilibrado,
        "diferenca_centavos": diferenca,
        "diferenca_formatado": formatar_brl(diferenca),
        "prova_real_texto": (
            f"Ativo ({formatar_brl(total_ativo)}) = Passivo ({formatar_brl(total_passivo)}) + "
            f"PL ({formatar_brl(total_pl)})"
        ),
        "integridade": integridade,
    }


def equacao_contabil(conn: sqlite3.Connection, empresa_id: int) -> dict:
    """Resumo rápido da equação Ativo = Passivo + PL para barra superior e cards."""
    bp = balanco_patrimonial(conn, empresa_id)
    return {
        "ativo_centavos": bp["ativo"]["total_centavos"],
        "ativo_formatado": bp["ativo"]["total_formatado"],
        "passivo_centavos": bp["passivo"]["total_centavos"],
        "passivo_formatado": bp["passivo"]["total_formatado"],
        "pl_centavos": bp["patrimonio_liquido"]["total_centavos"],
        "pl_formatado": bp["patrimonio_liquido"]["total_formatado"],
        "equilibrado": bp["equilibrado"],
        "diferenca_centavos": bp["diferenca_centavos"],
        "integro": bp["integridade"]["integro"],
        "total_lancamentos": bp["integridade"]["total_lancamentos"],
    }


def razao_conta(
    conn: sqlite3.Connection,
    empresa_id: int,
    conta_id: int,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict:
    """Livro Razão analítico por conta com saldo anterior e saldo progressivo."""
    conta = conn.execute(
        """
        SELECT id, codigo, nome, tipo, subgrupo, natureza, codigo_referencial_rfb
        FROM contas
        WHERE id = ? AND empresa_id = ?
        """,
        (conta_id, empresa_id),
    ).fetchone()
    if conta is None:
        raise NotFoundError("Conta não encontrada para esta empresa.")

    saldo_anterior = 0
    if data_inicio:
        ant_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN p.tipo = 'D' THEN p.valor_centavos ELSE 0 END), 0) AS deb,
                COALESCE(SUM(CASE WHEN p.tipo = 'C' THEN p.valor_centavos ELSE 0 END), 0) AS cred
            FROM partidas p
            JOIN lancamentos l ON l.id = p.lancamento_id
            WHERE p.conta_id = ? AND l.empresa_id = ? AND l.data < ?
            """,
            (conta_id, empresa_id, data_inicio),
        ).fetchone()
        deb_ant = int(ant_row["deb"])
        cred_ant = int(ant_row["cred"])
        saldo_anterior = (deb_ant - cred_ant) if conta["natureza"] == "DEVEDORA" else (cred_ant - deb_ant)

    filtros = ["p.conta_id = ?", "l.empresa_id = ?"]
    params: list = [conta_id, empresa_id]
    if data_inicio:
        filtros.append("l.data >= ?")
        params.append(data_inicio)
    if data_fim:
        filtros.append("l.data <= ?")
        params.append(data_fim)

    movs = conn.execute(
        f"""
        SELECT
            l.id AS lancamento_id,
            l.data,
            l.historico,
            l.fato_tipo,
            l.estorno_de_id,
            p.tipo,
            p.valor_centavos
        FROM partidas p
        JOIN lancamentos l ON l.id = p.lancamento_id
        WHERE {' AND '.join(filtros)}
        ORDER BY l.data ASC, l.id ASC, p.id ASC
        """,
        tuple(params),
    ).fetchall()

    saldo_corrente = saldo_anterior
    total_debitos = 0
    total_creditos = 0
    movimentos = []
    for m in movs:
        val = int(m["valor_centavos"])
        debito = val if m["tipo"] == "D" else 0
        credito = val if m["tipo"] == "C" else 0
        total_debitos += debito
        total_creditos += credito

        if conta["natureza"] == "DEVEDORA":
            saldo_corrente += debito - credito
        else:
            saldo_corrente += credito - debito

        movimentos.append(
            {
                "lancamento_id": int(m["lancamento_id"]),
                "data": m["data"],
                "historico": m["historico"],
                "fato_tipo": m["fato_tipo"],
                "estorno_de_id": m["estorno_de_id"],
                "debito_centavos": debito,
                "debito_formatado": formatar_brl(debito) if debito else "—",
                "credito_centavos": credito,
                "credito_formatado": formatar_brl(credito) if credito else "—",
                "saldo_centavos": saldo_corrente,
                "saldo_formatado": formatar_brl(saldo_corrente),
            }
        )

    return {
        "conta": dict(conta),
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "saldo_anterior_centavos": saldo_anterior,
        "saldo_anterior_formatado": formatar_brl(saldo_anterior),
        "total_debitos_centavos": total_debitos,
        "total_debitos_formatado": formatar_brl(total_debitos),
        "total_creditos_centavos": total_creditos,
        "total_creditos_formatado": formatar_brl(total_creditos),
        "saldo_final_centavos": saldo_corrente,
        "saldo_final_formatado": formatar_brl(saldo_corrente),
        "movimentos": movimentos,
    }


def dashboard_e_indicadores(conn: sqlite3.Connection, empresa_id: int) -> dict:
    """Consolida KPIs do Painel: Disponibilidades, Resultado, Equação, Indicadores BCB e Feriados."""
    empresa = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not empresa:
        raise NotFoundError("Empresa não encontrada.")

    bp = balanco_patrimonial(conn, empresa_id)
    dre_atual = dre(conn, empresa_id)
    bcb = obter_indicadores_bcb(conn)
    ano_ref = date.today().year
    feriados_info = listar_feriados(conn, 2027 if ano_ref >= 2027 else 2026)

    contas_ativo = bp["ativo"]["contas"]
    caixa_centavos = sum(c["saldo_centavos"] for c in contas_ativo if c["codigo"] == "1.1.01")
    bancos_centavos = sum(c["saldo_centavos"] for c in contas_ativo if c["codigo"] == "1.1.02")
    disp_total_centavos = sum(
        c["saldo_centavos"] for c in contas_ativo if c["is_disponibilidade"]
    )

    receitas = dre_atual["receitas_centavos"]
    lucro_bruto = dre_atual["lucro_bruto_centavos"]
    resultado_liq = dre_atual["resultado_liquido_centavos"]
    ativo_circ = bp["ativo"]["circulante_centavos"]
    passivo_tot = bp["passivo"]["total_centavos"]
    ativo_tot = bp["ativo"]["total_centavos"]

    margem_bruta_pct = round((lucro_bruto / receitas) * 100, 2) if receitas > 0 else 0.0
    margem_liquida_pct = round((resultado_liq / receitas) * 100, 2) if receitas > 0 else 0.0
    liquidez_corrente = round(ativo_circ / passivo_tot, 2) if passivo_tot > 0 else None
    endividamento_pct = round((passivo_tot / ativo_tot) * 100, 2) if ativo_tot > 0 else 0.0

    # Margem Real descontada a inflação (IPCA 12m via Banco Central — fórmula de Fisher)
    ipca_dec = bcb["ipca_12m_pct"] / 100.0
    margem_liq_dec = margem_liquida_pct / 100.0
    margem_real_pct = (
        round((((1.0 + margem_liq_dec) / (1.0 + ipca_dec)) - 1.0) * 100.0, 2)
        if receitas > 0
        else 0.0
    )

    # Rendimento estimado do caixa/disponibilidades parado na Selic (mensal e anual)
    selic_anual = bcb["selic_anual_pct"] / 100.0
    rendimento_anual_centavos = int(round(max(0, disp_total_centavos) * selic_anual))
    selic_mensal = (1.0 + selic_anual) ** (1.0 / 12.0) - 1.0
    rendimento_mensal_centavos = int(round(max(0, disp_total_centavos) * selic_mensal))

    return {
        "empresa": dict(empresa),
        "disponibilidades": {
            "caixa_centavos": caixa_centavos,
            "caixa_formatado": formatar_brl(caixa_centavos),
            "bancos_centavos": bancos_centavos,
            "bancos_formatado": formatar_brl(bancos_centavos),
            "total_centavos": disp_total_centavos,
            "total_formatado": formatar_brl(disp_total_centavos),
        },
        "resultado": {
            "valor_centavos": resultado_liq,
            "valor_formatado": formatar_brl(resultado_liq),
            "status_resultado": dre_atual["status_resultado"],
            "receitas_formatado": dre_atual["receitas_formatado"],
            "cmv_formatado": dre_atual["cmv_formatado"],
            "despesas_formatado": dre_atual["despesas_operacionais_formatado"],
        },
        "equacao": {
            "ativo_centavos": bp["ativo"]["total_centavos"],
            "ativo_formatado": bp["ativo"]["total_formatado"],
            "passivo_centavos": bp["passivo"]["total_centavos"],
            "passivo_formatado": bp["passivo"]["total_formatado"],
            "pl_centavos": bp["patrimonio_liquido"]["total_centavos"],
            "pl_formatado": bp["patrimonio_liquido"]["total_formatado"],
            "equilibrado": bp["equilibrado"],
        },
        "indicadores": {
            "margem_bruta_pct": margem_bruta_pct,
            "margem_liquida_pct": margem_liquida_pct,
            "margem_real_ipca_pct": margem_real_pct,
            "liquidez_corrente": liquidez_corrente,
            "endividamento_pct": endividamento_pct,
            "ipca_12m_pct": bcb["ipca_12m_pct"],
            "selic_anual_pct": bcb["selic_anual_pct"],
            "rendimento_caixa_mensal_centavos": rendimento_mensal_centavos,
            "rendimento_caixa_mensal_formatado": formatar_brl(rendimento_mensal_centavos),
            "rendimento_caixa_anual_centavos": rendimento_anual_centavos,
            "rendimento_caixa_anual_formatado": formatar_brl(rendimento_anual_centavos),
            "origem_bcb": bcb["origem"],
        },
        "integridade": bp["integridade"],
        "feriados": feriados_info["feriados"][:6],
        "ultimos_lancamentos": listar_lancamentos(conn, empresa_id, limit=6),
    }
