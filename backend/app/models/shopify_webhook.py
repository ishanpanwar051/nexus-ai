from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDMixin


class ShopifyWebhookEvent(Base, UUIDMixin, TimestampMixin):
    """Durable store of processed Shopify webhook deliveries to guarantee idempotency and replay defense."""

    __tablename__ = "shopify_webhook_events"

    webhook_id: Mapped[str] = mapped_column(String(255), nullable=False)
    shop_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("webhook_id", "shop_domain", name="uq_shopify_webhook_delivery"),
        Index("ix_shopify_webhook_tenant_topic", "tenant_id", "topic", "created_at"),
    )
