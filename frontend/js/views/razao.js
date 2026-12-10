import { api } from "../api.js";
import { escapeHtml, formatDateBR } from "../formatters.js";
import { store } from "../state.js";

export async function renderRazaoView(container) {
  const empId = store.empresaAtiva.id;
  const contas = store.contas || [];
  let selectedContaId = contas[0]?.id || null;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Razão por Conta</h1>
        <p class="page-subtitle">Movimentação analítica com saldo progressivo conta a conta.</p>
      </div>
      <button type="button" class="btn no-print" onclick="window.print()">Imprimir / PDF</button>
    </div>

    <div class="card no-print">
      <form id="razaoFilterForm" class="grid-3">
        <label class="field">
          <span>Conta Contábil</span>
          <select id="razaoContaId">
            ${contas
              .map(
                (c) =>
                  `<option value="${c.id}" ${c.id === selectedContaId ? "selected" : ""}>${escapeHtml(c.codigo)} — ${escapeHtml(c.nome)}</option>`
              )
              .join("")}
          </select>
        </label>
        <label class="field">
          <span>Data Inicial</span>
          <input type="date" id="razaoInicio" />
        </label>
        <label class="field">
          <span>Data Final</span>
          <input type="date" id="razaoFim" />
        </label>
        <div style="grid-column: 1 / -1;">
          <button type="submit" class="btn btn-primary">Consultar Razão</button>
        </div>
      </form>
    </div>

    <div id="razaoOutput" class="space-top"></div>
  `;

  const output = container.querySelector("#razaoOutput");

  async function loadRazao() {
    const contaId = container.querySelector("#razaoContaId").value;
    if (!contaId) {
      output.innerHTML = `<div class="card">Nenhuma conta disponível.</div>`;
      return;
    }
    const ini = container.querySelector("#razaoInicio").value;
    const fim = container.querySelector("#razaoFim").value;
    const params = new URLSearchParams({ empresa_id: String(empId) });
    if (ini) params.set("data_inicio", ini);
    if (fim) params.set("data_fim", fim);

    const data = await api.get(`/relatorios/razao/${contaId}?${params.toString()}`);

    output.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">${escapeHtml(data.conta.codigo)} — ${escapeHtml(data.conta.nome)}</h2>
            <span class="muted-text">
              Natureza: <strong>${escapeHtml(data.conta.natureza)}</strong> ·
              Cód. Referencial RFB: <span class="mono">${escapeHtml(data.conta.codigo_referencial_rfb || "—")}</span>
            </span>
          </div>
          <div style="text-align:right;">
            <div class="kpi-label">Saldo Final</div>
            <div style="font-size:22px;font-weight:800;">${escapeHtml(data.saldo_final_formatado)}</div>
          </div>
        </div>

        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr>
                <th>Data</th>
                <th>Lançamento</th>
                <th>Histórico</th>
                <th class="num">Débito</th>
                <th class="num">Crédito</th>
                <th class="num">Saldo</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>—</td>
                <td>—</td>
                <td><em>Saldo anterior ao período</em></td>
                <td class="num">—</td>
                <td class="num">—</td>
                <td class="num"><strong>${escapeHtml(data.saldo_anterior_formatado)}</strong></td>
              </tr>
              ${
                data.movimentos.length === 0
                  ? `<tr><td colspan="6" class="muted-text">Sem movimentação no período selecionado.</td></tr>`
                  : data.movimentos
                      .map(
                        (m) => `
                    <tr>
                      <td>${escapeHtml(formatDateBR(m.data))}</td>
                      <td><strong>#${m.lancamento_id}</strong></td>
                      <td>${escapeHtml(m.historico)}</td>
                      <td class="num">${escapeHtml(m.debito_formatado)}</td>
                      <td class="num">${escapeHtml(m.credito_formatado)}</td>
                      <td class="num"><strong>${escapeHtml(m.saldo_formatado)}</strong></td>
                    </tr>
                  `
                      )
                      .join("")
              }
            </tbody>
            <tfoot>
              <tr style="background: var(--bg-subtle); font-weight: 700;">
                <td colspan="3">Totais do Período</td>
                <td class="num">${escapeHtml(data.total_debitos_formatado)}</td>
                <td class="num">${escapeHtml(data.total_creditos_formatado)}</td>
                <td class="num">${escapeHtml(data.saldo_final_formatado)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    `;
  }

  container.querySelector("#razaoFilterForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    loadRazao();
  });

  container.querySelector("#razaoContaId")?.addEventListener("change", loadRazao);
  await loadRazao();
}
