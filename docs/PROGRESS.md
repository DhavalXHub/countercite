# Progress

## Done
- Phase 0: documents, service limits, gitleaks hook, public repo and security settings
- Phase 1 (part): model fit test, ingestion, vector retrieval + rerank, cited answers with a mock LLM, `/api/ask`, 27 tests including end to end, 5 citations checked against their pages

## Next
- CI workflow (needs the `workflow` token scope), then the `main` ruleset, CodeQL and Dependabot version updates
- Check the Next.js + Python layout on Vercel
- Phase 2

## Blocked
- Pushing CI workflows: `gh auth refresh -h github.com -s workflow`

## Known problems
- Retrieval can rank a title and author block above the abstract (lottery ticket question)
- Section labels can be coarse, for example a figure caption labelled with the surrounding section
- Words hyphenated across lines lose a real hyphen (`low-rank` can become `lowrank`)
- `/api/ask` has no rate limit or sign-in yet (Phase 3); it is not deployed
- One database user for now; the restricted app user comes before deployment
- Vercel layout and cold start not yet verified
- Gemini free-tier request limits and Groq free-plan limits unconfirmed until keys exist
- Live Gemini cannot be served to EEA, UK or Swiss visitors

## Tooling on this machine
- Present: git, Node 22, Python 3.12, gitleaks 8.30, gh 2.108 and uv 0.14 (installed 2026-12-23)
- Missing: Docker, psql, Vercel CLI
