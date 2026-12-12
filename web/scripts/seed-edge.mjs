// 往「本机后端」灌边界/大量数据，验证新版页面的容错与性能：
//   超长名称/备注、空客户、0 价、巨额、特殊字符（HTML/emoji）、负库存、几千行订单和商品。
// 只通过后端现有写接口落库；务必让后端指向一次性数据目录（config.json 的 data_hub 指到 /tmp），别对真实库运行。
// 用法：node scripts/seed-edge.mjs [--orders 2500] [--products 3000] [--base http://127.0.0.1:8765] [--user 陈犇]
const arg = (k, d) => {
  const i = process.argv.indexOf('--' + k);
  return i > 0 ? process.argv[i + 1] : d;
};
const base = arg('base', 'http://127.0.0.1:8765');
const user = arg('user', '陈犇');
const NORD = Number(arg('orders', 2500));
const NPRO = Number(arg('products', 3000));

async function call(path, body, token) {
  const r = await fetch(base + path, {
    method: body ? 'POST' : 'GET',
    headers: { 'content-type': 'application/json', ...(token ? { 'X-Zezong-Token': token } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  return r.json();
}
const { token: t } = await call('/api/login', { user, password: '' });
if (!t) throw new Error('登录失败');

async function pool(items, n, fn) {
  let i = 0;
  const workers = Array.from({ length: n }, async () => {
    while (i < items.length) await fn(items[i++]);
  });
  await Promise.all(workers);
}

// ── 商品：边界值
const longName = '超长商品名称'.repeat(40);
const edgeProducts = [
  { sku: 'EDGE-LONG', name: longName, unit: 'PCS', cost: 1, price: 2 },
  { sku: 'EDGE-ZERO', name: '零价商品（成本售价都是0）', unit: 'PCS', cost: 0, price: 0, barcode: '6900000009999' },
  { sku: 'EDGE-HTML', name: '<script>alert(1)</script><b>粗体</b> & "引号"', unit: 'PCS', cost: 1, price: 1.5 },
  { sku: 'EDGE-EMOJI', name: '表情商品 😀🚀 Ünïcödé 中文', unit: '个', cost: 1, price: 3 },
  { sku: 'EDGE-BIG', name: '巨额价格商品', unit: 'PCS', cost: 99999999.9999, price: 99999999.9999 },
  { sku: 'EDGE-NOUNIT', name: '无单位商品', unit: '', cost: 1, price: 1 },
  { sku: 'EDGE-NEG', name: '负库存商品', unit: 'PCS', cost: 1, price: 2 },
];
for (const p of edgeProducts) {
  const j = await call('/api/erp/products', p, t);
  if (!j.ok) console.log('商品', p.sku, j.error);
}
// 负库存：开其他出库单并强制过账（后端允许 force_negative_stock）
const neg = await call('/api/erp/docs', { type: 'other_out', partner: '', warehouse: '默认仓', lines: [{ sku: 'EDGE-NEG', product_name: '负库存商品', qty: 5, price: 2, unit: 'PCS', amount: 10 }] }, t);
if (neg.doc) {
  let r = await call('/api/erp/docs/confirm', { id: neg.doc.id, force_negative_stock: true, force_zero_amount: true }, t);
  console.log('负库存过账', r.ok ? 'ok' : r.error);
} else console.log('其他出库单', neg.error);

// ── 客户
const partners = ['超长客户名称'.repeat(30), '特殊字符<客户>&"co"', ...Array.from({ length: 60 }, (_, i) => `压测客户${String(i + 1).padStart(3, '0')}`)];
await pool(partners, 4, (name) => call('/api/erp/partners', { name, kind: 'customer' }, t));

// ── 大量商品
const bulk = Array.from({ length: NPRO }, (_, i) => {
  const n = String(i + 1).padStart(5, '0');
  return { sku: `BULK-${n}`, name: `压测商品 ${n} ${['端子', '胶壳', '排线', '电源线'][i % 4]}`, unit: 'PCS', cost: (i % 50) + 0.5, price: (i % 50) + 2.25, barcode: `69100${n}` };
});
console.time('商品');
await pool(bulk, 6, (p) => call('/api/erp/products', p, t));
console.timeEnd('商品');

// ── 边界订单
const ln = (sku, name, qty, price) => ({ sku, product_name: name, qty, price, unit: 'PCS', amount: Math.round(qty * price * 100) / 100 });
const edgeOrders = [
  { partner: ' ', doc_date: '2026-12-12', note: '空客户（后端落成空客户名）', lines: [ln('EDGE-ZERO', '零价商品', 1, 0)] },
  { partner: partners[0], doc_date: '2026-12-12', note: '超长备注'.repeat(300), lines: [ln('EDGE-LONG', longName, 1, 2)] },
  { partner: partners[1], doc_date: '2026-12-11', note: '<img src=x onerror=alert(1)>', lines: [ln('EDGE-HTML', '<script>x</script>', 3, 1.5)] },
  { partner: '压测客户001', doc_date: '2026-12-10', note: '巨额', lines: [ln('EDGE-BIG', '巨额价格商品', 1000000, 99999999.99)] },
  { partner: '压测客户002', doc_date: '2026-12-09', note: '小数量', lines: [ln('EDGE-EMOJI', '表情商品 😀', 0.0001, 3)] },
];
for (const o of edgeOrders) {
  const j = await call('/api/erp/docs', { type: 'so', warehouse: '默认仓', salesperson: user, ...o }, t);
  console.log('边界订单', j.doc ? j.doc.doc_no : j.error);
}

// ── 大量订单（日期铺在近 400 天；1/3 已过账）
const days = (d) => new Date(Date.UTC(2026, 11, 12) - d * 86400000).toISOString().slice(0, 10);
const orders = Array.from({ length: NORD }, (_, i) => i);
let created = 0;
console.time('订单');
await pool(orders, 4, async (i) => {
  const sku = `BULK-${String((i * 7) % NPRO + 1).padStart(5, '0')}`;
  const j = await call('/api/erp/docs', {
    type: 'so', partner: `压测客户${String((i % 60) + 1).padStart(3, '0')}`, warehouse: '默认仓', salesperson: user,
    doc_date: days(i % 400), note: i % 5 === 0 ? `压测备注 ${i}` : '',
    lines: [ln(sku, `压测商品 ${sku}`, (i % 9) + 1, (i % 40) + 1.5), ln('EDGE-ZERO', '零价商品', 1, 0)],
  }, t);
  if (j.doc) {
    created += 1;
    if (i % 3 === 0) await call('/api/erp/docs/confirm', { id: j.doc.id, force_zero_amount: true }, t);
  }
});
console.timeEnd('订单');
console.log(`完成：商品 ${NPRO}+${edgeProducts.length}，订单 ${created}+${edgeOrders.length}`);
