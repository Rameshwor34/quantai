"""Local command-line workflow for contract-bound synthetic research recipes."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from quantai_api.contract import canonical_json
from quantai_api.offline_client import ClientContractError, execute_local, response_receipt, retry_advice
from quantai_api.recipe_document import (
    MAX_DOCUMENT_BYTES,
    MAX_ENVELOPE_BYTES,
    conditional_document,
    draft_document,
    import_document,
    local_contract,
    parse_document,
    review_document,
)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # Avoid echoing unexpected user-provided arguments.
        self.print_usage(sys.stderr)
        self.exit(2, "invalid arguments; use --help for supported options\n")


def _parser() -> argparse.ArgumentParser:
    p = _Parser(description="Local QuantAI recipe workflow; synthetic research, no network or credentials.")
    commands = p.add_subparsers(dest="action", required=True)
    commands.add_parser("contract", help="show installed contract fingerprint")
    for name, description in (
        ("draft", "validate a JSON specification, dry-run by default"),
        ("review", "dry-run a portable recipe document"),
        ("conditional", "prepare conditional replay from document and aggregate receipt"),
        ("execute", "execute one recipe in local TestClient; explicit flag required"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--input", type=Path, help="read bounded JSON from file; default stdin")
        if name in ("draft", "conditional"):
            command.add_argument("--emit-recipe", action="store_true",
                                 help="explicitly emit portable recipe with normalized synthetic inputs")
        if name == "execute":
            command.add_argument("--execute-local", action="store_true",
                                 help="authorize one local ASGI request; never contacts network")
            command.add_argument("--attempt", type=int, choices=(1, 2), default=1,
                                 help="label one explicit attempt; no automatic retries")
    return p


def _read(path: Path | None, *, envelope: bool = False) -> dict:
    limit = MAX_ENVELOPE_BYTES if envelope else MAX_DOCUMENT_BYTES
    try:
        if path is None:
            raw = sys.stdin.buffer.read(limit + 1)
        else:
            with path.open("rb") as source:
                raw = source.read(limit + 1)
    except OSError:
        raise ClientContractError("recipe input unavailable") from None
    return parse_document(raw, envelope=envelope)


def _print(payload: dict) -> None:
    sys.stdout.write(canonical_json(payload).decode("ascii") + "\n")


def _execute(document: dict, contract, attempt: int) -> tuple[dict, int]:
    # Explicit source checkout public bundle only. Never use arbitrary environment
    # overrides or perform a request to an external server.
    from fastapi.testclient import TestClient

    from quantai_api.main import app
    from quantai_api.store import WebStore

    recipe = import_document(contract, document)
    public = Path(__file__).resolve().parents[3] / "apps" / "web" / "public" / "data"
    if not (public / "index.json").is_file():
        raise ClientContractError("source checkout public demo bundle unavailable")
    previous = getattr(app.state, "store", None)
    had_store = hasattr(app.state, "store")
    app.state.store = WebStore(public)
    try:
        with TestClient(app) as client:
            verified, _ = execute_local(client, recipe)
    finally:
        if had_store:
            app.state.store = previous
        else:
            del app.state.store
    report = {
        "attempt": attempt,
        "receipt": response_receipt(recipe, verified),
        "retry_advice": retry_advice(recipe, verified, attempt=attempt),
    }
    return report, 0 if verified.status_code in (200, 304) else 3


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        # Check explicit action before reading input or creating a TestClient.
        if args.action == "execute" and not args.execute_local:
            raise ClientContractError("execution requires --execute-local")
        contract = local_contract()
        if args.action == "contract":
            _print({
                "api_version": contract.api_version, "contract_sha256": contract.schema_sha256,
                "admitted_operation_count": len(contract.operation_ids),
                "scope": "Installed local contract; digest is not a signature.",
            })
            return 0
        data = _read(args.input, envelope=args.action == "conditional")
        if args.action == "draft":
            document = draft_document(contract, data)
        elif args.action == "conditional":
            if set(data) != {"document", "receipt"}:
                raise ClientContractError("conditional input requires document and receipt")
            document = conditional_document(contract, data["document"], data["receipt"])
        elif args.action == "review":
            document = data
        else:
            report, status = _execute(data, contract, args.attempt)
            _print(report)
            return status
        # Portable output is opt-in; all routine reviews omit raw input values.
        if getattr(args, "emit_recipe", False):
            _print(document)
        else:
            _print(review_document(contract, document))
        return 0
    except Exception:
        # Do not include exception strings; callers can review schema and document
        # requirements without echoing potentially sensitive input or local paths.
        sys.stderr.write("recipe workflow rejected: invalid input, incompatible contract, or local verification failure\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
