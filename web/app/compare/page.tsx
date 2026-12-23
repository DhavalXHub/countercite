import type { Metadata } from "next";
import { CompareView } from "@/components/compare-view";
import { publicLibrary } from "@/lib/public-library";

export const metadata: Metadata = { title: "Compare" };

export default async function Page() {
  return <CompareView initial={await publicLibrary()} />;
}
