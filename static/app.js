"use strict";

const byId = (id) => document.getElementById(id);
const state = { exportId: null, demoRunId: null, busy: false };

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function announceTourAction(name, detail = {}) {
  document.dispatchEvent(new CustomEvent(`veyra:${name}`, { detail }));
}

async function api(path, body) {
  const options = { method: body === undefined ? "GET" : "POST", headers: { Accept: "application/json" } };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  if (body === undefined) options.signal = AbortSignal.timeout(15000);
  try { response = await fetch(path, options); }
  catch (error) {
    throw new Error("Connection lost. Check the VEYRA PowerShell window and refresh status before retrying. A sent request may have completed.");
  }
  let payload;
  try { payload = await response.json(); } catch (_) { throw new Error("Unreadable server response. Refresh status before retrying."); }
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status}).`);
  return payload;
}

function busy(active) {
  for (const id of ["reset","mode-select","model-name","prompt-input","provider-select","scenario-select"]) byId(id).disabled = active;
  if (active) ++generation;
  state.busy = active;
  for (const button of document.querySelectorAll("#run-monitor,#calibrate-provider,#run-scenario,#run-random,#export-evidence,#refresh-status")) {
    if (active) button.dataset.previous = String(button.disabled);
    button.disabled = active || button.dataset.previous === "true";
  }
}
function setStatus(message, bad = false) {
  const node = byId("global-status");
  node.textContent = message;
  if (!byId("evidence").hidden && /bundle|signed evidence|verification failed|altered copy/i.test(message)) byId("integrity").textContent = message;
  node.classList.toggle("error", bad);
}

function showError(target, error) {
  clear(target);
  target.append(element("p", error.message || "The request failed safely.", "error-text"));
}

function metric(label, value) {
  const wrap = element("div", undefined, "metric");
  wrap.append(element("span", label, "metric-label"), element("strong", value ?? "—"));
  return wrap;
}

function cell(row, value) { row.append(element("td", value ?? "—")); }

function renderRecent(records) {
  const body = byId("recent-observations");
  const detail = byId("investigation-observations");
  clear(body); clear(detail);
  state.all = records;
  applyFilter();
  const flagged = records.filter(row=>row.alerts.length).length;
  byId("headline").textContent = !records.length ? "Start your first check" :
    flagged ? flagged+" of "+records.length+" recent requests flagged" : "No alerts in "+records.length+" recent requests";
  const times = records.map(r => r.latency_sec).filter(Number.isFinite).sort((a,b)=>a-b);
  const middle = Math.floor(times.length/2);
  const median = times.length ? ((times[middle]+times[Math.floor((times.length-1)/2)])/2).toFixed(3)+" s" : "unavailable";
  const sources = [...new Set(records.map(r=>r.source || "unknown source"))];
  byId("guide").textContent = records.length ?
    "Latest " + records.length + " records / " + sources.join(", ") + " / median latency " + median +
    " / scored checks " + records.filter(r=>typeof r.quality_passed==="boolean").length :
    "No verified history to show. Monitor one request to begin.";
  if (!records.length) {
    const empty = element("td", "No persisted observations yet.", "empty-cell"); empty.colSpan = 8;
    const emptyRow = element("tr"); emptyRow.append(empty); body.append(emptyRow);
    const emptyDetail = element("td", "No verified observations.", "empty-cell"); emptyDetail.colSpan = 8;
    const emptyDetailRow = element("tr"); emptyDetailRow.append(emptyDetail); detail.append(emptyDetailRow);
    return;
  }
  for (const item of records) {
    const row = element("tr");
    cell(row, item.timestamp_utc || "—");
    cell(row, `${item.provider || "unknown"} / ${item.claimed_model || "unknown"}`);
    cell(row, item.latency_sec == null ? "—" : `${Number(item.latency_sec).toFixed(3)} s`);
    cell(row, item.status_code ?? item.error_kind ?? "—");
    cell(row, (item.alerts || []).map((a) => a.rule_id || a.category || "signal").join(", ") || "None");
    cell(row, qualityLabel(item));
    cell(row, item.throughput_tps);
    cell(row, item.change_assessment);
    body.append(row);

    const telemetry = item;
    const detailRow = element("tr");
    cell(detailRow, item.observation_id || "—"); cell(detailRow, item.provider || "—");
    cell(detailRow, telemetry.first_token_latency_sec == null ? "—" : `${Number(telemetry.first_token_latency_sec).toFixed(3)} s`);
    cell(detailRow, item.latency_sec == null ? "—" : `${Number(item.latency_sec).toFixed(3)} s`);
    cell(detailRow, telemetry.output_tokens ?? "—"); cell(detailRow, telemetry.throughput_tps == null ? "—" : Number(telemetry.throughput_tps).toFixed(2));
    cell(detailRow, item.status_code ?? item.error_kind ?? "—"); cell(detailRow, item.configuration_id ? item.configuration_id.slice(0, 12) : "—");
    detail.append(detailRow);
  }
}

function qualityLabel(record) {
  return record.quality_passed == null ? "Unevaluated" : record.quality_passed ? "Pass" : "Fail";
}

function plot() {
  const rows = (state.records || []).slice(0,8).reverse();
  const chart = byId("timeline");
  clear(chart);
  const key = byId("series").value;
  const values = rows.map(row => ({
    latency: row.latency_sec, speed: row.throughput_tps, alerts: row.alerts.length,
    quality: qualityLabel(row), behavior: row.change_assessment
  })[key]);
  const max = Math.max(0,...values.filter(Number.isFinite));
  const unit = {latency:" s",speed:" tokens/s",alerts:" alerts"}[key] || "";
  byId("range").textContent = rows.length ? rows.length+" requests / "+
    new Date(rows[0].timestamp_utc).toLocaleString()+" to "+new Date(rows.at(-1).timestamp_utc).toLocaleString()+
    (max ? " / Bars relative to "+Number(max.toFixed(3))+unit : "") : "No matching measurements. Try another filter or monitor a request.";
  for (const [i,row] of rows.entries()) {
    const line = element("div",null,"sample");
    const stamp = new Date(row.timestamp_utc).toLocaleString();
    const inspect = element("button",stamp,"text-button");
    inspect.onclick = () => inspectRecord(row);
    const display = Number.isFinite(values[i]) ? Number(values[i].toFixed(3))+unit : values[i] ?? "Unavailable";
    inspect.title = "Inspect "+(row.source || "unknown source")+" / "+display+" / "+row.alerts.length+" alerts";
    inspect.setAttribute("aria-label",stamp+" / "+inspect.title);
    line.append(inspect);
    if (Number.isFinite(values[i])) {
      const bar = element("meter");
      bar.max = max || 1;
      bar.value = values[i];
      bar.setAttribute("aria-label",byId("series").selectedOptions[0].textContent + " at " + stamp);
      line.append(bar);
    }
    line.append(element("span",display));
    chart.append(line);
  }
}
byId("series").onchange = plot;

function explainAlert(alert) {
  const card = element("article",null,"alert-card");
  const rule = alert.rule_id || alert.category || "signal";
  const quality = /quality/i.test(rule);
  const delay = /latency|slow|thrott/i.test(rule);
  card.append(element("h3",quality ? "Answer missed a quality check" : delay ? "Response time changed" : rule.replaceAll("_"," ").toLowerCase()),
    element("p",quality ? "The response missed a required concept in this known-answer task." : alert.message || "A monitoring rule triggered."));
  card.append(element("p","Rule / " + rule,"rule-name"));
  for (const [name,value] of Object.entries(alert.evidence || {})) {
    const labels = {score:"Quality score",threshold:"Rule threshold",latency_sec:"Request time (s)",
      threshold_sec:"Limit (s)",baseline_median_sec:"Baseline median (s)",word_count:"Words",
      recent_breach_count:"Recent breaches",status_code:"Provider status",ttr:"Unique word ratio"};
    if (labels[name] && value != null) card.append(element("div",labels[name] + " / " + value,"reading"));
  }
  card.append(element("p",quality ? "Different wording can miss a fixed check. Repeat the same probe and compare the response." :
    delay ? "Network load can increase latency. Compare another window with the same configuration." :
    "The cause remains uncertain. Check the reported settings and repeat the request."));
  const detail = element("details");
  detail.append(element("summary","Rule and supporting measurements"),element("pre",JSON.stringify(alert,null,2),"response-preview"));
  card.append(detail);
  return card;
}

function renderAlerts(alerts) {
  const list = byId("alert-list"); clear(list);
  if (!alerts || !alerts.length) { list.append(element("p", "No verified alerts to investigate.", "empty-cell")); return; }
  for (const alert of alerts) list.append(explainAlert(alert));
}

let generation = 0;
async function refreshStatus(background = false) {
  if (background === true && state.polling === generation) return;
  const request = ++generation;
  state.polling = request;
  try {
    const data = await api("/api/status");
    if (request !== generation) return;
    if (typeof data?.verified !== "boolean") throw new Error("Invalid ledger status");
    byId("recovery").hidden = data.verified;
    if (!data.verified) {
      for (const key of ["session_count","alert_count","observation_count","last_successful"]) data[key] = null;
    } else if (!Array.isArray(data.recent) || data.recent.some(row=>!Array.isArray(row?.alerts))) {
      throw new Error("Invalid observation data. Refresh status.");
    }
    const scenarios = byId("scenario-select");
    const selected = scenarios.value;
    scenarios.replaceChildren(...data.demo_scenarios.map(name => new Option(name.replaceAll("_"," "), name)));
    if (data.demo_scenarios.includes(selected)) scenarios.value = selected;
    byId("export-evidence").disabled = !data.verified || !data.observation_count;
    byId("export-evidence").title = byId("export-evidence").disabled ? "Record a verified observation first" : "Create a signed bundle";
    byId("connection").textContent = "Connected / last checked " + new Date().toLocaleTimeString() +
      (data.verified ? "" : " / evidence withheld");
    byId("ledger-state").textContent = data.verified ? "Verified" : "Unverified";
    byId("ledger-state").className = data.verified ? "good-text" : "error-text";
    byId("ledger-note").textContent = data.verification_note || "No verification details.";
    byId("session-count").textContent = data.session_count ?? "Unavailable";
    byId("observation-count").textContent = data.observation_count ?? "Unavailable";
    byId("alert-count").textContent = data.alert_count ?? "Unavailable";
    byId("last-observation").textContent = data.last_successful?.timestamp_utc ? new Date(data.last_successful.timestamp_utc).toLocaleString() : "None";
    byId("evidence-status").textContent = data.verification_note || "No verification details.";
    renderRecent(data.verified ? (data.recent || []) : []);
    renderAlerts(data.verified ? (data.alerts || []) : []);
    const readiness = byId("provider-readiness"); clear(readiness);
    for (const provider of data.providers || []) {
      const item = element("li");
      item.append(element("span", provider.id === "mock" ? "Local synthetic provider" : "OpenAI-compatible endpoint"));
      item.append(element("span", provider.calibrated ? "Calibrated" : "Not calibrated", provider.calibrated ? "badge good" : "badge neutral"));
      readiness.append(item);
    }
    const select = byId("provider-select");
    const current = select.value;
    clear(select);
    for (const provider of data.providers || []) if (provider.enabled) {
      const option = element("option", provider.id === "mock" ? "Local synthetic provider" : "OpenAI-compatible endpoint");
      option.value = provider.id; option.dataset.model = provider.model || ""; select.append(option);
    }
    if ([...select.options].some((o) => o.value === current)) select.value = current;
    if (!state.loaded || select.value !== current) byId("model-name").value = select.selectedOptions[0]?.dataset.model || "";
    if (background !== true || !state.loaded || !data.verified) setStatus(data.verified ? "Local ledger verified · independent custody is not established." : "Ledger verification failed · persisted rows withheld.", !data.verified);
    state.loaded = true;
    reviewSetup();
    if (!data.verified) withhold();
    else if (!data.recent.length) byId("guide").textContent = "Ready for your first request. Monitor a sample here or use Demo Lab for a separate simulation.";
  } catch (error) {
    if (request !== generation) return;
    byId("connection").textContent = "Status unavailable. Check the server and refresh.";
    state.loaded = false;
    byId("ledger-state").className = "error-text";
    for (const id of ["ledger-state","ledger-note","observation-count","session-count","alert-count","last-observation","evidence-status","provider-readiness"]) byId(id).textContent = "Unavailable";
    renderRecent([]); renderAlerts([]); withhold();
    byId("export-evidence").disabled = true;
    setStatus(error.message,true);
  } finally { if (state.polling === request) state.polling = null; }
}

function showMonitorResult(result) {
  const target = byId("monitor-result"); clear(target);
  byId("monitor-result-title").textContent = result.error ? "Request completed with an error signal" : "Observation recorded";
  const grid = element("div", undefined, "metric-grid");
  grid.append(metric("Provider", result.provider_id), metric("Claimed model", result.claimed_model),
    metric("Provider session", result.provider_session_id ? `${result.provider_session_id.slice(0, 12)} · #${result.session_sequence}` : "—"),
    metric("Provider-reported model", result.observed_model || "Not reported"),
    metric("Total latency", result.telemetry?.total_latency_sec == null ? "—" : `${Number(result.telemetry.total_latency_sec).toFixed(3)} s`),
    metric("First token", result.telemetry?.first_token_latency_sec == null ? "—" : `${Number(result.telemetry.first_token_latency_sec).toFixed(3)} s`),
    metric("Output tokens", result.telemetry?.output_tokens ?? "—"),
    metric("Throughput", result.telemetry?.throughput_tps == null ? "—" : `${Number(result.telemetry.throughput_tps).toFixed(2)} tok/s`),
    metric("Quality probe", result.quality?.probe_id || "Not assigned"),
    metric("Quality outcome", result.quality?.evaluated ? (result.quality.passed ? "Passed" : "Failed") : "Inconclusive"),
    metric("Baseline", result.calibrated ? "Present" : "Not calibrated"));
  target.append(grid);
  if (result.quality?.explanation) target.append(element("p", result.quality.explanation, "fine-print"));
  target.append(element("p", `Detector versions: ${JSON.stringify(result.detector_versions || {})}`, "fine-print"));
  target.append(element("p", `Telemetry completeness: ${JSON.stringify(result.observation_completeness || {})}`, "fine-print"));
  if (result.configuration_change_evidence?.changed) target.append(element("p", "Configuration changed. Calibrate the new profile before interpreting baseline comparisons.", "warning-text"));
  if (result.error) target.append(element("p", result.error.message || result.error.kind || "Provider error", "error-text"));
  if (result.alerts?.length) {
    const heading = element("h3", "Explainable alerts"); target.append(heading);
    for (const alert of result.alerts) {
      const item = element("article", undefined, "alert-card");
      item.append(element("strong", `${alert.severity || "signal"} · ${alert.rule_id || alert.category || "Alert"}`));
      item.append(element("p", alert.message || "Measured rule condition met.")); target.append(item);
      if (alert.evidence && Object.keys(alert.evidence).length) item.append(element("pre", JSON.stringify(alert.evidence, null, 2), "response-preview"));
      if (alert.confidence_status) item.append(element("small", alert.confidence_status, "muted"));
    }
  } else target.append(element("p", "No alert was emitted for this observation.", "muted"));
  if (result.response_text) {
    target.append(element("h3", "Response preview · local display only"));
    target.append(element("pre", result.response_text, "response-preview"));
  }
  const details = element("details");
  details.append(element("summary","Measurements and rule details"),...target.childNodes);
  const q = result.quality;
  const key = JSON.stringify([result.provider_id,result.claimed_model,byId("prompt-input").value]);
  const comparison = state.control?.key === key && q?.evaluated ? " Previous normal score: " + state.control.score : "";
  if (byId("mode-select").value === "normal" && q?.evaluated) state.control = {key,score:q.score};
  for (const alert of result.alerts || []) target.append(explainAlert(alert));
  target.append(element("h3",result.error ? "Provider reported an error" : q?.evaluated ? (q.passed ? "Known answer passed" : "Expected concepts missing") : "Quality unevaluated"),
    element("p",q?.evaluated ? "Score: " + q.score + comparison : "Use the sample question for a scored quality check."),details);
  if (q?.evaluated && comparison && byId("mode-select").value !== "normal") target.append(element("p","Normal "+state.control.score+"  to  Current "+q.score+" / Repeat under the same settings before drawing conclusions."));
  refreshStatus(true);
}

