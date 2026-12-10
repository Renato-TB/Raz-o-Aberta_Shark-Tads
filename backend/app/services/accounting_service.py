"""Serviço do Motor Contábil: partidas dobradas, trava D=C, fatos e estorno imutável."""

from __future__ import annotations

import sqlite3

from ..core.exceptions import ImmutableLedgerError, NotFoundError, UnbalancedEntryError, ValidationError
from ..core.money import centavos_para_float, formatar_brl, reais_para_centavos
from ..domain.fact_translator import traduzir_fato
from ..domain.hash_chain import HASH_GENESIS, hash_lancamento
from ..domain.tax_rules import calcular_tributos_locais
from ..infrastructure.gateways.public_apis_gateway import is_modo_banca
from ..infrastructure.gateways.rfb_calculator_gateway import calcular_imposto_rfb


def _buscar_contas_por_codigo(conn: sqlite3.Connection, empresa_id: int) -> dict[str, dict]:
    rows = conn.execute(
        "SELECT id, codigo, nome, tipo, natureza FROM contas WHERE empresa_id = ? AND ativa = 1",
        (empresa_id,),
    ).fetchall()
    return {r["codigo"]: dict(r) for r in rows}


def _normalizar_partidas_input(
    conn: sqlite3.Connection,
    empresa_id: int,
    partidas_raw: list[dict],
) -> list[dict]:
    if len(partidas_raw) < 2:
        raise ValidationError("Um lançamento contábil exige ao menos duas partidas (débito e crédito).")

    contas_validas = {
        int(r["id"]): dict(r)
        for r in conn.execute(
            "SELECT id, codigo, nome FROM contas WHERE empresa_id = ? AND ativa = 1",
            (empresa_id,),
        ).fetchall()
    }

    normalizadas: list[dict] = []
    for item in partidas_raw:
        conta_id = int(item["conta_id"])
        if conta_id not in contas_validas:
            raise ValidationError(f"Conta ID {conta_id} não pertence à empresa ativa ou está inativa.")
        tipo = str(item["tipo"]).upper()
        if tipo not in ("D", "C"):
            raise ValidationError("Tipo da partida deve ser 'D' ou 'C'.")
        if item.get("valor_centavos") is not None:
            valor_centavos = int(item["valor_centavos"])
        elif item.get("valor_reais") is not None:
            valor_centavos = reais_para_centavos(item["valor_reais"])
        else:
            raise ValidationError("Informe valor_centavos ou valor_reais para cada partida.")
        if valor_centavos <= 0:
            raise ValidationError("O valor de cada partida deve ser estritamente maior que zero.")
        normalizadas.append(
            {
                "conta_id": conta_id,
                "codigo": contas_validas[conta_id]["codigo"],
                "conta_nome": contas_validas[conta_id]["nome"],
                "tipo": tipo,
                "valor_centavos": valor_centavos,
            }
        )
    return normalizadas


