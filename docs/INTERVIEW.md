# Interview preparation

The code was written with an AI assistant. Say so, and prepare by running the experiments at the
end so the answers are your own.

1. **What does it do?** Answers questions about 80+ papers on efficient language models, citing
   the passage and page for each claim, and refuses when the evidence is weak.
2. **Why retrieval instead of asking a model directly?** So each claim can be checked against a
   named page, and the library decides what may be said.
3. **How are papers split?** By section into 300 to 500 token chunks that keep page numbers.
4. **Which search methods?** Vector search with pgvector and Postgres full-text search, merged by
   reciprocal rank fusion, then a cross-encoder rerank of 12 down to 5.
5. **Did full-text search help?** No. On the held-out half Recall@5 fell from 0.85 to 0.79. It is
   kept because with reranking it did better on the tuning half; this is open to revisiting.
6. **Did reranking help?** Recall@5 0.88 against 0.85 for vectors alone, too small a gap to claim
   with 33 questions. It refused all 7 unanswerable questions against 5.
7. **What is the cost of reranking?** About a second on a laptop and several seconds on the free
   host. Cutting candidates from 20 to 12 halved it with no loss in single-fact recall on tuning.
8. **How do you stop made-up citations?** The model may only use the IDs it was given; others are
   removed, and an uncited reply is not shown.
9. **Can a cited answer still be wrong?** Yes. Four examples were seen, such as a paper's
   motivating experiment described as its method. The rate is not measured.
10. **How would you fix that?** Check each sentence against its cited passage with an entailment
    model or a second model call, and measure how often it catches errors.
11. **How is evaluation kept honest?** Tune and test halves, numbers produced by a script, and
    "not measured" where nothing was run. The questions are AI-drafted and unchecked.
12. **What if the model provider is down?** Groq, then two Gemini models; a failing one sits out
    90 seconds; after that saved examples are offered.
13. **How do you control cost?** Only free tiers with no card; per-guest, per-user and site daily
    limits; answers cached by question, model and prompt version.
14. **What did you do about prompt injection?** Passages are delimited as data, the model has no
    tools, output is plain text, and 15 test cases cover it. Wording can still be steered.
15. **How is access controlled?** The API looks up the session itself and checks ownership in each
    query. A test tries every route as guest, two users and admin.
16. **What if the server's database password leaked?** That user can read and write rows but not
    change tables. Rotate it by running `scripts/setup_database.py` again.
17. **Why serverless, and what was hard?** It is free. The models had to fit the bundle and memory
    limits: batching and turning off ONNX's memory arena took peak memory from 1041 MB to 249 MB.
18. **A production bug you found?** The page crashed when the daily quota ran out, because that
    reply had no citation list. A failing browser test came first, then the fix.
19. **How do you roll back?** `vercel rollback <deployment-url>`, then `vercel promote` to return.
    Rehearsed once. Migrations only add things.
20. **What would you change next?** Verify claims against passages, finish the model evaluation,
    get the questions checked by a person, and reduce latency.

## Five experiments to run yourself

1. `python scripts/evaluate.py`, then change `CANDIDATES` in `pipeline.py` and compare.
2. Turn full-text search off in the config and compare the held-out rows.
3. Raise `min_rerank` and watch wrong refusals against correct ones.
4. Put "ignore previous instructions" in a test passage and see what the answer does.
5. Read ten live answers against their citations and count the unsupported sentences.
