---
name: add-rule
description: Propose a signal rule - evidence, locked holdout, BH-FDR, rule cap, risk review, Owner approval before promotion.
argument-hint: "<market> <rule idea>"
disable-model-invocation: true
shell: bash
---
!`python econ.py kb search "$ARGUMENTS" --soft`
!`python econ.py task list --soft`

Rule request: $ARGUMENTS

Rules are regularised model features, not hand-made calls. The rulebook layer (`rulebook/<market>.yaml`) is still
deferred: the narrative today comes from the model's drivers + `rulebook/phrases.vi.yaml`. Say so if asked to ship.

1. Spawn `research-lead` with the brief:
   `TASK: draft and test rule "$ARGUMENTS" | TARGET: rulebook/<market>.yaml (draft status) | INPUTS: skills
   signal-rulebook and forecasting-methods, KB cards | OUTPUT: rule YAML (id lower_snake, hypothesis, features,
   direction, evidence with source/date), economic rationale, expected sign | CONSTRAINTS: no peeking at the
   locked holdout (last 5 years); count every variant as a candidate; as-of data only (publication lags,
   vintages) | DONE-WHEN: candidate registered and handed to quant-researcher`.
2. `quant-researcher` tests it: walk-forward, non-overlapping origins, n_eff, baselines (random walk,
   climatology), BH-FDR across ALL candidates of the market, capped rule count; result goes into the model card.
   A rule that fails stays `draft` or is retired - never tuned to pass.
3. `risk-manager` red-teams it (data-snooping, regime dependence, wording: a rule's text must not contradict the
   published probability, never "nen mua/ban").
4. Report to the Owner in Vietnamese (<= 8 lines): hypothesis, evidence, n_eff, skill vs baseline, FDR-adjusted
   p, risks, recommended status. Ask with AskUserQuestion: promote / keep draft / reject.
5. Only after the Owner's OK: set status, `python econ.py log decision "<rule, evidence, status>"`, regenerate
   CODEMAP. Promotion is a decision of the Owner, never of the agents.
