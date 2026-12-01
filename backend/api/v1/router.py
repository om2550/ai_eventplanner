"""Master API Router consolidating all sub-routers."""
from fastapi import APIRouter
from backend.api.v1.endpoints import auth, health, events, budget, plans, maps, export, rag, checklists

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(events.router, tags=["Events"])
api_router.include_router(checklists.router, tags=["Checklists"])
api_router.include_router(budget.router, tags=["Budget"])
api_router.include_router(plans.router, tags=["Plans"])
api_router.include_router(maps.router, tags=["Google Maps"])
api_router.include_router(export.router, tags=["Export"])
api_router.include_router(rag.router, prefix="/rag", tags=["RAG"])
