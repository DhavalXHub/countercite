"use client";

import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Link } from "@astryxdesign/core/Link";
import { Text } from "@astryxdesign/core/Text";
import { TextArea } from "@astryxdesign/core/TextArea";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useRef, useState } from "react";
import { AnswerView, type Turn } from "@/components/answer";
import { api, askStream, paperIdsFromUrl, type Answer, type Paper } from "@/lib/api";

const QUESTIONS = [
  "How does QLoRA cut the memory needed for fine-tuning?",
  "Which pruning methods work on large language models in one shot?",
  "How does speculative decoding speed up generation without changing the output?",
];

export default function Ask() {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [papers, setPapers] = useState<Paper[] | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [examples, setExamples] = useState<{ question: string; result: Answer }[]>([]);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    setSelected(paperIdsFromUrl());
    api<{ papers: Paper[] }>("/api/library").then((d) => setPapers(d.papers)).catch(() => setPapers([]));
    api<{ examples: { question: string; result: Answer }[] }>("/api/examples")
      .then((d) => setExamples(d.examples))
      .catch(() => {});
  }, []);

  async function ask(text: string) {
    const asked = text.trim();
    if (!asked || busy) return;
    const history = turns
      .filter((t) => t.result && !t.result.unavailable)
      .slice(-3)
      .map((t) => ({ question: t.question, answer: t.result!.answer.slice(0, 4000) }));
    const index = turns.length;
    const update = (change: (turn: Turn) => Partial<Turn>) =>
      setTurns((all) => all.map((t, i) => (i === index ? { ...t, ...change(t) } : t)));
    setTurns((all) => [...all, { question: asked, text: "", sources: [] }]);
    setQuestion("");
    setBusy(true);
    abort.current = new AbortController();
    try {
      await askStream(
        { question: asked, history, paper_ids: selected },
        (event) => {
          if (event.type === "text") update((t) => ({ text: t.text + event.text }));
          if (event.type === "step" && event.step === "retry") update(() => ({ retry: event.query }));
          if (event.type === "step" && event.sources) update(() => ({ sources: event.sources }));
          if (event.type === "done") update(() => ({ result: event.result }));
          if (event.type === "error") update(() => ({ error: `Something went wrong (request ${event.request_id}).` }));
        },
        abort.current.signal,
      );
    } catch (error) {
      const stopped = abort.current.signal.aborted;
      update(() => ({ error: stopped ? "Stopped." : (error as Error).message }));
    } finally {
      setBusy(false);
    }
  }

  const showExample = (e: { question: string; result: Answer }) =>
    setTurns((all) => [...all, { question: e.question, text: "", sources: [], result: e.result, example: true }]);
  const chosen = papers?.filter((p) => selected.includes(p.id)) ?? [];

  return (
    <div className="page">
      <VStack gap={6}>
        {turns.length === 0 && (
          <VStack gap={2}>
            <Heading level={1}>Ask the papers</Heading>
            <div className="measure">
              <Text color="secondary">
                Every claim in an answer links to the passage and PDF page it came from. If the papers do not say,
                you are told so.
              </Text>
            </div>
          </VStack>
        )}

        {turns.map((turn, i) => <AnswerView key={i} turn={turn} />)}

        <form className="measure" onSubmit={(e) => { e.preventDefault(); ask(question); }}>
          <VStack gap={2}>
            <TextArea
              label={turns.length ? "Ask a follow-up" : "Your question"}
              value={question}
              onChange={(v) => setQuestion(v.slice(0, 500))}
              onKeyDown={(e: React.KeyboardEvent) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); ask(question); }
              }}
              placeholder="For example: what does LoRA freeze?"
              rows={2}
            />
            <HStack gap={2} vAlign="center" hAlign="between">
              <Text type="supporting" color="secondary">
                {chosen.length
                  ? `Asking ${chosen.length} selected ${chosen.length === 1 ? "paper" : "papers"}`
                  : papers
                    ? `Asking all ${papers.length} papers in the library`
                    : "Loading the library…"}
                {chosen.length > 0 && <> · <Link href="/" onClick={() => setSelected([])}>use all</Link></>}
              </Text>
              {busy ? (
                <Button label="Stop" onClick={() => abort.current?.abort()} />
              ) : (
                <Button label="Ask" type="submit" variant="primary" isDisabled={!question.trim()} />
              )}
            </HStack>
          </VStack>
        </form>

        {turns.length === 0 && (
          <div className="split">
            <VStack gap={4}>
              <VStack gap={2}>
                <Heading level={2}>Try one of these</Heading>
                {examples.map((e) => (
                  <button type="button" className="textbutton" key={e.question} onClick={() => showExample(e)}>
                    {e.question} (saved example)
                  </button>
                ))}
                {QUESTIONS.filter((q) => !examples.some((e) => e.question === q)).map((q) => (
                  <button type="button" className="textbutton" key={q} onClick={() => ask(q)}>
                    {q}
                  </button>
                ))}
              </VStack>
            </VStack>
            <VStack gap={2}>
              <Heading level={2}>In the library</Heading>
              {papers?.slice(0, 8).map((p) => (
                <div className="row" key={p.id}>
                  <Text type="label">{p.title}</Text>
                  <Text type="supporting" color="secondary" display="block">
                    {p.authors[0]}{p.authors.length > 1 ? " and others" : ""}, {p.year}
                  </Text>
                </div>
              ))}
              {papers && <Link href="/library">See all {papers.length} papers</Link>}
            </VStack>
          </div>
        )}
      </VStack>
    </div>
  );
}
