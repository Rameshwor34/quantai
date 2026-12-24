import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "MineAI Desk",
  description: "Miner margin, break-even tariff and loss probability. Simulation only.",
  openGraph: { title: "MineAI Desk · QuantAI", description: "Miner margin, break-even tariff and loss probability. Simulation only.", type: "website" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
