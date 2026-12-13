import test from 'node:test';
import assert from 'node:assert/strict';
import { AIC_TABS, SMART_BOARDS, buildAiCenter, filterSections } from './smart.js';

const sections = (key, data, tab) => SMART_BOARDS[key].build(data, tab).sections;
const byType = (list, type) => list.filter((s) => s.type === type);

test('SMART_BOARDS：路径 / 路由名 / 菜单 id 不重复，fetch 配置齐全', () => {
  const all = Object.values(SMART_BOARDS);
  assert.equal(new Set(all.map((b) => b.path)).size, all.length);
  assert.equal(new Set(all.map((b) => b.routeName)).size, all.length);
  assert.equal(new Set(all.map((b) => b.menuId)).size, all.length);
  for (const b of all) {
    const reqs = typeof b.fetch === 'function' ? b.fetch('board') : b.fetch;
    assert.ok(reqs.length >= 1 && reqs.every((r) => r.key && r.url.startsWith('/api/')), b.menuId);
  }
});

test('资金风控：灯色 / KPI / 六公司 / 建议', () => {
  const s = sections('smart_cash', {
    main: {
      light: 'green', light_zh: '绿·现金尚可', as_of: '2026-12-12', pay_date: '2027-01-07',
      kpis: [{ label: '健康灯', value: '绿' }], companies: [{ id: '润邦', full: '海南润邦', cash: '1', acceptance: '2', receivables: '3', payables: '4' }],
      advice: ['先收款'], hint: '手机只读',
    },
  });
  assert.equal(s[0].tone, 'green');
  assert.match(s[0].sub, /建议发薪日 2027-01-07/);
  assert.equal(byType(s, 'kpis')[0].items[0].label, '健康灯');
  assert.match(byType(s, 'list')[0].items[0].sub, /现金 1 · 承兑 2\n应收 3 · 应付 4/);
  assert.deepEqual(byType(s, 'notes')[0].items, ['先收款', '手机只读']);
});

test('各看板对空 / 脏数据不崩', () => {
  for (const k of Object.keys(SMART_BOARDS)) {
    if (k === 'smart_ai_center') continue;
    const reqs = SMART_BOARDS[k].fetch;
    const data = Object.fromEntries(reqs.map((r) => [r.key, null]));
    const m = SMART_BOARDS[k].build(data);
    assert.ok(Array.isArray(m.sections), k);
  }
  assert.ok(buildAiCenter({ main: null }).sections.length === 1);
});

test('人效薪酬 / 销售作战 / 经营参谋', () => {
  const p = sections('smart_payroll', { main: { kpis: [{ label: '销售毛利', value: '0' }], unreported_names: ['甲', '乙'], risk_top: [{ name: '丙', score: 60, risk: '高' }], notes: ['n1'], hint: 'h' } });
  assert.equal(byType(p, 'bullets')[0].items[0], '甲、乙');
  assert.equal(byType(p, 'list')[0].items[0].sub, '分 60 · 高');
  const s = sections('smart_sales', { main: { thesis: '三线\n分指挥', lines: [{ name: '端子', light: 'green', light_zh: '绿', owner: '李力', action: 'A', focus: 'F' }], zzjt: { rfqs: '3', orders: '1' }, top_gp: [{ name: 'X', gp: '9' }], reconcile: { summary: '差 1', date: 'd', line: 'l' } } });
  assert.equal(byType(s, 'banner')[0].text, '三线\n分指挥');
  assert.equal(byType(s, 'light').length, 2);
  assert.equal(byType(s, 'kpis')[0].title, '独立站（缓存）');
  const a = SMART_BOARDS.smart_advisor.build({ main: { traffic_lights: { red: 1, yellow: 8 }, report_coverage: { active_count: 4 }, pay_date: '2027-01-07', strategy: [{ level: '紧急', title: '先灭红灯', detail: 'd', owner: 'o' }, '纯文字'], must_decide_today: [{ severity: 'red', title: 't', reason: 'r', action: 'a', owner: 'o' }], cursor_brief: null, inbox: [] } });
  assert.equal(a.extras, 'advisor');
  assert.equal(byType(a.sections, 'kpis')[0].items[0].value, '1');
  assert.equal(byType(a.sections, 'bullets')[0].items[1], '纯文字');
  assert.match(byType(a.sections, 'bullets')[3].items[0].detail, /r → a/);
});

