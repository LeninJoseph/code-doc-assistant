"""Recent questions and answers for each chat, held in memory only."""

from collections import OrderedDict
from threading import Lock

MAX_TURNS = 5  # older turns are dropped, to keep prompts small
MAX_CHATS = 100  # the least recently used chat is dropped beyond this

_chats: OrderedDict[tuple[str, str], list[tuple[str, str]]] = OrderedDict()
_lock = Lock()


def get_history(session_id: str, repo_id: str) -> list[tuple[str, str]]:
    """Return the chat's (question, answer) pairs, oldest first."""
    with _lock:
        return list(_chats.get((session_id, repo_id), []))


def add_turn(session_id: str, repo_id: str, question: str, answer: str):
    key = (session_id, repo_id)
    with _lock:
        turns = _chats.get(key, []) + [(question, answer)]
        _chats[key] = turns[-MAX_TURNS:]
        _chats.move_to_end(key)
        if len(_chats) > MAX_CHATS:
            _chats.popitem(last=False)
