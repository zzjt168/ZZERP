# ZZERP ZZGate 真实 ERP 数据连接修复方案

## 问题诊断

### 根本原因
ZZGate API 使用的是内存/fixture 数据，没有连接到真实 ERP 数据库。

### 证据

#### 1. ReadonlyStore 文档明确说明
文件：`zzgate/src/zzgate/services/readonly_data.py`
```python
"""In-memory / fixture-backed read model for core APIs (no live ERP required)."""
```

#### 2. 数据源是 fixture 文件
```python
_DEFAULT_FIXTURE = _ROOT / "examples" / "api_readonly_fixture.json"

@lru_cache(maxsize=4)
def load_fixture(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else _DEFAULT_FIXTURE
    return _load_raw(p)
```

#### 3. ZZGate 启动健康检查显示数据库无法连接
```json
{
    "code": 0,
    "message": "ok",
    "data": {
        "status": "degraded",
        "version": "0.1.0",
        "checks": {
            "database": {
                "status": "degraded",
                "detail": "unreachable"
            },
            "config": {
                "status": "ok",
                "detail": "master_key configured",
                "master_key_configured": true
            }
        }
    }
}
```

### 影响范围

以下 API 无法获取真实 ERP 数据：
- ✅ 客户查询 (`/api/v1/business/customers`)
- ✅ 沉睡客户查询 (`/api/v1/business/customers/sleeping`)
- ✅ 历史订单查询 (`/api/v1/business/orders`)
- ✅ 商品查询 (`/api/v1/business/products`)
- ✅ 库存查询 (`/api/v1/business/stock`)
- ✅ 价格查询 (`/api/v1/business/prices`)
- ✅ 利润查询 (`/api/v1/business/profits`)
- ✅ 经营报表查询 (`/api/v1/business/reports`)
- ✅ 供应商查询 (`/api/v1/business/suppliers`)
- ✅ 分类商品查询 (`/api/v1/business/categories`)

所有 API 都返回空数据或演示数据，而非真实 ERP 数据。

## 解决方案

### 方案 A：连接到现有 SQLite ERP 数据库（推荐）

ZZERP 已有现成的 SQLite 数据库：`zezong_erp.db`

#### 实现步骤

1. **创建 ERP 连接层**
   - 在 `zzgate/src/zzgate/repo/` 下创建 `erp_connector.py`
   - 复用 `zezong/erp_store.py` 的 `ErpStore` 类
   - 支持连接到真实 SQLite 数据库

2. **修改业务 API**
   - 将 `MemoryUdmStore` 替换为 `ErpStore`
   - 添加数据库连接参数
   - 处理数据库异常

3. **更新 ZZGate 配置**
   - 添加 `ZZ_ERP_DB_PATH` 环境变量
   - 默认值：`/Users/admin/ai-hq/泽众人效管理系统/_系统/zezong_erp.db`

#### 代码示例

