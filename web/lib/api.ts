export type Citation = {
  id: string;
  title: string;
  section: string;
  page_start: number;
  page_end: number;
  quote: string;
  url: string;
};

export type TracePassage = {
  title: string;
  section: string;
  page_start: number;
  vector_rank: number | null;
  fulltext_rank: number | null;
  similarity: number;
  rerank_score: number | null;
  kept: boolean;
  preview: string;
};

export type Trace = {
  query: string;
  retried: boolean;
  ms: Record<string, number>;
  input_tokens: number;
  output_tokens: number;
  provider: string | null;
  passages: TracePassage[];
};

export type Answer = {
  answer: string;
  refused: boolean;
  citations: Citation[];
  closest: Citation[];
  trace?: Trace;
  cached?: boolean;
  unavailable?: string;
};

export type Paper = {
  id: number;
  arxiv_id: string;
  title: string;
  authors: string[];
  year: number;
  abstract: string;
  private: boolean;
  pdf_url: string;
};

export type Me = { role: "guest" | "user" | "admin"; name: string };

export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const response = await fetch(path, {
    method: method ?? (body === undefined ? "GET" : "POST"),
    headers: body === undefined ? undefined : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : null;
    const id = data.request_id ? ` (request ${data.request_id})` : "";
    throw new Error(detail ?? `The server could not do that${id}. Try again in a moment.`);
  }
  return data as T;
}

export type AskEvent =
  | { type: "step"; step: "search" | "retry" | "answer"; query?: string; sources?: Citation[] }
  | { type: "text"; text: string }
  | { type: "done"; result: Answer }
  | { type: "error"; request_id: string };

/** Read the answer stream (server-sent events over a POST). */
export async function askStream(body: unknown, onEvent: (event: AskEvent) => void, signal: AbortSignal) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) throw new Error("The question could not be sent. Try again.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let finished = false;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (!part.startsWith("data: ")) continue;
      const event = JSON.parse(part.slice(6)) as AskEvent;
      finished ||= event.type === "done" || event.type === "error";
      onEvent(event);
    }
  }
  if (!finished) throw new Error("The connection dropped before the answer finished.");
}

/** Only ever link to web addresses, whatever a data source sends. */
export const safeUrl = (url: string | null | undefined) => (url?.startsWith("https://") ? url : undefined);

export const paperIdsFromUrl = () =>
  (new URLSearchParams(window.location.search).get("papers") ?? "")
    .split(",")
    .map(Number)
    .filter((n) => Number.isInteger(n) && n > 0)
    .slice(0, 10);
