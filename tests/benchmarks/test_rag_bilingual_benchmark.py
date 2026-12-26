"""Bilingual Arabic/English RAG quality, isolation, and latency benchmark.

Precision@3 uses the fixed top-k denominator. Latency is sampled repeatedly
per golden query so p95 is estimated from a meaningful sample, not six values.
"""
from __future__ import annotations

import statistics
import time

from backend.rag.service import RAGService
from backend.rag.store import JsonVectorStore
from backend.services.document_research import DocumentResearch

TOP_K = 3
SAMPLES_PER_QUERY = 10

CORPUS = [
    {
        "id": "doc_ar_1",
        "text": "الذكاء الاصطناعي في اليمن يركز على التعليم الجامعي وتحليل المستندات العربية بدقة عالية.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-ar-1", "lang": "ar"},
    },
    {
        "id": "doc_ar_2",
        "text": "جامعة صنعاء وجامعة عدن تقدمان برامج في هندسة البرمجيات وعلوم الحاسوب.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-ar-2", "lang": "ar"},
    },
    {
        "id": "doc_ar_3",
        "text": "محرك الاسترجاع الهجين يجمع بين البحث المتجهي وخوارزمية BM25 وإعادة الترتيب.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-ar-3", "lang": "ar"},
    },
    {
        "id": "doc_en_1",
        "text": "Yemen AI uses SQLite for durable persistence, PBKDF2 password hashing, and strict user isolation.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-en-1", "lang": "en"},
    },
    {
        "id": "doc_en_2",
        "text": "Hybrid retrieval combines semantic vectors with BM25 lexical scoring and second-stage reranking.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-en-2", "lang": "en"},
    },
    {
        "id": "doc_en_3",
        "text": "SSRF protection pins DNS resolution and blocks private or cloud metadata IP addresses.",
        "metadata": {"source": "knowledge_seed", "knowledge_id": "k-en-3", "lang": "en"},
    },
]

GOLDEN_QUERIES = [
    ("الذكاء الاصطناعي في التعليم الجامعي وتحليل المستندات", "k-ar-1", "ar"),
    ("برامج هندسة البرمجيات في جامعة صنعاء وعدن", "k-ar-2", "ar"),
    ("كيف يعمل محرك الاسترجاع الهجين BM25", "k-ar-3", "ar"),
    ("How does Yemen AI store data and hash passwords", "k-en-1", "en"),
    ("Explain hybrid retrieval BM25 and reranking", "k-en-2", "en"),
    ("How does SSRF DNS pinning protect metadata IPs", "k-en-3", "en"),
]


def _p95(samples: list[float]) -> float:
    """Nearest-rank 95th percentile (1-indexed rank, rounded up)."""
    if not samples:
        raise ValueError("p95 requires at least one latency sample")
    ordered = sorted(samples)
    rank = max(1, int(len(ordered) * 0.95 + 0.999999))
    return ordered[rank - 1]


def test_bilingual_rag_precision_recall_latency(tmp_path):
    store = JsonVectorStore(path=str(tmp_path / "bench_vectors.json"))
    for doc in CORPUS:
        store.add(doc["text"], metadata=doc["metadata"])
    rag = RAGService(store=store)

    latencies_ms: list[float] = []
    recalls: list[float] = []
    precisions: list[float] = []
    mrrs: list[float] = []

    for query, expected_kid, _lang in GOLDEN_QUERIES:
        query_hits: list[dict] = []
        for _ in range(SAMPLES_PER_QUERY):
            started = time.perf_counter()
            hits = rag.context(
                query,
                limit=TOP_K,
                min_score=0.01,
                metadata_filter={"source": "knowledge_seed"},
            )
            latencies_ms.append((time.perf_counter() - started) * 1000.0)
            query_hits = hits

        hit_kids = [h.get("provenance", {}).get("knowledge_id") for h in query_hits[:TOP_K]]
        relevant_count = sum(kid == expected_kid for kid in hit_kids)
        found = relevant_count > 0
        recalls.append(1.0 if found else 0.0)
        # Precision@k denominator is k, not the number of returned results.
        precisions.append(relevant_count / TOP_K)
        mrrs.append(1.0 / (hit_kids.index(expected_kid) + 1) if found else 0.0)

        for hit in query_hits:
            assert hit.get("provenance", {}).get("source") == "knowledge_seed"
            assert hit.get("metadata", {}).get("source") == "knowledge_seed"

    avg_recall = statistics.mean(recalls)
    avg_precision_at_3 = statistics.mean(precisions)
    avg_mrr = statistics.mean(mrrs)
    avg_latency_ms = statistics.mean(latencies_ms)
    p95_latency_ms = _p95(latencies_ms)
    max_latency_ms = max(latencies_ms)

    print(
        f"\n[RAG Benchmark] samples={len(latencies_ms)} queries={len(GOLDEN_QUERIES)} "
        f"Precision@3={avg_precision_at_3:.3f} Recall@3={avg_recall:.3f} "
        f"MRR={avg_mrr:.3f} AvgLatency={avg_latency_ms:.2f}ms "
        f"P95Latency={p95_latency_ms:.2f}ms MaxLatency={max_latency_ms:.2f}ms"
    )

    assert len(latencies_ms) >= 50
    assert avg_precision_at_3 >= 0.27
    assert avg_recall >= 0.83
    assert avg_mrr >= 0.70
    assert p95_latency_ms < 500.0
    assert max_latency_ms < 1000.0


def test_private_document_search_is_owner_isolated():
    store = JsonVectorStore(path=":memory:")
    store.items = [
        {
            "id": 1,
            "text": "Private project budget is 9000 units for account alpha.",
            "metadata": {"document_id": "private-alpha", "owner": "user_alpha", "source": "user_document", "page": 1},
        },
        {
            "id": 2,
            "text": "Private medical procurement budget is 7000 units for account beta.",
            "metadata": {"document_id": "private-beta", "owner": "user_beta", "source": "user_document", "page": 1},
        },
    ]
    research = DocumentResearch(store)

    alpha_results = research.search(["private-alpha"], "user_alpha", "project budget", limit=5)
    beta_results = research.search(["private-beta"], "user_beta", "procurement budget", limit=5)

    assert alpha_results is not None
    assert beta_results is not None
    assert alpha_results["results"]
    assert beta_results["results"]
    assert all(item["document_id"] == "private-alpha" for item in alpha_results["results"])
    assert all(item["document_id"] == "private-beta" for item in beta_results["results"])
    assert research.search(["private-beta"], "user_alpha", "procurement budget") is None
    assert research.search(["private-alpha"], "user_beta", "project budget") is None
    assert research.summary("private-beta", "user_alpha") is None
    assert research.key_points("private-alpha", "user_beta") is None
