from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    document_title: str
    chunk_index: int
    source_url: Optional[str] = None
    snippet: str


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    customer_email: Optional[str] = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    conversation_id: str
    role: str
    content: str
    citations: List[Citation] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_dict")
    latency_ms: int
    created_at: datetime


class ConversationCreate(BaseModel):
    customer_email: Optional[str] = None
    channel: str = "widget"


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    customer_email: Optional[str]
    status: str
    channel: str
    summary: Optional[str]
    csat_rating: Optional[int]
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = Field(default_factory=list)



class ConversationFeedback(BaseModel):
    csat_rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None


class StorefrontConfigResponse(BaseModel):
    tenant_name: str
    tenant_slug: str
    assistant_name: str
    welcome_message: str
    shopify_connected: bool = False
    shop_domain: Optional[str] = None
