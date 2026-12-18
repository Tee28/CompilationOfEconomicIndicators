# 0003 - skill_state is harm-only (no_skill = anti-calibrated or worse than climatology)

## Status
Accepted (Owner 2026-12-18, note N014). Refines the B1 no_skill rule; supersedes the first version of
`defaults.skill_state` in config/models.yaml (no ADR was written for it). No schema change (schema_version unchanged).

## Context
The first no_skill rule fired when the label was Low AND any of bss_clim<=0 / calib_slope<=0 / pinball_skill_clim<=0.
On the BTC dry run 9 of 10 market-horizons were flagged, including those flagged only by bss_clim<=0. That conflates
"does not beat the baseline" with "harms the reader". The charter already handles the former: a model that does not beat
its baseline ships with confidence Low and its P(up)/band stay visible with uncertainty.

## Decision
- `no_skill` is reserved for evidence of harm: label Low AND (calib_slope <= 0 OR pinball_skill_clim <= 0). A missing
  or NaN metric counts as no evidence of skill, so it fails (missing = fails).
- `bss_clim` is no longer a trigger; it is still computed and published in the OOS metrics.
- Thresholds (0.0) are a-priori, round 0, not tuned to outcomes. Applies to all markets.
- no_skill horizons withhold model P(up) and show the climatology base rate and band (`band_source: climatology`,
  `base_rate` required, confidence Low); drivers are phrased as "current signals", never as reasons for a number.
- BTC climatology band keeps the full history and carries a caveat (`btc.climatology_caveat`), appended once to the
  BTC medium narrative after `medium.climatology_band` whenever `band_source == climatology`.
- `publish.hold` in config/econ.yaml stays; this ADR does not lift it.

## Alternatives considered
- Keep bss_clim as trigger: rejected, it flags every weak-but-harmless model and hides P(up) the charter says to show.
- Tune thresholds until fewer horizons flag: rejected, outcome-fitting.
- Truncate the BTC climatology window to hide early-years skew: rejected, silent cherry-picking; caveat instead.
- New schema field for the caveat: rejected, the UI can key on market/band_source (below).

## Consequences
- Dry run still gives 9/10 no_skill (only us_equities short is ok/Med): the rule change alone did not alter counts,
  so the BTC and other markets are flagged by genuine harm metrics, not by the removed trigger.
- Fixtures: tests/fixtures/site/btc.json keeps short no_skill (`calib_slope<=0`) and medium ok-Low (P(up) visible).
- Frontend: optional UI note keyed on `market == "btc" && band_source == "climatology"` using the same caveat text;
  the narrative already contains it, so no UI change is required for correctness.
- Migration: consumers only see different `skill_fail` ids (no longer `bss_clim<=0` alone).
