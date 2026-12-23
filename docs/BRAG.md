# Portfolio text

Only measured numbers. The work was AI-assisted; do not claim to have written it alone, and only
claim parts you can explain (see INTERVIEW.md).

## Resume bullets

- Built and deployed, with an AI coding assistant, a cited question-answering app over 80+ research
  papers (Next.js, FastAPI, Postgres/pgvector) running entirely on free tiers.
- Evaluated retrieval on 33 held-out questions (AI-drafted): reranked hybrid search reached
  Recall@5 0.88 and refused 7 of 7 unanswerable questions.
- Fitted the embedding and reranking models into a serverless function (peak memory 1041 MB to
  249 MB) with role tests, CI security checks and a rehearsed rollback.

## LinkedIn post

I put Countercite online: ask a question about research on smaller, faster language models and each
claim links to the page it came from. Built with Claude Code, on free tiers only.

The most useful lesson: a citation does not make an answer right. I saw answers that cited the
correct page and still misread it, so the app says to check the source, and verifying claims is
what comes next. https://countercite-app.vercel.app

## Two-minute demo

1. (20 s) Home page: what it is, and that answers come only from these papers.
2. (40 s) Open a saved example; click a citation; open the PDF at that page.
3. (20 s) Ask the boiling point of tungsten: it refuses and shows the closest passages.
4. (20 s) Open "How this answer was made": the ranks and scores.
5. (20 s) Evaluation page: what was measured and what was not.

Before a live demo, check the quota: guests get three live questions a day.
