"""Carga inicial (seed), Plano de Contas padrão e cenário de demonstração."""

from __future__ import annotations

import json
import sqlite3

from ...core.config import settings
from ...core.security import hash_password
from ...domain.hash_chain import HASH_GENESIS, hash_lancamento

PLANO_CONTAS_PADRAO: list[tuple[str, str, str, str, str, str, int]] = [
    # (codigo, nome, tipo, subgrupo, natureza, codigo_referencial_rfb, is_disponibilidade)
    ("1.1.01", "Caixa", "ATIVO", "Ativo Circulante", "DEVEDORA", "1.01.01.01.01", 1),
    ("1.1.02", "Bancos Conta Movimento", "ATIVO", "Ativo Circulante", "DEVEDORA", "1.01.01.02.01", 1),
    ("1.1.03", "Contas a Receber", "ATIVO", "Ativo Circulante", "DEVEDORA", "1.01.02.01.01", 0),
    ("1.1.04", "Estoques de Mercadorias", "ATIVO", "Ativo Circulante", "DEVEDORA", "1.01.03.01.01", 0),
    ("1.1.05", "CBS e IBS a Recuperar", "ATIVO", "Ativo Circulante", "DEVEDORA", "1.01.04.01.01", 0),
    ("1.2.01", "Imobilizado — Móveis e Equipamentos", "ATIVO", "Ativo Não Circulante", "DEVEDORA", "1.02.03.01.01", 0),
    ("2.1.01", "Fornecedores", "PASSIVO", "Passivo Circulante", "CREDORA", "2.01.01.01.01", 0),
    ("2.1.02", "Salários e Encargos a Pagar", "PASSIVO", "Passivo Circulante", "CREDORA", "2.01.01.02.01", 0),
    ("2.1.03", "CBS a Recolher", "PASSIVO", "Passivo Circulante", "CREDORA", "2.01.01.03.01", 0),
    ("2.1.04", "IBS a Recolher", "PASSIVO", "Passivo Circulante", "CREDORA", "2.01.01.03.02", 0),
    ("2.1.05", "Empréstimos e Financiamentos", "PASSIVO", "Passivo Circulante", "CREDORA", "2.01.01.04.01", 0),
    ("3.1.01", "Capital Social", "PL", "Patrimônio Líquido", "CREDORA", "2.03.01.01.01", 0),
    ("3.1.02", "Lucros ou Prejuízos Acumulados", "PL", "Patrimônio Líquido", "CREDORA", "2.03.04.01.01", 0),
    ("4.1.01", "Receita de Vendas", "RECEITA", "Receita Operacional", "CREDORA", "3.01.01.01.01", 0),
    ("5.1.01", "CMV — Custo da Mercadoria Vendida", "DESPESA", "Custos Operacionais", "DEVEDORA", "3.01.01.03.01", 0),
    ("5.2.01", "Despesas Operacionais", "DESPESA", "Despesas Operacionais", "DEVEDORA", "3.01.01.07.01", 0),
    ("5.2.02", "Despesas Administrativas", "DESPESA", "Despesas Administrativas", "DEVEDORA", "3.01.01.07.02", 0),
]

PRODUTOS_PADRAO: list[tuple[str, str, str, str, int, str]] = [
    ("Cimento Portland CP-II 50kg", "25232910", "000", "000001", 3800, "SC"),
    ("Tinta Acrílica Fosca Branca 18L", "32091020", "000", "000001", 28900, "LT"),
    ("Vergalhão Aço CA-50 10mm (12m)", "72142000", "000", "000001", 5400, "BR"),
    ("Furadeira de Impacto 650W", "84672100", "000", "000001", 34900, "UN"),
    ("Serviço de Entrega e Montagem", "00000000", "000", "000001", 15000, "SV"),
]


