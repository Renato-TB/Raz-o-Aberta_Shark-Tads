"""Regras tributárias oficiais da Reforma (LC 214/2025, Senado 09/12/2026 e Simples Nacional)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape

from ..core.exceptions import ValidationError
from ..core.money import aplicar_percentual_centavos, centavos_para_reais, formatar_brl


@dataclass(frozen=True)
class AliquotasRTC:
    ano: int
    cbs: Decimal
    ibs_estadual: Decimal
    ibs_municipal: Decimal
    status_calculo: str
    observacao: str


# Tabelas do Simples Nacional (LC 123/2006) em (limite_superior_centavos, aliquota_%, deducao_centavos)
TABELA_ANEXO_I_COMERCIO: list[tuple[int, Decimal, int]] = [
    (18_000_000, Decimal("4.00"), 0),
    (36_000_000, Decimal("7.30"), 594_000),
    (72_000_000, Decimal("9.50"), 1_386_000),
    (180_000_000, Decimal("10.70"), 2_250_000),
    (360_000_000, Decimal("14.30"), 8_730_000),
    (480_000_000, Decimal("19.00"), 37_800_000),
]

TABELA_ANEXO_III_SERVICOS: list[tuple[int, Decimal, int]] = [
    (18_000_000, Decimal("6.00"), 0),
    (36_000_000, Decimal("11.20"), 936_000),
    (72_000_000, Decimal("13.50"), 1_764_000),
    (180_000_000, Decimal("16.00"), 3_564_000),
    (360_000_000, Decimal("21.00"), 12_564_000),
    (480_000_000, Decimal("33.00"), 64_800_000),
]

TABELA_ANEXO_V_SERVICOS: list[tuple[int, Decimal, int]] = [
    (18_000_000, Decimal("15.50"), 0),
    (36_000_000, Decimal("18.00"), 450_000),
    (72_000_000, Decimal("19.50"), 990_000),
    (180_000_000, Decimal("20.50"), 1_710_000),
    (360_000_000, Decimal("23.00"), 6_210_000),
    (480_000_000, Decimal("30.50"), 54_000_000),
]

# Parcela aproximada dentro do DAS correspondente aos tributos substituídos por CBS+IBS
# (PIS + Cofins + ICMS/ISS na partilha padrão do Simples Nacional)
PARCELA_SUBSTITUIDA_DAS = {
    "ANEXO_I": Decimal("0.395"),   # ~39,5% do DAS (ICMS ~34% + Cofins/PIS ~5,5%)
    "ANEXO_III": Decimal("0.365"), # ~36,5% do DAS (ISS + Cofins/PIS)
    "ANEXO_V": Decimal("0.335"),   # ~33,5% do DAS
}


def obter_aliquotas_por_ano(ano: int) -> AliquotasRTC:
    """Retorna as alíquotas oficiais de transição para 2026 ou 2027+."""
    if ano <= 2026:
        return AliquotasRTC(
            ano=ano,
            cbs=Decimal("0.90"),
            ibs_estadual=Decimal("0.05"),
            ibs_municipal=Decimal("0.05"),
            status_calculo="CALCULO_OFICIAL",
            observacao="Ano de teste da Reforma Tributária (CBS 0,9% + IBS 0,1%).",
        )
    return AliquotasRTC(
        ano=ano,
        cbs=Decimal("10.40"),
        ibs_estadual=Decimal("0.05"),
        ibs_municipal=Decimal("0.05"),
        status_calculo="CALCULO_SIMULADO",
        observacao=(
            "Alíquota de referência da CBS de 2027 fixada pelo Senado em 09/12/2026 em 10,5%, "
            "com redutor legal de 0,1 p.p. (padrão 10,4%) + IBS de 0,1% (0,05% UF + 0,05% Mun)."
        ),
    )


def calcular_tributos_locais(
    *,
    base_calculo_centavos: int,
    ano: int,
    ncm: str,
    cst: str,
    c_class_trib: str,
    aliquotas_override: dict | None = None,
) -> dict:
    """Calcula CBS e IBS com precisão em centavos e gera memória e fundamentação legal."""
    if base_calculo_centavos <= 0:
        raise ValidationError("Base de cálculo deve ser maior que zero.")

    padrao = obter_aliquotas_por_ano(ano)
    if aliquotas_override:
        aliq_cbs = Decimal(str(aliquotas_override.get("cbs", padrao.cbs)))
        aliq_ibs_est = Decimal(str(aliquotas_override.get("ibsEstadual", padrao.ibs_estadual)))
        aliq_ibs_mun = Decimal(str(aliquotas_override.get("ibsMunicipal", padrao.ibs_municipal)))
    else:
        aliq_cbs = padrao.cbs
        aliq_ibs_est = padrao.ibs_estadual
        aliq_ibs_mun = padrao.ibs_municipal

    cbs_centavos = aplicar_percentual_centavos(base_calculo_centavos, aliq_cbs)
    ibs_est_centavos = aplicar_percentual_centavos(base_calculo_centavos, aliq_ibs_est)
    ibs_mun_centavos = aplicar_percentual_centavos(base_calculo_centavos, aliq_ibs_mun)
    ibs_total_centavos = ibs_est_centavos + ibs_mun_centavos
    total_tributos_centavos = cbs_centavos + ibs_total_centavos
    total_com_impostos_centavos = base_calculo_centavos + total_tributos_centavos

    memoria = [
        f"1. Base de cálculo da operação (valor líquido da receita): {formatar_brl(base_calculo_centavos)}.",
        f"2. NCM {ncm} · CST {cst} · Classificação Tributária (cClassTrib) {c_class_trib}.",
        f"3. CBS ({aliq_cbs}%): {formatar_brl(base_calculo_centavos)} × {aliq_cbs}% = {formatar_brl(cbs_centavos)}.",
        (
            f"4. IBS Estadual ({aliq_ibs_est}%) = {formatar_brl(ibs_est_centavos)} + "
            f"IBS Municipal ({aliq_ibs_mun}%) = {formatar_brl(ibs_mun_centavos)} "
            f"→ Total IBS = {formatar_brl(ibs_total_centavos)}."
        ),
        (
            f"5. Total de tributos por fora: {formatar_brl(total_tributos_centavos)}. "
            f"Valor total cobrado do cliente: {formatar_brl(total_com_impostos_centavos)}."
        ),
        (
            "6. Contabilização (OT CFC nº 1/2026): CBS e IBS não integram a Receita de Vendas; "
            "são registrados em Passivo Circulante próprio (CBS a Recolher / IBS a Recolher)."
        ),
    ]

    fundamentacao = [
        {
            "norma": "Lei Complementar nº 214/2025 (Arts. 4º, 12 e 14)",
            "descricao": "Institui a CBS e o IBS sobre operações com bens e serviços com cálculo por fora (base não inclui o próprio tributo).",
        },
        {
            "norma": "Resolução do Senado Federal de 09/12/2026",
            "descricao": "Fixa a alíquota de referência da CBS para 2027 em 10,5%, resultando em 10,4% após o redutor legal de 0,1 ponto percentual; IBS de transição em 0,1% (0,05% estadual + 0,05% municipal).",
        },
        {
            "norma": "Orientação Técnica CFC nº 1/2026",
            "descricao": "Determina que CBS e IBS destacados por fora não compõem a receita bruta na DRE e transitam como passivos a recolher.",
        },
    ]

    xml = gerar_xml_nfe_ibscbs(
        cst=cst,
        c_class_trib=c_class_trib,
        base_centavos=base_calculo_centavos,
        aliq_cbs=aliq_cbs,
        cbs_centavos=cbs_centavos,
        aliq_ibs_est=aliq_ibs_est,
        ibs_est_centavos=ibs_est_centavos,
        aliq_ibs_mun=aliq_ibs_mun,
        ibs_mun_centavos=ibs_mun_centavos,
    )

    return {
        "ano": ano,
        "status_calculo": padrao.status_calculo,
        "aliquota_cbs": float(aliq_cbs),
        "aliquota_ibs_est": float(aliq_ibs_est),
        "aliquota_ibs_mun": float(aliq_ibs_mun),
        "base_calculo_centavos": base_calculo_centavos,
        "cbs_centavos": cbs_centavos,
        "ibs_estadual_centavos": ibs_est_centavos,
        "ibs_municipal_centavos": ibs_mun_centavos,
        "ibs_total_centavos": ibs_total_centavos,
        "total_tributos_centavos": total_tributos_centavos,
        "total_com_impostos_centavos": total_com_impostos_centavos,
        "memoria_calculo": memoria,
        "fundamentacao_legal": fundamentacao,
        "observacao": padrao.observacao,
        "xml_nfe": xml,
    }


def gerar_xml_nfe_ibscbs(
    *,
    cst: str,
    c_class_trib: str,
    base_centavos: int,
    aliq_cbs: Decimal,
    cbs_centavos: int,
    aliq_ibs_est: Decimal,
    ibs_est_centavos: int,
    aliq_ibs_mun: Decimal,
    ibs_mun_centavos: int,
) -> str:
    """Gera o bloco XML <IBSCBS> padrão NF-e da Reforma Tributária."""
    vbc = f"{centavos_para_reais(base_centavos):.2f}"
    vcbs = f"{centavos_para_reais(cbs_centavos):.2f}"
    vibs_uf = f"{centavos_para_reais(ibs_est_centavos):.2f}"
    vibs_mun = f"{centavos_para_reais(ibs_mun_centavos):.2f}"
    vibs_tot = f"{centavos_para_reais(ibs_est_centavos + ibs_mun_centavos):.2f}"
    return (
        "<IBSCBS>\n"
        f"  <CST>{escape(cst)}</CST>\n"
        f"  <cClassTrib>{escape(c_class_trib)}</cClassTrib>\n"
        "  <gIBSCBS>\n"
        f"    <vBC>{vbc}</vBC>\n"
        "    <gIBSUF>\n"
        f"      <pIBSUF>{aliq_ibs_est:.2f}</pIBSUF>\n"
        f"      <vIBSUF>{vibs_uf}</vIBSUF>\n"
        "    </gIBSUF>\n"
        "    <gIBSMun>\n"
        f"      <pIBSMun>{aliq_ibs_mun:.2f}</pIBSMun>\n"
        f"      <vIBSMun>{vibs_mun}</vIBSMun>\n"
        "    </gIBSMun>\n"
        f"    <vIBS>{vibs_tot}</vIBS>\n"
        "    <gCBS>\n"
        f"      <pCBS>{aliq_cbs:.2f}</pCBS>\n"
        f"      <vCBS>{vcbs}</vCBS>\n"
        "    </gCBS>\n"
        "  </gIBSCBS>\n"
        "</IBSCBS>"
    )


def calcular_aliquota_efetiva_simples(
    *,
    rbt12_centavos: int,
    folha12_centavos: int,
    atividade: str = "COMERCIO",
    crt: int = 1,
) -> dict:
    """
    Replica a lógica da calculadora do Simples Nacional:
    - Aceita CRT 1 a 3; recusa MEI (CRT 4 / SIMEI).
    - Escolhe Anexo III vs V pelo Fator R (>= 28%) para serviços, ou Anexo I para comércio.
    """
    if crt == 4:
        raise ValidationError(
            "MEI (CRT 4) não é elegível à opção híbrida de CBS/IBS nesta simulação.",
            code="MEI_NOT_SUPPORTED",
        )
    if crt not in (1, 2, 3):
        raise ValidationError("CRT deve ser 1, 2 ou 3.")
    if rbt12_centavos <= 0:
        raise ValidationError("RBT12 deve ser maior que zero.")

    fator_r = Decimal(folha12_centavos) / Decimal(rbt12_centavos)
    atividade_norm = atividade.strip().upper()
    if atividade_norm == "SERVICOS":
        if fator_r >= Decimal("0.28"):
            anexo = "ANEXO_III"
            tabela = TABELA_ANEXO_III_SERVICOS
        else:
            anexo = "ANEXO_V"
            tabela = TABELA_ANEXO_V_SERVICOS
    else:
        anexo = "ANEXO_I"
        tabela = TABELA_ANEXO_I_COMERCIO

    faixa_idx = len(tabela)
    aliq_nominal = tabela[-1][1]
    pd_centavos = tabela[-1][2]
    for idx, (limite, aliq, pd) in enumerate(tabela, start=1):
        if rbt12_centavos <= limite:
            faixa_idx = idx
            aliq_nominal = aliq
            pd_centavos = pd
            break

    # Alíquota efetiva = ((RBT12 * AliqNominal%) - PD) / RBT12
    aliq_efetiva = (
        (Decimal(rbt12_centavos) * (aliq_nominal / Decimal(100))) - Decimal(pd_centavos)
    ) / Decimal(rbt12_centavos)
    aliq_efetiva_pct = (aliq_efetiva * Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    if aliq_efetiva_pct < Decimal("0"):
        aliq_efetiva_pct = Decimal("0.00")

    return {
        "anexo": anexo,
        "faixa": faixa_idx,
        "fator_r_pct": float((fator_r * Decimal(100)).quantize(Decimal("0.01"))),
        "aliquota_nominal_pct": float(aliq_nominal),
        "parcela_deduzir_centavos": pd_centavos,
        "aliquota_efetiva_pct": float(aliq_efetiva_pct),
    }


def comparar_simples_puro_vs_hibrido(
    *,
    faturamento_mes_centavos: int,
    compras_creditaveis_centavos: int,
    rbt12_centavos: int,
    folha12_centavos: int,
    atividade: str = "COMERCIO",
    ano: int = 2027,
    crt: int = 1,
) -> dict:
    """Compara o Simples Puro (tudo no DAS) vs Simples Híbrido (CBS/IBS por fora)."""
    if faturamento_mes_centavos < 0 or compras_creditaveis_centavos < 0:
        raise ValidationError("Valores do mês não podem ser negativos.")

    simples_info = calcular_aliquota_efetiva_simples(
        rbt12_centavos=rbt12_centavos,
        folha12_centavos=folha12_centavos,
        atividade=atividade,
        crt=crt,
    )
    aliq_efetiva = Decimal(str(simples_info["aliquota_efetiva_pct"]))
    das_puro_centavos = aplicar_percentual_centavos(faturamento_mes_centavos, aliq_efetiva)

    # No Simples Puro, parte da carga tributária (CBS/IBS reduzido dentro do DAS) é transferida como crédito limitado
    fator_subst = PARCELA_SUBSTITUIDA_DAS.get(simples_info["anexo"], Decimal("0.395"))
    credito_b2b_puro_centavos = int(
        (Decimal(das_puro_centavos) * fator_subst * Decimal("0.35")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )

    # No Simples Híbrido: DAS residual (sem a parcela substituída) + CBS/IBS por fora menos créditos de compras
    aliq_das_residual = (aliq_efetiva * (Decimal("1") - fator_subst)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    das_residual_centavos = aplicar_percentual_centavos(
        faturamento_mes_centavos, aliq_das_residual
    )

    aliquotas_ano = obter_aliquotas_por_ano(ano)
    aliq_total_rtc = aliquotas_ano.cbs + aliquotas_ano.ibs_estadual + aliquotas_ano.ibs_municipal

    debito_cbs_centavos = aplicar_percentual_centavos(faturamento_mes_centavos, aliquotas_ano.cbs)
    debito_ibs_centavos = aplicar_percentual_centavos(
        faturamento_mes_centavos, aliquotas_ano.ibs_estadual + aliquotas_ano.ibs_municipal
    )
    debito_rtc_centavos = debito_cbs_centavos + debito_ibs_centavos

    credito_compras_centavos = aplicar_percentual_centavos(
        compras_creditaveis_centavos, aliq_total_rtc
    )
    rtc_liquido_centavos = max(0, debito_rtc_centavos - credito_compras_centavos)
    total_hibrido_centavos = das_residual_centavos + rtc_liquido_centavos

    # No híbrido, o cliente empresa aproveita 100% do débito de CBS/IBS destacado
    credito_b2b_hibrido_centavos = debito_rtc_centavos
    diferenca_carga_centavos = total_hibrido_centavos - das_puro_centavos
    ganho_credito_b2b_centavos = credito_b2b_hibrido_centavos - credito_b2b_puro_centavos

    if diferenca_carga_centavos <= 0:
        leitura_resumo = (
            f"No mês analisado, o Simples Híbrido reduz o desembolso direto em "
            f"{formatar_brl(abs(diferenca_carga_centavos))} e amplia o crédito para clientes PJ em "
            f"{formatar_brl(ganho_credito_b2b_centavos)}."
        )
    else:
        leitura_resumo = (
            f"O Simples Puro mantém desembolso menor em {formatar_brl(diferenca_carga_centavos)} "
            f"para vendas ao consumidor final (B2C). Já no Híbrido, seus clientes empresas ganham "
            f"{formatar_brl(ganho_credito_b2b_centavos)} a mais de crédito tributário (B2B)."
        )

    return {
        "ano": ano,
        "simples_info": simples_info,
        "faturamento_mes_centavos": faturamento_mes_centavos,
        "compras_creditaveis_centavos": compras_creditaveis_centavos,
        "puro": {
            "nome": "Simples Puro (Guia Única / DAS)",
            "aliquota_efetiva_pct": float(aliq_efetiva),
            "das_centavos": das_puro_centavos,
            "cbs_ibs_por_fora_centavos": 0,
            "credito_compras_centavos": 0,
            "total_tributos_centavos": das_puro_centavos,
            "credito_transferido_b2b_centavos": credito_b2b_puro_centavos,
            "destaque": "Mais simples para venda direta ao consumidor final (B2C).",
        },
        "hibrido": {
            "nome": "Simples Híbrido (DAS reduzido + CBS/IBS por fora)",
            "aliquota_das_residual_pct": float(aliq_das_residual),
            "aliquota_cbs_ibs_pct": float(aliq_total_rtc),
            "das_residual_centavos": das_residual_centavos,
            "debito_cbs_ibs_centavos": debito_rtc_centavos,
            "credito_compras_centavos": credito_compras_centavos,
            "rtc_liquido_centavos": rtc_liquido_centavos,
            "total_tributos_centavos": total_hibrido_centavos,
            "credito_transferido_b2b_centavos": credito_b2b_hibrido_centavos,
            "destaque": "Entrega crédito integral de CBS/IBS para clientes empresas (B2B).",
        },
        "diferenca_carga_centavos": diferenca_carga_centavos,
        "ganho_credito_b2b_centavos": ganho_credito_b2b_centavos,
        "leitura_resumo": leitura_resumo,
        "proxima_janela_opcao": "Março de 2027 (efeito a partir do 2º semestre de 2027)",
        "aviso_legal": (
            "Simulação informativa baseada nas regras da LC 214/2025 e LC 123/2006. "
            "Não constitui orientação fiscal definitiva — leve este comparativo ao seu contador."
        ),
    }
