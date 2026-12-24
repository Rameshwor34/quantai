import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "BTC-X Chain Graph",
  description: "Tree and graph models for illicit transactions, before and after a market shutdown. Synthetic demo graph.",
  openGraph: { title: "BTC-X Chain Graph · QuantAI", description: "Tree and graph models for illicit transactions, before and after a market shutdown. Synthetic demo graph.", type: "website" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
