"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Pagination } from "@astryxdesign/core/Pagination";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { HStack } from "@astryxdesign/core/HStack";
import { useEffect, useState } from "react";
import { api, paperIdsFromUrl, type Paper } from "@/lib/api";

const PAGE = 20;

/** Pick 2 to 5 library papers, then run something on them. */
type Props = { action: string; busy: boolean; onRun: (ids: number[]) => void; initial: Paper[] | null };

export function Picker({ action, busy, onRun, initial }: Props) {
  const [papers, setPapers] = useState(initial);
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(1);
  const [chosen, setChosen] = useState<number[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setChosen(paperIdsFromUrl().slice(0, 5));
    api<{ papers: Paper[] }>("/api/library").then((d) => setPapers(d.papers)).catch((e) => setError(e.message));
  }, []);

  if (error) return <Banner status="error" title="The library did not load" description={error} />;
  if (!papers) return <Skeleton height={160} />;
  const shown = papers.filter((p) => chosen.includes(p.id) || p.title.toLowerCase().includes(filter.toLowerCase()));

  // chosen papers stay on screen whichever page is showing
  const rest = shown.filter((p) => !chosen.includes(p.id));
  const listed = [...shown.filter((p) => chosen.includes(p.id)), ...rest.slice((page - 1) * PAGE, page * PAGE)];

  return (
    <VStack gap={3}>
      <div className="measure">
        <TextInput label="Filter papers by title" value={filter} onChange={(value) => { setFilter(value); setPage(1); }} />
      </div>
      <div style={{ maxHeight: "18rem", overflowY: "auto" }} role="group" aria-label="Papers">
        {listed.map((p) => (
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
      {rest.length > PAGE && (
        <Pagination page={page} onChange={setPage} totalItems={rest.length} pageSize={PAGE} variant="compact" />
      )}
      <HStack gap={3} vAlign="center">
        <Button label={action} variant="primary" isLoading={busy} isDisabled={chosen.length < 2} onClick={() => onRun(chosen)} />
        <Text type="supporting" color="secondary">{chosen.length} of 5 chosen; pick at least 2.</Text>
      </HStack>
    </VStack>
  );
}
