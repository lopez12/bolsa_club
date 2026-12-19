const $ = (selector) => document.querySelector(selector);
const modal = $("#modal");
let state = null;

const money = (value) => value == null ? "—" : new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN", maximumFractionDigits: 2 }).format(value);
const price = (value, currency) => value == null ? "—" : new Intl.NumberFormat("es-MX", { style: "currency", currency, maximumFractionDigits: 2 }).format(value);
const pct = (value) => value == null ? "—" : `${value > 0 ? "+" : ""}${value.toFixed(2)}%`;
const tone = (value) => value == null || value === 0 ? "neutral" : value > 0 ? "positive" : "negative";
const date = (value) => value ? new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "—";
const escapeHTML = (value) => String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const badgeClass = (category) => ({ "Gigantes": "gigantes", "Castigadas": "castigadas", "México": "mexico", "Benchmark": "benchmark" })[category] || "";

async function request(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function showModal(html) {
  $("#modal-content").innerHTML = html;
  if (!modal.open) modal.showModal();
}

function rankedEntries() {
  return [...state.entries].sort((a, b) => {
    if (a.return_pct == null && b.return_pct == null) return 0;
    if (a.return_pct == null) return 1;
    if (b.return_pct == null) return -1;
    return b.return_pct - a.return_pct;
  });
}

function render() {
  const entries = rankedEntries();
  let rank = 0;
  $("#ranking").innerHTML = entries.map((entry) => {
    const position = entry.return_pct == null ? "—" : String(++rank).padStart(2, "0");
    const stocks = entry.stocks.filter((stock) => stock.return_pct != null).sort((a, b) => b.return_pct - a.return_pct);
    const sub = entry.pending ? (entry.benchmark ? "Esperando inicio de temporada" : "Pendiente de asignar presupuesto") : stocks.length && !entry.benchmark ? `↑ ${stocks[0].ticker} · ↓ ${stocks[stocks.length - 1].ticker}` : entry.benchmark ? "EL PUNTO DE REFERENCIA" : "Precios no disponibles";
    return `<button class="ranking-row" data-name="${escapeHTML(entry.name)}" aria-label="Ver portafolio de ${escapeHTML(entry.name)}">
      <span class="rank ${position === "01" ? "first" : ""}">${position}</span>
      <span class="avatar ${entry.benchmark ? "benchmark" : entry.name.toLowerCase()}">${entry.benchmark ? "S&P" : escapeHTML(entry.name[0])}</span>
      <span><span class="person-name">${escapeHTML(entry.name)}</span><span class="person-sub" style="display:block">${escapeHTML(sub)}</span></span>
      <span class="value">${money(entry.value)}<span class="value-label">${entry.value == null ? "Sin valuación" : `${money(entry.value - 100000)} MXN`}</span></span>
      <span class="return ${tone(entry.return_pct)}">${pct(entry.return_pct)}</span><span class="chevron">›</span></button>`;
  }).join("");
  $("#ranking").querySelectorAll("[data-name]").forEach((button) => button.addEventListener("click", () => showDetails(button.dataset.name)));
  const valued = entries.filter((entry) => entry.return_pct != null);
  const max = Math.max(1, ...valued.map((entry) => Math.abs(entry.return_pct)));
  $("#chart").innerHTML = valued.length ? valued.map((entry) => {
    const width = Math.abs(entry.return_pct) / max * 50;
    const left = entry.return_pct < 0 ? 50 - width : 50;
    return `<div class="bar-row"><span>${escapeHTML(entry.name)}</span><span class="bar-track"><span class="bar-fill ${tone(entry.return_pct)}" style="left:${left}%;width:${width}%"></span></span><span class="bar-value ${tone(entry.return_pct)}">${pct(entry.return_pct)}</span></div>`;
  }).join("") : `<div class="empty small">La carrera comienza cuando se confirme el primer portafolio.</div>`;
  $("#update-label").textContent = state.ended ? "TEMPORADA FINALIZADA" : state.updated_at ? `ACTUALIZADO ${date(state.updated_at).toUpperCase()}` : "ESPERANDO EL ARRANQUE";
  $("#notice").hidden = !state.quote_error;
  $("#notice").textContent = state.quote_error || "";
}

async function refresh() {
  try {
    state = await request("data/state.json");
    render();
  } catch (error) {
    $("#notice").hidden = false;
    $("#notice").textContent = `No se pudo cargar el tablero: ${error.message}`;
    $("#ranking").innerHTML = '<div class="loading">No se pudo cargar la competencia. Actualiza la página para reintentar.</div>';
  }
}

function showDetails(name) {
  const entry = state.entries.find((item) => item.name === name);
  if (!entry) return;
  const subtitle = entry.pending ? (entry.benchmark ? "El benchmark se activa cuando se confirma el primer portafolio." : "Pendiente de asignar presupuesto") : entry.benchmark ? "Referencia de mercado · 100% en VOO" : entry.rebalance_at ? `Cambio usado el ${date(entry.rebalance_at)}` : "1 cambio disponible";
  const stocks = entry.stocks.map((stock) => `<div class="stock-row">
    <div><strong>${escapeHTML(stock.ticker)}</strong><small>${escapeHTML(stock.company)}</small><small><span class="badge ${badgeClass(stock.category)}">${escapeHTML(stock.category)}</span></small></div>
    <div class="stock-metric">${stock.allocation == null ? "—" : `${stock.allocation}% · ${money(stock.amount)}`}<small>${stock.entry_price == null ? "Sin asignar" : `Entrada: ${price(stock.entry_price, stock.currency)}<br>${date(stock.entry_at)}`}</small></div>
    <div class="stock-metric ${tone(stock.return_pct)}">${pct(stock.return_pct)}<small>Actual: ${price(stock.price, stock.currency)}${stock.price_at ? `<br>${date(stock.price_at)}` : ""}</small></div>
  </div>`).join("");
  showModal(`<div class="eyebrow"><span class="spark">✳</span> PORTAFOLIO ${entry.benchmark ? "DE REFERENCIA" : "DEL JUGADOR"}</div><h2 class="modal-title" id="modal-title">${escapeHTML(entry.name)}<span class="period">.</span></h2><p class="modal-desc">${escapeHTML(subtitle)}</p>
    ${!entry.pending ? `<div class="detail-summary"><div><small>VALOR ACTUAL</small><strong>${money(entry.value)}</strong></div><div><small>RENDIMIENTO TOTAL</small><strong class="${tone(entry.return_pct)}">${pct(entry.return_pct)}</strong></div><div><small>GANANCIA / PÉRDIDA</small><strong class="${tone(entry.return_pct)}">${entry.value == null ? "—" : money(entry.value - 100000)}</strong></div></div>` : ""}
    <div class="stock-list">${stocks}</div>
    <p class="allocation-help">${entry.pending ? "Las categorías y acciones fueron definidas en el draft." : "Entrada y rendimiento individual corresponden a la asignación vigente. Los montos son la base al inicio de esa asignación; los precios se muestran en su moneda original."}</p>
    <div class="modal-actions">${!entry.benchmark && !state.ended && !entry.rebalance_at ? `<button class="button button-primary" id="edit-allocation">${entry.pending ? "Crear asignación" : "Preparar cambio"} ↗</button>` : ""}</div>`);
  const edit = $("#edit-allocation");
  if (edit) edit.addEventListener("click", () => showAllocation(entry));
}

function showPlayerSelection() {
  if (!state) return;
  showModal(`<div class="eyebrow"><span class="spark">✳</span> CREA TU JUGADA</div><h2 class="modal-title" id="modal-title">Tu estrategia comienza aquí<span class="period">.</span></h2><p class="modal-desc">Elige tu nombre, prepara tu distribución y envía el archivo descargado al administrador. No necesitas una cuenta.</p>
    <form id="player-form"><label class="field">PARTICIPANTE<select name="name" required><option value="">Selecciona tu nombre</option>${["Sari", "Arturo", "Diego", "Beto"].map((name) => `<option>${name}</option>`).join("")}</select></label>
    <div class="modal-actions"><button class="button button-primary" type="submit">Ver mi portafolio ↗</button></div></form>`);
  $("#player-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    showDetails(form.get("name"));
  });
}

