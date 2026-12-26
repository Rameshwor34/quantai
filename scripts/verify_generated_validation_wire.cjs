/* Offline generated API wire interoperability verifier. No network transport. */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { TextDecoder } = require("node:util");

const SCHEMA_PIN = "eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af";
const ROUTE = "/generated-validation/v1/run";
const VERSION = "generated-validation-v1";
const CAPTURE = "quantai-generated-validation-wire-capture-v1";
const EXPECTATIONS = "quantai-generated-validation-wire-expectations-v1";
const REVIEW = "quantai-generated-validation-node-wire-review-v1";
const LIMIT = 32768;
const FAMILY = {
  strategy: {
    units: "daily_simple_fraction", status: "descriptive_support_present",
    source: "320c006e742f342f555e2dcc6b74a80376d6eb29e0cd226a6b156a3d8e0f26fe",
    metadata: "9bd04d831e786fd4f8aed127f97bbb0992ba2a2efb44452b71b45128e7a67a15",
    declarations: {basis: "net", clock: "calendar_daily"},
    native_schema: "quantai-external-strategy-validation-v1", native_scope: "descriptive_only",
  },
  forecast: {
    units: "binary_event_probability", status: "descriptive_support_present",
    source: "2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4",
    metadata: "a49554feacfbfbe1f9323211d8720b245a19a1802014733eca6b100ffd41d1f0",
    declarations: {horizon_minutes: 60, as_of_utc: "2024-01-17T02:00:00Z", block_length_issue_clusters: 2},
    native_schema: "quantai-external-forecast-validation-v1", native_scope: "descriptive_only",
  },
  portfolio: {
    units: "declared_base_minor_exact_rationals", status: "declared_snapshot_complete",
    source: "44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342",
    metadata: "487adf270c2dda0be3ccc0e89968072e578e8476beccf5e537936ed8d7bc4633",
    declarations: {mode: "offline-valuation", holding_basis: "fixed_long_only_no_liabilities"},
    native_schema: "quantai-private-portfolio-valuation-v1", native_scope: "private_descriptive_fixed_basket_only",
  },
  fill: {
    units: "declared_account_currency_exact_rationals", status: "declared_snapshots_match",
    source: "7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e",
    metadata: "21a969de74cca1634c8c3f245b6a78b2f93b1af74e17905bb6d081a22f32a177",
    declarations: {execution_scope: "actual_reported_executions_not_orders", cash_flow_scope: "fills_and_fees_only_no_other_movements"},
    native_schema: "quantai-executed-fill-reconciliation-v1", native_scope: "private_offline_exact_arithmetic_only",
  },
};

function check(ok, reason) {
  if (!ok) throw new Error(reason);
}
function sha(raw) {
  return crypto.createHash("sha256").update(raw).digest("hex");
}
function pin(value) {
  check(typeof value === "string" && /^[0-9a-f]{64}$/.test(value), "independent lowercase digest required");
  return value;
}
function fields(obj, keys) {
  check(obj !== null && typeof obj === "object" && !Array.isArray(obj), "object required");
  check(JSON.stringify(Object.keys(obj).sort()) === JSON.stringify([...keys].sort()), "unexpected exact fields");
  return obj;
}
function int(value, low, high) {
  check(Number.isSafeInteger(value) && value >= low && value <= high, "bounded integer required");
  return value;
}
function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(k => JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
  }
  return JSON.stringify(value);
}
function equal(a, b) { return canonical(a) === canonical(b); }

/* Explicit bounded recursive-descent scanner. JSON.parse alone drops duplicate
 * keys. Decoded financial floats are not used for arithmetic or re-serialization. */
