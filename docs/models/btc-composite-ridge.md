# Model card: btc-composite-ridge (`btc_composite_ridge` v1)

Status: **challenger**, confidence **Low** on both horizons (does not beat baselines, also with the full
FRED feature set re-run 2026-12-18; see OOS results). Published state: **no_skill** on both horizons; medium
band = full-history climatology (see "Published state").
Config: `config/models.yaml` (family `btc_composite_ridge`, all parameters pinned a priori), composites in
`config/composites.yaml`. Engine: same code path as `composite_ridge` (docs/models/live-slice.md) - only the
target and the feature composites differ. Market id `btc` (ADR 0002). Model ids:
`btc.short.btc_composite_ridge.v1`, `btc.medium.btc_composite_ridge.v1`.

Why a separate family (not `btc` appended to `composite_ridge.markets`): the publisher shows
`family_for(market).features` on the market page, and BTC must use BTC composites, not the macro ones.
Method, horizons, l2 and evaluation are identical to `composite_ridge`.

## Target and horizons
| Item | Value |
|---|---|
| Target | `btc_usd` - Bitstamp BTC/USD daily close, from 2011-08 (internal licence: never published as level/delta/history) |
| Definition | log price return in USD from the anchor (latest close known at the origin) to the close h months later (7-day tolerance) |
| short | h = 3m, window 1-3m, headline **P(up)** from the L2 logistic (l2 = 10) + p10/p50/p90 band |
| medium | h = 12m, window 6-12m, headline **return band p10/p50/p90** (ridge mean + training-residual quantiles, l2 = 30); P(up) only a secondary field from the same predictive distribution |

No long (multi-year) horizon: a halving cycle is ~4 years and the sample holds ~3.5 cycles, so any 4-5y view
would be scenario bands only (`btc.long_band` template), never a point P(up).

## Features (BTC composites, pinned a priori, one specification, no variants tried)
| Composite | Members (sign, weight, agg, transform) | Licence |
|---|---|---|
| `btc_onchain_valuation` | btc_mvrv (+, 1.0, last, level) | attributed (Coin Metrics CC BY-NC) |
| `btc_network_activity` | btc_active_addr (+, 0.5, mean, log_12m), btc_hashrate (+, 0.5, mean, log_12m) | attributed |
| `btc_sentiment` | btc_fng (+, 1.0, mean, level) | attributed (alternative.me) |
| `btc_liquidity` | stable_supply (+, .30, last, log_12m), usd_broad (-, .20, mean, pct_12m), nfci (-, .20, last, level), vix (-, .15, mean, level), dgs10 (-, .15, mean, chg_12m) | **internal** (stable_supply, VIX) - percentile/label only on site |

Defaults from composites.yaml: expanding z-score (36m warm-up), clip +-4, min coverage 0.6. `log_<N>m`
(new transform, T014) = ln(x_t / x_{t-N}); used for exponentially growing series so the early-history
multiples (hash rate x100/yr in 2010-11) do not swamp the expanding variance as much as `pct` would.
Not used: `btc_price_cm` (duplicates the target / MVRV momentum), `sp500` (FRED ~10y, collinear with VIX).
Missing composite at an origin -> 0 (its long-run mean), as in `composite_ridge`.
Drivers = coefficient x composite value at the origin, so the narrative cannot contradict P(up)/band.

## As-of handling
- Features: composites engine real-time history (`store.read_vintages`, value placed at known_at, lag_days:
  Coin Metrics 2d, Bitstamp/F&G 1d, DefiLlama 2d, FRED per registry).
- Crypto series are stored as a single backfill vintage (known_at = date + lag). Coin Metrics may restate
  history (methodology changes in realized cap / active addresses); we cannot see past vintages, so the
  backtest is pseudo-real-time for those members. Same for DefiLlama stablecoin supply (chain additions).
- Labels: only once the target close is known (lag 1d) at the training origin.
- Tests: composites truncation + later-asof-keeps-history tests cover all composites incl. the 4 BTC ones
  (tests/test_composites.py); model truncation test includes `btc` (tests/test_models.py
  `test_truncation_rows_after_origin_removed`); `test_btc_model_uses_btc_composites`.

## Walk-forward protocol
Expanding window, refit every month-end origin. History < 120 + 60 labelled origins -> floor 36 ->
**short sample** label. Evaluation on non-overlapping origins (month index % h == 0), n_eff reported.
Holdout = last 5 years before as-of (from 2021-12-17), reported separately, locked from tuning (nothing was
tuned; any change = v2 + logged decision).

