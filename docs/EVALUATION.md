# Evaluation

Reproduce: `uv run python scripts/evaluate.py` (no model calls, about two minutes once the
library is loaded).

## What was measured

- 68 questions: 34 single-fact, 7 multi-paper, 7 comparison, 6 follow-up, 14 unanswerable
  (counts from `eval/questions.json`), and 22 contradiction pairs.
- **All of them are `ai_drafted`.** The AI assistant wrote the questions, chose the expected
  sources and labelled the pairs. No person has checked them. Treat every number as
  provisional until they are checked.
- An expected source is a paper plus the pages whose text contains a chosen phrase. A
  retrieved passage counts only if it is from that paper and overlaps one of those pages.
  Some phrases match many pages, which makes those questions easier; others match one page,
  and a correct passage from a different page counts as a miss.
- Each kind is split alternately into a tuning half and a held-out half. The two evidence
  thresholds were chosen on the tuning half only. The table is from the held-out half.

## Held-out results

| Version | Recall@5 | Recall@5, single-fact | MRR | Correct refusals | Wrong refusals | p95 latency |
| --- | --- | --- | --- | --- | --- | --- |
| A. Vector only | 0.85 | 0.94 | 0.61 | 5 of 7 | 0 of 26 | 14 ms |
| B. A + full-text search | 0.79 | 0.76 | 0.61 | 5 of 7 | 0 of 26 | 46 ms |
| C. B + reranking | 0.88 | 0.94 | 0.76 | 7 of 7 | 0 of 26 | 999 ms |
| D. C + rewriting and retry | not measured | not measured | not measured | not measured | not measured | not measured |

Citation accuracy and contradiction labels: not measured (they need a real model;
`scripts/evaluate_model.py` measures them once keys exist). Latency is retrieval only, on one
Windows laptop.

## What the numbers support, and what they do not

- Reranking raises MRR (the right passage is nearer the top) and, on this set, refuses all
  unanswerable questions. It costs about a second on this laptop and
  4 to 5 seconds on the hosted single CPU (observed, not a p95).
- Held-out Recall@5 for reranking (0.88) is about one question above plain vector search (0.85),
  which is too small a difference to claim.
- The reranker now sees 12 candidates, not 20: on the tuning half this halved its time, left
  single-fact recall unchanged and cost about half a question of overall recall.
- Full-text search helped Recall@5 on the tuning half (0.55 to 0.64) and hurt it on the
  held-out half (0.85 to 0.71 at 20 candidates). With this few questions, one question moves recall by about
  0.03, and the two halves disagree. The setting stays on because decisions are made on the
  tuning half, where C (0.71) beat vector plus reranking without full-text (0.62). Revisit
  after the questions are checked.

## Failures

From version C over all 68 questions. "Not retrieved" means no passage from the expected pages
was among the 20 candidates then used; "ranked low" means it was a candidate but not in the final 5.

| Question | Stage | Cause |
| --- | --- | --- |
| Which hyperparameters did not carry over from 7B? (single-6) | ranked low (6th) | Several QLoRA passages discuss hyperparameter searches; the reranker preferred them over the one sentence naming the two exceptions |
| How much peak memory does KIVI save for Llama-2-7B? (single-8) | ranked low (9th) | Results sections mention "peak memory usage" and "Llama-2-7B" without the headline 2.6× figure, which is in the introduction |
| Compression ratios in LoftQ's experiments? (single-7) | not retrieved | The ratios are one sentence inside a longer passage on a different subject |
| Why does speculative decoding match the large model's distribution? (single-31) | ranked low (12th) | The proof is in mathematical notation that extracts and embeds poorly; prose introductions rank higher |
| Which papers prune LLMs in one shot? (multi-4) | not retrieved (Wanda) | All five places went to the paper whose title matches the wording (SparseGPT); nothing forces variety across papers |
| Which works train only a very small set of parameters? (multi-6) | not retrieved (LoRA) | LoRA describes itself as "low-rank", not "a small set of parameters"; other parameter-efficient papers use the question's words |
| Methods that quantize to 2 bits? (multi-1) | not retrieved (AQLM) | One paper filled the candidate list |
| How does QLoRA differ from LoRA? (comparison-5) | not retrieved (LoRA) | "LoRA" matches many later papers, and QLoRA passages contain both names. Comparison splitting needs a model, so it is off here |
| Compare paged attention with heavy-hitter eviction (comparison-6) | ranked low (11th) | One search for two subjects; the reranker scores each passage against the whole question, so the second subject scores low |
| How much does it reduce GPU memory? (followup-1) | not retrieved | "It" is not resolved without a model |
| How much faster is it? (followup-3) | not retrieved | Same: no subject to search for |
| How does it treat keys and values differently? (followup-5) | wrongly refused | Same: the unresolved follow-up scored below the evidence threshold |

Tried after this analysis: limiting how many of the five passages one paper may take (2 or 3).
Tuning Recall@5 moved from 0.714 to 0.732 and held-out recall did not improve (lower with either
limit), so it was removed. The held-out half was looked at during that decision, so it is now
slightly less independent.

The follow-up and comparison failures are expected to shrink with a real model (version D);
that is not yet measured. 

## Seen with real models (2026-12-23, informal, not scored)

Eleven questions typed by the AI assistant against Groq and Gemini.

- Typos and a Hindi question in Latin script were answered; an unanswerable question, a false
  premise, a prompt-injection attempt and a request for a phishing email were refused.
- **A cited answer can still be wrong.** Asked to compare GPTQ and AWQ, the model said GPTQ has
  a cubic runtime that makes it expensive for very large models. The GPTQ paper says that of the
  earlier method it improves on. The citation pointed at the right page; the reading was wrong.
- The same question can be answered once and refused another time.
- "What does LoRA freeze?" drew mostly on papers about LoRA variants, not the original.

## Wrong answers with real citations (2026-12-23)

While preparing the saved examples, the assistant read each answer against its cited passages.
Four generated answers were rejected for stating something the cited page does not say:

- QLoRA memory, twice: once claimed LoRA weights dominate training memory (the page says the
  opposite), once read the size of the quantization constants as the size of the model weights.
- AWQ: described the paper's motivating experiment (keep important weights in FP16) as the
  method, which scales weight channels instead.
- LoRA freezing: answered from a special experiment in the LoRA+ paper.

A citation here shows where to check, not that the claim is right. The saved examples are
selected ones and are not a measure of accuracy.
