"""Operações monetárias exatas em centavos inteiros (zero float no motor contábil)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def reais_para_centavos(valor: int | float | str | Decimal) -> int:
    """Converte um valor em reais para centavos inteiros usando Decimal."""
    dec = Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(dec * 100)


def centavos_para_reais(centavos: int) -> Decimal:
    """Converte centavos inteiros para Decimal com duas casas decimais."""
    return (Decimal(centavos) / Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def centavos_para_float(centavos: int) -> float:
    """Converte centavos apenas para serialização numérica de exibição em gráficos/APIs."""
    return float(centavos_para_reais(centavos))


def formatar_brl(centavos: int) -> str:
    """Formata centavos inteiros no padrão monetário brasileiro (ex.: R$ 10.000,00)."""
    sinal = "-" if centavos < 0 else ""
    absoluto = abs(centavos)
    reais = absoluto // 100
    frac = absoluto % 100
    inteiro_fmt = f"{reais:,}".replace(",", ".")
    return f"{sinal}R$ {inteiro_fmt},{frac:02d}"


def aplicar_percentual_centavos(base_centavos: int, percentual: Decimal | str | float) -> int:
    """Calcula percentual sobre uma base em centavos com arredondamento comercial."""
    if base_centavos == 0:
        return 0
    taxa = Decimal(str(percentual)) / Decimal(100)
    resultado = (Decimal(base_centavos) * taxa).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(resultado)
