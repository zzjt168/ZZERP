// 往「本机后端」灌一批演示数据（客户/商品/销售订单），用于云 VM / 新机器没有真实库时联调与截图。
// 只通过后端现有的写接口落库；务必让后端指向一个一次性数据目录（config.json 里 data_hub 指向 /tmp 下的空目录），
// 不要对真实库运行。用法：node scripts/seed-demo.mjs [http://127.0.0.1:8765] [登录名]
const base = process.argv[2] || 'http://127.0.0.1:8765';
const user = process.argv[3] || '陈犇';

async function call(path, body, token) {
  const r = await fetch(base + path, {
    method: body ? 'POST' : 'GET',
    headers: { 'content-type': 'application/json', ...(token ? { 'X-Zezong-Token': token } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  return r.json();
}

const login = await call('/api/login', { user, password: '' });
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const t = login.token;

for (const [name, contact, phone] of [
  ['深圳市宏达电子有限公司', '王经理', '13800000001'],
  ['东莞市联创五金厂', '李工', '13800000002'],
  ['演示客户（测试）', '张三', '13800000003'],
]) {
  await call('/api/erp/partners', { name, kind: 'customer', contact, phone }, t);
}

const products = [
  ['T-0001', '端子 2.54mm 公头', 'PCS', 0.35, 0.5, '6900000000011'],
  ['T-0002', '端子 2.54mm 母座', 'PCS', 0.4, 0.6, '6900000000028'],
  ['H-0003', '胶壳 4P 白色', 'PCS', 0.8, 1.2, '6900000000035'],
  ['W-0004', '排线 20P 30cm', 'PCS', 2.1, 3.5, '6900000000042'],
  ['W-0005', '电源线 1.5m', 'PCS', 5.5, 8.8, '6900000000059'],
];
for (const [sku, name, unit, cost, price, barcode] of products) {
  const j = await call('/api/erp/products', { sku, name, unit, cost, price, barcode }, t);
  if (!j.ok) console.log('商品', sku, j.error);
}

const mk = (partner, d, lines, note = '') =>
  call('/api/erp/docs', { type: 'so', partner, doc_date: d, warehouse: '默认仓', note, salesperson: user, lines }, t);
const ln = (sku, name, qty, price) => ({ sku, product_name: name, qty, price, unit: 'PCS', amount: Math.round(qty * price * 100) / 100 });

const a = await mk('深圳市宏达电子有限公司', '2026-12-10', [ln('T-0001', '端子 2.54mm 公头', 2000, 0.5), ln('H-0003', '胶壳 4P 白色', 500, 1.2)], '12月首批');
const b = await mk('东莞市联创五金厂', '2026-12-11', [ln('W-0004', '排线 20P 30cm', 100, 3.5)]);
const c = await mk('演示客户（测试）', '2026-12-12', [ln('W-0005', '电源线 1.5m', 30, 8.8)], '待确认');
if (a.doc) {
  const r = await call('/api/erp/docs/confirm', { id: a.doc.id }, t);
  console.log('过账', a.doc.doc_no, r.ok ? 'ok' : r.error);
}
console.log('已建', [a, b, c].map((x) => (x.doc ? x.doc.doc_no : x.error)).join(' / '));
