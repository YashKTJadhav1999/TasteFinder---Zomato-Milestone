// TasteFinder frontend for /api/options and /api/recommend (plain JS, no build step).
// All server and model text is inserted with textContent, never innerHTML,
// so names or explanations can't inject markup (edge cases P-57, U-07, V-36).

const $ = (id) => document.getElementById(id);
const form = $("prefs");
const results = $("results");
const submitBtn = $("submit");
const panel = $("prefs-panel");
const SVG_NS = "http://www.w3.org/2000/svg";

const QUICK_PREFS = ["Family-friendly", "Quick service", "Romantic", "Outdoor seating", "Pet-friendly"];
const EXAMPLES = [
  { icon: "bolt", label: "Cheap biryani in BTM", location: "BTM", budget: "low", cuisine: "Biryani" },
  { icon: "sparkle", label: "Date night in Indiranagar", location: "Indiranagar", budget: "high", extra: "Romantic" },
  { icon: "group", label: "Family dinner in Jayanagar", location: "Jayanagar", budget: "medium", extra: "Family-friendly" },
];

let options = null;
let inFlight = false;
let lastBody = null;

// ---------- small DOM helpers ----------

const rupees = (n) => "₹" + Number(n).toLocaleString("en-IN");
const fmt = (n) => Number(n).toLocaleString("en-IN");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function icon(name, cls = "icon") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", cls);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

function button(className, children, onClick, attrs = {}) {
  const b = el("button", className);
  b.type = "button";
  b.append(...[].concat(children).map((c) => (typeof c === "string" ? document.createTextNode(c) : c)));
  if (onClick) b.addEventListener("click", onClick);
  for (const [k, v] of Object.entries(attrs)) b.setAttribute(k, v);
  return b;
}

function ratingClass(r) {
  return r >= 4 ? "high" : r >= 3 ? "mid" : "low";
}

function bandFor(cost) {
  const b = options?.budgets.find((x) => cost >= x.min && (x.max == null || cost <= x.max));
  return b ? b.value[0].toUpperCase() + b.value.slice(1) : "";
}

function budgetName(value) {
  return value ? value[0].toUpperCase() + value.slice(1) : "";
}

function toast(kind, text) {
  const t = el("div", `toast ${kind}`);
  t.append(icon(kind === "error" ? "error" : kind === "warn" ? "warning" : "sparkle"), el("span", null, text));
  $("toasts").append(t);
  setTimeout(() => t.remove(), 5000);
}

// ---------- form setup ----------

async function loadOptions() {
  let res;
  try {
    res = await fetch("/api/options");
  } catch {
    renderError("Can't reach the server.", "Is `python -m src.api` running?", loadOptions);
    submitBtn.disabled = true;
    return;
  }
  const data = await res.json();
  if (!res.ok) {  // 503: catalog not built
    renderCatalogMissing(data.detail);
    submitBtn.disabled = true;
    return;
  }
  options = data;
  submitBtn.disabled = false;

  const loc = $("location");
  loc.replaceChildren(new Option(data.anywhere_label, ""));
  data.locations.forEach((l) => loc.append(new Option(l, l)));

  const budget = $("budget");
  budget.replaceChildren();
  data.budgets.forEach(({ value, label }) => {
    const wrap = el("label");
    const input = Object.assign(document.createElement("input"), { type: "radio", name: "budget", value });
    const face = el("span", "seg");
    const range = (label.match(/\((.*?)( for two)?\)/) || [])[1] || "";
    face.append(el("span", "label-md", budgetName(value)), el("span", "label-sm num", range));
    wrap.append(input, face);
    budget.append(wrap);
  });

  const cuisine = $("cuisine");
  cuisine.replaceChildren(new Option(data.all_cuisines_label, ""));  // "" = no cuisine filter
  data.cuisines.forEach((c) => cuisine.append(new Option(c, c)));

  $("limit-hint").textContent = `Between 1 and ${data.limits.max_results}`;
  const extra = $("additional_preferences");
  extra.maxLength = data.limits.max_preference_chars;
  $("char-max").textContent = data.limits.max_preference_chars;

  const chips = $("quick-chips");
  chips.replaceChildren(...QUICK_PREFS.map((p) =>
    button("chip", [icon("check", "icon sm"), p], () => toggleQuickPref(p), { "aria-pressed": "false", "data-pref": p })));

  resetForm();
  renderInitial();
}

function resetForm() {
  const d = options.defaults;
  $("location").value = "";
  form.querySelector(`input[name="budget"][value="${d.budget}"]`).checked = true;
  $("cuisine").value = d.cuisine;
  $("min_rating").value = d.min_rating;
  setLimit(d.limit);
  $("additional_preferences").value = "";
  clearErrors();
  syncRating();
  syncExtra();
}

