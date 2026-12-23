# Measurements

## Model fit (2026-12-23)

`python scripts/fit_test.py`, on the development laptop (Windows, 1 ONNX thread). **Not yet measured on Vercel.**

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
