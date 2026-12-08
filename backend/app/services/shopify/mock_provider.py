from typing import Any, Dict, List, Optional, Tuple
from app.schemas.shopify import (
    ShopifyFulfillment,
    ShopifyOrder,
    ShopifyOrderItem,
    ShopifyProduct,
    ShopifyProductVariant,
)


class MockShopifyProvider:
    """High-fidelity local Mock Shopify store data provider.
    All data is clearly tagged with source="mock"."""

    def __init__(self):
        self._products: Dict[str, ShopifyProduct] = {}
        self._orders: Dict[str, ShopifyOrder] = {}
        self._seed_mock_store()

    def _seed_mock_store(self):
        # Product 1: Classic Oxford Shirt
        p1 = ShopifyProduct(
            id="gid://shopify/Product/8001",
            title="Classic Oxford Cotton Shirt",
            description="Timeless 100% organic cotton oxford shirt with button-down collar and tailored fit.",
            vendor="Nexus Outfitters",
            product_type="Apparel",
            tags=["shirts", "cotton", "menswear", "essentials"],
            source="mock",
            images=["https://images.unsplash.com/photo-1596755094514-f87e34085b2c"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9001",
                    title="Small / Light Blue",
                    price="68.00",
                    sku="OXF-BLU-S",
                    inventory_quantity=15,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9002",
                    title="Medium / Light Blue",
                    price="68.00",
                    sku="OXF-BLU-M",
                    inventory_quantity=8,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9003",
                    title="Large / Crisp White",
                    price="68.00",
                    sku="OXF-WHT-L",
                    inventory_quantity=0,
                    available=False,
                ),
            ],
        )

        # Product 2: Merino Wool Crewneck Sweater
        p2 = ShopifyProduct(
            id="gid://shopify/Product/8002",
            title="Extra-Fine Merino Wool Crewneck",
            description="Ultra-soft Australian merino wool knit sweater, breathable, odor-resistant, and machine washable.",
            vendor="Nexus Knitwear",
            product_type="Apparel",
            tags=["knitwear", "wool", "winter", "layering"],
            source="mock",
            images=["https://images.unsplash.com/photo-1620799140408-edc6dcb6d633"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9004",
                    title="Medium / Charcoal Heather",
                    price="110.00",
                    sku="MER-CHR-M",
                    inventory_quantity=22,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9005",
                    title="Large / Navy Blue",
                    price="110.00",
                    sku="MER-NVY-L",
                    inventory_quantity=5,
                    available=True,
                ),
            ],
        )

        # Product 3: Waterproof Weekender Travel Bag
        p3 = ShopifyProduct(
            id="gid://shopify/Product/8003",
            title="Rugged Canvas Weekender Duffle",
            description="Weather-resistant waxed canvas duffle bag with vegetable-tanned leather handles and dedicated shoe compartment.",
            vendor="Nexus Travel",
            product_type="Accessories",
            tags=["bags", "travel", "canvas", "luggage"],
            source="mock",
            images=["https://images.unsplash.com/photo-1553062407-98eeb64c6a62"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9006",
                    title="40L / Olive Green",
                    price="145.00",
                    sku="WKD-OLV-40",
                    inventory_quantity=12,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9007",
                    title="40L / Midnight Black",
                    price="145.00",
                    sku="WKD-BLK-40",
                    inventory_quantity=18,
                    available=True,
                ),
            ],
        )

        # Product 4: Apex Carbon Fiber Road Bike (Demo Storefront Catalog)
        p4 = ShopifyProduct(
            id="gid://shopify/Product/8004",
            title="Apex Carbon Fiber Road Bike",
            description="Ultra-lightweight aerodynamic carbon frame with Shimano Ultegra 22-speed groupset.",
            vendor="Velocita Bikes",
            product_type="Bicycles",
            tags=["bike", "bicycle", "road", "carbon", "shimano", "endurance"],
            source="mock",
            images=["https://images.unsplash.com/photo-1532298229144-0ec0c57515c7?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9008",
                    title="52cm / Crimson Red",
                    price="2499.00",
                    sku="APEX-52-RED",
                    inventory_quantity=4,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9009",
                    title="54cm / Crimson Red",
                    price="2499.00",
                    sku="APEX-54-RED",
                    inventory_quantity=8,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9010",
                    title="54cm / Cobalt Blue",
                    price="2529.00",
                    sku="APEX-54-BLU",
                    inventory_quantity=3,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9011",
                    title="56cm / Matte Silver",
                    price="2549.00",
                    sku="APEX-56-SLV",
                    inventory_quantity=0,
                    available=False,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9012",
                    title="58cm / Matte Black",
                    price="2549.00",
                    sku="APEX-58-BLK",
                    inventory_quantity=2,
                    available=True,
                ),
            ],
        )

        # Product 5: Strada Endurance Alloy Road Bike
        p5 = ShopifyProduct(
            id="gid://shopify/Product/8005",
            title="Strada Endurance Alloy Road Bike",
            description="Comfortable endurance geometry aluminum road bike with carbon fork and Shimano 105 disc brakes.",
            vendor="Velocita Bikes",
            product_type="Bicycles",
            tags=["bike", "bicycle", "road", "alloy", "endurance", "commuter"],
            source="mock",
            images=["https://images.unsplash.com/photo-1507035895480-2b3156c31fc8?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9013",
                    title="50cm / Pearl White",
                    price="1399.00",
                    sku="STR-50-WHT",
                    inventory_quantity=6,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9014",
                    title="52cm / Slate Gray",
                    price="1399.00",
                    sku="STR-52-GRY",
                    inventory_quantity=5,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9015",
                    title="54cm / Forest Green",
                    price="1399.00",
                    sku="STR-54-GRN",
                    inventory_quantity=0,
                    available=False,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9016",
                    title="56cm / Cobalt Blue",
                    price="1399.00",
                    sku="STR-56-BLU",
                    inventory_quantity=4,
                    available=True,
                ),
            ],
        )

        # Product 6: Nexus Heritage Leather Daypack
        p6 = ShopifyProduct(
            id="gid://shopify/Product/8006",
            title="Nexus Heritage Leather Daypack",
            description="Handcrafted full-grain leather commuter backpack with padded 15-inch laptop compartment.",
            vendor="Nexus Leatherworks",
            product_type="Bags",
            tags=["leather", "backpack", "daypack", "travel", "commuter", "bag"],
            source="mock",
            images=["https://images.unsplash.com/photo-1622560480605-d83c853bc5c3?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9017",
                    title="20L / Saddle Brown",
                    price="129.00",
                    sku="DAY-20-BRN",
                    inventory_quantity=24,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9018",
                    title="20L / Vintage Tan",
                    price="129.00",
                    sku="DAY-20-TAN",
                    inventory_quantity=11,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9019",
                    title="24L / Charcoal Black",
                    price="149.00",
                    sku="DAY-24-BLK",
                    inventory_quantity=7,
                    available=True,
                ),
            ],
        )

        # Product 7: AeroPro Carbon Cycling Helmet
        p7 = ShopifyProduct(
            id="gid://shopify/Product/8007",
            title="AeroPro Carbon Cycling Helmet",
            description="Aerodynamic wind-tunnel tested racing helmet with MIPS rotational impact protection.",
            vendor="AeroPro",
            product_type="Helmets",
            tags=["helmet", "mips", "safety", "aerodynamic", "cycling"],
            source="mock",
            images=["https://images.unsplash.com/photo-1602608503701-189787cc6ac2?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9020",
                    title="Small (51-55cm) / Pearl White",
                    price="189.00",
                    sku="HLM-SML-WHT",
                    inventory_quantity=6,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9021",
                    title="Medium (55-59cm) / Matte Black",
                    price="189.00",
                    sku="HLM-MED-BLK",
                    inventory_quantity=15,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9022",
                    title="Medium (55-59cm) / Crimson Red",
                    price="189.00",
                    sku="HLM-MED-RED",
                    inventory_quantity=4,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9023",
                    title="Large (59-63cm) / Matte Black",
                    price="189.00",
                    sku="HLM-LRG-BLK",
                    inventory_quantity=7,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9024",
                    title="Large (59-63cm) / Cobalt Blue",
                    price="189.00",
                    sku="HLM-LRG-BLU",
                    inventory_quantity=0,
                    available=False,
                ),
            ],
        )

        # Product 8: Velocita Pro Aero Cycling Jersey
        p8 = ShopifyProduct(
            id="gid://shopify/Product/8008",
            title="Velocita Pro Aero Cycling Jersey",
            description="Breathable Italian micro-mesh short-sleeve jersey with 3 rear cargo pockets and UPF 50+ sun protection.",
            vendor="Velocita Apparel",
            product_type="Apparel",
            tags=["jersey", "apparel", "shirt", "cycling", "clothing"],
            source="mock",
            images=["https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9025",
                    title="Small / Midnight Navy",
                    price="95.00",
                    sku="JRS-S-NVY",
                    inventory_quantity=10,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9026",
                    title="Medium / Crimson Red",
                    price="95.00",
                    sku="JRS-M-RED",
                    inventory_quantity=14,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9027",
                    title="Large / Forest Green",
                    price="95.00",
                    sku="JRS-L-GRN",
                    inventory_quantity=6,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9028",
                    title="XL / Glacier White",
                    price="95.00",
                    sku="JRS-XL-WHT",
                    inventory_quantity=0,
                    available=False,
                ),
            ],
        )

        # Product 9: Thermal Windproof Cycling Jacket
        p9 = ShopifyProduct(
            id="gid://shopify/Product/8009",
            title="Thermal Windproof Cycling Jacket",
            description="Water-repellent softshell cycling jacket with fleece-lined collar and reflective night trim.",
            vendor="Velocita Apparel",
            product_type="Apparel",
            tags=["jacket", "apparel", "winter", "windproof", "cycling"],
            source="mock",
            images=["https://images.unsplash.com/photo-1620799140408-edc6dcb6d633?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9029",
                    title="Small / Hi-Vis Volt",
                    price="165.00",
                    sku="JKT-S-VLT",
                    inventory_quantity=5,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9030",
                    title="Medium / Matte Black",
                    price="165.00",
                    sku="JKT-M-BLK",
                    inventory_quantity=9,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9031",
                    title="Large / Cobalt Blue",
                    price="165.00",
                    sku="JKT-L-BLU",
                    inventory_quantity=4,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9032",
                    title="XL / Matte Black",
                    price="165.00",
                    sku="JKT-XL-BLK",
                    inventory_quantity=2,
                    available=True,
                ),
            ],
        )

        # Product 10: Velocita Insulated Sport Bottle 750ml
        p10 = ShopifyProduct(
            id="gid://shopify/Product/8010",
            title="Velocita Insulated Sport Bottle 750ml",
            description="Double-wall vacuum insulated stainless steel bottle. Keeps water ice-cold for 24 hours on rides.",
            vendor="Velocita Gear",
            product_type="Accessories",
            tags=["bottle", "hydration", "water", "insulated", "cycling"],
            source="mock",
            images=["https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9033",
                    title="750ml / Brushed Steel",
                    price="34.50",
                    sku="BTL-750-STL",
                    inventory_quantity=45,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9034",
                    title="750ml / Midnight Black",
                    price="34.50",
                    sku="BTL-750-BLK",
                    inventory_quantity=30,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9035",
                    title="750ml / Crimson Red",
                    price="34.50",
                    sku="BTL-750-RED",
                    inventory_quantity=12,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9036",
                    title="750ml / Cobalt Blue",
                    price="34.50",
                    sku="BTL-750-BLU",
                    inventory_quantity=0,
                    available=False,
                ),
            ],
        )

        # Product 11: Pro Mechanic Torque Tool Kit
        p11 = ShopifyProduct(
            id="gid://shopify/Product/8011",
            title="Pro Mechanic Torque Tool Kit",
            description="Precision calibrated bicycle torque wrench and hex/Torx bit set safe for carbon fiber components.",
            vendor="Velocita Gear",
            product_type="Accessories",
            tags=["tool", "kit", "mechanic", "wrench", "repair", "accessories"],
            source="mock",
            images=["https://images.unsplash.com/photo-1581244277943-fe4a9c777189?auto=format&fit=crop&w=800&q=80"],
            variants=[
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9037",
                    title="18-Piece / Matte Black",
                    price="79.00",
                    sku="TLK-18-BLK",
                    inventory_quantity=19,
                    available=True,
                ),
                ShopifyProductVariant(
                    id="gid://shopify/ProductVariant/9038",
                    title="24-Piece Pro / Crimson Red",
                    price="109.00",
                    sku="TLK-24-RED",
                    inventory_quantity=6,
                    available=True,
                ),
            ],
        )

        self._products[p1.id] = p1
        self._products[p2.id] = p2
        self._products[p3.id] = p3
        self._products[p4.id] = p4
        self._products[p5.id] = p5
        self._products[p6.id] = p6
        self._products[p7.id] = p7
        self._products[p8.id] = p8
        self._products[p9.id] = p9
        self._products[p10.id] = p10
        self._products[p11.id] = p11

        # Seed Orders
        # Order 1001: In Transit
        o1 = ShopifyOrder(
            id="gid://shopify/Order/7001",
            order_number="1001",
            customer_email="alice@example.com",
            customer_phone="+15551234567",
            created_at="2026-11-10T14:30:00Z",
            financial_status="paid",
            fulfillment_status="fulfilled",
            currency="USD",
            total_price="2499.00",
            source="mock",
            line_items=[
                ShopifyOrderItem(
                    title="Apex Carbon Fiber Road Bike (54cm / Crimson Red)",
                    quantity=1,
                    price="2499.00",
                    sku="APEX-54-RED",
                )
            ],
            fulfillments=[
                ShopifyFulfillment(
                    id="gid://shopify/Fulfillment/5001",
                    tracking_company="UPS",
                    tracking_number="1Z9999999999999999",
                    tracking_url="https://www.ups.com/track?tracknum=1Z9999999999999999",
                    status="in_transit",
                )
            ],
            shipping_address={
                "city": "Austin",
                "province": "Texas",
                "country": "United States",
                "zip": "78701",
            },
        )

        # Order 1002: Delivered
        o2 = ShopifyOrder(
            id="gid://shopify/Order/7002",
            order_number="1002",
            customer_email="bob@example.com",
            customer_phone="+15559876543",
            created_at="2026-11-05T09:15:00Z",
            financial_status="paid",
            fulfillment_status="fulfilled",
            currency="USD",
            total_price="145.00",
            source="mock",
            line_items=[
                ShopifyOrderItem(
                    title="Rugged Canvas Weekender Duffle (40L / Midnight Black)",
                    quantity=1,
                    price="145.00",
                    sku="WKD-BLK-40",
                )
            ],
            fulfillments=[
                ShopifyFulfillment(
                    id="gid://shopify/Fulfillment/5002",
                    tracking_company="FedEx",
                    tracking_number="987654321098",
                    tracking_url="https://www.fedex.com/fedextrack/?trknbr=987654321098",
                    status="delivered",
                )
            ],
            shipping_address={
                "city": "Seattle",
                "province": "Washington",
                "country": "United States",
                "zip": "98101",
            },
        )

        # Order 1003: Unfulfilled / Processing
        o3 = ShopifyOrder(
            id="gid://shopify/Order/7003",
            order_number="1003",
            customer_email="carol@example.com",
            customer_phone="+15554567890",
            created_at="2026-11-14T08:00:00Z",
            financial_status="paid",
            fulfillment_status="unfulfilled",
            currency="USD",
            total_price="110.00",
            source="mock",
            line_items=[
                ShopifyOrderItem(
                    title="Extra-Fine Merino Wool Crewneck (Medium / Charcoal Heather)",
                    quantity=1,
                    price="110.00",
                    sku="MER-CHR-M",
                )
            ],
            fulfillments=[],
            shipping_address={
                "city": "Chicago",
                "province": "Illinois",
                "country": "United States",
                "zip": "60601",
            },
        )

        # Order 1004: Shipped Cycling Kit
        o4 = ShopifyOrder(
            id="gid://shopify/Order/7004",
            order_number="1004",
            customer_email="david@example.com",
            customer_phone="+15557771122",
            created_at="2026-11-18T11:20:00Z",
            financial_status="paid",
            fulfillment_status="fulfilled",
            currency="USD",
            total_price="284.00",
            source="mock",
            line_items=[
                ShopifyOrderItem(
                    title="AeroPro Carbon Cycling Helmet (Medium / Matte Black)",
                    quantity=1,
                    price="189.00",
                    sku="HLM-MED-BLK",
                ),
                ShopifyOrderItem(
                    title="Velocita Pro Aero Cycling Jersey (Medium / Crimson Red)",
                    quantity=1,
                    price="95.00",
                    sku="JRS-M-RED",
                ),
            ],
            fulfillments=[
                ShopifyFulfillment(
                    id="gid://shopify/Fulfillment/5004",
                    tracking_company="DHL Express",
                    tracking_number="DHL9922881100",
                    tracking_url="https://www.dhl.com/en/express/tracking.html?AWB=DHL9922881100",
                    status="in_transit",
                )
            ],
            shipping_address={
                "city": "Denver",
                "province": "Colorado",
                "country": "United States",
                "zip": "80202",
            },
        )

        self._orders[o1.order_number] = o1
        self._orders[o2.order_number] = o2
        self._orders[o3.order_number] = o3
        self._orders[o4.order_number] = o4

    def get_all_products(self) -> List[ShopifyProduct]:
        return list(self._products.values())

    def search_products(self, query: str) -> List[ShopifyProduct]:
        import re

        q = query.lower().strip()
        if not q:
            return self.get_all_products()

        stop_words = {"the", "for", "and", "with", "can", "you", "best", "any", "show", "find", "me", "recommend", "need"}
        tokens = [t for t in re.findall(r"\b[a-z0-9]{3,}\b", q) if t not in stop_words]

        scored: List[Tuple[int, ShopifyProduct]] = []
        for p in self._products.values():
            searchable = " ".join([
                p.title.lower(),
                p.description.lower(),
                p.product_type.lower(),
                p.vendor.lower(),
                " ".join(t.lower() for t in p.tags),
                " ".join(v.title.lower() for v in p.variants),
                " ".join(v.sku.lower() for v in p.variants),
            ])
            score = 0
            if q in searchable:
                score += 10
            for tok in tokens:
                if tok in p.title.lower() or any(tok == tag.lower() for tag in p.tags):
                    score += 3
                elif tok in searchable:
                    score += 1
            if score > 0:
                scored.append((score, p))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored]

    def get_order_by_number(self, order_number: str) -> Optional[ShopifyOrder]:
        clean_num = order_number.lstrip("#").strip()
        return self._orders.get(clean_num)

    def verify_order_ownership(
        self,
        order_number: str,
        email: Optional[str] = None,
        phone_last4: Optional[str] = None,
    ) -> Tuple[bool, Optional[ShopifyOrder], str]:
        """Strict verification: Order Number + (Email or Phone Last 4 digits)."""
        order = self.get_order_by_number(order_number)
        if not order:
            return False, None, f"Order #{order_number} was not found in store records."

        # Verification check
        email_match = False
        if email and email.lower().strip() == order.customer_email.lower().strip():
            email_match = True

        phone_match = False
        if phone_last4 and order.customer_phone:
            clean_phone = "".join(c for c in order.customer_phone if c.isdigit())
            clean_last4 = "".join(c for c in phone_last4 if c.isdigit())
            if clean_phone.endswith(clean_last4):
                phone_match = True

        if email_match or phone_match:
            return True, order, "Verification successful."

        return (
            False,
            None,
            "Verification failed: Email or phone does not match order records. "
            "For customer security, order status cannot be disclosed without verification.",
        )


mock_shopify = MockShopifyProvider()
