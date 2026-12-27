# Final design review

[Before](before-dark-1440-overview.jpg) | [Overview](dark-1440-overview.jpg) | [Monitoring](light-1440-monitoring.jpg) | [Demo](light-1440-judge-demo.jpg) | [Mobile](dark-360-overview.jpg)

These captures show synthetic requests on temporary loopback servers. Baseline images predate the polish changes. Sessions accumulated during repeated checks, so counts differ. Screens are for composition review only. The supplied recording was sampled at six-second intervals locally and excluded from Git.

## Review log

A. Compared the recording and live desktop captures. The previous dashboard spread the decision across five metrics. Added a recent flag count, larger text, differentiated surfaces, and shorter introductory copy. Kept the illustrative atlas and the seven-stage trace.

B. Checked setup, investigation, demo, and evidence actions. Hid calibration behind a disclosure, added immediate field feedback and placed original verification ahead of export history. The dashboard now labels historical export checks separately from subsequent verification. The original and disposable copy use the existing verifier. Failure cases in the browser use controlled responses. Application tests inject verifier exceptions and check the public fields. The checkpoint comes from the same application. Independent custody requires a separate trust path.

C. Reviewed mobile captures and reduced duplicate page text. Tested Escape from a hero-started tour. Its launcher becomes hidden in the workspace, so focus goes to visible Help. The previous light accent measured 4.42 to 1 on the secondary surface. Darkened it and added a computed token contrast test. This covers opaque text tokens, not every composited pixel.

## Patterns reviewed

Public page text and navigation were accessible. No third-party design assets were copied.

