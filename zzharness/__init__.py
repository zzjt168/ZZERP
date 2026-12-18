"""ZZHarness — ZZERP AI 运行管理基础设施（模型无关、工具无关）。

ZZHarness 是 ZZERP 的常驻基础设施层，与 ZZCore（交易）、ZZWorld（经营）、
ZZMarketing（赚钱）并列：

    ZZHarness 管所有 AI 持续稳定地干活。

设计约束：
- 不依赖任何特定大模型（oMLX / llama.cpp / 云端 OpenAI 兼容端点都可以）
- 不依赖任何特定 AI 工具（Claude Code / OpenCode / Cursor / Codex / 本地 Qwen 统一接入）
- 优先使用操作系统成熟能力（macOS launchd、文件锁、HTTP 健康检查）
- 仅使用 Python 标准库，无第三方依赖

模块：
    config      路径与配置
    providers   模型/服务提供方注册表（可替换）
    health      真实健康检查
    watchdog    独立守护与自动恢复
    tasks       统一任务登记与状态机
    locks       跨进程互斥锁（单推理/单部署）
    workers     AI 会话/工作者登记与心跳
    guard       模型驻留守卫（单大模型）
    panel       运行状态面板（HTTP）
    service     launchd 服务安装/卸载/状态
    cli         统一命令行入口
"""
__version__ = "1.0.0"
