"""Shared demo store knowledge documents and seeding helpers."""

from __future__ import annotations

from typing import Dict, List
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.knowledge import KnowledgeDocument
from app.models.tenant import Tenant
from app.models.user import User
from app.services.rag.rag_service import rag_service

DEFAULT_STORE_POLICIES: List[Dict[str, str]] = [
    {
        "title": "Store Returns & Refunds Guide",
        "file_name": "returns_and_refunds.md",
        "file_type": "md",
        "content": (
            "# Return and Refund Policy\n\n"
            "## 30-Day Return Window\n"
            "Customers may return any unused item within 30 days of delivery in original packaging with all tags attached.\n\n"
            "## Damaged or Defective Items\n"
            "If an item arrives damaged or defective, return shipping is 100% free and we dispatch a prepaid return label within 24 hours.\n\n"
            "## Refund Processing Time\n"
            "Approved refunds are issued back to the original payment method within 3 to 5 business days after warehouse inspection.\n\n"
            "## Exchanges\n"
            "Size or color exchanges are free on domestic orders. Contact support with your order number to initiate an instant exchange."
        ),
    },
    {
        "title": "Shipping & Delivery Policy",
        "file_name": "shipping_and_delivery.md",
        "file_type": "md",
        "content": (
            "# Shipping and Delivery Policy\n\n"
            "## Order Processing Cutoff\n"
            "In-stock orders placed before 2:00 PM EST ship the same business day from our Austin, Texas fulfillment center.\n\n"
            "## Domestic Shipping Options\n"
            "Standard ground delivery takes 3 to 5 business days ($9.99, or free on orders over $100). "
            "Express air shipping takes 1 to 2 business days via UPS or FedEx Priority ($24.99).\n\n"
            "## International Shipping\n"
            "International orders ship via DHL Express or FedEx International and typically arrive within 7 to 12 business days. "
            "Customs duties and import taxes are calculated at checkout."
        ),
    },
    {
        "title": "Warranty & Sizing FAQ",
        "file_name": "warranty_and_sizing.md",
        "file_type": "md",
        "content": (
            "# Product Warranty & Sizing FAQ\n\n"
            "## Frame & Gear Warranty\n"
            "All Apex carbon fiber road bike frames include a 5-year structural warranty against manufacturing defects. "
            "AeroPro helmets and Nexus Heritage leather bags include a 2-year limited warranty.\n\n"
            "## Bike Sizing Guide\n"
            "For riders between 5'6\" and 5'9\", we recommend the 52cm road frame. "
            "For riders between 5'10\" and 6'1\", the 54cm frame provides optimal reach and geometry.\n\n"
            "## Store & Support Hours\n"
            "Our online storefront is open 24/7. Live human support specialists are available Monday through Saturday from 9:00 AM to 8:00 PM EST."
        ),
    },
]


async def ensure_demo_knowledge_seeded(tenant: Tenant, db: AsyncSession) -> None:
    """Seed baseline store policies and demo owner account once for the store-alpha demo tenant."""
    if tenant.slug != "store-alpha":
        return

    settings_dict = dict(tenant.settings or {})
    changed = False

    if not settings_dict.get("demo_seeded"):
        existing_count = (
            await db.execute(
                select(func.count(KnowledgeDocument.id)).where(KnowledgeDocument.tenant_id == tenant.id)
            )
        ).scalar_one()

        if existing_count == 0:
            for doc in DEFAULT_STORE_POLICIES:
                await rag_service.ingest_document(
                    tenant_id=tenant.id,
                    title=doc["title"],
                    file_name=doc["file_name"],
                    file_type=doc["file_type"],
                    content_bytes=doc["content"].encode("utf-8"),
                    db=db,
                )

        settings_dict["demo_seeded"] = True
        changed = True

    if not settings_dict.get("demo_owner_seeded"):
        existing_owner = (
            await db.execute(select(User).where(User.email == "owner@alpha.com"))
        ).scalar_one_or_none()
        if existing_owner is None:
            demo_owner = User(
                tenant_id=tenant.id,
                email="owner@alpha.com",
                hashed_password=hash_password("Password123!"),
                full_name="Alex Mercer",
                role="store_owner",
                is_active=True,
                is_verified=True,
            )
            db.add(demo_owner)
        settings_dict["demo_owner_seeded"] = True
        changed = True

    if changed:
        tenant.settings = settings_dict
        await db.commit()
