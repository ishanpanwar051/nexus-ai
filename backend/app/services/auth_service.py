import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, RateLimitExceededError
from app.core.redis import get_cache
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import RefreshToken, User
from app.schemas.user import TokenResponse, UserCreate


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    @staticmethod
    async def check_login_throttle(email: str):
        """Throttle repeated failed login attempts using sliding window."""
        cache = await get_cache()
        key = f"login_throttle:{email.lower()}"
        attempts = await cache.get(key)
        if attempts and int(attempts) >= settings.RATE_LIMIT_LOGIN_PER_MINUTE:
            raise RateLimitExceededError("Too many failed login attempts. Please wait 1 minute.")

    @staticmethod
    async def record_failed_login(email: str):
        cache = await get_cache()
        key = f"login_throttle:{email.lower()}"
        count = await cache.incr(key)
        if count == 1:
            await cache.expire(key, 60)

    @staticmethod
    async def clear_login_throttle(email: str):
        cache = await get_cache()
        await cache.delete(f"login_throttle:{email.lower()}")

    @staticmethod
    async def authenticate_user(
        email: str, password: str, db: AsyncSession, tenant_id: Optional[str] = None
    ) -> User:
        await AuthService.check_login_throttle(email)

        query = select(User).where(User.email == email.lower())
        if tenant_id:
            query = query.where(User.tenant_id == tenant_id)

        result = await db.execute(query)
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            await AuthService.record_failed_login(email)
            raise AuthenticationError("Invalid email or password.")

        if not user.is_active:
            raise AuthenticationError("User account has been deactivated.")

        await AuthService.clear_login_throttle(email)
        return user

    @staticmethod
    async def issue_tokens(user: User, db: AsyncSession) -> TokenResponse:
        # Create JWT Access Token
        access_token = create_access_token(
            subject=user.id,
            tenant_id=user.tenant_id,
            role=user.role,
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        )

        # Generate Cryptographic Refresh Token
        raw_refresh_token = secrets.token_urlsafe(48)
        token_hash = _hash_token(raw_refresh_token)
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        refresh_token_record = RefreshToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=token_hash,
            expires_at=expires_at,
            revoked=False,
        )
        db.add(refresh_token_record)
        await db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user_id=user.id,
            tenant_id=user.tenant_id,
            role=user.role,
        )

    @staticmethod
    async def rotate_refresh_token(raw_token: str, db: AsyncSession) -> TokenResponse:
        token_hash = _hash_token(raw_token)
        result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        token_record = result.scalar_one_or_none()

        if not token_record:
            raise AuthenticationError("Invalid refresh token.")

        # Token Reuse Detection: If an already revoked token is submitted, revoke all tokens for this user!
        if token_record.revoked:
            await db.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == token_record.user_id)
                .values(revoked=True)
            )
            await db.commit()
            raise AuthenticationError("Revoked refresh token reuse detected! All active sessions terminated.")

        # Check expiration (handling both naive SQLite datetimes and aware PostgreSQL datetimes)
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < datetime.now(timezone.utc):
            token_record.revoked = True
            await db.commit()
            raise AuthenticationError("Refresh token has expired.")


        # Invalidate current token and link replacement
        new_raw_token = secrets.token_urlsafe(48)
        new_token_hash = _hash_token(new_raw_token)

        token_record.revoked = True
        token_record.replaced_by = new_token_hash

        # Fetch user
        user_res = await db.execute(select(User).where(User.id == token_record.user_id))
        user = user_res.scalar_one_or_none()
        if not user or not user.is_active:
            raise AuthenticationError("User is no longer active.")

        # Issue new token record
        new_record = RefreshToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=new_token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            revoked=False,
        )
        db.add(new_record)
        await db.commit()

        access_token = create_access_token(
            subject=user.id,
            tenant_id=user.tenant_id,
            role=user.role,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_raw_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user_id=user.id,
            tenant_id=user.tenant_id,
            role=user.role,
        )

    @staticmethod
    async def revoke_refresh_token(raw_token: str, db: AsyncSession) -> bool:
        token_hash = _hash_token(raw_token)
        result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        token_record = result.scalar_one_or_none()
        if token_record:
            token_record.revoked = True
            await db.commit()
            return True
        return False

    @staticmethod
    async def register_user(data: UserCreate, db: AsyncSession) -> User:
        existing = await db.execute(select(User).where(User.email == data.email.lower()))
        if existing.scalar_one_or_none():
            raise AuthenticationError(f"Email '{data.email}' is already registered.")

        user = User(
            tenant_id=data.tenant_id,
            email=data.email.lower(),
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            role=data.role,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
