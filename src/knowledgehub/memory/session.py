from pathlib import Path

from langchain_community.chat_message_histories import SQLChatMessageHistory

from knowledgehub.config.settings import get_settings


def _get_history_store(session_id: str, db_file: Path | None = None) -> SQLChatMessageHistory:
    path = db_file or (get_settings().chroma_persist_dir.parent / "application.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    return SQLChatMessageHistory(session_id=session_id, connection=f"sqlite:///{path}")


def get_session_history(session_id: str, db_file: Path | None = None) -> list[dict[str, str]]:
    store = _get_history_store(session_id, db_file=db_file)
    return [{"role": msg.type, "content": str(msg.content)} for msg in store.messages]


def add_turn(session_id: str, question: str, answer: str, db_file: Path | None = None) -> None:
    store = _get_history_store(session_id, db_file=db_file)
    store.add_user_message(question)
    store.add_ai_message(answer)


def get_recent_messages(session_id: str, max_turns: int = 3, db_file: Path | None = None) -> list[dict[str, str]]:
    return get_session_history(session_id, db_file=db_file)[-(max_turns * 2):]


def format_history(session_id: str | None, max_turns: int = 3, db_file: Path | None = None) -> str:
    if not session_id:
        return ""
    lines = []
    for msg in get_recent_messages(session_id, max_turns=max_turns, db_file=db_file):
        speaker = "User" if msg["role"] == "human" else "Assistant"
        lines.append(f"{speaker}: {msg['content']}")
    return "\n".join(lines)


def clear_session(session_id: str, db_file: Path | None = None) -> None:
    _get_history_store(session_id, db_file=db_file).clear()
