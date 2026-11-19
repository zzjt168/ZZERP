-- ZZGate 必做包 I · 单据软删墓碑
-- 源端删除 → UDM deleted_at；列表/AI 视图默认过滤已删；旁路只读不写原 ERP

ALTER TABLE zz.doc_header
    ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

COMMENT ON COLUMN zz.doc_header.deleted_at IS
    '软删墓碑：源端删除后同步写入 UTC；NULL=有效';

CREATE INDEX IF NOT EXISTS ix_doc_header_tenant_deleted
    ON zz.doc_header (tenant_id, deleted_at)
    WHERE deleted_at IS NULL;

-- AI 日销售：排除已软删
CREATE OR REPLACE VIEW zz.v_ai_sales_daily AS
SELECT
    h.tenant_id,
    h.biz_date,
    COUNT(*)::INT AS doc_count,
    COALESCE(SUM(h.total_qty), 0)::NUMERIC(18, 4) AS qty_sum,
    COALESCE(SUM(h.total_amount_fen), 0)::NUMERIC(18, 0) AS sales_fen,
    COALESCE(SUM(h.tax_amount_fen), 0)::NUMERIC(18, 0) AS tax_fen
FROM zz.doc_header h
WHERE h.doc_type = 'sale_out'
  AND h.status = 'posted'
  AND h.deleted_at IS NULL
GROUP BY h.tenant_id, h.biz_date;

COMMENT ON VIEW zz.v_ai_sales_daily IS
    'AI 视图：按日落成销售（含税分）；排除 soft-deleted；强制经 RLS tenant_id';
