---
name: skill-state-rule
description: skill_state no_skill rule history (v1 with bss_clim -> v2 harm-only) and what the live numbers showed
metadata:
  type: project
---

no_skill rule v2 (Owner/CIO 2026-12-18): label Low AND (calib_slope <= 0 OR pinball_skill_clim <= 0); NaN = no_skill;
bss_clim is info only. Lives in config/models.yaml defaults.skill_state + spec.SkillStateRule default (keep equal).

**Why:** v1 (incl. bss_clim <= 0) flagged 9/10; charter says "not beating baseline = Low but visible", no_skill = harm.
Changing the rule after seeing results is an outcome-driven change: always document it as such in model cards.

**How to apply:** removing bss_clim changed NOTHING as-of 2026-12-18 - all 9 Low horizons fail BOTH slope (-0.5..-9.3)
and pinball (-0.008..-0.196). The real problem is the models (anti-calibrated everywhere), not the rule. Slope is a
point estimate on n_eff 5-27 (huge SE) - if asked to refine, propose a v2 model / Platt shrink, not threshold tuning.
Site JSON `skill` only has vs_rw/vs_clim/n_eff; get calib_slope/pinball from run_market(...).reports[hk]["oos"].