function addDownloads(target, downloads) {
  const links = element("div", undefined, "download-list");
  for (const item of downloads || []) {
    if (typeof item.url !== "string" || !item.url.startsWith("/artifacts/")) continue;
    const link = element("a", item.label || "Download artifact", "download-link");
    link.href = item.url; link.rel = "noopener"; links.append(link);
  }
  target.append(links);
}

function renderDemo(result) {
  byId("progress").value = 5;
  state.demoRunId = result.run_id;
  const target = byId("demo-result"); clear(target);
  const analysis = result.analysis || {};
  const card = element("article", undefined, "card");
  const signals = Object.entries(analysis.predictions || {}).filter(([,v])=>v).map(([k])=>k.replaceAll("_"," "));
  card.append(element("h2","2. Inspect the requests"),element("p",result.prompt_suite + " suite / " + result.observations.length + " requests"));
  const table = element("div", undefined, "table-wrap");
  const htmlTable = element("table");
  const head = element("thead"); const headRow = element("tr");
  for (const label of ["Prompt", "Latency", "Status", "Reported model"]) headRow.append(element("th", label));
  head.append(headRow); htmlTable.append(head);
  const body = element("tbody");
  for (const observation of result.observations || []) {
    const row = element("tr"); cell(row, observation.task_id || "Prompt");
    cell(row, observation.total_latency_sec == null ? "—" : `${Number(observation.total_latency_sec).toFixed(3)} s`);
    cell(row, observation.status_code ?? observation.error_kind ?? "—");
    cell(row, observation.observed_model); body.append(row);
  }
  htmlTable.append(body); table.append(htmlTable); card.append(table);
  const finding = analysis.evaluated ? signals.join(", ") || "No rule triggered" : "Insufficient measurements";
  const durations = result.observations.map(o=>o.total_latency_sec).filter(Number.isFinite);
  if (durations.length) card.append(element("p","Response range / "+Math.min(...durations).toFixed(3)+" to "+Math.max(...durations).toFixed(3)+" seconds across "+durations.length+" measured requests."));
  const chart = element("figure",null,"demo-bars");
  chart.append(element("figcaption","Request time in seconds / longest measured request fills its bar"));
  for (const request of result.observations) {
    const duration = request.total_latency_sec;
    const line = element("div",null,"sample");
    line.append(element("span",request.task_id || "Request"));
    if (Number.isFinite(duration)) {
      const bar = element("meter");
      bar.max = Math.max(...durations) || 1;
      bar.value = duration;
      bar.setAttribute("aria-label","Request seconds / "+request.task_id);
      line.append(bar);
    }
    line.append(element("span",Number.isFinite(duration) ? duration.toFixed(3)+" s" : "Unavailable"));
    chart.append(line);
  }
  const raw = element("details");
  raw.append(element("summary","Inspect all request details"),table);
  card.append(chart,raw);
  const reveal = element("button","4. Reveal simulator truth","button primary");
  reveal.classList.add("demo-reveal");
  card.append(element("h2","3. Review findings"),element("p",finding,"finding"),reveal);
  reveal.onclick = async () => {
    reveal.disabled = true;
    try {
      const truth = await api("/api/demo/reveal",{run_id:result.run_id});
      if (state.demoRunId !== result.run_id) return;
      byId("progress").value = 10;
      reveal.replaceWith(element("h3","Simulated scenario: " + truth.scenario.replaceAll("_"," ")));
      card.append(element("p","Observed signals: " + finding + ". Missing probes indicate incomplete coverage. A scenario can be missed or trigger unrelated rules."),element("h2","5. Save the signed simulation"));
      const comparison = element("ul");
      for (const [key, detected] of Object.entries(analysis.predictions || {})) {
        const actual = truth.ground_truth?.[key];
        if (typeof actual !== "boolean" || (!actual && !detected)) continue;
        const outcome = actual ? (detected ? "Detected" : "Missed") : "Extra signal";
        comparison.append(element("li", key.replaceAll("_"," ") + " / " + outcome));
      }
      card.append(comparison);
      addDownloads(card,result.downloads);
      card.append(element("p","These synthetic signals depend on the simulated workload. The signed export covers this session only."));
      card.append(element("p","6. Automatic integrity check: " + (result.valid_verification?.verified && result.tampered_verification?.verified === false ? "Original verified. Altered copy rejected." : "Verification incomplete or failed.")));
      setStatus("Scenario revealed. Run another scenario to restart.");
      announceTourAction("truth-revealed", { runId: result.run_id, scenario: truth.scenario });
    } catch(error) { reveal.disabled=false; setStatus(error.message,true); }
  };
  target.append(card);
}

