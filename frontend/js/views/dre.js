import { api } from "../api.js";
import { escapeHtml, formatPercent } from "../formatters.js";
import { store } from "../state.js";

export async function renderDreView(container) {
  const empId = store.empresaAtiva.id;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">DRE &amp; Indicadores de Desempenho</h1>
        <p class="page-subtitle">Demonstração do Resultado do Exercício com filtro por período e Margem Real (IPCA BCB).</p>
      </div>
      <button type="button" class="btn no-print" onclick="window.print()">Imprimir / PDF</button>
    </div>

    <div class="card no-print">
      <form id="dreFilterForm" class="row-stack">
        <label class="field" style="width: 190px;">
          <span>Data inicial</span>
          <input type="date" id="dreInicio" />
        </label>
        <label class="field" style="width: 190px;">
          <span>Data final</span>
          <input type="date" id="dreFim" />
        </label>
        <div style="align-self: flex-end;">
          <button type="submit" class="btn btn-primary">Filtrar Período</button>
          <button type="button" class="btn" id="btnDreLimpar">Todo o período</button>
        </div>
      </form>
    </div>

    <div id="dreOutput" class="space-top"></div>
  `;

  const output = container.querySelector("#dreOutput");

  async function loadDre() {
    const ini = container.querySelector("#dreInicio").value;
    const fim = container.querySelector("#dreFim").value;
    const params = new URLSearchParams({ empresa_id: String(empId) });
    if (ini) params.set("data_inicio", ini);
    if (fim) params.set("data_fim", fim);

    const [dreData, dashData] = await Promise.all([
      api.get(`/relatorios/dre?${params.toString()}`),
      api.get(`/relatorios/dashboard?empresa_id=${empId}`),
    ]);

    const isLucro = dreData.status_resultado === "LUCRO";
    const isPrejuizo = dreData.status_resultado === "PREJUÍZO";
    const badgeCls = isLucro ? "badge-profit" : isPrejuizo ? "badge-loss" : "badge-neutral";

    output.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Demonstração do Resultado (DRE)</h2>
            <span class="badge ${badgeCls}">${escapeHtml(dreData.status_resultado)}: ${escapeHtml(dreData.resultado_liquido_formatado)}</span>
          </div>
          <div class="table-wrap">
            <table class="ledger-table">
              <thead>
                <tr><th>Estrutura da DRE</th><th class="num">Valor</th></tr>
              </thead>
              <tbody>
                ${dreData.linhas
                  .map(
                    (l) => `
                    <tr style="${l.tipo_linha === "TOTAL" || l.tipo_linha === "SUBTOTAL" ? "font-weight:800;background:var(--bg-subtle);" : ""}">
                      <td>${escapeHtml(l.descricao)}</td>
                      <td class="num">${escapeHtml(l.valor_formatado)}</td>
                    </tr>
                  `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Indicadores Financeiros &amp; Macroeconômicos</h2>
            <span class="badge badge-brand">${escapeHtml(dashData.indicadores.origem_bcb)}</span>
          </div>
          <div class="grid-2">
            <div class="callout">
              <div class="kpi-label">Margem Bruta</div>
              <div style="font-size:20px;font-weight:800;">${formatPercent(dashData.indicadores.margem_bruta_pct)}</div>
            </div>
            <div class="callout">
              <div class="kpi-label">Margem Líquida</div>
              <div style="font-size:20px;font-weight:800;">${formatPercent(dashData.indicadores.margem_liquida_pct)}</div>
            </div>
            <div class="callout callout-profit">
              <div class="kpi-label">Margem Real (− IPCA 12m)</div>
              <div style="font-size:20px;font-weight:800;">${formatPercent(dashData.indicadores.margem_real_ipca_pct)}</div>
              <div class="muted-text">IPCA BCB: ${formatPercent(dashData.indicadores.ipca_12m_pct)}</div>
            </div>
            <div class="callout">
              <div class="kpi-label">Liquidez Corrente</div>
              <div style="font-size:20px;font-weight:800;">${dashData.indicadores.liquidez_corrente ?? "N/A"}</div>
              <div class="muted-text">Endividamento: ${formatPercent(dashData.indicadores.endividamento_pct)}</div>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  container.querySelector("#dreFilterForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    loadDre();
  });

  container.querySelector("#btnDreLimpar")?.addEventListener("click", () => {
    container.querySelector("#dreInicio").value = "";
    container.querySelector("#dreFim").value = "";
    loadDre();
  });

  await loadDre();
}
