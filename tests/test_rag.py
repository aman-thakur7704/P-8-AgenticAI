import pytest
from app.rag.engine import rag_engine

def test_hybrid_rag_clinical_search():
    results = rag_engine.search(
        query="daily morning weight measurement fluid overload",
        condition="Congestive Heart Failure",
        top_k=2
    )
    assert len(results) > 0
    top = results[0]
    assert "heart failure" in top.chunk.doc_name.lower() or "heart failure" in top.chunk.condition.lower()
    # Check that metadata citations exist
    assert top.chunk.version is not None
    assert top.chunk.section is not None
    assert top.chunk.page > 0
    assert top.chunk.evidence_level is not None
    assert top.bm25_score > 0
    assert top.semantic_score > 0
    assert top.rerank_score > 0.5
    assert top.evidence_sufficient is True

def test_rag_irrelevant_query_threshold():
    results = rag_engine.search(
        query="quantum string theory astrophysics orbital mechanics",
        top_k=2
    )
    # Scores for completely unrelated terms should be low
    assert len(results) > 0
    for r in results:
        assert r.bm25_score == 0.0 or r.rerank_score < 0.6
