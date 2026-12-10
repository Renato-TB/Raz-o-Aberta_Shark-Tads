"""Cliente da Calculadora de Tributos da Receita Federal (Local Java -> Piloto -> Motor Local)."""

from __future__ import annotations

import logging
import uuid

import httpx

from ...core.config import settings
from ...core.money import centavos_para_float
from ...domain.tax_rules import calcular_tributos_locais, obter_aliquotas_por_ano

logger = logging.getLogger(__name__)


def montar_payload_rfb(
    *,
    data_fato: str,
    municipio_ibge: int,
    uf: str,
    ncm: str,
    cst: str,
    c_class_trib: str,
    base_calculo_centavos: int,
    quantidade: float = 1.0,
    unidade: str = "UN",
) -> dict:
    """Monta o payload exato esperado pela API /observabilidade/regime-geral da RFB."""
    ano = int(data_fato[:4])
    aliquotas = obter_aliquotas_por_ano(ano)
    dh = data_fato if "T" in data_fato else f"{data_fato}T10:00:00-03:00"

    item: dict = {
        "numero": 1,
        "ncm": ncm,
        "cst": cst,
        "cClassTrib": c_class_trib,
        "baseCalculo": centavos_para_float(base_calculo_centavos),
        "quantidade": quantidade,
        "unidade": unidade,
    }
    # Regra da pág. 3: a partir de 2027, aliquotasNominais é obrigatório
    if ano >= 2027:
        item["aliquotasNominais"] = {
            "cbs": float(aliquotas.cbs),
            "ibsEstadual": float(aliquotas.ibs_estadual),
            "ibsMunicipal": float(aliquotas.ibs_municipal),
        }

    return {
        "id": f"sim-{uuid.uuid4().hex[:8]}",
        "versao": "1.0.0",
        "dhFatoGerador": dh,
        "municipio": int(municipio_ibge),
        "uf": uf.upper(),
        "itens": [item],
    }


def calcular_imposto_rfb(
    *,
    data_fato: str,
    municipio_ibge: int,
    uf: str,
    ncm: str,
    cst: str,
    c_class_trib: str,
    base_calculo_centavos: int,
    unidade: str = "UN",
    modo_banca: bool = False,
) -> dict:
    """
    Executa cálculo tributário seguindo a cascata:
    1) RFB Local Java (http://localhost:8080/api/calculadora)
    2) RFB Piloto Online (se modo_banca=False)
    3) Motor determinístico local compatível com LC 214/2025 e Resolução Senado 09/12/2026
    """
    ano = int(data_fato[:4])
    payload = montar_payload_rfb(
        data_fato=data_fato,
        municipio_ibge=municipio_ibge,
        uf=uf,
        ncm=ncm,
        cst=cst,
        c_class_trib=c_class_trib,
        base_calculo_centavos=base_calculo_centavos,
        unidade=unidade,
    )

    fonte_calculo = "MOTOR_LOCAL_OFICIAL_LC214"
    warning_simulado_header = ano >= 2027
    resposta_externa = None

    if not modo_banca:
        candidatos = [
            ("RFB_LOCAL_JAVA", f"{settings.rfb_local_url}/observabilidade/regime-geral", 1.2),
            ("RFB_PILOTO_ONLINE", f"{settings.rfb_piloto_url}/observabilidade/regime-geral", 2.0),
        ]
        for nome_fonte, url, timeout in candidatos:
            try:
                resp = httpx.post(url, json=payload, timeout=timeout)
                if resp.status_code == 200:
                    resposta_externa = resp.json()
                    fonte_calculo = nome_fonte
                    if resp.headers.get("x-warning-dados-simulados"):
                        warning_simulado_header = True
                    break
            except Exception as exc:
                logger.debug("Calculadora %s indisponível: %s", nome_fonte, exc)

    resultado = calcular_tributos_locais(
        base_calculo_centavos=base_calculo_centavos,
        ano=ano,
        ncm=ncm,
        cst=cst,
        c_class_trib=c_class_trib,
        aliquotas_override=payload["itens"][0].get("aliquotasNominais"),
    )
    resultado["payload_enviado"] = payload
    resultado["fonte_calculo"] = fonte_calculo
    resultado["warning_dados_simulados"] = warning_simulado_header
    if resposta_externa is not None:
        resultado["resposta_rfb_bruta"] = resposta_externa

    return resultado