function navigate(event) {
  const buttons = [...document.querySelectorAll(".nav-button[data-panel]")];
  const active = buttons.find(button => button.dataset.panel === location.hash.slice(1));
  byId("home").hidden = Boolean(active);
  document.querySelector(".app-frame").hidden = !active;
  for (const button of buttons) {
    button.classList.toggle("active",button === active);
    button.setAttribute("aria-pressed",String(button === active));
    byId(button.dataset.panel).hidden = button !== active;
  }
  const heading = active ? byId("page-title") : document.querySelector("#home h1");
  if (active) heading.textContent = active.lastChild.textContent.trim();
  document.querySelector(".skip-link").onclick = event => {
    event.preventDefault();
    heading.focus();
  };
  heading.tabIndex = -1;
  if (event) heading.focus();
  if (active && state.loaded && !state.busy) setStatus("Local workspace / " + byId("ledger-state").textContent);
  window.scrollTo(0,0);
}
for (const button of document.querySelectorAll("[data-panel],[data-go]")) {
  button.onclick = () => { location.hash = button.dataset.panel || button.dataset.go; };
}
window.addEventListener("hashchange",navigate);
navigate();
byId("compare").onclick = () => {
  const baseline = byId("compare").textContent === "Show baseline";
  byId("spike").setAttribute("visibility", baseline ? "hidden" : "visible");
  byId("compare").textContent = baseline ? "Compare slowdown" : "Show baseline";
  byId("preview").textContent = baseline ? "The reference requests cluster around a steady response time." : "Slower responses could reflect network load or a serving change.";
};
byId("refresh-status").addEventListener("click", refreshStatus);
byId("provider-select").addEventListener("change", (event) => {
  byId("model-name").value = event.target.selectedOptions[0]?.dataset.model || "";
});
byId("mode-select").addEventListener("change", (event) => {
  announceTourAction("mode-selected", { mode: event.target.value });
});

