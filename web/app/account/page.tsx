"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Chat = { id: number; title: string; created: string };

export default function Account() {
  const [chats, setChats] = useState<Chat[] | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const load = () => api<{ chats: Chat[] }>("/api/chats").then((d) => setChats(d.chats)).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  return (
    <div className="page">
      <VStack gap={5}>
        <Heading level={1}>Your account</Heading>
        {error && <Banner status="warning" title="Account" description={error} />}
        {chats && (
          <>
            <VStack gap={2}>
              <Heading level={2}>Saved questions</Heading>
              {!chats.length && <Text>Questions you ask while signed in are saved here.</Text>}
              {chats.map((c) => (
                <div className="row" key={c.id}>
                  <HStack gap={3} hAlign="between" vAlign="center">
                    <Text>{c.title}</Text>
                    <Button label="Delete" variant="ghost" onClick={() => api(`/api/chats/${c.id}`, undefined, "DELETE").then(load)} />
                  </HStack>
                </div>
              ))}
            </VStack>
            <VStack gap={2}>
              <Heading level={2}>Delete account</Heading>
              <Text>This removes your sign-in, saved questions and private papers. It cannot be undone.</Text>
              <HStack gap={2}>
                {confirming ? (
                  <>
                    <Button label="Yes, delete everything" variant="destructive"
                      onClick={() => api("/api/account", undefined, "DELETE").then(() => location.assign("/")).catch((e) => setError(e.message))} />
                    <Button label="Keep my account" onClick={() => setConfirming(false)} />
                  </>
                ) : (
                  <Button label="Delete my account" onClick={() => setConfirming(true)} />
                )}
              </HStack>
            </VStack>
          </>
        )}
      </VStack>
    </div>
  );
}
