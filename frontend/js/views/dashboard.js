import { api } from "../api.js";
import { escapeHtml, formatDateBR, formatPercent, regimeLabel } from "../formatters.js";
import { renderTopbarEquation, store } from "../state.js";

export async function renderDashboardView(container) {
  const empId = store.empresaAtiva?.id;
  const data = await api.get(`/relatorios/dashboard?empresa_id=${empId}`);

  const eq = data.equacao;
  renderTopbarEquation({
    ...eq,
    integro: data.integridade.integro,
    total_lancamentos: data.integridade.total_lancamentos,
  });

  const resStatus = data.resultado.status_resultado;
  const isLucro = resStatus === "LUCRO";
  const isPrejuizo = resStatus === "PREJUÍZO";
  const kpiClass = isLucro ? "kpi-profit" : isPrejuizo ? "kpi-loss" : "";
  const badgeClass = isLucro ? "badge-profit" : isPrejuizo ? "badge-loss" : "badge-neutral";

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Painel da Loja</h1>
        <p class="page-subtitle">
          ${escapeHtml(data.empresa.razao_social)} · CNPJ ${escapeHtml(data.empresa.cnpj)} ·
          <strong>${escapeHtml(regimeLabel(data.empresa.regime))}</strong>
        </p>
      </div>
      <div class="row-stack no-print">
        <a href="#fatos" class="btn btn-primary">+ Registrar Fato</a>
        <a href="#radar" class="btn">Consultar Radar 2027</a>
      </div>
    </div>

    <div class="grid-4">
      <div class="card">
        <div class="kpi-label">Disponibilidades Totais</div>
        <div class="kpi-value">${escapeHtml(data.disponibilidades.total_formatado)}</div>
        <div class="kpi-meta">
          Caixa: <strong>${escapeHtml(data.disponibilidades.caixa_formatado)}</strong> ·
          Bancos: <strong>${escapeHtml(data.disponibilidades.bancos_formatado)}</strong>
        </div>
      </div>

      <div class="card ${kpiClass}">
        <div class="row-stack" style="justify-content: space-between;">
          <span class="kpi-label">Resultado do Período</span>
          <span class="badge ${badgeClass}">${escapeHtml(resStatus)}</span>
        </div>
        <div class="kpi-value">${escapeHtml(data.resultado.valor_formatado)}</div>
        <div class="kpi-meta">
          Receitas ${escapeHtml(data.resultado.receitas_formatado)} − CMV ${escapeHtml(data.resultado.cmv_formatado)}
        </div>
      </div>

      <div class="card">
        <div class="kpi-label">Margem Real (desc. IPCA)</div>
        <div class="kpi-value">${formatPercent(data.indicadores.margem_real_ipca_pct)}</div>
        <div class="kpi-meta">
          Margem líquida nominal ${formatPercent(data.indicadores.margem_liquida_pct)} ·
          IPCA 12m (BCB): ${formatPercent(data.indicadores.ipca_12m_pct)}
        </div>
      </div>

      <div class="card">
        <div class="kpi-label">Custo de Caixa Parado (Selic)</div>
        <div class="kpi-value">${escapeHtml(data.indicadores.rendimento_caixa_mensal_formatado)}<span style="font-size:13px;font-weight:500;">/mês</span></div>
        <div class="kpi-meta">
          Selic BCB ${formatPercent(data.indicadores.selic_anual_pct)} a.a. ·
          Anual: ${escapeHtml(data.indicadores.rendimento_caixa_anual_formatado)}
        </div>
      </div>
    </div>

    <div class="card space-top">
      <div class="card-header">
        <h2 class="card-title">Equação Contábil Fundamental &amp; Integridade</h2>
        <span class="badge ${data.integridade.integro ? "badge-profit" : "badge-loss"}">
          ${data.integridade.integro ? "✓ Diário Íntegro" : "✕ Cadeia Quebrada"} (${data.integridade.total_lancamentos} lançamentos)
        </span>
      </div>
      <div class="grid-3">
        <div class="callout">
          <div class="kpi-label">Ativo Total</div>
          <div style="font-size:20px;font-weight:800;" class="num" style="text-align:left!important;">${escapeHtml(eq.ativo_formatado)}</div>
          <div class="muted-text">Bens, direitos e disponibilidades</div>
        </div>
        <div class="callout">
          <div class="kpi-label">Passivo Exigível</div>
          <div style="font-size:20px;font-weight:800;">${escapeHtml(eq.passivo_formatado)}</div>
          <div class="muted-text">Obrigações e tributos a recolher</div>
        </div>
        <div class="callout callout-profit">
          <div class="kpi-label">Patrimônio Líquido (incl. Resultado)</div>
          <div style="font-size:20px;font-weight:800;">${escapeHtml(eq.pl_formatado)}</div>
          <div class="muted-text">Liquidez Corrente: <strong>${data.indicadores.liquidez_corrente ?? "N/A"}</strong> · Endiv.: ${formatPercent(data.indicadores.endividamento_pct)}</div>
        </div>
      </div>
    </div>

    <div class="grid-2 space-top">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Últimos Lançamentos no Diário</h2>
          <a href="#diario" class="btn btn-sm">Ver todos</a>
        </div>
        ${
          data.ultimos_lancamentos.length === 0
            ? `<p class="muted-text">Nenhum lançamento registrado ainda. Use "Registrar Fato" para começar a Live Demo.</p>`
            : `<div class="table-wrap">
                <table class="ledger-table">
                  <thead>
                    <tr>
                      <th>Data</th>
                      <th>Histórico</th>
                      ${store.modoContador ? "<th>Partidas (D / C)</th>" : ""}
                      <th class="num">Valor</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${data.ultimos_lancamentos
                      .map(
                        (l) => `
                        <tr>
                          <td>${escapeHtml(formatDateBR(l.data))}</td>
                          <td>
                            <strong>#${l.id}</strong> ${escapeHtml(l.historico)}
                            ${l.estorno_de_id ? `<span class="badge badge-warn">Estorno</span>` : ""}
                          </td>
                          ${
                            store.modoContador
                              ? `<td class="mono">${l.partidas
                                  .map(
                                    (p) =>
                                      `<div>${p.tipo} ${escapeHtml(p.codigo)} ${escapeHtml(p.conta_nome)} (${escapeHtml(p.valor_formatado)})</div>`
                                  )
                                  .join("")}</td>`
                              : ""
                          }
                          <td class="num"><strong>${escapeHtml(l.total_formatado)}</strong></td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>`
        }
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Calendário &amp; Feriados Nacionais (BrasilAPI)</h2>
          <span class="badge badge-neutral">${escapeHtml(data.indicadores.origem_bcb)}</span>
        </div>
        <p class="muted-text" style="margin-top:0;">
          Feriados nacionais para programar fechamentos, vencimentos do DAS (dia 20) e janela do Simples Híbrido (março/2027).
        </p>
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr><th>Data</th><th>Feriado</th></tr>
            </thead>
            <tbody>
              ${data.feriados
                .map(
                  (f) => `
                  <tr>
                    <td><strong>${escapeHtml(formatDateBR(f.date))}</strong></td>
                    <td>${escapeHtml(f.name)}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}
