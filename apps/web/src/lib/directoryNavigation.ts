/** Directory preferences are transient UI controls, not private-file state. */
import {GROUPS,MODE_LABEL,ROUTES,searchRoutes,type Group,type EvidenceMode} from "./routeCatalog";
export const DIRECTORY_MODES=Object.keys(MODE_LABEL) as EvidenceMode[];
export function localWorkspaceMode(mode:EvidenceMode|undefined){return mode==="local_validation"||mode==="local_review";}
export function directoryResults(query:string,group:Group|null,mode:EvidenceMode|null){
 if(typeof query!=="string"||query.length>120||/[\x00-\x1f\x7f]/.test(query)||query.trim().split(/\s+/).filter(Boolean).length>8)return [];
 if(group!==null&&!GROUPS.includes(group)||mode!==null&&!DIRECTORY_MODES.includes(mode))return [];
 return searchRoutes(query).filter(r=>(group===null||r.group===group)&&(mode===null||r.mode===mode));
}
export function directoryFocusIndex(key:string,current:number,length:number):number|null{
 if(!Number.isInteger(length)||length<=0||length>ROUTES.length||!Number.isInteger(current)||current< -1||current>=length)return null;
 if(key==="ArrowDown")return current<0?0:(current+1)%length;
 if(key==="ArrowUp")return current<0?length-1:(current+length-1)%length;
 if(current>=0&&key==="Home")return 0;
 if(current>=0&&key==="End")return length-1;
 return null;
}
