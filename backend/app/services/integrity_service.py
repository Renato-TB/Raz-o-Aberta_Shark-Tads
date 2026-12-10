"""Serviço de auditoria e verificação da cadeia SHA-256 do Livro Diário."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from ..domain.hash_chain import HASH_GENESIS, hash_lancamento


def verificar_integridade(conn: sqlite3.Connection, empresa_id: int) -> dict:
    """
    Percorre todo o diário em ordem cronológica de criação (id ASC),
    recalculando cada hash e validando hash_anterior e equilíbrio D=C.
    """
    lancamentos = conn.execute(
        """
        SELECT id, data, historico, hash, hash_anterior
        FROM lancamentos
        WHERE empresa_id = ?
        ORDER BY id ASC
        """,
        (empresa_id,),
    ).fetchall()

    ultimo_hash_esperado = HASH_GENESIS
    falhas: list[dict] = []

    for lanc in lancamentos:
        lid = int(lanc["id"])
        partidas = [
            {
                "conta_id": int(p["conta_id"]),
                "tipo": p["tipo"],
                "valor_centavos": int(p["valor_centavos"]),
            }
            for p in conn.execute(
                "SELECT conta_id, tipo, valor_centavos FROM partidas WHERE lancamento_id = ?",
                (lid,),
            ).fetchall()
        ]

        if lanc["hash_anterior"] != ultimo_hash_esperado:
            falhas.append(
                {
                    "lancamento_id": lid,
                    "motivo": "Encadeamento quebrado (hash_anterior diverge do lançamento anterior).",
                    "esperado": ultimo_hash_esperado,
                    "encontrado": lanc["hash_anterior"],
                }
            )

        recalculado = hash_lancamento(
            lanc["hash_anterior"], lanc["data"], lanc["historico"], partidas
        )
        if lanc["hash"] != recalculado:
            falhas.append(
                {
                    "lancamento_id": lid,
                    "motivo": "Adulteração detectada: hash armazenado diverge do conteúdo recalculado.",
                    "esperado": recalculado,
                    "encontrado": lanc["hash"],
                }
            )

        total_d = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "D")
        total_c = sum(p["valor_centavos"] for p in partidas if p["tipo"] == "C")
        if total_d != total_c:
            falhas.append(
                {
                    "lancamento_id": lid,
                    "motivo": "Partida desbalanceada encontrada no banco.",
                    "debitos_centavos": total_d,
                    "creditos_centavos": total_c,
                }
            )

        ultimo_hash_esperado = lanc["hash"]

    integro = len(falhas) == 0
    return {
        "integro": integro,
        "status_label": "ÍNTEGRO — Nenhuma rasura detectada" if integro else "VIOLADO — Cadeia quebrada",
        "total_lancamentos": len(lancamentos),
        "ultimo_hash": ultimo_hash_esperado,
        "falhas": falhas,
        "verificado_em": datetime.now(timezone.utc).isoformat(),
    }
