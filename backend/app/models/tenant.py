import json
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.shopify import ShopifyStore
    from app.models.knowledge import KnowledgeDocument
    from app.models.conversation import Conversation
    from app.models.ticket import SupportTicket


class Tenant(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    primary_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    plan: Mapped[str] = mapped_column(String(50), default="starter", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)  # active, trial, suspended
    _settings_json: Mapped[str] = mapped_column("settings_json", Text, default="{}", nullable=False)

    # Relationships
    users: Mapped[List["User"]] = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    shopify_store: Mapped[Optional["ShopifyStore"]] = relationship(
        "ShopifyStore", back_populates="tenant", uselist=False, cascade="all, delete-orphan"
    )
    knowledge_documents: Mapped[List["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument", back_populates="tenant", cascade="all, delete-orphan"
    )
    conversations: Mapped[List["Conversation"]] = relationship(
        "Conversation", back_populates="tenant", cascade="all, delete-orphan"
    )
    tickets: Mapped[List["SupportTicket"]] = relationship(
        "SupportTicket", back_populates="tenant", cascade="all, delete-orphan"
    )

    @property
    def settings(self) -> dict:
        try:
            return json.loads(self._settings_json)
        except Exception:
            return {}

    @settings.setter
    def settings(self, val: dict):
        self._settings_json = json.dumps(val or {})
