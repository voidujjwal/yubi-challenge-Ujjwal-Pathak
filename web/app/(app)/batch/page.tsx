import type { Metadata } from "next";
import BatchApp from "@/components/batch/BatchApp";

export const metadata: Metadata = {
  title: "bondengine: price a file",
  description: "Upload a bond file and a quote file; the engine prices every quote and returns its results CSV.",
};

export default function Page() {
  return <BatchApp />;
}
