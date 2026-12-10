export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatBRL(reais) {
  const num = Number(reais || 0);
  return num.toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatCentavosBRL(centavos) {
  return formatBRL(Number(centavos || 0) / 100);
}

export function formatDateBR(isoDate) {
  if (!isoDate) return "—";
  const parts = String(isoDate).slice(0, 10).split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function formatPercent(val) {
  const num = Number(val || 0);
  return `${num.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

export function regimeLabel(regime) {
  switch (regime) {
    case "SIMPLES_PURO":
      return "Simples Nacional (Puro)";
    case "SIMPLES_HIBRIDO":
      return "Simples Nacional (Híbrido)";
    case "REGULAR":
      return "Regime Regular (CBS/IBS)";
    default:
      return regime || "—";
  }
}

export function todayISO() {
  return new Date().toISOString().slice(0, 10);
}
