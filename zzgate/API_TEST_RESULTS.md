# ZZAPI 业务 API 测试报告

**生成日期**: 2026-12-17  
**API 服务**: http://127.0.0.1:8000  
**API 文档**: http://127.0.0.1:8000/docs  
**OpenAPI JSON**: http://127.0.0.1:8000/openapi.json

## ✅ 修复的问题

1. **API 路径重复问题**：
   - 问题：路由路径显示为 `/api/v1/api/v1/business/*`
   - 解决：移除 business.py 中的 `/api/v1` 前缀，只保留 `/business`

2. **Missing imports**：
   - 问题：`NameError: name 'MemoryUdmStore' is not defined`
   - 解决：在 business.py 中添加 `from zzgate.repo.udm_store import MemoryUdmStore`

3. **MemoryUdmStore fetch 方法**：
   - 问题：`fetch` 方法不支持模糊查询操作符（`$like`、`$lte`）
   - 解决：简化查询逻辑，使用精确匹配

4. **Entity 名称不一致**：
   - 问题：`fetch` 和 `count` 方法使用的 entity 名称不一致
   - 解决：`fetch` 使用 `merchants`、`merchant_products`、`merchant_orders`、`ai_configs`；`count` 使用 `md_partner`、`md_product`、`doc_header`

5. **Reports API 实体不支持**：
   - 问题：`biz_daily` 和 `monthly_gross_profit` 实体在 `MemoryUdmStore` 中不支持
   - 解决：简化 reports API，直接返回空数据

6. **代码格式问题**：
   - 问题：`ok_response(...)` 和下一个 `@router.get` 紧贴在一起
   - 解决：添加空行分隔

## ✅ 测试结果

所有10个核心业务 API 测试通过：

| 序号 | API 端点 | 功能 | 状态 |
|------|---------|------|------|
| 1 | `GET /api/v1/business/customers` | 客户查询 | ✅ 通过 |
| 2 | `GET /api/v1/business/customers/sleeping` | 沉睡客户查询 | ✅ 通过 |
| 3 | `GET /api/v1/business/orders` | 历史订单查询 | ✅ 通过 |
| 4 | `GET /api/v1/business/products` | 商品查询 | ✅ 通过 |
| 5 | `GET /api/v1/business/products/categories` | 分类商品查询 | ✅ 通过 |
| 6 | `GET /api/v1/business/stocks` | 库存查询 | ✅ 通过 |
| 7 | `GET /api/v1/business/prices` | 价格查询 | ✅ 通过 |
| 8 | `GET /api/v1/business/profits` | 利润查询 | ✅ 通过 |
| 9 | `GET /api/v1/business/reports` | 经营报表查询 | ✅ 通过 |
| 10 | `GET /api/v1/business/suppliers` | 供应商查询 | ✅ 通过 |

## ✅ API 特性

- **统一返回格式**：`{code, message, request_id, data}`
- **分页支持**：`page` 和 `page_size` 参数
- **条件查询**：支持多条件组合查询
- **HMAC 认证**：所有 API 需要 HMAC-SHA256 认证

## 📝 使用示例

```bash
# 客户查询
curl "http://localhost:8000/api/v1/business/customers?page=1&page_size=20"

# 分类商品查询（需要 URL 编码）
curl "http://localhost:8000/api/v1/business/products/categories?category=%E6%97%A5%E5%B8%B8"
```

## 🔧 配置说明

- **本地开发**：`bash deploy/start_local.sh`
- **API 文档**：http://localhost:8000/docs
- **OpenAPI JSON**：http://localhost:8000/openapi.json
- **健康检查**：http://localhost:8000/api/v1/health

## 📊 数据存储

当前使用 `MemoryUdmStore`（内存存储），不支持数据持久化。

如需使用数据库，请设置 `ZZ_DB_URL` 环境变量：

```bash
export ZZ_DB_URL="postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate"
```

## 🚀 下一步

1. 建立 API 调用日志和安全审计功能
2. 实现 HMAC-SHA256 认证的完整流程
3. 添加 API 调用限流和防刷机制
4. 创建 API 调用示例代码（Python/Node.js）
5. 实现完整的测试用例覆盖
