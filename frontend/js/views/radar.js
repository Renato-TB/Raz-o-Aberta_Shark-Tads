import { api } from "../api.js";
import { escapeHtml, formatPercent } from "../formatters.js";
import { showToast, store } from "../state.js";

export async function renderRadarView(container) {
  const emp = store.empresaAtiva;
  const rbt12Default = (emp.rbt12_centavos / 100).toFixed(2);
  const folhaDefault = (emp.folha12_centavos / 100).toFixed(2);

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Radar do Regime: Simples Puro vs. Simples Híbrido</h1>
        <p class="page-subtitle">
          Compara os dois caminhos da Reforma Tributária (CBS 10,4% + IBS 0,1%) com as vendas do mês e Fator R.
        </p>
      </div>
      <span class="badge badge-warn">Próxima janela: Março de 2027</span>
    </div>

    <div class="card">
      <form id="radarForm" class="grid-3">
        <label class="field">
          <span>Faturamento do mês (R$)</span>
          <input type="number" step="0.01" min="0" id="radFat" value="10000.00" />
        </label>
        <label class="field">
          <span>Compras c/ crédito de fornecedor (R$)</span>
          <input type="number" step="0.01" min="0" id="radCompras" value="6000.00" />
        </label>
        <label class="field">
          <span>Receita Bruta 12m — RBT12 (R$)</span>
          <input type="number" step="0.01" min="1" id="radRbt12" value="${rbt12Default}" />
        </label>
        <label class="field">
          <span>Folha de Salários 12m (R$)</span>
          <input type="number" step="0.01" min="0" id="radFolha12" value="${folhaDefault}" />
        </label>
        <label class="field">
          <span>Atividade</span>
          <select id="radAtividade">
            <option value="COMERCIO">Comércio (Anexo I)</option>
            <option value="SERVICOS">Serviços (Fator R: Anexo III vs V)</option>
          </select>
        </label>
        <label class="field">
          <span>CRT / Enquadramento</span>
          <select id="radCrt">
            <option value="1">CRT 1 — Simples Nacional</option>
            <option value="2">CRT 2 — Simples (excesso sublimite)</option>
            <option value="3">CRT 3 — Regime Normal</option>
            <option value="4">CRT 4 — MEI (testar recusa)</option>
          </select>
        </label>
        <div style="grid-column: 1 / -1;" class="row-stack">
          <button type="submit" class="btn btn-primary">Comparar Regimes Lado a Lado</button>
          <button type="button" class="btn" id="btnUsarDiario">Usar vendas reais do Diário</button>
        </div>
      </form>
    </div>

    <div id="radarOutput" class="space-top"></div>
  `;

  const output = container.querySelector("#radarOutput");

  async function runCompare(useDefaultsFromLedger = false) {
    try {
      let data;
      if (useDefaultsFromLedger) {
        const atv = container.querySelector("#radAtividade").value;
        data = await api.get(`/radar/comparar?empresa_id=${emp.id}&ano=2027&atividade=${atv}`);
        container.querySelector("#radFat").value = (data.faturamento_mes_centavos / 100).toFixed(2);
        container.querySelector("#radCompras").value = (data.compras_creditaveis_centavos / 100).toFixed(2);
      } else {
        data = await api.post("/radar/comparar", {
          empresa_id: emp.id,
          faturamento_mes_reais: Number(container.querySelector("#radFat").value),
          compras_creditaveis_reais: Number(container.querySelector("#radCompras").value),
          rbt12_reais: Number(container.querySelector("#radRbt12").value),
          folha12_reais: Number(container.querySelector("#radFolha12").value),
          atividade: container.querySelector("#radAtividade").value,
          ano: 2027,
          crt: Number(container.querySelector("#radCrt").value),
        });
      }

      const maxTotal = Math.max(
        data.puro.total_tributos_centavos,
        data.hibrido.total_tributos_centavos,
        1
      );
      const pctPuro = Math.round((data.puro.total_tributos_centavos / maxTotal) * 100);
      const pctHibrido = Math.round((data.hibrido.total_tributos_centavos / maxTotal) * 100);

      output.innerHTML = `
        <div class="callout callout-brand">
          <strong>Leitura Executiva (${escapeHtml(data.simples_info.anexo)} · Faixa ${data.simples_info.faixa} · Fator R ${formatPercent(data.simples_info.fator_r_pct)}):</strong>
          ${escapeHtml(data.leitura_resumo)}
        </div>

        <div class="grid-2 space-top">
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">${escapeHtml(data.puro.nome)}</h2>
              <span class="badge badge-brand">Guia Única</span>
            </div>
            <div class="kpi-value">${escapeHtml(data.puro.total_tributos_formatado)}</div>
            <div class="radar-bar-track" style="margin:10px 0;">
              <div class="radar-bar-fill" style="width:${pctPuro}%;"></div>
            </div>
            <ul style="padding-left:18px;font-size:13.5px;">
              <li>Alíquota efetiva do DAS: <strong>${formatPercent(data.puro.aliquota_efetiva_pct)}</strong></li>
              <li>DAS a pagar no mês: <strong>${escapeHtml(data.puro.das_formatado)}</strong></li>
              <li>Crédito de CBS/IBS transferido ao cliente empresa (B2B): <strong>${escapeHtml(data.puro.credito_transferido_b2b_formatado)}</strong></li>
              <li>${escapeHtml(data.puro.destaque)}</li>
            </ul>
          </div>

          <div class="card">
            <div class="card-header">
              <h2 class="card-title">${escapeHtml(data.hibrido.nome)}</h2>
              <span class="badge badge-profit">Crédito B2B Integral</span>
            </div>
            <div class="kpi-value">${escapeHtml(data.hibrido.total_tributos_formatado)}</div>
            <div class="radar-bar-track" style="margin:10px 0;">
              <div class="radar-bar-fill hibrido" style="width:${pctHibrido}%;"></div>
            </div>
            <ul style="padding-left:18px;font-size:13.5px;">
              <li>DAS residual (${formatPercent(data.hibrido.aliquota_das_residual_pct)}): <strong>${escapeHtml(data.hibrido.das_residual_formatado)}</strong></li>
              <li>CBS + IBS sobre vendas (10,5%): <strong>${escapeHtml(data.hibrido.debito_cbs_ibs_formatado)}</strong></li>
              <li>(-) Crédito sobre compras: <strong>${escapeHtml(data.hibrido.credito_compras_formatado)}</strong> → Líquido: <strong>${escapeHtml(data.hibrido.rtc_liquido_formatado)}</strong></li>
              <li>Crédito integral transferido ao cliente PJ (B2B): <strong>${escapeHtml(data.hibrido.credito_transferido_b2b_formatado)}</strong></li>
            </ul>
          </div>
        </div>

        <div class="callout callout-warn space-top">
          <strong>Aviso Importante:</strong> ${escapeHtml(data.aviso_legal)}
          <div class="muted-text" style="margin-top:4px;">Janela oficial: ${escapeHtml(data.proxima_janela_opcao)}</div>
        </div>
      `;
    } catch (err) {
      showToast(err.message, "error");
      output.innerHTML = `<div class="callout callout-loss"><strong>Regra da calculadora do Simples:</strong> ${escapeHtml(err.message)}</div>`;
    }
  }

  container.querySelector("#radarForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    runCompare(false);
  });

  container.querySelector("#btnUsarDiario")?.addEventListener("click", () => {
    runCompare(true);
  });

  runCompare(true);
}
