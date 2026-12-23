"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Collapsible } from "@astryxdesign/core/Collapsible";
import { FileInput } from "@astryxdesign/core/FileInput";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useState } from "react";
import { api, type Me } from "@/lib/api";

const MAX_BYTES = 4_000_000;

/** Signed-in users can ask about their own PDF. The server enforces every limit again. */
export function Upload({ onDone }: { onDone: () => void }) {
  const [signedIn, setSignedIn] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Me>("/api/me").then((me) => setSignedIn(me.role !== "guest")).catch(() => {});
  }, []);
  if (!signedIn) return null;

  async function send() {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`/api/upload?name=${encodeURIComponent(file.name)}`, {
        method: "POST",
        headers: { "content-type": "application/pdf" },
        body: file,
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail ?? "The upload did not work.");
      setFile(null);
      onDone();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Collapsible defaultIsOpen={false} trigger="Ask about your own PDF">
      <VStack gap={3}>
        <Banner status="warning" title="Do not upload confidential files"
          description="The text is sent to an AI service to answer your questions. Only you can see it here, and it is deleted after 24 hours." />
        <div className="measure">
          <FileInput label="PDF file, up to 4 MB and 40 pages" accept="application/pdf" maxSize={MAX_BYTES}
            value={file} onChange={(f) => setFile(Array.isArray(f) ? f[0] ?? null : f)} />
        </div>
        {error && <Banner status="error" title="Not added" description={error} />}
        <HStack><Button label="Upload" variant="primary" isDisabled={!file} isLoading={busy} onClick={send} /></HStack>
        <Text type="supporting" color="secondary">The file itself is not stored, only its text.</Text>
      </VStack>
    </Collapsible>
  );
}
