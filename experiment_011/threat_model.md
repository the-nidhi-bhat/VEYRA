# Experiment 011 threat model

## Scope and trust boundary

VEYRA observes client-visible requests and responses from a configured provider adapter: provider/model labels, response metadata, status/error, timing, token counts when supplied, and deterministic local probe results. The provider and its reported metadata are not independently trusted. The client cannot inspect provider weights, routing rules, infrastructure, hidden prompts, internal queues, billing records, or whether a change was intentional.

An alert is evidence about an observed discrepancy or degradation under a stated baseline. It is not proof of fraud, malicious intent, or exact model identity. The local hash-chained ledger detects changes relative to its local key and anchor; because these are co-located by default, a privileged local attacker could replace all of them. Independent custody remains out of scope for this experiment.

## Threats

1. **Claimed Model A, served Model B:** observable signals are provider-reported model/version metadata and deviations from a calibrated behavioral reference. Metadata can be false or omitted; behavior is not a unique identity fingerprint.
2. **Silent version/configuration change:** a changed provider-reported version/configuration is directly observable as metadata-change evidence. Unreported changes may only produce behavioral or quality deviations.
3. **Latency increase:** client-measured time to first token and total request latency can rise. The client cannot distinguish provider-side work from network, client scheduling, or remote service conditions without more telemetry.
4. **Throughput throttling:** output tokens per generation second can fall. Token counts may be missing or provider-reported; prompt length, output length, concurrency, and local/network conditions affect the measurement.
5. **Quality degradation:** fixed, locally scored known-answer tasks can reveal errors on the tested task suite. They do not measure all user tasks or general capability.
6. **Intermittent behavior:** repeated observations can expose within-session variation, but requests in a session are dependent. A quiet interval can miss rare changes.
7. **Rate limits/timeouts:** HTTP status, explicit rate-limit errors, and timeouts are observable events. A status does not reveal intent or the provider's internal cause.
8. **Probe evasion:** a provider that recognizes deterministic probes can answer them normally while behaving differently on ordinary traffic. Probe secrecy, randomized task banks, and diverse traffic can raise cost but cannot guarantee evasion resistance.

## Out of scope

This experiment does not verify model weights, cryptographically authenticate provider metadata, attribute intent, detect every routing change, prove a model is unchanged, provide a production SLA, or estimate production false-positive rates. Simulated attacks are software test fixtures and are not observations of an external provider.
