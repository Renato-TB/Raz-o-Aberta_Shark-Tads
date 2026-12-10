"""Cadeia de hashes SHA-256 para o Diário à prova de rasura."""

from __future__ import annotations

import hashlib
import json

HASH_GENESIS = "0" * 64


def hash_lancamento(
    anterior: str,
    data: str,
    historico: str,
    partidas: list[dict],
) -> str:
    """Calcula SHA-256 determinístico do lançamento encadeado ao hash anterior."""
    ordenadas = sorted(
        [
            {
                "conta_id": int(p["conta_id"]),
                "tipo": str(p["tipo"]),
                "valor_centavos": int(p["valor_centavos"]),
            }
            for p in partidas
        ],
        key=lambda p: (p["conta_id"], p["tipo"], p["valor_centavos"]),
    )
    corpo = json.dumps(
        {
            "anterior": anterior,
            "data": data,
            "historico": historico,
            "partidas": ordenadas,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()
