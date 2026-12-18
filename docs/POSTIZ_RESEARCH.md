# Postiz 研究笔记

> 创建日期：2026-12-17  \n> 版本：v0.1  \n> 状态：研究完成

## 一、项目概述

**Postiz** 是一个社交媒体管理平台，支持定时发布、自动化和分析。

**开源协议**：AGPL-3.0

**技术栈**：
- Pnpm workspaces (Monorepo)
- NextJS (React)
- NestJS
- Prisma (默认 PostgreSQL)
- Temporal
- Resend (email notifications)

## 二、支持的平台

### 国外平台（Postiz 原生支持）

| 平台 | 说明 |
|------|------|
| Instagram | ✅ |
| YouTube | ✅ |
| Dribbble | ✅ |
| Linkedin | ✅ |
| Reddit | ✅ |
| TikTok | ✅ |
| Facebook | ✅ |
| Pinterest | ✅ |
| Threads | ✅ |
| X (Twitter) | ✅ |
| Slack | ✅ |
| Discord | ✅ |
| Mastodon | ✅ |
| Bluesky | ✅ |

### 国内平台

国内平台（抖音、小红书、快手、B站、视频号、公众号）**不直接支持**，需要通过 AiToEarn 的 Relay 方式连接。

## 三、核心功能

### 3.1 定时发布

- Schedule all your social media posts (many AI features)
- 精确到秒的定时发布
- 重复发布
- 发布日历

### 3.2 内容生成

- AI Copilot（需要 OpenAI API key）
- AI images（需要 OpenAI API key）
- AI videos（需要视频提供商 key）

### 3.3 数据分析

- 完整的 analytics
- 需要自建 app credentials with analytics scopes

### 3.4 协作功能

- 邀请团队成员
- 评论和讨论
- 内容交换

### 3.5 自动化

- Perfect for automation (API) with platforms like N8N, Make.com, Zapier, etc.
- 公共 API
- Webhooks

## 四、部署方式

### 4.1 Postiz Cloud（托管服务）

| 特性 | 描述 |
|------|------|
| 成本 | 订阅制，7天免费试用 |
| 设置时间 | 几分钟 |
| 数据托管 | Postiz 托管 |
| 开发者应用 | 预批准 |
| 发布限制 | 按计划限制 |
| 团队成员 | 按计划限制 |

### 4.2 Postiz Open-source（自托管）

| 特性 | 描述 |
|------|------|
| 成本 | 永久免费，只支付基础设施费用 |
| 设置时间 | 使用 Docker / Coolify / Railway / VPS |
| 数据托管 | 自己的服务器 |
| 开发者应用 | 需要自己创建并审核 |
| 发布限制 | 无限制 |
| 团队成员 | 无限制 |

## 五、集成方式

### 5.1 API 集成

- Public API
- Webhooks

### 5.2 第三方平台集成

- N8N
- Make.com
- Zapier

### 5.3 AI Agent 集成

- ChatGPT
- Claude
- Claude Code
- Codex
- OpenClaw（开源版）
- Cursor
- Hermes Agent
- Grok Bot
- Grok Build
- Muse
- Perplexity Computer
- Nanoclaw
- Paperclip
- MCP Server
- AI Agents CLI

### 5.4 MCP Server

Postiz 提供开源版 MCP endpoint，需要自建实例。

## 六、研究结论

### 6.1 优势

- ✅ 完全开源（AGPL-3.0）
- ✅ 支持 14+ 个国外平台
- ✅ 提供完整的 API
- ✅ 支持 AI Copilot
- ✅ 支持自动化集成
- ✅ 提供 MCP Server

### 6.2 局限

- ❌ 不支持国内平台（抖音、小红书等）
- ❌ 国内平台需要通过 AiToEarn Relay
- ❌ 数据分析需要自建 app credentials
- ❌ AI 功能需要提供自己的 API keys

### 6.3 集成建议

1. **Postiz 负责**：海外平台（TikTok、YouTube、Facebook、Instagram、LinkedIn）
2. **AiToEarn 负责**：国内平台（抖音、小红书、快手、B站、视频号、公众号）
3. **ZZMarketing 统一调度**：统一 API 接口，隐藏底层差异

## 七、下一步行动

1. ✅ Postiz 代码克隆完成
2. ⏭️ 验证 Postiz 本地部署
3. ⏭️ 验证 Postiz API 可用性
4. ⏭️ 验证海外平台连接
5. ⏭️ 实现 ZZMarketing 统一接口

## 八、参考文档

- [Postiz 官方网站](https://postiz.com/)
- [Postiz 文档](https://docs.postiz.com/)
- [Postiz 公共 API](https://docs.postiz.com/public-api)
- [Postiz MCP Server](https://docs.postiz.com/mcp)
