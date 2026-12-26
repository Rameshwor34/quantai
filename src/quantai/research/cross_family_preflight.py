"""Private source-free diagnostics by explicit family, no scoring or valuation."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

from quantai.multicurrency import intake as portfolio
from quantai.research import executed_fill_intake as fill
from quantai.research import external_forecast_validation as forecast
from quantai.research import external_strategy_validation as strategy

SCHEMA = "quantai-private-import-preflight-metadata-v1"
RESULT = "quantai-private-import-preflight-v1"
MAX_METADATA = 16384
MAX_ISSUES = 128
FAMILIES = {"strategy": ("csv", strategy.MAX_BYTES), "forecast": ("csv", forecast.MAX_BYTES),
            "portfolio": ("json", portfolio.MAX_BYTES), "fill": ("json", fill.MAX_SOURCE_BYTES)}
CSV_HEADERS = {strategy.BASE_HEADER: "strategy", strategy.TURNOVER_HEADER: "strategy", forecast.HEADER: "forecast"}
JSON_SCHEMAS = {portfolio.INPUT_SCHEMA: "portfolio", fill.SCHEMA: "fill"}
METADATA_FIELDS = {"schema", "family", "source_authorization", "declarations"}
DECL_FIELDS = {"strategy": {"basis", "clock"}, "forecast": {"horizon_minutes", "as_of_utc", "block_length_issue_clusters"},
               "portfolio": {"mode", "holding_basis"}, "fill": {"execution_scope", "cash_flow_scope"}}
PORT_FIELDS = {"schema", "mode", "holding_basis", "base_currency", "anchor_currency", "valuation_at",
               "holdings_at", "max_mark_age_seconds", "max_fx_age_seconds", "currencies", "cash", "positions", "fx_quotes"}
FILL_FIELDS = {"schema", "declarations", "currency", "instruments", "opening", "closing", "fills"}
PORT_ROWS = {"currencies": ({"code", "minor_digits"}, 16),
             "cash": ({"currency", "amount_major"}, 16),
             "positions": ({"instrument", "currency", "quantity_units", "units_per_lot", "quote_basis", "mark"}, 64),
             "fx_quotes": ({"from_currency", "to_currency", "to_major_per_from_major", "event_at", "observed_at"}, 120)}
MARK_FIELDS = {"currency", "price_major", "price_basis", "event_at", "observed_at"}
SNAP_FIELDS = {"timestamp", "cash", "inventory"}
FILL_ROW = {"sequence", "fill_id", "timestamp", "instrument", "currency", "signed_quantity", "price", "fee"}
SHA = re.compile(r"[0-9a-f]{64}\Z")
REMEDIATION = {
    "input_bounds": "Choose a nonempty source within this family's byte limit.",
    "pin_invalid_or_mismatch": "Obtain or check the separate SHA-256 pin before parsing the source.",
    "unsupported_ascii_encoding": "Prepare a fresh neutral ASCII export; remove BOM and unsupported encoding deliberately.",
    "mixed_line_endings": "Use consistent LF or CRLF line endings in the neutral CSV.",
    "wrong_family": "Choose the matching declared workflow or prepare the expected neutral schema; no automatic dispatch.",
    "unrecognized_schema": "Use the exact documented schema/version and the chosen input format.",
    "missing_fields": "Include all listed required neutral field names; do not guess their values.",
    "unknown_fields": "Remove or explicitly map unsupported fields from the neutral export; unknown names are deliberately omitted.",
    "duplicate_field": "Resolve duplicate CSV headers or JSON keys in the original source.",
    "malformed_json": "Correct the original JSON object syntax; do not re-create absent data.",
    "json_noninteger_number": "Use exact JSON integers only where declared and monetary decimal strings as specified.",
    "structure_bounds": "Split oversized or overly nested source into supported bounded, separately validated inputs.",
    "invalid_object_or_array": "Use the documented exact object or row-list shape for this section.",
    "row_count": "Supply a supported number of complete records without fabricating observations.",
    "header_order": "Reorder the documented CSV header and corresponding cells together without renaming values.",
    "row_width": "Every row must have the exact number of documented comma-separated cells; do not fill gaps.",
    "empty_required_cell": "Provide the recorded value or leave the source blocked; do not infer missing values.",
    "metadata_missing": "Supply the explicit preflight metadata JSON including source authorization and workflow declarations.",
    "metadata_scope_mismatch": "Correct the metadata schema/family to match the intended workflow.",
    "metadata_declaration_invalid": "Review the documented units, clocks, basis, horizon, or scope; do not choose a value merely to pass.",
    "rights_unknown": "Independently review ownership and permission; a declaration is not license verification.",
    "metadata_source_conflict": "Resolve disagreement between metadata and embedded source declarations.",
    "inventory_support_mismatch": "Explicitly enumerate each declared opening/closing instrument balance; no inferred zeros.",
    "invalid_field_type_or_text": "Preserve original exact decimal strings, identifiers, timestamps and integer fields in the neutral format.",
    "duplicate_record_identity": "Deduplicate only against actual original execution or instrument records; do not discard distinct fills.",
    "fill_sequence_mismatch": "Use the actual contiguous declared fill sequence beginning at one; do not infer missing executions.",
    "fill_order_or_window": "Check actual source timestamps, chronological fill order, and explicit before/after snapshot bounds.",
    "native_numeric_rejected": "Review documented numeric domain, precision and exact units; do not clamp or round values to pass.",
    "native_date_or_time_rejected": "Use real, canonical, in-scope UTC/date labels and verify the underlying timestamps.",
    "native_order_or_duplicate_rejected": "Resolve duplicate identifiers or date/key ordering against original source records.",
    "native_clock_or_horizon_rejected": "Review declared frequency, horizon, cutoff and availability ordering without introducing future data.",
    "native_label_or_probability_rejected": "Use recorded binary labels, paired availability and valid probability values; never invent labels.",
    "native_units_or_identity_rejected": "Review currency, quote direction, holding identity, exact lots or compatible mark basis.",
    "native_admission_rejected": "Run the designated native adapter privately after correcting its documented input contract.",
    "diagnostics_truncated": "Additional distinct schema issues were omitted to keep this receipt bounded.",
}


class _Diagnostic(Exception):
    def __init__(self, code: str):
        self.code = code


class Issues:
    def __init__(self):
        self.counts = Counter()
        self.truncated = False

    def add(self, code: str, section: str, *, fields: tuple[str, ...] = (), count: int = 1):
        # fields comes ONLY from the known contract constants, never an external key.
        key = (code, section, fields)
        if key not in self.counts and len(self.counts) >= MAX_ISSUES:
            self.truncated = True
            return
        self.counts[key] += count

    def document(self):
        rows = [{"code": code, "section": section, "known_fields": list(fields),
                 "occurrences": count, "remediation": REMEDIATION[code]}
                for (code,section,fields),count in sorted(self.counts.items())]
        if self.truncated:
            rows.append({"code":"diagnostics_truncated","section":"source","known_fields":[],
                         "occurrences":1,"remediation":REMEDIATION["diagnostics_truncated"]})
        return rows

    def has_block(self):
        return self.truncated or any(code != "rights_unknown" for code,_,_ in self.counts)


def _json(raw: bytes):
    def pairs(items):
        out = {}
        for k,v in items:
            if k in out:
                raise _Diagnostic("duplicate_field")
            out[k] = v
        return out

    def noninteger(_):
        raise _Diagnostic("json_noninteger_number")

    def small_int(s):
        if len(s) > 32:
            raise _Diagnostic("structure_bounds")
        return int(s)

    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise _Diagnostic("unsupported_ascii_encoding") from None
    try:
        result = json.loads(text,object_pairs_hook=pairs,parse_constant=noninteger,
                            parse_float=noninteger,parse_int=small_int)
    except RecursionError:
        raise _Diagnostic("structure_bounds") from None
    except (ValueError,TypeError):
        raise _Diagnostic("malformed_json") from None
    stack = [(result,0)]
    count = 0
    while stack:
        v,depth = stack.pop()
        count += 1
        if count > 100000 or depth > 16:
            raise _Diagnostic("structure_bounds")
        if type(v) is dict:
            stack.extend((x,depth+1) for x in v.values())
        elif type(v) is list:
            stack.extend((x,depth+1) for x in v)
        elif type(v) is str and len(v)>4096:
            raise _Diagnostic("structure_bounds")
    return result


def _fields(value, expected, issues, section):
    if type(value) is not dict:
        issues.add("invalid_object_or_array",section)
        return False
    keys = set(value)
    missing = tuple(sorted(set(expected)-keys))
    if missing:
        issues.add("missing_fields",section,fields=missing)
    if keys-set(expected):
        issues.add("unknown_fields",section,count=len(keys-set(expected)))
    return not missing and keys==set(expected)


def _list(value, low, high, issues, section):
    if type(value) is not list:
        issues.add("invalid_object_or_array",section)
        return []
    if not low<=len(value)<=high:
        issues.add("row_count",section)
        return []
    return value


def _typed(obj, strings, integers, issues, section):
    bad = tuple(sorted(k for k in strings if k in obj and type(obj[k]) is not str))
    bad += tuple(sorted(k for k in integers if k in obj and type(obj[k]) is not int))
    if bad:
        issues.add("invalid_field_type_or_text",section,fields=bad)


def _pin_status(blob, expected, issues, section):
    if expected is None:
        return "not_supplied"
    if type(expected) is not str or SHA.fullmatch(expected) is None or hashlib.sha256(blob).hexdigest()!=expected:
        issues.add("pin_invalid_or_mismatch",section)
        return "mismatch"
    return "matched_byte_identity_only"


def _metadata(blob, expected_family, issues):
    if blob is None:
        issues.add("metadata_missing","metadata")
        return None,"not_declared"
    if type(blob) is not bytes or not 0<len(blob)<=MAX_METADATA:
        issues.add("input_bounds","metadata")
        return None,"not_declared"
    try:
        value = _json(blob)
    except _Diagnostic as exc:
        issues.add(exc.code,"metadata")
        return None,"not_declared"
    if not _fields(value,METADATA_FIELDS,issues,"metadata"):
        return None,"not_declared"
    if value["schema"] != SCHEMA or value["family"] != expected_family:
        issues.add("metadata_scope_mismatch","metadata")
        return None,"not_declared"
    rights = value["source_authorization"]
    if rights == "user_owned_or_authorized":
        rights_status = "user_declared_authorized_not_verified"
    elif rights == "unknown_or_not_verified":
        rights_status = "unknown_or_not_verified"
        issues.add("rights_unknown","metadata")
    else:
        issues.add("metadata_declaration_invalid","metadata",fields=("source_authorization",))
        rights_status = "not_declared"
    d = value["declarations"]
    if not _fields(d,DECL_FIELDS[expected_family],issues,"metadata_declarations"):
        return None,rights_status
    invalid = []
    if expected_family=="strategy":
        if d["basis"] not in ("gross","net"):
            invalid.append("basis")
        if d["clock"] not in ("business_daily","calendar_daily"):
            invalid.append("clock")
    elif expected_family=="forecast":
        if type(d["horizon_minutes"]) is not int or not 1<=d["horizon_minutes"]<=forecast.MAX_HORIZON_MINUTES:
            invalid.append("horizon_minutes")
        if (type(d["block_length_issue_clusters"]) is not int
                or not 1<=d["block_length_issue_clusters"]<=forecast.MAX_BLOCK_LENGTH):
            invalid.append("block_length_issue_clusters")
        try:
            forecast.parse_utc(d["as_of_utc"])
        except (ValueError,TypeError):
            invalid.append("as_of_utc")
    else:
        expected = ({"mode":portfolio.MODE,"holding_basis":portfolio.SCOPE} if expected_family=="portfolio"
                    else {k:fill.DECLARATIONS[k] for k in DECL_FIELDS["fill"]})
        invalid.extend(k for k,v in expected.items() if d[k]!=v)
    if invalid:
        issues.add("metadata_declaration_invalid","metadata_declarations",fields=tuple(sorted(invalid)))
        return None,rights_status
    return d,rights_status


def _csv(raw, family, issues):
    try:
        text=raw.decode("ascii")
    except UnicodeDecodeError:
        issues.add("unsupported_ascii_encoding","source")
        return "unknown",None
    if "\r" in text:
        rest=text.replace("\r\n","")
        if "\r" in rest or "\n" in rest:
            issues.add("mixed_line_endings","source")
            return "unknown",None
        text=text.replace("\r\n","\n")
    lines=text.split("\n")
    if lines[-1]=="":
        lines.pop()
    if not lines:
        issues.add("unrecognized_schema","source_header")
        return "unknown",0
    header=lines[0]
    observed=CSV_HEADERS.get(header,"unknown")
    if observed!="unknown" and observed!=family:
        issues.add("wrong_family","source_header")
        return observed,len(lines)-1
    if family not in ("strategy","forecast"):
        issues.add("unrecognized_schema","source_header")
        return observed,len(lines)-1
    names=header.split(",")
    expected=(strategy.TURNOVER_HEADER if "turnover" in names else strategy.BASE_HEADER) if family=="strategy" else forecast.HEADER
    target=expected.split(",")
    if len(set(names))!=len(names):
        issues.add("duplicate_field","source_header",count=len(names)-len(set(names)))
    missing=tuple(k for k in target if k not in names)
    unknown=len(set(names)-set(target))
    if missing:
        issues.add("missing_fields","source_header",fields=missing)
    if unknown:
        issues.add("unknown_fields","source_header",count=unknown)
    if not missing and not unknown and header!=expected:
        issues.add("header_order","source_header")
    count=len(lines)-1
    low,high=(strategy.MIN_ROWS,strategy.MAX_ROWS) if family=="strategy" else (1,forecast.MAX_ROWS)
    if not low<=count<=high:
        issues.add("row_count","source_records")
        return observed,count
    if header==expected:
        required=set(target) if family=="strategy" else {"instrument","issue_utc","target_utc"}
        for line in lines[1:]:
            cells=line.split(",")
            if len(cells)!=len(target):
                issues.add("row_width","source_records")
                continue
            for name,cell in zip(target,cells,strict=True):
                if name in required and not cell:
                    issues.add("empty_required_cell","source_records",fields=(name,))
    return observed,count


def _json_source(raw,family,issues):
    try:
        value=_json(raw)
    except _Diagnostic as exc:
        issues.add(exc.code,"source")
        return "unknown",None,None
    if type(value) is not dict:
        issues.add("invalid_object_or_array","source")
        return "unknown",None,None
    schema=value.get("schema")
    observed=JSON_SCHEMAS.get(schema,"unknown") if type(schema) is str else "unknown"
    if observed!="unknown" and observed!=family:
        issues.add("wrong_family","source")
        return observed,None,None
    if family not in ("portfolio","fill"):
        issues.add("unrecognized_schema","source")
        return observed,None,None
    expected_schema=portfolio.INPUT_SCHEMA if family=="portfolio" else fill.SCHEMA
    if schema!=expected_schema:
        issues.add("unrecognized_schema","source")
    if family=="portfolio":
        _fields(value,PORT_FIELDS,issues,"source")
        _typed(value,PORT_FIELDS-{"max_mark_age_seconds","max_fx_age_seconds","currencies","cash","positions","fx_quotes"},
               {"max_mark_age_seconds","max_fx_age_seconds"},issues,"source")
        for section,(expected,maximum) in PORT_ROWS.items():
            if section not in value:
                continue
            rows=_list(value[section],2 if section=="currencies" else 0,maximum,issues,section)
            for row in rows:
                if not _fields(row,expected,issues,section):
                    continue
                _typed(row,expected-{"minor_digits","mark"},expected&{"minor_digits"},issues,section)
                if section=="positions" and row["mark"] is not None:
                    if _fields(row["mark"],MARK_FIELDS,issues,"position_mark"):
                        _typed(row["mark"],MARK_FIELDS,(),issues,"position_mark")
        rows=value.get("positions")
    else:
        _fields(value,FILL_FIELDS,issues,"source")
        declarations=value.get("declarations")
        if _fields(declarations,set(fill.DECLARATIONS),issues,"embedded_declarations"):
            if declarations!=fill.DECLARATIONS:
                issues.add("metadata_declaration_invalid","embedded_declarations")
        _typed(value,{"schema","currency"},(),issues,"source")
        if type(value.get("currency")) is str and not fill.CURRENCY.fullmatch(value["currency"]):
            issues.add("invalid_field_type_or_text","source",fields=("currency",))
        instruments=_list(value.get("instruments"),1,fill.MAX_INSTRUMENTS,issues,"instruments")
        valid_ids=set()
        for symbol in instruments:
            try:
                identity=fill._identity(symbol)
            except (ValueError,TypeError):
                issues.add("invalid_field_type_or_text","instruments")
                continue
            if identity in valid_ids:
                issues.add("duplicate_record_identity","instruments")
            valid_ids.add(identity)
        snapshot_times={}
        for section in ("opening","closing"):
            snapshot=value.get(section)
            if _fields(snapshot,SNAP_FIELDS,issues,section):
                _typed(snapshot,{"timestamp","cash"},(),issues,section)
                invalid=[]
                try:
                    snapshot_times[section]=fill._stamp(snapshot["timestamp"])
                except (ValueError,TypeError):
                    invalid.append("timestamp")
                try:
                    fill._decimal(snapshot["cash"])
                except (ValueError,TypeError):
                    invalid.append("cash")
                if invalid:
                    issues.add("invalid_field_type_or_text",section,fields=tuple(sorted(invalid)))
                inventory=snapshot["inventory"]
                if type(inventory) is not dict:
                    issues.add("invalid_object_or_array",section+"_inventory")
                elif set(inventory)!=valid_ids:
                    issues.add("inventory_support_mismatch",section+"_inventory")
                elif any(type(v) is not str for v in inventory.values()):
                    issues.add("invalid_field_type_or_text",section+"_inventory")
        rows=_list(value.get("fills"),1,fill.MAX_FILLS,issues,"fills")
        identities=set()
        previous=None
        for sequence,row in enumerate(rows,start=1):
            if _fields(row,FILL_ROW,issues,"fills"):
                if type(row["sequence"]) is not int or row["sequence"]!=sequence:
                    issues.add("fill_sequence_mismatch","fills")
                if type(row["fill_id"]) is str:
                    if row["fill_id"] in identities:
                        issues.add("duplicate_record_identity","fills")
                    identities.add(row["fill_id"])
                try:
                    when=fill._stamp(row["timestamp"])
                    if ((previous is not None and when<previous)
                            or ("opening" in snapshot_times and when<=snapshot_times["opening"])
                            or ("closing" in snapshot_times and when>=snapshot_times["closing"])):
                        issues.add("fill_order_or_window","fills")
                    previous=when
                except (ValueError,TypeError):
                    pass
                _typed(row,FILL_ROW-{"sequence"},{"sequence"},issues,"fills")
                # Syntax-only checks using native exact lexical helpers, never replay.
                bad=[]
                for name,parser in (("timestamp",fill._stamp),("fill_id",fill._identity),("instrument",fill._identity),
                                    ("signed_quantity",fill._decimal),("price",fill._decimal),("fee",fill._decimal)):
                    try:
                        parser(row[name])
                    except (ValueError,TypeError):
                        bad.append(name)
                if bad:
                    issues.add("invalid_field_type_or_text","fills",fields=tuple(sorted(bad)))
    return observed,len(rows) if type(rows) is list else None,value


def _native_category(exc):
    # Only emit predefined categories; never return exception text, filename or value.
    msg=str(exc).lower()
    if any(k in msg for k in ("probability","label availability","labels must","label and availability")):
        return "native_label_or_probability_rejected"
    if any(k in msg for k in ("horizon","cutoff","weekend","quote clocks","clock must","holdings clock")):
        return "native_clock_or_horizon_rejected"
    if any(k in msg for k in ("ordered and unique","increasing and unique","duplicate")):
        return "native_order_or_duplicate_rejected"
    if any(k in msg for k in ("date","timestamp","utc clock","future market clock")):
        return "native_date_or_time_rejected"
    if any(k in msg for k in ("currency","instrument","lot","price basis","quote basis","fx quote","fx reduced")):
        return "native_units_or_identity_rejected"
    if any(k in msg for k in ("numeric","decimal","ratio","minor","positive","negative","rounding")):
        return "native_numeric_rejected"
    return "native_admission_rejected"


def _native_admission(family,source,decl,issues):
    try:
        if family=="strategy":
            strategy.parse_paired_csv(source,clock=decl["clock"])
        elif family=="forecast":
            forecast.parse_forecast_csv(source,horizon_minutes=decl["horizon_minutes"],
                                        as_of=decl["as_of_utc"],block_length=decl["block_length_issue_clusters"])
        elif family=="portfolio":
            portfolio.admit_intake(source)
        else:
            # The public fill reconciliation combines validation and cash replay.
            # Run only its strict envelope loader, not actual execution arithmetic.
            fill._load(source,hashlib.sha256(source).hexdigest())
            return "envelope_only_requires_reconciliation"
        return "native_parser_admitted_not_validated"
    except (ValueError,TypeError,KeyError,ArithmeticError,OverflowError) as exc:
        issues.add(_native_category(exc),"native_parser")
        return "native_parser_rejected"


def inspect_source(source: bytes, *, expected_family: str, metadata: bytes|None=None,
                   expected_source_sha256: str|None=None, expected_metadata_sha256: str|None=None) -> dict:
    """Diagnose exact neutral formats without native scoring, valuation or fill replay."""
    if type(expected_family) is not str or expected_family not in FAMILIES:
        raise ValueError("explicit supported family required")
    source_issues,meta_issues,native_issues=Issues(),Issues(),Issues()
    expected_format,limit=FAMILIES[expected_family]
    status="not_checked"
    source_size=len(source) if type(source) is bytes else 0
    metadata_size=len(metadata) if type(metadata) is bytes else 0
    observed="unknown"
    detected_format="unknown"
    records=None
    source_obj=None
    if type(source) is not bytes or not 0<len(source)<=limit:
        source_issues.add("input_bounds","source")
    else:
        status=_pin_status(source,expected_source_sha256,source_issues,"source")
        if status!="mismatch":
            prefix=source.lstrip(b" \r\n\t")[:1]
            if source.startswith(b"\xef\xbb\xbf"):
                source_issues.add("unsupported_ascii_encoding","source")
            elif prefix in (b"{",b"["):
                detected_format="json"
                observed,records,source_obj=_json_source(source,expected_family,source_issues)
            else:
                detected_format="csv"
                observed,records=_csv(source,expected_family,source_issues)
            if detected_format not in ("unknown",expected_format) and observed=="unknown":
                source_issues.add("unrecognized_schema","source_format")
    metadata_status="not_checked"
    if metadata is None:
        if expected_metadata_sha256 is not None:
            meta_issues.add("pin_invalid_or_mismatch","metadata")
            metadata_status="mismatch"
        declaration,rights=_metadata(None,expected_family,meta_issues)
    elif type(metadata) is not bytes or not 0<len(metadata)<=MAX_METADATA:
        meta_issues.add("input_bounds","metadata")
        declaration,rights=None,"not_declared"
    else:
        metadata_status=_pin_status(metadata,expected_metadata_sha256,meta_issues,"metadata")
        declaration,rights=(None,"not_declared") if metadata_status=="mismatch" else _metadata(metadata,expected_family,meta_issues)
    if declaration is not None and source_obj is not None and observed==expected_family:
        embedded=(source_obj.get("declarations") if expected_family=="fill" else source_obj)
        if type(embedded) is dict and any(embedded.get(k)!=v for k,v in declaration.items()):
            meta_issues.add("metadata_source_conflict","metadata_declarations")
    shape_ok=observed==expected_family and detected_format==expected_format and not source_issues.has_block()
    metadata_ok=declaration is not None and not meta_issues.has_block()
    native_status="not_run_shape_or_metadata_blocked"
    if shape_ok and metadata_ok:
        native_status=_native_admission(expected_family,source,declaration,native_issues)
    ready=(shape_ok and metadata_ok and not native_issues.has_block())
    final_status=("blocked" if not ready else "rights_review_required" if rights!="user_declared_authorized_not_verified"
                  else "preflight_ready_for_designated_native_validation")
    body={"schema":RESULT,"scope":"local_private_schema_diagnostics_only","status":final_status,
          "expected_family":expected_family,"detected_family":observed,"expected_format":expected_format,
          "detected_format":detected_format,"source":{"bytes":source_size,"pin_status":status,"record_count":records},
          "metadata":{"bytes":metadata_size,"pin_status":metadata_status,
                      "declaration_status":"admitted" if metadata_ok else "blocked","rights_status":rights},
          "shape_status":"admitted" if shape_ok else "blocked","native_admission_status":native_status,
          "actual_native_validation_run":False,"source_rights_verified":False,
          "diagnostics":source_issues.document()+meta_issues.document()+native_issues.document(),
          "limitations":["preflight_is_not_strategy_or_forecast_scoring_portfolio_valuation_or_fill_reconciliation",
                         "native_parser_admission_does_not_establish_performance_valuation_or_authenticity",
                         "only_known_schema_field_names_and_counts_no_raw_values_unknown_keys_paths_or_source_hashes",
                         "rights_are_user_declared_not_verified_no_automatic_family_switch_or_data_repair"]}
    body["body_sha256"]=hashlib.sha256(strategy.canonical_json(body)).hexdigest()
    return body


def receipt_bytes(source: bytes, **kwargs) -> bytes:
    return strategy.canonical_json(inspect_source(source,**kwargs))+b"\n"


def verify_receipt(receipt: bytes, source: bytes, *, expected_receipt_sha256: str, **kwargs) -> dict:
    if (type(receipt) is not bytes or not 0<len(receipt)<=256*1024
            or type(expected_receipt_sha256) is not str or SHA.fullmatch(expected_receipt_sha256) is None
            or hashlib.sha256(receipt).hexdigest()!=expected_receipt_sha256):
        raise ValueError("receipt pin mismatch")
    if receipt!=receipt_bytes(source,**kwargs):
        raise ValueError("receipt recomputation mismatch")
    return {"verified":True,"receipt_sha256":expected_receipt_sha256,"scope":"byte_identity_and_diagnostics_recomputation"}
