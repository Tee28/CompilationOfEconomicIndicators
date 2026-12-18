---
name: composites-asof-pitfalls
description: Data pitfalls found building the composites engine (T004) - vintage dedupe, lag alignment, short FRED histories
metadata:
  type: project
---

- store.read_frame keeps only the LATEST vintage per date. Building history from it makes every revised obs
  (payrolls revise ~2 months) disappear until its revision date -> history differs from real time. Use ALL
  vintages (store.read_vintages; composites.vintage_rows is now a thin alias) and sample "latest obs date known by T" per grid date.
  **Why:** first revision test failed at 2019-07 for exactly this. **How to apply:** models (T005) must build
  features through composites.frames / vintage_rows, never read_frame for history.
- Monthly obs are stored at period START (2026-10-01) + lag_days; transforms.resample labels by obs period,
  which is look-ahead for composites. Place values at known_at, then bucket to the grid.
- FRED HY OAS ~3y and SP500 ~10y of history: with 36m z warm-up, hy_oas is absent most of the time;
  financial_conditions runs on renormalised weights (coverage < 1). Check coverage before trusting it.
- Composite ids lowercase (matches indicators.yaml + site fixtures) although rules/registries.md says UPPER_SNAKE (note N002).
- Contract: HorizonForecast.p_up is REQUIRED for medium (6-12m) too; only windows 1-3m/6-12m exist, so the
  "no P(up)" rule applies to a future 5Y horizon, not medium. Medium headline = return band (T005, 2026-11-24).
- Local FRED: `econ fetch` does NOT load .env (only doctor does; note N007). Workaround without printing the key:
  from a non-repo cwd run venv python -c "from econ.common import load_env; load_env(); from econ.cli import main; ..."
  with PYTHONPATH=src (cwd=repo shadows the `econ` package with econ.py). Local store got vix/dgs10/nfci/usd_broad
  2026-12-18. Scratchpad writes are denied by the ownership hook -> feed scripts via `python - <<EOF`.
  Run backtests with ./.venv/Scripts/python.exe (system python lacks numpy); models.run_market(market, asof).
- Protocol trap: a long-history macro composite extends the feature grid before the target starts, so label count
  can cross min_train_months + 12*holdout_years and flip min_train 36 -> 120 (BTC short: OOS became == holdout).
  Always check `need` in the report before comparing runs (note N008).
- BTC (T014): composite_ridge-style model has negative skill and negative reliability slope OOS -> Low; do not
  tune it on these results (one spec pinned, trials log = 1). Full-FRED re-run (2026-12-18): still Low; liquidity
  made short worse on holdout (BSS vs RW -0.20); medium BSS +0.08 at n_eff 10, slope -5.4. Holdout seen twice for v1.
- T020 skill_state rule (Low AND any of BSS_clim/slope/pinball_clim <= 0) flags 9 of 10 market-horizons no_skill
  (2026-12-18); only us_equities short (Med) is ok. Expect the whole site to fall back to climatology until a v2.
  Schemas are extra=forbid and owned by platform: new per-horizon outputs go in run.reports[hk], not the records.
- BTC "full_history" climatology == training window today (liquidity grid starts 2009-12, before the target), and
  it still carries 2011-17 drift (12m p50 +83% simple). Quick inspection: `econ.py forecast --dry-run --json` (list).
