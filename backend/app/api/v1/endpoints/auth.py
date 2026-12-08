from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.user import (
    RefreshTokenRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=ApiResponse[UserResponse], status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user under a tenant."""
    user = await AuthService.register_user(data, db)
    return ApiResponse(
        data=UserResponse.model_validate(user),
        message="User registered successfully.",
    )


@router.post("/login", response_model=ApiResponse[TokenResponse])
async def login(credentials: UserLogin, db: AsyncSession = Depends(get_db)):
    """Authenticate with email & password; receive access & rotating refresh token."""
    user = await AuthService.authenticate_user(
        email=credentials.email,
        password=credentials.password,
        db=db,
        tenant_id=credentials.tenant_id,
    )
    tokens = await AuthService.issue_tokens(user, db)
    return ApiResponse(data=tokens, message="Login successful.")


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
async def refresh_token(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Rotate refresh token: verifies old token, checks reuse, issues new token pair."""
    tokens = await AuthService.rotate_refresh_token(payload.refresh_token, db)
    return ApiResponse(data=tokens, message="Token rotated successfully.")


@router.post("/logout", response_model=ApiResponse[None])
async def logout(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Revoke refresh token and terminate active session."""
    await AuthService.revoke_refresh_token(payload.refresh_token, db)
    return ApiResponse(data=None, message="Logged out successfully.")


@router.get("/me", response_model=ApiResponse[UserResponse])
async def get_me(current_user: User = Depends(get_current_user)):
    """Fetch profile of currently authenticated user."""
    return ApiResponse(data=UserResponse.model_validate(current_user))
