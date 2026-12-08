from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.tenant import Tenant
from app.models.ticket import SupportTicket
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.schemas.ticket import TicketResponse, TicketUpdate

router = APIRouter(prefix="/tickets", tags=["Support Tickets & Human Handoff"])


@router.get("", response_model=PaginatedResponse[TicketResponse])
async def list_tickets(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority_filter: Optional[str] = Query(None, alias="priority"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """List customer support tickets escalated from AI conversations."""
    offset = (page - 1) * limit
    query = select(SupportTicket).where(SupportTicket.tenant_id == current_tenant.id)
    if status_filter:
        query = query.where(SupportTicket.status == status_filter.upper())
    if priority_filter:
        query = query.where(SupportTicket.priority == priority_filter.upper())

    count_query = select(func.count(SupportTicket.id)).where(SupportTicket.tenant_id == current_tenant.id)
    if status_filter:
        count_query = count_query.where(SupportTicket.status == status_filter.upper())

    total = (await db.execute(count_query)).scalar_one()
    query = query.offset(offset).limit(limit).order_by(SupportTicket.created_at.desc())
    result = await db.execute(query)
    tickets = list(result.scalars().all())

    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return PaginatedResponse(
        data=[TicketResponse.model_validate(t) for t in tickets],
        pagination=PaginationMeta(total=total, page=page, limit=limit, total_pages=total_pages),
    )


@router.patch("/{ticket_id}", response_model=ApiResponse[TicketResponse])
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Update support ticket status, assign agent, or append resolution notes."""
    result = await db.execute(
        select(SupportTicket).where(
            SupportTicket.tenant_id == current_tenant.id,
            SupportTicket.id == ticket_id,
        )
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise ResourceNotFoundError("SupportTicket", ticket_id)

    if payload.status is not None:
        ticket.status = payload.status
    if payload.priority is not None:
        ticket.priority = payload.priority
    if payload.assigned_to_user_id is not None:
        ticket.assigned_to_user_id = payload.assigned_to_user_id
    if payload.agent_notes is not None:
        ticket.agent_notes = payload.agent_notes

    await db.commit()
    await db.refresh(ticket)
    return ApiResponse(data=TicketResponse.model_validate(ticket), message="Ticket updated.")
