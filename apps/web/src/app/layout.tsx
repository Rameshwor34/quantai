import type { Metadata, Viewport } from "next";
import "./globals.css";
import SiteHeader from "@/components/SiteHeader";
import SiteFooter from "@/components/SiteFooter";
import PrivateWorkspaceBoundary from "@/components/PrivateWorkspaceBoundary";
import WebConnectionRecovery from "@/components/WebConnectionRecovery";

export const metadata: Metadata = {
  title: { default: "Backtest Lab · QuantAI", template: "%s · QuantAI" },
  description:
    "QuantAI (roadmap F7): how much of a machine-learning trading edge survives point-in-time data, purged validation, trading costs and multiple-testing correction. Research and education only. Not financial advice. No live trading or mining.",
  openGraph: { title: "QuantAI", description: "How much of a trading edge survives an honest backtest?", type: "website" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#05090c",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-ink-950 font-sans text-mist antialiased">
        <a
          href="#content"
          className="qa-skip-link sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-money focus:px-3 focus:py-2 focus:text-ink-950"
        >
          Skip to content
        </a>
        <WebConnectionRecovery />
        <div className="qa-app-shell flex min-h-screen flex-col">
          <SiteHeader />
          <div id="content" tabIndex={-1} className="flex-1 outline-none"><PrivateWorkspaceBoundary>{children}</PrivateWorkspaceBoundary></div>
          <SiteFooter />
        </div>
      </body>
    </html>
  );
}
