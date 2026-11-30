from fastapi import APIRouter

from api.dependencies import ChatServiceDep

router = APIRouter(tags=["chat"])


@router.get("/ask")
def ask_question(repo_id: str, question: str, chat: ChatServiceDep,
                 session_id: str | None = None) -> str:
    """
    Ask a question about the repository.
    Send the same session_id again to ask follow-up questions.
    """
    return chat.ask(repo_id, question, session_id)
