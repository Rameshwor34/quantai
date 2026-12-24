import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Method & data",
  description: "Hypotheses, leakage tests, dataset register, threats and references.",
  openGraph: { title: "Method & data · QuantAI", description: "Hypotheses, leakage tests, dataset register, threats and references.", type: "website" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
