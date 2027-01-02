"""Single-user loopback browser console for private paper research.

Run directly (not on a public host). No external browsing, account secrets or
raw provider payloads are embedded in the static QuantAI site.
"""
from __future__ import annotations

import argparse
import getpass
import hmac
import html
import json
import secrets
import sqlite3
import sys
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from quantai.connected_paper.fills import fill_reconciliation
from quantai.connected_paper.journal import Journal, digest
from quantai.connected_paper.provider import PaperConfig, PaperProvider, ProviderError
from quantai.connected_paper.service import (
    account_reconciliation,
    cancel,
    dispatch,
    read_account,
    reconcile_order,
    stage,
)

HOST="127.0.0.1"
PORT=8765
ORIGIN=f"http://{HOST}:{PORT}"
LIFETIME=1800
MAX_POST=4096
STYLE="""body{font:16px system-ui;background:#101827;color:#e8f1f8;max-width:920px;margin:30px auto;padding:16px}h1,h2{color:#85e0ce}section{border:1px solid #3b4a5b;padding:16px;margin:16px 0;border-radius:8px}label{display:block;margin:8px 0}input,button{font:inherit;padding:8px}input{max-width:100%;box-sizing:border-box}button{background:#82d8c5;color:#10221f;border:0;border-radius:5px;margin:8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#080f1a;padding:12px}small{color:#a9baca}.warning{color:#ffe4a3}"""


def esc(value):
    return html.escape(str(value),quote=True)


def form(action, csrf, fields, button):
    return (f'<form method="post" action="/action"><input type="hidden" name="action" value="{esc(action)}">'
            f'<input type="hidden" name="csrf" value="{esc(csrf)}">{fields}<button>{esc(button)}</button></form>')


def field(name, label, value="", kind="text"):
    return (f'<label>{esc(label)}<input name="{esc(name)}" type="{esc(kind)}" value="{esc(value)}" '
            'maxlength="128" autocomplete="off" required></label>')


def hidden(name,value):
    return f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">'


class Console(HTTPServer):
    def __init__(self,journal_path: Path,provider:PaperProvider,dispatch_enabled:bool):
        super().__init__((HOST,PORT),Handler)
        self.journal_path=journal_path
        self.provider=provider
        self.dispatch_enabled=dispatch_enabled
        self.login_code=secrets.token_urlsafe(24)
        self.session=""
        self.csrf=""
        self.expires=0.0
        self.last_action=0.0

    def handle_error(self,request,client_address):
        print("Local console request failed; inspect state separately. No request details logged.",file=sys.stderr)

    def get_request(self):
        sock,addr=super().get_request()
        sock.settimeout(10)
        return sock,addr


