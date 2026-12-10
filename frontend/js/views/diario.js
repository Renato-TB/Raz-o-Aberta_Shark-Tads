import { api } from "../api.js";
import { escapeHtml, formatDateBR } from "../formatters.js";
import { askConfirm, renderTopbarEquation, showToast, store } from "../state.js";

export async function renderDiarioView(container) {
  const empId = store.empresaAtiva.id;
  const [lancData, integData] = await Promise.all([
    api.get(`/lancamentos?empresa_id=${empId}`),
    api.get(`/integridade/verificar?empresa_id=${empId}`),
  ]);

  const lancamentos = lancData.lancamentos || [];

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Diário sem Rasura (Append-Only + SHA-256)</h1>
        <p class="page-subtitle">
          Registros imutáveis por trigger SQLite e encadeados por hash criptográfico. Erros corrigem-se exclusivamente por estorno.
        </p>
      </div>
      <button type="button" class="btn btn-primary" id="btnVerificarIntegridade">
        Verificar Integridade da Cadeia
      </button>
    </div>

    <div id="integridadeBanner" class="callout ${integData.integro ? "callout-profit" : "callout-loss"}">
      <div class="row-stack" style="justify-content: space-between;">
        <div>
          <span class="badge ${integData.integro ? "badge-profit" : "badge-loss"}">
            ${escapeHtml(integData.status_label)}
          </span>
          <span style="margin-left:8px;">
            <strong>${integData.total_lancamentos}</strong> lançamento(s) verificado(s).
          </span>
        </div>
        <span class="mono muted-text">Último hash: ${escapeHtml(integData.ultimo_hash.slice(0, 20))}…</span>
      </div>
      ${
        integData.falhas.length > 0
          ? `<ul style="margin:8px 0 0;padding-left:18px;">
              ${integData.falhas
                .map((f) => `<li>Lançamento #${f.lancamento_id}: ${escapeHtml(f.motivo)}</li>`)
                .join("")}
            </ul>`
          : ""
      }
    </div>

    <div class="card space-top">
      <div class="table-wrap">
        <table class="ledger-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Data</th>
              <th>Histórico &amp; Partidas</th>
              <th>Cadeia SHA-256</th>
              <th class="num">Total</th>
              <th class="no-print">Ação</th>
            </tr>
          </thead>
          <tbody>
            ${
              lancamentos.length === 0
                ? `<tr><td colspan="6" class="muted-text">Nenhum lançamento registrado neste diário.</td></tr>`
                : lancamentos
                    .map(
                      (l) => `
                  <tr>
                    <td><strong>#${l.id}</strong></td>
                    <td>${escapeHtml(formatDateBR(l.data))}</td>
                    <td>
                      <div>
                        <strong>${escapeHtml(l.historico)}</strong>
                        ${l.estorno_de_id ? `<span class="badge badge-warn">Estorno do #${l.estorno_de_id}</span>` : ""}
                        ${l.estornado_por_id ? `<span class="badge badge-neutral">Estornado pelo #${l.estornado_por_id}</span>` : ""}
                      </div>
                      <div style="margin-top:6px;display:flex;flex-direction:column;gap:2px;">
                        ${l.partidas
                          .map(
                            (p) => `
                            <div class="mono" style="font-size:12px;">
                              <span class="badge ${p.tipo === "D" ? "badge-brand" : "badge-profit"}" style="padding:1px 6px;">${p.tipo}</span>
                              ${escapeHtml(p.codigo)} ${escapeHtml(p.conta_nome)}
                              ${store.modoContador && p.codigo_referencial_rfb ? `<span class="muted-text">[Ref. ${escapeHtml(p.codigo_referencial_rfb)}]</span>` : ""}
                              — <strong>${escapeHtml(p.valor_formatado)}</strong>
                            </div>
                          `
                          )
                          .join("")}
                      </div>
                    </td>
                    <td class="mono" style="font-size:11.5px;">
                      <div title="${escapeHtml(l.hash)}">Atual: ${escapeHtml(l.hash.slice(0, 14))}…</div>
                      <div class="muted-text" title="${escapeHtml(l.hash_anterior)}">Ant.: ${escapeHtml(l.hash_anterior.slice(0, 14))}…</div>
                    </td>
                    <td class="num"><strong>${escapeHtml(l.total_formatado)}</strong></td>
                    <td class="no-print">
                      ${
                        !l.estorno_de_id && !l.estornado_por_id
                          ? `<button type="button" class="btn btn-sm" data-estornar="${l.id}">Estornar</button>`
                          : `<span class="muted-text">—</span>`
                      }
                    </td>
                  </tr>
                `
                    )
                    .join("")
            }
          </tbody>
        </table>
      </div>
    </div>
  `;

  container.querySelector("#btnVerificarIntegridade")?.addEventListener("click", async () => {
    try {
      const check = await api.get(`/integridade/verificar?empresa_id=${empId}`);
      showToast(check.status_label, check.integro ? "success" : "error");
      renderDiarioView(container);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelectorAll("[data-estornar]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.estornar);
      const ok = await askConfirm(
        `Estornar lançamento #${id}`,
        `O lançamento #${id} permanecerá preservado no Diário e um novo lançamento inverso (D ↔ C) será criado com novo hash. Deseja continuar?`,
        "Confirmar Estorno"
      );
      if (!ok) return;
      try {
        const res = await api.post(`/lancamentos/${id}/estorno?empresa_id=${empId}`, {});
        renderTopbarEquation(res.equacao);
        showToast(`Estorno #${res.estorno.id} criado com sucesso.`, "success");
        renderDiarioView(container);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}
