"use strict";

const $ = (selector) => document.querySelector(selector);
const types = {D: "Decisions", R: "Results", F: "Findings", Q: "Questions", N: "Notes"};
const singular = {D: "Decision", R: "Result", F: "Finding", Q: "Question", N: "Note"};
const numberFormatter = new Intl.NumberFormat();
const state = {data: null, project: null, memory: "", type: "", view: "overview", archived: false, query: "", hits: null, conversations: null, picked: new Set()};
let searchRequest = 0;
let snapshotRequest = 0;
let searchTimer;
let detailText = "";
let detailTrigger;

// Every saved string goes through textContent. Markdown stays text, never HTML.
function el(tag, className = "", text = null) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== null) node.textContent = String(text);
  return node;
}
const outlines = {
  moon: "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  codex: "M3 8Q3 3 8 3h8q5 0 5 5v8q0 5-5 5H8q-5 0-5-5Zm4 0 4 4-4 4m6 0h4",
  claude: "M12 2v20M2 12h20M7 3.34l10 17.32M3.34 7l17.32 10M3.34 17 20.66 7M7 20.66 17 3.34",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  refresh: "M20 10a8 8 0 1 0-1 7M20 4v6h-6",
  home: "m3 10 9-8 9 8v11h-7v-7h-4v7H3Z",
  stack: "m3 7 9-5 9 5-9 5Zm0 5 9 5 9-5M3 17l9 5 9-5",
  decision: "M6 5v11q0 3 3 3h8M6 15q0-9 8-9h4m-3-3 3 3-3 3m0 7 3 3-3 3",
  result: "M3 5v15h18M6 14l5-5 4 3 6-7m-5 0h5v5",
  question: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3h.01",
  chat: "M4 4h16v13H9l-5 4Z M8 9h8m-8 4h5",
  arrow: "M5 19 19 5M6 5h13v13",
  close: "m6 6 12 12M18 6 6 18",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l4 2",
  alert: "M12 3 2 21h20ZM12 10v4m0 3h.01",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", outlines[name]);
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(node => node.replaceChildren(icon(node.dataset.icon)));

function setTheme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("#theme").setAttribute("aria-pressed", String(dark));
  $("#theme").title = dark ? "Switch to light mode" : "Switch to dark mode";
  $("#theme").replaceChildren(icon(dark ? "sun" : "moon"));
  $("meta[name=theme-color]").content = dark ? "#101e19" : "#f7f9f5";
}
let preferredTheme;
try { preferredTheme = localStorage.getItem("ellie-theme"); } catch { /* Storage disabled */ }
setTheme(preferredTheme === "dark");
$("#theme").addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme !== "dark");
  try { localStorage.setItem("ellie-theme", document.documentElement.dataset.theme); } catch { /* Session only */ }
});

function button(text, className, onClick) {
  const node = el("button", className, text);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}