class Handler(BaseHTTPRequestHandler):
    server: Console

    def log_message(self,format,*args):
        # No path, request body, credentials, account or order data written to logs.
        return

    def _reply(self,status,body,cookie=None):
        page=("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
              "<title>QuantAI Private Paper Connection</title><style>"+STYLE+"</style><main>"+body+"</main></html>").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(page)))
        self.send_header("Cache-Control","no-store, private")
        self.send_header("Pragma","no-cache")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if cookie:
            self.send_header("Set-Cookie",cookie)
        self.end_headers()
        self.wfile.write(page)

    def _host(self):
        return self.headers.get_all("Host")==[f"{HOST}:{PORT}"] and self.client_address[0]==HOST

    def _authorized(self):
        if not self.server.session or time.monotonic()>self.server.expires:
            return False
        cookie=SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie",""))
            return "qa_session" in cookie and hmac.compare_digest(cookie["qa_session"].value,self.server.session)
        except (ValueError,TypeError,CookieError):
            return False

    def _login(self):
        self._reply(200,"<h1>QuantAI private paper console</h1><p>Enter the one-time local access code printed in your terminal. Do not share it.</p>"
                    +'<form method="post" action="/login">'+field("code","Local access code",kind="password")+"<button>Open private console</button></form>")

    def _dashboard(self,result=None,cookie=None):
        j=Journal(self.server.journal_path)
        try:
            state,tip,count=j.read()
        finally:
            j.close()
        csrf=self.server.csrf
        body="<h1>QuantAI private paper connection</h1><p class='warning'>PAPER ONLY. No real orders, real funds, withdrawals, crypto execution or commercial data redistribution. IEX is a single-venue reference, not a consolidated market feed.</p>"
        body+="<p>Provider prices are requested only on button press. Paper submission is "+("enabled for this local session." if self.server.dispatch_enabled else "disabled; restart with explicit paper dispatch opt-in to enable.")+"</p>"
        if result is not None:
            body+="<section><h2>Latest requested result</h2><pre>"+esc(json.dumps(result,indent=2,ensure_ascii=True))+"</pre></section>"
        body+="<section><h2>1. Authorized market observation</h2>"+form("quote",csrf,field("ticker","US ticker"),"Fetch free IEX quote")+"</section>"
        body+="<section><h2>2. Read-only broker sandbox</h2>"+form("account",csrf,"","Read paper account")+form("reconcile_account",csrf,"","Compare paper account and recent orders")+form("reconcile_fills",csrf,"","Compare paper fill activities")+"</section>"
        body+="<section><h2>3. Stage whole-share paper buy</h2><p>Local USD 1,000 aggregate outstanding cap; regular session, limit-only, no short, leverage or real order placement.</p>"+form("stage",csrf,field("ticker","US ticker")+field("shares","Whole shares")+field("limit","Limit USD"),"Stage local paper intent")+"</section>"
        body+="<section><h2>4. Durable order state</h2><small>Events: "+str(count)+"; local digest: "+esc(tip)+"</small>"
        for cid,e in sorted(state.items(),reverse=True):
            i=e["intent"]
            body+="<section><h3>"+esc(cid)+" — "+esc(e["state"])+"</h3><pre>"+esc(json.dumps(e,indent=2))+"</pre>"
            idfield=hidden("client_id",cid)
            if e["state"]=="staged":
                body+=form("abandon",csrf,idfield,"Abandon undispatched paper intent")
                if self.server.dispatch_enabled:
                    body+=form("dispatch",csrf,idfield+hidden("intent_digest",digest(i))+field("confirmation","Type SUBMIT PAPER after reviewing the exact ticket"),"Submit to PAPER sandbox")
            if (self.server.dispatch_enabled and e["state"]=="provider_observed" and not e["cancel_attempted"]
                and e["observation"]["status"] in {"new","partially_filled"}):
                body+=form("cancel",csrf,idfield+hidden("provider_id",e["observation"]["provider_id"])
                           +field("confirmation","Type CANCEL PAPER to request sandbox cancellation"),"Request PAPER cancellation")
            if e["state"] in ("dispatch_unknown","cancel_unknown","provider_observed","terminal"):
                body+=form("reconcile_order",csrf,idfield,"Reconcile this order by client ID")
            body+="</section>"
        body+="</section><p><small>Separate paper account snapshots are not an atomic settlement statement. Unknown dispatch is never retried automatically. Local journal is not independent proof of authenticity or truncation protection.</small></p>"
        self._reply(200,body,cookie)

    def do_GET(self):
        if not self._host() or self.path!="/":
            self._reply(404,"<p>Unavailable.</p>")
            return
        try:
            if self._authorized():
                self._dashboard()
            else:
                self._login()
        except (ValueError,OSError,sqlite3.Error):
            self._reply(503,"<p>Local journal unavailable or inconsistent. Preserve it for review.</p>")

    def _fields(self):
        if self.headers.get_all("Content-Type")!=["application/x-www-form-urlencoded"]:
            raise ValueError("Expected local form.")
        if self.headers.get_all("Transfer-Encoding"):
            raise ValueError("Chunked form unsupported.")
        lengths=self.headers.get_all("Content-Length")
        if lengths is None or len(lengths)!=1 or not lengths[0].isdigit():
            raise ValueError("Invalid form length.")
        length=int(lengths[0])
        if not 1<=length<=MAX_POST:
            raise ValueError("Form too large.")
        body=self.rfile.read(length)
        if len(body)!=length:
            raise ValueError("Incomplete form.")
        raw=parse_qs(body.decode("utf-8"),strict_parsing=True,keep_blank_values=True,max_num_fields=10)
        if any(len(v)!=1 or len(k)>32 or len(v[0])>128 for k,v in raw.items()):
            raise ValueError("Invalid form fields.")
        return {k:v[0] for k,v in raw.items()}

    def do_POST(self):
        # Same-origin POST plus secret CSRF token; reject cross-site or DNS rebinding requests.
        if not self._host() or self.headers.get_all("Origin")!=[ORIGIN] or self.path not in ("/login","/action"):
            self._reply(403,"<p>Local origin required.</p>")
            return
        if time.monotonic()-self.server.last_action<1:
            self._reply(429,"<p>Wait one second before another request.</p>")
            return
        self.server.last_action=time.monotonic()
        try:
            fields=self._fields()
            if self.path=="/login":
                if (set(fields)!={"code"} or not self.server.login_code or
                    not hmac.compare_digest(fields["code"].encode("utf-8"),self.server.login_code.encode("ascii"))):
                    self._reply(403,"<p>Access code invalid or consumed. Restart the local console to sign in again.</p>")
                    return
                self.server.login_code=""
                self.server.session=secrets.token_urlsafe(32)
                self.server.csrf=secrets.token_urlsafe(32)
                self.server.expires=time.monotonic()+LIFETIME
                self._dashboard(cookie=f"qa_session={self.server.session}; HttpOnly; SameSite=Strict; Path=/; Max-Age={LIFETIME}")
                return
            if not self._authorized() or not hmac.compare_digest(fields.pop("csrf","").encode("utf-8"),self.server.csrf.encode("ascii")):
                self._reply(403,"<p>Local session or form expired. Restart the console.</p>")
                return
            action=fields.pop("action","")
            j=Journal(self.server.journal_path)
            try:
                p=self.server.provider
                if action=="quote" and set(fields)=={"ticker"}:
                    result=p.quote(fields["ticker"])
                elif action=="account" and not fields:
                    result=read_account(p)
                elif action=="reconcile_account" and not fields:
                    result=account_reconciliation(p,j)
                elif action=="reconcile_fills" and not fields:
                    result=fill_reconciliation(p,j)
                elif action=="stage" and set(fields)=={"ticker","shares","limit"} and fields["shares"].isascii() and fields["shares"].isdigit() and len(fields["shares"])<=3:
                    result=stage(p,j,"QA-"+secrets.token_hex(12),fields["ticker"],int(fields["shares"]),fields["limit"])
                elif action=="abandon" and set(fields)=={"client_id"}:
                    result={"journal_tip":j.append(fields["client_id"],"abandoned",{})}
                elif action=="reconcile_order" and set(fields)=={"client_id"}:
                    result=reconcile_order(p,j,fields["client_id"])
                elif action=="cancel" and self.server.dispatch_enabled and set(fields)=={"client_id","provider_id","confirmation"}:
                    if fields["confirmation"]!="CANCEL PAPER":
                        raise ValueError("Explicit paper cancellation confirmation missing.")
                    result=cancel(p,j,fields["client_id"],fields["provider_id"])
                elif action=="dispatch" and self.server.dispatch_enabled and set(fields)=={"client_id","intent_digest","confirmation"}:
                    state,_,_=j.read()
                    e=state.get(fields["client_id"])
                    if (e is None or fields["confirmation"]!="SUBMIT PAPER" or
                        fields["intent_digest"]!=digest(e["intent"])):
                        raise ValueError("Exact paper confirmation missing.")
                    result=dispatch(p,j,fields["client_id"],e["intent"])
                else:
                    raise ValueError("Unknown or disabled action.")
            finally:
                j.close()
            self._dashboard(result)
        except (ValueError,ProviderError,KeyError,TypeError,UnicodeError,OSError,sqlite3.Error):
            # Avoid echoing secrets or untrusted provider text.
            self._reply(422,"<p>Request withheld: invalid inputs, denied provider access, stale data, journal conflict or unavailable service. No automatic retry. <a href='/'>Return</a></p>")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal",type=Path,default=Path("artifacts")/"connected-paper.sqlite3")
    parser.add_argument("--interactive-credentials",action="store_true",help="Prompt locally without echoing credentials; never paste credentials in chat.")
    parser.add_argument("--enable-paper-dispatch",action="store_true",help="Enable individually confirmed simulated broker orders, never real trading.")
    args=parser.parse_args()
    if args.interactive_credentials:
        if not sys.stdin.isatty():
            parser.error("Interactive credentials require a local terminal.")
        print("Read the provider's current terms: https://alpaca.markets/disclosures")
        print("Use a free paper-only account and personal, noncommercial entitlement. No paid upgrade or real account keys.")
        if input("Type I_ACCEPT_PERSONAL_PAPER_ONLY to confirm: ")!="I_ACCEPT_PERSONAL_PAPER_ONLY":
            parser.error("Private paper-only use not confirmed.")
        config=PaperConfig(getpass.getpass("Paper key ID: "),getpass.getpass("Paper secret: "))
    else:
        config=PaperConfig.from_env()
    if args.journal.parent==Path("artifacts"):
        args.journal.parent.mkdir(exist_ok=True)
    j=Journal(args.journal)
    try:
        j.read()
    finally:
        j.close()
    provider=PaperProvider(config)
    try:
        with Console(args.journal,provider,args.enable_paper_dispatch) as server:
            print(f"Private paper console: {ORIGIN}",flush=True)
            print(f"One-time local access code: {server.login_code}",flush=True)
            print("Do not share the code or expose this server. Stop with Ctrl+C.",flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        provider.close()


if __name__=="__main__":
    main()
