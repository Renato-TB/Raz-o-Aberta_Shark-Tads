import { api } from "../api.js";
import { escapeHtml } from "../formatters.js";
import { refreshContext, showToast, store } from "../state.js";

export async function renderPlanoContasView(container) {
  const empId = store.empresaAtiva.id;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Plano de Contas Referencial &amp; Catálogo NCM</h1>
        <p class="page-subtitle">
          Contas ligadas ao Plano Referencial da Receita Federal (ECD) e produtos com NCM, CST e cClassTrib.
        </p>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Plano de Contas (${store.contas.length} contas)</h2>
          <span class="badge badge-brand">Padrão ECD / RFB</span>
        </div>
        <div class="table-wrap" style="max-height: 430px; overflow-y: auto;">
          <table class="ledger-table">
            <thead>
              <tr>
                <th>Código</th>
                <th>Conta</th>
                <th>Tipo / Nat.</th>
                <th>Cód. Ref. RFB</th>
              </tr>
            </thead>
            <tbody>
              ${store.contas
                .map(
                  (c) => `
                  <tr>
                    <td class="mono"><strong>${escapeHtml(c.codigo)}</strong></td>
                    <td>${escapeHtml(c.nome)}</td>
                    <td>
                      <span class="badge badge-neutral">${escapeHtml(c.tipo)}</span>
                      <span class="muted-text">${c.natureza === "DEVEDORA" ? "D" : "C"}</span>
                    </td>
                    <td class="mono muted-text">${escapeHtml(c.codigo_referencial_rfb || "—")}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>

        <details class="disclosure space-top">
          <summary>+ Adicionar nova conta ao Plano de Contas</summary>
          <form id="novaContaForm" class="form-grid" style="margin-top:10px;">
            <label class="field">
              <span>Código (ex.: 5.2.03)</span>
              <input type="text" id="contaCodigo" required />
            </label>
            <label class="field">
              <span>Nome da conta</span>
              <input type="text" id="contaNome" required />
            </label>
            <label class="field">
              <span>Tipo</span>
              <select id="contaTipo">
                <option value="ATIVO">ATIVO</option>
                <option value="PASSIVO">PASSIVO</option>
                <option value="PL">PL</option>
                <option value="RECEITA">RECEITA</option>
                <option value="DESPESA" selected>DESPESA</option>
              </select>
            </label>
            <label class="field">
              <span>Natureza</span>
              <select id="contaNatureza">
                <option value="DEVEDORA" selected>DEVEDORA</option>
                <option value="CREDORA">CREDORA</option>
              </select>
            </label>
            <label class="field" style="grid-column: 1 / -1;">
              <span>Código Referencial RFB (opcional)</span>
              <input type="text" id="contaRefRfb" placeholder="Ex.: 3.01.01.07.99" />
            </label>
            <div style="grid-column: 1 / -1;">
              <button type="submit" class="btn btn-primary btn-sm">Cadastrar Conta</button>
            </div>
          </form>
        </details>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Produtos &amp; Busca de NCM (BrasilAPI)</h2>
        </div>

        <form id="ncmSearchForm" class="row-stack">
          <input type="text" id="ncmQuery" placeholder="Digite ex.: cimento, tinta, ferro..." style="flex:1;" />
          <button type="submit" class="btn btn-primary">Buscar NCM</button>
        </form>
        <div id="ncmResultsBox" class="space-top"></div>

        <h3 style="margin:18px 0 8px;font-size:15px;">Produtos Cadastrados (${store.produtos.length})</h3>
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr><th>Produto</th><th>NCM</th><th>CST / cClassTrib</th><th class="num">Preço</th></tr>
            </thead>
            <tbody>
              ${store.produtos
                .map(
                  (p) => `
                  <tr>
                    <td><strong>${escapeHtml(p.descricao)}</strong> (${escapeHtml(p.unidade)})</td>
                    <td class="mono">${escapeHtml(p.ncm)}</td>
                    <td class="mono">${escapeHtml(p.cst)} / ${escapeHtml(p.c_class_trib)}</td>
                    <td class="num">${escapeHtml(p.preco_sugerido_formatado)}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>

        <details class="disclosure space-top">
          <summary>+ Cadastrar novo produto</summary>
          <form id="novoProdutoForm" class="form-grid" style="margin-top:10px;">
            <label class="field" style="grid-column: 1 / -1;">
              <span>Descrição</span>
              <input type="text" id="prodDesc" required />
            </label>
            <label class="field">
              <span>NCM (8 dígitos)</span>
              <input type="text" id="prodNcm" value="25232910" required />
            </label>
            <label class="field">
              <span>Preço sugerido (R$)</span>
              <input type="number" step="0.01" min="0" id="prodPreco" value="45.00" />
            </label>
            <label class="field">
              <span>CST</span>
              <input type="text" id="prodCst" value="000" required />
            </label>
            <label class="field">
              <span>cClassTrib</span>
              <input type="text" id="prodCClass" value="000001" required />
            </label>
            <div style="grid-column: 1 / -1;">
              <button type="submit" class="btn btn-primary btn-sm">Salvar Produto</button>
            </div>
          </form>
        </details>
      </div>
    </div>
  `;

  container.querySelector("#ncmSearchForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = container.querySelector("#ncmQuery").value;
    const box = container.querySelector("#ncmResultsBox");
    try {
      const res = await api.get(`/integracoes/ncm?q=${encodeURIComponent(q)}`);
      if (!res.itens.length) {
        box.innerHTML = `<div class="muted-text">Nenhum NCM encontrado para "${escapeHtml(q)}".</div>`;
        return;
      }
      box.innerHTML = `
        <div class="callout callout-brand">
          <div class="row-stack" style="justify-content:space-between;margin-bottom:6px;">
            <strong>Resultados NCM</strong>
            <span class="badge badge-neutral">${escapeHtml(res.origem)}</span>
          </div>
          ${res.itens
            .slice(0, 5)
            .map(
              (item) => `
              <div style="display:flex;justify-content:space-between;gap:8px;padding:4px 0;border-bottom:1px solid var(--border-hairline);">
                <span><strong class="mono">${escapeHtml(item.codigo)}</strong> — ${escapeHtml(item.descricao)}</span>
                <button type="button" class="btn btn-sm" data-pick-ncm="${escapeHtml(item.codigo_limpo)}" data-pick-desc="${escapeHtml(item.descricao)}">Usar</button>
              </div>
            `
            )
            .join("")}
        </div>
      `;
      box.querySelectorAll("[data-pick-ncm]").forEach((btn) => {
        btn.addEventListener("click", () => {
          container.querySelector("#prodNcm").value = btn.dataset.pickNcm;
          container.querySelector("#prodDesc").value = btn.dataset.pickDesc.slice(0, 80);
          showToast(`NCM ${btn.dataset.pickNcm} preenchido no formulário de novo produto.`, "info");
        });
      });
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelector("#novaContaForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post(`/contas?empresa_id=${empId}`, {
        codigo: container.querySelector("#contaCodigo").value,
        nome: container.querySelector("#contaNome").value,
        tipo: container.querySelector("#contaTipo").value,
        natureza: container.querySelector("#contaNatureza").value,
        codigo_referencial_rfb: container.querySelector("#contaRefRfb").value,
      });
      await refreshContext();
      showToast("Conta adicionada ao Plano de Contas!", "success");
      renderPlanoContasView(container);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelector("#novoProdutoForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post(`/produtos?empresa_id=${empId}`, {
        descricao: container.querySelector("#prodDesc").value,
        ncm: container.querySelector("#prodNcm").value,
        preco_sugerido_reais: Number(container.querySelector("#prodPreco").value),
        cst: container.querySelector("#prodCst").value,
        c_class_trib: container.querySelector("#prodCClass").value,
      });
      await refreshContext();
      showToast("Produto cadastrado!", "success");
      renderPlanoContasView(container);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
