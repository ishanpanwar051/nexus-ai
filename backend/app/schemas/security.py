from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class SecurityScanRequest(BaseModel):
    text: str


class PiiEntity(BaseModel):
    entity_type: str  # CREDIT_CARD, EMAIL, PHONE, SSN
    start: int
    end: int
    text_snippet: str


class SecurityScanResult(BaseModel):
    is_safe: bool
    injection_detected: bool
    jailbreak_detected: bool
    threat_confidence: float
    violations: List[str]
    pii_found: List[PiiEntity]
    sanitized_text: str


class SecurityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: Optional[str]
    event_type: str
    severity: str
    raw_payload_snippet: Optional[str]
    ip_address: Optional[str]
    mitigation_taken: str
    created_at: datetime

