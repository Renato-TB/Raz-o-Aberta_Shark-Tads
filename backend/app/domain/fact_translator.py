"""Tradutor de fatos comerciais (linguagem da Marina) para partidas dobradas."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.exceptions import ValidationError


@dataclass(frozen=True)
class PartidaProposta:
    codigo_conta: str
    tipo: str  # 'D' ou 'C'
    valor_centavos: int


@dataclass(frozen=True)
class FatoTraduzido:
    fato_tipo: str
    historico: str
    partidas: list[PartidaProposta]


def traduzir_fato(
    *,
    fato_tipo: str,
    valor_centavos: int,
    forma_pagamento: str = "CAIXA",
    tipo_despesa: str = "OPERACIONAL",
    descricao_extra: str = "",
    incluir_impostos_por_fora: bool = False,
    cbs_centavos: int = 0,
    ibs_centavos: int = 0,
) -> FatoTraduzido:
    """Converte um fato cotidiano do comerciante em partidas dobradas equilibradas."""
    if valor_centavos <= 0:
        raise ValidationError("O valor do fato deve ser maior que zero.")

    fato = fato_tipo.strip().upper()
    conta_disp = "1.1.02" if forma_pagamento.strip().upper() == "BANCOS" else "1.1.01"
    sufixo = f" — {descricao_extra.strip()}" if descricao_extra.strip() else ""

    if fato == "VENDA_VISTA":
        if incluir_impostos_por_fora and (cbs_centavos > 0 or ibs_centavos > 0):
            total_recebido = valor_centavos + cbs_centavos + ibs_centavos
            partidas = [
                PartidaProposta(conta_disp, "D", total_recebido),
                PartidaProposta("4.1.01", "C", valor_centavos),
            ]
            if cbs_centavos > 0:
                partidas.append(PartidaProposta("2.1.03", "C", cbs_centavos))
            if ibs_centavos > 0:
                partidas.append(PartidaProposta("2.1.04", "C", ibs_centavos))
            return FatoTraduzido(
                fato_tipo=fato,
                historico=f"Venda à vista com CBS/IBS por fora (OT CFC 1/2026){sufixo}",
                partidas=partidas,
            )
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Venda à vista de mercadorias{sufixo}",
            partidas=[
                PartidaProposta(conta_disp, "D", valor_centavos),
                PartidaProposta("4.1.01", "C", valor_centavos),
            ],
        )

    if fato == "VENDA_PRAZO":
        if incluir_impostos_por_fora and (cbs_centavos > 0 or ibs_centavos > 0):
            total_receber = valor_centavos + cbs_centavos + ibs_centavos
            partidas = [
                PartidaProposta("1.1.03", "D", total_receber),
                PartidaProposta("4.1.01", "C", valor_centavos),
            ]
            if cbs_centavos > 0:
                partidas.append(PartidaProposta("2.1.03", "C", cbs_centavos))
            if ibs_centavos > 0:
                partidas.append(PartidaProposta("2.1.04", "C", ibs_centavos))
            return FatoTraduzido(
                fato_tipo=fato,
                historico=f"Venda a prazo com CBS/IBS por fora (OT CFC 1/2026){sufixo}",
                partidas=partidas,
            )
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Venda a prazo de mercadorias{sufixo}",
            partidas=[
                PartidaProposta("1.1.03", "D", valor_centavos),
                PartidaProposta("4.1.01", "C", valor_centavos),
            ],
        )

    if fato == "COMPRA_MERCADORIA":
        pg = forma_pagamento.strip().upper()
        if pg == "PRAZO":
            conta_credito = "2.1.01"
            modo_txt = "a prazo"
        elif pg == "BANCOS":
            conta_credito = "1.1.02"
            modo_txt = "via banco"
        else:
            conta_credito = "1.1.01"
            modo_txt = "à vista no caixa"
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Compra de mercadorias {modo_txt}{sufixo}",
            partidas=[
                PartidaProposta("1.1.04", "D", valor_centavos),
                PartidaProposta(conta_credito, "C", valor_centavos),
            ],
        )

    if fato == "BAIXA_CUSTO":
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Baixa de custo das mercadorias vendidas (CMV){sufixo}",
            partidas=[
                PartidaProposta("5.1.01", "D", valor_centavos),
                PartidaProposta("1.1.04", "C", valor_centavos),
            ],
        )

    if fato == "PAGAMENTO_DESPESA":
        desp_tipo = tipo_despesa.strip().upper()
        conta_despesa = "5.2.02" if desp_tipo == "ADMINISTRATIVA" else "5.2.01"
        nome_desp = "administrativa" if desp_tipo == "ADMINISTRATIVA" else "operacional"
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Pagamento de despesa {nome_desp}{sufixo}",
            partidas=[
                PartidaProposta(conta_despesa, "D", valor_centavos),
                PartidaProposta(conta_disp, "C", valor_centavos),
            ],
        )

    if fato == "RECEBIMENTO_CLIENTE":
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Recebimento de cliente em carteira{sufixo}",
            partidas=[
                PartidaProposta(conta_disp, "D", valor_centavos),
                PartidaProposta("1.1.03", "C", valor_centavos),
            ],
        )

    if fato == "APORTE_CAPITAL":
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Integralização de Capital Social{sufixo}",
            partidas=[
                PartidaProposta(conta_disp, "D", valor_centavos),
                PartidaProposta("3.1.01", "C", valor_centavos),
            ],
        )

    if fato == "PAGAMENTO_FORNECEDOR":
        return FatoTraduzido(
            fato_tipo=fato,
            historico=f"Pagamento a fornecedor{sufixo}",
            partidas=[
                PartidaProposta("2.1.01", "D", valor_centavos),
                PartidaProposta(conta_disp, "C", valor_centavos),
            ],
        )

    raise ValidationError(
        f"Tipo de fato desconhecido: {fato_tipo}.",
        details={"fato_tipo": fato_tipo},
    )