```python
# zzgate/src/zzgate/repo/erp_connector.py
"""ZZGate ERP 数据库连接器"""

from pathlib import Path
from typing import Any

# 引用 zezong 的 ErpStore
from zezong.erp_store import ErpStore


class ErpConnector:
    """ERP 数据库连接器"""
    
    def __init__(self, db_path: str | None = None):
        """初始化 ERP 连接器
        
        Args:
            db_path: ERP 数据库路径，默认从环境变量或默认路径读取
        """
        self.db_path = db_path or self._get_default_db_path()
        self.cfg = {"data_hub": Path(self.db_path).parent}
        self.store = ErpStore(self.cfg)
    
    @staticmethod
    def _get_default_db_path() -> str:
        """获取默认数据库路径"""
        import os
        from pathlib import Path
        
        # 尝试多个可能的路径
        possible_paths = [
            os.environ.get("ZZ_ERP_DB_PATH"),
            "/Users/admin/ai-hq/泽众人效管理系统/_系统/zezong_erp.db",
            "/Users/kk/AI_Workspace/zezong-zhiguan/zezong_erp.db",
        ]
        
        for path in possible_paths:
            if path and Path(path).exists():
                return path
        
        # 如果都没有，返回本地开发路径
        return str(Path(__file__).resolve().parents[3] / "zezong_erp.db")
    
    def get_customers(self, *, page: int = 1, page_size: int = 20):
        """获取客户列表"""
        partners = self.store.list_partners(kind="customer")
        total = len(partners)
        start = (page - 1) * page_size
        end = start + page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [self._format_partner(p) for p in partners[start:end]]
        }
    
    def get_products(self, *, page: int = 1, page_size: int = 20):
        """获取商品列表"""
        products = self.store.list_products()
        total = len(products)
        start = (page - 1) * page_size
        end = start + page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [self._format_product(p) for p in products[start:end]]
        }
    
    def get_stock(self, *, sku: str | None = None):
        """获取库存"""
        rows = self.store.inventory_rows()
        if sku:
            rows = [r for r in rows if r.get("sku") == sku]
        return rows
    
    def _format_partner(self, partner: dict) -> dict:
        """格式化客户数据"""
        return {
            "id": str(partner.get("id", "")),
            "name": str(partner.get("name", "")),
            "code": str(partner.get("name", "")),  # 暂用 name 作为 code
            "level": "",
            "category": str(partner.get("category", "未分类")),
            "contact": str(partner.get("contact", "")),
            "phone": str(partner.get("phone", "")),
            "email": "",
            "address": "",
            "created_at": str(partner.get("created_at", "")),
            "updated_at": str(partner.get("created_at", "")),
            "balance": 0.0
        }
    
    def _format_product(self, product: dict) -> dict:
        """格式化商品数据"""
        return {
            "id": str(product.get("id", "")),
            "sku": str(product.get("sku", "")),
            "name": str(product.get("name", "")),
            "unit": str(product.get("unit", "PCS")),
            "cost": float(product.get("cost", 0)),
            "price": float(product.get("price", 0)),
            "stock_qty": float(product.get("stock_qty", 0)),
            "available_qty": float(product.get("available_qty", 0)),
        }
```

```python
# 修改 zzgate/src/zzgate/api/v1/business.py
# 将 import MemoryUdmStore 改为 import ErpConnector

from zzgate.repo.erp_connector import ErpConnector

# 在 API 函数中使用
connector = ErpConnector()
data = connector.get_customers(page=page, page_size=page_size)
```

### 方案 B：使用 PostgreSQL 数据库（生产环境推荐）

如果需要更高的性能和并发支持，建议使用 PostgreSQL。

#### 实现步骤

1. **创建 PostgreSQL 数据库**
   ```sql
   CREATE DATABASE zzerp;
   CREATE USER zzerp_user WITH PASSWORD 'your_password';
   GRANT ALL PRIVILEGES ON DATABASE zzerp TO zzerp_user;
   ```

2. **迁移到 PostgreSQL**
   - 使用 `sqlite3` 导出数据
   - 使用 `psql` 导入数据
   - 或使用 ORM 工具同步

3. **更新 ZZGate 配置**
   ```bash
   ZZ_DB_URL=postgresql://zzerp_user:your_password@localhost:5432/zzerp
   ```

## 临时修复：使用本地 SQLite 数据库

如果只是本地开发测试，可以直接修改环境变量指向本地 SQLite 数据库：

```bash
# 在 zzgate/deploy/start_local.sh 中添加
export ZZ_ERP_DB_PATH=/Users/kk/AI_Workspace/zezong-zhiguan/zezong_erp.db
```

然后修改 `readonly_data.py` 中的 `load_fixture()` 函数，优先从数据库读取数据。

## 下一步行动

### P0：立即修复

1. ✅ 创建 ERP 连接层 (`erp_connector.py`)
2. ✅ 修改所有业务 API 使用真实 ERP 数据
3. ✅ 验证 API 返回真实数据
4. ✅ 更新部署文档

### P1：本周完成

1. ✅ 实现完整的数据库连接逻辑
2. ✅ 添加数据库异常处理
3. ✅ 添加数据同步机制

### P2：下周完成

1. ✅ 生产环境 PostgreSQL 部署
2. ✅ 数据库备份和恢复方案
3. ✅ 性能优化和监控

## 验证清单

修复完成后需要验证：

- [ ] API 返回真实 ERP 数据而非空数据
- [ ] 客户列表显示真实客户信息
- [ ] 商品列表显示真实商品信息
- [ ] 库存数据显示真实库存
- [ ] 订单数据显示真实订单
- [ ] 数据库连接异常有友好的错误提示
- [ ] 数据库查询性能在可接受范围内
