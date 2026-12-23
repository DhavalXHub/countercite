"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Link } from "@astryxdesign/core/Link";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useState } from "react";
import { Picker } from "@/components/picker";
import { api, type Paper, safeUrl, type Citation } from "@/lib/api";

type Fact = { text: string; citations: Citation[] };
type Result = {
  unavailable?: string;
  rows?: { paper_id: number; title: string; facts: Record<string, Fact> }[];
  csv?: string;
  markdown?: string;
};

type Gaps = { unavailable?: string; gaps?: { gap: string; citations: Citation[] }[] };

const FIELDS = ["method", "datasets", "metrics", "results", "limitations"];

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

export function CompareView({ initial }: { initial: Paper[] | null }) {
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [gaps, setGaps] = useState<Gaps | null>(null);
  const [finding, setFinding] = useState(false);

  async function findGaps() {
    setFinding(true);
    setError("");
    try {
      setGaps(await api<Gaps>("/api/gaps", { paper_ids: result!.rows!.map((r) => r.paper_id) }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setFinding(false);
    }
  }

  async function run(ids: number[]) {
    setBusy(true);
    setError("");
    setGaps(null);
    try {
      setResult(await api<Result>("/api/compare", { paper_ids: ids }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <VStack gap={5}>
        <Heading level={1}>Compare papers</Heading>
        <Picker initial={initial} action="Compare" busy={busy} onRun={run} />
        {error && <Banner status="error" title="The comparison failed" description={error} />}
        {result?.unavailable && <Banner status="warning" title="Unavailable" description={result.unavailable} />}
        {result?.rows && (
          <VStack gap={3}>
            <HStack gap={2}>
              <Button label="Download CSV" onClick={() => download("comparison.csv", result.csv!, "text/csv")} />
              <Button label="Download Markdown" onClick={() => download("comparison.md", result.markdown!, "text/markdown")} />
            </HStack>
            <div className="scroll-x" tabIndex={0} role="region" aria-label="Comparison table">
              <table className="compare">
                <thead>
                  <tr>
                    <th scope="col">Field</th>
                    {result.rows.map((r) => <th scope="col" key={r.paper_id}>{r.title}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {FIELDS.map((field) => (
                    <tr key={field}>
                      <th scope="row">{field[0].toUpperCase() + field.slice(1)}</th>
                      {result.rows!.map((r) => {
                        const fact = r.facts[field];
                        return (
                          <td key={r.paper_id}>
                            <Text display="block" color={fact.citations.length ? "primary" : "secondary"}>{fact.text}</Text>
                            {fact.citations.map((c) => (
                              <Text key={c.id} type="supporting" display="block">
                                <Link href={safeUrl(c.url)} isExternalLink>Page {c.page_start}</Link>
                              </Text>
                            ))}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <HStack>
              <Button label="Find open problems in these papers" isLoading={finding} onClick={findGaps} />
            </HStack>
            {gaps?.unavailable && <Banner status="warning" title="Unavailable" description={gaps.unavailable} />}
            {gaps?.gaps && (
              <VStack gap={3}>
                <Heading level={2}>Open problems the papers state</Heading>
                {!gaps.gaps.length && <Text display="block">The passages found state no limitations or future work.</Text>}
                {gaps.gaps.map((g, i) => (
                  <VStack key={i} gap={1}>
                    <Text display="block">{g.gap}</Text>
                    {g.citations.map((c) => (
                      <Text key={c.id} type="supporting" display="block">
                        {safeUrl(c.url) ? (
                          <Link href={c.url} isExternalLink>{c.title}, page {c.page_start}</Link>
                        ) : `${c.title}, page ${c.page_start}`}
                      </Text>
                    ))}
                  </VStack>
                ))}
              </VStack>
            )}
          </VStack>
        )}
      </VStack>
    </div>
  );
}
