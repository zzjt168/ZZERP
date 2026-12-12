export function fmtMoney(n) {
  const num = Number(n);
  return (Number.isFinite(num) ? num : 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function sumNum(rows, key) {
  return (rows || []).reduce((s, r) => s + Number(r[key] || 0), 0);
}
