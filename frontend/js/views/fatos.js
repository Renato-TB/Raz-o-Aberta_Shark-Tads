import { api } from "../api.js";
import { escapeHtml, formatCentavosBRL, todayISO } from "../formatters.js";
import { renderTopbarEquation, showToast, store } from "../state.js";

const FATOS_CONFIG = [
  {
    id: "VENDA_VISTA",
    titulo: "Vendi à vista",
    sub: "D Caixa/Bancos · C Receita",
    showPagamento: true,
    showProduto: true,
    showImpostoToggle: true,
  },
  {
    id: "VENDA_PRAZO",
    titulo: "Vendi a prazo",
    sub: "D Contas a Receber · C Receita",
    showPagamento: false,
    showProduto: true,
    showImpostoToggle: true,
  },
  {
    id: "COMPRA_MERCADORIA",
    titulo: "Comprei mercadoria",
    sub: "D Estoques · C Caixa/Fornecedor",
    showPagamento: "COMPRA",
    showProduto: false,
    showImpostoToggle: false,
  },
  {
    id: "BAIXA_CUSTO",
    titulo: "Baixei o custo (CMV)",
    sub: "D CMV · C Estoques",
    showPagamento: false,
    showProduto: false,
    showImpostoToggle: false,
  },
  {
    id: "PAGAMENTO_DESPESA",
    titulo: "Paguei despesa",
    sub: "D Despesa · C Caixa/Bancos",
    showPagamento: true,
    showTipoDespesa: true,
    showImpostoToggle: false,
  },
  {
    id: "RECEBIMENTO_CLIENTE",
    titulo: "Recebi do cliente",
    sub: "D Caixa/Bancos · C Contas a Receber",
    showPagamento: true,
    showProduto: false,
    showImpostoToggle: false,
  },
  {
    id: "APORTE_CAPITAL",
    titulo: "Aporte de Capital",
    sub: "D Caixa/Bancos · C Capital Social",
    showPagamento: true,
    showProduto: false,
    showImpostoToggle: false,
  },
  {
    id: "PAGAMENTO_FORNECEDOR",
    titulo: "Paguei fornecedor",
    sub: "D Fornecedores · C Caixa/Bancos",
    showPagamento: true,
    showProduto: false,
    showImpostoToggle: false,
  },
];

