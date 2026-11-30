"""FastAPI dependency providers."""

from __future__ import annotations

from fastapi import Request

from .tmdb import TMDBClient


def get_tmdb_client(request: Request) -> TMDBClient:
    return request.app.state.tmdb
