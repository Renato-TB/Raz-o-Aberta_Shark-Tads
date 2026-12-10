"""DTOs de entrada e saída da API REST Razão Aberta."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    senha: str


class RegisterRequest(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=120)
    senha: str = Field(min_length=4, max_length=100)


class EmpresaCreateRequest(BaseModel):
    razao_social: str = Field(min_length=2, max_length=200)
    nome_fantasia: str = ""
    cnpj: str = Field(min_length=11, max_length=18)
    cnae: str = ""
    municipio: str = "Teófilo Otoni"
    municipio_ibge: int = 3168606
    uf: str = Field(default="MG", min_length=2, max_length=2)
    regime: Literal["REGULAR", "SIMPLES_PURO", "SIMPLES_HIBRIDO"] = "SIMPLES_PURO"
    rbt12_reais: float = Field(default=360000.0, gt=0)
    folha12_reais: float = Field(default=72000.0, ge=0)
    anexo_simples: Literal["ANEXO_I", "ANEXO_III", "ANEXO_V"] = "ANEXO_I"


class EmpresaPorCnpjRequest(BaseModel):
    cnpj: str = Field(min_length=11, max_length=18)
    regime: Literal["REGULAR", "SIMPLES_PURO", "SIMPLES_HIBRIDO"] = "SIMPLES_PURO"
    rbt12_reais: float = Field(default=360000.0, gt=0)
    folha12_reais: float = Field(default=72000.0, ge=0)
    anexo_simples: Literal["ANEXO_I", "ANEXO_III", "ANEXO_V"] = "ANEXO_I"


class RegimeUpdateRequest(BaseModel):
    regime: Literal["REGULAR", "SIMPLES_PURO", "SIMPLES_HIBRIDO"]


class ContaCreateRequest(BaseModel):
    codigo: str = Field(min_length=2, max_length=30)
    nome: str = Field(min_length=2, max_length=120)
    tipo: Literal["ATIVO", "PASSIVO", "PL", "RECEITA", "DESPESA"]
    subgrupo: str = ""
    natureza: Literal["DEVEDORA", "CREDORA"]
    codigo_referencial_rfb: str = ""
    is_disponibilidade: bool = False


class ProdutoCreateRequest(BaseModel):
    descricao: str = Field(min_length=2, max_length=200)
    ncm: str = Field(min_length=4, max_length=12)
    cst: str = Field(default="000", min_length=3, max_length=3)
    c_class_trib: str = Field(default="000001", min_length=6, max_length=10)
    preco_sugerido_reais: float = Field(default=0.0, ge=0)
    unidade: str = Field(default="UN", min_length=1, max_length=10)


class PartidaInput(BaseModel):
    conta_id: int
    tipo: Literal["D", "C"]
    valor_reais: float | None = Field(default=None, gt=0)
    valor_centavos: int | None = Field(default=None, gt=0)


class LancamentoLivreRequest(BaseModel):
    empresa_id: int | None = None
    data: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    historico: str = Field(min_length=3, max_length=300)
    partidas: list[PartidaInput] = Field(min_length=2)


class FatoRequest(BaseModel):
    empresa_id: int | None = None
    fato_tipo: Literal[
        "VENDA_VISTA",
        "VENDA_PRAZO",
        "COMPRA_MERCADORIA",
        "BAIXA_CUSTO",
        "PAGAMENTO_DESPESA",
        "RECEBIMENTO_CLIENTE",
        "APORTE_CAPITAL",
        "PAGAMENTO_FORNECEDOR",
    ]
    data: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    valor_reais: float = Field(gt=0)
    forma_pagamento: Literal["CAIXA", "BANCOS", "PRAZO"] = "CAIXA"
    tipo_despesa: Literal["OPERACIONAL", "ADMINISTRATIVA"] = "OPERACIONAL"
    descricao_extra: str = ""
    produto_id: int | None = None
    incluir_impostos_por_fora: bool = False


class SimularImpostoRequest(BaseModel):
    empresa_id: int | None = None
    data_fato: str = Field(default="2027-01-15", pattern=r"^\d{4}-\d{2}-\d{2}$")
    valor_reais: float = Field(gt=0)
    produto_id: int | None = None
    ncm: str = "25232910"
    cst: str = "000"
    c_class_trib: str = "000001"
    unidade: str = "UN"
    salvar_historico: bool = True


class RadarCompararRequest(BaseModel):
    empresa_id: int | None = None
    faturamento_mes_reais: float | None = Field(default=None, ge=0)
    compras_creditaveis_reais: float | None = Field(default=None, ge=0)
    rbt12_reais: float | None = Field(default=None, gt=0)
    folha12_reais: float | None = Field(default=None, ge=0)
    atividade: Literal["COMERCIO", "SERVICOS"] = "COMERCIO"
    ano: int = Field(default=2027, ge=2026, le=2033)
    crt: int = Field(default=1, ge=1, le=4)


class ModoBancaRequest(BaseModel):
    ativo: bool
