"use client";
import {useEffect} from "react";
import {webRecoveryScope} from "@/lib/webRecoveryPolicy";

/**
 * This service worker serves a static, evidence-free recovery document on an
 * actual failed web navigation, never a cached financial screen. The packaged
 * native apps already load their exact local payload and must not register it.
 */
export default function WebConnectionRecovery(){
  useEffect(()=>{
    if(!("serviceWorker" in navigator))return;
    const {protocol,hostname}=window.location;
    const capacitor=(window as Window & {Capacitor?:{isNativePlatform?:()=>boolean}}).Capacitor;
    let nativeHint="__TAURI_INTERNALS__" in window;
    try{nativeHint=nativeHint||capacitor?.isNativePlatform?.()===true;}catch{return;}
    const scope=webRecoveryScope(protocol,hostname,process.env.NEXT_PUBLIC_BASE_PATH||"",nativeHint);
    if(scope===null)return;
    // Registration failure must never block or cover the usable online app.
    void navigator.serviceWorker.register(`${scope}quantai-offline-worker.js`,{scope}).catch(()=>{});
  },[]);
  return null;
}
