"""Recent questions and answers for each chat, held in memory only."""

from collections import OrderedDict
from threading import Lock

from domain.models import ChatTurn


class InMemoryChatHistory:
    def __init__(self, max_turns: int, max_chats: int):
        self._max_turns = max_turns  # older turns are dropped, to keep prompts small
        self._max_chats = max_chats  # the least recently used chat is dropped beyond this
        self._chats: OrderedDict[tuple[str, str], list[ChatTurn]] = OrderedDict()
        self._lock = Lock()

    def get(self, session_id: str, repo_id: str) -> list[ChatTurn]:
        with self._lock:
            return list(self._chats.get((session_id, repo_id), []))

    def add(self, session_id: str, repo_id: str, turn: ChatTurn) -> None:
        key = (session_id, repo_id)
        with self._lock:
            turns = self._chats.get(key, []) + [turn]
            self._chats[key] = turns[-self._max_turns:]
            self._chats.move_to_end(key)
            if len(self._chats) > self._max_chats:
                self._chats.popitem(last=False)

    def delete_repo(self, repo_id: str) -> None:
        with self._lock:
            for key in [key for key in self._chats if key[1] == repo_id]:
                del self._chats[key]
