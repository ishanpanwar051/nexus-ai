from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TicketCreate(BaseModel):
    conversation_id: Optional[str] = None
    customer_email: EmailStr
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    escalation_reason: str = Field(default="MANUAL_REQUEST")


class TicketUpdate(BaseModel):
    status: Optional[str] = Field(None, pattern="^(OPEN|IN_PROGRESS|RESOLVED|CLOSED)$")
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    assigned_to_user_id: Optional[str] = None
    agent_notes: Optional[str] = None


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    conversation_id: Optional[str]
    customer_email: str
    subject: str
    description: str
    priority: str
    status: str
    assigned_to_user_id: Optional[str]
    escalation_reason: str
    agent_notes: Optional[str]
    created_at: datetime
    updated_at: datetime

