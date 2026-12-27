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