const relative = new Intl.RelativeTimeFormat(undefined, {numeric: "auto"});
function timeLabel(value, fallback = "") {
  const node = el("time", "", value || fallback);
  if (!value) return node;
  const dayOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
  const date = new Date(dayOnly ? value + "T00:00:00" : value);
  if (Number.isNaN(date.getTime())) return node;
  node.dateTime = dayOnly ? value : date.toISOString();
  node.title = dayOnly ? value : date.toLocaleString();
  const seconds = (date.getTime() - Date.now()) / 1000;
  if (!dayOnly && Math.abs(seconds) < 3600) {
    node.textContent = Math.abs(seconds) < 60 ? relative.format(0, "second")
      : relative.format(Math.trunc(seconds / 60), "minute");
  } else if (!dayOnly && Math.abs(seconds) < 86400) {
    node.textContent = relative.format(Math.trunc(seconds / 3600), "hour");
  } else {
    const day = d => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
    node.textContent = relative.format((day(date) - day(new Date())) / 86400000, "day");
  }
  node.setAttribute("aria-label", node.textContent + ", " + node.title);
  return node;
}
function memories() { return state.data?.project?.memories || []; }
function items() { return memories().flatMap(memory => memory.items); }
function visibleItems(ignoreType = false) {
  let result = items().filter(item => (state.archived || !item.archived) && (!state.memory || item.memory === state.memory));
  if (state.query) {
    const ranks = new Map((state.hits || []).map((hit, rank) => [hit.id, rank]));
    result = result.filter(item => ranks.has(item.id)).sort((a, b) => ranks.get(a.id) - ranks.get(b.id));
  } else {
    result.sort((a, b) => (b.fields.date || "").localeCompare(a.fields.date || "") || Number(b.id.slice(1)) - Number(a.id.slice(1)));
  }
  return ignoreType ? result : result.filter(item => !state.type || item.type === state.type);
}
async function api(path, params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (Array.isArray(value)) value.forEach(item => query.append(key, item));
    else query.set(key, value);
  });
  const response = await fetch(path + "?" + query);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not read memory");
  return data;
}
function showError(error) {
  $("#error").textContent = error.message;
  $("#error").hidden = false;
}
async function refresh(project = state.project) {
  const request = ++snapshotRequest;
  $("#refresh").disabled = true;
  $("#refresh").setAttribute("aria-busy", "true");
  try {
    const switching = project !== state.project;
    const scope = !switching && state.conversations !== null ? {scope: "selected", conversation: state.conversations} : {};
    const data = await api("/api/snapshot", {...(project ? {project} : {}), ...scope});
    if (request !== snapshotRequest) return;
    const changed = state.project !== data.project?.id;
    state.data = data;
    state.project = data.project?.id || null;
    if (changed) {
      state.memory = ""; state.query = ""; state.type = ""; state.hits = null;
      state.conversations = null; state.picked = new Set();
      $("#search").value = "";
      searchRequest++;
    }
    $("#error").hidden = true;
    render();
    if (state.query) await search();
  } catch (error) { if (request === snapshotRequest) showError(error); }
  finally {
    if (request === snapshotRequest) {
      $("#refresh").disabled = false;
      $("#refresh").removeAttribute("aria-busy");
      $("#loading").hidden = true;
    }
  }
}
async function search() {
  const request = ++searchRequest;
  const query = state.query;
  if (!query || !state.project) { state.hits = null; renderContent(); return; }
  $("#result-count").textContent = "Searching…";
  try {
    const scope = state.conversations !== null ? {scope: "selected", conversation: state.conversations} : {};
    const data = await api("/api/search", {project: state.project, q: query, ...scope});
    if (request !== searchRequest) return;
    state.hits = data.items;
    $("#error").hidden = true;
    renderContent();
  } catch (error) { if (request === searchRequest) showError(error); }
}
function renderProjects() {
  const data = state.data;
  if (!data) return;
  $("#project-count").textContent = numberFormatter.format(data.projects.length);
  const query = $("#project-search").value.trim().toLocaleLowerCase();
  const projects = data.projects.filter(project => (project.name + " " + project.id).toLocaleLowerCase().includes(query));
  $("#project-empty").hidden = projects.length > 0 || !query;
  $("#projects").replaceChildren(...projects.map(project => {
    const node = button("", "project-button" + (project.id === state.project ? " active" : ""), () => refresh(project.id));
    node.setAttribute("aria-current", project.id === state.project ? "page" : "false");
    node.title = project.id;
    const words = project.name.split(/[._ -]+/).filter(Boolean);
    const initials = words.slice(0, 2).map(word => Array.from(word)[0]).join("").toUpperCase();
    const avatar = el("span", "project-icon", initials || "•");
    avatar.setAttribute("aria-hidden", "true");
    let hue = 0;
    for (const char of project.id) hue = (hue * 31 + char.codePointAt(0)) % 5;
    avatar.dataset.hue = hue;
    node.append(avatar);
    const copy = el("span", "project-copy");
    copy.append(el("span", "project-name", project.name), el("span", "project-sub", project.id.split("/").slice(0, -1).join("/")));
    node.append(copy, el("span", "project-total", numberFormatter.format(project.items)));
    return node;
  }));
}
function render() {
  const data = state.data;
  renderProjects();
  const active = data.projects.find(project => project.id === state.project);
  $("#project-title").textContent = active?.name || "Your projects, remembered.";
  $("#project-path").textContent = active?.id || "A home for what you learned along the way.";
  document.title = active ? active.name + " · Ellie" : "Ellie · Project memory";
  $("#empty").hidden = !!active;
  $("#workspace").hidden = !active;
  if (!active) return;
  const all = items().filter(item => state.archived || !item.archived);
  const selection = state.conversations === null ? "all conversations" : state.conversations.length ? "selected conversations" : "no past conversations selected";
  $("#stats-scope").textContent = "Project totals · " + active.name + " · " + selection + (state.archived ? " · including archived workstreams" : " · active workstreams");
  $("#stats-empty").hidden = all.length > 0;
  const health = data.project.capture_health || {};
  $("#stats-empty").textContent = state.conversations !== null
    ? "No saved items in this conversation selection. The counts follow your selected context."
    : active.items && !state.archived
      ? "This project's saved items are in archived workstreams. Enable Archived to include them."
      : "No items have been saved for this project yet. A registered project can exist before its first memory save."
        + (health.failed ? " Capture has failed jobs; check the capture status below." : health.pending ? " Capture is queued or running; counts update after items are saved." : "");
  const cards = [["Saved items", all.length, "Pieces of useful context", "stack"],
    ["Decisions made", all.filter(item => item.type === "D" && item.fields.status === "active").length, "The reasoning behind the work", "decision"],
    ["Lessons from attempts", all.filter(item => item.type === "R").length, "What worked. What didn’t.", "result"],
    ["Open questions", all.filter(item => item.type === "Q" && item.fields.status === "open").length, "Things still to figure out", "question"]];
  $("#stats").replaceChildren(...cards.map(([label, count, subtitle, symbol]) => {
    const node = el("div", "stat"), top = el("div", "stat-top", label);
    const badge = el("span", "stat-symbol");
    badge.append(icon(symbol));
    top.append(badge);
    const formatted = numberFormatter.format(count);
    const length = formatted.length;
    const number = el("div", "stat-number" + (length >= 12 ? " long-count" : length >= 7 ? " wide-count" : ""), formatted);
    node.append(top, number, el("div", "stat-sub", subtitle));
    return node;
  }));
  const available = memories().filter(memory => state.archived || !memory.archived);
  if (!available.some(memory => memory.name === state.memory)) state.memory = "";
  $("#memory-filter").replaceChildren(...[["", "All workstreams"], ...available.map(memory => [memory.name, memory.name === "project" ? "Shared project memory" : memory.name + (memory.archived ? " (archived)" : "")])].map(([value, label]) => {
    const option = el("option", "", label); option.value = value; return option;
  }));
  $("#memory-filter").value = state.memory;
  $("#saved-note").replaceChildren(icon("refresh"), " Refreshes every 15s");
  renderHealth();
  renderScope();
  renderContent();
}
function renderContent() {
  if (!state.data?.project) return;
  const timeline = state.view === "timeline";
  const conversations = state.view === "conversations";
  document.querySelectorAll("[data-view]").forEach(node => {
    const active = node.dataset.view === state.view;
    node.setAttribute("aria-selected", String(active));
    node.tabIndex = active ? 0 : -1;
  });
  const panel = $("#view-panel");
  if (panel.getAttribute("aria-labelledby") !== "view-" + state.view) {
    panel.setAttribute("aria-labelledby", "view-" + state.view);
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      panel.animate([{opacity: .55, transform: "translateY(4px)"}, {opacity: 1, transform: "none"}], {duration: 160});
    }
  }
  $("#filters").hidden = timeline || conversations;
  $("#items").hidden = timeline || conversations;
  $("#activity").hidden = !timeline;
  $("#conversation-list").hidden = !conversations;
  $("#conversation-controls").hidden = !conversations;
  $("#search").disabled = timeline || conversations;
  $("#search").placeholder = timeline || conversations ? "Switch to a memory view to search…" : "Search what you know…";
  const available = visibleItems(true);
  $("#filters").replaceChildren(...[["", "All types"], ...Object.entries(types)].map(([type, label]) => {
    const count = available.filter(item => !type || item.type === type).length;
    const node = button("", "filter" + (state.type === type ? " active" : ""), () => {state.type = type; renderContent();});
    node.setAttribute("aria-pressed", String(state.type === type));
    node.append(el("span", "", label), el("span", "filter-count", count));
    return node;
  }));
  renderContext();
  if (conversations) { renderConversations(); return; }
  if (timeline) { renderActivity(); return; }
  const filtered = visibleItems();
  const shown = state.view === "overview" && !state.query ? filtered.slice(0, 12) : filtered;
  $("#list-title").textContent = state.query ? "Search results" : state.view === "overview" ? "Recently remembered" : "Your memory library";
  $("#result-count").textContent = shown.length === filtered.length ? filtered.length + " items" : shown.length + " of " + filtered.length + " items";
  $("#items").replaceChildren(...shown.map(itemCard));
  $("#no-results").textContent = "No matching memories. Try another search or filter.";
  $("#no-results").hidden = filtered.length > 0;
}
function renderContext() {
  const node = $("#context");
  node.hidden = state.view !== "overview" || !!state.query;
  $("#context-heading").hidden = node.hidden;
  if (node.hidden) return;
  const active = memories().filter(memory => !memory.archived && memory.name !== "project");
  const memory = memories().find(memory => memory.name === state.memory) || active.sort((a,b) => (b.meta.updated || "").localeCompare(a.meta.updated || ""))[0] || memories()[0];
  if (!memory) { node.replaceChildren(); $("#context-heading").hidden = true; return; }
  $("#context-memory").textContent = memory.name === "project" ? "Shared project memory" : memory.name;
  const sections = memory.name === "project" ? ["Overview", "Conventions", "Next steps"] : ["Goal", "Current state", "Next steps"];
  node.replaceChildren(...sections.map(title => {
    const card = el("article", "context-card");
    card.append(el("p", "eyebrow", title.toUpperCase()),
      el("p", "context-text", memory.sections[title]?.trim() || "Nothing saved here yet."),
      button("View full memory →", "", () => openMemory(memory)));
    return card;
  }));
}
function itemCard(item) {
  const node = button("", "item-card", () => openItem(item));
  node.dataset.kind = item.type;
  node.setAttribute("aria-label", singular[item.type] + ": " + item.title);
  const top = el("div", "card-top");
  top.append(el("span", "type-badge type-" + item.type, singular[item.type].toUpperCase()), el("span", "item-id", item.id + " ↗"));
  const fields = item.fields;
  const excerpt = fields.why || fields.detail || fields.what || fields.answer || item.body.trim() || "Open to explore this memory.";
  const foot = el("div", "card-footer");
  const source = (item.conversations || []).map(id => id.slice(0, 8)).join(", ");
  const attribution = el("span", "memory-name", item.memory);
  if (fields.date) attribution.append(" · ", timeLabel(fields.date));
  attribution.append(source ? " · chat " + source : " · source unknown");
  foot.append(attribution);
  const status = fields.status || fields.outcome || (item.archived ? "archived" : "saved");
  const statusClass = ["failed", "open", "partial"].includes(status) ? " " + status : "";
  foot.append(el("span", "item-status" + statusClass, status));
  node.append(top, el("h3", "", item.title), el("p", "item-excerpt", excerpt), foot);
  return node;
}
function renderActivity() {
  const rows = [];
  memories().filter(memory => (state.archived || !memory.archived) && (!state.memory || state.memory === memory.name)).forEach(memory => {
    (memory.sections.Log || "").split("\n").filter(line => line.trim()).forEach(line => rows.push({date: (line.match(/\d{4}-\d{2}-\d{2}[^ ]*/) || [""])[0], title: line.replace(/^-\s*/, ""), body: memory.name, symbol: "clock"}));
  });
  const captured = new Set();
  const records = [...state.data.project.pending.map(record => ({...record, pending: true})), ...state.data.project.sessions];
  records.forEach(record => {
    const key = record.id;
    if (captured.has(key) || (state.memory && !(record.memories || []).includes(state.memory))) return;
    captured.add(key);
    rows.push({date: record.ended || record.started || "", title: (record.agent || "Agent") + " · " + (record.capture || (record.pending ? "pending" : "saved")), body: [record.id, (record.memories || []).join(", "), record.error || ""].filter(Boolean).join("\n"), symbol: record.capture === "failed" ? "alert" : "arrow"});
  });
  rows.sort((a,b) => b.date.localeCompare(a.date));
  const list = el("ol", "timeline-list");
  rows.forEach(row => {
    const node = el("li", "timeline-row"), body = el("div", "timeline-body");
    body.append(el("h3", "", row.title), el("p", "", row.body));
    const marker = el("span", "timeline-symbol");
    marker.append(icon(row.symbol));
    const when = timeLabel(row.date);
    when.className = "timeline-meta";
    node.append(marker, body, when);
    list.append(node);
  });
  (state.data.project.warnings || []).forEach(warning => list.append(el("li", "error", warning)));
  $("#activity").replaceChildren(list);
  $("#list-title").textContent = "The trail so far";
  $("#result-count").textContent = rows.length + " events";
  $("#no-results").hidden = rows.length > 0;
  if (!rows.length) $("#no-results").textContent = "No activity saved yet. Logs and capture records will appear here.";
}
function openDetail(title, label, raw, content) {
  detailTrigger = document.activeElement;
  detailText = raw;
  $("#detail-title").textContent = title;
  $("#detail-label").textContent = label;
  $("#detail-content").replaceChildren(...content);
  $("#copy-status").textContent = "";
  $("#detail").showModal();
}
function openItem(item) {
  const fields = el("dl", "detail-fields");
  Object.entries({...item.fields, conversations: (item.conversations || []).join("\n") || "Unknown / older untracked item"}).forEach(([key, value]) => {
    const row = el("div"); row.append(el("dt", "", key), el("dd", "", value)); fields.append(row);
  });
  const content = [fields];
  if (item.body.trim()) content.push(el("pre", "detail-text", item.body.trim()));
  openDetail(item.title, singular[item.type] + " / " + item.id + " / " + item.memory, item.raw, content);
}
function openMemory(memory) {
  openDetail(memory.name === "project" ? "Shared project memory" : memory.name, "FULL MEMORY / MARKDOWN", memory.raw, [el("pre", "detail-text", memory.raw)]);
}

