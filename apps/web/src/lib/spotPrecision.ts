/** Exact bounded spot decimal math. Does not infer currency or venue precision. */
export const MAX_ATOMS=10n**24n-1n;
export function precision(s:string):number|null{
  return /^(0|[1-9]|1[0-2])$/.test(s)?Number(s):null;
}
export function scale(n:number):bigint{
  if(!Number.isInteger(n)||n<0||n>12)throw Error("Unsupported decimal scale.");
  return 10n**BigInt(n);
}
export function atoms(s:string,places:number):bigint|null{
  const m=/^(0|[1-9]\d{0,11})(?:\.(\d{1,12}))?$/.exec(s);
  if(!m||!Number.isInteger(places)||places<0||places>12)return null;
  const f=m[2]??"";
  if(f.length>places)return null;
  const value=BigInt(m[1])*scale(places)+BigInt(f.padEnd(places,"0")||"0");
  return value<=MAX_ATOMS?value:null;
}
export function formatAtoms(value:bigint|null,places:number|null):string{
  if(value===null||places===null)return "Unavailable";
  const unit=scale(places),abs=value<0n?-value:value;
  return (value<0n?"-":"")+(abs/unit).toString()+(places?"."+(abs%unit).toString().padStart(places,"0"):"");
}
export function ceilDiv(n:bigint,d:bigint):bigint{
  if(n<0n||d<=0n)throw Error("Expected nonnegative numerator and positive denominator.");
  return (n+d-1n)/d;
}
/** Rational gross in quote settlement atomic units, without intermediate rounding. */
export function grossQuoteRatio(quantityAtoms:bigint,priceAtoms:bigint,basePlaces:number,pricePlaces:number,quotePlaces:number){
  if(quantityAtoms<0n||priceAtoms<0n||quantityAtoms>MAX_ATOMS||priceAtoms>MAX_ATOMS)throw Error("Invalid atomic inputs.");
  return {numerator:quantityAtoms*priceAtoms*scale(quotePlaces),denominator:scale(basePlaces)*scale(pricePlaces)};
}
