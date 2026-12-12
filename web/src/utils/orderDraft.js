// 新建单据的本机草稿：开单中途登录掉线 / 刷新 / 切走，回来还能接着录。
// 只存在本机 localStorage（按 账号 + 单据类型 分开），不上服务器、不碰库；保存成功 / 放弃后清掉。
// 纯函数 + 薄薄一层存取，可 node --test。

export const DRAFT_PREFIX = 'zz:order-draft:';
/** 超过 7 天的草稿当过期，读取时丢弃 */
export const DRAFT_TTL_MS = 7 * 24 * 3600 * 1000;

export const draftKey = (user, kind) => `${DRAFT_PREFIX}${kind}:${user || '-'}`;

const num = (v) => (Number.isFinite(Number(v)) ? Number(v) : 0);
const str = (v) => (v == null ? '' : String(v));

/** 表单里值得留的字段（去掉 _opts / _loading 等界面临时状态） */
export function pickDraft(form) {
  return {
    partner: str(form.partner),
    docDate: str(form.docDate),
    salesperson: str(form.salesperson),
    warehouse: str(form.warehouse),
    warehouseTo: str(form.warehouseTo),
    remark: str(form.remark),
    lines: (form.lines || []).map((l) => ({
      productId: l.productId == null ? null : num(l.productId),
      sku: str(l.sku),
      name: str(l.name),
      unit: str(l.unit),
      qty: num(l.qty),
      price: num(l.price),
      discount: l.discount == null ? 1 : num(l.discount),
      isGift: !!l.isGift,
      note: str(l.note),
      boxQty: num(l.boxQty),
    })),
  };
}

/** 草稿有没有内容：选了客户 / 备注 / 任一行选了商品、填了数量或备注（只有默认日期、仓库不算） */
export function hasContent(d) {
  if (!d) return false;
  if (str(d.partner).trim() || str(d.remark).trim()) return true;
  return (d.lines || []).some((l) => str(l.sku) || num(l.qty) > 0 || str(l.note).trim());
}

export function encodeDraft(form, now = Date.now()) {
  const d = pickDraft(form);
  return hasContent(d) ? JSON.stringify({ v: 1, savedAt: now, form: d }) : '';
}

/** 解析并校验；坏数据 / 过期 / 没内容都返回 null */
export function decodeDraft(raw, now = Date.now()) {
  if (!raw) return null;
  let j;
  try {
    j = JSON.parse(raw);
  } catch (_) {
    return null;
  }
  if (!j || j.v !== 1 || !j.form || !Array.isArray(j.form.lines)) return null;
  const savedAt = num(j.savedAt);
  if (!savedAt || now - savedAt > DRAFT_TTL_MS) return null;
  if (!hasContent(j.form)) return null;
  return { savedAt, form: pickDraft(j.form) };
}

const store = () => {
  try {
    return globalThis.localStorage || null;
  } catch (_) {
    return null;
  }
};

/** 写草稿；没内容就顺手清掉旧的。返回是否写入 */
export function saveDraft(key, form) {
  const ls = store();
  if (!ls) return false;
  try {
    const raw = encodeDraft(form);
    if (!raw) {
      ls.removeItem(key);
      return false;
    }
    ls.setItem(key, raw);
    return true;
  } catch (_) {
    return false;
  }
}

export function loadDraft(key) {
  const ls = store();
  if (!ls) return null;
  try {
    const d = decodeDraft(ls.getItem(key));
    if (!d) ls.removeItem(key);
    return d;
  } catch (_) {
    return null;
  }
}

export function clearDraft(key) {
  const ls = store();
  try {
    if (ls) ls.removeItem(key);
  } catch (_) {
    /* 隐私模式 */
  }
}
