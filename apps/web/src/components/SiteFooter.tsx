export default function SiteFooter() {
  return (
    <footer className="mt-10 border-t border-white/[0.06] bg-ink-950/60">
      <div className="mx-auto flex max-w-7xl flex-col gap-1.5 px-4 py-5 text-[11px] leading-relaxed text-faint sm:px-6 md:flex-row md:items-center md:justify-between">
        <p className="text-muted">
          QuantAI · F7 · Research and education only. Not financial advice. No live trading or mining.
        </p>
        <p className="flex gap-4 text-muted">
          <a className="underline underline-offset-2 hover:text-mist" href="https://rameshwor34.github.io/quantai/">
            Project guide
          </a>
          <a className="underline underline-offset-2 hover:text-mist" href="https://github.com/Rameshwor34/quantai">
            Source code
          </a>
        </p>
        <p className="num text-[10px] uppercase tracking-[0.12em]">
          Demo pages use synthetic data · no raw data · no Elliptic rows
        </p>
      </div>
    </footer>
  );
}