def criar_plano_contas_para_empresa(conn: sqlite3.Connection, empresa_id: int) -> None:
    """Insere o plano de contas referencial padrão para uma empresa."""
    for codigo, nome, tipo, subgrupo, natureza, ref_rfb, is_disp in PLANO_CONTAS_PADRAO:
        conn.execute(
            """
            INSERT OR IGNORE INTO contas
            (empresa_id, codigo, nome, tipo, subgrupo, natureza, codigo_referencial_rfb, is_disponibilidade)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (empresa_id, codigo, nome, tipo, subgrupo, natureza, ref_rfb, is_disp),
        )


def criar_produtos_padrao_para_empresa(conn: sqlite3.Connection, empresa_id: int) -> None:
    """Insere produtos de exemplo com NCM, CST e cClassTrib."""
    existente = conn.execute(
        "SELECT COUNT(*) FROM produtos WHERE empresa_id = ?", (empresa_id,)
    ).fetchone()[0]
    if existente > 0:
        return
    for desc, ncm, cst, c_class, preco, unidade in PRODUTOS_PADRAO:
        conn.execute(
            """
            INSERT INTO produtos
            (empresa_id, descricao, ncm, cst, c_class_trib, preco_sugerido_centavos, unidade)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (empresa_id, desc, ncm, cst, c_class, preco, unidade),
        )


