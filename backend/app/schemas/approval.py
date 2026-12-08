from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ApprovalCreateRequest(BaseModel):
    requested_action: str = Field(..., min_length=2, max_length=64)
    order_number: Optional[str] = Field(None, max_length=64)
    customer_email: Optional[str] = Field(None, max_length=255)
    amount: Optional[str] = Field(None, max_length=32)
    currency: str = Field("USD", max_length=8)
    reason: str = Field("", max_length=2000)
    conversation_id: Optional[str] = None
    ticket_id: Optional[str] = None
    idempotency_key: Optional[str] = Field(None, max_length=128)
    payload: Dict[str, Any] = Field(default_factory=dict)
    policy_validation: Dict[str, Any] = Field(default_factory=dict)


class ApprovalApproveRequest(BaseModel):
    execution_note: Optional[str] = Field(None, max_length=1000)


class ApprovalRejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=3, max_length=1000)


class ApprovalRequestResponse(BaseModel):
    id: str
    tenant_id: str
    conversation_id: Optional[str] = None
    ticket_id: Optional[str] = None
    requested_action: str
    status: str
    order_number: Optional[str] = None
    customer_email: Optional[str] = None
    amount: Optional[str] = None
    currency: str
    reason: str
    policy_validation: Dict[str, Any] = Field(default_factory=dict)
    payload: Dict[str, Any] = Field(default_factory=dict)
    execution_result: Dict[str, Any] = Field(default_factory=dict)
    audit_trail: List[Dict[str, Any]] = Field(default_factory=list)
    requested_by_agent: str
    reviewed_by_user_id: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    idempotency_key: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
