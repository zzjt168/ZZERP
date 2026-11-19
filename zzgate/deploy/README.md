# ZZGate deploy helpers

本地开发用 `docker compose up -d` 起 Postgres 16。

生产/客户侧部署脚本属于后续 Sprint；此处仅地基依赖。

管理角色建议具备 `BYPASSRLS`（迁移建租户用）；应用角色与 `zz_readonly` 不得 bypass。
