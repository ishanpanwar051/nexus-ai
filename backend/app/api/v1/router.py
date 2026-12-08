from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    approvals,
    auth,
    conversations,
    knowledge,
    security,
    shopify,
    tenants,
    tickets,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(tenants.router)
api_router.include_router(knowledge.router)
api_router.include_router(shopify.router)
api_router.include_router(conversations.router)
api_router.include_router(tickets.router)
api_router.include_router(security.router)
api_router.include_router(analytics.router)
api_router.include_router(approvals.router)
