from knowledgehub.retrieval import hybrid_search, keyword_search


def test_keyword_and_hybrid_search_over_persisted_chroma():
    kw_hits = keyword_search("HIST-006", k=5)
    assert len(kw_hits) > 0
    assert kw_hits[0].metadata["document_id"] == "HIST-006"

    hybrid_hits = hybrid_search("What documents must be collected before a surveyor is assigned?", k=5)
    assert len(hybrid_hits) == 5
    assert "SOP-003" in {d.metadata["document_id"] for d in hybrid_hits}