function strictJson(bytes, limit=LIMIT) {
  check(Buffer.isBuffer(bytes) && bytes.length > 0 && bytes.length <= limit, "bounded JSON bytes required");
  const text = new TextDecoder("utf-8", {fatal:true, ignoreBOM:true}).decode(bytes);
  check(text.charCodeAt(0) !== 0xfeff, "BOM forbidden");
  let i=0, nodes=0;
  const ws = () => { while (i<text.length && /[ \t\r\n]/.test(text[i])) i++; };
  function string() {
    const start=i++;
    let ended=false;
    while(i<text.length) {
      const ch=text[i++];
      if(ch==="\\") { check(i<text.length,"bad string escape"); i++; continue; }
      if(ch==='"') { ended=true; break; }
    }
    check(ended,"unterminated string");
    const value=JSON.parse(text.slice(start,i));
    check(typeof value==="string" && value.length<=LIMIT && !/[\uD800-\uDFFF]/u.test(value),
          "invalid or oversized string");
    return value;
  }
  function value(depth) {
    ws(); nodes++; check(depth<=32 && nodes<=50000,"JSON structure bound");
    const ch=text[i];
    if(ch==="{") {
      i++; ws(); const obj=Object.create(null); const seen=new Set();
      if(text[i]==="}") {i++;return obj;}
      while(true) {
        ws(); check(text[i]==='"',"object key required");
        const name=string(); check(!seen.has(name),"duplicate JSON field"); seen.add(name);
        ws(); check(text[i++]===":","colon required"); obj[name]=value(depth+1);
        ws(); const token=text[i++]; if(token==="}") return obj; check(token===",","object separator required");
      }
    }
    if(ch==="[") {
      i++;ws();const out=[];
      if(text[i]==="]") {i++;return out;}
      while(true) {out.push(value(depth+1));ws();const token=text[i++];if(token==="]") return out;check(token===",","array separator required");}
    }
    if(ch==='"') return string();
    for(const literal of ["true","false","null"]) if(text.startsWith(literal,i)) {
      i+=literal.length;return literal==="true"?true:literal==="false"?false:null;
    }
    const number=/-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/y;
    number.lastIndex=i;const match=number.exec(text);check(match,"invalid JSON token");
    i=number.lastIndex;const x=Number(match[0]);
    check(Number.isFinite(x) && (/[.eE]/.test(match[0]) || Number.isSafeInteger(x)), "invalid finite JSON number");
    return x;
  }
  const result=value(0);ws();check(i===text.length,"trailing JSON");
  return result;
}

