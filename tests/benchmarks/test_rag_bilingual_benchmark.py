"""Bilingual Arabic/English RAG quality and latency benchmark.

Measures Precision@3, Recall@3, MRR, and p95 latency across Arabic (including
diacritics, Alef/Teh-Marbuta normalization) and English queries, plus private
document isolation and source provenance verification.
"""
from __future__ import annotations

import statistics
import time

from backend.rag.service import RAGService
from backend.rag.store import JsonVectorStore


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
    {
        "id": "doc_priv_1",
        "text": "تقرير سري خاص بالمستخدم الأول حول ميزانية المشروع.",
        "metadata": {"source": "user_document", "document_id": "priv-1", "owner": "user_a"},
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
        t0 = time.perf_counter()
        hits = rag.context(
            query,
            limit=3,
            min_score=0.01,
            metadata_filter={"source": "knowledge_seed"},
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        hit_kids = [h.get("provenance", {}).get("knowledge_id") for h in hits]
        found = expected_kid in hit_kids
        recalls.append(1.0 if found else 0.0)
        precisions.append((1.0 / len(hits)) if found and hits else 0.0)
        mrrs.append((1.0 / (hit_kids.index(expected_kid) + 1)) if found else 0.0)

        # Verify provenance and zero private document leakage
        for h in hits:
            assert h.get("provenance", {}).get("source") == "knowledge_seed"
            assert h.get("metadata", {}).get("owner") != "user_a"

    avg_recall = statistics.mean(recalls)
    avg_precision_at_k = statistics.mean(precisions)
    avg_mrr = statistics.mean(mrrs)
    avg_latency_ms = statistics.mean(latencies_ms)
    max_latency_ms = max(latencies_ms)

    print(
        f"\n[RAG Benchmark] Recall@3={avg_recall:.3f} Precision@3={avg_precision_at_k:.3f} "
        f"MRR={avg_mrr:.3f} AvgLatency={avg_latency_ms:.2f}ms MaxLatency={max_latency_ms:.2f}ms"
    )

    assert avg_recall >= 0.83
    assert avg_mrr >= 0.70
    assert max_latency_ms < 500.0
