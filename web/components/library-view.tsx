"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Collapsible } from "@astryxdesign/core/Collapsible";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Link } from "@astryxdesign/core/Link";
import { Pagination } from "@astryxdesign/core/Pagination";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useState } from "react";
import { Upload } from "@/components/upload";
import { Passage } from "@/components/evidence";
import { api, safeUrl, type Citation, type Paper } from "@/lib/api";

type Card = { unavailable?: string; facts?: Record<string, { text: string; citations: Citation[] }> };

function Summary({ id }: { id: number }) {
  const [card, setCard] = useState<Card | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = () => {
    setBusy(true);
    setError("");
    api<Card>("/api/summary", { paper_id: id }).then(setCard).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };
  if (!card?.facts) {
    return (
      <VStack gap={2}>
        {error && <Banner status="error" title="No summary" description={error} />}
        {card?.unavailable && <Banner status="warning" title="Unavailable" description={card.unavailable} />}
        <HStack><Button label="Summarise this paper" isLoading={busy} onClick={load} /></HStack>
      </VStack>
    );
  }
  return (
    <VStack gap={3}>
      {["problem", "method", "datasets", "results", "limitations"].map((name) => (
        <VStack key={name} gap={1}>
          <Text type="label">{name[0].toUpperCase() + name.slice(1)}</Text>
          <Text display="block">{card.facts![name].text}</Text>
          {card.facts![name].citations.map((c) => (
            <Collapsible key={c.id} defaultIsOpen={false} trigger={`Evidence, page ${c.page_start}`}>
              <Passage citation={c} />
            </Collapsible>
          ))}
        </VStack>
      ))}
    </VStack>
  );
}

const PAGE = 20;

export function LibraryView({ initial }: { initial: Paper[] | null }) {
  const [papers, setPapers] = useState(initial);
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(1);
  const [chosen, setChosen] = useState<number[]>([]);
  const [error, setError] = useState("");

  const load = () => api<{ papers: Paper[] }>("/api/library").then((d) => setPapers(d.papers)).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const remove = (id: number) =>
    api(`/api/papers/${id}`, undefined, "DELETE").then(load).catch((e) => setError(e.message));
  const shown = papers?.filter((p) =>
    `${p.title} ${p.authors.join(" ")} ${p.year}`.toLowerCase().includes(filter.toLowerCase()),
  );
  const query = chosen.join(",");
  const onPage = shown?.slice((page - 1) * PAGE, page * PAGE);

  return (
    <div className="page">
      <VStack gap={5}>
        <VStack gap={2}>
          <Heading level={1}>Library</Heading>
          <Text color="secondary">
            Efficient fine-tuning and inference for language models. Select papers to ask about them or compare them.
          </Text>
        </VStack>
        <Upload onDone={load} />
        <div className="measure">
          <TextInput label="Filter by title, author or year" value={filter} onChange={(value) => { setFilter(value); setPage(1); }} />
        </div>
        {chosen.length > 0 && (
          <HStack gap={3} vAlign="center" wrap="wrap">
            <Text type="label">{chosen.length} selected (up to 10)</Text>
            <Link href={`/?papers=${query}`}>Ask about them</Link>
            {chosen.length >= 2 && chosen.length <= 5 && <Link href={`/compare?papers=${query}`}>Compare</Link>}
            {chosen.length >= 2 && chosen.length <= 5 && <Link href={`/contradictions?papers=${query}`}>Find disagreements</Link>}
          </HStack>
        )}
        {error && <Banner status="error" title="That did not work" description={error} />}
        {!papers && !error && <VStack gap={3}>{[0, 1, 2, 3].map((n) => <Skeleton key={n} height={96} index={n} />)}</VStack>}
        <VStack>
          {onPage?.map((p) => (
            <article className="row" key={p.id}>
              <VStack gap={1}>
                <CheckboxInput
                  label={`Select ${p.title}`}
                  isLabelHidden
                  value={chosen.includes(p.id)}
                  isDisabled={!chosen.includes(p.id) && chosen.length >= 10}
                  onChange={(on) => setChosen((c) => (on ? [...c, p.id] : c.filter((id) => id !== p.id)))}
                />
                <Heading level={3} accessibilityLevel={2}>{p.title}</Heading>
                <Text type="supporting" color="secondary" display="block">
                  {p.authors.slice(0, 4).join(", ")}{p.authors.length > 4 ? " and others" : ""}{p.authors.length ? ", " : ""}{p.year}
                  {p.private ? (p.pdf_url ? " · only you can see this" : " · your upload, deleted after 24 hours") : " · arXiv"}
                </Text>
                <div className="measure clamp"><Text>{p.abstract}</Text></div>
                <HStack gap={4} vAlign="center" wrap="wrap">
                  {safeUrl(p.pdf_url) && <Link href={p.pdf_url} isExternalLink>Open PDF</Link>}
                  {p.private && <Button label="Remove" variant="ghost" onClick={() => remove(p.id)} />}
                </HStack>
                <Collapsible defaultIsOpen={false} trigger="Summary card">
                  <Summary id={p.id} />
                </Collapsible>
              </VStack>
            </article>
          ))}
        </VStack>
        {shown && shown.length > PAGE && (
          <Pagination page={page} onChange={setPage} totalItems={shown.length} pageSize={PAGE} variant="compact" />
        )}
        {shown?.length === 0 && <Text>No paper matches “{filter}”.</Text>}
      </VStack>
    </div>
  );
}
