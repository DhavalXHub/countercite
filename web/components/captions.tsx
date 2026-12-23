import { Link } from "@astryxdesign/core/Link";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { safeUrl } from "@/lib/api";

export type Caption = { title: string; label: string; text: string; page: number; url: string };

export function Captions({ items }: { items: Caption[] }) {
  return (
    <VStack gap={3}>
      <Text color="secondary" display="block">
        Captions of figures and tables in the library. The tables and charts themselves are not read.
      </Text>
      {!items.length && <Text display="block">No caption matched those words.</Text>}
      {items.map((c) => (
        <article className="row" key={`${c.title}-${c.label}`}>
          <VStack gap={1}>
            <Text type="label">{c.label} · {c.title}</Text>
            <div className="measure"><Text>{c.text}</Text></div>
            {safeUrl(c.url) && <Link href={c.url} isExternalLink>Open the PDF at page {c.page}</Link>}
          </VStack>
        </article>
      ))}
    </VStack>
  );
}
