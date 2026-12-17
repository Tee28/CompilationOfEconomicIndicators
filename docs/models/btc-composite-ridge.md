# Model card: btc-composite-ridge (`btc_composite_ridge` v1)

Status: **challenger**, confidence **Low** on both horizons (does not beat baselines; see OOS results).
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

## OOS results - real data, as-of 2026-12-17 (run 2026-12-18, local store)
Data available locally: all crypto members (Bitstamp 2011-08+, Coin Metrics 2010-07+, F&G 2018-02+,
DefiLlama 2017-11+). **FRED members absent locally** -> `btc_liquidity` coverage 0.30 < 0.60 -> withheld at
every origin (contribution 0). Results below are therefore for valuation + network + sentiment only; the
CI run on the `econ-data` store (with FRED) will differ and must be re-reported: **full-feature results
(incl. `btc_liquidity`) pending real-data run on runner**. The table was re-run unchanged on 2026-12-18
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
1 specification (this one), run once on 2026-12-18 after pinning. No re-runs with altered parameters.

## Changes log
- v1 (2026-12-18): initial BTC model (T014).
