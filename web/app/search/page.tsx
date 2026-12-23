"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Link } from "@astryxdesign/core/Link";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { useState } from "react";
import { Captions, type Caption } from "@/components/captions";
import { api, safeUrl } from "@/lib/api";

type Item = {
  arxiv_id: string | null;
  paper_id: number | null;
  title: string;
  authors: string[];
  year: number | null;
  abstract: string;
  source: string;
  pdf_url: string | null;
  url: string | null;
};
type Result = { items: Item[]; total: number; page: number; failed_sources: string[] };

export default function Search() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState({ year_from: "", year_to: "", author: "", topic: "" });
  const [result, setResult] = useState<Result | null>(null);
  const [captions, setCaptions] = useState<Caption[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [added, setAdded] = useState<Record<string, number | "busy">>({});

  async function search(page = 1) {
    if (query.trim().length < 2) return;
    setBusy(true);
    setError("");
    setCaptions(null);
    const body: Record<string, unknown> = { query: query.trim(), page };
    if (filters.year_from) body.year_from = Number(filters.year_from);
    if (filters.year_to) body.year_to = Number(filters.year_to);
    if (filters.author) body.author = filters.author;
    if (filters.topic) body.topic = filters.topic;
    try {
      setResult(await api<Result>("/api/search", body));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function add(arxivId: string) {
    setAdded((a) => ({ ...a, [arxivId]: "busy" }));
    setError("");
    try {
      const { paper_id } = await api<{ paper_id: number }>("/api/papers", { arxiv_id: arxivId });
      setAdded((a) => ({ ...a, [arxivId]: paper_id }));
    } catch (e) {
      setAdded(({ [arxivId]: _, ...rest }) => rest);
      setError((e as Error).message);
    }
  }

  async function findCaptions() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setCaptions((await api<{ captions: Caption[] }>("/api/captions", { query: query.trim() })).captions);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const field = (name: keyof typeof filters, label: string) => (
    <TextInput label={label} value={filters[name]} onChange={(v) => setFilters((f) => ({ ...f, [name]: v }))} />
  );
  const addedIds = Object.values(added).filter((v): v is number => typeof v === "number");

  return (
    <div className="page">
      <VStack gap={5}>
        <Heading level={1}>Search papers</Heading>
        <form className="measure" onSubmit={(e) => { e.preventDefault(); search(); }}>
          <VStack gap={3}>
            <TextInput label="Words or a phrase" value={query} onChange={setQuery} placeholder="making models smaller" />
            <div className="filters">
              {field("year_from", "From year")}
              {field("year_to", "To year")}
              {field("author", "Author")}
              {field("topic", "Topic, such as cs.LG")}
            </div>
            <HStack gap={2} wrap="wrap">
              <Button label="Search" type="submit" variant="primary" isLoading={busy} isDisabled={query.trim().length < 2} />
              <Button label="Search figure and table captions" isDisabled={busy || query.trim().length < 2} onClick={findCaptions} />
            </HStack>
          </VStack>
        </form>

        {addedIds.length > 0 && (
          <Banner status="success" title={`${addedIds.length} added to your papers`}
            endContent={<Link href={`/?papers=${addedIds.join(",")}`}>Ask about them</Link>} />
        )}
        {error && <Banner status="error" title="That did not work" description={error} />}
        {result?.failed_sources.length ? (
          <Banner status="warning" title={`${result.failed_sources.join(" and ")} did not respond`} description="These results may be incomplete." />
        ) : null}
        {busy && <VStack gap={3}>{[0, 1, 2].map((n) => <Skeleton key={n} height={120} index={n} />)}</VStack>}
        {!busy && captions && <Captions items={captions} />}
        {!busy && result?.total === 0 && <EmptyState title="Nothing matched" description="Try other words or remove a filter." />}

        {!busy && result?.items.map((item, i) => (
          <article className="row" key={`${item.arxiv_id ?? item.title}-${i}`}>
            <VStack gap={1}>
              <Heading level={3} accessibilityLevel={2}>{item.title}</Heading>
              <Text type="supporting" color="secondary" display="block">
                {item.authors.slice(0, 4).join(", ")}{item.authors.length > 4 ? " and others" : ""}
                {item.year ? `, ${item.year}` : ""} · {item.source}
              </Text>
              <div className="measure clamp"><Text>{item.abstract || "No abstract available."}</Text></div>
              <HStack gap={4} vAlign="center" wrap="wrap">
                {safeUrl(item.pdf_url) && <Link href={item.pdf_url!} isExternalLink>Open PDF</Link>}
                {!item.pdf_url && safeUrl(item.url) && <Link href={item.url!} isExternalLink>Publisher page (no free PDF)</Link>}
                {item.paper_id ? (
                  <Link href={`/?papers=${item.paper_id}`}>In the library: ask about it</Link>
                ) : item.arxiv_id && typeof added[item.arxiv_id] === "number" ? (
                  <Link href={`/?papers=${added[item.arxiv_id]}`}>Added: ask about it</Link>
                ) : item.arxiv_id ? (
                  <Button label="Add to assistant" isLoading={added[item.arxiv_id] === "busy"} onClick={() => add(item.arxiv_id!)} />
                ) : null}
              </HStack>
            </VStack>
          </article>
        ))}

        {result && result.total > 15 && (
          <HStack gap={3} vAlign="center">
            <Button label="Previous" isDisabled={result.page <= 1 || busy} onClick={() => search(result.page - 1)} />
            <Text>Page {result.page} of {Math.ceil(result.total / 15)}</Text>
            <Button label="Next" isDisabled={result.page * 15 >= result.total || busy} onClick={() => search(result.page + 1)} />
          </HStack>
        )}
      </VStack>
    </div>
  );
}
