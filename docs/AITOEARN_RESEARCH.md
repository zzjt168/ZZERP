# AiToEarn 研究笔记

> 创建日期：2026-12-17  
> 版本：v0.1  
> 状态：研究完成

## 一、项目概述

**AiToEarn** 是一个专为一人公司、创作者、品牌与企业设计的 AI 内容变现平台，帮助用户在全球主流平台上构建、分发并变现内容。

### 核心定位

- **Monetize**（内容变现）：通过 AI Agent 自动化，帮助创作者赚钱
- **Publish**（内容发布）：一键分发到 14+ 主流平台
- **Engage**（内容互动）：自动化互动运营
- **Create**（内容创作）：用 Agent 重构内容制作流程

## 二、技术研究

### 技术栈

| 组件 | 技术栈 | 说明 |
|------|--------|------|
| 前端 | Vue.js | Web 界面 |
| 后端 | Node.js | Express 框架 |
| 数据库 | MongoDB | 数据存储 |
| AI 能力 | 多模型支持 | Nano Banana、Grok、Veo、Seedance 等 |
| 部署 | Docker | Docker Compose 一键部署 |

### 支持平台

#### 国内平台

- 抖音（Douyin）
- 小红书（Xiaohongshu）
- 快手（Kuaishou）
- B站（Bilibili）
- 视频号（WeChat Video Channel）
- 公众号（WeChat Official Account）

#### 海外平台

- TikTok
- YouTube
- Facebook
- Instagram
- Threads
- X（Twitter）
- Pinterest
- LinkedIn

### MCP 支持

AiToEarn 提供完整的 MCP（Model Context Protocol）支持，兼容所有支持 MCP 协议的 AI 助手：

| 环境 | MCP 地址 | SSE 地址 |
|------|----------|----------|
| 中国版 | `https://aitoearn.cn/api/unified/mcp` | `https://aitoearn.cn/api/unified/sse` |
| 国际版 | `https://aitoearn.ai/api/unified/mcp` | `https://aitoearn.ai/api/unified/sse` |

### 核心能力

#### 1. 内容变现（Monetize）

- **CPS**（Cost Per Sale）：按成交额结算
- **CPE**（Cost Per Engagement）：按互动量结算
- **CPM**（Cost Per Mille）：按播放量结算

#### 2. 内容发布（Publish）

- 一键分发到 14+ 主流平台
- 统一日历排期
- 支持定时发布
- 支持矩阵发布

#### 3. 内容互动（Engage）

- 自动点赞、收藏、关注
- AI 智能回复评论
- 挖掘高转化信号
- 实时监测品牌讨论

#### 4. 内容创作（Create）

- 视频生成：自动调用 Grok/Veo/Seedance 等模型
- 图文生成：调用 Nano Banana 等顶级图片模型
- 批量创作：Agent 并行生成多条内容
- 视频剪辑：自动剪辑、翻译、字幕提取

## 三、部署验证

### 本地部署

AiToEarn 支持多种部署方式：

1. **网页版直接使用**（无需部署）
   - 中国用户：https://aitoearn.cn/
   - 国际用户：https://aitoearn.ai/

2. **MCP 集成**（无需部署）
   - Claude Desktop
   - Cursor
   - 其他支持 MCP 的 AI 助手

3. **Docker 一键部署**（本地私有化部署）
   ```bash
   git clone https://github.com/yikart/AiToEarn.git
   cd AiToEarn
   docker compose up -d
   ```

### 部署验证

- ✅ Docker Compose 部署支持
- ✅ OAuth 授权机制
- ✅ MCP 协议支持
- ✅ 多平台连接器
- ✅ Relay 机制（用于社交平台 OAuth 授权）

## 四、核心工具

### 媒体生成与编辑

- `generate_image`：生成图片
- `generate_video`：生成视频
- `enhance_video`：增强视频
- `asr_subtitles`：语音转字幕
- `extract_frames`：提取帧

### 社媒账号与发布

- `list_channel_platforms`：列出平台
- `list_channel_accounts`：列出账号
- `publish_channel_task_now`：立即发布
- `cancel_channel_publish_task`：取消发布

### 素材与草稿

- `list_drafts`：列出草稿
- `create_draft`：创建草稿
- `list_media`：列出素材
- `upload_wechat_article_image`：上传微信图文素材

### 任务广场与推广

- `create_promotion_task`：创建推广任务
- `list_market_tasks`：列出市场任务
- `accept_task`：接受任务
- `submit_task`：提交任务

## 五、集成策略

### ZZERP 集成方案

```
ZZMarketing 统一接口
├── AiToEarn (国内平台)
│   ├── 抖音
│   ├── 小红书
│   ├── 快手
│   ├── B站
│   ├── 视频号
│   └── 公众号
└── Postiz (海外平台)
    ├── Instagram
    ├── YouTube
    ├── Facebook
    ├── TikTok
    ├── LinkedIn
    └── 其他 9+ 平台
```

### 集成步骤

1. **安装 AiToEarn 插件**
   - 通过 MCP 连接 AiToEarn
   - 获取 API Key
   - 完成 OAuth 授权

2. **验证发布渠道**
   - 调用 `list_channel_platforms`
   - 验证账号绑定状态

3. **集成到 ZZMarketing**
   - 创建 ZZMarketing 服务
   - 实现统一接口
   - 隐藏底层平台差异

## 六、风险评估

| 风险 | 严重程度 | 应对措施 |
|------|----------|----------|
| API Key 泄露 | 高 | 使用环境变量，不存储在仓库 |
| OAuth 授权过期 | 中 | 定期刷新 Token |
| 平台限制 | 中 | 遵守各平台规则 |
| 网络问题 | 低 | 使用 Relay 代理 |

## 七、下一步行动

1. **立即执行**
   - ✅ 完成 AiToEarn 研究
   - ✅ 验证 Docker 部署可行性
   - ✅ 研究 MCP 接口
   - ⏭️ 实现 ZZMarketing 服务集成

2. **短期目标**
   - 实现 AiToEarn 服务集成
   - 实现统一营销接口
   - 连接 ZZERP 商品数据

3. **长期目标**
   - 支持所有国内外主流平台
   - 实现完整赚钱闭环
   - 验证 AI 投资回报率

## 八、参考链接

- AiToEarn 官网：https://aitoearn.ai/
- AiToEarn 文档：https://docs.aitoearn.ai/zh/home
- GitHub 仓库：https://github.com/yikart/AiToEarn
- 中文文档：https://docs.aitoearn.ai/zh/home
- MCP 文档：https://docs.aitoearn.ai/api-reference/post-api-ai-agent-mcp
- Docker 部署：https://docs.aitoearn.ai/zh/use/installer
