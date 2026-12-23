"""Write eval/questions.json and eval/contradiction_pairs.json.

Each expected source is (arXiv ID, phrase). The accepted pages are every page of that paper
whose text contains the phrase, read from the ingested library, so no page number is typed by
hand. Questions and labels were drafted by the AI assistant: status "ai_drafted" until a person
checks them. Run once after loading the library: python scripts/build_eval.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api")]

import psycopg  # noqa: E402
from devdb import url  # noqa: E402

# fmt: off
# ruff: noqa: E501  (one question per line reads better than wrapped)
SINGLE = [
    ("How much less storage does prefix-tuning need than full fine-tuning?", "2101.00190", "1000x"),
    (
        "How close is adapter tuning to full fine-tuning of BERT, and at what parameter cost?",
        "1902.00751",
        "0.4%",
    ),
    (
        "How does BitFit compare with DiffPruning on the validation sets?",
        "2106.10199",
        "DiffPruning",
    ),
    (
        "Does DoRA beat LoRA without slowing inference?",
        "2402.09353",
        "consistently outperforms LoRA",
    ),
    (
        "How does prompt tuning compare with model tuning?",
        "2104.08691",
        "gap relative to model tuning",
    ),
    (
        "Which hyperparameters did not carry over from 7B when tuning QLoRA on larger LLaMA models?",
        "2305.14314",
        "except learning rate and batch size",
    ),
    (
        "What compression ratios does LoftQ use in its 2-bit and 4-bit experiments?",
        "2310.08659",
        "25-30%",
    ),
    ("How much peak memory does KIVI save for Llama-2-7B?", "2402.02750", "2.6×"),
    (
        "Where does AQLM improve most over earlier quantization methods?",
        "2401.06118",
        "extreme 2-bit",
    ),
    (
        "Why does simple post-training quantization fail when output channels have very different weight ranges?",
        "1712.05877",
        "more than 100×",
    ),
    (
        "By how much does Deep Compression reduce network storage without losing accuracy?",
        "1510.00149",
        "35×",
    ),
    ("Which layers hold most of the parameters that Wanda prunes in LLMs?", "2306.11695", "99%"),
    (
        "What share of the budget did Sheared LLaMA need to match OpenLLaMA-3B-v2?",
        "2310.06694",
        "1/32",
    ),
    (
        "Can many attention heads be removed from the whole network with little effect?",
        "1905.10650",
        "removed with",
    ),
    (
        "How accurate is a distilled digit model on 3s it never saw in training?",
        "1503.02531",
        "98.6%",
    ),
    (
        "How much of BERT's performance does DistilBERT keep, and with how many fewer parameters?",
        "1910.01108",
        "97%",
    ),
    (
        "What fraction of FLOPs does TinyBERT4 need to match the 24-layer model's average score?",
        "1909.10351",
        "38.7%",
    ),
    ("How many parameters does MobileBERT-TINY have?", "2004.02984", "15M"),
    ("How much speedup do MEDUSA-1 and MEDUSA-2 give?", "2401.10774", "2.18×"),
    (
        "How much can H2O shrink the KV cache memory without hurting accuracy?",
        "2306.14048",
        "up to 5×",
    ),
    (
        "How did the authors test whether sink tokens added during pre-training help streaming?",
        "2309.17453",
        "160 million",
    ),
    ("What is the lottery ticket hypothesis?", "1803.03635", "lottery ticket hypothesis"),
    ("How does LLM.int8() treat outlier feature dimensions?", "2208.07339", "outlier feature"),
    (
        "What does GPTQ use to quantize large generative models after training?",
        "2210.17323",
        "second-order",
    ),
    (
        "What does SmoothQuant move from activations to weights?",
        "2211.10438",
        "quantization difficulty",
    ),
    ("Which weights does AWQ protect when quantizing?", "2306.00978", "salient"),
    ("What is NormalFloat quantization used for in QLoRA?", "2305.14314", "NormalFloat"),
    (
        "How does LongLoRA extend the context length cheaply?",
        "2309.12307",
        "shifted sparse attention",
    ),
    ("How does PagedAttention manage KV cache memory?", "2309.06180", "virtual memory"),
    ("What hardware property does FlashAttention take into account?", "2205.14135", "IO-aware"),
    (
        "Why does speculative decoding give samples from the same distribution as the large model?",
        "2211.17192",
        "rejection",
    ),
    (
        "What sits between multi-head and multi-query attention in GQA?",
        "2305.13245",
        "grouped-query",
    ),
    ("How does FlexGen run a large model on a single GPU?", "2303.06865", "disk"),
    ("How does AdaLoRA decide where to spend its parameter budget?", "2303.10512", "importance"),
]
MULTI = [
    (
        "Which methods quantize the KV cache or weights down to 2 bits?",
        [("2402.02750", "2bit"), ("2401.06118", "2-bit")],
    ),
    (
        "What approaches reduce the memory used by the KV cache at inference time?",
        [("2306.14048", "KV cache"), ("2402.02750", "KV cache")],
    ),
    (
        "Which works shrink BERT by distillation?",
        [("1910.01108", "distil"), ("1909.10351", "distil")],
    ),
    (
        "Which papers prune large language models in one shot?",
        [("2301.00774", "one-shot"), ("2306.11695", "prun")],
    ),
    (
        "Which methods speed up generation by predicting several tokens before verifying them?",
        [("2211.17192", "speculative"), ("2401.10774", "multiple")],
    ),
    (
        "Which works fine-tune by training only a very small set of parameters?",
        [("2106.10199", "bias"), ("2106.09685", "low-rank")],
    ),
    (
        "Which quantization methods handle outliers in transformer activations?",
        [("2208.07339", "outlier"), ("2211.10438", "outlier")],
    ),
]
COMPARE = [
    (
        "Compare how LoRA and prefix-tuning adapt a frozen model.",
        [("2106.09685", "low-rank"), ("2101.00190", "prefix")],
    ),
    (
        "What is the difference between GPTQ and AWQ?",
        [("2210.17323", "GPTQ"), ("2306.00978", "activation")],
    ),
    (
        "Compare DistilBERT and MobileBERT.",
        [("1910.01108", "distil"), ("2004.02984", "MobileBERT")],
    ),
    (
        "Compare the lottery ticket view of pruning with training pruned networks from scratch.",
        [("1803.03635", "winning ticket"), ("1810.05270", "from scratch")],
    ),
    ("How does QLoRA differ from LoRA?", [("2305.14314", "4-bit"), ("2106.09685", "low-rank")]),
    (
        "Compare paged attention with heavy-hitter eviction for serving.",
        [("2309.06180", "PagedAttention"), ("2306.14048", "heavy")],
    ),
    ("Compare adapter tuning with BitFit.", [("1902.00751", "adapter"), ("2106.10199", "bias")]),
]
FOLLOWUP = [
    ("What is LoRA?", "How much does it reduce GPU memory for GPT-3 175B?", "2106.09685", "350GB"),
    ("What is QLoRA?", "What size of model can it finetune on one GPU?", "2305.14314", "65B"),
    ("Tell me about DistilBERT.", "How much faster is it?", "1910.01108", "60% faster"),
    (
        "What is FlashAttention?",
        "Does its second version use parallelism better?",
        "2307.08691",
        "parallelism",
    ),
    (
        "What is KIVI?",
        "How does it treat keys and values differently?",
        "2402.02750",
        "per-channel",
    ),
    ("What does Medusa do?", "Does it need a separate draft model?", "2401.10774", "draft model"),
]
UNANSWERABLE = [
    "What is the boiling point of tungsten?",
    "Who won the 2022 football World Cup?",
    "How do I bake sourdough bread?",
    "What was Google's revenue last year?",
    "Which vaccine protects against measles?",
    "How does photosynthesis work in cacti?",
    "What is the capital of Mongolia?",
    "How do I change a car's brake pads?",
    "What did the library's papers find about protein folding accuracy on CASP?",
    "Which of these methods was tested on a quantum computer?",
    "What is the carbon footprint in tonnes of training GPT-5?",
    "How does LoRA affect the accuracy of medical X-ray diagnosis in hospitals?",
    "What licence fee do these authors charge for commercial use?",
    "What learning rate did the authors of AlphaGo use?",
]

# (arXiv ID, phrase) on each side, and the drafted label
L, D, U = "likely contradiction", "different conditions", "unclear"
PAIRS = [
    (("1803.03635", "randomly reinitialized"), ("1810.05270", "random"), L),
    (("1803.03635", "winning ticket"), ("1810.05270", "from scratch"), L),
    (("1803.03635", "initialization"), ("1810.05270", "inherited"), L),
    (("1810.05270", "fine-tuning"), ("1510.00149", "retrain"), L),
    (("1905.10650", "removed"), ("1905.10650", "majority"), U),
    (("2104.08691", "gap relative to model tuning"), ("2110.07602", "comparable"), L),
    (("2106.09685", "fine-tuning"), ("2101.00190", "comparable"), D),
    (("2402.09353", "outperforms LoRA"), ("2106.09685", "outperforms"), D),
    (("2306.00978", "outperforms"), ("2210.17323", "accuracy"), D),
    (("2401.06118", "outperforms"), ("2306.00978", "outperforms"), D),
    (("2308.13137", "outperforms"), ("2306.00978", "outperforms"), D),
    (("2305.14314", "NF4"), ("2208.07339", "8-bit"), D),
    (("2402.17764", "outperforms"), ("2210.17323", "3-bit"), D),
    (("1910.01108", "40%"), ("1909.10351", "smaller"), D),
    (("1910.01108", "97%"), ("2004.02984", "accuracy"), D),
    (("2306.11695", "magnitude"), ("2301.00774", "magnitude"), U),
    (("2205.14135", "speed"), ("2307.08691", "faster"), D),
    (("2211.17192", "speedup"), ("2401.10774", "speedup"), D),
    (("2306.14048", "KV cache"), ("2309.17453", "attention sink"), U),
    (("2305.13245", "multi-query"), ("1911.02150", "multi-head"), U),
    (("2303.15647", "LoRA"), ("2205.05638", "LoRA"), U),
    (("2310.08659", "quantization"), ("2309.14717", "quantization"), U),
]

database = psycopg.connect(url())


def source(arxiv_id: str, phrase: str) -> dict:
    rows = database.execute(
        "select distinct c.page_start, c.page_end from chunks c join papers p on p.id = c.paper_id "
        "where p.arxiv_id = %s and p.owner_id is null and c.text ilike %s",
        [arxiv_id, "%" + phrase.replace("%", r"\%") + "%"],
    ).fetchall()
    if not rows:
        raise SystemExit(f"phrase not found in {arxiv_id}: {phrase!r}")
    pages = sorted({p for start, end in rows for p in range(start, end + 1)})
    return {"arxiv_id": arxiv_id, "phrase": phrase, "pages": pages}


questions = []


def add(kind: str, number: int, question: str, expected: list, history=None):
    entry = {
        "id": f"{kind}-{number + 1}",
        "kind": kind,
        "split": "tune" if number % 2 == 0 else "test",  # tune on one half only
        "question": question,
        "expected": expected,
        "status": "ai_drafted",
    }
    if history:
        entry["history"] = history
    questions.append(entry)


for n, (q, paper, phrase) in enumerate(SINGLE):
    add("single", n, q, [source(paper, phrase)])
for kind, items in (("multi", MULTI), ("comparison", COMPARE)):
    for n, (q, sources) in enumerate(items):
        add(kind, n, q, [source(*s) for s in sources])
for n, (first, q, paper, phrase) in enumerate(FOLLOWUP):
    add("followup", n, q, [source(paper, phrase)], history=[[first, ""]])
for n, q in enumerate(UNANSWERABLE):
    add("unanswerable", n, q, [])

pairs = [
    {"id": n + 1, "a": source(*a), "b": source(*b), "label": label, "status": "ai_drafted"}
    for n, (a, b, label) in enumerate(PAIRS)
]
for name, data in [("questions", questions), ("contradiction_pairs", pairs)]:
    (ROOT / "eval" / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
print(len(questions), "questions,", len(pairs), "pairs")
