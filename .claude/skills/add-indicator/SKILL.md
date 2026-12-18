---
name: add-indicator
description: Add an indicator - source/license check, registry entry, VI explainer, composite impact, tests.
argument-hint: "<indicator name, series id or URL>"
disable-model-invocation: true
shell: bash
---
!`python econ.py ind list --soft`
!`python econ.py src list --soft`
!`python econ.py kb search "$ARGUMENTS" --soft`

New indicator: $ARGUMENTS

1. Check the registry output above: does it already exist, or is a close duplicate there? If its source is not in
   `src list`, stop and run `/add-source` first.
2. Spawn `data-engineer` (brief format TASK | TARGET | INPUTS | OUTPUT | CONSTRAINTS | DONE-WHEN):
   - TARGET config/indicators.yaml (Edit one line; never rewrite the file; another agent may be editing it).
   - id lower_snake and stable (renaming breaks the ledger: add a new id and set `deprecated: <date>`);
     fields: name, source, series, freq, lag_days (publication lag), transform, unit, license_class
     (open|attributed|internal, inherit the source's strictest), markets, and `allow_negative: true` only if
     negatives are genuinely valid (e.g. NFCI, WTI).
   - Weekly series that are re-estimated over their whole history (like NFCI) must not request ALFRED vintages:
     add to `LATEST_ONLY` in connectors/fred.py and say so in the card (as-of caveat for backtests).
   - DONE-WHEN `python econ.py ind get <id>` works, offline test with a redacted fixture, pytest + ruff green.
3. Spawn `content-editor` for the VI explainer in content/indicators.vi.yaml (what it measures, why it matters,
   caveats) - no advice wording.
4. Ask `quant-researcher` ONLY if the indicator is meant to enter a composite/model: it must be tested as a new
   candidate (as-of data, non-overlapping origins, n_eff, BH-FDR) before any model uses it. Never add it to a
   composite just because it exists.
5. End: `python econ.py codemap`, `python -m pytest -q`, `python econ.py audit`. Report to the Owner in Vietnamese
   (<= 6 lines): id, license class and what the site may show, history length, as-of caveats, next step.
   Committing/pushing is a separate Owner approval.
