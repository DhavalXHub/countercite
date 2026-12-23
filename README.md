# Countercite

Ask questions about research papers on making language models smaller and faster. Every claim in
an answer links to the passage and PDF page it came from, and the app says so when the papers do
not answer.

**Live: https://countercite-app.vercel.app**

A portfolio project built with an AI assistant (Claude Code). It runs entirely on free tiers, so it
is small and sometimes slow. **A citation shows where to check an answer, not that the answer is
right**; see [known problems](#known-problems).

![An answer with numbered citations beside the quoted passages](docs/screenshots/answer.png)

<p>
  <img src="docs/screenshots/home.png" width="70%" alt="Home page with saved example questions">
  <img src="docs/screenshots/phone.png" width="22%" alt="A cited passage opened on a phone">
</p>

## The problem

Reading many papers on one topic means finding which of them says what, and where. A chat model
answers fluently without showing its source. This app answers only from a fixed library of papers
and shows the passage and page for each claim, so a reader can check it.

## Features

- Cited answers with follow-up questions, and a "how this answer was made" trace of retrieval
- Refusal when the evidence is weak, showing the closest passages instead
- Search across the library, arXiv and OpenAlex; figure and table caption search
- Compare 2 to 5 papers side by side, with CSV and Markdown export
- Contradictions between two papers, and stated limitations and future work
- GitHub sign-in; signed-in users can upload a PDF, which is read and not kept
- Saved example answers, labelled as saved, for when the free model quota is used up

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Next.js on Vercel]
  B -->|/api| A[FastAPI function on Vercel]
  W -->|Better Auth sessions| D[(Neon Postgres + pgvector)]
  A --> D
  A --> M[ONNX embedder and reranker inside the function]
  A --> L[Groq, then Gemini]
  A --> S[arXiv and OpenAlex]
  G[GitHub Actions] -->|weekly new papers| D
```

## How an answer is made

```mermaid
flowchart TD
  Q[Question] --> R[Make it stand alone, split comparisons]
  R --> V[Vector search]
  R --> F[Full-text search]
  V --> X[Merge ranks, keep 12]
  F --> X
  X --> K[Cross-encoder rerank, keep 5]
  K --> E{Evidence strong enough?}
  E -->|no| W[Rewrite the query once and search again]
  W --> E2{Strong enough?}
  E2 -->|no| N[Say the papers do not answer]
  E -->|yes| G[Model writes from the 5 passages only]
  E2 -->|yes| G
  G --> C[Drop citation IDs that were not given]
  C --> U[Answer with quotes and PDF page links]
```

## Stack, and why

| Part | Choice | Why |
|---|---|---|
| Web | Next.js, React, TypeScript, Astryx | Server rendering and a ready accessible component set |
| API | FastAPI, Python 3.12 | The retrieval and PDF libraries are Python |
| Data | Neon Postgres with pgvector | One free database for vectors, full-text search, sessions and limits |
| Models | bge-small and MiniLM reranker, int8 ONNX | Small enough to run inside a serverless function for free |
| Language model | Groq `gpt-oss-120b`, then Gemini | Free tiers; either can fail or run out |
| Sign-in | Better Auth with GitHub | No passwords stored |

## Evaluation

33 held-out questions over the 80-paper library. **All questions and expected sources were drafted
by AI and have not been checked by a person**, so treat the numbers as indicative.

| Version | Recall@5 | Recall@5, single-fact | MRR | Correct refusals | Wrong refusals | p95 retrieval |
|---|---|---|---|---|---|---|
| A. Vector only | 0.85 | 0.94 | 0.61 | 5 of 7 | 0 of 26 | 14 ms |
| B. A + full-text search | 0.79 | 0.76 | 0.61 | 5 of 7 | 0 of 26 | 46 ms |
| C. B + reranking | 0.88 | 0.94 | 0.76 | 7 of 7 | 0 of 26 | 999 ms |
| D. C + rewriting and retry | not measured | not measured | not measured | not measured | not measured | not measured |

Citation accuracy: **not measured**. Times are retrieval only, on a laptop. Reranking's gain in
recall over plain vector search is about one question, too small to claim; its clear effect is on
refusing unanswerable questions. Method and failures: [docs/EVALUATION.md](docs/EVALUATION.md).

On the live site (a few single requests, not a p95): answers took 6 to 11 s and a new search 7 to
13 s. The first request after the first deploy took 121 s once; the cause is not known.

## Security

- Every protected request is checked on the server; guests and users are refused admin actions
- Parameterised SQL, nonce-based CSP, no raw HTML, host allowlist for PDF downloads
- Paper text and uploads are treated as data; the model has no tools and cannot invent a citation ID
- The app's database user cannot create or change tables
- CI runs tests, secret scanning, dependency audits and CodeQL; ZAP scans a throwaway copy actively
  and the live site passively

No independent person has reviewed it, and it is not claimed to be secure against everything.
Details and remaining risk: [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md). Report problems as
described in [SECURITY.md](SECURITY.md).

## Folders

```
api/countercite/   the API, retrieval pipeline and database migrations
web/               the Next.js app and browser tests
scripts/           loading, evaluation, backups and setup
tests/             Python tests
eval/              questions, contradiction pairs, saved examples
docs/              design, decisions, measurements, security, runbook
```

## Run it locally

Needs Python 3.12, Node 22, [uv](https://docs.astral.sh/uv/) and [gitleaks](https://github.com/gitleaks/gitleaks).
No API keys needed: a mock model that quotes passages is used.

```sh
uv sync
git config core.hooksPath .githooks
uv run python scripts/load_local.py     # fetches the library, about 15 minutes, once
uv run python scripts/run_local.py      # API on :8000

cd web && npm ci && npm run build
DATABASE_URL="$(cd .. && uv run python scripts/devdb.py)" BETTER_AUTH_SECRET=local-development-only-secret-0123456789 npm start
```

Settings are listed with comments in [.env.example](.env.example). Deploying and rolling back:
[docs/RUNBOOK.md](docs/RUNBOOK.md).

## Tests

```sh
uv run pytest        # 218 tests on a temporary Postgres
cd web && npm run e2e   # browser tests; stop local servers first
```

## Free-tier limits

| Limit | What happens |
|---|---|
| 3 live questions a day for a guest, 15 signed in, 80 for the whole site | A message; saved examples and reading still work |
| Groq and Gemini daily and per-minute limits | The next provider is tried, then saved examples |
| Vercel Hobby, Neon Free | The site can slow down or pause; the database sleeps when idle |

All limits and sources: [docs/SERVICE_LIMITS.md](docs/SERVICE_LIMITS.md).

## Known problems

- **Cited answers can be wrong.** While preparing examples, four generated answers said something
  their cited page does not say. How often this happens has not been measured.
- Some answerable questions are refused.
- Search and reranking are slow on one free CPU.
- Uploads and signed-in features have automated tests but have not been tried on the live site.
- Words hyphenated across lines can lose a real hyphen (`low-rank` becomes `lowrank`).

## Next

Finish version D and citation accuracy, have a person check the questions, and test the claims in
each answer against their passages before showing it.

## Licence

All rights reserved. No open-source licence is granted. Papers belong to their authors; the app
links to PDFs on arXiv and does not host them.
