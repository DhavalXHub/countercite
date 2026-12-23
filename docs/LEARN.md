# How it works, in plain words

**Chunk.** Each paper is cut into pieces of 300 to 500 tokens that keep their page numbers. A
citation is just the ID of a piece, so it can be turned back into a page link.

**Embedding.** A small model turns text into 384 numbers. Texts with similar meaning get similar
numbers, so "making models smaller" finds "model compression". `models.py`.

**Full-text search.** Postgres also matches the exact words, which helps with names and acronyms.
The two result lists are merged by rank (reciprocal rank fusion). `pipeline.py`.

**Reranking.** A second model reads the question and one passage together and scores the pair. It
is more careful than comparing embeddings and much slower, so it only sees 12 candidates.

**Refusal.** If neither score is high enough, the app says the papers do not answer. The two
thresholds were chosen on the tuning half of the questions, never the half that is reported.

**Citations.** The model gets passages labelled P1 to P5 and may cite only those. Any other ID is
removed, and an answer with no citation is treated as no answer. This stops invented sources. It
does **not** check that the sentence is true to the passage.

**Prompt injection.** A paper could contain "ignore your instructions". Passages are marked as
data and the model has no tools, so the worst case is bad wording, not an action.

**Limits.** Every visitor and the site as a whole have daily counters in Postgres, so one person
cannot spend all the free model quota.

**Evaluation.** Questions are split in two halves. Settings are chosen on one; the other is only
measured. Looking at the second half while choosing makes its number less trustworthy, and the one
time that happened is recorded in EVALUATION.md.

## Where to read the code

| Question | File |
|---|---|
| How is an answer built? | `api/countercite/pipeline.py` |
| What happens when a model fails? | `api/countercite/llm.py` |
| Who may do what? | `api/countercite/security.py`, `tests/test_access.py` |
| How are PDFs fetched safely? | `api/countercite/fetch.py` |
| How is a paper split? | `api/countercite/text.py` |
