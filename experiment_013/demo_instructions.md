# Experiment 013 judge demo

## Start on Windows

```powershell
.\.venv\Scripts\python.exe -m experiment_013.judge_demo
```

Open `http://127.0.0.1:8765`. The local page is responsive for laptop and narrow screens and exposes only a loopback HTTP listener. Stop the server with Ctrl+C.

## Run a session

Choose one of the eleven scenarios and select **Run selected scenario**, or choose **Randomize hidden behavior**. VEYRA receives the generated eight observations, without scenario labels. The page reports detector signals and reasons, then lets the judge reveal the evaluator's ground truth. The observation table shows the actual status, TTFB, total latency, throughput, declared/reported model metadata, and response content used by the monitor.

The random scenario and session seed come from the local system random source. To replay a run through the local API, provide a scenario and integer seed in the JSON body, such as `{"scenario":"latency_inflation","seed":1013000}`. This example is only for deterministic simulator replay. The benchmark uses its separately preregistered seed ranges.

## Signed evidence

Each session writes to a unique folder under ignored `experiment_013/demo_artifacts/`. The private HMAC ledger stays local and is never served. An ephemeral Ed25519 private key exists in memory only. The demo creates a sanitized portable evidence bundle, a separate trusted public key and a separate signed checkpoint. It invokes the standalone Experiment 012 verifier in a separate process.

The page links to the portable bundle ZIP, public key, and independent checkpoint. Download them into one folder, then:

```powershell
Expand-Archive .\evidence-bundle.zip .\demo-output -Force
python verify_evidence.py --bundle .\demo-output\evidence-bundle --trusted-key .\trusted-public.pem --checkpoint .\independent-checkpoint.json
```

The demo also changes a measurement in a copied bundle and invokes the verifier again. The altered bundle should fail with `CHAIN_INVALID` and exit code 2. The original bundle remains unchanged and valid.

## Interpret honestly

An honest session can have no alerts. A suspicious session should produce only the signals supported by its observations. Missing probe responses are labeled incomplete evidence and do not establish deliberate evasion. Provider-reported metadata differences do not prove exact model identity or fraud. All results come from a local synthetic simulator, not a real provider.
