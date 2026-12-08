from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class TenantBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    primary_domain: Optional[str] = None
    plan: str = Field(default="starter")


class TenantCreate(TenantBase):
    admin_email: str
    admin_password: str = Field(..., min_length=8)
    admin_name: str


class TenantUpdate(BaseModel):
    name: Optional[str] = None
    primary_domain: Optional[str] = None
    plan: Optional[str] = None
    status: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None


class TenantResponse(TenantBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