function setLimit(n) {
  const max = options?.limits.max_results ?? 10;
  n = Math.min(max, Math.max(1, Number(n) || 1));
  $("limit").value = n;
  $("limit-out").textContent = n;
  $("limit-dec").disabled = n <= 1;
  $("limit-inc").disabled = n >= max;
}

function syncRating() {
  const input = $("min_rating");
  const v = Number(input.value);
  $("rating-out").textContent = v.toFixed(1);
  $("rating-badge").className = `rating-pill ${ratingClass(v)}`;
  input.style.setProperty("--fill", `${(v / Number(input.max)) * 100}%`);
}

function extraParts(text) {
  return text.split(",").map((s) => s.trim()).filter(Boolean);
}

function syncExtra() {
  const text = $("additional_preferences").value;
  $("char-count").textContent = text.length;
  const parts = extraParts(text).map((s) => s.toLowerCase());
  $("quick-chips").querySelectorAll(".chip").forEach((c) => {
    c.setAttribute("aria-pressed", String(parts.includes(c.dataset.pref.toLowerCase())));
  });
}

function toggleQuickPref(pref) {
  const area = $("additional_preferences");
  const parts = extraParts(area.value);
  const i = parts.findIndex((p) => p.toLowerCase() === pref.toLowerCase());
  if (i >= 0) parts.splice(i, 1);
  else parts.push(pref);
  const next = parts.join(", ");
  if (next.length > area.maxLength && area.maxLength > 0) {
    toast("warn", "That would go over the character limit.");
    return;
  }
  area.value = next;
  syncExtra();
}

function clearErrors() {
  form.querySelectorAll(".err").forEach((e) => (e.textContent = ""));
  form.querySelectorAll(".invalid").forEach((e) => e.classList.remove("invalid"));
}

function showFieldErrors(errors) {
  for (const [field, message] of Object.entries(errors)) {
    const slot = form.querySelector(`.err[data-for="${field}"]`);
    if (slot) {
      slot.textContent = message;
      slot.closest(".field")?.classList.add("invalid");
    }
  }
  expandPanel();
  renderInitial();
  toast("error", "Please fix the highlighted fields.");
}

function readForm() {
  return {
    location: $("location").value,
    budget: form.querySelector('input[name="budget"]:checked')?.value ?? null,
    cuisine: $("cuisine").value,
    min_rating: Number($("min_rating").value),
    limit: Number($("limit").value),
    additional_preferences: $("additional_preferences").value,
  };
}

function writeForm(body) {
  $("location").value = body.location;
  const b = form.querySelector(`input[name="budget"][value="${body.budget}"]`);
  if (b) b.checked = true;
  $("cuisine").value = body.cuisine;
  $("min_rating").value = body.min_rating;
  setLimit(body.limit);
  $("additional_preferences").value = body.additional_preferences;
  syncRating();
  syncExtra();
}

// ---------- mobile panel ----------

function collapsePanel(body) {
  const parts = [body.location || "Anywhere", budgetName(body.budget)];
  if (body.cuisine) parts.push(body.cuisine);
  parts.push(`${body.min_rating.toFixed(1)}★+`);
  $("summary-line").textContent = parts.join(" · ");
  $("summary-extra").textContent = body.additional_preferences || "No extra preferences";
  $("summary-bar").hidden = false;
  panel.classList.add("collapsed");
}

function expandPanel() {
  panel.classList.remove("collapsed");
  $("summary-bar").hidden = true;
}

// ---------- result states ----------

function renderInitial() {
  const card = el("div", "card state");
  const ic = el("span", "state-icon accent");
  ic.append(icon("sparkle", "icon lg"));
  const chips = el("div", "chips");
  EXAMPLES.forEach((ex) => chips.append(button("chip lg", [icon(ex.icon), ex.label], () => runExample(ex))));
  card.append(ic,
    el("h2", null, "Set your preferences and hit Get recommendations"),
    el("p", null, "Pick a Bangalore neighborhood, budget and vibe, or start with one of these popular cravings."),
    chips);
  results.replaceChildren(card);
}

function findOption(list, wanted) {
  if (!wanted) return "";
  const w = wanted.toLowerCase();
  return list.find((x) => x.toLowerCase() === w) || list.find((x) => x.toLowerCase().startsWith(w)) || "";
}

function runExample(ex) {
  if (!options) return;
  resetForm();
  writeForm({
    location: findOption(options.locations, ex.location),
    budget: ex.budget,
    cuisine: findOption(options.cuisines, ex.cuisine),
    min_rating: options.defaults.min_rating,
    limit: options.defaults.limit,
    additional_preferences: ex.extra || "",
  });
  form.requestSubmit();
}

