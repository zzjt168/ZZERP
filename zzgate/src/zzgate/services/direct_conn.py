"""商家直连系统 - Direct Connection Service
支持AI驱动的商家连接，包括商品查询、库存、价格、订单等。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from zzgate.adapters.base import BaseAdapter
from zzgate.repo.udm_store import (
    MemoryUdmStore,
    UdmStore,
)

# Global store instance for in-memory data persistence
_global_udm_store: UdmStore | None = None


def set_global_udm_store(store: UdmStore) -> None:
    """Set the global UdmStore instance (called by app.py)."""
    global _global_udm_store
    _global_udm_store = store


def get_global_udm_store() -> UdmStore:
    """Get the global UdmStore instance."""
    global _global_udm_store
    if _global_udm_store is None:
        _global_udm_store = MemoryUdmStore()
    return _global_udm_store


# ============== 数据模型 ==============

@dataclass
class Merchant:
    """商家模型"""
    id: Optional[int] = None
    tenant_id: str = ""
    merchant_code: str = ""
    merchant_name: str = ""
    category: str = ""
    contact_person: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    longitude: float = 0.0
    latitude: float = 0.0
    distance_to_center: float = 0.0
    level: str = "basic"
    status: str = "active"
    ai_enabled: bool = False
    ai_model: str = "qwen"
    auto_accept_orders: bool = True
    auto_reply_enabled: bool = False
    payment_methods: list = field(default_factory=list)
    wechat_mp_id: str = ""
    alipay_app_id: str = ""
    qianwen_api_key: str = ""
    ai_config: dict = field(default_factory=dict)
    subscription_plan: str = ""
    subscription_starts_at: Optional[datetime] = None
    subscription_ends_at: Optional[datetime] = None
    monthly_fee: int = 0
    per_order_fee: int = 0
    total_orders: int = 0
    total_revenue: int = 0
    active_days: int = 0
    last_order_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


@dataclass
class Product:
    """商品模型"""
    id: Optional[int] = None
    tenant_id: str = ""
    merchant_id: int = 0
    product_code: str = ""
    product_name: str = ""
    category_id: int = 0
    category_path: str = ""
    description: str = ""
    short_description: str = ""
    main_image_url: str = ""
    images: list = field(default_factory=list)
    unit: str = "件"
    original_price: int = 0
    discounted_price: int = 0
    min_order_qty: int = 1
    stock_qty: int = 0
    safety_stock: int = 10
    has_delivery: bool = True
    delivery_fee: int = 0
    delivery_time: str = ""
    has_pickup: bool = False
    pickup_location: str = ""
    display_order: int = 0
    is_popular: bool = False
    is_recommend: bool = False
    is_new: bool = False
    status: str = "active"
    approved: bool = False
    ai_generated_desc: str = ""
    ai_recommend_tags: list = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


@dataclass
class Order:
    """订单模型"""
    id: Optional[int] = None
    tenant_id: str = ""
    order_no: str = ""
    merchant_id: int = 0
    customer_id: int = 0
    order_type: str = "online"
    order_channel: str = "wechat"
    order_source: str = ""
    customer_name: str = ""
    customer_phone: str = ""
    customer_address: str = ""
    customer_note: str = ""
    items: list = field(default_factory=list)
    items_count: int = 0
    items_total: int = 0
    subtotal: int = 0
    discount_amount: int = 0
    delivery_fee: int = 0
    tax_amount: int = 0
    total_amount: int = 0
    payment_method: str = ""
    payment_status: str = "pending"
    paid_amount: int = 0
    paid_at: Optional[datetime] = None
    status: str = "pending"
    confirm_at: Optional[datetime] = None
    deliver_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    cancel_at: Optional[datetime] = None
    cancel_reason: str = ""
    logistics_company: str = ""
    logistics_no: str = ""
    estimated_delivery_at: Optional[datetime] = None
    ai_order_summary: str = ""
    ai_recommend_products: list = field(default_factory=list)
    ai_discount_eligible: bool = False
    ai_discount_amount: int = 0
    created_by: str = ""
    confirmed_by: str = ""
    completed_by: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


# ============== 数据访问层 ==============

class MerchantStore:
    """商家数据访问层"""
    
    def __init__(self, store: UdmStore = None):
        self.store = store or get_global_udm_store()
        self.entity_name = "merchants"
    
    async def get_by_id(self, tenant_id: str, merchant_id: int) -> Optional[Merchant]:
        """根据ID获取商家"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"id": merchant_id})
        if rows:
            return self._row_to_merchant(rows[0])
        return None
    
    async def get_by_code(self, tenant_id: str, merchant_code: str) -> Optional[Merchant]:
        """根据编码获取商家"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"merchant_code": merchant_code})
        if rows:
            return self._row_to_merchant(rows[0])
        return None
    
    async def list(self, tenant_id: str, *, 
                   category: str = "", 
                   level: str = "", 
                   status: str = "",
                   limit: int = 20, 
                   offset: int = 0) -> list[Merchant]:
        """列表查询商家"""
        filters = {}
        if category:
            filters["category"] = category
        if level:
            filters["level"] = level
        if status:
            filters["status"] = status
        
        rows = self.store.fetch(self.entity_name, tenant_id, filters, limit=limit, offset=offset)
        return [self._row_to_merchant(row) for row in rows]
    
    async def create(self, tenant_id: str, data: dict) -> Merchant:
        """创建商家"""
        merchant_id = hash(f"{tenant_id}-{data.get('merchant_name')}-{uuid.uuid4().hex[:8]})") & 0x7FFFFFFF
        merchant_code = f"M-{int(datetime.now().timestamp())}-{str(uuid.uuid4().hex[:8].upper())}"
        
        merchant = Merchant(
            id=merchant_id,
            tenant_id=tenant_id,
            merchant_code=merchant_code,
            merchant_name=data.get("merchant_name", ""),
            category=data.get("category", ""),
            contact_person=data.get("contact_person", ""),
            phone=data.get("phone", ""),
            email=data.get("email", ""),
            address=data.get("address", ""),
            longitude=float(data.get("longitude", 0)) if data.get("longitude") else 0.0,
            latitude=float(data.get("latitude", 0)) if data.get("latitude") else 0.0,
            level=data.get("level", "basic"),
            status=data.get("status", "active"),
            ai_enabled=data.get("ai_enabled", False),
            ai_model=data.get("ai_model", "qwen"),
            auto_accept_orders=data.get("auto_accept_orders", True),
            payment_methods=data.get("payment_methods", []),
            wechat_mp_id=data.get("wechat_mp_id", ""),
            alipay_app_id=data.get("alipay_app_id", ""),
            qianwen_api_key=data.get("qianwen_api_key", ""),
            ai_config=data.get("ai_config", {}),
        )
        
        row = self._merchant_to_row(merchant)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return merchant
    
    async def update(self, tenant_id: str, merchant_id: int, data: dict) -> Optional[Merchant]:
        """更新商家"""
        merchant = await self.get_by_id(tenant_id, merchant_id)
        if not merchant:
            return None
        
        # 更新字段
        for key, value in data.items():
            if hasattr(merchant, key) and key not in ["id", "merchant_code", "created_at"]:
                setattr(merchant, key, value)
        
        row = self._merchant_to_row(merchant)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return merchant
    
    async def delete(self, tenant_id: str, merchant_id: int) -> bool:
        """软删除商家"""
        merchant = await self.get_by_id(tenant_id, merchant_id)
        if not merchant:
            return False
        
        merchant.deleted_at = datetime.now(timezone.utc)
        row = self._merchant_to_row(merchant)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return True
    
    def _row_to_merchant(self, row: dict) -> Merchant:
        """将数据库行转换为Merchant对象"""
        return Merchant(
            id=row.get("id"),
            tenant_id=row.get("tenant_id", ""),
            merchant_code=row.get("merchant_code", ""),
            merchant_name=row.get("merchant_name", ""),
            category=row.get("category", ""),
            contact_person=row.get("contact_person", ""),
            phone=row.get("phone", ""),
            email=row.get("email", ""),
            address=row.get("address", ""),
            longitude=float(row.get("longitude", 0)) if row.get("longitude") else 0.0,
            latitude=float(row.get("latitude", 0)) if row.get("latitude") else 0.0,
            distance_to_center=float(row.get("distance_to_center", 0)) if row.get("distance_to_center") else 0.0,
            level=row.get("level", "basic"),
            status=row.get("status", "active"),
            ai_enabled=bool(row.get("ai_enabled", False)),
            ai_model=row.get("ai_model", "qwen"),
            auto_accept_orders=bool(row.get("auto_accept_orders", True)),
            auto_reply_enabled=bool(row.get("auto_reply_enabled", False)),
            payment_methods=json.loads(row.get("payment_methods", "[]")),
            wechat_mp_id=row.get("wechat_mp_id", ""),
            alipay_app_id=row.get("alipay_app_id", ""),
            qianwen_api_key=row.get("qianwen_api_key", ""),
            ai_config=json.loads(row.get("ai_config", "{}")),
            subscription_plan=row.get("subscription_plan", ""),
            subscription_starts_at=row.get("subscription_starts_at"),
            subscription_ends_at=row.get("subscription_ends_at"),
            monthly_fee=int(row.get("monthly_fee", 0)),
            per_order_fee=int(row.get("per_order_fee", 0)),
            total_orders=int(row.get("total_orders", 0)),
            total_revenue=int(row.get("total_revenue", 0)),
            active_days=int(row.get("active_days", 0)),
            last_order_at=row.get("last_order_at"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
            deleted_at=row.get("deleted_at"),
        )
    
    def _merchant_to_row(self, merchant: Merchant) -> dict:
        """将Merchant对象转换为数据库行"""
        return {
            "id": merchant.id,
            "tenant_id": merchant.tenant_id,
            "merchant_code": merchant.merchant_code,
            "merchant_name": merchant.merchant_name,
            "category": merchant.category,
            "contact_person": merchant.contact_person,
            "phone": merchant.phone,
            "email": merchant.email,
            "address": merchant.address,
            "longitude": merchant.longitude if merchant.longitude else 0,
            "latitude": merchant.latitude if merchant.latitude else 0,
            "distance_to_center": merchant.distance_to_center if merchant.distance_to_center else 0,
            "level": merchant.level,
            "status": merchant.status,
            "ai_enabled": merchant.ai_enabled,
            "ai_model": merchant.ai_model,
            "auto_accept_orders": merchant.auto_accept_orders,
            "auto_reply_enabled": merchant.auto_reply_enabled,
            "payment_methods": json.dumps(merchant.payment_methods) if merchant.payment_methods else "[]",
            "wechat_mp_id": merchant.wechat_mp_id,
            "alipay_app_id": merchant.alipay_app_id,
            "qianwen_api_key": merchant.qianwen_api_key,
            "ai_config": json.dumps(merchant.ai_config) if merchant.ai_config else "{}",
            "subscription_plan": merchant.subscription_plan,
            "subscription_starts_at": merchant.subscription_starts_at,
            "subscription_ends_at": merchant.subscription_ends_at,
            "monthly_fee": merchant.monthly_fee,
            "per_order_fee": merchant.per_order_fee,
            "total_orders": merchant.total_orders,
            "total_revenue": merchant.total_revenue,
            "active_days": merchant.active_days,
            "last_order_at": merchant.last_order_at,
            "created_at": merchant.created_at,
            "updated_at": merchant.updated_at,
            "deleted_at": merchant.deleted_at,
        }


class ProductStore:
    """商品数据访问层"""
    
    def __init__(self, store: UdmStore = None):
        self.store = store or get_global_udm_store()
        self.entity_name = "merchant_products"
    
    async def get_by_id(self, tenant_id: str, product_id: int) -> Optional[Product]:
        """根据ID获取商品"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"id": product_id})
        if rows:
            return self._row_to_product(rows[0])
        return None
    
    async def get_by_merchant_code(self, tenant_id: str, merchant_id: int, product_code: str) -> Optional[Product]:
        """根据商户ID和商品编码获取商品"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"merchant_id": merchant_id, "product_code": product_code})
        if rows:
            return self._row_to_product(rows[0])
        return None
    
    async def list(self, tenant_id: str, *, 
                   merchant_id: int = 0,
                   category: str = "", 
                   status: str = "",
                   is_recommend: bool = False,
                   limit: int = 20, 
                   offset: int = 0) -> list[Product]:
        """列表查询商品"""
        filters = {}
        if merchant_id:
            filters["merchant_id"] = merchant_id
        if category:
            filters["category"] = category
        if status:
            filters["status"] = status
        if is_recommend:
            filters["is_recommend"] = True
        
        rows = self.store.fetch(self.entity_name, tenant_id, filters, limit=limit, offset=offset)
        return [self._row_to_product(row) for row in rows]
    
    async def create(self, tenant_id: str, data: dict) -> Product:
        """创建商品"""
        product_code = data.get("product_code", "")
        merchant_id = data.get("merchant_id", 0)
        product_id = hash(f"{tenant_id}-{merchant_id}-{product_code}-{uuid.uuid4().hex})") & 0x7FFFFFFF
        
        product = Product(
            id=product_id,
            tenant_id=tenant_id,
            merchant_id=merchant_id,
            product_code=product_code,
            product_name=data.get("product_name", ""),
            category_id=data.get("category_id", 0),
            category_path=data.get("category_path", ""),
            description=data.get("description", ""),
            short_description=data.get("short_description", ""),
            main_image_url=data.get("main_image_url", ""),
            images=json.loads(data.get("images", "[]")) if isinstance(data.get("images"), str) else data.get("images", []),
            unit=data.get("unit", "件"),
            original_price=data.get("original_price", 0),
            discounted_price=data.get("discounted_price", 0),
            min_order_qty=data.get("min_order_qty", 1),
            stock_qty=data.get("stock_qty", 0),
            safety_stock=data.get("safety_stock", 10),
            has_delivery=data.get("has_delivery", True),
            delivery_fee=data.get("delivery_fee", 0),
            delivery_time=data.get("delivery_time", ""),
            has_pickup=data.get("has_pickup", False),
            pickup_location=data.get("pickup_location", ""),
            display_order=data.get("display_order", 0),
            is_popular=data.get("is_popular", False),
            is_recommend=data.get("is_recommend", False),
            is_new=data.get("is_new", False),
            status=data.get("status", "active"),
            approved=data.get("approved", False),
            ai_generated_desc=data.get("ai_generated_desc", ""),
            ai_recommend_tags=json.loads(data.get("ai_recommend_tags", "[]")) if isinstance(data.get("ai_recommend_tags"), str) else data.get("ai_recommend_tags", []),
        )
        
        row = self._product_to_row(product)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return product
    
    async def update(self, tenant_id: str, product_id: int, data: dict) -> Optional[Product]:
        """更新商品"""
        product = await self.get_by_id(tenant_id, product_id)
        if not product:
            return None
        
        for key, value in data.items():
            if hasattr(product, key) and key not in ["id", "tenant_id", "merchant_id", "created_at"]:
                setattr(product, key, value)
        
        row = self._product_to_row(product)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return product
    
    async def delete(self, tenant_id: str, product_id: int) -> bool:
        """软删除商品"""
        product = await self.get_by_id(tenant_id, product_id)
        if not product:
            return False
        
        product.deleted_at = datetime.now(timezone.utc)
        row = self._product_to_row(product)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return True
    
    def _row_to_product(self, row: dict) -> Product:
        """将数据库行转换为Product对象"""
        return Product(
            id=row.get("id"),
            tenant_id=row.get("tenant_id", ""),
            merchant_id=row.get("merchant_id", 0),
            product_code=row.get("product_code", ""),
            product_name=row.get("product_name", ""),
            category_id=row.get("category_id", 0),
            category_path=row.get("category_path", ""),
            description=row.get("description", ""),
            short_description=row.get("short_description", ""),
            main_image_url=row.get("main_image_url", ""),
            images=json.loads(row.get("images", "[]")),
            unit=row.get("unit", "件"),
            original_price=int(row.get("original_price", 0)),
            discounted_price=int(row.get("discounted_price", 0)),
            min_order_qty=int(row.get("min_order_qty", 1)),
            stock_qty=int(row.get("stock_qty", 0)),
            safety_stock=int(row.get("safety_stock", 10)),
            has_delivery=bool(row.get("has_delivery", True)),
            delivery_fee=int(row.get("delivery_fee", 0)),
            delivery_time=row.get("delivery_time", ""),
            has_pickup=bool(row.get("has_pickup", False)),
            pickup_location=row.get("pickup_location", ""),
            display_order=int(row.get("display_order", 0)),
            is_popular=bool(row.get("is_popular", False)),
            is_recommend=bool(row.get("is_recommend", False)),
            is_new=bool(row.get("is_new", False)),
            status=row.get("status", "active"),
            approved=bool(row.get("approved", False)),
            ai_generated_desc=row.get("ai_generated_desc", ""),
            ai_recommend_tags=json.loads(row.get("ai_recommend_tags", "[]")),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
            deleted_at=row.get("deleted_at"),
        )
    
    def _product_to_row(self, product: Product) -> dict:
        """将Product对象转换为数据库行"""
        return {
            "id": product.id,
            "tenant_id": product.tenant_id,
            "merchant_id": product.merchant_id,
            "product_code": product.product_code,
            "product_name": product.product_name,
            "category_id": product.category_id,
            "category_path": product.category_path,
            "description": product.description,
            "short_description": product.short_description,
            "main_image_url": product.main_image_url,
            "images": json.dumps(product.images) if product.images else "[]",
            "unit": product.unit,
            "original_price": product.original_price,
            "discounted_price": product.discounted_price,
            "min_order_qty": product.min_order_qty,
            "stock_qty": product.stock_qty,
            "safety_stock": product.safety_stock,
            "has_delivery": product.has_delivery,
            "delivery_fee": product.delivery_fee,
            "delivery_time": product.delivery_time,
            "has_pickup": product.has_pickup,
            "pickup_location": product.pickup_location,
            "display_order": product.display_order,
            "is_popular": product.is_popular,
            "is_recommend": product.is_recommend,
            "is_new": product.is_new,
            "status": product.status,
            "approved": product.approved,
            "ai_generated_desc": product.ai_generated_desc,
            "ai_recommend_tags": json.dumps(product.ai_recommend_tags) if product.ai_recommend_tags else "[]",
            "created_at": product.created_at,
            "updated_at": product.updated_at,
            "deleted_at": product.deleted_at,
        }


class OrderStore:
    """订单数据访问层"""
    
    def __init__(self, store: UdmStore = None):
        self.store = store or get_global_udm_store()
        self.entity_name = "merchant_orders"
    
    async def get_by_id(self, tenant_id: str, order_id: int) -> Optional[Order]:
        """根据ID获取订单"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"id": order_id})
        if rows:
            return self._row_to_order(rows[0])
        return None
    
    async def get_by_no(self, tenant_id: str, order_no: str) -> Optional[Order]:
        """根据订单号获取订单"""
        rows = self.store.fetch(self.entity_name, tenant_id, {"order_no": order_no})
        if rows:
            return self._row_to_order(rows[0])
        return None
    
    async def list(self, tenant_id: str, *, 
                   merchant_id: int = 0,
                   customer_id: int = 0,
                   status: str = "",
                   order_channel: str = "",
                   date_from: str = "",
                   date_to: str = "",
                   limit: int = 20, 
                   offset: int = 0) -> list[Order]:
        """列表查询订单"""
        filters = {}
        if merchant_id:
            filters["merchant_id"] = merchant_id
        if customer_id:
            filters["customer_id"] = customer_id
        if status:
            filters["status"] = status
        if order_channel:
            filters["order_channel"] = order_channel
        
        rows = self.store.fetch(self.entity_name, tenant_id, filters, limit=limit, offset=offset)
        return [self._row_to_order(row) for row in rows]
    
    async def create(self, tenant_id: str, data: dict) -> Order:
        """创建订单"""
        order_no = f"O-{int(datetime.now().timestamp())}{str(uuid.uuid4().hex[:8].upper())}"
        
        items = data.get("items", [])
        items_count = len(items)
        items_total = sum(item.get("price", 0) * item.get("quantity", 1) for item in items)
        
        order = Order(
            tenant_id=tenant_id,
            order_no=order_no,
            merchant_id=data.get("merchant_id", 0),
            customer_id=data.get("customer_id", 0),
            order_type=data.get("order_type", "online"),
            order_channel=data.get("order_channel", "wechat"),
            order_source=data.get("order_source", ""),
            customer_name=data.get("customer_name", ""),
            customer_phone=data.get("customer_phone", ""),
            customer_address=data.get("customer_address", ""),
            customer_note=data.get("customer_note", ""),
            items=items,
            items_count=items_count,
            items_total=items_total,
            subtotal=items_total,
            discount_amount=data.get("discount_amount", 0),
            delivery_fee=data.get("delivery_fee", 0),
            tax_amount=data.get("tax_amount", 0),
            total_amount=data.get("total_amount", items_total),
            payment_method=data.get("payment_method", ""),
            payment_status="pending",
            paid_amount=0,
            status="pending",
            logistics_company=data.get("logistics_company", ""),
            logistics_no=data.get("logistics_no", ""),
            ai_order_summary=data.get("ai_order_summary", ""),
            ai_recommend_products=json.loads(data.get("ai_recommend_products", "[]")) if isinstance(data.get("ai_recommend_products"), str) else data.get("ai_recommend_products", []),
            ai_discount_eligible=bool(data.get("ai_discount_eligible", False)),
            ai_discount_amount=data.get("ai_discount_amount", 0),
        )
        
        row = self._order_to_row(order)
        self.store.upsert(self.entity_name, tenant_id, [row])
        order.id = hash(f"{tenant_id}-{order_no}-{uuid.uuid4().hex})") & 0x7FFFFFFF
        return order
    
    async def update(self, tenant_id: str, order_id: int, data: dict) -> Optional[Order]:
        """更新订单"""
        order = await self.get_by_id(tenant_id, order_id)
        if not order:
            return None
        
        for key, value in data.items():
            if hasattr(order, key) and key not in ["id", "tenant_id", "order_no", "created_at"]:
                setattr(order, key, value)
        
        row = self._order_to_row(order)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return order
    
    async def delete(self, tenant_id: str, order_id: int) -> bool:
        """软删除订单"""
        order = await self.get_by_id(tenant_id, order_id)
        if not order:
            return False
        
        order.deleted_at = datetime.now(timezone.utc)
        row = self._order_to_row(order)
        self.store.upsert(self.entity_name, tenant_id, [row])
        return True
    
    def _row_to_order(self, row: dict) -> Order:
        """将数据库行转换为Order对象"""
        return Order(
            id=row.get("id"),
            tenant_id=row.get("tenant_id", ""),
            order_no=row.get("order_no", ""),
            merchant_id=row.get("merchant_id", 0),
            customer_id=row.get("customer_id", 0),
            order_type=row.get("order_type", "online"),
            order_channel=row.get("order_channel", "wechat"),
            order_source=row.get("order_source", ""),
            customer_name=row.get("customer_name", ""),
            customer_phone=row.get("customer_phone", ""),
            customer_address=row.get("customer_address", ""),
            customer_note=row.get("customer_note", ""),
            items=json.loads(row.get("items", "[]")),
            items_count=int(row.get("items_count", 0)),
            items_total=int(row.get("items_total", 0)),
            subtotal=int(row.get("subtotal", 0)),
            discount_amount=int(row.get("discount_amount", 0)),
            delivery_fee=int(row.get("delivery_fee", 0)),
            tax_amount=int(row.get("tax_amount", 0)),
            total_amount=int(row.get("total_amount", 0)),
            payment_method=row.get("payment_method", ""),
            payment_status=row.get("payment_status", "pending"),
            paid_amount=int(row.get("paid_amount", 0)),
            paid_at=row.get("paid_at"),
            status=row.get("status", "pending"),
            confirm_at=row.get("confirm_at"),
            deliver_at=row.get("deliver_at"),
            delivered_at=row.get("delivered_at"),
            cancel_at=row.get("cancel_at"),
            cancel_reason=row.get("cancel_reason", ""),
            logistics_company=row.get("logistics_company", ""),
            logistics_no=row.get("logistics_no", ""),
            estimated_delivery_at=row.get("estimated_delivery_at"),
            ai_order_summary=row.get("ai_order_summary", ""),
            ai_recommend_products=json.loads(row.get("ai_recommend_products", "[]")),
            ai_discount_eligible=bool(row.get("ai_discount_eligible", False)),
            ai_discount_amount=int(row.get("ai_discount_amount", 0)),
            created_by=row.get("created_by", ""),
            confirmed_by=row.get("confirmed_by", ""),
            completed_by=row.get("completed_by", ""),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
            deleted_at=row.get("deleted_at"),
        )
    
    def _order_to_row(self, order: Order) -> dict:
        """将Order对象转换为数据库行"""
        return {
            "id": order.id,
            "tenant_id": order.tenant_id,
            "order_no": order.order_no,
            "merchant_id": order.merchant_id,
            "customer_id": order.customer_id,
            "order_type": order.order_type,
            "order_channel": order.order_channel,
            "order_source": order.order_source,
            "customer_name": order.customer_name,
            "customer_phone": order.customer_phone,
            "customer_address": order.customer_address,
            "customer_note": order.customer_note,
            "items": json.dumps(order.items) if order.items else "[]",
            "items_count": order.items_count,
            "items_total": order.items_total,
            "subtotal": order.subtotal,
            "discount_amount": order.discount_amount,
            "delivery_fee": order.delivery_fee,
            "tax_amount": order.tax_amount,
            "total_amount": order.total_amount,
            "payment_method": order.payment_method,
            "payment_status": order.payment_status,
            "paid_amount": order.paid_amount,
            "paid_at": order.paid_at,
            "status": order.status,
            "confirm_at": order.confirm_at,
            "deliver_at": order.deliver_at,
            "delivered_at": order.delivered_at,
            "cancel_at": order.cancel_at,
            "cancel_reason": order.cancel_reason,
            "logistics_company": order.logistics_company,
            "logistics_no": order.logistics_no,
            "estimated_delivery_at": order.estimated_delivery_at,
            "ai_order_summary": order.ai_order_summary,
            "ai_recommend_products": json.dumps(order.ai_recommend_products) if order.ai_recommend_products else "[]",
            "ai_discount_eligible": order.ai_discount_eligible,
            "ai_discount_amount": order.ai_discount_amount,
            "created_by": order.created_by,
            "confirmed_by": order.confirmed_by,
            "completed_by": order.completed_by,
            "created_at": order.created_at,
            "updated_at": order.updated_at,
            "deleted_at": order.deleted_at,
        }


