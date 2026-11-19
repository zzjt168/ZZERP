-- ZZGate 必做包 E · 预警与日报骨架
-- 库存安全线快照 + 低库存视图 + 经营日报落表（确定性汇总，无真实密钥）

-- ---------------------------------------------------------------------------
-- 库存快照（含安全线；金额成本分）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.stock_snapshot (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    snapshot_id     UUID NOT NULL DEFAULT gen_random_uuid(),
    product_id      UUID,
    sku_code        TEXT NOT NULL,
    warehouse_code  TEXT NOT NULL DEFAULT 'DEFAULT',
    qty_on_hand     NUMERIC(18, 4) NOT NULL DEFAULT 0,
    qty_available   NUMERIC(18, 4) NOT NULL DEFAULT 0,
    safety_qty      NUMERIC(18, 4) NOT NULL DEFAULT 0,
    unit_cost_fen   NUMERIC(18, 0) NOT NULL DEFAULT 0,
    as_of_ts        TIMESTAMPTZ NOT NULL DEFAULT now(),
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, snapshot_id),
    UNIQUE (tenant_id, sku_code, warehouse_code)
);

CREATE INDEX IF NOT EXISTS ix_stock_snapshot_low
    ON zz.stock_snapshot (tenant_id, sku_code)
    WHERE qty_on_hand < safety_qty;

COMMENT ON TABLE zz.stock_snapshot IS
    '库存快照含安全线；qty_on_hand < safety_qty 触发 stock.low';

-- ---------------------------------------------------------------------------
-- 经营日报落表（确定性 SQL 汇总结果；模型只写中文叙述）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS zz.rpt_daily (
    tenant_id           UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    report_date         DATE NOT NULL,
    sales_fen           NUMERIC(18, 0) NOT NULL DEFAULT 0,
    sales_doc_count     INT NOT NULL DEFAULT 0,
    sales_qty_sum       NUMERIC(18, 4) NOT NULL DEFAULT 0,
    ar_closing_fen      NUMERIC(18, 0) NOT NULL DEFAULT 0,
    ar_overdue_fen      NUMERIC(18, 0) NOT NULL DEFAULT 0,
    low_stock_count     INT NOT NULL DEFAULT 0,
    meta                JSONB NOT NULL DEFAULT '{}'::jsonb,
    generated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, report_date)
);

COMMENT ON TABLE zz.rpt_daily IS
    '经营日报确定性汇总（分）；推送钩子读此表 / 内存等价结构';

-- ---------------------------------------------------------------------------
-- AI / 只读视图：低于安全线库存
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW zz.v_ai_stock_low AS
SELECT
    s.tenant_id,
    s.sku_code,
    s.warehouse_code,
    s.qty_on_hand,
    s.qty_available,
    s.safety_qty,
    (s.safety_qty - s.qty_on_hand)::NUMERIC(18, 4) AS qty_short,
    s.unit_cost_fen,
    s.as_of_ts
FROM zz.stock_snapshot s
WHERE s.qty_on_hand < s.safety_qty;

COMMENT ON VIEW zz.v_ai_stock_low IS
    'AI 视图：库存低于安全线；供 stock.low 扫描与补货 Agent';

-- 经营日报确定性汇总 SQL 口径（应用层常量同源；此处为可审视图）
CREATE OR REPLACE VIEW zz.v_ai_biz_daily AS
SELECT
    d.tenant_id,
    d.biz_date AS report_date,
    COALESCE(SUM(d.doc_count), 0)::INT AS sales_doc_count,
    COALESCE(SUM(d.qty_sum), 0)::NUMERIC(18, 4) AS sales_qty_sum,
    COALESCE(SUM(d.sales_fen), 0)::NUMERIC(18, 0) AS sales_fen,
    COALESCE((
        SELECT SUM(a.closing_fen)
        FROM zz.v_ai_ar_top a
        WHERE a.tenant_id = d.tenant_id
          AND a.as_of_date = d.biz_date
    ), 0)::NUMERIC(18, 0) AS ar_closing_fen,
    COALESCE((
        SELECT SUM(a.overdue_fen)
        FROM zz.v_ai_ar_top a
        WHERE a.tenant_id = d.tenant_id
          AND a.as_of_date = d.biz_date
    ), 0)::NUMERIC(18, 0) AS ar_overdue_fen
FROM zz.v_ai_sales_daily d
GROUP BY d.tenant_id, d.biz_date;

COMMENT ON VIEW zz.v_ai_biz_daily IS
    '经营日报确定性汇总视图：销售额/单据/应收；推送前只读此口径';

GRANT SELECT ON zz.v_ai_stock_low TO zz_readonly;
GRANT SELECT ON zz.v_ai_biz_daily TO zz_readonly;

-- RLS
ALTER TABLE zz.stock_snapshot ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.stock_snapshot FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS stock_snapshot_tenant_isolation ON zz.stock_snapshot;
CREATE POLICY stock_snapshot_tenant_isolation ON zz.stock_snapshot
    USING (tenant_id::text = current_setting('app.tenant_id', true));

ALTER TABLE zz.rpt_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.rpt_daily FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rpt_daily_tenant_isolation ON zz.rpt_daily;
CREATE POLICY rpt_daily_tenant_isolation ON zz.rpt_daily
    USING (tenant_id::text = current_setting('app.tenant_id', true));
