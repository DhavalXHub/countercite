# Countercite

**Status: in progress.** Not yet usable or deployed.

A web app that compares research papers, shows where they disagree, and backs every claim with a source.

Progress is tracked in [docs/PROGRESS.md](docs/PROGRESS.md).

## Run it locally

Needs Python 3.12, Node 22 and [uv](https://docs.astral.sh/uv/). No API keys: a mock model is used.

```sh
uv sync
git config core.hooksPath .githooks     # needs gitleaks
uv run pytest                           # starts its own temporary Postgres
uv run python scripts/load_local.py     # fetches the 80-paper library (about 15 minutes, once)
uv run python scripts/run_local.py      # API on :8000

cd web && npm ci && npm run build
DATABASE_URL="$(cd .. && uv run python scripts/devdb.py)" BETTER_AUTH_SECRET=local-development-only-secret-0123456789 npm start
npm run e2e                             # browser tests; stop both servers first
```

## Licence

All rights reserved. No open-source licence is granted.
