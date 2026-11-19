-- ZZGate Sprint 1.2 · 只读角色 zz_readonly
-- 用途：AI NL2SQL / 报表只读路径；禁止写入任何 zz 业务表
-- 说明：
--   1. 连接后必须 SET app.tenant_id = '<uuid>'，否则 RLS 返回空集
--   2. 不授予 BYPASSRLS；不授予 INSERT/UPDATE/DELETE
--   3. 密码勿写入仓库；用环境变量或密钥库注入

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zz_readonly') THEN
        CREATE ROLE zz_readonly NOINHERIT LOGIN;
    END IF;
END;
$$;

-- 登录密码由运维设置，例如：
--   ALTER ROLE zz_readonly PASSWORD '***REDACTED***';
-- 切勿把真实密码提交到 git。

GRANT USAGE ON SCHEMA zz TO zz_readonly;

GRANT SELECT ON ALL TABLES IN SCHEMA zz TO zz_readonly;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA zz TO zz_readonly;

ALTER DEFAULT PRIVILEGES IN SCHEMA zz
    GRANT SELECT ON TABLES TO zz_readonly;

ALTER DEFAULT PRIVILEGES IN SCHEMA zz
    GRANT SELECT ON SEQUENCES TO zz_readonly;

-- 显式撤销写权限（防御性）
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA zz FROM zz_readonly;

COMMENT ON ROLE zz_readonly IS
    'ZZGate 只读角色：SELECT + RLS；会话须设置 app.tenant_id';
