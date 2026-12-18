---
name: recurring-failure-modes
description: Failure modes found in red-team reviews (log-vs-simple returns, intercept-driven P(up), template/driver contradictions, empty attribution) - check these first on every market page
metadata:
  type: project
---
First review: BTC G1, 2026-12-18 (docs/risk/btc-redteam.md, notes N009-N013). Check on every new market/model:

- Return band quantiles are log returns; publisher printed them as simple % (narrative.ret, web fmtPct). Huge for BTC.
  **Why:** model card said "log price return" but publish layer never converted. **How to apply:** compare card target definition to formatting code.
- Low-label model with negative reliability slope still got a prob_phrase headline ("nghiêng về tăng") — lean came from the intercept
  while drivers summed negative. **How to apply:** sum driver contributions vs p_up - p_clim; demand a no_skill state.
- medium.scenario template ties p90 to the top |contribution| driver regardless of its sign -> text contradicts driver sentence.
  "narrative can never contradict" claims in docstrings cover only band choice, not template logic: read the rendered text.
- series.attribution empty -> "Nguồn: -" on attributed charts, while footer text has the credit. Check per-chart credit.
- Holdout reuse: evaluations re-run on new data count as looks at the holdout; track per model.
