-- ZZGate Sprint 2.3 · 同步检查点 sync_state
-- 每租户每实体一条水位；可重复执行

CREATE TABLE IF NOT EXISTS zz.sync_state (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    entity          TEXT NOT NULL,
    watermark       TIMESTAMPTZ,
    last_sync_id    UUID REFERENCES zz.sync_log(sync_id),
    rows_upserted   INT NOT NULL DEFAULT 0,
    checkpoint      JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, entity)
);

CREATE INDEX IF NOT EXISTS ix_sync_state_updated
    ON zz.sync_state (tenant_id, updated_at DESC);

COMMENT ON TABLE zz.sync_state IS
    '增量同步检查点：watermark 为已处理水位；拉取时建议 −5 分钟重叠以保证幂等 upsert';

-- RLS（与 002 同约定：SET LOCAL app.tenant_id）
ALTER TABLE zz.sync_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.sync_state FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON zz.sync_state;
CREATE POLICY tenant_isolation ON zz.sync_state
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());
