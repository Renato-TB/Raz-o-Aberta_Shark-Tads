import { api } from "./api.js";
import { escapeHtml } from "./formatters.js";

export const store = {
  empresaAtiva: null,
  empresas: [],
  contas: [],
  produtos: [],
  equacao: null,
  modoContador: localStorage.getItem("razao_modo_contador") === "true",
  modoBanca: false,
  theme: localStorage.getItem("razao_theme") || "light",
};

export function showToast(message, type = "info") {
  const region = document.getElementById("toastRegion");
  if (!region) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.innerHTML = escapeHtml(message);
  region.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

export function askConfirm(title, message, confirmText = "Confirmar") {
  return new Promise((resolve) => {
    const dialog = document.getElementById("confirmDialog");
    const titleEl = document.getElementById("confirmDialogTitle");
    const msgEl = document.getElementById("confirmDialogMessage");
    const btnOk = document.getElementById("confirmDialogOk");
    const btnCancel = document.getElementById("confirmDialogCancel");

    titleEl.textContent = title;
    msgEl.textContent = message;
    btnOk.textContent = confirmText;

    const cleanup = (result) => {
      btnOk.removeEventListener("click", onOk);
      btnCancel.removeEventListener("click", onCancel);
      dialog.close();
      resolve(result);
    };

    const onOk = () => cleanup(true);
    const onCancel = () => cleanup(false);

    btnOk.addEventListener("click", onOk);
    btnCancel.addEventListener("click", onCancel);
    dialog.showModal();
  });
}

export function renderTopbarEquation(eq) {
  const bar = document.getElementById("topbarEquation");
  if (!bar || !eq) return;
  store.equacao = eq;
  bar.className = `equation-bar ${eq.equilibrado ? "balanced" : "unbalanced"}`;
  const values = bar.querySelector(".eq-values");
  values.innerHTML = `Ativo ${escapeHtml(eq.ativo_formatado)} = Passivo ${escapeHtml(eq.passivo_formatado)} + PL ${escapeHtml(eq.pl_formatado)} · ${
    eq.integro ? "✓ Íntegro" : "✕ Violado"
  }`;
}

export async function refreshContext() {
  const [empData, sysData] = await Promise.all([
    api.get("/empresas"),
    api.get("/sistema/status"),
  ]);

  store.empresas = empData.empresas || [];
  store.empresaAtiva = empData.ativa || store.empresas[0] || null;
  store.modoBanca = Boolean(sysData.modo_banca);

  const empId = store.empresaAtiva?.id;
  if (empId) {
    const [contasData, prodsData, eqData] = await Promise.all([
      api.get(`/contas?empresa_id=${empId}`),
      api.get(`/produtos?empresa_id=${empId}`),
      api.get(`/relatorios/equacao?empresa_id=${empId}`),
    ]);
    store.contas = contasData.contas || [];
    store.produtos = prodsData.produtos || [];
    renderTopbarEquation(eqData);
  }

  // Atualiza selects e toggles globais
  const sel = document.getElementById("selectEmpresaAtiva");
  if (sel) {
    sel.innerHTML = store.empresas
      .map(
        (e) =>
          `<option value="${e.id}" ${
            e.id === store.empresaAtiva?.id ? "selected" : ""
          }>${escapeHtml(e.razao_social)}</option>`
      )
      .join("");
  }

  const toggleBanca = document.getElementById("toggleModoBanca");
  if (toggleBanca) toggleBanca.checked = store.modoBanca;

  const toggleContador = document.getElementById("toggleModoContador");
  if (toggleContador) toggleContador.checked = store.modoContador;

  const printNome = document.getElementById("printEmpresaNome");
  const printMeta = document.getElementById("printEmpresaMeta");
  if (printNome && store.empresaAtiva) {
    printNome.textContent = store.empresaAtiva.razao_social;
    printMeta.textContent = `CNPJ ${store.empresaAtiva.cnpj} · ${store.empresaAtiva.municipio}/${store.empresaAtiva.uf}`;
  }
}
