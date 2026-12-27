# VEYRA workspace review

## Launch on Windows

From the repository root on feature/product-experience-v2, run:

~~~powershell
.\start_veyra.ps1 -Port 8894
~~~

Open http://127.0.0.1:8894. The default guest workspace stores evidence temporarily until server shutdown. The theme preference stays in the browser. Run python tests/browser_journey.py with Python Playwright and Edge installed to exercise the temporary simulator. This creates synthetic observations.

## Two-minute judge walkthrough

1. **0:00–0:25** Open interactive demo. Select Honest provider, run the session and inspect timing before revealing the answer. An honest simulator can still trigger a rule.
2. **0:25–0:55** Reset, select metadata substitution and replay. Compare the reported names and findings with the revealed scenario. A label alone cannot prove which model ran.
3. **0:55–1:20** Show the simulation downloads and the actual original and altered-copy checks. These artifacts cover the simulator session.
4. **1:20–2:00** In Provider monitoring run the supplied sample, then Quality degradation. Inspect the quality alert. In Evidence center export the monitoring ledger, verify the original and test a copy. The export checkpoint comes from the same application. Independent custody requires a separately trusted channel.

## Review checklist

- [x] Serve the local icon and retain explicit route allowlisting.
- [x] Project only the scoring outcome and allowlisted model-change assessment. Withhold charts on failed verification.
- [x] Add replayable help, native dialog dismissal, profile guidance and time-labelled recent measurements.
- [x] Check desktop and mobile layouts, keyboard launch, status interruption, malformed data and evidence controls.
- [x] Keep the experimental record intact. Sort lexical keys before summation to eliminate order-dependent floating-point differences.

The median and quality counts use up to 50 recent verified requests. The chart shows up to eight with numeric or categorical labels. Insufficient evidence is expected for a single-request assessment. Missing throughput stays unavailable. The local study flagged 12/40 changes and 13/40 unchanged controls.

[Dark](review/dark.png) · [Light](review/light.png) · [Overview](review/overview.png) · [Investigation](review/investigation.png) · [Evidence](review/evidence.png) · [Demo](review/demo.png) · [Help](review/guide.png) · [Mobile](review/mobile.png)
