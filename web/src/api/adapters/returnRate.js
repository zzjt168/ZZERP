// 退换货率设置：纯函数适配层（无依赖，可 node --test）。
// 后端：`GET/POST /api/erp/settings/return_rate`（zezong/erp_api.py）：{ default_rate, warn_rate, note }，
// 写权限 erp.finance.write 或 erp.operators（没有时后端返回「无设置权限」）。
import { asObj, toNum as num, toStr as str } from '../../utils/safe.js';

export const RETURN_RATE_PAGE = { menuId: 'return_rate', path: '/sales/return-rate', routeName: 'ReturnRate', title: '退换货率设置' };
export const RETURN_RATE_WRITE_PERMS = ['erp.finance.write', 'erp.operators'];
export const RETURN_RATE_DEFAULTS = { defaultRate: 0, warnRate: 5, note: '' };

export function normalizeReturnRate(j) {
  const s = asObj(asObj(j).settings);
  return {
    defaultRate: s.default_rate == null ? RETURN_RATE_DEFAULTS.defaultRate : num(s.default_rate),
    warnRate: s.warn_rate == null ? RETURN_RATE_DEFAULTS.warnRate : num(s.warn_rate),
    note: str(s.note),
  };
}

/** 百分比 0 ~ 100，最多两位小数；返回 { ok, errors: { defaultRate, warnRate } } */
export function validateReturnRate(form) {
  const errors = { defaultRate: '', warnRate: '' };
  const chk = (v) => {
    if (v === null || v === undefined || v === '') return '请填写 0 ~ 100 之间的百分比';
    const n = Number(v);
    if (!Number.isFinite(n) || n < 0 || n > 100) return '百分比必须在 0 ~ 100 之间';
    return '';
  };
  errors.defaultRate = chk(form.defaultRate);
  errors.warnRate = chk(form.warnRate);
  return { ok: !errors.defaultRate && !errors.warnRate, errors };
}

export const toReturnRatePayload = (form) => ({
  default_rate: Math.round(num(form.defaultRate) * 100) / 100,
  warn_rate: Math.round(num(form.warnRate) * 100) / 100,
  note: str(form.note).trim(),
});