function renderLoading() {
  const banner = el("div", "card skel-card");
  banner.append(el("div", "skel skel-line", null), el("div", "skel skel-line"), el("div", "skel skel-line"));
  banner.children[0].style.width = "20%";
  banner.children[2].style.width = "60%";
  const cards = Array.from({ length: 3 }, () => {
    const c = el("div", "card skel-card");
    const row = el("div", "skel-row");
    row.append(el("div", "skel skel-title"), el("div", "skel skel-pill"));
    const line = el("div", "skel skel-line");
    line.style.width = "30%";
    c.append(row, line, el("div", "skel skel-block"));
    return c;
  });
  const list = el("div", "list");
  list.append(...cards);
  results.replaceChildren(banner, list);
  results.setAttribute("aria-busy", "true");
}

function banner(kind, iconName, heading, ...children) {
  const b = el("div", `banner ${kind}`);
  const head = el("div", "banner-head");
  head.append(icon(iconName), el("span", "label-md", heading));
  b.append(head, ...children);
  return b;
}

function renderError(title, detail, retry) {
  const actions = el("div", "actions");
  if (retry) actions.append(button("btn-secondary", [icon("refresh"), "Retry"], retry));
  results.replaceChildren(banner("error", "error", "Error",
    el("p", "banner-title", title), el("p", "body-sm muted", detail), actions));
}

function renderCatalogMissing(detail) {
  results.replaceChildren(banner("info", "cloud-off", "Service unavailable",
    el("p", "banner-title", "Restaurant catalog is not ready yet."),
    el("p", "body-sm muted", detail || "Build it with: python -m src.preprocess"),
    (() => { const a = el("div", "actions"); a.append(button("btn-secondary", [icon("refresh"), "Retry"], loadOptions)); return a; })()));
}

function filterChips(body, removable) {
  const chips = el("div", "chips");
  const add = (label, onRemove) => {
    const c = el("span", "chip chip-input");
    c.append(el("span", null, label));
    if (removable && onRemove) {
      c.append(button("chip-x", icon("close"), onRemove, { "aria-label": `Remove ${label} filter` }));
    }
    chips.append(c);
  };
  add(body.location || options.anywhere_label, body.location ? () => rerun({ location: "" }) : null);
  add(budgetName(body.budget));
  if (body.cuisine) add(body.cuisine, () => rerun({ cuisine: "" }));
  if (body.min_rating > 0) add(`${body.min_rating.toFixed(1)}★+`, () => rerun({ min_rating: 0 }));
  chips.append(button("btn-text accent", "Edit", focusForm));
  return chips;
}

function rerun(patch) {
  if (!lastBody) return;
  writeForm({ ...lastBody, ...patch });
  form.requestSubmit();
}

function focusForm() {
  expandPanel();
  panel.scrollIntoView({ behavior: "smooth", block: "start" });
  $("location").focus({ preventScroll: true });
}

function renderEmpty(body, message) {
  const card = el("div", "card state");
  const ic = el("span", "state-icon");
  ic.append(icon("plate", "icon lg"));
  const chips = el("div", "chips");
  if (body.min_rating > 3) chips.append(button("chip lg", [icon("star"), "Lower minimum rating to 3.0"], () => rerun({ min_rating: 3 })));
  if (body.location) chips.append(button("chip lg", [icon("pin"), `Try ${options.anywhere_label}`], () => rerun({ location: "" })));
  if (body.cuisine) chips.append(button("chip lg", [icon("restaurant"), "Switch to All cuisines"], () => rerun({ cuisine: "" })));
  card.append(ic, el("h2", null, "No restaurants match these filters"),
    el("p", null, message || "Try loosening one of your constraints."), chips);

  const head = el("div", "results-head");
  head.append(el("h2", "num", "0 recommendations"), filterChips(body, true));
  results.replaceChildren(head, card);
}

function renderCard(r, i) {
  const card = $("card-tpl").content.firstElementChild.cloneNode(true);
  const top = i === 0;
  if (top) {
    card.classList.add("top");
    const pick = el("span", "pill top-pick");
    pick.append(icon("sparkle", "icon sm"), "Top pick");
    card.querySelector(".rec-badges").append(pick);
  }
  card.querySelector(".rank").textContent = `#${i + 1}`;
  card.querySelector(".name").textContent = r.name;
  card.querySelector(".loc span").textContent = r.location;
  card.setAttribute("aria-label", `${i + 1}. ${r.name}`);

  const rating = Number(r.rating);
  card.querySelector(".rating-pill").classList.add(ratingClass(rating));
  card.querySelector(".rating-val").textContent = rating.toFixed(1);
  const votes = card.querySelector(".votes");
  if (r.votes) votes.textContent = `${fmt(r.votes)} vote${r.votes === 1 ? "" : "s"}`;
  else votes.remove();

  const cuisines = (r.cuisine || "").split(",").map((s) => s.trim()).filter(Boolean);
  const chipBox = card.querySelector(".cuisines");
  cuisines.slice(0, 3).forEach((c) => chipBox.append(el("span", "chip", c)));
  if (cuisines.length > 3) {
    const more = el("span", "chip num", `+${cuisines.length - 3}`);
    more.title = cuisines.slice(3).join(", ");
    chipBox.append(more);
  }

  card.querySelector(".cost").textContent = `${rupees(r.estimated_cost_for_two)} for two`;
  const band = card.querySelector(".band");
  const bandName = bandFor(r.estimated_cost_for_two);
  if (bandName) band.textContent = bandName; else band.remove();
  const facts = card.querySelector(".rec-facts");
  const feature = (name, label) => { const f = el("span", "feature"); f.append(icon(name), label); facts.append(f); };
  if (r.online_order) feature("bag", "Online order");
  if (r.book_table) feature("calendar", "Table booking");

  const why = card.querySelector(".why-text");
  why.textContent = r.explanation;
  why.classList.add("clamp");
  return card;
}