function renderHealth() {
  const health = state.data.project.capture_health || {};
  const label = health.paused ? "Saving paused" : health.failed ? "Capture needs attention" : health.pending ? "Capture queued / running" : "Capture queue clear";
  const saved = el("span", "", "Last memory save: ");
  saved.append(timeLabel(health.last_saved, "No recorded save yet"));
  const captured = el("span", "", "Last extraction: ");
  captured.append(timeLabel(health.last_capture, "Not captured yet"));
  const node = $("#capture-health");
  node.className = "capture-health" + (health.paused || health.failed ? " needs-attention" : "");
  node.replaceChildren(el("strong", "", label), saved, captured, el("span", "", (health.pending || 0) + " pending · " + (health.failed || 0) + " failed"));
  node.title = (health.errors || []).map(error => error.error).join("\n") || "Project save status. Page refresh is separate from memory saving.";
}
function renderScope() {
  const selected = state.conversations;
  $("#source-scope-text").textContent = selected === null ? "Context: all project history" : selected.length ? "Context: only " + selected.length + " selected conversation(s)" : "Context: no past conversations";
  $("#clear-conversations").hidden = selected === null;
  updateLaunchCommand();
}
async function useConversations(ids) {
  state.conversations = ids;
  state.picked = new Set(ids || []);
  state.memory = ""; state.type = ""; state.hits = null;
  state.archived = ids !== null;
  $("#archived").checked = state.archived;
  searchRequest++;
  await refresh();
}
function renderConversations() {
  const records = state.data.project.conversations || [];
  const list = el("div", "conversation-grid");
  records.forEach(record => {
    const card = el("article", "conversation-card");
    const label = el("label", "conversation-check");
    const checkbox = el("input"); checkbox.type = "checkbox"; checkbox.checked = state.picked.has(record.id);
    checkbox.setAttribute("aria-label", "Select " + record.title);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) state.picked.add(record.id); else state.picked.delete(record.id);
      updateLaunchCommand();
    });
    label.append(checkbox, el("span", "", record.title));
    const meta = el("div", "conversation-meta");
    const agent = record.agent === "claude-code" || record.agent === "claude" ? "Claude Code" : record.agent === "codex" ? "Codex" : record.agent;
    const badge = el("span", "agent-badge", agent);
    if (agent === "Codex" || agent === "Claude Code") {
      badge.dataset.agent = agent === "Codex" ? "codex" : "claude";
      badge.prepend(icon(badge.dataset.agent));
    }
    meta.append(badge, timeLabel(record.started),
      el("span", "", numberFormatter.format(record.items.length) + " saved items"),
      el("span", "item-status" + (record.capture === "failed" ? " failed" : ""), record.capture));
    card.append(label, meta);
    if (record.description && record.description !== record.title) card.append(el("p", "context-text", record.description));
    if (record.topics?.length && !record.topics.every(topic => (record.description || "").includes(topic)))
      card.append(el("p", "context-text", "Topics: " + record.topics.join("; ")));
    if (record.current_state) {
      const current = el("p", "context-text"); current.append(el("strong", "", "Current state"), document.createTextNode(record.current_state)); card.append(current);
    }
    if (record.next_steps) {
      const next = el("div", "conversation-next"), copy = el("p", "context-text");
      copy.append(el("strong", "", "Up next"), document.createTextNode(record.next_steps)); next.append(copy); card.append(next);
    }
    const details = el("details", "conversation-details");
    details.append(el("summary", "", "Conversation details"), el("code", "conversation-id", record.id),
      el("p", "", record.memories.join(", ") || "No workstream yet"));
    card.append(details);
    if (!record.historical_versions) card.append(el("p", "legacy-note", "Older source: historical versions may be unavailable."));
    if (record.error) card.append(el("p", "error", record.error));
    const actions = el("div", "conversation-card-actions");
    actions.append(button("Use only this conversation →", "conversation-use", () => useConversations([record.id])));
    const historyButton = button("Your messages →", "conversation-use", () => openHistory(record));
    historyButton.disabled = state.conversations !== null && !state.conversations.includes(record.id);
    if (historyButton.disabled) historyButton.title = "Choose this conversation as context to view its messages.";
    actions.append(historyButton); card.append(actions);
    list.append(card);
  });
  $("#conversation-list").replaceChildren(list);
  $("#list-title").textContent = "Choose where your context comes from";
  $("#result-count").textContent = records.length + " conversations";
  $("#no-results").hidden = records.length > 0;
  $("#no-results").textContent = "No attributed conversations yet. Install and enable hooks, or capture an existing session.";
  updateLaunchCommand();
}
function shellQuote(value) {
  return /^[A-Za-z0-9_.-]+$/.test(value) ? value : "'" + value.replaceAll("'", "'\\''") + "'";
}
function updateLaunchCommand() {
  const name = $("#launch-memory").value.trim();
  const valid = /^[a-z0-9][a-z0-9._-]*$/.test(name) && name !== "project";
  const selected = state.picked.size ? [...state.picked] : state.conversations;
  const args = ["ellie", "start", $("#launch-agent").value];
  if (selected !== null) {
    if (!selected.length) args.push("--no-history");
    selected.forEach(id => args.push("--from-conversation", id));
  }
  args.push("--new", name || "next-task");
  $("#launch-command").textContent = args.map(shellQuote).join(" ");
  $("#copy-launch").disabled = !valid;
  $("#apply-conversations").disabled = !state.picked.size;
  $("#apply-conversations").textContent = "Use selected conversations (" + state.picked.size + ")";
}
$("#choose-conversations").addEventListener("click", () => {state.view = "conversations"; renderContent();});
$("#clear-conversations").addEventListener("click", () => useConversations(null));
$("#fresh-context").addEventListener("click", () => useConversations([]));
$("#apply-conversations").addEventListener("click", () => useConversations([...state.picked]));
$("#launch-agent").addEventListener("change", updateLaunchCommand);
$("#launch-memory").addEventListener("input", updateLaunchCommand);
$("#copy-launch").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#launch-command").textContent); $("#launch-copy-status").textContent = "Copied — run it in this project's terminal."; }
  catch { $("#launch-copy-status").textContent = "Select and copy the command above."; }
});
$("#refresh").addEventListener("click", () => refresh());
$("#project-search").addEventListener("input", renderProjects);
$("#memory-filter").addEventListener("change", event => {state.memory = event.target.value; renderContent();});
$("#archived").addEventListener("change", event => {state.archived = event.target.checked; render();});
$("#search").addEventListener("input", event => {
  state.query = event.target.value.trim(); state.hits = null; searchRequest++;
  clearTimeout(searchTimer); searchTimer = setTimeout(search, 200);
});
document.querySelectorAll("[data-view]").forEach(node => node.addEventListener("click", () => {state.view = node.dataset.view; $("#no-results").textContent = "No matching memories. Try another search or filter."; renderContent();}));
$(".tabs").addEventListener("keydown", event => {
  const tabs = [...document.querySelectorAll("[data-view]")];
  const current = tabs.indexOf(event.target);
  if (current < 0 || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  event.preventDefault();
  const index = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1
    : (current + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
  tabs[index].click(); tabs[index].focus();
});
$("#close-detail").addEventListener("click", () => $("#detail").close());
$("#detail").addEventListener("close", () => detailTrigger?.focus());
$("#copy-detail").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(detailText); $("#copy-status").textContent = "Copied"; }
  catch { $("#copy-status").textContent = "Select and copy the text above."; }
});
document.addEventListener("keydown", event => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    if (["timeline", "conversations"].includes(state.view)) {state.view = "items"; renderContent();}
    $("#search").focus();
  }
});
refresh();
setInterval(() => {if (!document.hidden && !$("#detail").open && !$("#history").open && !$("#refresh").disabled) refresh();}, 15000);
