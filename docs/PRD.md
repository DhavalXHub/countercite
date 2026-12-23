# Countercite: product requirements

**Pitch:** It compares research papers, shows where they disagree, and backs every claim with a source.

**Users:** students and researchers. Recruiters are the second audience: a guest must see something impressive within 30 seconds, with no login or upload.

**Out of scope:** payments, passwords, team accounts, fine-tuning, a separate vector or graph database, microservices, Kubernetes.

## Acceptance tests (must-have features)

| # | Feature | Passes when |
|---|---|---|
| 1 | Search | A query returns 10 to 20 results per page with title, authors, year, abstract and source; year, author and topic filters narrow them; "making models smaller" ranks a quantization or pruning paper in the top 10. |
| 2 | Open and add | "Open PDF" links to the original host; a paper with no legal free PDF shows abstract and publisher link only; "Add to assistant" makes it askable; selecting over the limit is refused with a message. |
| 3 | Library | 50 to 100 topic papers are present; an interrupted ingest resumes; a second run adds no chunks for an unchanged version. |
| 4 | Cited chat | The answer streams; every factual claim has a citation that opens the exact passage and the PDF page; a follow-up is resolved against the earlier turn; an unknown passage ID is rejected. |
| 5 | Refusal | An unanswerable question yields "the selected papers do not answer this" plus the closest passages. |
| 6 | Summary card | Problem, method, datasets, results and limitations each have a page citation or "not stated". |
| 7 | Comparison | 2 to 5 papers give a table where every cell is cited or "not stated"; 1 or 6 papers are refused; CSV and Markdown exports match the table and CSV cells cannot run as spreadsheet formulas. |
| 8 | Contradictions | Each pair shows evidence and conditions for both sides and one of *likely contradiction*, *different conditions*, *unclear*; no winner is named. |
| 9 | Retry | A weak first retrieval triggers exactly one rewrite, and the UI says so; a second weak result does not retry. |
| 10 | How it was made | The panel shows rewritten query, passages, scores before and after rerank, time per step, tokens and provider. |
| 11 | Evaluation page | Numbers match the file written by the evaluation script; missing values show "not measured". |
| 12 | Roles | Guest, user A, user B and admin are tested against every endpoint; A cannot read or change B's data; only admin changes the shared library or turns live AI off; daily limits are enforced by the server. |

Features 13 to 16 (gap finder, table and figure search, weekly update, PDF upload) start only after all the above pass.

## After the must-haves

| Feature | Accepted when | Test |
|---|---|---|
| 13 Research gaps | Every listed gap cites a given passage | `tests/test_features.py` |
| 14 Figure and table captions | A caption is found with a link to its page; mentions are not captions | `tests/test_features.py` |
| 15 Weekly library update | Adds only new papers, never past the cap | `tests/test_features.py` |
| 16 PDF upload | Signed in only, limits and type checked, private, gone after 24 hours | `tests/test_features.py`, `web/e2e/app.spec.ts` |
