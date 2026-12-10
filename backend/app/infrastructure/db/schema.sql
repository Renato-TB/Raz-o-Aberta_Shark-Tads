-- Schema oficial Razão Aberta (SQLite)
-- Todos os valores monetários são armazenados em INTEGER (centavos).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS empresas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    razao_social TEXT NOT NULL,
    nome_fantasia TEXT NOT NULL DEFAULT '',
    cnpj TEXT NOT NULL,
    cnae TEXT NOT NULL DEFAULT '',
    municipio TEXT NOT NULL DEFAULT 'Teófilo Otoni',
    municipio_ibge INTEGER NOT NULL DEFAULT 3168606,
    uf TEXT NOT NULL DEFAULT 'MG',
    regime TEXT NOT NULL CHECK (regime IN ('REGULAR', 'SIMPLES_PURO', 'SIMPLES_HIBRIDO')),
    rbt12_centavos INTEGER NOT NULL DEFAULT 36000000,
    folha12_centavos INTEGER NOT NULL DEFAULT 7200000,
    anexo_simples TEXT NOT NULL DEFAULT 'ANEXO_I',
    ativa INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS contas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    codigo TEXT NOT NULL,
    nome TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('ATIVO', 'PASSIVO', 'PL', 'RECEITA', 'DESPESA')),
    subgrupo TEXT NOT NULL DEFAULT '',
    natureza TEXT NOT NULL CHECK (natureza IN ('DEVEDORA', 'CREDORA')),
    codigo_referencial_rfb TEXT NOT NULL DEFAULT '',
    is_disponibilidade INTEGER NOT NULL DEFAULT 0,
    ativa INTEGER NOT NULL DEFAULT 1,
    UNIQUE (empresa_id, codigo)
);

CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    descricao TEXT NOT NULL,
    ncm TEXT NOT NULL,
    cst TEXT NOT NULL DEFAULT '000',
    c_class_trib TEXT NOT NULL DEFAULT '000001',
    preco_sugerido_centavos INTEGER NOT NULL DEFAULT 0,
    unidade TEXT NOT NULL DEFAULT 'UN'
);

CREATE TABLE IF NOT EXISTS lancamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    data TEXT NOT NULL,
    historico TEXT NOT NULL,
    fato_tipo TEXT NOT NULL DEFAULT 'LIVRE',
    hash TEXT NOT NULL,
    hash_anterior TEXT NOT NULL,
    estorno_de_id INTEGER REFERENCES lancamentos(id),
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS partidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lancamento_id INTEGER NOT NULL REFERENCES lancamentos(id),
    conta_id INTEGER NOT NULL REFERENCES contas(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('D', 'C')),
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0)
);

CREATE TABLE IF NOT EXISTS simulacoes_tributarias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    data_fato TEXT NOT NULL,
    valor_base_centavos INTEGER NOT NULL,
    produto_id INTEGER REFERENCES produtos(id),
    ncm TEXT NOT NULL,
    cst TEXT NOT NULL,
    c_class_trib TEXT NOT NULL,
    regime_origem TEXT NOT NULL,
    cbs_centavos INTEGER NOT NULL,
    ibs_estadual_centavos INTEGER NOT NULL,
    ibs_municipal_centavos INTEGER NOT NULL,
    aliquota_cbs REAL NOT NULL,
    aliquota_ibs_est REAL NOT NULL,
    aliquota_ibs_mun REAL NOT NULL,
    status_calculo TEXT NOT NULL,
    fonte_calculo TEXT NOT NULL,
    memoria_calculo_json TEXT NOT NULL,
    fundamentacao_legal_json TEXT NOT NULL,
    xml_nfe TEXT NOT NULL DEFAULT '',
    lancamento_id INTEGER REFERENCES lancamentos(id),
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cache_api (
    chave TEXT PRIMARY KEY,
    fonte TEXT NOT NULL,
    resposta_json TEXT NOT NULL,
    obtido_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_lancamentos_empresa_data ON lancamentos(empresa_id, data, id);
CREATE INDEX IF NOT EXISTS idx_partidas_lancamento ON partidas(lancamento_id);
CREATE INDEX IF NOT EXISTS idx_partidas_conta ON partidas(conta_id);
CREATE INDEX IF NOT EXISTS idx_simulacoes_empresa ON simulacoes_tributarias(empresa_id, id DESC);

-- Triggers de imutabilidade: Diário sem rasura (inspirado no TigerBeetle)
CREATE TRIGGER IF NOT EXISTS trg_lancamentos_no_update
BEFORE UPDATE ON lancamentos
BEGIN
    SELECT RAISE(ABORT, 'Diário imutável: lançamentos não podem ser alterados. Utilize estorno.');
END;

CREATE TRIGGER IF NOT EXISTS trg_lancamentos_no_delete
BEFORE DELETE ON lancamentos
BEGIN
    SELECT RAISE(ABORT, 'Diário imutável: lançamentos não podem ser excluídos. Utilize estorno.');
END;

CREATE TRIGGER IF NOT EXISTS trg_partidas_no_update
BEFORE UPDATE ON partidas
BEGIN
    SELECT RAISE(ABORT, 'Diário imutável: partidas não podem ser alteradas. Utilize estorno.');
END;

CREATE TRIGGER IF NOT EXISTS trg_partidas_no_delete
BEFORE DELETE ON partidas
BEGIN
    SELECT RAISE(ABORT, 'Diário imutável: partidas não podem ser excluídas. Utilize estorno.');
END;
