"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {EvidenceTable} from "@/components/Ui";
import {chartValueRows} from "@/lib/chartData";
import * as echarts from "echarts/core";
import { BarChart, HeatmapChart, LineChart, ScatterChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import { LabelLayout } from "echarts/features";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsCoreOption } from "echarts/core";

echarts.use([
  LabelLayout,
  BarChart,
  HeatmapChart,
  LineChart,
  ScatterChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

export default function EChart({
  label,
  option,
  height = 300,
  className = "",
  onEvents,
}: {
  /** What the chart shows, for screen readers. */
  label: string;
  option: EChartsCoreOption;
  height?: number;
  className?: string;
  onEvents?: Record<string, (params: unknown) => void>;
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const eventsRef = useRef(onEvents);
  const [renderError,setRenderError]=useState(false);
  const plottedRows=useMemo(()=>chartValueRows(option),[option]);
  eventsRef.current = onEvents;

  useEffect(() => {
    if (!ref.current) return;
    let chart:echarts.ECharts;
    try { chart=echarts.init(ref.current,undefined,{renderer:"canvas"}); }
    catch {setRenderError(true);return;}
    chartRef.current=chart;
    setRenderError(false);
    const handlers: Record<string, (params: unknown) => void> = {};
    for (const key of Object.keys(eventsRef.current || {})) {
      handlers[key] = (params: unknown) => eventsRef.current?.[key]?.(params);
      chart.on(key, handlers[key]);
    }
    const resize=()=>{try{chart.dispatchAction({type:"hideTip"});chart.resize();}catch{setRenderError(true);}};
    const ro=typeof ResizeObserver==="function"?new ResizeObserver(resize):null;
    if(ro)ro.observe(ref.current);
    else window.addEventListener("resize",resize);
    return () => {
      ro?.disconnect();
      if(!ro)window.removeEventListener("resize",resize);
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    if(!chartRef.current)return;
    try{
      const reduced=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      chartRef.current.setOption(reduced?{...option,animation:false}:option,true);
      setRenderError(false);
    }catch{setRenderError(true);}
  }, [option]);

  return <div className={`min-w-0 ${className}`}>
    <div ref={ref} className="overflow-hidden" role="img" aria-label={label} aria-hidden={renderError||undefined}
      style={{width:"100%",height:renderError?0:height,visibility:renderError?"hidden":"visible"}}/>
    {renderError?<p role="status" className="rounded border border-white/10 p-3 text-sm text-muted">Chart renderer is unavailable. Plotted values remain available in the table below when present.</p>:null}
    {plottedRows.length?<EvidenceTable title={label+" — raw plotted values"} columns={["Series","Category / row","Plotted value or coordinate tuple"]} rows={plottedRows}/>:null}
  </div>;
}
