# Progress

## Done
- Phase 0: documents, service limits, gitleaks hook, public repo, security settings
- Phase 1: ingestion, cited answers, CI, `main` ruleset, CodeQL, Dependabot
- Phase 2: hybrid search, rerank, rewrite and retry, refusal, follow-ups, each switchable; 80 papers ingested locally
- Phase 3: search, add, summary cards, comparison with export, contradictions, sign-in and roles, limits and caching, web interface; API and browser tests
- Gemini and Groq clients with fallback and the Europe rule (tested against fake responses only)

## Next
- Phase 4: evaluation
- Phase 5: hardening

## Blocked
- Nothing. Accounts and keys are needed at Phase 6.

## Known problems
- All answers so far come from the mock model, which quotes passages; answer quality is untested
- No saved example answers yet; they need a real model (Phase 7)
- The evidence thresholds are provisional
- Vercel layout, cold start and function size are not yet verified on Vercel
- One database user for now; the restricted app user comes before deployment
- Words hyphenated across lines lose a real hyphen (`low-rank` can become `lowrank`)
- Section labels can be coarse
- Adding a paper waits for download and embedding inside the request
- Gemini and Groq free limits unconfirmed until keys exist
- Features 13 to 16 are not started

## Tooling on this machine
- Present: git, Node 22, Python 3.12, gitleaks 8.30, gh 2.108 and uv 0.14 (installed 2026-12-23)
- Missing: Docker, psql, Vercel CLI