|Reference|Observed pattern and local application|
|---|---|
|[Awwwards](https://www.awwwards.com/)|Separate browsing by period. Label the actual interval above the chart.|
|[ThreeUI](https://threeui.com/)|Backgrounds and controls serve different purposes. Keep the map passive.|
|[Three examples](https://threejs.org/examples/)|A small search input above a collection. Retain one searchable palette.|
|[GSAP](https://gsap.com/showcase/)|Group by interaction purpose. Use short local feedback on disclosures and verification.|
|[React Bits](https://reactbits.dev/)|Individually customizable effects. Limit transitions to actions and state.|
|[Siteinspire](https://www.siteinspire.com/)|Independent facets. Separate event filtering from chart measurement.|
|[Linear](https://linear.app/)|Direct app entry. Keep workspace access alongside the guided route.|
|[Stripe](https://stripe.com/)|Different entry actions for different needs. Prioritize the local demo.|
|[Vercel](https://vercel.com/)|Group tools by purpose. Put profile calibration with model settings.|
|[Observable](https://observablehq.com/)|Explain data next to the visual. Show seconds, sample count and scale.|
|[Grafana](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)|Time-series context. Add a visible range and per-observation inspection.|
|[Fluent](https://fluent2.microsoft.design/)|Keyboard search with visible shortcut, retained from the previous review.|

Mobbin's public entry page was available. Godly and Land-book were inaccessible. Material's text-field page required JavaScript and the Fluent drawer URL was inaccessible. No claims about those component pages.

## Acceptance matrix

Paths below refer to static/app.css (CSS), static/index.html (HTML), static/app.js (JS) and app_service.py (service). P means tests/polish.py, J means tests/browser_journey.py, R means tests/record_signal.py. Run with Edge and Playwright against distinct temporary veyra_app servers on ports 8924, 8909 and 8912 respectively. P refreshes local screenshots. Run only against synthetic data.

|Brief|Original issue and implementation|Files|Evidence and limitation|Status|
|---|---|---|---|---|
|1-4 Context and identity|Verify branch, inspect video and preserve atlas and trace|HTML, CSS|Baseline captures, J, public sources above. Video sampled|PASS|
|5 Scale|Small labels and uneven controls. Standardized sizes and spacing|CSS|P and visual review. Legacy selectors remain|PASS|
|6 Landing|Long opening copy. Shortened introduction and section gaps|HTML, CSS|Hero captures, J. No user timing study|PASS|
|7 Themes|Muted dark surfaces and low accent contrast. Adjusted tokens|CSS|P token checks and paired screenshots|PASS|
|8 Overview|No flag summary or chart interval. Added counts, range, scale, units and point labels|JS, HTML|P and J. Up to eight plotted records|PASS|
|9 Setup|Calibration competed with sample flow. Disclosure, inline validation, busy state|HTML, JS|P and J. External endpoints intentionally unused|PASS|
|10 Investigation|Dense rule output. Highlighted measurements and retained raw disclosure|JS, CSS|Drawer opened by P. Baselines depend on available history|PASS|
|11 Evidence|Old success could obscure a failure. Structured reason codes and explicit check results|service, JS, HTML|P, test_veyra_app.py, R. Independent trust still requires offline materials|PASS|
|12 Demo|Flat table. Added measured bars and expandable raw observations|JS, CSS|P eight rows and J reveal/reset. No production telemetry|PASS|
|13 Tour|Long instructions and hidden return target. Concise steps and visible focus fallback|JS|J, P. No screen reader run|PASS|
|14-15 Feedback and language|Weak action feedback. State transitions, retry text and plain prompts|JS, CSS, HTML|P and J. Raw technical details remain expandable|PASS|
|16 Responsive|Crowded mobile header. Compact heading and stacked chart rows|CSS|P six widths, emulated only|PASS|
|17 Accessibility|Token contrast and focus gaps. Added keyboard and contrast assertions|CSS, JS, P|Actual zoom and assistive technology unverified|PARTIAL|
|18 Performance|Avoid new animation dependencies. Retained cached atlas and local assets|map.js, CSS|J callback sample and R loopback guard. No device benchmark|PASS|
|19 Integrity|Preserve trust rules and avoid leaking exception text|service, tests/test_veyra_app.py|Existing verifier, synthetic copy rejection, security integration|PASS|
|20-21 Review|Needed staged assessment and evidence|This document|A through C and adjacent JPEGs|PASS|
|22 Tests|Exercise journeys and error states|P, J, R, service tests|Results below. Headless Edge only|PASS within scope|
|23 Delivery|Review and scan staged changes|[PR 2](https://github.com/the-nidhi-bhat/VEYRA/pull/2)|See PR for remote SHA and scan outcome|Tracked on PR|
|24 Score|Assess weaknesses against captures and checks|Scorecard below|Self-assessment only|DONE|
|25 Handoff|Provide local launch and review evidence|This directory and PR|No production deployment evaluated|DONE|

## Verification

From the repository root with declared dependencies installed, run in PowerShell

    .\start_veyra.ps1 -Port 8765

Open http://127.0.0.1:8765/ and choose the guided demo. For each browser script start a separate temporary instance with its listed port and run the script in a second terminal with Python Playwright and Microsoft Edge installed. For example, run `python -m veyra_app --port 8924` then `python tests/polish.py`. Use a disposable checkout for screenshot regeneration.

- `python -m pytest -q` passed 157 tests and 22 subtests in 164.47 seconds on rerun. The first run encountered Windows socket abort 10053 during an HTTP limit check. Cause unknown.
- `python integration_test.py` passed nine security checks.
- J exercised the eleven guided steps at 1440 and 360, recovery and theme handling. Recorded 6,825 map dots and a sample of 30 animation frame callbacks over 205 ms. This is a scheduling sample on one machine. R exercised the local-only route. Those runs used temporary ports 8922 and 8923 respectively before restoring the documented defaults.
- P passed on a fresh temporary server at 360, 390, 768, 1024, 1440 and 1920 in both themes. No unexpected console errors, failed requests or HTTP errors were observed. Verified four synthetic ledger records before shutdown. Tested real export verification, rejection of a changed copy and simulated error messages. A previously reused temporary server reported unverified status and withheld data. Temporary files appeared missing, with no confirmed cause. No repair or verification override was applied.
- The shortcut for browser zoom left the viewport unchanged at 1920. Native zoom remains unchecked. Focus return, reduced motion, no horizontal page overflow and a 4.5 minimum text contrast ratio for the tested token pairs passed.

## Design self-review, 88/100

|Area|Points|Evidence and deduction|
|---|---:|---|
|Identity|9|Distinct atlas and trace. Map detail fades on narrow screens.|
|Typography and composition|9|Larger readings and aligned controls. Long investigation labels still wrap.|
|Landing|9|Two clear routes. No timed first-visit study.|
|Dashboard|9|Counts and labeled measurements. Eight-record plot limits context.|
|Interaction|9|Tour and error recovery exercised. Some mobile workflows require scrolling between actions.|
|Beginner experience|9|Calibration tucked away. Offline trust still requires command-line knowledge.|
|Responsive|9|Six widths passed. No physical touch device.|
|Accessibility|8|Focus and token checks passed. Native zoom and screen reader testing outstanding.|
|Performance and reliability|8|Local assets and frame sample. No device profiling and intermittent test environment failures.|
|Functional and scientific correctness|9|Real signed copy checks and separate simulator truth. External inference untested.|
