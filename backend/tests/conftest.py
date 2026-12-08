import os
import sys
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

from app.core.config import settings
from app.core.database import Base, get_db

# Keep automated test suite deterministic regardless of local .env live-AI/Shopify overrides
settings.USE_MOCK_LLM = True
settings.USE_MOCK_SHOPIFY = True
from app.core.security import hash_password, create_access_token
from app.models.tenant import Tenant
from app.models.user import User
from app.main import app

TEST_DB_URL = "sqlite+aiosqlite:///./test_nexus.db"
test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=AsyncSession,
)


@pytest_asyncio.fixture(autouse=True)
async def clean_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncClient:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def tenant_a(db_session: AsyncSession) -> Tenant:
    uid = uuid.uuid4().hex[:6]
    tenant = Tenant(
        name=f"Store Alpha {uid}",
        slug=f"store-alpha-{uid}",
        primary_domain=f"alpha-{uid}.myshopify.com",
        plan="growth",
        status="active",
    )
    tenant.settings = {"brand": "Alpha", "confidence_threshold": 0.75}
    db_session.add(tenant)
    await db_session.flush()

    user = User(
        tenant_id=tenant.id,
        email=f"owner-{uid}@alpha.com",
        hashed_password=hash_password("Password123!"),
        full_name="Alpha Owner",
        role="store_owner",
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(tenant)
    return tenant


@pytest_asyncio.fixture
async def tenant_b(db_session: AsyncSession) -> Tenant:
    uid = uuid.uuid4().hex[:6]
    tenant = Tenant(
        name=f"Store Beta {uid}",
        slug=f"store-beta-{uid}",
        primary_domain=f"beta-{uid}.myshopify.com",
        plan="starter",
        status="active",
    )
    tenant.settings = {"brand": "Beta", "confidence_threshold": 0.70}
    db_session.add(tenant)
    await db_session.flush()

    user = User(
        tenant_id=tenant.id,
        email=f"owner-{uid}@beta.com",
        hashed_password=hash_password("Password123!"),
        full_name="Beta Owner",
        role="store_owner",
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(tenant)
    return tenant


@pytest_asyncio.fixture
async def token_alpha(tenant_a: Tenant, db_session: AsyncSession) -> str:
    from sqlalchemy import select
    result = await db_session.execute(select(User).where(User.tenant_id == tenant_a.id))
    user = result.scalar_one()
    return create_access_token(subject=user.id, tenant_id=tenant_a.id, role="store_owner")


@pytest_asyncio.fixture
async def token_beta(tenant_b: Tenant, db_session: AsyncSession) -> str:
    from sqlalchemy import select
    result = await db_session.execute(select(User).where(User.tenant_id == tenant_b.id))
    user = result.scalar_one()
    return create_access_token(subject=user.id, tenant_id=tenant_b.id, role="store_owner")