## Baselines and tests
Random walk (P(up) = 0.5, zero drift +- training sd) and climatology (training base rate, unconditional
quantiles). Brier skill vs both, DM-HLN (HAC lag h-1, one-sided) vs RW, Clark-West vs climatology,
pinball skill, 80% coverage, reliability slope, ECE. 2 horizons x 2 baselines = 4 comparisons; no
multiplicity correction needed because nothing is significant.

## OOS results - FULL feature set incl. FRED, as-of 2026-12-17 (run 2026-12-18, local store)
FRED members fetched live into the local store on 2026-12-18 via `econ fetch --id vix dgs10 nfci usd_broad`
(VIXCLS 1990+, DGS10 1962+, NFCI 1971+, DTWEXBGS 2006+; first load = backfill rows, known_at = date + lag_days:
VIX/DGS10 1d, NFCI 5d, USD 7d). Same pinned spec, same code path (`models.run_market("btc", "2026-12-17")`).
`btc_liquidity` coverage >= 0.6 from 2009-12 (USD/NFCI/VIX/DGS10; stable_supply joins 2021-11), coverage 1.0
at the live origin. These are the numbers the engine publishes (`btc.*` json, label from `stats.confidence`).

Active composites per month-end origin (2016-01 onwards; before 2013-06 only `btc_liquidity` is non-missing):
| Origins | Active composites |
|---|---|
| 2011-08..2013-05 (training only) | liquidity |
| 2013-06..2014-05 (training only) | onchain_valuation + liquidity |
| 2014-06..2020-12 | onchain_valuation + network_activity + liquidity |
| 2021-01..2026-12-17 | onchain_valuation + network_activity + sentiment + liquidity |

| Slice (engine protocol) | n_eff | Brier | BSS vs RW | BSS vs clim | DM-HLN p vs RW | DM-HLN p vs clim | CW p vs clim | pinball skill vs clim | cov80 | slope | ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| short 3m, all OOS 2021-12..2026-06 (min train 120) | 19 | 0.301 | -0.202 | -0.093 | 0.91 | 0.97 | 0.97 | -0.069 | 0.95 | -4.0 | 0.22 |
| short 3m, holdout 2021-12..2026-06 | 19 | 0.301 | -0.202 | -0.093 | 0.91 | 0.97 | 0.97 | -0.069 | 0.95 | -4.0 | 0.22 |
| medium 12m, all OOS 2015-12..2024-12 (min train 36, short sample) | 10 | 0.230 | +0.081 | +0.004 | 0.41 | 0.44 | 0.40 | -0.047 | 0.80 | -5.4 | 0.21 |
| medium 12m, holdout 2021-12..2024-12 | 4 | 0.341 | -0.365 | +0.013 | 0.69 | 0.24 | 0.20 | -0.011 | 0.75 | n/a | n/a |

**Protocol side effect (not a choice):** `btc_liquidity` exists from 2009-12, so the feature grid now starts
before BTC; the short target has 181 labelled origins >= `min_train_months + 12 x holdout_years` = 180, so the
pinned rule switches the short horizon from the 36-month floor to the 120-month minimum and its whole OOS
equals the 5y holdout (n_eff 19, was 40). Medium has 172 labels -> still floor 36 (OOS starts 2015-12, was
2017-12). Nothing was changed in config. For comparability only (diagnostic, not a candidate, not used for
any selection) the same-window numbers:
| Diagnostic (same pinned spec) | n_eff | BSS vs RW | BSS vs clim | DM p vs RW | CW p vs clim | slope |
|---|---|---|---|---|---|---|
| short, min train 36, full features, OOS 2014-12..2026-06 | 47 | -0.063 | -0.043 | 0.76 | 0.96 | -1.7 |
| short, min train 36, without liquidity (= v1 table below) | 40 | -0.039 | -0.029 | 0.68 | 0.88 | -3.1 |
| short holdout, without liquidity | 19 | -0.149 | -0.062 | 0.89 | 0.94 | -4.2 |
| medium, without liquidity (= v1 table below) | 8 | -0.012 | -0.004 | 0.51 | 0.51 | -1.8 |