function showAllocation(entry) {
  const isInitial = entry.pending;
  const base = isInitial ? 100000 : entry.value;
  showModal(`<div class="eyebrow"><span class="spark">✳</span> ${isInitial ? "PRIMERA ASIGNACIÓN" : "TU ÚNICO CAMBIO"}</div><h2 class="modal-title" id="modal-title">${isInitial ? "Arma tu estrategia" : "Una nueva estrategia"}<span class="period">.</span></h2><p class="modal-desc">${isInitial ? "Reparte $100,000 MXN virtuales entre tus ocho acciones." : "Redistribuye tu portafolio. Este cambio solo se puede hacer una vez."} Cada acción debe tener entre 5% y 30%.</p>
    <form id="allocation-form"><div class="stock-list">${entry.stocks.map((stock) => `<label class="allocation-row"><span><strong>${escapeHTML(stock.ticker)}</strong><small style="display:block;color:#8da094;margin-top:4px">${escapeHTML(stock.category)} · ${escapeHTML(stock.company)}</small></span><span><input type="number" inputmode="decimal" min="5" max="30" step="0.01" value="${stock.allocation ?? 12.5}" data-ticker="${escapeHTML(stock.ticker)}" aria-label="Porcentaje de ${escapeHTML(stock.ticker)}" required></span><span class="amount">—</span></label>`).join("")}</div>
    <div class="allocation-total"><span>TOTAL ASIGNADO</span><span id="allocation-total">—</span></div><p class="allocation-help">${isInitial ? "Debes asignar exactamente $100,000 MXN." : "Los montos son estimados: se calcularán con los precios al procesar el archivo."} Descargar el archivo no aplica el cambio. Envíalo al administrador para que lo suba al repositorio.</p><p class="form-error" id="form-error" role="alert"></p><div class="modal-actions"><button class="button button-primary" type="submit" id="save-allocation">Descargar archivo ↗</button></div></form>`);
  const form = $("#allocation-form");
  const inputs = [...form.querySelectorAll("input")];
  const update = () => {
    let total = 0;
    let valid = true;
    inputs.forEach((input) => {
      const value = Number(input.value);
      if (!input.value || !input.validity.valid) valid = false;
      total += Math.round(value * 100);
      input.closest(".allocation-row").querySelector(".amount").textContent = base == null ? "—" : money(base * value / 100);
    });
    $("#allocation-total").textContent = `${(total / 100).toFixed(2)}%`;
    $("#allocation-total").className = total === 10000 && valid ? "positive" : "negative";
    $("#save-allocation").disabled = total !== 10000 || !valid;
  };
  inputs.forEach((input) => input.addEventListener("input", update));
  update();
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const kind = isInitial ? "initial" : "rebalance";
    const data = { version: 1, participant: entry.name, kind, allocations: Object.fromEntries(inputs.map((input) => [input.dataset.ticker, input.value])) };
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${entry.name}-${kind}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showModal(`<div class="eyebrow"><span class="spark">✳</span> ARCHIVO LISTO</div><h2 class="modal-title" id="modal-title">Tu estrategia está lista<span class="period">.</span></h2><p class="modal-desc">Envía <strong>${escapeHTML(link.download)}</strong> al administrador o abre un PR en el <a href="https://github.com/lopez12/dinamica_acciones" target="_blank" rel="noopener noreferrer">repositorio de GitHub ↗</a>, colocando el archivo en <strong>submissions</strong> sin cambiar su nombre. La distribución solo se aplicará cuando el archivo llegue a la rama principal y se procese correctamente; entonces se fijarán los precios disponibles.</p><div class="modal-actions"><button class="button button-primary" id="back-to-portfolio">Volver al portafolio ↗</button></div>`);
    $("#back-to-portfolio").addEventListener("click", () => showDetails(entry.name));
  });
}

$("#account-button").addEventListener("click", showPlayerSelection);
$("#close-modal").addEventListener("click", () => modal.close());
modal.addEventListener("click", (event) => { if (event.target === modal) modal.close(); });
$("#rules-button").addEventListener("click", () => showModal(`<div class="eyebrow"><span class="spark">✳</span> CÓMO SE JUEGA</div><h2 class="modal-title" id="modal-title">Las reglas del juego<span class="period">.</span></h2><ul class="rules-list"><li>Cada jugador recibe $100,000 MXN virtuales y ocho acciones del draft.</li><li>Asigna entre 5% y 30% a cada acción; el total debe ser exactamente 100%.</li><li>Envía el archivo al administrador. Los precios se fijan al procesarlo en GitHub; VOO arranca con el primer jugador.</li><li>Hay un único rebalanceo por jugador. El nuevo reparto parte del valor actual, sin reiniciar el rendimiento.</li><li>El rendimiento de cada acción se mide en su moneda original y se aplica directamente al monto virtual en MXN. No incluye dividendos ni tipo de cambio.</li><li>La temporada dura 365 días desde el inicio de VOO.</li></ul>`));

refresh();
setInterval(refresh, 15 * 60 * 1000);
