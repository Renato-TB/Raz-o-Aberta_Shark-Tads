import { api } from "./api.js";
import { refreshContext, showToast, store } from "./state.js";
import { renderBalancoView } from "./views/balanco.js";
import { renderDashboardView } from "./views/dashboard.js";
import { renderDiarioView } from "./views/diario.js";
import { renderDreView } from "./views/dre.js";
import { renderFatosView } from "./views/fatos.js";
import { renderPlanoContasView } from "./views/plano_contas.js";
import { renderRadarView } from "./views/radar.js";
import { renderRazaoView } from "./views/razao.js";
import { renderSistemaView } from "./views/sistema.js";

const ROUTES = {
  painel: renderDashboardView,
  fatos: renderFatosView,
  radar: renderRadarView,
  diario: renderDiarioView,
  razao: renderRazaoView,
  balanco: renderBalancoView,
  dre: renderDreView,
  "plano-contas": renderPlanoContasView,
  sistema: renderSistemaView,
};

function getRoute() {
  const hash = (window.location.hash || "#painel").replace(/^#/, "");
  return ROUTES[hash] ? hash : "painel";
}

export async function renderCurrentRoute() {
  const route = getRoute();
  const container = document.getElementById("appView");

  document.querySelectorAll(".nav-link").forEach((link) => {
    link.classList.toggle("active", link.dataset.route === route);
  });

  // Fecha sidebar mobile após navegar
  document.getElementById("sidebar")?.classList.remove("open");

  container.innerHTML = `<div class="card">Carregando...</div>`;
  try {
    await ROUTES[route](container);
  } catch (err) {
    container.innerHTML = `<div class="callout callout-loss"><strong>Erro ao carregar tela:</strong> ${err.message}</div>`;
  }
}

function applyTheme(theme) {
  store.theme = theme;
  localStorage.setItem("razao_theme", theme);
  document.documentElement.setAttribute("data-theme", theme);
}

function bindGlobalControls() {
  document.getElementById("btnToggleSidebar")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });

  document.getElementById("btnToggleTheme")?.addEventListener("click", () => {
    applyTheme(store.theme === "dark" ? "light" : "dark");
  });

  document.getElementById("toggleModoContador")?.addEventListener("change", (e) => {
    store.modoContador = Boolean(e.target.checked);
    localStorage.setItem("razao_modo_contador", String(store.modoContador));
    showToast(
      store.modoContador
        ? "Modo Contador ativado: partidas D/C e códigos RFB visíveis."
        : "Modo Comerciante ativado: linguagem simplificada.",
      "info"
    );
    renderCurrentRoute();
  });

  document.getElementById("toggleModoBanca")?.addEventListener("change", async (e) => {
    const ativo = Boolean(e.target.checked);
    try {
      await api.post("/sistema/modo-banca", { ativo });
      store.modoBanca = ativo;
      showToast(
        ativo
          ? "Modo Banca Offline ativado: consultas leem apenas o cache SQLite local."
          : "Modo Online ativado: APIs públicas e calculadoras externas habilitadas.",
        ativo ? "warn" : "success"
      );
      renderCurrentRoute();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("selectEmpresaAtiva")?.addEventListener("change", async (e) => {
    const id = Number(e.target.value);
    if (!id) return;
    try {
      await api.post(`/empresas/${id}/ativar`, {});
      await refreshContext();
      showToast(`Empresa ativa alterada para ${store.empresaAtiva.razao_social}.`, "success");
      renderCurrentRoute();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Login modal
  const loginDialog = document.getElementById("loginDialog");
  document.getElementById("btnOpenLogin")?.addEventListener("click", async () => {
    const statusEl = document.getElementById("loginStatusMsg");
    try {
      const me = await api.get("/auth/me");
      statusEl.textContent = me.autenticado
        ? `Conectado como ${me.usuario.nome} (${me.usuario.email}).`
        : "Nenhuma sessão autenticada ativa (uso local liberado).";
    } catch {
      statusEl.textContent = "";
    }
    loginDialog.showModal();
  });

  document.getElementById("btnCloseLogin")?.addEventListener("click", () => loginDialog.close());

  document.getElementById("btnLogout")?.addEventListener("click", () => {
    localStorage.removeItem("razao_token");
    showToast("Sessão encerrada.", "info");
    loginDialog.close();
  });

  document.getElementById("loginForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = document.getElementById("loginEmail").value;
    const senha = document.getElementById("loginSenha").value;
    try {
      const res = await api.post("/auth/login", { email, senha });
      localStorage.setItem("razao_token", res.token);
      showToast(`Bem-vinda, ${res.usuario.nome}!`, "success");
      loginDialog.close();
    } catch (err) {
      document.getElementById("loginStatusMsg").textContent = err.message;
      showToast(err.message, "error");
    }
  });
}

async function init() {
  applyTheme(store.theme);
  bindGlobalControls();
  window.addEventListener("hashchange", renderCurrentRoute);
  await refreshContext();
  await renderCurrentRoute();
}

init();
