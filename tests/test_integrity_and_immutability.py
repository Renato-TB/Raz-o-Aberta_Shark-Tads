"""Testes de imutabilidade (triggers SQLite), estorno e cadeia SHA-256."""

from __future__ import annotations

import sqlite3

import pytest

from backend.app.core.exceptions import ImmutableLedgerError
from backend.app.domain.hash_chain import HASH_GENESIS, hash_lancamento
from backend.app.infrastructure.db.database import db_session
from backend.app.services.accounting_service import estornar_lancamento
from backend.app.services.integrity_service import verificar_integridade


def test_triggers_bloqueiam_update_e_delete_no_diario(isolated_db):
    with db_session(isolated_db) as conn:
        with pytest.raises(sqlite3.DatabaseError, match="Diário imutável"):
            conn.execute("UPDATE lancamentos SET historico = 'adulterado' WHERE id = 1")

        with pytest.raises(sqlite3.DatabaseError, match="Diário imutável"):
            conn.execute("DELETE FROM lancamentos WHERE id = 1")

        with pytest.raises(sqlite3.DatabaseError, match="Diário imutável"):
            conn.execute("UPDATE partidas SET valor_centavos = 999 WHERE id = 1")

        with pytest.raises(sqlite3.DatabaseError, match="Diário imutável"):
            conn.execute("DELETE FROM partidas WHERE id = 1")


def test_estorno_preserva_original_e_mantem_cadeia_integra(isolated_db):
    with db_session(isolated_db) as conn:
        estorno = estornar_lancamento(conn, 1, 3)
        assert estorno["estorno_de_id"] == 3
        assert estorno["historico"].startswith("ESTORNO #3:")

        # Não permite estornar duas vezes o mesmo lançamento
        with pytest.raises(ImmutableLedgerError):
            estornar_lancamento(conn, 1, 3)

        check = verificar_integridade(conn, 1)
        assert check["integro"] is True
        assert check["falhas"] == []


def test_formula_exata_hash_lancamento():
    partidas = [
        {"conta_id": 14, "tipo": "C", "valor_centavos": 100000},
        {"conta_id": 1, "tipo": "D", "valor_centavos": 100000},
    ]
    h1 = hash_lancamento(HASH_GENESIS, "2026-12-09", "Venda teste", partidas)
    # Ordem das partidas na lista de entrada não altera o hash determinístico
    h2 = hash_lancamento(HASH_GENESIS, "2026-12-09", "Venda teste", list(reversed(partidas)))
    assert h1 == h2
    assert len(h1) == 64


def test_detecta_adulteracao_externa_na_cadeia_de_hashes(isolated_db):
    with db_session(isolated_db) as conn:
        assert verificar_integridade(conn, 1)["integro"] is True

        # Simula um invasor removendo temporariamente o trigger e alterando o valor no arquivo .db
        conn.execute("DROP TRIGGER trg_partidas_no_update;")
        conn.execute("UPDATE partidas SET valor_centavos = valor_centavos + 500 WHERE id = 1;")
        conn.commit()

        check = verificar_integridade(conn, 1)
        assert check["integro"] is False
        assert len(check["falhas"]) >= 1