byId("run-monitor").addEventListener("click", async () => {
  if (state.busy) return;
  for (const id of ["model-name","prompt-input"]) {
    const field = byId(id);
    field.setCustomValidity(field.value.trim() ? "" : "Enter a value before continuing.");
    if (!field.validity.valid && id==="model-name") byId("advanced").open = true;
    if (!field.reportValidity()) return;
  }
  const provider_id = byId("provider-select").value;
  if (tourActive && provider_id !== "mock") return setStatus("Select the local synthetic provider for the tour.", true);
  const external_confirmed = provider_id !== "mock" && window.confirm("Send this prompt to the configured external provider? It may incur provider charges and will leave this computer.");
  if (provider_id !== "mock" && !external_confirmed) return;
  byId("run-monitor").textContent = "Measuring...";
  busy(true); setStatus("Running one monitored inference request…");
  try {
    const result = await api("/api/monitor", { provider_id, prompt: byId("prompt-input").value, mode: byId("mode-select").value, model: byId("model-name").value, external_confirmed });
    showMonitorResult(result); setStatus(result.error ? "Provider error recorded" : "Observation saved", Boolean(result.error));
    announceTourAction("monitor-complete", { mode: byId("mode-select").value, error: Boolean(result.error) });
  } catch (error) { byId("monitor-result-title").textContent = "Request failed"; showError(byId("monitor-result"), error); setStatus(error.message, true); }
  finally { busy(false); byId("run-monitor").textContent = "Run observation"; }
});

