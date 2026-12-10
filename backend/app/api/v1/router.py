"""Roteador v1 da API REST Razão Aberta."""

from __future__ import annotations

import json
import sqlite3
from typing import Iterator

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from ...core.config import settings
from ...core.exceptions import DomainError, NotFoundError, ValidationError
from ...core.money import centavos_para_float, formatar_brl, reais_para_centavos
from ...core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from ...infrastructure.db.database import db_session, get_connection, reset_schema_clean
from ...infrastructure.db.seed import carregar_cenario_demo, seed_database
from ...infrastructure.gateways.public_apis_gateway import (
    buscar_ncm,
    consultar_cnpj,
    is_modo_banca,
    listar_feriados,
    listar_municipios_ibge,
    obter_indicadores_bcb,
    set_modo_banca,
)
from ...schemas.schemas import (
    ContaCreateRequest,
    EmpresaCreateRequest,
    EmpresaPorCnpjRequest,
    FatoRequest,
    LancamentoLivreRequest,
    LoginRequest,
    ModoBancaRequest,
    ProdutoCreateRequest,
    RadarCompararRequest,
    RegimeUpdateRequest,
    RegisterRequest,
    SimularImpostoRequest,
)
from ...services.accounting_service import (
    criar_lancamento,
    estornar_lancamento,
    listar_lancamentos,
    previsualizar_fato,
    registrar_fato,
)
from ...services.integrity_service import verificar_integridade
from ...services.reports_service import (
    balanco_patrimonial,
    dashboard_e_indicadores,
    dre,
    equacao_contabil,
    razao_conta,
)
from ...services.tax_radar_company_service import (
    ativar_empresa,
    atualizar_regime_empresa,
    comparar_radar_empresa,
    criar_empresa,
    criar_empresa_por_cnpj,
    listar_empresas,
    listar_historico_simulacoes,
    obter_empresa_ativa,
    simular_imposto,
)

router = APIRouter()


def get_db() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def _resolver_empresa_id(conn: sqlite3.Connection, empresa_id: int | None) -> int:
    if empresa_id is not None:
        row = conn.execute("SELECT id FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Empresa #{empresa_id} não encontrada.")
        return int(row["id"])
    return int(obter_empresa_ativa(conn)["id"])


# ---------------------------------------------------------------------------
# Autenticação opcional (LGPD: senha guardada apenas como hash PBKDF2)
# ---------------------------------------------------------------------------
@router.post("/auth/register")
def auth_register(payload: RegisterRequest, conn: sqlite3.Connection = Depends(get_db)):
    email = payload.email.strip().lower()
    existe = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
    if existe:
        raise ValidationError("E-mail já cadastrado.")
    cur = conn.execute(
        "INSERT INTO usuarios (nome, email, senha_hash) VALUES (?, ?, ?)",
        (payload.nome.strip(), email, hash_password(payload.senha)),
    )
    conn.commit()
    uid = int(cur.lastrowid)
    token = create_access_token({"sub": uid, "email": email, "nome": payload.nome.strip()})
    return {"token": token, "usuario": {"id": uid, "nome": payload.nome.strip(), "email": email}}


@router.post("/auth/login")
def auth_login(payload: LoginRequest, conn: sqlite3.Connection = Depends(get_db)):
    email = payload.email.strip().lower()
    user = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
    if not user or not verify_password(payload.senha, user["senha_hash"]):
        raise DomainError("Credenciais inválidas.", code="UNAUTHORIZED", status_code=401)
    token = create_access_token({"sub": user["id"], "email": user["email"], "nome": user["nome"]})
    return {
        "token": token,
        "usuario": {"id": user["id"], "nome": user["nome"], "email": user["email"]},
    }


