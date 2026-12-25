export function fmtNum(x: number | null | undefined, digits = 2): string {
  if (x === null || x === undefined || Number.isNaN(x) || !Number.isFinite(x)) return "—";
  return x.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function fmtSigned(x: number | null | undefined, digits = 2): string {
  if (x === null || x === undefined || Number.isNaN(x) || !Number.isFinite(x)) return "—";
  return `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(x).toFixed(digits)}`;
}

export function fmtPct(x: number | null | undefined, digits = 1, signed = false): string {
  if (x === null || x === undefined || Number.isNaN(x) || !Number.isFinite(x)) return "—";
  const v = x * 100;
  const sign = signed ? (v > 0 ? "+" : v < 0 ? "−" : "") : v < 0 ? "−" : "";
  return `${sign}${Math.abs(v).toFixed(digits)}%`;
}

export function fmtUsd(x: number | null | undefined, digits = 2): string {
  if (x === null || x === undefined || Number.isNaN(x) || !Number.isFinite(x)) return "—";
  const sign = x < 0 ? "−" : "";
  return `${sign}$${Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function fmtCompact(x: number | null | undefined, digits = 2): string {
  if (x === null || x === undefined || !Number.isFinite(x)) return "—";
  const abs = Math.abs(x);
  if (abs >= 1e12) return `${(x / 1e12).toFixed(digits)}T`;
  if (abs >= 1e9) return `${(x / 1e9).toFixed(digits)}B`;
  if (abs >= 1e6) return `${(x / 1e6).toFixed(digits)}M`;
  if (abs >= 1e3) return `${(x / 1e3).toFixed(digits)}k`;
  return x.toFixed(digits);
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return iso.slice(0, 10);
}

export const MODEL_LABELS: Record<string, string> = {
  buy_and_hold: "Buy & hold",
  one_over_n: "1/N (equal weight)",
  momentum: "12–1 momentum",
  ridge: "Ridge",
  lightgbm: "LightGBM",
  lstm: "LSTM",
  logistic: "Logistic regression",
  random_forest: "Random forest",
  gcn: "GCN",
  graphsage: "GraphSAGE",
  evolvegcn: "EvolveGCN",
};

export const SPLITTER_LABELS: Record<string, string> = {
  pwf: "Purged walk-forward",
  kfold: "Random K-fold",
};

export const UNIVERSE_LABELS: Record<string, string> = {
  equities: "Equities — point-in-time",
  crypto: "Crypto top-50",
};

export const METHOD_LABELS: Record<string, string> = {
  hrp: "HRP",
  mean_variance: "Mean–variance",
  equal_weight: "1/N",
  min_cvar: "Min-CVaR",
  min_variance: "Min-variance",
};

export const FAMILY_LABELS: Record<string, string> = {
  gnn: "GNN",
  tree: "Tree",
  linear: "Linear",
};

/** Preserve the distinction between tiny nonzero probabilities and exact zero. */
export function fmtProbability(value: number | null | undefined, digits = 3): string {
  if (value == null || !Number.isFinite(value) || value < 0 || value > 1) return "-";
  const limit = 10 ** -digits;
  if (value > 0 && value < limit) return `<${limit.toFixed(digits)}`;
  return value.toFixed(digits);
}

export function decisionLabel(value: unknown, yes: string, no: string): string {
  return value === true ? yes : value === false ? no : "not run";
}
