import pytest
from defusedxml import ElementTree
from defusedxml.common import EntitiesForbidden


def test_external_feed_parser_rejects_xml_external_entities():
    payload = b"""<!DOCTYPE feed [
      <!ENTITY secret SYSTEM "file:///etc/passwd">
    ]>
    <feed><entry><title>&secret;</title></entry></feed>"""

    with pytest.raises(EntitiesForbidden):
        ElementTree.fromstring(payload)


def test_public_url_validator_rejects_embedded_credentials_before_dns(monkeypatch):
    from backend.services import external_research

    def unexpected_dns(*args, **kwargs):
        raise AssertionError("DNS must not be queried for a credential-bearing URL")

    monkeypatch.setattr(external_research.socket, "getaddrinfo", unexpected_dns)
    assert external_research.resolve_and_validate_public_url(
        "https://research-user:secret@example.com/paper"
    ) == (False, None, None)


def test_public_url_validator_rejects_private_address(monkeypatch):
    import socket

    from backend.services import external_research

    monkeypatch.setattr(
        external_research.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))
        ],
    )
    assert external_research.resolve_and_validate_public_url(
        "https://example.com/paper"
    ) == (False, None, None)
