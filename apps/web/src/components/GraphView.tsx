"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Graph from "graphology";
import Sigma from "sigma";
import type { ExampleGraph } from "@/lib/data";

const NODE_COLORS: Record<string, string> = {
  illicit: "#ef4444",
  licit: "#2dd4bf",
  unknown: "#64748b",
};

interface RawAttrs {
  [key: string]: unknown;
}

function connected(g: Graph, a: string, b: string): boolean {
  try {
    return g.hasEdge(a, b) || g.hasEdge(b, a);
  } catch {
    return false;
  }
}

export default function GraphView({
  data,
  filter,
  selected,
  onSelect,
}: {
  data: ExampleGraph;
  filter: string;
  selected: string | null;
  onSelect: (key: string | null) => void;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [renderError, setRenderError] = useState(false);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  const graph = useMemo(() => {
    const g = new Graph({ multi: false, type: "directed" });
    for (const n of data.nodes) {
      g.addNode(String(n.key), {
        x: n.x,
        y: n.y,
        label: `${n.key} · ${n.label}`,
        rawLabel: n.label,
        step: n.step,
        degree: n.degree,
        size: Math.max(3, Math.min(14, n.size)),
      });
    }
    for (const e of data.edges) {
      const s = String(e.source);
      const t = String(e.target);
      if (s !== t && g.hasNode(s) && g.hasNode(t) && !g.hasEdge(s, t)) {
        g.addEdge(s, t);
      }
    }
    return g;
  }, [data]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    container.innerHTML = "";

    let renderer: Sigma;
    try {
      renderer = new Sigma(graph, container, {
      renderEdgeLabels: false,
      defaultNodeColor: "#64748b",
      defaultEdgeColor: "rgba(130,152,164,0.22)",
      labelColor: { color: "#c3d3dc" },
      labelSize: 11,
      labelRenderedSizeThreshold: 11,
      labelDensity: 0.5,
      labelGridCellSize: 90,
      minCameraRatio: 0.06,
      maxCameraRatio: 8,
      nodeReducer: (node: string, attrs: RawAttrs) => {
        const a = attrs as RawAttrs;
        const lab = String(a.rawLabel || "unknown");
        if (filter !== "all" && lab !== filter) {
          return { ...a, hidden: true };
        }
        const base = NODE_COLORS[lab] || "#64748b";
        if (!selected) {
          return { ...a, color: base, hidden: false };
        }
        if (node === selected) {
          return {
            ...a,
            color: "#f5b642",
            forceLabel: true,
            zIndex: 3,
            size: Number(a.size || 6) * 1.8,
            hidden: false,
          };
        }
        if (connected(graph, node, selected)) {
          return { ...a, color: base, zIndex: 2, hidden: false };
        }
        return { ...a, color: "rgba(100,116,139,0.22)", label: "", zIndex: 0, hidden: false };
      },
      edgeReducer: (edge: string, attrs: RawAttrs) => {
        const a = attrs as RawAttrs;
        const s = graph.source(edge);
        const t = graph.target(edge);
        const ls = String(graph.getNodeAttribute(s, "rawLabel") || "unknown");
        const lt = String(graph.getNodeAttribute(t, "rawLabel") || "unknown");
        if (filter !== "all" && (ls !== filter || lt !== filter)) {
          return { ...a, hidden: true, color: "rgba(0,0,0,0)" };
        }
        if (!selected) {
          return { ...a, hidden: false, color: "rgba(130,152,164,0.20)" };
        }
        if (s === selected || t === selected) {
          return { ...a, hidden: false, color: "rgba(245,182,66,0.7)", size: 1.6, zIndex: 2 };
        }
        return { ...a, hidden: false, color: "rgba(130,152,164,0.05)" };
      },
      });
      setRenderError(false);
    } catch {
      setRenderError(true);
      return;
    }

    renderer.on("clickNode", ({ node }: { node: string }) => {
      onSelectRef.current(String(node));
    });
    renderer.on("clickStage", () => {
      onSelectRef.current(null);
    });

    return () => {
      renderer.kill();
    };
  }, [graph, filter, selected]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full cursor-grab rounded-lg bg-[radial-gradient(ellipse_at_center,rgba(19,78,74,0.25),rgba(5,9,12,0.9))]"
        role="img" aria-label="Interactive example graph of synthetic transaction nodes" />
      {renderError ? <p role="alert" className="absolute inset-0 grid place-content-center p-4 text-sm text-muted">
        The graphics renderer is unavailable. Use the node selector to inspect the synthetic data without WebGL.
      </p> : null}
    </div>
  );
}