function localPath(filename, output=false) {
  check(typeof filename==="string" && filename.length>0 && !filename.includes("\0") &&
        !/^(?:[\\/]{2})/.test(filename) && !filename.split(/[\\/]/).includes(".."),"unsafe local path");
  const full=path.resolve(filename);
  const basename=path.basename(full);
  check(/^[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.json$/.test(basename) &&
        !/^(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$/i.test(basename.slice(0,-5)),"unsafe JSON basename");
  let current=output?path.dirname(full):full;
  while(true) {
    const st=fs.lstatSync(current);check(!st.isSymbolicLink(),"symbolic path refused");
    if(current!==full || output) check(st.isDirectory(),"parent directory required");
    const next=path.dirname(current);if(next===current)break;current=next;
  }
  return full;
}
function pinnedRead(filename, expected, max=LIMIT) {
  pin(expected);const full=localPath(filename);
  const before=fs.lstatSync(full);check(before.isFile() && before.size>0 && before.size<=max,"bounded regular file required");
  const fd=fs.openSync(full,"r");
  try {
    const opened=fs.fstatSync(fd);check(opened.isFile() && opened.dev===before.dev && opened.ino===before.ino &&
      opened.size===before.size,"file identity changed");
    const buf=Buffer.alloc(max+1);let n=0;
    while(n<buf.length) {const got=fs.readSync(fd,buf,n,buf.length-n,null);if(!got)break;n+=got;}
    const after=fs.fstatSync(fd), current=fs.lstatSync(full);
    check(n===before.size && n<=max && after.size===n && after.mtimeMs===before.mtimeMs &&
      current.dev===after.dev && current.ino===after.ino && !current.isSymbolicLink(),"file changed during read");
    const raw=buf.subarray(0,n);check(sha(raw)===expected,"independent file digest mismatch");return raw;
  } finally { fs.closeSync(fd); }
}
function schemaCheck(raw, expected) {
  check(pin(expected)===SCHEMA_PIN && sha(raw)===expected,"reviewed OpenAPI v1 digest mismatch");
  const doc=strictJson(raw,65536);
  check(doc.info.version===VERSION && equal(Object.keys(doc.paths),[ROUTE]),"unsupported generated API contract");
  const op=doc.paths[ROUTE];fields(op,["post"]);
  check(op.post.operationId==="generated_fixture_validation_v1","wrong operation");
  const req=op.post.requestBody.content["application/json"].schema;
  check(req.discriminator.propertyName==="family" && req.oneOf.length===4,"wrong request union");
  const refs=Object.values(req.discriminator.mapping);
  check(refs.length===4 && refs.every(ref=>typeof ref==="string" && ref.startsWith("#/components/schemas/")),
        "nonlocal request reference");
  return doc;
}
function requestFor(family) {
  const f=FAMILY[family];
  return {schema_version:"quantai-generated-validation-request-v1",family,fixture_id:family+"-synthetic-v1",
    units:f.units,source_sha256:f.source,metadata_sha256:f.metadata,...f.declarations};
}
function decode(text, expected) {
  check(typeof text==="string" && text.length>0 && text.length<=24576,"bounded base64 required");
  const raw=Buffer.from(text,"base64");
  check(raw.length>0 && raw.length<=LIMIT && raw.toString("base64")===text && sha(raw)===pin(expected),
        "base64 canonical form or receipt digest mismatch");
  return raw;
}
function expectations(raw, schemaPin) {
  const doc=fields(strictJson(raw),["schema","openapi_sha256","scope","families","actual_independent_validation"]);
  check(doc.schema===EXPECTATIONS && doc.openapi_sha256===schemaPin && doc.scope==="independent_local_sdk_generated_only" &&
        doc.actual_independent_validation===false,"unsupported SDK expectations");
  fields(doc.families,Object.keys(FAMILY));
  for(const [family,f] of Object.entries(FAMILY)) {
    const e=fields(doc.families[family],["family","fixture_id","units","source_sha256","metadata_sha256","source_bytes",
      "metadata_bytes","request_sha256","native_status","native_receipt_sha256","preflight_sha256","redacted_summary_sha256"]);
    check(e.family===family && e.fixture_id===family+"-synthetic-v1" && e.units===f.units &&
          e.source_sha256===f.source && e.metadata_sha256===f.metadata && e.native_status===f.status,
          "expectation fixture/unit/status mismatch");
    int(e.source_bytes,1,1048576);int(e.metadata_bytes,1,16384);
    for(const key of ["request_sha256","native_receipt_sha256","preflight_sha256","redacted_summary_sha256"])pin(e[key]);
    check(e.request_sha256===sha(Buffer.from(canonical(requestFor(family)))),"expected request identity mismatch");
  }
  return doc.families;
}
function checkNative(family,native,expected) {
  const f=FAMILY[family];
  check(native.schema===f.native_schema && native.scope===f.native_scope,"native schema/scope mismatch");
  fields(native.input,["sha256","bytes"]);
  check(native.input.sha256===f.source && native.input.bytes===expected.source_bytes,"native input identity mismatch");
  pin(native[family==="fill"?"body_sha256":"content_sha256"]);
  if(family==="strategy") {
    check(native.declarations.basis===f.declarations.basis && native.declarations.clock===f.declarations.clock &&
          native.declarations.return_units===f.units && int(native.coverage.observations,2,4096)>=2,"native return declaration mismatch");
  } else if(family==="forecast") {
    check(Object.entries(f.declarations).every(([k,v])=>native.declarations[k]===v) &&
          native.declarations.probability_units===f.units && int(native.paired.count,1,4096)>0,"native forecast declaration mismatch");
  } else if(family==="portfolio") {
    check(native.declarations.holding_basis===f.declarations.holding_basis && native.complete_portfolio.nav_complete===true,
          "native portfolio support mismatch");
  } else {
    check(native.status==="matched_declared_snapshots" && native.cash_conservation===true &&
          native.inventory.conservation===true,"native fill reconciliation mismatch");
  }
}
function checkResponse(family, raw, expected) {
  const f=FAMILY[family];
  const r=fields(strictJson(raw),[
    "schema_version","scope","family","fixture_id","units","source_sha256","metadata_sha256","native_status",
    "preflight_status","native_receipt_sha256","native_receipt_base64","preflight_sha256","preflight_base64",
    "redacted_summary_sha256","redacted_summary_base64","independent_validation_established",
    "actual_customer_data_used","public_deployment_authorized","trade_authorized",
  ]);
  check(r.schema_version==="quantai-generated-validation-response-v1" && r.scope==="fixed_synthetic_fixture_in_process_only" &&
    r.family===family && r.fixture_id===expected.fixture_id && r.units===expected.units &&
    r.source_sha256===expected.source_sha256 && r.metadata_sha256===expected.metadata_sha256 &&
    r.native_status===expected.native_status && r.preflight_status==="preflight_ready_for_designated_native_validation",
    "wire unit/source/status contract mismatch");
  for(const key of ["independent_validation_established","actual_customer_data_used","public_deployment_authorized","trade_authorized"])
    check(r[key]===false,"unsupported wire claim");
  for(const key of ["native_receipt_sha256","preflight_sha256","redacted_summary_sha256"])
    check(r[key]===expected[key],"wire receipt differs from independent SDK expectation");
  checkNative(family,strictJson(decode(r.native_receipt_base64,r.native_receipt_sha256)),expected);
  const p=strictJson(decode(r.preflight_base64,r.preflight_sha256));
  check(p.schema==="quantai-private-import-preflight-v1" && p.expected_family===family && p.detected_family===family &&
    p.status===r.preflight_status && p.actual_native_validation_run===false && p.source_rights_verified===false &&
    p.source.bytes===expected.source_bytes && p.metadata.bytes===expected.metadata_bytes &&
    p.source.pin_status==="matched_byte_identity_only" && p.metadata.pin_status==="matched_byte_identity_only",
    "parser-only preflight identity/status mismatch");
  pin(p.body_sha256);
  const s=strictJson(decode(r.redacted_summary_base64,r.redacted_summary_sha256));
  check(s.schema==="quantai-local-validation-sdk-summary-v1" && s.family===family && s.status===r.native_status &&
    s.result_kind==="native_descriptive_receipt" && s.verification==="computed_locally_pinned_source" &&
    s.receipt_sha256===r.native_receipt_sha256,"local redacted summary cross-link mismatch");
  fields(s.claims,["source_authenticity","independent_validation","model_performance","valuation_certification",
    "rights_verified","review_approval","trade_authorized"]);
  check(Object.values(s.claims).every(v=>v===false),"unsupported summary claim");
  pin(s.content_sha256);
  return {family,units:f.units,status:r.native_status,source_sha256:f.source,metadata_sha256:f.metadata,
    native_receipt_sha256:r.native_receipt_sha256,preflight_sha256:r.preflight_sha256,
    redacted_summary_sha256:r.redacted_summary_sha256,exact_expected_receipt_bytes_matched:true};
}
function review(options) {
  const schema=pinnedRead(options.schema,options.schemaSha,65536);
  schemaCheck(schema,options.schemaSha);
  const expected=expectations(pinnedRead(options.expectations,options.expectationsSha),options.schemaSha);
  const raw=pinnedRead(options.capture,options.captureSha);
  const doc=fields(strictJson(raw),["schema","openapi_sha256","scope","records","actual_customer_data_used"]);
  check(doc.schema===CAPTURE && doc.openapi_sha256===options.schemaSha &&
        doc.scope==="generated_in_process_testclient_wire_only" && doc.actual_customer_data_used===false,
        "unsupported wire capture contract");
  check(Array.isArray(doc.records) && doc.records.length===4,"four fixed wire families required");
  const folder=path.dirname(localPath(options.capture)), seen=new Set(), rows=[];
  for(const item of doc.records) {
    const row=fields(item,["family","request_file","request_sha256","response_file","response_sha256","status_code",
      "content_type","cache_control","contract_header"]);
    const family=row.family;
    check(typeof family==="string" && Object.hasOwn(FAMILY,family) && !seen.has(family),"duplicate/unknown wire family");
    seen.add(family);
    check(row.request_file===family+"-request.json" && row.response_file===family+"-response.json" &&
          row.status_code===200 && row.content_type==="application/json" && row.cache_control==="private, no-store" &&
          row.contract_header===VERSION,"unexpected wire file/transport role");
    const req=pinnedRead(path.join(folder,row.request_file),row.request_sha256,4096);
    check(row.request_sha256===expected[family].request_sha256 && equal(strictJson(req,4096),requestFor(family)) &&
          req.equals(Buffer.from(canonical(requestFor(family)))),"wire request differs from reviewed generated request");
    const resp=pinnedRead(path.join(folder,row.response_file),row.response_sha256);
    rows.push({...checkResponse(family,resp,expected[family]),request_sha256:row.request_sha256,
      response_sha256:row.response_sha256});
  }
  rows.sort((a,b)=>a.family<b.family?-1:a.family>b.family?1:0);
  const result={schema:REVIEW,scope:"offline_node_generated_wire_identity_only",
    openapi_sha256:options.schemaSha,capture_sha256:options.captureSha,expectations_sha256:options.expectationsSha,
    families:rows,assertions:{native_arithmetic_recomputed_in_javascript:false,source_authenticity_verified:false,
      actual_independent_validation:false,external_network_used:false,public_deployment_authorized:false,
      trade_authorized:false},limitations:[
      "Node matches exact decoded bytes to a separately pinned local Python SDK expectation.",
      "Python canonical native float representation and original-source arithmetic are not recomputed in Node.",
      "Only fixed synthetic fixture identities are admitted; no actual private data or deployment."
    ]};
  return Buffer.from(canonical({...result,content_sha256:sha(Buffer.from(canonical(result)))})+"\n");
}
function cli(args) {
  const required={"--schema":"schema","--schema-sha256":"schemaSha","--capture":"capture",
    "--capture-sha256":"captureSha","--expectations":"expectations","--expectations-sha256":"expectationsSha"};
  const optional={"--write-review":"write","--verify-review":"verify","--expected-review-sha256":"reviewSha"};
  const options={};
  check(args.length%2===0,"argument values required");
  for(let i=0;i<args.length;i+=2) {
    const key=required[args[i]]||optional[args[i]];
    check(key && !Object.hasOwn(options,key),"unknown or repeated argument");options[key]=args[i+1];
  }
  check(Object.values(required).every(key=>Object.hasOwn(options,key)),"missing independent inputs");
  check(!(options.write&&options.verify) && Boolean(options.verify)===Boolean(options.reviewSha),"invalid review mode");
  const raw=review(options);
  if(options.write) {
    const file=localPath(options.write,true);fs.writeFileSync(file,raw,{flag:"wx",mode:0o600});
    check(pinnedRead(file,sha(raw)).equals(raw),"review readback mismatch");
  }
  if(options.verify) {
    check(pinnedRead(options.verify,options.reviewSha).equals(raw),"review replay mismatch");
    process.stdout.write(JSON.stringify({verified:true,review_sha256:sha(raw)})+"\n");
  } else process.stdout.write(raw);
}
module.exports={review,strictJson,canonical,sha};
if(require.main===module) {
  try {cli(process.argv.slice(2));}
  catch(_) {process.stderr.write("Generated wire review refused: check fixed fixture/schema and independent local pins.\n");process.exitCode=2;}
}
