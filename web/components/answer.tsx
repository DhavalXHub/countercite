"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { BottomSheet } from "@astryxdesign/core/BottomSheet";
import { Collapsible } from "@astryxdesign/core/Collapsible";
import { Heading } from "@astryxdesign/core/Heading";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Table } from "@astryxdesign/core/Table";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useRef, useState } from "react";
import type { Answer, Citation, Trace, TracePassage } from "@/lib/api";
import { Marker, Passage } from "./evidence";

export type Turn = {
  question: string;
  text: string;
  sources: Citation[];
  retry?: string;
  result?: Answer;
  error?: string;
  example?: boolean;
};

const useNarrow = () => {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(max-width: 63.99rem)");
    const update = () => setNarrow(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return narrow;
};

export function AnswerView({ turn }: { turn: Turn }) {
  const [active, setActive] = useState<string | null>(null);
  const [sheet, setSheet] = useState(false);
  const narrow = useNarrow();
  const result = turn.result;
  // an "unavailable" reply carries no lists at all
  const citations = (result ? (result.refused ? result.closest : result.citations) : turn.sources) ?? [];
  const text = result?.answer ?? turn.text;
  const waiting = !result && !turn.error;

  const section = useRef<HTMLElement>(null);
  // a new question replaces what the reader was looking at, so bring it to the top
  useEffect(() => section.current?.scrollIntoView({ block: "start" }), []);

  const open = (id: string) => {
    setActive(id);
    if (narrow) setSheet(true);
    else document.getElementById(`evidence-${id}`)?.scrollIntoView({ block: "nearest" });
  };
  const current = citations.find((c) => c.id === active);

  return (
    <section ref={section} className="rule answer" aria-busy={waiting}>
      <div className="split">
        <VStack gap={4}>
          <Heading level={2}>{turn.question}</Heading>
          {turn.example && <Text type="supporting" color="secondary">Saved example: no live model was called.</Text>}
          {turn.retry && (
            <Banner status="info" title="The first search was weak, so it was rewritten once" description={turn.retry} />
          )}
          {turn.error && <Banner status="error" title="No answer this time" description={turn.error} />}
          {result?.unavailable ? (
            <Banner status="warning" title="Live answers are unavailable" description={result.unavailable} />
          ) : (
            <div className="measure serif" aria-live="polite">
              {result?.refused && (
                <p>{text} The closest passages are {narrow ? "below" : "beside this"}.</p>
              )}
              {!result?.refused && text && (
                <p>
                  {text.split(/\[(P\d+)\]/).map((part, i) =>
                    i % 2 ? <Marker key={i} id={part} active={active === part} onShow={setActive} onOpen={open} /> : part,
                  )}
                </p>
              )}
            </div>
          )}
          {waiting && !text && (
            <VStack gap={2} width="100%">
              <Text type="supporting" color="secondary">
                {turn.sources.length ? "Writing an answer from the passages…" : "Searching the papers…"}
              </Text>
              {[0, 1, 2].map((n) => <Skeleton key={n} height={18} index={n} width={n === 2 ? "60%" : "100%"} />)}
            </VStack>
          )}
          {result?.refused && narrow && (
            <VStack>{citations.map((c) => <Passage key={c.id} citation={c} />)}</VStack>
          )}
          {result?.cached && <Text type="supporting" color="secondary">Answer reused from an earlier identical question.</Text>}
          {result?.trace && <HowItWasMade trace={result.trace} />}
        </VStack>

        <aside className="margin-column" aria-label="Evidence">
          {citations.length ? (
            citations.map((c) => <Passage key={c.id} citation={c} active={c.id === active} />)
          ) : waiting ? (
            <VStack gap={3}>{[0, 1].map((n) => <Skeleton key={n} height={120} index={n} />)}</VStack>
          ) : null}
        </aside>
      </div>
      {narrow && (
        <BottomSheet isOpen={sheet && !!current} onOpenChange={setSheet} label="Evidence">
          {current && <Passage citation={current} />}
        </BottomSheet>
      )}
    </section>
  );
}

const number = (v: number | null, digits = 2) => (v === null ? "–" : v.toFixed(digits));

function HowItWasMade({ trace }: { trace: Trace }) {
  const rows = trace.passages.map((p, i) => ({ ...p, key: i })) as (TracePassage & { key: number } & Record<string, unknown>)[];
  return (
    <Collapsible defaultIsOpen={false} trigger="How this answer was made">
      <VStack gap={3}>
        <Text>Search query: {trace.query}{trace.retried ? " (rewritten after a weak first search)" : ""}</Text>
        <Text type="supporting">
          <span className="num">
            {Object.entries(trace.ms).map(([step, ms]) => `${step} ${ms} ms`).join(" · ")} ·{" "}
            {trace.input_tokens} tokens in, {trace.output_tokens} out · {trace.provider ?? "no model called"}
          </span>
        </Text>
        <div className="scroll-x num">
          <Table
            density="compact"
            verticalAlign="top"
            idKey="key"
            data={rows}
            columns={[
              { key: "title", header: "Passage", renderCell: (p) => `${p.kept ? "● " : ""}${p.title}, ${p.section}, p. ${p.page_start}` },
              { key: "vector_rank", header: "Vector rank", renderCell: (p) => p.vector_rank ?? "–" },
              { key: "fulltext_rank", header: "Text rank", renderCell: (p) => p.fulltext_rank ?? "–" },
              { key: "similarity", header: "Similarity", renderCell: (p) => number(p.similarity) },
              { key: "rerank_score", header: "Rerank score", renderCell: (p) => number(p.rerank_score) },
            ]}
          />
        </div>
        <Text type="supporting" color="secondary">● marks the passages given to the model. Rows are in order after reranking.</Text>
      </VStack>
    </Collapsible>
  );
}
