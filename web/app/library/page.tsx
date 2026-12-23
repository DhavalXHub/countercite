import type { Metadata } from "next";
import { LibraryView } from "@/components/library-view";
import { publicLibrary } from "@/lib/public-library";

export const metadata: Metadata = { title: "Library" };

export default async function Page() {
  return <LibraryView initial={await publicLibrary()} />;
}
