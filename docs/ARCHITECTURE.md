# Architecture

Planned design. Items marked *verify* have not been run yet.

```
Browser ── Next.js (React, Astryx) ── Vercel
   │            └─ Better Auth ──────────┐
   └── /api ── FastAPI (Python function) ─┼── Neon Postgres + pgvector
                 │  ONNX embed + rerank   │
                 │  LLM: Gemini | Groq | mock | Ollama
                 └─ arXiv, OpenAlex
GitHub Actions: CI, offline ingestion, weekly update
```

## Approaches considered

1. **One Vercel project, Next.js plus Python functions, models inside the function.** One origin, no extra service. Risk: cold starts and bundle size. **Chosen**, subject to the Phase 1 fit test. *verify*
2. Same, but a hosted embedding API. Smaller bundle, but search then depends on another quota. Fallback if the fit test fails.
3. A separate always-on Python server. Free hosts sleep or ask for a card. Rejected.

## RAG pipeline

Ingest: metadata → PDF (rate limited) → text per page → clean → split by section → 300 to 500 token chunks, keeping pages → prefix title and section → embed → store. Failed extraction skips the paper and logs why.

Answer: validate → standalone question → split comparisons → vector search and Postgres full-text search in parallel → reciprocal rank fusion → rerank about 20 to 5 (each selected paper represented) → evidence check → at most one rewrite and retry → generate → reject unknown citation IDs.

Each step has a config switch so evaluation can compare versions.

## Trust boundaries

- FastAPI checks every protected request itself: it verifies the signed session cookie and looks the session up in Postgres. *verify* against Better Auth's docs.
- Two database users: migrations own the schema; the app can only read and write rows.
- Paper text, uploads and model output are data: never instructions, never raw HTML.

## Provider routing

Country from Vercel's request header. EEA, UK, CH or unknown: Groq, then saved examples. Elsewhere: Gemini, then Groq, then saved examples.
