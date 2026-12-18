---
name: deploy-site
description: Release to GitHub Pages - local green checks, Owner approval, push, watch CI and deploy, verify the live site.
argument-hint: "[branch]"
disable-model-invocation: true
shell: bash
---
!`git status --short | head -20`
!`git fetch origin --quiet; git log --oneline -3 origin/main`
!`python econ.py gate check G1 --soft`

Release branch: ${ARGUMENTS:-main}. Pushing is an outward action: nothing below is done without the Owner's OK.

1. Local checks (run them, do not assume), all must be green:
   `python -m ruff check .` - `python -m pytest -q` - `python econ.py audit` - `python econ.py codemap --check` -
   `npm --prefix web run gen:types` (types are gitignored) - `npm --prefix web run typecheck|test|build`.
   Use the repo `.venv` Python (3.13). A red check goes to its owner as a task; stop there.
2. Review what will ship: `git diff --stat origin/main`. Never stage `web/public/data/*` (the bot writes it),
   `.env`, `data/`. Check `config/econ.yaml publish.hold` (held markets stay off the site) and that the
   disclaimer "Khong phai loi khuyen dau tu" and the FRED footer are untouched.
3. Ask the Owner (AskUserQuestion): push now / push a branch to open a PR (ci runs on PRs and on main only) / stop.
   If the tree is behind origin: `git pull --rebase origin main` first (the bot commits data to main).
4. Commit with the attribution line required by the session, then `git push origin <branch>`.
5. Watch: `gh run list --limit 5`, or the public API with a generic User-Agent
   (`https://api.github.com/repos/<owner>/<repo>/actions/runs?per_page=5`). Expect ci, then deploy-site green.
   If ci is red and the log is not readable (needs auth), reproduce in a fresh clone: `git clone` into a scratch
   dir with `core.autocrlf=false` and run pytest with `ECON_NO_VENV=1` - the usual cause is a file that exists
   locally but is gitignored.
6. After a change to publishing logic run `/update-data` so `web/public/data` is rebuilt, then verify the live
   site: no held market, numbers and disclaimer present. Report to the Owner in Vietnamese (<= 6 lines):
   what shipped, CI/deploy status, URL, anything still wrong.
