"use client";

import { Link } from "@astryxdesign/core/Link";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useState } from "react";
import { safeUrl, type Citation } from "@/lib/api";

export const pages = (c: Citation) =>
  c.page_start === c.page_end ? `page ${c.page_start}` : `pages ${c.page_start}–${c.page_end}`;

export function Passage({ citation, active }: { citation: Citation; active?: boolean }) {
  const [whole, setWhole] = useState(false);
  return (
    <article className="evidence" data-active={active} id={`evidence-${citation.id}`}>
      <VStack gap={1}>
        <Text type="label">
          {citation.id.replace("P", "")}. {citation.title}
        </Text>
        <Text type="supporting" color="secondary">
          {citation.section}, {pages(citation)}
        </Text>
        <p className="quote" data-clamped={!whole}>{citation.quote}</p>
        {citation.quote.length > 320 && (
          <button type="button" className="textbutton" aria-expanded={whole} onClick={() => setWhole(!whole)}>
            {whole ? "Show less" : "Show the whole passage"}
          </button>
        )}
        {safeUrl(citation.url) ? (
          <Link href={citation.url} isExternalLink>Open the PDF at page {citation.page_start}</Link>
        ) : (
          <Text type="supporting" color="secondary">From your uploaded file, which is not kept.</Text>
        )}
      </VStack>
    </article>
  );
}

/** A small numbered button that stands for one passage. */
export function Marker({ id, active, onShow, onOpen }: {
  id: string;
  active: boolean;
  onShow: (id: string) => void;
  onOpen: (id: string) => void;
}) {
  return (
    <button
      type="button"
      className="cite"
      aria-pressed={active}
      aria-label={`Evidence ${id.replace("P", "")}`}
      onMouseEnter={() => onShow(id)}
      onFocus={() => onShow(id)}
      onClick={() => onOpen(id)}
    >
      {id.replace("P", "")}
    </button>
  );
}
