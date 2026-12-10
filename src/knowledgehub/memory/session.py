_SESSIONS: dict[str, list[dict[str, str]]] = {}


def get_session_history(session_id: str) -> list[dict[str, str]]:
    return _SESSIONS.setdefault(session_id, [])


def add_turn(session_id: str, question: str, answer: str) -> None:
    history = get_session_history(session_id)
    history.append({"role": "human", "content": question})
    history.append({"role": "ai", "content": answer})


def get_recent_messages(session_id: str, max_turns: int = 3) -> list[dict[str, str]]:
    return get_session_history(session_id)[-(max_turns * 2):]


def format_history(session_id: str | None, max_turns: int = 3) -> str:
    if not session_id:
        return ""
    lines = []
    for msg in get_recent_messages(session_id, max_turns=max_turns):
        speaker = "User" if msg["role"] == "human" else "Assistant"
        lines.append(f"{speaker}: {msg['content']}")
    return "\n".join(lines)


def clear_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)
