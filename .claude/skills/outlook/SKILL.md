---
name: outlook
description: Review the current outlook for one market or all - model skill, confidence, drivers, wording, scenarios.
argument-hint: "[market | all]"
disable-model-invocation: true
shell: bash
---
!`python econ.py status --soft`
!`python econ.py context research-lead "${ARGUMENTS:-all}" --soft`

Outlook review: ${ARGUMENTS:-all}

Read published numbers from the small fixtures/ledger, never the full site JSON (token guard). Facts first.

1. Per market and horizon collect from the model card (docs/models/) and the latest ledger line: P(up) or
   return band (SIMPLE returns, converted from log at publish), `skill_state` (ok | no_skill), confidence label,
   n_eff, skill vs random walk and climatology, reliability slope. Note data freshness (health: ok / degraded).
2. Spawn `research-lead` (it dispatches macro/markets strategists, quant, risk-manager) with
   `TASK: outlook review for ${ARGUMENTS:-all} | OUTPUT: docs/outlook/<date>-<market>.md (<= 60 lines): what the
   model says, what drives it (from the model's actual contributions only), where it is unreliable, trigger-based
   scenarios with probability bands, 3 things that would change the view | CONSTRAINTS: long horizon = ranges or
   scenarios, never a point P(up); a model that does not beat its baseline is Low; no_skill markets show base rate
   + band only; internal-license data never shown as levels/history`.
3. Compliance check of any text meant for the site: probability wording scale from skill financial-writing-vi,
   "Khong phai loi khuyen dau tu", no "nen mua/ban", uncertainty visible, narrative consistent with the number.
4. Reply to the Owner in Vietnamese, BLUF, <= 10 lines: one line per market (state, confidence, key driver,
   main risk), then flags (no_skill, stale or degraded sources, hold markets). Offer follow-ups as tasks
   (`python econ.py task add ...`); do not edit published copy without the Owner's OK.
