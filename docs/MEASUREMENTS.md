# Measurements

## Model fit (2026-12-23)

`python scripts/fit_test.py`, on the development laptop (Windows, 1 ONNX thread).

| Item | Value |
|---|---|
| Model files (embedder + reranker, int8) | 59 MB |
| Linux x86_64 runtime dependencies, installed | 194 MB |
| Model load, files cached | 178 ms |
| Embed one query | 4 ms |
| Rerank 20 passages of about 420 tokens | 1252 ms |
| Peak process memory | 249 MB |

Total about 253 MB against Vercel's 500 MB limit. With ONNX's memory arena on and no batching, peak memory was 1041 MB, so both were changed.

Reranking is the slow step. Phase 4 decides whether it earns its time.

The dependency size was measured with `uv pip install --target DIR --python-platform x86_64-manylinux_2_28 --python-version 3.12 -r <uv export --no-dev>`.

## Citation check (2026-12-23)

`scripts/check_citations.py`: 5 real arXiv papers gave 208 chunks. For 5 questions, the top citation's quote was found on its cited page by the script (5 of 5), and each rendered page was also inspected by eye by the AI assistant (5 of 5). No person has checked them yet. The mock LLM was used, so this tests retrieval and page tracking, not answer quality.

## Library ingest (2026-12-23)

`python scripts/load_local.py`: 80 of 80 papers ready, 0 skipped or failed, 3475 chunks, database 35 MB (local Postgres).

## Lighthouse and load, local production build (2026-12-23)

`sh scripts/measure.sh` with the 80-paper library and the mock model, on the development laptop. Lighthouse 13, default mobile simulation. **Not yet measured on the hosted site.**

| Page | Performance | Accessibility | Best practices | SEO |
|---|---|---|---|---|
| Ask | 97 | 100 | 100 | 100 |
| Search | 100 | 100 | 100 | 100 |
| Library | 99 | 100 | 100 | 100 |
| Compare | 99 | 100 | 100 | 100 |

The first run scored 63 to 88: compression was off (now on for everything except the answer stream), the paper lists rendered all 80 entries, and they loaded after the scripts (now rendered on the server, 20 a page).

autocannon, 10 connections for 15 s: home page median 44 ms at about 210 requests/s; `/api/library` median 30 ms at about 320/s; `/api/health` median 8 ms at about 1160/s. No model calls are involved.

## Hosted site (2026-12-23)

Lighthouse 13 against https://countercite-app.vercel.app, one run each, default mobile simulation.

| Page | Performance | Accessibility | Best practices | SEO |
|---|---|---|---|---|
| Ask | 90 | 100 | 100 | 100 |
| Library | 98 | 100 | 100 | 100 |
| Search | 98 | 100 | 100 | 100 |
| Compare | 99 | 100 | 100 | 100 |

Single requests, not percentiles: answers 6.3, 7.2 and 11.4 s (reranking 4.4 to 10 s of it, with 20
candidates; not repeated after the change to 12); search 20 to 29 s before the change that day and
7 to 13 s after; a cached repeat 0.6 s; health 0.4 to 0.8 s. The first `/api/library` request after
the first deploy took 121 s; not reproduced and not explained.