function wireReadMore(container) {
  container.querySelectorAll(".rec-card").forEach((card) => {
    const text = card.querySelector(".why-text");
    const more = card.querySelector(".more");
    if (text.scrollHeight <= text.clientHeight + 1) { text.classList.remove("clamp"); return; }
    more.hidden = false;
    more.addEventListener("click", () => {
      const open = text.classList.toggle("clamp");
      more.textContent = open ? "Read more" : "Show less";
    });
  });
}

function renderResults(resp, body) {
  const n = resp.recommendations.length;
  const head = el("div", "results-head");
  head.append(el("h2", "num", `Top ${n} recommendation${n === 1 ? "" : "s"}`), filterChips(body, true));

  const meta = `Ranked ${n} of ${resp.candidate_count} candidates · ${fmt(resp.total_matches)} restaurant${resp.total_matches === 1 ? "" : "s"} matched your filters`;
  let top;
  if (resp.used_fallback) {
    top = banner("warn", "warning", "Fallback mode",
      el("p", null, resp.message || "AI ranking unavailable. Showing top matches by rating and popularity."),
      el("p", "body-sm muted num", meta));
  } else {
    const kids = [];
    if (resp.summary) kids.push(el("p", null, resp.summary));
    kids.push(el("p", "body-sm muted num", meta));
    top = banner("ai", "sparkle", "AI summary", ...kids);
  }

  const list = el("div", "list");
  resp.recommendations.forEach((r, i) => {
    const card = renderCard(r, i);
    card.style.animationDelay = `${i * 40}ms`;
    list.append(card);
  });
  results.replaceChildren(head, top, list);
  requestAnimationFrame(() => wireReadMore(list));
}

// ---------- submit ----------

function setBusy(busy) {
  inFlight = busy;
  submitBtn.disabled = busy;
  submitBtn.setAttribute("aria-busy", String(busy));
  submitBtn.querySelector(".btn-label").textContent = busy ? "Finding matches…" : "Get recommendations";
  if (!busy) results.removeAttribute("aria-busy");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (inFlight || !options) return;  // one request at a time (edge case U-02)
  clearErrors();
  const body = readForm();
  lastBody = body;

  setBusy(true);
  collapsePanel(body);
  renderLoading();
  if (window.innerWidth < 1024) results.scrollIntoView({ behavior: "smooth", block: "start" });
  try {
    const res = await fetch("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const resp = await res.json();
    if (res.status === 503) renderCatalogMissing(resp.detail);
    else if (!res.ok) renderError("Something went wrong. Please try again.",
      resp.detail && resp.detail !== "Something went wrong. Please try again." ? resp.detail
        : "Your preferences are preserved.", () => form.requestSubmit());
    else if (Object.keys(resp.errors || {}).length) showFieldErrors(resp.errors);
    else if (!resp.recommendations.length) renderEmpty(body, resp.message);
    else renderResults(resp, body);
  } catch {
    renderError("Something went wrong. Please try again.",
      "We couldn’t reach the recommendation service. Your preferences are preserved.", () => form.requestSubmit());
  } finally {
    setBusy(false);
  }
});

// ---------- control wiring ----------

$("min_rating").addEventListener("input", syncRating);
$("additional_preferences").addEventListener("input", syncExtra);
$("limit-dec").addEventListener("click", () => setLimit(Number($("limit").value) - 1));
$("limit-inc").addEventListener("click", () => setLimit(Number($("limit").value) + 1));
$("reset").addEventListener("click", () => { if (options) { resetForm(); renderInitial(); lastBody = null; } });
$("summary-edit").addEventListener("click", focusForm);
$("how-btn").addEventListener("click", (e) => {
  const p = $("how-panel");
  p.hidden = !p.hidden;
  e.currentTarget.setAttribute("aria-expanded", String(!p.hidden));
});

submitBtn.disabled = true;  // until options load
loadOptions();
