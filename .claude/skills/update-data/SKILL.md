---
name: update-data
description: Refresh data on the runner (update-data workflow), then verify source health, ledger and deploy; local dry run first.
argument-hint: "[dry-run | verify]"
disable-model-invocation: true
shell: bash
---
!`python econ.py status --soft`
!`git fetch origin --quiet; git log --oneline -3 origin/main`

Mode: ${ARGUMENTS:-full}

Data is fetched ONLY on the GitHub runner (the store lives in the private repo `econ-data`). Never commit data here.

1. `dry-run` (or before a full run): `python econ.py update --dry-run --out-dir <scratch dir>` - offline, checks
   compute > forecast > publish. If it fails, route the failure (data/quant/platform specialist) and stop.
2. Full run: this triggers the workflow, which is an outward action - ask the Owner first (AskUserQuestion), then
   either the Owner runs Actions > update-data > Run workflow (branch `main`), or, if `gh auth status` is ok,
   `gh workflow run update-data.yml --ref main`. Remember `DATA_REPO_TOKEN` must exist or vintages are not persisted.
3. `verify` (after the run finished; the bot commits `data: refresh <ts>` and `deploy-site` follows):
   - Runs: `gh run list --limit 5`, or if gh is not logged in the public API with a generic User-Agent:
     `curl -s -H "User-Agent: econ-lab" "https://api.github.com/repos/<owner>/<repo>/actions/runs?per_page=5"`
     (take `<owner>/<repo>` from `git remote get-url origin`).
   - Health without pulling a dirty tree: read the bot's file from origin, e.g.
     `git show origin/main:ledger/health.json` (UTF-8, parse with python -I; never print keys).
4. Report to the Owner in Vietnamese (<= 8 lines): run colours, sources ok/degraded/failed with the names that are
   not ok and why (`note`), stale lag_days, new forecasts in `ledger/forecasts`, `deploy-site` result.
5. Failures: create a task for the owner of the failing layer (`python econ.py task add ...`); a market on
   `publish.hold` (config/econ.yaml) is computed but not published - say so instead of calling it missing.
6. `git pull --rebase origin main` only when the working tree is clean (the bot commits to main).
