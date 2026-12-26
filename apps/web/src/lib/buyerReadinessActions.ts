import type { BuyerReview } from "./buyerReadinessReview";
type Row=BuyerReview["rows"][number];
export function readinessActions(rows:readonly Row[]){
 const engineering=rows.filter(r=>r.status==="engineering_check_withheld"),external=rows.filter(r=>r.status==="missing_external_evidence");
 return {engineering,external,queue:[...engineering,...external]};
}
export function nextReadinessIndex(index:number,delta:number,length:number){
 if(!Number.isSafeInteger(length)||length<1||!Number.isSafeInteger(index)||index<0||index>=length||![-1,1].includes(delta))throw Error("Invalid readiness action position.");
 return Math.min(length-1,Math.max(0,index+delta));
}
