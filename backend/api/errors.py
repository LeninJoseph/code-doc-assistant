"""Maps business errors to HTTP responses."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from domain.errors import (DomainError, InvalidRepoURL, RepoBusy, RepoNotFound,
                           RepoNotReady)

STATUS_CODES: dict[type[DomainError], int] = {
    InvalidRepoURL: 400,
    RepoNotFound: 404,
    RepoNotReady: 400,
    RepoBusy: 409,
}


def handle_domain_error(request: Request, error: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=STATUS_CODES[type(error)], content={"detail": error.message})


def register_error_handlers(app: FastAPI) -> None:
    for error_type in STATUS_CODES:
        app.add_exception_handler(error_type, handle_domain_error)
