"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { HStack } from "@astryxdesign/core/HStack";
import { useEffect, useState } from "react";
import { api, paperIdsFromUrl, type Paper } from "@/lib/api";

/** Pick 2 to 5 library papers, then run something on them. */
export function Picker({ action, busy, onRun }: { action: string; busy: boolean; onRun: (ids: number[]) => void }) {
  const [papers, setPapers] = useState<Paper[] | null>(null);
  const [filter, setFilter] = useState("");
  const [chosen, setChosen] = useState<number[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setChosen(paperIdsFromUrl().slice(0, 5));
    api<{ papers: Paper[] }>("/api/library").then((d) => setPapers(d.papers)).catch((e) => setError(e.message));
  }, []);

  if (error) return <Banner status="error" title="The library did not load" description={error} />;
  if (!papers) return <Skeleton height={160} />;
  const shown = papers.filter((p) => chosen.includes(p.id) || p.title.toLowerCase().includes(filter.toLowerCase()));

  return (
    <VStack gap={3}>
      <div className="measure">
        <TextInput label="Filter papers by title" value={filter} onChange={setFilter} />
      </div>
      <div style={{ maxHeight: "18rem", overflowY: "auto" }} role="group" aria-label="Papers">
        {shown.map((p) => (
          <div className="row" key={p.id}>
            <CheckboxInput
              label={`${p.title} (${p.year})`}
              value={chosen.includes(p.id)}
              isDisabled={!chosen.includes(p.id) && chosen.length >= 5}
              onChange={(on) => setChosen((c) => (on ? [...c, p.id] : c.filter((id) => id !== p.id)))}
            />
          </div>
        ))}
        {!shown.length && <Text>No paper title contains “{filter}”.</Text>}
      </div>
      <HStack gap={3} vAlign="center">
        <Button label={action} variant="primary" isLoading={busy} isDisabled={chosen.length < 2} onClick={() => onRun(chosen)} />
        <Text type="supporting" color="secondary">{chosen.length} of 5 chosen; pick at least 2.</Text>
      </HStack>
    </VStack>
  );
}
