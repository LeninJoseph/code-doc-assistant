"""Hands each request the services built at startup."""

from typing import Annotated

from fastapi import Depends, Request

from services.chat_service import ChatService
from services.repo_service import RepoService


def get_repo_service(request: Request) -> RepoService:
    return request.app.state.services.repos


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.services.chat


RepoServiceDep = Annotated[RepoService, Depends(get_repo_service)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
