from knowledgehub.memory import add_turn, clear_session, format_history, get_recent_messages
from knowledgehub.retrieval import (
    allowed_access_levels,
    build_chroma_filter,
    similarity_search,
)


def test_session_memory_isolation_and_3_turn_window():
    clear_session("sess-a")
    clear_session("sess-b")

    for i in range(1, 5):
        add_turn("sess-a", f"Q{i}", f"A{i}")
    add_turn("sess-b", "Other Q", "Other A")

    recent_a = get_recent_messages("sess-a", max_turns=3)
    assert len(recent_a) == 6
    assert recent_a[0]["content"] == "Q2"

    hist_b = format_history("sess-b", max_turns=3)
    assert "Q2" not in hist_b
    assert "Other Q" in hist_b

    clear_session("sess-a")
    clear_session("sess-b")


def test_role_filters_and_fail_closed():
    assert allowed_access_levels("claims_officer") == ["shared", "claims_officer"]
    assert allowed_access_levels("claims_reviewer") == ["shared", "claims_officer", "claims_reviewer"]
    assert allowed_access_levels(None) == []
    assert allowed_access_levels("guest") == []

    where, allowed = build_chroma_filter(role="unknown")
    assert allowed is False
    assert where is None
    assert similarity_search("theft", role="unknown") == []
