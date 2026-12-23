# Progress

## Done
- Phase 0: documents, service limits, gitleaks hook, public repo, security settings
- Phase 1: ingestion, cited answers, CI, `main` ruleset, CodeQL, Dependabot
- Phase 2: hybrid search, rerank, rewrite and retry, refusal, follow-ups; 80 papers ingested locally
- Phase 3: search, add, summaries, comparison, contradictions, roles, limits, web interface, browser tests
- Phase 4: 68 drafted questions, 22 pairs, held-out comparison of A, B and C, failure analysis
- Phase 5: hardening, restricted database user, backups, injection tests, scans, Lighthouse, security review
- Features 13 to 16; Vercel config (rehearsed locally only)

## Next
- Phase 6: the owner creates accounts and keys
- Phase 7: database, library load, deploy, live checks, saved examples, model measurements
- Phase 8: README, diagrams, interview and portfolio documents

## Blocked
- Phase 7 needs the accounts and keys from Phase 6.

## Known problems
- All answers so far come from the mock model, which quotes passages; answer quality is untested
- No saved example answers yet; they need a real model
- Version D, citation accuracy and contradiction labels are not measured
- All evaluation questions are `ai_drafted`
- Vercel Services layout, cold start and bundled models are not verified on Vercel
- Rollback is written in RUNBOOK.md but not rehearsed
- Words hyphenated across lines lose a real hyphen (`low-rank` can become `lowrank`)
- Adding a paper waits for download and embedding inside the request
- Gemini and Groq free limits unconfirmed until keys exist

## Tooling on this machine
- Present: git, Node 22, Python 3.12, gitleaks 8.30, gh 2.108 and uv 0.14 (installed 2026-12-23)
- Missing: Docker, psql, Vercel CLI
