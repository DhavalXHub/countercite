# Countercite

**Status: in progress.** Not yet usable or deployed.

A web app that compares research papers, shows where they disagree, and backs every claim with a source.

Progress is tracked in [docs/PROGRESS.md](docs/PROGRESS.md).

## Run it locally

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
git config core.hooksPath .githooks   # needs gitleaks
uv run pytest                         # starts its own temporary Postgres
```

## Licence

All rights reserved. No open-source licence is granted.
