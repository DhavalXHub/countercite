# Plan

| Phase | Work | Exit check |
|---|---|---|
| 0 | Repo, docs, service limits, hooks | Every must-have has an acceptance test; limits recorded with link and date |
| 1 | Local Postgres + pgvector (no Docker here); model fit test; Vercel Python layout check; tests, lint, types, CI, ruleset; ingest 5 papers; cited answer with mock LLM | End-to-end test passes; 5 citations checked against pages |
| 2 | Full-text + vector fusion, rerank, rewrite, retry, refusal; full library | Each step switchable by config |
| 3 | Design directions, Ask screen first, remaining must-haves, sign-in and roles | Playwright covers flows and roles |
| 4 | 60+ questions, 20+ contradiction pairs, versions A to D | One command reproduces the table |
| 5 | Security, injection, Lighthouse, load and failure tests | All pass or listed as known problems |
| 6 | One checklist for accounts and keys | User says "done" |
| 7 | Deploy and verify the public URL, rollback | All checks pass on the live site |
| 8 | README, LEARN, INTERVIEW, BRAG, v1.0.0 | Links and images work |
