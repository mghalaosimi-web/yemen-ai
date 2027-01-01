import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from backend.services import source_registry
from backend.services.claim_grounding import ClaimGroundingEngine
from backend.services.external_research import (
    ExternalResearchAgent,
    _pinned_dns,
    resolve_and_validate_public_url,
)
from backend.services.response_routing import classify_response_route


class SourceIntelligenceCompleteTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.connect_patch = patch.object(source_registry, "connect", return_value=self.db)
        self.connect_patch.start()
        source_registry.ensure_schema()

    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()

    def test_ssrf_blocks_private_and_metadata_ips_and_pins_dns(self):
        for bad in (
            "http://127.0.0.1/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost:8000/api/health",
            "http://internal.local/secret",
            "file:///etc/passwd",
        ):
            ok, ip, host = resolve_and_validate_public_url(bad)
            self.assertFalse(ok, f"Expected SSRF block for {bad}")
            self.assertIsNone(ip)

        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]):
            ok, ip, host = resolve_and_validate_public_url("https://example.org/article")
            self.assertTrue(ok)
            self.assertEqual(ip, "93.184.216.34")
            self.assertEqual(host, "example.org")

        seen_hosts = []

        def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
            seen_hosts.append(host)
            return [(2, 1, 6, "", (host, port))]

        with patch("socket.getaddrinfo", side_effect=fake_getaddrinfo):
            with _pinned_dns("example.org", "93.184.216.34"):
                import socket
                socket.getaddrinfo("example.org", 443)
        self.assertEqual(seen_hosts, ["93.184.216.34"])

    def test_connector_adapter_contracts_and_outcomes(self):
        agent = ExternalResearchAgent()
        health = agent.health(check_live=False)
        self.assertEqual(health["status"], "configured")
        self.assertTrue(health["details"]["url_reader"]["ssrf_pinned"])

        with patch("backend.services.external_research._search_wikipedia", return_value=[
            {"source": "wikipedia_en", "title": "Yemen", "url": "https://en.wikipedia.org/wiki/Yemen", "snippet": "Yemen is a country in West Asia."}
        ]), patch("backend.services.external_research._search_openalex", side_effect=RuntimeError("network_down")):
            ctx, sources, outcomes = agent.gather_with_report(
                "Tell me about Yemen",
                plan={"use_external": True, "connectors": ["wikipedia", "openalex"], "max_sources": 4, "query": "Yemen"},
            )
        self.assertEqual(len(sources), 1)
        self.assertIn("Yemen", ctx)
        by_name = {o["connector"]: o for o in outcomes}
        self.assertEqual(by_name["wikipedia"]["status"], "ok")
        self.assertEqual(by_name["openalex"]["status"], "error")
        self.assertIn("RuntimeError", by_name["openalex"]["error"])

    def test_explicit_retrieval_modes_policy(self):
        u = SimpleNamespace(requires_retrieval=True, complexity_score=0.85, task_type="RESEARCH")
        r_internal = classify_response_route(u, 0.70, "ابحث عن أحدث الدراسات", retrieval_mode="internal_only")
        self.assertFalse(r_internal["use_external"])
        self.assertEqual(r_internal["retrieval_mode"], "internal_only")

        r_doc = classify_response_route(u, 0.10, "ابحث في المصادر", retrieval_mode="selected_document_only")
        self.assertEqual(r_doc["mode"], "document_local")
        self.assertFalse(r_doc["use_gemini"])
        self.assertFalse(r_doc["use_external"])

        r_comp = classify_response_route(u, 0.90, "سؤال بسيط", retrieval_mode="comprehensive")
        self.assertTrue(r_comp["use_gemini"])
        self.assertTrue(r_comp["use_external"])

    def test_canonical_dedup_lifecycle_freshness_conflict_and_feedback(self):
        items = source_registry.persist_discovered_sources([
            {"source": "web", "title": "Doc A", "url": "https://example.org/p?utm_source=x&id=1", "snippet": "First version content."},
            {"source": "web", "title": "Doc A", "url": "https://example.org/p/?id=1&utm_medium=y", "snippet": "First version content."},
        ])
        self.assertEqual(items[0]["source_id"], items[1]["source_id"])

        src_id = items[0]["source_id"]
        ev_id = items[0]["evidence_id"]

        with self.assertRaises(PermissionError):
            source_registry.verify_source(src_id, "verified", "alice", "user")

        v = source_registry.verify_source(src_id, "verified", "trainer-1", "trainer", "Reviewed")
        self.assertEqual(v["verification_status"], "verified")

        source_registry.add_evidence(src_id, "Updated conflicting version content.", "trainer-1", "trainer", chunk_index=1)
        fresh = source_registry.analyze_source_freshness_and_conflicts(src_id, "trainer-1", "trainer")
        self.assertEqual(fresh["freshness_status"], "fresh")
        self.assertTrue(fresh["has_conflict"])
        self.assertGreaterEqual(fresh["version_count"], 2)

        fb = source_registry.submit_citation_feedback(ev_id, "Outdated statistic", "alice")
        self.assertTrue(fb["feedback_id"].startswith("fb_"))

        q = source_registry.set_lifecycle_status(src_id, "quarantined", "trainer-1", "trainer", "Needs review")
        self.assertEqual(q["lifecycle_status"], "quarantined")
        self.assertIsNone(source_registry.get_source(src_id, "alice", "user"))

        r = source_registry.set_lifecycle_status(src_id, "active", "trainer-1", "trainer", "Cleared")
        self.assertEqual(r["lifecycle_status"], "active")
        self.assertIsNotNone(source_registry.get_source(src_id, "alice", "user"))

        audit = source_registry.list_audit_events(src_id, "trainer-1", "trainer")
        actions = [a["action"] for a in audit]
        self.assertIn("source_verification_updated", actions)
        self.assertIn("source_quarantined", actions)
        self.assertIn("source_active", actions)

    def test_claim_grounding_emits_all_claims_and_detects_conflicts(self):
        engine = ClaimGroundingEngine()
        hits = [
            {"id": "ev_1", "text": "تأسست جامعة صنعاء عام 1970 في اليمن وتضم عدة كليات.", "metadata": {"source_type": "reference"}},
            {"id": "ev_2", "text": "تقع جامعة صنعاء في العاصمة اليمنية صنعاء.", "metadata": {"source_type": "knowledge"}},
        ]
        draft = "تأسست جامعة صنعاء عام 1995 في اليمن. تقع جامعة صنعاء في العاصمة اليمنية صنعاء."
        _, claims, stats = engine.verify_and_ground(draft, hits)
        self.assertEqual(len(claims), 2)
        self.assertEqual(claims[0].status, "conflicted")
        self.assertEqual(claims[1].status, "supported")
        self.assertGreaterEqual(len(claims[1].evidence_ids), 1)
        self.assertEqual(stats["conflicted_claims"], 1)

    def test_sources_api_governance_and_ui_contract(self):
        client = TestClient(app)
        trainer_token = create_token("trainer-api", "trainer")
        user_token = create_token("user-api", "user")

        h_resp = client.get("/api/sources/connectors/health", headers={"Authorization": f"Bearer {user_token}"})
        self.assertEqual(h_resp.status_code, 200)
        self.assertIn("url_reader", h_resp.json()["capabilities"]["connectors"])

        c_resp = client.post(
            "/api/sources",
            json={"title": "API Test Source", "url": "https://example.org/api-test", "access_scope": "public"},
            headers={"Authorization": f"Bearer {trainer_token}"},
        )
        self.assertEqual(c_resp.status_code, 201)
        src_id = c_resp.json()["source_id"]

        ev_resp = client.post(
            f"/api/sources/{src_id}/evidence",
            json={"content": "Verified API evidence text."},
            headers={"Authorization": f"Bearer {trainer_token}"},
        )
        self.assertEqual(ev_resp.status_code, 201)
        ev_id = ev_resp.json()["evidence_id"]

        # Regular user cannot verify or quarantine public sources
        self.assertEqual(
            client.post(f"/api/sources/{src_id}/verify", json={"status": "verified"}, headers={"Authorization": f"Bearer {user_token}"}).status_code,
            403,
        )
        self.assertEqual(
            client.post(f"/api/sources/{src_id}/verify", json={"status": "verified"}, headers={"Authorization": f"Bearer {trainer_token}"}).status_code,
            200,
        )
        self.assertEqual(
            client.get(f"/api/sources/{src_id}/freshness", headers={"Authorization": f"Bearer {user_token}"}).status_code,
            200,
        )
        self.assertEqual(
            client.post("/api/sources/feedback", json={"evidence_id": ev_id, "reason": "Check year"}, headers={"Authorization": f"Bearer {user_token}"}).status_code,
            201,
        )
        self.assertEqual(
            client.get(f"/api/sources/{src_id}/audit", headers={"Authorization": f"Bearer {trainer_token}"}).status_code,
            200,
        )

        ui_resp = client.get("/assistant")
        self.assertEqual(ui_resp.status_code, 200)
        self.assertIn('id="aiModeBtn"', ui_resp.text)
        self.assertIn('yemen-ai-unified-runtime.js', ui_resp.text)
        self.assertIn('viewChat', ui_resp.text)


if __name__ == "__main__":
    unittest.main()