test('司令台：待办数 / 草稿 / 预警 / 利润 + 跳转按钮', () => {
  const s = sections('smart_command', { overview: { todos: { pending_review: 7, low_stock: 0 }, kpi: { profit: 1234.5 } }, todo: { pending_approve: 2 } });
  const kpis = byType(s, 'kpis')[0].items;
  assert.deepEqual(kpis.map((k) => k.value), ['2', '7', '0', '1,234.50']);
  assert.ok(byType(s, 'actions')[0].items.some((i) => i.to === 'smart_todo' && i.primary));
  assert.match(byType(s, 'bullets')[0].items[0], /2 条审批/);
});

test('组织人才：花名册 + 通讯录分页，搜索过滤只作用于当前页签', () => {
  const m = SMART_BOARDS.smart_org.build({
    ops: { rows: [{ name: '刘毅', dept: '销售部', roles: '主管' }, { name: '唐冲', dept: '生产部', roles: '经理' }] },
    contacts: { sections: [{ dept: '销售部', people: [{ name: '刘毅', roles: ['主管'], note: '' }, { name: '李蓉', roles: ['销售'], note: 'x' }] }] },
  });
  assert.deepEqual(m.tabs.map((t) => t.id), ['ops', 'book']);
  const ops = filterSections(m.sections, '', 'ops');
  assert.equal(ops.length, 1);
  assert.equal(ops[0].rows.length, 2);
  assert.equal(filterSections(m.sections, '唐', 'ops')[0].rows.length, 1);
  assert.equal(filterSections(m.sections, '李蓉', 'book')[0].items.length, 1);
  assert.equal(filterSections(m.sections, '不存在', 'book').length, 0);
});

test('消息：卡片 + 总数，同步失败多一条', () => {
  const ok = SMART_BOARDS.smart_msg.build({ overview: { todos: { pending_review: 7, notify_me: 1, open_orders: 5, overdue_partners: 0, today_outbound_cnt: 12 } }, sync: { sync_alert: null } });
  assert.equal(ok.sections[0].items.length, 5);
  assert.match(ok.sub, /共 13 条待关注/);
  const bad = SMART_BOARDS.smart_msg.build({ overview: { todos: {} }, sync: { sync_alert: { ok: false, title: '同步失败', message: '重登' } } });
  assert.equal(bad.sections[0].items[0].to, 'gjp_sync_passthru');
  assert.match(bad.sub, /同步/);
});

test('单据同步穿透：覆盖表可点进对应单据列表，缺明细标红', () => {
  const m = SMART_BOARDS.gjp_sync_passthru.build({ main: { summary: { total_bills: 83, with_lines: 82, cover_pct: 98.8, latest_sync: null }, session: { ok: false }, coverage: [{ kind: 'po', label: '进货订单(JHDD)', total: 3, with_lines: 2, empty: 1, cover_pct: 66.7, last_sync: null }, { kind: 'weird', label: '怪', total: 1, with_lines: 1, empty: 0, cover_pct: 100 }], writes_source_erp: false } });
  const table = byType(m.sections, 'table')[0];
  assert.equal(table.rows[0].to, 'po');
  assert.equal(table.rows[0].warn, true);
  assert.equal(table.rows[1].to, '');
  assert.equal(m.extras, 'absorb');
  assert.equal(byType(m.sections, 'kpis')[0].items[2].value, '98.8%');
});

test('AI 组织中枢：看板取 markdown，其余页签是 JSON 文本', () => {
  assert.equal(AIC_TABS[0].id, 'board');
  assert.equal(buildAiCenter({ main: { markdown: '# 看板', path: 'BOARD.md' } }, 'board').sections[0].text, '# 看板');
  const j = buildAiCenter({ main: { a: 1 } }, 'factory');
  assert.match(j.sections[0].text, /"a": 1/);
  assert.equal(j.sections[0].title, '工厂健康');
});
