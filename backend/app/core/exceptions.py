from typing import Any, Dict, Optional
from fastapi import HTTPException, status


class NexusException(HTTPException):
    """Base exception for all domain-specific Nexus AI errors."""
    def __init__(
        self,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail: str = "An unexpected error occurred.",
        error_code: str = "INTERNAL_ERROR",
        extra: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(status_code=status_code, detail=detail)
        self.error_code = error_code
        self.extra = extra or {}


class AuthenticationError(NexusException):
    def __init__(self, detail: str = "Invalid credentials or session expired."):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code="AUTHENTICATION_FAILED",
        )


class AuthorizationError(NexusException):
    def __init__(self, detail: str = "Permission denied for this tenant resource."):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code="FORBIDDEN_ACCESS",
        )


class TenantNotFoundError(NexusException):
    def __init__(self, detail: str = "Tenant not found or inactive."):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code="TENANT_NOT_FOUND",
        )


class CrossTenantViolationError(NexusException):
    def __init__(self, detail: str = "Cross-tenant access violation detected."):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code="CROSS_TENANT_VIOLATION",
        )


class RateLimitExceededError(NexusException):
    def __init__(self, detail: str = "Too many requests. Please try again later."):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            error_code="RATE_LIMIT_EXCEEDED",
        )


class PromptInjectionDetectedError(NexusException):
    def __init__(self, detail: str = "Security violation: Potential prompt injection or jailbreak detected."):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            error_code="PROMPT_INJECTION_DETECTED",
        )


class ShopifyVerificationError(NexusException):
    def __init__(self, detail: str = "Shopify webhook or customer verification failed."):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code="SHOPIFY_VERIFICATION_FAILED",
        )


class ResourceNotFoundError(NexusException):
    def __init__(self, resource: str, identifier: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource} with identifier '{identifier}' was not found.",
            error_code="RESOURCE_NOT_FOUND",
        )
