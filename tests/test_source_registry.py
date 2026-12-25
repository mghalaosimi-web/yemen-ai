import sqlite3
import unittest
from unittest.mock import patch

from backend.services import source_registry


class SourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.connect_patch = patch.object(source_registry, "connect", return_value=self.db)
        self.connect_patch.start()
        source_registry.ensure_schema()

    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()


    def test_discovered_public_source_is_persisted_as_unverified_with_stable_ids(self):
        item = {
            "source": "openalex",
            "title": "A scholarly work",
            "url": "https://example.org/work/1",
            "snippet": "Abstract excerpt used for discovery.",
            "content_inspected": False,
            "connector_selected_by": "Gemini",
        }
        first = source_registry.persist_discovered_sources([item])[0]
        second = source_registry.persist_discovered_sources([item])[0]
        self.assertEqual(first["source_id"], second["source_id"])
        self.assertEqual(first["evidence_id"], second["evidence_id"])
        self.assertEqual(first["verification_status"], "unverified")
        self.assertEqual(source_registry.get_source(first["source_id"], "reader", "user")["source_type"], "academic")
        self.assertEqual(source_registry.get_evidence(first["evidence_id"], "reader", "user")["content"], item["snippet"])

    def test_public_source_and_evidence_are_retrievable(self):
        src = source_registry.register_source({"title": "Official manual", "url": "https://example.org/manual"}, "trainer-a", "trainer")
        ev = source_registry.add_evidence(src["source_id"], "The documented API returns a JSON response.", "trainer-a", "trainer")
        self.assertEqual(source_registry.get_source(src["source_id"], "visitor", "user")["title"], "Official manual")
        self.assertEqual(source_registry.get_evidence(ev["evidence_id"], "visitor", "user")["content"], "The documented API returns a JSON response.")

    def test_private_evidence_is_owner_scoped_even_for_admin(self):
        src = source_registry.register_source({"title": "Private notes", "access_scope": "private"}, "alice", "user")
        ev = source_registry.add_evidence(src["source_id"], "Private content.", "alice", "user")
        self.assertIsNone(source_registry.get_source(src["source_id"], "bob", "user"))
        self.assertIsNone(source_registry.get_evidence(ev["evidence_id"], "bob", "admin"))
        self.assertEqual(source_registry.get_evidence(ev["evidence_id"], "alice", "user")["content"], "Private content.")

    def test_regular_user_cannot_register_shared_source(self):
        with self.assertRaises(PermissionError):
            source_registry.register_source({"title": "Unreviewed shared source"}, "alice", "user")

    def test_identical_content_in_different_sources_has_distinct_ids(self):
        a = source_registry.register_source({"title": "A"}, "trainer-a", "trainer")
        b = source_registry.register_source({"title": "B"}, "trainer-a", "trainer")
        first = source_registry.add_evidence(a["source_id"], "same content", "trainer-a", "trainer")
        second = source_registry.add_evidence(b["source_id"], "same content", "trainer-a", "trainer")
        self.assertNotEqual(first["evidence_id"], second["evidence_id"])

    def test_evidence_hash_is_stable(self):
        src = source_registry.register_source({"title": "Source"}, "trainer-a", "trainer")
        first = source_registry.add_evidence(src["source_id"], "same content", "trainer-a", "trainer")
        second = source_registry.add_evidence(src["source_id"], "same content", "trainer-a", "trainer")
        self.assertEqual(first["evidence_id"], second["evidence_id"])


if __name__ == "__main__":
    unittest.main()
