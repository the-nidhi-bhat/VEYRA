# Experiment 014 limitations

## Product scope

- VEYRA is an experimental local inference monitoring prototype, not a production-certified fraud detector or exact model identity service.
- The integrated app composes existing monitoring, provider adapters, and the Experiment 013 simulator. The synthetic detector thresholds are calibrated for the simulator’s matching configuration and are not applied as calibrated rules to arbitrary external endpoints.
- The default mock does not supply provider status code, TTFB, or generation-duration telemetry. Missing values are shown as unavailable/inconclusive rather than synthesized.
- The direct app’s quality probes are small fixed known-answer checks. They do not establish broad model quality.
- An external-compatible adapter was not exercised with a real service or account. It requires explicit user setup and can incur charges.

## Security and evidence

- Loopback-only binding is the supported boundary. There is no user authentication, multi-user isolation, or public-server hardening.
- Local ledger HMAC key and anchor are not independently protected from a privileged local attacker. The app’s signed-export private key exists only in process memory and disappears on shutdown. There is no durable signer or OS keystore integration.
- A signed export proves integrity under the public key and checkpoint supplied to the verifier; it does not prove provider metadata, observation truth, completeness, or intent. Independent checkpoint custody is needed to detect rollback and signing-key compromise.
- Request and output bounds reduce memory and injection risk but are not a formal denial-of-service analysis.
- No dynamic penetration test or complete dependency advisory scan was performed. The fresh pip dependency installation check could not finish because package-index access stalled; only the existing project virtual environment was available for test execution.

## Evaluation and performance

- Experiment 014 performance measurements use one Windows machine, a temporary local ledger, ten synthetic direct requests, thirty local status/ledger reads, ten signature verifications, and one eight-observation honest simulator session. They are diagnostic timings, not service-level objectives.
- There is no representative real-provider dataset, no operational false-positive estimate, and no generalization claim for the selected prompt/scenario distributions.
- The judge demo’s 240-session detector calibration runs locally and contributes several seconds of cold-start work to its first scenario.
- Historical Experiment 005B and 008–013 results retain their original scope and sampling limitations. Experiment 014 did not change their outcome files.

## Work remaining before a stronger release claim

1. Complete dependency installation and all setup/tests in a genuinely fresh Windows virtual environment on a network-enabled machine.
2. Run an authorized external endpoint test with representative prompts and explicit cost/account approval.
3. Perform an independent security review, including current dependency advisories and browser/API probing.
4. Design durable key custody and external checkpoint custody before treating signed evidence as an operational chain of custody.
5. Validate any future real-provider thresholds on separate calibration and held-out sessions with prompt/session clustering and declared uncertainty.
