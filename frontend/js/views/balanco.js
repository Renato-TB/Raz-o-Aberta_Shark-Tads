import { api } from "../api.js";
import { escapeHtml } from "../formatters.js";
import { store } from "../state.js";

export async function renderBalancoView(container) {
  const empId = store.empresaAtiva.id;
  const bp = await api.get(`/relatorios/balanco?empresa_id=${empId}`);

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Balanço Patrimonial</h1>
        <p class="page-subtitle">
          Posição patrimonial com prova real Ativo = Passivo + Patrimônio Líquido e auditoria de integridade.
        </p>
      </div>
      <div class="row-stack no-print">
        <button type="button" class="btn" onclick="window.print()">Imprimir / PDF</button>
      </div>
    </div>

    <div class="row-stack" style="margin-bottom: 16px;">
      <span class="badge ${bp.equilibrado ? "badge-profit" : "badge-loss"}">
        ${bp.equilibrado ? "✓ Prova Real Aprovada: Ativo = Passivo + PL" : `✕ Diferença: ${escapeHtml(bp.diferenca_formatado)}`}
      </span>
      <span class="badge ${bp.integridade.integro ? "badge-profit" : "badge-loss"}">
        ${bp.integridade.integro ? "✓ Selo de Integridade: Diário sem rasura" : "✕ Selo de Integridade: Violado"}
      </span>
      <span class="muted-text">${escapeHtml(bp.prova_real_texto)}</span>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">ATIVO</h2>
          <strong>${escapeHtml(bp.ativo.total_formatado)}</strong>
        </div>
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr>
                <th>Código</th>
                <th>Conta</th>
                ${store.modoContador ? "<th>Ref. RFB</th>" : ""}
                <th class="num">Saldo</th>
              </tr>
            </thead>
            <tbody>
              ${bp.ativo.contas
                .map(
                  (c) => `
                  <tr>
                    <td class="mono">${escapeHtml(c.codigo)}</td>
                    <td>${escapeHtml(c.nome)}</td>
                    ${store.modoContador ? `<td class="mono muted-text">${escapeHtml(c.codigo_referencial_rfb)}</td>` : ""}
                    <td class="num"><strong>${escapeHtml(c.saldo_formatado)}</strong></td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
            <tfoot>
              <tr style="background: var(--bg-subtle); font-weight: 800;">
                <td colspan="${store.modoContador ? 3 : 2}">TOTAL DO ATIVO</td>
                <td class="num">${escapeHtml(bp.ativo.total_formatado)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">PASSIVO + PATRIMÔNIO LÍQUIDO</h2>
          <strong>${escapeHtml(bp.total_passivo_pl_formatado)}</strong>
        </div>
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr>
                <th>Código</th>
                <th>Conta</th>
                ${store.modoContador ? "<th>Ref. RFB</th>" : ""}
                <th class="num">Saldo</th>
              </tr>
            </thead>
            <tbody>
              <tr><td colspan="${store.modoContador ? 4 : 3}"><strong>Passivo Exigível (${escapeHtml(bp.passivo.total_formatado)})</strong></td></tr>
              ${bp.passivo.contas
                .map(
                  (c) => `
                  <tr>
                    <td class="mono">${escapeHtml(c.codigo)}</td>
                    <td>${escapeHtml(c.nome)}</td>
                    ${store.modoContador ? `<td class="mono muted-text">${escapeHtml(c.codigo_referencial_rfb)}</td>` : ""}
                    <td class="num">${escapeHtml(c.saldo_formatado)}</td>
                  </tr>
                `
                )
                .join("")}
              <tr><td colspan="${store.modoContador ? 4 : 3}"><strong>Patrimônio Líquido (${escapeHtml(bp.patrimonio_liquido.total_formatado)})</strong></td></tr>
              ${bp.patrimonio_liquido.contas
                .map(
                  (c) => `
                  <tr>
                    <td class="mono">${escapeHtml(c.codigo)}</td>
                    <td>${escapeHtml(c.nome)}</td>
                    ${store.modoContador ? `<td class="mono muted-text">${escapeHtml(c.codigo_referencial_rfb)}</td>` : ""}
                    <td class="num">${escapeHtml(c.saldo_formatado)}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
            <tfoot>
              <tr style="background: var(--bg-subtle); font-weight: 800;">
                <td colspan="${store.modoContador ? 3 : 2}">TOTAL PASSIVO + PL</td>
                <td class="num">${escapeHtml(bp.total_passivo_pl_formatado)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  `;
}