Reading: adding `btc_liquidity` makes the short horizon **worse** on the locked holdout (BSS vs RW -0.15 ->
-0.20) and on the same-window diagnostic. Medium turns marginally positive in point estimate over the whole
OOS (BSS vs RW +0.08, vs clim +0.004) but n_eff = 10, p >= 0.40, pinball skill vs climatology negative, slope
-5.4 (anti-calibrated) and the holdout is still negative vs RW. Confidence label decision: **Low on both
horizons** (n_eff < 15 for medium, no baseline beaten for short, negative reliability slopes everywhere;
`stats.confidence` returns Low; promotion gate needs >= 36 OOS points and is not met). No calibration applied.
Comparisons made in this run: 2 horizons x 3 tests (DM vs RW, DM vs clim, CW vs clim) = 6, none < 0.10, so
BH-FDR is moot. Live origin 2026-12-17: short P(up) 0.570, medium P(up) 0.759 (Low; drivers led by sentiment
(short) and network activity (medium); liquidity contribution |0.02|).

As-of caveats for the FRED members: NFCI is fetched latest-values only (ALFRED vintages time out; NFCI is
re-estimated weekly over its whole history) and DTWEXBGS/VIX/DGS10 are daily latest values -> the historical
`btc_liquidity` path uses today's NFCI/USD revisions = pseudo-real-time (small look-ahead risk, mostly NFCI).
This can only flatter the backtest, and the model still fails, so the conclusion is robust to it.

## OOS results v1 WITHOUT FRED (superseded 2026-12-18; kept for the record)
Data available locally: all crypto members (Bitstamp 2011-08+, Coin Metrics 2010-07+, F&G 2018-02+,
DefiLlama 2017-11+). **FRED members absent locally** -> `btc_liquidity` coverage 0.30 < 0.60 -> withheld at
every origin (contribution 0). Results below are therefore for valuation + network + sentiment only
(superseded by the full-feature section above). The table was re-run unchanged on 2026-12-18
(second session, same pinned spec, `models.run_market("btc", "2026-12-17")`) and reproduced every number
exactly (deterministic). Both horizons run through the engine: short headline P(up), medium headline band.

| Slice | n_eff | Brier | BSS vs RW | BSS vs clim | DM-HLN p (vs RW) | CW p (vs clim) | pinball skill vs clim | cov80 | slope | ECE |
|---|---|---|---|---|---|---|---|---|---|---|
| short 3m, all OOS 2016-09..2026-06 | 40 | 0.260 | -0.039 | -0.029 | 0.68 | 0.88 | -0.058 | 0.78 | -3.1 | 0.12 |
| short 3m, holdout 2021-12..2026-06 | 19 | 0.287 | -0.149 | -0.062 | 0.89 | 0.94 | -0.054 | 0.95 | -4.2 | 0.14 |
| medium 12m, all OOS 2017-12..2024-12 | 8 | 0.253 | -0.012 | -0.004 | 0.51 | 0.51 | -0.059 | 0.75 | -1.8 | 0.20 |
| medium 12m, holdout 2021-12..2024-12 | 4 | 0.326 | -0.303 | +0.006 | 0.68 | 0.40 | -0.062 | 0.75 | n/a | n/a |

Reading: the model does **not** beat RW or climatology on either horizon (negative skill, p >> 0.1), the
reliability slope is negative (probabilities anti-informative OOS) and medium n_eff = 8 (< 15). Label **Low**
on both horizons ("Thấp"), which the schema enforces. Coverage claims: none (n_eff < 30 in every slice
except short-all, where 80% nominal -> 78% empirical is in line but the band is the climatology-like width).
Calibration: none applied (Platt only once n_eff >= 30 on a skilful model; Platt on a negative-slope model
would just shrink to climatology).

