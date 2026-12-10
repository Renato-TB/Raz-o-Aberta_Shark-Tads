"""Ponto de entrada para executar o servidor Razão Aberta localmente."""

from __future__ import annotations

import uvicorn


def main() -> None:
    print("=" * 64)
    print("  Razão Aberta — Copiloto Contábil da Reforma Tributária")
    print("  Acesse no navegador: http://127.0.0.1:8000")
    print("  Documentação OpenAPI: http://127.0.0.1:8000/docs")
    print("=" * 64)
    uvicorn.run(
        "backend.app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
