from uuid import uuid4

from backend.services.personal_knowledge_service import PersonalKnowledgeService


def test_private_personal_context_is_filtered_by_exact_subject():
    service = PersonalKnowledgeService()
    marker = uuid4().hex

    for subject, label in (
        ("owner", "owner-secret"),
        ("alice", "alice-private"),
        ("bob", "bob-private"),
    ):
        service.add_fact(
            {
                "subject": subject,
                "predicate": f"privacy_marker_{marker}",
                "object": f"{label}_{marker}",
                "domain": "identity",
                "visibility": "private",
            }
        )

    alice = service.search_personal_context(marker, user_id="alice", limit=20)
    bob = service.search_personal_context(marker, user_id="bob", limit=20)
    owner = service.search_personal_context(marker, user_id="owner", limit=20)

    assert alice
    assert {item["subject"] for item in alice} == {"alice"}
    assert all("owner-secret" not in item["content"] for item in alice)
    assert all("bob-private" not in item["content"] for item in alice)

    assert bob
    assert {item["subject"] for item in bob} == {"bob"}
    assert all("owner-secret" not in item["content"] for item in bob)

    assert owner
    assert {item["subject"] for item in owner} == {"owner"}
