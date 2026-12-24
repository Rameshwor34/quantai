import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Real evidence",
  description: "What survives on real S&P 500, crypto, Bitcoin difficulty and Elliptic data once a backtest is honest.",
  openGraph: { title: "Real evidence · QuantAI", description: "What survives on real S&P 500, crypto, Bitcoin difficulty and Elliptic data once a backtest is honest.", type: "website" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
