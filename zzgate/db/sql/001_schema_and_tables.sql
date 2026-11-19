-- ZZGate Sprint 1.1 · schema zz + 第四章核心表
-- 金额统一 NUMERIC，业务约定以「分」为最小单位（整数语义，NUMERIC(18,0)）
-- 时间字段 timestamptz，应用层按 UTC ISO8601 读写
-- 本脚本可重复执行（IF NOT EXISTS / 幂等保护）

CREATE SCHEMA IF NOT EXISTS zz;

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ---------------------------------------------------------------------------
-- 租户
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.tenant (
    tenant_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_code     TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'suspended', 'offboarded')),
    timezone        TEXT NOT NULL DEFAULT 'Asia/Shanghai',
    adapter_type    TEXT NOT NULL DEFAULT 'gjp'
                    CHECK (adapter_type IN ('gjp', 'zz_native', 'csv')),
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE zz.tenant IS '租户主数据；tenant_id 贯穿全部业务表';

-- ---------------------------------------------------------------------------
-- 租户密钥（密文入库；主密钥仅环境变量 ZZ_MASTER_KEY）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.tenant_secret (
    secret_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    secret_kind     TEXT NOT NULL
                    CHECK (secret_kind IN ('api_key', 'hmac', 'db_dsn', 'webhook')),
    ciphertext      BYTEA NOT NULL,
    key_version     INT NOT NULL DEFAULT 1,
    rotated_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, secret_kind, key_version)
);

CREATE INDEX IF NOT EXISTS ix_tenant_secret_tenant
    ON zz.tenant_secret (tenant_id);

-- ---------------------------------------------------------------------------
-- 商品主数据
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.md_product (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    product_id      UUID NOT NULL DEFAULT gen_random_uuid(),
    sku_code        TEXT NOT NULL,
    name            TEXT NOT NULL,
    barcode         TEXT,
    uom             TEXT NOT NULL DEFAULT 'pcs',
    category        TEXT,
    cost_method     TEXT NOT NULL DEFAULT 'moving_avg'
                    CHECK (cost_method IN ('moving_avg', 'fifo', 'manual')),
    unit_cost_fen   NUMERIC(18, 0) NOT NULL DEFAULT 0,
    list_price_fen  NUMERIC(18, 0) NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    source_ref      TEXT,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, product_id),
    UNIQUE (tenant_id, sku_code)
);

CREATE INDEX IF NOT EXISTS ix_md_product_barcode
    ON zz.md_product (tenant_id, barcode)
    WHERE barcode IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 往来单位（客户/供应商）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.md_partner (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    partner_id      UUID NOT NULL DEFAULT gen_random_uuid(),
    partner_code    TEXT NOT NULL,
    name            TEXT NOT NULL,
    partner_role    TEXT NOT NULL
                    CHECK (partner_role IN ('customer', 'supplier', 'both')),
    phone_masked    TEXT,
    credit_limit_fen NUMERIC(18, 0) NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    source_ref      TEXT,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, partner_id),
    UNIQUE (tenant_id, partner_code)
);

-- ---------------------------------------------------------------------------
-- 单据头（按 biz_date 月分区骨架）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.doc_header (
    tenant_id       UUID NOT NULL,
    doc_id          UUID NOT NULL DEFAULT gen_random_uuid(),
    doc_no          TEXT NOT NULL,
    doc_type        TEXT NOT NULL
                    CHECK (doc_type IN (
                        'sale_out', 'sale_return', 'purchase_in', 'purchase_return',
                        'transfer', 'adjust', 'other'
                    )),
    biz_date        DATE NOT NULL,
    partner_id      UUID,
    warehouse_id    UUID,
    status          TEXT NOT NULL DEFAULT 'posted'
                    CHECK (status IN ('draft', 'posted', 'void')),
    total_qty       NUMERIC(18, 4) NOT NULL DEFAULT 0,
    total_amount_fen NUMERIC(18, 0) NOT NULL DEFAULT 0,
    tax_amount_fen  NUMERIC(18, 0) NOT NULL DEFAULT 0,
    source_ref      TEXT,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, doc_id, biz_date),
    UNIQUE (tenant_id, doc_no, biz_date)
) PARTITION BY RANGE (biz_date);

-- 分区骨架：默认分区 + 近月示例分区（可按运维扩展）
CREATE TABLE IF NOT EXISTS zz.doc_header_default
    PARTITION OF zz.doc_header DEFAULT;

CREATE TABLE IF NOT EXISTS zz.doc_header_2026_11
    PARTITION OF zz.doc_header
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');

CREATE TABLE IF NOT EXISTS zz.doc_header_2026_12
    PARTITION OF zz.doc_header
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE TABLE IF NOT EXISTS zz.doc_header_2027_01
    PARTITION OF zz.doc_header
    FOR VALUES FROM ('2027-01-01') TO ('2027-02-01');

CREATE INDEX IF NOT EXISTS ix_doc_header_tenant_date
    ON zz.doc_header (tenant_id, biz_date);