def criar_lancamento(
    conn: sqlite3.Connection,
    *,
    empresa_id: int,
    data: str,
    historico: str,
    partidas_raw: list[dict],
    fato_tipo: str = "LIVRE",
    estorno_de_id: int | None = None,
) -> dict:
    """Grava lançamento + partidas em transação atômica única com trava D=C e hash encadeado."""
    historico_limpo = historico.strip()
    if len(historico_limpo) < 3:
        raise ValidationError("O histórico do lançamento deve ter ao menos 3 caracteres.")

    partidas = _normalizar_partidas_input(conn, empresa_id, partidas_raw)

    total_d = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "D")
    total_c = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "C")
    if total_d == 0 or total_c == 0:
        raise ValidationError("O lançamento precisa conter ao menos um débito e um crédito.")
    if total_d != total_c:
        dif_abs = abs(total_d - total_c)
        raise UnbalancedEntryError(total_d, total_c, formatar_brl(dif_abs))

    partidas_hash = [
        {
            "conta_id": p["conta_id"],
            "tipo": p["tipo"],
            "valor_centavos": p["valor_centavos"],
        }
        for p in partidas
    ]

    try:
        conn.execute("BEGIN IMMEDIATE;")
        ultimo = conn.execute(
            "SELECT hash FROM lancamentos WHERE empresa_id = ? ORDER BY id DESC LIMIT 1",
            (empresa_id,),
        ).fetchone()
        hash_anterior = ultimo["hash"] if ultimo else HASH_GENESIS
        hash_atual = hash_lancamento(hash_anterior, data, historico_limpo, partidas_hash)

        cur = conn.execute(
            """
            INSERT INTO lancamentos
            (empresa_id, data, historico, fato_tipo, hash, hash_anterior, estorno_de_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (empresa_id, data, historico_limpo, fato_tipo, hash_atual, hash_anterior, estorno_de_id),
        )
        lancamento_id = int(cur.lastrowid)

        for p in partidas:
            conn.execute(
                """
                INSERT INTO partidas (lancamento_id, conta_id, tipo, valor_centavos)
                VALUES (?, ?, ?, ?)
                """,
                (lancamento_id, p["conta_id"], p["tipo"], p["valor_centavos"]),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return obter_lancamento(conn, empresa_id, lancamento_id)


def obter_lancamento(conn: sqlite3.Connection, empresa_id: int, lancamento_id: int) -> dict:
    row = conn.execute(
        """
        SELECT id, empresa_id, data, historico, fato_tipo, hash, hash_anterior, estorno_de_id, criado_em
        FROM lancamentos
        WHERE id = ? AND empresa_id = ?
        """,
        (lancamento_id, empresa_id),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Lançamento #{lancamento_id} não encontrado.")

    partidas_rows = conn.execute(
        """
        SELECT p.id, p.conta_id, c.codigo, c.nome AS conta_nome, c.codigo_referencial_rfb, p.tipo, p.valor_centavos
        FROM partidas p
        JOIN contas c ON c.id = p.conta_id
        WHERE p.lancamento_id = ?
        ORDER BY p.tipo DESC, c.codigo ASC, p.id ASC
        """,
        (lancamento_id,),
    ).fetchall()

    estornado_por = conn.execute(
        "SELECT id FROM lancamentos WHERE estorno_de_id = ?",
        (lancamento_id,),
    ).fetchone()

    partidas = [
        {
            "id": p["id"],
            "conta_id": p["conta_id"],
            "codigo": p["codigo"],
            "conta_nome": p["conta_nome"],
            "codigo_referencial_rfb": p["codigo_referencial_rfb"],
            "tipo": p["tipo"],
            "valor_centavos": p["valor_centavos"],
            "valor_reais": centavos_para_float(p["valor_centavos"]),
            "valor_formatado": formatar_brl(p["valor_centavos"]),
        }
        for p in partidas_rows
    ]
    total_d = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "D")

    return {
        "id": row["id"],
        "empresa_id": row["empresa_id"],
        "data": row["data"],
        "historico": row["historico"],
        "fato_tipo": row["fato_tipo"],
        "hash": row["hash"],
        "hash_anterior": row["hash_anterior"],
        "estorno_de_id": row["estorno_de_id"],
        "estornado_por_id": estornado_por["id"] if estornado_por else None,
        "criado_em": row["criado_em"],
        "total_centavos": total_d,
        "total_formatado": formatar_brl(total_d),
        "partidas": partidas,
    }


def listar_lancamentos(conn: sqlite3.Connection, empresa_id: int, limit: int = 200) -> list[dict]:
    rows = conn.execute(
        "SELECT id FROM lancamentos WHERE empresa_id = ? ORDER BY data DESC, id DESC LIMIT ?",
        (empresa_id, limit),
    ).fetchall()
    return [obter_lancamento(conn, empresa_id, int(r["id"])) for r in rows]


def _preparar_fato(
    conn: sqlite3.Connection,
    *,
    empresa_id: int,
    fato_tipo: str,
    data: str,
    valor_reais: float,
    forma_pagamento: str = "CAIXA",
    tipo_despesa: str = "OPERACIONAL",
    descricao_extra: str = "",
    produto_id: int | None = None,
    incluir_impostos_por_fora: bool = False,
) -> tuple[dict, list[dict], dict | None]:
    valor_centavos = reais_para_centavos(valor_reais)
    empresa = conn.execute("SELECT * FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if not empresa:
        raise NotFoundError("Empresa não encontrada.")

    produto = None
    if produto_id is not None:
        produto = conn.execute(
            "SELECT * FROM produtos WHERE id = ? AND empresa_id = ?",
            (produto_id, empresa_id),
        ).fetchone()
        if not produto:
            raise NotFoundError("Produto não encontrado.")

    cbs_centavos = 0
    ibs_centavos = 0
    tributacao_info = None
    pode_por_fora = empresa["regime"] in ("REGULAR", "SIMPLES_HIBRIDO")
    if incluir_impostos_por_fora and fato_tipo in ("VENDA_VISTA", "VENDA_PRAZO"):
        # Se a empresa estiver no Simples Puro e o usuário marcou explicitamente, aplicamos o cálculo
        # tributário explicando a alíquota para demonstração, mantendo a regra contábil OT CFC 1/2026.
        ncm = produto["ncm"] if produto else "25232910"
        cst = produto["cst"] if produto else "000"
        c_class = produto["c_class_trib"] if produto else "000001"
        tributacao_info = calcular_imposto_rfb(
            data_fato=data,
            municipio_ibge=int(empresa["municipio_ibge"]),
            uf=empresa["uf"],
            ncm=ncm,
            cst=cst,
            c_class_trib=c_class,
            base_calculo_centavos=valor_centavos,
            unidade=produto["unidade"] if produto else "UN",
            modo_banca=is_modo_banca(conn),
        )
        cbs_centavos = tributacao_info["cbs_centavos"]
        ibs_centavos = tributacao_info["ibs_total_centavos"]
        if not pode_por_fora:
            tributacao_info["observacao_regime"] = (
                "Nota: Empresa marcada como Simples Puro; impostos por fora demonstrados segundo "
                "OT CFC nº 1/2026 (equivalente ao Simples Híbrido / Regime Regular)."
            )

    desc_final = descricao_extra.strip()
    if produto and not desc_final:
        desc_final = produto["descricao"]
    elif produto and desc_final:
        desc_final = f"{produto['descricao']} ({desc_final})"

    traduzido = traduzir_fato(
        fato_tipo=fato_tipo,
        valor_centavos=valor_centavos,
        forma_pagamento=forma_pagamento,
        tipo_despesa=tipo_despesa,
        descricao_extra=desc_final,
        incluir_impostos_por_fora=incluir_impostos_por_fora,
        cbs_centavos=cbs_centavos,
        ibs_centavos=ibs_centavos,
    )

    mapa_contas = _buscar_contas_por_codigo(conn, empresa_id)
    partidas_resolvidas = []
    for p in traduzido.partidas:
        conta = mapa_contas.get(p.codigo_conta)
        if not conta:
            raise ValidationError(f"Conta contábil {p.codigo_conta} não encontrada no plano de contas.")
        partidas_resolvidas.append(
            {
                "conta_id": conta["id"],
                "codigo": conta["codigo"],
                "conta_nome": conta["nome"],
                "tipo": p.tipo,
                "valor_centavos": p.valor_centavos,
                "valor_reais": centavos_para_float(p.valor_centavos),
                "valor_formatado": formatar_brl(p.valor_centavos),
            }
        )

    preview = {
        "fato_tipo": traduzido.fato_tipo,
        "data": data,
        "historico": traduzido.historico,
        "total_centavos": sum(p["valor_centavos"] for p in partidas_resolvidas if p["tipo"] == "D"),
        "total_formatado": formatar_brl(
            sum(p["valor_centavos"] for p in partidas_resolvidas if p["tipo"] == "D")
        ),
        "partidas": partidas_resolvidas,
        "tributacao": tributacao_info,
    }
    return preview, partidas_resolvidas, tributacao_info


def previsualizar_fato(conn: sqlite3.Connection, *, empresa_id: int, **kwargs) -> dict:
    """Retorna as partidas dobradas geradas pelo fato antes de gravar no diário."""
    preview, _, _ = _preparar_fato(conn, empresa_id=empresa_id, **kwargs)
    return preview


def registrar_fato(conn: sqlite3.Connection, *, empresa_id: int, **kwargs) -> dict:
    """Traduz o fato comercial e grava o lançamento imutável no Diário."""
    preview, partidas, tributacao = _preparar_fato(conn, empresa_id=empresa_id, **kwargs)
    lancamento = criar_lancamento(
        conn,
        empresa_id=empresa_id,
        data=preview["data"],
        historico=preview["historico"],
        partidas_raw=partidas,
        fato_tipo=preview["fato_tipo"],
    )
    return {
        "lancamento": lancamento,
        "tributacao": tributacao,
    }


def estornar_lancamento(conn: sqlite3.Connection, empresa_id: int, lancamento_id: int) -> dict:
    """Cria um lançamento de estorno invertendo D/C sem alterar ou apagar o registro original."""
    original = obter_lancamento(conn, empresa_id, lancamento_id)
    if original["estorno_de_id"] is not None:
        raise ImmutableLedgerError(
            f"O lançamento #{lancamento_id} já é um estorno do lançamento #{original['estorno_de_id']}."
        )
    if original["estornado_por_id"] is not None:
        raise ImmutableLedgerError(
            f"O lançamento #{lancamento_id} já foi estornado pelo lançamento #{original['estornado_por_id']}."
        )

    partidas_invertidas = [
        {
            "conta_id": p["conta_id"],
            "tipo": "C" if p["tipo"] == "D" else "D",
            "valor_centavos": p["valor_centavos"],
        }
        for p in original["partidas"]
    ]
    return criar_lancamento(
        conn,
        empresa_id=empresa_id,
        data=original["data"],
        historico=f"ESTORNO #{lancamento_id}: {original['historico']}",
        partidas_raw=partidas_invertidas,
        fato_tipo="ESTORNO",
        estorno_de_id=lancamento_id,
    )
