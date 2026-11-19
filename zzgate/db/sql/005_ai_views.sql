-- ZZGate Sprint 2.7 · AI 只读视图（第四章：视图即接口，仅 v_）
-- 【必须】手机号脱敏；AI / zz_readonly 只查视图，不直查底表业务明细（约定）

CREATE OR REPLACE FUNCTION zz.mask_phone(raw text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE
        WHEN raw IS NULL OR btrim(raw) = '' THEN NULL
        WHEN position('*' in raw) > 0 THEN raw
        WHEN length(regexp_replace(raw, '\D', '', 'g')) >= 7 THEN
            substr(regexp_replace(raw, '\D', '', 'g'), 1, 3)
            || '****'
            || right(regexp_replace(raw, '\D', '', 'g'), 4)
        ELSE left(raw, 1) || '***'
    END;
$$;

COMMENT ON FUNCTION zz.mask_phone(text) IS
    '手机号脱敏：保留前3后4；已含*则原样返回';

-- 日销售汇总（已出库含税口径：sale_out + posted）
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
GROUP BY h.tenant_id, h.biz_date;

COMMENT ON VIEW zz.v_ai_sales_daily IS
    'AI 视图：按日落成销售（含税分）；强制经 RLS tenant_id';

-- 应收 TOP（含脱敏手机号）
CREATE OR REPLACE VIEW zz.v_ai_ar_top AS
SELECT
    b.tenant_id,
    b.as_of_date,
    p.partner_code,
    p.name AS partner_name,
    zz.mask_phone(p.phone_masked) AS phone_masked,
    b.closing_fen,
    b.overdue_fen,
    b.debit_fen,
    b.credit_fen,
    RANK() OVER (
        PARTITION BY b.tenant_id, b.as_of_date
        ORDER BY b.closing_fen DESC, p.partner_code
    ) AS ar_rank
FROM zz.ar_ap_balance b
JOIN zz.md_partner p
  ON p.tenant_id = b.tenant_id
 AND p.partner_id = b.partner_id
WHERE b.balance_side = 'AR';

COMMENT ON VIEW zz.v_ai_ar_top IS
    'AI 视图：应收余额排名；phone_masked 经 zz.mask_phone 脱敏';

GRANT EXECUTE ON FUNCTION zz.mask_phone(text) TO zz_readonly;
GRANT SELECT ON zz.v_ai_sales_daily TO zz_readonly;
GRANT SELECT ON zz.v_ai_ar_top TO zz_readonly;