CREATE INDEX IF NOT EXISTS ix_doc_header_partner
    ON zz.doc_header (tenant_id, partner_id);

-- ---------------------------------------------------------------------------
-- 单据行
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.doc_line (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    line_id         UUID NOT NULL DEFAULT gen_random_uuid(),
    doc_id          UUID NOT NULL,
    biz_date        DATE NOT NULL,
    line_no         INT NOT NULL,
    product_id      UUID,
    sku_code        TEXT,
    line_type       TEXT NOT NULL DEFAULT 'normal'
                    CHECK (line_type IN ('normal', 'gift', 'discount', 'other')),
    qty             NUMERIC(18, 4) NOT NULL DEFAULT 0,
    unit_price_fen  NUMERIC(18, 0) NOT NULL DEFAULT 0,
    amount_fen      NUMERIC(18, 0) NOT NULL DEFAULT 0,
    cost_fen        NUMERIC(18, 0) NOT NULL DEFAULT 0,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, line_id),
    UNIQUE (tenant_id, doc_id, line_no)
);

CREATE INDEX IF NOT EXISTS ix_doc_line_doc
    ON zz.doc_line (tenant_id, doc_id, biz_date);

-- ---------------------------------------------------------------------------
-- 应收应付余额快照
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.ar_ap_balance (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    balance_id      UUID NOT NULL DEFAULT gen_random_uuid(),
    partner_id      UUID NOT NULL,
    balance_side    TEXT NOT NULL CHECK (balance_side IN ('AR', 'AP')),
    as_of_date      DATE NOT NULL,
    opening_fen     NUMERIC(18, 0) NOT NULL DEFAULT 0,
    debit_fen       NUMERIC(18, 0) NOT NULL DEFAULT 0,
    credit_fen      NUMERIC(18, 0) NOT NULL DEFAULT 0,
    closing_fen     NUMERIC(18, 0) NOT NULL DEFAULT 0,
    overdue_fen     NUMERIC(18, 0) NOT NULL DEFAULT 0,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, balance_id),
    UNIQUE (tenant_id, partner_id, balance_side, as_of_date)
);

CREATE INDEX IF NOT EXISTS ix_ar_ap_balance_as_of
    ON zz.ar_ap_balance (tenant_id, as_of_date);

-- ---------------------------------------------------------------------------
-- 同步日志
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.sync_log (
    sync_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    adapter_type    TEXT NOT NULL,
    entity          TEXT NOT NULL,
    direction       TEXT NOT NULL DEFAULT 'pull'
                    CHECK (direction IN ('pull', 'calibrate')),
    status          TEXT NOT NULL
                    CHECK (status IN ('running', 'success', 'partial', 'failed')),
    rows_read       INT NOT NULL DEFAULT 0,
    rows_upserted   INT NOT NULL DEFAULT 0,
    watermark       TIMESTAMPTZ,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ,
    error_summary   TEXT,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS ix_sync_log_tenant_started
    ON zz.sync_log (tenant_id, started_at DESC);

-- ---------------------------------------------------------------------------
-- 同步死信（不阻塞主链路）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.sync_dead_letter (
    dlq_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    sync_id         UUID REFERENCES zz.sync_log(sync_id),
    entity          TEXT NOT NULL,
    source_ref      TEXT,
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_code      TEXT,
    error_message   TEXT NOT NULL,
    retry_count     INT NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'retried', 'discarded')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_sync_dead_letter_open
    ON zz.sync_dead_letter (tenant_id, status, created_at)
    WHERE status = 'open';

-- ---------------------------------------------------------------------------
-- 审计日志（只插不改）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.audit_log (
    audit_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID,
    event_type      TEXT NOT NULL
                    CONSTRAINT audit_log_event_type_check
                    CHECK (event_type IN (
                        'auth.ok', 'auth.fail', 'api.access', 'api.deny', 'api.call',
                        'sync.start', 'sync.end', 'sync.fail',
                        'ai.query', 'ai.alert', 'admin.change', 'secret.rotate'
                    )),
    actor           TEXT,
    request_id      TEXT,
    resource        TEXT,
    detail          JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_audit_log_tenant_created
    ON zz.audit_log (tenant_id, created_at DESC);

-- 审计表禁止 UPDATE/DELETE（由应用角色收紧；此处用触发器兜底）
CREATE OR REPLACE FUNCTION zz.forbid_audit_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'zz.audit_log is append-only';
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_log_no_update ON zz.audit_log;
CREATE TRIGGER trg_audit_log_no_update
    BEFORE UPDATE OR DELETE ON zz.audit_log
    FOR EACH ROW EXECUTE PROCEDURE zz.forbid_audit_mutation();

-- ---------------------------------------------------------------------------
-- 用量日统计（限流/计费）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.usage_daily (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    usage_date      DATE NOT NULL,
    api_calls       INT NOT NULL DEFAULT 0,
    sync_rows       INT NOT NULL DEFAULT 0,
    ai_queries      INT NOT NULL DEFAULT 0,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, usage_date)
);
