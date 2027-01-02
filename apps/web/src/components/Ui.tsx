"use client";

import {useState,type ReactNode} from "react";

export function Panel({
  title,
  subtitle,
  right,
  children,
  className = "",
  bodyClassName = "p-4 sm:p-5",
  scrollRegionLabel,
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  right?: ReactNode;
  children?: ReactNode;
  className?: string;
  bodyClassName?: string;
  scrollRegionLabel?: string;
}) {
  return (
    <section
      className={`min-w-0 rounded-xl border border-white/[0.07] bg-ink-850/80 shadow-panel backdrop-blur-sm ${className}`}
    >
      {title || right ? (
        <header className="flex flex-wrap items-start justify-between gap-2 border-b border-white/[0.06] px-4 py-3 sm:px-5">
          <div>
            {title ? (
              <h2 className="text-[13px] font-medium uppercase tracking-[0.12em] text-mist">{title}</h2>
            ) : null}
            {subtitle ? <p className="mt-1 text-xs text-muted">{subtitle}</p> : null}
          </div>
          {right ? <div className="flex flex-wrap items-center gap-2">{right}</div> : null}
        </header>
      ) : null}
      <div className={bodyClassName} role={scrollRegionLabel ? "region" : undefined} aria-label={scrollRegionLabel} tabIndex={scrollRegionLabel ? 0 : undefined}>{children}</div>
    </section>
  );
}

export function Badge({
  children,
  tone = "neutral",
  className = "",
}: {
  children: ReactNode;
  tone?: "neutral" | "amber" | "teal" | "red" | "muted";
  className?: string;
}) {
  const tones: Record<string, string> = {
    neutral: "border-white/10 bg-white/[0.03] text-mist",
    amber: "border-money/40 bg-money/10 text-money",
    teal: "border-risk/40 bg-risk/10 text-risk",
    red: "border-alert/50 bg-alert/10 text-red-300",
    muted: "border-white/10 bg-white/[0.02] text-muted",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.1em] ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function StatTile({
  label,
  value,
  hint,
  tone = "neutral",
  delta,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "neutral" | "amber" | "teal" | "red";
  delta?: ReactNode;
}) {
  const toneClass: Record<string, string> = {
    neutral: "text-mist",
    amber: "text-money",
    teal: "text-risk",
    red: "text-red-300",
  };
  return (
    <div className="rounded-lg border border-white/[0.07] bg-ink-900/70 px-4 py-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] font-medium uppercase tracking-[0.14em] text-muted">{label}</span>
        {delta ? <span className="text-[10px] text-faint">{delta}</span> : null}
      </div>
      <div className={`num mt-1.5 text-xl font-semibold leading-none sm:text-2xl ${toneClass[tone]}`}>
        {value}
      </div>
      {hint ? <div className="mt-2 text-[11px] leading-snug text-muted">{hint}</div> : null}
    </div>
  );
}

export function Select<T extends string | number>({
  label,
  value,
  options,
  onChange,
  disabled = false,
  hint,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
  disabled?: boolean;
  hint?: string;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-[10px] font-medium uppercase tracking-[0.14em] text-muted">{label}</span>
      <select
        value={String(value)}
        disabled={disabled}
        onChange={(e) => {
          const raw = e.target.value;
          const opt = options.find((o) => String(o.value) === raw);
          if (opt) onChange(opt.value);
        }}
        className="num w-full appearance-none rounded-md border border-white/10 bg-ink-900 px-3 py-2 text-[13px] text-mist outline-none transition focus:border-money/60 focus:ring-1 focus:ring-money/30 disabled:opacity-50"
      >
        {options.map((o) => (
          <option key={String(o.value)} value={String(o.value)} className="bg-ink-850">
            {o.label}
          </option>
        ))}
      </select>
      {hint ? <span className="mt-1 block text-[10px] leading-snug text-faint">{hint}</span> : null}
    </label>
  );
}

export function Button({
  children,
  onClick,
  disabled,
  variant = "primary",
  className = "",
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "ghost";
  className?: string;
  type?: "button" | "submit";
}) {
  const styles =
    variant === "primary"
      ? "border-money/50 bg-money/15 text-money hover:bg-money/25 hover:border-money/70 disabled:border-white/10 disabled:bg-white/[0.03] disabled:text-faint"
      : "border-white/10 bg-white/[0.02] text-mist hover:border-white/20 hover:bg-white/[0.05] disabled:text-faint";
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-md border px-3.5 py-2 text-[12px] font-medium uppercase tracking-[0.12em] transition disabled:cursor-not-allowed ${styles} ${className}`}
    >
      {children}
    </button>
  );
}

export function LoadingBlock({ lines = 4, height }: { lines?: number; height?: number }) {
  if (height) {
    return <div role="status" aria-live="polite" aria-label="Loading data" className="skeleton w-full" style={{ height }} />;
  }
  return (
    <div className="space-y-2.5" role="status" aria-live="polite">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="skeleton h-3.5" style={{ width: `${92 - i * 9}%` }} />
      ))}
    </div>
  );
}

export function ErrorPanel({
  message,
  onRetry,
  hint,
}: {
  message: string;
  onRetry?: () => void;
  hint?: string;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-lg border border-alert/40 bg-alert/[0.06] px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between"
    >
      <div>
        <p className="font-medium text-red-300">Could not load this data</p>
        <p className="mt-0.5 break-words text-xs text-red-200/80">{message}</p>
        {hint ? <p className="mt-1 text-[11px] text-muted">{hint}</p> : null}
      </div>
      {onRetry ? (
        <Button variant="ghost" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  );
}

export function PageIntro({
  eyebrow,
  title,
  children,
  right,
}: {
  eyebrow: string;
  title: string;
  children?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="num text-[10px] uppercase tracking-[0.2em] text-money/80">{eyebrow}</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-mist sm:text-3xl">{title}</h1>
        {children ? <div className="mt-2 max-w-3xl text-[13px] leading-relaxed text-muted">{children}</div> : null}
      </div>
      {right ? <div className="flex flex-wrap items-center gap-2">{right}</div> : null}
    </div>
  );
}

export function Pill({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-full border px-3 py-1 text-[11px] font-medium uppercase tracking-[0.1em] transition ${
        active
          ? "border-money/60 bg-money/15 text-money"
          : "border-white/10 bg-white/[0.02] text-muted hover:border-white/20 hover:text-mist"
      }`}
    >
      {children}
    </button>
  );
}

