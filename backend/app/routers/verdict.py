from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from ..deps import client_ip, get_verdict_limiter, get_verdict_service
from ..ratelimit import SlidingWindowLimiter
from ..schemas import VerdictRequest, VerdictResponse
from ..verdict import VerdictService

router = APIRouter(prefix="/api", tags=["verdict"])


@router.post("/verdict", response_model=VerdictResponse)
async def create_verdict(
    payload: VerdictRequest,
    request: Request,
    service: VerdictService = Depends(get_verdict_service),
    limiter: SlidingWindowLimiter = Depends(get_verdict_limiter),
) -> VerdictResponse:
    if not limiter.allow(client_ip(request)):
        raise HTTPException(
            status_code=429,
            detail="Too many verdict requests, try again in a minute",
            headers={"Retry-After": "60"},
        )
    return await service.evaluate(payload)
