import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from backend.ai.provider import HybridProvider, QuotaGuard
from backend.rag.sqlite_store import SqliteVectorStore


class UnifiedPlansIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.admin_token = create_token("admin", "admin")
        self.dev_token = create_token("dev1", "developer")
        self.user_token = create_token("user1", "user")

    def test_security_headers_error_envelope_and_portal_redirect(self):
        r = self.client.get("/operations", follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertIn(r.headers["location"], ("/login?next=/operations", "/login?next=%2Foperations"))

        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(h.headers.get("x-frame-options"), "DENY")
        self.assertTrue(h.headers.get("x-request-id"))

        unauth = self.client.get("/api/v1/developer/keys")
        self.assertEqual(unauth.status_code, 401)
        body = unauth.json()
        self.assertIn("error", body)
        self.assertEqual(body["error"]["code"], "HTTP_401")
        self.assertTrue(body["error"]["request_id"])

    def test_notifications_api_and_preferences(self):
        from backend.services.notification_service import notification_service

        created = notification_service.create(
            "Test Alert",
            "System check complete",
            category="system",
            owner_username="user1",
        )
        r = self.client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {self.user_token}"})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertGreaterEqual(data["unread_count"], 1)
        ids = [item.get("id") or item.get("notification_id") for item in data["items"]]
        nid = created.get("id") or created.get("notification_id")
        self.assertIn(nid, ids)

        m = self.client.patch(
            f"/api/v1/notifications/{nid}/read",
            headers={"Authorization": f"Bearer {self.user_token}"},
        )
        self.assertEqual(m.status_code, 200)

        p = self.client.put(
            "/api/v1/notifications/preferences",
            json={"in_app_enabled": True, "muted_categories": ["training"]},
            headers={"Authorization": f"Bearer {self.user_token}"},
        )
        self.assertEqual(p.status_code, 200)
        self.assertEqual(p.json()["muted_categories"], ["training"])

    def test_developer_keys_lifecycle_and_rbac(self):
        r_user = self.client.get("/api/v1/developer/keys", headers={"Authorization": f"Bearer {self.user_token}"})
        self.assertEqual(r_user.status_code, 403)

        c = self.client.post(
            "/api/v1/developer/keys",
            json={"name": "CI Key", "scopes": ["read"], "rate_limit_rpm": 30},
            headers={"Authorization": f"Bearer {self.dev_token}"},
        )
        self.assertIn(c.status_code, (200, 201))
        key_data = c.json()
        self.assertTrue(key_data["api_key"].startswith("yai_"))
        kid = key_data.get("id") or key_data.get("key_id")

        lst = self.client.get("/api/v1/developer/keys", headers={"Authorization": f"Bearer {self.dev_token}"})
        self.assertEqual(lst.status_code, 200)
        self.assertTrue(any((k.get("id") or k.get("key_id")) == kid for k in lst.json()["keys"]))

        d = self.client.delete(
            f"/api/v1/developer/keys/{kid}",
            headers={"Authorization": f"Bearer {self.dev_token}"},
        )
        self.assertEqual(d.status_code, 200)

    def test_export_content_200kb_guard_and_qr(self):
        big = "A" * (205 * 1024)
        r_big = self.client.post(
            "/api/export/content",
            json={"format": "pdf", "title": "Big", "content": big},
            headers={"Authorization": f"Bearer {self.user_token}"},
        )
        self.assertEqual(r_big.status_code, 413)

        r_qr = self.client.post(
            "/api/export/content",
            json={"format": "qr", "title": "QR", "content": "https://yemen-ai-platform.onrender.com"},
            headers={"Authorization": f"Bearer {self.user_token}"},
        )
        self.assertEqual(r_qr.status_code, 200)
        self.assertEqual(r_qr.headers["content-type"], "image/png")

    def test_quota_guard_and_fts5_lexical_search(self):
        guard = QuotaGuard(failure_threshold=2, cooldown_seconds=60.0)
        self.assertTrue(guard.allow_request())
        guard.record_failure("429 rate limit")
        self.assertFalse(guard.allow_request())

        with tempfile.TemporaryDirectory() as tmp:
            store = SqliteVectorStore(Path(tmp) / "vec.sqlite")
            store.add("الذكاء الاصطناعي في اليمن يدعم البحث العلمي", {"source": "test", "owner_scope": "public"})
            hits = store.lexical_search("اليمن", limit=3)
            self.assertGreaterEqual(len(hits), 1)

    def test_ui_new_controls_present(self):
        r_ast = self.client.get("/assistant")
        self.assertEqual(r_ast.status_code, 200)
        self.assertIn('id="viewGeneralSettings"', r_ast.text)
        self.assertIn('id="actExportChat"', r_ast.text)
        self.assertIn('id="aiModeBtn"', r_ast.text)
        self.assertIn('yemen-ai-unified-runtime.js', r_ast.text)

        r_ops = self.client.get("/operations", headers={"Cookie": f"yemen_ai_token={self.dev_token}"})
        self.assertEqual(r_ops.status_code, 200)
        self.assertIn('id="view-keys"', r_ops.text)
        self.assertIn('data-view="keys"', r_ops.text)
        self.assertIn('dev-ops-runtime.js', r_ops.text)


if __name__ == "__main__":
    unittest.main()
