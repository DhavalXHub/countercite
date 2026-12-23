"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Heading } from "@astryxdesign/core/Heading";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useState } from "react";
import { Passage } from "@/components/evidence";
import { Picker } from "@/components/picker";
import { api, type Paper, type Citation } from "@/lib/api";

type Side = { claim: string; citation: Citation; conditions: Record<string, string> };
type Result = { unavailable?: string; pairs?: { a: Side; b: Side; label: string }[] };

const LABEL: Record<string, string> = {
  "likely contradiction": "Likely contradiction",
  "different conditions": "Different conditions",
  unclear: "Unclear",
};

function Claim({ side }: { side: Side }) {
  return (
    <VStack gap={3}>
      <Text type="large" display="block">{side.claim}</Text>
      <dl className="conditions">
        {Object.entries(side.conditions).map(([name, value]) => (
          <div key={name}>
            <dt>{name === "model" ? "Model size" : name[0].toUpperCase() + name.slice(1)}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <Passage citation={{ ...side.citation, id: side.citation.id }} />
    </VStack>
  );
}

export function ContradictionsView({ initial }: { initial: Paper[] | null }) {
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(ids: number[]) {
    setBusy(true);
    setError("");
    try {
      setResult(await api<Result>("/api/contradictions", { paper_ids: ids }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <VStack gap={5}>
        <VStack gap={2}>
          <Heading level={1}>Contradictions</Heading>
          <div className="measure">
            <Text color="secondary">
              Claims that appear to disagree, with the evidence and conditions of each. No side is declared right.
              A model finds these pairs, so read both passages before relying on one.
            </Text>
          </div>
        </VStack>
        <Picker initial={initial} action="Find disagreements" busy={busy} onRun={run} />
        {error && <Banner status="error" title="The search for disagreements failed" description={error} />}
        {result?.unavailable && <Banner status="warning" title="Unavailable" description={result.unavailable} />}
        {result?.pairs?.length === 0 && (
          <EmptyState title="No disagreement found" description="The passages compared do not appear to conflict." />
        )}
        {result?.pairs?.map((pair, i) => (
          <section className="rule" key={i}>
            <VStack gap={3}>
              <Heading level={2}>{LABEL[pair.label] ?? "Unclear"}</Heading>
              <div className="pair">
                <Claim side={pair.a} />
                <Claim side={pair.b} />
              </div>
            </VStack>
          </section>
        ))}
      </VStack>
    </div>
  );
}
