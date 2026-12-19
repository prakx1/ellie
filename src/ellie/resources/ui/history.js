"use strict";

// History is requested only after the user opens one specific conversation.
let historyContext = null;
let historyRequest = 0;
let historyTrigger;
let historyPage = null;

function historyParams(extra = {}) {
  const scope = historyContext.conversations === null ? {} : {scope: "selected", allowed_conversation: historyContext.conversations};
  return {project: historyContext.project, conversation: historyContext.conversation,
    ...scope, ...(historyContext.branch ? {branch: historyContext.branch} : {}), ...extra};
}
function historyExportUrl(format) {
  const query = new URLSearchParams();
  Object.entries(historyParams({format})).forEach(([key, value]) => {
    if (Array.isArray(value)) value.forEach(item => query.append(key, item));
    else query.set(key, value);
  });
  return "/api/messages/export?" + query;
}
function openHistory(record) {
  historyTrigger = document.activeElement;
  historyContext = {project: state.project, conversation: record.id, conversations: state.conversations, branch: null};
  historyPage = null;
  $("#history-title").textContent = record.title;
  $("#history").showModal();
  loadHistory();
}
async function loadHistory(offset = 0) {
  const request = ++historyRequest;
  $("#history-source").textContent = "Reading local message history…";
  $("#history-messages").replaceChildren();
  $("#history-warnings").replaceChildren();
  $("#history-notice").textContent = "";
  $("#history-copy-status").textContent = "";
  $("#history-page").textContent = "";
  $("#history-exports").hidden = true;
  $("#history-branch-label").hidden = true;
  $("#history-previous").disabled = true;
  $("#history-next").disabled = true;
  try {
    const data = await api("/api/messages", historyParams({offset}));
    if (request !== historyRequest || !$("#history").open) return;
    historyPage = data;
    historyContext.branch = data.branch;
    $("#history-source").textContent = data.agent + " · " + (data.source === "native" ? "Native session file" : data.source === "archive" ? "Ellie archive" : "History unavailable") + " · " + numberFormatter.format(data.total) + " available messages";
    $("#history-notice").textContent = data.notice;
    $("#history-warnings").replaceChildren(...data.warnings.map(warning => el("p", "", warning)));
    $("#history-branch").replaceChildren(...data.branches.map(branch => {
      const option = el("option", "", branch.id); option.value = branch.id; return option;
    }));
    $("#history-branch").value = data.branch;
    $("#history-branch-label").hidden = data.branches.length < 2;
    $("#history-messages").start = data.offset + 1;
    $("#history-messages").replaceChildren(...data.messages.map((message, index) => {
      const row = el("li", "history-message");
      const header = el("div", "history-message-header");
      const date = new Date(message.timestamp);
      const stamp = !message.timestamp ? "Timestamp unavailable" : Number.isNaN(date.getTime()) ? message.timestamp : date.toLocaleString();
      const copy = button("Copy", "", async () => {
        try { await navigator.clipboard.writeText(message.text); $("#history-copy-status").textContent = "Message copied"; }
        catch { $("#history-copy-status").textContent = "Select and copy the message text."; }
      });
      copy.setAttribute("aria-label", "Copy message " + (data.offset + index + 1));
      const heading = el("div", "history-message-heading");
      const timestamp = el("time", "", stamp);
      if (message.timestamp && !Number.isNaN(date.getTime())) timestamp.dateTime = date.toISOString();
      heading.append(el("span", "prompt-number", "Prompt " + numberFormatter.format(data.offset + index + 1)), timestamp);
      header.append(heading, copy);
      row.append(header, el("pre", "history-message-text", message.text));
      return row;
    }));
    if (!data.messages.length) $("#history-messages").append(el("li", "history-empty", "No user messages are available from these sources."));
    $("#history-page").textContent = data.total ? (data.offset + 1) + "–" + (data.offset + data.messages.length) + " of " + numberFormatter.format(data.total) : "0 messages";
    $("#history-previous").disabled = !data.offset;
    $("#history-next").disabled = data.next_offset === null;
    $("#history-exports").hidden = !data.total;
    for (const format of ["text", "json"]) {
      const link = $("#export-history-" + format);
      link.href = historyExportUrl(format === "text" ? "plain" : format);
      link.download = "ellie-messages-" + data.conversation + (format === "text" ? ".txt" : ".json");
    }
  } catch (error) {
    if (request === historyRequest && $("#history").open) $("#history-source").textContent = error.message;
  }
}
$("#close-history").addEventListener("click", () => $("#history").close());
$("#history").addEventListener("close", () => {historyRequest++; historyContext = null; historyPage = null; historyTrigger?.focus();});
$("#history-branch").addEventListener("change", event => {historyContext.branch = event.target.value; loadHistory();});
$("#history-previous").addEventListener("click", () => loadHistory(Math.max(0, historyPage.offset - 50)));
$("#history-next").addEventListener("click", () => loadHistory(historyPage.next_offset));
$("#copy-history").addEventListener("click", async () => {
  if (!historyPage) return;
  const request = historyRequest;
  const copy = $("#copy-history");
  copy.disabled = true;
  $("#history-copy-status").textContent = "Reading all available messages…";
  try {
    const data = await api("/api/messages/export", historyParams({format: "json"}));
    if (request !== historyRequest || !$("#history").open) return;
    const text = data.messages.map((message, index) => (index + 1) + ".\n" + message.text).join("\n\n");
    await navigator.clipboard.writeText(text);
    if (request !== historyRequest) return;
    $("#history-warnings").replaceChildren(...data.warnings.map(warning => el("p", "", warning)));
    $("#history-copy-status").textContent = "Copied " + numberFormatter.format(data.messages.length) + " available messages" + (data.warnings.length ? "; review history warnings." : "");
  } catch {
    if (request === historyRequest) $("#history-copy-status").textContent = "Could not copy. Use Export numbered text or select individual messages.";
  } finally { copy.disabled = false; }
});
