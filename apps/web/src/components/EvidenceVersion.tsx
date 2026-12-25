import type { IndexData } from "@/lib/data";
import { evidenceVersion } from "@/lib/research";
import { Badge, Panel } from "@/components/Ui";

const ITEMS = {
  backtest_and_real_evidence: "Backtest and real evidence",
  btcx: "BTC-X",
  mine: "MineAI",
  risk: "Risk Studio",
  h4: "H4 sensitivity",
};

export default function EvidenceVersion({ index, section }: { index: IndexData; section?: keyof typeof ITEMS }) {
  const keys = section ? [section] : Object.keys(ITEMS) as (keyof typeof ITEMS)[];
  return <Panel title="Published evidence version" subtitle="Index provenance identifies the catalog, not a claim that every experiment was rerun.">
    <p className="num break-all text-xs text-muted">Catalog generated: {index.generated_at || "unreported"} | catalog commit: {index.git_commit || "unreported"}</p>
    <dl className="mt-3 space-y-3 text-xs">
      {keys.map(key => {
        const entry = evidenceVersion(index, key);
        return <div key={key}><dt className="flex flex-wrap items-center gap-2 text-mist">{ITEMS[key]} <Badge tone="muted">{entry.status.replace(/_/g, " ")}</Badge></dt>
          <dd className="mt-1 text-muted">{entry.note}</dd></div>;
      })}
    </dl>
  </Panel>;
}
