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
  state.records = records;
  plot();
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
  if (!rows.length) chart.append(element("p","Measurements unavailable."));
  for (const [i,row] of rows.entries()) {
    const line = element("div",null,"sample");
    const stamp = new Date(row.timestamp_utc).toLocaleString();
    line.append(element("time",stamp));
    if (Number.isFinite(values[i])) {
      const bar = element("meter");
      bar.max = max || 1;
      bar.value = values[i];
      bar.setAttribute("aria-label",byId("series").selectedOptions[0].textContent + " at " + stamp);
      line.append(bar);
    }
    line.append(element("span",typeof values[i] === "number" ? Number(values[i].toFixed(3)) : values[i] ?? "Unavailable"));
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
  for (const [name,value] of Object.entries(alert.evidence || {})) {
    const labels = {score:"Quality score",threshold:"Rule threshold",latency_sec:"Request time (s)",
      threshold_sec:"Limit (s)",baseline_median_sec:"Baseline median (s)",word_count:"Words",
      recent_breach_count:"Recent breaches",status_code:"Provider status",ttr:"Unique word ratio"};
    if (labels[name] && value != null) card.append(element("div",labels[name] + " / " + value));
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
  const request = ++generation;
  try {
    const data = await api("/api/status");
    if (request !== generation) return;
    if (typeof data?.verified !== "boolean") throw new Error("Invalid ledger status");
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
  } catch (error) {
    if (request !== generation) return;
    byId("connection").textContent = "Status unavailable. Check the server and refresh.";
    state.loaded = false;
    for (const id of ["ledger-state","ledger-note","observation-count","session-count","alert-count","last-observation","evidence-status","provider-readiness"]) byId(id).textContent = "Unavailable";
    renderRecent([]); renderAlerts([]);
    byId("export-evidence").disabled = true;
    setStatus(error.message,true);
  }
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
  const reveal = element("button","4. Reveal simulator truth","button primary");
  card.append(element("h2","3. Review findings"),element("p",finding),reveal);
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
    } catch(error) { reveal.disabled=false; setStatus(error.message,true); }
  };
  target.append(card);
}

function navigate(event) {
  const buttons = [...document.querySelectorAll(".nav-button")];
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

byId("run-monitor").addEventListener("click", async () => {
  if (state.busy) return;
  for (const id of ["model-name","prompt-input"]) {
    const field = byId(id);
    field.setCustomValidity(field.value.trim() ? "" : "Enter a value before continuing.");
    if (!field.reportValidity()) return;
  }
  const provider_id = byId("provider-select").value;
  const external_confirmed = provider_id !== "mock" && window.confirm("Send this prompt to the configured external provider? It may incur provider charges and will leave this computer.");
  if (provider_id !== "mock" && !external_confirmed) return;
  busy(true); setStatus("Running one monitored inference request…");
  try {
    const result = await api("/api/monitor", { provider_id, prompt: byId("prompt-input").value, mode: byId("mode-select").value, model: byId("model-name").value, external_confirmed });
    showMonitorResult(result); setStatus(result.error ? "Provider error recorded" : "Observation saved", Boolean(result.error));
  } catch (error) { byId("monitor-result-title").textContent = "Request failed"; showError(byId("monitor-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
});

byId("calibrate-provider").addEventListener("click", async () => {
  if (state.busy) return;
  const provider_id = byId("provider-select").value;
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
  } catch (error) { byId("progress").value = 1; showError(byId("demo-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
}
byId("run-scenario").addEventListener("click", () => runDemo(false));
byId("run-random").addEventListener("click", () => runDemo(true));

byId("export-evidence").addEventListener("click", async () => {
  if (state.busy) return;
  state.exportId = null;
  byId("verify-export").disabled = byId("tamper-export").disabled = true;
  busy(true); setStatus("Verifying and signing privacy-filtered evidence…");
  try {
    const result = await api("/api/evidence/export", {}); if (!result.verification?.verified || !result.export_id) throw new Error("Export could not be verified.");
    state.exportId = result.export_id;
    const target = byId("export-result"); clear(target);
    target.append(element("p", `Bundle verified: ${result.verification?.verified ? "yes" : "no"} · records: ${result.record_count}`));
    target.append(element("p", result.trust_note || "Signature integrity does not establish provider truth.", "fine-print"));
    target.append(element("p", result.private_key_exposed ? "Unexpected private key exposure reported." : "Private signing key was not exported.", result.private_key_exposed ? "error-text" : "good-text"));
    target.append(element("p","Signing key ID: " + (result.verification.signing_key_id || "unavailable")),
      element("p","Exporter-supplied checkpoint. Independent checkpoint not supplied. Keep a trusted copy elsewhere to check freshness."));

    const entry = element("li",new Date().toLocaleTimeString() + " / " + result.record_count + " records");
    addDownloads(entry,result.downloads);
    byId("history").prepend(entry);
    byId("integrity").textContent = "Signature and chain verified at export.";
    byId("verify-export").disabled = false; byId("tamper-export").disabled = false;
    setStatus("Evidence export created and locally verified.");
  } catch (error) { showError(byId("export-result"), error); setStatus(error.message, true); }
  finally { busy(false); }
});
byId("verify-export").addEventListener("click", async () => {
  if (!state.exportId || state.busy) return;
  busy(true);
  try { const result = await api("/api/evidence/verify", { export_id: state.exportId }); setStatus(result.verified ? "Signed evidence verifies against the supplied key and checkpoint." : "Evidence verification failed.", !result.verified); }
  catch (error) { setStatus(error.message, true); }
  finally { busy(false); }
});
byId("tamper-export").addEventListener("click", async () => {
  if (!state.exportId || state.busy) return;
  try {
    busy(true);
    const result = await api("/api/evidence/tamper-copy", { export_id: state.exportId });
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

byId("workflow-link").onclick = () => byId("workflow").focus();
const lessons = [
  ["Choose a scenario","Start in Demo Lab with Honest provider. This local session uses synthetic responses and requires no account."],
  ["Run a comparison","Run selected, then try metadata substitution. Compare reported names and response times before revealing the scenario."],
  ["Inspect signals","In Overview select a metric. Each bar shows one request, scaled to the largest visible value. A threshold is the rule limit. Investigation shows the supporting measurements."],
  ["Review a record","Demo downloads cover the simulation. To create your own evidence, use Provider monitoring with the sample prompt and open Evidence center."],
  ["Verify the export","Sign the verified records, verify the original and test a disposable altered copy. Protect the key and checkpoint independently for later review."]
];
let step = 0;
function lesson() {
  byId("step-number").textContent = "GUIDE / " + (step+1) + " OF " + lessons.length;
  byId("tour-title").textContent = lessons[step][0];
  byId("lesson").textContent = lessons[step][1];
  byId("back").disabled = step === 0;
  byId("next").textContent = step === lessons.length-1 ? "Open Demo Lab" : "Next";
}
byId("help").onclick = () => {
  step = 0;
  lesson();
  byId("tour").showModal();
};
byId("back").onclick = () => { step--; lesson(); };
byId("next").onclick = () => {
  if (step < lessons.length-1) { step++; lesson(); return; }
  byId("tour").close();
  location.hash = "judge-demo";
};
