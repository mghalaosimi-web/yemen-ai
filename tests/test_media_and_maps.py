from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from backend.services import media_and_maps
from backend.services.automatic_tool_router import AutomaticToolRouter


def _resp(json_data):
    class _R:
        def raise_for_status(self):
            return None

        def json(self):
            return json_data

    return _R()


def test_yemen_city_map_lookup_instant_cache():
    res = media_and_maps.lookup_location("صنعاء")
    assert res["source"] == "yemen_places_cache"
    assert abs(res["lat"] - 15.3694) < 0.01
    assert "google.com/maps" in res["google_maps_url"]
    assert "openstreetmap.org/export/embed.html" in res["osm_embed_url"]


def test_map_lookup_nominatim_fallback(monkeypatch):
    monkeypatch.setattr(
        media_and_maps.httpx,
        "get",
        lambda url, **kw: _resp([{"display_name": "Paris, France", "lat": "48.8566", "lon": "2.3522"}]),
    )
    res = media_and_maps.lookup_location("Paris")
    assert res["source"] == "openstreetmap_nominatim"
    assert res["lat"] == 48.8566


def test_image_search_allowlists_wikimedia(monkeypatch):
    monkeypatch.setattr(
        media_and_maps.httpx,
        "get",
        lambda url, **kw: _resp({
            "query": {
                "pages": {
                    "1": {
                        "title": "File:Socotra_dragon_tree.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Socotra.jpg/800px-Socotra.jpg",
                            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Socotra.jpg",
                            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Socotra_dragon_tree.jpg",
                        }],
                    },
                    "2": {
                        "title": "File:Evil.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "thumburl": "https://evil.example.com/x.jpg",
                            "url": "https://evil.example.com/x.jpg",
                        }],
                    },
                }
            }
        }),
    )
    res = media_and_maps.search_images("سقطرى", limit=3)
    assert res["count"] == 1
    assert res["images"][0]["thumb_url"].startswith("https://upload.wikimedia.org/")


def test_router_map_and_image_intents(monkeypatch):
    router = AutomaticToolRouter()
    m = router.execute("خريطة عدن")
    assert m is not None
    assert m["tool"] == "map_lookup"
    assert "google.com/maps" in m["answer"]

    monkeypatch.setattr(
        media_and_maps,
        "search_images",
        lambda q, limit=3: {
            "query": q,
            "count": 1,
            "images": [{
                "title": "Old Sanaa",
                "thumb_url": "https://upload.wikimedia.org/wikipedia/commons/old_sanaa.jpg",
                "url": "https://upload.wikimedia.org/wikipedia/commons/old_sanaa.jpg",
                "source_url": "https://commons.wikimedia.org/wiki/File:Old_Sanaa.jpg",
            }],
        },
    )
    img = router.execute("أعطني صورة صنعاء القديمة")
    assert img is not None
    assert img["tool"] == "image_search"
    assert "![Old Sanaa](https://upload.wikimedia.org/" in img["answer"]


def test_tools_map_and_images_api_auth(monkeypatch):
    client = TestClient(app)
    assert client.get("/api/tools/map?q=صنعاء").status_code == 401
    assert client.get("/api/tools/images?q=سقطرى").status_code == 401

    client.cookies.set("yemen_ai_token", create_token("media_user", "user"))
    m = client.get("/api/tools/map?q=سقطرى")
    assert m.status_code == 200
    assert "openstreetmap.org" in m.json()["osm_url"]

    monkeypatch.setattr(
        media_and_maps,
        "search_images",
        lambda q, limit=3: {"query": q, "count": 0, "images": [], "source": "wikimedia_commons"},
    )
    i = client.get("/api/tools/images?q=سقطرى")
    assert i.status_code == 200
    assert i.json()["source"] == "wikimedia_commons"


def test_image_search_accepts_thumb_host_and_wikipedia_fallback(monkeypatch):
    media_and_maps._IMAGE_CACHE.clear()

    def fake_get(url, **kw):
        if "commons.wikimedia.org" in url:
            return _resp({"query": {"pages": {}}})
        return _resp({
            "query": {
                "pages": {
                    "10": {
                        "index": 1,
                        "title": "صنعاء",
                        "fullurl": "https://ar.wikipedia.org/wiki/%D8%B5%D9%86%D8%B9%D8%A7%D8%A1",
                        "thumbnail": {
                            "source": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Sanaa.jpg/800px-Sanaa.jpg"
                        },
                    }
                }
            }
        })

    monkeypatch.setattr(media_and_maps.httpx, "get", fake_get)
    res = media_and_maps.search_images("صنعاء", limit=3)
    assert res["source"] == "wikipedia_pageimages"
    assert res["count"] == 1
    assert res["images"][0]["thumb_url"].startswith("https://thumb.wikimedia.org/")

    router = AutomaticToolRouter()
    for phrase in ("اعطيني صورة صنعاء", "اشتي صورة صنعاء", "صورة لليمن", "اعرض لي صورة صنعاء"):
        out = router.execute(phrase)
        assert out is not None, phrase
        assert out["tool"] == "image_search"
        assert "https://thumb.wikimedia.org/" in out["answer"]

    media_and_maps._IMAGE_CACHE.clear()


def test_youtube_search_and_router_and_endpoint(monkeypatch):
    media_and_maps._YOUTUBE_CACHE.clear()
    monkeypatch.setenv("GOOGLE_SERVICES_API_KEY", "AIza-test-youtube-key")

    def fake_get(url, **kw):
        assert "googleapis.com/youtube/v3/search" in url
        return _resp({
            "items": [
                {
                    "id": {"videoId": "dQw4w9WgXcQ"},
                    "snippet": {
                        "title": "Learn Python in Arabic &amp; Fast",
                        "channelTitle": "Yemen Dev",
                        "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"}},
                    },
                },
                {
                    "id": {"videoId": "bad id!"},
                    "snippet": {"title": "Invalid ID"},
                },
            ]
        })

    monkeypatch.setattr(media_and_maps.httpx, "get", fake_get)
    res = media_and_maps.search_youtube("تعلم بايثون", limit=3)
    assert res["configured"] is True
    assert res["count"] == 1
    assert res["videos"][0]["title"] == "Learn Python in Arabic & Fast"
    assert res["videos"][0]["url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert res["videos"][0]["thumb_url"].startswith("https://i.ytimg.com/")

    router = AutomaticToolRouter()
    out = router.execute("ابحث في يوتيوب عن تعلم بايثون")
    assert out is not None
    assert out["tool"] == "youtube_search"
    assert "youtube.com/watch?v=dQw4w9WgXcQ" in out["answer"]

    client = TestClient(app)
    assert client.get("/api/tools/youtube?q=python").status_code == 401
    client.cookies.set("yemen_ai_token", create_token("yt_user", "user"))
    yt_res = client.get("/api/tools/youtube?q=python")
    assert yt_res.status_code == 200
    assert yt_res.json()["videos"][0]["video_id"] == "dQw4w9WgXcQ"

    media_and_maps._YOUTUBE_CACHE.clear()


