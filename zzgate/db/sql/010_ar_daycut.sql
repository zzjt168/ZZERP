-- ZZGate 必做包 J · 应收日切快照
-- 在 zz.ar_ap_balance 上标记冻结时刻与 freeze_run_id，支持按日回溯。
-- 可重复执行；旁路只读源 ERP，本表仅存网关侧快照。

ALTER TABLE zz.ar_ap_balance
    ADD COLUMN IF NOT EXISTS frozen_at TIMESTAMPTZ;

ALTER TABLE zz.ar_ap_balance
    ADD COLUMN IF NOT EXISTS freeze_run_id UUID;

CREATE INDEX IF NOT EXISTS ix_ar_ap_balance_freeze_run
    ON zz.ar_ap_balance (tenant_id, freeze_run_id)
    WHERE freeze_run_id IS NOT NULL;

COMMENT ON COLUMN zz.ar_ap_balance.frozen_at IS
    '日切冻结写入 UTC 时间；非空表示该 as_of_date 行为不可变日切快照';
COMMENT ON COLUMN zz.ar_ap_balance.freeze_run_id IS
    '同一次日切 run 的 UUID；便于审计回溯';

-- 日切 run 元数据（可选查询：某租户哪些日已冻结）
CREATE TABLE IF NOT EXISTS zz.ar_daycut_run (
    tenant_id       UUID NOT NULL REFERENCES zz.tenant(tenant_id),
    freeze_run_id   UUID NOT NULL DEFAULT gen_random_uuid(),
    as_of_date      DATE NOT NULL,
    frozen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    partner_count   INT NOT NULL DEFAULT 0,
    total_closing_fen NUMERIC(18, 0) NOT NULL DEFAULT 0,
    meta            JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (tenant_id, freeze_run_id),
    UNIQUE (tenant_id, as_of_date)
);

CREATE INDEX IF NOT EXISTS ix_ar_daycut_run_as_of
    ON zz.ar_daycut_run (tenant_id, as_of_date DESC);

COMMENT ON TABLE zz.ar_daycut_run IS
    '应收日切冻结登记：每租户每业务日一条；余额明细在 zz.ar_ap_balance';

ALTER TABLE zz.ar_daycut_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE zz.ar_daycut_run FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON zz.ar_daycut_run;
CREATE POLICY tenant_isolation ON zz.ar_daycut_run
    FOR ALL
    USING (tenant_id = zz.current_tenant_id())
    WITH CHECK (tenant_id = zz.current_tenant_id());
