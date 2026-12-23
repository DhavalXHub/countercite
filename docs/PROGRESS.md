# Progress

## Done
- Phase 0 documents, service limits, `.gitignore`, `.env.example`, README, SECURITY.md
- Local git repository with a gitleaks pre-commit hook
- Superpowers installed at project scope (source and hook read first)

## Next
- Turn on branch ruleset (after CI exists), CodeQL and Dependabot version updates (after code exists)
- Phase 1 (see PLAN.md)

## Blocked
- Pushing CI workflows: GitHub token needs the `workflow` scope

## Known problems
- No Docker; local Postgres with pgvector still to be chosen
- Gemini free-tier request limits unconfirmed until a key exists
- Groq free-plan limits unconfirmed
- Live Gemini cannot be served to EEA, UK or Swiss visitors

## Tooling on this machine
- Present: git, Node 22, Python 3.12, gitleaks 8.30, gh 2.108 and uv 0.14 (installed 2026-12-23)
- Missing: Docker, psql, Vercel CLI