## Published state (Owner decisions 2026-12-18, red-team B1/B4, T020)
The model itself is unchanged (still v1, same ids, same ledger records); only what the site shows changes.
- **Short (1-3m) -> `skill_state = no_skill`.** Generic harm-only rule for all markets (v2, Owner/CIO
  2026-12-18, ADR 0003), thresholds in `config/models.yaml` `defaults.skill_state` (a priori, round 0): no_skill
  iff the published label is Low AND (reliability slope <= 0 OR pinball skill vs climatology <= 0); a missing/NaN
  value of either counts as no evidence = no_skill. BSS vs climatology is not a trigger (published as information
  only). Evaluated on the published (full non-overlapping OOS) metrics. BTC short fails both triggers (slope -4.0,
  pinball skill -0.069; BSS clim -0.093 shown, not used). Rule history: decided after seeing 9/10 horizons flagged
  under the first version (which included bss_clim <= 0); justified by the charter - a model that does not beat
  its baseline ships with label Low and its P(up)/band stays visible with uncertainty; no_skill is reserved for
  anti-calibrated or worse-than-climatology output; thresholds remain a-priori round numbers (0), not tuned to an
  outcome. Under v2 the count is unchanged (9/10 no_skill): every flagged horizon also fails both harm triggers.
  In no_skill the site headline is the training-window climatology (base rate +
  unconditional quantiles), the model P(up) is withheld from the page but **stays in the ledger** so the track
  record continues.
- **Medium (6-12m) band -> climatology over the FULL BTC history** (`climatology_window: {medium: full_history}`,
  `published_band: {medium: climatology}`): unconditional 12m log-return quantiles over every month-end origin
  since the first Bitstamp close (2011-08), labels known at the as-of date only; confidence forced **Low**,
  labelled climatology. Window chosen by the Owner before looking. The ledger keeps the model's own quantiles
  (`model_band` in the report). Medium also flags no_skill under the harm-only rule (slope -5.36, pinball skill
  -0.047; BSS clim +0.004 is positive but not a trigger, and irrelevant to the state).
- **Log values are internal only.** Engine/ledger/report quantiles are LOG returns; publish converts once with
  expm1. Never print a log quantile as %.

As-of 2026-12-18 (local store, dry run): short climatology (training window, 2011-08..2026-08, n 181 overlapping,
~60 independent) P(up) 0.602, log p10/p50/p90 -0.388 / +0.089 / +0.716. Medium full-history climatology
(2011-08..2025-11, n 172 overlapping, ~14 independent 12m windows) P(up) 0.715, log p10/p50/p90 -0.666 / +0.606 /
+2.162 (simple -49% / +83% / +769%). Caveat: the full history still carries the 2011-2017 hyper-growth drift
(red-team s1) and has ~14 independent 12m windows; the band describes history, not a forecast. For BTC the
training grid (starts 2009-12 via `btc_liquidity`) already covers the whole target history, so training and
full-history windows coincide today; they differ only if the feature grid starts after the target.

## Known limits / failure regimes
- **Halving cycle / non-stationarity**: ~3.5 four-year cycles in the sample (2012, 2016, 2020, 2024 halvings).
  Cycle-based regularities (MVRV peaks falling each cycle, diminishing drawdowns) are 3-4 observations, not a
  statistical sample. The expanding z-scores carry the 2011-2017 hyper-growth regime into today's scale.
- Market structure breaks: spot ETFs (2024), institutional custody, stablecoin growth - the relation of
  on-chain metrics to price may not hold.
- Exchange risk: Bitstamp is one venue (2014-2015 outage periods; price gaps vs index).
- Sentiment history starts 2018 -> z-scores only from 2021; treated as 0 before.
- Medium (12m) evaluation is 8 non-overlapping points: nothing can be concluded from it either way.
- Price return only, USD; no staking/carry.

## Trials log
1 specification (this one), pinned 2026-12-18. Evaluated twice on the same spec: (1) local store without FRED
(liquidity withheld), (2) full data incl. FRED. No parameter, feature or threshold change between them, so the
candidate count stays 1. The holdout has now been looked at twice for v1: any v2 must be designed without
reference to these holdout numbers and logged as a new trial. The same-window rows in the diagnostic table are
evaluation diagnostics, not candidates.

## Changes log
- v1 (2026-12-18): initial BTC model (T014).
- v1 re-run (2026-12-18): full feature set incl. FRED members of `btc_liquidity`; numbers replaced, label Low
  unchanged; protocol side effect (short min train 36 -> 120) documented.
- Publication (2026-12-18, T020, Owner decisions on red-team B1/B4): generic `skill_state` (short and medium both
  no_skill); medium published band = full-history climatology, Low; climatology exposed per horizon in the report.
  Model, ids and ledger records unchanged.
- skill_state rule v2 (2026-12-18, Owner/CIO, ADR 0003): harm-only triggers (calib_slope <= 0 OR
  pinball_skill_clim <= 0); bss_clim removed as trigger. BTC short and medium remain no_skill. Model unchanged.
