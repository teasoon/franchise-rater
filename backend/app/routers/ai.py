from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from ..deps import get_tmdb_client
from ..schemas import MediaType
from ..tmdb import TMDBClient
from .franchise import _movie_franchise, _tv_franchise

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["predictive analytics"])


def require_admin(request: Request, token: str = Header(default="", alias="X-AI-Admin-Token")) -> None:
    expected = request.app.state.settings.ai_admin_token
    if expected and not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=403, detail="A valid AI admin token is required for this operation")


@router.get("/clusters")
async def franchise_clusters(request: Request):
    try:
        return request.app.state.analytics.clusters()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Clustering failed")
        raise HTTPException(500, f"Clustering failed ({type(exc).__name__}: {exc})") from exc


@router.get("/status")
async def model_status(request: Request):
    try:
        return request.app.state.analytics.status()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Model status failed")
        raise HTTPException(500, f"Model status failed ({type(exc).__name__}: {exc})") from exc


@router.post("/capture/{media_type}/{tmdb_id}")
async def capture_franchise(media_type: MediaType, tmdb_id: int, request: Request, _: None = Depends(require_admin), tmdb: TMDBClient = Depends(get_tmdb_client)):
    if tmdb_id <= 0 or tmdb_id > 10_000_000:
        raise HTTPException(422, "Invalid TMDB id")
    data = await (_movie_franchise(tmdb, tmdb_id) if media_type == "movie" else _tv_franchise(tmdb, tmdb_id))
    try:
        return request.app.state.analytics.capture(data)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Capture failed")
        raise HTTPException(500, f"Could not save this franchise ({type(exc).__name__}: {exc})") from exc


@router.post("/train")
def train_model(request: Request, _: None = Depends(require_admin)):
    try:
        return request.app.state.analytics.train()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Training failed")
        raise HTTPException(500, f"Training failed ({type(exc).__name__}: {exc})") from exc


@router.get("/analyze/{media_type}/{tmdb_id}")
async def analyze_franchise(media_type: MediaType, tmdb_id: int, request: Request, tmdb: TMDBClient = Depends(get_tmdb_client)):
    if tmdb_id <= 0 or tmdb_id > 10_000_000:
        raise HTTPException(422, "Invalid TMDB id")
    data = await (_movie_franchise(tmdb, tmdb_id) if media_type == "movie" else _tv_franchise(tmdb, tmdb_id))
    try:
        return request.app.state.analytics.analyze(data.model_dump())
    except Exception as exc:  # noqa: BLE001
        logger.exception("Analysis failed")
        raise HTTPException(500, f"Insights failed ({type(exc).__name__}: {exc})") from exc
