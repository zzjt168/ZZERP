# AI 环境健康中心实施计划 v2

> **版本**: v2.0  \n> **创建日期**: 2026-12-16  \n> **项目**: ZZERP AI 总管 - AI 环境健康中心

---

## 📋 概述

在 ZZERP AI 总管中集成 AI 环境健康中心，实现对 Claude Code、ChatGPT、Codex、Cursor、OpenCode 等 AI 工具的自动化体检、检测和修复。

---

## 🎯 目标

1. **自动化检测** - 每天自动执行环境体检
2. **安全修复** - 修复配置问题，保护账号安全
3. **异常通知** - 发现严重问题及时通知
4. **本地运行** - 不上传任何凭证信息

---

## 🏗️ 架构设计

```
ZZERP AI 总管
└── AI 环境健康中心 (AI Doctor)
    ├── 01 网络连通性检测
    ├── 02 DNS 与证书检测
    ├── 03 客户端完整性检测
    ├── 04 登录凭证冲突检测
    ├── 05 API 配置检测
    ├── 06 服务异常监控
    ├── 07 配置备份与修复
    ├── 08 修复结果复验
    └── 09 异常通知与报告
```

---

## 🛠️ 技术方案

### 方案 A：集成现有开源工具

| 工具 | 功能 | 优先级 | 风险 | GitHub |
|------|------|--------|------|--------|
| claude-md-doctor | CLAUDE.md/AGENTS.md 检查 | P0 | 低 | [agent-clinic](https://github.com/agent-clinic/claude-md-doctor) |
| claude-plugin-doctor | 缓存层诊断 | P1 | 中 | [yaniv-golan](https://github.com/yaniv-golan/claude-plugin-doctor) |
| claude-doctor-skill | 46项自动检查 | P1 | 低 | [SomeStay07](https://github.com/SomeStay07/claude-doctor-skill) |
| claude-doctor | 行为模式分析 | P2 | 中 | [MylesMCook](https://github.com/MylesMCook/claude-doctor) |

### 方案 B：自主开发健康中心

- 使用 Node.js + Electron 构建桌面应用
- 实现完整的检测、修复、报告功能
- 本地运行，不上传任何数据

---

## 📊 检测项目清单

### 网络检测
- [ ] 网络连接状态
- [ ] IPv4/IPv6 支持
- [ ] DNS 解析异常
- [ ] 代理配置异常
- [ ] GitHub 访问状态

### 客户端检测
- [ ] Claude Code 是否安装
- [ ] ChatGPT 桌面端是否安装
- [ ] Codex 是否安装
- [ ] Cursor 是否安装
- [ ] OpenCode 是否安装
- [ ] 客户端版本是否最新

### 配置检测
- [ ] API Key 配置
- [ ] 登录凭证冲突
- [ ] 非官方中转地址
- [ ] 配置文件损坏
- [ ] 缓存损坏

### 服务检测
- [ ] Claude API 是否可用
- [ ] OpenAI API 是否可用
- [ ] GitHub API 是否可用
- [ ] 本地模型服务（LM Studio、Qwen）

### 安全检测
- [ ] 账号安全状态
- [ ] 凭证泄露风险
- [ ] 地区合规性
- [ ] 登录异常

---

## 📅 执行计划

### 阶段 1：基础检测（1-2 天）
- [ ] 集成 claude-md-doctor 基础检测
- [ ] 实现网络连通性检测
- [ ] 实现客户端完整性检测

### 阶段 2：安全修复（2-3 天）
- [ ] 实现配置备份
- [ ] 实现缓存清理
- [ ] 实现安全修复

### 阶段 3：异常通知（1-2 天）
- [ ] 实现异常检测
- [ ] 实现通知系统
- [ ] 实现修复建议

### 阶段 4：接入 AI 总管（1 天）
- [ ] 接入 ZZERP AI 总管
- [ ] 实现每日自动体检
- [ ] 实现体检报告

---

## 🔐 安全原则

1. **本地运行** - 所有检测和修复在本地完成
2. **不上传数据** - 不上传任何账号凭证
3. **配置备份** - 修复前自动备份
4. **需要授权** - 涉及重要配置需要用户授权
5. **日志记录** - 所有操作记录日志

---

## 📈 推荐优先级

| 任务 | 优先级 | 预计时间 | 风险 | GitHub |
|------|--------|----------|------|--------|
| claude-md-doctor | P0 | 2小时 | 低 | [agent-clinic](https://github.com/agent-clinic/claude-md-doctor) |
| claude-doctor-skill | P1 | 4小时 | 低 | [SomeStay07](https://github.com/SomeStay07/claude-doctor-skill) |
| 网络连通性检测 | P2 | 2小时 | 低 | 自研 |
| 配置备份与修复 | P2 | 6小时 | 中 | 自研 |
| 接入 AI 总管 | P2 | 4小时 | 低 | 自研 |

**总预计时间**: 24 小时

---

## 💡 实施建议

### 推荐方案：分阶段实施

1. **P0 阶段** - 安装 claude-md-doctor
   - 下载并安装 claude-md-doctor
   - 验证基本检测功能
   - 熟悉检测报告格式

2. **P1 阶段** - 集成 claude-doctor-skill
   - 调用 claude-doctor-skill API
   - 实现自动化检测
   - 本地运行，不上传数据

3. **P2 阶段** - 自主开发健康中心
   - 基于 claude-md-doctor 的检测能力
   - 开发 ZZERP AI 总管插件
   - 实现每日自动体检

4. **P3 阶段** - 接入 AI 总管
   - 接入 ZZERP AI 总管
   - 实现统一监控
   - 实现异常通知

---

## ⚠️ 注意事项

1. **不建议直接使用某些工具的自动修复功能** - 可能影响现有系统配置
2. **所有工具需要本地运行** - 不上传任何账号凭证
3. **配置备份是必须的** - 修复前必须备份
4. **需要授权的修复** - 涉及重要配置需要用户授权
5. **无法保证防封** - OpenAI 官方明确说明不受支持地区的访问风险

---

## 📝 后续步骤

1. 安装 claude-md-doctor，熟悉基本功能
2. 集成 claude-doctor-skill 到 ZZERP AI 总管
3. 实现每日自动体检
4. 实现异常通知
5. 实现修复建议

---

## 🔗 相关链接

- [claude-md-doctor GitHub](https://github.com/agent-clinic/claude-md-doctor)
- [claude-doctor-skill GitHub](https://github.com/SomeStay07/claude-doctor-skill)
- [claude-plugin-doctor GitHub](https://github.com/yaniv-golan/claude-plugin-doctor)

---

## ✅ 本次整合目标

基于调研结果，建议采用 **claude-md-doctor** 作为基础检测工具，原因：

1. **稳定性高** - agent-clinic 组织维护，专门用于 CLAUDE.md/AGENTS.md 检查
2. **功能完整** - 包含 vitals（生命体征）、lab work（实验室）、diagnoses（诊断）、prescriptions（处方）、backtest（回测）五大功能
3. **本地运行** - 不上传任何数据到云端
4. **零依赖** - 无外部依赖，易于集成

**下一步行动**：
1. 安装 claude-md-doctor
2. 测试基本检测功能
3. 集成到 ZZERP AI 总管
4. 实现每日自动体检