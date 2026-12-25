/** Extract displayed series values (not source-market rows) for a native table. */
type Rec=Record<string,unknown>;
const record=(v:unknown):Rec|null=>v!==null&&typeof v==="object"&&!Array.isArray(v)?v as Rec:null;
function value(v:unknown):string{
  if(v===null||v===undefined)return "missing";
  if(typeof v==="number")return Number.isFinite(v)?String(v):"missing";
  if(typeof v==="string"||typeof v==="boolean")return String(v);
  if(Array.isArray(v))return "["+v.map(value).join(", ")+"]";
  const o=record(v);return o&&"value" in o?value(o.value):"unsupported value";
}
function axisData(axis:unknown):unknown[]{
  const a=record(Array.isArray(axis)?axis[0]:axis);
  return Array.isArray(a?.data)?a.data:[];
}
export function chartValueRows(option:unknown):(string|number)[][]{
  const o=record(option);
  if(!o)return [];
  const x=axisData(o.xAxis),y=axisData(o.yAxis);
  const series=Array.isArray(o.series)?o.series:o.series?[o.series]:[];
  const rows:(string|number)[][]=[];
  for(const [i,raw] of series.entries()){
    const s=record(raw);
    if(!s||!Array.isArray(s.data))continue;
    const name=typeof s.name==="string"&&s.name?s.name:`Series ${i+1}`;
    // Internal invisible plotting helpers (e.g. stacked fan-chart baseline) are not observations.
    if(name.startsWith("_"))continue;
    for(const [j,item] of s.data.entries()){
      const object=record(item),v=object&&"value" in object?object.value:item;
      const category=object&&typeof object.name==="string"?object.name:
        !Array.isArray(v)&&(x.length||y.length)?value((x.length?x:y)[j]):String(j+1);
      rows.push([name,category,value(v)]);
    }
  }
  return rows;
}
