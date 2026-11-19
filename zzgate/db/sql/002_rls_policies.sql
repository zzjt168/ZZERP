-- ZZGate Sprint 1.2 · Row Level Security
-- 约定：会话执行 SET LOCAL app.tenant_id = '<uuid>';
-- 未设置或非法时，策略返回空集（跨租户查询应为空）

-- 辅助：安全读取当前租户（缺省返回 NULL，使 USING 失败）
CREATE OR REPLACE FUNCTION zz.current_tenant_id()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid;
$$;

COMMENT ON FUNCTION zz.current_tenant_id() IS
    '从 session GUCs 读取 app.tenant_id；未设置则 NULL，RLS 拒绝跨租户行';

GRANT EXECUTE ON FUNCTION zz.current_tenant_id() TO PUBLIC;

-- ---------------------------------------------------------------------------
-- 对含 tenant_id 的业务表启用 RLS + FORCE（表所有者亦受约束）
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'tenant',
        'tenant_secret',
        'md_product',
        'md_partner',
        'doc_header',
        'doc_line',
        'ar_ap_balance',
        'sync_log',
        'sync_dead_letter',
        'audit_log',
        'usage_daily'
    ]
    LOOP
        EXECUTE format('ALTER TABLE zz.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE zz.%I FORCE ROW LEVEL SECURITY', t);
    END LOOP;
END;
$$;

-- 先删后建，保证可重复执行
DO $$
DECLARE
    pol record;
BEGIN
    FOR pol IN
        SELECT policyname, tablename
        FROM pg_policies
        WHERE schemaname = 'zz'
          AND policyname LIKE 'tenant_isolation%'
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS %I ON zz.%I', pol.policyname, pol.tablename);
    END LOOP;
END;
$$;

-- tenant：仅可见本租户行（建租户需 BYPASSRLS 管理角色）
CREATE POLICY tenant_isolation ON zz.tenant
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

-- 通用：按 tenant_id 隔离
CREATE POLICY tenant_isolation ON zz.tenant_secret
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.md_product
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.md_partner
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.doc_header
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.doc_line
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.ar_ap_balance
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.sync_log
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.sync_dead_letter
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation ON zz.usage_daily
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

-- 审计：可读本租户；tenant_id IS NULL 的系统事件仅在显式 bypass 角色可见
CREATE POLICY tenant_isolation ON zz.audit_log
    FOR SELECT
    USING (tenant_id = zz.current_tenant_id());

CREATE POLICY tenant_isolation_insert ON zz.audit_log
    FOR INSERT
    WITH CHECK (
        tenant_id IS NULL
        OR tenant_id = zz.current_tenant_id()
    );
