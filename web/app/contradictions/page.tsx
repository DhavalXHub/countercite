import type { Metadata } from "next";
import { ContradictionsView } from "@/components/contradictions-view";
import { publicLibrary } from "@/lib/public-library";

export const metadata: Metadata = { title: "Contradictions" };

export default async function Page() {
  return <ContradictionsView initial={await publicLibrary()} />;
}
