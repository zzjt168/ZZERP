-- ZZGate 必做包 B · 运维闭环
-- 死信 status 增加 resolved；Webhook 投递表（可选持久化）
-- 本脚本可重复执行

-- ---------------------------------------------------------------------------
-- sync_dead_letter：允许 status=resolved（处理台「标记已解决」）
-- ---------------------------------------------------------------------------
ALTER TABLE zz.sync_dead_letter
    DROP CONSTRAINT IF EXISTS sync_dead_letter_status_check;

ALTER TABLE zz.sync_dead_letter
    ADD CONSTRAINT sync_dead_letter_status_check
    CHECK (status IN ('open', 'retried', 'discarded', 'resolved'));

COMMENT ON COLUMN zz.sync_dead_letter.status IS
    'open|retried|discarded|resolved；处理台 resolve → resolved，replay → retried';

-- ---------------------------------------------------------------------------
-- Webhook endpoint 登记（secret 走 tenant_secret.secret_kind=webhook，此处仅引用）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.webhook_endpoint (
    endpoint_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    url             TEXT NOT NULL,
    api_key_hint    TEXT NOT NULL DEFAULT '***',
    events          TEXT[] NOT NULL DEFAULT ARRAY[
                        'stock.low', 'ar.overdue', 'doc.created', 'sync.failed', 'ai.alert'
                    ],
    paused          BOOLEAN NOT NULL DEFAULT false,
    consecutive_failures INT NOT NULL DEFAULT 0,
    pause_reason    TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_webhook_endpoint_tenant
    ON zz.webhook_endpoint (tenant_id);

-- ---------------------------------------------------------------------------
-- Webhook 投递记录
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.webhook_delivery (
    delivery_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    endpoint_id     UUID NOT NULL REFERENCES zz.webhook_endpoint(endpoint_id),
    event           TEXT NOT NULL
                    CHECK (event IN (
                        'stock.low', 'ar.overdue', 'doc.created', 'sync.failed', 'ai.alert'
                    )),
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb,
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'success', 'failed', 'paused', 'dead')),
    attempt_count   INT NOT NULL DEFAULT 0,
    last_error      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_webhook_delivery_tenant_created
    ON zz.webhook_delivery (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS ix_webhook_delivery_status
    ON zz.webhook_delivery (tenant_id, status, created_at DESC);

-- ---------------------------------------------------------------------------
-- RLS（与 002 同口径：app.tenant_id）
-- ---------------------------------------------------------------------------
ALTER TABLE zz.webhook_endpoint ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.webhook_endpoint FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON zz.webhook_endpoint;
CREATE POLICY tenant_isolation ON zz.webhook_endpoint
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());

ALTER TABLE zz.webhook_delivery ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.webhook_delivery FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON zz.webhook_delivery;
CREATE POLICY tenant_isolation ON zz.webhook_delivery
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());
