"""Exceções de domínio com contexto estruturado para respostas HTTP consistentes."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Exceção base para erros de negócio e domínio contábil."""

    code: str = "DOMAIN_ERROR"
    status_code: int = 400

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class UnbalancedEntryError(DomainError):
    """Lançamento viola a trava fundamental Débito = Crédito."""

    code = "UNBALANCED_ENTRY"
    status_code = 422

    def __init__(
        self,
        debitos_centavos: int,
        creditos_centavos: int,
        mensagem_diferenca: str,
    ) -> None:
        diferenca = debitos_centavos - creditos_centavos
        super().__init__(
            f"Partidas não fecham (Débito ≠ Crédito). Diferença de {mensagem_diferenca}.",
            details={
                "debitos_centavos": debitos_centavos,
                "creditos_centavos": creditos_centavos,
                "diferenca_centavos": diferenca,
                "diferenca_abs_centavos": abs(diferenca),
                "diferenca_formatada": mensagem_diferenca,
            },
        )


class ImmutableLedgerError(DomainError):
    """Tentativa de alterar ou apagar um registro imutável do Livro Diário."""

    code = "IMMUTABLE_LEDGER"
    status_code = 409


class NotFoundError(DomainError):
    """Entidade não encontrada."""

    code = "NOT_FOUND"
    status_code = 404


class ValidationError(DomainError):
    """Erro de validação de parâmetros de entrada."""

    code = "VALIDATION_ERROR"
    status_code = 422
