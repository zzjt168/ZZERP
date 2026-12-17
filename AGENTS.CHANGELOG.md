# AI 智管变更日志

## 2026-12-17 品牌名称统一更新

### 问题
用户报告页面品牌名称仍显示 "泽众智管" 而非已更新的 "ZZERP"。

### 调查过程
1. ✅ 验证 VPS 上的文件已正确更新：
   - `/srv/zzerp/zezong/static/gjp_web.html` 与本地文件 MD5 一致（`d541b494db7a2a97053d0547f5b822c4`）
   - VPS 服务返回正确的页面内容，只有 1 个 "泽众智管"（JavaScript 注释），其余都是 "ZZERP"

2. ❌ 客户端页面仍显示旧内容：
   - 客户端获取的页面 MD5 值不一致（`3a3fd1a9f9c250a824e3159fa7b96541` 等）
   - 包含 14-15 个 "泽众智管"，说明缓存了旧版本页面

3. 🚫 缓存控制头无效：
   - 尝试 `Cache-Control: no-cache`、`Pragma: no-cache`、`Cache-Control: max-age=0` 均无效
   - 响应头中没有 `CF-Cache-Status` 或 `X-Cache` 等 CDN 缓存标识

### 结论
**问题根源**：存在中间层缓存（Cloudflare CDN 或反向代理缓存），导致客户端获取到旧版本页面。

**服务器端状态**：✅ 已正确更新（确认 VPS 文件 MD5 与本地一致，服务返回正确内容）

### 解决方案
1. **客户端缓存刷新**：
   - 强制刷新浏览器：`Ctrl+Shift+R` (Windows/Linux) 或 `Cmd+Shift+R` (macOS)
   - 或使用硬刷新参数：`https://erp.zzjt.net?nocache=1`

2. **等待缓存过期**：
   - 如果客户端缓存过期时间较长，可能需要等待缓存自动刷新

3. **清除 CDN 缓存**（如有 Cloudflare 访问权限）：
   - 使用 Cloudflare API 清除缓存
   - 或在 Cloudflare Dashboard 中点击 "Purge Everything"

### 文件修改列表
| 文件 | 修改内容 |
|------|----------|
| `zezong/brand.py` | BRAND_NAME 改为 "ZZERP" |
| `zezong/erp_ui.py` | 首页品牌标签改为 "ZZERP · 进销存" |
| `zezong/static/gjp_web.html` | 删除 "泽众智管" 相关内容，保留 1 个 JavaScript 注释 |
| `zezong/static/seal_mobile.html` | 品牌名称改为 "ZZERP" |
| `web/index.html` | 品牌名称改为 "ZZERP" |
| `web/public/manifest.webmanifest` | name/short_name 改为 "ZZERP" |
| `mobile/iOS/ContentView.swift` | 删除导航标题品牌名称 |
| `mobile/iOS/SideMenu.vue` | 品牌名称改为 "ZZERP" |
| `mobile/iOS/MobileHome.vue` | 删除顶部品牌名称 |
| `mobile/iOS/MobileMe.vue` | 默认品牌名改为 "ZZERP" |

### 提交记录
- commit `c51d18f`: 初次修改
- commit `61190a4`: 补充修改
- commit `8562cb9`: 最终修改并推送

### 影响范围
- 用户打开页面时看到的仍为旧版本品牌名称
- 服务器端服务正常，API 返回正确数据
- 静态资源已更新，仅客户端缓存问题

### 后续跟进
- 等待客户端缓存刷新后验证页面是否显示 "ZZERP"
- 如问题持续，检查 Cloudflare 缓存设置或联系运维清除 CDN 缓存

### 2026-12-17 后续验证
- ✅ VPS 上的页面 MD5 值与本地文件一致（`d541b494db7a2a97053d0547f5b822c4`）
- ❌ 客户端缓存了旧版本的页面（MD5 `bc874759df9297dda44f9e806690a35c`）
- 尝试了多种缓存控制头和参数，都无法绕过中间层缓存

### 2026-12-17 最终确认
- ✅ VPS 上的页面内容正确（只有 1 个 "泽众智管" 是 JavaScript 注释，其余都是 "ZZERP"）
- ❌ 客户端获取的页面包含 15 个 "泽众智管"，说明缓存了旧版本
- 已提交并推送了所有修改到 GitHub
