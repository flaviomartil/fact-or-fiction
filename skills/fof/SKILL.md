---
name: fact-or-fiction
description: "Bitemporal provenance receipts, Contradiction Court (SI units, Allen intervals, cohort/scope gating), and ATMS + 4-valued Belnap belief surgery. Trigger with /fof, 'fact or fiction', 'check provenance receipts', 'contradiction court', 'retract source', or 'bitemporal timeline'."
---

# Fact or Fiction (`/fof`)

**Facts have receipts. Beliefs have a history.**

Use this skill whenever an agent or researcher needs to:
1. Anchor quantitative or qualitative claims to immutable SHA-256 source spans (`ingest`).
2. Distinguish genuine contradictions from unit mismatches or disjoint populations (`conflicts`).
3. Retract or expire a compromised source without collapsing unrelated conclusions (`revise`).
4. Query what was true and what was known at any historical timestamp (`timeline`).

## Quick Commands

- `fof --no-color doctor` — Verify runtime, SQLite WAL support, and engine readiness.
- `fof --no-color demo` — Run the 3-paper Contradiction Court fixture (contested state).
- `fof --no-color demo --retract` — Run ATMS belief surgery to excise `preprint-gamma-2025`.
- `fof --format html --output dossier.html demo --retract` — Render the dark-mode HTML Evidence Court Dossier.
- `fof timeline --valid-at 2024-08-01T00:00:00Z --known-at 2024-09-01T00:00:00Z` — Bitemporal as-of query.
- `fof mcp` — Start the stdio MCP 2026 JSON-RPC 2.0 server.

## References and Helpers

- See `references/examples.md` for worked input/output pairs and Belnap verdict templates.
- Use `scripts/fof_helper.py` to compute SHA-256 `span_hash` receipts for new JSON bundles.
- Use `assets/sample_bundle.json` as a ready-to-ingest claim bundle template.
