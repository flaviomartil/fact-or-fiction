"""Unit and integration tests for Fact or Fiction (stdlib unittest only)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fact_or_fiction.cli import main as cli_main  # noqa: E402
from fact_or_fiction.engine import (  # noqa: E402
    EvidenceCourt,
    allen_interval_relation,
    build_demo_court,
    normalize_unit,
    scopes_compatible,
)
from fact_or_fiction.mcp_server import process_jsonrpc_message  # noqa: E402
from fact_or_fiction.models import (  # noqa: E402
    ActionIntent,
    BelnapValue,
    ConflictKind,
    SourceReceipt,
)
from fact_or_fiction.policy import PolicyGuard, PolicyViolation  # noqa: E402
from fact_or_fiction.reports import format_report  # noqa: E402
from fact_or_fiction.storage import EvidenceStore, export_jsonld  # noqa: E402


class TestReceiptsAndUnits(unittest.TestCase):
    def test_receipt_rejects_tampered_hash_and_empty_quote(self) -> None:
        with self.assertRaises(ValueError):
            SourceReceipt(
                source_id="s1",
                title="Empty",
                quote="   ",
                char_start=0,
                char_end=3,
                recorded_at="2025-01-01T00:00:00Z",
            )
        with self.assertRaises(ValueError):
            SourceReceipt(
                source_id="s1",
                title="Tampered",
                quote="Valid quote",
                char_start=0,
                char_end=11,
                recorded_at="2025-01-01T00:00:00Z",
                span_hash="0" * 64,
            )

    def test_si_unit_normalization(self) -> None:
        v1, u1, d1 = normalize_unit(120.0, "ms")
        v2, u2, d2 = normalize_unit(0.12, "s")
        self.assertEqual((u1, d1), ("s", "time"))
        self.assertEqual((u2, d2), ("s", "time"))
        self.assertAlmostEqual(v1, v2, places=6)

        v3, u3, _ = normalize_unit(78.5, "%")
        self.assertEqual(u3, "ratio")
        self.assertAlmostEqual(v3, 0.785, places=6)

    def test_allen_intervals_and_scope_gating(self) -> None:
        rel_before, ov_before = allen_interval_relation(
            "2024-01-01", "2024-03-01", "2024-04-01", "2024-06-01"
        )
        self.assertEqual(rel_before, "before")
        self.assertFalse(ov_before)

        rel_ov, ov_true = allen_interval_relation(
            "2024-01-01", "2024-06-01", "2024-03-01", "2024-09-01"
        )
        self.assertEqual(rel_ov, "overlaps")
        self.assertTrue(ov_true)

        ok, _reason = scopes_compatible(
            "pediatric-cohort", "nordic", "geriatric-cohort", "us-east"
        )
        self.assertFalse(ok)


class TestContradictionCourtAndATMS(unittest.TestCase):
    def test_demo_contested_and_scope_reconciled(self) -> None:
        court = build_demo_court(retract_preprint=False)
        rep = court.evaluate()

        kinds = {
            (v.assertion_a, v.assertion_b): v.kind for v in rep.verdicts
        }
        self.assertEqual(
            kinds[("alpha-lat-01", "beta-lat-01")], ConflictKind.UNIT_RECONCILED
        )
        self.assertEqual(
            kinds[("alpha-eff-01", "beta-eff-01")], ConflictKind.SCOPE_DISJOINT
        )
        self.assertEqual(
            kinds[("alpha-lat-01", "gamma-lat-01")], ConflictKind.CONTRADICTION
        )

        belnap_map = {n.claim_key: n.belnap for n in rep.atms_nodes}
        self.assertEqual(
            belnap_map["Drug-X | latency_reduction | adult-icu | eu-central"],
            BelnapValue.CONTESTED,
        )
        self.assertEqual(
            belnap_map["Drug-X | efficacy_rate | pediatric-cohort | nordic"],
            BelnapValue.TRUE,
        )
        self.assertTrue(len(rep.nogoods) >= 1)

    def test_atms_belief_surgery_isolates_retraction(self) -> None:
        court = build_demo_court(retract_preprint=True)
        rep = court.evaluate()

        belnap_map = {n.claim_key: n.belnap for n in rep.atms_nodes}
        self.assertEqual(
            belnap_map["Drug-X | latency_reduction | adult-icu | eu-central"],
            BelnapValue.TRUE,
        )
        self.assertEqual(
            belnap_map["Drug-X | efficacy_rate | pediatric-cohort | nordic"],
            BelnapValue.TRUE,
        )
        self.assertEqual(
            belnap_map["Drug-X | efficacy_rate | geriatric-cohort | us-east"],
            BelnapValue.TRUE,
        )
        self.assertEqual(rep.nogoods, [])

    def test_bitemporal_timeline_as_of(self) -> None:
        court = build_demo_court(retract_preprint=True)
        # Before preprint-gamma-2025 was recorded (2025-01-20), latency was TRUE
        early = court.timeline(
            valid_at="2024-08-01T00:00:00Z", known_at="2024-09-01T00:00:00Z"
        )
        early_map = {n.claim_key: n.belnap for n in early.atms_nodes}
        self.assertEqual(
            early_map["Drug-X | latency_reduction | adult-icu | eu-central"],
            BelnapValue.TRUE,
        )

        # On 2025-02-01 (after gamma recorded, before 2025-02-14 retraction), CONTESTED
        mid = court.timeline(
            valid_at="2025-02-01T00:00:00Z", known_at="2025-02-01T00:00:00Z"
        )
        mid_map = {n.claim_key: n.belnap for n in mid.atms_nodes}
        self.assertEqual(
            mid_map["Drug-X | latency_reduction | adult-icu | eu-central"],
            BelnapValue.CONTESTED,
        )


class TestPolicyStorageAndInterfaces(unittest.TestCase):
    def test_policy_read_only_and_path_containment(self) -> None:
        guard = PolicyGuard(read_only=True, workspace_root=Path.cwd())
        with self.assertRaises(PolicyViolation):
            guard.authorize_mutation(None, "ingest", "s1", {})
        with self.assertRaises(PolicyViolation):
            guard.resolve_safe_path("../../outside.txt")

    def test_sqlite_wal_and_jsonld_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "court.db"
            store = EvidenceStore(db_path)
            court = build_demo_court(store=store, retract_preprint=True)
            rep = court.evaluate()
            jld = export_jsonld(rep)
            self.assertEqual(jld["@type"], "fof:BitemporalEvidenceCourt")
            self.assertEqual(len(jld["receipts"]), 3)
            self.assertTrue(len(store.load_events()) >= 4)
            store.close()

    def test_html_dossier_and_cli_and_mcp(self) -> None:
        court = build_demo_court(retract_preprint=False)
        html_out = format_report(court.evaluate(), fmt="html")
        self.assertIn("ATMS &amp; 4-Valued Belnap Justification Ledger", html_out)
        self.assertIn("CONTESTED", html_out)

        self.assertEqual(cli_main(["--no-color", "doctor"]), 0)
        self.assertEqual(cli_main(["--dry-run", "demo", "--retract"]), 0)

        init_resp = process_jsonrpc_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        )
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "fact-or-fiction")

        tools_resp = process_jsonrpc_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        )
        tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
        self.assertIn("fof_conflicts", tool_names)
        self.assertIn("fof_revise", tool_names)

        demo_resp = process_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "fof_demo", "arguments": {"retract_preprint": True}},
            }
        )
        self.assertFalse(demo_resp["result"]["isError"])
        parsed = json.loads(demo_resp["result"]["content"][0]["text"])
        self.assertEqual(parsed["nogoods"], [])


if __name__ == "__main__":
    unittest.main()
