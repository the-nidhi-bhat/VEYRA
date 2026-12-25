"""Run a local judge-controlled Experiment 013 simulator and evidence demo."""

from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import threading
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from evidence_ledger import EvidenceLedger
from experiment_011.monitoring import SessionTelemetryMonitor
from experiment_012.exporter import export_ledger
from experiment_012.evidence_format import canonical_bytes
from experiment_013.detectors import MatchedTelemetryDetector
from experiment_013.evidence_integration import append_session_evidence
from experiment_013.simulator import AdversarialProvider, SCENARIOS, SIMULATOR_MANIFEST


HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "demo_artifacts"

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VEYRA Experiment 013 Judge Demo</title>
<style>
:root{color-scheme:dark;--bg:#0c1422;--panel:#17243a;--line:#34445e;--ink:#edf3ff;--muted:#aab8ce;--cyan:#64dec9;--amber:#ffd17a;--red:#ff8787}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(145deg,#0c1422,#111c31);color:var(--ink);font:15px/1.5 Segoe UI,Arial,sans-serif}
main{max-width:1180px;margin:auto;padding:24px}h1{font-size:clamp(1.7rem,4vw,2.6rem);line-height:1.1;margin:.2rem 0 .5rem}h2{font-size:1.15rem;margin:.2rem 0 .8rem}p{color:var(--muted)}.eyebrow{color:var(--cyan);font-weight:700;letter-spacing:.08em;text-transform:uppercase;font-size:.75rem}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;margin:14px 0}.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap}select,button{font:inherit;color:var(--ink);background:#0d1728;border:1px solid #526582;border-radius:8px;padding:10px 13px}button{cursor:pointer;background:#136b68;border-color:#2eaa9d;font-weight:700}button.secondary{background:#293850;border-color:#526582}.status{font-weight:700}.good{color:var(--cyan)}.warn{color:var(--amber)}.bad{color:var(--red)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:14px}.kv{display:grid;grid-template-columns:minmax(130px,1fr) 2fr;gap:5px 12px}.kv span:nth-child(odd){color:var(--muted)}table{width:100%;border-collapse:collapse;font-size:.88rem}th,td{text-align:left;padding:8px 7px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-weight:600}td{overflow-wrap:anywhere}.tablewrap{overflow:auto;max-height:470px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0d1728;border-radius:8px;padding:12px;color:#d7e5fb}.links a{color:var(--cyan);margin-right:12px}details summary{cursor:pointer;color:var(--cyan);font-weight:600}.muted{color:var(--muted)}
@media(max-width:600px){main{padding:14px}.panel{padding:13px}.kv{grid-template-columns:1fr}.kv span:nth-child(odd){margin-top:5px}table{min-width:700px}}
</style></head><body><main>
<div class="eyebrow">Team Infinity ∞ · VEYRA</div><h1>Experiment 013 judge demo</h1>
<p>Choose a hidden simulator behavior or randomize it. VEYRA receives only the eight client-visible observations. Ground truth appears after analysis. Every finding is a monitoring signal, not proof of model identity or provider intent.</p>
<section class="panel"><div class="controls"><label for="scenario">Scenario</label><select id="scenario"></select><button id="run">Run selected scenario</button><button id="random" class="secondary">Randomize hidden behavior</button><span id="busy" class="muted" role="status"></span></div></section>
<div id="output" aria-live="polite"></div></main>
<script>
const scenarios=['honest_provider','metadata_substitution','intermittent_substitution','latency_inflation','intermittent_slowdown','throughput_reduction','rate_limiting','timeouts','quality_degradation','mixed_attack','probe_evasion'];
const select=document.querySelector('#scenario'); for(const s of scenarios){const o=document.createElement('option');o.value=s;o.textContent=s.replaceAll('_',' ');select.append(o)}
document.querySelector('#run').onclick=()=>run(false);document.querySelector('#random').onclick=()=>run(true);
function esc(v){return String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
async function run(randomize){document.querySelector('#busy').textContent='Generating session, analyzing observations and signing evidence…';document.querySelector('#output').innerHTML='';try{const r=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(randomize?{randomize:true}:{scenario:select.value})});const d=await r.json();if(!r.ok)throw new Error(d.error||'Demo request failed');render(d)}catch(e){document.querySelector('#output').innerHTML='<section class="panel bad">'+esc(e.message)+'</section>'}finally{document.querySelector('#busy').textContent=''}}
function render(d){const preds=Object.entries(d.analysis.predictions).filter(([,v])=>v);const alerts=d.evidence.alerts;const status=preds.length?'Signal(s) present':'No detector signal';const color=preds.length?'warn':'good';let html='<section class="panel"><div class="eyebrow">Observed result</div><h2 class="status '+color+'">'+esc(status)+'</h2><p>Detector: '+esc(d.analysis.detector_version)+' · requests: '+esc(d.analysis.request_count)+' · prompt suite: '+esc(d.prompt_suite)+' · concurrency: '+esc(d.concurrency)+'</p><div class="kv">';for(const [k,v] of Object.entries(d.analysis.statuses))html+='<span>'+esc(k.replaceAll('_',' '))+'</span><span>'+esc(v)+(d.analysis.explanations[k]?' — '+esc(d.analysis.explanations[k]):'')+'</span>';html+='</div><h2>Alerts from evaluated observations</h2>'+(alerts.length?'<ul>'+alerts.map(a=>'<li><b>'+esc(a.rule_id)+'</b>: '+esc(a.message)+'</li>').join('')+'</ul>':'<p>No alerts were emitted for this session.</p>')+'</section>';
html+='<section class="panel"><details><summary>Reveal evaluator ground truth</summary><pre>'+esc(JSON.stringify(d.ground_truth,null,2))+'</pre><p>Ground truth stayed outside the detector call and is shown here for judge inspection.</p></details></section>';
html+='<section class="panel"><h2>Exact observations supplied to VEYRA</h2><div class="tablewrap"><table><thead><tr><th>#</th><th>Task</th><th>Status</th><th>TTFB sec</th><th>Total sec</th><th>tokens/sec</th><th>Declared</th><th>Provider-reported</th><th>Response</th></tr></thead><tbody>';
for(const [i,o] of d.observations.entries())html+='<tr><td>'+(i+1)+'</td><td>'+esc(o.task_id)+'</td><td>'+esc(o.status_code??o.error_kind)+'</td><td>'+esc(o.first_token_latency_sec?.toFixed(3))+'</td><td>'+esc(o.total_latency_sec?.toFixed(3))+'</td><td>'+esc(o.throughput_tps?.toFixed(1))+'</td><td>'+esc(o.declared_model+' / '+o.declared_version)+'</td><td>'+esc(o.observed_model+' / '+o.observed_version)+'</td><td>'+esc(o.response_text)+'</td></tr>';
html+='</tbody></table></div></section><section class="panel"><h2>Signed evidence verification</h2><p>Valid bundle: <b class="good">'+esc(d.valid_verification.verified)+' / '+esc(d.valid_verification.freshness)+'</b> · altered bundle: <b class="'+(d.tampered_verification.verified?'bad':'good')+'">'+esc(d.tampered_verification.code)+' (exit '+esc(d.tampered_exit_code)+')</b></p><div class="links">';for(const [label,url] of d.downloads)html+='<a href="'+esc(url)+'">'+esc(label)+'</a>';html+='</div><details><summary>Verification command</summary><pre>'+esc(d.verify_command)+'</pre></details></section>';
document.querySelector('#output').innerHTML=html}
</script></body></html>"""


def calibrate_detector():
    normal = [AdversarialProvider("honest_provider", 13000 + index).run_session().observations
              for index in range(240)]
    return MatchedTelemetryDetector.calibrate(normal)


def _run_verifier(bundle, public_key, checkpoint):
    command = [sys.executable, "-m", "experiment_012.verifier", "--bundle", str(bundle),
               "--trusted-key", str(public_key), "--checkpoint", str(checkpoint)]
    return subprocess.run(command, cwd=HERE.parent, capture_output=True, text=True, check=False)


def run_case(detector, scenario=None, *, randomize=False, output_root=DEFAULT_OUTPUT, seed=None):
    if randomize:
        scenario = random.SystemRandom().choice(SCENARIOS)
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    seed = random.SystemRandom().randint(60_000, 99_999_999) if seed is None else seed
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2_147_483_647:
        raise ValueError("seed must be an integer between 0 and 2147483647")
    provider = AdversarialProvider(scenario, seed)
    session = provider.run_session()
    observations = list(session.observations)
    analysis = detector.evaluate(observations)
    if not analysis.get("evaluated"):
        raise RuntimeError("simulator emitted observations that the detector could not evaluate")

    output_root = Path(output_root).resolve()
    run_id = uuid.uuid4().hex
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    ledger_path = run_dir / "private-demo-ledger.jsonl"
    ledger = EvidenceLedger(ledger_path)
    evidence = append_session_evidence(ledger, observations, analysis)
    private_key = Ed25519PrivateKey.generate()
    public_key_path = run_dir / "trusted-public.pem"
    public_key_path.write_bytes(private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    bundle = run_dir / "evidence-bundle"
    checkpoint = run_dir / "independent-checkpoint.json"
    export_ledger(ledger_path, private_key, bundle, checkpoint_copy_path=checkpoint)
    bundle_zip = run_dir / "evidence-bundle.zip"
    with zipfile.ZipFile(bundle_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(bundle.iterdir()):
            archive.write(path, arcname=f"evidence-bundle/{path.name}")

    valid = _run_verifier(bundle, public_key_path, checkpoint)
    if valid.returncode != 0:
        raise RuntimeError("standalone verifier rejected the new valid demo bundle")
    valid_report = json.loads(valid.stdout)

    altered_dir = run_dir / "altered-bundle"
    shutil.copytree(bundle, altered_dir)
    records = (altered_dir / "records.jsonl").read_bytes().splitlines()
    first = json.loads(records[0])
    first["measurements"]["total_latency_seconds"] += "1"
    altered = canonical_bytes(first) + b"\n" + b"\n".join(records[1:]) + b"\n"
    if altered == (altered_dir / "records.jsonl").read_bytes():
        raise RuntimeError("demo could not modify its isolated tamper fixture")
    (altered_dir / "records.jsonl").write_bytes(altered)
    tampered = _run_verifier(altered_dir, public_key_path, checkpoint)
    try:
        tampered_report = json.loads(tampered.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("standalone verifier returned malformed tamper result") from exc

    public_observations = []
    for item in observations:
        value = item.public_dict()
        value["prompt"] = item.prompt
        value["response_text"] = item.response_text
        public_observations.append(value)
    downloads = [["Portable evidence bundle (.zip)", f"/artifacts/{run_id}/evidence-bundle.zip"]]
    downloads += [["Trusted public key", f"/artifacts/{run_id}/trusted-public.pem"],
                  ["Independent checkpoint", f"/artifacts/{run_id}/independent-checkpoint.json"]]
    return {
        "run_id": run_id,
        "scenario": scenario,
        "seed": seed,
        "prompt_suite": session.prompt_suite,
        "concurrency": session.concurrency,
        "ground_truth": provider.evaluator_truth(),
        "analysis": analysis,
        "observations": public_observations,
        "evidence": evidence,
        "valid_verification": valid_report,
        "tampered_exit_code": tampered.returncode,
        "tampered_verification": tampered_report,
        "downloads": downloads,
        "verify_command": 'Expand-Archive .\\evidence-bundle.zip .\\demo-output -Force\npython verify_evidence.py --bundle .\\demo-output\\evidence-bundle --trusted-key .\\trusted-public.pem --checkpoint .\\independent-checkpoint.json',
    }


def create_server(host="127.0.0.1", port=8765, output_root=DEFAULT_OUTPUT, detector=None):
    detector = detector or calibrate_detector()
    output_root = Path(output_root).resolve()

    class Handler(BaseHTTPRequestHandler):
        def _json(self, status, data):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                body = HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)
                return
            parts = self.path.strip("/").split("/")
            if len(parts) == 3 and parts[0] == "artifacts" and parts[2] == "evidence-bundle.zip":
                run_id = parts[1]
                if len(run_id) != 32 or not all(ch in "0123456789abcdef" for ch in run_id):
                    self._json(404, {"error": "not found"})
                    return
                path = output_root / run_id / "evidence-bundle.zip"
            elif len(parts) == 4 and parts[0] == "artifacts" and parts[2] == "bundle":
                run_id, name = parts[1], parts[3]
                if len(run_id) != 32 or not all(ch in "0123456789abcdef" for ch in run_id):
                    self._json(404, {"error": "not found"})
                    return
                if name not in {"README.md", "manifest.json", "records.jsonl", "checkpoint.json", "public_key.pem"}:
                    self._json(404, {"error": "not found"})
                    return
                path = output_root / run_id / "evidence-bundle" / name
            elif len(parts) == 3 and parts[0] == "artifacts":
                run_id, name = parts[1], parts[2]
                if len(run_id) != 32 or not all(ch in "0123456789abcdef" for ch in run_id) or name not in {
                        "trusted-public.pem", "independent-checkpoint.json"}:
                    self._json(404, {"error": "not found"})
                    return
                path = output_root / run_id / name
            else:
                self._json(404, {"error": "not found"})
                return
            try:
                body = path.read_bytes()
            except OSError:
                self._json(404, {"error": "not found"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/api/run":
                self._json(404, {"error": "not found"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size < 1 or size > 2048:
                    raise ValueError("request too large or empty")
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise ValueError("request must be an object")
                if payload.get("randomize") is True:
                    result = run_case(detector, randomize=True, output_root=output_root, seed=payload.get("seed"))
                else:
                    result = run_case(detector, payload.get("scenario"), output_root=output_root, seed=payload.get("seed"))
                self._json(200, result)
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            except Exception:
                self._json(500, {"error": "demo could not complete; inspect the local console safely"})

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer((host, port), Handler)
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("judge demo binds to loopback only")
    server = create_server(args.host, args.port, args.output)
    print(f"VEYRA Experiment 013 judge demo: http://{args.host}:{server.server_port}")
    print("Synthetic simulator only. Stop with Ctrl+C. No provider API is called.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping the local demo server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
