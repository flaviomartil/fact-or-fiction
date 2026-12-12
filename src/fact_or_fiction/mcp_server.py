"""Stdio MCP 2026 JSON-RPC 2.0 server for Fact or Fiction."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .engine import EvidenceCourt, build_demo_court
from .models import ActionIntent, SourceReceipt
from .policy import PolicyGuard
from .storage import EvidenceStore, export_jsonld

PROTOCOL_VERSION = "2025-11-25"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "fof_doctor",
        "description": "Verify Fact or Fiction runtime health, SQLite WAL support, and SI/ATMS engine readiness.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "fof_demo",
        "description": "Run the deterministic 3-paper Contradiction Court and ATMS belief surgery demo.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "retract_preprint": {"type": "boolean", "default": False}
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "fof_ingest",
        "description": "Ingest a SourceReceipt and structured bitemporal assertions into a ledger DB.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "db_path": {"type": "string", "default": ":memory:"},
                "receipt": {"type": "object"},
                "assertions": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["receipt", "assertions"],
        },
    },
    {
        "name": "fof_check",
        "description": "Check Belnap truth value and provenance receipts for a subject/predicate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "db_path": {"type": "string", "default": ":memory:"},
                "subject": {"type": "string"},
                "predicate": {"type": "string"},
            },
            "required": ["subject"],
        },
    },
    {
        "name": "fof_conflicts",
        "description": "Run the Contradiction Court (SI units, Allen intervals, cohort/location scope gating).",
        "inputSchema": {
            "type": "object",
            "properties": {"db_path": {"type": "string", "default": ":memory:"}},
        },
    },
    {
        "name": "fof_revise",
        "description": "Retract or expire a source assumption via ATMS belief surgery.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "db_path": {"type": "string"},
                "source_id": {"type": "string"},
                "retracted_at": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["db_path", "source_id", "retracted_at", "reason"],
        },
    },
    {
        "name": "fof_timeline",
        "description": "Run a bitemporal as-of query (valid_at, known_at).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "db_path": {"type": "string", "default": ":memory:"},
                "valid_at": {"type": "string"},
                "known_at": {"type": "string"},
            },
        },
    },
]


def _open_court(db_path: str | None, read_only: bool = True) -> EvidenceCourt:
    path = db_path or ":memory:"
    if path == ":memory:":
        return build_demo_court(EvidenceStore(":memory:"), retract_preprint=False)
    return EvidenceCourt(
        store=EvidenceStore(Path(path)),
        policy=PolicyGuard(read_only=read_only, workspace_root=Path.cwd()),
    )


def handle_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "fof_doctor":
        return {
            "status": "ok",
            "version": __version__,
            "engine": "ATMS + 4-valued Belnap + SI + Allen intervals",
        }
    if name == "fof_demo":
        retract = bool(args.get("retract_preprint", False))
        court = build_demo_court(retract_preprint=retract)
        return export_jsonld(court.evaluate())
    if name == "fof_ingest":
        db_path = args.get("db_path", ":memory:")
        store = EvidenceStore(db_path)
        court = EvidenceCourt(store=store, policy=PolicyGuard(read_only=False))
        r_dict = args["receipt"]
        receipt = SourceReceipt(**r_dict)
        assertions = args["assertions"]
        intent = ActionIntent.create(
            "ingest",
            receipt.source_id,
            {"receipt": receipt.to_dict(), "assertions": assertions},
            receipt.recorded_at,
        )
        ingested = court.ingest(receipt, assertions, intent=intent)
        return {"ingested": [a.to_dict() for a in ingested]}
    if name == "fof_check":
        court = _open_court(args.get("db_path"), read_only=True)
        return court.check_claim(args["subject"], args.get("predicate"))
    if name == "fof_conflicts":
        court = _open_court(args.get("db_path"), read_only=True)
        return {"verdicts": [v.to_dict() for v in court.conflicts()]}
    if name == "fof_revise":
        court = _open_court(args["db_path"], read_only=False)
        payload = {
            "source_id": args["source_id"],
            "retracted_at": args["retracted_at"],
            "reason": args["reason"],
        }
        intent = ActionIntent.create(
            "revise", args["source_id"], payload, args["retracted_at"]
        )
        rep = court.revise(
            args["source_id"], args["retracted_at"], args["reason"], intent=intent
        )
        return rep.to_dict()
    if name == "fof_timeline":
        court = _open_court(args.get("db_path"), read_only=True)
        rep = court.timeline(
            valid_at=args.get("valid_at"), known_at=args.get("known_at")
        )
        return rep.to_dict()
    raise KeyError(f"Unknown MCP tool: {name}")


def process_jsonrpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response (or None for notifications)."""
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "fact-or-fiction", "version": __version__},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            data = handle_tool_call(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> int:
    """Run blocking stdio JSON-RPC 2.0 loop."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = process_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0
