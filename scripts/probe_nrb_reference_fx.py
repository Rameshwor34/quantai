"""Opt-in one-request NRB daily reference research capture; private only."""
from __future__ import annotations

import argparse
import json
import ssl
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from quantai.data.nrb_reference_fx import MAX_BYTES, MAX_DAYS, NRB_URL, day, need, receipt


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def probe(start: str, end: str, out: Path | None = None) -> dict:
    first, last = day(start), day(end)
    now = datetime.now(UTC)
    need(1 <= (last - first).days + 1 <= MAX_DAYS and last <= now.astimezone(ZoneInfo("Asia/Kathmandu")).date(),
         "Choose a past or current range of 1–31 calendar dates.")
    if out is not None:
        need(out.name.endswith(".nrb-reference.json") and not out.exists(), "Choose a new .nrb-reference.json file.")
    url = NRB_URL + "?" + urllib.parse.urlencode({"page": 1, "per_page": 31, "from": start, "to": end})
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with opener.open(request, timeout=15) as response:
        need(response.status == 200 and response.geturl() == url, "Unexpected HTTP response or redirect.")
        need(response.headers.get_content_type() == "application/json", "Unexpected content type.")
        raw = response.read(MAX_BYTES + 1)
        captured = datetime.now(UTC)
    result = receipt(raw, captured)
    need(result["from"] == start and result["to"] == end, "Requested range differs from response.")
    if out is not None:
        # Explicit local retention only. No automatic archive, overwrite or repository write.
        with out.open("xb") as stream:
            stream.write(raw)
    return {**result, "url": url, "device_receipt_utc": captured.isoformat(),
            "raw_saved_locally_by_request": out is not None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--to", dest="end", required=True)
    parser.add_argument("--private-review", action="store_true", help="Confirm private local research use.")
    parser.add_argument("--out", type=Path, help="Optional private original file; separately confirm retention rights.")
    args = parser.parse_args()
    if not args.private_review:
        parser.error("Explicit --private-review required.")
    try:
        print(json.dumps(probe(args.start, args.end, args.out), indent=2, sort_keys=True))
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "withheld", "error_class": type(exc).__name__}))
        raise SystemExit(1) from None
