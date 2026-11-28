# databio/actions

Shared GitHub Actions code for lab repositories. Anything here can be called
from any repo, public or private, in any org. This repo is public: it must hold no secrets and nothing private.
A called workflow runs inside the calling repo's job and uses the caller's
secrets.

GitHub offers two kinds of shared code, and this repo holds both:

- **Reusable workflows** (`.github/workflows/*.yml` with `on: workflow_call`)
  are whole jobs. Call one from a job:
  `uses: databio/actions/.github/workflows/<name>.yml@master`.
- **Composite actions** (`<name>/action.yml`) are groups of steps that run
  inside the caller's job. Call one from a step:
  `uses: databio/actions/<name>@master`.

## What's here

| Name | Kind | What it does |
|------|------|--------------|
| `notify-doc-hub.yml` | reusable workflow | Tells [databio/doc-hubs](https://github.com/databio/doc-hubs) that a spoke's docs changed, so that site rebuilds |
| `ruff.yml` | reusable workflow | Lints a Python repo with ruff (`ruff check` and `ruff format --check`), using one org-wide ruff version |
| `bin/ruff` | local command | Runs ruff at that same org-wide version on your own machine |
| `codon-notify` | composite action | Sends a job's success or failure to Discord through [Codon](https://codon.databio.org) |

### notify-doc-hub.yml

A spoke repo adds `.github/workflows/notify-docs.yml`:

```yaml
name: Notify docs

on:
  push:
    branches: [master]
    paths:
      - 'docs/**'
      - '.github/workflows/notify-docs.yml'
  workflow_dispatch:

jobs:
  notify:
    uses: databio/actions/.github/workflows/notify-doc-hub.yml@master
    with:
      site: village              # site slug in doc-hubs sites.toml
      spoke: researcher-profiles # spoke slug in hubs/<site>/spokes.toml
    secrets:
      DOCS_DISPATCH_TOKEN: ${{ secrets.DOCS_DISPATCH_TOKEN }}
```

`DOCS_DISPATCH_TOKEN` is a databio org secret. Repos in other orgs need it set
in their own org. The full spoke checklist (path filters, naming for repos
with several spokes) is in the doc-hubs README, "Add a spoke".

Callers use `@master`, so a change here reaches every caller at once. Keep
changes backward compatible with the `site` / `spoke` inputs, or update
doc-hubs' `deploy.yml` in step.

### ruff.yml

The one lint job for every databio Python repo. A repo's lint workflow is just:

```yaml
name: Lint

on: [push, pull_request]

jobs:
  lint:
    name: Lint
    uses: databio/actions/.github/workflows/ruff.yml@master
```

It runs `ruff check .` and `ruff format --check .` from the repo root, so the
rules come from the repo's own `ruff.toml` or `pyproject.toml`. Ruff is
installed with `astral-sh/ruff-action` (a prebuilt binary), so there is no
Python setup or pip install, and the job takes a few seconds.

**Ruff version.** The version is set once, in this repo's `ruff-version` file.
Bump it to move every repo to a new ruff at once. A repo that must stay on a
different version overrides it:

```yaml
  lint:
    uses: databio/actions/.github/workflows/ruff.yml@master
    with:
      version: "0.17.0"
```

**The same ruff locally.** `bin/ruff` runs ruff at the version in
`ruff-version` (through `uvx`), so local formatting matches the Lint check.
Link it once per machine, and leave ruff out of each repo's dependencies, so
`ruff` and `uv run ruff` both reach it:

```bash
ln -s ~/workspaces/assistant/repos/actions/bin/ruff ~/.local/bin/ruff
```

It re-reads the pin from GitHub at most once an hour.

**Skip tests when lint fails.** Inside the same workflow file, make the test
job wait on lint, so a lint failure does not also spend minutes on tests:

```yaml
  test:
    needs: lint
```

### codon-notify

Add it as the last step of a job. It sends one Discord message that leads
with the result, then any details and a link to the run log:

```
❌ BEDbase GEO samples upload failed
Failed step: Upload samples
Run log · bedbase-loader
```

On failure it names the step that broke. That lookup reads the run's jobs
with the job's own token, so a workflow that sets `permissions:` needs
`actions: read`; without it the message just leaves the step out.

```yaml
    steps:
      # ... the job's real steps ...
      - name: Notify Codon
        if: always()
        uses: databio/actions/codon-notify@master
        with:
          api-key: ${{ secrets.CODON_API_KEY }}
          url: ${{ secrets.CODON_NOTIFY_URL }}
          status: ${{ job.status }}
          message: BEDbase metadata snapshot
          details: https://example.org/snapshot.json   # optional
```

Pass `status: ${{ job.status }}` yourself: a composite action cannot read the
job's status on its own. `CODON_API_KEY` is the calling repo's Codon caller
key. `CODON_NOTIFY_URL` is a databio org secret holding the endpoint, so the
path stays out of public code. If Codon is down, the step prints a
warning and the job keeps its real result.

Use `if: always()` for rare jobs, such as monthly or quarterly archives, so a
success message tells you the job ran. For daily jobs use `if: failure()`, so
you only hear about it when something breaks.

**AI buttons on failures.** Add `ai-actions: explain,fix-pr` and a failure
message gets buttons: **Explore and explain** and **Fix and open PR**. A lab
admin's tap goes to the lab portal, which runs Claude Code on that failed run
on the lab's runner (databio/agent-runners `item-action.yml`) and replies
under the message with the explanation or a draft pull request. The caller
key needs a callback first (`codon/keys.py callback <key>
https://lab.databio.org/internal/codon/callback`); until it has
one, Codon refuses the buttons and the action sends the message without
them. The message and buttons are built in `codon-notify/body.py` (tests:
`python3 -m unittest discover -s codon-notify -p 'test_*.py'`).

```yaml
        with:
          # ... as above ...
          ai-actions: explain,fix-pr   # optional; failures only
```
