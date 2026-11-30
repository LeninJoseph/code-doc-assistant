"""Application entry point: uvicorn main:app"""

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.errors import register_error_handlers
from api.routes import chat, repos
from bootstrap import Services, build_services
from config import load_settings


def create_app(
    service_factory: Callable[[], Services] = lambda: build_services(load_settings()),
) -> FastAPI:
    """Create the API. Tests pass their own service_factory."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Built at startup rather than on import, so importing has no side effects
        app.state.services = service_factory()
        app.state.services.repos.fail_interrupted()
        yield

    app = FastAPI(title="Code Document Assistant", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(repos.router)
    app.include_router(chat.router)
    return app


app = create_app()