/** Exact numeric chart observations in a keyboard-readable table. */
export function EvidenceTable({ title, columns, rows }: {
  title: string;
  columns: string[];
  rows: (string | number)[][];
}) {
  const [expanded,setExpanded]=useState(false),[page,setPage]=useState(0);
  const size=100,pages=Math.max(1,Math.ceil(rows.length/size)),current=Math.min(page,pages-1);
  const start=current*size,end=Math.min(start+size,rows.length);
  return (
    <details onToggle={e=>setExpanded(e.currentTarget.open)} className="mt-3 min-w-0 rounded-lg border border-white/[0.07] bg-ink-900/50">
      <summary className="cursor-pointer px-3 py-2 text-xs text-muted">View {title} ({rows.length} rows)</summary>
      {expanded ? <>
        {pages>1 ? <div className="flex flex-wrap items-center gap-2 px-3 py-2">
          <Button variant="ghost" disabled={current===0} onClick={()=>setPage(current-1)}>Previous rows</Button>
          <span role="status" className="num text-xs text-muted">Rows {start+1}–{end} of {rows.length}</span>
          <Button variant="ghost" disabled={current===pages-1} onClick={()=>setPage(current+1)}>Next rows</Button>
        </div> : null}
        <div tabIndex={0} role="region" aria-label={title+" scrollable table"} className="relative overflow-x-auto px-3 pb-3">
          <table className="data">
            <caption className="sr-only">{title}</caption>
            <thead><tr>{columns.map((column) => <th scope="col" key={column}>{column}</th>)}</tr></thead>
            <tbody>{rows.slice(start,end).map((row, index) => (
              <tr key={start+index}>{row.map((cell, col) => <td key={col} className={col ? "num" : ""}>{cell}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      </> : null}
    </details>
  );
}

/** Separate stored historical results from current-code computation. */
export function SnapshotNotice({ children }: { children: ReactNode }) {
  return <aside aria-label="Result provenance" className="mb-4 rounded-lg border border-money/30 bg-money/[0.06] p-3 text-xs leading-relaxed text-muted">
    <strong className="text-money">Result provenance:</strong> {children}
  </aside>;
}