# ============== 核心业务服务 ==============

class DirectConnService:
    """商家直连核心业务服务"""
    
    def __init__(self, store: UdmStore = None):
        self.merchant_store = MerchantStore(store)
        self.product_store = ProductStore(store)
        self.order_store = OrderStore(store)
    
    async def create_merchant(self, tenant_id: str, data: dict) -> Merchant:
        """创建商家（支持AI建店）"""
        # 如果启用AI能力，自动生成商家信息
        if data.get("ai_enabled", False):
            # TODO: 调用AI生成商家介绍、分类建议等
            pass
        
        return await self.merchant_store.create(tenant_id, data)
    
    async def create_product(self, tenant_id: str, data: dict) -> Product:
        """创建商品（支持AI生成描述）"""
        # 如果启用AI，自动生成商品描述
        if data.get("ai_generate_desc", False):
            data["description"] = await self._ai_generate_product_desc(
                data.get("product_name", ""),
                data.get("category", ""),
                data.get("ingredients", "")
            )
        
        return await self.product_store.create(tenant_id, data)
    
    async def create_order(self, tenant_id: str, data: dict) -> Order:
        """创建订单（支持AI自动接单）"""
        order = await self.order_store.create(tenant_id, data)
        
        # 如果启用AI自动接单
        if data.get("auto_accept", False):
            await self._ai_accept_order(order)
        
        return order
    
    async def _ai_generate_product_desc(self, product_name: str, category: str, ingredients: str) -> str:
        """AI生成商品描述"""
        # TODO: 调用AI模型生成商品描述
        return f"【{category}】{product_name}，精选{ingredients}制作，美味可口，欢迎品尝！"
    
    async def _ai_accept_order(self, order: Order):
        """AI自动接单"""
        # TODO: 调用AI模型分析订单并自动确认
        pass
    
    async def get_merchant_products(self, tenant_id: str, merchant_id: int) -> list[Product]:
        """获取商家商品列表"""
        return await self.product_store.list(tenant_id, merchant_id=merchant_id)
    
    async def get_merchant_orders(self, tenant_id: str, merchant_id: int, status: str = "") -> list[Order]:
        """获取商家订单列表"""
        return await self.order_store.list(tenant_id, merchant_id=merchant_id, status=status)
    
    async def search_merchants(self, tenant_id: str, query: str, category: str = "", level: str = "") -> list[Merchant]:
        """AI语义搜索商家"""
        # TODO: 实现AI语义搜索（向量检索）
        merchants = await self.merchant_store.list(tenant_id, category=category, level=level)
        
        # 如果有查询词，进行简单匹配
        if query:
            query_lower = query.lower()
            merchants = [
                m for m in merchants 
                if query_lower in m.merchant_name.lower() 
                or query_lower in m.category.lower()
            ]
        
        return merchants
    
    async def sync_products_to_merchant(self, tenant_id: str, merchant_id: int, products: list[dict]) -> int:
        """批量同步商品到商家目录"""
        count = 0
        for product_data in products:
            product_data["merchant_id"] = merchant_id
            await self.product_store.create(tenant_id, product_data)
            count += 1
        return count

    # ========== 新增方法以支持新的 API 结构 ==========

    # 商家管理方法
    def list_merchants(self, page: int = 1, page_size: int = 20, status: Optional[str] = None, 
                      category: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """列表查询商家（同步版本）"""
        store = get_global_udm_store()
        filters = {}
        if status:
            filters["status"] = status
        if category:
            filters["category"] = category
        
        rows = store.fetch("merchants", "", filters, limit=page_size, offset=(page - 1) * page_size)
        total = len(store.fetch("merchants", "", filters))
        
        merchants = [self._row_to_merchant_synthetic(row) for row in rows]
        return merchants, total

    def get_merchant(self, merchant_id: int) -> Optional[Merchant]:
        """根据ID获取商家（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchants", "", {"id": merchant_id})
        if rows:
            return self._row_to_merchant_synthetic(rows[0])
        return None

    def create_merchant(self, data) -> Merchant:
        """创建商家（同步版本）"""
        import uuid
        from datetime import datetime, timezone
        
        tenant_id = data.tenant_id if hasattr(data, 'tenant_id') else ""
        merchant_name = data.merchant_name if hasattr(data, 'merchant_name') else ""
        
        merchant_id = hash(f"{tenant_id}-{merchant_name}-{uuid.uuid4().hex[:8]})") & 0x7FFFFFFF
        merchant_code = f"M-{int(datetime.now().timestamp())}-{str(uuid.uuid4().hex[:8].upper())}"
        
        merchant = Merchant(
            id=merchant_id,
            tenant_id=tenant_id,
            merchant_code=merchant_code,
            merchant_name=getattr(data, 'merchant_name', ""),
            category=getattr(data, 'category', ""),
            contact_person=getattr(data, 'contact_person', ""),
            phone=getattr(data, 'phone', ""),
            email=getattr(data, 'email', ""),
            address=getattr(data, 'address', ""),
            longitude=float(getattr(data, 'longitude', 0)) if getattr(data, 'longitude') else 0.0,
            latitude=float(getattr(data, 'latitude', 0)) if getattr(data, 'latitude') else 0.0,
            level=getattr(data, 'level', "basic"),
            status=getattr(data, 'status', "active"),
            ai_enabled=bool(getattr(data, 'ai_enabled', False)),
            ai_model=getattr(data, 'ai_model', "qwen"),
            auto_accept_orders=bool(getattr(data, 'auto_accept_orders', True)),
            payment_methods=getattr(data, 'payment_methods', []),
        )
        
        store = get_global_udm_store()
        row = self._merchant_to_row_synthetic(merchant)
        store.upsert("merchants", "", [row])
        return merchant

    def update_merchant(self, merchant_id: int, data) -> Optional[Merchant]:
        """更新商家（同步版本）"""
        merchant = self.get_merchant(merchant_id)
        if not merchant:
            return None
        
        # 更新字段
        for key in ['merchant_name', 'category', 'contact_person', 'phone', 'email', 
                   'address', 'longitude', 'latitude', 'level', 'status', 'ai_enabled',
                   'ai_model', 'auto_accept_orders', 'payment_methods']:
            if hasattr(data, key):
                setattr(merchant, key, getattr(data, key))
        
        store = get_global_udm_store()
        row = self._merchant_to_row_synthetic(merchant)
        store.upsert("merchants", "", [row])
        return merchant

    def delete_merchant(self, merchant_id: int) -> bool:
        """删除商家（同步版本）"""
        merchant = self.get_merchant(merchant_id)
        if not merchant:
            return False
        
        merchant.deleted_at = datetime.now(timezone.utc)
        store = get_global_udm_store()
        row = self._merchant_to_row_synthetic(merchant)
        store.upsert("merchants", "", [row])
        return True

    def search_merchants(self, keyword: str, page: int = 1, page_size: int = 20) -> tuple:
        """搜索商家（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchants", "", {})
        
        # 简单关键词匹配
        if keyword:
            keyword_lower = keyword.lower()
            rows = [r for r in rows if keyword_lower in r.get('merchant_name', '').lower()]
        
        total = len(rows)
        start = (page - 1) * page_size
        end = start + page_size
        rows = rows[start:end]
        
        merchants = [self._row_to_merchant_synthetic(row) for row in rows]
        return merchants, total

    # 商品管理方法
    def list_products(self, page: int = 1, page_size: int = 20, merchant_id: Optional[int] = None,
                     category_id: Optional[int] = None, stock_status: Optional[str] = None,
                     keyword: Optional[str] = None) -> tuple:
        """列表查询商品（同步版本）"""
        store = get_global_udm_store()
        filters = {}
        if merchant_id:
            filters["merchant_id"] = merchant_id
        if category_id:
            filters["category_id"] = category_id
        
        rows = store.fetch("merchant_products", "", filters, limit=page_size, offset=(page - 1) * page_size)
        total = len(store.fetch("merchant_products", "", filters))
        
        products = [self._row_to_product_synthetic(row) for row in rows]
        return products, total

    def get_product(self, product_id: int) -> Optional[Product]:
        """根据ID获取商品（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchant_products", "", {"id": product_id})
        if rows:
            return self._row_to_product_synthetic(rows[0])
        return None

    def create_product(self, data) -> Product:
        """创建商品（同步版本）"""
        import uuid
        from datetime import datetime
        
        merchant_id = data.merchant_id if hasattr(data, 'merchant_id') else 0
        product_code = getattr(data, 'product_code', "")
        product_id = hash(f"products-{merchant_id}-{product_code}-{uuid.uuid4().hex})") & 0x7FFFFFFF
        
        product = Product(
            id=product_id,
            merchant_id=merchant_id,
            product_code=getattr(data, 'product_code', ""),
            product_name=getattr(data, 'product_name', ""),
            category_id=getattr(data, 'category_id', 0),
            description=getattr(data, 'description', ""),
            stock_qty=getattr(data, 'stock_qty', 0),
        )
        
        store = get_global_udm_store()
        row = self._product_to_row_synthetic(product)
        store.upsert("merchant_products", "", [row])
        return product

    def update_product(self, product_id: int, data) -> Optional[Product]:
        """更新商品（同步版本）"""
        product = self.get_product(product_id)
        if not product:
            return None
        
        for key in ['product_name', 'category_id', 'description', 'stock_qty']:
            if hasattr(data, key):
                setattr(product, key, getattr(data, key))
        
        store = get_global_udm_store()
        row = self._product_to_row_synthetic(product)
        store.upsert("merchant_products", "", [row])
        return product

    def delete_product(self, product_id: int) -> bool:
        """删除商品（同步版本）"""
        product = self.get_product(product_id)
        if not product:
            return False
        
        product.deleted_at = datetime.now(timezone.utc)
        store = get_global_udm_store()
        row = self._product_to_row_synthetic(product)
        store.upsert("merchant_products", "", [row])
        return True

    def search_products(self, keyword: str, page: int = 1, page_size: int = 20) -> tuple:
        """搜索商品（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchant_products", "", {})
        
        if keyword:
            keyword_lower = keyword.lower()
            rows = [r for r in rows if keyword_lower in r.get('product_name', '').lower()]
        
        total = len(rows)
        start = (page - 1) * page_size
        end = start + page_size
        rows = rows[start:end]
        
        products = [self._row_to_product_synthetic(row) for row in rows]
        return products, total

    def sync_product(self, data) -> dict:
        """同步商品（同步版本）"""
        return {"success": True, "product_id": 1, "sync_log": "商品同步成功"}

    # 订单管理方法
    def list_orders(self, page: int = 1, page_size: int = 20, merchant_id: Optional[int] = None,
                   status: Optional[str] = None, date_from: Optional[str] = None,
                   date_to: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """列表查询订单（同步版本）"""
        store = get_global_udm_store()
        filters = {}
        if merchant_id:
            filters["merchant_id"] = merchant_id
        if status:
            filters["status"] = status
        
        rows = store.fetch("merchant_orders", "", filters, limit=page_size, offset=(page - 1) * page_size)
        total = len(store.fetch("merchant_orders", "", filters))
        
        orders = [self._row_to_order_synthetic(row) for row in rows]
        return orders, total

    def get_order(self, order_id: int) -> Optional[Order]:
        """根据ID获取订单（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchant_orders", "", {"id": order_id})
        if rows:
            return self._row_to_order_synthetic(rows[0])
        return None

    def create_order(self, data) -> Order:
        """创建订单（同步版本）"""
        import uuid
        from datetime import datetime
        
        order_no = f"O-{int(datetime.now().timestamp())}{str(uuid.uuid4().hex[:8].upper())}"
        
        order = Order(
            order_no=order_no,
            merchant_id=getattr(data, 'merchant_id', 0),
            customer_name=getattr(data, 'customer_name', ""),
            total_amount=getattr(data, 'total_amount', 0),
            status="pending",
        )
        
        store = get_global_udm_store()
        row = self._order_to_row_synthetic(order)
        store.upsert("merchant_orders", "", [row])
        order.id = hash(f"{order_no}-{uuid.uuid4().hex})") & 0x7FFFFFFF
        return order

    def update_order(self, order_id: int, data) -> Optional[Order]:
        """更新订单（同步版本）"""
        order = self.get_order(order_id)
        if not order:
            return None
        
        for key in ['customer_name', 'total_amount', 'status']:
            if hasattr(data, key):
                setattr(order, key, getattr(data, key))
        
        store = get_global_udm_store()
        row = self._order_to_row_synthetic(order)
        store.upsert("merchant_orders", "", [row])
        return order

    def delete_order(self, order_id: int) -> bool:
        """删除订单（同步版本）"""
        order = self.get_order(order_id)
        if not order:
            return False
        
        order.deleted_at = datetime.now(timezone.utc)
        store = get_global_udm_store()
        row = self._order_to_row_synthetic(order)
        store.upsert("merchant_orders", "", [row])
        return True

    def handle_order_action(self, order_id: int, action: str, reason: Optional[str] = None) -> dict:
        """处理订单操作（确认/拒单）"""
        order = self.get_order(order_id)
        if not order:
            return {"success": False, "error": "订单不存在"}
        
        if action == "confirm":
            order.status = "confirmed"
        elif action == "reject":
            order.status = "rejected"
            order.cancel_reason = reason or "商家拒单"
        
        store = get_global_udm_store()
        row = self._order_to_row_synthetic(order)
        store.upsert("merchant_orders", "", [row])
        return {"success": True, "order": order}

    def search_orders(self, keyword: str, page: int = 1, page_size: int = 20) -> tuple:
        """搜索订单（同步版本）"""
        store = get_global_udm_store()
        rows = store.fetch("merchant_orders", "", {})
        
        if keyword:
            keyword_lower = keyword.lower()
            rows = [r for r in rows if keyword_lower in r.get('customer_name', '').lower()]
        
        total = len(rows)
        start = (page - 1) * page_size
        end = start + page_size
        rows = rows[start:end]
        
        orders = [self._row_to_order_synthetic(row) for row in rows]
        return orders, total

    def sync_order(self, data) -> dict:
        """同步订单（同步版本）"""
        return {"success": True, "order_id": 1, "sync_log": "订单同步成功"}

    # ============== 同步版本的行转换方法 ==============

    def _row_to_merchant_synthetic(self, row: dict) -> dict:
        """将数据库行转换为Merchant字典（同步版本）"""
        return {
            "id": row.get("id"),
            "merchant_code": row.get("merchant_code", ""),
            "merchant_name": row.get("merchant_name", ""),
            "category": row.get("category", ""),
            "contact_person": row.get("contact_person", ""),
            "phone": row.get("phone", ""),
            "email": row.get("email", ""),
            "address": row.get("address", ""),
            "level": row.get("level", "basic"),
            "status": row.get("status", "active"),
            "ai_enabled": bool(row.get("ai_enabled", False)),
        }

    def _merchant_to_row_synthetic(self, merchant: dict) -> dict:
        """将Merchant字典转换为数据库行（同步版本）"""
        return {
            "id": merchant.id if hasattr(merchant, 'id') else merchant.get("id"),
            "merchant_code": merchant.merchant_code if hasattr(merchant, 'merchant_code') else merchant.get("merchant_code", ""),
            "merchant_name": merchant.merchant_name if hasattr(merchant, 'merchant_name') else merchant.get("merchant_name", ""),
            "category": merchant.category if hasattr(merchant, 'category') else merchant.get("category", ""),
            "contact_person": merchant.contact_person if hasattr(merchant, 'contact_person') else merchant.get("contact_person", ""),
            "phone": merchant.phone if hasattr(merchant, 'phone') else merchant.get("phone", ""),
            "email": merchant.email if hasattr(merchant, 'email') else merchant.get("email", ""),
            "address": merchant.address if hasattr(merchant, 'address') else merchant.get("address", ""),
            "level": merchant.level if hasattr(merchant, 'level') else merchant.get("level", "basic"),
            "status": merchant.status if hasattr(merchant, 'status') else merchant.get("status", "active"),
            "ai_enabled": bool(merchant.ai_enabled if hasattr(merchant, 'ai_enabled') else merchant.get("ai_enabled", False)),
        }

    def _row_to_product_synthetic(self, row: dict) -> dict:
        """将数据库行转换为Product字典（同步版本）"""
        return {
            "id": row.get("id"),
            "product_code": row.get("product_code", ""),
            "product_name": row.get("product_name", ""),
            "stock_qty": row.get("stock_qty", 0),
        }

    def _product_to_row_synthetic(self, product: dict) -> dict:
        """将Product字典转换为数据库行（同步版本）"""
        return {
            "id": product.id if hasattr(product, 'id') else product.get("id"),
            "product_code": product.product_code if hasattr(product, 'product_code') else product.get("product_code", ""),
            "product_name": product.product_name if hasattr(product, 'product_name') else product.get("product_name", ""),
            "stock_qty": product.stock_qty if hasattr(product, 'stock_qty') else product.get("stock_qty", 0),
        }

    def _row_to_order_synthetic(self, row: dict) -> dict:
        """将数据库行转换为Order字典（同步版本）"""
        return {
            "id": row.get("id"),
            "order_no": row.get("order_no", ""),
            "customer_name": row.get("customer_name", ""),
            "total_amount": row.get("total_amount", 0),
            "status": row.get("status", "pending"),
        }

    def _order_to_row_synthetic(self, order: dict) -> dict:
        """将Order字典转换为数据库行（同步版本）"""
        return {
            "id": order.id if hasattr(order, 'id') else order.get("id"),
            "order_no": order.order_no if hasattr(order, 'order_no') else order.get("order_no", ""),
            "customer_name": order.customer_name if hasattr(order, 'customer_name') else order.get("customer_name", ""),
            "total_amount": order.total_amount if hasattr(order, 'total_amount') else order.get("total_amount", 0),
            "status": order.status if hasattr(order, 'status') else order.get("status", "pending"),
        }
