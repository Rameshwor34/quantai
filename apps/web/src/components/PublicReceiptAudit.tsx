"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {RECEIPT_REVISION,RECEIPT_URL,REGISTER_URL,SNAPSHOT_SHA256,CATEGORY_OPTIONS,MAX_ARTIFACT_BYTES,artifactUrl,filterPins,verifyManifest,checkLocalArtifact,summarize,auditText,type Category,type Ledger,type AuditState} from "@/lib/publicReceiptAudit";

const labels:Record<AuditState,string>={"matched":"Matched pinned bytes","length-mismatch":"Byte length mismatch","hash-mismatch":"SHA-256 mismatch"};
export default function PublicReceiptAudit(){
  const [category,setCategory]=useState<Category|"all">("all");
  const [query,setQuery]=useState("");
  const [selected,setSelected]=useState("index.json");
  const [manifest,setManifest]=useState<"checking"|"valid"|"error">("checking");
  const [ledger,setLedger]=useState<Ledger>({});
  const [pending,setPending]=useState(false);
  const [status,setStatus]=useState("Checking the embedded manifest digest.");
  const generation=useRef(0);
  useEffect(()=>{let active=true;verifyManifest().then(()=>{if(active){setManifest("valid");setStatus("Pinned manifest verified. Choose a local file to check.");}}).catch(()=>{if(active){setManifest("error");setStatus("Embedded manifest digest or secure SHA-256 unavailable. No file can be admitted.");}});return()=>{active=false;generation.current++;};},[]);
  const validQuery=/^[a-zA-Z0-9_./-]{0,80}$/.test(query);
  const filtered=validQuery?filterPins(category,query):[];
  const pin=filtered.find(p=>p.path===selected)??filtered[0];
  const summary=summarize(ledger);
  function invalidate(msg:string){generation.current++;setPending(false);setStatus(msg);}
  function chooseCategory(value:Category|"all"){setCategory(value);invalidate("Selection changed. Choose a local file for the selected public path.");}
  function chooseQuery(value:string){setQuery(value);invalidate("Search changed. Earlier verified paths remain in the ledger.");}
  function choosePath(value:string){setSelected(value);invalidate("Selected path changed. Earlier verified paths remain in the ledger.");}
  function reset(){setLedger({});setSelected("index.json");setQuery("");setCategory("all");invalidate("All previous local file checks cleared.");}
  async function read(file:File|undefined){
    if(!file||!pin||manifest!=="valid")return;
    const path=pin.path,ticket=++generation.current;
    setLedger(previous=>Object.fromEntries(Object.entries(previous).filter(([key])=>key!==path)));
    setPending(true);setStatus("Checking selected local file bytes. File contents are not parsed or uploaded.");
    try{
      const result=await checkLocalArtifact(path,file);
      if(ticket!==generation.current)return;
      setLedger(previous=>({...previous,[path]:result}));setStatus(labels[result]+".");
    }catch(e){if(ticket===generation.current)setStatus(e instanceof Error?e.message:"Local verification failed.");}
    finally{if(ticket===generation.current)setPending(false);}
  }
  function download(){
    if(manifest!=="valid"||pending||!summary.checked)return;
    const url=URL.createObjectURL(new Blob([auditText(ledger)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="quantai-public-byte-check.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <section id="public-receipt-audit" className="mb-4 scroll-mt-24" aria-label="Offline public artifact receipt audit">
    <Panel title="Verify a local public artifact" subtitle="Check exact local file bytes against the pinned public receipt. No files are uploaded, parsed, fetched by this workbench or retained after hashing." right={<Badge tone={manifest==="valid"?"teal":"amber"}>{manifest==="valid"?"manifest digest matched":manifest==="error"?"verification unavailable":"checking manifest"}</Badge>}>
      <p className="text-xs text-muted">Revision <span className="num break-all">{RECEIPT_REVISION}</span> | inventory SHA-256 <span className="num break-all">{SNAPSHOT_SHA256}</span>. <a href={RECEIPT_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Pinned 323-file receipt</a> | <a href={REGISTER_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Published M441–M480 register</a>.</p>
      <p className="mt-2 text-xs text-muted">Byte identity does not authenticate experiment provenance, evaluate science, rerun models or establish directory completeness. Even all 323 matching checks would not test for unexpected additional files. For full directory and catalogue verification use the read-only public-receipt command plan.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Select label="Public artifact category" value={category} options={CATEGORY_OPTIONS} onChange={chooseCategory}/>
        <label className="block text-xs text-muted">Filter public paths<input value={query} maxLength={80} onChange={e=>chooseQuery(e.target.value)} aria-invalid={!validQuery} aria-describedby="public-path-filter-help" className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-sm text-mist"/></label>
      </div>
      <p id="public-path-filter-help" className="mt-1 text-xs text-muted">{validQuery?filtered.length+" published paths shown":"Use up to 80 letters, digits, dots, slashes, hyphens or underscores."}</p>
      {pin?<div className="mt-3 space-y-2">
        <Select label="Expected public artifact path" value={pin.path} options={filtered.map(p=>({value:p.path,label:p.path}))} onChange={choosePath}/>
        <p className="text-xs text-muted">Expected size: {pin.bytes.toLocaleString("en-US")} bytes. Expected SHA-256: <span className="num break-all">{pin.sha256}</span>. <a href={artifactUrl(pin.path)} target="_blank" rel="noopener noreferrer" className="text-money underline">Pinned public source file</a>.</p>
        <label className="block text-xs text-muted">Select one local copy to check (max {MAX_ARTIFACT_BYTES/(1024*1024)} MiB)<input disabled={manifest!=="valid"} type="file" accept=".json,application/json" onChange={e=>{const file=e.target.files?.[0];e.target.value="";void read(file);}} className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/></label>
        <p className="text-xs text-muted">Selected public path status: {pending?"Checking…":ledger[pin.path]?labels[ledger[pin.path]]:"Not checked"}.</p>
      </div>:<p className="mt-3 text-xs text-muted">No matching public path; file check unavailable.</p>}
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{status}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-xs text-muted sm:grid-cols-4">
        {([["Checked",summary.checked],["Matched",summary.matched],["Mismatched",summary.mismatched],["Not checked",summary.not_checked]] as const).map(([label,value])=><div key={label} className="rounded border border-white/10 p-2"><dt>{label}</dt><dd className="num mt-1 text-sm text-mist">{value}</dd></div>)}
      </dl>
      <div className="mt-3 flex flex-wrap gap-2"><Button disabled={manifest!=="valid"||pending||!summary.checked} onClick={download}>Download byte-check summary</Button><Button variant="ghost" onClick={reset}>Reset byte checks</Button></div>
      {summary.checked?<details className="mt-3"><summary className="cursor-pointer text-xs text-money">Checked public paths ({summary.checked})</summary><div className="mt-2 overflow-x-auto" role="region" aria-label="Public artifact byte verification results" tabIndex={0}>
        <table className="data"><caption className="sr-only">Selected local verification status by expected public path</caption><thead><tr><th scope="col">Expected path</th><th scope="col">Match status</th></tr></thead><tbody>{summary.rows.map(row=><tr key={row.path}><th scope="row" className="break-all">{row.path}</th><td>{labels[row.status]}</td></tr>)}</tbody></table>
      </div></details>:null}
      <p className="mt-3 text-xs text-muted">The downloaded ledger contains only public expected paths, sizes, hashes and match statuses. No original local filenames, mismatch hashes or raw bytes are exported. <a href="#command-plan-builder" className="text-money underline">Open the command planner</a> or <a href="#research-evidence-audit" className="text-money underline">inspect evidence limits</a>.</p>
    </Panel>
  </section>;
}