export async function renderFatosView(container) {
  let selectedFato = FATOS_CONFIG[0];
  let activeTab = "fato"; // 'fato' | 'livre'
  let freeLines = [
    { conta_id: store.contas[0]?.id || "", tipo: "D", valor: "1000.00" },
    { conta_id: store.contas[13]?.id || store.contas[1]?.id || "", tipo: "C", valor: "1000.00" },
  ];

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Registrar Fato &amp; Imposto Explicado</h1>
        <p class="page-subtitle">
          A Marina escolhe o fato na linguagem do balcão; o motor gera as partidas dobradas (D = C) e explica CBS/IBS pela calculadora oficial.
        </p>
      </div>
      <div class="tabs" role="tablist">
        <button type="button" class="tab-btn active" data-tab="fato">Botões de Fato</button>
        <button type="button" class="tab-btn" data-tab="livre">Lançamento Livre (D = C)</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card" id="fatoLeftCol"></div>

      <div class="card" id="impostoExplicadoCard">
        <div class="card-header">
          <h2 class="card-title">Imposto Explicado (CBS 10,4% + IBS 0,1%)</h2>
          <span class="badge badge-brand">Calculadora RFB / LC 214</span>
        </div>
        <p class="muted-text" style="margin-top:0;">
          Simule qualquer venda de 2026 ou 2027 <strong>sem gravar no diário</strong>. A Resolução do Senado de 09/12/2026 fixou CBS em 10,4% (10,5% − 0,1 redutor).
        </p>

        <form id="simularImpostoForm" class="form-grid">
          <label class="field">
            <span>Data do fato gerador</span>
            <input type="date" id="simDataFato" value="2027-01-15" required />
          </label>
          <label class="field">
            <span>Valor da venda (R$)</span>
            <input type="number" step="0.01" min="0.01" id="simValorReais" value="10000.00" required />
          </label>
          <label class="field">
            <span>Produto (preenche NCM e cClassTrib)</span>
            <select id="simProdutoId">
              <option value="">Informar NCM manual</option>
              ${store.produtos
                .map(
                  (p) =>
                    `<option value="${p.id}" data-ncm="${escapeHtml(p.ncm)}" data-cst="${escapeHtml(p.cst)}" data-cclass="${escapeHtml(p.c_class_trib)}">${escapeHtml(p.descricao)} (${escapeHtml(p.ncm)})</option>`
                )
                .join("")}
            </select>
          </label>
          <label class="field">
            <span>NCM</span>
            <input type="text" id="simNcm" value="25232910" required />
          </label>
          <label class="field">
            <span>CST</span>
            <input type="text" id="simCst" value="000" required />
          </label>
          <label class="field">
            <span>cClassTrib</span>
            <input type="text" id="simCClassTrib" value="000001" required />
          </label>
          <div style="grid-column: 1 / -1;" class="row-stack">
            <button type="submit" class="btn btn-primary">Simular Imposto (sem gravar)</button>
            <button type="button" class="btn" id="btnPreset2026">Testar 2026 (0,9% + 0,1%)</button>
            <button type="button" class="btn" id="btnPreset2027">Testar R$ 10 mil em 2027</button>
          </div>
        </form>

        <div id="simResultadoBox" class="space-top"></div>
      </div>
    </div>
  `;

  const leftCol = container.querySelector("#fatoLeftCol");
  const simBox = container.querySelector("#simResultadoBox");

  function renderFatoTab() {
    leftCol.innerHTML = `
      <div class="card-header">
        <h2 class="card-title">1. O que aconteceu na loja hoje?</h2>
        <span class="badge badge-neutral">${store.modoContador ? "Modo Contador" : "Modo Comerciante"}</span>
      </div>
      <div class="fact-grid" id="factButtonsGrid">
        ${FATOS_CONFIG.map(
          (f) => `
          <button type="button" class="fact-btn ${f.id === selectedFato.id ? "selected" : ""}" data-fato="${f.id}">
            <strong>${escapeHtml(f.titulo)}</strong>
            ${store.modoContador ? `<small class="mono">${escapeHtml(f.sub)}</small>` : `<small>${escapeHtml(f.sub.split("·")[0])}</small>`}
          </button>
        `
        ).join("")}
      </div>

      <form id="fatoForm" class="form-grid space-top">
        <label class="field">
          <span>Data</span>
          <input type="date" id="fatoData" value="${todayISO()}" required />
        </label>
        <label class="field">
          <span>Valor (R$)</span>
          <input type="number" step="0.01" min="0.01" id="fatoValor" value="1000.00" required />
        </label>

        ${
          selectedFato.showPagamento
            ? `<label class="field">
                <span>Forma de pagamento</span>
                <select id="fatoFormaPgto">
                  <option value="CAIXA">Dinheiro (Caixa)</option>
                  <option value="BANCOS">Pix / Banco</option>
                  ${selectedFato.showPagamento === "COMPRA" ? `<option value="PRAZO">A prazo (Fornecedores)</option>` : ""}
                </select>
              </label>`
            : ""
        }

        ${
          selectedFato.showTipoDespesa
            ? `<label class="field">
                <span>Classificação da despesa</span>
                <select id="fatoTipoDespesa">
                  <option value="OPERACIONAL">Despesa Operacional</option>
                  <option value="ADMINISTRATIVA">Despesa Administrativa</option>
                </select>
              </label>`
            : ""
        }

        ${
          selectedFato.showProduto
            ? `<label class="field">
                <span>Produto (opcional)</span>
                <select id="fatoProdutoId">
                  <option value="">Venda geral de mercadorias</option>
                  ${store.produtos
                    .map((p) => `<option value="${p.id}">${escapeHtml(p.descricao)}</option>`)
                    .join("")}
                </select>
              </label>`
            : ""
        }

        <label class="field" style="grid-column: 1 / -1;">
          <span>Descrição / detalhe no histórico</span>
          <input type="text" id="fatoDescricao" placeholder="Ex.: NF 1050, venda balcão..." />
        </label>

        ${
          selectedFato.showImpostoToggle
            ? `<label class="toggle-chip" style="grid-column: 1 / -1; width: fit-content;">
                <input type="checkbox" id="fatoComImpostoFora" />
                <span>Destacar CBS + IBS por fora no lançamento (OT CFC nº 1/2026)</span>
              </label>`
            : ""
        }

        <div class="row-stack" style="grid-column: 1 / -1;">
          <button type="button" class="btn" id="btnPreviewFato">Pré-visualizar D / C</button>
          <button type="submit" class="btn btn-profit">Gravar no Diário</button>
        </div>
      </form>

      <div id="fatoPreviewBox" class="space-top"></div>
    `;

    leftCol.querySelectorAll("[data-fato]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedFato = FATOS_CONFIG.find((x) => x.id === btn.dataset.fato) || FATOS_CONFIG[0];
        renderFatoTab();
      });
    });

    function buildFatoPayload() {
      return {
        empresa_id: store.empresaAtiva.id,
        fato_tipo: selectedFato.id,
        data: leftCol.querySelector("#fatoData").value,
        valor_reais: Number(leftCol.querySelector("#fatoValor").value),
        forma_pagamento: leftCol.querySelector("#fatoFormaPgto")?.value || "CAIXA",
        tipo_despesa: leftCol.querySelector("#fatoTipoDespesa")?.value || "OPERACIONAL",
        descricao_extra: leftCol.querySelector("#fatoDescricao").value,
        produto_id: leftCol.querySelector("#fatoProdutoId")?.value
          ? Number(leftCol.querySelector("#fatoProdutoId").value)
          : null,
        incluir_impostos_por_fora: Boolean(leftCol.querySelector("#fatoComImpostoFora")?.checked),
      };
    }

    leftCol.querySelector("#btnPreviewFato")?.addEventListener("click", async () => {
      const box = leftCol.querySelector("#fatoPreviewBox");
      try {
        const res = await api.post("/lancamentos/fato/preview", buildFatoPayload());
        const p = res.preview;
        box.innerHTML = `
          <div class="callout callout-brand">
            <strong>Pré-visualização das Partidas Dobradas:</strong> ${escapeHtml(p.historico)}
            <div class="table-wrap" style="margin-top:8px;">
              <table class="ledger-table">
                <thead><tr><th>Tipo</th><th>Conta</th><th class="num">Valor</th></tr></thead>
                <tbody>
                  ${p.partidas
                    .map(
                      (pt) => `
                      <tr>
                        <td><span class="badge ${pt.tipo === "D" ? "badge-brand" : "badge-profit"}">${pt.tipo === "D" ? "Débito (D)" : "Crédito (C)"}</span></td>
                        <td>${escapeHtml(pt.codigo)} — ${escapeHtml(pt.conta_nome)}</td>
                        <td class="num"><strong>${escapeHtml(pt.valor_formatado)}</strong></td>
                      </tr>
                    `
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;
      } catch (err) {
        box.innerHTML = `<div class="callout callout-loss">${escapeHtml(err.message)}</div>`;
      }
    });

    leftCol.querySelector("#fatoForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api.post("/lancamentos/fato", buildFatoPayload());
        renderTopbarEquation(res.equacao);
        showToast(`Lançamento #${res.lancamento.id} gravado com hash encadeado!`, "success");
        leftCol.querySelector("#fatoPreviewBox").innerHTML = `
          <div class="callout callout-profit">
            <strong>Gravado!</strong> Lançamento #${res.lancamento.id} (${escapeHtml(res.lancamento.total_formatado)}) ·
            Hash: <span class="mono">${escapeHtml(res.lancamento.hash.slice(0, 16))}…</span>
          </div>
        `;
        if (res.tributacao) {
          renderSimResult(res.tributacao);
        }
      } catch (err) {
        showToast(err.message, "error");
        leftCol.querySelector("#fatoPreviewBox").innerHTML = `<div class="callout callout-loss">${escapeHtml(err.message)}</div>`;
      }
    });
  }

  function renderLivreTab() {
    const contaOptions = (selectedId) =>
      store.contas
        .map(
          (c) =>
            `<option value="${c.id}" ${Number(c.id) === Number(selectedId) ? "selected" : ""}>${escapeHtml(c.codigo)} — ${escapeHtml(c.nome)}</option>`
        )
        .join("");

    const totalD = freeLines
      .filter((l) => l.tipo === "D")
      .reduce((acc, l) => acc + Math.round(Number(l.valor || 0) * 100), 0);
    const totalC = freeLines
      .filter((l) => l.tipo === "C")
      .reduce((acc, l) => acc + Math.round(Number(l.valor || 0) * 100), 0);
    const diff = totalD - totalC;
    const balanced = diff === 0 && totalD > 0;

    leftCol.innerHTML = `
      <div class="card-header">
        <h2 class="card-title">Lançamento Livre (Trava D = C)</h2>
        <span class="badge ${balanced ? "badge-profit" : "badge-loss"}">
          ${balanced ? "D = C Equilibrado" : `Diferença: ${formatCentavosBRL(Math.abs(diff))}`}
        </span>
      </div>
      <form id="livreForm">
        <div class="form-grid">
          <label class="field">
            <span>Data</span>
            <input type="date" id="livreData" value="${todayISO()}" required />
          </label>
          <label class="field">
            <span>Histórico</span>
            <input type="text" id="livreHistorico" value="Lançamento contábil manual" required />
          </label>
        </div>

        <div class="table-wrap space-top">
          <table class="ledger-table">
            <thead>
              <tr><th>D / C</th><th>Conta Contábil</th><th>Valor (R$)</th><th></th></tr>
            </thead>
            <tbody>
              ${freeLines
                .map(
                  (line, idx) => `
                  <tr>
                    <td style="width:90px;">
                      <select data-free-idx="${idx}" data-field="tipo">
                        <option value="D" ${line.tipo === "D" ? "selected" : ""}>D</option>
                        <option value="C" ${line.tipo === "C" ? "selected" : ""}>C</option>
                      </select>
                    </td>
                    <td>
                      <select data-free-idx="${idx}" data-field="conta_id">
                        ${contaOptions(line.conta_id)}
                      </select>
                    </td>
                    <td style="width:140px;">
                      <input type="number" step="0.01" min="0.01" data-free-idx="${idx}" data-field="valor" value="${escapeHtml(line.valor)}" />
                    </td>
                    <td style="width:50px;">
                      ${
                        freeLines.length > 2
                          ? `<button type="button" class="btn btn-ghost btn-sm" data-remove-line="${idx}">✕</button>`
                          : ""
                      }
                    </td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>

        <div class="row-stack space-top" style="justify-content: space-between;">
          <button type="button" class="btn btn-sm" id="btnAddFreeLine">+ Adicionar linha</button>
          <div class="muted-text">
            Débitos: <strong>${formatCentavosBRL(totalD)}</strong> · Créditos: <strong>${formatCentavosBRL(totalC)}</strong>
          </div>
          <button type="submit" class="btn btn-primary">Gravar Lançamento</button>
        </div>
        <div id="livreErrorBox" class="space-top"></div>
      </form>
    `;

    leftCol.querySelectorAll("[data-free-idx]").forEach((el) => {
      el.addEventListener("change", (e) => {
        const idx = Number(e.target.dataset.freeIdx);
        const field = e.target.dataset.field;
        freeLines[idx][field] = e.target.value;
        renderLivreTab();
      });
    });

    leftCol.querySelectorAll("[data-remove-line]").forEach((btn) => {
      btn.addEventListener("click", () => {
        freeLines.splice(Number(btn.dataset.removeLine), 1);
        renderLivreTab();
      });
    });

    leftCol.querySelector("#btnAddFreeLine")?.addEventListener("click", () => {
      freeLines.push({ conta_id: store.contas[0]?.id || "", tipo: "D", valor: "0.00" });
      renderLivreTab();
    });

    leftCol.querySelector("#livreForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = leftCol.querySelector("#livreErrorBox");
      try {
        const res = await api.post("/lancamentos/livre", {
          empresa_id: store.empresaAtiva.id,
          data: leftCol.querySelector("#livreData").value,
          historico: leftCol.querySelector("#livreHistorico").value,
          partidas: freeLines.map((l) => ({
            conta_id: Number(l.conta_id),
            tipo: l.tipo,
            valor_reais: Number(l.valor),
          })),
        });
        renderTopbarEquation(res.equacao);
        showToast(`Lançamento #${res.lancamento.id} gravado!`, "success");
        errBox.innerHTML = `<div class="callout callout-profit">Lançamento #${res.lancamento.id} gravado com sucesso (${escapeHtml(res.lancamento.total_formatado)}).</div>`;
      } catch (err) {
        showToast(err.message, "error");
        errBox.innerHTML = `<div class="callout callout-loss"><strong>Trava contábil acionada:</strong> ${escapeHtml(err.message)}</div>`;
      }
    });
  }

  function renderSimResult(s) {
    const isSimulado = s.status_calculo === "CALCULO_SIMULADO";
    simBox.innerHTML = `
      <div class="callout ${isSimulado ? "callout-warn" : "callout-profit"}">
        <div class="row-stack" style="justify-content: space-between;">
          <strong>${escapeHtml(s.base_calculo_formatado)} · Ano ${s.ano}</strong>
          <span class="badge ${isSimulado ? "badge-warn" : "badge-profit"}">
            ${escapeHtml(s.status_calculo)}
          </span>
        </div>
        <p style="margin:8px 0 6px;font-size:12.5px;">${escapeHtml(s.observacao || "")}</p>
        <div class="grid-3" style="margin-top:10px;">
          <div class="card" style="padding:10px 12px;">
            <div class="kpi-label">CBS (${s.aliquota_cbs}%)</div>
            <div style="font-size:18px;font-weight:800;">${escapeHtml(s.cbs_formatado)}</div>
          </div>
          <div class="card" style="padding:10px 12px;">
            <div class="kpi-label">IBS (${(s.aliquota_ibs_est + s.aliquota_ibs_mun).toFixed(2)}%)</div>
            <div style="font-size:18px;font-weight:800;">${escapeHtml(s.ibs_total_formatado)}</div>
          </div>
          <div class="card" style="padding:10px 12px;">
            <div class="kpi-label">Total c/ Imposto</div>
            <div style="font-size:18px;font-weight:800;">${escapeHtml(s.total_com_impostos_formatado)}</div>
          </div>
        </div>
      </div>

      <details class="disclosure" open>
        <summary>Memória de Cálculo (passo a passo)</summary>
        <ul style="margin:8px 0 0;padding-left:18px;font-size:13px;">
          ${(s.memoria_calculo || []).map((m) => `<li>${escapeHtml(m)}</li>`).join("")}
        </ul>
      </details>

      <details class="disclosure">
        <summary>Fundamentação Legal (LC 214/2025 · Senado 09/12/2026 · CFC)</summary>
        <ul style="margin:8px 0 0;padding-left:18px;font-size:13px;">
          ${(s.fundamentacao_legal || [])
            .map((f) => `<li><strong>${escapeHtml(f.norma)}:</strong> ${escapeHtml(f.descricao)}</li>`)
            .join("")}
        </ul>
      </details>

      <details class="disclosure">
        <summary>XML NF-e Grupo &lt;IBSCBS&gt; &amp; Fonte (${escapeHtml(s.fonte_calculo)})</summary>
        <pre class="code-block">${escapeHtml(s.xml_nfe || "")}</pre>
      </details>
    `;
  }

  async function runSimulation() {
    try {
      const res = await api.post("/impostos/simular", {
        empresa_id: store.empresaAtiva.id,
        data_fato: container.querySelector("#simDataFato").value,
        valor_reais: Number(container.querySelector("#simValorReais").value),
        produto_id: container.querySelector("#simProdutoId").value
          ? Number(container.querySelector("#simProdutoId").value)
          : null,
        ncm: container.querySelector("#simNcm").value,
        cst: container.querySelector("#simCst").value,
        c_class_trib: container.querySelector("#simCClassTrib").value,
        salvar_historico: true,
      });
      renderSimResult(res);
      if (res._headerWarningDadosSimulados) {
        showToast("Selo CALCULO_SIMULADO ativo (header x-warning-dados-simulados).", "warn");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  container.querySelector("#simProdutoId")?.addEventListener("change", (e) => {
    const opt = e.target.selectedOptions[0];
    if (opt && opt.value) {
      container.querySelector("#simNcm").value = opt.dataset.ncm || "25232910";
      container.querySelector("#simCst").value = opt.dataset.cst || "000";
      container.querySelector("#simCClassTrib").value = opt.dataset.cclass || "000001";
    }
  });

  container.querySelector("#btnPreset2026")?.addEventListener("click", () => {
    container.querySelector("#simDataFato").value = "2026-12-09";
    container.querySelector("#simValorReais").value = "10000.00";
    runSimulation();
  });

  container.querySelector("#btnPreset2027")?.addEventListener("click", () => {
    container.querySelector("#simDataFato").value = "2027-01-15";
    container.querySelector("#simValorReais").value = "10000.00";
    runSimulation();
  });

  container.querySelector("#simularImpostoForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    runSimulation();
  });

  container.querySelectorAll("[data-tab]").forEach((tabBtn) => {
    tabBtn.addEventListener("click", () => {
      activeTab = tabBtn.dataset.tab;
      container.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("active", b === tabBtn));
      if (activeTab === "fato") {
        renderFatoTab();
      } else {
        renderLivreTab();
      }
    });
  });

  renderFatoTab();
  runSimulation();
}
