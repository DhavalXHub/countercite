# Progress

## Done
- Phases 0 to 5: ingestion, cited answers, hybrid search, web app, evaluation of A to C, hardening
- Phase 6: accounts and keys created by the owner
- Phase 7: database, library, deployment, live checks, saved examples, rollback rehearsal, weekly job
- Phase 8: README, diagrams, learning, interview and portfolio documents

## Pending
- Version D, citation accuracy and contradiction labels (8 of 33 questions saved; see RUNBOOK)
- A person checking the `ai_drafted` questions and pairs
- Signed-in features tried by hand on the live site
- A Ponytail review and a Humanizer pass were not run
- `OPENALEX_API_KEY` is not set (search works without it)

## Known problems
- Cited answers can misstate their passage; the rate is not measured
- Some answerable questions are refused
- New searches take 7 to 13 s and answers 6 to 11 s on the free host
- Words hyphenated across lines can lose a real hyphen
