// Shared ECharts dark "terminal" theme helpers.

export const COLORS = {
  amber: "#f5b642",
  amberSoft: "#f8cd7a",
  teal: "#2dd4bf",
  tealSoft: "#7de6d8",
  red: "#ef4444",
  muted: "#8298a4",
  faint: "#7890a0",
  grid: "rgba(130,152,164,0.10)",
  axis: "rgba(130,152,164,0.28)",
  text: "#8298a4",
  textBright: "#d9e4ea",
  panel: "#0b1319",
  border: "rgba(130,152,164,0.25)",
};

export const PALETTE = [
  "#f5b642",
  "#2dd4bf",
  "#60a5fa",
  "#f472b6",
  "#a78bfa",
  "#fb923c",
  "#34d399",
  "#94a3b8",
];

export const TOOLTIP = {
  backgroundColor: "rgba(8,14,19,0.96)",
  borderColor: COLORS.border,
  borderWidth: 1,
  textStyle: { color: COLORS.textBright, fontSize: 11 },
  extraCssText: "box-shadow: 0 10px 30px -12px rgba(0,0,0,0.9); border-radius: 8px;",
};

export function axisLabel(extra: Record<string, unknown> = {}) {
  return { color: COLORS.text, fontSize: 10, fontFamily: "ui-monospace, Menlo, Consolas, monospace", ...extra };
}

export function baseGrid(extra: Record<string, unknown> = {}) {
  return { left: 54, right: 18, top: 34, bottom: 34, containLabel: false, ...extra };
}

export function baseLegend(extra: Record<string, unknown> = {}) {
  return {
    top: 0,
    right: 4,
    itemWidth: 12,
    itemHeight: 6,
    itemGap: 14,
    textStyle: { color: COLORS.muted, fontSize: 10 },
    inactiveColor: COLORS.faint,
    ...extra,
  };
}

export function xCategory(dates: string[], extra: Record<string, unknown> = {}) {
  const sparse = dates.map((d, i) => {
    const n = dates.length;
    const step = Math.max(1, Math.round(n / 6));
    return i % step === 0 || i === n - 1 ? d.slice(0, 7) : "";
  });
  return {
    type: "category",
    data: sparse,
    boundaryGap: false,
    axisLine: { lineStyle: { color: COLORS.axis } },
    axisTick: { show: false },
    axisLabel: axisLabel(),
    ...extra,
  };
}

export function yValue(extra: Record<string, unknown> = {}) {
  return {
    type: "value",
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: axisLabel(),
    splitLine: { lineStyle: { color: COLORS.grid } },
    ...extra,
  };
}
