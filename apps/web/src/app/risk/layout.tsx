import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Risk Studio",
  description: "Compare HRP, mean-variance, 1/N and minimum-CVaR portfolios on synthetic demo data.",
  openGraph: { title: "Risk Studio · QuantAI", description: "Compare HRP, mean-variance, 1/N and minimum-CVaR portfolios on synthetic demo data.", type: "website" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