byId("calibrate-provider").addEventListener("click", async () => {
  if (state.busy) return;
  const provider_id = byId("provider-select").value;
  if (tourActive && provider_id !== "mock") return setStatus("Select the local synthetic provider for the tour.", true);
  const external_confirmed = provider_id !== "mock" && window.confirm("Send 20 calibration requests to the configured external provider? This may incur charges.");
  if (provider_id !== "mock" && !external_confirmed) return;
  busy(true); setStatus("Calibrating provider profile…");
  try {
    const result = await api("/api/calibrate", { provider_id, external_confirmed });
    const target = byId("monitor-result"); clear(target);
    target.append(element("h3", "Calibration complete"), element("p", `${result.sample_count} observations · ${result.provider_id} · profile ${result.configuration_id}`), element("p", result.note, "fine-print"));
    byId("monitor-result-title").textContent = "Provider profile calibrated"; setStatus("Calibration completed."); await refreshStatus();
  } catch (error) { byId("monitor-result-title").textContent = "Request failed"; showError(byId("monitor-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
});

async function runDemo(randomize) {
  if (state.busy) return;
  state.demoRunId = null;
  byId("demo-result").replaceChildren(element("p","Generating eight requests and verifying the signed records..."));
  byId("progress").value = 3;
  busy(true); setStatus("Running the local synthetic judge demo…");
  try {
    const scenario = randomize ? undefined : byId("scenario-select").value;
    const result = await api("/api/demo/run", randomize ? { randomize: true } : { scenario });
    renderDemo(result); setStatus("Synthetic judge demo finished. Ground truth remains hidden until requested.");
    announceTourAction("demo-run", { runId: result.run_id, observations: result.observations?.length || 0 });
  } catch (error) { byId("progress").value = 1; showError(byId("demo-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
}
byId("run-scenario").addEventListener("click", () => runDemo(false));
byId("run-random").addEventListener("click", () => runDemo(true));

byId("export-evidence").addEventListener("click", async () => {
  if (state.busy) return;
  state.exportId = null;
  byId("integrity").className = "";
  byId("integrity").textContent = "Checking records before signing...";
  byId("verify-export").disabled = byId("tamper-export").disabled = true;
  busy(true); setStatus("Verifying and signing privacy-filtered evidence…");
  try {
    const result = await api("/api/evidence/export", {}); if (!result.verification?.verified || !result.export_id) throw new Error("Export could not be verified.");
    state.exportId = result.export_id;
    const target = byId("export-result"); clear(target);
    target.append(element("p", `At export / signature checked · records: ${result.record_count}`));
    target.append(element("p", result.trust_note || "Signature integrity does not establish provider truth.", "fine-print"));
    target.append(element("p", result.private_key_exposed ? "Unexpected private key exposure reported." : "Private signing key was not exported.", result.private_key_exposed ? "error-text" : "good-text"));
    target.append(element("p","Signing key ID: " + (result.verification.signing_key_id || "unavailable")),
      element("p","Exporter-supplied checkpoint. Independent checkpoint not supplied. Keep a trusted copy elsewhere to check freshness."));

    const entry = element("li",new Date().toLocaleTimeString() + " / " + result.record_count + " records");
    addDownloads(entry,result.downloads);
    byId("history").prepend(entry);
    byId("downloads").open = true;
    byId("integrity").textContent = "Signature and chain verified at export.";
    byId("verify-export").disabled = false; byId("tamper-export").disabled = false;
    setStatus("Evidence export created and locally verified.");
    announceTourAction("evidence-exported", { exportId: result.export_id, verified: true });
  } catch (error) { byId("integrity").textContent = "Export unavailable. Refresh status before retrying."; showError(byId("export-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
});
byId("verify-export").addEventListener("click", async () => {
  if (!state.exportId || state.busy) return;
  busy(true);
  const outcome = byId("integrity");
  outcome.textContent = "Checking the original...";
  outcome.className = "";
  try {
    const result = await api("/api/evidence/verify", {export_id:state.exportId});
    const verified = result.verified === true;
    const reasons = {
      SIGNATURE_INVALID:"Invalid signature. Check the public key and the original checkpoint.",
      CHAIN_INVALID:"Chain integrity failed. Preserve this copy and compare it with the original records.",
      CHECKPOINT_MISMATCH:"Checkpoint mismatch. Check the bundle version and trusted checkpoint.",
      UNTRUSTED_KEY:"Key mismatch. Confirm the trusted public key separately."
    };
    const message = verified ? "Signed evidence verifies against the supplied key and checkpoint." :
      "Evidence verification failed. "+(reasons[result.code] || "Check the original bundle and retry.");
    setStatus(message,!verified);
    outcome.textContent = message;
    outcome.className = verified ? "verified" : "rejected";
    announceTourAction("evidence-verified",{verified});
  } catch (error) {
    outcome.className = "rejected";
    outcome.textContent = "Verification unavailable. "+error.message;
    setStatus(error.message,true);
  }
  finally { busy(false); }
});
byId("tamper-export").addEventListener("click", async () => {
  if (!state.exportId || state.busy) return;
  try {
    busy(true);
    const result = await api("/api/evidence/tamper-copy", { export_id: state.exportId });
    byId("integrity").className = "";
    byId("tamper-export").disabled = true;
    setStatus(result.verified === false && result.original_unchanged ? `Altered copy rejected (${result.code}); original bundle unchanged.` : "Tamper test result was unexpected.", !(result.verified === false && result.original_unchanged));
  } catch (error) { setStatus(error.message, true); }
  finally { busy(false); }
});

refreshStatus();
setInterval(() => { if (!document.hidden && !state.busy) refreshStatus(true); }, 15000);

byId("reset").onclick = () => {
  state.demoRunId = null;
  byId("scenario-select").value = "honest_provider";
  byId("progress").value = 1;
  byId("demo-result").replaceChildren();
  setStatus("Ready for a fresh simulation.");
  byId("scenario-select").focus();
};
const observer = new IntersectionObserver(entries => {
  if (entries.some(entry => entry.isIntersecting)) {
    observer.disconnect();
    import("/static/pipeline.js").catch(() => {
      byId("trace").disabled = true;
      document.querySelector("#scene figcaption").textContent = "Static view: request crosses the monitoring boundary.";
    });
  }
});
observer.observe(byId("scene"));



const helpText = {
  ledger: ["Ledger status", "VEYRA checks whether its local observation chain is internally consistent. A verified local chain is useful for detecting edits, but it is not independent custody against someone who controls the machine.", "The local HMAC chain and anchor are checked by the application. Portable evidence uses a separate signed export and still needs independently trusted key and checkpoint custody."],
  sessions: ["Provider sessions", "A session groups related requests made with one provider configuration. Grouping helps avoid treating every request as an unrelated measurement.", "Session grouping follows recorded provider and configuration identifiers; it does not establish who operated the service."],
  observations: ["Observations", "These are persisted request measurements that passed local ledger verification. Synthetic demo observations are labelled separately in Demo Lab.", "The record may include response timing, reported metadata, quality checks and detector outputs, depending on what the provider adapter returned."],
  alerts: ["Alerts", "An alert means a monitored rule crossed its threshold. It is a prompt to investigate a measured difference, not proof of model identity, intent or misconduct.", "Open Anomaly investigation to inspect the rule and supporting measurements. Latency and quality checks have different denominators and failure modes."],
  throughput: ["Throughput","How many tokens arrived per second.","Token counts and generation times depend on the adapter."],
  calibration: ["Calibration","Collect a reference for this setup.","Changing configuration may invalidate timing comparisons."],
  behavior: ["Behavioral evidence","A reply pattern may have changed.","Sampling alone can produce differences."],
  quality: ["Quality score","How well a known answer matched the expected concepts.","Other questions can remain unscored."],
  signature: ["Signature","Checks who could sign under a trusted key.","A valid signature cannot establish service truth."],
  chain: ["Hash chain","Records link to earlier records.","A changed link can signal an edit."],
  checkpoint: ["Checkpoint","A signed summary of the end of the record history.","Keep a separate trusted copy to check freshness."],
  insufficient: ["Insufficient evidence","There is too little usable data to decide.","Repeat comparable probes before interpreting a change."],
  latency: ["Latency and trend metrics", "Response time is measured for each persisted observation. Trends can reflect network load, prompt size, queueing or a serving change.", "The timeline reads persisted, locally verified observations. Its scale is relative to the currently visible series; it is not a causal analysis."]
};
let helpReturnFocus = null;
document.addEventListener("click", event => {
  const button = event.target.closest("[data-help]");
  if (!button) return;
  showTerm(button.dataset.help,button);
});
function showTerm(key,button) {
  const item = helpText[key];
  if (!item) return;
  helpReturnFocus = button;
  byId("context-title").textContent = item[0]; byId("context-copy").textContent = item[1];
  byId("context-technical").textContent = item[2]; byId("context-help").showModal();
}
byId("context-close").onclick = () => byId("context-help").close();
byId("context-help").addEventListener("close", () => helpReturnFocus?.focus?.());

const tourSteps = [
  { page: "judge-demo", target: "#scenario-select", title: "Choose a synthetic scenario", copy: "Choose a local scenario. Try metadata substitution to compare model labels.", technical: "The simulator keeps ground truth separate from detector predictions and reveals it only after the run.", next: "Continue" },
  { page: "judge-demo", target: "#run-scenario", title: "Run the real local simulation", copy: "Run the selected scenario. Wait for the eight requests to finish.", technical: "The existing /api/demo/run route executes the simulation and returns signed demo artifacts.", wait: "demo-run", next: "Run selected / replay" },
  { page: "judge-demo", target: ".finding", title: "Inspect the returned observations", copy: "Read the findings. A missed signal is a useful result too.", technical: "Predictions shown here come from the existing frozen detector path used by the simulator.", next: "Continue" },
  { page: "judge-demo", target: ".demo-reveal", title: "Compare with simulator truth", copy: "Reveal the scenario and compare it with the findings. This exercise uses synthetic data.", technical: "Ground truth is retrieved only after the simulated run completes and the user requests the reveal.", wait: "truth-revealed", next: "Reveal simulator truth" },
  { page: "monitoring", target: "#mode-select", title: "Set up a monitored request", copy: "Select Quality degradation. Keep the sample question for a scored check.", technical: "This changes the local mock provider behavior. No external endpoint is contacted.", wait: "mode-selected", accept: detail => detail.mode === "degraded_quality", next: "Choose Quality degradation" },
  { page: "monitoring", target: "#run-monitor", title: "Record the observation", copy: "Run one local request. This saves an observation in this workspace.", technical: "The request follows the ordinary monitoring and ledger flow, including its normal validation.", wait: "monitor-complete", next: "Run observation" },
  { page: "monitoring", target: "#monitor-result > h3", title: "Read the quality result", copy: "Read the score. Expand the measurements to see the reply and timing.", technical: "Only recognized prompts can receive a quality score." },
  { page: "investigation", target: "#alert-list > :first-child", title: "Review the alert explanation", copy: "Compare the rule with the measurement. Check other possible explanations.", technical: "An alert is a rule crossing under the selected configuration. It cannot establish exact model identity or provider intent.", next: "Continue" },
  { page: "evidence", target: "#export-evidence", title: "Create a signed evidence export", copy: "Sign and export the verified workspace records. Demo Lab downloads are separate.", technical: "The bundle contains privacy-filtered evidence and a public verification key. The private signing key is not exported.", wait: "evidence-exported", next: "Sign and export evidence" },
  { page: "evidence", target: "#verify-export", title: "Verify the original bundle", copy: "Verify the original. This checks integrity under the supplied key.", technical: "This calls the existing verification endpoint against the current export ID.", wait: "evidence-verified", accept: detail => detail.verified },
  { page: "evidence", target: ".command-block", title: "Verify independently", copy: "Download the bundle. Run the offline check with a separately trusted key and checkpoint.", technical: "The dashboard check uses supplied material. The standalone verifier can check integrity independently. Neither check establishes provider intent." }
];
let tourIndex = 0, tourActive = false, tourReturnFocus = null, tourWaitHandler = null;
const shade = byId("tour-shade"), spotlight = byId("tour-spotlight"), tip = byId("tour-tip");
function tourCleanupWait() {
  if (tourWaitHandler) document.removeEventListener(tourWaitHandler.name, tourWaitHandler.fn);
  tourWaitHandler = null;
}
function setTourMask(rect) {
  if (!rect || rect.width <= 0 || rect.height <= 0 || rect.bottom < 0 || rect.top > innerHeight) {
    shade.hidden = spotlight.hidden = true; return;
  }
  const pad = 7, x = Math.max(0, rect.left - pad), y = Math.max(0, rect.top - pad);
  const right = Math.min(innerWidth, rect.right + pad), bottom = Math.min(innerHeight, rect.bottom + pad);
  const [topPanel, leftPanel, rightPanel, bottomPanel] = shade.children;
  Object.assign(topPanel.style, { left: "0px", top: "0px", width: `${innerWidth}px`, height: `${y}px` });
  Object.assign(leftPanel.style, { left: "0px", top: `${y}px`, width: `${x}px`, height: `${bottom-y}px` });
  Object.assign(rightPanel.style, { left: `${right}px`, top: `${y}px`, width: `${Math.max(0,innerWidth-right)}px`, height: `${bottom-y}px` });
  Object.assign(bottomPanel.style, { left: "0px", top: `${bottom}px`, width: `${innerWidth}px`, height: `${Math.max(0,innerHeight-bottom)}px` });
  Object.assign(spotlight.style, { left: `${x}px`, top: `${y}px`, width: `${right-x}px`, height: `${bottom-y}px` });
  shade.hidden = spotlight.hidden = false;
}
function placeTourTip(target) {
  if (!tourActive || tip.hidden) return;
  const rect = target?.getBoundingClientRect(); setTourMask(rect);
  const margin = 12, box = tip.getBoundingClientRect();
  let left = margin, top = Math.max(margin, innerHeight - box.height - margin);
  if (rect && rect.width && rect.height) {
    const rightSpace = innerWidth - rect.right, leftSpace = rect.left;
    if (rightSpace >= box.width + 20) { left = rect.right + 14; top = rect.top + Math.min(24, Math.max(0,(rect.height-box.height)/2)); }
    else if (leftSpace >= box.width + 20) { left = rect.left - box.width - 14; top = rect.top + Math.min(24, Math.max(0,(rect.height-box.height)/2)); }
    else if (innerHeight - rect.bottom >= box.height + 20) { left = Math.min(innerWidth-box.width-margin, Math.max(margin,rect.left)); top = rect.bottom + 14; }
    else { left = Math.min(innerWidth-box.width-margin, Math.max(margin,rect.left)); top = Math.max(margin,rect.top-box.height-14); }
  } else { shade.hidden = spotlight.hidden = true; }
  tip.style.left = `${Math.max(margin,Math.min(innerWidth-box.width-margin,left))}px`;
  tip.style.top = `${Math.max(margin,Math.min(innerHeight-box.height-margin,top))}px`;
}
async function showTourStep() {
  if (!tourActive) return;
  tourCleanupWait();
  const step = tourSteps[tourIndex];
  if (location.hash !== `#${step.page}`) {
    location.hash = step.page;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  }
  if (!tourActive) return;
  if (step !== tourSteps[tourIndex]) return;
  if (step.wait === "mode-selected") {
    byId("provider-select").value = "mock";
    byId("provider-select").dispatchEvent(new Event("change"));
  }
  tip.scrollTop = 0;
  byId("tour-technical").open = false;
  const target = document.querySelector(step.target);
  if (step.wait === "mode-selected") reviewSetup();
  document.querySelectorAll(".tour-target").forEach(node => node.classList.remove("tour-target"));
  if (target) target.classList.add("tour-target");
  else { shade.hidden = spotlight.hidden = true; }
  byId("tour-progress").textContent = `QUICK TOUR · ${tourIndex+1} OF ${tourSteps.length}`;
  byId("tour-title").textContent = step.title;
  byId("tour-copy").textContent = target ? step.copy : `${step.copy} This control is not available in the current view, so you can continue.`;
  byId("tour-technical-copy").textContent = step.technical;
  byId("tour-back").disabled = tourIndex === 0;
  byId("tour-next").textContent = tourIndex === tourSteps.length-1 ? "Finish" : "Next";
  byId("tour-next").disabled = Boolean(step.wait && target);
  byId("tour-skip").textContent = "Skip tour";
  tip.hidden = false;
  if (target) {
    target.scrollIntoView({ block: "center", inline: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    requestAnimationFrame(() => placeTourTip(target));
  } else requestAnimationFrame(() => placeTourTip(null));
  const focusTarget = step.wait && target && target.matches("button,select,input,textarea,[tabindex]") ? target : byId("tour-title");
  focusTarget.focus({ preventScroll: true });
  if (step.wait && target) {
    const name = `veyra:${step.wait}`;
    const fn = event => {
      if (step.accept && !step.accept(event.detail || {})) {
        if (step.wait === "evidence-verified") byId("tour-copy").textContent = "Verification failed. Check the key and checkpoint before retrying, or close the tour.";
        return;
      }
      tourCleanupWait();
      byId("tour-next").disabled = false;
      byId("tour-next").focus({preventScroll:true});
      placeTourTip(target);
      byId("tour-copy").textContent = step.wait === "evidence-verified" && !event.detail?.verified
        ? "The actual verification request completed and reported failure. Review that result before continuing."
        : "Action completed. Review the result, then continue when ready.";
    };
    tourWaitHandler = { name, fn };
    if (step.wait === "mode-selected" && byId("mode-select").value === "degraded_quality") fn({ detail: { mode: "degraded_quality" } });
    else document.addEventListener(name, fn);
  }
}
function closeTour() {
  tourActive = false; tourCleanupWait();
  document.querySelectorAll(".tour-target").forEach(node => node.classList.remove("tour-target"));
  tip.hidden = shade.hidden = spotlight.hidden = true;
  const returnTo = tourReturnFocus?.getClientRects().length ? tourReturnFocus : byId("help");
  returnTo.focus();
}
function beginTour() {
  byId("tour-choice").close(); tourIndex = 0; tourActive = true;
  try { localStorage.setItem("veyra-tour-mode", "quick"); } catch (_) {}
  showTourStep();
}
byId("help").onclick = () => { if (tourActive) closeTour();
  try {
    if(localStorage.getItem("veyra-tour-complete")) byId("quick-tour").textContent = "Replay quick tour";
  } catch {}
  tourReturnFocus = document.activeElement === byId("guided") ? byId("guided") : byId("help"); byId("tour-choice").showModal(); };
byId("quick-tour").onclick = beginTour;
byId("own-pace").onclick = () => {
  byId("tour-choice").close();
  try { localStorage.setItem("veyra-tour-mode", "explore"); } catch (_) {}
  location.hash = "overview";
  requestAnimationFrame(() => document.querySelector("[data-help]")?.focus());
};
byId("choice-close").onclick = () => byId("tour-choice").close();
byId("tour-close").onclick = closeTour;
byId("tour-skip").onclick = closeTour;
byId("tour-back").onclick = () => { if (tourIndex > 0) { tourIndex--; showTourStep(); } };
byId("tour-next").onclick = () => {
  if (byId("tour-next").disabled) return;
  if (tourIndex + 1 >= tourSteps.length) {
    try { localStorage.setItem("veyra-tour-complete", "true"); } catch (_) {}
    closeTour(); return;
  }
  tourIndex++; showTourStep();
};
document.addEventListener("keydown", event => {
  if (!tourActive) return;
  if (document.querySelector("dialog[open]")) return;
  if (event.key === "Tab" && event.target.matches(".tour-target")) {
    event.preventDefault();
    byId("tour-close").focus();
    return;
  }
  if (event.key !== "Escape" && event.target.matches("select,input,textarea")) return;
  if (event.key === "Escape") { event.preventDefault(); closeTour(); }
  else if (event.key === "ArrowLeft" && !byId("tour-back").disabled) { event.preventDefault(); byId("tour-back").click(); }
  else if (event.key === "ArrowRight" && !byId("tour-next").disabled) { event.preventDefault(); byId("tour-next").click(); }
});
window.addEventListener("resize", () => { if (tourActive) placeTourTip(document.querySelector(tourSteps[tourIndex].target)); });
window.addEventListener("scroll", () => { if (tourActive) placeTourTip(document.querySelector(tourSteps[tourIndex].target)); }, { passive: true });
new ResizeObserver(() => {
  if (tourActive) placeTourTip(document.querySelector(tourSteps[tourIndex].target));
}).observe(tip);
window.addEventListener("hashchange", () => {
  if (tourActive && location.hash !== "#" + tourSteps[tourIndex].page) closeTour();
});

byId("guided").onclick = () => { byId("guided").focus(); byId("help").click(); };
const stages = [...document.querySelectorAll("[data-stage]")];
function selectStage(index) {
  stages.forEach((button,i)=>button.setAttribute("aria-pressed",String(i===index)));
  byId("trace").value = Math.round(index*100/(stages.length-1));
  byId("trace").dispatchEvent(new Event("input"));
  document.querySelector("#scene figcaption").textContent = stages[index].textContent;
}
const storyObserver = new IntersectionObserver(entries=>{
  if (stages.includes(document.activeElement)) return;
  for (const entry of entries) if (entry.isIntersecting) selectStage(stages.indexOf(entry.target));
},{rootMargin:"-35% 0px -40% 0px"});
stages.forEach((button,i)=>{
  button.onclick = button.onfocus = () => selectStage(i);
  storyObserver.observe(button);
});

function withhold() {
  byId("recovery").hidden = false;
  byId("headline").textContent = "Check your workspace before continuing";
  byId("drawer").close();
  byId("last-observation").textContent = "Unavailable";
  byId("investigation-observations").firstChild.firstChild.textContent = "History withheld.";
  byId("period").textContent = "Comparisons unavailable.";
  byId("recovery").querySelector("h2").textContent = "Records withheld";
  clear(byId("inspection"));
  byId("guide").textContent = "History withheld until verification succeeds.";
  byId("alert-list").textContent = "Alerts unavailable until verification succeeds.";
  byId("recent-observations").firstChild.firstChild.textContent = "Records withheld.";
}
byId("retry").onclick = () => byId("refresh-status").click();

function applyFilter() {
  const filter = byId("filter").value;
  const rows = (state.all || []).filter(r => filter==="all" ||
    (filter==="alerts" && r.alerts.length) || (filter==="failed" && r.quality_passed===false) ||
    (filter==="synthetic" && r.source==="synthetic"));
  state.records = rows;
  plot();
  const times = rows.slice(0,8);
  const n = Math.floor(times.length/2);
  function average(group) {
    const valid = group.map(r=>r.latency_sec).filter(Number.isFinite);
    return valid.length ? (valid.reduce((a,b)=>a+b,0)/valid.length).toFixed(3)+" s ("+valid.length+" measured)" : "unavailable";
  }
  byId("period").textContent = n ? "Mean response time / preceding "+n+" requests "+average(times.slice(n,n*2))+
    " · latest "+n+" "+average(times.slice(0,n))+". Select a time to investigate. Table shows all recent requests." :
    "Two matching requests are needed for comparison. Demo Lab has a separate history.";
}
byId("filter").onchange = applyFilter;
function inspectRecord(row) {
  const panel = byId("inspection");
  clear(panel);
  const previous = state.all.slice(state.all.indexOf(row)+1).find(item=>row.configuration_id && item.configuration_id===row.configuration_id);
  const seconds = r=>Number.isFinite(r?.latency_sec)?r.latency_sec.toFixed(3)+" s":"unavailable";
  panel.append(element("p",row.timestamp_utc+" / "+(row.source || "source unknown")),
    element("p","Reported model / "+(row.observed_model || "unavailable")),
    element("p","Session / "+(row.provider_session_id || "unavailable")),
    element("p","Previous in configuration "+seconds(previous)+" → Selected "+seconds(row)),
    element("p","Quality / "+qualityLabel(row)+" · "+row.change_assessment));
  if (!row.alerts.length) panel.append(element("p","No rule triggered. This cannot establish model identity."));
  for (const alert of row.alerts) panel.append(explainAlert(alert));
  byId("drawer").showModal();
}
function reviewSetup() {
  const local = byId("provider-select").value==="mock";
  for (const id of ["model-name","prompt-input"]) {
    const input = byId(id);
    const valid = Boolean(input.value.trim());
    input.setCustomValidity(valid ? "" : "Enter a value before continuing.");
    input.setAttribute("aria-invalid",String(!valid));
  }
  byId("run-feedback").textContent = !byId("model-name").value.trim() ? "Expand model settings and enter the expected model name." :
    !byId("prompt-input").value.trim() ? "Enter a question to run this check." : "";
  byId("review").textContent = "04 / Review · "+(local?"Synthetic / "+byId("mode-select").selectedOptions[0].textContent:
    "Check source before sending. External calls can incur charges.")+" / "+byId("model-name").value;
}
byId("monitoring").addEventListener("input",reviewSetup);
byId("monitoring").addEventListener("change",reviewSetup);
const palette = byId("palette");
function commands() {
  const list = byId("matches");
  clear(list);
  function add(label,run) {
    if (!label.toLowerCase().includes(byId("query").value.trim().toLowerCase())) return;
    const item = element("button",label,"nav-button");
    item.onclick = () => { palette.close(); run(); };
    list.append(item);
  }
  for (const button of document.querySelectorAll("[data-panel]")) add(button.lastChild.textContent.trim(),()=>{ location.hash = button.dataset.panel; });
  add("Start guided tour",()=>byId("help").click());
  add("Change theme",()=>byId("theme").click());
  add("Troubleshooting",()=>{location.hash="overview";byId("recovery").hidden=false;byId("recovery").querySelector("h2").textContent="Connection and record checks";});
  for (const [key,[title]] of Object.entries(helpText)) {
    add(title,()=>showTerm(key,byId("commands")));
  }
  if (!list.childElementCount) list.textContent = "No matches. Try a shorter term.";
}
byId("commands").onclick = () => {
  byId("query").value = "";
  commands();
  palette.showModal();
  byId("query").focus();
};
byId("query").oninput = commands;
byId("query").onkeydown = e=>{
  if (e.key==="Enter") { e.preventDefault(); byId("matches").querySelector("button")?.click(); }
};
document.addEventListener("keydown",e=>{
  if (e.ctrlKey && e.key.toLowerCase()==="k" && !document.querySelector("dialog[open]")) {
    e.preventDefault();
    if (tourActive) closeTour();
    byId("commands").click();
  }
});
for (const [selector,key] of [["#monitoring h2","calibration"],["#investigation h2","behavior"],["#evidence h2","checkpoint"],["#judge-demo h2","insufficient"]]) {
  const help = element("button","?","context-help");
  help.dataset.help = key;
  help.setAttribute("aria-label","Explain "+helpText[key][0]);
  document.querySelector(selector).append(help);
}
