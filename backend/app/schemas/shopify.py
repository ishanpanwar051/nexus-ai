from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ShopifyInstallRequest(BaseModel):
    shop_domain: str = Field(..., description="Store myshopify domain, e.g. store.myshopify.com")


class ShopifyStoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    shop_domain: str
    scopes: str
    is_active: bool
    installed_at: datetime



class ShopifyProductVariant(BaseModel):
    id: str
    title: str
    price: str
    sku: str
    inventory_quantity: int
    available: bool


class ShopifyProduct(BaseModel):
    id: str
    title: str
    description: str
    vendor: str
    product_type: str
    tags: List[str] = Field(default_factory=list)
    variants: List[ShopifyProductVariant] = Field(default_factory=list)
    images: List[str] = Field(default_factory=list)
    source: str = "mock"  # "mock" or "shopify_admin_api"


class ShopifyFulfillment(BaseModel):
    id: str
    tracking_company: Optional[str] = None
    tracking_number: Optional[str] = None
    tracking_url: Optional[str] = None
    status: str  # fulfilled, in_transit, delivered, pending


class ShopifyOrderItem(BaseModel):
    title: str
    quantity: int
    price: str
    sku: str


class ShopifyOrder(BaseModel):
    id: str
    order_number: str
    customer_email: str
    customer_phone: Optional[str] = None
    created_at: str
    financial_status: str  # paid, pending, refunded
    fulfillment_status: str  # unfulfilled, partially_fulfilled, fulfilled
    currency: str
    total_price: str
    line_items: List[ShopifyOrderItem] = Field(default_factory=list)
    fulfillments: List[ShopifyFulfillment] = Field(default_factory=list)
    shipping_address: Dict[str, Any] = Field(default_factory=dict)
    source: str = "mock"  # "mock" or "shopify_admin_api"


class OrderVerificationQuery(BaseModel):
    order_number: str
    customer_email: Optional[str] = None
    customer_phone_last4: Optional[str] = None
