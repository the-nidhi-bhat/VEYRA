# Obsidian design audit

Baseline 82554a5 uses a Python loopback server, native HTML, CSS and JS. Edge exercised the landing page, all five panels, keyboard launch, empty input, quality comparison, signing, verification, tamper rejection and interrupted status reads. No recording was supplied.

1. High priority. The scenario reveal lacks a direct comparison. Evidence checks disappear into global status. Keep simulator findings distinct from signed provider history and keep verification feedback next to the action.
2. Medium. The preview dominates onboarding while the trust boundary and research misses are hard to find. Place a request path beside the introduction and disclose the paired controls.
3. Medium. Hardcoded navy colors, small labels and weak active states complicate light mode. Use semantic tokens, native controls, visible focus and a persistent preference.

## Concepts before implementation

|Concept|Comprehension and demo|Credibility and character|Access and performance|Delivery and upkeep|
|---|---|---|---|---|
|Obsidian and signal orange|One path from request to evidence|Distinct gate diagram and measured values|Static SVG with optional projection, two palettes|Small scoped module, existing routes|
|Telemetry terminal|Fast for operators, dense for judges|Familiar dashboard|Cheap rendering, difficult mobile tables|Easy reuse|
|Immersive WebGL studio|Clear spatial story, slower access to tasks|Distinct but distracts from evidence|GPU and motion fallback cost|Renderer lifecycle and extra testing|

Use the first direction. Keep local system fonts and native scrolling. React, Vite, Gatsby and animation runtimes would add build or orchestration overhead for six existing panels. Use CSS for short transitions and Three.js math for a user-controlled projected scene.

Design references reviewed for hierarchy, developer typography, technical explanation, motion, dashboard ordering, focus and rendering on demand:
[Linear](https://linear.app/method), [Geist](https://vercel.com/geist/introduction), [Stripe](https://stripe.com/payments), [Apple](https://developer.apple.com/design/human-interface-guidelines/motion), [Grafana](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/), [Fluent](https://fluent2.microsoft.design/accessibility), [Three.js](https://threejs.org/manual/en/rendering-on-demand.html).
