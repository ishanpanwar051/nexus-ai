import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import AuthenticationError
from app.models.tenant import Tenant
from app.schemas.user import UserCreate
from app.services.auth_service import AuthService


@pytest.mark.asyncio
async def test_auth_registration_and_login(db_session: AsyncSession, tenant_a: Tenant):
    user_in = UserCreate(
        email="agent1@alpha.com",
        password="AgentPassword123!",
        full_name="Agent Alpha",
        role="support_agent",
        tenant_id=tenant_a.id,
    )
    user = await AuthService.register_user(user_in, db_session)
    assert user.id is not None
    assert user.email == "agent1@alpha.com"
    assert user.tenant_id == tenant_a.id

    # Test successful login
    auth_user = await AuthService.authenticate_user("agent1@alpha.com", "AgentPassword123!", db_session)
    assert auth_user.id == user.id

    # Test incorrect password
    with pytest.raises(AuthenticationError):
        await AuthService.authenticate_user("agent1@alpha.com", "WrongPassword!", db_session)


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_detection(db_session: AsyncSession, tenant_a: Tenant):
    user_in = UserCreate(
        email="rotate_user@alpha.com",
        password="RotatePassword123!",
        role="store_owner",
        tenant_id=tenant_a.id,
    )
    user = await AuthService.register_user(user_in, db_session)

    # Issue initial tokens
    tokens = await AuthService.issue_tokens(user, db_session)
    initial_refresh = tokens.refresh_token

    # Rotate refresh token
    rotated = await AuthService.rotate_refresh_token(initial_refresh, db_session)
    assert rotated.access_token is not None
    assert rotated.refresh_token != initial_refresh

    # REUSE ATTACK: Submitting old/revoked refresh token must trigger reuse detection and revoke session
    with pytest.raises(AuthenticationError, match="reuse detected"):
        await AuthService.rotate_refresh_token(initial_refresh, db_session)