@router.get("/auth/me")
def auth_me(request: Request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return {"autenticado": False, "usuario": None}
    decoded = decode_access_token(auth.removeprefix("Bearer ").strip())
    if not decoded:
        return {"autenticado": False, "usuario": None}
    return {
        "autenticado": True,
        "usuario": {"id": decoded["sub"], "nome": decoded["nome"], "email": decoded["email"]},
    }


# ---------------------------------------------------------------------------
# Empresas, Plano de Contas e Produtos
# ---------------------------------------------------------------------------
@router.get("/empresas")
def api_listar_empresas(conn: sqlite3.Connection = Depends(get_db)):
    return {"empresas": listar_empresas(conn), "ativa": obter_empresa_ativa(conn)}


@router.post("/empresas")
def api_criar_empresa(payload: EmpresaCreateRequest, conn: sqlite3.Connection = Depends(get_db)):
    emp = criar_empresa(
        conn,
        razao_social=payload.razao_social,
        nome_fantasia=payload.nome_fantasia,
        cnpj=payload.cnpj,
        cnae=payload.cnae,
        municipio=payload.municipio,
        municipio_ibge=payload.municipio_ibge,
        uf=payload.uf,
        regime=payload.regime,
        rbt12_reais=payload.rbt12_reais,
        folha12_reais=payload.folha12_reais,
        anexo_simples=payload.anexo_simples,
    )
    return {"empresa": emp}


@router.post("/empresas/por-cnpj")
def api_criar_empresa_por_cnpj(
    payload: EmpresaPorCnpjRequest, conn: sqlite3.Connection = Depends(get_db)
):
    return criar_empresa_por_cnpj(
        conn,
        cnpj=payload.cnpj,
        regime=payload.regime,
        rbt12_reais=payload.rbt12_reais,
        folha12_reais=payload.folha12_reais,
        anexo_simples=payload.anexo_simples,
    )


@router.post("/empresas/{empresa_id}/ativar")
def api_ativar_empresa(empresa_id: int, conn: sqlite3.Connection = Depends(get_db)):
    return {"empresa": ativar_empresa(conn, empresa_id)}


@router.patch("/empresas/{empresa_id}/regime")
def api_atualizar_regime(
    empresa_id: int, payload: RegimeUpdateRequest, conn: sqlite3.Connection = Depends(get_db)
):
    return {"empresa": atualizar_regime_empresa(conn, empresa_id, payload.regime)}


@router.get("/contas")
def api_listar_contas(
    empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    rows = conn.execute(
        """
        SELECT id, empresa_id, codigo, nome, tipo, subgrupo, natureza,
               codigo_referencial_rfb, is_disponibilidade, ativa
        FROM contas
        WHERE empresa_id = ?
        ORDER BY codigo ASC
        """,
        (emp_id,),
    ).fetchall()
    return {"empresa_id": emp_id, "contas": [dict(r) for r in rows]}


@router.post("/contas")
def api_criar_conta(
    payload: ContaCreateRequest,
    empresa_id: int | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    existe = conn.execute(
        "SELECT id FROM contas WHERE empresa_id = ? AND codigo = ?",
        (emp_id, payload.codigo.strip()),
    ).fetchone()
    if existe:
        raise ValidationError(f"Já existe uma conta com o código {payload.codigo}.")
    cur = conn.execute(
        """
        INSERT INTO contas (
            empresa_id, codigo, nome, tipo, subgrupo, natureza,
            codigo_referencial_rfb, is_disponibilidade
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            emp_id,
            payload.codigo.strip(),
            payload.nome.strip(),
            payload.tipo,
            payload.subgrupo.strip(),
            payload.natureza,
            payload.codigo_referencial_rfb.strip(),
            1 if payload.is_disponibilidade else 0,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM contas WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"conta": dict(row)}


@router.get("/produtos")
def api_listar_produtos(
    empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    rows = conn.execute(
        "SELECT * FROM produtos WHERE empresa_id = ? ORDER BY id ASC",
        (emp_id,),
    ).fetchall()
    produtos = [
        {
            **dict(r),
            "preco_sugerido_reais": centavos_para_float(r["preco_sugerido_centavos"]),
            "preco_sugerido_formatado": formatar_brl(r["preco_sugerido_centavos"]),
        }
        for r in rows
    ]
    return {"empresa_id": emp_id, "produtos": produtos}


@router.post("/produtos")
def api_criar_produto(
    payload: ProdutoCreateRequest,
    empresa_id: int | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    ncm_limpo = "".join(c for c in payload.ncm if c.isdigit()) or payload.ncm.strip()
    cur = conn.execute(
        """
        INSERT INTO produtos (
            empresa_id, descricao, ncm, cst, c_class_trib, preco_sugerido_centavos, unidade
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            emp_id,
            payload.descricao.strip(),
            ncm_limpo,
            payload.cst.strip(),
            payload.c_class_trib.strip(),
            reais_para_centavos(payload.preco_sugerido_reais),
            payload.unidade.strip().upper(),
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM produtos WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {
        "produto": {
            **dict(row),
            "preco_sugerido_reais": centavos_para_float(row["preco_sugerido_centavos"]),
            "preco_sugerido_formatado": formatar_brl(row["preco_sugerido_centavos"]),
        }
    }


# ---------------------------------------------------------------------------
# Motor Contábil, Lançamentos, Fatos e Estorno
# ---------------------------------------------------------------------------
@router.get("/lancamentos")
def api_listar_lancamentos(
    empresa_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return {"empresa_id": emp_id, "lancamentos": listar_lancamentos(conn, emp_id, limit=limit)}


@router.post("/lancamentos/livre")
def api_criar_lancamento_livre(
    payload: LancamentoLivreRequest, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, payload.empresa_id)
    lanc = criar_lancamento(
        conn,
        empresa_id=emp_id,
        data=payload.data,
        historico=payload.historico,
        partidas_raw=[p.model_dump() for p in payload.partidas],
        fato_tipo="LIVRE",
    )
    return {"lancamento": lanc, "equacao": equacao_contabil(conn, emp_id)}


@router.post("/lancamentos/fato/preview")
def api_previsualizar_fato(payload: FatoRequest, conn: sqlite3.Connection = Depends(get_db)):
    emp_id = _resolver_empresa_id(conn, payload.empresa_id)
    preview = previsualizar_fato(
        conn,
        empresa_id=emp_id,
        fato_tipo=payload.fato_tipo,
        data=payload.data,
        valor_reais=payload.valor_reais,
        forma_pagamento=payload.forma_pagamento,
        tipo_despesa=payload.tipo_despesa,
        descricao_extra=payload.descricao_extra,
        produto_id=payload.produto_id,
        incluir_impostos_por_fora=payload.incluir_impostos_por_fora,
    )
    return {"preview": preview}


@router.post("/lancamentos/fato")
def api_registrar_fato(
    payload: FatoRequest, response: Response, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, payload.empresa_id)
    res = registrar_fato(
        conn,
        empresa_id=emp_id,
        fato_tipo=payload.fato_tipo,
        data=payload.data,
        valor_reais=payload.valor_reais,
        forma_pagamento=payload.forma_pagamento,
        tipo_despesa=payload.tipo_despesa,
        descricao_extra=payload.descricao_extra,
        produto_id=payload.produto_id,
        incluir_impostos_por_fora=payload.incluir_impostos_por_fora,
    )
    if res.get("tributacao") and res["tributacao"].get("warning_dados_simulados"):
        response.headers["x-warning-dados-simulados"] = "true"
    return {**res, "equacao": equacao_contabil(conn, emp_id)}


@router.post("/lancamentos/{lancamento_id}/estorno")
def api_estornar_lancamento(
    lancamento_id: int,
    empresa_id: int | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    estorno = estornar_lancamento(conn, emp_id, lancamento_id)
    return {"estorno": estorno, "equacao": equacao_contabil(conn, emp_id)}


@router.get("/integridade/verificar")
def api_verificar_integridade(
    empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return verificar_integridade(conn, emp_id)


# ---------------------------------------------------------------------------
# Relatórios Contábeis
# ---------------------------------------------------------------------------
@router.get("/relatorios/equacao")
def api_equacao(empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return equacao_contabil(conn, emp_id)


@router.get("/relatorios/dashboard")
def api_dashboard(empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return dashboard_e_indicadores(conn, emp_id)


@router.get("/relatorios/balanco")
def api_balanco(
    empresa_id: int | None = None,
    data_fim: str | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return balanco_patrimonial(conn, emp_id, data_fim=data_fim)


@router.get("/relatorios/dre")
def api_dre(
    empresa_id: int | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return dre(conn, emp_id, data_inicio=data_inicio, data_fim=data_fim)


@router.get("/relatorios/razao/{conta_id}")
def api_razao(
    conta_id: int,
    empresa_id: int | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return razao_conta(
        conn, emp_id, conta_id, data_inicio=data_inicio, data_fim=data_fim
    )


# ---------------------------------------------------------------------------
# Imposto Explicado (RFB) e Radar do Regime
# ---------------------------------------------------------------------------
@router.post("/impostos/simular")
def api_simular_imposto(
    payload: SimularImpostoRequest,
    response: Response,
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, payload.empresa_id)
    res = simular_imposto(
        conn,
        empresa_id=emp_id,
        data_fato=payload.data_fato,
        valor_reais=payload.valor_reais,
        produto_id=payload.produto_id,
        ncm=payload.ncm,
        cst=payload.cst,
        c_class_trib=payload.c_class_trib,
        unidade=payload.unidade,
        salvar_historico=payload.salvar_historico,
    )
    if res.get("warning_dados_simulados"):
        response.headers["x-warning-dados-simulados"] = "true"
    return res


@router.get("/impostos/historico")
def api_historico_simulacoes(
    empresa_id: int | None = None, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return {"simulacoes": listar_historico_simulacoes(conn, emp_id)}


@router.get("/radar/comparar")
def api_radar_get(
    empresa_id: int | None = None,
    ano: int = 2027,
    atividade: str = "COMERCIO",
    conn: sqlite3.Connection = Depends(get_db),
):
    emp_id = _resolver_empresa_id(conn, empresa_id)
    return comparar_radar_empresa(conn, empresa_id=emp_id, ano=ano, atividade=atividade)


@router.post("/radar/comparar")
def api_radar_post(
    payload: RadarCompararRequest, conn: sqlite3.Connection = Depends(get_db)
):
    emp_id = _resolver_empresa_id(conn, payload.empresa_id)
    return comparar_radar_empresa(
        conn,
        empresa_id=emp_id,
        faturamento_mes_reais=payload.faturamento_mes_reais,
        compras_creditaveis_reais=payload.compras_creditaveis_reais,
        rbt12_reais=payload.rbt12_reais,
        folha12_reais=payload.folha12_reais,
        atividade=payload.atividade,
        ano=payload.ano,
        crt=payload.crt,
    )


# ---------------------------------------------------------------------------
# Integrações Públicas com Cache (BrasilAPI, IBGE, BCB)
# ---------------------------------------------------------------------------
@router.get("/integracoes/cnpj/{cnpj}")
def api_consultar_cnpj(cnpj: str, conn: sqlite3.Connection = Depends(get_db)):
    return consultar_cnpj(conn, cnpj)


@router.get("/integracoes/ibge/{uf}")
def api_ibge_municipios(uf: str, conn: sqlite3.Connection = Depends(get_db)):
    return listar_municipios_ibge(conn, uf)


@router.get("/integracoes/ncm")
def api_buscar_ncm(q: str = "", conn: sqlite3.Connection = Depends(get_db)):
    return buscar_ncm(conn, q)


@router.get("/integracoes/indicadores-bcb")
def api_indicadores_bcb(conn: sqlite3.Connection = Depends(get_db)):
    return obter_indicadores_bcb(conn)


@router.get("/integracoes/feriados/{ano}")
def api_feriados(ano: int, conn: sqlite3.Connection = Depends(get_db)):
    return listar_feriados(conn, ano)


# ---------------------------------------------------------------------------
# Sistema, Modo Banca, Backup e Controle de Demo
# ---------------------------------------------------------------------------
@router.get("/sistema/status")
def api_sistema_status(conn: sqlite3.Connection = Depends(get_db)):
    emp = obter_empresa_ativa(conn)
    integridade = verificar_integridade(conn, int(emp["id"]))
    cache_count = conn.execute("SELECT COUNT(*) FROM cache_api").fetchone()[0]
    return {
        "app": settings.app_name,
        "versao": settings.app_version,
        "modo_banca": is_modo_banca(conn),
        "empresa_ativa": emp,
        "integridade": integridade,
        "itens_cache_offline": cache_count,
    }


@router.post("/sistema/modo-banca")
def api_modo_banca(payload: ModoBancaRequest, conn: sqlite3.Connection = Depends(get_db)):
    ativo = set_modo_banca(conn, payload.ativo)
    return {"modo_banca": ativo}


@router.get("/sistema/backup/db")
def api_backup_db():
    if not settings.db_path.exists():
        raise NotFoundError("Arquivo de banco SQLite não encontrado.")
    return FileResponse(
        path=str(settings.db_path),
        media_type="application/octet-stream",
        filename="razao_aberta_backup.db",
    )


@router.get("/sistema/backup/json")
def api_backup_json(conn: sqlite3.Connection = Depends(get_db)):
    emp = obter_empresa_ativa(conn)
    emp_id = int(emp["id"])
    payload = {
        "empresa": emp,
        "contas": [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM contas WHERE empresa_id = ? ORDER BY codigo", (emp_id,)
            ).fetchall()
        ],
        "produtos": [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM produtos WHERE empresa_id = ? ORDER BY id", (emp_id,)
            ).fetchall()
        ],
        "lancamentos": listar_lancamentos(conn, emp_id, limit=5000),
        "simulacoes": listar_historico_simulacoes(conn, emp_id, limit=500),
        "integridade": verificar_integridade(conn, emp_id),
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="razao_aberta_backup.json"'},
    )


@router.post("/sistema/demo/carregar")
def api_demo_carregar(conn: sqlite3.Connection = Depends(get_db)):
    conn.close()
    reset_schema_clean()
    with db_session() as fresh:
        emp_id = seed_database(fresh, carregar_demo=True)
        return {
            "mensagem": "Cenário demonstração carregado (Lucro R$ 5.000,00 · Caixa R$ 5.000,00).",
            "empresa_id": emp_id,
            "equacao": equacao_contabil(fresh, emp_id),
        }


@router.post("/sistema/demo/zerar")
def api_demo_zerar(conn: sqlite3.Connection = Depends(get_db)):
    conn.close()
    reset_schema_clean()
    with db_session() as fresh:
        emp_id = seed_database(fresh, carregar_demo=False)
        return {
            "mensagem": "Diário zerado com segurança para execução da Live Demo passo a passo.",
            "empresa_id": emp_id,
            "equacao": equacao_contabil(fresh, emp_id),
        }
