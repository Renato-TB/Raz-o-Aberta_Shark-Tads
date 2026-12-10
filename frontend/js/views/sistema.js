import { api } from "../api.js";
import { escapeHtml, regimeLabel } from "../formatters.js";
import { askConfirm, refreshContext, showToast, store } from "../state.js";

export async function renderSistemaView(container) {
  const sys = await api.get("/sistema/status");

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Empresas, Cadastro por CNPJ &amp; Sistema</h1>
        <p class="page-subtitle">
          Cadastre qualquer empresa em 1 passo pelo CNPJ (BrasilAPI + IBGE), alterne regimes, exporte backups e prepare a Live Demo.
        </p>
      </div>
      <span class="badge ${sys.modo_banca ? "badge-warn" : "badge-profit"}">
        ${sys.modo_banca ? "Modo Banca Offline Ativo" : "Modo Online + Fallback Cache"}
      </span>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Cadastro em 1 Passo por CNPJ</h2>
          <span class="badge badge-brand">BrasilAPI + IBGE</span>
        </div>
        <p class="muted-text" style="margin-top:0;">
          No Modo Banca Offline, teste com os CNPJs em cache:
          <code>11222333000181</code>, <code>45997418000153</code> (Mucuri Ferragens) ou <code>00000000000191</code>.
        </p>

        <form id="cnpjLookupForm" class="row-stack">
          <input type="text" id="cnpjInput" value="45997418000153" placeholder="Digite os 14 dígitos do CNPJ" style="flex:1;" required />
          <button type="submit" class="btn">Consultar CNPJ</button>
        </form>

        <div id="cnpjPreviewBox" class="space-top"></div>

        <form id="cadastrarEmpresaCnpjForm" class="form-grid space-top">
          <label class="field">
            <span>Regime da Empresa</span>
            <select id="cnpjRegime">
              <option value="SIMPLES_PURO">Simples Nacional Puro (DAS)</option>
              <option value="SIMPLES_HIBRIDO">Simples Nacional Híbrido (CBS/IBS por fora)</option>
              <option value="REGULAR">Regime Regular (Lucro Presumido / Real)</option>
            </select>
          </label>
          <label class="field">
            <span>Faturamento 12 meses — RBT12 (R$)</span>
            <input type="number" step="0.01" id="cnpjRbt12" value="480000.00" required />
          </label>
          <div style="grid-column: 1 / -1;">
            <button type="submit" class="btn btn-primary">Cadastrar &amp; Ativar Empresa por CNPJ</button>
          </div>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Empresas Cadastradas (${store.empresas.length})</h2>
        </div>
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr><th>Empresa</th><th>Município / IBGE</th><th>Regime</th><th>Ação</th></tr>
            </thead>
            <tbody>
              ${store.empresas
                .map(
                  (e) => `
                  <tr>
                    <td>
                      <strong>${escapeHtml(e.razao_social)}</strong>
                      <div class="mono muted-text">${escapeHtml(e.cnpj)}</div>
                    </td>
                    <td>${escapeHtml(e.municipio)}/${escapeHtml(e.uf)} <div class="mono muted-text">${e.municipio_ibge}</div></td>
                    <td>
                      <select data-regime-emp="${e.id}" class="input-sm">
                        <option value="SIMPLES_PURO" ${e.regime === "SIMPLES_PURO" ? "selected" : ""}>Simples Puro</option>
                        <option value="SIMPLES_HIBRIDO" ${e.regime === "SIMPLES_HIBRIDO" ? "selected" : ""}>Simples Híbrido</option>
                        <option value="REGULAR" ${e.regime === "REGULAR" ? "selected" : ""}>Regime Regular</option>
                      </select>
                    </td>
                    <td>
                      ${
                        e.id === store.empresaAtiva.id
                          ? `<span class="badge badge-profit">Ativa</span>`
                          : `<button type="button" class="btn btn-sm" data-ativar-emp="${e.id}">Ativar</button>`
                      }
                    </td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="grid-2 space-top">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Backup, Cache Offline &amp; Segurança</h2>
        </div>
        <p class="muted-text" style="margin-top:0;">
          Cache offline pré-carregado: <strong>${sys.itens_cache_offline}</strong> entradas (CNPJs, IBGE MG/SP, NCMs, IPCA, Selic e Feriados).
          Senhas armazenadas exclusivamente em hash PBKDF2-SHA256.
        </p>
        <div class="row-stack">
          <a href="/api/v1/sistema/backup/db" class="btn btn-primary" download>Baixar Banco SQLite (.db)</a>
          <a href="/api/v1/sistema/backup/json" class="btn" download>Exportar Auditoria (.json)</a>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Controle da Live Demo (Banca)</h2>
        </div>
        <p class="muted-text" style="margin-top:0;">
          Alterne entre o cenário pronto da Marina (<strong>Lucro R$ 5.000,00 · Caixa R$ 5.000,00</strong>) ou um Diário zerado para demonstrar os passos 1 a 9 ao vivo.
        </p>
        <div class="row-stack">
          <button type="button" class="btn btn-profit" id="btnCarregarDemo">Carregar Cenário Demo (R$ 5k)</button>
          <button type="button" class="btn btn-danger" id="btnZerarDemo">Zerar Diário (Live Demo Limpa)</button>
        </div>
      </div>
    </div>
  `;

  container.querySelector("#cnpjLookupForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cnpj = container.querySelector("#cnpjInput").value;
    const box = container.querySelector("#cnpjPreviewBox");
    try {
      const dados = await api.get(`/integracoes/cnpj/${encodeURIComponent(cnpj)}`);
      box.innerHTML = `
        <div class="callout callout-profit">
          <div class="row-stack" style="justify-content:space-between;">
            <strong>${escapeHtml(dados.razao_social)}</strong>
            <span class="badge badge-neutral">${escapeHtml(dados.origem)}</span>
          </div>
          <div class="muted-text" style="margin-top:4px;">
            CNAE: ${escapeHtml(dados.cnae_fiscal_descricao)}<br/>
            Município: ${escapeHtml(dados.municipio)}/${escapeHtml(dados.uf)} (IBGE: <strong>${dados.codigo_municipio_ibge}</strong>) ·
            Optante Simples: <strong>${dados.opcao_pelo_simples ? "Sim" : "Não"}</strong>
          </div>
        </div>
      `;
    } catch (err) {
      box.innerHTML = `<div class="callout callout-loss">${escapeHtml(err.message)}</div>`;
    }
  });

  container.querySelector("#cadastrarEmpresaCnpjForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api.post("/empresas/por-cnpj", {
        cnpj: container.querySelector("#cnpjInput").value,
        regime: container.querySelector("#cnpjRegime").value,
        rbt12_reais: Number(container.querySelector("#cnpjRbt12").value),
      });
      await refreshContext();
      showToast(
        `Empresa ${res.empresa.razao_social} (${regimeLabel(res.empresa.regime)}) cadastrada e ativada!`,
        "success"
      );
      renderSistemaView(container);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelectorAll("[data-ativar-emp]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.post(`/empresas/${btn.dataset.ativarEmp}/ativar`, {});
      await refreshContext();
      showToast("Empresa ativada!", "success");
      renderSistemaView(container);
    });
  });

  container.querySelectorAll("[data-regime-emp]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      await api.patch(`/empresas/${sel.dataset.regimeEmp}/regime`, { regime: sel.value });
      await refreshContext();
      showToast("Regime tributário atualizado.", "success");
    });
  });

  container.querySelector("#btnCarregarDemo")?.addEventListener("click", async () => {
    const ok = await askConfirm(
      "Carregar Cenário Demo?",
      "Isso reinicializará o banco com a empresa da Marina e os lançamentos do cenário Lucro R$ 5.000,00 / Caixa R$ 5.000,00.",
      "Carregar Demo"
    );
    if (!ok) return;
    const res = await api.post("/sistema/demo/carregar", {});
    await refreshContext();
    showToast(res.mensagem, "success");
    renderSistemaView(container);
  });

  container.querySelector("#btnZerarDemo")?.addEventListener("click", async () => {
    const ok = await askConfirm(
      "Zerar Diário para Live Demo?",
      "Isso reinicializará o banco com o Plano de Contas e Produtos prontos, mas com o Livro Diário vazio.",
      "Zerar Diário"
    );
    if (!ok) return;
    const res = await api.post("/sistema/demo/zerar", {});
    await refreshContext();
    showToast(res.mensagem, "warn");
    renderSistemaView(container);
  });
}
