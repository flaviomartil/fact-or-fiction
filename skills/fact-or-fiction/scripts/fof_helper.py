"""Helper script to compute immutable SHA-256 span_hash receipts for claim bundles."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def compute_span_hash(source_id: str, quote: str, char_start: int, char_end: int) -> str:
    payload = f"{source_id}|{char_start}|{char_end}|{quote}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def stamp_bundle(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    r = data["receipt"]
    r["span_hash"] = compute_span_hash(
        r["source_id"], r["quote"], int(r["char_start"]), int(r["char_end"])
    )
    return data


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: python fof_helper.py <bundle.json>\n")
        raise SystemExit(2)
    stamped = stamp_bundle(Path(sys.argv[1]))
    sys.stdout.write(json.dumps(stamped, indent=2) + "\n")
