"""HTTP service hosted on Azure Container Apps."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from claims_triage import __version__
from claims_triage.config import get_settings
from claims_triage.models import Claim, ClaimStatus, TriageResult
from claims_triage.telemetry import configure_telemetry
from claims_triage.workflow import triage_claim

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_telemetry(settings)
    app.state.stores = None
    if settings.cosmos_endpoint:
        from claims_triage.store import CosmosStores

        app.state.stores = CosmosStores(settings)
    else:
        logger.warning("COSMOS_ENDPOINT not set; running without persistence or checkpoints")
    yield
    if app.state.stores is not None:
        await app.state.stores.close()


app = FastAPI(title="Claims Triage", version=__version__, lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/claims/triage", response_model=TriageResult)
async def triage(claim: Claim, request: Request) -> TriageResult:
    settings = get_settings()
    stores = request.app.state.stores
    if stores:
        await stores.claims.upsert_status(claim, ClaimStatus.IN_PROGRESS)
    try:
        result = await triage_claim(
            claim, settings, checkpoint_storage=stores.checkpoints if stores else None
        )
    except Exception as exc:
        logger.exception("triage failed", extra={"claim_id": claim.claim_id})
        if stores:
            await stores.claims.upsert_status(claim, ClaimStatus.FAILED, error=str(exc))
        raise HTTPException(status_code=502, detail="triage workflow failed") from exc
    if stores:
        await stores.claims.upsert_status(claim, ClaimStatus.DECIDED, result=result)
    return result


@app.get("/claims/{claim_id}")
async def get_claim(claim_id: str, request: Request) -> dict[str, Any]:
    stores = request.app.state.stores
    if not stores:
        raise HTTPException(status_code=503, detail="persistence not configured")
    item = await stores.claims.get(claim_id)
    if item is None:
        raise HTTPException(status_code=404, detail="claim not found")
    return {k: v for k, v in item.items() if not k.startswith("_")}
