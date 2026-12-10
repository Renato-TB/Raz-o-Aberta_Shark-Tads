# Razão Aberta — Copiloto Contábil da Reforma Tributária

> *"Imposto novo, conta certa: vamos abrir a razão do comércio do Vale do Mucuri!"*

O **Razão Aberta** une escrituração contábil por partidas dobradas à prova de rasura, cálculo transparente de **CBS (10,4%) + IBS (0,1%)** compatível com as calculadoras oficiais da Receita Federal (LC 214/2025 e Resolução do Senado de 09/12/2026) e comparativo **Simples Puro vs. Simples Híbrido**.

---

## Arquitetura do Sistema

```
frontend/                         # Design System Editorial Fintech (HTML5 + CSS3 + ES Modules, zero build)
backend/app/
  core/                           # Configurações, exceções de domínio, operações em centavos (int/Decimal) e PBKDF2
  domain/
    hash_chain.py                 # Cadeia SHA-256 determinística do Livro Diário
    fact_translator.py            # Tradução dos botões de fato da Marina em partidas dobradas (D = C)
    tax_rules.py                  # Alíquotas 2026/2027, XML NF-e <IBSCBS>, Simples Nacional (Fator R, Anexos I/III/V)
  infrastructure/
    db/schema.sql                 # SQLite em centavos + Triggers anti-UPDATE/DELETE (Diário sem rasura)
    db/seed.py                    # Plano de contas referencial RFB (17 contas), produtos e cache_api offline
    gateways/rfb_calculator_gateway.py   # Cascata: Java Local (8080) -> Piloto RFB -> Motor Local LC 214
    gateways/public_apis_gateway.py      # BrasilAPI (CNPJ, NCM, Feriados), IBGE, BCB SGS (IPCA 433, Selic 11)
  services/                       # Motor contábil, auditoria SHA-256, Balanço, DRE, Razão, Radar e Empresas
  api/v1/router.py                # API REST FastAPI
tests/                            # Suíte automatizada pytest
```

---

## Como Executar

```powershell
python run.py
```

Depois acesse no navegador:
- Aplicação Web: **http://127.0.0.1:8000**
- Documentação Swagger / OpenAPI: **http://127.0.0.1:8000/docs**

---

## Como Executar os Testes

```powershell
python -m pytest -v
```

---

## Cobertura das 10 Regras Obrigatórias & Diferenciais

| Regra | Onde o sistema cumpre |
| :--- | :--- |
| 1. Plano de contas | 17 contas com Código Referencial da Receita Federal (ECD) |
| 2. Partidas dobradas | Botões de fato (`Vendi`, `Comprei`, `Baixei custo`, `Paguei despesa`, `Recebi`) + Lançamento livre |
| 3. Trava `D = C` | Validação em transação SQL única informando a diferença exata em reais |
| 4. Ativo, Passivo e PL | Equação `Ativo = Passivo + PL` sempre visível na barra superior |
| 5. Balanço Patrimonial | Colunas Ativo / Passivo + PL com selo da Prova Real e selo de Integridade |
| 6. DRE | Filtro por data inicial/final e cálculo em cascata |
| 7. Indicadores | Margem bruta, líquida, liquidez corrente e **Margem Real descontado IPCA (BCB)** |
| 8. Razão por conta | Extrato analítico com saldo anterior e saldo progressivo linha a linha |
| 9. Disponibilidades | Caixa, Bancos, Total e rendimento estimado na **Selic (BCB)** |
| 10. Resultado visual | Verde/Vermelho acompanhado de rótulo explícito `LUCRO` / `PREJUÍZO` |

---

## Licenças & Dados
- Código próprio e referências inspiradas apenas em projetos abertos sob licença **MIT / Apache 2.0** (TigerBeetle, Frappe Books, calculadoras oficiais da Receita Federal).
- Dados de demonstração são fictícios e senhas de acesso usam hash **PBKDF2-HMAC-SHA256** com salt aleatório.