def _gravar_lancamento_seed(
    conn: sqlite3.Connection,
    empresa_id: int,
    data: str,
    historico: str,
    fato_tipo: str,
    partidas_por_codigo: list[tuple[str, str, int]],
) -> None:
    """Grava um lançamento inicial com hash encadeado válido."""
    ultimo = conn.execute(
        "SELECT hash FROM lancamentos WHERE empresa_id = ? ORDER BY id DESC LIMIT 1",
        (empresa_id,),
    ).fetchone()
    hash_anterior = ultimo["hash"] if ultimo else HASH_GENESIS

    partidas_resolvidas: list[dict] = []
    for codigo, tipo, valor_centavos in partidas_por_codigo:
        conta = conn.execute(
            "SELECT id FROM contas WHERE empresa_id = ? AND codigo = ?",
            (empresa_id, codigo),
        ).fetchone()
        if not conta:
            raise RuntimeError(f"Conta {codigo} não encontrada no seed da empresa {empresa_id}")
        partidas_resolvidas.append(
            {
                "conta_id": int(conta["id"]),
                "tipo": tipo,
                "valor_centavos": int(valor_centavos),
            }
        )

    hash_atual = hash_lancamento(hash_anterior, data, historico, partidas_resolvidas)
    cur = conn.execute(
        """
        INSERT INTO lancamentos (empresa_id, data, historico, fato_tipo, hash, hash_anterior)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (empresa_id, data, historico, fato_tipo, hash_atual, hash_anterior),
    )
    lancamento_id = cur.lastrowid
    for p in partidas_resolvidas:
        conn.execute(
            """
            INSERT INTO partidas (lancamento_id, conta_id, tipo, valor_centavos)
            VALUES (?, ?, ?, ?)
            """,
            (lancamento_id, p["conta_id"], p["tipo"], p["valor_centavos"]),
        )


def carregar_cenario_demo(conn: sqlite3.Connection, empresa_id: int) -> int:
    """
    Carrega os lançamentos iniciais do roteiro executivo da Marina:
    - Caixa (1.1.01) = R$ 5.000,00
    - Bancos (1.1.02) = R$ 2.000,00
    - Estoques (1.1.04) = R$ 3.000,00
    - Fornecedores (2.1.01) = R$ 2.000,00
    - Capital Social (3.1.01) = R$ 3.000,00
    - Lucro Líquido = R$ 5.000,00 (Receita 9.000 - CMV 3.000 - Despesas 1.000)
    - Ativo = Passivo + PL = R$ 10.000,00
    """
    ja_tem = conn.execute(
        "SELECT COUNT(*) FROM lancamentos WHERE empresa_id = ?", (empresa_id,)
    ).fetchone()[0]
    if ja_tem > 0:
        return 0

    lancamentos_demo = [
        (
            "2026-12-01",
            "Integralização de Capital Social inicial pela sócia Marina",
            "APORTE_CAPITAL",
            [("1.1.01", "D", 300000), ("3.1.01", "C", 300000)],
        ),
        (
            "2026-12-02",
            "Compra de mercadorias (cimento e materiais) a prazo — NF 1042",
            "COMPRA_MERCADORIA",
            [("1.1.04", "D", 600000), ("2.1.01", "C", 600000)],
        ),
        (
            "2026-12-03",
            "Venda à vista de materiais de construção no balcão",
            "VENDA_VISTA",
            [("1.1.01", "D", 900000), ("4.1.01", "C", 900000)],
        ),
        (
            "2026-12-03",
            "Baixa de custo das mercadorias vendidas (CMV)",
            "BAIXA_CUSTO",
            [("5.1.01", "D", 300000), ("1.1.04", "C", 300000)],
        ),
        (
            "2026-12-05",
            "Pagamento de despesas operacionais (energia e internet da loja)",
            "PAGAMENTO_DESPESA",
            [("5.2.01", "D", 100000), ("1.1.01", "C", 100000)],
        ),
        (
            "2026-12-06",
            "Pagamento parcial de fornecedor de mercadorias",
            "PAGAMENTO_FORNECEDOR",
            [("2.1.01", "D", 400000), ("1.1.01", "C", 400000)],
        ),
        (
            "2026-12-07",
            "Depósito de reserva operacional em conta bancária",
            "LIVRE",
            [("1.1.02", "D", 200000), ("1.1.01", "C", 200000)],
        ),
    ]
    for data, hist, fato, partidas in lancamentos_demo:
        _gravar_lancamento_seed(conn, empresa_id, data, hist, fato, partidas)
    return len(lancamentos_demo)


def popular_cache_offline(conn: sqlite3.Connection) -> None:
    """Pré-carrega respostas públicas na tabela cache_api para garantir Modo Banca 100% offline."""
    itens_cache: list[tuple[str, str, object]] = [
        (
            "cnpj:11222333000181",
            "BrasilAPI_CNPJ_CACHE",
            {
                "cnpj": "11222333000181",
                "razao_social": "COMÉRCIO DA MARINA MATERIAIS LTDA",
                "nome_fantasia": "LOJA DA MARINA",
                "cnae_fiscal_descricao": "Comércio varejista de materiais de construção em geral",
                "codigo_municipio_ibge": 3168606,
                "municipio": "Teófilo Otoni",
                "uf": "MG",
                "opcao_pelo_simples": True,
                "opcao_pelo_mei": False,
            },
        ),
        (
            "cnpj:45997418000153",
            "BrasilAPI_CNPJ_CACHE",
            {
                "cnpj": "45997418000153",
                "razao_social": "MUCURI FERRAGENS E ACABAMENTOS LTDA",
                "nome_fantasia": "MUCURI FERRAGENS",
                "cnae_fiscal_descricao": "Comércio varejista de ferragens e ferramentas",
                "codigo_municipio_ibge": 3168606,
                "municipio": "Teófilo Otoni",
                "uf": "MG",
                "opcao_pelo_simples": True,
                "opcao_pelo_mei": False,
            },
        ),
        (
            "cnpj:00000000000191",
            "BrasilAPI_CNPJ_CACHE",
            {
                "cnpj": "00000000000191",
                "razao_social": "BANCO DO BRASIL SA",
                "nome_fantasia": "BANCO DO BRASIL",
                "cnae_fiscal_descricao": "Bancos múltiplos, com carteira comercial",
                "codigo_municipio_ibge": 5300108,
                "municipio": "Brasília",
                "uf": "DF",
                "opcao_pelo_simples": False,
                "opcao_pelo_mei": False,
            },
        ),
        (
            "cnpj:33000167000101",
            "BrasilAPI_CNPJ_CACHE",
            {
                "cnpj": "33000167000101",
                "razao_social": "PETRÓLEO BRASILEIRO S A PETROBRAS",
                "nome_fantasia": "PETROBRAS",
                "cnae_fiscal_descricao": "Extração de petróleo e gás natural",
                "codigo_municipio_ibge": 3304557,
                "municipio": "Rio de Janeiro",
                "uf": "RJ",
                "opcao_pelo_simples": False,
                "opcao_pelo_mei": False,
            },
        ),
        (
            "ibge:municipios:MG",
            "IBGE_LOCALIDADES_CACHE",
            [
                {"id": 3101706, "nome": "Almenara"},
                {"id": 3106200, "nome": "Belo Horizonte"},
                {"id": 3113404, "nome": "Caratinga"},
                {"id": 3127701, "nome": "Governador Valadares"},
                {"id": 3131307, "nome": "Ipatinga"},
                {"id": 3136702, "nome": "Juiz de Fora"},
                {"id": 3143302, "nome": "Montes Claros"},
                {"id": 3144300, "nome": "Nanuque"},
                {"id": 3168606, "nome": "Teófilo Otoni"},
                {"id": 3170206, "nome": "Uberlândia"},
            ],
        ),
        (
            "ibge:municipios:SP",
            "IBGE_LOCALIDADES_CACHE",
            [
                {"id": 3509502, "nome": "Campinas"},
                {"id": 3518800, "nome": "Guarulhos"},
                {"id": 3543402, "nome": "Ribeirão Preto"},
                {"id": 3548500, "nome": "Santos"},
                {"id": 3550308, "nome": "São Paulo"},
            ],
        ),
        (
            "ncm:cimento",
            "BrasilAPI_NCM_CACHE",
            [
                {"codigo": "2523.29.10", "codigo_limpo": "25232910", "descricao": "Cimento Portland comum (exceto branco)"},
                {"codigo": "2523.21.00", "codigo_limpo": "25232100", "descricao": "Cimento Portland branco"},
                {"codigo": "2523.90.00", "codigo_limpo": "25239000", "descricao": "Outros cimentos hidráulicos"},
            ],
        ),
        (
            "ncm:tinta",
            "BrasilAPI_NCM_CACHE",
            [
                {"codigo": "3209.10.20", "codigo_limpo": "32091020", "descricao": "Tintas à base de polímeros acrílicos ou vinílicos em meio aquoso"},
                {"codigo": "3208.10.10", "codigo_limpo": "32081010", "descricao": "Tintas à base de poliésteres em meio não aquoso"},
            ],
        ),
        (
            "ncm:default",
            "BrasilAPI_NCM_CACHE",
            [
                {"codigo": "2523.29.10", "codigo_limpo": "25232910", "descricao": "Cimento Portland comum"},
                {"codigo": "3209.10.20", "codigo_limpo": "32091020", "descricao": "Tinta acrílica à base de água"},
                {"codigo": "7214.20.00", "codigo_limpo": "72142000", "descricao": "Barras e vergalhões de ferro ou aço"},
                {"codigo": "8467.21.00", "codigo_limpo": "84672100", "descricao": "Furadeiras de qualquer tipo, com motor elétrico incorporado"},
                {"codigo": "3917.23.00", "codigo_limpo": "39172300", "descricao": "Tubos rígidos de polímeros de cloreto de vinila (PVC)"},
            ],
        ),
        (
            "bcb:ipca_433",
            "BCB_SGS_433_CACHE",
            [
                {"data": "01/01/2026", "valor": "0.42"},
                {"data": "01/02/2026", "valor": "0.51"},
                {"data": "01/03/2026", "valor": "0.35"},
                {"data": "01/04/2026", "valor": "0.38"},
                {"data": "01/05/2026", "valor": "0.31"},
                {"data": "01/06/2026", "valor": "0.26"},
                {"data": "01/07/2026", "valor": "0.29"},
                {"data": "01/08/2026", "valor": "0.24"},
                {"data": "01/09/2026", "valor": "0.36"},
                {"data": "01/10/2026", "valor": "0.44"},
                {"data": "01/11/2026", "valor": "0.41"},
                {"data": "01/12/2026", "valor": "0.45"},
            ],
        ),
        (
            "bcb:selic_11",
            "BCB_SGS_11_CACHE",
            [
                {"data": "25/11/2026", "valor": "0.045815"},
                {"data": "26/11/2026", "valor": "0.045815"},
                {"data": "27/11/2026", "valor": "0.045815"},
                {"data": "30/11/2026", "valor": "0.045815"},
                {"data": "01/12/2026", "valor": "0.045815"},
                {"data": "02/12/2026", "valor": "0.045815"},
                {"data": "03/12/2026", "valor": "0.045815"},
                {"data": "04/12/2026", "valor": "0.045815"},
                {"data": "07/12/2026", "valor": "0.045815"},
                {"data": "08/12/2026", "valor": "0.045815"},
            ],
        ),
        (
            "feriados:2026",
            "BrasilAPI_Feriados_CACHE",
            [
                {"date": "2026-01-01", "name": "Confraternização Universal", "type": "national"},
                {"date": "2026-02-17", "name": "Carnaval", "type": "national"},
                {"date": "2026-04-03", "name": "Sexta-feira Santa", "type": "national"},
                {"date": "2026-04-21", "name": "Tiradentes", "type": "national"},
                {"date": "2026-05-01", "name": "Dia do Trabalho", "type": "national"},
                {"date": "2026-06-04", "name": "Corpus Christi", "type": "national"},
                {"date": "2026-09-07", "name": "Independência do Brasil", "type": "national"},
                {"date": "2026-10-12", "name": "Nossa Senhora Aparecida", "type": "national"},
                {"date": "2026-11-02", "name": "Finados", "type": "national"},
                {"date": "2026-11-15", "name": "Proclamação da República", "type": "national"},
                {"date": "2026-11-20", "name": "Dia Nacional de Zumbi e da Consciência Negra", "type": "national"},
                {"date": "2026-12-25", "name": "Natal", "type": "national"},
            ],
        ),
        (
            "feriados:2027",
            "BrasilAPI_Feriados_CACHE",
            [
                {"date": "2027-01-01", "name": "Confraternização Universal", "type": "national"},
                {"date": "2027-02-09", "name": "Carnaval", "type": "national"},
                {"date": "2027-03-26", "name": "Sexta-feira Santa", "type": "national"},
                {"date": "2027-04-21", "name": "Tiradentes", "type": "national"},
                {"date": "2027-05-01", "name": "Dia do Trabalho", "type": "national"},
                {"date": "2027-05-27", "name": "Corpus Christi", "type": "national"},
                {"date": "2027-09-07", "name": "Independência do Brasil", "type": "national"},
                {"date": "2027-10-12", "name": "Nossa Senhora Aparecida", "type": "national"},
                {"date": "2027-11-02", "name": "Finados", "type": "national"},
                {"date": "2027-11-15", "name": "Proclamação da República", "type": "national"},
                {"date": "2027-11-20", "name": "Dia Nacional de Zumbi e da Consciência Negra", "type": "national"},
                {"date": "2027-12-25", "name": "Natal", "type": "national"},
            ],
        ),
    ]
    for chave, fonte, payload in itens_cache:
        conn.execute(
            """
            INSERT OR IGNORE INTO cache_api (chave, fonte, resposta_json)
            VALUES (?, ?, ?)
            """,
            (chave, fonte, json.dumps(payload, ensure_ascii=False)),
        )


def seed_database(conn: sqlite3.Connection, carregar_demo: bool = True) -> int:
    """Inicializa configurações, usuário demo, empresa da Marina, contas, produtos e cache."""
    conn.execute(
        "INSERT OR IGNORE INTO configuracoes (chave, valor) VALUES ('modo_banca', ?)",
        ("true" if settings.modo_banca_default else "false",),
    )

    user_count = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    if user_count == 0:
        conn.execute(
            "INSERT INTO usuarios (nome, email, senha_hash) VALUES (?, ?, ?)",
            ("Marina Silva", "marina@razaoaberta.local", hash_password("demo123")),
        )

    emp = conn.execute("SELECT id FROM empresas ORDER BY id ASC LIMIT 1").fetchone()
    if emp is None:
        cur = conn.execute(
            """
            INSERT INTO empresas
            (razao_social, nome_fantasia, cnpj, cnae, municipio, municipio_ibge, uf, regime, rbt12_centavos, folha12_centavos, anexo_simples, ativa)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                "Comércio da Marina Ltda",
                "Loja da Marina",
                "11.222.333/0001-81",
                "4744-0/99 — Comércio varejista de materiais de construção",
                "Teófilo Otoni",
                3168606,
                "MG",
                "SIMPLES_PURO",
                36000000,  # R$ 360.000,00
                7200000,   # R$ 72.000,00
                "ANEXO_I",
            ),
        )
        empresa_id = int(cur.lastrowid)
    else:
        empresa_id = int(emp["id"])

    criar_plano_contas_para_empresa(conn, empresa_id)
    criar_produtos_padrao_para_empresa(conn, empresa_id)
    popular_cache_offline(conn)

    if carregar_demo:
        carregar_cenario_demo(conn, empresa_id)

    conn.commit()
    return empresa_id
