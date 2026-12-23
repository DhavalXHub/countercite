import pytest
from countercite import ingest, pipeline
from countercite.llm import LLMResult, MockLLM
from countercite.pipeline import Config, fuse, keep_each_paper
from countercite.text import chunk_pages
from fixtures import PAPERS, arxiv_client


@pytest.fixture
def library(conn):
    ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    return conn


class Recorder(MockLLM):
    """The mock, plus a log of which tasks were asked for and scripted replies."""

    def __init__(self, **replies):
        self.replies, self.tasks = replies, []

    def generate(self, system, prompt):
        task = {
            pipeline.REWRITE: "rewrite",
            pipeline.STANDALONE: "standalone",
            pipeline.SPLIT: "split",
        }.get(system, "answer")
        self.tasks.append(task)
        if task in self.replies:
            return LLMResult(self.replies[task], "recorder", 1, 1)
        return super().generate(system, prompt)


def test_fusion_favours_items_both_searches_found():
    assert fuse([[1, 2, 3], [3, 4]])[0] == 3
    assert set(fuse([[1, 2, 3], [3, 4]])) == {1, 2, 3, 4}


def test_every_selected_paper_is_represented():
    ranked = [{"paper_id": 1, "n": i} for i in range(5)] + [{"paper_id": 2, "n": 9}]
    kept = keep_each_paper(ranked, [1, 2], 3)
    assert [(p["paper_id"], p["n"]) for p in kept] == [(1, 0), (1, 1), (2, 9)]


def test_front_matter_is_dropped_when_there_is_an_abstract():
    pages = ["A Title\nJane Doe, Some University\nAbstract\nWe study pruning."]
    assert [c.section for c in chunk_pages(pages, lambda s: len(s.split()))] == ["Abstract"]


def test_fulltext_search_finds_an_exact_term_and_can_be_switched_off(library):
    on = pipeline.ask(library, "Magnitude pruning?", MockLLM(), config=Config())
    assert any(p["fulltext_rank"] for p in on["trace"]["passages"])
    off = pipeline.ask(library, "Magnitude pruning?", MockLLM(), config=Config(fulltext=False))
    assert not any(p["fulltext_rank"] for p in off["trace"]["passages"])


def test_reranking_can_be_switched_off(library):
    trace = pipeline.ask(library, "Magnitude pruning?", MockLLM(), config=Config(rerank=False))[
        "trace"
    ]
    assert all(p["rerank_score"] is None for p in trace["passages"])
    assert "rerank" not in trace["ms"]


@pytest.mark.parametrize("rerank", [True, False])
def test_unanswerable_question_is_refused_without_calling_the_model(library, rerank):
    llm = Recorder()
    result = pipeline.ask(
        library,
        "What is the boiling point of tungsten?",
        llm,
        config=Config(rerank=rerank, rewrite=False),
    )
    assert result["refused"] is True
    assert result["answer"] == pipeline.REFUSAL
    assert result["citations"] == []
    assert result["closest"], "a refusal still shows the closest passages"
    assert llm.tasks == []


def test_weak_retrieval_rewrites_and_retries_once(library):
    llm = Recorder(rewrite="How does LoRA keep the original weights frozen?")
    result = pipeline.ask(library, "tungsten boiling point", llm, config=Config())
    assert llm.tasks == ["rewrite", "answer"]
    assert result["trace"]["retried"] is True
    assert result["trace"]["query"] == "How does LoRA keep the original weights frozen?"
    assert result["refused"] is False

    llm = Recorder(rewrite="melting point of granite")
    result = pipeline.ask(library, "tungsten boiling point", llm, config=Config())
    assert llm.tasks == ["rewrite"], "at most one retry"
    assert result["refused"] is True


def test_follow_up_is_made_standalone_using_history(library):
    llm = Recorder(standalone="How does LoRA keep the original weights frozen?")
    history = [("What is LoRA?", "An adapter method.")]
    result = pipeline.ask(library, "And the weights?", llm, history=history, config=Config())
    assert llm.tasks[0] == "standalone"
    assert result["trace"]["query"] == "How does LoRA keep the original weights frozen?"


def test_comparison_is_split_and_both_sides_are_retrieved(library):
    llm = Recorder(
        split="How does LoRA keep weights frozen?\nHow does magnitude pruning remove weights?"
    )
    result = pipeline.ask(library, "Compare LoRA versus pruning", llm, config=Config())
    assert llm.tasks[0] == "split"
    assert {p["title"] for p in result["trace"]["passages"] if p["kept"]} == {
        "Low Rank Adapters",
        "Pruning Networks",
    }


def test_answers_can_be_limited_to_selected_papers(library):
    paper = library.execute("select id from papers where title = 'Pruning Networks'").fetchone()[0]
    result = pipeline.ask(
        library, "How are weights handled?", MockLLM(), paper_ids=[paper], config=Config()
    )
    assert {p["title"] for p in result["trace"]["passages"]} == {"Pruning Networks"}


def test_trace_reports_scores_times_tokens_and_provider(library):
    trace = pipeline.ask(library, "Magnitude pruning?", MockLLM(), config=Config())["trace"]
    assert {"retrieve", "rerank", "generate"} <= set(trace["ms"])
    assert trace["provider"] == "mock"
    assert trace["input_tokens"] > 0
    first = trace["passages"][0]
    assert {"vector_rank", "similarity", "rerank_score", "kept"} <= set(first)
