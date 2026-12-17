(function () {
  const TOKEN_KEY = 'zezong_token';
  const USER_KEY = 'zezong_user';
  // 新版壳内嵌（iframe）：/?embed=1#open=<id>，见 openEmbedReq
  const IS_EMBED = /[?&]embed=1(?:&|$)/.test(location.search);
  let token = localStorage.getItem(TOKEN_KEY) || '';
  let user = localStorage.getItem(USER_KEY) || '';
  let menu = [];
  let rbac = { erp_permissions: [], erp_post_labels: [], erp_posts: [] };

  function hasErpPerm(p) {
    const list = (rbac && rbac.erp_permissions) || [];
    return list.indexOf(p) >= 0;
  }

  function isBossOwner() {
    if (rbac && rbac.is_ownership) return true;
    const posts = (rbac && rbac.erp_posts) || [];
    return posts.indexOf('owner') >= 0;
  }

  function hasOperatorsPerm() {
    if (rbac && rbac.can_operators) return true;
    return hasErpPerm('erp.operators');
  }

  const DOC_WRITE_PERM = {
    so: 'erp.sales.write', outbound: 'erp.sales.ship', sales_return: 'erp.sales.return',
    po: 'erp.purchase.write', inbound: 'erp.purchase.receive', purchase_return: 'erp.purchase.receive',
    receipt: 'erp.finance.write', payment: 'erp.finance.write', other_expense: 'erp.finance.write',
    other_income: 'erp.finance.write', voucher: 'erp.finance.write', transfer: 'erp.finance.write', acct_adjust: 'erp.finance.write',
    other_in: 'erp.inventory.write', other_out: 'erp.inventory.write',
    stock_transfer: 'erp.stock_moves.write', stock_adjust: 'erp.inventory.write', stock_check: 'erp.stocktake.write',
  };

  function canWriteDocType(dtype) {
    const need = DOC_WRITE_PERM[dtype];
    if (!need) return false;
    return hasErpPerm(need);
  }
  let sideOpen = true;
  let menuCache = [];
  let _companyLabel = '公司应用';
  let flyHoverTimer = null;
  let flyPinnedNavId = '';
  let period = 'month';  // 对齐管家婆首页默认「本月」
  let ovPeriod = 'month';
  let ovTrendMetric = 'profit';
  let ovArapSide = 'ar';
  let ovCache = null;
  let docsPeriod = 'yesterday';
  let hideKpiData = false;
  let partnerKind = 'customer';
  let partnerClassKind = 'customer';
  let partnerClassCanManage = true;
  let _pcDragId = '';
  let docsType = '';
  let docsStatus = '';
  let docsLabel = '全部单据';
  let docsAdvOpen = false;
  let docsTag = ''; // 业务标签：[调价]/[拆装]/[成本调整]/[分量盘点]
  let docsBizLabel = ''; // 开单标题覆盖（调价单/拆装单等）
  let docsRowsCache = [];
  let docsRowsOriginal = [];
  let partnerBalByName = {};
  let docsSort = { key: '', dir: '' }; // 三态：无 → asc → desc → 无
  let docsPage = 1;
  let docsPageSize = 50;
  let docsServerTotal = 0;
  let docsServerSumQty = 0;
  let docsServerSumAmt = 0;
  let docsServerPaged = true;
  let docsLastCheckedIndex = -1;
  let docsActiveRowIndex = -1;
  let docsScrollGuardUntil = 0;
  let docsScrollGuardBound = false;
  let docsSelectedIds = new Set();
  let openTabs = [{ key: 'home', title: '我的工作台' }];
  let activeTab = 'home';
  /** 多页签状态：docs:so / report:r_pl / partners:customer … 避免互相冲掉 */
  let tabCtx = {};
  const DOC_NEW_LABELS = {
    po: '进货订单', inbound: '进货单', so: '销售订单', outbound: '销售单',
    sales_return: '销售退货单', purchase_return: '进货退货单',
    receipt: '收款单', payment: '付款单', other_expense: '其他费用单', other_income: '其他收入单',
    voucher: '会计凭证', transfer: '账户转款单', acct_adjust: '账户调整单',
    other_in: '其他入库单', other_out: '其他出库单',
    stock_adjust: '库存调整单', stock_transfer: '移仓单', stock_check: '盘点单',
  };
  /** 当前商品分类筛选（勿用 id=goodsCat，会与 DOM 命名冲突） */
  let selectedGoodsCat = 'all';
  let selectedGoodsCatId = 0;
  let goodsPage = 1;
  let goodsPageSize = 50;
  let goodsTotal = 0;
  let goodsCatsCache = [];
  let reportMode = ''; // customer_recon | supplier_recon | sales_analysis | purchase_analysis | so_exec | po_exec
  let reportPeriod = 'month'; // 销售/进货分析独立期间（默认本月）
  let reportSaDim = 'partner'; // 销售分析默认按客户统计（对齐管家婆）
  let reportSaFilterText = '';
  let reportSaRankMetric = 'sales_amt'; // sales_amt | qty | gross_profit
  let reportSaPage = 1;
  let reportSaPageSize = 50;
  let reportSaDateRange = 'all'; // 销售分析日期快捷筛选（all/yesterday/today/this_week/this_month/this_quarter/this_year/custom）
  let stockDateRange = 'all'; // 库存查询日期快捷筛选
  let stockSelectedCat = 'all'; // 库存查询当前选中的分类（'all' 或分类名）
  let stockSelectedCatId = 0; // 库存查询当前选中的分类 ID
  let _reportSaRowsCache = [];
  let _reportSaTotalsCache = {};
  let _reportSaPaintTable = null;
  let reportBorrowed = false;
  let _reportLoadSeq = 0;

  function syncReportPeriodSeg() {
    const seg = $('reportPeriodSeg');
    if (!seg) return;
    seg.querySelectorAll('button[data-rp]').forEach((b) => {
      b.classList.toggle('on', b.dataset.rp === reportPeriod);
    });
  }

  function periodLabelZh(p) {
    return ({ all: '全部', today: '今日', yesterday: '昨日', week: '本周', month: '本月', quarter: '本季', year: '本年' })[p] || p;
  }

  /** 计算销售分析日期快捷筛选的起止日期，返回 {from:'YYYY-MM-DD', to:'YYYY-MM-DD'} 或 null（全部时间） */
  function getSaDateRange(range) {
    if (!range || range === 'all') return null;
    const now = new Date();
    const fmt = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    if (range === 'today') {
      const s = fmt(now);
      return { from: s, to: s };
    }
    if (range === 'yesterday') {
      const d = new Date(now); d.setDate(d.getDate() - 1);
      const s = fmt(d);
      return { from: s, to: s };
    }
    if (range === 'this_week') {
      const day = now.getDay();
      const monday = new Date(now); monday.setDate(now.getDate() - (day === 0 ? 6 : day - 1));
      const sunday = new Date(monday); sunday.setDate(monday.getDate() + 6);
      return { from: fmt(monday), to: fmt(sunday) };
    }
    if (range === 'this_month') {
      const first = new Date(now.getFullYear(), now.getMonth(), 1);
      return { from: fmt(first), to: fmt(now) };
    }
    if (range === 'this_quarter') {
      const q = Math.floor(now.getMonth() / 3);
      const first = new Date(now.getFullYear(), q * 3, 1);
      return { from: fmt(first), to: fmt(now) };
    }
    if (range === 'this_year') {
      const first = new Date(now.getFullYear(), 0, 1);
      return { from: fmt(first), to: fmt(now) };
    }
    return null; // custom 先兜底为全部，后续可扩展日期选择器
  }
  /** 计算库存查询日期快捷筛选的起止日期，返回 {from:'YYYY-MM-DD', to:'YYYY-MM-DD'} 或 null（全部时间） */
  function getStockDateRange(range) {
    if (!range || range === 'all') return null;
    const now = new Date();
    const fmt = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    if (range === 'today') { const s = fmt(now); return { from: s, to: s }; }
    if (range === 'yesterday') { const d = new Date(now); d.setDate(d.getDate() - 1); const s = fmt(d); return { from: s, to: s }; }
    if (range === 'this_week') {
      const day = now.getDay();
      const monday = new Date(now); monday.setDate(now.getDate() - (day === 0 ? 6 : day - 1));
      const sunday = new Date(monday); sunday.setDate(monday.getDate() + 6);
      return { from: fmt(monday), to: fmt(sunday) };
    }
    if (range === 'this_month') { const first = new Date(now.getFullYear(), now.getMonth(), 1); return { from: fmt(first), to: fmt(now) }; }
    if (range === 'this_quarter') { const q = Math.floor(now.getMonth() / 3); const first = new Date(now.getFullYear(), q * 3, 1); return { from: fmt(first), to: fmt(now) }; }
    if (range === 'this_year') { const first = new Date(now.getFullYear(), 0, 1); return { from: fmt(first), to: fmt(now) }; }
    return null;
  }
  let _soonLoadSeq = 0;
  let _archLoadSeq = 0;
  /** 登录 enterApp 世代：收尾勿强行回工作台，避免冲掉已点开的菜单 */
  let _enterGen = 0;
  let goodsEditDraft = null;
  let archiveKind = 'settle';
  let archiveCategory = 'all';
  let archiveCanManage = false;
  const ARCH_MENU = {
    a_settle: 'settle', a_expense: 'expense', a_income: 'income', a_acct: 'acct',
    a_wh: 'warehouse', a_logistics: 'logistics', a_addr: 'address',
  };
  const ARCH_TITLES = {
    settle: '结算账户', expense: '费用科目', income: '收入科目', acct: '会计科目',
    warehouse: '仓库档案', logistics: '物流商档案', address: '地址管理',
  };

  const $ = (id) => document.getElementById(id);
  const momText = (v) => {
    if (v == null || Number.isNaN(Number(v))) return '月环比 —';
    const n = Number(v);
    const sign = n > 0 ? '+' : '';
    return '月环比 ' + sign + n.toFixed(2) + '%';
  };
  // 带颜色箭头的趋势文本（HTML），用于首页 KPI 卡片
  const trendHtml = (label, v) => {
    if (v == null || Number.isNaN(Number(v))) return label + ' —';
    const n = Number(v);
    if (n === 0) return label + ' <span style="opacity:0.6">0.00%</span>';
    const dir = n > 0 ? 'up' : 'down';
    const arrow = n > 0 ? '&#9650;' : '&#9660;';
    const sign = n > 0 ? '+' : '';
    return label + ' <span class="trend--' + dir + '">' + arrow + ' ' + sign + n.toFixed(2) + '%</span>';
  };
  const pctPlain = (v) => {
    if (v == null || Number.isNaN(Number(v))) return '—';
    const n = Number(v);
    return (n > 0 ? '+' : '') + n.toFixed(2) + '%';
  };
  const momYoyPair = (mom, yoy) => `环比 ${pctPlain(mom)} &nbsp; 同比 ${pctPlain(yoy)}`;

  let qsCart = [];
  let qsProductCache = [];

  function toast(msg, kind) {
    let el = document.getElementById('toastHost');
    if (!el) {
      el = document.createElement('div');
      el.id = 'toastHost';
      el.className = 'toast-host';
      document.body.appendChild(el);
    }
    const t = document.createElement('div');
    t.className = 'toast ' + (kind || 'ok');
    t.textContent = msg;
    el.appendChild(t);
    setTimeout(() => t.remove(), 2800);
  }

  function renderQsCart() {
    const tb = $('qsCart').querySelector('tbody');
    tb.innerHTML = '';
    let total = 0;
    qsCart.forEach((ln, i) => {
      const amt = Number(ln.qty) * Number(ln.price);
      total += amt;
      const units = ln.units || [{ unit_name: ln.unit || 'PCS', rate: 1, is_base: 1 }];
      const unitOpts = buildUnitOptions(units, ln.unit);
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${ln.sku}</td><td>${ln.product_name}</td>
        <td><select class="qs-unit" data-i="${i}" style="min-width:64px">${unitOpts}</select></td>
        <td><input type="number" step="0.01" value="${ln.qty}" data-i="${i}" class="qs-qty" style="width:70px"/></td>
        <td>${money(ln.price)}</td><td>${money(amt)}</td>
        <td><button type="button" class="link-muted" data-del="${i}">删</button></td>`;
      tr.querySelector('[data-del]').onclick = () => { qsCart.splice(i, 1); renderQsCart(); };
      tr.querySelector('.qs-qty').onchange = (ev) => {
        qsCart[i].qty = Number(ev.target.value || 0);
        renderQsCart();
      };
      tr.querySelector('.qs-unit').onchange = (ev) => {
        qsCart[i].unit = ev.target.value || 'PCS';
      };
      tb.appendChild(tr);
    });
    $('qsTotal').textContent = money(total);
  }

  async function qsAddFromInput() {
    const q = ($('qsProduct').value || '').trim();
    const qty = Number($('qsQty').value || 1);
    if (!q || qty <= 0) { toast('请输入商品和数量', 'err'); return; }
    let hit = qsProductCache.find((p) => p.sku === q || p.name === q);
    if (!hit) {
      const j = await api('/api/erp/search?q=' + encodeURIComponent(q));
      const rows = j.products || [];
      hit = rows.find((p) => p.sku === q || p.name === q) || rows[0];
      qsProductCache = rows;
      const dl = $('qsProductList');
      dl.innerHTML = '';
      rows.forEach((p) => {
        const o = document.createElement('option');
        o.value = p.sku || p.name;
        o.label = (p.sku || '') + ' ' + (p.name || '');
        dl.appendChild(o);
      });
    }
    if (!hit) { toast('没找到商品', 'err'); return; }
    const sku = hit.sku || hit.name;
    let warehouse = hit.warehouse || '';
    if (!warehouse) {
      try {
        const inv = await api('/api/erp/inventory?q=' + encodeURIComponent(sku));
        const rows = (inv.rows || []).filter((r) => (r.sku || '') === sku || (r.name || '') === (hit.name || ''));
        rows.sort((a, b) => Number(b.stock_qty || b.qty || 0) - Number(a.stock_qty || a.qty || 0));
        if (rows[0]) warehouse = rows[0].warehouse || '默认仓';
      } catch (_) { /* ignore */ }
    }
    warehouse = warehouse || '默认仓';
    const baseUnit = hit.unit || '个';
    const units = hit.units && hit.units.length ? hit.units : [{ unit_name: baseUnit, rate: 1, is_base: 1 }];
    const kind = (window.__qsKind === 'po') ? 'po' : 'so';
    const unit = suggestBillUnit(hit, kind);
    const exist = qsCart.find((x) => x.sku === sku && x.warehouse === warehouse);
    if (exist) exist.qty = Number(exist.qty) + qty;
    else qsCart.push({
      sku,
      product_name: hit.name || hit.product_name || sku,
      qty,
      price: Number(hit.price || 0),
      warehouse,
      unit,
      units,
    });
    $('qsProduct').value = '';
    $('qsQty').value = '1';
    // 保留当前单位下拉选项，方便连续添加同类商品；不清空为只有 PCS
    if ($('qsUnit') && units && units.length) {
      $('qsUnit').innerHTML = buildUnitOptions(units, unit);
    }
    renderQsCart();
    toast('已加入 · ' + warehouse);
  }

  async function qsSubmit() {
    const kind = (window.__qsKind === 'po') ? 'po' : 'so';
    const partnerPh = kind === 'po' ? '未命名供应商' : '未命名客户';
    const partner = ($('qsPartner').value || '').trim() || partnerPh;
    if (!qsCart.length) { toast('购物车是空的', 'err'); return; }
    // 公司规矩：快速开单只出订单草稿，禁止在此直接出入库过账
    if (!canWriteDocType(kind)) {
      toast(kind === 'po' ? '无进货订单权限，请换采购账号' : '无销售订单权限，请换销售账号', 'err');
      return;
    }
    const whSet = [...new Set(qsCart.map((l) => l.warehouse || '默认仓'))];
    const warehouse = whSet[0] || '默认仓';
    const body = {
      type: kind,
      partner,
      warehouse,
      note: whSet.length > 1
        ? ('快速开单·按行分仓:' + whSet.join('/'))
        : (kind === 'po' ? '快速开单·待核对后转进货单' : '快速开单·待核对后转销售单'),
      lines: qsCart.map((l) => ({
        sku: l.sku,
        product_name: l.product_name,
        qty: Number(l.qty),
        price: Number(l.price),
        unit: l.unit || 'PCS',
        warehouse: l.warehouse || warehouse,
      })),
    };
    const j = await api('/api/erp/docs', { method: 'POST', body: JSON.stringify(body) });
    if (!j.ok) { toast(j.error || '开单失败', 'err'); return; }
    const doc = j.doc;
    const lab = kind === 'po' ? '进货订单草稿' : '销售订单草稿';
    toast(lab + '已存 ' + doc.doc_no + ' · 请到订单列表核对过账后再转单');
    qsCart = [];
    renderQsCart();
    openDocDetail(doc.id);
    refreshHome();
  }

  function syncQsKindUi() {
    const kind = (window.__qsKind === 'po') ? 'po' : 'so';
    document.querySelectorAll('#qsKindSeg button').forEach((b) => {
      b.classList.toggle('on', b.dataset.k === kind);
    });
    const inp = $('qsPartner');
    if (inp) inp.placeholder = kind === 'po' ? '供应商（可模糊）' : '客户（可模糊）';
    const btn = $('btnQsDraft');
    if (btn) btn.textContent = kind === 'po' ? '存进货订单草稿' : '存销售订单草稿';
  }


  /* ===== ZZ-107 helpers: 常用品 / 快捷筛选 / 同步条 / 应收 ===== */
  const FREQ_SKU_KEY = 'zz_dn_freq_skus_v1';
  function loadFreqSkus() {
    try {
      const raw = JSON.parse(localStorage.getItem(FREQ_SKU_KEY) || '[]');
      return Array.isArray(raw) ? raw : [];
    } catch (_) { return []; }
  }
  function saveFreqSkus(rows) {
    try { localStorage.setItem(FREQ_SKU_KEY, JSON.stringify((rows || []).slice(0, 24))); } catch (_) { /* ignore */ }
  }
  function bumpFreqSku(sku, name, price, unit) {
    const s = String(sku || '').trim();
    const n = String(name || '').trim();
    if (!s && !n) return;
    const rows = loadFreqSkus();
    const key = (s || n).toLowerCase();
    let hit = rows.find((r) => String(r.key || '').toLowerCase() === key);
    if (!hit) {
      hit = { key, sku: s, name: n, price: Number(price || 0), unit: unit || '个', n: 0 };
      rows.unshift(hit);
    }
    hit.n = Number(hit.n || 0) + 1;
    hit.sku = s || hit.sku;
    hit.name = n || hit.name;
    if (price != null && Number(price) > 0) hit.price = Number(price);
    if (unit) hit.unit = unit;
    rows.sort((a, b) => Number(b.n || 0) - Number(a.n || 0));
    saveFreqSkus(rows);
  }
  function renderDnFreqChips() {
    const wrap = $('dnFreqWrap');
    const box = $('dnFreqChips');
    if (!wrap || !box) return;
    const dtype = ($('dnTypeLab') && $('dnTypeLab').dataset.type) || '';
    const cashish = ['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(dtype);
    if (cashish) { wrap.hidden = true; return; }
    const rows = loadFreqSkus().slice(0, 10);
    if (!rows.length) { wrap.hidden = true; box.innerHTML = ''; return; }
    wrap.hidden = false;
    box.innerHTML = rows.map((r) => {
      const lab = (r.name || r.sku || '—').replace(/</g, '&lt;');
      const sku = String(r.sku || '').replace(/"/g, '&quot;');
      const name = String(r.name || '').replace(/"/g, '&quot;');
      return `<button type="button" class="dn-freq-chip" data-sku="${sku}" data-name="${name}" data-price="${Number(r.price || 0)}" data-unit="${String(r.unit || '个').replace(/"/g, '&quot;')}" title="点一下加入明细">${lab}<small>×${r.n || 1}</small></button>`;
    }).join('');
    box.onclick = (e) => {
      const b = e.target.closest('.dn-freq-chip');
      if (!b) return;
      dnAddLine({
        sku: b.dataset.sku || '',
        name: b.dataset.name || '',
        qty: 1,
        price: Number(b.dataset.price || 0),
        unit: b.dataset.unit || '个',
        warehouse: ($('dnWh') && $('dnWh').value) || '默认仓',
      });
      toast('已加入常用品');
    };
  }

  function syncDocsAuditChrome() {
    const draft = String(docsStatus || '') === 'draft';
    if ($('btnDocsOnePass')) $('btnDocsOnePass').style.display = draft ? '' : 'none';
    if ($('btnDocsOneReject')) $('btnDocsOneReject').style.display = draft ? '' : 'none';
  }

  function buildDraftAuditOpsHtml(r) {
    const id = r.id;
    return `<span class="doc-ops">
      <button type="button" class="link doc-pass" data-id="${id}">通过</button>
      <button type="button" class="link doc-reject" data-id="${id}">驳回</button>
      <button type="button" class="link doc-open" data-id="${id}">详情</button>
    </span>`;
  }

  async function batchAuditSelected(mode) {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选草稿', 'err'); return; }
    const drafts = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id)) && String(r.status || '') === 'draft');
    if (!drafts.length) { toast('勾选里没有草稿', 'err'); return; }
    const pass = mode === 'pass';
    if (!confirm(pass ? `一键通过 ${drafts.length} 张草稿？` : `一键驳回 ${drafts.length} 张草稿？`)) return;
    let ok = 0, fail = 0;
    for (let i = 0; i < drafts.length; i++) {
      const r = drafts[i];
      toast(`${pass ? '通过' : '驳回'}进度 ${i + 1}/${drafts.length}…`);
      try {
        if (pass) {
          const j = await confirmDocWithOsGates(r.id);
          if (!j || j.ok === false) fail += 1; else ok += 1;
        } else {
          const j = await api('/api/erp/docs/void', { method: 'POST', body: JSON.stringify({ id: r.id }) });
          if (!j || j.ok === false) fail += 1; else ok += 1;
        }
      } catch (_) { fail += 1; }
    }
    toast(fail ? `${pass ? '通过' : '驳回'}完成：成功 ${ok}，失败 ${fail}` : `已${pass ? '通过' : '驳回'} ${ok} 张`);
    loadDocs().catch(() => {});
    refreshHome().catch(() => {});
  }

  function applyDocsQuickFiltersToUrl(url) {
    let u = url;
    const partner = (($('docsQuickPartner') && $('docsQuickPartner').value) || '').trim();
    const onBtn = document.querySelector('#docsQuickDates button.on');
    const qk = (onBtn && onBtn.dataset.q) || 'all';
    if (qk && qk !== 'all') {
      applyAdvDateQuick('biz', qk, onBtn);
    } else if (qk === 'all' && onBtn) {
      // 快捷「全部」只清业务日期，不碰高级查询其它条件
      if ($('advBizD0')) $('advBizD0').value = '';
      if ($('advBizD1')) $('advBizD1').value = '';
    }
    const d0 = ($('advBizD0') && $('advBizD0').value) || '';
    const d1 = ($('advBizD1') && $('advBizD1').value) || '';
    if (d0 && !/[?&]d0=/.test(u)) u += '&d0=' + encodeURIComponent(d0);
    if (d1 && !/[?&]d1=/.test(u)) u += '&d1=' + encodeURIComponent(d1);
    if (partner) {
      if ($('advPartner')) $('advPartner').value = partner;
      if (!/[?&]partner=/.test(u)) u += '&partner=' + encodeURIComponent(partner);
    }
    return u;
  }

  async function refreshSyncHealthBanner() {
    const el = $('msSyncBanner');
    if (!el) return;
    try {
      const j = await api('/api/erp/gjp/sync_status').catch(() => null);
      if (!j || !j.ok) { el.hidden = true; return; }
      const cov = j.coverage || [];
      let latest = '';
      cov.forEach((r) => {
        const t = String(r.last_sync || '');
        if (t && t > latest) latest = t;
      });
      const sess = j.session || {};
      const alert = j.sync_alert || null;
      const sessOk = sess.ok !== false && !!sess.has_token;
      const sessExpired = !!sess.expired || sess.ok === false || !!(alert && alert.session_expired);
      let days = null;
      if (latest) {
        const t = Date.parse(latest.replace(' ', 'T'));
        if (!Number.isNaN(t)) days = Math.floor((Date.now() - t) / 86400000);
      }
      const stale = days == null || days >= 2;
      const hasAlert = !!(alert && alert.ok === false);
      if (!sessExpired && !stale && sessOk && !hasAlert) { el.hidden = true; el.innerHTML = ''; return; }
      el.hidden = false;
      el.classList.toggle('is-bad', !!(sessExpired || !sessOk || hasAlert || (days != null && days >= 5)));
      let msg = '';
      if (sessExpired || !sessOk) {
        msg = '同步登录已过期，复制同步暂时停了。请在电脑 Cursor 右侧浏览器重新登录后再同步。';
      } else if (hasAlert) {
        msg = String(alert.title || alert.message || '复制同步失败，请查看消息中心或同步健康。');
      } else if (days == null) {
        msg = '还没有复制同步水位记录，数据可能不完整。';
      } else {
        msg = `最近一次复制同步停在 ${latest.slice(0, 16)}（已 ${days} 天）。数字可能偏旧。`;
      }
      el.innerHTML = msg + ' <button type="button" id="btnMsSyncGo">看同步健康</button>';
      const b = $('btnMsSyncGo');
      if (b) b.onclick = () => {
        try { showGjpSyncStatus(); }
        catch (_) {
          const fd = document.querySelector('[data-essence="find-data"]');
          if (fd) fd.click();
        }
      };
    } catch (_) { el.hidden = true; }
  }

  async function refreshHomeArStrip() {
    const el = $('msArStrip');
    if (!el || !usePhoneShell()) return;
    try {
      const [bal, aging] = await Promise.all([
        api('/api/erp/partner-balances?kind=customer').catch(() => null),
        api('/api/erp/partner-aging?kind=customer').catch(() => null),
      ]);
      const rows = (bal && bal.rows) || [];
      let arSum = 0;
      rows.forEach((r) => { arSum += Number(r.balance != null ? r.balance : r.ar_balance || 0); });
      const overdueRows = ((aging && aging.rows) || []).filter((r) => Number(r.overdue_amt || r.overdue || 0) > 0);
      const overdueAmt = overdueRows.reduce((s, r) => s + Number(r.overdue_amt || r.overdue || 0), 0);
      const overdueN = (aging && aging.overdue_count != null) ? Number(aging.overdue_count) : overdueRows.length;
      el.hidden = false;
      el.innerHTML =
        `<button type="button" class="ms-ar-chip" data-go="ar"><span class="l">客户应收合计</span><span class="v">${money(arSum)}</span></button>`
        + `<button type="button" class="ms-ar-chip tone-rose" data-go="overdue"><span class="l">超期 ${overdueN} 户</span><span class="v">${money(overdueAmt)}</span></button>`;
      el.onclick = (e) => {
        const b = e.target.closest('[data-go]');
        if (!b) return;
        if (b.dataset.go === 'overdue') openItem({ id: 'overdue_arap', title: '超期应收应付查询', status: 'live' });
        else openItem({ id: 'overdue_arap', title: '客户应收', status: 'live' });
      };
      return { overdueN, arSum, overdueAmt };
    } catch (_) {
      el.hidden = true;
      return null;
    }
  }


  async function runGlobalSearch() {
    const q = ($('globalQ').value || '').trim();
    const box = $('globalHits');
    if (!q) { box.style.display = 'none'; return; }
    const j = await api('/api/erp/search?q=' + encodeURIComponent(q));
    const exact = j.exact_doc || ((j.docs || []).find((d) => String(d.doc_no || '').toLowerCase() === q.toLowerCase()));
    if (exact && exact.id) {
      box.style.display = 'none';
      openDocDetail(Number(exact.id)).catch((e) => toast(e.message || '打开失败', 'err'));
      return;
    }
    const bits = [];
    (j.docs || []).slice(0, 6).forEach((d) => {
      bits.push(`<button type="button" class="gh-item" data-kind="doc" data-id="${d.id}">单 ${d.doc_no} · ${d.partner_name || ''}</button>`);
    });
    (j.products || []).slice(0, 6).forEach((p) => {
      bits.push(`<button type="button" class="gh-item" data-kind="goods" data-id="${p.id}">货 ${p.sku || ''} ${p.name || ''}</button>`);
    });
    (j.partners || []).slice(0, 6).forEach((p) => {
      bits.push(`<button type="button" class="gh-item" data-kind="partner" data-name="${(p.name || '').replace(/"/g, '')}">客 ${p.name || ''}</button>`);
    });
    if (!bits.length) {
      box.innerHTML = '<div class="gh-empty">无结果</div>';
    } else {
      box.innerHTML = bits.join('');
      box.querySelectorAll('.gh-item').forEach((b) => {
        b.onclick = () => {
          box.style.display = 'none';
          if (b.dataset.kind === 'doc') openDocDetail(Number(b.dataset.id));
          else if (b.dataset.kind === 'goods') {
            ensureTab('goods', '商品信息'); showTab('goods');
            $('goodsQ').value = q; loadGoods();
          } else {
            openPartnersTab('customer', '客户');
            if ($('partnerQ')) $('partnerQ').value = b.dataset.name || q;
            loadPartners();
          }
        };
      });
    }
    box.style.display = '';
  }

  async function loadLowStockBanner() {
    const el = $('lowStockBanner');
    if (!el) return;
    try {
      const j = await api('/api/erp/low-stock?limit=8');
      const n = j.count || (j.rows || []).length;
      if (!n) { el.style.display = 'none'; return; }
      const names = (j.rows || []).slice(0, 5).map((r) => `${r.name || r.sku}(${Number(r.stock_qty).toFixed(0)})`).join('、');
      el.style.display = '';
      el.innerHTML = `<strong>库存预警 ${n} 条</strong>：${names}${(j.rows || []).length > 5 ? '…' : ''}
        <button type="button" class="link" id="btnLowStockGo">去处理</button>`;
      const b = $('btnLowStockGo');
      if (b) b.onclick = () => { ensureTab('stock_warn', '库存预警'); showTab('stock_warn'); loadStockWarn(); };
    } catch (_) { el.style.display = 'none'; }
  }

  const money = (n) => Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const sumNum = (rows, key) => rows.reduce((s, r) => s + Number(r[key] || 0), 0);
  const statusCls = (s) => {
    if (s === 'confirmed' || s === 'posted' || s === 'done' || s === 'completed' || s === '已完成' || s === '全部调用' || s === '已结算') return 'status-ok';
    if (s === 'partial' || s === '部分调用' || s === '已过账' || s === '红冲单') return 'status-posted';
    if (s === 'void' || s === '已作废' || s === '已红冲' || s === 'rejected' || s === '已拒绝') return 'status-void';
    return 'status-draft';
  };
  const statusText = (s, row) => {
    const gs = row && row.gjp_state ? String(row.gjp_state).trim() : '';
    const dtype = row && row.doc_type ? String(row.doc_type) : '';
    const billLike = dtype === 'inbound' || dtype === 'outbound'
      || dtype === 'sales_return' || dtype === 'purchase_return';
    const cashLike = dtype === 'receipt' || dtype === 'payment';
    // 进货单/销售单：对齐管家婆 —— 草稿 / 已过账 / 已结算 / 已红冲（绝不用订单的部分调用）
    if (billLike) {
      if (gs === '已红冲' || gs === '红冲单' || gs === '已作废' || String(s || '') === 'void') {
        return gs === '红冲单' ? '红冲单' : '已红冲';
      }
      if (gs === '已结算') return '已结算';
      if (String(s || '') === 'draft' || gs === '草稿') return '草稿';
      if (String(s || '') === 'confirmed' || gs === '已过账' || !gs) return '已过账';
      // 误写入的订单态不展示
      if (gs === '部分调用' || gs === '已完成' || gs === '全部调用') return '已过账';
      return gs || '已过账';
    }
    // 收款/付款：草稿 / 已拒绝 / 已过账 / 已红冲
    if (cashLike) {
      if (gs === '已拒绝' || String(s || '') === 'rejected') return '已拒绝';
      if (gs === '已红冲' || gs === '红冲单' || gs === '已作废' || String(s || '') === 'void') return '已红冲';
      if (String(s || '') === 'draft' || gs === '草稿') return '草稿';
      if (String(s || '') === 'confirmed' || gs === '已过账' || !gs) return '已过账';
      return gs || '已过账';
    }
    // 库存/其它单据：同样禁止列表出现「已作废」（工作台「我的单据」含盘点/移仓/调整）
    if (gs === '已作废' || String(s || '') === 'void') return '已红冲';
    if (gs === '已红冲' || gs === '红冲单') return gs === '红冲单' ? '红冲单' : '已红冲';
    // 订单列表优先展示 gjp_state（部分调用/已完成/已过账）
    if (gs) return gs;
    const map = {
      draft: '草稿', confirmed: '已过账', posted: '已过账',
      partial: '部分调用', done: '已完成', completed: '已完成', void: '已红冲',
      rejected: '已拒绝',
    };
    return map[s] || s || '草稿';
  };

  function setCompanyLabel(name) {
    const raw = String(name || '公司应用').trim();
    const short = raw.replace(/^公司名称：/, '') || raw;
    _companyLabel = short;
    const logo = $('companyLogo');
    if (logo) logo.title = short;
    document.title = short + ' · 进销存';
  }

  /** 无感切换：员工只见管家婆同款壳，开发/停租口径仅老板可见 */
  function applyNativeSkin() {
    const devOnly = isBossOwner();
    document.querySelectorAll('.gjp-dev-only').forEach((el) => {
      el.style.display = devOnly ? '' : 'none';
    });
    // 吸收管家婆已进 AI智管「快捷入口」，顶栏按钮保持隐藏
    if ($('btnAbsorb')) $('btnAbsorb').hidden = true;
  }

  async function api(path, opt = {}) {
    const headers = Object.assign({ 'Content-Type': 'application/json' }, opt.headers || {});
    if (token) headers['X-Zezong-Token'] = token;
    const maxTry = (opt && opt.retries != null) ? opt.retries : 2;
    let lastErr = null;
    for (let i = 0; i <= maxTry; i++) {
      try {
        const res = await fetch(path, Object.assign({}, opt, { headers }));
        const j = await res.json().catch(() => ({ ok: false, error: '网络异常' }));
        if (res.status === 401) {
          logout(true);
          throw new Error('请重新登录');
        }
        // 服务端偶发断连后空响应会落成 ok:false；可重试
        if (!res.ok && res.status >= 500 && i < maxTry) {
          await new Promise((r) => setTimeout(r, 200 * (i + 1)));
          continue;
        }
        return j;
      } catch (e) {
        lastErr = e;
        // Failed to fetch / 连接被重置：短重试（对账并发踩库时常见）
        if (i < maxTry) {
          await new Promise((r) => setTimeout(r, 250 * (i + 1)));
          continue;
        }
      }
    }
    throw (lastErr || new Error('网络异常'));
  }

  /** 基础设置运行时缓存（开单闸门 / 同行合并） */
  let _osRuntime = null;
  let _osRuntimeAt = 0;
  async function ensureOsRuntime(force) {
    const now = Date.now();
    if (!force && _osRuntime && now - _osRuntimeAt < 60000) return _osRuntime;
    try {
      const j = await api('/api/erp/settings/os');
      if (j && j.ok) {
        _osRuntime = j.settings || {};
        _osRuntimeAt = now;
      }
    } catch (_) { /* ignore */ }
    return _osRuntime || {};
  }
  function osPath(path, fallback) {
    const parts = String(path || '').split('.');
    let cur = _osRuntime;
    for (const p of parts) {
      if (!cur || typeof cur !== 'object') return fallback;
      cur = cur[p];
    }
    return cur == null ? fallback : cur;
  }
  /** 过账：遇 NEED_CONFIRM 弹确认后带 force_* 重试 */
  async function confirmDocWithOsGates(docId, baseBody) {
    const body = Object.assign({ id: docId }, baseBody || {});
    for (let i = 0; i < 4; i++) {
      const j = await api('/api/erp/docs/confirm', { method: 'POST', body: JSON.stringify(body) });
      if (j && j.ok) return j;
      const kind = j && j.need_confirm;
      if (!kind) return j;
      const tip = (j && j.error) || '确认继续？';
      if (!confirm(tip)) return { ok: false, error: '已取消过账' };
      if (kind === 'zero_amount') body.force_zero_amount = true;
      else if (kind === 'below_cost') body.force_below_cost = true;
      else if (kind === 'negative_stock') body.force_negative_stock = true;
      else if (kind === 'credit_limit') body.force_credit_limit = true;
      else body['force_' + kind] = true;
    }
    return { ok: false, error: '过账确认次数过多' };
  }

  function logout(soft) {
    token = ''; user = '';
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    $('app').classList.remove('on');
    $('loginPage').style.display = '';
    if (!soft) {
      const err = $('loginErr');
      if (err) { err.textContent = ''; err.classList.remove('show'); }
    }
  }

  let requirePassword = false;
  let _loginBusy = false;

  const LOGIN_CHOICES_KEY = 'zzerp.loginChoices.v1';
  let _usersRetryTimer = null;
  let _usersLoading = null;

  function readCachedLoginChoices() {
    try {
      const raw = localStorage.getItem(LOGIN_CHOICES_KEY);
      if (!raw) return null;
      const j = JSON.parse(raw);
      if (j && Array.isArray(j.choices) && j.choices.length) return j;
    } catch (_) {}
    return null;
  }

  async function fetchLoginChoicesOnce(timeoutMs) {
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
    try {
      const res = await fetch('/api/users', { cache: 'no-store', signal: ctrl ? ctrl.signal : undefined });
      const j = await res.json();
      const ok = res.ok && j && j.ok !== false
        && ((Array.isArray(j.choices) && j.choices.length) || (Array.isArray(j.users) && j.users.length));
      if (!ok) throw new Error('empty');
      return j;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  function paintLoginChoices(j) {
    const sel = $('user');
    const prev = sel.value;
    sel.innerHTML = '';
    sel.disabled = false;
    const choices = j.choices || [];
    if (choices.length) {
      choices.forEach((c) => {
        const o = document.createElement('option');
        o.value = c.value || c.account || c.name;
        o.textContent = c.label || c.name || c.account;
        sel.appendChild(o);
      });
    } else {
      (j.users || []).forEach((u) => {
        const o = document.createElement('option');
        o.value = u; o.textContent = u;
        sel.appendChild(o);
      });
    }
    if (user) {
      const hit = [...sel.options].find((o) => o.textContent.includes(user) || o.value === user);
      if (hit) sel.value = hit.value;
    } else if (prev && [...sel.options].some((o) => o.value === prev)) {
      sel.value = prev;
    }
    requirePassword = !!j.require_password;
    const pwdBox = $('pwdBox');
    if (pwdBox) pwdBox.style.display = requirePassword ? '' : 'none';
    syncLoginPwdBoxForPick();
  }

  function paintLoginUsersState(text, withRetry) {
    const sel = $('user');
    if (!sel) return;
    sel.innerHTML = '';
    const o = document.createElement('option');
    o.value = '';
    o.textContent = text;
    sel.appendChild(o);
    const err = $('loginErr');
    if (err && withRetry) {
      err.style.color = '';
      err.innerHTML = '账号列表加载失败，请重试 <a href="#" id="btnUsersRetry" style="text-decoration:underline">点此重试</a>';
      err.classList.add('show');
      const a = $('btnUsersRetry');
      if (a) a.onclick = (e) => { e.preventDefault(); loadUsers(true).catch(() => {}); };
    }
  }

  async function loadUsers(userTriggered) {
    if (_usersLoading) return _usersLoading;
    _usersLoading = (async () => {
      if (_usersRetryTimer) { clearTimeout(_usersRetryTimer); _usersRetryTimer = null; }
      const sel = $('user');
      const hadOptions = sel && sel.options.length > 0 && sel.options[0].value !== '';
      const cached = readCachedLoginChoices();
      if (!hadOptions) {
        if (cached) paintLoginChoices(cached);
        else paintLoginUsersState('正在加载账号…', false);
      }
      let lastErr = null;
      for (let i = 0; i < 3; i++) {
        try {
          const j = await fetchLoginChoicesOnce(i === 0 ? 15000 : 25000);
          try { localStorage.setItem(LOGIN_CHOICES_KEY, JSON.stringify({ choices: j.choices || [], users: j.users || [], require_password: !!j.require_password, at: Date.now() })); } catch (_) {}
          paintLoginChoices(j);
          const e = $('loginErr');
          if (e && e.querySelector && e.querySelector('#btnUsersRetry')) { e.textContent = ''; e.classList.remove('show'); }
          return;
        } catch (e) {
          lastErr = e;
          await new Promise((r) => setTimeout(r, 400 * (i + 1)));
        }
      }
      if (cached) {
        paintLoginChoices(cached);
        _usersRetryTimer = setTimeout(() => { loadUsers().catch(() => {}); }, 8000);
        return;
      }
      paintLoginUsersState('加载失败请重试', true);
      _usersRetryTimer = setTimeout(() => { loadUsers().catch(() => {}); }, 8000);
      throw lastErr || new Error('加载失败');
    })();
    try { return await _usersLoading; } finally { _usersLoading = null; }
  }

  function setLoginBusy(on) {
    _loginBusy = !!on;
    const el = $('loginBusy');
    const sel = $('user');
    if (el) el.hidden = !on;
    if (sel) sel.disabled = on;
    if ($('password')) $('password').disabled = on;
  }

  function isDemoLoginPick(raw) {
    const u = String(raw || '').trim().toLowerCase();
    return u === 'ceshi' || u === '体验演示';
  }

  function syncLoginPwdBoxForPick() {
    const pwdBox = $('pwdBox');
    if (!pwdBox) return;
    const u = ($('user') && $('user').value) || '';
    if (isDemoLoginPick(u)) pwdBox.style.display = '';
  }

  async function tryAutoLoginFromPick() {
    if (_loginBusy) return;
    if (token && user && $('app').classList.contains('on')) return;
    const u = ($('user') && $('user').value) || '';
    if (!u) return;
    const needPwd = requirePassword || isDemoLoginPick(u);
    if (needPwd && !(($('password') && $('password').value) || '').trim()) {
      if ($('password')) $('password').focus();
      return;
    }
    setLoginBusy(true);
    try {
      await doLogin();
    } catch (e) {
      const err = $('loginErr');
      err.textContent = (e && e.message) || '登录失败';
      err.classList.add('show');
    } finally {
      setLoginBusy(false);
    }
  }

  async function doLogin() {
    const err = $('loginErr');
    if (err) { err.textContent = ''; err.classList.remove('show'); }
    const u = $('user').value;
    const password = $('password').value;
    // 登录勿长重试：后端若抢库锁卡住，重试只会把「正在进入…」拖更久
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), 15000) : null;
    let j;
    try {
      j = await api('/api/login', {
        method: 'POST',
        body: JSON.stringify({ user: u, password }),
        retries: 0,
        signal: ctrl ? ctrl.signal : undefined,
      });
    } catch (e) {
      if (e && (e.name === 'AbortError' || /abort/i.test(String(e.message || '')))) {
        throw new Error('登录超时，请重试（服务忙时稍等再进）');
      }
      throw e;
    } finally {
      if (timer) clearTimeout(timer);
    }
    if (!j.ok) {
      const err2 = $('loginErr');
      err2.textContent = j.error || '登录失败';
      err2.classList.add('show');
      return;
    }
    token = j.token; user = j.user;
    localStorage.setItem(TOKEN_KEY, token);
    sessionStorage.setItem(TOKEN_KEY, token); // 手机壳 /seal 共用
    localStorage.setItem(USER_KEY, user);
    await enterApp();
  }

  async function enterApp() {
    const gen = ++_enterGen;
    $('loginPage').style.display = 'none';
    $('app').classList.add('on');
    try {
      const me = await api('/api/me');
      if (me && me.ok) {
        rbac = {
          erp_permissions: me.erp_permissions || [],
          erp_post_labels: me.erp_post_labels || [],
          erp_posts: me.erp_posts || [],
          is_ownership: !!me.is_ownership,
          can_operators: !!(me.can_operators || (me.erp_permissions || []).includes('erp.operators')),
        };
      }
    } catch (e) { /* ignore */ }
    if (gen !== _enterGen) return;
    // 顶栏右侧只显示使用员工姓名，不带岗位头衔
    $('who').textContent = user || '—';
    if ($('btnAbsorb')) $('btnAbsorb').hidden = true;
    applyNativeSkin();
    if ($('btnNewGoods')) $('btnNewGoods').style.display = (hasErpPerm('erp.products.write') || hasErpPerm('erp.archives.write')) ? '' : 'none';
    await loadMenu();
    if (gen !== _enterGen) return;
    openSide(isPhoneShell() ? false : true);
    syncPhoneShell(true);
    // AI·ChatGPT（CAO）默认进组织中枢，不是 ERP 工作台
    const landAi = isChatgptAgent() || /[?&#]land=ai(?:&|$)/.test(location.href) || location.pathname.indexOf('/ai') === 0;
    const stillHome = !activeTab || activeTab === 'home' || activeTab === 'favorites';
    const embedOpen = embedReq();
    if (embedOpen) {
      openEmbedReq(embedOpen);
    } else if (landAi && stillHome) {
      ensureTab('aiCenter', 'AI组织中枢');
      showTab('aiCenter');
      try { await loadAiCenter('factory'); } catch (_) { /* ignore */ }
    } else if (stillHome) {
      showTab('home');
    }
    if (IS_EMBED && !embedOpen) embedReady();
    if (!embedOpen) await refreshHome();
    if (gen !== _enterGen) return;
    // 登录后再预填快速开单往来（避免未登录 401）
    try { await loadQsPartners(); } catch (_) { /* ignore */ }
  }

  function isChatgptAgent() {
    const u = String(user || '');
    return u === 'AI·ChatGPT' || u === 'agent-chatgpt' || /chatgpt/i.test(u);
  }

  let _aicNav = null;
  let _aicSec = 'factory';

  async function loadAiCenter(sec) {
    _aicSec = sec || _aicSec || 'factory';
    const navEl = $('aicNav');
    const body = $('aicBody');
    const titleEl = $('aicTitle');
    if (!navEl || !body) return;
    if (!_aicNav) {
      try {
        const idx = await api('/api/erp/ai-center/index');
        _aicNav = (idx && idx.nav) || [];
      } catch (_) {
        _aicNav = [
          { id: 'replace', title: '替代进度', path: 'runtime/replace.json' },
          { id: 'factory', title: '工厂健康', path: 'runtime/ai_factory.json' },
          { id: 'wartime', title: 'AI生产线', path: 'runtime/wartime.json' },
          { id: 'roi', title: '省时账本', path: 'runtime/customer_zero.json' },
          { id: 'group', title: '集团经营', path: 'runtime/group_business.json' },
          { id: 'brain', title: 'Brain', path: 'runtime/brain.json' },
          { id: 'context', title: 'Context', path: 'runtime/context.json' },
          { id: 'board', title: '看板', path: 'BOARD.md' },
        ];
      }
      navEl.innerHTML = _aicNav.map((n) =>
        `<button type="button" class="aic-nav-btn" data-sec="${n.id}">${n.title}</button>`
      ).join('');
      navEl.querySelectorAll('.aic-nav-btn').forEach((btn) => {
        btn.onclick = () => loadAiCenter(btn.dataset.sec);
      });
    }
    navEl.querySelectorAll('.aic-nav-btn').forEach((btn) => {
      btn.classList.toggle('on', btn.dataset.sec === _aicSec);
    });
    const item = (_aicNav || []).find((n) => n.id === _aicSec) || { title: _aicSec, path: 'BOARD.md' };
    if (titleEl) titleEl.textContent = item.title || _aicSec;
    body.textContent = '加载中…';
    try {
      let j;
      if (_aicSec === 'replace') {
        j = await api('/api/erp/ai-center/replace');
        const rr = (j && j.replace_rate) || {};
        const lines = [
          '# Replace 管家婆 · Customer Zero',
          '',
          rr.boss_one_liner || '',
          '',
          j.principle || '',
          '',
          'Q3: ' + (j.q3_goal || ''),
          '',
          '精力: 70% Customer Zero / 30% 产品+平台',
          '',
          '—— Checklist ——',
          '',
        ];
        (j.modules || []).forEach((m) => lines.push(m.display || ''));
        lines.push('', '—— Business Coverage ——', '');
        (j.business_coverage || []).forEach((m) => lines.push(m.display || ''));
        lines.push('', '—— 完整 JSON ——', '', JSON.stringify(j, null, 2));
        body.textContent = lines.join('\n');
        return;
      }
      if (_aicSec === 'factory') {
        j = await api('/api/erp/ai-center/factory');
        const home = (j && j.boss_home) || {};
        const ops = (j && j.aiops) || {};
        const hw = (j && j.hardware_daily) || {};
        const lines = [
          '【AI 工厂今天好不好】',
          '',
          home.factory_health || hw.boss_one_liner || '（暂无数据，点右上角刷新）',
          '',
          home.aiops || ops.boss_one_liner || '',
          '',
          '—— 看什么 ——',
          '· 健康/需关注：电脑和 AI 服务是否正常',
          '· 可用率：服务有没有挂',
          '· 利用率：本机算力有没有在干活',
          '· CZ支撑：今天 AI 帮业务扛了多少',
          '',
          '—— 建议 ——',
        ];
        (hw.recommendation || j.marvis_install_queue || []).forEach((r) => lines.push('· ' + r));
        lines.push('', '（下面是明细，可忽略）', '', JSON.stringify(j, null, 2));
        body.textContent = lines.join('\n');
        return;
      }
      if (_aicSec === 'wartime') {
        j = await api('/api/erp/ai-center/wartime');
        const rr = (j && j.replace_rate) || {};
        const lines = [
          '# AI 战时生产线 · Q3',
          '',
          j.q3_goal || '',
          '',
          j.north_star || '',
          '',
          rr.boss_one_liner || '',
          '',
          'Cursor 目标: ' + (j.cursor_target || ''),
          '',
          'Rule: ' + (j.rule_idle || ''),
          '',
          'Backlog open: ' + ((j.backlog || {}).open ?? '—'),
          '',
        ];
        ((j.agents) || []).forEach((a) => {
          lines.push((a.id || '') + ' · ' + (a.role || '') + ' · KPI: ' + (a.kpi || ''));
        });
        lines.push('', JSON.stringify(j, null, 2));
        body.textContent = lines.join('\n');
        return;
      }
      if (_aicSec === 'roi') {
        j = await api('/api/erp/ai-center/roi');
        const dash = (j && j.dashboard) || {};
        const lines = [
          '# AI ROI Dashboard · Customer Zero',
          '',
          dash.boss_one_liner || '',
          '',
          '节约小时: ' + (dash.time_saved_hours_today_est ?? '—'),
          '减少重复操作: ' + (dash.repeat_ops_removed_est ?? '—'),
          '自动完成任务: ' + (dash.tasks_auto_completed ?? '—'),
          '预计节约 $: ' + (dash.estimated_usd_today ?? '—'),
          '',
          '—— 完整 JSON ——',
          '',
          JSON.stringify(j, null, 2),
        ];
        body.textContent = lines.join('\n');
        return;
      }
      if (_aicSec === 'group') {
        j = await api('/api/erp/ai-center/group');
        const home = (j && j.boss_home) || {};
        const lines = [
          '# Group Business · 集团经营',
          '',
          '正在执行: ' + (home.cases_running ?? '—'),
          '待开票: ' + (home.pending_invoice ?? '—'),
          '待回款: ' + (home.pending_payment ?? '—'),
          '异常四流: ' + (home.exceptions_open ?? '—'),
          'AI建议: ' + (home.ai_suggestions ?? '—'),
          '',
          JSON.stringify(j, null, 2),
        ];
        body.textContent = lines.join('\n');
        return;
      }
      if (_aicSec === 'brain') {
        j = await api('/api/erp/ai-center/brain');
        body.textContent = JSON.stringify(j, null, 2);
        return;
      }
      if (_aicSec === 'context') {
        j = await api('/api/erp/ai-center/context');
        body.textContent = JSON.stringify(j, null, 2);
        return;
      }
      if (_aicSec === 'board') {
        j = await api('/api/erp/ai-center/board');
      } else if (_aicSec === 'review') {
        j = await api('/api/erp/ai-center/doc?path=' + encodeURIComponent('reviews'));
        if (j && j.ok && j.reviews) {
          const lines = ['# Reviews', '', ...(j.reviews.map((r) => `- ${r.name} (${r.format || 'md'})`))];
          body.textContent = lines.join('\n');
          return;
        }
      } else {
        j = await api('/api/erp/ai-center/doc?path=' + encodeURIComponent(item.path || 'BOARD.md'));
      }
      if (!j || !j.ok) throw new Error((j && j.error) || '加载失败');
      if (j.data) body.textContent = JSON.stringify(j.data, null, 2);
      else body.textContent = j.markdown || '（空）';
    } catch (e) {
      body.textContent = '加载失败：' + (e.message || e);
    }
  }

  if ($('aicRefresh')) {
    $('aicRefresh').onclick = () => loadAiCenter(_aicSec);
  }

  async function loadQsPartners() {
    const kind = (window.__qsKind === 'po') ? 'supplier' : 'customer';
    const pj = await api('/api/erp/partners?kind=' + kind);
    const dl = $('qsPartnerList');
    if (!dl) return;
    dl.innerHTML = '';
    (pj.rows || []).slice(0, 100).forEach((p) => {
      const o = document.createElement('option');
      o.value = p.name || '';
      dl.appendChild(o);
    });
  }

  async function loadMenu() {
    const j = await api('/api/erp/menu');
    menu = j.navs || j.menu || [];
    // Guideline 2.3.8：商店壳内菜单/飞出标题不得残留「AI智管」
    if (isNativeApp()) {
      const scrub = (s) => (s || '').replace(/AI\s*智管/g, 'ZZERP');
      const walk = (nodes) => {
        (nodes || []).forEach((n) => {
          if (!n || typeof n !== 'object') return;
          if (typeof n.title === 'string') n.title = scrub(n.title);
          if (typeof n.flyout_title === 'string') n.flyout_title = scrub(n.flyout_title);
          if (typeof n.name === 'string') n.name = scrub(n.name);
          if (Array.isArray(n.children)) walk(n.children);
          if (Array.isArray(n.items)) walk(n.items);
          if (Array.isArray(n.columns)) n.columns.forEach((c) => walk(c.items || c));
        });
      };
      walk(menu);
    }
    if (j.rbac) {
      rbac = {
        erp_permissions: j.rbac.erp_permissions || rbac.erp_permissions || [],
        erp_post_labels: j.rbac.erp_post_labels || rbac.erp_post_labels || [],
        erp_posts: j.rbac.erp_posts || rbac.erp_posts || [],
        is_ownership: !!(j.rbac.is_ownership),
        can_operators: !!(j.rbac.can_operators || (j.rbac.erp_permissions || []).includes('erp.operators')),
      };
      // 顶栏只显示姓名；吸收管家婆已进 AI智管
      $('who').textContent = user || '—';
      if ($('btnAbsorb')) $('btnAbsorb').hidden = true;
      applyNativeSkin();
    }
    setCompanyLabel(j.company || '公司应用');
    menuCache = menu.slice();
    renderTbAiDrop();
    const nav = $('sideNav');
    const foot = $('sideFoot');
    nav.innerHTML = '';
    if (foot) foot.innerHTML = '';
    menu.forEach((n) => {
      if (n.kind === 'smart_divider' || n.id === 'smart_divider') {
        // 兼容旧分隔线；现已改为「AI智管」飞出
        return;
      }
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'nav-item' + (n.id === 'overview' ? ' on' : '');
      b.dataset.id = n.id;
      b.innerHTML = `<span class="ico">${n.icon || '•'}</span><span class="lbl">${n.title}</span>`;
      b.onclick = () => onNav(n);
      // 桌面端：悬浮即出飞出层（对齐管家婆）
      b.onmouseenter = () => onNavHover(n, b);
      // 菜单设置钉底（对齐管家婆）
      if (n.kind === 'footer' || n.id === 'menu_settings') {
        if (foot) foot.appendChild(b);
        else nav.appendChild(b);
        return;
      }
      nav.appendChild(b);
    });
    bindFlyoutHoverBridge();
    // 常用功能菜单（对齐管家婆工作台 + 常用飞出）
    const quick = favoriteQuickItems();
    const qg = $('quickGrid');
    qg.innerHTML = '';
    quick.forEach((q) => {
      if (!q.live) return;
      if (q.need && !hasErpPerm(q.need)) return;
      const b = document.createElement('button');
      b.type = 'button';
      const sub = q.can_new ? `<span class="qi-sub">+新增</span>` : '';
      b.innerHTML = `<span class="qi ${q.c || 'c1'}">▣</span><span class="qi-label">${q.title}${sub}</span>`;
      b.onclick = () => openItem({ id: q.id, title: q.title, status: 'live', can_new: !!q.can_new });
      qg.appendChild(b);
    });
    renderMobileShell();
  }

  /** 管家婆「常用」飞出清单（截图 00-常用 / 悬浮常用）——11 项，不含快速开单 */
  function favoriteQuickItems() {
    return [
      { id: 'history', title: '经营历程', c: 'c1', live: true },
      { id: 'r_price_track', title: '价格跟踪报表', c: 'c2', live: true },
      { id: 'stock_query', title: '库存查询', c: 'c5', live: true },
      { id: 'overdue_arap', title: '超期应收应付查询', c: 'c3', live: true },
      { id: 'r_gross_rank', title: '毛利排行报表', c: 'c2', live: true },
      { id: 'r_open_orders', title: '未完成订单表', c: 'c3', live: true },
      { id: 'r_so_track', title: '销售订单跟踪表', c: 'c1', live: true },
      { id: 'r_tier', title: '客户分层管理', c: 'c4', live: true },
      { id: 'r_op_daily', title: '操作员日报', c: 'c4', live: true },
      { id: 'goods_list', title: '商品信息', c: 'c6', live: true, can_new: true },
      { id: 'r_psi', title: '进销存综合分析', c: 'c1', live: true },
      { id: 'r_profit_analysis', title: '利润分析', c: 'c2', live: true },
      { id: 'stock_history', title: '历史库存查询', c: 'c5', live: true },
      { id: 'r_po_exec', title: '进货订单执行表', c: 'c3', live: true },
      { id: 'r_tier', title: '客户分层管理', c: 'c4', live: true },
    ];
  }

  function setNavActive(id) {
    document.querySelectorAll('.nav-item').forEach((el) => {
      el.classList.toggle('on', el.dataset.id === id);
    });
  }

  function setNavHot(id) {
    document.querySelectorAll('.nav-item').forEach((el) => {
      el.classList.toggle('nav-hot', !!id && el.dataset.id === id && !el.classList.contains('on'));
    });
  }

  function desktopNavHover() {
    return window.matchMedia('(min-width: 901px)').matches;
  }

  function useMobileFlyoutSheet() {
    // 手机壳：单据进全屏「单据中心」，不再用悬浮飞出/底部抽屉
    if (usePhoneShell()) return false;
    return !desktopNavHover();
  }

  function showFlyoutSheet(on) {
    const bd = $('msSheetBackdrop');
    const fly = $('flyout');
    if (bd) {
      bd.hidden = !on;
      bd.classList.toggle('on', !!on);
      bd.setAttribute('aria-hidden', on ? 'false' : 'true');
    }
    if (fly) fly.classList.toggle('flyout-sheet', !!on);
    if (on) document.body.classList.add('flyout-sheet-open');
    else document.body.classList.remove('flyout-sheet-open');
  }

  function positionFlyoutNear(btn) {
    if (useMobileFlyoutSheet()) { resetFlyoutPosition(); return; }
    const fly = $('flyout');
    if (!fly || !btn) return;
    const body = $('appBody');
    if (!body) return;
    const place = () => {
      const br = btn.getBoundingClientRect();
      const ar = body.getBoundingClientRect();
      const topIdeal = Math.max(0, Math.round(br.top - ar.top));
      fly.style.bottom = 'auto';
      fly.style.height = 'auto';
      fly.style.top = topIdeal + 'px';
      fly.style.maxHeight = 'none';
      const contentH = Math.max(fly.scrollHeight || 0, fly.offsetHeight || 0, 160);
      const roomDown = Math.max(0, Math.floor(ar.height - topIdeal - 8));
      let top = topIdeal;
      let maxH = contentH;
      if (contentH <= roomDown) {
        // 空间够：顶对齐 + 刚好包住内容
        maxH = contentH;
      } else if (roomDown >= 220) {
        // 空间尚可：坚持顶对齐，裁切（无可见滑块，滚轮可滚）
        maxH = roomDown;
      } else {
        // 贴底选项卡：略上移，保证二级菜单至少能看全/看大半，避免只剩标题条
        maxH = Math.min(contentH, Math.floor(ar.height * 0.78), 560);
        top = Math.max(0, Math.floor(ar.height - maxH - 8));
        // 上移后仍尽量靠近该选项卡（不要漂到屏幕顶）
        if (top < topIdeal - 8) {
          /* keep shifted top */
        } else {
          top = topIdeal;
          maxH = Math.max(roomDown, 120);
        }
      }
      fly.style.top = top + 'px';
      fly.style.maxHeight = maxH + 'px';
    };
    place();
    requestAnimationFrame(place);
  }

  function resetFlyoutPosition() {
    const fly = $('flyout');
    if (!fly) return;
    fly.style.top = '';
    fly.style.bottom = '';
    fly.style.height = '';
    fly.style.maxHeight = '';
  }

  function navBtnFor(id) {
    if (!id) return null;
    return document.querySelector('.nav-item[data-id="' + id + '"]');
  }

  function bindFlyoutHoverBridge() {
    const fly = $('flyout');
    const side = $('side');
    if (!fly || fly.dataset.bridge === '1') return;
    fly.dataset.bridge = '1';
    const keep = () => {
      if (flyHoverTimer) { clearTimeout(flyHoverTimer); flyHoverTimer = null; }
    };
    const leave = () => {
      if (flyHoverTimer) clearTimeout(flyHoverTimer);
      flyHoverTimer = setTimeout(() => {
        if (!desktopNavHover()) return;
        closeFlyout();
        setNavHot('');
      }, 220);
    };
    fly.addEventListener('mouseenter', keep);
    fly.addEventListener('mouseleave', leave);
    if (side) {
      side.addEventListener('mouseleave', (e) => {
        // 移向飞出层时不关
        const to = e.relatedTarget;
        if (to && (fly.contains(to) || fly === to)) return;
        leave();
      });
    }
  }

  function onNavHover(nav, btn) {
    if (!desktopNavHover() || !nav) return;
    if (flyHoverTimer) { clearTimeout(flyHoverTimer); flyHoverTimer = null; }
    // 概况 / 无下级菜单的入口 / 菜单设置：悬浮只亮蓝，不弹飞出
    // AI智管有飞出列，与销售等同理要弹出
    if (nav.id === 'overview' || nav.kind === 'smart_divider' || nav.kind === 'footer'
        || nav.id === 'menu_settings') {
      setNavHot(nav.id);
      return;
    }
    if (nav.kind === 'smart' && !(nav.columns && nav.columns.length) && nav.module) {
      setNavHot(nav.id);
      return;
    }
    if (nav.id === 'favorites') {
      openFavoritesFlyout(btn);
      return;
    }
    const cols = nav.columns || [];
    const nItems = cols.reduce((a, c) => a + (c.items || []).length, 0);
    if (nItems > 0) {
      setNavHot(nav.id);
      openFlyout(nav, { hoverBtn: btn });
    }
  }

  function openFavoritesFlyout(btn) {
    setNavHot('favorites');
    flyPinnedNavId = 'favorites';
    const fly = $('flyout');
    const body = $('flyoutBody');
    $('flyoutTitle').textContent = '常用功能';
    if ($('flyFlowIco')) $('flyFlowIco').style.display = 'none';
    fly.classList.remove('flyout-wide', 'flyout-flow', 'flyout-flow2');
    fly.classList.add('flyout-fav');
    positionFlyoutNear(btn || document.querySelector('.nav-item[data-id="favorites"]'));
    body.innerHTML = '';
    const col = document.createElement('div');
    col.className = 'flyout-col';
    favoriteQuickItems().forEach((q) => {
      if (q.need && !hasErpPerm(q.need)) return;
      const row = document.createElement('div');
      row.className = 'fly-row';
      const nameBtn = document.createElement('button');
      nameBtn.type = 'button';
      nameBtn.className = 'fly-name';
      nameBtn.textContent = q.title;
      nameBtn.onclick = () => {
        closeFlyout();
        if (q.id === 'quick_sale') {
          ensureTab('home', '我的工作台'); showTab('home');
          const qs = $('qsProduct'); if (qs) qs.focus();
          return;
        }
        openItem({ id: q.id, title: q.title, status: 'live', can_new: !!q.can_new });
      };
      row.appendChild(nameBtn);
      if (q.can_new) {
        const addBtn = document.createElement('button');
        addBtn.type = 'button';
        addBtn.className = 'fly-add';
        addBtn.textContent = '+ 新增';
        addBtn.onclick = (ev) => {
          ev.stopPropagation();
          closeFlyout();
          if (q.id === 'goods_list') {
            openGoodsEdit(0).catch((e) => alert(e.message || '新增商品失败'));
            return;
          }
          openItem({ id: q.id, title: q.title, status: 'live', can_new: true });
        };
        row.appendChild(addBtn);
      }
      col.appendChild(row);
    });
    body.appendChild(col);
    fly.classList.add('on');
    fly.setAttribute('aria-hidden', 'false');
    if (useMobileFlyoutSheet()) {
      showFlyoutSheet(true);
      resetFlyoutPosition();
    } else {
      positionFlyoutNear(btn || document.querySelector('.nav-item[data-id="favorites"]'));
    }
  }

  function onNav(nav) {
    setNavActive(nav.id);
    setNavHot('');
    if (nav.id === 'favorites') {
      // 点击：进工作台；桌面同时可再看常用飞出
      ensureTab('home', '我的工作台');
      showTab('home');
      refreshHome();
      if (desktopNavHover()) {
        openFavoritesFlyout(document.querySelector('.nav-item[data-id="favorites"]'));
      } else {
        closeFlyout();
        const qg = $('quickGrid');
        if (qg) qg.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
      return;
    }
    if (nav.id === 'overview') {
      closeFlyout();
      ensureTab('overview', '概况');
      showTab('overview');
      refreshOverview();
      return;
    }
    if (nav.id === 'menu_settings') {
      closeFlyout();
      openStubTab('menu_settings', '菜单设置', '');
      api('/api/erp/menu').then((j) => {
        const items = [];
        (j.nav || j.menus || []).forEach((n) => {
          (n.columns || []).forEach((c) => (c.items || []).forEach((it) => items.push(it)));
        });
        // flatten from menu API shape
        let flat = [];
        const walk = (o) => {
          if (!o) return;
          if (Array.isArray(o)) { o.forEach(walk); return; }
          if (typeof o === 'object') {
            if (o.id && o.title && (o.status === 'live' || o.status === 'soon')) flat.push(o);
            Object.values(o).forEach(walk);
          }
        };
        walk(j);
        const live = flat.filter((x) => x.status === 'live').length;
        const soon = flat.filter((x) => x.status === 'soon').length;
        $('soonBody').innerHTML = `<div class="card"><h3>菜单设置</h3>
          <p>左侧按管家婆骨架排列。当前飞出项约 <strong>${live}</strong> 项已接通、<strong>${soon}</strong> 项占位（短信/网店/会员等租用项不计停租分）。</p>
          <p style="color:#64748b">完整闭环审计见 docs/MENU_CLOSURE_AUDIT.md。菜单顺序由服务器 SSOT 控制，网页端不改序。</p>
          <p><button type="button" class="btn-ghost" id="btnMenuAuditRefresh">刷新菜单</button></p></div>`;
        const b = $('btnMenuAuditRefresh');
        if (b) b.onclick = () => loadShell();
      }).catch(() => {
        $('soonBody').textContent = '菜单设置加载失败';
      });
      return;
    }
    // 列表入口在飞出项里（商品信息 / 客户 / 库存查询）
    if (nav.kind === 'smart' && nav.module && !(nav.columns && nav.columns.length)) {
      closeFlyout();
      openSmartModule(nav);
      return;
    }
    if (nav.kind === 'smart_divider' || nav.id === 'smart_divider') {
      return;
    }
    const cols = nav.columns || [];
    const nItems = cols.reduce((a, c) => a + (c.items || []).length, 0);
    if (nItems === 0) {
      closeFlyout();
      openStubTab(nav.id || 'nav', nav.title || '功能',
        `<div class="card"><h3>${nav.title || ''}</h3><p>${nav.blurb || ''} · 骨架已挂，后续接通</p></div>`);
      return;
    }
    // 手机：侧栏「进货/销售/…」不再呼出悬浮窗 → 进单据中心
    if (usePhoneShell()) {
      closeFlyout();
      openSide(false);
      switchMobileTab('biz');
      return;
    }
    openFlyout(nav);
    // 桌面端：点击进货等带飞出层的导航项后自动收起侧栏，避免遮挡下级菜单
    if (!isPhoneShell()) openSide(false, true);
  }

  function aiSmartNav() {
    return (menuCache || []).find((n) => n && n.id === 'ai_smart') || null;
  }

  function filterAiSmartItem(it) {
    if (!it || it.hidden) return false;
    if (it.id === 'absorb_gjp' && !isBossOwner()) return false;
    return true;
  }

  function closeTbAiDrop() {
    const drop = $('tbAiDrop');
    const btn = $('tbAiSmart');
    if (drop) drop.hidden = true;
    if (btn) {
      btn.classList.remove('is-open');
      btn.setAttribute('aria-expanded', 'false');
    }
  }

  function renderTbAiDrop() {
    const drop = $('tbAiDrop');
    if (!drop) return;
    const nav = aiSmartNav();
    drop.innerHTML = '';
    if (!nav) return;
    const cols = nav.columns || [];
    drop.style.gridTemplateColumns = `repeat(${Math.max(1, cols.length)}, minmax(120px, 1fr))`;
    cols.forEach((col) => {
      const items = (col.items || []).filter(filterAiSmartItem);
      if (!items.length) return;
      const wrap = document.createElement('div');
      wrap.className = 'tb-ai-col';
      const h = document.createElement('h4');
      h.textContent = col.title || '';
      wrap.appendChild(h);
      items.forEach((it) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'tb-ai-item';
        b.setAttribute('role', 'menuitem');
        const label = document.createElement('span');
        label.textContent = it.title + (it.status === 'soon' ? ' · 即将' : '');
        b.appendChild(label);
        if (it.badge) {
          const badge = document.createElement('span');
          badge.className = 'tb-ai-badge';
          badge.textContent = String(it.badge);
          b.appendChild(badge);
        }
        b.onclick = () => {
          closeTbAiDrop();
          openItem(it);
        };
        wrap.appendChild(b);
      });
      drop.appendChild(wrap);
    });
  }

  function toggleTbAiDrop() {
    const drop = $('tbAiDrop');
    const btn = $('tbAiSmart');
    if (!drop || !btn) return;
    if (!drop.hidden) {
      closeTbAiDrop();
      return;
    }
    closeFlyout();
    renderTbAiDrop();
    drop.hidden = false;
    btn.classList.add('is-open');
    btn.setAttribute('aria-expanded', 'true');
  }

  function setGjpSyncHint(text, kind) {
    const hint = $('gjpSyncHint');
    if (!hint) return;
    if (!text) {
      hint.hidden = true;
      hint.textContent = '';
      hint.style.color = '';
      return;
    }
    hint.hidden = false;
    hint.textContent = text;
    hint.style.color = kind === 'err' ? '#b91c1c' : (kind === 'ok' ? '#15803d' : '#b45309');
  }

  async function runAbsorbGjp() {
    if (!isBossOwner()) {
      const msg = '仅老板可同步管家婆数据';
      setGjpSyncHint(msg, 'err');
      toast(msg, 'err');
      alert(msg);
      return;
    }
    const vis = $('btnSyncGjpData');
    const hid = $('btnAbsorb');
    const oldVis = vis ? vis.textContent : '同步管家婆数据';
    const oldHid = hid ? hid.textContent : '';
    const busy = '正在同步…请勿关闭（约 1～5 分钟）';
    if (vis) { vis.disabled = true; vis.textContent = busy; vis.style.opacity = '0.85'; }
    if (hid) { hid.disabled = true; hid.textContent = '全量吸收中…'; }
    setGjpSyncHint('已开始从管家婆拉数据，页面可能暂时没动静，请等完成提示。', '');
    toast('已开始同步管家婆', 'ok');
    // 与卡上「立即同步」共用进度态
    try {
      if (typeof _essenceCache !== 'undefined') {
        _essenceCache.syncRunning = true;
        if (typeof renderFindDataActions === 'function') {
          renderFindDataActions({ sync_running: true, progress_pct: 20, show_gaps_link: false });
        }
        if (typeof setEssenceCard === 'function') {
          setEssenceCard('find-data', '同步中…', '正在从管家婆复制到泽众…');
        }
      }
    } catch (_) { /* ignore */ }
    try {
      const j = await api('/api/erp/absorb', {
        method: 'POST',
        body: JSON.stringify({
          full_cover: true,
          pagesize: 100,
          detail_limit: 80,
          limit: 800,
          refresh_states: true,
        }),
      });
      const ok = !!(j && j.ok);
      const summary = (j && (j.summary || j.error)) || (ok ? '搞定' : '失败');
      setGjpSyncHint((ok ? '同步完成：' : '同步失败：') + summary, ok ? 'ok' : 'err');
      toast(ok ? '管家婆数据已同步' : ('同步失败：' + summary), ok ? 'ok' : 'err');
      alert(ok ? ('同步完成\n' + summary) : ('同步失败\n' + summary));
      refreshHome(); loadGoods();
      try { if (typeof refreshEssenceLoop === 'function') refreshEssenceLoop(); } catch (_) { /* ignore */ }
    } catch (e) {
      const msg = e.message || '同步中断';
      setGjpSyncHint('同步失败：' + msg, 'err');
      toast(msg, 'err');
      alert(msg);
    } finally {
      try {
        if (typeof _essenceCache !== 'undefined') _essenceCache.syncRunning = false;
      } catch (_) { /* ignore */ }
      if (vis) { vis.disabled = false; vis.textContent = oldVis || '同步管家婆数据'; vis.style.opacity = '1'; }
      if (hid) { hid.disabled = false; hid.textContent = oldHid || '吸收管家婆'; }
    }
  }

  async function showGjpSyncStatus() {
    const key = 'soon:gjp_sync';
    tabCtx[key] = { title: '单据同步穿透' };
    ensureTab(key, '单据同步穿透');
    showTab(key);
    const body = $('soonBody');
    if (!body) return;
    body.innerHTML = '<div class="card"><p style="color:#64748b">加载同步状态…</p></div>';
    const j = await api('/api/erp/gjp/sync_status').catch((e) => ({ ok: false, error: e.message }));
    if (!j || j.ok === false) {
      body.innerHTML = '<div class="card"><h3>单据同步穿透</h3><p style="color:#b91c1c">' + ((j && j.error) || '加载失败') + '</p></div>';
      return;
    }
    // 汇总条
    const sum = j.summary || {};
    const cov = j.coverage || [];
    const recent = j.recent || [];
    let html = '<div class="card">';
    html += '<h3 style="margin:0 0 12px">管家婆单据同步穿透</h3>';
    html += '<div style="display:flex;gap:24px;flex-wrap:wrap;margin-bottom:16px;font-size:13px;color:#334155">';
    html += '<span><b>单据总数</b> ' + sum.total_bills + '</span>';
    html += '<span><b>已有明细</b> ' + sum.with_lines + '</span>';
    html += '<span><b>明细覆盖率</b> ' + (sum.cover_pct || 0) + '%</span>';
    html += '</div>';
    // 覆盖率表
    html += '<div class="table-wrap"><table class="gjp"><thead><tr>';
    html += '<th>单据类别</th><th>总数</th><th>有明细</th><th>无明细</th><th>覆盖率</th><th>最近同步</th>';
    html += '</tr></thead><tbody>';
    cov.forEach(function(r) {
      html += '<tr>';
      html += '<td>' + (r.label || r.kind) + '</td>';
      html += '<td>' + r.total + '</td>';
      html += '<td>' + (r.with_lines || 0) + '</td>';
      html += '<td style="color:' + (r.empty ? '#b91c1c' : '#16a34a') + '">' + (r.empty || 0) + '</td>';
      html += '<td style="color:' + (r.cover_pct < 80 ? '#b91c1c' : r.cover_pct < 100 ? '#d97706' : '#16a34a') + ';font-weight:700">' + r.cover_pct + '%</td>';
      html += '<td>' + (r.last_sync || '—') + '</td>';
      html += '</tr>';
    });
    html += '</tbody></table></div>';
    // 最近同步单据
    html += '<h4 style="margin:20px 0 10px">最近同步单据（' + recent.length + '条）</h4>';
    if (recent.length) {
      html += '<div class="table-wrap"><table class="gjp"><thead><tr>';
      html += '<th>单号</th><th>类型</th><th>往来单位</th><th>业务日期</th><th>状态</th><th>金额</th><th>同步时间</th>';
      html += '</tr></thead><tbody>';
      recent.forEach(function(r) {
        const typeLabel = DOC_NEW_LABELS[r.doc_type] || r.doc_type || '';
        html += '<tr class="clickable gjp-sync-row" data-doc-id="' + r.id + '" style="cursor:pointer">';
        html += '<td style="color:#2563eb">' + (r.doc_no || '') + '</td>';
        html += '<td>' + typeLabel + '</td>';
        html += '<td>' + (r.partner_name || '') + '</td>';
        html += '<td>' + (r.doc_date || '') + '</td>';
        html += '<td>' + (r.gjp_state || r.status || '') + '</td>';
        html += '<td>' + (r.total_amt != null ? '¥' + Number(r.total_amt).toFixed(2) : '') + '</td>';
        html += '<td>' + (r.created_at ? String(r.created_at).slice(0, 19) : '') + '</td>';
        html += '</tr>';
      });
      html += '</tbody></table></div>';
    } else {
      html += '<p style="color:#64748b">暂未同步任何单据</p>';
    }
    html += '</div>';
    body.innerHTML = html;
    // 事件委托：点击行穿透到单据详情
    body.querySelectorAll('.gjp-sync-row').forEach(function(tr) {
      tr.onclick = function() {
        var docId = Number(this.getAttribute('data-doc-id'));
        if (docId) openDocDetail(docId);
      };
    });
  }

  /** 菜单项「+ 新增」：单据直接开单、商品/客户/供应商开新建；其余只打开该功能 */
  function openItemNew(it) {
    // 菜单项带 doc_type / is_doc 即单据：+新增应直接开单，勿只打开列表
    if (it.is_doc || it.doc_type) {
      const dtype = it.doc_type || it.id;
      const tagMap = {
        price_adjust: '[调价]', asm_doc: '[拆装]', cost_adjust: '[成本调整]', batch_check: '[分量盘点]',
      };
      docsType = dtype;
      docsStatus = '';
      docsTag = tagMap[it.id] || '';
      docsBizLabel = it.title || dtype;
      docsLabel = listTabTitle(it.title || dtype);
      _enterGen += 1;
      openNewDoc(dtype).catch((e) => alert(e.message || '开单失败'));
      return;
    }
    if (it.id === 'goods_list') {
      openGoodsEdit(0).catch((e) => alert(e.message || '新增商品失败'));
      return;
    }
    if (it.id === 'customer_list' || it.id === 'supplier_list') {
      const pk = it.id === 'supplier_list' ? 'supplier' : 'customer';
      openPartnersTab(pk, it.title || pk);
      loadPartners().then(() => {
        if ($('btnNewPartner')) $('btnNewPartner').click();
      }).catch((e) => alert(e.message || '新建失败'));
      return;
    }
    openItem(it);
  }

  /** 新版壳内嵌：/?embed=1#open=<菜单项id>[&new=1]；隐藏顶栏/侧栏/标签，只留内容区（样式见 gjp_web.css html.zz-embed） */
  function embedReq() {
    if (!IS_EMBED) return null;
    const h = new URLSearchParams(location.hash.replace(/^#/, ''));
    const id = h.get('open');
    return id ? { id, isNew: h.get('new') === '1' } : null;
  }
  function findMenuItem(id) {
    for (const n of menu || []) {
      for (const c of n.columns || []) {
        const hit = (c.items || []).find((x) => x && x.id === id);
        if (hit) return hit;
      }
    }
    return null;
  }
  function embedReady() { document.documentElement.classList.add('zz-embed-ready'); }
  function openEmbedReq(req) {
    // 目标面板接管前先藏着内容区，免得 iframe 里闪一下旧版工作台；兜底 6 秒后无论如何放出来
    setTimeout(embedReady, 6000);
    try {
      if (req.id === 'overview' || req.id === 'favorites') {
        onNav({ id: req.id });
      } else {
        const it = findMenuItem(req.id) || { id: req.id, title: req.id, status: 'live' };
        if (req.isNew) openItemNew(it);
        else openItem(it);
      }
    } finally {
      setTimeout(embedReady, 60);
    }
  }

  function openFlyout(nav, opts) {
    // 管家婆精髓：业务流程图 = 左「单据名」+ 右红「+ 新增」；报表/数据处理无新增
    opts = opts || {};
    closeTbAiDrop();
    flyPinnedNavId = nav.id || '';
    $('flyoutTitle').textContent = nav.flyout_title || nav.title || '业务';
    if ($('flyFlowIco')) $('flyFlowIco').style.display = '';
    const body = $('flyoutBody');
    body.innerHTML = '';
    const cols = nav.columns || [];
    const fly = $('flyout');
    fly.classList.remove('flyout-fav');
    // 列数决定宽度：3 列=管家婆标准业务飞出 688px；2 列稍窄；1 列窄条；≥5 报表加宽
    fly.classList.toggle('flyout-wide', cols.length >= 5);
    fly.classList.toggle('flyout-flow', cols.length === 3);
    fly.classList.toggle('flyout-flow4', cols.length === 4);
    fly.classList.toggle('flyout-flow2', cols.length === 2);
    fly.classList.toggle('flyout-slim', cols.length === 1);
    fly.dataset.cols = String(cols.length);
    cols.forEach((col) => {
      const div = document.createElement('div');
      div.className = 'flyout-col';
      const h = document.createElement('h4');
      h.textContent = col.title || '';
      div.appendChild(h);
      (col.items || []).forEach((it) => {
        if (it.hidden) return;
        if (nav.id === 'ai_smart' && !filterAiSmartItem(it)) return;
        const row = document.createElement('div');
        row.className = 'fly-row' + (it.status === 'soon' ? ' soon' : '');
        const nameBtn = document.createElement('button');
        nameBtn.type = 'button';
        nameBtn.className = 'fly-name' + (it.badge ? ' has-badge' : '');
        nameBtn.textContent = it.title + (it.status === 'soon' ? ' · 即将' : '');
        if (it.badge) {
          const badge = document.createElement('span');
          badge.className = 'fly-badge';
          badge.textContent = String(it.badge).toUpperCase();
          nameBtn.appendChild(badge);
        }
        nameBtn.onclick = () => { closeFlyout(); openItem(it); };
        row.appendChild(nameBtn);
        if (it.status === 'live' && it.can_new) {
          const addBtn = document.createElement('button');
          addBtn.type = 'button';
          addBtn.className = 'fly-add';
          addBtn.textContent = '+ 新增';
          addBtn.title = '新增' + (it.title || '');
          addBtn.onclick = (ev) => {
            ev.stopPropagation();
            closeFlyout();
            openItemNew(it);
          };
          row.appendChild(addBtn);
        }
        // 无开单权：对齐管家婆——只显示单据名，不出现「仅查看」字样（避免习惯撕裂）
        div.appendChild(row);
      });
      if (nav.id === 'ai_smart' && div.querySelectorAll('.fly-row').length === 0) return;
      body.appendChild(div);
    });
    fly.classList.add('on');
    fly.setAttribute('aria-hidden', 'false');
    const sheet = useMobileFlyoutSheet();
    showFlyoutSheet(sheet);
    if (sheet) {
      resetFlyoutPosition();
      if (!usePhoneShell()) openSide(false, true);
    } else {
      showFlyoutSheet(false);
      const anchor = opts.hoverBtn || navBtnFor(nav.id);
      if (anchor) positionFlyoutNear(anchor);
      else resetFlyoutPosition();
    }
  }

  function closeFlyout() {
    const fly = $('flyout');
    fly.classList.remove('on');
    fly.classList.remove('flyout-wide', 'flyout-flow', 'flyout-flow2', 'flyout-flow4', 'flyout-slim', 'flyout-fav');
    fly.removeAttribute('data-cols');
    fly.setAttribute('aria-hidden', 'true');
    showFlyoutSheet(false);
    if ($('flyFlowIco')) $('flyFlowIco').style.display = '';
    resetFlyoutPosition();
    flyPinnedNavId = '';
    setNavHot('');
    // 桌面端：关闭飞出层后恢复侧栏
    if (!isPhoneShell()) openSide(true);
  }

  async function openStockDataTool(id, title, restoreOnly) {
    const key = 'tool:' + id;
    tabCtx[key] = { title: title || id, toolId: id };
    ensureTab(key, title || id);
    activeTab = key;
    document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'soon'));
    renderTabs();
    const body = $('soonBody');
    if (id === 'cost_recalc') {
      body.innerHTML = `<div class="card"><h3>成本重算</h3>
        <p style="color:#64748b;font-size:13px">对齐管家婆「数据处理」：按近一年已过账进货，加权平均回写商品成本。</p>
        <div class="toolbar" style="margin:12px 0;gap:8px">
          <button type="button" class="btn-ghost" id="btnCostPreview">先预览</button>
          <button type="button" class="btn-red" id="btnCostRun">确认重算</button>
          <button type="button" class="btn-ghost" id="btnCostReport">查看成本报告</button>
        </div>
        <div id="costToolMsg" style="color:#64748b;font-size:13px;margin-bottom:8px"></div>
        <div class="table-wrap"><table class="gjp"><thead id="costToolHead"></thead><tbody id="costToolBody"></tbody></table></div>
      </div>`;
      const render = (j) => {
        $('costToolMsg').textContent = (j.note || '') + (j.dry_run ? ` · 预览 ${j.count || 0} 个SKU` : ` · 已更新 ${j.updated || 0} 个SKU`);
        $('costToolHead').innerHTML = '<tr><th>货号</th><th>品名</th><th>原成本</th><th>新成本</th><th>进货量</th></tr>';
        const tb = $('costToolBody');
        tb.innerHTML = '';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${r.sku || ''}</td><td>${r.name || ''}</td><td>${money(r.old_cost)}</td><td><strong>${money(r.new_cost)}</strong></td><td>${r.in_qty}</td>`;
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="5" class="empty">近一年无可用进货成本</td></tr>';
      };
      if ($('btnCostReport')) {
        $('btnCostReport').onclick = () => openItem({ id: 'cost_report', title: '成本重算报告', status: 'live' });
      }
      $('btnCostPreview').onclick = async () => {
        const j = await api('/api/erp/stock/cost-recalc?dry=1');
        if (!j.ok) { alert(j.error || '失败'); return; }
        render(j);
      };
      $('btnCostRun').onclick = async () => {
        if (!confirm('确认按进货加权平均重算成本？')) return;
        const j = await api('/api/erp/stock/cost-recalc', { method: 'POST', body: JSON.stringify({ dry_run: false }) });
        if (!j.ok) { alert(j.error || '失败'); return; }
        toast('成本已重算');
        render(j);
      };
      $('btnCostPreview').click();
      return;
    }
    body.innerHTML = `<div class="card"><h3>结存</h3>
      <p style="color:#64748b;font-size:13px">对齐管家婆「数据处理」：保存当前各仓库存账面快照，便于盘点前后对照。</p>
      <div class="toolbar" style="margin:12px 0">
        <button type="button" class="btn-red" id="btnClosingRun">生成结存快照</button>
      </div>
      <div id="closingMsg" style="color:#64748b;font-size:13px"></div>
      <div class="table-wrap" style="margin-top:10px"><table class="gjp"><thead><tr><th>时间</th><th>行数</th><th>存货金额</th></tr></thead><tbody id="closingBody"></tbody></table></div>
    </div>`;
    $('btnClosingRun').onclick = async () => {
      if (!confirm('生成当前结存快照？')) return;
      const j = await api('/api/erp/stock/closing', { method: 'POST', body: '{}' });
      if (!j.ok) { alert(j.error || '失败'); return; }
      toast('结存已保存');
      $('closingMsg').textContent = `${j.at || ''} · ${j.lines || 0} 行 · 金额 ${money(j.stock_amt)}`;
      const tb = $('closingBody');
      tb.innerHTML = '';
      (j.history || []).forEach((h) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${h.at || ''}</td><td>${h.sku_lines || 0}</td><td>${money(h.amt)}</td>`;
        tb.appendChild(tr);
      });
    };
  }

  const ADDON_MENU_IDS = new Set([
    'goods_combo','barcode_mgr','barcode_map','barcode_plan','goods_agree',
    'goods_unit','goods_spec','price_type','goods_nature',
    'rfid','r_paytong',
    's_device','s_migrate','s_fields','svc_buy','svc_mall','member_levels',
    'ws_list','ws_map','ws_order','ws_after','ws_out','ws_in',
    'sms_mass','sms_push','sms_sign','sms_tpl','sms_pkg','sms_set','sms_vol','sms_detail',
  ]);

  function openItem(it) {
    if (!it) {
      openStubTab('soon', '功能', `<div class="card"><h3>功能</h3><p>未指定入口。</p></div>`);
      return;
    }
    // 任一菜单打开都抬高登录世代，阻止 enterApp 收尾 showTab('home') 冲页
    _enterGen += 1;
    const id = String(it.id || '');
    const title = String(it.title || '');
    // 原顶栏快捷：消息 / 资金周转 / 帮助 / 吸收管家婆（现挂在 AI智管「快捷入口」）
    if (id === 'smart_msg') {
      showMsgCenter();
      return;
    }
    if (id === 'smart_fund_turn') {
      openReportTab('r_cashflow', '现金流量表', 'cashflow');
      return;
    }
    if (id === 'smart_help') {
      return openSmartModule({ module: 'onboard', title: '新手入门', id: 'svc_guide' });
    }
    if (id === 'absorb_gjp') {
      runAbsorbGjp();
      return;
    }
    // 合同盖章new：销售飞出入口必须接到真功能（勿落「已挂菜单」占位）
    if (
      id === 'contract_seal_new'
      || id === 'smart_seal'
      || it.module === 'seal'
      || title.indexOf('合同盖章') >= 0
    ) {
      return openSmartModule({
        module: 'seal',
        title: title || '合同盖章new',
        id: id || 'contract_seal_new',
        blurb: it.blurb || '网页盖章 · 与手机 App 同章库',
      });
    }
    // 其它智管技能（可从飞出挂入）
    const SMART_MODS = { todo: 1, report: 1, payroll: 1, sales: 1, cash: 1, command: 1, org: 1, ai_order: 1, advisor: 1, wish_pool: 1, seal: 1, onboard: 1, ai_center: 1, ai_sales: 1, smart_quote: 1, smart_slow: 1 };
    const SMART_ID_MOD = {
      smart_todo: 'todo', smart_report: 'report', smart_payroll: 'payroll', smart_sales: 'sales',
      smart_cash: 'cash', smart_command: 'command', smart_org: 'org', smart_ai_order: 'ai_order',
      smart_advisor: 'advisor', smart_wish_pool: 'wish_pool', smart_seal: 'seal', smart_onboard: 'onboard', smart_ai_center: 'ai_center',
      smart_ai_sales: 'ai_sales', smart_quote: 'smart_quote', smart_slow: 'smart_slow',
    };
    const smartMod = (it.module && SMART_MODS[it.module]) ? it.module : (SMART_ID_MOD[id] || '');
    if (smartMod === 'ai_center' || id === 'smart_ai_center') {
      ensureTab('aiCenter', 'AI组织中枢');
      showTab('aiCenter');
      loadAiCenter('board');
      return;
    }
    if (smartMod) {
      return openSmartModule({ module: smartMod, title: title || smartMod, id: id, blurb: it.blurb || '' });
    }
    if (id === 'smart_ai_order' || it.module === 'ai_order') {
      return openSmartModule({ module: 'ai_order', title: title || 'AI助手录单', id: id || 'smart_ai_order', blurb: it.blurb || '' });
    }
    if (id === 'goods_list') {
      ensureTab('goods', '商品信息'); showTab('goods'); loadGoodsCategories(); loadGoods(); return;
    }
    if (id === 'drafts') {
      openDocsListTab('drafts', '业务草稿', '', 'draft', '', '');
      return;
    }
    if (id === 'history') {
      openDocsListTab('history', '经营历程', '', '', '', '');
      return;
    }
    if (id === 'stock_query' || id === 'r_stock') {
      ensureTab('stock', '库存查询'); showTab('stock');
      window._stockOnlyNeg = false;
      if ($('btnStockNegOnly')) $('btnStockNegOnly').classList.remove('on');
      renderStockCatTree(); loadStock(); return;
    }
    if (id === 'stock_warning' || id === 'inventory_warning') {
      ensureTab('stock_warn', '库存预警'); showTab('stock_warn'); loadStockWarn(); return;
    }
    if (id === 'stock_warn_stats' || id === 'inventory_warning_stats') {
      ensureTab('stock_warn', '库存预警统计'); showTab('stock_warn');
      if ($('stockWarnTitle')) $('stockWarnTitle').textContent = '库存预警统计';
      loadStockWarn({ statsMode: true }); return;
    }
    if (id === 'product_sales_analysis') {
      reportPeriod = 'month'; reportSaDim = 'product'; syncReportPeriodSeg();
      openReportTab(id, '商品销售分析', 'sales_analysis', false); return;
    }
    if (id === 'customer_sales_analysis') {
      reportPeriod = 'month'; reportSaDim = 'partner'; syncReportPeriodSeg();
      openReportTab(id, '客户销售分析', 'sales_analysis', false); return;
    }
    if (id === 'product_purchase_analysis') {
      reportPeriod = 'month'; reportSaDim = 'product'; syncReportPeriodSeg();
      openReportTab(id, '商品进货分析', 'purchase_analysis', false); return;
    }
    if (id === 'slow_moving' || id === 'r_slow_moving' || id === 'unsold') {
      openReportTab('slow_moving', '滞销/未销售分析', 'slow_moving', false); return;
    }
    if (id === 'stock_abc' || id === 'r_stock_abc') {
      openReportTab('stock_abc', '库存ABC分析', 'stock_abc', false); return;
    }
    if (id === 'negative_stock' || id === 'r_neg_stock' || id === 'stock_negative') {
      openReportTab('negative_stock', '负库存查询', 'negative_stock', false); return;
    }
    if (id === 'zero_stock' || id === 'r_zero_stock' || id === 'stock_zero') {
      openReportTab('zero_stock', '零库存查询', 'zero_stock', false); return;
    }
    if (id === 'r_purchase_rank' || id === 'purchase_rank') {
      openReportTab('r_purchase_rank', '进货排行报表', 'r_purchase_rank', false); return;
    }
    if (id === 'r_supplier_rank' || id === 'supplier_rank') {
      openReportTab('r_supplier_rank', '供应商排行报表', 'r_supplier_rank', false); return;
    }
    if (ARCH_MENU[id]) {
      openArchivePage(ARCH_MENU[id], it.title || ARCH_TITLES[ARCH_MENU[id]]);
      return;
    }
    if (id === 'stock_dist' || id === 'r_dist' || id === 'r_stock_dist') {
      openReportTab('stock_dist', '库存分布表', 'stock_dist', false); return;
    }
    if (id === 'warehouse_summary' || id === 'r_wh_summary') {
      openReportTab('warehouse_summary', '仓库库存汇总', 'warehouse_summary', false); return;
    }
    if (id === 'r_customer_rank' || id === 'customer_rank') {
      openReportTab('r_customer_rank', '客户排行报表', 'r_customer_rank', false); return;
    }
    if (id === 'r_return_rank' || id === 'return_rank' || id === 'sales_return_rank') {
      openReportTab('r_return_rank', '销售退货排行', 'r_return_rank', false); return;
    }
    if (id === 'r_purchase_return_rank' || id === 'purchase_return_rank') {
      openReportTab('r_purchase_return_rank', '进货退货排行', 'r_purchase_return_rank', false); return;
    }
    if (id === 'r_gross_rank' || id === 'gross_rank' || id === 'profit_rank') {
      openReportTab('r_gross_rank', '毛利排行报表', 'r_gross_rank', false); return;
    }
    if (id === 'r_receipt_stats' || id === 'receipt_stats') {
      openReportTab('r_receipt_stats', '收款统计', 'r_receipt_stats', false); return;
    }
    if (id === 'r_payment_stats' || id === 'payment_stats') {
      openReportTab('r_payment_stats', '付款统计', 'r_payment_stats', false); return;
    }
    if (id === 'r_open_orders' || id === 'open_orders' || id === 'unfinished_orders') {
      openReportTab('r_open_orders', '未完成订单表', 'r_open_orders', false); return;
    }
    if (id === 'turnover' || id === 'r_turn') {
      openReportTab(id, it.title || '库存周转率报表', 'turnover', false);
      return;
    }
    if (id === 'stock_aging' || id === 'r_stock_age') {
      openReportTab(id, it.title || '库存库龄分析', 'stock_aging', false);
      return;
    }
    if (id === 'r_transfer') {
      openReportTab('r_transfer', '移仓单统计', 'flow_stats', false, { flowType: 'stock_transfer' });
      return;
    }
    if (id === 'r_other_io') {
      openReportTab('r_other_io', '其他出入库统计', 'flow_stats', false, { flowType: 'other_io' });
      return;
    }
    if (id === 'goods_category') {
      openReportTab('goods_category', '商品分类', 'goods_category', false);
      return;
    }
    if (id === 'quick_sale') {
      ensureTab('home', '常用'); showTab('home');
      if ($('qsProduct')) $('qsProduct').focus();
      return;
    }
    if (id === 'customer_list') {
      openPartnersTab('customer', '客户');
      return;
    }
    if (id === 'supplier_list') {
      openPartnersTab('supplier', '供应商');
      return;
    }
    if (id === 'customer_category' || id === 'supplier_category') {
      openPartnerClass(id === 'supplier_category' ? 'supplier' : 'customer', it.title || id);
      return;
    }
    if (id === 'doc_stats') {
      openReportTab('doc_stats', '单据综合统计', 'doc_stats', false);
      return;
    }
    if (id === 'r_expense') {
      openReportTab('r_expense', '费用报表', 'r_expense', false);
      return;
    }
    if (id === 'operator') {
      ensureTab('operators', '操作员'); showTab('operators'); loadOperators(); return;
    }
    if (id === 'salesperson') {
      ensureTab('salespeople', '业务员'); showTab('salespeople'); loadSalespeople(); return;
    }
    if (id === 'brand' || id === 'price_level' || id === 'stock_history' || id === 'r_stock_hist'
        || id === 'r_sales_perf' || id === 'r_repurchase' || id === 'r_op_daily' || id === 'r_tier' || id === 'r_income'
        || id === 'r_partner_stats' || id === 'r_profit_analysis' || id === 'r_sale_profit' || id === 'r_sale_multi' || id === 'r_acct_io_old'
        || id === 'r_psi' || id === 'r_customer_analysis' || id === 'r_dist_analysis'
        || id === 'r_gift' || id === 'r_share_hist' || id === 'r_expense') {
      let mode = id;
      let borrowed = false;
      if (id === 'r_customer_analysis') { mode = 'r_customer_analysis'; borrowed = false; }
      if (id === 'r_profit_analysis' || id === 'r_sale_profit') { mode = 'r_profit_analysis'; borrowed = false; }
      if (id === 'r_sale_multi') { mode = 'r_sale_multi'; borrowed = false; }
      openReportTab(id, it.title || id, mode, borrowed);
      return;
    }
    if (id === 'r_price_track') {
      openPriceTrackTab();
      return;
    }
    if (id === 'r_inbound_stats') {
      openReportTab('r_inbound_stats', '进货单统计', 'flow_stats', false, { flowType: 'inbound' });
      return;
    }
    if (id === 'r_outbound_stats') {
      openReportTab('r_outbound_stats', '销售单统计', 'flow_stats', false, { flowType: 'outbound' });
      return;
    }
    if (id === 'r_other_in_stats') {
      openReportTab('r_other_in_stats', '其他入库单统计', 'flow_stats', false, { flowType: 'other_in' });
      return;
    }
    if (id === 'r_other_out_stats') {
      openReportTab('r_other_out_stats', '其他出库单统计', 'flow_stats', false, { flowType: 'other_out' });
      return;
    }
    if (id === 'cost_recalc' || id === 'closing') {
      openStockDataTool(id, it.title || id);
      return;
    }
    if (id === 'cost_report' || id === 'r_cost_report') {
      openReportTab('cost_report', '成本重算报告', 'cost_report', false);
      return;
    }
    if (id === 'price_adjust' || id === 'asm_stats' || id === 'asm_doc' || id === 'cost_adjust' || id === 'batch_check') {
      if (id === 'asm_stats') {
        openReportTab('asm_stats', '拆装单统计', 'flow_stats', false, { flowType: 'asm_stats', flowTag: '[拆装]' });
        return;
      }
      const map = {
        price_adjust: { type: 'stock_adjust', tag: '[调价]', label: '调价单' },
        asm_doc: { type: 'stock_adjust', tag: '[拆装]', label: '拆装单' },
        cost_adjust: { type: 'stock_adjust', tag: '[成本调整]', label: '成本调整单' },
        batch_check: { type: 'stock_check', tag: '[分量盘点]', label: '分量盘点单' },
      }[id];
      openDocsListTab(id, map.label, map.type, '', map.tag, map.label);
      return;
    }
    if (id === 's_basic' || id === 's_doc') {
      openSettingsHub(id, it.title || id);
      return;
    }
    if (id === 'svc_guide' || id === 'smart_onboard') {
      return openSmartModule({
        module: 'onboard',
        title: title || '新手入门',
        id: id || 'svc_guide',
        blurb: '建档案 → 录期初 → 做业务 → 看报表',
      });
    }
    if (id === 's_backup' || id === 's_init') {
      openArchiveOrGuide(id, it.title || id);
      return;
    }
    if (ADDON_MENU_IDS.has(id)) {
      return openAddonPage(id, it.title || id);
    }
    if (it.doc_type || ['so','outbound','po','inbound','receipt','payment','pre_receipt','pre_payment','writeoff','sales_return','purchase_return','other_expense','other_income','voucher','transfer','acct_adjust','other_in','other_out','stock_transfer','stock_check','stock_adjust'].includes(id)) {
      const dtype = it.doc_type || id;
      openDocsListTab(id || dtype, it.title || dtype, dtype, '', '', it.title || '');
      return;
    }
    if (id === 'customer_recon' || id === 'supplier_recon' || id === 'sales_analysis' || id === 'purchase_analysis' || id === 'so_exec' || id === 'po_exec' || id === 'r_so_exec' || id === 'r_po_exec' || id === 'r_overdue' || id === 'overdue_arap'
        || id === 'r_purchase_trend' || id === 'r_purchase_detail' || id === 'r_po_track'
        || id === 'r_sales_daily' || id === 'r_sales_rank' || id === 'r_sales_detail'
        || id === 'r_balance' || id === 'r_pl' || id === 'r_cf' || id === 'r_so_track'
        || id === 'r_other_io') {
      if (id === 'r_other_io') {
        openReportTab('r_other_io', '其他出入库统计', 'flow_stats', false, { flowType: 'other_io' });
        return;
      }
      let mode = id;
      let borrowed = false;
      if (id === 'r_so_exec' || id === 'r_so_track') { mode = 'so_exec'; borrowed = false; }
      if (id === 'r_po_exec' || id === 'r_po_track') { mode = 'po_exec'; borrowed = false; }
      if (id === 'r_overdue' || id === 'overdue_arap') { mode = 'overdue_arap'; borrowed = false; }
      if (id === 'r_purchase_trend') { mode = 'r_purchase_trend'; borrowed = false; }
      if (id === 'r_purchase_detail') { mode = 'r_purchase_detail'; borrowed = false; }
      if (id === 'r_sales_daily') { mode = 'r_sales_daily'; }
      if (id === 'r_sales_rank') { mode = 'r_sales_rank'; }
      if (id === 'r_sales_detail') { mode = 'r_sales_detail'; }
      // 销售/进货分析：独立期间，默认本月（对齐管家婆；勿再强制全部）
      if (mode === 'sales_analysis' || mode === 'purchase_analysis' || id === 'sales_analysis' || id === 'purchase_analysis') {
        reportPeriod = 'month';
        reportSaDim = (mode === 'sales_analysis' || id === 'sales_analysis') ? 'partner' : reportSaDim;
        syncReportPeriodSeg();
      }
      openReportTab(id, it.title || id, mode, borrowed);
      return;
    }
    if (id === 'return_rate') {
      ensureTab('return_rate', '退换货设置');
      showTab('return_rate');
      loadReturnRate();
      return;
    }
    if (id === 'gjp_sync_passthru') {
      showGjpSyncStatus();
      return;
    }
    openStubTab(id, it.title || id, `<div class="card"><h3>${it.title || id}</h3><p>已挂菜单，业务页后续接通。</p></div>`);
  }

  async function openAddonPage(id, title, restoreOnly) {
    const seq = ++_soonLoadSeq;
    const key = 'soon:' + id;
    tabCtx[key] = { title: title || id, addonId: id };
    ensureTab(key, title || id);
    activeTab = key;
    document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'soon'));
    renderTabs();
    const body = $('soonBody');
    body.dataset.loadSeq = String(seq);
    body.innerHTML = `<div class="card"><p style="color:#64748b">加载 ${title || id}…</p></div>`;
    const j = await api('/api/erp/addon?kind=' + encodeURIComponent(id)).catch((e) => ({ ok: false, error: e.message || '加载失败' }));
    if (body.dataset.loadSeq !== String(seq)) return;
    if (!j || j.ok === false) {
      body.innerHTML = `<div class="card"><h3>${title || id}</h3><p style="color:#b91c1c">${(j && j.error) || '加载失败'}</p></div>`;
      return;
    }
    const cols = j.columns || [];
    const labels = j.labels || {};
    const rows = j.rows || [];
    const th = cols.map((c) => `<th>${labels[c] || c}</th>`).join('') + (j.can_add === false ? '' : '<th>操作</th>');
    const trs = rows.length
      ? rows.map((r) => {
          const tds = cols.map((c) => `<td>${String(r[c] != null ? r[c] : '').replace(/</g, '&lt;')}</td>`).join('');
          const del = j.can_add === false
            ? ''
            : `<td><button type="button" class="btn-ghost btn-addon-del" data-id="${r.id || ''}">删除</button></td>`;
          return `<tr>${tds}${del}</tr>`;
        }).join('')
      : `<tr><td colspan="${cols.length + 1}" style="color:#64748b">暂无数据，可在下方新增</td></tr>`;
    let form = '';
    if (j.can_add !== false) {
      const fields = cols.map((c) => {
        const multi = c === 'content' || c === 'phones' || c === 'skus';
        if (multi) {
          return `<label style="display:flex;flex-direction:column;gap:4px;min-width:200px;flex:1">${labels[c] || c}
            <textarea class="addon-f" data-k="${c}" rows="2" style="width:100%"></textarea></label>`;
        }
        return `<label style="display:flex;flex-direction:column;gap:4px;min-width:140px">${labels[c] || c}
          <input class="addon-f" data-k="${c}" style="min-width:140px"/></label>`;
      }).join('');
      form = `<div style="margin-top:14px;padding-top:12px;border-top:1px solid #e2e8f0">
        <h4 style="margin:0 0 8px">新增 / 保存</h4>
        <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end">${fields}
          <button type="button" class="btn-red" id="btnAddonSave">保存</button>
        </div>
        <p style="color:#64748b;font-size:12px;margin:8px 0 0">${j.note || ''}</p>
      </div>`;
    } else {
      form = `<p style="color:#64748b;font-size:12px;margin:12px 0 0">${j.note || '只读统计'}</p>`;
    }
    body.innerHTML = `<div class="card">
      <h3>${j.title || title || id}</h3>
      <p style="color:#64748b;font-size:13px;margin:0 0 10px">已嫁接本机模块 · 共 ${rows.length} 条</p>
      <div style="overflow:auto"><table class="data"><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table></div>
      ${form}
    </div>`;
    body.querySelectorAll('.btn-addon-del').forEach((btn) => {
      btn.onclick = async () => {
        if (!confirm('确认删除？')) return;
        const r = await api('/api/erp/addon', {
          method: 'POST',
          body: JSON.stringify({ kind: id, action: 'delete', id: btn.getAttribute('data-id') }),
        }).catch((e) => ({ ok: false, error: e.message }));
        if (r && r.ok === false) alert(r.error || '删除失败');
        else openAddonPage(id, title);
      };
    });
    if ($('btnAddonSave')) {
      $('btnAddonSave').onclick = async () => {
        const payload = { kind: id, action: 'upsert' };
        body.querySelectorAll('.addon-f').forEach((el) => {
          payload[el.getAttribute('data-k')] = el.value;
        });
        const r = await api('/api/erp/addon', { method: 'POST', body: JSON.stringify(payload) })
          .catch((e) => ({ ok: false, error: e.message }));
        if (r && r.ok === false) alert(r.error || '保存失败');
        else openAddonPage(id, title);
      };
    }
  }

  // —— 基础设置（管家婆 OSParameter 全树）——
  let _osSettings = null;
  let _osNav = 'basic'; // basic | product_pick | print_rwx | industry | company
  let _osTab = 'archive'; // depends on nav
  let _osLoadSeq = 0;

  const OS_NAV = [
    { id: 'basic', title: '基础设置' },
    { id: 'product_pick', title: '选择商品参数设置' },
    { id: 'print_rwx', title: '任我行打印设置' },
    { id: 'industry', title: '行业特性' },
    { id: 'company', title: '公司信息' },
  ];
  const OS_TABS = {
    basic: [
      { id: 'archive', title: '档案设置' },
      { id: 'psi', title: '进销存设置' },
      { id: 'general', title: '通用设置' },
    ],
    industry: [
      { id: 'general', title: '通用' },
      { id: 'apparel', title: '服装' },
      { id: 'hardware', title: '五金建材' },
      { id: 'douyin', title: '抖店' },
      { id: 'face', title: '会员人脸识别' },
    ],
  };

  function openOsSettings(nav, tab) {
    _osNav = nav || 'basic';
    if (tab) _osTab = tab;
    else if (_osNav === 'basic') _osTab = 'archive';
    else if (_osNav === 'industry') _osTab = 'general';
    else _osTab = '';
    const key = 'os_settings';
    tabCtx[key] = { title: '基础设置', nav: _osNav, tab: _osTab };
    ensureTab(key, '基础设置');
    showTab(key);
  }

  function _osGet(path, fallback) {
    const parts = String(path || '').split('.');
    let cur = _osSettings;
    for (const p of parts) {
      if (!cur || typeof cur !== 'object') return fallback;
      cur = cur[p];
    }
    return cur == null ? fallback : cur;
  }

  function _osSet(path, value) {
    const parts = String(path || '').split('.');
    if (!_osSettings) _osSettings = {};
    let cur = _osSettings;
    for (let i = 0; i < parts.length - 1; i++) {
      const p = parts[i];
      if (!cur[p] || typeof cur[p] !== 'object') cur[p] = {};
      cur = cur[p];
    }
    cur[parts[parts.length - 1]] = value;
  }

  function _osRadio(label, path, options, hint) {
    const cur = _osGet(path, options[0] && options[0].v);
    const opts = options.map((o) => {
      const checked = String(cur) === String(o.v) ? 'checked' : '';
      return `<label class="os-radio"><input type="radio" name="${path}" value="${o.v}" ${checked}/> ${o.t}</label>`;
    }).join('');
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl">${opts}${hint ? `<div class="os-hint">${hint}</div>` : ''}</div>
    </div>`;
  }

  function _osToggle(label, path, onText, offText, hint) {
    const on = !!_osGet(path, false);
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl">
        <label class="os-radio"><input type="radio" name="${path}" value="1" ${on ? 'checked' : ''}/> ${onText || '启用'}</label>
        <label class="os-radio"><input type="radio" name="${path}" value="0" ${!on ? 'checked' : ''}/> ${offText || '不启用'}</label>
        ${hint ? `<div class="os-hint">${hint}</div>` : ''}
      </div>
    </div>`;
  }

  function _osNumber(label, path, suffix, hint) {
    const v = _osGet(path, 0);
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl">
        <span class="os-inline">${suffix ? suffix.replace('{n}', `<input type="number" class="os-num" data-path="${path}" value="${v}"/>`) : `<input type="number" class="os-num" data-path="${path}" value="${v}"/>`}</span>
        ${hint ? `<div class="os-hint">${hint}</div>` : ''}
      </div>
    </div>`;
  }

  function _osSelect(label, path, options) {
    const cur = _osGet(path, options[0] && options[0].v);
    const opts = options.map((o) => `<option value="${o.v}" ${String(cur) === String(o.v) ? 'selected' : ''}>${o.t}</option>`).join('');
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl"><select class="os-select" data-path="${path}">${opts}</select></div>
    </div>`;
  }

  function _osChecks(label, path, options) {
    const cur = _osGet(path, []) || [];
    const set = new Set(cur.map(String));
    const opts = options.map((o) => {
      const checked = set.has(String(o.v)) ? 'checked' : '';
      return `<label class="os-check"><input type="checkbox" data-path="${path}" value="${o.v}" ${checked}/> ${o.t}</label>`;
    }).join('');
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl os-checks">${opts}</div>
    </div>`;
  }

  function _osText(label, path, multiline) {
    const v = _osGet(path, '') || '';
    if (multiline) {
      return `<div class="os-row" data-path="${path}">
        <div class="os-lab">${label}</div>
        <div class="os-ctl"><textarea class="os-text" data-path="${path}" rows="3">${String(v).replace(/</g, '&lt;')}</textarea></div>
      </div>`;
    }
    return `<div class="os-row" data-path="${path}">
      <div class="os-lab">${label}</div>
      <div class="os-ctl"><input type="text" class="os-text" data-path="${path}" value="${String(v).replace(/"/g, '&quot;')}"/></div>
    </div>`;
  }

  function renderOsNav() {
    const side = $('osSideNav');
    if (!side) return;
    side.innerHTML = `<div class="os-side-title">基础设置</div>` + OS_NAV.map((n) =>
      `<button type="button" class="os-side-item${n.id === _osNav ? ' on' : ''}" data-os-nav="${n.id}">${n.title}</button>`
    ).join('');
    side.querySelectorAll('[data-os-nav]').forEach((b) => {
      b.onclick = () => {
        _osNav = b.dataset.osNav;
        if (_osNav === 'basic') _osTab = 'archive';
        else if (_osNav === 'industry') _osTab = 'general';
        else _osTab = '';
        renderOsAll();
      };
    });
  }

  function renderOsTabs() {
    const tabs = $('osTabs');
    if (!tabs) return;
    const list = OS_TABS[_osNav] || [];
    if (!list.length) {
      tabs.hidden = true;
      tabs.innerHTML = '';
      return;
    }
    tabs.hidden = false;
    tabs.innerHTML = list.map((t) =>
      `<button type="button" class="os-tab${t.id === _osTab ? ' on' : ''}" data-os-tab="${t.id}">${t.title}</button>`
    ).join('');
    tabs.querySelectorAll('[data-os-tab]').forEach((b) => {
      b.onclick = () => { _osTab = b.dataset.osTab; renderOsAll(); };
    });
  }

  function renderOsBody() {
    const body = $('osBody');
    if (!body || !_osSettings) return;
    let html = '';
    if (_osNav === 'basic' && _osTab === 'archive') {
      html = `
        ${_osRadio('档案名称是否允许重复：', 'basic.archive.dup_name', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        ${_osRadio('商品条码是否允许重复：', 'basic.archive.dup_barcode', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        ${_osNumber('客户复购异常天数：', 'basic.archive.repurchase_days', '近 {n} 天未成交的客户为复购异常客户', '<a href="#" id="osRepurchaseByCust">按客户分类设置复购异常天数</a>')}
        ${_osRadio('是否默认启用客户应收控制：', 'basic.archive.ar_control_default', [
          { v: 'off', t: '不启用' }, { v: 'on', t: '启用' },
        ])}`;
    } else if (_osNav === 'basic' && _osTab === 'psi') {
      html = `
        <div class="os-section-title">「买过」标签</div>
        ${_osRadio('销售单据「买过」标签：', 'basic.psi.bought_tag_sales_doc', [
          { v: 'hide', t: '不显示' }, { v: 'show_no_print', t: '显示不打印' }, { v: 'show_print', t: '显示并打印' },
        ])}
        ${_osRadio('销售退货单「买过」标签：', 'basic.psi.bought_tag_sales_return', [
          { v: 'hide', t: '不显示' }, { v: 'show_no_print', t: '显示不打印' }, { v: 'show_print', t: '显示并打印' },
        ])}
        ${_osRadio('销售订单「买过」标签：', 'basic.psi.bought_tag_sales_order', [
          { v: 'hide', t: '不显示' }, { v: 'show_no_print', t: '显示不打印' }, { v: 'show_print', t: '显示并打印' },
        ])}
        ${_osRadio('「买过」记录位置：', 'basic.psi.bought_tag_level', [
          { v: 'spu', t: '商品级(SPU)' }, { v: 'sku', t: '规格级(SKU)' },
        ])}
        ${_osRadio('是否允许未购买的商品退货：', 'basic.psi.allow_unbought_return', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        ${_osRadio('是否允许价格低于成本价出库：', 'basic.psi.allow_below_cost', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        <div class="os-box">
          ${_osToggle('默认带入上次价格(跟踪价)：', 'basic.psi.bring_last_price', '启用', '不启用', '启用后开单自动带入该往来方最近成交价（与价格跟踪报表同源）。')}
          ${_osRadio('跟踪模式：', 'basic.psi.track_mode', [
            { v: 'spec_unit', t: '按规格/单位跟踪' }, { v: 'product', t: '按商品跟踪' },
          ])}
          ${_osRadio('跟踪价格计算方式：', 'basic.psi.track_calc', [
            { v: 'discounted_unit', t: '计算折后单价' }, { v: 'discount', t: '计算折扣' },
          ])}
          ${_osRadio('销售类单据控制方案：', 'basic.psi.sales_track_scheme', [
            { v: 'show_autofill', t: '显示并自动带入到单价输入框' },
            { v: 'show_only', t: '仅显示不带入' },
            { v: 'autofill_quiet', t: '自动带入不提示' },
            { v: 'off', t: '不跟踪' },
          ])}
          ${_osRadio('进货类单据控制方案：', 'basic.psi.purchase_track_scheme', [
            { v: 'show_autofill', t: '显示并自动带入到单价输入框' },
            { v: 'show_only', t: '仅显示不带入' },
            { v: 'autofill_quiet', t: '自动带入不提示' },
            { v: 'off', t: '不跟踪' },
          ])}
          ${_osToggle('是否跟踪秒杀商品价格：', 'basic.psi.track_flash_sale', '跟踪', '不跟踪')}
        </div>
        ${_osRadio('整单优惠是否分摊到商品：', 'basic.psi.amortize_order_discount', [
          { v: 'none', t: '不分摊' }, { v: 'to_product', t: '分摊到商品' },
        ])}
        ${_osToggle('销售进货单据显示价格类型：', 'basic.psi.show_price_type_on_order', '显示', '不显示')}
        ${_osToggle('成本重算成本异常是否允许继续计算：', 'basic.psi.allow_cost_recalc_on_error', '允许', '不允许')}
        ${_osToggle('物流码：', 'basic.psi.logistics_code', '启用', '不启用')}
        ${_osToggle('是否允许下游入库时获取商品档案「零售价」：', 'basic.psi.allow_downstream_retail_price', '允许', '不允许')}
        ${_osSelect('可用库存计算口径：', 'basic.psi.avail_stock_formula', [
          { v: 'realtime', t: '可用库存 = 实时库存' },
          { v: 'realtime_minus_order', t: '可用库存 = 实时库存 − 订单占用' },
        ])}
        ${_osRadio('订单转单是否允许超收/超发：', 'basic.psi.allow_order_over_exec', [
          { v: 'deny', t: '不允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'allow', t: '允许' },
        ], '进货订单超收 / 销售订单超发；默认不允许，对标管家婆订单执行控制。')}`;
    } else if (_osNav === 'basic' && _osTab === 'general') {
      html = `
        ${_osSelect('数量小数位：', 'basic.general.qty_decimals', [
          { v: 0, t: '0位' }, { v: 1, t: '1位' }, { v: 2, t: '2位' }, { v: 3, t: '3位' }, { v: 4, t: '4位' },
        ])}
        ${_osSelect('单价小数位：', 'basic.general.price_decimals', [
          { v: 2, t: '2位' }, { v: 3, t: '3位' }, { v: 4, t: '4位' }, { v: 6, t: '6位' },
        ])}
        ${_osSelect('金额小数位：', 'basic.general.amount_decimals', [
          { v: 2, t: '2位' }, { v: 3, t: '3位' }, { v: 4, t: '4位' },
        ])}
        ${_osSelect('折扣小数位：', 'basic.general.discount_decimals', [
          { v: 0, t: '0位' }, { v: 1, t: '1位' }, { v: 2, t: '2位' }, { v: 4, t: '4位' },
        ])}
        ${_osRadio('是否允许负库存：', 'basic.general.allow_negative_stock', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        ${_osRadio('是否允许单据商品金额为0：', 'basic.general.allow_zero_amount', [
          { v: 'allow', t: '允许' }, { v: 'allow_prompt', t: '允许并提示' }, { v: 'deny', t: '不允许' },
        ])}
        ${_osChecks('商品金额为0提示点：', 'basic.general.zero_amount_prompt_at', [
          { v: 'draft', t: '存草稿' }, { v: 'post', t: '审核/过账' },
        ])}
        ${_osChecks('开单商品查询：', 'basic.general.product_search_fields', [
          { v: 'name', t: '名称' }, { v: 'code', t: '编号' }, { v: 'barcode', t: '条码' }, { v: 'mem', t: '助记符' },
          { v: 'spec', t: '规格' }, { v: 'model', t: '型号' }, { v: 'brand', t: '品牌' },
          { v: 'supplier', t: '默认供应商(仅弹窗)' }, { v: 'spec_name', t: '商品规格名称' },
          { v: 'length', t: '长' }, { v: 'width', t: '宽' }, { v: 'height', t: '高' }, { v: 'weight', t: '重量' },
        ])}
        ${_osToggle('开单商品重复提示：', 'basic.general.dup_product_prompt', '提示', '不提示')}
        ${_osToggle('AI开单功能：', 'basic.general.ai_billing', '启用', '不启用')}
        ${_osChecks('不同状态的单据突出颜色显示：', 'basic.general.doc_status_colors', [
          { v: 'draft', t: '草稿' }, { v: 'pending_post', t: '待过账' }, { v: 'posted', t: '已过账' },
          { v: 'settled', t: '已结算' }, { v: 'red_dashed', t: '红冲' }, { v: 'pending_audit', t: '待审核' },
          { v: 'rejected', t: '已驳回' },
        ])}
        ${_osChecks('单据商品不同库存突出颜色显示：', 'basic.general.stock_status_colors', [
          { v: 'has_stock', t: '有库存' }, { v: 'zero', t: '0库存' }, { v: 'negative', t: '负库存' },
        ])}
        ${_osToggle('MYI-AI数智天团：', 'basic.general.myi_ai', '启用', '不启用')}
        ${_osRadio('物流单打印/轨迹查询方式：', 'basic.general.logistics_provider', [
          { v: 'kuaidi100', t: '快递100' }, { v: 'kuaidiniao', t: '快递鸟' }, { v: 'douyin', t: '抖音' },
        ], '选择快递100/快递鸟后，销售单与网店订单可打物流单并查轨迹。')}
        ${_osToggle('开单扫序列号重复提示音：', 'basic.general.serial_dup_beep', '启用', '不启用')}
        ${_osRadio('多次添加同一商品显示方式：', 'basic.general.same_product_display', [
          { v: 'merge', t: '合并显示' }, { v: 'separate', t: '分行显示' },
        ])}
        ${_osToggle('库龄计算：', 'basic.general.stock_aging', '启用', '不启用')}
        ${_osToggle('启用RFID：', 'basic.general.rfid', '启用', '不启用')}
        ${_osToggle('是否启用客户销售多折扣：', 'basic.general.multi_customer_discount', '启用', '不启用', '启用后将覆盖客户档案默认折扣与统一定价。')}
        ${_osRadio('选择打印管理器：', 'basic.general.print_manager', [
          { v: 'default', t: '默认' }, { v: 'online', t: '在线打印' }, { v: 'rwx', t: '任我行打印管理器' },
        ])}`;
    } else if (_osNav === 'product_pick') {
      html = `
        <div class="os-section-title">| 选择商品参数设置</div>
        ${_osToggle('进货类单据选择商品默认带入供应商：', 'product_pick.purchase_bring_supplier', '带入基本信息所选供应商', '不带入基本信息所选供应商')}
        ${_osToggle('开单定位到所选商品：', 'product_pick.locate_selected', '启用', '不启用')}
        ${_osRadio('选择商品模式：', 'product_pick.pick_mode', [
          { v: 'product', t: '商品模式' }, { v: 'detail', t: '明细模式' },
        ])}
        ${_osRadio('弹窗多单位多规格商品上屏方式：', 'product_pick.popup_spec_mode', [
          { v: 'combo', t: '规格组合上屏' }, { v: 'product', t: '商品上屏' },
        ], '规格组合上屏：未选规格时，按全部规格×单位组合上屏，数量默认1。')}
        ${_osRadio('弹窗多单位商品选择方式：', 'product_pick.popup_multi_unit', [
          { v: 'multi', t: '多选' }, { v: 'single', t: '单选' },
        ])}
        ${_osRadio('弹窗副单位商品选择方式：', 'product_pick.popup_sub_unit', [
          { v: 'select', t: '选择单位' }, { v: 'none', t: '不选单位' },
        ])}
        ${_osRadio('下拉框多单位/多规格商品选择方式：', 'product_pick.dropdown_spec_mode', [
          { v: 'combo', t: '规格组合上屏' }, { v: 'product', t: '商品上屏' }, { v: 'pick', t: '选择商品' },
        ], '选择商品：选中后弹出数量录入窗。')}`;
    } else if (_osNav === 'print_rwx') {
      const row = (lab, path, ckPath) => `
        <div class="os-print-block">
          ${_osRadio(lab, path, [
            { v: 'multi_landscape', t: '多行横排' },
            { v: 'header_multi', t: '横排规格打印在表头多行显示' },
            { v: 'header_single', t: '横排规格打印在表头单行显示' },
          ])}
          ${_osToggle('显示所有规格', ckPath, '是', '否')}
        </div>`;
      html = `
        <div class="os-section-title">| 横排打印功能设置</div>
        <div class="os-alert">该功能只能在系统设置横排下对任我行打印管理器生效</div>
        ${row('销售单据打印控制：', 'print_rwx.sales', 'print_rwx.sales_show_all_spec')}
        ${row('进货单据打印控制：', 'print_rwx.purchase', 'print_rwx.purchase_show_all_spec')}
        ${row('库存单据打印控制：', 'print_rwx.stock', 'print_rwx.stock_show_all_spec')}
        ${row('组装单据打印控制：', 'print_rwx.assembly', 'print_rwx.assembly_show_all_spec')}
        ${row('报表打印控制：', 'print_rwx.report', 'print_rwx.report_show_all_spec')}`;
    } else if (_osNav === 'industry' && _osTab === 'general') {
      html = `
        <div class="os-section-title">规格管理教学</div>
        <p class="os-hint" style="margin:0 0 12px">开启规格管理，可对商品规格进行管理（适用于服装、五金等行业）。</p>
        ${_osToggle('规格管理：', 'industry.general.spec_mgmt', '开启', '关闭')}
        ${_osRadio('报表横排设置：', 'industry.general.report_layout', [
          { v: 'detail', t: '明细模式查看' }, { v: 'landscape', t: '横排模式查看' },
        ], '仅设置报表查看方式；单据是否横排在开单页设置。')}
        ${_osRadio('单据/报表商品图片显示设置：', 'industry.general.image_level', [
          { v: 'product', t: '商品级图片' }, { v: 'spec', t: '规格级图片' },
        ])}`;
    } else if (_osNav === 'industry' && _osTab === 'apparel') {
      html = `
        ${_osToggle('配码管理：', 'industry.apparel.size_mgmt', '开启', '关闭', '服装行业常用包装方式：按预设尺码规则同款同色装箱发货。注意：配码不可与批次保质期/序列号同时启用。')}`;
    } else if (_osNav === 'industry' && _osTab === 'hardware') {
      html = `
        ${_osToggle('副单位：', 'industry.hardware.sub_unit', '开启', '关闭', '开启副单位管理，可对一商品两个单位进行管理。如鱼1条、1.5斤（主单位「条」，副单位「斤」）。适用于冻品、五金建材、布匹等。')}`;
    } else if (_osNav === 'industry' && _osTab === 'douyin') {
      html = `
        ${_osToggle('抖店：', 'industry.douyin.enabled', '开启', '关闭', '开启后可前往网店列表添加店铺授权，授权成功后可在系统内对抖店商品及订单实时管理。')}`;
    } else if (_osNav === 'industry' && _osTab === 'face') {
      const q = _osGet('industry.face.quota', 0);
      html = `
        ${_osToggle('会员人脸识别：', 'industry.face.enabled', '开启', '关闭', '开启后支持会员人脸识别认证，每次调用将扣减资源包剩余条数。')}
        <div class="os-row"><div class="os-lab">当前资源包剩余</div><div class="os-ctl"><strong>${q}</strong> 条 <span class="muted">（本机占位，加购走服务页）</span></div></div>
        <div class="os-info">资源包说明：上传人脸信息 1次/条；识别认证 1次/条。</div>`;
    } else if (_osNav === 'company') {
      html = `
        <div class="os-row"><div class="os-lab">公司logo</div><div class="os-ctl"><div class="os-logo-box">上传图片（后续接附件）</div></div></div>
        ${_osText('公司名称', 'company.name')}
        ${_osText('公司地址', 'company.address')}
        ${_osText('公司主页', 'company.homepage')}
        ${_osText('联系人', 'company.contact')}
        ${_osText('联系电话', 'company.phone')}
        ${_osText('邮编', 'company.postcode')}
        ${_osText('账户信息', 'company.account_info')}
        ${_osText('备注', 'company.remark', true)}`;
    } else {
      html = '<div class="empty">未知设置页</div>';
    }
    body.innerHTML = html;
    bindOsBodyEvents(body);
  }

  function bindOsBodyEvents(body) {
    body.querySelectorAll('input[type="radio"]').forEach((el) => {
      el.onchange = () => {
        const path = el.name;
        let v = el.value;
        if (v === '1' || v === '0') v = v === '1';
        else if (/^\d+$/.test(v) && (path.includes('decimals'))) v = Number(v);
        _osSet(path, v);
      };
    });
    body.querySelectorAll('select.os-select').forEach((el) => {
      el.onchange = () => {
        let v = el.value;
        if (/decimals/.test(el.dataset.path || '')) v = Number(v);
        _osSet(el.dataset.path, v);
      };
    });
    body.querySelectorAll('input.os-num').forEach((el) => {
      el.onchange = () => _osSet(el.dataset.path, Number(el.value || 0));
    });
    body.querySelectorAll('input.os-text, textarea.os-text').forEach((el) => {
      el.onchange = () => _osSet(el.dataset.path, el.value);
    });
    body.querySelectorAll('input[type="checkbox"][data-path]').forEach((el) => {
      el.onchange = () => {
        const path = el.dataset.path;
        const boxes = body.querySelectorAll(`input[type="checkbox"][data-path="${path}"]`);
        const vals = [];
        boxes.forEach((b) => { if (b.checked) vals.push(b.value); });
        _osSet(path, vals);
      };
    });
    const link = $('osRepurchaseByCust');
    if (link) link.onclick = (e) => {
      e.preventDefault();
      toast('按客户分类设置复购天数：后续接客户分类页');
      openItem({ id: 'customer_category', title: '客户分类', status: 'live' });
    };
  }

  function renderOsAll() {
    renderOsNav();
    renderOsTabs();
    renderOsBody();
  }

  async function loadOsSettings() {
    const seq = ++_osLoadSeq;
    const body = $('osBody');
    if (body) body.innerHTML = '<div class="empty">加载中…</div>';
    try {
      const j = await api('/api/erp/settings/os');
      if (seq !== _osLoadSeq) return;
      if (!j || !j.ok) {
        if (body) body.innerHTML = `<div class="empty">${(j && j.error) || '加载失败'}</div>`;
        return;
      }
      _osSettings = j.settings || {};
      renderOsAll();
    } catch (e) {
      if (seq !== _osLoadSeq) return;
      if (body) body.innerHTML = `<div class="empty">${e.message || e}</div>`;
    }
  }

  async function saveOsSettings() {
    if (!_osSettings) return;
    const hint = $('osSaveHint');
    if (hint) hint.textContent = '保存中…';
    const j = await api('/api/erp/settings/os', {
      method: 'POST',
      body: JSON.stringify({ settings: _osSettings }),
    }).catch((e) => ({ ok: false, error: e.message }));
    if (!j || !j.ok) {
      if (hint) hint.textContent = '';
      alert((j && j.error) || '保存失败');
      return;
    }
    _osSettings = j.settings || _osSettings;
    _osRuntime = _osSettings;
    _osRuntimeAt = Date.now();
    if (hint) hint.textContent = '已保存';
    toast('基础设置已保存');
    const name = (_osSettings.company && _osSettings.company.name) || '';
    if (name) setCompanyLabel(name);
    setTimeout(() => { if (hint) hint.textContent = ''; }, 2000);
  }

  if ($('btnOsSave')) $('btnOsSave').onclick = () => saveOsSettings();

  async function openSettingsHub(id, title, restoreOnly) {
    // 兼容旧入口：统一进基础设置面板
    openOsSettings(id === 's_doc' ? 'basic' : 'basic', id === 's_doc' ? 'psi' : 'archive');
  }


  async function openArchiveOrGuide(id, title, restoreOnly) {
    const key = 'soon:' + id;
    tabCtx[key] = { title: title || id, guideId: id };
    ensureTab(key, title || id);
    activeTab = key;
    document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'soon'));
    renderTabs();
    const body = $('soonBody');
    if (id === 'svc_guide') {
      return openSmartModule({
        module: 'onboard',
        title: title || '新手入门',
        id: 'svc_guide',
        blurb: '建档案 → 录期初 → 做业务 → 看报表',
      });
    }
    if (id === 's_backup') {
      const j = await api('/api/erp/overview?period=month').catch(() => ({}));
      const ds = await api('/api/erp/doc-stats').catch(() => ({}));
      const confN = (ds.rows || []).reduce((s, r) => s + Number(r.conf_n || 0), 0);
      body.innerHTML = `<div class="card"><h3>数据备份</h3>
        <table class="data" style="margin-bottom:12px"><tbody>
          <tr><td>库文件</td><td><code>${(j.db || 'zezong_erp.db')}</code></td></tr>
          <tr><td>商品数</td><td>${j.product_count != null ? j.product_count : '—'}</td></tr>
          <tr><td>草稿</td><td>${((j.todos || {}).draft) || 0}</td></tr>
          <tr><td>已过账单据（汇总）</td><td>${confN}</td></tr>
        </tbody></table>
        <p style="color:#0f766e;font-weight:600">备份状态：账套在线可读</p>
        <p style="color:#64748b;font-size:13px">生产由本机定时任务复制资料库目录；网页端只做健康查看，不提供一键下载密钥。</p>
        <p><button type="button" class="btn-ghost" id="btnBackupRefresh">刷新状态</button></p></div>`;
      if ($('btnBackupRefresh')) $('btnBackupRefresh').onclick = () => openArchiveOrGuide('s_backup', '数据备份');
      return;
    }
    if (id === 's_init') {
      const j = await api('/api/erp/overview?period=month').catch(() => ({}));
      const todos = j.todos || {};
      const hasBiz = (Number(j.product_count || 0) + Number(todos.draft || 0) + Number(todos.pending || 0)) > 0;
      body.innerHTML = `<div class="card"><h3>系统初始化</h3>
        <table class="data" style="margin-bottom:12px"><tbody>
          <tr><td>库</td><td><code>${j.db || 'zezong_erp.db'}</code></td></tr>
          <tr><td>商品</td><td>${j.product_count != null ? j.product_count : '—'}</td></tr>
          <tr><td>草稿 / 待办</td><td>${todos.draft || 0} / ${todos.pending || 0}</td></tr>
          <tr><td>账套状态</td><td>${hasBiz ? '已有业务数据' : '空账套（可吸收管家婆）'}</td></tr>
        </tbody></table>
        <p style="color:#b91c1c;font-weight:600">已有业务数据时禁止一键清空。</p>
        <p style="color:#64748b;font-size:13px">重建账套：先备份资料库目录，再找运维。日常用「吸收管家婆」同步商品/库存/往来。</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
          <button type="button" class="btn-ghost" id="btnInitGoods">打开商品</button>
          <button type="button" class="btn-ghost" id="btnInitBackup">查看备份状态</button>
        </div>
      </div>`;
      if ($('btnInitGoods')) $('btnInitGoods').onclick = () => openItem({ id: 'goods_list', title: '商品信息', status: 'live' });
      if ($('btnInitBackup')) $('btnInitBackup').onclick = () => openArchiveOrGuide('s_backup', '数据备份');
      return;
    }
    const labels = {
      s_device: '设备管理：手机壳/打印设备本机配置（菜单已标「后续」）',
      s_migrate: '跨账套迁移/打印模板：用「吸收管家婆」同步（菜单已标「后续」）',
      s_fields: '自定义字段：规格/型号/备注已在商品与往来档案（菜单已标「后续」）',
    };
    body.innerHTML = `<div class="card"><h3>${title}</h3><p>${labels[id] || '设置页已接通。'}</p>
      <p><button type="button" class="btn-ghost" id="btnArchPartners">打开往来档案</button></p></div>`;
    const b = $('btnArchPartners');
    if (b) b.onclick = () => openItem({ id: 'customer_list', title: '客户', status: 'live' });
  }

  function openArchivePage(kind, title) {
    archiveKind = kind;
    archiveCategory = 'all';
    if ($('archQ')) $('archQ').value = '';
    const key = 'arch_' + kind;
    tabCtx[key] = { kind, title: title || ARCH_TITLES[kind] || '档案' };
    ensureTab(key, tabCtx[key].title);
    showTab(key);
  }

  function archMoney(v) {
    const n = Number(v || 0);
    return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 3 });
  }

  function archCols(kind) {
    if (kind === 'settle') {
      return [
        { k: '#', t: '#' }, { k: 'code', t: '科目编号' }, { k: 'name', t: '科目名称' },
        { k: 'mnemonic', t: '助记符' }, { k: 'opening', t: '期初余额(元)' }, { k: 'balance', t: '当前余额(元)' },
        { k: 'ops', t: '操作' },
      ];
    }
    if (kind === 'expense' || kind === 'income' || kind === 'acct') {
      return [
        { k: '#', t: '序号' }, { k: 'code', t: '科目编号' }, { k: 'name', t: '科目名称' },
        { k: 'mnemonic', t: '助记符' }, { k: 'direction', t: '借贷方向' }, { k: 'ops', t: '操作' },
      ];
    }
    if (kind === 'warehouse') {
      return [
        { k: '#', t: '行号' }, { k: 'code', t: '仓库编号' }, { k: 'name', t: '仓库名称' },
        { k: 'mnemonic', t: '助记符' }, { k: 'address', t: '地址' }, { k: 'contact', t: '联系人' },
        { k: 'phone', t: '电话' }, { k: 'note', t: '备注' }, { k: 'status', t: '状态' }, { k: 'ops', t: '操作' },
      ];
    }
    if (kind === 'logistics') {
      return [
        { k: '#', t: '行号' }, { k: 'code', t: '物流商编号' }, { k: 'name', t: '物流公司' },
        { k: 'mnemonic', t: '助记符' }, { k: 'platform', t: '来源平台' },
        { k: 'status', t: '状态' }, { k: 'ops', t: '操作' },
      ];
    }
    return [
      { k: '#', t: '#' }, { k: 'contact', t: '联系人' }, { k: 'phone', t: '联系电话' },
      { k: 'address', t: '详细地址' }, { k: 'default_ship', t: '默认发货' },
      { k: 'default_recv', t: '默认收货' }, { k: 'created_at', t: '创建时间' },
      { k: 'updated_at', t: '最近更新' }, { k: 'ops', t: '操作' },
    ];
  }

  async function loadArchive() {
    const seq = ++_archLoadSeq;
    const kindAtStart = archiveKind;
    const panel = $('panelArchives');
    if (!panel) return;
    const kind = archiveKind;
    const q = (($('archQ') && $('archQ').value) || '').trim();
    let url = '/api/erp/archives/' + encodeURIComponent(kind);
    const qs = [];
    if (q) qs.push('q=' + encodeURIComponent(q));
    if (archiveCategory && archiveCategory !== 'all') qs.push('category=' + encodeURIComponent(archiveCategory));
    if (qs.length) url += '?' + qs.join('&');
    const head = $('archHead');
    const tb = $('archTable') && $('archTable').querySelector('tbody');
    const foot = $('archFoot');
    if (tb) tb.innerHTML = '<tr><td class="empty">档案加载中…</td></tr>';
    const j = await api(url).catch((e) => ({ ok: false, error: e.message || '加载失败' }));
    if (seq !== _archLoadSeq || archiveKind !== kindAtStart) return;
    const cats = $('archCats');
    if (!tb || !head) return;
    if (!j.ok) {
      head.innerHTML = '';
      tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`;
      if (foot) foot.textContent = '';
      return;
    }
    archiveCanManage = !!j.can_manage;
    if ($('btnArchAdd')) {
      $('btnArchAdd').style.display = archiveCanManage ? '' : 'none';
      const addLabel = {
        settle: '＋ 新增科目', expense: '＋ 新增科目', income: '＋ 新增科目', acct: '＋ 新增科目',
        warehouse: '＋ 新增仓库', logistics: '＋ 物流商', address: '＋ 新增地址',
      };
      $('btnArchAdd').textContent = addLabel[kind] || '＋ 新增';
    }
    if ($('archHint')) {
      $('archHint').textContent = kind === 'settle' ? '（点击科目类别新增对应科目）' : '';
    }
    if ($('archQ')) {
      const ph = {
        settle: '输入科目编号/名称/助记符关键字',
        expense: '输入科目编号/名称/助记符关键字',
        income: '输入科目编号/名称/助记符关键字',
        acct: '输入科目编号/名称/助记符关键字',
        warehouse: '输入名称/编号/联系人/电话/助记码',
        logistics: '输入物流公司名称/编码查询',
        address: '输入联系人/电话/地址',
      };
      $('archQ').placeholder = ph[kind] || '搜索';
    }
    const colDefs = archCols(kind);
    head.innerHTML = '<tr>' + colDefs.map((c) => `<th>${c.t}</th>`).join('') + '</tr>';
    if (cats) {
      const list = j.categories || [];
      if (list.length) {
        cats.style.display = '';
        cats.innerHTML = '<div class="arch-cat-title">会计科目类别</div>' + list.map((c) =>
          `<button type="button" class="arch-cat${(archiveCategory === c.id || (archiveCategory === 'all' && c.id === 'all')) ? ' on' : ''}" data-c="${c.id}">${c.label}</button>`
        ).join('');
        cats.querySelectorAll('.arch-cat').forEach((b) => {
          b.onclick = () => {
            archiveCategory = b.dataset.c || 'all';
            loadArchive();
          };
        });
      } else {
        cats.style.display = 'none';
        cats.innerHTML = '';
      }
    }
    tb.innerHTML = '';
    const rows = j.rows || [];
    if (!rows.length) {
      tb.innerHTML = `<tr><td colspan="${colDefs.length}" class="empty">${kind === 'logistics' ? '没有更多数据了' : '暂无档案 · 点「新增」'}</td></tr>`;
    } else {
      rows.forEach((r, i) => {
        const tr = document.createElement('tr');
        if (r.status === '停用') tr.className = 'arch-row-off';
        const depth = Number(r.depth || 0);
        const pad = depth ? ` style="padding-left:${12 + depth * 16}px"` : '';
        const ops = archiveCanManage
          ? `<span class="arch-acts">
              <button type="button" data-act="edit">编辑</button>
              ${(kind === 'expense' || kind === 'income' || kind === 'acct') ? '<button type="button" data-act="child">增加子科目</button>' : ''}
              ${(kind === 'warehouse' || kind === 'settle' || kind === 'logistics') ? '<button type="button" data-act="up">上移</button><button type="button" data-act="down">下移</button><button type="button" data-act="top">置顶</button>' : ''}
              <button type="button" data-act="del">删除</button>
            </span>`
          : '—';
        const cells = colDefs.map((c) => {
          if (c.k === '#') return `<td>${i + 1}</td>`;
          if (c.k === 'ops') return `<td>${ops}</td>`;
          if (c.k === 'code' && kind === 'warehouse') {
            const code = String(r.code || '').trim() || ('W' + String(i + 1).padStart(4, '0'));
            return `<td>${code}</td>`;
          }
          if (c.k === 'code' && kind === 'logistics') {
            const code = String(r.code || '').trim() || ('L' + String(i + 1).padStart(4, '0'));
            return `<td>${code}</td>`;
          }
          if (c.k === 'name') return `<td${pad}><strong>${r.name || ''}</strong></td>`;
          if (c.k === 'opening' || c.k === 'balance') return `<td>${archMoney(r[c.k])}</td>`;
          if (c.k === 'status') {
            const on = r.status !== '停用';
            return `<td class="${on ? 'arch-status-on' : 'arch-status-off'}">${r.status || '启用'}</td>`;
          }
          if (c.k === 'default_ship' || c.k === 'default_recv') return `<td>${r[c.k] ? '是' : '否'}</td>`;
          return `<td>${r[c.k] != null ? r[c.k] : ''}</td>`;
        }).join('');
        tr.innerHTML = cells;
        tr.querySelectorAll('[data-act]').forEach((b) => {
          b.onclick = () => archAction(r, b.dataset.act);
        });
        tb.appendChild(tr);
      });
    }
    if (foot) {
      let extra = `共 ${j.count != null ? j.count : rows.length} 条`;
      if (j.totals) {
        extra += ` · 合计 期初 ${archMoney(j.totals.opening)} · 当前 ${archMoney(j.totals.balance)}`;
      }
      foot.textContent = extra;
    }
  }

  async function archAction(row, act) {
    const kind = archiveKind;
    const base = '/api/erp/archives/' + encodeURIComponent(kind);
    if (act === 'add' || act === 'edit') {
      const isNew = act === 'add' || !row;
      if (kind === 'address') {
        const contact = prompt('联系人', (row && row.contact) || '');
        if (contact == null) return;
        const phone = prompt('联系电话', (row && row.phone) || '') || '';
        const address = prompt('详细地址', (row && row.address) || '');
        if (address == null) return;
        const default_ship = confirm('设为默认发货信息？');
        const default_recv = confirm('设为默认收货信息？');
        const body = {
          id: isNew ? undefined : row.id,
          contact: (contact || '').trim(), phone, address: (address || '').trim(),
          default_ship, default_recv,
        };
        const j = await api(base, { method: 'POST', body: JSON.stringify(body) });
        if (!j.ok) { alert(j.error || '保存失败'); return; }
        toast(isNew ? '已添加' : '已修改');
        loadArchive();
        return;
      }
      const name = prompt(kind === 'logistics' ? '物流公司名称' : '名称', (row && row.name) || '');
      if (!name || !name.trim()) return;
      const code = prompt('编号', (row && row.code) || '') || '';
      const mnemonic = (kind === 'logistics') ? '' : (prompt('助记符', (row && row.mnemonic) || '') || '');
      const body = {
        id: isNew ? undefined : row.id,
        name: name.trim(), code: code.trim(), mnemonic: mnemonic.trim(),
        status: (row && row.status) || '启用',
      };
      if (kind === 'settle') {
        body.opening = Number(prompt('期初余额', String((row && row.opening) != null ? row.opening : 0)) || 0);
        body.balance = Number(prompt('当前余额', String((row && row.balance) != null ? row.balance : 0)) || 0);
      }
      if (kind === 'expense' || kind === 'income' || kind === 'acct') {
        body.direction = prompt('借贷方向（借方/贷方）', (row && row.direction) || (kind === 'expense' ? '借方' : '贷方')) || '';
        if (row && row.parent_code) body.parent_code = row.parent_code;
        if (kind === 'acct') body.category = (row && row.category) || 'asset';
      }
      if (kind === 'warehouse') {
        body.address = prompt('地址', (row && row.address) || '') || '';
        body.contact = prompt('联系人', (row && row.contact) || '') || '';
        body.phone = prompt('电话', (row && row.phone) || '') || '';
        body.note = prompt('备注', (row && row.note) || '') || '';
        body.status = confirm('启用该仓库？') ? '启用' : '停用';
      }
      if (kind === 'logistics') {
        body.platform = prompt('来源平台', (row && row.platform) || '快递鸟') || '快递鸟';
      }
      const j = await api(base, { method: 'POST', body: JSON.stringify(body) });
      if (!j.ok) { alert(j.error || '保存失败'); return; }
      toast(isNew ? '已添加' : '已修改');
      loadArchive();
      return;
    }
    if (act === 'child') {
      const name = prompt('子科目名称', '新子科目');
      if (!name || !name.trim()) return;
      const j = await api(base + '/child', {
        method: 'POST',
        body: JSON.stringify({ parent_id: row.id, name: name.trim() }),
      });
      if (!j.ok) { alert(j.error || '失败'); return; }
      toast('已增加子科目');
      loadArchive();
      return;
    }
    if (act === 'del') {
      const label = row.name || row.contact || row.code || '';
      if (!confirm('删除「' + label + '」？')) return;
      const j = await api(base + '/delete', { method: 'POST', body: JSON.stringify({ id: row.id }) });
      if (!j.ok) { alert(j.error || '删除失败'); return; }
      toast('已删除');
      loadArchive();
      return;
    }
    if (act === 'up' || act === 'down' || act === 'top') {
      const j = await api(base + '/move', {
        method: 'POST', body: JSON.stringify({ id: row.id, direction: act }),
      });
      if (!j.ok) { alert(j.error || '排序失败'); return; }
      loadArchive();
    }
  }

  async function loadReturnRate() {
    const j = await api('/api/erp/settings/return_rate');
    const s = (j.settings || {});
    $('rrDefault').value = s.default_rate != null ? s.default_rate : 0;
    $('rrWarn').value = s.warn_rate != null ? s.warn_rate : 5;
    $('rrNote').value = s.note || '';
  }

  async function loadReport() {
    const seq = ++_reportLoadSeq;
    const modeAtStart = reportMode;
    const stillMine = () => seq === _reportLoadSeq && reportMode === modeAtStart;
    const titleMap = {
      customer_recon: '客户对账',
      supplier_recon: '供应商对账',
      sales_analysis: '销售分析',
      purchase_analysis: '进货分析',
      so_exec: '销售订单执行表',
      po_exec: '进货订单执行表',
      overdue_arap: '超期应收应付查询',
      brand: '品牌管理',
      price_level: '价格等级',
      stock_history: '历史库存查询',
      r_stock_hist: '历史库存查询',
      r_sales_perf: '业务员业绩分析',
      r_repurchase: '复购率统计',
      r_op_daily: '操作员日报',
      r_tier: '客户分层管理',
      r_customer_analysis: '客户分析',
      r_income: '收入报表',
      r_partner_stats: '往来统计',
      r_inbound_stats: '进货单统计',
      r_outbound_stats: '销售单统计',
      r_transfer: '移仓单统计',
      r_other_in_stats: '其他入库单统计',
      r_other_out_stats: '其他出库单统计',
      r_other_io: '其他出入库统计',
      asm_stats: '拆装单统计',
      flow_stats: '单据统计',
      r_profit_analysis: '利润分析',
      r_sale_profit: '销售利润分析',
      r_sale_multi: '销售综合统计',
      cost_report: '成本重算报告',
      r_cost_report: '成本重算报告',
      slow_moving: '滞销/未销售分析',
      r_slow_moving: '滞销/未销售分析',
      stock_abc: '库存ABC分析',
      r_stock_abc: '库存ABC分析',
      negative_stock: '负库存查询',
      r_neg_stock: '负库存查询',
      zero_stock: '零库存查询',
      r_zero_stock: '零库存查询',
      stock_dist: '库存分布表',
      r_stock_dist: '库存分布表',
      warehouse_summary: '仓库库存汇总',
      r_customer_rank: '客户排行报表',
      customer_rank: '客户排行报表',
      r_return_rank: '销售退货排行',
      return_rank: '销售退货排行',
      r_purchase_return_rank: '进货退货排行',
      r_gross_rank: '毛利排行报表',
      gross_rank: '毛利排行报表',
      r_receipt_stats: '收款统计',
      r_payment_stats: '付款统计',
      r_open_orders: '未完成订单表',
      open_orders: '未完成订单表',
      r_purchase_rank: '进货排行报表',
      purchase_rank: '进货排行报表',
      r_supplier_rank: '供应商排行报表',
      supplier_rank: '供应商排行报表',
      product_sales_analysis: '商品销售分析',
      customer_sales_analysis: '客户销售分析',
      product_purchase_analysis: '商品进货分析',
      r_acct_io_old: '账户收支分析(旧)',
      operators: '操作员/业务员',
      r_balance: '资产负债表',
      r_pl: '利润表',
      r_cf: '现金流量表',
      r_sales_daily: '销售日报',
      r_sales_rank: '销售排行报表',
      r_sales_detail: '销售明细表',
      r_purchase_trend: '进货走势',
      r_purchase_detail: '进货明细表',
      r_expense: '费用报表',
      turnover: '库存周转率报表',
      stock_aging: '库存库龄分析',
      r_psi: '进销存综合分析',
      r_price_track: '价格跟踪报表',
      r_dist_analysis: '铺货分析',
      r_gift: '赠品报表',
      r_share_hist: '分享历史',
      warehouse_summary: '库存分布表',
      doc_stats: '单据综合统计',
      partner_cat_customer: '客户分类',
      partner_cat_supplier: '供应商分类',
      address_book: '地址管理',
      goods_category: '商品分类',
    };
    {
      const tabTitle = ((openTabs.find((t) => t.key === activeTab) || {}).title) || '';
      $('reportTitle').textContent = tabTitle || titleMap[reportMode] || '报表';
    }
    const kpis = $('reportKpis');
    const head = $('reportHead');
    const tb = $('reportTable').querySelector('tbody');
    kpis.style.display = 'none';
    kpis.className = 'card';
    kpis.innerHTML = '';
    if ($('reportChart')) $('reportChart').style.display = 'none';
    if ($('reportPlCharts')) $('reportPlCharts').style.display = 'none';
    if ($('reportPlSubject')) $('reportPlSubject').style.display = 'none';
    if ($('reportPlHideZero')) $('reportPlHideZero').style.display = 'none';
    if ($('reportDailyBiz')) $('reportDailyBiz').style.display = 'none';
    if ($('reportDailyGran')) $('reportDailyGran').style.display = 'none';
    head.innerHTML = '';
    tb.innerHTML = '<tr><td class="empty">加载中…</td></tr>';
    const isSa = reportMode === 'sales_analysis' || reportMode === 'purchase_analysis';
    const isDaily = reportMode === 'r_sales_daily' || reportMode === 'r_sales_rank';
    const showPeriod = isSa || isDaily;
    if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = showPeriod ? '' : 'none';
    if ($('reportSaFilter')) {
      $('reportSaFilter').style.display = reportMode === 'sales_analysis' && reportSaDim !== 'overview' ? '' : 'none';
      if (reportMode !== 'sales_analysis') {
        reportSaFilterText = '';
        $('reportSaFilter').value = '';
      }
    }
    if ($('reportSaHint')) $('reportSaHint').style.display = 'none';
    if ($('reportSaRange')) $('reportSaRange').style.display = 'none';
    if ($('reportSaTableHd')) $('reportSaTableHd').style.display = 'none';
    if ($('reportSaPager')) $('reportSaPager').style.display = 'none';
    if ($('reportSaTabs') && reportMode !== 'sales_analysis' && reportMode !== 'purchase_analysis') $('reportSaTabs').style.display = 'none';
    if ($('reportSaDateBar') && reportMode !== 'sales_analysis') $('reportSaDateBar').style.display = 'none';
    if ($('reportRank') && reportMode !== 'sales_analysis' && reportMode !== 'purchase_analysis') {
      $('reportRank').style.display = 'none';
      $('reportRank').innerHTML = '';
    }
    if ($('reportSaLayout') && reportMode !== 'purchase_analysis') {
      $('reportSaLayout').classList.remove('sa-layout--split');
      $('reportSaLayout').classList.add('sa-layout--stack');
    }
    const beginPaint = () => {
      if (!stillMine()) return false;
      tb.innerHTML = '';
      return true;
    };
    // 借用报表诚实提示（页签标题仍用菜单名，避免团队以为进错页）
    const rctx = tabCtx[activeTab] || {};
    if (rctx.borrowed || reportBorrowed) {
      kpis.style.display = '';
      kpis.innerHTML = `<div class="borrow-banner">${rctx.borrowNote || '本菜单暂借同源报表页，独立报表后续接通；过渡期可对照管家婆同名报表。'}</div>`;
    }
    try {
      if (reportMode === 'r_partner_stats') {
        const view = (window._partnerStatsView === 'fund') ? 'fund' : 'balance';
        if ($('reportPeriodSeg') && view === 'fund') $('reportPeriodSeg').style.display = '';
        if (view === 'fund') {
          const j = await api('/api/erp/finance-statements?kind=cf&period=' + encodeURIComponent(reportPeriod || period || 'month'));
          if (!beginPaint()) return;
          if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
          $('reportTitle').textContent = '往来统计 · 资金科目';
          const k = j.kpis || {};
          kpis.style.display = '';
          kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
              <button type="button" class="btn-ghost sa-mini" data-ps-view="balance">往来余额</button>
              <button type="button" class="btn-ghost sa-mini on" data-ps-view="fund">资金科目</button>
            </div>
            <div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>期初 <strong>${money(k.opening)}</strong></div>
              <div>本期流入 <strong>${money(k.inflow != null ? k.inflow : k.receipt)}</strong></div>
              <div>本期流出 <strong>${money(k.outflow != null ? k.outflow : (Number(k.payment||0)+Number(k.expense||0)))}</strong></div>
              <div>净流入 <strong>${money(k.net)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''} · 对齐管家婆「往来统计 / 账户收支」科目列</div>`;
          head.innerHTML = '<tr><th>科目编号</th><th>科目名称</th><th class="num">期初(元)</th><th class="num">资金流入(元)</th><th class="num">资金流出(元)</th><th class="num">资金净流入(元)</th><th class="num">本期余额(元)</th></tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            if (r.bold) tr.style.fontWeight = '600';
            tr.innerHTML = `<td>${r.acct_code || ''}</td><td>${r.acct_name || r.item || ''}</td>
              <td class="num">${money(r.opening)}</td><td class="num">${money(r.inflow)}</td>
              <td class="num">${money(r.outflow)}</td><td class="num">${money(r.net_inflow)}</td>
              <td class="num"><strong>${money(r.balance)}</strong></td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="7" class="empty">暂无结算科目</td></tr>';
          kpis.querySelectorAll('[data-ps-view]').forEach((b) => {
            b.onclick = () => { window._partnerStatsView = b.getAttribute('data-ps-view'); loadReport().catch(()=>{}); };
          });
          return;
        }
        const [jc, js, ageC, ageS] = await Promise.all([
          api('/api/erp/partner-balances?kind=customer'),
          api('/api/erp/partner-balances?kind=supplier'),
          api('/api/erp/partner-aging?kind=customer').catch(() => ({ rows: [] })),
          api('/api/erp/partner-aging?kind=supplier').catch(() => ({ rows: [] })),
        ]);
        if (!beginPaint()) return;
        $('reportTitle').textContent = '往来统计 · 往来余额';
        const ageMap = {};
        [...(ageC.rows || []), ...(ageS.rows || [])].forEach((r) => {
          ageMap[(r.kind || '') + '|' + (r.name || '')] = r;
        });
        const rows = []
          .concat((jc.rows || []).map((r) => ({ ...r, side: '客户' })))
          .concat((js.rows || []).map((r) => ({ ...r, side: '供应商' })));
        rows.forEach((r) => {
          const a = ageMap[(r.kind || (r.side === '供应商' ? 'supplier' : 'customer')) + '|' + (r.name || '')] || {};
          r.last_bill_date = a.last_bill_date || '';
          r.age_days = a.age_days;
          r.bucket = a.bucket || '';
          r.overdue = !!a.overdue;
        });
        rows.sort((a, b) => Math.abs(Number(b.balance || 0)) - Math.abs(Number(a.balance || 0)));
        const ar = (jc.rows || []).reduce((s, r) => s + Number(r.balance || 0), 0);
        const ap = (js.rows || []).reduce((s, r) => s + Number(r.balance || 0), 0);
        const odN = rows.filter((r) => r.overdue).length;
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <button type="button" class="btn-ghost sa-mini on" data-ps-view="balance">往来余额</button>
            <button type="button" class="btn-ghost sa-mini" data-ps-view="fund">资金科目</button>
          </div>
          <div style="display:flex;gap:24px;flex-wrap:wrap">
            <div>客户应收合计 <strong>${money(ar)}</strong></div>
            <div>供应商应付合计 <strong>${money(ap)}</strong></div>
            <div>往来户数 <strong>${rows.length}</strong></div>
            <div>超期户数 <strong style="color:${odN?'#b91c1c':'inherit'}">${odN}</strong></div>
          </div>`;
        head.innerHTML = '<tr><th>#</th><th>类型</th><th>往来</th><th>联系人</th><th>电话</th><th class="num">借方</th><th class="num">贷方</th><th class="num">余额</th><th>最近单据</th><th class="num">账龄天</th><th>账龄分段</th></tr>';
        rows.forEach((r, i) => {
          const tr = document.createElement('tr');
          if (r.overdue) tr.style.color = '#b91c1c';
          tr.innerHTML = `<td>${i + 1}</td><td>${r.side}</td><td>${r.name || ''}</td><td>${r.contact || ''}</td><td>${r.phone || ''}</td>
            <td class="num">${money(r.debit)}</td><td class="num">${money(r.credit)}</td><td class="num"><strong>${money(r.balance)}</strong></td>
            <td>${r.last_bill_date || '—'}</td><td class="num">${r.age_days != null ? r.age_days : '—'}</td><td>${r.bucket || '—'}</td>`;
          tb.appendChild(tr);
        });
        if (!rows.length) tb.innerHTML = '<tr><td colspan="11" class="empty">暂无往来余额</td></tr>';
        kpis.querySelectorAll('[data-ps-view]').forEach((b) => {
          b.onclick = () => { window._partnerStatsView = b.getAttribute('data-ps-view'); loadReport().catch(()=>{}); };
        });
        return;
      }
      if (reportMode === 'r_acct_io_old') {
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        syncReportPeriodSeg();
        const view = (window._acctIoView === 'time') ? 'time' : 'account';
        const j = await api('/api/erp/finance-statements?kind=cf&period=' + encodeURIComponent(reportPeriod || period || 'month'));
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = '账户收支分析(旧)';
        const k = j.kpis || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : '';
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <button type="button" class="btn-ghost sa-mini ${view==='account'?'on':''}" data-aio="account">按科目</button>
            <button type="button" class="btn-ghost sa-mini ${view==='time'?'on':''}" data-aio="time">按时间</button>
          </div>
          <div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>期初 <strong>${money(k.opening)}</strong></div>
            <div>本期流入 <strong>${money(k.inflow != null ? k.inflow : k.receipt)}</strong></div>
            <div>本期流出 <strong>${money(k.outflow != null ? k.outflow : (Number(k.payment||0)+Number(k.expense||0)))}</strong></div>
            <div>净流入 <strong>${money(k.net)}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${range}</div>
          </div>
          <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''} · 对齐管家婆账户收支八列</div>`;
        if (view === 'time') {
          head.innerHTML = '<tr><th>日期</th><th class="num">资金流入(元)</th><th class="num">资金流出(元)</th><th class="num">资金净流入(元)</th></tr>';
          (j.time_rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.day || ''}</td><td class="num">${money(r.inflow)}</td>
              <td class="num">${money(r.outflow)}</td><td class="num"><strong>${money(r.net_inflow)}</strong></td>`;
            tb.appendChild(tr);
          });
          if (!(j.time_rows || []).length) tb.innerHTML = '<tr><td colspan="4" class="empty">本期暂无收支流水</td></tr>';
        } else {
          head.innerHTML = '<tr><th>科目编号</th><th>科目名称</th><th class="num">期初(元)</th><th class="num">资金流入(元)</th><th class="num">资金流出(元)</th><th class="num">资金净流入(元)</th><th class="num">本期余额(元)</th></tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            if (r.bold) tr.style.fontWeight = '600';
            tr.innerHTML = `<td>${r.acct_code || ''}</td><td>${r.acct_name || r.item || ''}</td>
              <td class="num">${money(r.opening)}</td><td class="num">${money(r.inflow)}</td>
              <td class="num">${money(r.outflow)}</td><td class="num">${money(r.net_inflow)}</td>
              <td class="num"><strong>${money(r.balance)}</strong></td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="7" class="empty">暂无结算科目</td></tr>';
        }
        kpis.querySelectorAll('[data-aio]').forEach((b) => {
          b.onclick = () => { window._acctIoView = b.getAttribute('data-aio'); loadReport().catch(()=>{}); };
        });
        return;
      }
      if (reportMode === 'doc_stats') {
        const j = await api('/api/erp/doc-stats');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        if (!$('reportTitle').textContent || $('reportTitle').textContent === '报表') {
          $('reportTitle').textContent = j.title || '单据综合统计';
        }
        const totConf = (j.rows || []).reduce((s, r) => s + Number(r.conf_n || 0), 0);
        const totAmt = (j.rows || []).reduce((s, r) => s + Number(r.conf_amt || 0), 0);
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>单据类型 <strong>${(j.rows || []).length}</strong></div>
            <div>已过账笔数 <strong>${totConf.toLocaleString('zh-CN')}</strong></div>
            <div>过账金额合计 <strong>${money(totAmt)}</strong></div>
          </div><div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${(r.label || r.doc_type || '').split('（')[0]}</td>
            <td class="num">${r.draft_n}</td><td class="num">${r.conf_n}</td><td class="num">${r.void_n}</td>
            <td class="num">${money(r.draft_amt)}</td>
            <td class="num">${Number(r.conf_qty || 0).toLocaleString('zh-CN')}</td>
            <td class="num"><strong>${money(r.conf_amt)}</strong></td>
            <td>${r.last_date || '—'}</td>`;
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="8" class="empty">暂无单据</td></tr>';
        return;
      }
      if (reportMode === 'r_profit_analysis' || reportMode === 'r_sale_multi' || reportMode === 'r_sale_profit') {
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        syncReportPeriodSeg();
        const dim = (window._profitDim || 'salesperson');
        const j = await api('/api/erp/profit-analysis?dim=' + encodeURIComponent(dim) + '&period=' + encodeURIComponent(reportPeriod || period || 'month') + '&limit=500');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        const isMulti = reportMode === 'r_sale_multi';
        const isSaleProfit = reportMode === 'r_sale_profit' || (activeTab || '').includes('sale_profit');
        $('reportTitle').textContent = isMulti ? '销售综合统计' : (isSaleProfit ? '销售利润分析' : (j.title || '利润分析'));
        const tot = j.totals || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : '';
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <button type="button" class="btn-ghost sa-mini ${dim==='salesperson'?'on':''}" data-pdim="salesperson">按业务员</button>
            <button type="button" class="btn-ghost sa-mini ${dim==='partner'?'on':''}" data-pdim="partner">按客户</button>
            <button type="button" class="btn-ghost sa-mini ${dim==='product'?'on':''}" data-pdim="product">按商品</button>
          </div>
          <div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>实际销售金额 <strong>${money(tot.amt)}</strong></div>
            <div>销售成本 <strong>${money(tot.cost_amt)}</strong></div>
            <div>销售毛利 <strong>${money(tot.gross)}</strong></div>
            <div>毛利率 <strong>${tot.margin_pct != null ? (tot.margin_pct + '%') : '—'}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${range} · ${(j.rows || []).length} 行</div>
          </div>
          <div style="color:#64748b;font-size:13px;margin-top:6px">${isMulti ? '综合：金额/成本/毛利/毛利率/占比（销售−销退）' : (j.note || '')}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          const margin = r.margin_pct != null ? (Number(r.margin_pct).toFixed(2) + '%') : '—';
          const share = r.share_pct != null ? (Number(r.share_pct).toFixed(2) + '%') : '—';
          if (dim === 'product') {
            tr.innerHTML = `<td>${r.dim_name || ''}</td><td>${r.product_name || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>
              <td class="num">${money(r.gross)}</td><td class="num">${margin}</td><td class="num">${share}</td>`;
          } else {
            tr.innerHTML = `<td>${r.dim_name || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>
              <td class="num">${money(r.gross)}</td><td class="num">${margin}</td><td class="num">${share}</td>`;
          }
          tb.appendChild(tr);
        });
        if ((j.rows || []).length) {
          const tr = document.createElement('tr');
          tr.className = 'sa-total-row';
          const tm = tot.margin_pct != null ? (tot.margin_pct + '%') : '—';
          const pad = dim === 'product' ? '<td>合计</td><td></td>' : '<td>合计</td>';
          tr.innerHTML = `${pad}<td class="num">${tot.bill_cnt || 0}</td>
            <td class="num">${Number(tot.qty || 0).toLocaleString('zh-CN')}</td>
            <td class="num"><strong>${money(tot.amt)}</strong></td><td class="num">${money(tot.cost_amt)}</td>
            <td class="num"><strong>${money(tot.gross)}</strong></td><td class="num">${tm}</td><td class="num">100%</td>`;
          tb.appendChild(tr);
        }
        if (!(j.rows || []).length) tb.innerHTML = `<tr><td colspan="${(j.columns || []).length || 8}" class="empty">本期暂无销售</td></tr>`;
        kpis.querySelectorAll('[data-pdim]').forEach((b) => {
          b.onclick = () => { window._profitDim = b.getAttribute('data-pdim'); loadReport().catch(()=>{}); };
        });
        return;
      }
      if (reportMode === 'address_book') {
        const j = await api('/api/erp/address-book');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || '地址管理';
        kpis.style.display = '';
        kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          const kindLab = r.kind === 'supplier' ? '供应商' : (r.kind === 'both' ? '往来' : '客户');
          tr.innerHTML = `<td>${r.name || ''}</td><td>${kindLab}</td><td>${r.contact || ''}</td><td>${r.phone || ''}</td><td>${r.address || ''}</td>`;
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="5" class="empty">暂无往来地址</td></tr>';
        return;
      }
      if (reportMode === 'partner_cat_customer' || reportMode === 'partner_cat_supplier') {
        const kind = reportMode === 'partner_cat_supplier' ? 'supplier' : 'customer';
        const j = await api('/api/erp/partner-categories?kind=' + kind);
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode];
        kpis.style.display = '';
        kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${r.category || ''}</td><td>${r.count || 0}</td><td>${r.sample || ''}</td>`;
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="3" class="empty">暂无往来</td></tr>';
        return;
      }
      if (reportMode === 'goods_category') {
        const j = await api('/api/erp/product-category-report');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || '商品分类';
        const totalSku = (j.rows || []).reduce((s, r) => s + Number(r.product_count || 0), 0);
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:24px;flex-wrap:wrap">
          <div>分类数 <strong>${(j.rows || []).length}</strong></div>
          <div>商品合计（按行） <strong>${totalSku}</strong></div>
          <div style="color:#64748b;font-size:13px">${j.note || ''}</div>
        </div>`;
        head.innerHTML = '<tr><th>#</th><th>分类</th><th>商品数</th><th>父级ID</th><th></th></tr>';
        (j.rows || []).forEach((r, i) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${i + 1}</td><td>${r.name || ''}</td><td>${r.product_count || 0}</td><td>${r.parent_id || 0}</td>
            <td><button type="button" class="link" data-cat="${(r.name || '').replace(/"/g, '')}">看商品</button></td>`;
          const btn = tr.querySelector('.link');
          if (btn) btn.onclick = () => {
            selectedGoodsCat = r.name || 'all';
            selectedGoodsCatId = Number(r.id || 0);
            ensureTab('goods', '商品信息'); showTab('goods');
            loadGoodsCategories().then(() => loadGoods());
          };
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="5" class="empty">暂无分类（请先吸收管家婆或建商品）</td></tr>';
        return;
      }
      if (reportMode === 'warehouse_summary') {
        const j = await api('/api/erp/warehouse-summary');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        if (!$('reportTitle').textContent || $('reportTitle').textContent === '报表') {
          $('reportTitle').textContent = j.title || '库存分布表';
        }
        kpis.style.display = '';
        kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${r.warehouse || ''}</td><td>${r.sku_count || 0}</td><td>${r.stock_qty}</td>
            <td>${r.reserved_qty}</td><td>${r.available_qty}</td><td>${money(r.stock_amt)}</td>`;
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">暂无仓库数据</td></tr>';
        return;
      }
      if (reportMode === 'r_balance' || reportMode === 'r_pl' || reportMode === 'r_cf') {
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        const kind = reportMode === 'r_balance' ? 'balance' : (reportMode === 'r_cf' ? 'cf' : 'pl');
        const j = await api('/api/erp/finance-statements?kind=' + kind + '&period=' + encodeURIComponent(period || 'month'));
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode];
        kpis.style.display = '';
        const k = j.kpis || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : (j.period || period);
        let kpiBits = '';
        if (kind === 'pl') {
          kpiBits = `<div style="color:#0f766e">利润 <strong>${money(k.profit)}</strong></div>
            <div>收入 <strong>${money(k.income)}</strong></div>
            <div>销售成本 <strong>${money(k.cost)}</strong></div>
            <div>费用 <strong>${money(k.expense)}</strong></div>`;
        } else if (kind === 'cf') {
          kpiBits = `<div>账户总余额 <strong>${money(k.balance != null ? k.balance : k.cash)}</strong></div>
            <div>期初 <strong>${money(k.opening)}</strong></div>
            <div>本期流入 <strong>${money(k.inflow != null ? k.inflow : k.receipt)}</strong></div>
            <div>本期流出 <strong>${money(k.outflow != null ? k.outflow : (Number(k.payment||0)+Number(k.expense||0)))}</strong></div>`;
        } else {
          kpiBits = `<div>资产 <strong>${money(k.assets)}</strong></div>
            <div>负债 <strong>${money(k.liabilities)}</strong></div>
            <div>权益 <strong>${money(k.equity)}</strong></div>
            <div>存货 <strong>${money(k.inventory)}</strong></div>`;
        }
        kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap;margin-bottom:8px">${kpiBits}</div>
          <div style="color:#64748b;font-size:13px">${j.note || ''} · ${range}${j.cost_missing ? '<br/><span style="color:#b91c1c">成本未同步，利润勿作决算依据</span>' : ''}</div>`;
        if (kind === 'pl') {
          // 显示/隐藏 PL 专用元素
          if ($('reportPlCharts')) $('reportPlCharts').style.display = 'flex';
          if ($('reportPlSubject')) $('reportPlSubject').style.display = '';
          if ($('reportPlHideZero')) $('reportPlHideZero').style.display = '';
          if ($('reportChart')) $('reportChart').style.display = 'none';
          if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';

          // 收入/支出占比分析
          const incomeItems = j.income_items || [];
          const expenseItems = j.expense_items || [];
          const incomeTotal = incomeItems.reduce((s, x) => s + (x.amt || 0), 0);
          const expenseTotal = expenseItems.reduce((s, x) => s + (x.amt || 0), 0);
          if ($('plIncomeTotal')) $('plIncomeTotal').textContent = money(incomeTotal) + ' 合计(元)';
          if ($('plExpenseTotal')) $('plExpenseTotal').textContent = money(expenseTotal) + ' 合计(元)';
          drawPieChart('plIncomePie', incomeItems, incomeTotal);
          drawPieChart('plExpensePie', expenseItems, expenseTotal);
          // 图例
          if ($('plIncomeLegend')) {
            $('plIncomeLegend').innerHTML = incomeItems.map((x) =>
              `<div style="margin-bottom:2px;display:flex;justify-content:space-between;gap:8px"><span>${x.label}</span><span><strong>${x.pct || 0}%</strong> ${money(x.amt)}</span></div>`
            ).join('');
          }
          if ($('plExpenseLegend')) {
            $('plExpenseLegend').innerHTML = expenseItems.map((x) =>
              `<div style="margin-bottom:2px;display:flex;justify-content:space-between;gap:8px"><span>${x.label}</span><span><strong>${x.pct || 0}%</strong> ${money(x.amt)}</span></div>`
            ).join('');
          }

          // 科目筛选
          const rows = j.rows || [];
          const subjects = [...new Set(rows.map(r => r.item_name || '').filter(Boolean))];
          if ($('reportPlSubject')) {
            $('reportPlSubject').innerHTML = '<option value="">科目</option>' + subjects.map(s => `<option value="${s}">${s}</option>`).join('');
            $('reportPlSubject').onchange = () => { filterPlTable(rows, head, tb); };
          }
          if ($('reportPlHideZeroCb')) {
            $('reportPlHideZeroCb').checked = false;
            $('reportPlHideZeroCb').onchange = () => { filterPlTable(rows, head, tb); };
          }

          head.innerHTML = '<tr><th>项目编号</th><th>项目名称</th><th style="text-align:right">上期结余(元)</th><th style="text-align:right">本期增加(元)</th><th style="text-align:right">结余金额(元)</th></tr>';
          renderPlRows(rows, head, tb);
        } else if (kind === 'balance') {
          const bRows = j.rows || [];
          const subjects = [...new Set(bRows.map(r => r.item_name || '').filter(Boolean))];
          if ($('reportPlSubject')) {
            $('reportPlSubject').style.display = '';
            $('reportPlSubject').innerHTML = '<option value="">科目</option>' + subjects.map(s => `<option value="${s}">${s}</option>`).join('');
            $('reportPlSubject').onchange = () => { filterBsTable(bRows, head, tb); };
          }
          if ($('reportPlHideZero')) {
            $('reportPlHideZero').style.display = '';
            if ($('reportPlHideZeroCb')) {
              $('reportPlHideZeroCb').checked = false;
              $('reportPlHideZeroCb').onchange = () => { filterBsTable(bRows, head, tb); };
            }
          }
          head.innerHTML = '<tr><th>项目编号</th><th>项目名称</th><th style="text-align:right">期初余额</th><th style="text-align:right">本期金额</th><th style="text-align:right">期末余额</th></tr>';
          renderBsRows(bRows, head, tb);
        } else {
          // 现金流量表：科目维默认；时间维可切换 + 账户走势图 + 隐藏为0
          const cfView = (window._reportCfView === 'time') ? 'time' : 'account';
          // 账户走势图（使用 time_rows 数据）
          const timeRows = j.time_rows || [];
          // KPI 卡片：本期流入/流出/净流入
          const totInflow = timeRows.reduce((s, r) => s + (Number(r.inflow) || 0), 0);
          const totOutflow = timeRows.reduce((s, r) => s + (Number(r.outflow) || 0), 0);
          const totNet = totInflow - totOutflow;
          const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : (j.period || period);
          kpis.style.display = '';
          kpis.innerHTML = `<div style="display:flex;gap:24px;flex-wrap:wrap">
            <div class="sa-kpi"><div class="lab">本期流入</div><div class="val" style="color:#10b981">${money(totInflow)}</div><div class="sub">${periodLabelZh(period)}</div></div>
            <div class="sa-kpi"><div class="lab">本期流出</div><div class="val" style="color:#ef4444">${money(totOutflow)}</div><div class="sub">${periodLabelZh(period)}</div></div>
            <div class="sa-kpi"><div class="lab">净流入</div><div class="val" style="color:${totNet>=0?'#10b981':'#ef4444'}">${money(totNet)}</div><div class="sub">流入 - 流出</div></div>
          </div>
          <div style="color:#64748b;font-size:13px;margin-top:4px">${j.note || ''} · ${range}</div>`;
          if (timeRows.length > 0 && $('reportChart')) {
            $('reportChart').style.display = '';
            // 显示按日排序的流入/流出/净流入走势（bar chart）
            const sorted = [...timeRows].sort((a, b) => (a.day || '').localeCompare(b.day || ''));
            const inflowVals = sorted.map(r => Number(r.inflow || 0));
            const outflowVals = sorted.map(r => Number(r.outflow || 0));
            const labels = sorted.map(r => (r.day || '').slice(-5));
            const w = 800, h = 200, padL = 50, padR = 24, padT = 20, padB = 28;
            const maxV = Math.max(...inflowVals.concat(outflowVals), 1);
            const minV = 0;
            const span = maxV - minV || 1;
            const n = sorted.length;
            const gap = (w - padL - padR) / n;
            const barW = Math.max(2, Math.min(14, gap * 0.55));
            // 网格
            const Y_STEPS = 4;
            let gridHTML = '';
            for (let i = 0; i <= Y_STEPS; i++) {
              const y = padT + (h - padT - padB) * (i / Y_STEPS);
              const val = maxV - (maxV - minV) * (i / Y_STEPS);
              gridHTML += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${w-padR}" y2="${y.toFixed(1)}" stroke="#f1f5f9" stroke-width="1"/>\n`;
              gridHTML += `<text x="${padL-6}" y="${(y+4).toFixed(1)}" fill="#94a3b8" font-size="11" text-anchor="end">${(val/10000).toFixed(1)}万</text>\n`;
            }
            let barsHTML = '';
            for (let i = 0; i < n; i++) {
              const ix = padL + i * gap;
              // 流入 bar (green)
              const ih = Math.max(1, (inflowVals[i] / span) * (h - padT - padB));
              barsHTML += `<rect x="${(ix + gap * 0.05).toFixed(1)}" y="${(padT + h - padT - padB - ih).toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, ih).toFixed(1)}" fill="#10b981" rx="1"/>\n`;
              // 流出 bar (red)
              const oh = Math.max(1, (outflowVals[i] / span) * (h - padT - padB));
              barsHTML += `<rect x="${(ix + gap * 0.05 + barW + 2).toFixed(1)}" y="${(padT + h - padT - padB - oh).toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, oh).toFixed(1)}" fill="#ef4444" rx="1"/>\n`;
            }
            // X轴标签
            const labelStep = Math.max(1, Math.floor(n / 12));
            let xLabels = '';
            for (let i = 0; i < n; i += labelStep) {
              const x = padL + i * gap + gap / 2;
              xLabels += `<text x="${x.toFixed(1)}" y="${(h - 6).toFixed(1)}" fill="#64748b" font-size="10" text-anchor="middle">${labels[i]}</text>\n`;
            }
            // 图例
            const legendHTML = `<text x="60" y="16" fill="#10b981" font-size="10">■ 流入</text><text x="110" y="16" fill="#ef4444" font-size="10">■ 流出</text>`;
            $('reportChart').innerHTML = legendHTML + gridHTML + barsHTML + xLabels;
          } else if ($('reportChart')) {
            $('reportChart').style.display = 'none';
          }

          kpis.innerHTML += `<div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button type="button" class="btn-ghost sa-mini ${cfView==='account'?'on':''}" id="btnCfViewAccount">按科目维度</button>
            <button type="button" class="btn-ghost sa-mini ${cfView==='time'?'on':''}" id="btnCfViewTime">按时间维度</button>
            <label class="sa-check" style="margin-left:8px"><input type="checkbox" id="cfHideZeroCb" /> 隐藏为0的项目行</label>
          </div>`;

          const renderCfTable = (rows, cols, formatRow) => {
            let filtered = rows;
            if ($('cfHideZeroCb') && $('cfHideZeroCb').checked) {
              filtered = rows.filter(r => {
                const vals = Object.values(r || {});
                return vals.some(v => typeof v === 'number' && Math.abs(v) > 0.01);
              });
            }
            head.innerHTML = cols;
            tb.innerHTML = '';
            filtered.forEach((r) => {
              const tr = document.createElement('tr');
              tr.innerHTML = formatRow(r);
              tb.appendChild(tr);
            });
            if (!filtered.length) tb.innerHTML = '<tr><td colspan="8" class="empty">暂无数据</td></tr>';
          };

          if (cfView === 'time') {
            renderCfTable(j.time_rows || [],
              '<tr><th>日期</th><th style="text-align:right">资金流入(元)</th><th style="text-align:right">资金流出(元)</th><th style="text-align:right">资金净流入(元)</th></tr>',
              (r) => `<td>${r.day || ''}</td><td style="text-align:right">${money(r.inflow)}</td><td style="text-align:right">${money(r.outflow)}</td><td style="text-align:right;font-weight:600">${money(r.net_inflow)}</td>`);
          } else {
            renderCfTable(j.rows || [],
              '<tr><th>科目编号</th><th>科目名称</th><th style="text-align:right">期初(元)</th><th style="text-align:right">资金流入(元)</th><th style="text-align:right">资金流出(元)</th><th style="text-align:right">资金净流入(元)</th><th style="text-align:right">本期余额(元)</th><th>操作</th></tr>',
              (r) => `<td>${r.acct_code || ''}</td><td>${r.acct_name || ''}</td><td style="text-align:right;color:#64748b">${money(r.opening)}</td><td style="text-align:right">${money(r.inflow)}</td><td style="text-align:right">${money(r.outflow)}</td><td style="text-align:right">${money(r.net_inflow)}</td><td style="text-align:right;font-weight:600">${money(r.balance)}</td><td><span style="color:#94a3b8">账本明细</span></td>`);
          }
          const bindCf = () => {
            if ($('btnCfViewAccount')) $('btnCfViewAccount').onclick = () => { window._reportCfView = 'account'; loadReport().catch(()=>{}); };
            if ($('btnCfViewTime')) $('btnCfViewTime').onclick = () => { window._reportCfView = 'time'; loadReport().catch(()=>{}); };
            if ($('cfHideZeroCb')) $('cfHideZeroCb').onchange = () => {
              // Re-render table with current filter
              const rows = cfView === 'time' ? (j.time_rows || []) : (j.rows || []);
              const cols = cfView === 'time'
                ? '<tr><th>日期</th><th style="text-align:right">资金流入(元)</th><th style="text-align:right">资金流出(元)</th><th style="text-align:right">资金净流入(元)</th></tr>'
                : '<tr><th>科目编号</th><th>科目名称</th><th style="text-align:right">期初(元)</th><th style="text-align:right">资金流入(元)</th><th style="text-align:right">资金流出(元)</th><th style="text-align:right">资金净流入(元)</th><th style="text-align:right">本期余额(元)</th><th>操作</th></tr>';
              const fmt = cfView === 'time'
                ? (r) => `<td>${r.day || ''}</td><td style="text-align:right">${money(r.inflow)}</td><td style="text-align:right">${money(r.outflow)}</td><td style="text-align:right;font-weight:600">${money(r.net_inflow)}</td>`
                : (r) => `<td>${r.acct_code || ''}</td><td>${r.acct_name || ''}</td><td style="text-align:right;color:#64748b">${money(r.opening)}</td><td style="text-align:right">${money(r.inflow)}</td><td style="text-align:right">${money(r.outflow)}</td><td style="text-align:right">${money(r.net_inflow)}</td><td style="text-align:right;font-weight:600">${money(r.balance)}</td><td><span style="color:#94a3b8">账本明细</span></td>`;
              let filtered = rows;
              if ($('cfHideZeroCb').checked) {
                filtered = rows.filter(r => Object.values(r || {}).some(v => typeof v === 'number' && Math.abs(v) > 0.01));
              }
              const head = $('reportHead');
              const tb = $('reportTable').querySelector('tbody');
              head.innerHTML = cols;
              tb.innerHTML = '';
              filtered.forEach((r) => {
                const tr = document.createElement('tr');
                tr.innerHTML = fmt(r);
                tb.appendChild(tr);
              });
              if (!filtered.length) tb.innerHTML = '<tr><td colspan="8" class="empty">暂无数据</td></tr>';
            };
          };
          bindCf();
        }
        return;
      }
      if (reportMode === 'r_sales_daily' || reportMode === 'r_sales_rank' || reportMode === 'r_sales_detail') {
        const kindMap = { r_sales_daily: 'daily', r_sales_rank: 'rank', r_sales_detail: 'detail' };
        const sk = kindMap[reportMode] || 'daily';
        const dbiz = (window._dailyBiz || '');
        const dgran = (window._dailyGran || 'day');
        const rdim = (window._rankDim || 'product');
        const rob = (window._rankOrder || 'amt');
        let salesUrl = '/api/erp/sales-report?kind=' + sk + '&period=' + encodeURIComponent(reportPeriod || period || 'month') + '&biz_type=' + encodeURIComponent(dbiz) + '&granularity=' + encodeURIComponent(dgran) + '&limit=500';
        if (sk === 'rank') salesUrl += '&rank_dim=' + encodeURIComponent(rdim) + '&order_by=' + encodeURIComponent(rob);
        const j = await api(salesUrl);
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode];
        kpis.style.display = '';
        const tot = j.totals || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : '';
        if (sk === 'daily') {
          // 显示 daily 专用控件
          if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
          if ($('reportDailyBiz')) $('reportDailyBiz').style.display = '';
          if ($('reportDailyGran')) $('reportDailyGran').style.display = '';
          // 绑定切换按钮
          if ($('reportDailyBiz')) {
            Array.from($('reportDailyBiz').querySelectorAll('button')).forEach(b => {
              b.className = (b.dataset.dbiz === dbiz) ? 'on' : '';
              b.onclick = () => { window._dailyBiz = b.dataset.dbiz; loadReport().catch(()=>{}); };
            });
          }
          if ($('reportDailyGran')) {
            Array.from($('reportDailyGran').querySelectorAll('button')).forEach(b => {
              b.className = (b.dataset.dgran === dgran) ? 'on' : '';
              b.onclick = () => { window._dailyGran = b.dataset.dgran; loadReport().catch(()=>{}); };
            });
          }
          // 管家婆式 KPI：实际销售金额/数量/毛利/应收/利润 + 环比/同比
          const netQtyTotal = Number(tot.out_qty || 0) - Number(tot.ret_qty || 0);
          const dm = j.mom || {};
          const dy = j.yoy || {};
          const dailyCard = 'min-width:140px';
          kpis.innerHTML = `<div style="display:flex;gap:14px;flex-wrap:wrap;align-items:flex-start">
            <div style="${dailyCard}">实际销售金额 <strong style="display:block;font-size:18px">${money(tot.sales_amt)}</strong><div style="font-size:11px;color:#94a3b8">${momYoyPair(dm.sales_amt, dy.sales_amt)}</div></div>
            <div style="${dailyCard}">实际销售数量 <strong style="display:block;font-size:18px">${Number(netQtyTotal || 0).toLocaleString('zh-CN')}</strong><div style="font-size:11px;color:#94a3b8">${momYoyPair(dm.actual_qty, dy.actual_qty)}</div></div>
            <div style="${dailyCard};color:#0f766e">毛利 <strong style="display:block;font-size:18px">${money(tot.gross)}</strong><div style="font-size:11px;color:#94a3b8">${momYoyPair(dm.gross, dy.gross)}</div></div>
            <div style="${dailyCard}">应收 <strong style="display:block;font-size:18px">${money(tot.sales_amt)}</strong><div style="font-size:11px;color:#94a3b8">${momYoyPair(dm.ar, dy.ar)}</div></div>
            <div style="${dailyCard};color:#0f766e">利润 <strong style="display:block;font-size:18px">${money(tot.gross)}</strong><div style="font-size:11px;color:#94a3b8">${momYoyPair(dm.profit, dy.profit)}</div></div>
          </div><div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''} · ${range}</div>`;
          // 销售趋势图
          const dailyRows = j.rows || [];
          if (dailyRows.length > 0 && $('reportChart')) {
            $('reportChart').style.display = '';
            drawDailyTrend(dailyRows, 'sales_amt');
          } else if ($('reportChart')) {
            $('reportChart').style.display = 'none';
          }
          // 管家婆式表格：时间|实际销售数量|实际销售金额(元)|销售毛利(元)|应收(元)|操作
          head.innerHTML = '<tr><th>时间</th><th>实际销售数量</th><th>实际销售金额(元)</th><th>销售毛利(元)</th><th>应收(元)</th><th>操作</th></tr>';
          dailyRows.forEach((r) => {
            const tr = document.createElement('tr');
            const netQty = Number(r.out_qty || 0) - Number(r.ret_qty || 0);
            const ar = r.ar != null ? r.ar : r.sales_amt;
            tr.innerHTML = `<td>${r.day || ''}</td>
              <td>${Number(netQty || 0).toLocaleString('zh-CN')}</td>
              <td><strong>${money(r.sales_amt)}</strong></td>
              <td style="color:#0f766e">${money(r.gross_profit)}</td>
              <td>${money(ar)}</td>
              <td><span style="color:#3b82f6;cursor:pointer" title="查看详情">查看详情</span></td>`;
            tb.appendChild(tr);
          });
          if ((j.rows || []).length) {
            const tr = document.createElement('tr');
            tr.className = 'sa-total-row';
            const totNetQty = Number(tot.out_qty || 0) - Number(tot.ret_qty || 0);
            tr.innerHTML = `<td>合计</td>
              <td class="num">${Number(totNetQty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(tot.sales_amt)}</strong></td>
              <td class="num" style="color:#0f766e"><strong>${money(tot.gross)}</strong></td>
              <td class="num">${money(tot.sales_amt)}</td>
              <td class="num"></td>`;
            tb.appendChild(tr);
          }
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">本期暂无出库/销退</td></tr>';
        } else if (sk === 'rank') {
          if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
          syncReportPeriodSeg();
          kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
              <button type="button" class="btn-ghost sa-mini ${rdim==='product'?'on':''}" data-rdim="product">按商品</button>
              <button type="button" class="btn-ghost sa-mini ${rdim==='partner'?'on':''}" data-rdim="partner">按客户</button>
              <button type="button" class="btn-ghost sa-mini ${rdim==='salesperson'?'on':''}" data-rdim="salesperson">按业务员</button>
              <span style="width:8px"></span>
              <button type="button" class="btn-ghost sa-mini ${rob==='amt'?'on':''}" data-rob="amt">按金额</button>
              <button type="button" class="btn-ghost sa-mini ${rob==='qty'?'on':''}" data-rob="qty">按数量</button>
            </div>
            <div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>销售额合计 <strong>${money(tot.sales_amt)}</strong></div>
              <div style="color:#94a3b8;font-size:12px">${range} · ${(j.rows||[]).length} 行</div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          if (rdim !== 'product') {
            head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
            (j.rows || []).forEach((r) => {
              const tr = document.createElement('tr');
              tr.innerHTML = `<td>${r.dim_name || ''}</td>
                <td class="num">${r.bill_cnt || 0}</td>
                <td class="num">${Number(r.base_qty || 0).toLocaleString('zh-CN')}</td>
                <td class="num"><strong>${money(r.sales_amt)}</strong></td>
                <td class="num">${r.share_pct != null ? (Number(r.share_pct).toFixed(2) + '%') : '—'}</td>
                <td>${r.rank || ''}</td>`;
              tb.appendChild(tr);
            });
            if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">暂无排行数据</td></tr>';
          } else {
          // 管家婆 1:1 销售排行 19 列
          head.innerHTML = '<tr>' + [
            '商品编号','商品名称','品牌','规格','型号',
            '数量-整件散包','基本单位','基本数量','均价','实际销售金额(元)',
            '辅助单位1-销售数量',
            '辅助单位1-销售数量(向上取整)',
            '辅助单位2-销售数量',
            '辅助单位2-销售数量(向上取整)',
            '辅助单位3-销售数量',
            '辅助单位3-销售数量(向上取整)',
            '实际库存','可用库存','排名'
          ].map(h => '<th>' + h + '</th>').join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            const fmtAux = (n, ceil) => {
              const v = Number(n || 0);
              return v.toLocaleString('zh-CN', {maximumFractionDigits: 2});
            };
            tr.innerHTML = `<td>${r.sku || ''}</td>
              <td>${r.name || ''}</td><td>${r.brand || ''}</td><td>${r.spec || ''}</td><td>${r.model || ''}</td>
              <td>${r.qty_display || ''}</td><td>${r.base_unit || ''}</td>
              <td class="num">${Number(r.base_qty || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${money(r.avg_price)}</td><td class="num"><strong>${money(r.sales_amt)}</strong></td>
              <td class="num">${r.aux1_cnt != null ? fmtAux(r.aux1_cnt) : ''}</td>
              <td class="num">${r.aux1_ceil != null ? r.aux1_ceil : ''}</td>
              <td class="num">${r.aux2_cnt != null ? fmtAux(r.aux2_cnt) : ''}</td>
              <td class="num">${r.aux2_ceil != null ? r.aux2_ceil : ''}</td>
              <td class="num">${r.aux3_cnt != null ? fmtAux(r.aux3_cnt) : ''}</td>
              <td class="num">${r.aux3_ceil != null ? r.aux3_ceil : ''}</td>
              <td class="num">${Number(r.on_hand || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${Number(r.available || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td>${r.rank || ''}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="19" class="empty">暂无排行数据</td></tr>';
          }
          kpis.querySelectorAll('[data-rdim]').forEach((b) => {
            b.onclick = () => { window._rankDim = b.getAttribute('data-rdim'); loadReport().catch(()=>{}); };
          });
          kpis.querySelectorAll('[data-rob]').forEach((b) => {
            b.onclick = () => { window._rankOrder = b.getAttribute('data-rob'); loadReport().catch(()=>{}); };
          });
        } else {
          // 管家婆 1:1 销售明细 — 5 个 KPI 卡片（含环比/同比） + 3 个 Tab
          const sdRows = j.rows || [];
          const sdTot = j.totals || {};
          let totActualAmt = sdTot.sales_amt != null ? Number(sdTot.sales_amt) : 0;
          let totActualQty = sdTot.actual_qty != null ? Number(sdTot.actual_qty) : 0;
          let totGross = sdTot.gross != null ? Number(sdTot.gross) : 0;
          if (!totActualAmt && !totActualQty) {
            sdRows.forEach(r => { totActualAmt += Number(r.actual_amt||0); totActualQty += Number(r.actual_qty||0); totGross += Number(r.gross_profit||0); });
          }
          const sm = j.mom || {};
          const sy = j.yoy || {};
          const cardS = 'flex:1;min-width:150px;padding:10px 14px;background:#f8fafc;border-radius:8px;border:1px solid #e2e8f0';
          kpis.innerHTML = `<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px">
            <div style="${cardS}"><div style="font-size:12px;color:#64748b">实际销售金额(元)</div><div style="font-size:20px;font-weight:700;margin:3px 0">${money(totActualAmt)}</div><div style="font-size:11px;color:#94a3b8">${momYoyPair(sm.sales_amt, sy.sales_amt)}</div></div>
            <div style="${cardS}"><div style="font-size:12px;color:#64748b">实际销售数量</div><div style="font-size:20px;font-weight:700;margin:3px 0">${Number(totActualQty).toLocaleString('zh-CN')}</div><div style="font-size:11px;color:#94a3b8">${momYoyPair(sm.actual_qty, sy.actual_qty)}</div></div>
            <div style="${cardS}"><div style="font-size:12px;color:#64748b">毛利(元)</div><div style="font-size:20px;font-weight:700;margin:3px 0;color:#0f766e">${money(totGross)}</div><div style="font-size:11px;color:#94a3b8">${momYoyPair(sm.gross, sy.gross)}</div></div>
            <div style="${cardS}"><div style="font-size:12px;color:#64748b">应收(元)</div><div style="font-size:20px;font-weight:700;margin:3px 0">${money(totActualAmt)}</div><div style="font-size:11px;color:#94a3b8">${momYoyPair(sm.ar, sy.ar)}</div></div>
            <div style="${cardS}"><div style="font-size:12px;color:#64748b">利润(元)</div><div style="font-size:20px;font-weight:700;margin:3px 0;color:#0f766e">${money(totGross)}</div><div style="font-size:11px;color:#94a3b8">${momYoyPair(sm.profit, sy.profit)}</div></div>
          </div>
          <div style="display:flex;gap:6px;margin-bottom:10px;align-items:center">
            <button type="button" class="btn-ghost sa-mini on" id="btnSdDetail">按明细统计</button>
            <button type="button" class="btn-ghost sa-mini" id="btnSdBill">按单据统计</button>
            <button type="button" class="btn-ghost sa-mini" id="btnSdProduct">按商品统计</button>
            <span style="margin-left:auto;color:#94a3b8;font-size:12px">${j.note || ''} · ${range} · 共 ${sdRows.length} 行</span>
          </div>`;
          head.innerHTML = '<tr><th>业务日期</th><th>商品编号</th><th>单据编号</th><th>单据名称</th><th>客户</th><th>业务员</th><th>商品名称</th><th>基本单位</th><th>单位</th><th class="num">销售数量</th><th class="num">销售单价(元)</th><th class="num">销售金额(元)</th><th class="num">退货数量</th><th class="num">退货单价(元)</th><th class="num">退货金额(元)</th><th class="num">实际销售数量</th><th class="num">实际销售金额(元)</th><th class="num">成本金额(元)</th><th class="num">销售毛利(元)</th><th>备注</th><th>批次</th><th class="num">毛利率</th><th class="num">利润率</th></tr>';
          sdRows.forEach((r) => {
            const tr = document.createElement('tr');
            const mp = r.margin_pct != null ? (Number(r.margin_pct).toFixed(2) + '%') : '—';
            tr.innerHTML = `<td>${r.doc_date || ''}</td><td>${r.sku || ''}</td><td>${r.doc_no || ''}</td>
              <td>${r.doc_type_name || ''}</td><td>${r.partner_name || ''}</td><td>${r.salesperson || ''}</td>
              <td>${r.product_name || ''}</td><td>${r.base_unit || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${Number(r.sale_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.sale_price)}</td><td class="num">${money(r.sale_amt)}</td>
              <td class="num">${Number(r.ret_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.ret_price)}</td><td class="num">${money(r.ret_amt)}</td>
              <td class="num">${Number(r.actual_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.actual_amt)}</strong></td>
              <td class="num">${money(r.cost_total)}</td>
              <td class="num" style="color:#0f766e">${money(r.gross_profit)}</td>
              <td>${r.remark || ''}</td><td>${r.batch || ''}</td>
              <td class="num">${mp}</td><td class="num">${mp}</td>`;
            tb.appendChild(tr);
          });
          if (!sdRows.length) tb.innerHTML = '<tr><td colspan="23" class="empty">暂无销售明细</td></tr>';
          setTimeout(() => {
            const bd=$('btnSdDetail'), bb=$('btnSdBill'), bp=$('btnSdProduct');
            if(bd) bd.onclick=()=>{window._salesDetailView='detail';loadReport().catch(()=>{});};
            if(bb) bb.onclick=()=>{window._salesDetailView='bill';loadReport().catch(()=>{});};
            if(bp) bp.onclick=()=>{window._salesDetailView='product';loadReport().catch(()=>{});};
          }, 50);
        }
        return;
      }
      if (reportMode === 'flow_stats' || reportMode === 'r_inbound_stats' || reportMode === 'r_outbound_stats' || reportMode === 'r_transfer'
          || reportMode === 'r_other_in_stats' || reportMode === 'r_other_out_stats' || reportMode === 'r_other_io'
          || reportMode === 'asm_stats') {
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        syncReportPeriodSeg();
        const rctx2 = tabCtx[activeTab] || {};
        const FLOW_TYPE_BY_SLOT = {
          'report:r_inbound_stats': 'inbound',
          'report:r_outbound_stats': 'outbound',
          'report:r_transfer': 'stock_transfer',
          'report:r_other_in_stats': 'other_in',
          'report:r_other_out_stats': 'other_out',
          'report:r_other_io': 'other_io',
          'report:asm_stats': 'asm_stats',
        };
        const flowType = rctx2.flowType
          || FLOW_TYPE_BY_SLOT[activeTab]
          || (reportMode === 'flow_stats' ? 'inbound' : reportMode);
        const flowTag = rctx2.flowTag || (flowType === 'asm_stats' ? '[拆装]' : '');
        const fdim = (window._flowDim || 'product');
        const j = await api('/api/erp/flow-stats?type=' + encodeURIComponent(flowType)
          + '&dim=' + encodeURIComponent(fdim)
          + '&period=' + encodeURIComponent(reportPeriod || period || 'month')
          + '&tag=' + encodeURIComponent(flowTag)
          + '&limit=500');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode] || '单据统计';
        const tot = j.totals || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : '';
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <button type="button" class="btn-ghost sa-mini ${fdim==='product'?'on':''}" data-fdim="product">按商品</button>
            <button type="button" class="btn-ghost sa-mini ${fdim==='warehouse'?'on':''}" data-fdim="warehouse">按仓库</button>
            <button type="button" class="btn-ghost sa-mini ${fdim==='day'?'on':''}" data-fdim="day">按日期</button>
          </div>
          <div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>笔数 <strong>${tot.bill_cnt || 0}</strong></div>
            <div>数量 <strong>${Number(tot.qty || 0).toLocaleString('zh-CN')}</strong></div>
            <div>金额 <strong>${money(tot.amt)}</strong></div>
            <div>成本 <strong>${money(tot.cost_amt)}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${range}</div>
          </div>
          <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          if (fdim === 'product') {
            tr.innerHTML = `<td>${r.dim_key || ''}</td><td>${r.dim_name || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>`;
          } else if (fdim === 'warehouse' && (j.columns || []).length >= 6) {
            tr.innerHTML = `<td>${r.dim_key || ''}</td><td>${r.dim_name || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>`;
          } else if (fdim === 'day') {
            tr.innerHTML = `<td>${r.dim_key || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>`;
          } else {
            tr.innerHTML = `<td>${r.dim_key || ''}</td>
              <td class="num">${r.bill_cnt}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td><td class="num">${money(r.cost_amt)}</td>`;
          }
          tb.appendChild(tr);
        });
        if ((j.rows || []).length) {
          const tr = document.createElement('tr');
          tr.className = 'sa-total-row';
          const pad = (fdim === 'product' || ((j.columns || []).length >= 6 && fdim === 'warehouse'))
            ? '<td>合计</td><td></td>' : '<td>合计</td>';
          tr.innerHTML = `${pad}<td class="num">${tot.bill_cnt || 0}</td>
            <td class="num">${Number(tot.qty || 0).toLocaleString('zh-CN')}</td>
            <td class="num"><strong>${money(tot.amt)}</strong></td><td class="num">${money(tot.cost_amt)}</td>`;
          tb.appendChild(tr);
        }
        if (!(j.rows || []).length) tb.innerHTML = `<tr><td colspan="${(j.columns || []).length || 5}" class="empty">本期暂无数据</td></tr>`;
        kpis.querySelectorAll('[data-fdim]').forEach((b) => {
          b.onclick = () => { window._flowDim = b.getAttribute('data-fdim'); loadReport().catch(()=>{}); };
        });
        return;
      }
      if (reportMode === 'r_purchase_trend' || reportMode === 'r_purchase_detail') {
        const sk = reportMode === 'r_purchase_detail' ? 'detail' : 'daily';
        const dgran = (window._purchaseGran || 'day');
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        syncReportPeriodSeg();
        const j = await api('/api/erp/purchase-report?kind=' + sk + '&period=' + encodeURIComponent(reportPeriod || period || 'month') + '&granularity=' + encodeURIComponent(dgran) + '&limit=500');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode];
        kpis.style.display = '';
        const tot = j.totals || {};
        const range = (j.date_from && j.date_to) ? (`${j.date_from} ~ ${j.date_to}`) : '';
        if (sk === 'daily') {
          if ($('reportDailyGran')) {
            $('reportDailyGran').style.display = '';
            Array.from($('reportDailyGran').querySelectorAll('button')).forEach((b) => {
              b.className = (b.dataset.dgran === dgran) ? 'on' : '';
              b.onclick = () => { window._purchaseGran = b.dataset.dgran; loadReport().catch(()=>{}); };
            });
          }
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>实际进货金额 <strong>${money(tot.purchase_amt)}</strong></div>
            <div>实际进货数量 <strong>${Number(tot.purchase_qty || 0).toLocaleString('zh-CN')}</strong></div>
            <div>进货金额 <strong>${money(tot.in_amt)}</strong></div>
            <div>进退金额 <strong>${money(tot.ret_amt)}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${range}</div>
          </div><div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          if ((j.rows || []).length && $('reportChart')) {
            $('reportChart').style.display = '';
            drawDailyTrend(j.rows || [], 'purchase_amt');
          } else if ($('reportChart')) {
            $('reportChart').style.display = 'none';
          }
          head.innerHTML = '<tr><th>时间</th><th class="num">实际进货数量</th><th class="num">实际进货金额(元)</th><th class="num">进货金额(元)</th><th class="num">进退金额(元)</th><th class="num">应付(元)</th></tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.day || ''}</td>
              <td class="num">${Number(r.purchase_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.purchase_amt)}</strong></td>
              <td class="num">${money(r.in_amt)}</td>
              <td class="num">${money(r.ret_amt)}</td>
              <td class="num">${money(r.ap)}</td>`;
            tb.appendChild(tr);
          });
          if ((j.rows || []).length) {
            const tr = document.createElement('tr');
            tr.className = 'sa-total-row';
            tr.innerHTML = `<td>合计</td>
              <td class="num">${Number(tot.purchase_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(tot.purchase_amt)}</strong></td>
              <td class="num">${money(tot.in_amt)}</td>
              <td class="num">${money(tot.ret_amt)}</td>
              <td class="num">${money(tot.purchase_amt)}</td>`;
            tb.appendChild(tr);
          }
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">本期暂无进货/进退</td></tr>';
        } else {
          if ($('reportDailyGran')) $('reportDailyGran').style.display = 'none';
          if ($('reportChart')) $('reportChart').style.display = 'none';
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
            <div>实际进货金额 <strong>${money(tot.purchase_amt)}</strong></div>
            <div>实际进货数量 <strong>${Number(tot.purchase_qty || 0).toLocaleString('zh-CN')}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${range} · 共 ${(j.rows || []).length} 行</div>
          </div><div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.doc_date || ''}</td><td>${docNoLink(r.id, r.doc_no)}</td><td>${r.doc_type_name || ''}</td>
              <td>${r.partner_name || ''}</td><td>${r.salesperson || ''}</td><td>${r.warehouse || ''}</td>
              <td>${r.sku || ''}</td><td>${r.product_name || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${Number(r.in_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.in_price)}</td><td class="num">${money(r.in_amt)}</td>
              <td class="num">${Number(r.ret_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.ret_price)}</td><td class="num">${money(r.ret_amt)}</td>
              <td class="num">${Number(r.purchase_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.purchase_amt)}</strong></td>
              <td>${(r.remark || '').replace(/</g, '&lt;')}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = `<tr><td colspan="${(j.columns || []).length || 8}" class="empty">本期暂无进货明细</td></tr>`;
        }
        return;
      }
      const bizKinds = ['brand','price_level','stock_history','r_stock_hist','r_sales_perf','r_repurchase','r_op_daily','r_tier','r_income','r_expense','operators','turnover','stock_aging','r_stock_age','r_psi','r_price_track','r_dist_analysis','r_gift','r_share_hist','cost_report','r_cost_report','slow_moving','r_slow_moving','unsold','stock_abc','r_stock_abc','negative_stock','r_neg_stock','stock_negative','r_purchase_rank','purchase_rank','r_supplier_rank','supplier_rank','zero_stock','r_zero_stock','stock_zero','stock_dist','r_stock_dist','r_customer_rank','customer_rank','r_return_rank','return_rank','sales_return_rank','r_purchase_return_rank','purchase_return_rank','r_gross_rank','gross_rank','profit_rank','r_receipt_stats','receipt_stats','r_payment_stats','payment_stats','r_open_orders','open_orders','unfinished_orders'];
      if (bizKinds.includes(reportMode)) {
        const j = await api('/api/erp/biz-report?kind=' + encodeURIComponent(reportMode) + '&limit=500');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || titleMap[reportMode] || '报表';
        kpis.style.display = '';
        if (reportMode === 'cost_report' || reportMode === 'r_cost_report') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>SKU×仓 <strong>${tot.sku_cnt || (j.rows || []).length}</strong></div>
              <div>库存数量 <strong>${Number(tot.qty || 0).toLocaleString('zh-CN')}</strong></div>
              <div>库存成本 <strong>${money(tot.cost_amt)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.sku || ''}</td><td>${r.name || ''}</td><td>${r.warehouse || ''}</td>
              <td>${r.unit || ''}</td><td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.unit_cost)}</td><td class="num"><strong>${money(r.cost_amt)}</strong></td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="7" class="empty">暂无库存成本</td></tr>';
          return;
        }
        if (reportMode === 'slow_moving' || reportMode === 'r_slow_moving' || reportMode === 'unsold') {
          const never = (j.rows || []).filter((r) => !r.last_sell_date).length;
          const stale = (j.rows || []).filter((r) => Number(r.days_unsold || 0) >= 90).length;
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>商品 <strong>${(j.rows || []).length}</strong></div>
              <div>从未销售 <strong style="color:#b91c1c">${never}</strong></div>
              <div>≥90天未销 <strong style="color:#c2410c">${stale}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            const days = r.days_unsold == null ? '从未销售' : String(r.days_unsold);
            tr.innerHTML = `<td>${r.sku || ''}</td><td>${r.name || ''}</td>
              <td>${r.last_sell_date || '—'}</td><td class="num" style="color:${r.last_sell_date ? '#334155' : '#b91c1c'}">${days}</td>
              <td class="num">${Number(r.stock_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.stock_amt)}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.sell_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.sell_amt)}</td>
              <td class="num">${r.ret_cnt || 0}</td>
              <td class="num">${Number(r.ret_qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.ret_amt)}</td>
              <td class="num">${Number(r.qty_total || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.net_amt)}</strong></td>
              <td class="num">${money(r.profit)}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="15" class="empty">暂无滞销数据</td></tr>';
          return;
        }
        if (reportMode === 'stock_abc' || reportMode === 'r_stock_abc') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>SKU <strong>${tot.sku_cnt || (j.rows || []).length}</strong></div>
              <div>库存成本 <strong>${money(tot.cost_amt)}</strong></div>
              <div>A类 <strong style="color:#15803d">${tot.a || 0}</strong></div>
              <div>B类 <strong style="color:#ca8a04">${tot.b || 0}</strong></div>
              <div>C类 <strong style="color:#64748b">${tot.c || 0}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            const abc = r.abc || '';
            const col = abc === 'A' ? '#15803d' : (abc === 'B' ? '#ca8a04' : '#64748b');
            tr.innerHTML = `<td>${r.sku || ''}</td><td>${r.name || ''}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.cost_amt)}</strong></td>
              <td class="num">${r.share_pct != null ? r.share_pct + '%' : '—'}</td>
              <td class="num">${r.cum_pct != null ? r.cum_pct + '%' : '—'}</td>
              <td style="font-weight:700;color:${col}">${abc}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="7" class="empty">暂无库存</td></tr>';
          return;
        }
        if (reportMode === 'negative_stock' || reportMode === 'r_neg_stock' || reportMode === 'stock_negative') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>负库存行 <strong style="color:#b91c1c">${tot.sku_cnt || (j.rows || []).length}</strong></div>
              <div>合计数量 <strong style="color:#b91c1c">${Number(tot.qty || 0).toLocaleString('zh-CN')}</strong></div>
              <div>合计金额 <strong>${money(tot.cost_amt)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.sku || ''}</td><td title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.spec || ''}</td><td>${r.warehouse || ''}</td>
              <td class="num" style="color:#b91c1c;font-weight:700">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.unit_cost)}</td><td class="num">${money(r.cost_amt)}</td>
              <td>${r.unit || ''}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="9" class="empty">暂无负库存，账本正常</td></tr>';
          return;
        }
        if (reportMode === 'r_purchase_rank' || reportMode === 'purchase_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 个商品</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td><td>${r.sku || ''}</td>
              <td title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.spec || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="9" class="empty">近90天暂无进货</td></tr>';
          return;
        }
        if (reportMode === 'r_supplier_rank' || reportMode === 'supplier_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 家供应商</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td>
              <td>${r.last_date || '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">近90天暂无供应商进货</td></tr>';
          return;
        }
        if (reportMode === 'zero_stock' || reportMode === 'r_zero_stock' || reportMode === 'stock_zero') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>零库存商品 <strong>${tot.sku_cnt || (j.rows || []).length}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.sku || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.spec || ''}</td><td>${r.category || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td>${r.last_biz_date || '—'}</td>
              <td class="num">${r.idle_days != null ? r.idle_days : '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="9" class="empty">没有零库存商品</td></tr>';
          return;
        }
        if (reportMode === 'stock_dist' || reportMode === 'r_stock_dist') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>分布行 <strong>${tot.row_cnt || (j.rows || []).length}</strong></div>
              <div>多仓商品 <strong>${tot.multi_wh_sku || 0}</strong></div>
              <div>本页数量合计 <strong>${Number(tot.qty || 0).toLocaleString('zh-CN')}</strong></div>
              <div>本页金额 <strong>${money(tot.cost_amt)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            const multi = Number(r.wh_cnt || 0) > 1;
            tr.innerHTML = `<td>${r.sku || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td>
              <td>${r.warehouse || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.unit_cost)}</td>
              <td class="num">${money(r.cost_amt)}</td>
              <td class="num"${multi ? ' style="color:#b45309;font-weight:600"' : ''}>${r.wh_cnt || 1}</td>
              <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="10" class="empty">暂无库存分布</td></tr>';
          return;
        }
        if (reportMode === 'r_customer_rank' || reportMode === 'customer_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 家客户</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td>
              <td>${r.last_date || '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="6" class="empty">近90天暂无客户销售</td></tr>';
          return;
        }
        if (reportMode === 'r_return_rank' || reportMode === 'return_rank' || reportMode === 'sales_return_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 个商品</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td>${r.sku || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong style="color:#b91c1c">${money(r.amt)}</strong></td>
              <td>${r.last_date || '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="9" class="empty">近90天暂无销售退货</td></tr>';
          return;
        }
        if (reportMode === 'r_purchase_return_rank' || reportMode === 'purchase_return_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 个商品</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td>${r.sku || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong style="color:#b91c1c">${money(r.amt)}</strong></td>
              <td>${r.last_date || '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="9" class="empty">近90天暂无进货退货</td></tr>';
          return;
        }
        if (reportMode === 'r_gross_rank' || reportMode === 'gross_rank' || reportMode === 'profit_rank') {
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note || ''} · 共 ${(j.rows || []).length} 个商品</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            const gr = r.gross_rate != null ? (Number(r.gross_rate).toFixed(1) + '%') : '—';
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td>${r.sku || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td>${r.brand || ''}</td><td>${r.unit || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num">${money(r.amt)}</td>
              <td class="num">${money(r.cost_amt)}</td>
              <td class="num"><strong style="color:#0f766e">${money(r.gross)}</strong></td>
              <td class="num">${gr}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="11" class="empty">近90天暂无销售毛利</td></tr>';
          return;
        }
        if (reportMode === 'r_receipt_stats' || reportMode === 'receipt_stats' || reportMode === 'r_payment_stats' || reportMode === 'payment_stats') {
          const tot = j.totals || {};
          const isPay = reportMode === 'r_payment_stats' || reportMode === 'payment_stats';
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>${isPay ? '供应商' : '客户'}数 <strong>${tot.cnt || (j.rows || []).length}</strong></div>
              <div>${isPay ? '付款' : '收款'}合计 <strong>${money(tot.amt)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''}</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '</tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td class="num">${r.rank || ''}</td>
              <td class="cell-ellipsis" title="${String(r.name||'').replace(/"/g,'&quot;')}">${r.name || ''}</td>
              <td class="num">${r.bill_cnt || 0}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td>
              <td>${r.last_date || '—'}</td>`;
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = `<tr><td colspan="5" class="empty">近90天暂无${isPay ? '付款' : '收款'}</td></tr>`;
          return;
        }
        if (reportMode === 'r_open_orders' || reportMode === 'open_orders' || reportMode === 'unfinished_orders') {
          const tot = j.totals || {};
          kpis.innerHTML = `<div style="display:flex;gap:22px;flex-wrap:wrap">
              <div>销售订单 <strong>${tot.so_n || 0}</strong></div>
              <div>进货订单 <strong>${tot.po_n || 0}</strong></div>
              <div>金额合计 <strong>${money(tot.amt)}</strong></div>
            </div>
            <div style="color:#64748b;font-size:13px;margin-top:6px">${j.note || ''} · 双击行打开单据</div>`;
          head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${c}</th>`).join('') + '<th>跟进</th></tr>';
          (j.rows || []).forEach((r) => {
            const tr = document.createElement('tr');
            tr.style.cursor = 'pointer';
            tr.title = '点击打开单据';
            const openOne = () => openDocDetail(Number(r.id)).catch((e) => toast(e.message || '打开失败', 'err'));
            tr.onclick = (e) => {
              if (e.target.closest('button')) return;
              openOne();
            };
            tr.innerHTML = `<td>${r.type_label || r.doc_type || ''}</td>
              <td>${r.doc_no || ''}</td>
              <td>${r.doc_date || ''}</td>
              <td class="cell-ellipsis" title="${String(r.partner_name||'').replace(/"/g,'&quot;')}">${r.partner_name || ''}</td>
              <td>${r.warehouse || ''}</td>
              <td>${r.salesperson || ''}</td>
              <td>${r.state || ''}</td>
              <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
              <td class="num"><strong>${money(r.amt)}</strong></td>
              <td class="cell-ellipsis" title="${String(r.remark||'').replace(/"/g,'&quot;')}">${r.remark || ''}</td>
              <td><button type="button" class="link open-order-follow" data-id="${r.id}">跟进</button></td>`;
            const fb = tr.querySelector('.open-order-follow');
            if (fb) fb.onclick = (e) => { e.stopPropagation(); openOne(); };
            tb.appendChild(tr);
          });
          if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="11" class="empty">暂无未完成订单（部分调用/已过账未完结）</td></tr>';
          return;
        }
        if (j.note) {
          kpis.style.display = '';
          kpis.innerHTML = `<div style="color:#64748b;font-size:13px">${j.note}${j.formula ? ' · <code>' + j.formula + '</code>' : ''}</div>`;
        }
        const cols = j.columns || [];
        head.innerHTML = '<tr>' + cols.map((c) => `<th>${c}</th>`).join('') + '</tr>';
        (j.rows || []).forEach((r) => {
          const tr = document.createElement('tr');
          let cells = [];
          if (reportMode === 'stock_history' || reportMode === 'r_stock_hist') {
            cells = [r.created_at, r.doc_no, r.sku, r.product_name, r.warehouse, r.qty_delta];
          } else if (reportMode === 'turnover') {
            cells = [r.sku, r.name, r.stock_qty, r.out_90d, r.turns != null ? r.turns : '—', r.turn_days != null ? r.turn_days : '—'];
          } else if (reportMode === 'stock_aging' || reportMode === 'r_stock_age') {
            cells = [r.sku, r.name, r.warehouse, r.stock_qty, money(r.stock_amt), r.last_biz_date || '—', r.age_days != null ? r.age_days : '—', r.age_bucket || '—'];
          } else if (reportMode === 'r_psi') {
            cells = [r.sku, r.name, r.warehouse, r.open_qty, r.in_qty, r.out_qty, r.end_qty, money(r.end_amt)];
          } else if (reportMode === 'r_sales_perf') {
            cells = [r.person, r.bill_cnt, r.qty != null ? r.qty : '—', money(r.amt), money(r.cost_amt), money(r.gross), money(r.discount_amt)];
          } else if (reportMode === 'r_repurchase') {
            cells = [r.name, r.bill_cnt, money(r.amt), r.first_date || '', r.last_date || '',
              r.span_days != null ? r.span_days : '—',
              r.idle_days != null ? r.idle_days : '—',
              (r.repurchase_rate != null ? r.repurchase_rate + '%' : '—'),
              r.exception_flag || '—'];
          } else if (reportMode === 'r_price_track') {
            cells = [r.sku, r.name, money(r.cost), money(r.price), money(r.trade_price),
              r.last_sell_price != null ? money(r.last_sell_price) : '—', r.last_sell_date || '—', r.last_sell_partner || '—',
              r.last_buy_price != null ? money(r.last_buy_price) : '—', r.last_buy_date || '—', r.last_buy_partner || '—',
              r.sell_diff != null ? money(r.sell_diff) : '—'];
          } else if (reportMode === 'r_dist_analysis') {
            cells = [r.sku, r.name, r.wh_cnt, r.stock_qty, r.partner_cnt, r.sell_qty_90d, money(r.sell_amt_90d)];
          } else if (reportMode === 'r_gift') {
            cells = [r.doc_date, r.doc_no, r.partner, r.sku, r.name, r.qty, money(r.cost_amt), r.note || '', r.salesperson || ''];
          } else if (reportMode === 'r_share_hist') {
            cells = [r.shared_at, r.type_label, r.doc_no, r.partner_name, r.shared_by, r.channel, r.doc_date];
          } else if (reportMode === 'r_op_daily') {
            cells = [r.person, r.doc_type, r.draft_n || 0, r.conf_n || 0, r.void_n || 0, r.cnt, r.qty != null ? r.qty : '—', money(r.amt)];
          } else if (reportMode === 'r_tier') {
            cells = [r.tier || '', r.name || '', r.count != null ? r.count : '—', r.balance != null ? money(r.balance) : '—', r.contact || '', r.phone || ''];
          } else if (reportMode === 'r_expense') {
            cells = [r.section || '', r.ym || '', r.subject || '', r.cnt, money(r.amt), r.last_date || ''];
          } else if (reportMode === 'brand') {
            cells = [r.brand, r.cnt];
          } else if (reportMode === 'price_level') {
            cells = [r.sku, r.name, money(r.cost), money(r.price), money(r.trade_price)];
          } else if (reportMode === 'r_income') {
            cells = [r.ym, r.cnt, r.qty != null ? r.qty : '—', money(r.amt), r.partner_cnt != null ? r.partner_cnt : '—', r.sp_cnt != null ? r.sp_cnt : '—'];
          } else if (reportMode === 'operators') {
            cells = [r.name, r.dept, r.roles];
          } else {
            cells = Object.values(r);
          }
          tr.innerHTML = cells.map((c) => `<td>${c == null ? '' : c}</td>`).join('');
          tb.appendChild(tr);
        });
        if (!(j.rows || []).length) tb.innerHTML = `<tr><td colspan="${cols.length || 4}" class="empty">暂无数据</td></tr>`;
        return;
      }
      if (reportMode === 'overdue_arap') {
        const side = (window._overdueSide === 'payable') ? 'payable' : 'receivable';
        const kind = side === 'payable' ? 'supplier' : 'customer';
        const days = Math.max(1, Math.min(3650, Number(window._overdueDays || 30) || 30));
        window._overdueDays = days;
        const viewColl = side === 'receivable' && (window._overdueView || 'collection') === 'collection';
        if (viewColl) {
          const j = await api('/api/erp/ar-collection-list?days=' + days + '&limit=200');
          if (!beginPaint()) return;
          if ($('reportPlSubject')) $('reportPlSubject').style.display = 'none';
          if ($('reportPlHideZero')) $('reportPlHideZero').style.display = 'none';
          const items = j.items || [];
          window._arCollScripts = items.map((r) => r.script || '');
          kpis.style.display = '';
          const dayBtns = [7, 30, 60, 90, 180].map(d =>
            `<button type="button" class="btn-ghost sa-mini ${Number(window._overdueDays)===d?'on':''}" data-od-days="${d}">≥${d}天</button>`
          ).join('');
          kpis.innerHTML = `<div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn-ghost sa-mini on" id="btnOdRecv">应收款</button>
            <button type="button" class="btn-ghost sa-mini" id="btnOdPay">应付款</button>
            <button type="button" class="btn-ghost sa-mini on" id="btnOdColl">催款清单</button>
            <button type="button" class="btn-ghost sa-mini" id="btnOdBills">逐笔单据</button>
            <span style="width:1px;height:18px;background:#e2e8f0"></span>
            ${dayBtns}
            <div>超期 <strong style="color:#b91c1c">${j.overdue_partners || items.length}</strong> 户 · 合计 <strong style="color:#b91c1c">${money(j.overdue_amt_sum)}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${j.note || '一键复制话术，不发送、不写原 ERP'}</div>
          </div>`;
          if ($('reportTitle')) $('reportTitle').textContent = j.title || '应收超期催款清单';
          head.innerHTML = '<tr><th>客户</th><th class="num">超期天数</th><th class="num">超期金额</th><th>账龄段</th><th class="num">紧急度</th><th>催款话术</th></tr>';
          tb.innerHTML = '';
          items.forEach((r, idx) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.name || ''}</td><td class="num">${r.age_days || 0}</td>
              <td class="num" style="color:#b91c1c"><strong>${money(r.overdue_amt)}</strong></td>
              <td>${r.bucket || ''}</td><td class="num">${r.urgency || ''}</td>
              <td><button type="button" class="btn-ghost sa-mini" data-copy-ar="${idx}">复制话术</button></td>`;
            tb.appendChild(tr);
          });
          if (!items.length) tb.innerHTML = '<tr><td colspan="6" class="empty">暂无超期客户</td></tr>';
          tb.querySelectorAll('[data-copy-ar]').forEach((b) => {
            b.onclick = () => {
              const idx = Number(b.getAttribute('data-copy-ar'));
              copyEssenceText((window._arCollScripts || [])[idx] || '');
            };
          });
          kpis.querySelectorAll('[data-od-days]').forEach((b) => {
            b.onclick = () => { window._overdueDays = Number(b.getAttribute('data-od-days')); loadReport().catch(()=>{}); };
          });
          if ($('btnOdPay')) $('btnOdPay').onclick = () => { window._overdueSide = 'payable'; window._overdueView = 'bills'; loadReport().catch(()=>{}); };
          if ($('btnOdRecv')) $('btnOdRecv').onclick = () => { window._overdueSide = 'receivable'; window._overdueView = 'collection'; loadReport().catch(()=>{}); };
          if ($('btnOdColl')) $('btnOdColl').onclick = () => { window._overdueView = 'collection'; loadReport().catch(()=>{}); };
          if ($('btnOdBills')) $('btnOdBills').onclick = () => { window._overdueView = 'bills'; loadReport().catch(()=>{}); };
          return;
        }
        const j = await api('/api/erp/overdue-bills?kind=' + kind + '&days=' + days + '&limit=500');
        if (!beginPaint()) return;
        // 筛选控件：按名称搜索 + 隐藏零值未结算
        const odRows = j.rows || [];
        const odPartners = [...new Set(odRows.map(r => r.partner_name || '').filter(Boolean))];
        if ($('reportPlSubject')) {
          $('reportPlSubject').style.display = '';
          $('reportPlSubject').innerHTML = '<option value="">全部' + (kind === 'supplier' ? '供应商' : '客户') + '</option>' + odPartners.map(s => `<option value="${s}">${s}</option>`).join('');
          $('reportPlSubject').onchange = () => { paintOverdue(); };
        }
        if ($('reportPlHideZero')) $('reportPlHideZero').style.display = '';
        const odHideZero = $('reportPlHideZeroCb');
        if (odHideZero) { odHideZero.checked = false; odHideZero.onchange = () => { paintOverdue(); }; }
        window._odData = odRows;
        const partnerH = kind === 'supplier' ? '供应商名称' : '客户名称';
        const dueH = kind === 'supplier' ? '付款期限' : '收款期限';
        const paintOverdue = () => {
          if (!stillMine()) return;
          let f = window._odData || [];
          const partner = $('reportPlSubject') ? $('reportPlSubject').value : '';
          if (partner) f = f.filter(r => r.partner_name === partner);
          if (odHideZero && odHideZero.checked) f = f.filter(r => (r.unsettled_amt || 0) > 0.01);
          kpis.style.display = '';
          const totalUnsettled = f.reduce((s, r) => s + (r.unsettled_amt || 0), 0);
          const dayBtns = [7, 30, 60, 90, 180].map(d =>
            `<button type="button" class="btn-ghost sa-mini ${Number(window._overdueDays)===d?'on':''}" data-od-days="${d}">≥${d}天</button>`
          ).join('');
          kpis.innerHTML = `<div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn-ghost sa-mini ${side==='receivable'?'on':''}" id="btnOdRecv">应收款</button>
            <button type="button" class="btn-ghost sa-mini ${side==='payable'?'on':''}" id="btnOdPay">应付款</button>
            ${side==='receivable' ? '<button type="button" class="btn-ghost sa-mini" id="btnOdColl">催款清单</button><button type="button" class="btn-ghost sa-mini on" id="btnOdBills">逐笔单据</button>' : ''}
            <span style="width:1px;height:18px;background:#e2e8f0"></span>
            ${dayBtns}
            <button type="button" class="btn-ghost sa-mini" id="btnOdDaysCustom">自定义…</button>
            <div>逾期单据 <strong>${f.length}</strong> 笔 · 未结算 <strong style="color:#b91c1c">${money(totalUnsettled)}</strong></div>
            <div style="color:#94a3b8;font-size:12px">${j.note || ''}</div>
          </div>`;
          head.innerHTML = `<tr><th>单据类型</th><th>单据编号</th><th>${partnerH}</th><th>业务日期</th><th class="num">单据金额</th><th>${dueH}</th><th class="num">未结算金额</th><th>制单人</th></tr>`;
          tb.innerHTML = '';
          f.forEach((r) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td>${r.doc_type_name || r.doc_type || ''}</td><td>${r.doc_no || ''}</td>
              <td>${r.partner_name || ''}</td><td>${r.doc_date || ''}</td>
              <td class="num">${money(r.total_amt)}</td><td>${r.due_date || ''}</td>
              <td class="num" style="color:#b91c1c"><strong>${money(r.unsettled_amt)}</strong></td>
              <td>${r.created_by || ''}</td>`;
            tb.appendChild(tr);
          });
          if (!f.length) tb.innerHTML = '<tr><td colspan="8" class="empty">暂无匹配的超期单据</td></tr>';
          kpis.querySelectorAll('[data-od-days]').forEach((b) => {
            b.onclick = () => { window._overdueDays = Number(b.getAttribute('data-od-days')); loadReport().catch(()=>{}); };
          });
          if ($('btnOdDaysCustom')) $('btnOdDaysCustom').onclick = () => {
            const v = prompt('超期天数下限（天）', String(window._overdueDays || 30));
            if (v == null) return;
            const n = Number(v);
            if (!Number.isFinite(n) || n < 1) return;
            window._overdueDays = Math.floor(n);
            loadReport().catch(()=>{});
          };
          if ($('btnOdColl')) $('btnOdColl').onclick = () => { window._overdueView = 'collection'; loadReport().catch(()=>{}); };
          if ($('btnOdBills')) $('btnOdBills').onclick = () => { window._overdueView = 'bills'; loadReport().catch(()=>{}); };
        };
        paintOverdue();
        if ($('btnOdRecv')) $('btnOdRecv').onclick = () => { window._overdueSide = 'receivable'; window._overdueView = 'collection'; loadReport().catch(()=>{}); };
        if ($('btnOdPay')) $('btnOdPay').onclick = () => { window._overdueSide = 'payable'; window._overdueView = 'bills'; loadReport().catch(()=>{}); };
        return;
      }
      if (reportMode === 'r_customer_analysis') {
        const usePeriod = reportPeriod || period || 'month';
        if ($('reportPeriodSeg')) $('reportPeriodSeg').style.display = '';
        syncReportPeriodSeg();
        const j = await api('/api/erp/customer-analysis?period=' + encodeURIComponent(usePeriod) + '&limit=500');
        if (!beginPaint()) return;
        if (!j.ok) { tb.innerHTML = `<tr><td class="empty">${j.error || '加载失败'}</td></tr>`; return; }
        $('reportTitle').textContent = j.title || '客户分析';
        // 筛选控件：分类 + 搜索 + 隐藏零值
        const cats = [...new Set((j.rows || []).map(r => r.category || '未分类').filter(Boolean))];
        if ($('reportPlSubject')) {
          $('reportPlSubject').style.display = '';
          $('reportPlSubject').innerHTML = '<option value="">全部客户分类</option>' + cats.map(s => `<option value="${s}">${s}</option>`).join('');
          $('reportPlSubject').onchange = () => { paintCa(); };
        }
        if ($('reportPlHideZero')) $('reportPlHideZero').style.display = '';
        const hideZero = $('reportPlHideZeroCb');
        if (hideZero) { hideZero.checked = false; hideZero.onchange = () => { paintCa(); }; }
        let caRows = [];
        let caCache = (j.rows || []);
        window._caPaint = null;
        const paintCa = () => {
          if (!stillMine()) return;
          let f = caCache;
          const cat = $('reportPlSubject') ? $('reportPlSubject').value : '';
          if (cat) f = f.filter(r => (r.category || '未分类') === cat);
          if (hideZero && hideZero.checked) f = f.filter(r => (r.curr_amt || 0) > 0.01);
          caRows = f;
          const idleMin = Number(window._caIdleDaysMin || 0) || 0;
          if (idleMin > 0) f = f.filter(r => Number(r.idle_days || 0) >= idleMin);
          caRows = f;
          const idleBtns = [0, 30, 60, 90, 180].map(d =>
            `<button type="button" class="btn-ghost sa-mini ${Number(window._caIdleDaysMin||0)===d?'on':''}" data-ca-idle="${d}">${d===0?'全部':('未交易≥'+d+'天')}</button>`
          ).join('');
          kpis.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:6px">${idleBtns}</div>
            <div style="color:#64748b;font-size:13px">${j.note || ''} · ${(j.date_from && j.date_to) ? (j.date_from + ' ~ ' + j.date_to) : ''} · 共 ${f.length} 户</div>`;
          head.innerHTML = '<tr><th>客户名称</th><th class="num">交易次数</th><th class="num">拿货SKU数</th><th>首次交易时间</th><th>最近一次交易时间</th><th class="num">未交易天数</th><th class="num">本期交易金额</th><th class="num">上期交易金额</th><th class="num">去年同期交易金额</th><th class="num">累计应收</th><th class="num">交易金额环比</th><th class="num">交易金额年同比</th></tr>';
          tb.innerHTML = '';
          f.forEach((r) => {
            const tr = document.createElement('tr');
            const mom = r.mom_pct != null ? (Number(r.mom_pct).toFixed(2) + '%') : '—';
            const yoy = r.yoy_pct != null ? (Number(r.yoy_pct).toFixed(2) + '%') : '—';
            tr.innerHTML = `<td>${r.name || ''}${r.category ? '<br/><span style="font-size:11px;color:#94a3b8">'+r.category+'</span>' : ''}</td>
              <td class="num">${r.trade_count || 0}</td><td class="num">${r.sku_count || 0}</td>
              <td>${r.first_trade || ''}</td><td>${r.last_trade || ''}</td>
              <td class="num">${r.idle_days === '' || r.idle_days == null ? '—' : r.idle_days}</td>
              <td class="num"><strong>${money(r.curr_amt)}</strong></td>
              <td class="num">${money(r.prev_amt)}</td><td class="num">${money(r.yoy_amt)}</td>
              <td class="num">${money(r.ar_balance)}</td>
              <td class="num">${mom}</td><td class="num">${yoy}</td>`;
            tb.appendChild(tr);
          });
          if (!f.length) tb.innerHTML = '<tr><td colspan="13" class="empty">暂无匹配的客户记录</td></tr>';
          kpis.querySelectorAll('[data-ca-idle]').forEach((b) => {
            b.onclick = () => { window._caIdleDaysMin = Number(b.getAttribute('data-ca-idle')); paintCa(); };
          });
        };
        window._caPaint = paintCa;
        paintCa();
      }
      if (reportMode === 'customer_recon' || reportMode === 'supplier_recon') {
        const kind = reportMode === 'supplier_recon' ? 'supplier' : 'customer';
        const [j, ageJ] = await Promise.all([
          api('/api/erp/partner-balances?kind=' + kind),
          api('/api/erp/partner-aging?kind=' + kind).catch(() => ({ rows: [] })),
        ]);
        if (!beginPaint()) return;
        if (!j || j.ok === false) {
          tb.innerHTML = `<tr><td colspan="10" class="empty">${(j && j.error) || '对账加载失败（可点刷新重试）'}</td></tr>`;
          return;
        }
        const ageMap = {};
        (ageJ.rows || []).forEach((a) => { ageMap[String(a.name || '')] = a; });
        const balLab = kind === 'supplier' ? '累计应付' : '累计应收';
        head.innerHTML = `<tr><th>#</th><th>往来</th><th>联系人</th><th>电话</th><th class="num">借方</th><th class="num">贷方</th><th class="num">${balLab}</th><th class="num">账龄(天)</th><th>账龄分段</th><th>最近单据</th></tr>`;
        const rows = j.rows || [];
        const chunk = 80;
        let i = 0;
        const paintChunk = () => {
          if (!stillMine()) return;
          const end = Math.min(i + chunk, rows.length);
          const frag = document.createDocumentFragment();
          for (; i < end; i++) {
            const r = rows[i];
            const age = ageMap[String(r.name || '')] || {};
            const tr = document.createElement('tr');
            const overdue = Number(age.overdue || 0) || (Number(age.age_days || 0) > 90);
            tr.innerHTML = `<td>${i + 1}</td><td>${r.name || ''}</td><td>${r.contact || ''}</td><td>${r.phone || ''}</td>
              <td class="num">${money(r.debit)}</td><td class="num">${money(r.credit)}</td>
              <td class="num"><strong style="${overdue ? 'color:#b91c1c' : ''}">${money(r.balance)}</strong> ${r.label || ''}</td>
              <td class="num">${age.age_days != null ? age.age_days : '—'}</td>
              <td>${age.bucket || '—'}</td>
              <td>${age.last_bill_date || ''}</td>`;
            frag.appendChild(tr);
          }
          tb.appendChild(frag);
          if (i < rows.length) {
            setTimeout(paintChunk, 0);
          } else if (!rows.length) {
            tb.innerHTML = '<tr><td colspan="10" class="empty">暂无余额往来（仅统计已过账单据）</td></tr>';
          }
        };
        paintChunk();
        return;
      }
      if (reportMode === 'so_exec' || reportMode === 'po_exec') {
        const t = reportMode === 'po_exec' ? 'po' : 'so';
        const tabTitle = ((openTabs.find((x) => x.key === activeTab) || {}).title) || '';
        const isTrack = /跟踪/.test(tabTitle);
        const execTitle = isTrack
          ? (t === 'po' ? '进货订单跟踪表' : '销售订单跟踪表')
          : (t === 'po' ? '进货订单执行表' : '销售订单执行表');
        const j = await api('/api/erp/order-exec?type=' + t);
        if (!beginPaint()) return;
        $('reportTitle').textContent = execTitle;
        // 合计行计算
        let rows = j.rows || [];
        if (isTrack) {
          // 跟踪表：只看未执行完的已过账/部分调用订单，按开单天数倒序
          rows = rows.filter((r) => {
            const left = Number(r.open_qty != null ? r.open_qty : (Number(r.order_qty || 0) - Number(r.fulfilled_qty || 0)));
            const st = String(r.gjp_state || r.exec_state || r.status || '');
            return left > 1e-6 && st !== '已完成' && String(r.status || '') !== 'draft';
          }).sort((a, b) => Number(b.days_open || 0) - Number(a.days_open || 0));
        }
        const totOrderQty = sumNum(rows, 'order_qty');
        const totOrderAmt = sumNum(rows, 'order_amt');
        const totFulfilledQty = sumNum(rows, 'fulfilled_qty');
        const totFulfilledAmt = sumNum(rows, 'fulfilled_amt');
        const totOpenQty = rows.reduce((s, r) => s + Number(r.open_qty != null ? r.open_qty : Math.max(0, Number(r.order_qty || 0) - Number(r.fulfilled_qty || 0))), 0);
        const execRate = totOrderAmt > 0 ? (totFulfilledAmt / totOrderAmt * 100).toFixed(1) + '%' : '—';
        kpis.style.display = '';
        kpis.innerHTML = `<div style="display:flex;gap:28px;flex-wrap:wrap">
          <div>订单金额 <strong>${money(totOrderAmt)}</strong></div>
          <div>已执行金额 <strong>${money(totFulfilledAmt)}</strong></div>
          <div>未执行数量 <strong>${totOpenQty.toLocaleString('zh-CN', {maximumFractionDigits: 2})}</strong></div>
          <div>执行率 <strong>${execRate}</strong></div>
          <div style="color:#94a3b8;font-size:12px">${isTrack ? '跟踪未完结 · ' : ''}共 ${rows.length} 单 · 双击打开</div>
        </div>`;
        head.innerHTML = isTrack
          ? '<tr><th>#</th><th>订单号</th><th>日期</th><th class="num">开单天数</th><th>往来单位</th><th>业务员</th><th>仓库</th><th class="num">订单数量</th><th class="num">订单金额(元)</th><th class="num">已执行数量</th><th class="num">未执行数量</th><th class="num">未执行金额(元)</th><th class="num">执行率</th><th>执行状态</th></tr>'
          : '<tr><th>#</th><th>订单号</th><th>日期</th><th>往来单位</th><th>业务员</th><th>仓库</th><th class="num">订单数量</th><th class="num">订单金额(元)</th><th class="num">已执行数量</th><th class="num">已执行金额(元)</th><th class="num">未执行数量</th><th class="num">未执行金额(元)</th><th class="num">关联单数</th><th class="num">执行率</th><th>执行状态</th><th>单据状态</th></tr>';
        rows.forEach((r, i) => {
          const tr = document.createElement('tr');
          tr.style.cursor = 'pointer';
          tr.title = '双击打开订单';
          tr.ondblclick = () => openDocDetail(Number(r.order_id || r.id)).catch((e) => toast(e.message || '打开失败', 'err'));
          const rate = r.exec_pct != null ? Number(r.exec_pct).toFixed(1) + '%' : '—';
          const rateColor = r.exec_pct >= 100 ? '#0f766e' : (r.exec_pct > 0 ? '#d97706' : '#94a3b8');
          const leftQty = Number(r.open_qty != null ? r.open_qty : Math.max(0, Number(r.order_qty || 0) - Number(r.fulfilled_qty || 0)));
          const leftAmt = Number(r.open_amt != null ? r.open_amt : Math.max(0, Number(r.order_amt || 0) - Number(r.fulfilled_amt || 0)));
          if (isTrack) {
            tr.innerHTML = `<td>${i + 1}</td><td>${docNoLink(r.order_id || r.id, r.doc_no)}</td><td>${r.doc_date || ''}</td>
              <td class="num"><strong>${r.days_open != null ? r.days_open : '—'}</strong></td>
              <td class="cell-ellipsis" title="${String(r.partner_name||'').replace(/"/g,'&quot;')}">${r.partner_name || ''}</td>
              <td>${r.salesperson || ''}</td><td>${r.warehouse || ''}</td>
              <td class="num">${Number(r.order_qty || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${money(r.order_amt)}</td>
              <td class="num">${Number(r.fulfilled_qty || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num"><strong>${leftQty.toLocaleString('zh-CN', {maximumFractionDigits: 2})}</strong></td>
              <td class="num">${money(leftAmt)}</td>
              <td class="num" style="color:${rateColor}"><strong>${rate}</strong></td>
              <td>${r.exec_state || r.gjp_state || ''}</td>`;
          } else {
            tr.innerHTML = `<td>${i + 1}</td><td>${docNoLink(r.order_id || r.id, r.doc_no)}</td><td>${r.doc_date || ''}</td><td>${r.partner_name || ''}</td>
              <td>${r.salesperson || ''}</td><td>${r.warehouse || ''}</td>
              <td class="num">${Number(r.order_qty || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${money(r.order_amt)}</td>
              <td class="num">${Number(r.fulfilled_qty || 0).toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${money(r.fulfilled_amt)}</td>
              <td class="num">${leftQty.toLocaleString('zh-CN', {maximumFractionDigits: 2})}</td>
              <td class="num">${money(leftAmt)}</td>
              <td class="num">${Number(r.bill_count || 0)}</td>
              <td class="num" style="color:${rateColor}"><strong>${rate}</strong></td>
              <td>${r.exec_state || r.gjp_state || ''}</td>
              <td>${statusText(r.status, r)}</td>`;
          }
          tb.appendChild(tr);
        });
        if (!rows.length) tb.innerHTML = `<tr><td colspan="${isTrack ? 14 : 16}" class="empty">${isTrack ? '暂无未完结订单' : '暂无订单'}</td></tr>`;
        return;
      }
      if (reportMode === 'sales_analysis' || reportMode === 'purchase_analysis') {
        const kind = reportMode === 'purchase_analysis' ? 'purchase' : 'sales';
        const saTabs = $('reportSaTabs');
        const rank = $('reportRank');
        const hint = $('reportSaHint');
        syncReportPeriodSeg();
        if (kind === 'sales') {
          if (saTabs) {
            saTabs.style.display = '';
            saTabs.innerHTML = `
              <button type="button" data-sa-dim="overview">概况</button>
              <button type="button" data-sa-dim="partner">客户</button>
              <button type="button" data-sa-dim="operator">业务员</button>
              <button type="button" data-sa-dim="product">商品</button>`;
            saTabs.querySelectorAll('button').forEach((b) => {
              b.classList.toggle('on', b.dataset.saDim === (reportSaDim || 'partner'));
            });
          }
          if ($('reportSaDateBar')) {
            $('reportSaDateBar').style.display = '';
            $('reportSaDateBar').querySelectorAll('.sa-date-btn').forEach((b) => {
              b.classList.toggle('on', (b.dataset.range || 'all') === (reportSaDateRange || 'all'));
            });
          }
        } else if (saTabs) {
          // 进货分析：显示自己的维度 Tab
          saTabs.style.display = '';
          saTabs.innerHTML = `
            <button type="button" data-sa-dim="product" class="${(window._purchaseSaDim !== 'category') ? 'on' : ''}">按商品统计</button>
            <button type="button" data-sa-dim="category" class="${(window._purchaseSaDim === 'category') ? 'on' : ''}">按商品分类统计</button>
          `;
          setTimeout(() => {
            saTabs.querySelectorAll('button').forEach((b) => {
              b.onclick = () => { window._purchaseSaDim = b.dataset.saDim; loadReport().catch(()=>{}); };
            });
          }, 10);
        }
        const usePeriod = reportPeriod || 'month';
        const dimQ = kind === 'sales' ? ('&dim=' + encodeURIComponent(reportSaDim || 'salesperson')) : '';
        const whQ = (kind === 'purchase' && window._purchaseWh)
          ? ('&warehouse=' + encodeURIComponent(window._purchaseWh))
          : '';
        let dateQ = '';
        if (kind === 'sales' && reportSaDateRange && reportSaDateRange !== 'all') {
          const dr = getSaDateRange(reportSaDateRange);
          if (dr) dateQ = '&from_date=' + encodeURIComponent(dr.from) + '&to_date=' + encodeURIComponent(dr.to);
        }
        const j = await api('/api/erp/analysis?kind=' + kind + '&period=' + encodeURIComponent(usePeriod) + dimQ + whQ + dateQ);
        if (!beginPaint()) return;
        const k = j.kpis || {};
        kpis.style.display = '';
        kpis.className = kind === 'sales' ? 'sa-kpi-row' : 'card';
        if (kind === 'purchase') {
          // 进货分析 KPI 卡片 + 仓库筛选（P2-10）
          const pk = j.kpis || {};
          const purAmt = Number(pk.amt || 0), purQty = Number(pk.qty || 0), purRet = Number(pk.ret_amt || 0), purBills = Number(pk.bills || 0);
          kpis.className = 'sa-kpi-row';
          let whOpts = '<option value="">全部仓库</option>';
          try {
            const whJ = await api('/api/erp/warehouses');
            const whRows = (whJ && (whJ.rows || whJ.warehouses || whJ.items)) || (Array.isArray(whJ) ? whJ : []);
            const names = whRows.map(w => (typeof w === 'string' ? w : (w.name || w.warehouse || ''))).filter(Boolean);
            whOpts += names.map(n => `<option value="${n}" ${window._purchaseWh===n?'selected':''}>${n}</option>`).join('');
          } catch (_) {}
          kpis.innerHTML = `
            <div style="flex:1 1 100%;display:flex;gap:8px;align-items:center;margin-bottom:4px">
              <label style="font-size:12px;color:#64748b">仓库</label>
              <select id="paWhSelect" style="min-width:140px;padding:4px 8px;border:1px solid #e2e8f0;border-radius:6px">${whOpts}</select>
            </div>
            <div class="sa-kpi"><div class="lab">实际进货金额</div><div class="val">${money(purAmt)}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
            <div class="sa-kpi"><div class="lab">实际进货数量</div><div class="val">${Number(purQty).toLocaleString('zh-CN')}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
            <div class="sa-kpi"><div class="lab">退货金额</div><div class="val">${money(purRet)}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
            <div class="sa-kpi"><div class="lab">进货笔数</div><div class="val">${Number(purBills).toLocaleString('zh-CN')}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>`;
          setTimeout(() => {
            const sel = $('paWhSelect');
            if (sel) sel.onchange = () => { window._purchaseWh = sel.value || ''; loadReport().catch(()=>{}); };
          }, 20);
          if (rank) { rank.style.display = ''; }
          if (hint) hint.style.display = 'none';
          if ($('reportSaLayout')) {
            $('reportSaLayout').classList.remove('sa-layout--stack');
            $('reportSaLayout').classList.add('sa-layout--split');
          }
          const paDim = (window._purchaseSaDim === 'category') ? 'category' : 'product';
          const paMetric = window._purchaseSaMetric || 'amt';
          const metricLabel = paMetric === 'amt' ? '实际进货金额' : (paMetric === 'qty' ? '实际进货数量' : '进货均价');
          const allRows = paDim === 'category' ? (j.category_rows || []) : (j.rows || []);
          const ranked = allRows
            .map((r) => ({ r, v: Number(r[paMetric] || 0) }))
            .filter((x) => x.v > 0)
            .sort((a, b) => b.v - a.v)
            .slice(0, 5);
          const maxV = Math.max(...ranked.map((x) => x.v), 1);
          rank.style.maxWidth = '260px';
          rank.style.display = ranked.length ? '' : 'none';
          rank.innerHTML = `
            <div class="card" style="margin-bottom:10px">
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
                <div style="font-weight:600;font-size:13px">${paDim === 'category' ? '商品分类排行榜' : '商品排行榜'}</div>
                <div class="sa-rank-metrics" id="reportPaRankMetrics" style="display:flex;gap:4px">
                  <button type="button" data-pa-metric="amt" class="btn-ghost sa-mini ${paMetric==='amt'?'on':''}" style="font-size:10px;padding:2px 6px">金额</button>
                  <button type="button" data-pa-metric="qty" class="btn-ghost sa-mini ${paMetric==='qty'?'on':''}" style="font-size:10px;padding:2px 6px">数量</button>
                  <button type="button" data-pa-metric="avg_price" class="btn-ghost sa-mini ${paMetric==='avg_price'?'on':''}" style="font-size:10px;padding:2px 6px">均价</button>
                </div>
              </div>
              <div style="font-size:10px;color:#94a3b8;margin-bottom:6px">${metricLabel}</div>
              ${ranked.length ? ranked.map((x, i) => {
                const pct = Math.max(4, Math.round(x.v / maxV * 100));
                const name = (x.r.product_name || x.r.name || x.r.sku || x.r.category || '—').slice(0, 16);
                const valStr = paMetric === 'qty'
                  ? Number(x.v).toLocaleString('zh-CN', {maximumFractionDigits: 2})
                  : money(x.v);
                return `<div class="sa-bar-row" style="margin-bottom:4px">
                  <span class="sa-bar-i">${i + 1}</span>
                  <div class="sa-bar-name" title="${name}">${name}</div>
                  <div class="sa-bar-track" style="flex:1;margin:0 6px"><div class="sa-bar-fill" style="width:${pct}%"></div></div>
                  <div class="sa-bar-amt">${valStr}</div>
                </div>`;
              }).join('') : '<div style="color:#94a3b8;font-size:12px">暂无排行数据</div>'}
            </div>`;
          // 进货分析表格渲染
          if (paDim === 'category') {
            head.innerHTML = '<tr><th>#</th><th>商品分类</th><th class="num">SKU数</th><th class="num">实际进货数量</th><th class="num">实际进货金额(元)</th><th class="num">成本金额(元)</th><th class="num">进货均价(元)</th></tr>';
            tb.innerHTML = '';
            (j.category_rows || []).forEach((r, i) => {
              const tr = document.createElement('tr');
              tr.innerHTML = `<td>${i + 1}</td><td>${r.category || '未分类'}</td>
                <td class="num">${r.sku_count || 0}</td>
                <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
                <td class="num"><strong>${money(r.amt)}</strong></td>
                <td class="num">${money(r.cost_amt)}</td>
                <td class="num">${money(r.avg_price)}</td>`;
              tb.appendChild(tr);
            });
            if (!(j.category_rows || []).length) tb.innerHTML = '<tr><td colspan="7" class="empty">暂无分类数据</td></tr>';
          } else {
            head.innerHTML = '<tr><th>#</th><th>商品分类</th><th>商品编号</th><th>商品名称</th><th>品牌</th><th>规格</th><th>型号</th><th>基本单位</th><th class="num">实际进货数量</th><th class="num">实际进货金额(元)</th><th class="num">成本金额(元)</th><th class="num">进货均价(元)</th></tr>';
            tb.innerHTML = '';
            (j.rows || []).forEach((r, i) => {
              const tr = document.createElement('tr');
              tr.innerHTML = `<td>${i + 1}</td><td>${r.category || '未分类'}</td><td>${r.sku || ''}</td>
                <td>${r.product_name || ''}</td><td>${r.brand || ''}</td><td>${r.spec || ''}</td><td>${r.model || ''}</td>
                <td>${r.unit || ''}</td>
                <td class="num">${Number(r.qty || 0).toLocaleString('zh-CN')}</td>
                <td class="num"><strong>${money(r.amt)}</strong></td>
                <td class="num">${money(r.cost_amt)}</td>
                <td class="num">${money(r.avg_price)}</td>`;
              tb.appendChild(tr);
            });
            if (!(j.rows || []).length) tb.innerHTML = '<tr><td colspan="12" class="empty">暂无进货商品明细</td></tr>';
          }
          if ($('btnPaDimProduct')) $('btnPaDimProduct').onclick = () => { window._purchaseSaDim = 'product'; loadReport().catch(()=>{}); };
          if ($('btnPaDimCat')) $('btnPaDimCat').onclick = () => { window._purchaseSaDim = 'category'; loadReport().catch(()=>{}); };
          const paMetricsEl = $('reportPaRankMetrics');
          if (paMetricsEl) {
            paMetricsEl.onclick = (e) => {
              const b = e.target.closest('button[data-pa-metric]');
              if (!b) return;
              window._purchaseSaMetric = b.dataset.paMetric;
              loadReport().catch(()=>{});
            };
          }
          return;
        }
        // —— 销售分析（管家婆布局：期间日期 · KPI · 排行在上 · 明细全宽在下）——
        const tot = j.totals || {};
        const dim = j.dim || reportSaDim;
        const amt = tot.sales_amt != null ? tot.sales_amt : k.sales_amt;
        const cost = tot.sales_cost != null ? tot.sales_cost : k.sales_cost;
        const gross = tot.gross_profit != null ? tot.gross_profit : k.gross_profit;
        const margin = tot.margin_pct != null ? tot.margin_pct : k.margin_pct;
        const bills = tot.sales_count != null ? tot.sales_count : (k.outbound_count || (k.counts || {}).outbound || 0);
        const rangeText = (j.date_from && j.date_to)
          ? (`${j.date_from} 至 ${j.date_to}`)
          : (usePeriod === 'all' ? '全部期间' : periodLabelZh(usePeriod));
        if ($('reportSaRange')) {
          $('reportSaRange').style.display = '';
          $('reportSaRange').textContent = rangeText;
        }
        if (hint) {
          hint.style.display = 'none';
          hint.textContent = '';
        }
        // 管家婆销售分析维度页不堆 KPI 四卡，概况才看汇总
        if (dim === 'overview') {
          kpis.style.display = '';
          const netOutQty = Number(tot.out_qty || 0) - Number(tot.ret_qty || 0);
          kpis.innerHTML = `
          <div class="sa-kpi"><div class="lab">实际销售金额</div><div class="val">${money(amt)}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
          <div class="sa-kpi"><div class="lab">实际销售数量</div><div class="val">${Number(netOutQty).toLocaleString('zh-CN')}</div><div class="sub">已净退货数量</div></div>
          <div class="sa-kpi sa-kpi--gross"><div class="lab">销售毛利</div><div class="val">${money(gross)}</div><div class="sub">毛利率 ${Number(margin || 0).toFixed(2)}%</div></div>
          <div class="sa-kpi"><div class="lab">应收</div><div class="val">${money(amt)}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
          <div class="sa-kpi sa-kpi--gross"><div class="lab">利润</div><div class="val">${money(gross)}</div><div class="sub">${periodLabelZh(usePeriod)}</div></div>
          <div class="sa-kpi"><div class="lab">销售笔数</div><div class="val">${Number(bills || 0).toLocaleString('zh-CN')}</div><div class="sub">退货 ${(k.return_count || 0)} 单</div></div>`;
          // 概况页客户分类排行侧栏（P2-2）：异步获取 partner_category 数据
          if (rank) {
            if ($('reportSaLayout')) {
              $('reportSaLayout').classList.remove('sa-layout--stack');
              $('reportSaLayout').classList.add('sa-layout--split');
            }
            rank.style.display = '';
            rank.innerHTML = '<div style="padding:12px;color:#94a3b8;font-size:12px">加载排行...</div>';
            (async () => {
              try {
                const catJ = await api('/api/erp/analysis?kind=sales&period=' + encodeURIComponent(usePeriod) + '&dim=partner_category');
                const catRows = (catJ && catJ.rows) ? catJ.rows : [];
                if (!catRows.length) { if (rank) { rank.style.display = 'none'; rank.innerHTML = ''; } return; }
                if (!rank) return;
                reportSaRankMetric = reportSaRankMetric || 'sales_amt';
                const metric = reportSaRankMetric;
                const ranked = catRows
                  .map((r) => ({ r, v: Number(metric === 'qty' ? (r.qty || 0) : (metric === 'gross_profit' ? (r.gross_profit || 0) : (r.sales_amt || 0))) }))
                  .filter((x) => x.v > 0)
                  .sort((a, b) => b.v - a.v)
                  .slice(0, 5);
                if (!ranked.length) { rank.style.display = 'none'; rank.innerHTML = ''; return; }
                const maxV = Math.max(...ranked.map((x) => x.v), 1);
                rank.innerHTML = `
                  <div class="sa-rank-hd">
                    <h4>客户分类排行榜</h4>
                    <div class="sa-rank-metrics" id="reportSaRankMetrics">
                      <button type="button" data-sa-metric="sales_amt" class="${metric === 'sales_amt' ? 'on' : ''}">实际销售金额</button>
                      <button type="button" data-sa-metric="qty" class="${metric === 'qty' ? 'on' : ''}">实际销售数量</button>
                      <button type="button" data-sa-metric="gross_profit" class="${metric === 'gross_profit' ? 'on' : ''}">销售毛利</button>
                    </div>
                  </div>
                  ${ranked.map((x, i) => {
                    const name = x.r.name || x.r.partner_category || '—';
                    const pct = Math.max(4, Math.round(x.v / maxV * 100));
                    const valStr = metric === 'qty'
                      ? Number(x.v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
                      : ('¥' + money(x.v));
                    return '<div class="sa-bar-row">'
                      + '<span class="sa-bar-i">' + (i + 1) + '</span>'
                      + '<div class="sa-bar-name" title="' + name + '">' + name + '</div>'
                      + '<div class="sa-bar-track"><div class="sa-bar-fill" style="width:' + pct + '%"></div></div>'
                      + '<div class="sa-bar-amt">' + valStr + '</div>'
                      + '</div>';
                  }).join('')}`;
                const metricsEl = rank.querySelector('#reportSaRankMetrics');
                if (metricsEl) {
                  metricsEl.onclick = (e) => {
                    const b = e.target.closest('button[data-sa-metric]');
                    if (!b) return;
                    reportSaRankMetric = b.dataset.saMetric || 'sales_amt';
                    // 重新渲染排行
                    const m = reportSaRankMetric;
                    const reRanked = catRows
                      .map((r) => ({ r, v: Number(m === 'qty' ? (r.qty || 0) : (m === 'gross_profit' ? (r.gross_profit || 0) : (r.sales_amt || 0))) }))
                      .filter((x) => x.v > 0)
                      .sort((a, b) => b.v - a.v)
                      .slice(0, 5);
                    if (!reRanked.length || !rank) return;
                    const max = Math.max(...reRanked.map((x) => x.v), 1);
                    const bars = rank.querySelectorAll('.sa-bar-row');
                    reRanked.forEach((x, i) => {
                      const br = bars[i]; if (!br) return;
                      const fill = br.querySelector('.sa-bar-fill'); if (fill) fill.style.width = Math.max(4, Math.round(x.v / max * 100)) + '%';
                      const amtEl = br.querySelector('.sa-bar-amt'); if (amtEl) amtEl.textContent = m === 'qty' ? Number(x.v).toLocaleString('zh-CN', {maximumFractionDigits: 2}) : ('¥' + money(x.v));
                    });
                    if (rank) {
                      rank.querySelectorAll('button[data-sa-metric]').forEach((btn) => {
                        btn.classList.toggle('on', btn.dataset.saMetric === m);
                      });
                    }
                  };
                }
              } catch (_) { if (rank) rank.style.display = 'none'; }
            })();
          }
        } else {
          kpis.style.display = 'none';
          kpis.innerHTML = '';
        }

        const titleMap = {
          partner: { rank: '客户销量排行榜', table: '客户销售明细' },
          partner_category: { rank: '客户分类排行榜', table: '客户分类销售明细' },
          partner_product: { rank: '客户商品排行榜', table: '客户商品销售明细' },
        };
        const titles = titleMap[dim] || { rank: '排行榜', table: '销售明细' };
        if ($('reportSaTableHd')) {
          $('reportSaTableHd').style.display = '';
          if ($('reportSaTableTitle')) $('reportSaTableTitle').textContent = titles.table;
        }
        if ($('reportSaLayout') && dim !== 'overview') {
          $('reportSaLayout').classList.remove('sa-layout--split');
          $('reportSaLayout').classList.add('sa-layout--stack');
        }

        const metricVal = (r, m) => {
          if (m === 'qty') return Number(r.qty || 0);
          if (m === 'gross_profit') return Number(r.gross_profit || 0);
          return Number(r.sales_amt || 0);
        };
        const fmtMetric = (v, m) => (m === 'qty'
          ? Number(v || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
          : money(v));

        const paintSaRank = (rows) => {
          if (!rank) return;
          const metric = reportSaRankMetric || 'sales_amt';
          const ranked = rows
            .map((r) => ({ r, v: metricVal(r, metric) }))
            .filter((x) => x.v > 0)
            .sort((a, b) => b.v - a.v)
            .slice(0, 5);
          if (!ranked.length) {
            rank.style.display = 'none';
            rank.innerHTML = '';
            return;
          }
          const maxV = Math.max(...ranked.map((x) => x.v), 1);
          rank.style.display = '';
          rank.innerHTML = `
            <div class="sa-rank-hd">
              <h4>${titles.rank}</h4>
              <div class="sa-rank-metrics" id="reportSaRankMetrics">
                <button type="button" data-sa-metric="sales_amt" class="${metric === 'sales_amt' ? 'on' : ''}">实际销售金额</button>
                <button type="button" data-sa-metric="qty" class="${metric === 'qty' ? 'on' : ''}">实际销售数量</button>
                <button type="button" data-sa-metric="gross_profit" class="${metric === 'gross_profit' ? 'on' : ''}">销售毛利</button>
              </div>
            </div>
            ${ranked.map((x, i) => {
              const name = x.r.name || x.r.salesperson || x.r.partner_name || x.r.product_name || x.r.sku || '—';
              const pct = Math.max(4, Math.round(x.v / maxV * 100));
              return `<div class="sa-bar-row">
                <span class="sa-bar-i">${i + 1}</span>
                <div class="sa-bar-name" title="${name}">${name}</div>
                <div class="sa-bar-track"><div class="sa-bar-fill" style="width:${pct}%"></div></div>
                <div class="sa-bar-amt">${metric === 'qty' ? fmtMetric(x.v, metric) : ('¥' + fmtMetric(x.v, metric))}</div>
              </div>`;
            }).join('')}`;
          const metricsEl = $('reportSaRankMetrics');
          if (metricsEl) {
            metricsEl.onclick = (e) => {
              const b = e.target.closest('button[data-sa-metric]');
              if (!b) return;
              reportSaRankMetric = b.dataset.saMetric || 'sales_amt';
              paintSaRank(_reportSaRowsCache);
            };
          }
        };

        const paintSaTable = (rows) => {
          const q = (reportSaFilterText || '').trim().toLowerCase();
          const filtered = q
            ? rows.filter((r) => {
                const blob = [r.name, r.salesperson, r.partner_name, r.product_name, r.sku].join(' ').toLowerCase();
                return blob.includes(q);
              })
            : rows.slice();
          const pageSize = Math.max(1, Number(reportSaPageSize) || 50);
          const pages = Math.max(1, Math.ceil(filtered.length / pageSize) || 1);
          if (reportSaPage > pages) reportSaPage = pages;
          if (reportSaPage < 1) reportSaPage = 1;
          const start = (reportSaPage - 1) * pageSize;
          const pageRows = filtered.slice(start, start + pageSize);

          if ($('reportSaTableCount')) {
            $('reportSaTableCount').textContent = '';
          }
          if ($('reportSaPager')) {
            $('reportSaPager').style.display = filtered.length ? '' : 'none';
            if ($('reportSaPagerInfo')) $('reportSaPagerInfo').textContent = `共 ${filtered.length} 条`;
            if ($('reportSaPageNum')) $('reportSaPageNum').textContent = `${reportSaPage} / ${pages}`;
            if ($('reportSaPageSize')) $('reportSaPageSize').value = String(pageSize);
          }

          const fmtQty = (n) => {
            const v = Number(n || 0);
            const s = v.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
            return v < 0 ? `<span class="sa-neg">${s}</span>` : s;
          };
          const fmtGross = (n) => {
            const v = Number(n || 0);
            const cls = v < 0 ? 'sa-neg' : 'sa-pos';
            return `<strong class="${cls}">${money(v)}</strong>`;
          };
          const nameBtn = (label) =>
            `<button type="button" class="sa-name-link" data-sa-detail="${String(label || '').replace(/"/g, '&quot;')}">${label || '—'}</button>`;
          const detailBtn = (label) =>
            `<button type="button" class="sa-link" data-sa-detail="${String(label || '').replace(/"/g, '&quot;')}">查看详情</button>`;
          const filterEsc = (reportSaFilterText || '').replace(/"/g, '&quot;');

          // 排行榜内嵌条形图：计算当前 metric 最大值，生成每行 bar-cell
          const barMetric = reportSaRankMetric || 'sales_amt';
          const barMaxVal = Math.max(...filtered.map(r => metricVal(r, barMetric)), 1);
          const fmtBarVal = (v) => barMetric === 'qty'
            ? Number(v || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
            : ('¥' + fmtMetric(v, barMetric));
          const barCellHtml = (r) => {
            const v = metricVal(r, barMetric);
            const pct = Math.max(Math.round(v / barMaxVal * 100), 2);
            return `<td class="sa-bar-cell num">
              <div class="sa-bar-inline">
                <div class="sa-bar-inline-fill" style="width:${pct}%"></div>
                <span class="sa-bar-inline-val">${fmtBarVal(v)}</span>
              </div>
            </td>`;
          };
          const barCellEmpty = '<td class="sa-bar-cell"></td>';

          // 业务员维：1:1 管家婆列（去掉销售金额/退货/占比噪音）
          if (dim === 'salesperson') {
            head.innerHTML = `<tr>
                <th>#</th><th>业务员</th><th class="num">销售笔数</th><th class="num">实际销售数量</th>
                <th class="num">实际销售金额(元)</th><th class="num">销售毛利(元)</th>
                <th class="num">应收(元)</th><th class="num">销售折扣额(元)</th><th class="num">图表</th><th>操作</th>
              </tr>
              <tr class="sa-col-filter">
                <th></th>
                <th><input type="search" id="saColFilterName" placeholder="" value="${filterEsc}" /></th>
                <th></th><th></th><th></th><th></th><th></th><th></th><th></th><th></th>
              </tr>`;
            tb.innerHTML = '';
            pageRows.forEach((r, i) => {
              const tr = document.createElement('tr');
              const label = r.name || r.salesperson || '';
              tr.innerHTML = `<td>${start + i + 1}</td><td>${nameBtn(label)}</td>
                <td class="num">${r.sales_count || 0}</td><td class="num">${fmtQty(r.qty)}</td>
                <td class="num">${money(r.sales_amt)}</td>
                <td class="num">${fmtGross(r.gross_profit)}</td>
                <td class="num">${money(r.ar_balance)}</td>
                <td class="num">${money(r.discount_amt)}</td>
                ${barCellHtml(r)}
                <td>${detailBtn(label)}</td>`;
              tb.appendChild(tr);
            });
            if (tot && filtered.length) {
              const tr = document.createElement('tr');
              tr.className = 'sa-total-row';
              tr.innerHTML = `<td></td><td>合计</td>
                <td class="num">${tot.sales_count || 0}</td>
                <td class="num">${fmtQty(tot.qty)}</td>
                <td class="num">${money(tot.sales_amt)}</td>
                <td class="num">${fmtGross(tot.gross_profit)}</td>
                <td class="num">${money(tot.ar_balance)}</td>
                <td class="num">${money(tot.discount_amt)}</td>
                ${barCellEmpty}
                <td></td>`;
              tb.appendChild(tr);
            }
            if (!filtered.length) {
              tb.innerHTML = `<tr><td colspan="10" class="empty">${q ? '无匹配筛选结果' : '本期间暂无销售数据'}</td></tr>`;
            }
          } else if (dim === 'partner') {
            // 管家婆 1:1 客户维表头（对拍 sell_analysis_deep.md）
            head.innerHTML = `<tr>
                <th>#</th><th>客户分类</th><th>客户名称</th><th class="num">销售笔数</th><th class="num">实际销售数量</th>
                <th class="num">实际销售金额(元)</th><th class="num">销售金额(元)</th><th class="num">退货金额(元)</th>
                <th class="num">销售数量</th><th class="num">退货数量</th><th class="num">销售毛利(元)</th>
                <th class="num">应收(元)</th><th class="num">销售回款(元)</th><th class="num">图表</th><th>操作</th>
              </tr>
              <tr class="sa-col-filter">
                <th></th><th></th><th><input type="search" id="saColFilterName" placeholder="" value="${filterEsc}" /></th>
                <th colspan="12"></th>
              </tr>`;
            tb.innerHTML = '';
            pageRows.forEach((r, i) => {
              const tr = document.createElement('tr');
              const label = r.name || r.partner_name || '';
              tr.innerHTML = `<td>${start + i + 1}</td><td>${r.partner_category || '未分类'}</td><td>${nameBtn(label)}</td>
                <td class="num">${r.sales_count || 0}</td><td class="num">${fmtQty(r.qty)}</td>
                <td class="num">${money(r.sales_amt)}</td><td class="num">${money(r.out_amt)}</td><td class="num">${money(r.ret_amt)}</td>
                <td class="num">${fmtQty(r.out_qty)}</td><td class="num">${fmtQty(r.ret_qty)}</td>
                <td class="num">${fmtGross(r.gross_profit)}</td>
                <td class="num">${money(r.ar_balance)}</td><td class="num">${money(r.receipt_amt)}</td>
                ${barCellHtml(r)}
                <td>${detailBtn(label)}</td>`;
              tb.appendChild(tr);
            });
            if (tot && filtered.length) {
              const tr = document.createElement('tr');
              tr.className = 'sa-total-row';
              tr.innerHTML = `<td></td><td></td><td>合计</td><td class="num">${tot.sales_count || 0}</td>
                <td class="num">${fmtQty(tot.qty)}</td><td class="num">${money(tot.sales_amt)}</td>
                <td class="num">${money(tot.out_amt)}</td><td class="num">${money(tot.ret_amt)}</td>
                <td colspan="2"></td><td class="num">${fmtGross(tot.gross_profit)}</td>
                <td class="num">${money(tot.ar_balance)}</td><td class="num">${money(tot.receipt_amt)}</td>
                ${barCellEmpty}
                <td></td>`;
              tb.appendChild(tr);
            }
            if (!filtered.length) {
              tb.innerHTML = `<tr><td colspan="15" class="empty">${q ? '无匹配筛选结果' : '本期间暂无销售数据'}</td></tr>`;
            }
          } else if (dim === 'partner_category') {
            head.innerHTML = `<tr>
                <th>#</th><th>客户分类</th><th class="num">销售笔数</th><th class="num">实际销售数量</th>
                <th class="num">实际销售金额(元)</th><th class="num">销售金额(元)</th><th class="num">退货金额(元)</th>
                <th class="num">销售数量</th><th class="num">退货数量</th><th class="num">销售毛利(元)</th><th class="num">图表</th><th>操作</th>
              </tr>`;
            tb.innerHTML = '';
            pageRows.forEach((r, i) => {
              const tr = document.createElement('tr');
              const label = r.name || r.partner_category || '';
              tr.innerHTML = `<td>${start + i + 1}</td><td>${nameBtn(label)}</td>
                <td class="num">${r.sales_count || 0}</td><td class="num">${fmtQty(r.qty)}</td>
                <td class="num">${money(r.sales_amt)}</td><td class="num">${money(r.out_amt)}</td><td class="num">${money(r.ret_amt)}</td>
                <td class="num">${fmtQty(r.out_qty)}</td><td class="num">${fmtQty(r.ret_qty)}</td>
                <td class="num">${fmtGross(r.gross_profit)}</td>
                ${barCellHtml(r)}
                <td>${detailBtn(label)}</td>`;
              tb.appendChild(tr);
            });
            if (tot && filtered.length) {
              const tr = document.createElement('tr');
              tr.className = 'sa-total-row';
              tr.innerHTML = `<td></td><td>合计</td><td class="num">${tot.sales_count || 0}</td>
                <td class="num">${fmtQty(tot.qty)}</td><td class="num">${money(tot.sales_amt)}</td>
                <td class="num">${money(tot.out_amt)}</td><td class="num">${money(tot.ret_amt)}</td>
                <td colspan="2"></td><td class="num">${fmtGross(tot.gross_profit)}</td>
                ${barCellEmpty}
                <td></td>`;
              tb.appendChild(tr);
            }
            if (!filtered.length) {
              tb.innerHTML = `<tr><td colspan="12" class="empty">${q ? '无匹配筛选结果' : '本期间暂无销售数据'}</td></tr>`;
            }
          } else if (dim === 'partner_product') {
            // 管家婆 1:1 按客户商品统计（客户×商品交叉展开）
            head.innerHTML = `<tr>
                <th>#</th><th>客户分类</th><th>客户名称</th><th>货号</th><th>商品名称</th>
                <th class="num">销售笔数</th><th class="num">实际销售数量</th>
                <th class="num">实际销售金额(元)</th><th class="num">销售毛利(元)</th>
                <th class="num">占比</th><th class="num">图表</th><th>操作</th>
              </tr>
              <tr class="sa-col-filter">
                <th></th><th></th>
                <th><input type="search" id="saColFilterName" placeholder="" value="${filterEsc}" /></th>
                <th colspan="4"></th><th></th><th></th><th></th><th></th><th></th>
              </tr>`;
            tb.innerHTML = '';
            pageRows.forEach((r, i) => {
              const tr = document.createElement('tr');
              const share = r.share_pct != null ? Number(r.share_pct).toFixed(1) + '%' : '—';
              const label = r.name || r.partner_name || '';
              tr.innerHTML = `<td>${start + i + 1}</td>
                <td>${r.partner_category || '未分类'}</td>
                <td class="sa-name-wrap">${r.partner_name || '—'}</td>
                <td>${r.sku || ''}</td>
                <td>${nameBtn(r.product_name || '')}</td>
                <td class="num">${r.sales_count || 0}</td>
                <td class="num">${fmtQty(r.qty)}</td>
                <td class="num">${money(r.sales_amt)}</td>
                <td class="num">${fmtGross(r.gross_profit)}</td>
                <td class="num">${share}</td>
                ${barCellHtml(r)}
                <td>${detailBtn(label)}</td>`;
              tb.appendChild(tr);
            });
            if (tot && filtered.length) {
              const tr = document.createElement('tr');
              tr.className = 'sa-total-row';
              tr.innerHTML = `<td></td><td colspan="4">合计</td>
                <td class="num">${tot.sales_count || 0}</td>
                <td class="num">${fmtQty(tot.qty)}</td>
                <td class="num">${money(tot.sales_amt)}</td>
                <td class="num">${fmtGross(tot.gross_profit)}</td>
                <td class="num">100%</td>
                ${barCellEmpty}
                <td></td>`;
              tb.appendChild(tr);
            }
            if (!filtered.length) {
              tb.innerHTML = `<tr><td colspan="12" class="empty">${q ? '无匹配筛选结果' : '本期间暂无销售数据'}</td></tr>`;
            }
          }

          const bindFilter = () => {
            const inp = $('saColFilterName');
            if (!inp) return;
            inp.oninput = () => {
              reportSaFilterText = inp.value || '';
              if ($('reportSaFilter')) $('reportSaFilter').value = reportSaFilterText;
              reportSaPage = 1;
              paintSaTable(_reportSaRowsCache);
            };
          };
          bindFilter();

          tb.onclick = (e) => {
            const btn = e.target.closest('button[data-sa-detail]');
            if (!btn) return;
            const name = btn.getAttribute('data-sa-detail') || '';
            reportSaFilterText = name;
            reportSaPage = 1;
            if ($('reportSaFilter')) {
              $('reportSaFilter').style.display = '';
              $('reportSaFilter').value = name;
            }
            paintSaTable(_reportSaRowsCache);
            toast('已筛选「' + name + '」', 'ok');
          };
        };
        _reportSaPaintTable = paintSaTable;

        let rows = j.rows || [];
        _reportSaRowsCache = rows;
        _reportSaTotalsCache = tot;

        if (dim !== 'overview') paintSaRank(rows);

        if (dim === 'overview') {
          if ($('reportSaFilter')) $('reportSaFilter').style.display = 'none';
          const days = j.trend_days || [];
          const months = j.trend || [];
          if (days.length) {
            if ($('reportSaTableCount')) $('reportSaTableCount').textContent = `共 ${days.length} 条`;
            head.innerHTML = '<tr><th>#</th><th>日期</th><th class="num">实际销售(元)</th><th class="num">销售成本(元)</th><th class="num">销售毛利(元)</th><th class="num">毛利率</th><th class="num">环比</th></tr>';
            tb.innerHTML = '';
            days.slice().reverse().forEach((r, i) => {
              const rev = Number(r.revenue != null ? r.revenue : r.sales_amt || 0);
              const c = Number(r.sales_cost || 0);
              const g = rev - c;
              const mp = Math.abs(rev) > 0.005 ? (g / rev * 100) : 0;
              // 环比：当前行 vs 下一行（前一天在倒序数组中排在前面）
              const prevRev = i > 0 ? (Number(days[i-1].revenue != null ? days[i-1].revenue : days[i-1].sales_amt || 0)) : 0;
              const momPct = Math.abs(prevRev) > 0.005 ? ((rev - prevRev) / Math.abs(prevRev) * 100) : 0;
              const momHtml = prevRev === 0 ? '—' : `<span class="${momPct >= 0 ? 'sa-pos' : 'sa-neg'}">${momPct >= 0 ? '+' : ''}${momPct.toFixed(1)}%</span>`;
              const tr = document.createElement('tr');
              tr.innerHTML = `<td>${i + 1}</td><td>${r.d || r.label || ''}</td>
                <td class="num">${money(rev)}</td>
                <td class="num">${money(c)}</td>
                <td class="num ${g < 0 ? 'sa-neg' : 'sa-pos'}"><strong>${money(g)}</strong></td>
                <td class="num">${mp.toFixed(2)}%</td>
                <td class="num">${momHtml}</td>`;
              tb.appendChild(tr);
            });
          } else if (months.length) {
            if ($('reportSaTableCount')) $('reportSaTableCount').textContent = `共 ${months.length} 条`;
            head.innerHTML = '<tr><th>#</th><th>月份</th><th>销售金额</th></tr>';
            tb.innerHTML = '';
            months.forEach((r, i) => {
              const tr = document.createElement('tr');
              tr.innerHTML = `<td>${i + 1}</td><td>${r.ym || r.month || r.label || ''}</td>
                <td>${money(r.amt != null ? r.amt : r.sales_amt)}</td>`;
              tb.appendChild(tr);
            });
          } else {
            paintSaTable(rows);
          }
          return;
        }

        if ($('reportSaFilter')) {
          $('reportSaFilter').style.display = '';
          $('reportSaFilter').placeholder = dim === 'partner' ? '筛选客户…'
            : (dim === 'partner_category' ? '筛选客户分类…'
            : (dim === 'partner_product' ? '筛选客户/商品…'
            : (dim === 'product' ? '筛选货号/商品…' : '筛选业务员…')));
        }
        paintSaTable(rows);
        return;
      }
    } catch (e) {
      tb.innerHTML = '<tr><td colspan="8" class="empty">' + (e.message || '加载失败') + '</td></tr>';
    }
  }

  function panelKeyOf(tabKey) {
    const k = String(tabKey || '');
    // 管家婆：常用 → 我的工作台；概况 → 独立概况页（勿再映射到 home）
    if (k === 'favorites') return 'home';
    if (k === 'overview') return 'overview';
    if (k.startsWith('docs:')) return 'docs';
    if (k.startsWith('report:')) return 'report';
    if (k.startsWith('soon:') || k.startsWith('settings:') || k.startsWith('tool:')) return 'soon';
    if (k.startsWith('partners:')) return 'partners';
    if (k.startsWith('pc_') || k === 'partner_class') return 'partner_class';
    if (k.startsWith('arch_')) return 'archives';
    if (k.startsWith('docNew:')) return 'docNew';
    if (k.startsWith('docDetail:')) return 'docDetail';
    return k;
  }

  function listTabTitle(name) {
    const n = String(name || '单据').replace(/列表$/, '').trim();
    if (!n) return '单据列表';
    if (/统计|报表|历程|草稿|对账|分析|执行|跟踪|查询|分布|设置|分类|周转|结存|重算|备份|初始化|入门/.test(n)) return n;
    return n + '列表';
  }

  function ensureTab(key, title) {
    if (!openTabs.find((t) => t.key === key)) openTabs.push({ key, title });
    else openTabs = openTabs.map((t) => (t.key === key ? { key, title } : t));
    renderTabs();
  }

  function openDocsListTab(slotId, title, type, status, tag, bizLabel) {
    const key = 'docs:' + slotId;
    const lab = listTabTitle(title);
    tabCtx[key] = {
      type: type || '',
      status: status || '',
      tag: tag || '',
      bizLabel: bizLabel || '',
      label: lab,
      title: title || lab,
    };
    ensureTab(key, lab);
    showTab(key);
  }

  function openReportTab(slotId, title, mode, borrowed, extra) {
    const key = 'report:' + slotId;
    tabCtx[key] = {
      mode: mode || slotId,
      title: title || slotId,
      borrowed: !!borrowed,
      borrowNote: borrowed ? ('菜单「' + title + '」暂借同源报表页，待独立报表上线') : '',
      ...(extra && typeof extra === 'object' ? extra : {}),
    };
    ensureTab(key, title || slotId);
    showTab(key);
    // 防止串页：强制报表面板可见（偶发仍停在工作台）
    const pr = $('panelReport');
    if (pr && !pr.classList.contains('on')) {
      document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'report'));
    }
  }

  function openPriceTrackTab() {
    const key = 'price_track';
    tabCtx[key] = { title: '价格跟踪报表', side: _ptSide || 'buy' };
    ensureTab(key, '价格跟踪报表');
    showTab(key);
  }

  let _ptSide = 'buy';
  let _ptPage = 1;
  let _ptPageSize = 50;
  let _ptTotal = 0;
  let _ptLoadSeq = 0;
  let _ptRows = [];

  function _ptEsc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  async function loadPriceTrack() {
    const seq = ++_ptLoadSeq;
    const partner = ($('ptPartner') && $('ptPartner').value || '').trim();
    const product = ($('ptProduct') && $('ptProduct').value || '').trim();
    if ($('ptPartner')) {
      $('ptPartner').placeholder = _ptSide === 'sell' ? '请输入客户名称' : '请输入供应商名称';
    }
    document.querySelectorAll('#ptSideSeg [data-pt-side]').forEach((b) => {
      b.classList.toggle('on', b.dataset.ptSide === _ptSide);
    });
    const head = $('ptHead');
    const body = $('ptBody');
    if (body) body.innerHTML = '<tr><td class="empty" colspan="12">加载中…</td></tr>';
    try {
      const qs = new URLSearchParams({
        side: _ptSide,
        partner,
        product,
        page: String(_ptPage),
        page_size: String(_ptPageSize),
      });
      const j = await api('/api/erp/price-track?' + qs.toString());
      if (seq !== _ptLoadSeq) return;
      if (!j || !j.ok) {
        if (body) body.innerHTML = `<tr><td class="empty" colspan="12">${_ptEsc((j && j.error) || '加载失败')}</td></tr>`;
        return;
      }
      _ptRows = j.rows || [];
      _ptTotal = Number(j.total || 0);
      const partnerLab = j.partner_label || (_ptSide === 'sell' ? '客户名称' : '供应商名称');
      const dateLab = j.date_label || (_ptSide === 'sell' ? '最近销售时间' : '最近进货时间');
      if (head) {
        head.innerHTML = `<tr>
          <th style="width:40px">序号</th>
          <th style="width:36px"><input type="checkbox" id="ptCheckAll" title="全选本页"/></th>
          <th>${_ptEsc(partnerLab)}</th>
          <th>品名</th>
          <th>品牌</th>
          <th>规格</th>
          <th>型号</th>
          <th>批次</th>
          <th class="num">最近单价</th>
          <th>${_ptEsc(dateLab)}</th>
          <th style="width:140px">操作</th>
        </tr>`;
      }
      const startIdx = (_ptPage - 1) * _ptPageSize;
      if (body) {
        if (!_ptRows.length) {
          body.innerHTML = '<tr><td class="empty" colspan="11">暂无价格跟踪记录</td></tr>';
        } else {
          body.innerHTML = _ptRows.map((r, i) => {
            const idx = startIdx + i + 1;
            const key = _ptEsc(r.hide_key || '');
            return `<tr data-hide-key="${key}">
              <td>${idx}</td>
              <td><input type="checkbox" class="pt-row-ck" data-i="${i}"/></td>
              <td title="${_ptEsc(r.partner)}">${_ptEsc(r.partner)}</td>
              <td title="${_ptEsc(r.product_name)}">${_ptEsc(r.product_name)}${r.sku ? ` <span class="muted">(${_ptEsc(r.sku)})</span>` : ''}</td>
              <td>${_ptEsc(r.brand || '')}</td>
              <td>${_ptEsc(r.spec || '')}</td>
              <td>${_ptEsc(r.model || '')}</td>
              <td>${_ptEsc(r.batch || '')}</td>
              <td class="num">${money(r.last_price)}</td>
              <td>${_ptEsc(r.last_date || '')}</td>
              <td class="ops-acts">
                <button type="button" class="link btn-pt-detail" data-i="${i}">查看明细</button>
                <button type="button" class="link-red btn-pt-del" data-i="${i}">删除</button>
              </td>
            </tr>`;
          }).join('');
        }
      }
      const pages = Math.max(1, Number(j.page_count || 1));
      if ($('ptPageInfo')) $('ptPageInfo').textContent = `${_ptPage} / ${pages}`;
      if ($('ptMeta')) $('ptMeta').textContent = `共 ${_ptTotal} 条` + (j.note ? ` · ${j.note}` : '');
      if ($('ptCheckAll')) {
        $('ptCheckAll').onchange = () => {
          const on = !!$('ptCheckAll').checked;
          document.querySelectorAll('.pt-row-ck').forEach((ck) => { ck.checked = on; });
        };
      }
      body && body.querySelectorAll('.btn-pt-detail').forEach((b) => {
        b.onclick = () => openPriceTrackDetail(_ptRows[Number(b.dataset.i)]);
      });
      body && body.querySelectorAll('.btn-pt-del').forEach((b) => {
        b.onclick = () => hidePriceTrackRows([_ptRows[Number(b.dataset.i)]]);
      });
    } catch (e) {
      if (seq !== _ptLoadSeq) return;
      if (body) body.innerHTML = `<tr><td class="empty" colspan="11">${_ptEsc(e.message || e)}</td></tr>`;
    }
  }

  async function openPriceTrackDetail(row) {
    if (!row) return;
    const mask = $('ptDetailMask');
    const title = $('ptDetailTitle');
    const head = $('ptDetailHead');
    const body = $('ptDetailBody');
    if (title) title.textContent = `${_ptSide === 'sell' ? '销售' : '进货'}价格明细 · ${row.partner || ''}`;
    if (body) body.innerHTML = '<tr><td class="empty">加载中…</td></tr>';
    if (mask) { mask.style.display = 'flex'; mask.setAttribute('aria-hidden', 'false'); }
    try {
      const qs = new URLSearchParams({
        side: _ptSide,
        partner: row.partner || '',
        sku: row.sku || '',
        product_name: row.product_name || '',
        limit: '100',
      });
      const j = await api('/api/erp/price-track/detail?' + qs.toString());
      if (!j || !j.ok) {
        if (body) body.innerHTML = `<tr><td class="empty">${_ptEsc((j && j.error) || '加载失败')}</td></tr>`;
        return;
      }
      if (head) {
        head.innerHTML = '<tr>' + (j.columns || []).map((c) => `<th>${_ptEsc(c)}</th>`).join('') + '</tr>';
      }
      const rows = j.rows || [];
      if (body) {
        body.innerHTML = rows.length
          ? rows.map((r) => `<tr>
              <td>${_ptEsc(r.doc_date)}</td>
              <td>${_ptEsc(r.doc_no)}</td>
              <td>${_ptEsc(r.sku)}</td>
              <td>${_ptEsc(r.product_name)}</td>
              <td>${_ptEsc(r.unit)}</td>
              <td class="num">${r.qty != null ? r.qty : ''}</td>
              <td class="num">${money(r.price)}</td>
              <td class="num">${money(r.amount)}</td>
              <td>${_ptEsc(r.created_by)}</td>
              <td>${_ptEsc(r.note)}</td>
            </tr>`).join('')
          : '<tr><td class="empty" colspan="10">暂无明细</td></tr>';
      }
    } catch (e) {
      if (body) body.innerHTML = `<tr><td class="empty">${_ptEsc(e.message || e)}</td></tr>`;
    }
  }

  async function hidePriceTrackRows(rows) {
    const keys = (rows || []).filter(Boolean).map((r) => ({
      hide_key: r.hide_key,
      partner: r.partner,
      sku: r.sku,
      product_name: r.product_name,
    }));
    if (!keys.length) { toast('请先勾选'); return; }
    if (!confirm(`确认从跟踪列表删除（隐藏）选中的 ${keys.length} 条？\n不会删除进销存单据。`)) return;
    const j = await api('/api/erp/price-track/hide', {
      method: 'POST',
      body: JSON.stringify({ side: _ptSide, keys, hide: true }),
    });
    if (!j || !j.ok) { alert((j && j.error) || '删除失败'); return; }
    toast(`已隐藏 ${j.changed || keys.length} 条`);
    loadPriceTrack();
  }

  function exportPriceTrackCsv() {
    if (!_ptRows.length) { toast('本页无数据'); return; }
    const partnerLab = _ptSide === 'sell' ? '客户名称' : '供应商名称';
    const dateLab = _ptSide === 'sell' ? '最近销售时间' : '最近进货时间';
    const lines = [[partnerLab, '货号', '品名', '品牌', '规格', '型号', '批次', '最近单价', dateLab, '最近单号'].join(',')];
    _ptRows.forEach((r) => {
      const cells = [r.partner, r.sku, r.product_name, r.brand, r.spec, r.model, r.batch, r.last_price, r.last_date, r.last_doc_no]
        .map((x) => `"${String(x == null ? '' : x).replace(/"/g, '""')}"`);
      lines.push(cells.join(','));
    });
    const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `价格跟踪_${_ptSide}_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  function bindPriceTrackUi() {
    if ($('ptSideSeg')) {
      $('ptSideSeg').onclick = (e) => {
        const b = e.target && e.target.closest('[data-pt-side]');
        if (!b) return;
        _ptSide = b.dataset.ptSide || 'buy';
        _ptPage = 1;
        loadPriceTrack();
      };
    }
    if ($('btnPtFilter')) $('btnPtFilter').onclick = () => { _ptPage = 1; loadPriceTrack(); };
    if ($('btnPtRefresh')) $('btnPtRefresh').onclick = () => loadPriceTrack();
    if ($('btnPtPrev')) $('btnPtPrev').onclick = () => {
      if (_ptPage > 1) { _ptPage -= 1; loadPriceTrack(); }
    };
    if ($('btnPtNext')) $('btnPtNext').onclick = () => {
      const pages = Math.max(1, Math.ceil(_ptTotal / _ptPageSize) || 1);
      if (_ptPage < pages) { _ptPage += 1; loadPriceTrack(); }
    };
    if ($('ptPageSize')) $('ptPageSize').onchange = () => {
      _ptPageSize = Number($('ptPageSize').value || 50) || 50;
      _ptPage = 1;
      loadPriceTrack();
    };
    if ($('btnPtExport')) $('btnPtExport').onclick = exportPriceTrackCsv;
    if ($('btnPtPrint')) $('btnPtPrint').onclick = () => window.print();
    if ($('btnPtBatchEdit')) $('btnPtBatchEdit').onclick = () => {
      alert('单价来自已过账进货单/销售单。要改价请打开对应单据红冲或重开；本页「批量修改」不对档案价做静默改写。');
    };
    if ($('btnPtBatchDel')) $('btnPtBatchDel').onclick = () => {
      const picked = [];
      document.querySelectorAll('.pt-row-ck:checked').forEach((ck) => {
        const i = Number(ck.dataset.i);
        if (_ptRows[i]) picked.push(_ptRows[i]);
      });
      hidePriceTrackRows(picked);
    };
    if ($('btnPtDetailClose')) $('btnPtDetailClose').onclick = () => {
      const mask = $('ptDetailMask');
      if (mask) { mask.style.display = 'none'; mask.setAttribute('aria-hidden', 'true'); }
    };
    if ($('ptDetailMask')) {
      $('ptDetailMask').onclick = (e) => {
        if (e.target === $('ptDetailMask')) {
          $('ptDetailMask').style.display = 'none';
          $('ptDetailMask').setAttribute('aria-hidden', 'true');
        }
      };
    }
    ['ptPartner', 'ptProduct'].forEach((id) => {
      const el = $(id);
      if (!el) return;
      el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { _ptPage = 1; loadPriceTrack(); }
      });
    });
  }
  bindPriceTrackUi();


  function openPartnersTab(kind, title) {
    const key = 'partners:' + kind;
    tabCtx[key] = { kind: kind, title: title || (kind === 'supplier' ? '供应商' : '客户') };
    ensureTab(key, tabCtx[key].title);
    showTab(key);
  }

  function openStubTab(slotId, title, htmlOrText) {
    const key = 'soon:' + slotId;
    tabCtx[key] = { title: title || slotId, html: htmlOrText || '' };
    ensureTab(key, title || slotId);
    showTab(key);
  }

  function openSettingsTab(slotId, title) {
    const key = 'settings:' + slotId;
    tabCtx[key] = { title: title || slotId, settingsId: slotId };
    ensureTab(key, title || slotId);
    showTab(key);
  }

  function openToolTab(slotId, title) {
    const key = 'tool:' + slotId;
    tabCtx[key] = { title: title || slotId, toolId: slotId };
    ensureTab(key, title || slotId);
    showTab(key);
  }

  function syncDocsStatusChips() {
    const box = $('docsStatusChips');
    if (!box) return;
    // 对齐管家婆：进货单/销售单/订单/收付款 —— 状态进「高级查询」，顶栏不放芯片
    if (['so', 'po', 'inbound', 'outbound', 'receipt', 'payment'].includes(docsType)) {
      box.style.display = 'none';
      box.innerHTML = '';
      return;
    }
    box.style.display = '';
    const st = docsStatus || '';
    const chips = [
      ['', '全部'], ['draft', '草稿'], ['confirmed', '已过账'], ['void', '已红冲'],
    ];
    box.innerHTML = chips.map(([v, lab]) =>
      `<button type="button" class="chip${(v || '') === st ? ' on' : ''}" data-st="${v}">${lab}</button>`
    ).join('');
  }

  function isOrderDocsList() {
    return docsType === 'so' || docsType === 'po';
  }

  function isStockBillDocsList() {
    // 管家婆：进销正式单 + 退货单共用高级查询（状态/来源/仓库/往来…）
    return docsType === 'inbound' || docsType === 'outbound'
      || docsType === 'sales_return' || docsType === 'purchase_return';
  }

  function isCashDocsList() {
    return docsType === 'receipt' || docsType === 'payment';
  }

  function isAdvDocsList() {
    return isOrderDocsList() || isStockBillDocsList() || isCashDocsList();
  }

  function syncDocsAdvChrome() {
    const useAdv = isAdvDocsList();
    const order = isOrderDocsList();
    const bill = isStockBillDocsList();
    const cash = isCashDocsList();
    const btn = $('btnDocsAdv');
    const panel = $('docsAdvPanel');
    if (btn) btn.style.display = useAdv ? '' : 'none';
    // 管家婆进货单/销售单列表：顶栏不写列表标题，只留新增+搜索
    if ($('docsTitle')) {
      $('docsTitle').style.display = (bill || cash) ? 'none' : '';
    }
    document.querySelectorAll('.adv-st-order').forEach((el) => { el.hidden = !order; });
    document.querySelectorAll('.adv-st-bill').forEach((el) => { el.hidden = !bill; });
    document.querySelectorAll('.adv-st-outbound').forEach((el) => { el.hidden = docsType !== 'outbound'; });
    document.querySelectorAll('.adv-st-cash').forEach((el) => { el.hidden = !cash; });
    // 收款/付款用红冲勾选（与正式单同档），但不要「已结算/超期」
    if (cash) {
      document.querySelectorAll('.adv-st-bill').forEach((el) => {
        const v = el.querySelector('input[name="advSt"]')?.value;
        el.hidden = v !== 'red';
      });
    }
    document.querySelectorAll('.adv-src-order').forEach((el) => { el.hidden = !order; });
    document.querySelectorAll('.adv-src-outbound').forEach((el) => { el.hidden = docsType !== 'outbound'; });
    document.querySelectorAll('.adv-src-common').forEach((el) => { el.hidden = cash; });
    if ($('docsAdvSourceChecks')) $('docsAdvSourceChecks').hidden = cash;
    if ($('advDueDateRow')) $('advDueDateRow').hidden = docsType !== 'outbound';
    if ($('docsAdvAllocChecks')) $('docsAdvAllocChecks').hidden = !bill;
    if ($('docsAdvOpenTypeChecks')) $('docsAdvOpenTypeChecks').hidden = !cash;
    document.querySelectorAll('.adv-stock-only').forEach((el) => { el.hidden = cash; });
    document.querySelectorAll('.adv-cash-only').forEach((el) => {
      el.hidden = !cash;
      if (el.tagName === 'INPUT' || el.tagName === 'LABEL') el.hidden = !cash;
    });
    // 切换列表时清掉不适用的状态勾选
    document.querySelectorAll('#docsAdvStatusChecks label[hidden] input[name="advSt"]').forEach((el) => {
      el.checked = false;
    });
    document.querySelectorAll('#docsAdvSourceChecks label[hidden] input[name="advSrc"]').forEach((el) => {
      el.checked = false;
    });
    document.querySelectorAll('#docsAdvSourceChecks label:not([hidden]) input[name="advSrc"]').forEach((el) => {
      if (!el.checked) el.checked = true;
    });
    if (!useAdv) {
      docsAdvOpen = false;
      if (panel) panel.hidden = true;
      if (btn) {
        btn.classList.remove('is-open');
        btn.setAttribute('aria-expanded', 'false');
      }
      if ($('btnDocsAdvLabel')) $('btnDocsAdvLabel').textContent = '高级查询';
      if ($('btnDocsAdvTri')) $('btnDocsAdvTri').textContent = '▼';
      return;
    }
    const isPoSide = docsType === 'po' || docsType === 'inbound'
      || docsType === 'payment' || docsType === 'purchase_return';
    // 销退回收入库仓；进退出库给供应商
    const isInWh = docsType === 'po' || docsType === 'inbound' || docsType === 'sales_return';
    if ($('advPartnerLab')) $('advPartnerLab').textContent = isPoSide ? '供应商' : '客户';
    if ($('advWhLab')) $('advWhLab').textContent = isInWh ? '入库仓库' : '出库仓库';
    if ($('advPartner')) $('advPartner').placeholder = isPoSide ? '供应商名称' : '客户名称';
    if ($('advAccountLab')) $('advAccountLab').textContent = docsType === 'payment' ? '付款账户' : '收款账户';
    if ($('advAccount')) $('advAccount').placeholder = docsType === 'payment' ? '付款账户' : '收款账户';
    if ($('docsQ')) {
      $('docsQ').placeholder = cash
        ? (docsType === 'payment'
          ? '输入单号/供应商/单据备注/业务员'
          : '输入单号/客户/单据备注/业务员')
        : (isPoSide
          ? '输入单号/供应商/仓库/单据备注/商品备注/品牌/规格/型号/来源单号'
          : '输入单号/客户/仓库/单据备注/商品备注/品牌/规格/型号/来源单号');
    }
    setDocsAdvOpen(docsAdvOpen);
    fillAdvWarehouseList().catch(() => {});
  }

  function setDocsAdvOpen(open, remember = true) {
    docsAdvOpen = !!open;
    const btn = $('btnDocsAdv');
    const panel = $('docsAdvPanel');
    if (panel) panel.hidden = !docsAdvOpen;
    if (btn) {
      btn.classList.toggle('is-open', docsAdvOpen);
      btn.setAttribute('aria-expanded', docsAdvOpen ? 'true' : 'false');
    }
    if ($('btnDocsAdvLabel')) $('btnDocsAdvLabel').textContent = docsAdvOpen ? '收起' : '高级查询';
    if ($('btnDocsAdvTri')) $('btnDocsAdvTri').textContent = docsAdvOpen ? '▲' : '▼';
    if (remember && isAdvDocsList()) {
      try { localStorage.setItem(docsPreferenceStorageKey('adv-open'), docsAdvOpen ? '1' : '0'); } catch (_) { /* ignore */ }
    }
  }

  function toggleDocsAdv() {
    if (!isAdvDocsList()) return;
    setDocsAdvOpen(!docsAdvOpen);
  }

  function _pad2(n) { return String(n).padStart(2, '0'); }
  function _ymd(d) {
    return d.getFullYear() + '-' + _pad2(d.getMonth() + 1) + '-' + _pad2(d.getDate());
  }

  function advDateRangeQuick(kind) {
    const now = new Date();
    const today0 = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    if (kind === 'all' || !kind) return { d0: '', d1: '' };
    if (kind === 'today') return { d0: _ymd(today0), d1: _ymd(today0) };
    if (kind === 'yesterday') {
      const y = new Date(today0); y.setDate(y.getDate() - 1);
      return { d0: _ymd(y), d1: _ymd(y) };
    }
    if (kind === 'week') {
      const dow = (today0.getDay() + 6) % 7; // Mon=0
      const start = new Date(today0); start.setDate(start.getDate() - dow);
      return { d0: _ymd(start), d1: _ymd(today0) };
    }
    if (kind === 'month') {
      const start = new Date(today0.getFullYear(), today0.getMonth(), 1);
      return { d0: _ymd(start), d1: _ymd(today0) };
    }
    if (kind === 'quarter') {
      const q = Math.floor(today0.getMonth() / 3) * 3;
      const start = new Date(today0.getFullYear(), q, 1);
      return { d0: _ymd(start), d1: _ymd(today0) };
    }
    if (kind === 'year') {
      const start = new Date(today0.getFullYear(), 0, 1);
      return { d0: _ymd(start), d1: _ymd(today0) };
    }
    return { d0: '', d1: '' };
  }

  function applyAdvDateQuick(forKey, kind, btnEl) {
    const map = {
      biz: ['advBizD0', 'advBizD1'],
      post: ['advPostD0', 'advPostD1'],
      mod: ['advModD0', 'advModD1'],
      make: ['advMakeD0', 'advMakeD1'],
      due: ['advDueD0', 'advDueD1'],
    };
    const ids = map[forKey];
    if (!ids) return;
    const { d0, d1 } = advDateRangeQuick(kind);
    if ($(ids[0])) $(ids[0]).value = d0;
    if ($(ids[1])) $(ids[1]).value = d1;
    const box = btnEl && btnEl.closest('.docs-adv-quick');
    if (box) {
      box.querySelectorAll('button').forEach((b) => b.classList.toggle('on', b === btnEl));
    }
  }

  function resetDocsAdvForm() {
    ['advBizD0','advBizD1','advPostD0','advPostD1','advModD0','advModD1','advMakeD0','advMakeD1',
     'advDueD0','advDueD1',
     'advPartner','advWarehouse','advProduct','advSalesperson','advProductRemark','advRemark','advAccount'].forEach((id) => {
      if ($(id)) $(id).value = '';
    });
    document.querySelectorAll('#docsAdvPanel input[name="advSt"]').forEach((el) => { el.checked = false; });
    document.querySelectorAll('#docsAdvPanel input[name="advSrc"]').forEach((el) => {
      const lab = el.closest('label');
      el.checked = !(lab && lab.hidden);
    });
    document.querySelectorAll('#docsAdvPanel input[name="advAlloc"]').forEach((el) => { el.checked = true; });
    document.querySelectorAll('#docsAdvPanel input[name="advOpenType"]').forEach((el) => { el.checked = true; });
    document.querySelectorAll('#docsAdvPanel .docs-adv-quick').forEach((box) => {
      box.querySelectorAll('button').forEach((b) => b.classList.toggle('on', b.dataset.q === 'all'));
    });
    docsStatus = '';
  }

  function readDocsAdvFilters() {
    const checked = (name) =>
      Array.from(document.querySelectorAll(`#docsAdvPanel input[name="${name}"]:checked`)).map((el) => el.value);
    return {
      bizD0: ($('advBizD0') && $('advBizD0').value) || '',
      bizD1: ($('advBizD1') && $('advBizD1').value) || '',
      postD0: ($('advPostD0') && $('advPostD0').value) || '',
      postD1: ($('advPostD1') && $('advPostD1').value) || '',
      modD0: ($('advModD0') && $('advModD0').value) || '',
      modD1: ($('advModD1') && $('advModD1').value) || '',
      makeD0: ($('advMakeD0') && $('advMakeD0').value) || '',
      makeD1: ($('advMakeD1') && $('advMakeD1').value) || '',
      dueD0: ($('advDueD0') && $('advDueD0').value) || '',
      dueD1: ($('advDueD1') && $('advDueD1').value) || '',
      partner: (($('advPartner') && $('advPartner').value) || '').trim(),
      warehouse: (($('advWarehouse') && $('advWarehouse').value) || '').trim(),
      product: (($('advProduct') && $('advProduct').value) || '').trim(),
      salesperson: (($('advSalesperson') && $('advSalesperson').value) || '').trim(),
      productRemark: (($('advProductRemark') && $('advProductRemark').value) || '').trim(),
      remark: (($('advRemark') && $('advRemark').value) || '').trim(),
      account: (($('advAccount') && $('advAccount').value) || '').trim(),
      statuses: checked('advSt'),
      sources: checked('advSrc'),
      alloc: checked('advAlloc'),
      openTypes: checked('advOpenType'),
    };
  }

  /** UX-033/034：高级查询启用条件摘要 + 徽标数（对齐管家婆） */
  function summarizeDocsAdvFilters(f) {
    f = f || readDocsAdvFilters();
    const chips = [];
    const pushRange = (lab, a, b) => {
      if (a || b) chips.push(lab + ' ' + (a || '…') + ' ~ ' + (b || '…'));
    };
    pushRange('业务日', f.bizD0, f.bizD1);
    pushRange('过账日', f.postD0, f.postD1);
    pushRange('修改日', f.modD0, f.modD1);
    pushRange('制单日', f.makeD0, f.makeD1);
    pushRange('最迟还款', f.dueD0, f.dueD1);
    if (f.partner) chips.push('往来 ' + f.partner);
    if (f.warehouse) chips.push('仓库 ' + f.warehouse);
    if (f.product) chips.push('商品 ' + f.product);
    if (f.salesperson) chips.push('业务员 ' + f.salesperson);
    if (f.productRemark) chips.push('商品备注');
    if (f.remark) chips.push('单据备注');
    if (f.account) chips.push('账户 ' + f.account);
    if ((f.statuses || []).length) chips.push('状态×' + f.statuses.length);
    // 来源：默认全勾不算启用
    const srcAll = document.querySelectorAll('#docsAdvSourceChecks label:not([hidden]) input[name="advSrc"]');
    const srcChecked = (f.sources || []).length;
    if (srcAll.length && srcChecked > 0 && srcChecked < srcAll.length) chips.push('来源×' + srcChecked);
    if ((f.alloc || []).length && (f.alloc || []).length < 2) chips.push('优惠分摊');
    if ((f.openTypes || []).length && (f.openTypes || []).length < 2) chips.push('开单类型');
    if (docsStatus) chips.push('顶栏状态');
    return chips;
  }

  function updateDocsFilterSummary() {
    const badge = $('btnDocsAdvBadge');
    const box = $('docsFilterSummary');
    const chips = summarizeDocsAdvFilters();
    const n = chips.length;
    if (badge) {
      if (n > 0) {
        badge.hidden = false;
        badge.textContent = String(n);
      } else {
        badge.hidden = true;
        badge.textContent = '0';
      }
    }
    if (box) {
      if (n > 0) {
        box.hidden = false;
        box.innerHTML = '<span class="dfs-lab">已筛选</span>'
          + chips.slice(0, 8).map((c) => `<span class="dfs-chip">${c}</span>`).join('')
          + (chips.length > 8 ? `<span class="dfs-chip">+${chips.length - 8}</span>` : '')
          + '<button type="button" class="link-red dfs-clear" id="btnDocsFilterClear">清除</button>';
        const clr = $('btnDocsFilterClear');
        if (clr) {
          clr.onclick = () => {
            resetDocsAdvForm();
            updateDocsFilterSummary();
            loadDocs().catch((e) => toast(e.message || '筛选失败', 'err'));
          };
        }
      } else {
        box.hidden = true;
        box.innerHTML = '';
      }
    }
  }

  /** UX-035：常用筛选方案（按用户+单据页 localStorage） */
  function loadDocsAdvPresets() {
    const list = readDocsPreference('filter-presets', []);
    return Array.isArray(list) ? list : [];
  }
  function saveDocsAdvPresets(list) {
    saveDocsPreference('filter-presets', Array.isArray(list) ? list.slice(0, 20) : []);
  }
  function refreshDocsAdvPresetSelect() {
    const sel = $('docsAdvPresetSelect');
    if (!sel) return;
    const cur = sel.value;
    const list = loadDocsAdvPresets();
    sel.innerHTML = '<option value=\"\">选用筛选方案…</option>'
      + list.map((p, i) => `<option value="${i}">${(p.name || ('方案' + (i + 1))).replace(/</g, '')}</option>`).join('');
    if (cur !== '' && list[Number(cur)]) sel.value = cur;
  }
  function applyDocsAdvFilters(f) {
    if (!f || typeof f !== 'object') return;
    resetDocsAdvForm();
    const set = (id, v) => { if ($(id) && v != null) $(id).value = v; };
    set('advBizD0', f.bizD0); set('advBizD1', f.bizD1);
    set('advPostD0', f.postD0); set('advPostD1', f.postD1);
    set('advModD0', f.modD0); set('advModD1', f.modD1);
    set('advMakeD0', f.makeD0); set('advMakeD1', f.makeD1);
    set('advDueD0', f.dueD0); set('advDueD1', f.dueD1);
    set('advPartner', f.partner); set('advWarehouse', f.warehouse);
    set('advProduct', f.product); set('advSalesperson', f.salesperson);
    set('advProductRemark', f.productRemark); set('advRemark', f.remark);
    set('advAccount', f.account);
    const applyChecks = (name, vals) => {
      const want = new Set((vals || []).map(String));
      document.querySelectorAll(`#docsAdvPanel input[name="${name}"]`).forEach((el) => {
        el.checked = want.has(el.value);
      });
    };
    if (f.statuses) applyChecks('advSt', f.statuses);
    if (f.sources) applyChecks('advSrc', f.sources);
    if (f.alloc) applyChecks('advAlloc', f.alloc);
    if (f.openTypes) applyChecks('advOpenType', f.openTypes);
    document.querySelectorAll('#docsAdvPanel .docs-adv-quick').forEach((box) => {
      box.querySelectorAll('button').forEach((b) => b.classList.remove('on'));
    });
  }
  function saveCurrentDocsAdvPreset() {
    const name = (window.prompt('方案名称（本机记忆，按当前单据页）', '我的常用筛选') || '').trim();
    if (!name) return;
    const list = loadDocsAdvPresets();
    const filters = readDocsAdvFilters();
    const idx = list.findIndex((p) => p.name === name);
    const item = { name, filters, savedAt: new Date().toISOString().slice(0, 19) };
    if (idx >= 0) list[idx] = item; else list.unshift(item);
    saveDocsAdvPresets(list);
    refreshDocsAdvPresetSelect();
    toast('已保存筛选方案「' + name + '」', 'ok');
  }
  function deleteSelectedDocsAdvPreset() {
    const sel = $('docsAdvPresetSelect');
    if (!sel || sel.value === '') { toast('请先选用要删除的方案', 'err'); return; }
    const list = loadDocsAdvPresets();
    const i = Number(sel.value);
    const name = (list[i] && list[i].name) || '';
    if (!window.confirm('删除方案「' + name + '」？')) return;
    list.splice(i, 1);
    saveDocsAdvPresets(list);
    refreshDocsAdvPresetSelect();
    toast('已删除', 'ok');
  }

  function _dateOnly(v) {
    const s = String(v || '').trim();
    if (!s) return '';
    return s.slice(0, 10);
  }

  function _inDateRange(val, d0, d1) {
    if (!d0 && !d1) return true;
    const d = _dateOnly(val);
    if (!d) return false;
    if (d0 && d < d0) return false;
    if (d1 && d > d1) return false;
    return true;
  }

  function filterDocsByAdv(rows, f) {
    if (!f) return rows;
    const billLike = isStockBillDocsList();
    const cashLike = isCashDocsList();
    const allSt = cashLike
      ? ['draft', 'rejected', 'confirmed', 'red']
      : (billLike
        ? (docsType === 'outbound'
          ? ['draft', 'confirmed', 'settled', 'red', 'overdue']
          : ['draft', 'confirmed', 'settled', 'red'])
        : ['draft', 'confirmed', 'partial', 'done']);
    const stSet = new Set(f.statuses || []);
    const useSt = stSet.size > 0 && stSet.size < allSt.size;
    const src = new Set(f.sources || []);
    const srcAll = isStockBillDocsList() && docsType === 'outbound'
      ? ['manual', 'mall_sub', 'mall_order', 'gjp']
      : ['manual', 'mall', 'gjp'];
    const useSrc = !cashLike && src.size > 0 && src.size < srcAll.length;
    const alloc = new Set(f.alloc || []);
    const useAlloc = isStockBillDocsList() && alloc.size > 0 && alloc.size < 2;
    const openTypes = new Set(f.openTypes || []);
    const useOpen = cashLike && openTypes.size > 0 && openTypes.size < 2;
    const pl = (f.partner || '').toLowerCase();
    const wh = (f.warehouse || '').toLowerCase();
    const sp = (f.salesperson || '').toLowerCase();
    const rm = (f.remark || '').toLowerCase();
    const prm = (f.productRemark || '').toLowerCase();
    const prod = (f.product || '').toLowerCase();
    const acct = (f.account || '').toLowerCase();
    return (rows || []).filter((r) => {
      if (!_inDateRange(r.doc_date, f.bizD0, f.bizD1)) return false;
      if (!_inDateRange(r.confirmed_at || '', f.postD0, f.postD1)) return false;
      const modAt = r.confirmed_at || r.created_at || '';
      if (!_inDateRange(modAt, f.modD0, f.modD1)) return false;
      if (!_inDateRange(r.created_at || '', f.makeD0, f.makeD1)) return false;
      if (docsType === 'outbound') {
        const due = r.due_date || r.pay_due_date || '';
        if (!_inDateRange(due, f.dueD0, f.dueD1)) return false;
      }
      if (pl && !String(r.partner_name || '').toLowerCase().includes(pl)) return false;
      if (!cashLike && wh && !String(r.warehouse || '').toLowerCase().includes(wh)) return false;
      const salesman = String(r.salesperson || r.salesman || r.created_by || '').toLowerCase();
      if (sp && !salesman.includes(sp)) return false;
      const remark = String(r.remark || '').toLowerCase();
      if (rm && !remark.includes(rm)) return false;
      if (!cashLike && prm && !remark.includes(prm)) return false;
      if (acct) {
        const a = String(r.account || r.pay_account || r.settle_account || r.remark || '').toLowerCase();
        if (!a.includes(acct)) return false;
      }
      if (!cashLike && prod) {
        const hint = String(r.product_hint || r.sku_hint || '').toLowerCase();
        if (hint) {
          if (!hint.includes(prod)) return false;
        }
      }
      if (useSt) {
        if (cashLike) {
          if (!stSet.has(cashFilterKey(r))) return false;
        } else if (billLike) {
          const key = billFilterKey(r);
          const hit = stSet.has(key) || (stSet.has('overdue') && isOutboundOverdueBill(r));
          if (!hit) return false;
        } else {
          if (!stSet.has(orderFilterKey(r))) return false;
        }
      }
      if (useSrc) {
        const srcRaw = String(r.source || r.bill_source || '').toLowerCase();
        const isMallSub = /子订单|mall_sub|suborder/i.test(srcRaw + remark);
        const isMallOrder = /微商城订单|mall_order/i.test(srcRaw + remark) && !isMallSub;
        const isMall = isMallSub || isMallOrder || /微商城|商城下单|mall/i.test(srcRaw + remark);
        const isGjp = /管家婆同步|gjp_sync|\bgjp\b/i.test(srcRaw);
        if (docsType === 'outbound') {
          if (isMallSub && !src.has('mall_sub')) return false;
          if (isMallOrder && !src.has('mall_order')) return false;
          if (isGjp && !src.has('gjp')) return false;
          if (!isMall && !isGjp && !src.has('manual')) return false;
          if (isMall && !isMallSub && !isMallOrder && !(src.has('mall_sub') || src.has('mall_order'))) return false;
        } else {
          if (isMall && !src.has('mall')) return false;
          if (isGjp && !src.has('gjp')) return false;
          if (!isMall && !isGjp && !src.has('manual')) return false;
        }
      }
      if (useAlloc) {
        const mode = String(r.discount_alloc || r.preferential_alloc || '').toLowerCase();
        const toProduct = /分摊|product|to_product|goods/i.test(mode);
        if (toProduct && !alloc.has('to_product')) return false;
        if (!toProduct && !alloc.has('none')) return false;
      }
      if (useOpen) {
        const isAuto = /自动转入|auto|系统转入/i.test(String(r.source || '') + remark);
        if (isAuto && !openTypes.has('auto')) return false;
        if (!isAuto && !openTypes.has('manual')) return false;
      }
      return true;
    });
  }

  async function fillAdvWarehouseList() {
    const dl = $('advWhList');
    if (!dl) return;
    try {
      const j = await api('/api/erp/warehouses');
      const names = (j.rows || []).map((r) => r.name || r).filter(Boolean);
      dl.innerHTML = names.map((n) => `<option value="${String(n).replace(/"/g, '&quot;')}"></option>`).join('');
    } catch (_) { /* ignore */ }
  }

  function applyDocsCtx(ctx) {
    if (!ctx) return;
    docsType = ctx.type || '';
    docsStatus = ctx.status || '';
    // 进货单/销售单对齐管家婆：状态不走顶栏芯片
    if (['inbound', 'outbound', 'so', 'po', 'receipt', 'payment'].includes(docsType)) docsStatus = '';
    docsTag = ctx.tag || '';
    docsBizLabel = ctx.bizLabel || '';
    docsLabel = ctx.label || ctx.title || '单据';
  }

  function renderTabs() {
    const el = $('pageTabs');
    el.innerHTML = '';
    openTabs.forEach((t) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'tab' + (t.key === activeTab ? ' on' : '');
      b.dataset.tabKey = t.key;
      const canClose = t.key !== 'home';
      b.innerHTML = `${t.title}${canClose ? '<span class="x" data-x="1">×</span>' : ''}`;
      b.onclick = (ev) => {
        if (ev.target && ev.target.dataset && ev.target.dataset.x) {
          closeTab(t.key);
          return;
        }
        showTab(t.key);
      };
      b.oncontextmenu = (ev) => {
        ev.preventDefault();
        openTabContextMenu(ev, t.key);
      };
      el.appendChild(b);
    });
  }

  function openTabContextMenu(ev, key) {
    let menu = document.getElementById('tabCtxMenu');
    if (!menu) {
      menu = document.createElement('div');
      menu.id = 'tabCtxMenu';
      menu.className = 'tab-ctx-menu';
      menu.innerHTML = `
        <button type="button" data-act="refresh">刷新当前页</button>
        <button type="button" data-act="close">关闭当前页</button>
        <button type="button" data-act="close-others">关闭其他页</button>
        <button type="button" data-act="close-all">关闭所有页</button>`;
      document.body.appendChild(menu);
      menu.addEventListener('click', (e) => {
        const act = e.target && e.target.dataset && e.target.dataset.act;
        const k = menu.dataset.key;
        if (!act || !k) return;
        if (act === 'refresh') showTab(k);
        else if (act === 'close') closeTab(k);
        else if (act === 'close-others') {
          openTabs.filter((t) => t.key !== 'home' && t.key !== k).forEach((t) => closeTab(t.key));
        } else if (act === 'close-all') {
          [...openTabs].forEach((t) => { if (t.key !== 'home') closeTab(t.key); });
          showTab('home');
        }
        menu.style.display = 'none';
      });
      document.addEventListener('click', () => { menu.style.display = 'none'; });
    }
    menu.dataset.key = key;
    menu.style.display = 'block';
    menu.style.left = Math.min(ev.clientX, window.innerWidth - 160) + 'px';
    menu.style.top = ev.clientY + 'px';
  }

  function closeTab(key) {
    if (key === 'home') return;
    openTabs = openTabs.filter((t) => t.key !== key);
    delete tabCtx[key];
    if (!openTabs.length) openTabs = [{ key: 'home', title: '我的工作台' }];
    if (activeTab === key) showTab(openTabs[openTabs.length - 1].key);
    else renderTabs();
  }

  function showTab(key) {
    activeTab = key;
    const panel = panelKeyOf(key);
    if (panel !== 'soon') _soonLoadSeq += 1;
    if (panel !== 'report') _reportLoadSeq += 1;
    if (panel !== 'archives') _archLoadSeq += 1;
    const ctx = tabCtx[key] || null;
    document.querySelectorAll('.panel').forEach((p) => {
      p.classList.toggle('on', p.dataset.key === panel);
    });
    // 单据/商品等列表页：钉住页签与工具栏，仅表体滚动（对齐管家婆）
    const contentEl = $('content');
    const onPanel = document.querySelector('.panel.on');
    if (contentEl) {
      contentEl.classList.toggle('content--fill-list', !!(onPanel && onPanel.classList.contains('panel-fill-list')));
    }
    if (panel === 'docs' && ctx) {
      applyDocsCtx(ctx);
      loadDocs();
    } else if (panel === 'report' && ctx) {
      reportMode = ctx.mode || '';
      reportBorrowed = !!ctx.borrowed;
      loadReport();
    } else if (panel === 'price_track') {
      loadPriceTrack();
    } else if (panel === 'os_settings') {
      if (ctx && ctx.nav) _osNav = ctx.nav;
      if (ctx && ctx.tab) _osTab = ctx.tab;
      loadOsSettings();
    } else if (panel === 'partners' && ctx) {
      partnerKind = ctx.kind || 'customer';
      loadPartners();
    } else if (panel === 'partner_class') {
      const kind = (ctx && ctx.kind) || (key === 'pc_supplier' ? 'supplier' : 'customer');
      partnerClassKind = kind;
      loadPartnerClass();
    } else if (panel === 'archives') {
      const kind = key.startsWith('arch_') ? key.slice(5) : (ctx && ctx.kind) || archiveKind;
      if (kind && kind !== archiveKind) {
        archiveKind = kind;
        archiveCategory = 'all';
      }
      loadArchive();
    } else if (panel === 'docDetail' && ctx && ctx.docId) {
      openDocDetail(ctx.docId);
      return;
    } else if (panel === 'soon' && ctx) {
      if (ctx.toolId && key.startsWith('tool:')) {
        openStockDataTool(ctx.toolId, ctx.title, true);
        return;
      }
      if (ctx.settingsId && key.startsWith('settings:')) {
        openSettingsHub(ctx.settingsId, ctx.title, true);
        return;
      }
      if (ctx.smartMod) {
        // 页签切回：带 restoreOnly，避免与 openItem 并发二次加载把页面钉在「加载中」
        openSmartModule({ module: ctx.smartMod, title: ctx.title || ctx.smartMod, id: key, restoreOnly: true });
        return;
      }
      // 旧占位页签：标题含合同盖章 → 自动改接真功能
      if ((ctx.title || '').indexOf('合同盖章') >= 0 || key.indexOf('contract_seal') >= 0 || key.indexOf('smart_seal') >= 0) {
        openSmartModule({ module: 'seal', title: ctx.title || '合同盖章new', id: 'contract_seal_new', restoreOnly: true });
        return;
      }
      if (ctx.addonId && key.startsWith('soon:')) {
        openAddonPage(ctx.addonId, ctx.title, true);
        return;
      }
      if (ctx.guideId && (key.startsWith('soon:') || key.startsWith('settings:'))) {
        openArchiveOrGuide(ctx.guideId, ctx.title, true);
        return;
      }
      if (ctx.html) $('soonBody').innerHTML = ctx.html;
      else if (ctx.text) $('soonBody').textContent = ctx.text;
    } else if (panel === 'aiCenter') {
      loadAiCenter(_aicSec || 'board');
    } else if (panel === 'home') {
      refreshHome();
    } else if (panel === 'overview') {
      refreshOverview();
    }
    renderTabs();
    syncMobileChrome(key);
    revealSmartTopbar();
  }

  let mobileShellTab = 'home';

  const MOBILE_BIZ_COLORS = ['#2563eb', '#059669', '#d97706', '#dc2626', '#7c3aed', '#0891b2', '#db2777', '#4f46e5', '#0d9488', '#ea580c'];

  function isNativeApp() {
    try {
      if (window.ZZ_NATIVE_APP) return true;
      return new URLSearchParams(location.search).get('native') === '1';
    } catch (_) { return false; }
  }

  // 商店名 SSOT：对外一律「ZZERP」（Guideline 2.3.8）。
  function appBrand() {
    return 'ZZERP';
  }

  function usePhoneShell() {
    return isPhoneShell() || isNativeApp();
  }

  function applyStoreBrandChrome() {
    const brand = appBrand();
    const native = isNativeApp();
    try { document.title = brand; } catch (_) {}
    try {
      document.querySelector('meta[name="apple-mobile-web-app-title"]')?.setAttribute('content', brand);
      document.querySelector('meta[name="application-name"]')?.setAttribute('content', brand);
    } catch (_) {}
    const title = $('mobileTopTitle');
    if (title) title.textContent = brand;
    const aiBtn = $('tbAiSmart');
    if (aiBtn) { aiBtn.textContent = brand; aiBtn.title = brand; }
    const aiDrop = $('tbAiDrop');
    if (aiDrop) aiDrop.setAttribute('aria-label', brand);
    document.querySelectorAll('.b-title').forEach((el) => {
      const span = el.querySelector('span');
      el.childNodes.forEach((n) => {
        if (n.nodeType === 3 && /AI\s*智管|ZZERP/.test(n.textContent || '')) n.textContent = brand + '\n';
      });
      if (!span && /AI\s*智管|ZZERP/.test(el.textContent || '')) el.innerHTML = brand + ' <span>· 进销存 ·</span>';
    });
    document.querySelectorAll('.b-logo div').forEach((el) => {
      if (/ZZERP|AI\s*智管|ZZERP/.test(el.textContent || '')) el.textContent = 'ZZERP · ' + brand;
    });
    document.querySelectorAll('.b-mark').forEach((el) => {
      const t = (el.textContent || '').trim();
      if (native) {
        if (t === 'AI' || t === '泽') el.textContent = '泽';
      } else if (t === '泽' || t === 'AI') {
        el.textContent = 'AI';
      }
    });
    if (native) {
      // 兜底：全文替换残留「AI智管 / AI 智管」
      const scrub = (s) => (s || '').replace(/AI\s*智管/g, 'ZZERP');
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = w.nextNode())) {
        if (n.nodeValue && /AI\s*智管/.test(n.nodeValue)) n.nodeValue = scrub(n.nodeValue);
      }
    }
  }

  function syncPhoneShell(force) {
    const app = $('app');
    if (!app || !app.classList.contains('on')) return;
    const on = usePhoneShell();
    app.classList.toggle('phone-shell', on);
    syncLandscapeHint();
    const bar = $('mobileTabbar');
    if (bar) bar.hidden = !on;
    if (on) {
      openSide(false);
      // force=登录进壳；resize 亦可能走到这里。silent home 在业务页签会保留开单/列表面板。
      if (!IS_EMBED && (force || mobileShellTab === 'home')) switchMobileTab('home', true);
    } else {
      app.classList.remove('mobile-detail', 'search-open');
      document.querySelectorAll('.mobile-shell-panel').forEach((p) => {
        p.classList.remove('on');
        p.hidden = true;
      });
    }
  }

  const ORIENT_LOCK_KEY = 'ms.orient.lock.v1'; // auto | portrait | landscape

  function getOrientLock() {
    try {
      const v = localStorage.getItem(ORIENT_LOCK_KEY);
      if (v === 'portrait' || v === 'landscape' || v === 'auto') return v;
    } catch (_) { /* ignore */ }
    return 'auto';
  }

  function setOrientLock(mode) {
    const m = (mode === 'portrait' || mode === 'landscape') ? mode : 'auto';
    try { localStorage.setItem(ORIENT_LOCK_KEY, m); } catch (_) { /* ignore */ }
    applyOrientLockNative(m);
    syncLandscapeHint();
    syncOrientLockBtn();
  }

  function applyOrientLockNative(mode) {
    if (IS_EMBED) return;
    const m = mode || getOrientLock();
    // Android WebView bridge
    try {
      if (window.ZezongNative && typeof window.ZezongNative.setOrientation === 'function') {
        window.ZezongNative.setOrientation(m);
      }
    } catch (_) { /* ignore */ }
    // iOS WKWebView bridge
    try {
      if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.orientationLock) {
        window.webkit.messageHandlers.orientationLock.postMessage(m);
      }
    } catch (_) { /* ignore */ }
    // Browser / some WebViews
    try {
      if (screen.orientation && screen.orientation.lock) {
        if (m === 'auto') {
          if (screen.orientation.unlock) screen.orientation.unlock();
        } else {
          screen.orientation.lock(m).catch(() => {});
        }
      }
    } catch (_) { /* ignore */ }
  }

  /** 竖屏加载时静默尝试全屏 + 锁定横屏；不支持或失败一律跳过，无弹窗/无刷屏日志。 */
  function tryPreferLandscapeOnLoad() {
    // 内嵌 iframe 里请求全屏会把整个 iframe 顶到视口最上层盖住新版壳
    if (IS_EMBED) return;
    try {
      const portrait = window.matchMedia('(orientation: portrait)').matches
        || (!window.matchMedia('(orientation: landscape)').matches && window.innerHeight >= window.innerWidth);
      if (!portrait) return;

      const root = document.documentElement;
      const reqFs = root && (root.requestFullscreen || root.webkitRequestFullscreen || root.msRequestFullscreen);
      const orient = (typeof screen !== 'undefined') ? screen.orientation : null;
      const canLock = !!(orient && typeof orient.lock === 'function');

      const lockLandscape = () => {
        if (!canLock) return;
        try {
          const p = orient.lock('landscape');
          if (p && typeof p.catch === 'function') p.catch(() => {});
        } catch (_) { /* silent */ }
      };

      if (typeof reqFs === 'function') {
        try {
          const ret = reqFs.call(root);
          if (ret && typeof ret.then === 'function') {
            ret.then(lockLandscape).catch(() => { lockLandscape(); });
          } else {
            lockLandscape();
          }
        } catch (_) {
          lockLandscape();
        }
      } else {
        lockLandscape();
      }
    } catch (_) { /* silent */ }
  }

  function cycleOrientLock() {
    const cur = getOrientLock();
    const next = cur === 'auto' ? 'landscape' : (cur === 'landscape' ? 'portrait' : 'auto');
    setOrientLock(next);
    const tip = { auto: '已恢复自动感应', landscape: '已锁定横屏', portrait: '已锁定竖屏' }[next];
    if (tip) toast(tip);
  }

  function syncOrientLockBtn() {
    const btn = $('btnOrientLock');
    if (!btn) return;
    const phone = usePhoneShell();
    btn.hidden = !phone;
    if (!phone) return;
    const m = getOrientLock();
    const isAuto = m === 'auto';
    btn.dataset.lock = m;
    btn.classList.toggle('is-auto', isAuto);
    btn.classList.toggle('is-manual', !isAuto);
    btn.classList.toggle('is-land', m === 'landscape');
    btn.classList.toggle('is-port', m === 'portrait');
    // ZZ-115：望远镜右侧三态中文 — 自动 / 横屏 / 竖屏（勿再用 AUTO/MANUAL）
    const label = { auto: '自动', landscape: '横屏', portrait: '竖屏' }[m] || '自动';
    const title = {
      auto: '自动：跟手机横竖转',
      landscape: '已锁定横屏',
      portrait: '已锁定竖屏',
    }[m] || '自动：跟手机横竖转';
    btn.title = title;
    btn.setAttribute('aria-label', title);
    btn.innerHTML = isAuto
      ? (label + '<span class="ms-auto-dot" aria-hidden="true"></span>')
      : label;
  }

  /** 真实横竖：AUTO 跟传感器；窄宽（≈竖屏 App）绝不走横屏一屏多列。 */
  function isPhysicalLandscape() {
    try {
      if (window.matchMedia('(orientation: landscape)').matches) return true;
      if (window.matchMedia('(orientation: portrait)').matches) return false;
    } catch (_) { /* ignore */ }
    return !!(window.innerWidth > window.innerHeight);
  }

  function syncLandscapeHint() {
    const app = $('app');
    if (!app) return;
    const phone = usePhoneShell();
    const lock = getOrientLock();
    // ZZ-115：AUTO 跟真实方向；锁横/锁竖仍尊重用户。
    // 旧逻辑默认 land=true → iOS 竖屏套壳仍挂 phone-landscape，四卡挤成竖条。
    // 横屏左轨 / onescreen 仅在真横屏（或显式锁横）启用；第3步 CSS rotate 仍跳过。
    let land = false;
    if (lock === 'landscape') land = true;
    else if (lock === 'portrait') land = false;
    else land = isPhysicalLandscape();
    // 窄视口保底：即便误判横屏，也不开左轨 onescreen（≈390pt 竖屏 App）
    if (lock !== 'landscape' && Math.min(window.innerWidth || 0, window.clientWidth || 0) > 0
        && Math.min(window.innerWidth || 9999, document.documentElement.clientWidth || 9999) < 520) {
      land = false;
    }
    app.classList.toggle('phone-landscape', !!(phone && land));
    app.classList.toggle('phone-portrait', !!(phone && !land));
    app.classList.toggle('ms-game-land', !!(phone && land));
    // 横屏单据列表走表格；竖屏仍可用卡片
    try {
      const box = $('msDocsCards');
      const wrap = document.querySelector('.ms-docs-table-wrap');
      if (phone && box && wrap) {
        if (land) {
          box.hidden = true;
          box.setAttribute('aria-hidden', 'true');
          wrap.classList.remove('ms-hide-table');
        } else if (box.innerHTML.trim()) {
          box.hidden = false;
          box.setAttribute('aria-hidden', 'false');
          wrap.classList.add('ms-hide-table');
        }
      }
    } catch (_) { /* ignore */ }
    if (!phone) revealSmartTopbar();
    syncOrientLockBtn();
  }

  // ZZ-96 第5步：手机壳顶栏滚动智能隐藏（transform；不改内容区 padding）
  const MS_TOPBAR_SCROLL_THRESH = 5;
  const MS_TOPBAR_IDLE_MS = 800;
  let _msTopbarLastY = 0;
  let _msTopbarLastTarget = null;
  let _msTopbarHidden = false;
  let _msTopbarRaf = 0;
  let _msTopbarIdleTimer = 0;
  let _msTopbarBound = false;

  function setSmartTopbarHidden(on) {
    const app = $('app');
    if (!app) return;
    if (!usePhoneShell()) {
      _msTopbarHidden = false;
      app.classList.remove('ms-topbar-hide');
      return;
    }
    _msTopbarHidden = !!on;
    app.classList.toggle('ms-topbar-hide', _msTopbarHidden);
  }

  function revealSmartTopbar() {
    if (_msTopbarIdleTimer) {
      clearTimeout(_msTopbarIdleTimer);
      _msTopbarIdleTimer = 0;
    }
    setSmartTopbarHidden(false);
  }

  function scheduleSmartTopbarIdleReveal() {
    if (_msTopbarIdleTimer) clearTimeout(_msTopbarIdleTimer);
    _msTopbarIdleTimer = setTimeout(() => {
      _msTopbarIdleTimer = 0;
      setSmartTopbarHidden(false);
    }, MS_TOPBAR_IDLE_MS);
  }

  function applySmartTopbarScroll(y, target) {
    if (target !== _msTopbarLastTarget) {
      _msTopbarLastTarget = target;
      _msTopbarLastY = y;
      scheduleSmartTopbarIdleReveal();
      return;
    }
    const dy = y - _msTopbarLastY;
    if (Math.abs(dy) >= MS_TOPBAR_SCROLL_THRESH) {
      if (dy > 0 && y > MS_TOPBAR_SCROLL_THRESH) setSmartTopbarHidden(true);
      else if (dy < 0) setSmartTopbarHidden(false);
      _msTopbarLastY = y;
    }
    scheduleSmartTopbarIdleReveal();
  }

  function onSmartTopbarScrollEvent(e) {
    if (!usePhoneShell()) return;
    const t = e.target;
    if (!t || t === document || t === window) return;
    if (!(t instanceof Element)) return;
    const content = $('content');
    if (!content || (!content.contains(t) && t !== content)) return;
    if (_msTopbarRaf) return;
    _msTopbarRaf = requestAnimationFrame(() => {
      _msTopbarRaf = 0;
      applySmartTopbarScroll(t.scrollTop || 0, t);
    });
  }

  function bindSmartTopbarScroll() {
    if (_msTopbarBound) return;
    _msTopbarBound = true;
    document.addEventListener('scroll', onSmartTopbarScrollEvent, { passive: true, capture: true });
  }

  const MS_QUICK_KEY = 'ms.quick.actions.v1';
  let _msWizard = { step: 1, dtype: 'so', partner: '', product: null, qty: 1 };

  function mobileRoleKey() {
    const labs = ((rbac && rbac.erp_post_labels) || []).join(' ');
    if (/财务|CFO|会计/.test(labs)) return 'finance';
    if (/仓|库存|仓储/.test(labs)) return 'warehouse';
    if (/老板|总经理|审计|CEO/.test(labs + (user || ''))) return 'boss';
    return 'sales';
  }

  function msQuickCatalog() {
    return {
      boss: [
        { lbl: '许愿池', color: '#0ea5e9', icon: '愿', fn: () => openSmartModule({ module: 'wish_pool', title: '许愿池', id: 'wish_pool' }) },
        { lbl: '智能报价', color: '#0f766e', icon: '报', fn: () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote' }) },
        { lbl: '滞销舱', color: '#b45309', icon: '滞', fn: () => openSmartModule({ module: 'smart_slow', title: '滞销驾驶舱', id: 'smart_slow' }) },
        { lbl: '开销售单', color: '#2563eb', icon: '销', fn: () => openMsWizard('so') },
        { lbl: '概况', color: '#7c3aed', icon: '况', fn: () => onNav(menu.find((n) => n.id === 'overview') || { id: 'overview', title: '概况' }) },
      ],
      sales: [
        { lbl: '许愿池', color: '#0ea5e9', icon: '愿', fn: () => openSmartModule({ module: 'wish_pool', title: '许愿池', id: 'wish_pool' }) },
        { lbl: '智能报价', color: '#0f766e', icon: '报', fn: () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote' }) },
        { lbl: '开销售单', color: '#2563eb', icon: '销', fn: () => openMsWizard('so') },
        { lbl: '查库存', color: '#059669', icon: '存', fn: () => openItem({ id: 'stock_query', title: '库存查询', status: 'live' }) },
        { lbl: '收款', color: '#d97706', icon: '收', fn: () => openItem({ id: 'receipt', title: '收款单', status: 'live', can_new: true }) },
      ],
      warehouse: [
        { lbl: '查库存', color: '#059669', icon: '存', fn: () => openItem({ id: 'stock_query', title: '库存查询', status: 'live' }) },
        { lbl: '进货入库', color: '#2563eb', icon: '进', fn: () => openItem({ id: 'inbound', title: '进货单', status: 'live', can_new: true }) },
        { lbl: '销售出库', color: '#d97706', icon: '出', fn: () => openItem({ id: 'outbound', title: '销售单', status: 'live', can_new: true }) },
        { lbl: '库存预警', color: '#dc2626', icon: '警', fn: () => openItem({ id: 'stock_warning', title: '库存预警', status: 'live' }) },
      ],
      finance: [
        { lbl: '收款', color: '#d97706', icon: '收', fn: () => openItem({ id: 'receipt', title: '收款单', status: 'live', can_new: true }) },
        { lbl: '付款', color: '#2563eb', icon: '付', fn: () => openItem({ id: 'payment', title: '付款单', status: 'live', can_new: true }) },
        { lbl: '待审核', color: '#dc2626', icon: '审', fn: () => openDocsListTab('drafts', '待审核', '', 'draft', '', '') },
        { lbl: '概况', color: '#7c3aed', icon: '况', fn: () => onNav(menu.find((n) => n.id === 'overview') || { id: 'overview', title: '概况' }) },
      ],
    };
  }

  function getMsQuickActions() {
    try {
      const raw = localStorage.getItem(MS_QUICK_KEY);
      if (raw) {
        const saved = JSON.parse(raw);
        const pool = Object.values(msQuickCatalog()).flat();
        if (Array.isArray(saved) && saved.length) {
          return saved.map((lbl) => pool.find((a) => a.lbl === lbl)).filter(Boolean);
        }
      }
    } catch (_) { /* ignore */ }
    return (msQuickCatalog()[mobileRoleKey()] || msQuickCatalog().sales).slice();
  }

  function saveMsQuickOrder(labels) {
    try { localStorage.setItem(MS_QUICK_KEY, JSON.stringify(labels)); } catch (_) { /* ignore */ }
  }

  function docStatusLabel(r) {
    try { return statusText(r.status, r) || r.gjp_state || r.status || '—'; } catch (_) { return r.gjp_state || r.status || '—'; }
  }

  async function mobileApproveDoc(id, btn) {
    if (btn) { btn.disabled = true; btn.textContent = '通过中…'; btn.classList.add('is-busy'); }
    try {
      const j = await confirmDocWithOsGates(id);
      if (!j || j.ok === false) throw new Error((j && j.error) || '过账失败');
      toast('已通过');
      if (btn) { btn.textContent = '已通过'; }
      loadDocs().catch(() => {});
      refreshHome().catch(() => {});
    } catch (e) {
      toast(e.message || '操作失败', 'err');
      if (btn) { btn.disabled = false; btn.textContent = '通过'; btn.classList.remove('is-busy'); }
    }
  }

  async function mobileRejectDoc(id, btn) {
    const reason = window.prompt('驳回原因（可留空）', '');
    if (reason === null) return; // 取消
    if (btn) { btn.disabled = true; btn.textContent = '驳回中…'; btn.classList.add('is-busy'); }
    try {
      const body = { id };
      if (String(reason || '').trim()) body.note = '驳回：' + String(reason).trim();
      const j = await api('/api/erp/docs/void', { method: 'POST', body: JSON.stringify(body) });
      if (!j || j.ok === false) throw new Error((j && j.error) || '驳回失败');
      toast('已驳回');
      if (btn) { btn.textContent = '已驳回'; }
      loadDocs().catch(() => {});
      refreshHome().catch(() => {});
    } catch (e) {
      toast(e.message || '操作失败', 'err');
      if (btn) { btn.disabled = false; btn.textContent = '驳回'; btn.classList.remove('is-busy'); }
    }
  }

  function renderMobileDocsCards(pageRows) {
    const box = $('msDocsCards');
    const wrap = document.querySelector('.ms-docs-table-wrap');
    if (!box) return;
    const land = !!(usePhoneShell() && ($('app')?.classList.contains('phone-landscape') || $('app')?.classList.contains('ms-game-land')));
    // 横屏：表头固定 + 横滚表格（不用卡片）
    if (!usePhoneShell() || land) {
      box.hidden = true;
      box.setAttribute('aria-hidden', 'true');
      if (wrap) wrap.classList.remove('ms-hide-table');
      return;
    }
    box.hidden = false;
    box.setAttribute('aria-hidden', 'false');
    if (wrap) wrap.classList.add('ms-hide-table');
    const isDraft = docsStatus === 'draft';
    const rows = pageRows || [];
    if (!rows.length) {
      box.innerHTML = '<div class="ms-empty-card">暂无单据</div>';
      return;
    }
    box.innerHTML = rows.map((r) => {
      const st = docStatusLabel(r);
      const stCls = String(r.status || '') === 'draft' ? 'draft' : 'ok';
      const approveBtns = isDraft && String(r.status || '') === 'draft'
        ? `<div class="ms-doc-actions">
            <button type="button" class="ms-btn-pass" data-act="pass" data-id="${r.id}">通过</button>
            <button type="button" class="ms-btn-reject" data-act="reject" data-id="${r.id}">驳回</button>
          </div>` : '';
      return `<article class="ms-doc-card" data-id="${r.id}">
        <div class="ms-doc-top">
          <span class="ms-doc-no">${r.doc_no || '—'}</span>
          <span class="ms-doc-st ${stCls}">${st}</span>
        </div>
        <div class="ms-doc-mid">
          <span class="ms-doc-partner">${r.partner_name || '—'}</span>
          <span class="ms-doc-amt">${money(r.total_amt)}</span>
        </div>
        <div class="ms-doc-sub">${r.doc_date || ''} · ${r.doc_type_name || r.doc_type || ''}${r.warehouse ? ' · ' + r.warehouse : ''}</div>
        ${approveBtns}
      </article>`;
    }).join('');
    box.onclick = async (e) => {
      const actBtn = e.target.closest('[data-act]');
      if (actBtn) {
        e.stopPropagation();
        const id = Number(actBtn.dataset.id);
        if (actBtn.dataset.act === 'pass') await mobileApproveDoc(id, actBtn);
        else await mobileRejectDoc(id, actBtn);
        return;
      }
      const card = e.target.closest('.ms-doc-card');
      if (!card) return;
      openDocDetail(Number(card.dataset.id)).catch((err) => toast(err.message || '打开失败', 'err'));
    };
  }

  function renderMobileStockCards(rows) {
    const box = $('msStockCards');
    const wrap = document.querySelector('.ms-stock-table-wrap');
    if (!box) return;
    if (!usePhoneShell()) {
      box.hidden = true;
      if (wrap) wrap.classList.remove('ms-hide-table');
      return;
    }
    box.hidden = false;
    if (wrap) wrap.classList.add('ms-hide-table');
    const list = rows || [];
    if (!list.length) {
      box.innerHTML = '<div class="ms-empty-card">暂无库存</div>';
      return;
    }
    box.innerHTML = list.slice(0, 200).map((r) => {
      const qty = Number(r.stock_qty != null ? r.stock_qty : r.qty || 0);
      const avail = r.available_qty != null ? Number(r.available_qty) : qty;
      const low = avail <= 0;
      const neg = qty < -0.0001;
      const tone = neg ? 'neg' : (low ? 'low' : '');
      const name = String(r.name || r.sku || '—');
      return `<article class="ms-stock-card ${tone}" data-sku="${(r.sku || '').replace(/"/g, '&quot;')}" data-wh="${(r.warehouse || '').replace(/"/g, '&quot;')}">
        <div class="ms-stock-main">
          <div class="ms-stock-name">${name}</div>
          <div class="ms-stock-meta">${r.sku || ''} · ${r.warehouse || '默认仓'}</div>
        </div>
        <div class="ms-stock-qty ${tone}">${qty.toLocaleString('zh-CN')}<small>${r.unit || ''}</small></div>
        <div class="ms-stock-swipe">
          <button type="button" data-sw="in">入库</button>
          <button type="button" data-sw="out">出库</button>
          <button type="button" data-sw="chk">盘点</button>
        </div>
      </article>`;
    }).join('');
    box.onclick = (e) => {
      const sw = e.target.closest('[data-sw]');
      const card = e.target.closest('.ms-stock-card');
      if (!card) return;
      if (sw) {
        e.stopPropagation();
        const map = { in: 'inbound', out: 'outbound', chk: 'stock_check' };
        const dtype = map[sw.dataset.sw] || 'inbound';
        openItem({ id: dtype, title: dtype === 'inbound' ? '进货单' : dtype === 'outbound' ? '销售单' : '盘点单', status: 'live', can_new: true });
        return;
      }
      viewStockDetail(card.dataset.sku, card.dataset.wh);
    };
    if ($('stockQ') && !box.dataset.focused) {
      box.dataset.focused = '1';
      setTimeout(() => { try { $('stockQ').focus(); } catch (_) {} }, 300);
    }
  }

  function paintMsWizardStep() {
    const body = $('msWizardBody');
    const steps = $('msWizardSteps');
    if (!body) return;
    const s = _msWizard.step;
    if (steps) steps.querySelectorAll('span').forEach((el) => el.classList.toggle('on', Number(el.dataset.s) === s));
    if ($('msWizardPrev')) $('msWizardPrev').hidden = s <= 1;
    if ($('msWizardNext')) $('msWizardNext').textContent = s >= 3 ? '去开单' : '下一步';
    if (s === 1) {
      body.innerHTML = '<input type="search" class="ms-wiz-input" id="msWizPartnerQ" placeholder="搜索客户名称 / 手机" autocomplete="off"/><div id="msWizPartnerList" class="ms-wiz-list">加载中…</div>';
      api('/api/erp/partners?kind=customer&limit=80').then((j) => {
        const list = $('msWizPartnerList');
        if (!list) return;
        const rows = (j.rows || []).slice(0, 80);
        const paint = (q) => {
          const ql = (q || '').trim().toLowerCase();
          const hit = ql ? rows.filter((p) => String(p.name || '').toLowerCase().includes(ql) || String(p.mobile || '').includes(ql)) : rows;
          list.innerHTML = hit.length ? hit.map((p) =>
            `<button type="button" class="ms-wiz-row${_msWizard.partner === p.name ? ' on' : ''}" data-n="${(p.name || '').replace(/"/g, '&quot;')}">${p.name || '—'}<small>${p.mobile || ''}</small></button>`
          ).join('') : '<div class="ms-empty-card">无匹配客户</div>';
        };
        paint('');
        const inp = $('msWizPartnerQ');
        if (inp) inp.oninput = () => paint(inp.value);
        list.onclick = (ev) => {
          const b = ev.target.closest('.ms-wiz-row');
          if (!b) return;
          _msWizard.partner = b.dataset.n || '';
          list.querySelectorAll('.ms-wiz-row').forEach((x) => x.classList.toggle('on', x === b));
        };
      }).catch(() => { if ($('msWizPartnerList')) $('msWizPartnerList').textContent = '加载失败'; });
      return;
    }
    if (s === 2) {
      body.innerHTML = '<input type="search" class="ms-wiz-input" id="msWizProdQ" placeholder="搜商品编码 / 名称" autocomplete="off"/><div id="msWizProdList" class="ms-wiz-list">加载中…</div>';
      api('/api/erp/products?limit=100').then((j) => {
        const list = $('msWizProdList');
        if (!list) return;
        const rows = (j.rows || []).slice(0, 100);
        const paint = (q) => {
          const ql = (q || '').trim().toLowerCase();
          const hit = ql ? rows.filter((p) => String(p.name || '').toLowerCase().includes(ql) || String(p.sku || '').toLowerCase().includes(ql)) : rows.slice(0, 40);
          list.innerHTML = hit.length ? hit.map((p) =>
            `<button type="button" class="ms-wiz-prod${(_msWizard.product && _msWizard.product.sku === p.sku) ? ' on' : ''}" data-sku="${(p.sku || '').replace(/"/g, '&quot;')}">
              <span class="ico">品</span>
              <span class="txt"><b>${p.name || p.sku}</b><small>${p.sku || ''} · ${money(p.price || p.trade_price || 0)}</small></span>
            </button>`
          ).join('') : '<div class="ms-empty-card">无匹配商品</div>';
        };
        paint('');
        const inp = $('msWizProdQ');
        if (inp) inp.oninput = () => paint(inp.value);
        list.onclick = (ev) => {
          const b = ev.target.closest('.ms-wiz-prod');
          if (!b) return;
          const sku = b.dataset.sku;
          _msWizard.product = rows.find((x) => x.sku === sku) || { sku, name: sku };
          list.querySelectorAll('.ms-wiz-prod').forEach((x) => x.classList.toggle('on', x === b));
        };
      }).catch(() => { if ($('msWizProdList')) $('msWizProdList').textContent = '加载失败'; });
      return;
    }
    const p = _msWizard.product || {};
    body.innerHTML = `<div class="ms-wiz-confirm">
      <p><span>客户</span><strong>${_msWizard.partner || '未选'}</strong></p>
      <p><span>商品</span><strong>${p.name || p.sku || '未选'}</strong></p>
      <p><span>数量</span><input type="number" id="msWizQty" min="1" step="1" value="${_msWizard.qty || 1}" class="ms-wiz-input"/></p>
      <p class="hint">确认后进入标准开单页，可继续加行、改价。</p>
    </div>`;
    const qinp = $('msWizQty');
    if (qinp) qinp.onchange = () => { _msWizard.qty = Math.max(1, Number(qinp.value) || 1); };
  }

  function openMsWizard(dtype) {
    dtype = dtype || 'so';
    _msWizard = { step: 1, dtype, partner: '', product: null, qty: 1 };
    const w = $('msWizard');
    if (!w) {
      openItem({ id: 'so', title: '销售订单', status: 'live', can_new: true });
      return;
    }
    if ($('msWizardTitle')) $('msWizardTitle').textContent = dtype === 'so' ? '开销售单' : '开单';
    w.hidden = false;
    w.setAttribute('aria-hidden', 'false');
    paintMsWizardStep();
  }

  function closeMsWizard() {
    const w = $('msWizard');
    if (!w) return;
    w.hidden = true;
    w.setAttribute('aria-hidden', 'true');
  }

  async function finishMsWizard() {
    if (_msWizard.step === 1 && !_msWizard.partner) { toast('请选择客户', 'err'); return; }
    if (_msWizard.step === 2 && !_msWizard.product) { toast('请选择商品', 'err'); return; }
    if (_msWizard.step < 3) { _msWizard.step += 1; paintMsWizardStep(); return; }
    const qinp = $('msWizQty');
    if (qinp) _msWizard.qty = Math.max(1, Number(qinp.value) || 1);
    closeMsWizard();
    const dtype = _msWizard.dtype || 'so';
    docsType = dtype;
    await openNewDoc(dtype);
    if ($('dnPartner')) $('dnPartner').value = _msWizard.partner || '';
    if (_msWizard.product && typeof addDnLineFromProduct === 'function') {
      try { addDnLineFromProduct(_msWizard.product, _msWizard.qty); } catch (_) { /* ponytail */ }
    } else if (_msWizard.product && $('dnLines') && $('dnLines').querySelector('tbody')) {
      try { $('dnPartner').dispatchEvent(new Event('change')); } catch (_) { /* ignore */ }
    }
    toast('已带入客户与商品，请核对后保存');
  }

  function openSuperAppTile(app) {
    if (!app) return;
    if (app.status && app.status !== 'live') {
      toast((app.title || '该应用') + '即将上线', 'ok');
      return;
    }
    const kind = app.route_kind || 'soon';
    if (kind === 'erp_home') {
      switchMobileTab('home', true);
      ensureTab('home', '我的工作台');
      showTab('home');
      return;
    }
    if (kind === 'messages') {
      if ($('tbMsgLive')) $('tbMsgLive').click();
      else if ($('btnMsgCenter') || $('msgCenterModal')) {
        try { $('msgCenterModal').hidden = false; } catch (_) { /* ignore */ }
      }
      return;
    }
    if (kind === 'nav') {
      switchMobileTab('home', true);
      const n = (menu || []).find((x) => x.id === app.route) || { id: app.route, title: app.title };
      onNav(n);
      return;
    }
    if (kind === 'path' && app.route) {
      // 同 SSO：壳内路径；原生 WebView 同源即可
      window.location.href = String(app.route);
      return;
    }
    if (kind === 'smart') {
      openSmartModule({
        module: app.route || app.id,
        title: app.title || app.id,
        id: 'smart_' + (app.route || app.id),
        blurb: app.blurb || '',
      });
      return;
    }
    toast((app.title || '应用') + '即将上线');
  }

  let _superAppsCache = null;
  async function loadSuperAppsPortal() {
    if (!usePhoneShell()) return;
    const grid = $('msAppsGrid');
    if (!grid) return;
    try {
      const j = await api('/api/home');
      if (!j || !j.ok) return;
      _superAppsCache = j.apps || [];
      renderSuperAppsPortal(_superAppsCache);
    } catch (_) {
      /* 离线/未登录时保持空 */
    }
  }

  function renderSuperAppsPortal(apps) {
    const grid = $('msAppsGrid');
    const zone = $('msAppsZone');
    if (!grid) return;
    const list = Array.isArray(apps) ? apps : [];
    if (!list.length) {
      if (zone) zone.hidden = true;
      return;
    }
    if (zone) zone.hidden = false;
    grid.innerHTML = list.map((a) => {
      const soon = a.status && a.status !== 'live';
      return `<button type="button" class="ms-app-tile${soon ? ' soon' : ''}" data-app="${a.id}">
        <span class="ico" style="background:${a.color || '#3b78e7'}">${a.icon || '▣'}</span>
        <span class="lbl">${a.title || a.id}</span>
        ${soon ? '<span class="tag">即将</span>' : ''}
      </button>`;
    }).join('');
    grid.onclick = (e) => {
      const b = e.target.closest('[data-app]');
      if (!b) return;
      const app = list.find((x) => x.id === b.dataset.app);
      openSuperAppTile(app);
    };
  }

  function wireMsQuickGrid(grid) {
    if (!grid) return;
    const actions = getMsQuickActions();
    grid.innerHTML = actions.map((a) =>
      `<button type="button" class="ms-action-btn" data-act="${a.lbl}">
        <span class="ico" style="background:${a.color}">${a.icon}</span>
        <span class="lbl">${a.lbl}</span>
      </button>`
    ).join('');
    grid.onclick = (e) => {
      const btn = e.target.closest('.ms-action-btn');
      if (!btn) return;
      const act = actions.find((a) => a.lbl === btn.dataset.act);
      if (act) act.fn();
    };
    if (!grid.dataset.longpress) {
      grid.dataset.longpress = '1';
      let tmr = null;
      grid.addEventListener('touchstart', (ev) => {
        const btn = ev.target.closest('.ms-action-btn');
        if (!btn) return;
        tmr = setTimeout(() => {
          const order = actions.map((a) => a.lbl);
          const pick = prompt('自定义快捷入口顺序（逗号分隔）\n' + order.join('、'), order.join(','));
          if (pick == null) return;
          const labels = pick.split(/[,，、]/).map((x) => x.trim()).filter(Boolean);
          if (labels.length) { saveMsQuickOrder(labels); wireMsQuickGrid(grid); toast('快捷入口已更新'); }
        }, 650);
      }, { passive: true });
      grid.addEventListener('touchend', () => { if (tmr) clearTimeout(tmr); });
    }
  }

  function renderMobileShell() {
    if (!usePhoneShell()) return;
    renderMobileBizGrid();
    renderMobileMePanel();
    syncMobileMsgBadge();
    loadSuperAppsPortal();
  }

  function docCenterGroups() {
    // 任务清单：采购/销售/库存/资金 — 入口直接开单，不经悬浮窗
    return [
      {
        key: 'purchase', title: '采购类', hint: '采购业务相关单据', color: '#2563eb',
        items: [
          { id: 'inbound', title: '进货单', icon: '进', can_new: true },
          { id: 'purchase_return', title: '采购退货单', icon: '退', can_new: true },
          { id: 'po', title: '进货订单', icon: '订', can_new: true },
        ],
      },
      {
        key: 'sales', title: '销售类', hint: '销售业务相关单据', color: '#059669',
        items: [
          { id: 'outbound', title: '销售单', icon: '销', can_new: true },
          { id: 'sales_return', title: '销售退货单', icon: '退', can_new: true },
          { id: 'so', title: '销售订单', icon: '订', can_new: true },
        ],
      },
      {
        key: 'stock', title: '库存类', hint: '库存管理相关单据', color: '#d97706',
        items: [
          { id: 'stock_transfer', title: '调拨单', icon: '拨', can_new: true },
          { id: 'stock_check', title: '盘点单', icon: '盘', can_new: true },
          { id: 'stock_adjust', title: '库存调整单', icon: '调', can_new: true },
        ],
      },
      {
        key: 'fund', title: '资金类', hint: '资金往来相关单据', color: '#7c3aed',
        items: [
          { id: 'receipt', title: '收款单', icon: '收', can_new: true },
          { id: 'payment', title: '付款单', icon: '付', can_new: true },
          { id: 'other_expense', title: '费用单', icon: '费', can_new: true },
        ],
      },
    ];
  }

  function renderMobileBizGrid() {
    const grid = $('mobileBizGrid');
    const mq = $('mobileQuickGrid');
    if (!grid) return;
    grid.innerHTML = '';
    docCenterGroups().forEach((g) => {
      const sec = document.createElement('section');
      sec.className = 'ms-doc-group';
      sec.dataset.group = g.key;
      sec.innerHTML = `<header class="ms-doc-group-hd">
        <span class="ms-doc-group-dot" style="background:${g.color}"></span>
        <div><b>${g.title}</b><small>${g.hint}</small></div>
      </header>`;
      const list = document.createElement('div');
      list.className = 'ms-doc-rows';
      g.items.forEach((it) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'ms-doc-row';
        b.innerHTML = `<span class="ms-doc-ico" style="background:${g.color}">${it.icon || '▣'}</span>
          <span class="ms-doc-txt">${it.title}</span>
          <span class="ms-doc-arr">›</span>`;
        b.onclick = () => {
          switchMobileTab('home', true);
          openItem({ id: it.id, title: it.title, status: 'live', can_new: !!it.can_new });
        };
        list.appendChild(b);
      });
      sec.appendChild(list);
      grid.appendChild(sec);
    });
    if (mq) {
      mq.innerHTML = '';
      favoriteQuickItems().forEach((q) => {
        if (!q.live) return;
        if (q.need && !hasErpPerm(q.need)) return;
        const b = document.createElement('button');
        b.type = 'button';
        const sub = q.can_new ? `<span class="qi-sub">+新增</span>` : '';
        b.innerHTML = `<span class="qi ${q.c || 'c1'}">▣</span><span class="qi-label">${q.title}${sub}</span>`;
        b.onclick = () => {
          switchMobileTab('home', true);
          openItem({ id: q.id, title: q.title, status: 'live', can_new: !!q.can_new });
        };
        mq.appendChild(b);
      });
    }
  }

  function renderMobileMePanel() {
    const nameEl = $('mobileMeName');
    const coEl = $('mobileMeCo');
    const menuEl = $('mobileMeMenu');
    if (nameEl) nameEl.textContent = user || '—';
    if (coEl) coEl.textContent = _companyLabel || '公司应用';
    if (!menuEl) return;
    const rows = [
      { t: '审核中心', fn: () => { switchMobileTab('home', true); ensureTab('home', '我的工作台'); showTab('home'); $('btnEnterAudit') && $('btnEnterAudit').click(); } },
      { t: 'AI 组织中枢', fn: () => { switchMobileTab('home', true); ensureTab('aiCenter', 'AI组织中枢'); showTab('aiCenter'); } },
      { t: '概况详情', fn: () => { switchMobileTab('home', true); onNav(menu.find((n) => n.id === 'overview') || { id: 'overview', title: '概况' }); } },
      { t: '系统设置', fn: () => { switchMobileTab('home', true); openSettingsHub('base', '基础设置'); } },
    ];
    menuEl.innerHTML = rows.map((r) =>
      `<button type="button" class="ms-menu-row" data-me="${r.t}"><span>${r.t}</span><span class="arr">›</span></button>`
    ).join('');
    menuEl.querySelectorAll('.ms-menu-row').forEach((btn, i) => {
      btn.onclick = () => rows[i].fn();
    });
  }

  function syncMobileMsgBadge() {
    const src = $('tbMsgBadge');
    const dst = $('mobileMsgBadge');
    if (!src || !dst) return;
    const n = parseInt(src.textContent || '0', 10) || 0;
    dst.hidden = src.hidden || n <= 0;
    dst.textContent = n > 99 ? '99+' : String(n);
  }

  function switchMobileTab(tab, silent) {
    mobileShellTab = tab || 'home';
    document.querySelectorAll('#mobileTabbar .mtab').forEach((el) => {
      el.classList.toggle('on', el.dataset.mtab === mobileShellTab);
    });
    const biz = $('panelMobileBiz');
    const me = $('panelMobileMe');
    if (mobileShellTab === 'msg') {
      if ($('tbMsgLive')) $('tbMsgLive').click();
      if (!silent) {
        document.querySelectorAll('#mobileTabbar .mtab').forEach((el) => {
          el.classList.toggle('on', el.dataset.mtab === 'home');
        });
        mobileShellTab = 'home';
      }
      return;
    }
    if (mobileShellTab === 'biz') {
      document.querySelectorAll('.panel').forEach((p) => p.classList.remove('on'));
      if (biz) { biz.hidden = false; biz.classList.add('on'); }
      if (me) { me.hidden = true; me.classList.remove('on'); }
      renderMobileBizGrid();
      setMobileTitle('业务单据');
      // 显示返回：回首页（替代侧栏悬浮）
      $('app').classList.add('mobile-detail');
      return;
    }
    if (mobileShellTab === 'me') {
      document.querySelectorAll('.panel').forEach((p) => p.classList.remove('on'));
      if (me) { me.hidden = false; me.classList.add('on'); }
      if (biz) { biz.hidden = true; biz.classList.remove('on'); }
      renderMobileMePanel();
      setMobileTitle('我的');
      $('app').classList.remove('mobile-detail');
      return;
    }
    // home
    if (biz) { biz.hidden = true; biz.classList.remove('on'); }
    if (me) { me.hidden = true; me.classList.remove('on'); }
    // silent=true：仅同步底栏「首页」态。勿强切内容面板回 home——
    // 手机软键盘/viewport resize 会触发 syncPhoneShell→此处，否则开单明细闪退回首页。
    const keepBizPanel = !!(activeTab && activeTab !== 'home' && activeTab !== 'favorites');
    if (!silent) {
      if (activeTab !== 'home') showTab('home');
      else {
        document.querySelectorAll('.panel').forEach((p) => {
          p.classList.toggle('on', p.dataset.key === 'home');
        });
      }
    } else if (!keepBizPanel) {
      document.querySelectorAll('.panel').forEach((p) => {
        p.classList.toggle('on', p.dataset.key === 'home');
      });
    }
    if (!silent || !keepBizPanel) setMobileTitle(appBrand());
    syncMobileChrome(activeTab || 'home');
  }

  function setMobileTitle(title) {
    const el = $('mobileTopTitle');
    if (el) el.textContent = title || appBrand();
  }

  function syncMobileChrome(tabKey) {
    if (!usePhoneShell()) return;
    syncMobileMsgBadge();
    const app = $('app');
    if (!app) return;
    const onHome = tabKey === 'home' && mobileShellTab === 'home';
    app.classList.toggle('mobile-detail', !onHome && mobileShellTab === 'home');
    if (!onHome && mobileShellTab === 'home') {
      const t = (openTabs.find((x) => x.key === tabKey) || {}).title || '详情';
      setMobileTitle(t);
    } else if (mobileShellTab === 'home') {
      setMobileTitle(appBrand());
    }
  }

  function mobileGoBack() {
    const fly = $('flyout');
    if (fly && fly.classList.contains('on')) {
      closeFlyout();
      return;
    }
    switchMobileTab('home');
    showTab('home');
  }

  function drawMobileTrend(points) {
    const svg = $('msTrendSvg');
    if (!svg) return;
    const vals = (points || []).slice(-7).map((p) => Number(p.amt != null ? p.amt : p.sales_amt || p.revenue || 0));
    const labels = (points || []).slice(-7).map((p) => p.ym || p.label || p.d || '');
    const w = 320, h = 88, pad = 8;
    if (!vals.length) {
      svg.innerHTML = '<text x="12" y="48" fill="#94a3b8" font-size="12">暂无走势</text>';
      if ($('msTrendFoot')) $('msTrendFoot').textContent = '同步数据后显示近7期走势';
      return;
    }
    const max = Math.max(...vals, 1);
    const barW = Math.max(12, (w - pad * 2) / vals.length - 6);
    svg.innerHTML = vals.map((v, i) => {
      const bh = Math.max(4, (v / max) * (h - 24));
      const x = pad + i * (barW + 6);
      const y = h - pad - bh;
      return `<rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="4" fill="#3b82f6" opacity="0.85"/>`;
    }).join('');
    if ($('msTrendFoot')) {
      $('msTrendFoot').textContent = (labels[0] || '') + ' → ' + (labels[labels.length - 1] || '') + ' · 点击查看明细';
    }
  }

  /** 旁路只读试探 /api/v1/*（无 HMAC 时不破页、不踢登录） */
  async function tryEssenceV1(path) {
    try {
      const res = await fetch(path, { headers: { Accept: 'application/json' } });
      if (!res.ok) return null;
      const j = await res.json().catch(() => null);
      if (!j || j.ok === false) return null;
      return j.data != null ? j.data : j;
    } catch (_) {
      return null;
    }
  }

  function setEssenceCard(step, val, sub) {
    document.querySelectorAll('[data-essence-val="' + step + '"]').forEach((el) => {
      el.textContent = val || '—';
    });
    document.querySelectorAll('[data-essence-sub="' + step + '"]').forEach((el) => {
      el.textContent = sub || '';
    });
  }

  function escEssence(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  let _essenceCache = {
    status: null,
    issues: null,
    plan: null,
    gaps: [],
    syncRunning: false,
    step3Unlocked: false,
    wired: false,
  };

  function setKillCardLocked(locked) {
    document.querySelectorAll('.essence-card[data-essence="kill-issue"]').forEach((el) => {
      el.classList.toggle('is-locked', !!locked);
      el.setAttribute('aria-disabled', locked ? 'true' : 'false');
    });
  }

  function renderFindDataActions(fd) {
    const running = !!(fd && fd.sync_running) || _essenceCache.syncRunning;
    const showGaps = !!(fd && fd.show_gaps_link);
    const pct = fd && fd.progress_pct != null ? Number(fd.progress_pct) : (running ? 35 : 0);
    document.querySelectorAll('[data-essence-actions="find-data"]').forEach((slot) => {
      let html = '';
      if (running) {
        html += '<button type="button" class="essence-mini-btn warn" disabled>同步中…</button>';
        html += '<span class="essence-progress" aria-hidden="true"><i style="width:' + Math.max(8, Math.min(100, pct)) + '%"></i></span>';
      } else {
        html += '<button type="button" class="essence-mini-btn" data-essence-act="sync-now">立即同步</button>';
        if (showGaps) {
          html += '<button type="button" class="essence-mini-btn ghost" data-essence-act="show-gaps">查看缺失明细</button>';
        }
      }
      slot.innerHTML = html;
    });
    document.querySelectorAll('.essence-card[data-essence="find-data"]').forEach((el) => {
      el.classList.toggle('is-syncing', running);
    });
  }

  async function loadEssenceStatus() {
    let st = null;
    try {
      st = await api('/api/erp/essence/status');
    } catch (_) {
      st = null;
    }
    if (!st || !st.ok) {
      // 降级：只用 sync_status
      try {
        const j = await api('/api/erp/gjp/sync_status');
        const sum = (j && j.summary) || {};
        st = {
          ok: true,
          find_data: {
            cover_pct: sum.cover_pct,
            last_sync: sum.latest_sync,
            sync_running: false,
            progress_pct: 0,
            show_gaps_link: sum.cover_pct != null && Number(sum.cover_pct) < 100,
            gaps: [],
          },
          find_dir: { top_title: '点开勾选问题', adopted_count: 0, total: 0, step3_unlocked: false },
          kill: { unlocked: false, lock_hint: '请先在「找方向」里点采纳，再来消灭问题' },
          writes_source_erp: false,
        };
      } catch (_) {
        st = {
          ok: true,
          find_data: { cover_pct: null, last_sync: null, sync_running: false, show_gaps_link: false },
          find_dir: { top_title: '暂无问题', adopted_count: 0, total: 0, step3_unlocked: false },
          kill: { unlocked: false },
          writes_source_erp: false,
        };
      }
    }
    _essenceCache.status = st;
    _essenceCache.gaps = (st.find_data && st.find_data.gaps) || [];
    _essenceCache.step3Unlocked = !!(st.find_dir && st.find_dir.step3_unlocked) || !!(st.kill && st.kill.unlocked);

    const fd = st.find_data || {};
    const cover = fd.cover_pct != null ? ('覆盖率 ' + fd.cover_pct + '%') : '找数据';
    let sub = '';
    if (fd.sync_running || _essenceCache.syncRunning) {
      sub = '正在从管家婆复制到泽众… ' + (fd.progress_pct || '') + (fd.progress_pct != null ? '%' : '');
    } else if (fd.session_expired) {
      sub = String(fd.session_hint || '同步登录已过期，请在电脑 Cursor 右侧浏览器重新登录后再同步').slice(0, 64);
    } else if (fd.last_error) {
      sub = '同步失败：' + String(fd.last_error).slice(0, 40);
    } else if (fd.last_sync) {
      sub = '上次同步：' + String(fd.last_sync).replace('T', ' ').slice(0, 16)
        + (fd.cover_pct != null && Number(fd.cover_pct) < 100 ? ' · 可看缺失明细' : '');
    } else {
      sub = '可手点立即同步 · 旁路只读';
    }
    setEssenceCard('find-data', cover, sub);
    document.querySelectorAll('.essence-card[data-essence="find-data"]').forEach((el) => {
      el.classList.toggle('is-session-bad', !!fd.session_expired);
      el.classList.toggle('is-sync-err', !!(fd.last_error && !fd.session_expired && !(fd.sync_running || _essenceCache.syncRunning)));
    });
    renderFindDataActions(fd);
    // 会话过期也刷移动端条幅（不静默）
    if (fd.session_expired) {
      try { refreshSyncHealthBanner(); } catch (_) { /* ignore */ }
    }

    const dir = st.find_dir || {};
    const adopted = Number(dir.adopted_count || 0);
    const total = Number(dir.total || 0);
    const dirVal = adopted > 0
      ? ('已采纳 ' + adopted + (total ? (' / 共 ' + total) : ''))
      : String(dir.top_title || '今天最严重一项').slice(0, 56);
    const dirSub = adopted > 0
      ? '待你勾选 · 可进消灭问题'
      : '待你勾选 · 不可跳过';
    setEssenceCard('find-dir', dirVal, dirSub);

    const kill = st.kill || {};
    const unlocked = !!_essenceCache.step3Unlocked;
    setKillCardLocked(!unlocked);
    if (!unlocked) {
      setEssenceCard('kill-issue', '先勾选问题', kill.lock_hint || '请先在「找方向」里点采纳，再来消灭问题');
    } else if (kill.plan) {
      const p = kill.plan;
      setEssenceCard(
        'kill-issue',
        String(p.status_label || p.status || '待批准').slice(0, 40),
        (p.progress_pct != null ? (p.progress_pct + '% · ') : '') + '只写泽众 · 不写原 ERP'
      );
    } else {
      setEssenceCard('kill-issue', '方案待批准', '点开只读方案 · 人批准后才执行');
    }
    return st;
  }

  async function refreshEssenceLoop() {
    // 接口慢时也不要永远停在「加载中…」
    const timed = new Promise((resolve) => setTimeout(() => resolve('timeout'), 6000));
    const raced = await Promise.race([
      loadEssenceStatus().then(() => 'ok').catch(() => 'err'),
      timed,
    ]);
    if (raced === 'timeout') {
      const stuck = [...document.querySelectorAll('[data-essence-val]')].some(
        (el) => /加载中/.test(el.textContent || '')
      );
      if (stuck) {
        setEssenceCard('find-data', '找数据', '水位稍慢，点卡可重试');
        setEssenceCard('find-dir', '找方向', '点开勾选问题');
        setEssenceCard('kill-issue', '先勾选问题', '请先在「找方向」里点采纳，再来消灭问题');
        setKillCardLocked(true);
        renderFindDataActions({ sync_running: false, show_gaps_link: false });
      }
      // 后台继续完成，成功后覆盖占位
      loadEssenceStatus().then(() => wireEssenceLoopClicks()).catch(() => {});
    }
    wireEssenceLoopClicks();
  }

  function openEssenceGapsPanel() {
    const gaps = _essenceCache.gaps || [];
    const existing = document.getElementById('essenceGapsMask');
    if (existing) existing.remove();
    const mask = document.createElement('div');
    mask.id = 'essenceGapsMask';
    mask.className = 'essence-mask';
    let rows = gaps.length
      ? gaps.map((g) =>
        '<div class="essence-issue-row"><div><div class="t">' + escEssence(g.label || g.kind) +
        '</div><div class="s">缺明细 ' + escEssence(g.empty) + ' / 共 ' + escEssence(g.total) +
        ' · 覆盖 ' + escEssence(g.cover_pct) + '%</div></div></div>'
      ).join('')
      : '<p style="color:#64748b;font-size:0.85rem">暂无缺口明细，可打开「单据同步穿透」查看。</p>';
    mask.innerHTML =
      '<div class="essence-dialog" role="dialog" aria-modal="true">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">' +
      '<h3>覆盖还没到 100%，缺了啥</h3>' +
      '<button type="button" class="essence-mini-btn ghost" id="essenceGapsClose">×</button></div>' +
      '<p style="margin:8px 0 4px;font-size:0.78rem;color:#64748b">只读清单 · 旁路复制进泽众 · <strong style="color:#b45309">不写原 ERP</strong></p>' +
      rows +
      '<button type="button" class="btn-ghost" id="essenceGapsMore" style="width:100%;margin-top:12px">打开同步穿透</button>' +
      '</div>';
    document.body.appendChild(mask);
    const close = () => mask.remove();
    mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
    const c = mask.querySelector('#essenceGapsClose');
    if (c) c.onclick = close;
    const more = mask.querySelector('#essenceGapsMore');
    if (more) more.onclick = () => { close(); if (typeof showGjpSyncStatus === 'function') showGjpSyncStatus(); };
  }

  async function copyEssenceText(text) {
    const t = String(text || '');
    if (!t) { toast('无可复制内容', 'err'); return false; }
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(t);
      } else {
        const ta = document.createElement('textarea');
        ta.value = t;
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      toast('已复制催款话术（未发送 · 未写原 ERP）', 'ok');
      return true;
    } catch (e) {
      toast('复制失败，请手动全选', 'err');
      return false;
    }
  }

  async function openEssenceIssueEvidence(issueId) {
    const iid = String(issueId || '').trim();
    if (!iid) return;
    const existing = document.getElementById('essenceEvidenceMask');
    if (existing) existing.remove();
    const mask = document.createElement('div');
    mask.id = 'essenceEvidenceMask';
    mask.className = 'essence-mask';
    mask.innerHTML =
      '<div class="essence-dialog" role="dialog" aria-modal="true" style="max-width:640px">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">' +
      '<h3>问题证据链</h3>' +
      '<button type="button" class="essence-mini-btn ghost" id="essenceEvClose">×</button></div>' +
      '<div id="essenceEvBody"><p style="color:#64748b;font-size:0.85rem">加载中…</p></div>' +
      '<p class="essence-redline">只读复制库 · <strong>不写原 ERP</strong></p></div>';
    document.body.appendChild(mask);
    const close = () => mask.remove();
    mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
    mask.querySelector('#essenceEvClose').onclick = close;
    const body = mask.querySelector('#essenceEvBody');
    let j = null;
    try {
      j = await api('/api/erp/essence/issue-evidence?issue_id=' + encodeURIComponent(iid));
    } catch (e) {
      body.innerHTML = '<p style="color:#b91c1c">加载失败：' + escEssence((e && e.message) || '网络异常') + '</p>';
      return;
    }
    if (!j || !j.ok) {
      body.innerHTML = '<p style="color:#b91c1c">' + escEssence((j && j.error) || '证据不可用') + '</p>';
      return;
    }
    const kind = j.detail_kind || '';
    let html = '<div class="t" style="font-weight:700;margin-bottom:4px">' + escEssence(j.title || '') + '</div>' +
      '<div class="s" style="color:#64748b;margin-bottom:10px">' + escEssence(j.summary || '') + '</div>';
    if (kind === 'kitting_shortage') {
      const d = j.detail || {};
      const items = d.items || [];
      html += '<div style="font-size:0.82rem;margin-bottom:8px">缺料货号 <strong>' +
        escEssence(d.total_short_skus != null ? d.total_short_skus : items.length) +
        '</strong> · ' + escEssence(d.note || '订单用量 vs 库存') + '</div>';
      if (!items.length) {
        html += '<p style="color:#64748b">暂无缺料明细</p>';
      } else {
        html += items.map((it) => {
          const orders = (it.orders || []).map((o) =>
            '<div style="font-size:0.78rem;padding:4px 0;border-bottom:1px solid #f1f5f9">' +
            '<strong>' + escEssence(o.doc_no) + '</strong> · ' + escEssence(o.partner_name || '') +
            ' · 剩 ' + escEssence(o.remain_qty) + ' / 订 ' + escEssence(o.order_qty) +
            ' · 已转 ' + escEssence(o.shipped_qty) + '</div>'
          ).join('') || '<div style="font-size:0.78rem;color:#64748b">单号：' +
            escEssence((it.doc_nos || []).join('、')) + '</div>';
          return '<div class="essence-issue-row" style="display:block;margin-bottom:8px">' +
            '<div class="t">' + escEssence(it.product_name || it.sku) +
            ' <span style="color:#b91c1c">缺 ' + escEssence(it.short_qty) + '</span></div>' +
            '<div class="s">订单剩 ' + escEssence(it.need_qty) + ' · 库存 ' + escEssence(it.on_hand) +
            ' · 卡住 ' + escEssence(it.order_n) + ' 张单</div>' + orders + '</div>';
        }).join('');
      }
    } else if (kind === 'ar_collection') {
      const d = j.detail || {};
      const items = d.items || [];
      html += '<div style="font-size:0.82rem;margin-bottom:8px">超期 <strong style="color:#b91c1c">' +
        escEssence(d.overdue_partners != null ? d.overdue_partners : items.length) + ' 家</strong> · 合计约 <strong style="color:#b91c1c">' +
        escEssence(typeof money === 'function' ? money(d.overdue_amt_sum) : d.overdue_amt_sum) +
        '</strong> · 按紧急度降序</div>';
      if (!items.length) {
        html += '<p style="color:#64748b">暂无超期客户</p>';
      } else {
        html += items.slice(0, 40).map((it, idx) =>
          '<div class="essence-issue-row" style="align-items:flex-start;margin-bottom:8px" data-script-idx="' + idx + '">' +
          '<div style="flex:1;min-width:0"><div class="t">' + escEssence(it.name) + '</div>' +
          '<div class="s">超期 ' + escEssence(it.age_days) + ' 天 · 欠 ' +
          escEssence(typeof money === 'function' ? money(it.overdue_amt) : it.overdue_amt) +
          ' · 紧急度 ' + escEssence(it.urgency) + '</div></div>' +
          '<button type="button" class="essence-mini-btn" data-copy-script="' + idx + '">复制话术</button></div>'
        ).join('');
      }
      mask._arScripts = items.map((it) => it.script || '');
    } else if (kind === 'delivery_risk') {
      const d = j.detail || {};
      const items = d.items || [];
      html += '<div style="font-size:0.82rem;margin-bottom:8px;color:#b45309"><strong>风险提醒，非自动排产</strong> · 已逾期 '
        + escEssence(d.overdue_n != null ? d.overdue_n : '—') + ' · 三日到期 '
        + escEssence(d.due_soon_n != null ? d.due_soon_n : '—') + '</div>';
      if (!items.length) {
        html += '<p style="color:#64748b">暂无交期风险单（需复制库有交货日期）</p>';
      } else {
        html += items.slice(0, 40).map((it) => {
          const tone = it.risk === 'overdue' ? '#b91c1c' : '#b45309';
          return '<div class="essence-issue-row" style="display:block;margin-bottom:8px">' +
            '<div class="t">' + escEssence(it.type_label || '') + ' <strong>' + escEssence(it.doc_no) + '</strong>' +
            ' <span style="color:' + tone + '">' + escEssence(it.risk_label || it.risk || '') + '</span></div>' +
            '<div class="s">交期 ' + escEssence(it.delivery_date) + ' · ' +
            escEssence(it.partner_name || '未填往来') +
            (it.days_left != null ? (' · 距今天数 ' + escEssence(it.days_left)) : '') +
            '</div></div>';
        }).join('');
      }
    } else {
      html += '<pre style="white-space:pre-wrap;font-size:0.78rem;background:#f8fafc;padding:8px;border-radius:8px">' +
        escEssence(JSON.stringify(j.evidence || {}, null, 2)) + '</pre>';
    }
    body.innerHTML = html;
    body.onclick = async (e) => {
      const b = e.target.closest('[data-copy-script]');
      if (!b) return;
      const idx = Number(b.getAttribute('data-copy-script'));
      const scripts = mask._arScripts || [];
      await copyEssenceText(scripts[idx] || '');
    };
  }

  async function openEssenceIssueChoice() {
    const existing = document.getElementById('essenceChoiceMask');
    if (existing) existing.remove();
    const mask = document.createElement('div');
    mask.id = 'essenceChoiceMask';
    mask.className = 'essence-mask';
    mask.innerHTML =
      '<div class="essence-dialog" role="dialog" aria-modal="true">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">' +
      '<h3>找方向 · 逐条勾选</h3>' +
      '<button type="button" class="essence-mini-btn ghost" id="essenceChoiceClose">×</button></div>' +
      '<p id="essenceChoiceHint" style="margin:8px 0;font-size:0.78rem;color:#64748b">加载问题清单…</p>' +
      '<div id="essenceIssueList"></div>' +
      '<p id="essenceAdoptCount" style="margin:10px 0 0;font-size:0.8rem;font-weight:600"></p>' +
      '<button type="button" class="btn-red" id="essenceGoKill" style="width:100%;margin-top:10px" disabled>进入消灭问题</button>' +
      '<p class="essence-redline">选择只记泽众侧 · <strong>不写原 ERP</strong></p></div>';
    document.body.appendChild(mask);
    const close = () => mask.remove();
    mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
    mask.querySelector('#essenceChoiceClose').onclick = close;

    async function reloadList() {
      let j = null;
      let loadErr = '';
      try { j = await api('/api/erp/essence/issues'); } catch (e) {
        j = null;
        loadErr = (e && e.message) ? String(e.message) : '网络异常';
      }
      const list = mask.querySelector('#essenceIssueList');
      const hint = mask.querySelector('#essenceChoiceHint');
      const cnt = mask.querySelector('#essenceAdoptCount');
      const go = mask.querySelector('#essenceGoKill');
      if (!j || !j.ok) {
        const why = (j && j.error) ? String(j.error) : (loadErr || '接口失败');
        hint.textContent = '问题清单加载失败：' + why + '（可点下方重试）';
        hint.style.color = '#b45309';
        list.innerHTML = '<button type="button" class="btn-ghost" id="essenceIssuesRetry" style="width:100%;margin-top:8px">重新加载问题清单</button>';
        const retry = list.querySelector('#essenceIssuesRetry');
        if (retry) retry.onclick = () => { reloadList(); };
        return;
      }
      _essenceCache.issues = j;
      _essenceCache.step3Unlocked = !!j.step3_unlocked;
      setKillCardLocked(!_essenceCache.step3Unlocked);
      if (j.data_incomplete_hint) {
        hint.textContent = '数据未齐，结论仅供参考 · 仍可勾选';
        hint.style.color = '#b45309';
      } else {
        hint.textContent = '每条点「采纳」或「忽略」；至少采纳 1 条才能消灭问题';
        hint.style.color = '#64748b';
      }
      const items = j.items || [];
      list.innerHTML = items.map((it, idx) => {
        const d = it.disposition;
        const cls = d === 'adopt' ? ' is-adopted' : (d === 'ignore' ? ' is-ignored' : '');
        const n = it.priority != null ? it.priority : (idx + 1);
        return '<div class="essence-issue-row' + cls + '" data-issue-id="' + escEssence(it.issue_id) + '">' +
          '<div class="essence-issue-main" data-ev-open="1" role="button" tabindex="0" title="点开证据链">' +
          '<div class="t">' + escEssence(n) + '. ' + escEssence(it.title) + '</div>' +
          '<div class="s">紧急度 ' + escEssence(it.urgency) + ' · ' + escEssence(it.summary || it.boss_hint || '') + '</div>' +
          '<div class="s" style="color:#0369a1">点开看证据 · 单号/交期/缺口/催款话术</div></div>' +
          '<div class="ops">' +
          '<button type="button" class="ghost" data-act="evidence">证据</button>' +
          '<button type="button" class="adopt" data-act="adopt"' + (d === 'adopt' ? ' disabled' : '') + '>' + (d === 'adopt' ? '已采纳' : '采纳') + '</button>' +
          '<button type="button" class="ignore" data-act="ignore"' + (d === 'ignore' ? ' disabled' : '') + '>' + (d === 'ignore' ? '已忽略' : '忽略') + '</button>' +
          '</div></div>';
      }).join('') || '<p style="color:#64748b;font-size:0.85rem">暂无问题点</p>';
      cnt.textContent = '已采纳 ' + (j.adopted_count || 0) + ' · 忽略 ' + (j.ignored_count || 0) + ' · 未决 ' + (j.pending_count || 0);
      go.disabled = !(j.step3_unlocked);
      go.textContent = j.step3_unlocked ? '进入消灭问题' : '请先至少采纳一条';

      // 同步卡面
      const adopted = Number(j.adopted_count || 0);
      const total = Number(j.count || 0);
      setEssenceCard(
        'find-dir',
        adopted > 0 ? ('已采纳 ' + adopted + ' / 共 ' + total) : String((items[0] && items[0].title) || '暂无问题').slice(0, 56),
        adopted > 0 ? '待你勾选 · 可进消灭问题' : '待你勾选 · 不可跳过'
      );
      if (j.step3_unlocked) {
        setEssenceCard('kill-issue', '方案待批准', '点开只读方案 · 人批准后才执行');
      } else {
        setEssenceCard('kill-issue', '先勾选问题', '请先在「找方向」里点采纳，再来消灭问题');
      }
    }

    const list = mask.querySelector('#essenceIssueList');
    list.onclick = async (e) => {
      const evOpen = e.target.closest('[data-ev-open]');
      const btn = e.target.closest('button[data-act]');
      const row = (btn && btn.closest('[data-issue-id]')) || (evOpen && evOpen.closest('[data-issue-id]'));
      if (!row) return;
      const issueId = row.getAttribute('data-issue-id');
      if (evOpen && (!btn || btn.getAttribute('data-act') === 'evidence')) {
        openEssenceIssueEvidence(issueId);
        return;
      }
      if (!btn) return;
      const action = btn.getAttribute('data-act');
      if (action === 'evidence') {
        openEssenceIssueEvidence(issueId);
        return;
      }
      btn.disabled = true;
      try {
        const r = await api('/api/erp/essence/disposition', {
          method: 'POST',
          body: JSON.stringify({ issue_id: issueId, action: action }),
        });
        if (!r || !r.ok) throw new Error((r && r.error) || '操作失败');
        toast(action === 'adopt' ? '已采纳（泽众侧）' : '已忽略（本轮不进消灭问题）', 'ok');
        await reloadList();
      } catch (err) {
        toast(err.message || '操作失败', 'err');
        btn.disabled = false;
      }
    };
    mask.querySelector('#essenceGoKill').onclick = () => {
      if (!_essenceCache.step3Unlocked) {
        toast('请先至少采纳一条问题', 'err');
        return;
      }
      close();
      openEssenceKillPanel();
    };
    await reloadList();
  }

  async function renderEssenceOplog(container) {
    if (!container) return;
    let j = null;
    try { j = await api('/api/erp/essence/oplog?limit=30'); } catch (_) { j = null; }
    const items = (j && j.items) || [];
    const exportText = (j && j.export_text) || '';
    container.innerHTML = '<div class="essence-log"><h4>操作记录</h4>' +
      (items.length
        ? items.map((r) =>
          '<div class="essence-log-item"><b>' + escEssence(r.at) + '</b> · 第' + escEssence(r.step) + '步 · ' +
          escEssence(r.action) + ' · ' + escEssence(r.result) +
          ' <span style="color:#94a3b8">· 不写原 ERP</span></div>'
        ).join('')
        : '<div class="essence-log-item">暂无操作记录</div>') +
      (exportText
        ? '<button type="button" class="essence-mini-btn ghost" id="essenceExportOplog" style="margin-top:8px;width:100%">导出日志给客户看红线</button>'
        : '') +
      '</div>';
    const exp = container.querySelector('#essenceExportOplog');
    if (exp && exportText) {
      exp.onclick = async () => {
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(exportText);
            toast('已复制操作日志（全程不写原 ERP）', 'ok');
          } else {
            toast('请长按选中日志文本复制', 'err');
          }
        } catch (_) {
          toast('复制失败，请手动选中文本', 'err');
        }
      };
    }
  }

  async function openEssenceKillPanel() {
    if (!_essenceCache.step3Unlocked) {
      toast('请先在「找方向」里点采纳，再来消灭问题', 'err');
      return;
    }
    const existing = document.getElementById('essenceKillMask');
    if (existing) existing.remove();
    const mask = document.createElement('div');
    mask.id = 'essenceKillMask';
    mask.className = 'essence-mask';
    mask.innerHTML =
      '<div class="essence-dialog" role="dialog" aria-modal="true">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">' +
      '<h3>消灭问题 · 人审闸门</h3>' +
      '<button type="button" class="essence-mini-btn ghost" id="essenceKillClose">×</button></div>' +
      '<div id="essenceKillBody"><p style="color:#64748b;font-size:0.85rem">加载方案…</p></div>' +
      '<div id="essenceKillLog"></div></div>';
    document.body.appendChild(mask);
    const close = () => mask.remove();
    mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
    mask.querySelector('#essenceKillClose').onclick = close;
    const body = mask.querySelector('#essenceKillBody');

    async function paint() {
      let j = null;
      try { j = await api('/api/erp/essence/plan'); } catch (_) { j = null; }
      if (!j || !j.ok) {
        body.innerHTML = '<p style="color:#b91c1c">' + escEssence((j && j.error) || '无法加载方案') + '</p>' +
          '<button type="button" class="btn-ghost" id="essenceKillBack" style="width:100%;margin-top:12px">回找方向</button>';
        const back = body.querySelector('#essenceKillBack');
        if (back) back.onclick = () => { close(); openEssenceIssueChoice(); };
        return;
      }
      const plan = j.plan || {};
      _essenceCache.plan = plan;
      const steps = plan.steps || [];
      const readonly = plan.status === 'draft' || j.readonly_before_approve;
      const pct = Number(plan.progress_pct || 0);
      let html = '<p style="margin:10px 0 4px;font-size:0.9rem;font-weight:700">' +
        escEssence(plan.status_label || plan.status) + '</p>';
      html += '<div class="essence-bar" aria-hidden="true"><i style="width:' + Math.max(0, Math.min(100, pct)) + '%"></i></div>';
      html += '<p style="margin:0 0 8px;font-size:0.75rem;color:#64748b">进度 ' + pct + '% · 已纳入 ' +
        escEssence((plan.issue_ids || []).length) + ' 条已采纳问题</p>';
      if (readonly) {
        html += '<p style="margin:0 0 8px;font-size:0.8rem;color:#334155">批准前只读方案如下，点「批准执行」后才动手。</p>';
      }
      html += steps.map((s) =>
        '<div class="essence-plan-step"><div class="n">' + escEssence(s.seq) + '</div><div>' +
        '<div>' + escEssence(s.title) + '</div>' +
        '<div class="meta">负责人：' + escEssence(s.owner) + ' · 完成：' + escEssence(s.done_when) +
        (s.status ? (' · ' + escEssence(s.status)) : '') + '</div></div></div>'
      ).join('');
      html += '<p class="essence-redline">红线：只写泽众任务/通知/清单 · <strong>不写原 ERP</strong></p>';
      if (plan.status === 'draft') {
        html += '<div style="display:flex;gap:8px;margin-top:14px">' +
          '<button type="button" class="btn-red" id="essenceApprove" style="flex:1">批准执行</button>' +
          '<button type="button" class="btn-ghost" id="essenceReject" style="flex:1">驳回</button></div>';
      } else if (plan.status === 'cancelled') {
        html += '<p style="margin-top:12px;color:#b45309;font-size:0.85rem">已驳回。可回找方向改勾选。</p>' +
          '<button type="button" class="btn-ghost" id="essenceKillBack2" style="width:100%;margin-top:10px">回找方向</button>';
      } else if (plan.status === 'resolved' || plan.status === 'landed') {
        html += '<p style="margin-top:12px;color:#166534;font-size:0.85rem">已结案（仅泽众侧）。</p>' +
          '<button type="button" class="btn-ghost" id="essenceKillOk" style="width:100%;margin-top:10px">知道了</button>';
      } else {
        html += '<div style="display:flex;gap:8px;margin-top:14px">' +
          '<button type="button" class="btn-red" id="essenceResolve" style="flex:1">确认结案</button>' +
          '<button type="button" class="btn-ghost" id="essenceKillOk" style="flex:1">知道了</button></div>';
      }
      body.innerHTML = html;

      const ap = body.querySelector('#essenceApprove');
      const rj = body.querySelector('#essenceReject');
      const rs = body.querySelector('#essenceResolve');
      const ok = body.querySelector('#essenceKillOk');
      const back2 = body.querySelector('#essenceKillBack2');
      if (ap) ap.onclick = async () => {
        ap.disabled = true; ap.textContent = '执行中…';
        try {
          const r = await api('/api/erp/essence/approve', { method: 'POST', body: '{}' });
          if (!r || !r.ok) throw new Error((r && r.error) || '批准失败');
          toast('已批准并在泽众侧执行', 'ok');
          await paint();
          await refreshEssenceLoop();
        } catch (err) {
          toast(err.message || '批准失败', 'err');
          ap.disabled = false; ap.textContent = '批准执行';
        }
      };
      if (rj) rj.onclick = async () => {
        rj.disabled = true;
        try {
          const r = await api('/api/erp/essence/reject', { method: 'POST', body: '{}' });
          if (!r || !r.ok) throw new Error((r && r.error) || '驳回失败');
          toast('已驳回，未执行改造', 'ok');
          await paint();
          await refreshEssenceLoop();
        } catch (err) {
          toast(err.message || '驳回失败', 'err');
          rj.disabled = false;
        }
      };
      if (rs) rs.onclick = async () => {
        rs.disabled = true; rs.textContent = '结案中…';
        try {
          const r = await api('/api/erp/essence/resolve', { method: 'POST', body: '{}' });
          if (!r || !r.ok) throw new Error((r && r.error) || '结案失败');
          toast('已结案（只写泽众）', 'ok');
          await paint();
          await refreshEssenceLoop();
        } catch (err) {
          toast(err.message || '结案失败', 'err');
          rs.disabled = false; rs.textContent = '确认结案';
        }
      };
      if (ok) ok.onclick = close;
      if (back2) back2.onclick = () => { close(); openEssenceIssueChoice(); };
      await renderEssenceOplog(mask.querySelector('#essenceKillLog'));
    }
    await paint();
  }

  async function runEssenceSyncNow(ev) {
    if (ev) { ev.preventDefault(); ev.stopPropagation(); }
    if (_essenceCache.syncRunning) return;
    if (!isBossOwner()) {
      toast('仅老板可同步管家婆数据', 'err');
      return;
    }
    _essenceCache.syncRunning = true;
    renderFindDataActions({ sync_running: true, progress_pct: 15, show_gaps_link: false });
    setEssenceCard('find-data', '同步中…', '正在从管家婆复制到泽众…');
    try {
      // 与桌面「同步管家婆数据」同一管道
      await runAbsorbGjp();
    } finally {
      _essenceCache.syncRunning = false;
      await refreshEssenceLoop();
    }
  }

  function wireEssenceLoopClicks() {
    if (_essenceCache.wired) {
      // 仍需绑定卡内按钮（DOM 可能被刷新）
    } else {
      _essenceCache.wired = true;
    }
    document.querySelectorAll('.essence-card[data-essence]').forEach((card) => {
      if (card.dataset.essenceBound === '1') return;
      card.dataset.essenceBound = '1';
      const activate = (e) => {
        if (e.target.closest('[data-essence-act]')) return;
        const step = card.getAttribute('data-essence');
        if (step === 'find-data') {
          if (typeof showGjpSyncStatus === 'function') showGjpSyncStatus();
          else toast('同步健康入口暂不可用', 'err');
          return;
        }
        if (step === 'find-dir') {
          openEssenceIssueChoice();
          return;
        }
        if (step === 'kill-issue') {
          if (card.classList.contains('is-locked') || !_essenceCache.step3Unlocked) {
            toast('请先在「找方向」里点采纳，再来消灭问题', 'err');
            return;
          }
          openEssenceKillPanel();
        }
      };
      card.addEventListener('click', activate);
      card.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); activate(e); }
      });
    });
    document.querySelectorAll('[data-essence-actions="find-data"]').forEach((slot) => {
      if (slot.dataset.essenceActBound === '1') return;
      slot.dataset.essenceActBound = '1';
      slot.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-essence-act]');
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        const act = btn.getAttribute('data-essence-act');
        if (act === 'sync-now') runEssenceSyncNow(e);
        else if (act === 'show-gaps') openEssenceGapsPanel();
      });
    });
  }

  function renderMobileHomeCockpit(j) {
    if (!usePhoneShell() || !j || !j.ok) return;
    const k = j.kpi || {};
    const t = j.todos || {};
    const mask = hideKpiData ? '******' : null;
    const periodLabel = { all: '全部', today: '今日', yesterday: '昨日', week: '本周', month: '本月', quarter: '本季', year: '本年' }[period] || '本月';
    if ($('msHeroPeriodLabel')) $('msHeroPeriodLabel').textContent = periodLabel + '营收';
    if ($('msHeroRevenue')) $('msHeroRevenue').textContent = mask || money(k.revenue != null ? k.revenue : k.sales_amt);
    const momRev = (k.mom || {}).revenue;
    if ($('msHeroTrend')) {
      if (mask) $('msHeroTrend').textContent = '月环比 **** · 年同比 ****';
      else if (momRev != null) {
        const cls = momRev >= 0 ? 'up' : 'down';
        const sign = momRev >= 0 ? '+' : '';
        $('msHeroTrend').innerHTML = `月环比 <span class="${cls}">${sign}${momRev}%</span>`;
      } else $('msHeroTrend').textContent = '月环比 —';
    }
    const todayCnt = Number(t.today_outbound_cnt || 0);
    const todayAmt = t.today_outbound_amt;
    if ($('msStatTodayVal')) {
      $('msStatTodayVal').textContent = mask ? '****' : `${todayCnt} 笔 · ${money(todayAmt)}`;
    }
    if ($('msStatProfitVal')) $('msStatProfitVal').textContent = mask || money(k.profit != null ? k.profit : k.profit_amt);

    const pending = Number(t.pending_review != null ? t.pending_review : (t.draft || 0));
    const openN = Number(t.open_orders || 0);
    const low = Number(t.notify_me != null ? t.notify_me : (t.low_stock || 0));
    const stack = $('msTodoStack');
    if (stack) {
      // 横屏一屏：三待办始终占位横排；竖屏仍可只显示有数的项
      const landHome = !!(usePhoneShell() && ($('app')?.classList.contains('phone-landscape') || $('app')?.classList.contains('ms-game-land')));
      const todos = [
        { go: 'audit', tone: 'red', n: pending, t: '待我审核', d: pending ? '点击处理待审单据' : '暂无待审', show: true },
        { go: 'open_orders', tone: 'amber', n: openN, t: '未完成订单', d: openN ? '部分调用或未完结' : '暂无未完结', show: landHome || openN > 0 },
        { go: 'warn', tone: 'blue', n: low, t: '库存预警', d: low ? '低于安全库存' : '库存正常', show: landHome || low > 0 },
      ].filter((x) => x.show);
      stack.innerHTML = todos.length ? todos.map((it) =>
        `<button type="button" class="ms-todo-card tone-${it.tone}" data-go="${it.go}">
          <span class="n">${it.n}</span>
          <span class="txt"><span class="t">${it.t}</span><span class="d">${it.d}</span></span>
          <span class="arr">›</span>
        </button>`
      ).join('') : '<div class="ms-todo-card tone-blue" style="justify-content:center"><span class="t">暂无待办，经营正常 ✓</span></div>';
      stack.onclick = (e) => {
        const b = e.target.closest('[data-go]');
        if (!b) return;
        const g = b.dataset.go;
        if (g === 'audit') openDocsListTab('drafts', '待审核单据', '', 'draft', '', '');
        else if (g === 'open_orders') openItem({ id: 'r_open_orders', title: '未完成订单表', status: 'live' });
        else if (g === 'warn') openItem({ id: 'stock_warning', title: '库存预警', status: 'live' });
      };
    }

    drawMobileTrend(j.trend || []);

    const grid = $('msActionGrid');
    if (grid) wireMsQuickGrid(grid);
    loadSuperAppsPortal();
    const roleEl = $('msRoleBadge');
    if (roleEl) {
      const rk = { boss: '老板视角', sales: '销售视角', warehouse: '仓管视角', finance: '财务视角' }[mobileRoleKey()] || '工作台';
      roleEl.textContent = rk;
    }

    const msTb = $('msRecentTable') && $('msRecentTable').querySelector('tbody');
    if (msTb) {
      msTb.innerHTML = '';
      const rows = (j.recent || []).slice(0, 12);
      if (!rows.length) {
        msTb.innerHTML = '<tr><td colspan="3" class="empty">暂无单据</td></tr>';
      } else {
        rows.forEach((r) => {
          const tr = document.createElement('tr');
          tr.style.cursor = 'pointer';
          tr.onclick = () => openDocDetail(Number(r.id)).catch((e) => toast(e.message || '打开失败', 'err'));
          tr.innerHTML = `<td>${docNoLink(r.id, r.doc_no)}</td><td>${r.doc_type_name || r.doc_type || ''}</td><td class="num">${money(r.total_amt)}</td>`;
          msTb.appendChild(tr);
        });
      }
    }
  }

  function isPhoneShell() {
    // 内嵌在新版壳里：窄屏也走桌面布局（新版壳自己负责导航/窄屏适配，不要旧版手机壳的底栏与单据中心）
    if (IS_EMBED) return false;
    // 网页 / 宽屏 Mac：左侧栏固定；窄屏手机才自动藏
    if (window.matchMedia('(max-width: 900px)').matches) return true;
    // 触屏平板竖屏等：仍走手机壳
    try {
      if (window.matchMedia('(pointer: coarse) and (max-width: 1200px)').matches) return true;
    } catch (_) { /* ignore */ }
    return false;
  }

  function openSide(open, keepFlyout) {
    // 大屏默认展开；但 flyout 打开时允许收起以腾出空间
    sideOpen = !!open;
    $('side').classList.toggle('hidden', !sideOpen);
    const phone = isPhoneShell() || usePhoneShell();
    // 手机壳：永久隐藏绿色 edgeHandle（单据走单据中心，不再侧栏悬浮）
    const eh = $('edgeHandle');
    if (eh) eh.classList.toggle('on', !phone && isPhoneShell() && !sideOpen);
    if (phone && eh) eh.classList.remove('on');
    $('appBody').classList.toggle('side-closed', !sideOpen);
    $('app')?.classList.toggle('ms-side-open', phone && sideOpen);
    if (!sideOpen && !keepFlyout) closeFlyout();
  }

  /** 订单操作栏三态：草稿 / 已过账(含部分调用) / 已完成 */
  function orderListPhase(r) {
    const gs = String((r && r.gjp_state) || '').trim();
    if (gs === '已完成' || gs === '全部调用') return 'done';
    if (gs === '部分调用' || gs === '已过账') return 'posted';
    if (gs === '草稿' || String((r && r.status) || '') === 'draft') return 'draft';
    if (String((r && r.status) || '') === 'confirmed') return 'posted';
    return 'draft';
  }

  /** 订单高级查询筛选键：draft / confirmed / partial / done */
  function orderFilterKey(r) {
    const gs = String((r && r.gjp_state) || '').trim();
    if (gs === '已完成' || gs === '全部调用') return 'done';
    if (gs === '部分调用') return 'partial';
    if (gs === '已过账') return 'confirmed';
    if (gs === '草稿' || String((r && r.status) || '') === 'draft') return 'draft';
    if (String((r && r.status) || '') === 'confirmed') return 'confirmed';
    return 'draft';
  }

  /** 进货单/销售单筛选键：draft / confirmed / settled / red（无部分调用；超期另判） */
  function billFilterKey(r) {
    const gs = String((r && r.gjp_state) || '').trim();
    const st = String((r && r.status) || '');
    if (gs === '已红冲' || gs === '红冲单' || st === 'void') return 'red';
    if (gs === '已结算') return 'settled';
    if (st === 'draft' || gs === '草稿') return 'draft';
    return 'confirmed';
  }

  /** 收款/付款筛选键：draft / rejected / confirmed / red */
  function cashFilterKey(r) {
    const gs = String((r && r.gjp_state) || '').trim();
    const st = String((r && r.status) || '');
    if (gs === '已拒绝' || st === 'rejected') return 'rejected';
    if (gs === '已红冲' || gs === '红冲单' || st === 'void') return 'red';
    if (st === 'draft' || gs === '草稿') return 'draft';
    return 'confirmed';
  }

  /** 销售单「超期单据」：超过3个月未收到款（未结算、未红冲） */
  function isOutboundOverdueBill(r) {
    if (!r) return false;
    const dtype = String(r.doc_type || docsType || '');
    if (dtype !== 'outbound') return false;
    const gs = String(r.gjp_state || '').trim();
    const st = String(r.status || '');
    if (st === 'draft' || st === 'void') return false;
    if (gs === '已结算' || gs === '已红冲' || gs === '红冲单') return false;
    const biz = String(r.doc_date || r.due_date || r.pay_due_date || '').slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(biz)) return false;
    const d = new Date(biz + 'T00:00:00');
    if (!Number.isFinite(d.getTime())) return false;
    const cut = new Date();
    cut.setHours(0, 0, 0, 0);
    cut.setMonth(cut.getMonth() - 3);
    return d.getTime() <= cut.getTime();
  }

  function closeFloatingMoreMenus() {
    document.querySelectorAll('.doc-more-menu, .goods-more-menu').forEach((m) => {
      m.hidden = true;
      m.classList.remove('is-portal');
      m.style.top = '';
      m.style.left = '';
      m.style.minWidth = '';
      const host = m._moreHost;
      if (host && m.parentElement !== host) {
        try { host.appendChild(m); } catch (_) { /* ignore */ }
      }
      m._moreHost = null;
    });
    try {
      if (window.ErpTable && typeof window.ErpTable.closeActionSheet === 'function') {
        window.ErpTable.closeActionSheet();
      }
    } catch (_) { /* ignore */ }
  }

  /** so/po：把「更多」菜单项抽到 ErpTable 底部 ActionSheet */
  function openDocsMoreActionSheet(btn) {
    const ET = window.ErpTable;
    if (!ET || typeof ET.showActionSheet !== 'function') {
      toggleFloatingMoreMenu(btn, '.doc-more-menu');
      return;
    }
    const wrap = btn.closest('.doc-more-wrap') || btn.parentElement;
    const menu = wrap && wrap.querySelector('.doc-more-menu');
    if (!menu) return;
    const buttons = [...menu.querySelectorAll('button')];
    if (!buttons.length) return;
    closeFloatingMoreMenus();
    ET.showActionSheet({
      items: buttons.map((b) => ({
        label: (b.textContent || '').trim(),
        danger: /\u5220\u9664|强制删除|红冲/.test((b.textContent || '').trim()),
        disabled: !!b.disabled,
        act: b.dataset.act || '',
        id: b.dataset.id || '',
      })),
      onSelect: (_item, index) => {
        const target = buttons[index];
        if (target && !target.disabled) target.click();
      },
    });
  }

  function toggleFloatingMoreMenu(btn, menuSel) {
    const wrap = btn.closest('.doc-more-wrap, .goods-more-wrap') || btn.parentElement;
    const menu = wrap && wrap.querySelector(menuSel);
    if (!menu) return;
    const wasOpen = !menu.hidden && menu.classList.contains('is-portal');
    closeFloatingMoreMenus();
    if (wasOpen) return;
    menu._moreHost = wrap;
    document.body.appendChild(menu);
    menu.classList.add('is-portal');
    menu.hidden = false;
    const r = btn.getBoundingClientRect();
    const mw = Math.max(menu.offsetWidth || 0, 128);
    let left = Math.round(r.right - mw);
    if (left < 8) left = 8;
    if (left + mw > window.innerWidth - 8) left = Math.max(8, window.innerWidth - mw - 8);
    // 先放到下方，量高度后再决定是否上翻
    menu.style.minWidth = mw + 'px';
    menu.style.left = left + 'px';
    menu.style.top = Math.round(r.bottom + 4) + 'px';
    const mh = menu.offsetHeight || 160;
    let top = Math.round(r.bottom + 4);
    if (top + mh > window.innerHeight - 8) {
      top = Math.max(8, Math.round(r.top - mh - 4));
    }
    menu.style.top = top + 'px';
  }

  function closeHouseBlockModal() {
    const mask = $('houseBlockMask');
    if (!mask) return;
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
  }

  function showHouseBlockModal(payload) {
    const mask = $('houseBlockMask');
    const body = $('houseBlockBody');
    const msg = $('houseBlockMsg');
    const pager = $('houseBlockPager');
    if (!mask || !body || !msg) {
      toast((payload && payload.error) || '仍有关联正式单，无法继续', 'err');
      return;
    }
    const children = (payload && payload.children) || [];
    msg.textContent = (payload && payload.error)
      || '订单已被正式单调用，无法继续。请先处理下列单据。';
    body.innerHTML = children.length
      ? children.map((c, i) => `
        <tr>
          <td>${i + 1}</td>
          <td>${c.type_label || c.doc_type || '—'}</td>
          <td><button type="button" class="link house-child-open" data-id="${c.id || ''}" data-no="${c.doc_no || ''}">${c.doc_no || c.id}</button></td>
        </tr>`).join('')
      : '<tr><td colspan="3" class="empty">暂无关联单据</td></tr>';
    if (pager) pager.textContent = `共 ${children.length} 条`;
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');
    body.querySelectorAll('.house-child-open').forEach((b) => {
      b.onclick = async () => {
        closeHouseBlockModal();
        const cid = Number(b.dataset.id || 0);
        if (cid > 0) {
          openDocDetail(cid);
          return;
        }
        const no = String(b.dataset.no || '').trim();
        if (!no) return;
        try {
          const q = await api('/api/erp/docs?q=' + encodeURIComponent(no) + '&limit=20');
          const hit = (q.rows || []).find((r) => String(r.doc_no) === no) || (q.rows || [])[0];
          if (hit) openDocDetail(hit.id);
          else toast('未找到单据 ' + no, 'err');
        } catch (e) {
          toast(e.message || '打开失败', 'err');
        }
      };
    });
  }

  function handleOrderHouseApiResult(j) {
    if (j && j.code === 'ORDER_HAS_CHILD_BILLS') {
      showHouseBlockModal(j);
      return true;
    }
    return false;
  }

  function confirmForceDeleteUi() {
    return new Promise((resolve) => {
      const mask = $('forceDelConfirmMask');
      if (!mask) {
        resolve(confirm('确认强制删除吗？强制删除后此单据将无法恢复'));
        return;
      }
      const finish = (ok) => {
        mask.style.display = 'none';
        mask.setAttribute('aria-hidden', 'true');
        resolve(ok);
      };
      mask.style.display = 'flex';
      mask.setAttribute('aria-hidden', 'false');
      const ok = $('btnForceDelOk');
      const cancel = $('btnForceDelCancel');
      const close = $('btnForceDelConfirmClose');
      if (ok) ok.onclick = () => finish(true);
      if (cancel) cancel.onclick = () => finish(false);
      if (close) close.onclick = () => finish(false);
      mask.onclick = (e) => { if (e.target === mask) finish(false); };
    });
  }

  async function runForceDeleteDoc(id, { afterOk } = {}) {
    const okConfirm = await confirmForceDeleteUi();
    if (!okConfirm) {
      toast('已取消');
      return false;
    }
    const j = await api('/api/erp/docs/force-delete', { method: 'POST', body: JSON.stringify({ id }) });
    if (!j.ok) {
      if (handleOrderHouseApiResult(j)) return false;
      toast(j.error || '删除失败', 'err');
      return false;
    }
    toast('已删除');
    if (typeof afterOk === 'function') afterOk(j);
    else loadDocs();
    return true;
  }

  function buildOrderOpsHtml(r, listType) {
    const id = r.id;
    const phase = orderListPhase(r);
    const genLab = listType === 'po' ? '生成进货单' : '生成销售单';
    const canWrite = canWriteDocType(listType);
    // 管家婆铁律：操作栏固定 3 钮 —— [主1] [主2] [更多]
    let btn1 = '';
    let btn2 = '';
    let moreItems = '';
    if (phase === 'draft') {
      // 图2：过账 · 编辑 · 更多（导出/打印/复制单据/删除/分享/详情）
      btn1 = `<button type="button" class="link doc-post" data-id="${id}">过账</button>`;
      btn2 = `<button type="button" class="link doc-edit" data-id="${id}">编辑</button>`;
      moreItems = `
        <button type="button" data-act="export" data-id="${id}">导出</button>
        <button type="button" data-act="print" data-id="${id}">打印</button>
        <button type="button" data-act="copy" data-id="${id}">复制单据</button>
        <button type="button" data-act="force-delete" data-id="${id}">删除</button>
        <button type="button" data-act="share" data-id="${id}">分享</button>
        <button type="button" data-act="open" data-id="${id}">详情</button>`;
    } else if (phase === 'posted') {
      // 图4：生成进货单 · 打印 · 更多（导出/分享/撤回/复制单据/强制删除/详情/强制完成）
      btn1 = `<button type="button" class="link doc-gen" data-id="${id}">${genLab}</button>`;
      btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      moreItems = `
        <button type="button" data-act="export" data-id="${id}">导出</button>
        <button type="button" data-act="share" data-id="${id}">分享</button>
        <button type="button" data-act="recall" data-id="${id}">撤回</button>
        <button type="button" data-act="copy" data-id="${id}">复制单据</button>
        <button type="button" data-act="force-delete" data-id="${id}">强制删除</button>
        <button type="button" data-act="open" data-id="${id}">详情</button>
        <button type="button" data-act="force-complete" data-id="${id}">强制完成</button>`;
    } else {
      // 图3 已完成：打印 · 分享 · 更多（导出/撤回/复制单据/强制删除/详情）
      btn1 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      btn2 = `<button type="button" class="link doc-share" data-id="${id}">分享</button>`;
      moreItems = `
        <button type="button" data-act="export" data-id="${id}">导出</button>
        <button type="button" data-act="recall" data-id="${id}">撤回</button>
        <button type="button" data-act="copy" data-id="${id}">复制单据</button>
        <button type="button" data-act="force-delete" data-id="${id}">强制删除</button>
        <button type="button" data-act="open" data-id="${id}">详情</button>`;
    }
    // 无写权限时仍显示三钮（对齐管家婆观感），点下去再提示
    void canWrite;
    return `<span class="doc-ops">
      ${btn1}${btn2}
      <span class="doc-more-wrap">
        <button type="button" class="link doc-more-btn">更多</button>
        <div class="doc-more-menu" hidden>${moreItems}</div>
      </span>
    </span>`;
  }

  function billListPhase(r) {
    const st = String((r && r.status) || '').trim();
    const gs = String((r && r.gjp_state) || '').trim();
    if (st === 'void' || gs === '已红冲' || gs === '红冲单') return 'void';
    if (st === 'confirmed' || st === 'posted') return 'posted';
    return 'draft';
  }

  function buildBillOpsHtml(r, listType) {
    const id = r.id;
    const phase = billListPhase(r);
    const canWrite = canWriteDocType(listType);
    void canWrite;
    let btn1 = '';
    let btn2 = '';
    let moreItems = '';
    if (phase === 'draft') {
      btn1 = `<button type="button" class="link doc-post" data-id="${id}">过账</button>`;
      btn2 = `<button type="button" class="link doc-edit" data-id="${id}">编辑</button>`;
      moreItems = `
        <button type="button" data-act="export" data-id="${id}">导出</button>
        <button type="button" data-act="print" data-id="${id}">打印</button>
        <button type="button" data-act="copy" data-id="${id}">复制单据</button>
        <button type="button" data-act="open" data-id="${id}">详情</button>`;
    } else if (phase === 'posted') {
      // 管家婆：销售单主钮「收款·打印·更多」；进货单主钮「付款·打印·更多」
      if (listType === 'inbound' && canWriteDocType('payment')) {
        btn1 = `<button type="button" class="link doc-payment" data-id="${id}">付款</button>`;
        btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      } else if (listType === 'inbound') {
        btn1 = `<button type="button" class="link doc-open" data-id="${id}">详情</button>`;
        btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      } else if (listType === 'outbound' && canWriteDocType('receipt')) {
        btn1 = `<button type="button" class="link doc-receipt" data-id="${id}">收款</button>`;
        btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      } else if (listType === 'outbound' && canWriteDocType('sales_return')) {
        btn1 = `<button type="button" class="link doc-return" data-id="${id}">退货</button>`;
        btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      } else {
        btn1 = `<button type="button" class="link doc-open" data-id="${id}">详情</button>`;
        btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      }
      // 对齐管家婆进货单「更多」：导出/标签打印/分享/复制/强制修改/强制删除/红冲
      moreItems = `
        <button type="button" data-act="export" data-id="${id}">导出</button>
        <button type="button" data-act="label-print" data-id="${id}">标签打印</button>
        <button type="button" data-act="share" data-id="${id}">分享</button>
        <button type="button" data-act="copy" data-id="${id}">复制单据</button>
        <button type="button" data-act="force-edit" data-id="${id}">强制修改</button>
        <button type="button" data-act="force-delete" data-id="${id}">强制删除</button>
        <button type="button" data-act="red" data-id="${id}">红冲</button>`;
      if (listType === 'inbound' && canWriteDocType('payment') && !(btn1 && btn1.includes('doc-payment'))) {
        moreItems = `<button type="button" data-act="payment" data-id="${id}">付款</button>` + moreItems;
      }
      // 列表主钮没有退货时，放进「更多」
      if (((listType === 'outbound' && canWriteDocType('sales_return'))
        || (listType === 'inbound' && canWriteDocType('purchase_return')))
        && !(btn1 && btn1.includes('doc-return'))
        && !(btn2 && btn2.includes('doc-return'))) {
        moreItems = `<button type="button" data-act="return" data-id="${id}">退货</button>` + moreItems;
      }
    } else {
      btn1 = `<button type="button" class="link doc-open" data-id="${id}">详情</button>`;
      btn2 = `<button type="button" class="link doc-print" data-id="${id}">打印</button>`;
      moreItems = `<button type="button" data-act="export" data-id="${id}">导出</button>`;
    }
    return `<span class="doc-ops">
      ${btn1}${btn2}
      <span class="doc-more-wrap">
        <button type="button" class="link doc-more-btn">更多</button>
        <div class="doc-more-menu" hidden>${moreItems}</div>
      </span>
    </span>`;
  }

  let _docSharePayload = null; // { preview, url, brand }

  function companyPlainName() {
    const raw = (($('companyName') && $('companyName').textContent) || '').trim();
    return raw.replace(/^公司名称[：:]\s*/, '') || '海南润邦电子有限公司';
  }

  function closeDocShareModal() {
    const mask = $('docShareMask');
    if (!mask) return;
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
    _docSharePayload = null;
  }

  function openDocShareModal(payload) {
    _docSharePayload = payload;
    const mask = $('docShareMask');
    if (!mask) return;
    $('docSharePreview').textContent = payload.preview || '—';
    const note = $('docShareNote');
    if (note) note.value = '';
    if ($('docShareCount')) $('docShareCount').textContent = '0/50';
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');
  }

  async function shareDocById(id) {
    const base_url = location.origin;
    const j = await api('/api/erp/docs/share', {
      method: 'POST',
      body: JSON.stringify({ id, base_url }),
    });
    if (!j.ok) {
      toast(j.error || '分享失败', 'err');
      return;
    }
    openDocShareModal({
      preview: j.preview || '',
      url: j.url || (base_url + '/share/' + (j.token || '')),
      brand: j.brand || appBrand(),
      doc_no: j.doc_no || '',
    });
  }

  async function copyDocShareContent() {
    if (!_docSharePayload) { toast('请先打开分享', 'err'); return; }
    const note = (($('docShareNote') && $('docShareNote').value) || '').trim().slice(0, 50);
    let text = `${_docSharePayload.preview},${_docSharePayload.url}`;
    if (note) text += ` 他还给你捎了句话：${note}`;
    text += `【${_docSharePayload.brand || appBrand()}】`;
    const btn = $('btnDocShareCopy');
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      toast('复制成功');
    } catch (e) {
      prompt('复制下面内容去分享：', text);
      toast('请手动复制', 'err');
    }
  }

  async function fetchDocOrToast(id) {
    const j = await api('/api/erp/docs/' + id);
    if (!j.ok) { toast(j.error || '打不开', 'err'); return null; }
    return j.doc || null;
  }

  async function openReceiptFromSalesBill(id) {
    const d = await fetchDocOrToast(id);
    if (!d) return;
    if (String(d.doc_type || '') !== 'outbound') {
      toast('只有销售单可以直接收款', 'err');
      return;
    }
    await openNewDoc('receipt');
    $('dnPartner').value = d.partner_name || '';
    $('dnNote').value = `销售单收款 ${d.doc_no || ''}`.trim();
    const price = $('dnLines').querySelector('.dn-price');
    if (price) price.value = Number(d.total_amt || 0).toFixed(2);
    await refreshDnBalanceHint();
    toast('已带入客户和本单金额，请核对后保存/过账');
  }

  async function openPaymentFromPurchaseBill(id) {
    const d = await fetchDocOrToast(id);
    if (!d) return;
    if (String(d.doc_type || '') !== 'inbound') {
      toast('只有进货单可以直接付款', 'err');
      return;
    }
    await openNewDoc('payment');
    $('dnPartner').value = d.partner_name || '';
    $('dnNote').value = `进货单付款 ${d.doc_no || ''}`.trim();
    const price = $('dnLines').querySelector('.dn-price');
    if (price) price.value = Number(d.total_amt || 0).toFixed(2);
    if ($('dnLegalEntity') && d.legal_entity_id) $('dnLegalEntity').value = d.legal_entity_id;
    await refreshDnBalanceHint();
    toast('已带入供应商和本单金额，请核对后保存/过账');
  }

  async function exportOneDocCsv(id) {
    const d = await fetchDocOrToast(id);
    if (!d) return;
    const lines = d.lines || [];
    const head = ['单号', '类型', '状态', '日期', '往来', '仓库', '货号', '品名', '单位', '数量', '单价', '金额'];
    const rows = lines.length ? lines.map((ln) => [
      d.doc_no || '', (d.type_label || d.doc_type || '').split('（')[0],
      statusText(d.status, d), d.doc_date || '', d.partner_name || '', d.warehouse || '',
      ln.sku || '', ln.product_name || ln.name || '', ln.unit || '',
      ln.qty || 0, ln.price || 0, ln.amount != null ? ln.amount : (Number(ln.qty || 0) * Number(ln.price || 0)),
    ]) : [[
      d.doc_no || '', (d.type_label || d.doc_type || '').split('（')[0],
      statusText(d.status, d), d.doc_date || '', d.partner_name || '', d.warehouse || '',
      '', '', '', d.total_qty || 0, '', d.total_amt || 0,
    ]];
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = '\uFEFF' + [head, ...rows].map((r) => r.map(esc).join(',')).join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    a.download = (d.doc_no || ('doc_' + id)) + '.csv';
    a.click();
    URL.revokeObjectURL(a.href);
    toast('已导出 ' + (d.doc_no || id));
  }

  let _docDetailNav = { ids: [], idx: -1 };
  let _docDetailReturnTab = '';

  function docNoLink(id, docNo) {
    const no = String(docNo || '').trim() || '—';
    return `<button type="button" class="link doc-no-link" data-id="${id}">${no}</button>`;
  }

  function bindDocNoLinks(root) {
    (root || document).querySelectorAll('.doc-no-link').forEach((b) => {
      b.onclick = (e) => {
        e.preventDefault();
        e.stopPropagation();
        openDocDetail(Number(b.dataset.id));
      };
    });
  }

  function syncDocDetailNav(id) {
    const ids = (docsRowsCache || []).map((r) => Number(r.id)).filter((x) => x > 0);
    const idx = ids.indexOf(Number(id));
    _docDetailNav = { ids, idx: idx >= 0 ? idx : -1 };
  }

  function docDetailBack() {
    const prev = _docDetailReturnTab || (docsType ? ('docs:' + docsType) : 'home');
    if (prev.startsWith('docs:') && tabCtx[prev]) showTab(prev);
    else if (docsType) showTab('docs');
    else showTab('home');
  }

  function fmtDocCreatedAt(d) {
    const raw = String(d.created_at || d.doc_date || '').trim();
    if (!raw) return '—';
    return raw.replace('T', ' ').slice(0, 19);
  }

  function relatedDocJumpHtml(nos, idByNo) {
    const list = (Array.isArray(nos) ? nos : [nos])
      .map((n) => String(n || '').trim())
      .filter(Boolean);
    if (!list.length) return '—';
    const map = idByNo || {};
    return list.map((no) => {
      const id = map[no] || '';
      return `<button type="button" class="link bill-ref-jump" data-id="${id}" data-no="${no}">${no}</button>`;
    }).join('、');
  }

  function buildGjpOrderDetailHtml(d, id) {
    const dtype = d.doc_type || '';
    const typeShort = (d.type_label || '').split('（')[0] || (dtype === 'po' ? '进货订单' : '销售订单');
    const whLab = dtype === 'po' ? '入库仓库' : '出库仓库';
    const partnerLab = dtype === 'po' ? '供应商' : '客户';
    const apArLab = dtype === 'po' ? '累计应付' : '累计应收';
    const billLab = dtype === 'po' ? '进货单' : '销售单';
    const childBills = d.child_bills || [];
    const childIdByNo = {};
    childBills.forEach((c) => {
      const no = String(c.doc_no || '').trim();
      if (no && c.id) childIdByNo[no] = c.id;
    });
    const lines = d.lines || [];
    let sumQty = 0;
    let sumAmt = 0;
    let sumPre = 0;
    const skuSet = new Set();
    const rowHtml = lines.map((ln, i) => {
      const disc = ln.discount != null ? Number(ln.discount) : 1;
      const dprice = ln.discount_price != null ? Number(ln.discount_price) : Number(ln.price || 0) * disc;
      const amt = ln.amount != null ? Number(ln.amount) : Number(ln.qty || 0) * dprice;
      const qty = Number(ln.qty || 0);
      sumQty += qty;
      sumAmt += amt;
      sumPre += qty * Number(ln.price || 0);
      if (ln.sku) skuSet.add(String(ln.sku));
      const wh = ln.warehouse || d.warehouse || '';
      const relatedNos = (ln.related_doc_nos && ln.related_doc_nos.length)
        ? ln.related_doc_nos
        : (childBills.length === 1 ? [childBills[0].doc_no] : []);
      const ding = relatedNos.length
        ? `<span class="doc-line-ding" title="已转${billLab}">转</span>`
        : '';
      return `<tr>
        <td class="doc-line-idx">${ding}<span>${i + 1}</span></td>
        <td><span class="doc-link">${ln.sku || ''}</span></td>
        <td>${ln.product_name || ln.name || ''}</td>
        <td>${wh}</td>
        <td class="num">${qty.toLocaleString('zh-CN')}</td>
        <td>${ln.batch || ''}</td>
        <td>${ln.unit || ''}</td>
        <td class="num">${money(dprice)}</td>
        <td class="num">${money(amt)}</td>
        <td>${relatedDocJumpHtml(relatedNos, childIdByNo)}</td>
        <td>${ln.note || ln.remark || ''}</td>
      </tr>`;
    }).join('');
    const emptyMsg = lines.length
      ? ''
      : '<tr><td colspan="11"><div class="empty">暂无商品明细</div></td></tr>';
    const footRow = lines.length
      ? `<tr class="doc-sum-row"><td colspan="4"><strong>合计</strong></td><td class="num"><strong>${sumQty.toLocaleString('zh-CN')}</strong></td><td colspan="3"></td><td class="num"><strong>${money(sumAmt)}</strong></td><td colspan="2"></td></tr>`
      : '';
    const paid = Number(d.paid_amt || d.deposit_amt || 0);
    const orderAmt = Number(d.total_amt != null ? d.total_amt : sumAmt);
    const due = Math.max(0, orderAmt - paid);
    const relatedBar = childBills.length
      ? `<div class="doc-related-bar">
          <span class="lab">关联${billLab}</span>
          ${childBills.map((c) =>
            `<button type="button" class="link bill-ref-jump" data-id="${c.id || ''}" data-no="${c.doc_no || ''}">${c.doc_no || c.id}</button>`
          ).join('')}
          <span class="muted">共 ${childBills.length} 张 · 点编号打开</span>
        </div>`
      : `<div class="doc-related-bar muted">暂无关联${billLab}（过账后「生成${billLab}」才会出现）</div>`;
    return `
      <div class="doc-gjp-hd">
        <div class="doc-gjp-hd-left">
          <span class="${statusCls(d.gjp_state || d.status)} doc-gjp-status">${statusText(d.status, d)}</span>
          <h2 class="doc-gjp-title">${typeShort}: ${d.doc_no || ''}</h2>
          <div class="doc-gjp-sub">
            <span>制单人：${d.created_by || '—'}</span>
            <span>制单日期：${fmtDocCreatedAt(d)}</span>
          </div>
        </div>
        <div class="doc-gjp-hd-links">
          <button type="button" class="link-muted" id="btnDocOpLog">操作日志</button>
          <button type="button" class="link-muted" id="btnDocLinkQuery">单据联查</button>
          <button type="button" class="link-muted" id="btnDocPrev" ${_docDetailNav.idx <= 0 ? 'disabled' : ''}>上一单</button>
          <button type="button" class="link-muted" id="btnDocNext" ${_docDetailNav.idx < 0 || _docDetailNav.idx >= _docDetailNav.ids.length - 1 ? 'disabled' : ''}>下一单</button>
        </div>
      </div>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">基本信息</h3>
        <div class="doc-gjp-grid">
          <div><span class="lab">业务日期</span><span>${d.doc_date || '—'}</span></div>
          <div><span class="lab">业务员</span><span class="doc-link">${d.salesman || d.salesperson || d.created_by || '—'}</span></div>
          <div><span class="lab">${partnerLab}</span><span class="doc-link">${d.partner_name || '—'}</span></div>
          <div><span class="lab">${apArLab}</span><span id="docPartnerBal">—</span></div>
          <div><span class="lab">${whLab}</span><span class="doc-link">${d.warehouse || '—'}</span></div>
          <div><span class="lab">交货日期</span><span>${d.delivery_date || '—'}</span></div>
          <div class="span-2"><span class="lab">备注</span><span>${d.remark || '—'}</span></div>
        </div>
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">商品信息</h3>
        <div class="table-wrap">
          <table class="gjp doc-gjp-lines">
            <thead><tr>
              <th>序号</th><th>商品编号</th><th>商品名称</th><th>仓库</th><th>数量</th><th>批次</th><th>单位</th><th>折后单价</th><th>金额</th><th>关联单据</th><th>商品备注</th>
            </tr></thead>
            <tbody>${rowHtml || emptyMsg}${footRow}</tbody>
          </table>
        </div>
        ${relatedBar}
        <div class="doc-gjp-sumbar">
          <span>订货金额：<strong>${money(orderAmt)}</strong></span>
          <span>折前金额：<strong>${money(sumPre || orderAmt)}</strong></span>
          <span>品类合计：<strong>${skuSet.size || lines.length}</strong></span>
        </div>
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">结算信息</h3>
        <div class="doc-gjp-settle">
          <div><span class="lab">${dtype === 'po' ? '应付金额' : '应收金额'}</span><strong>${money(orderAmt)}</strong></div>
          <div><span class="lab">${dtype === 'po' ? '已付订金' : '已收订金'}</span><strong>${money(paid)}</strong></div>
          <div><span class="lab">${dtype === 'po' ? '待付金额' : '待收金额'}</span><strong class="amt-red">${money(due)}</strong></div>
        </div>
        ${paid <= 0 ? `<p class="doc-hint-muted">暂未添加任何${dtype === 'po' ? '付款' : '收款'}信息</p>` : ''}
      </section>
      ${buildFourFlowHtml(d, id, canWriteDocType(dtype))}
      <div class="doc-gjp-foot" id="docPrintArea">
        <div class="doc-gjp-foot-left">
          <button type="button" class="btn-ghost" id="btnDocBackList">返回列表</button>
          <button type="button" class="btn-ghost" id="btnDocClose">关闭</button>
        </div>
        <div class="doc-action-bar doc-gjp-foot-actions">
          ${d.status === 'draft' && canWriteDocType(dtype) ? '<button type="button" class="btn-red" id="btnDocConfirm">过账</button><button type="button" class="btn-ghost" id="btnDocEdit">编辑</button>' : ''}
          ${dtype === 'so' && canWriteDocType('outbound') && d.can_convert !== false && d.status === 'confirmed' && (d.convert_remaining_qty == null || Number(d.convert_remaining_qty) > 0) ? `<button type="button" class="btn-red" id="btnSoToOut">销售订单转销售单${d.convert_remaining_qty != null ? '（剩'+d.convert_remaining_qty+'）' : ''}</button>` : ''}
          ${dtype === 'po' && canWriteDocType('inbound') && d.can_convert !== false && d.status === 'confirmed' && (d.convert_remaining_qty == null || Number(d.convert_remaining_qty) > 0) ? `<button type="button" class="btn-red" id="btnPoToIn">进货订单转进货单${d.convert_remaining_qty != null ? '（剩'+d.convert_remaining_qty+'）' : ''}</button>` : ''}
          ${(dtype === 'so' || dtype === 'po') && d.status === 'confirmed' && canWriteDocType(dtype) ? '<button type="button" class="btn-ghost" id="btnDocRecall">弃审</button>' : ''}
          ${(dtype === 'so' || dtype === 'po') && d.status === 'confirmed' && d.gjp_state !== '已完成' && canWriteDocType(dtype) ? '<button type="button" class="btn-ghost" id="btnDocForceDone">强制完成</button>' : ''}
          ${(dtype === 'so' || dtype === 'po') && canWriteDocType(dtype) ? '<button type="button" class="btn-ghost" id="btnDocForceDel">强制删除</button>' : ''}
          <button type="button" class="btn-ghost" id="btnDocPrint">打印</button>
          <button type="button" class="btn-ghost" id="btnDocShareFoot">分享</button>
          ${canWriteDocType(dtype) ? '<button type="button" class="btn-ghost" id="btnDocCopy">复制单据</button>' : ''}
          <button type="button" class="btn-ghost" id="btnDocReload">刷新</button>
        </div>
      </div>`;
  }


  function escAttr(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/"/g, '&quot;')
      .replace(/</g, '&lt;');
  }

  const FOUR_FLOW_KINDS = [
    { key: 'contract', title: '合同流', tip: '订单合同 / 月结对账单', badge: '合同' },
    { key: 'payment', title: '资金流', tip: '客户打款流水 / 回单', badge: '流水' },
    { key: 'invoice', title: '发票流', tip: '发票扫描件 / PDF', badge: '发票' },
  ];

  function fmtAttachSize(sz) {
    sz = Number(sz || 0);
    if (sz >= 1048576) return (sz / 1048576).toFixed(2) + 'MB';
    if (sz >= 1024) return (sz / 1024).toFixed(2) + 'KB';
    return sz + 'B';
  }

  function attachKindOf(a) {
    const k = String((a && (a.kind || a.flow)) || 'other').toLowerCase();
    if (['contract','ht','合同','合同流'].includes(k)) return 'contract';
    if (['payment','fund','money','流水','资金流'].includes(k)) return 'payment';
    if (['invoice','fp','发票','发票流'].includes(k)) return 'invoice';
    return 'other';
  }

  function renderDocAttachCards(atts, docId, canWrite, kind) {
    const rows = (atts || []).filter((a) => attachKindOf(a) === kind);
    if (!rows.length) {
      return '<div class="doc-attach-empty">暂未上传</div>';
    }
    return `<div class="doc-attach-cards">${rows.map((a) => {
      const isImg = String(a.mime || '').startsWith('image/') || /\.(png|jpe?g|gif|webp)$/i.test(a.name || '');
      const thumb = isImg
        ? `<button type="button" class="doc-attach-thumb doc-attach-dl" data-id="${docId}" data-file="${a.id || ''}" title="下载/预览">图</button>`
        : `<button type="button" class="doc-attach-thumb doc-attach-file doc-attach-dl" data-id="${docId}" data-file="${a.id || ''}" title="下载">文</button>`;
      return `<div class="doc-attach-card">
        ${thumb}
        <div class="doc-attach-meta">
          <button type="button" class="link doc-attach-dl" data-id="${docId}" data-file="${a.id || ''}">${escAttr(a.name || '附件')}</button>
          <div class="muted">${fmtAttachSize(a.size)} · ${escAttr(a.uploaded_by || '—')} ${escAttr(a.uploaded_at || '')}</div>
        </div>
        ${canWrite ? `<button type="button" class="link doc-attach-del" data-id="${docId}" data-file="${a.id || ''}">删除</button>` : ''}
      </div>`;
    }).join('')}</div>`;
  }

  function buildFourFlowHtml(d, id, canWrite) {
    const ff = d.four_flow || {};
    const svc = ff.service || {};
    const counts = ff.counts || {};
    const complete = !!ff.complete;
    const showServiceEdit = canWrite;
    const slots = FOUR_FLOW_KINDS.map((k) => {
      const n = Number((counts[k.key] != null ? counts[k.key] : (ff[k.key] || []).length) || 0);
      const ok = n > 0;
      return `<div class="four-flow-slot" data-kind="${k.key}">
        <div class="four-flow-slot-hd">
          <span class="four-flow-badge ${ok ? 'on' : ''}">${k.badge}</span>
          <div>
            <div class="four-flow-slot-title">${k.title}</div>
            <div class="four-flow-slot-tip">${k.tip}</div>
          </div>
          <span class="four-flow-count">${n} 个</span>
        </div>
        ${canWrite ? `<label class="doc-attach-add-btn">+ 添加附件<input type="file" class="doc-flow-pick" data-kind="${k.key}" multiple accept=".doc,.docx,.ppt,.pptx,.xls,.xlsx,.pdf,image/*" hidden /></label>` : ''}
        <p class="doc-attach-hint">单文件≤10M；支持 Word / PPT / Excel / PDF / 图片；最多15个</p>
        ${renderDocAttachCards(d.attachments || ff[k.key] || [], id, canWrite, k.key)}
      </div>`;
    }).join('');
    const waybillHint = !(d.waybill_no || '').trim()
      ? (svc.remark_has_waybill
        ? '<div class="four-flow-warn">备注里疑似有运单号，请填到上方「物流单号」——未填正式单号不算履约完成</div>'
        : '<div class="four-flow-warn">销售单须填写「物流单号」后，四流合一才算齐（避免系统显示完成但货未发出）</div>')
      : '';
    return `<section class="doc-gjp-sec four-flow-sec">
      <h3 class="doc-gjp-sec-title">附件 · 四流合一 <span class="four-flow-status ${complete ? 'ok' : 'miss'}">${complete ? '已齐' : '待补齐'}</span></h3>
      <p class="four-flow-lead">对齐管家婆「单据附件」；泽众加码：合同流 / 资金流 / 发票流分槽管理，服务流看上方物流单号。</p>
      <div class="four-flow-grid">${slots}</div>
      ${waybillHint}
      ${showServiceEdit ? '' : ''}
    </section>`;
  }

  function renderDocAttachList(atts, docId, canWrite) {
    // 兼容旧调用：汇总其他附件
    return renderDocAttachCards(atts, docId, canWrite, 'other');
  }

  function fileToB64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const s = String(reader.result || '');
        const i = s.indexOf(',');
        resolve(i >= 0 ? s.slice(i + 1) : s);
      };
      reader.onerror = () => reject(reader.error || new Error('read fail'));
      reader.readAsDataURL(file);
    });
  }

  async function uploadDocAttaches(docId, files, kind) {
    const list = Array.from(files || []);
    const flow = kind || 'other';
    for (const f of list) {
      if (f.size > 10 * 1024 * 1024) throw new Error(`${f.name} 超过 10M`);
      const content_b64 = await fileToB64(f);
      const j = await api('/api/erp/docs/attach', {
        method: 'POST',
        body: JSON.stringify({ id: docId, name: f.name, mime: f.type || '', content_b64, kind: flow }),
      });
      if (!j.ok) throw new Error(j.error || `上传失败 ${f.name}`);
    }
  }

  async function loadDnLogisticsList() {
    const targets = [$('dnLogisticsList'), $('docShipLogisticsList')].filter(Boolean);
    if (!targets.length) return;
    try {
      const j = await api('/api/erp/archive?kind=logistics');
      const rows = (j && j.ok && j.rows) || [];
      const html = rows.map((r) => `<option value="${escAttr(r.name || r)}"></option>`).join('');
      targets.forEach((dl) => { dl.innerHTML = html; });
    } catch (_) { /* ignore */ }
  }

  let _dnPendingFiles = []; // {kind, file}

  function refreshDnAttachHint() {
    const el = $('dnAttachList');
    if (!el) return;
    if (!_dnPendingFiles.length) {
      el.textContent = '未选择四流附件（保存后写入单据）';
      return;
    }
    const lab = { contract: '合同', payment: '流水', invoice: '发票', other: '其他' };
    el.textContent = _dnPendingFiles.map((x) => `${lab[x.kind] || x.kind}:${x.file.name}`).join('、')
      + `（${_dnPendingFiles.length}/15）`;
  }

  function wireFourFlowUploads(id) {
    document.querySelectorAll('.doc-flow-pick').forEach((inp) => {
      inp.onchange = async () => {
        const files = inp.files;
        if (!files || !files.length) return;
        try {
          await uploadDocAttaches(id, files, inp.dataset.kind || 'other');
          toast('附件已上传');
          openDocDetail(id);
        } catch (e) {
          toast(e.message || '上传失败', 'err');
        } finally {
          inp.value = '';
        }
      };
    });
    loadDnLogisticsList().catch(() => {});
  }

  function buildGjpBillDetailHtml(d, id) {
    const dtype = d.doc_type || '';
    const typeShort = (d.type_label || '').split('（')[0]
      || ({ inbound: '进货单', outbound: '销售单', purchase_return: '进货退货单', sales_return: '销售退货单' }[dtype] || '单据');
    const isIn = dtype === 'inbound' || dtype === 'purchase_return';
    const partnerLab = isIn ? '供应商' : '客户';
    const apArLab = isIn ? '累计应付' : '累计应收';
    const apArHistLab = isIn ? '以往应付' : '以往应收';
    const whLab = isIn ? '入库仓库' : '出库仓库';
    const amtLab = isIn ? '实购金额' : '实销金额';
    const stLabel = statusText(d.status, d);
    const stCls = (stLabel === '已过账' || (d.status === 'confirmed' && !d.gjp_state))
      ? 'status-posted'
      : statusCls(d.gjp_state || d.status);
    const lines = d.lines || [];
    let sumQty = 0;
    let sumAmt = 0;
    let sumPre = 0;
    const skuSet = new Set();
    const parentOrder = String(d.ref_doc_no || '').trim();
    const rowHtml = lines.map((ln, i) => {
      const disc = ln.discount != null ? Number(ln.discount) : 1;
      let dprice = ln.discount_price != null ? Number(ln.discount_price) : NaN;
      if (!(dprice > 0)) dprice = Number(ln.price || 0) * (disc || 1);
      const amt = ln.amount != null && Number(ln.amount) !== 0
        ? Number(ln.amount)
        : Number(ln.qty || 0) * dprice;
      const qty = Number(ln.qty || 0);
      sumQty += qty;
      sumAmt += amt;
      sumPre += qty * Number(ln.price || 0);
      if (ln.sku) skuSet.add(String(ln.sku));
      const fromOrder = String(ln.ref_doc_no || parentOrder || '').trim();
      const ding = fromOrder
        ? `<span class="doc-line-ding" title="来自订单 ${fromOrder}">订</span>`
        : '';
      const gift = (ln.is_gift || ln.gift) ? '是' : '否';
      const img = ln.image_url || ln.thumb || '';
      const imgCell = img
        ? `<img class="doc-line-thumb" src="${img}" alt="" />`
        : '<span class="doc-line-thumb-ph">—</span>';
      const linkNo = fromOrder
        ? `<button type="button" class="link bill-ref-jump" data-no="${fromOrder}">${fromOrder}</button>`
        : '—';
      const note = ln.note || ln.remark || '';
      return `<tr>
        <td class="doc-line-idx">${ding}<span>${i + 1}</span></td>
        <td class="doc-line-img">${imgCell}</td>
        <td><span class="doc-link">${ln.sku || ''}</span></td>
        <td><span class="doc-link">${ln.product_name || ln.name || ''}</span></td>
        <td>${gift}</td>
        <td>${ln.batch || '—'}</td>
        <td>${ln.unit || '—'}</td>
        <td class="num">${qty.toLocaleString('zh-CN')}</td>
        <td>${ln.aux_unit || '—'}</td>
        <td class="num">${money(dprice)}</td>
        <td class="num">${money(amt)}</td>
        <td>${linkNo}</td>
        <td>${note || '—'}</td>
      </tr>`;
    }).join('');
    const emptyMsg = lines.length
      ? ''
      : '<tr><td colspan="13"><div class="empty">暂无商品明细</div></td></tr>';
    const footRow = lines.length
      ? `<tr class="doc-sum-row"><td colspan="7"><strong>合计</strong></td><td class="num"><strong>${sumQty.toLocaleString('zh-CN')}</strong></td><td></td><td></td><td class="num"><strong>${money(sumAmt)}</strong></td><td colspan="2"></td></tr>`
      : '';
    const paid = Number(d.paid_amt || d.deposit_amt || 0);
    const orderAmt = Number(d.total_amt != null ? d.total_amt : sumAmt);
    const due = Math.max(0, orderAmt - paid);
    const discountAll = d.discount_amt != null ? Number(d.discount_amt) : Math.max(0, sumPre - orderAmt);
    const feeTotal = Number(d.fee_total || 0);
    const ship = d.shipping || {};
    const waybillShow = d.waybill_no || '';
    const logisticsShow = d.logistics_name || '';
    const remarkWaybill = (() => {
      const m = String(d.remark || '').match(/(?:sf|yt|zt|yd|tt|jd|sto)\d{8,}/i);
      return m ? m[0] : '';
    })();
    const canWrite = canWriteDocType(dtype);
    const posted = d.status === 'confirmed';
    const draft = d.status === 'draft';
    const notRed = !['已红冲', '红冲单'].includes(String(d.gjp_state || ''));
    const canPay = dtype === 'inbound' && posted && notRed && canWriteDocType('payment');
    const canRecv = dtype === 'outbound' && posted && notRed && canWriteDocType('receipt');
    const canReturn = (((dtype === 'inbound') && canWriteDocType('purchase_return'))
      || ((dtype === 'outbound') && canWriteDocType('sales_return')))
      && posted && notRed;
    const canRed = posted && notRed && canWrite
      && ['outbound', 'inbound', 'sales_return', 'purchase_return'].includes(dtype);
    const payDate = d.pay_date || d.payment_date || d.doc_date || '—';
    const shipAddr = d.ship_address || ship.receiver_address || '—';
    const amtSalesLab = isIn ? '实际进货额' : '实际销售额';
    const settleRecvLab = isIn ? '应付金额' : '应收金额';
    const settlePaidLab = isIn ? '已付金额' : '已收金额';
    const settleDueLab = isIn ? '待付金额' : '待收金额';
    const settleEmpty = isIn ? '暂未添加任何付款信息' : '暂未添加任何收款信息';
    const moreItemsPosted = `
      <button type="button" data-act="export" data-id="${id}">导出</button>
      <button type="button" data-act="label-print" data-id="${id}">标签打印</button>
      <button type="button" data-act="share" data-id="${id}">分享</button>
      <button type="button" data-act="copy" data-id="${id}">复制单据</button>
      <button type="button" data-act="force-edit" data-id="${id}">强制修改</button>
      <button type="button" data-act="force-delete" data-id="${id}">强制删除</button>
      ${canRed ? `<button type="button" data-act="red" data-id="${id}">红冲</button>` : ''}`;
    const moreItemsDraft = `
      <button type="button" data-act="export" data-id="${id}">导出</button>
      <button type="button" data-act="share" data-id="${id}">分享</button>
      <button type="button" data-act="copy" data-id="${id}">复制单据</button>
      <button type="button" data-act="force-delete" data-id="${id}">删除</button>`;
    const rightActions = draft && canWrite
      ? `<button type="button" class="btn-red" id="btnDocConfirm">过账</button>
         <button type="button" class="btn-ghost" id="btnDocEdit">编辑</button>
         <span class="doc-more-wrap">
           <button type="button" class="btn-ghost doc-more-btn" id="btnDocMore">更多</button>
           <div class="doc-more-menu" hidden>${moreItemsDraft}</div>
         </span>
         <button type="button" class="btn-ghost" id="btnDocPrint">打印</button>`
      : `<span class="doc-more-wrap">
           <button type="button" class="btn-ghost doc-more-btn" id="btnDocMore">更多</button>
           <div class="doc-more-menu" hidden>${posted ? moreItemsPosted : moreItemsDraft}</div>
         </span>
         <button type="button" class="btn-ghost" id="btnDocPrint">打印</button>
         ${canReturn ? '<button type="button" class="btn-ghost" id="btnDocReturn">退货</button>' : ''}
         ${canPay ? '<button type="button" class="btn-red" id="btnDocPayment">付款</button>' : ''}
         ${canRecv ? '<button type="button" class="btn-red" id="btnDocReceipt">收款</button>' : ''}`;
    const hiddenActs = `
      ${canRed ? '<button type="button" id="btnDocRed" hidden>红冲</button>' : ''}
      ${canWrite ? '<button type="button" id="btnDocForceDel" hidden>强制删除</button>' : ''}
      ${canWrite ? '<button type="button" id="btnDocCopy" hidden>复制</button>' : ''}
      <button type="button" id="btnDocShareFoot" hidden>分享</button>
      <button type="button" id="btnDocReload" hidden>刷新</button>`;
    return `
      <div class="doc-gjp-hd">
        <div class="doc-gjp-hd-left">
          <span class="doc-status-pill ${stCls}">${stLabel}</span>
          <h2 class="doc-gjp-title">${typeShort}：${d.doc_no || ''}</h2>
        </div>
        <div class="doc-gjp-hd-right">
          <div class="doc-gjp-sub">
            <span>制单人：${d.created_by || '—'}</span>
            <span>制单日期：${fmtDocCreatedAt(d)}</span>
          </div>
          <div class="doc-gjp-hd-links">
            <button type="button" class="link-muted" id="btnDocOpLog">操作日志</button>
            <button type="button" class="link-muted" id="btnDocLinkQuery">单据联查</button>
            <button type="button" class="link-muted" id="btnDocPrev" ${_docDetailNav.idx <= 0 ? 'disabled' : ''}>＜ 上一单</button>
            <button type="button" class="link-muted" id="btnDocNext" ${_docDetailNav.idx < 0 || _docDetailNav.idx >= _docDetailNav.ids.length - 1 ? 'disabled' : ''}>下一单 ＞</button>
          </div>
        </div>
      </div>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">基本信息</h3>
        <div class="doc-gjp-grid doc-gjp-grid-4">
          <div><span class="lab">业务日期</span><span>${d.doc_date || '—'}</span></div>
          <div><span class="lab">业务员</span><span class="doc-link">${d.salesman || d.salesperson || d.created_by || '—'}</span></div>
          <div><span class="lab">${partnerLab}</span><span class="doc-link">${d.partner_name || '—'}</span></div>
          <div><span class="lab">${apArLab}</span><span class="doc-link" id="docPartnerBal">—</span></div>
          <div><span class="lab">${whLab}</span><span class="doc-link">${d.warehouse || '—'}</span></div>
          <div><span class="lab">收货地址</span><span>${shipAddr}</span></div>
          <div><span class="lab">${isIn ? '付款日期' : '收款日期'}</span><span>${payDate}</span></div>
          <div><span class="lab">备注</span><span class="doc-remark">${d.remark || '—'}</span></div>
          <div><span class="lab">${apArHistLab}</span><span class="doc-link" id="docPartnerBalPrev">—</span></div>
          <div><span class="lab">${isIn ? '验收反馈' : '验货意见'}</span><span>${d.accept_note || d.qc_note || '—'}</span></div>
          <div><span class="lab">最迟还款日期</span><span>${d.due_date || d.pay_due_date || '—'}</span></div>
          <div><span class="lab">交货日期</span><span>${d.delivery_date || '—'}</span></div>
        </div>
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">商品信息</h3>
        <div class="table-wrap">
          <table class="gjp doc-gjp-lines">
            <thead><tr>
              <th>序号</th><th>商品图片</th><th>商品编号</th><th>商品名称</th><th>是否赠品</th>
              <th>批次</th><th>所选单位</th><th>数量</th><th>辅助单位</th>
              <th>折后单价</th><th>金额(元)</th><th>关联单据</th><th>商品备注</th>
            </tr></thead>
            <tbody>${rowHtml || emptyMsg}${footRow}</tbody>
          </table>
        </div>
        <div class="doc-gjp-sumbar">
          <span>${amtSalesLab}：<strong class="amt-red">¥${money(orderAmt)}</strong>
            <span class="muted">（折前金额：¥${money(sumPre || orderAmt)}）</span></span>
          <span>品类合计：${skuSet.size || lines.length}</span>
          <span>订金：¥${money(paid)}</span>
          <span>整单优惠合计：¥${money(discountAll)}</span>
          <label class="doc-alloc-off"><input type="checkbox" disabled /> 不分摊</label>
        </div>
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">费用信息</h3>
        <p class="doc-fee-note">注：“我方垫付”影响应收款增加；“对方垫付”影响应收款减少；“我方自付”不影响应收款</p>
        ${feeTotal > 0
          ? `<div class="doc-gjp-settle"><div><span class="lab">费用合计</span><strong>¥${money(feeTotal)}</strong></div></div>`
          : '<p class="doc-empty-hint">暂未添加任何费用信息</p>'}
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">结算信息</h3>
        <div class="doc-gjp-settle">
          <div><span class="lab">${settleRecvLab}</span><strong class="amt-red">¥${money(orderAmt)}</strong></div>
          <div><span class="lab">${settlePaidLab}</span><strong>¥${money(paid)}</strong></div>
          <div><span class="lab">${settleDueLab}</span><strong class="amt-red">¥${money(due)}</strong></div>
        </div>
        ${paid <= 0 ? `<p class="doc-empty-hint">${settleEmpty}</p>` : ''}
      </section>
      <section class="doc-gjp-sec">
        <h3 class="doc-gjp-sec-title">物流信息</h3>
        <div class="doc-ship-block">
          <div class="doc-ship-row">
            <span class="lab">物流信息：</span>
            <input id="docShipLogistics" list="docShipLogisticsList" value="${escAttr(logisticsShow)}" placeholder="物流公司" ${canWrite ? '' : 'readonly'} />
            <datalist id="docShipLogisticsList"></datalist>
            <input id="docShipWaybill" value="${escAttr(waybillShow)}" placeholder="物流单号" ${canWrite ? '' : 'readonly'} />
            ${canWrite ? `<button type="button" class="link" id="btnDocShipSave" data-id="${id}">保存</button>` : ''}
            ${!waybillShow && remarkWaybill ? `<span class="doc-ship-hint">备注疑似运单 <button type="button" class="link" id="btnDocShipFromRemark" data-wb="${escAttr(remarkWaybill)}">${remarkWaybill}</button>，点一下填入</span>` : ''}
          </div>
          <div class="doc-gjp-grid doc-gjp-grid-4">
            <div><span class="lab">代收客户</span>
              <input id="docShipCodPartner" value="${escAttr(ship.cod_partner || '')}" ${canWrite ? '' : 'readonly'} /></div>
            <div><span class="lab">代收金额</span>
              <input id="docShipCodAmt" type="number" step="0.01" value="${Number(ship.cod_amt || 0)}" ${canWrite ? '' : 'readonly'} /></div>
            <div><span class="lab">手续费(元)</span>
              <input id="docShipCodFee" type="number" step="0.01" value="${Number(ship.cod_fee || 0)}" ${canWrite ? '' : 'readonly'} /></div>
            <div><span class="lab">收货人</span>
              <input id="docShipReceiver" value="${escAttr(ship.receiver || '')}" ${canWrite ? '' : 'readonly'} /></div>
            <div><span class="lab">收货电话</span>
              <input id="docShipPhone" value="${escAttr(ship.receiver_phone || '')}" ${canWrite ? '' : 'readonly'} /></div>
            <div><span class="lab">收货地区</span>
              <input id="docShipRegion" value="${escAttr(ship.receiver_region || '')}" ${canWrite ? '' : 'readonly'} /></div>
            <div class="span-2"><span class="lab">详细地址</span>
              <input id="docShipAddress" value="${escAttr(ship.receiver_address || '')}" ${canWrite ? '' : 'readonly'} /></div>
          </div>
        </div>
      </section>
      ${buildFourFlowHtml(d, id, canWrite)}
      <div class="doc-gjp-bill-foot">
        <div class="doc-gjp-bill-foot-bar">
          <div class="doc-gjp-foot-left">
            ${canWrite ? `<button type="button" class="btn-ghost" id="btnDocNewSame">新增</button>` : ''}
            <button type="button" class="btn-ghost" id="btnDocBackList">返回列表</button>
            <button type="button" class="btn-ghost" id="btnDocClose">关闭</button>
          </div>
          <div class="doc-gjp-foot-actions">${rightActions}${hiddenActs}</div>
        </div>
      </div>`;
  }

  function partnerIsSupplier(docType) {
    const t = String(docType || '');
    return t === 'po' || t === 'inbound' || t === 'purchase_return' || t === 'payment';
  }

  /** 经营历程 / 业务草稿：对齐管家婆全类型流水列 */
  function isHistoryDocsList() {
    const tab = String(activeTab || '');
    if (tab === 'docs:history' || tab === 'docs:drafts') return true;
    const lab = String(docsLabel || '');
    return lab.includes('经营历程') || lab.includes('业务草稿');
  }

  function docsListColSpan(listType, fullOps) {
    if (!fullOps) return 13;
    if (!listType && isHistoryDocsList()) return 16;
    const map = {
      inbound: 14, outbound: 24, sales_return: 14, purchase_return: 13,
      receipt: 22, payment: 22, so: 13, po: 12,
      pre_receipt: 13, pre_payment: 13, writeoff: 12,
      other_in: 13, other_out: 13, stock_transfer: 13,
      other_expense: 12, other_income: 12,
      transfer: 12, acct_adjust: 11, voucher: 11,
      stock_adjust: 14, stock_check: 14,
    };
    return map[listType] || 11;
  }


  function soDocsColumns(offset) {
    const off = Number(offset || 0);
    const ET = window.ErpTable || {};
    const esc = ET.escapeHtml || ((s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])));
    const moneyFmt = ET.fmtMoney || money;
    const tag = ET.statusTag || ((t) => esc(t));
    // 左冻最多 2 列：复选 + 单据编号；操作列不右冻，随表横滑
    return [
      {
        key: '_check', title: '', colLabel: '选择', width: 56, align: 'center', fixed: 'left', html: true,
        headHtml: '<span class="erp-th-check-wrap"><button type="button" class="erp-col-gear" id="docsColGear" title="列配置" aria-label="列配置">⚙</button><input type="checkbox" id="docsCheckAll" title="全选"/></span>',
        render: (_v, r) => `<input type="checkbox" class="doc-check" data-id="${r.id}"/>`,
      },
      {
        key: 'doc_no', title: '单据编号', width: 160, fixed: 'left', html: true, sortKey: 'doc_no', sortType: 'text',
        render: (_v, r) => docNoLink(r.id, r.doc_no),
      },
      {
        key: '_seq', title: '序号', width: 50, align: 'center',
        render: (_v, _r, i) => String(i + 1 + off),
      },
      { key: 'doc_date', title: '业务日期', width: 110, sortKey: 'doc_date', sortType: 'date' },
      {
        key: 'remark', title: '单据备注', width: 160, ellipsis: true, tdClass: 'docs-remark-cell',
        sortKey: 'remark', sortType: 'text',
        titleValue: (r) => r.remark || '',
      },
      {
        key: 'status', title: '状态', width: 90, align: 'center', html: true, sortKey: '_status', sortType: 'text',
        render: (_v, r) => tag(statusText(r.status, r)),
      },
      {
        key: 'partner_name', title: '客户名称', width: 240, ellipsis: true,
        sortKey: 'partner_name', sortType: 'text',
        titleValue: (r) => r.partner_name || '',
      },
      {
        key: 'total_amt', title: '订货金额', width: 110, align: 'right', sortKey: 'total_amt', sortType: 'number',
        render: (_v, r) => moneyFmt(r.total_amt),
      },
      { key: 'warehouse', title: '出库仓库', width: 110, sortKey: 'warehouse', sortType: 'text' },
      {
        key: 'salesperson', title: '业务员', width: 100, sortKey: '_salesperson', sortType: 'text',
        render: (_v, r) => r.salesperson || r.created_by || '',
      },
      {
        key: 'total_qty', title: '订货数量', width: 90, align: 'right', sortKey: 'total_qty', sortType: 'number',
        render: (_v, r) => Number(r.total_qty || 0).toLocaleString('zh-CN'),
      },
      {
        key: 'paid_amt', title: '收款金额', width: 110, align: 'right', sortKey: 'paid_amt', sortType: 'number',
        render: (_v, r) => moneyFmt(r.paid_amt != null ? r.paid_amt : (r.deposit_amt || 0)),
      },
      {
        key: '_ops', title: '操作', width: 180, html: true, tdClass: 'docs-ops-cell',
        render: (_v, r) => {
          if (String(docsStatus || '') === 'draft' && String(r.status || '') === 'draft') {
            return buildDraftAuditOpsHtml(r);
          }
          return buildOrderOpsHtml(r, 'so');
        },
      },
    ];
  }

  function renderSoDocsTable(rows, opts) {
    opts = opts || {};
    const ET = window.ErpTable;
    const table = $('docsTable');
    if (!ET || !ET.renderTable || !table) return false;
    closeFloatingMoreMenus();
    const list = rows || [];
    ET.renderTable('docsTable', soDocsColumns(opts.offset || 0), list, {
      headRowId: 'docsTableHead',
      emptyText: '暂无单据',
      rowAttrs: (r) => ({ 'data-doc-id': String(r.id) }),
    });
    table.classList.add('gjp', 'erp-table');
    return true;
  }

  function poDocsColumns(offset) {
    const off = Number(offset || 0);
    const ET = window.ErpTable || {};
    const esc = ET.escapeHtml || ((s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])));
    const moneyFmt = ET.fmtMoney || money;
    const tag = ET.statusTag || ((t) => esc(t));
    // 左冻最多 2 列：复选 + 单据编号；操作列不右冻（与销售订单同一套）
    return [
      {
        key: '_check', title: '', colLabel: '选择', width: 56, align: 'center', fixed: 'left', html: true,
        headHtml: '<span class="erp-th-check-wrap"><button type="button" class="erp-col-gear" id="docsColGear" title="列配置" aria-label="列配置">⚙</button><input type="checkbox" id="docsCheckAll" title="全选"/></span>',
        render: (_v, r) => `<input type="checkbox" class="doc-check" data-id="${r.id}"/>`,
      },
      {
        key: 'doc_no', title: '单据编号', width: 160, fixed: 'left', html: true, sortKey: 'doc_no', sortType: 'text',
        render: (_v, r) => docNoLink(r.id, r.doc_no),
      },
      {
        key: '_seq', title: '序号', width: 50, align: 'center',
        render: (_v, _r, i) => String(i + 1 + off),
      },
      { key: 'warehouse', title: '入库仓库', width: 110, sortKey: 'warehouse', sortType: 'text' },
      {
        key: 'remark', title: '单据备注', width: 160, ellipsis: true, tdClass: 'docs-remark-cell',
        sortKey: 'remark', sortType: 'text',
        titleValue: (r) => r.remark || '',
      },
      { key: 'doc_date', title: '业务日期', width: 110, sortKey: 'doc_date', sortType: 'date' },
      {
        key: 'status', title: '状态', width: 90, align: 'center', html: true, sortKey: '_status', sortType: 'text',
        render: (_v, r) => tag(statusText(r.status, r)),
      },
      {
        key: 'salesperson', title: '业务员', width: 100, sortKey: '_salesperson', sortType: 'text',
        render: (_v, r) => r.salesperson || r.created_by || '',
      },
      {
        key: 'partner_name', title: '供应商', width: 240, ellipsis: true,
        sortKey: 'partner_name', sortType: 'text',
        titleValue: (r) => r.partner_name || '',
      },
      {
        key: 'total_qty', title: '订货数量', width: 90, align: 'right', sortKey: 'total_qty', sortType: 'number',
        render: (_v, r) => Number(r.total_qty || 0).toLocaleString('zh-CN'),
      },
      {
        key: 'total_amt', title: '订货金额', width: 110, align: 'right', sortKey: 'total_amt', sortType: 'number',
        render: (_v, r) => moneyFmt(r.total_amt),
      },
      {
        key: '_ops', title: '操作', width: 180, html: true, tdClass: 'docs-ops-cell',
        render: (_v, r) => {
          if (String(docsStatus || '') === 'draft' && String(r.status || '') === 'draft') {
            return buildDraftAuditOpsHtml(r);
          }
          return buildOrderOpsHtml(r, 'po');
        },
      },
    ];
  }

  function renderPoDocsTable(rows, opts) {
    opts = opts || {};
    const ET = window.ErpTable;
    const table = $('docsTable');
    if (!ET || !ET.renderTable || !table) return false;
    closeFloatingMoreMenus();
    const list = rows || [];
    ET.renderTable('docsTable', poDocsColumns(opts.offset || 0), list, {
      headRowId: 'docsTableHead',
      emptyText: '暂无单据',
      rowAttrs: (r) => ({ 'data-doc-id': String(r.id) }),
    });
    table.classList.add('gjp', 'erp-table');
    return true;
  }

  function fmtDocsRows(rows, tbody, opts) {
    opts = opts || {};
    const fullOps = opts.fullOps === true; // 单据列表：勾选 + 生成/更多（首页「我的单据」仍用简版）
    const listTypeEarly = opts.docType || docsType || '';
    if (fullOps && listTypeEarly === 'so' && renderSoDocsTable(rows, opts)) {
      bindDocsListRowActions(tbody, 'so', true);
      return;
    }
    if (fullOps && listTypeEarly === 'po' && renderPoDocsTable(rows, opts)) {
      bindDocsListRowActions(tbody, 'po', true);
      return;
    }
    closeFloatingMoreMenus();
    tbody.innerHTML = '';
    const listType = opts.docType || docsType || '';
    const historyMode = fullOps && !listType && isHistoryDocsList();
    const homeCols = !fullOps; // 工作台「我的单据」13 列对齐管家婆
    const cols = docsListColSpan(listType, fullOps);
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="${cols}"><div class="empty">暂无单据</div></td></tr>`;
      return;
    }
    const isOrderList = fullOps && (listType === 'so' || listType === 'po');
    rows.forEach((r, i) => {
      const tr = document.createElement('tr');
      let opsHtml;
      if (fullOps && String(docsStatus || '') === 'draft' && String(r.status || '') === 'draft') {
        opsHtml = buildDraftAuditOpsHtml(r);
      } else if (isOrderList) {
        opsHtml = buildOrderOpsHtml(r, listType);
      } else if (fullOps && listType) {
        opsHtml = buildBillOpsHtml(r, listType);
      } else {
        opsHtml = `<button type="button" class="link doc-open" data-id="${r.id}">查看</button>`;
      }
      const checkTd = fullOps
        ? `<td><input type="checkbox" class="doc-check" data-id="${r.id}"/></td>`
        : '';
      const payDate = r.pay_date || r.payment_date || r.doc_date || '';
      if (homeCols) {
        const dt = r.doc_type || '';
        const isSup = partnerIsSupplier(dt);
        const st = statusText(r.status, r);
        const stCls = statusCls(r.gjp_state || r.status);
        const pill = (st === '草稿' || st === '未过账')
          ? `<span class="status-pill status-unposted">${st === '草稿' ? '未过账' : st}</span>`
          : `<span class="${stCls}">${st}</span>`;
        tr.innerHTML = `
          <td>${i + 1}</td>
          <td>${docNoLink(r.id, r.doc_no)}</td>
          <td>${(r.type_label || r.doc_type || '').split('（')[0]}</td>
          <td>${r.doc_date || ''}</td>
          <td class="cell-ellipsis" title="${String(isSup ? '' : (r.partner_name || '')).replace(/"/g,'&quot;')}">${isSup ? '' : (r.partner_name || '')}</td>
          <td class="cell-ellipsis" title="${String(isSup ? (r.partner_name || '') : '').replace(/"/g,'&quot;')}">${isSup ? (r.partner_name || '') : ''}</td>
          <td>${r.member_name || ''}</td>
          <td>${r.salesperson || ''}</td>
          <td>${r.created_by || ''}</td>
          <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
          <td class="num">${money(r.total_amt)}</td>
          <td>${pill}</td>
          <td>${opsHtml}</td>`;
        tr.style.cursor = 'pointer';
        tr.title = '双击打开单据';
        tr.ondblclick = () => openDocDetail(Number(r.id)).catch((e) => toast(e.message || '打开失败', 'err'));
      } else {
      const remTd = `<td class="docs-remark-cell cell-ellipsis" title="${String(r.remark || '').replace(/"/g, '&quot;')}">${r.remark || ''}</td>`;
      const stTd = `<td class="${statusCls(r.gjp_state || r.status)}">${statusText(r.status, r)}</td>`;
      const partnerTd = `<td class="cell-ellipsis" title="${String(r.partner_name || '').replace(/"/g, '&quot;')}">${r.partner_name || ''}</td>`;
      const seq = i + 1 + Number(opts.offset || 0);
      if (listType === 'inbound') {
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${r.doc_date || ''}</td>
        ${remTd}
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${stTd}
        ${partnerTd}
        <td>${r.warehouse || ''}</td>
        <td>${r.salesperson || ''}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${payDate}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'outbound') {
        const srcLab = billSourceLabel(r);
        // 管家婆空账户/过账人显示「-」，不用空白格
        const acctLab = String(r.settle_account || r.account || r.pay_account || '').trim() || '-';
        const posterLab = String(r.poster || r.confirmed_by || '').trim() || '-';
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${remTd}
        <td>${r.doc_date || ''}</td>
        ${stTd}
        ${partnerTd}
        <td>${r.salesperson || r.created_by || ''}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td class="num">${money(r.cost_total)}</td>
        <td class="num">${money(r.fee_total)}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.pay_date || r.payment_date || ''}</td>
        <td class="num">${money(r.paid_amt != null ? r.paid_amt : (r.deposit_amt || 0))}</td>
        <td>${r.warehouse || ''}</td>
        <td class="num">${money(r.discount_amt != null ? r.discount_amt : (r.preferential_amt || 0))}</td>
        <td class="num">${money(r.profit_amt != null ? r.profit_amt : (Number(r.total_amt || 0) - Number(r.cost_total || 0) - Number(r.fee_total || 0)))}</td>
        <td>${String(r.created_at || '').replace('T', ' ').slice(0, 16)}</td>
        <td>${srcLab}</td>
        <td>${acctLab}</td>
        <td title="${String(r.ref_doc_no || '').replace(/"/g, '&quot;')}">${r.ref_doc_no || ''}</td>
        <td>${r.created_by || ''}</td>
        <td>${posterLab}</td>
        <td class="docs-ops-cell">${opsHtml}</td>`;
      } else if (listType === 'sales_return') {
        // 管家婆销售退货：对齐销售单主列 + 退货数量/金额 + 入库仓/来源单
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${remTd}
        <td>${r.doc_date || ''}</td>
        ${stTd}
        ${partnerTd}
        <td>${r.salesperson || r.created_by || ''}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.warehouse || ''}</td>
        <td title="${String(r.ref_doc_no || '').replace(/"/g, '&quot;')}">${r.ref_doc_no || ''}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'purchase_return') {
        // 管家婆进货退货：对齐进货单主列 + 退货数量/金额 + 出库仓/来源单/制单人
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${r.doc_date || ''}</td>
        ${remTd}
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${stTd}
        ${partnerTd}
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.warehouse || ''}</td>
        <td title="${String(r.ref_doc_no || '').replace(/"/g, '&quot;')}">${r.ref_doc_no || ''}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'po') {
        // 密度表走 ErpTable.renderTable（见 renderPoDocsTable）；此分支不应再拼行
        tr.innerHTML = `${checkTd}<td>${seq}</td><td colspan="10"></td>`;
      } else if (listType === 'so') {
        // 密度表走 ErpTable.renderTable（见 renderSoDocsTable）；此分支不应再拼行
        tr.innerHTML = `${checkTd}<td>${seq}</td><td colspan="11"></td>`;
      } else if (listType === 'receipt' || listType === 'payment') {
        // 对齐管家婆收款/付款全列：结算单据数·分摊·此前已收/付·收款/付款信息
        const isPay = listType === 'payment';
        const balRow = (typeof partnerBalByName !== 'undefined' && partnerBalByName[String(r.partner_name || '')]) || {};
        const opening = Number(balRow.opening != null ? balRow.opening : (r.opening_balance != null ? r.opening_balance : 0));
        const accum = Number(balRow.balance != null ? balRow.balance : (r.partner_balance != null ? r.partner_balance : 0));
        const settleType = r.settle_type || r.settlement_type || (isPay ? '进货付款' : '销售收款');
        const disc = r.discount_amt != null ? r.discount_amt : (r.preferential_amt != null ? r.preferential_amt : (r.fee_total || 0));
        const billQty = Number(r.settle_bill_qty != null ? r.settle_bill_qty : (r.total_qty > 0 ? r.total_qty : 1));
        const docQty = Number(r.doc_qty != null ? r.doc_qty : billQty);
        const billAmt = Number(r.bill_amt != null ? r.bill_amt : r.total_amt || 0);
        const alloc = Number(r.alloc_amt != null ? r.alloc_amt : r.total_amt || 0);
        const prevPaid = Number(r.prev_paid_amt != null ? r.prev_paid_amt : (r.paid_before != null ? r.paid_before : 0));
        const prevRemain = Number(r.prev_remain_amt != null ? r.prev_remain_amt : Math.max(billAmt - prevPaid, 0));
        const payInfo = r.product_hint || r.pay_info || r.account || r.pay_account || r.settle_account || '';
        if (isPay) {
          // 管家婆付款：金额靠前，再期初/累计
          tr.innerHTML = `
          ${checkTd}
          <td>${seq}</td>
          <td>${docNoLink(r.id, r.doc_no)}</td>
          <td>${r.doc_date || ''}</td>
          ${stTd}
          <td>${r.partner_name || ''}</td>
          <td class="num">${money(r.total_amt)}</td>
          <td class="num">${money(opening)}</td>
          <td class="num">${money(accum)}</td>
          <td>${r.salesperson || r.created_by || ''}</td>
          <td>${settleType}</td>
          <td class="num">${billQty.toLocaleString('zh-CN')}</td>
          <td class="num">${docQty.toLocaleString('zh-CN')}</td>
          <td class="num">${money(billAmt)}</td>
          <td class="num">${money(alloc)}</td>
          <td class="num">${money(prevPaid)}</td>
          <td class="num">${money(prevRemain)}</td>
          <td class="num">${money(disc)}</td>
          <td title="${String(payInfo).replace(/"/g, '&quot;')}">${payInfo}</td>
          <td>${String(r.created_at || r.doc_date || '').replace('T', ' ').slice(0, 16)}</td>
          ${remTd}
          <td>${opsHtml}</td>`;
        } else {
          // 管家婆收款：期初/累计在前，收款信息后再收款金额
          tr.innerHTML = `
          ${checkTd}
          <td>${seq}</td>
          <td>${docNoLink(r.id, r.doc_no)}</td>
          <td>${r.doc_date || ''}</td>
          ${stTd}
          <td>${r.partner_name || ''}</td>
          <td class="num">${money(opening)}</td>
          <td class="num">${money(accum)}</td>
          <td>${r.salesperson || r.created_by || ''}</td>
          <td>${settleType}</td>
          <td class="num">${billQty.toLocaleString('zh-CN')}</td>
          <td class="num">${docQty.toLocaleString('zh-CN')}</td>
          <td class="num">${money(billAmt)}</td>
          <td class="num">${money(alloc)}</td>
          <td class="num">${money(prevPaid)}</td>
          <td class="num">${money(prevRemain)}</td>
          <td class="num">${money(disc)}</td>
          <td title="${String(payInfo).replace(/"/g, '&quot;')}">${payInfo}</td>
          <td class="num">${money(r.total_amt)}</td>
          <td>${String(r.created_at || r.doc_date || '').replace('T', ' ').slice(0, 16)}</td>
          ${remTd}
          <td>${opsHtml}</td>`;
        }
      } else if (listType === 'pre_receipt' || listType === 'pre_payment') {
        const isPay = listType === 'pre_payment';
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${r.partner_name || ''}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.salesperson || r.created_by || ''}</td>
        <td>${r.account || r.pay_account || r.settle_account || ''}</td>
        <td>${String(r.created_at || r.doc_date || '').replace('T', ' ').slice(0, 16)}</td>
        ${remTd}
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'writeoff') {
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${r.partner_name || ''}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.salesperson || r.created_by || ''}</td>
        ${remTd}
        <td>${String(r.created_at || r.doc_date || '').replace('T', ' ').slice(0, 16)}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'other_in' || listType === 'other_out') {
        const hint = String(r.product_hint || '').replace(/</g, '&lt;');
        const costVal = r.cost_total != null ? r.cost_total : r.total_amt;
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${remTd}
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${r.warehouse || ''}</td>
        <td title="${hint}">${hint || '—'}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(costVal)}</td>
        <td>${r.salesperson || ''}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'stock_transfer') {
        const hint = String(r.product_hint || '').replace(/</g, '&lt;');
        const costVal = r.cost_total != null ? r.cost_total : r.total_amt;
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${remTd}
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${r.warehouse || ''}</td>
        <td>${r.warehouse_to || ''}</td>
        <td title="${hint}">${hint || '—'}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(costVal)}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'other_expense' || listType === 'other_income') {
        // 管家婆其他费用/收入单：单号/日期/状态/金额/业务员/备注/制单人
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.salesperson || ''}</td>
        ${remTd}
        <td>${String(r.created_at || '').replace('T', ' ').slice(0, 16)}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'transfer') {
        // 管家婆账户转款：转出/转入账户 + 金额
        const fromAcct = r.warehouse || r.account || r.pay_account || r.from_account || '';
        const toAcct = r.warehouse_to || r.to_account || r.settle_account || r.partner_name || '';
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${fromAcct}</td>
        <td>${toAcct}</td>
        <td class="num">${money(r.total_amt)}</td>
        ${remTd}
        <td>${String(r.created_at || '').replace('T', ' ').slice(0, 16)}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'acct_adjust' || listType === 'voucher') {
        const acct = r.account || r.pay_account || r.warehouse || r.partner_name || '';
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${acct}</td>
        <td class="num">${money(r.total_amt)}</td>
        ${remTd}
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (listType === 'stock_adjust' || listType === 'stock_check') {
        const hint = String(r.product_hint || '').replace(/</g, '&lt;');
        const costVal = r.cost_total != null ? r.cost_total : r.total_amt;
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        ${remTd}
        <td>${r.doc_date || ''}</td>
        ${stTd}
        <td>${r.warehouse || ''}</td>
        <td title="${hint}">${hint || '—'}</td>
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(costVal)}</td>
        <td>${r.salesperson || ''}</td>
        <td>${r.created_by || ''}</td>
        <td>${opsHtml}</td>`;
      } else if (historyMode) {
        // 管家婆经营历程：出货仓库/类型/单号/业务员/日期/客户/备注/数量金额/制单过账/供应商
        const dt = r.doc_type || '';
        const isSup = partnerIsSupplier(dt);
        const postAt = String(r.confirmed_at || r.posted_at || '').replace('T', ' ').slice(0, 19);
        const createdAt = String(r.created_at || '').replace('T', ' ').slice(0, 19);
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${isSup ? '' : (r.warehouse || '')}</td>
        <td>${(r.type_label || r.doc_type || '').split('（')[0]}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${r.salesperson || ''}</td>
        <td>${r.doc_date || ''}</td>
        <td>${isSup ? '' : (r.partner_name || '')}</td>
        ${remTd}
        <td class="num">${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.total_amt)}</td>
        <td>${r.created_by || ''}</td>
        <td>${createdAt}</td>
        <td>${postAt}</td>
        <td>${isSup ? (r.partner_name || '') : ''}</td>
        <td>${opsHtml}</td>`;
      } else {
        tr.innerHTML = `
        ${checkTd}
        <td>${seq}</td>
        <td>${docNoLink(r.id, r.doc_no)}</td>
        <td>${(r.type_label || r.doc_type || '').split('（')[0]}</td>
        <td>${r.doc_date || ''}</td>
        <td>${r.partner_name || ''}</td>
        <td>${r.warehouse || ''}</td>
        <td>${Number(r.total_qty || 0).toLocaleString('zh-CN')}</td>
        <td>${money(r.total_amt)}</td>
        ${stTd}
        <td>${opsHtml}</td>`;
      }
      }
      tbody.appendChild(tr);
    });
    bindDocsListRowActions(tbody, listType, fullOps);
  }

  /** 单据列表行内操作：全部 stopPropagation，避免整行热区误开详情 */
  function bindDocsListRowActions(tbody, listType, fullOps) {
    if (!tbody) return;
    tbody.querySelectorAll('.doc-open').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        openDocDetail(Number(b.dataset.id));
      };
    });
    tbody.querySelectorAll('.doc-pass').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        mobileApproveDoc(Number(b.dataset.id), b).catch((err) => toast(err.message || '通过失败', 'err'));
      };
    });
    tbody.querySelectorAll('.doc-reject').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        mobileRejectDoc(Number(b.dataset.id), b).catch((err) => toast(err.message || '驳回失败', 'err'));
      };
    });
    bindDocNoLinks(tbody);
    if (!fullOps) return;
    tbody.querySelectorAll('.doc-return').forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        const id = Number(b.dataset.id);
        openDocDetail(id);
      };
    });
    tbody.querySelectorAll('.doc-post').forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        const id = Number(b.dataset.id);
        try {
          const isOrder = listType === 'so' || listType === 'po';
          if (!confirm(isOrder ? '确认过账订单？只改订单状态，不会变动库存。' : '确认过账？将按规则变动库存或登记账务。')) {
            toast('已取消');
            return;
          }
          b.disabled = true;
          const old = b.textContent;
          b.textContent = '过账中…';
          const j = await confirmDocWithOsGates(id);
          if (!j.ok) {
            toast(j.error || '过账失败', 'err');
            b.disabled = false;
            b.textContent = old;
            return;
          }
          toast('已过账 ' + ((j.doc && j.doc.doc_no) || ''));
          loadDocs();
          refreshHome();
        } catch (err) {
          toast((err && err.message) || '过账失败', 'err');
          b.disabled = false;
          b.textContent = '过账';
        }
      };
    });
    tbody.querySelectorAll('.doc-edit').forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        try {
          const d = await fetchDocOrToast(Number(b.dataset.id));
          if (!d) return;
          if (d.status !== 'draft') {
            toast('只有草稿可以编辑', 'err');
            return;
          }
          await openDocEdit(d);
        } catch (err) {
          toast((err && err.message) || '打不开编辑', 'err');
        }
      };
    });
    tbody.querySelectorAll('.doc-gen').forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        try {
          const id = Number(b.dataset.id);
          const j = await api('/api/erp/docs/' + id);
          if (!j.ok) { toast(j.error || '打不开', 'err'); return; }
          const qtys = await promptConvertOrder(j.doc || {});
          if (qtys == null) return;
          await convertOrderById(id, Object.keys(qtys).length ? qtys : undefined);
          loadDocs();
          refreshHome();
        } catch (err) {
          toast(err.message || '转单失败', 'err');
        }
      };
    });
    tbody.querySelectorAll('.doc-print').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        openDocDetail(Number(b.dataset.id)).then(() => setTimeout(() => window.print(), 400));
      };
    });
    tbody.querySelectorAll('.doc-receipt').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        openReceiptFromSalesBill(Number(b.dataset.id)).catch((err) => toast(err.message || '收款联动失败', 'err'));
      };
    });
    tbody.querySelectorAll('.doc-payment').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        openPaymentFromPurchaseBill(Number(b.dataset.id)).catch((err) => toast(err.message || '付款联动失败', 'err'));
      };
    });
    tbody.querySelectorAll('.doc-share').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        shareDocById(Number(b.dataset.id)).catch((err) => toast(err.message || '分享失败', 'err'));
      };
    });
    tbody.querySelectorAll('.doc-more-btn').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        // 销售订单 / 进货订单：底部 ActionSheet；其它单据仍用浮动菜单
        if ((listType === 'so' || listType === 'po' || docsType === 'so' || docsType === 'po')
          && window.ErpTable && typeof window.ErpTable.showActionSheet === 'function') {
          openDocsMoreActionSheet(b);
        } else {
          toggleFloatingMoreMenu(b, '.doc-more-menu');
        }
      };
    });
    tbody.querySelectorAll('.doc-more-menu button').forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        const id = Number(b.dataset.id);
        const act = b.dataset.act;
        closeFloatingMoreMenus();
        try {
          if (act === 'open') { openDocDetail(id); return; }
          if (act === 'print') {
            await openDocDetail(id);
            setTimeout(() => window.print(), 400);
            return;
          }
          if (act === 'export') {
            await exportOneDocCsv(id);
            return;
          }
          if (act === 'share') {
            await shareDocById(id);
            return;
          }
          if (act === 'return') {
            await openDocDetail(id);
            return;
          }
          if (act === 'payment') {
            await openPaymentFromPurchaseBill(id);
            return;
          }
          if (act === 'copy') {
            const j = await api('/api/erp/docs/copy', { method: 'POST', body: JSON.stringify({ id }) });
            if (!j.ok) { toast(j.error || '复制失败', 'err'); return; }
            toast('已复制为草稿 ' + (j.doc && j.doc.doc_no));
            openDocDetail(j.doc.id);
            loadDocs();
            return;
          }
          if (act === 'recall') {
            if (!confirm('撤回（弃审）？将回到草稿，可修改后再过账。')) {
              toast('已取消');
              return;
            }
            const j = await api('/api/erp/docs/recall', { method: 'POST', body: JSON.stringify({ id }) });
            if (!j.ok) {
              if (handleOrderHouseApiResult(j)) return;
              toast(j.error || '撤回失败', 'err');
              return;
            }
            toast('已撤回为草稿');
            loadDocs();
            return;
          }
          if (act === 'force-complete') {
            if (!confirm('强制完成？剩余未转数量将不再允许转单')) {
              toast('已取消');
              return;
            }
            const j = await api('/api/erp/docs/force-complete', { method: 'POST', body: JSON.stringify({ id }) });
            if (!j.ok) { toast(j.error || '失败', 'err'); return; }
            toast('已强制完成');
            loadDocs();
            return;
          }
          if (act === 'label-print') {
            printProductLabels(id).catch((err) => toast(err.message || '标签打印失败', 'err'));
            return;
          }
          if (act === 'force-edit') {
            const dj = await api('/api/erp/docs/' + id);
            if (!dj.ok) { toast(dj.error || '打不开', 'err'); return; }
            if (dj.doc && dj.doc.status === 'draft') openDocEdit(dj.doc);
            else toast('已过账单请先「红冲」再重开；草稿可直接编辑');
            return;
          }
          if (act === 'red') {
            if (!confirm('红冲本单？\n生成红字对冲单并过账，原单标「已红冲」成对留痕。\n客户真退货请点「退货」，不要红冲。')) return;
            const j = await api('/api/erp/docs/red-storno', { method: 'POST', body: JSON.stringify({ id }) });
            if (!j.ok) { toast(j.error || '红冲失败', 'err'); return; }
            toast('已红冲 → ' + (j.red && j.red.doc_no));
            openDocDetail(j.red.id);
            loadDocs();
            refreshHome();
            return;
          }
          if (act === 'force-delete') {
            await runForceDeleteDoc(id);
          }
        } catch (err) {
          toast(err.message || '操作失败', 'err');
        }
      };
    });
  }

  async function convertOrderById(id, convertQtys) {
    const body = { id };
    if (convertQtys && Object.keys(convertQtys).length) body.convert_qtys = convertQtys;
    for (let i = 0; i < 4; i++) {
      const j = await api('/api/erp/docs/convert', { method: 'POST', body: JSON.stringify(body) });
      if (j && j.ok) {
        const st = j.source_order_state || (j.doc && j.doc.source_order_state) || '';
        toast('已生成 ' + (j.doc && j.doc.doc_no) + (st ? (' · 原订单→' + st) : ' 并过账'));
        return j.doc;
      }
      const kind = j && j.need_confirm;
      if (!kind) throw new Error((j && j.error) || '转换失败');
      if (!confirm((j && j.error) || '确认继续？')) throw new Error('已取消转单');
      if (kind === 'over_recv') body.force_over_recv = true;
      else if (kind === 'credit_limit') body.force_credit_limit = true;
      else body['force_' + kind] = true;
    }
    throw new Error('转单确认次数过多');
  }

  /** 转单前确认：可选「全部剩余」或按行填写本次数量（部分调用） */
  async function promptConvertOrder(d, options) {
    options = options || {};
    const dtype = d.doc_type || '';
    const targetLab = options.targetLab || (dtype === 'po' ? '进货单' : '销售单');
    const lines = (d.lines || []).map((ln) => {
      const key = String(ln.sku || ln.product_name || '').trim();
      const qty = Number(ln.qty || 0);
      const remain = ln.remain_qty != null ? Number(ln.remain_qty) : qty;
      return { key, sku: ln.sku || '', name: ln.product_name || ln.name || '', qty, remain: Math.max(0, remain) };
    }).filter((x) => x.key && x.remain > 0);
    if (!lines.length) {
      toast('订单没有可转明细', 'err');
      return null;
    }
    return new Promise((resolve) => {
      const mask = $('convertOrderMask');
      const body = $('convertOrderBody');
      const radios = [...document.querySelectorAll('input[name="convertOrderMode"]')];
      const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;')
        .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
      $('convertOrderTitle').textContent = options.title || `生成${targetLab}`;
      $('btnConvertOrderOk').textContent = options.okLabel || '确认生成';
      $('convertOrderHint').textContent = options.hint
        || `${d.doc_no || '当前订单'} · 剩余可转 ${d.convert_remaining_qty != null ? d.convert_remaining_qty : '以系统校验为准'}`;
      body.innerHTML = lines.map((l) => `
        <tr>
          <td>${esc(l.sku || '—')}</td><td>${esc(l.name || '—')}</td><td>${l.remain}${l.remain !== l.qty ? ' /订' + l.qty : ''}</td>
          <td><input type="number" class="convert-line-qty" data-key="${esc(l.key)}" min="0" step="0.01" value="${l.remain}" disabled/></td>
        </tr>`).join('');
      const syncMode = () => {
        const partial = (radios.find((r) => r.checked) || {}).value === 'partial';
        body.querySelectorAll('.convert-line-qty').forEach((el) => { el.disabled = !partial; });
      };
      radios.forEach((r) => { r.checked = r.value === 'all'; r.onchange = syncMode; });
      syncMode();
      mask.style.display = 'flex';
      mask.setAttribute('aria-hidden', 'false');
      let done = false;
      const finish = (value) => {
        if (done) return;
        done = true;
        mask.style.display = 'none';
        mask.setAttribute('aria-hidden', 'true');
        resolve(value);
      };
      $('btnConvertOrderClose').onclick = () => finish(null);
      $('btnConvertOrderCancel').onclick = () => finish(null);
      mask.onclick = (e) => { if (e.target === mask) finish(null); };
      $('btnConvertOrderOk').onclick = () => {
        const partial = (radios.find((r) => r.checked) || {}).value === 'partial';
        if (!partial) { finish({}); return; }
        const map = {};
        body.querySelectorAll('.convert-line-qty').forEach((el) => {
          const q = Number(el.value || 0);
          if (q > 0) map[el.dataset.key] = q;
        });
        if (!Object.keys(map).length) {
          toast('请至少填写一行本次数量', 'err');
          return;
        }
        finish(map);
      };
    });
  }

  /** 订单退货：默认全量；可填本次退货数量 */
  async function promptReturnOrder(d) {
    const dtype = d.doc_type || '';
    const lab = dtype === 'po' ? '进货退货（出库）' : '销售退货（入库）';
    return promptConvertOrder(d, {
      targetLab: lab,
      title: `开${lab}`,
      okLabel: '确认退货',
      hint: `${d.doc_no || '当前订单'} · 默认按订单数量全退，也可逐行填写本次退货数量`,
    });
  }

  async function convertSelectedOrders() {
    const boxes = [...document.querySelectorAll('#docsTable .doc-check:checked')];
    if (!boxes.length) {
      toast('请先勾选要转单的订单（须已过账）', 'err');
      return;
    }
    const tip = docsType === 'po'
      ? `将选中的 ${boxes.length} 张进货订单转为进货单并过账？`
      : `将选中的 ${boxes.length} 张销售订单转为销售单并过账？`;
    if (!confirm(tip)) return;
    const cfg = loadConvertSettings();
    let okN = 0;
    const errs = [];
    let firstDoc = null;
    for (const b of boxes) {
      try {
        let qtys;
        if (cfg.qtyMode === 'ask') {
          const detail = await api('/api/erp/docs/' + b.dataset.id);
          const d = (detail && detail.doc) || {};
          qtys = await promptConvertOrder(d, {
            title: docsType === 'po' ? '生成进货单' : '生成销售单',
            targetLab: docsType === 'po' ? '进货单' : '销售单',
          });
          if (qtys == null) continue;
        } else {
          qtys = {}; // 全部剩余
        }
        const doc = await convertOrderById(Number(b.dataset.id), Object.keys(qtys || {}).length ? qtys : undefined);
        okN += 1;
        if (!firstDoc && doc) firstDoc = doc;
      } catch (e) {
        errs.push((b.closest('tr')?.querySelector('td:nth-child(3)')?.textContent || b.dataset.id) + ': ' + (e.message || '失败'));
      }
    }
    if (okN) toast(`成功转出 ${okN} 张`);
    if (errs.length) alert('部分失败：\n' + errs.slice(0, 8).join('\n'));
    loadDocs();
    refreshHome();
    if (cfg.openAfter && firstDoc && firstDoc.id) {
      openDocDetail(firstDoc.id).catch(() => {});
    }
  }

  function convertSettingsKey() {
    const u = (typeof currentUserName === 'function' ? currentUserName() : null)
      || localStorage.getItem('zezong_web_user') || localStorage.getItem('zezong_user') || 'anonymous';
    return 'zzerp:convert-settings:v1:' + encodeURIComponent(String(u));
  }

  function loadConvertSettings() {
    try {
      const raw = localStorage.getItem(convertSettingsKey());
      const j = raw ? JSON.parse(raw) : {};
      return {
        qtyMode: j.qtyMode === 'ask' ? 'ask' : 'all',
        openAfter: j.openAfter !== false,
      };
    } catch (_) {
      return { qtyMode: 'all', openAfter: true };
    }
  }

  function saveConvertSettings(cfg) {
    localStorage.setItem(convertSettingsKey(), JSON.stringify(cfg || loadConvertSettings()));
  }

  function openConvertSettings() {
    const cur = loadConvertSettings();
    const qtyMode = confirm(
      '转单设置（对齐管家婆）\n\n'
      + '【确定】= 批量转单前每次询问数量（可部分调用）\n'
      + '【取消】= 默认转出全部剩余数量\n\n'
      + `当前：${cur.qtyMode === 'ask' ? '每次询问' : '全部剩余'}`
    ) ? 'ask' : 'all';
    const openAfter = confirm(
      '转单成功后是否自动打开第一张新单？\n\n【确定】打开　【取消】只留在列表'
    );
    saveConvertSettings({ qtyMode, openAfter });
    toast(`转单设置已保存：数量=${qtyMode === 'ask' ? '每次询问' : '全部剩余'}；完成后${openAfter ? '打开新单' : '留在列表'}`);
  }

  function periodLabelPrefix(p) {
    return ({
      all: '', yesterday: '昨日', today: '今日', week: '本周',
      month: '本月', quarter: '本季', year: '本年',
    })[p] || '';
  }

  function drawOvTrend(points, metric) {
    const svg = $('ovTrendSvg');
    if (!svg) return;
    const key = metric || 'profit';
    const vals = (points || []).map((p) => Number(p[key] || 0));
    const labels = (points || []).map((p) => p.label || p.d || '');
    const w = 640, h = 160, pad = 16;
    if (!vals.length) {
      svg.innerHTML = `<text x="20" y="80" fill="#94a3b8" font-size="13">暂无趋势数据</text>`;
      $('ovTrendFoot').textContent = '';
      return;
    }
    const min = Math.min(...vals, 0);
    const max = Math.max(...vals, 0);
    const span = (max - min) || 1;
    const step = vals.length > 1 ? (w - pad * 2) / (vals.length - 1) : 0;
    const pts = vals.map((v, i) => {
      const x = pad + i * step;
      const y = pad + (1 - (v - min) / span) * (h - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
    svg.innerHTML = `
      <polyline fill="none" stroke="#3b82f6" stroke-width="2.2" points="${pts}"/>
      ${vals.map((v, i) => {
        const x = pad + i * step;
        const y = pad + (1 - (v - min) / span) * (h - pad * 2);
        return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.5" fill="#3b82f6"/>`;
      }).join('')}`;
    const last = labels[labels.length - 1] || '';
    const first = labels[0] || '';
    $('ovTrendFoot').textContent = `${first} → ${last} · ${vals.length} 天 · 当前指标「${({
      profit: '利润', revenue: '收入', sales_cost: '销售成本', expense: '费用', margin: '毛利率',
    })[key] || key}」`;
  }

  function drawDailyTrend(rows, metric) {
    const svg = $('reportChart');
    if (!svg) return;
    const key = metric || 'sales_amt';
    const vals = rows.map((r) => Number(r[key] || 0));
    const labels = rows.map((r) => (r.day || '').slice(-5));
    const w = 800, h = 200, padL = 50, padR = 24, padT = 20, padB = 28;
    if (!vals.length || Math.max(...vals) === 0) {
      svg.innerHTML = `<text x="300" y="105" fill="#94a3b8" font-size="14">暂无走势数据</text>`;
      return;
    }
    const min = Math.min(...vals, 0);
    const max = Math.max(...vals, 1);
    const span = max - min || 1;
    const n = vals.length;
    const barW = Math.max(4, Math.min(20, ((w - padL - padR) / n) * 0.7));
    const gap = (w - padL - padR) / n;
    // 网格 + Y轴标签
    const Y_STEPS = 4;
    let gridHTML = '';
    for (let i = 0; i <= Y_STEPS; i++) {
      const y = padT + (h - padT - padB) * (i / Y_STEPS);
      const val = max - (max - min) * (i / Y_STEPS);
      gridHTML += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${w-padR}" y2="${y.toFixed(1)}" stroke="#f1f5f9" stroke-width="1"/>\n`;
      gridHTML += `<text x="${padL-6}" y="${(y+4).toFixed(1)}" fill="#94a3b8" font-size="11" text-anchor="end">${(val/10000).toFixed(1)}万</text>\n`;
    }
    // 柱状图 + 标签
    let barsHTML = '';
    for (let i = 0; i < n; i++) {
      const bh = Math.max(2, ((vals[i] - min) / span) * (h - padT - padB - 12));
      const x = padL + i * gap + (gap - barW) / 2;
      const y = padT + (h - padT - padB) - bh;
      const color = vals[i] >= 0 ? '#3b82f6' : '#ef4444';
      barsHTML += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" fill="${color}" rx="2"/>\n`;
    }
    // X轴标签
    const labelStep = Math.max(1, Math.floor(n / 12));
    let xLabels = '';
    for (let i = 0; i < n; i += labelStep) {
      const x = padL + i * gap + gap / 2;
      xLabels += `<text x="${x.toFixed(1)}" y="${(h - 6).toFixed(1)}" fill="#64748b" font-size="10" text-anchor="middle">${labels[i]}</text>\n`;
    }
    svg.innerHTML = gridHTML + barsHTML + xLabels;
  }

  function drawPieChart(svgId, items, total) {
    const svg = $(svgId);
    if (!svg) return;
    if (!items.length || !total) {
      svg.innerHTML = `<text x="50" y="85" fill="#94a3b8" font-size="12" text-anchor="middle">暂无数据</text>`;
      return;
    }
    const cx = 80, cy = 80, r = 60;
    const colors = ['#3b82f6','#10b981','#f59e0b','#8b5cf6','#ef4444','#6b7280'];
    // 按金额从大到小排序
    const sorted = items.map((x, i) => ({ ...x, _i: i })).sort((a, b) => (b.amt || 0) - (a.amt || 0));
    let angle = -Math.PI / 2; // 从12点方向开始
    let paths = '';
    sorted.forEach((x, idx) => {
      const slice = (x.amt || 0) / total;
      if (slice <= 0) return;
      const sweep = slice * Math.PI * 2;
      const x1 = cx + r * Math.cos(angle);
      const y1 = cy + r * Math.sin(angle);
      angle += sweep;
      const x2 = cx + r * Math.cos(angle);
      const y2 = cy + r * Math.sin(angle);
      const large = sweep > Math.PI ? 1 : 0;
      const color = colors[idx % colors.length];
      paths += `<path d="M${cx},${cy} L${x1.toFixed(2)},${y1.toFixed(2)} A${r},${r} 0 ${large},1 ${x2.toFixed(2)},${y2.toFixed(2)} Z" fill="${color}" stroke="#fff" stroke-width="1.5"/>\n`;
    });
    // 中心小圆
    paths += `<circle cx="${cx}" cy="${cy}" r="28" fill="#fff" stroke="#e2e8f0" stroke-width="1"/>\n`;
    paths += `<text x="${cx}" y="${cy-4}" fill="#1e293b" font-size="13" font-weight="700" text-anchor="middle">${(total/10000).toFixed(1)}万</text>\n`;
    paths += `<text x="${cx}" y="${cy+12}" fill="#64748b" font-size="10" text-anchor="middle">合计</text>\n`;
    svg.innerHTML = paths;
  }

  function renderPlRows(rows, head, tb) {
    head.innerHTML = '<tr><th>项目编号</th><th>项目名称</th><th style="text-align:right">上期结余(元)</th><th style="text-align:right">本期增加(元)</th><th style="text-align:right">结余金额(元)</th></tr>';
    tb.innerHTML = '';
    let filtered = rows;
    // 科目筛选
    const subj = $('reportPlSubject');
    if (subj && subj.value) {
      filtered = filtered.filter(r => (r.item_name || '') === subj.value);
    }
    // 隐藏为0
    if ($('reportPlHideZeroCb') && $('reportPlHideZeroCb').checked) {
      filtered = filtered.filter(r => Math.abs(Number(r.curr_add || 0)) > 0.01 || Math.abs(Number(r.balance || 0)) > 0.01);
    }
    filtered.forEach((r) => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${r.item_no || ''}</td>
        <td style="font-weight:600">${r.item_name || ''}</td>
        <td style="text-align:right;color:#64748b">${money(r.prev_balance)}</td>
        <td style="text-align:right">${money(r.curr_add)}</td>
        <td style="text-align:right;font-weight:600">${money(r.balance)}</td>`;
      tb.appendChild(tr);
    });
    if (!filtered.length) tb.innerHTML = '<tr><td colspan="5" class="empty">暂无数据</td></tr>';
  }

  function filterPlTable(rows, head, tb) {
    renderPlRows(rows, head, tb);
  }

  function renderBsRows(rows, head, tb) {
    head.innerHTML = '<tr><th>项目编号</th><th>项目名称</th><th style="text-align:right">期初余额</th><th style="text-align:right">本期金额</th><th style="text-align:right">期末余额</th></tr>';
    tb.innerHTML = '';
    let filtered = rows;
    const subj = $('reportPlSubject');
    if (subj && subj.value) {
      filtered = filtered.filter(r => (r.item_name || '') === subj.value);
    }
    if ($('reportPlHideZeroCb') && $('reportPlHideZeroCb').checked) {
      filtered = filtered.filter(r => {
        return Math.abs(Number(r.opening_balance || 0)) > 0.01 || Math.abs(Number(r.curr_amt || 0)) > 0.01 || Math.abs(Number(r.closing_balance || 0)) > 0.01;
      });
    }
    filtered.forEach((r) => {
      const tr = document.createElement('tr');
      const bold = r.bold || r.section ? 'font-weight:700' : '';
      tr.innerHTML = `<td>${r.item_no || ''}</td>
        <td style="${bold}">${r.item_name || r.item || ''}</td>
        <td style="text-align:right;color:#64748b">${money(r.opening_balance)}</td>
        <td style="text-align:right">${money(r.curr_amt)}</td>
        <td style="text-align:right;${bold}">${money(r.closing_balance)}</td>`;
      tb.appendChild(tr);
    });
    if (!filtered.length) tb.innerHTML = '<tr><td colspan="5" class="empty">暂无数据</td></tr>';
  }

  function filterBsTable(rows, head, tb) {
    renderBsRows(rows, head, tb);
  }

  function renderOvArap() {
    if (!ovCache) return;
    const side = ovArapSide === 'ap' ? 'ap' : 'ar';
    const rows = (ovCache.arap && ovCache.arap[side]) || [];
    const total = side === 'ap' ? (ovCache.arap.ap_total || 0) : (ovCache.arap.ar_total || 0);
    $('ovArapTotal').textContent = (side === 'ap' ? '应付合计 ' : '应收合计 ') + money(total);
    const ul = $('ovArapList');
    ul.innerHTML = '';
    if (!rows.length) {
      ul.innerHTML = '<li><span class="nm" style="color:#94a3b8">暂无排行</span></li>';
      return;
    }
    rows.forEach((r) => {
      const li = document.createElement('li');
      li.innerHTML = `<span class="n">${r.rank || ''}</span><span class="nm">${r.name || ''}</span><span class="amt">${money(r.balance)}</span>`;
      ul.appendChild(li);
    });
  }

  function renderOvAccounts() {
    if (!ovCache) return;
    const rows = ovCache.accounts || [];
    $('ovAcctTotal').textContent = money(ovCache.account_total || 0);
    const ul = $('ovAcctList');
    ul.innerHTML = '';
    (rows || []).slice(0, 8).forEach((a, i) => {
      const li = document.createElement('li');
      li.innerHTML = `<span class="n">${i + 1}</span><span class="nm">${a.name || ''}</span><span class="amt">${money(a.balance)}</span>`;
      ul.appendChild(li);
    });
    if (!rows.length) ul.innerHTML = '<li><span class="nm" style="color:#94a3b8">暂无结算账户</span></li>';
  }

  async function refreshOverview() {
    const j = await api('/api/erp/overview?period=' + encodeURIComponent(ovPeriod));
    if (!j.ok) return;
    setCompanyLabel(j.company || '公司应用');
    ovCache = j.widgets || {};
    const k = ovCache.kpi || j.kpi || {};
    const pref = periodLabelPrefix(ovPeriod);
    $('ovLabProfit').textContent = (pref || '本月') + '利润';
    $('ovLabRevenue').textContent = (pref || '本月') + '收入';
    $('ovLabCost').textContent = (pref || '本月') + '销售成本';
    $('ovLabExpense').textContent = (pref || '本月') + '费用';
    $('ovKpiProfit').textContent = money(k.profit != null ? k.profit : k.profit_amt);
    $('ovKpiRevenue').textContent = money(k.revenue != null ? k.revenue : k.sales_amt);
    $('ovKpiCost').textContent = money(k.sales_cost);
    $('ovKpiExpense').textContent = money(k.expense != null ? k.expense : k.expense_amt);
    const mom = k.mom || {};
    $('ovMomProfit').textContent = momText(mom.profit);
    $('ovMomRevenue').textContent = momText(mom.revenue);
    $('ovMomCost').textContent = momText(mom.sales_cost);
    $('ovMomExpense').textContent = momText(mom.expense);
    const hint = $('ovParityHint');
    if (hint) {
      hint.style.color = k.cost_missing ? '#b91c1c' : '#64748b';
      const formula = k.kpi_formula
        || '收入=销售−退货+其他入库；成本=销售成本−退货成本；费用=费用单+其他出库；利润=收入−成本−费用';
      hint.textContent = k.cost_missing
        ? ('销售成本未同步时利润勿作决算。' + formula)
        : ('对齐管家婆概况（仅已过账）：' + formula);
    }
    drawOvTrend(ovCache.trend_days || [], ovTrendMetric);
    renderOvAccounts();
    renderOvArap();
    const st = ovCache.sales_today || {};
    $('ovTodayAmt').textContent = money(st.amt);
    $('ovTodayQty').textContent = Number(st.qty || 0).toLocaleString('zh-CN');
    $('ovTodayBills').textContent = String(st.bills || 0);
    if ($('ovUpdatedAt')) $('ovUpdatedAt').textContent = '已于' + (ovCache.updated_at || '') + '更新';
    const tb = $('ovHotTable') && $('ovHotTable').querySelector('tbody');
    if (tb) {
      tb.innerHTML = '';
      (ovCache.hot_products || []).forEach((r, i) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${i + 1}</td><td>${r.name || ''}</td><td>${r.sku || ''}</td><td>${Number(r.qty || 0).toFixed(2)}</td><td>${money(r.amt)}</td>`;
        tb.appendChild(tr);
      });
      if (!(ovCache.hot_products || []).length) {
        tb.innerHTML = '<tr><td colspan="5" class="empty">暂无分析数据</td></tr>';
      }
    }
  }

  function updateMsgBadge(n) {
    const badge = $('tbMsgBadge');
    const btn = $('tbMsgLive');
    const total = Math.max(0, Number(n || 0));
    if (badge) {
      if (total > 0) {
        badge.hidden = false;
        badge.textContent = total > 99 ? '99+' : String(total);
      } else {
        badge.hidden = true;
        badge.textContent = '0';
      }
    }
    if (btn) btn.classList.toggle('has-msg', total > 0);
    syncMobileMsgBadge();
  }

  function updateTodayFlash(t) {
    const el = $('wbTodayFlash');
    if (!el) return;
    t = t || {};
    const cnt = Number(t.today_outbound_cnt || 0);
    const amt = t.today_outbound_amt;
    const openN = Number(t.open_orders || 0);
    const draft = Number(t.pending_review != null ? t.pending_review : (t.draft || 0));
    const low = Number(t.notify_me != null ? t.notify_me : (t.low_stock || 0));
    el.hidden = false;
    el.innerHTML =
      `<button type="button" class="flash-chip" data-go="today_sales">今日销售 <strong>${cnt}</strong> 笔 · <strong>${money(amt)}</strong></button>`
      + `<button type="button" class="flash-chip" data-go="open_orders">未完成订单 <strong>${openN}</strong></button>`
      + `<button type="button" class="flash-chip" data-go="drafts">待过账 <strong>${draft}</strong></button>`
      + `<button type="button" class="flash-chip" data-go="warn">库存预警 <strong>${low}</strong></button>`;
    el.onclick = (e) => {
      const b = e.target.closest('button[data-go]');
      if (!b) return;
      const g = b.dataset.go;
      if (g === 'today_sales') {
        openDocsListTab('outbound', '今日销售单', 'outbound', 'confirmed', '', '');
        setTimeout(() => {
          try {
            applyAdvDateQuick('biz', 'today', null);
            setDocsAdvOpen(true);
            updateDocsFilterSummary();
            loadDocs().catch(() => {});
          } catch (_) { /* ignore */ }
        }, 450);
      } else if (g === 'open_orders') {
        openItem({ id: 'r_open_orders', title: '未完成订单表', status: 'live' });
      } else if (g === 'drafts') {
        openDocsListTab('drafts', '业务草稿（待过账）', '', 'draft', '', '');
      } else if (g === 'warn') {
        openItem({ id: 'stock_warning', title: '库存预警', status: 'live' });
      }
    };
  }

  function closeMsgCenter() {
    const m = $('msgCenterModal');
    if (m) m.hidden = true;
  }

  async function showMsgCenter() {
    const modal = $('msgCenterModal');
    const body = $('msgCenterBody');
    if (!modal || !body) {
      toast('消息中心面板未挂载', 'err');
      return;
    }
    modal.hidden = false;
    body.innerHTML = '<div class="msg-loading">加载消息…</div>';

    const paint = (t, low, overdueN, syncAlert) => {
      t = t || {};
      const draft = Number(t.pending_review != null ? t.pending_review : (t.draft || 0));
      const openN = Number(t.open_orders || 0);
      const todayCnt = Number(t.today_outbound_cnt || 0);
      const overdueFromTodo = Number(t.overdue_partners || 0);
      const overdueUse = Math.max(Number(overdueN || 0), overdueFromTodo);
      const syncFail = !!(syncAlert && syncAlert.ok === false);
      const items = [];
      if (syncFail) {
        items.push({
          go: 'sync_fail',
          title: syncAlert.title || '复制同步失败',
          desc: String(syncAlert.message || syncAlert.action || '请在 Cursor 右侧重登管家婆').slice(0, 80),
          n: 1,
          tone: 'rose',
        });
      }
      items.push(
        { go: 'warn', title: '库存预警', desc: '低于安全库存的商品', n: low, tone: 'amber' },
        { go: 'drafts', title: '待过账草稿', desc: '未审核/未过账单据', n: draft, tone: 'blue' },
        { go: 'open_orders', title: '未完成订单', desc: '部分调用或已过账未完结', n: openN, tone: 'cyan' },
        { go: 'overdue', title: '超期应收', desc: '客户账龄超期户数', n: overdueUse, tone: 'rose' },
        { go: 'today', title: '今日已出库销售', desc: '今日已过账销售单笔数', n: todayCnt, tone: 'green' },
      );
      const total = draft + low + openN + overdueUse + (syncFail ? 1 : 0);
      updateMsgBadge(Math.max(total, Number(t.msg_total || 0)));
      body.innerHTML =
        `<div class="msg-summary">共 <strong>${total}</strong> 条待关注（预警 / 待审 / 订单 / 超期` +
        (syncFail ? ' / 同步' : '') +
        `）</div>`
        + items.map((it) =>
          `<button type="button" class="msg-item tone-${it.tone}" data-go="${it.go}">
            <span class="msg-item-n">${it.n}</span>
            <span class="msg-item-txt"><strong>${it.title}</strong><small>${it.desc}</small></span>
            <span class="msg-item-go">打开 ›</span>
          </button>`
        ).join('');
      body.onclick = (e) => {
        const b = e.target.closest('button[data-go]');
        if (!b) return;
        const g = b.dataset.go;
        closeMsgCenter();
        if (g === 'sync_fail') {
          try { showGjpSyncStatus(); } catch (_) { refreshSyncHealthBanner(); }
        } else if (g === 'warn') openItem({ id: 'stock_warning', title: '库存预警', status: 'live' });
        else if (g === 'drafts') openDocsListTab('drafts', '业务草稿（待过账）', '', 'draft', '', '');
        else if (g === 'open_orders') openItem({ id: 'r_open_orders', title: '未完成订单表', status: 'live' });
        else if (g === 'overdue') openItem({ id: 'overdue_arap', title: '超期应收应付查询', status: 'live' });
        else if (g === 'today') {
          openDocsListTab('outbound', '今日销售单', 'outbound', 'confirmed', '', '');
          setTimeout(() => {
            try {
              applyAdvDateQuick('biz', 'today', null);
              setDocsAdvOpen(true);
              updateDocsFilterSummary();
              loadDocs().catch(() => {});
            } catch (_) { /* ignore */ }
          }, 450);
        }
      };
    };

    // 先用工作台已有数字秒开（审核中心知会=库存预警）
    let t = {};
    let low = Number(($('auditNotifyVal') || {}).textContent || 0);
    let syncAlert = null;
    paint(t, low, 0, syncAlert);
    try {
      const [ov, syncJ] = await Promise.all([
        api('/api/erp/overview?period=month&lite=1').catch(() => ({})),
        api('/api/erp/gjp/sync_status').catch(() => null),
      ]);
      t = (ov && ov.todos) || {};
      if (!low) low = Number(t.notify_me != null ? t.notify_me : (t.low_stock || 0));
      syncAlert = (syncJ && syncJ.sync_alert) || null;
      paint(t, low, 0, syncAlert);
    } catch (e) {
      body.innerHTML = `<div class="empty">消息加载失败：${(e && e.message) || e}</div>`;
      return;
    }
    // 后台补库存预警总数 + 超期户数（慢接口不挡首屏）
    Promise.all([
      api('/api/erp/low-stock?limit=1').catch(() => null),
      api('/api/erp/partner-aging?kind=customer').catch(() => null),
    ]).then(([lowJ, aging]) => {
      if (modal.hidden) return;
      if (lowJ && lowJ.count != null) low = Number(lowJ.count || 0);
      const overdueN = ((aging && aging.rows) || []).filter((r) => Number(r.overdue_amt || r.overdue || 0) > 0).length;
      paint(t, low, overdueN, syncAlert);
    });
  }

  async function printProductLabels(docId) {
    const j = await api('/api/erp/docs/' + docId);
    if (!j || !j.ok) { toast((j && j.error) || '打不开单据', 'err'); return; }
    const d = j.doc || {};
    const lines = (d.lines || []).filter((ln) => String(ln.sku || ln.product_name || '').trim());
    if (!lines.length) { toast('本单没有可打标签的商品行', 'err'); return; }
    const sheets = lines.slice(0, 40).map((ln, i) => {
      const sku = String(ln.sku || '').trim() || '—';
      const name = String(ln.product_name || ln.name || '').trim() || '—';
      const qty = Number(ln.qty || 0);
      const unit = String(ln.unit || '').trim();
      const wh = String(ln.warehouse || d.warehouse || '').trim();
      return `<section class="label-sheet">
        <div class="lb-brand">${appBrand()} · 货品标签</div>
        <div class="lb-sku">${escAttr(sku)}</div>
        <div class="lb-name">${escAttr(name)}</div>
        <table>
          <tr><th>数量</th><td>${qty}${unit ? ' ' + escAttr(unit) : ''}</td><th>仓库</th><td>${escAttr(wh || '—')}</td></tr>
          <tr><th>单据</th><td>${escAttr(d.doc_no || docId)}</td><th>往来</th><td>${escAttr(d.partner_name || '—')}</td></tr>
          <tr><th>日期</th><td colspan="3">${escAttr(d.doc_date || '')}</td></tr>
        </table>
        <div class="lb-seq">#${i + 1}</div>
      </section>`;
    });
    const w = window.open('', '_blank');
    if (!w) { toast('浏览器拦截了打印窗口', 'err'); return; }
    w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"/><title>货品标签</title><style>
      body{font:12px/1.4 "PingFang SC","Microsoft YaHei",sans-serif;color:#111;padding:10px;background:#fff}
      .label-sheet{border:1.5px dashed #334155;padding:10px 12px;margin:0 8px 12px 0;width:320px;display:inline-block;vertical-align:top;page-break-inside:avoid}
      .lb-brand{font-size:11px;color:#64748b;margin-bottom:4px}
      .lb-sku{font:700 18px/1.2 ui-monospace,Menlo,monospace;letter-spacing:.04em;margin:0 0 4px}
      .lb-name{font-size:13px;margin:0 0 8px;min-height:2.4em}
      table{width:100%;border-collapse:collapse}
      th,td{border:1px solid #e2e8f0;padding:3px 5px;font-size:11px}
      th{width:42px;background:#f8fafc;text-align:left;color:#475569}
      .lb-seq{margin-top:6px;font-size:10px;color:#94a3b8;text-align:right}
      @media print{body{padding:0}.label-sheet{border-style:solid}}
    </style></head><body>${sheets.join('')}</body></html>`);
    w.document.close();
    w.focus();
    w.print();
    toast(`已打开 ${Math.min(lines.length, 40)} 张货品标签`);
  }

  async function batchRedStornoDocs() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要红冲的已过账单据', 'err'); return; }
    const rows = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id))
      && String(r.status || '') === 'confirmed'
      && !['已红冲', '红冲单'].includes(String(r.gjp_state || '')));
    if (!rows.length) {
      toast('勾选里没有可红冲的已过账单（草稿/已红冲不可红冲）', 'err');
      return;
    }
    if (!confirm(`将红冲 ${rows.length} 张已过账单？\n会生成红字对冲单；客户真退货请用「退货」不要红冲。`)) return;
    let ok = 0;
    let fail = 0;
    const failNos = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      toast(`红冲进度 ${i + 1}/${rows.length}…`);
      try {
        const j = await api('/api/erp/docs/red-storno', { method: 'POST', body: JSON.stringify({ id: r.id }) });
        if (j && j.ok === false) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
        else ok += 1;
      } catch (_) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
    }
    const tip = failNos.length ? `；失败：${failNos.slice(0, 5).join('、')}` : '';
    toast(fail ? `红冲完成：成功 ${ok}，失败 ${fail}${tip}` : `已红冲 ${ok} 张`);
    loadDocs().catch(() => {});
    refreshHome().catch(() => {});
  }

  async function batchReceiptFromSales() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要收款的销售单', 'err'); return; }
    const rows = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id))
      && String(r.doc_type || docsType || '') === 'outbound'
      && String(r.status || '') === 'confirmed');
    if (!rows.length) { toast('勾选里没有已过账销售单', 'err'); return; }
    if (rows.length > 1) {
      toast(`将按第 1 张 ${rows[0].doc_no} 开收款单（金额可改）；其余 ${rows.length - 1} 张请单独收款或合并改金额`);
    }
    await openReceiptFromSalesBill(rows[0].id);
  }

  async function batchPaymentFromPurchase() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要付款的进货单', 'err'); return; }
    const rows = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id))
      && String(r.doc_type || docsType || '') === 'inbound'
      && String(r.status || '') === 'confirmed');
    if (!rows.length) { toast('勾选里没有已过账进货单', 'err'); return; }
    if (rows.length > 1) {
      toast(`将按第 1 张 ${rows[0].doc_no} 开付款单（金额可改）`);
    }
    await openPaymentFromPurchaseBill(rows[0].id);
  }

  async function openDocLinkQuery(docId) {
    const j = await api('/api/erp/docs/' + docId + '/links');
    if (!j || !j.ok) { toast((j && j.error) || '联查失败', 'err'); return; }
    const links = j.links || [];
    if (!links.length) { toast('暂无联查单据'); return; }
    showHouseBlockModal({
      error: `${j.type_label || '单据'}【${j.doc_no || docId}】联查到 ${links.length} 张关联单，点编号打开。`,
      children: links.map((x) => ({
        id: x.id,
        doc_no: x.doc_no,
        type_label: (x.type_label || '') + (x.relation ? ' · ' + x.relation : ''),
        doc_type: x.doc_type,
        status: x.status,
      })),
    });
  }

  async function openDocOperationLog(docId) {
    const j = await api('/api/erp/docs/' + docId + '/oplog');
    if (!j || !j.ok) { toast((j && j.error) || '操作日志加载失败', 'err'); return; }
    const events = j.events || [];
    if (!events.length) { toast('暂无操作记录'); return; }
    let html = `<div style="font-weight:600;margin-bottom:8px">操作日志 · ${j.doc_no || docId}</div>`;
    html += '<table class="gjp" style="width:100%;font-size:12px"><thead><tr><th>时间</th><th>动作</th><th>操作人</th><th>说明</th></tr></thead><tbody>';
    events.forEach((ev) => {
      html += `<tr><td>${ev.at || '—'}</td><td>${ev.action || ''}</td><td>${ev.user || '—'}</td><td>${ev.detail || ''}</td></tr>`;
    });
    html += '</tbody></table>';
    let mask = $('docOpLogMask');
    if (!mask) {
      mask = document.createElement('div');
      mask.id = 'docOpLogMask';
      mask.style.cssText = 'position:fixed;inset:0;background:rgba(15,23,42,.35);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px';
      document.body.appendChild(mask);
    }
    mask.innerHTML = `<div style="background:#fff;border-radius:10px;max-width:720px;width:100%;max-height:70vh;overflow:auto;padding:16px 18px;box-shadow:0 12px 40px rgba(0,0,0,.18)">
      ${html}
      <div style="margin-top:12px;text-align:right"><button type="button" class="btn-ghost" id="oplogClose">关闭</button></div>
    </div>`;
    mask.style.display = 'flex';
    mask.onclick = (e) => { if (e.target === mask) mask.style.display = 'none'; };
    const close = mask.querySelector('#oplogClose');
    if (close) close.onclick = () => { mask.style.display = 'none'; };
  }

  async function printSelectedProductLabels() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    const checked = [...document.querySelectorAll('#docsTable .doc-check:checked')].map((c) => Number(c.dataset.id)).filter((n) => n > 0);
    const useIds = ids.length ? ids : checked;
    if (!useIds.length) { toast('请先勾选要打标签的单据', 'err'); return; }
    if (useIds.length > 10 && !confirm(`已选 ${useIds.length} 张，将逐单打开标签页，是否继续？`)) return;
    for (const id of useIds.slice(0, 10)) {
      await printProductLabels(id);
    }
  }

  async function printLogisticsWaybills() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    const checked = [...document.querySelectorAll('#docsTable .doc-check:checked')].map((c) => Number(c.dataset.id)).filter((n) => n > 0);
    const useIds = ids.length ? ids : checked;
    if (!useIds.length) { toast('请先勾选要打印物流单的销售单', 'err'); return; }
    if (useIds.length > 30 && !confirm(`已选 ${useIds.length} 张，一次最多 30 张面单，是否打印前 30 张？`)) return;
    const take = useIds.slice(0, 30);
    toast(`正在生成 ${take.length} 张物流面单…`);
    const sheets = [];
    let missing = 0;
    for (const id of take) {
      try {
        const j = await api('/api/erp/docs/' + id);
        const d = (j && (j.doc || j.data || j)) || {};
        const ship = d.shipping || {};
        const logistics = String(d.logistics_name || ship.logistics_name || ship.carrier || '').trim() || '（未填物流商）';
        const waybill = String(d.waybill_no || ship.waybill_no || ship.tracking_no || '').trim();
        if (!waybill) missing += 1;
        const addr = String(ship.address || ship.recv_addr || d.ship_address || d.partner_address || '').trim();
        const phone = String(ship.phone || ship.recv_phone || d.partner_phone || '').trim();
        const recv = String(ship.receiver || ship.recv_name || d.partner_name || '').trim();
        const lines = (d.lines || d.items || []).slice(0, 8);
        const lineTxt = lines.map((ln) => `${ln.sku || ''} ${ln.name || ln.product_name || ''} ×${ln.qty || 0}`).join('<br/>')
          || '（无明细）';
        sheets.push(`<section class="waybill-sheet">
          <div class="wb-brand">${appBrand()} · 物流面单</div>
          <h2>${escAttr(logistics)}</h2>
          <div class="wb-no">${waybill ? escAttr(waybill) : '<span class="miss">未填物流单号</span>'}</div>
          <table>
            <tr><th>销售单号</th><td>${escAttr(d.doc_no || id)}</td><th>日期</th><td>${escAttr(d.doc_date || '')}</td></tr>
            <tr><th>收件人</th><td>${escAttr(recv || '—')}</td><th>电话</th><td>${escAttr(phone || '—')}</td></tr>
            <tr><th>地址</th><td colspan="3">${escAttr(addr || '—')}</td></tr>
            <tr><th>仓库</th><td>${escAttr(d.warehouse || '')}</td><th>金额</th><td>${money(d.total_amt)}</td></tr>
            <tr><th>货品</th><td colspan="3" class="wb-lines">${lineTxt}</td></tr>
            <tr><th>备注</th><td colspan="3">${escAttr(d.remark || '')}</td></tr>
          </table>
        </section>`);
      } catch (e) {
        sheets.push(`<section class="waybill-sheet"><h2>单据 ${id}</h2><p class="miss">加载失败：${escAttr((e && e.message) || e)}</p></section>`);
      }
    }
    const w = window.open('', '_blank');
    if (!w) { toast('浏览器拦截了打印窗口', 'err'); return; }
    w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"/><title>物流面单</title><style>
      body{font:13px/1.45 "PingFang SC","Microsoft YaHei",sans-serif;color:#111;padding:12px;background:#fff}
      .waybill-sheet{border:2px solid #111;padding:14px 16px;margin:0 0 18px;page-break-after:always;max-width:720px}
      .waybill-sheet:last-child{page-break-after:auto}
      .wb-brand{font-size:12px;color:#64748b;margin-bottom:4px}
      h2{margin:0 0 6px;font-size:22px;letter-spacing:.04em}
      .wb-no{font-size:28px;font-weight:700;letter-spacing:.08em;margin:0 0 12px;font-family:ui-monospace,Menlo,monospace}
      .miss{color:#b91c1c;font-weight:600;font-size:16px}
      table{width:100%;border-collapse:collapse}
      th,td{border:1px solid #cbd5e1;padding:6px 8px;vertical-align:top}
      th{width:88px;background:#f8fafc;text-align:left;font-weight:600;color:#334155}
      .wb-lines{font-size:12px}
      @media print{body{padding:0}.waybill-sheet{border-width:1.5px;margin:0}}
    </style></head><body>${sheets.join('')}</body></html>`);
    w.document.close();
    w.focus();
    w.print();
    if (missing) toast(`已出面单；其中 ${missing} 张未填物流单号，请补全后再打`, 'err');
    else toast(`已打开 ${take.length} 张物流面单`);
  }

  async function copySelectedDocs() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要复制的单据', 'err'); return; }
    if (ids.length > 10 && !confirm(`将复制 ${ids.length} 张为新草稿，是否继续？`)) return;
    let ok = 0;
    let fail = 0;
    for (const id of ids.slice(0, 20)) {
      try {
        const j = await api('/api/erp/docs/copy', { method: 'POST', body: JSON.stringify({ id }) });
        if (j && j.ok === false) fail += 1;
        else ok += 1;
      } catch (_) { fail += 1; }
    }
    toast(fail ? `复制完成：成功 ${ok}，失败 ${fail}` : `已复制 ${ok} 张为新草稿`);
    loadDocs().catch(() => {});
  }

  async function batchForceCompleteOrders() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要强制完成的订单', 'err'); return; }
    const rows = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id))
      && (r.doc_type === 'so' || r.doc_type === 'po' || docsType === 'so' || docsType === 'po')
      && String(r.status || '') === 'confirmed'
      && String(r.gjp_state || '') !== '已完成');
    if (!rows.length) {
      toast('勾选里没有可强制完成的已过账订单（销售/进货订单）', 'err');
      return;
    }
    if (!confirm(`将强制完成 ${rows.length} 张订单？剩余未转数量将不再允许转单`)) return;
    let ok = 0;
    let fail = 0;
    const failNos = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      toast(`强制完成进度 ${i + 1}/${rows.length}…`);
      try {
        const j = await api('/api/erp/docs/force-complete', { method: 'POST', body: JSON.stringify({ id: r.id }) });
        if (j && j.ok === false) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
        else ok += 1;
      } catch (_) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
    }
    const tip = failNos.length ? `；失败：${failNos.slice(0, 5).join('、')}` : '';
    toast(fail ? `强制完成：成功 ${ok}，失败 ${fail}${tip}` : `已强制完成 ${ok} 张`);
    loadDocs().catch(() => {});
  }

  async function batchVoidDrafts() {
    const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) { toast('请先勾选要作废的草稿', 'err'); return; }
    const drafts = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id)) && String(r.status || '') === 'draft');
    if (!drafts.length) { toast('勾选里没有草稿（只有草稿能批量作废）', 'err'); return; }
    if (!confirm(`确认作废 ${drafts.length} 张草稿？作废后列表显示为已红冲`)) return;
    let ok = 0;
    let fail = 0;
    const failNos = [];
    for (let i = 0; i < drafts.length; i++) {
      const r = drafts[i];
      toast(`作废进度 ${i + 1}/${drafts.length}…`);
      try {
        const j = await api('/api/erp/docs/void', { method: 'POST', body: JSON.stringify({ id: r.id }) });
        if (j && j.ok === false) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
        else ok += 1;
      } catch (_) { fail += 1; failNos.push(r.doc_no || String(r.id)); }
    }
    const tip = failNos.length ? `；失败：${failNos.slice(0, 5).join('、')}` : '';
    toast(fail ? `作废完成：成功 ${ok}，失败 ${fail}${tip}` : `已作废 ${ok} 张草稿`);
    loadDocs().catch(() => {});
  }

  function applyHomeOverviewPayload(j) {
    if (!j || !j.ok) return false;
    setCompanyLabel(j.company || '公司应用');
    const k = j.kpi || {};
    const mask = hideKpiData ? '******' : null;
    if ($('kpiRevenue')) $('kpiRevenue').textContent = mask || money(k.revenue != null ? k.revenue : k.sales_amt);
    if ($('kpiCost')) $('kpiCost').textContent = mask || money(k.sales_cost);
    if ($('kpiExpense')) $('kpiExpense').textContent = mask || money(k.expense != null ? k.expense : k.expense_amt);
    if ($('kpiProfit')) $('kpiProfit').textContent = mask || money(k.profit != null ? k.profit : k.profit_amt);
    const mom = k.mom || {};
    const yoy = k.yoy || {};
    document.querySelectorAll('#kpiRow .kpi').forEach((card) => {
      const lab = (card.querySelector('.lab') || {}).textContent || '';
      const sub = card.querySelector('.sub');
      if (!sub) return;
      let key = null;
      if (lab.includes('收入')) key = 'revenue';
      else if (lab.includes('销售成本')) key = 'sales_cost';
      else if (lab.includes('费用')) key = 'expense';
      else if (lab.includes('利润')) key = 'profit';
      if (!key) return;
      if (hideKpiData) {
        sub.textContent = '月环比 **** · 年同比 ****';
        return;
      }
      sub.innerHTML = trendHtml('月环比', mom[key]) + ' · ' + trendHtml('年同比', yoy[key]);
    });
    if ($('kpiRefreshedAt')) {
      const now = new Date();
      const pad = (n) => String(n).padStart(2, '0');
      $('kpiRefreshedAt').textContent =
        '已于' + pad(now.getHours()) + ':' + pad(now.getMinutes()) + ':' + pad(now.getSeconds()) + '更新';
    }
    if ($('kpiRow')) $('kpiRow').classList.toggle('is-hidden', !!hideKpiData);
    const ph = $('parityHint');
    if (ph) {
      if (k.cost_missing) {
        ph.style.color = '#b91c1c';
        ph.textContent = '销售成本未同步（成本为 0），利润会偏高——勿当正式决算。收入/费用只计已过账单据。';
      } else {
        ph.style.color = '#64748b';
        ph.textContent = '首页四卡口径：仅已过账单据；利润=收入−销货成本−费用。库存：实际/订单占用/可用（草稿不占）。';
      }
    }
    const t = j.todos || {};
    if ($('auditPendingVal')) $('auditPendingVal').textContent = t.pending_review != null ? t.pending_review : (t.draft || 0);
    if ($('auditSubmittedVal')) $('auditSubmittedVal').textContent = t.my_submitted != null ? t.my_submitted : (t.draft || 0);
    if ($('auditRejectedVal')) $('auditRejectedVal').textContent = t.my_rejected != null ? t.my_rejected : 0;
    if ($('auditNotifyVal')) $('auditNotifyVal').textContent = t.notify_me != null ? t.notify_me : (t.low_stock || 0);
    updateTodayFlash(t);
    let msgBase = t.msg_total != null ? Number(t.msg_total) : (
      Number(t.pending_review != null ? t.pending_review : (t.draft || 0))
      + Number(t.notify_me != null ? t.notify_me : (t.low_stock || 0))
      + Number(t.open_orders || 0)
      + Number(t.overdue_partners || 0)
    );
    updateMsgBadge(msgBase);
    if ($('recentTable')) {
      const tb = $('recentTable').querySelector('tbody');
      if (tb) fmtDocsRows(j.recent || [], tb);
    }
    refreshSyncHealthBanner().catch(() => {});
    refreshHomeArStrip().then((ar) => {
      if (!ar) return;
      const overdueN = Number(ar.overdueN || 0);
      if (overdueN > 0 && !(t.overdue_partners > 0)) {
        updateMsgBadge(msgBase + overdueN);
      }
    }).catch(() => {});
    loadLowStockBanner().catch(() => {});
    // 手机驾驶舱营收必须尽快回填，不能等 coverage / 全量 recent
    try { renderMobileHomeCockpit(j); } catch (_) { /* ignore */ }
    return true;
  }

  function refreshHomeCoverageHint(costMissing) {
    api('/api/erp/gjp/coverage').then((cov) => {
      if (!cov || !cov.ok || !$('parityHint')) return;
      const want = ['outbound', 'sales_return', 'purchase_return', 'receipt', 'payment'];
      const map = Object.fromEntries((cov.rows || []).map((r) => [r.kind, r]));
      const bits = want.map((kind) => {
        const r = map[kind] || {};
        const name = ({ outbound: '销售单', sales_return: '销退', purchase_return: '进退', receipt: '收款', payment: '付款' })[kind] || kind;
        return name + (r.cover_pct != null ? r.cover_pct : '?') + '%';
      });
      $('parityHint').style.color = costMissing ? '#b91c1c' : '#64748b';
      $('parityHint').textContent =
        (costMissing
          ? '⚠销售成本未同步，利润偏高勿作决算。'
          : '四卡仅计已过账单据；库存：实际/订单占用/可用（草稿不占）。')
        + ' 停租进度见能力体检（50=可试用）。'
        + '（' + bits.join(' · ') + '）';
    }).catch(() => {});
  }

  async function refreshHome() {
    // 闭环与 overview 解耦：overview/coverage 慢时也不能一直「加载中…」；不显示灰骨架
    const essenceP = refreshEssenceLoop().catch(() => null);
    const q = 'period=' + encodeURIComponent(period)
      + '&recent_period=' + encodeURIComponent(docsPeriod);
    // 先 lite 快速回填营收（司令台同款）；全量后台补 recent/trend
    let j = null;
    const liteP = api('/api/erp/overview?' + q + '&lite=1').catch(() => null);
    const fullP = api('/api/erp/overview?' + q).catch(() => null);
    const timed = new Promise((resolve) => setTimeout(() => resolve(null), 4500));
    j = await Promise.race([
      liteP.then((v) => (v && v.ok ? v : null)),
      timed,
    ]);
    if (!j) {
      // lite 超时则再等一会儿全量；仍超时则占位「—」，后台补数
      j = await Promise.race([
        fullP.then((v) => (v && v.ok ? v : null)),
        new Promise((resolve) => setTimeout(() => resolve(null), 2500)),
      ]);
    }
    if (j && j.ok) {
      applyHomeOverviewPayload(j);
      refreshHomeCoverageHint(!!(j.kpi && j.kpi.cost_missing));
    } else {
      // 失败也别留空白营收：保持「—」，闭环已在并行刷新
      if ($('msHeroRevenue') && !String($('msHeroRevenue').textContent || '').trim()) {
        $('msHeroRevenue').textContent = '—';
      }
      if ($('msStatTodayVal') && !String($('msStatTodayVal').textContent || '').trim()) {
        $('msStatTodayVal').textContent = '—';
      }
      if ($('msStatProfitVal') && !String($('msStatProfitVal').textContent || '').trim()) {
        $('msStatProfitVal').textContent = '—';
      }
    }
    // 后台用全量结果升级（recent/trend）
    fullP.then((full) => {
      if (!full || !full.ok) return;
      try {
        applyHomeOverviewPayload(full);
        refreshHomeCoverageHint(!!(full.kpi && full.kpi.cost_missing));
      } catch (_) { /* ignore */ }
    }).catch(() => {});
    void essenceP;
  }

  async function refreshRecentOnly() {
    const j = await api('/api/erp/overview?period=' + encodeURIComponent(period)
      + '&recent_period=' + encodeURIComponent(docsPeriod));
    if (!j.ok) return;
    fmtDocsRows(j.recent || [], $('recentTable').querySelector('tbody'));
  }

  async function loadGoodsCategories() {
    const j = await api('/api/erp/product-categories');
    goodsCatsCache = j.rows || [];
    renderCatTree();
  }

  function selectGoodsCategory(name, id) {
    selectedGoodsCat = name || 'all';
    selectedGoodsCatId = Number(id || 0) || 0;
    goodsPage = 1;
    // 先发过滤请求，再建树（避免旧版 id=0 自引用把主线程卡死）
    loadGoods();
    renderCatTree();
  }

  function renderCatTree() {
    const tree = $('catTree');
    const q = ($('catQ') && $('catQ').value || '').trim().toLowerCase();
    tree.innerHTML = '';
    const all = document.createElement('button');
    all.type = 'button';
    all.dataset.cat = 'all';
    all.dataset.catId = '0';
    all.className = selectedGoodsCat === 'all' ? 'on' : '';
    all.textContent = '全部分类';
    all.onclick = () => selectGoodsCategory('all', 0);
    tree.appendChild(all);

    // 按 parent_id 建树（管家婆）；未分类 id=0 且 parent_id=0 时禁止再取 byParent[0]，否则会把全部根节点当子孙并自引用爆炸
    const byParent = {};
    (goodsCatsCache || []).forEach((c) => {
      const pid = Number(c.parent_id || 0);
      if (!byParent[pid]) byParent[pid] = [];
      byParent[pid].push(c);
    });
    Object.keys(byParent).forEach((k) => {
      byParent[k].sort((a, b) => (Number(a.sort_order || 0) - Number(b.sort_order || 0)) || (Number(a.id || 0) - Number(b.id || 0)));
    });

    const matchQ = (c) => {
      if (!q) return true;
      const name = (c.name || '').toLowerCase();
      const path = (c.name_path || '').toLowerCase();
      return name.includes(q) || path.includes(q);
    };

    const childHit = (c) => {
      const cid = Number(c.id || 0);
      if (!cid) return false;
      return (byParent[cid] || []).some((k) => matchQ(k) || childHit(k));
    };

    const addNode = (c, depth, ancestry) => {
      const cid = Number(c.id || 0);
      if (ancestry.has(cid)) return; // 防环
      const kids = cid === 0 ? [] : (byParent[cid] || []).filter((k) => {
        const kid = Number(k.id || 0);
        return kid && kid !== cid && !ancestry.has(kid);
      });
      const selfHit = matchQ(c);
      if (q && !selfHit && !kids.some((k) => matchQ(k) || childHit(k))) return;
      const b = document.createElement('button');
      b.type = 'button';
      b.dataset.cat = c.name || '';
      b.dataset.catId = String(cid);
      const selected = (selectedGoodsCatId && cid && selectedGoodsCatId === cid)
        || (!selectedGoodsCatId && selectedGoodsCat === (c.name || ''));
      b.className = (selected ? 'on ' : '') + (depth > 0 ? 'lv2' : '');
      const pad = depth > 0 ? ('　'.repeat(Math.min(depth, 3)) + '└ ') : '';
      b.textContent = pad + (c.name || '');
      b.title = c.name_path || c.name || '';
      b.onclick = () => selectGoodsCategory(c.name || 'all', cid);
      tree.appendChild(b);
      const nextAnc = new Set(ancestry);
      if (cid) nextAnc.add(cid);
      kids.forEach((k) => addNode(k, depth + 1, nextAnc));
    };

    const roots = (byParent[0] || []).filter((c) => Number(c.id || 0) !== 0);
    const uncat = (byParent[0] || []).filter((c) => Number(c.id || 0) === 0);
    const rootAnc = new Set();
    roots.forEach((c) => addNode(c, 0, rootAnc));
    uncat.forEach((c) => addNode(c, 0, rootAnc));
  }

  function renderGoodsPager() {
    const pages = Math.max(1, Math.ceil(goodsTotal / goodsPageSize));
    if (goodsPage > pages) goodsPage = pages;
    $('goodsTotalLab').textContent = '共 ' + goodsTotal + ' 条';
    const box = $('goodsPagerBtns');
    box.innerHTML = '';
    const mk = (lab, page, disabled) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = lab;
      if (page === goodsPage) b.className = 'on';
      b.disabled = !!disabled;
      b.onclick = () => { goodsPage = page; loadGoods(); };
      box.appendChild(b);
    };
    mk('‹', Math.max(1, goodsPage - 1), goodsPage <= 1);
    const start = Math.max(1, goodsPage - 2);
    const end = Math.min(pages, start + 6);
    for (let p = start; p <= end; p++) mk(String(p), p, false);
    mk('›', Math.min(pages, goodsPage + 1), goodsPage >= pages);
  }

  async function loadGoods() {
    const q = $('goodsQ').value.trim();
    const en = $('goodsEnabled').value;
    const only = en === '1' ? '1' : '0';
    const offset = (goodsPage - 1) * goodsPageSize;
    // 分类与搜索可同时生效（在所选分类内搜）；点「全部分类」后才全库搜
    const cat = (selectedGoodsCat && selectedGoodsCat !== 'all') ? String(selectedGoodsCat) : '';
    const catId = Number(selectedGoodsCatId || 0) || 0;
    let url = '/api/erp/products?limit=' + goodsPageSize + '&offset=' + offset
      + '&only_enabled=' + only
      + (q ? '&q=' + encodeURIComponent(q) : '')
      + (cat ? '&category=' + encodeURIComponent(cat) : '')
      + (catId ? '&category_id=' + encodeURIComponent(String(catId)) : '');
    const j = await api(url);
    let rows = j.rows || [];
    if (en === 'stop') rows = rows.filter((r) => Number(r.is_stop || 0) === 1);
    goodsTotal = Number(j.total || rows.length || 0);
    window._goodsRows = rows;
    const tb = $('goodsTable').querySelector('tbody');
    tb.innerHTML = '';
    $('goodsStockSum').textContent = Number(j.stock_sum || 0).toLocaleString('zh-CN');
    if (!rows.length) {
      tb.innerHTML = `<tr><td colspan="16"><div class="empty">暂无商品 · 可点顶栏「吸收管家婆」同步真实档案</div></td></tr>`;
      renderGoodsPager();
      return;
    }
    rows.forEach((r, i) => {
      const tr = document.createElement('tr');
      const stock = Number(r.stock_qty != null ? r.stock_qty : 0);
      // 图片 CDN 路径各账套不同，有图先占位，后续接通本机缓存/正确域名
      const thumb = r.image
        ? `<span class="goods-thumb ph" title="${String(r.image).replace(/"/g, '')}">图</span>`
        : `<span class="goods-thumb ph">图</span>`;
      tr.innerHTML = `
        <td>${offset + i + 1}</td>
        <td><input type="checkbox" class="gchk" data-id="${r.id}"/></td>
        <td>${r.sku || ''}</td>
        <td>${thumb}</td>
        <td><button type="button" class="goods-name-link" data-edit="${r.id}">${r.name || ''}</button></td>
        <td>${r.brand || ''}</td>
        <td>${r.spec || ''}</td>
        <td>${r.model || ''}</td>
        <td class="num">${stock.toLocaleString('zh-CN')}</td>
        <td>${r.status_text || (Number(r.is_stop) ? '停用' : '启用')}</td>
        <td>${r.supplier || ''}</td>
        <td class="num">${money(r.cost)}</td>
        <td class="num">${money(r.price)}</td>
        <td class="num">${money(r.trade_price)}</td>
        <td>${r.goods_type || '普通商品'}</td>
        <td class="goods-ops">
          <button type="button" class="link" data-edit="${r.id}">编辑</button>
          <span class="goods-more-wrap">
            <button type="button" class="link goods-more-btn" data-more="${r.id}">更多</button>
            <div class="goods-more-menu" hidden>
              <button type="button" data-act="copy" data-id="${r.id}">复制</button>
              <button type="button" data-act="share" data-id="${r.id}">分享</button>
              <button type="button" data-act="toggle-stop" data-id="${r.id}" data-stop="${Number(r.is_stop || 0)}">${Number(r.is_stop) ? '启用' : '停用'}</button>
              <button type="button" data-act="detail" data-id="${r.id}">详情</button>
              <button type="button" data-act="delete" data-id="${r.id}" class="danger">删除</button>
            </div>
          </span>
        </td>`;
      tb.appendChild(tr);
    });
    tb.querySelectorAll('[data-edit]').forEach((el) => {
      el.onclick = () => openGoodsEdit(Number(el.dataset.edit));
    });
    tb.querySelectorAll('.goods-more-btn').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        toggleFloatingMoreMenu(b, '.goods-more-menu');
      };
    });
    tb.querySelectorAll('.goods-more-menu button').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        const id = Number(b.dataset.id);
        const act = b.dataset.act;
        closeFloatingMoreMenus();
        goodsMoreAction(id, act, Number(b.dataset.stop || 0));
      };
    });
    renderGoodsPager();
  }

  async function goodsMoreAction(id, act, curStop) {
    try {
      if (act === 'detail' || act === 'edit') {
        await openGoodsEdit(id);
        return;
      }
      if (act === 'share') {
        const j = await api('/api/erp/products/' + id);
        const p = (j && j.product) || j || {};
        const text = `${p.sku || ''} ${p.name || ''}`.trim();
        try {
          await navigator.clipboard.writeText(text);
          toast('已复制货号品名，可粘贴分享');
        } catch (_) {
          prompt('复制以下内容分享：', text);
        }
        return;
      }
      if (act === 'toggle-stop') {
        const j0 = await api('/api/erp/products/' + id);
        if (!j0.ok && !j0.product && !j0.id) {
          toast((j0 && j0.error) || '读商品失败', 'err');
          return;
        }
        const p = j0.product || j0;
        const next = curStop ? 0 : 1;
        if (!curStop && !confirm(`停用商品「${p.name || p.sku}」？停用后默认列表不显示。`)) return;
        const body = { ...p, id: Number(p.id || id), is_stop: next };
        const j = await api('/api/erp/products', { method: 'POST', body: JSON.stringify(body) });
        if (!j.ok) { toast(j.error || '保存失败', 'err'); return; }
        toast(next ? '已停用' : '已启用');
        loadGoods();
        return;
      }
      if (act === 'copy') {
        const j0 = await api('/api/erp/products/' + id);
        const p = (j0 && j0.product) || j0;
        if (!p || !(p.id || p.sku)) { toast((j0 && j0.error) || '读商品失败', 'err'); return; }
        const copy = JSON.parse(JSON.stringify(p));
        copy.id = 0;
        copy.sku = String(p.sku || 'SKU') + '-COPY';
        copy.name = String(p.name || '') + '（复制）';
        copy.gjp_id = null;
        copy.stock_qty = 0;
        copy.is_stop = 0;
        goodsEditDraft = copy;
        ensureTab('goods_edit', '新增商品');
        showTab('goods_edit');
        renderGoodsEdit();
        toast('已复制为新稿，改货号后保存');
        return;
      }
      if (act === 'delete') {
        if (!confirm('确定删除该商品？有库存或业务关联时将拒绝删除。')) return;
        const j = await api('/api/erp/products/delete', {
          method: 'POST',
          body: JSON.stringify({ id }),
        });
        if (!j.ok) { toast(j.error || '删除失败', 'err'); return; }
        toast('已删除');
        loadGoods();
      }
    } catch (err) {
      toast(err.message || '操作失败', 'err');
    }
  }

  function emptyGoodsDraft() {
    return {
      id: 0, sku: '', name: '', unit: 'PCS（个）', barcode: '', mem_code: '',
      category: '', supplier: '', brand: '', spec: '', model: '', note: '',
      cost: 0, price: 0, trade_price: 0, is_stop: 0, use_multi_unit: 0,
      goods_type: '普通商品',
      bill_unit: '开单时选择', buy_unit: '开单时选择', sale_unit: '开单时选择', stock_unit: '开单时选择',
      units: [{ unit_name: 'PCS（个）', rate: 1, is_base: 1 }],
      prices: [],
      bounds: [{ warehouse: '所有仓库', warehouse_id: 0, lower_qty: 0, upper_qty: 0 }],
      stocks: [],
    };
  }

  function priceMatrix(p) {
    const units = (p.units && p.units.length) ? p.units : [{ unit_name: p.unit || 'PCS', rate: 1, is_base: 1 }];
    const types = [
      { id: 1, name: '进价' }, { id: 2, name: '零售价' }, { id: 3, name: '批发价' },
      { id: 1118, name: '21+批发价' }, { id: 1119, name: '22+批发价' }, { id: 1120, name: '23+批发价' },
    ];
    const map = {};
    (p.prices || []).forEach((x) => {
      map[x.unit_name + '|' + x.price_id] = Number(x.price_value || 0);
    });
    const base = units.find((u) => Number(u.is_base)) || units[0];
    if (!(base.unit_name + '|1' in map)) map[base.unit_name + '|1'] = Number(p.cost || 0);
    if (!(base.unit_name + '|2' in map)) map[base.unit_name + '|2'] = Number(p.price || 0);
    if (!(base.unit_name + '|3' in map)) map[base.unit_name + '|3'] = Number(p.trade_price || p.price || 0);
    // 包装单位空价：按「个价 × rate」自动带出（对齐管家婆定价矩阵）
    units.forEach((u) => {
      if (Number(u.is_base)) return;
      const rate = Number(u.rate || 1);
      if (!(rate > 1.0001)) return;
      types.forEach((t) => {
        const key = u.unit_name + '|' + t.id;
        const baseKey = base.unit_name + '|' + t.id;
        if (!(key in map) || !(Number(map[key]) > 0)) {
          const bv = Number(map[baseKey] || 0);
          if (bv > 0) map[key] = Math.round(bv * rate * 1e6) / 1e6;
        }
      });
    });
    return { units, types, map, base };
  }

  function fmtUnitRate(r) {
    const n = Number(r);
    if (!Number.isFinite(n) || n <= 0) return '1';
    return Number.isInteger(n) ? String(n) : String(Math.round(n * 1e6) / 1e6);
  }

  function unitRatioHint(p) {
    const aux = (p.units || []).filter((u) => !Number(u.is_base) && Number(u.rate) > 1.0001);
    if (!aux.length) return '';
    const baseLab = shortBaseUnit(p.unit);
    const box = aux.find((u) => /箱|X/i.test(u.unit_name || ''));
    const mid = aux.find((u) => /盘|包|袋|R|D/i.test(u.unit_name || ''));
    if (box && mid) {
      const packs = Number(box.rate) / Number(mid.rate);
      const midName = /盘/.test(mid.unit_name) ? '盘' : (/袋/.test(mid.unit_name) ? '袋' : String(mid.unit_name || '袋'));
      const packsLab = Number.isInteger(packs) ? packs : (Math.round(packs * 100) / 100);
      return `比例提示：箱/${midName}/${baseLab} = <b>1 / ${packsLab} / ${fmtUnitRate(box.rate)}</b>（库存与成本一律按「${baseLab}」）`;
    }
    if (box) return `比例提示：箱/${baseLab} = <b>1 / ${fmtUnitRate(box.rate)}</b>`;
    if (mid) {
      const midName = /盘/.test(mid.unit_name) ? '盘' : (/袋/.test(mid.unit_name) ? '袋' : String(mid.unit_name || '袋'));
      return `比例提示：${midName}/${baseLab} = <b>1 / ${fmtUnitRate(mid.rate)}</b>`;
    }
    return '';
  }

  function shortBaseUnit(unit) {
    const u = String(unit || 'PCS（个）').trim();
    if (/pcs/i.test(u) || u === '个' || u === 'PCS') return 'PCS（个）';
    return u || 'PCS（个）';
  }

  function normalizeGoodsDraftUnits(p) {
    if (!p) return p;
    const baseLab = shortBaseUnit(p.unit);
    const oldBase = (p.units || []).find((u) => Number(u.is_base));
    const oldName = oldBase ? String(oldBase.unit_name || '') : String(p.unit || '');
    p.unit = baseLab;
    if (!p.units || !p.units.length) {
      p.units = [{ unit_name: baseLab, rate: 1, is_base: 1 }];
    } else {
      p.units = p.units.map((u) => (
        Number(u.is_base) ? { ...u, unit_name: baseLab, rate: 1 } : { ...u, is_base: 0 }
      ));
    }
    if (oldName && oldName !== baseLab && Array.isArray(p.prices)) {
      p.prices.forEach((pr) => {
        if (pr && pr.unit_name === oldName) pr.unit_name = baseLab;
      });
    }
    const pick = (v) => (v && String(v).trim()) || '开单时选择';
    p.bill_unit = pick(p.bill_unit);
    p.buy_unit = pick(p.buy_unit);
    p.sale_unit = pick(p.sale_unit);
    p.stock_unit = pick(p.stock_unit);
    return p;
  }

  function unitNameSelectHtml(i, cur) {
    const curN = String(cur || '袋').trim() || '袋';
    const safe = curN.replace(/"/g, '&quot;');
    // 固定窄输入 + 共用 datalist：避免原生 select 过宽、右侧箭头参差
    return `<input data-u-name="${i}" class="ge-uc-name" type="text" maxlength="4" list="geUnitNameList" value="${safe}" title="辅助单位" autocomplete="off"/>`;
  }

  function unitDefaultOptionsHtml(names, selected) {
    const cur = String(selected || '开单时选择');
    return names.map((n) => {
      const safe = String(n).replace(/"/g, '&quot;');
      return `<option value="${safe}" ${n === cur ? 'selected' : ''}>${safe}</option>`;
    }).join('');
  }

  function guessNextAuxName(p, auxCount) {
    const blob = `${p.category || ''} ${p.name || ''} ${p.sku || ''}`;
    if (auxCount === 0) {
      if (/\/\s*R\b|端子/.test(blob)) return '盘';
      if (/\/\s*D\b|胶壳|包/.test(blob)) return '包';
      return '包';
    }
    if (auxCount === 1) return '箱';
    return '辅助';
  }

  function renderGoodsEdit() {
    const p = normalizeGoodsDraftUnits(goodsEditDraft || emptyGoodsDraft());
    goodsEditDraft = p;
    const pm = priceMatrix(p);
    const aux = (p.units || []).filter((u) => !Number(u.is_base));
    const baseLab = shortBaseUnit(p.unit).replace(/"/g, '&quot;');
    const unitCards = aux.map((u, i) => `
      <div class="ge-unit-row-gjp">
        <span class="ge-uc-lab">辅助单位${i + 1}：</span>
        <span class="ge-uc-formula">
          <span class="ge-uc-one">1</span>
          ${unitNameSelectHtml(i, u.unit_name)}
          <span class="ge-uc-eq-sign">=</span>
          <input data-u-rate="${i}" class="ge-uc-rate" type="text" inputmode="decimal" value="${fmtUnitRate(u.rate)}"/>
          <span class="ge-uc-base">${baseLab}</span>
        </span>
        <button type="button" class="ge-uc-del" data-udel="${i}" title="删除">×</button>
      </div>`).join('') || `<div class="ge-unit-empty">尚未添加辅助单位 · 点下方「＋ 添加辅助单位」（端子常用盘/箱，胶壳常用包/箱）</div>`;
    const ratioHtml = unitRatioHint(p);
    const unitNames = ['开单时选择', baseLab, ...aux.map((u) => u.unit_name).filter(Boolean)]
      .filter((v, idx, arr) => arr.indexOf(v) === idx);
    const priceHead = pm.types.map((t) => `<th>${t.name}</th>`).join('');
    const priceBody = pm.units.map((u) => {
      const cells = pm.types.map((t) => {
        const v = pm.map[u.unit_name + '|' + t.id];
        const val = v != null ? v : '';
        return `<td><input data-price="${u.unit_name}|${t.id}" type="number" step="any" value="${val}"/></td>`;
      }).join('');
      return `<tr><td>${u.unit_name}${Number(u.is_base) ? '（基本）' : ''}</td>${cells}</tr>`;
    }).join('');
    const bounds = (p.bounds && p.bounds.length) ? p.bounds : [{ warehouse: '所有仓库', warehouse_id: 0, lower_qty: 0, upper_qty: 0 }];
    const boundRows = bounds.map((b, i) => `
      <tr>
        <td>${b.warehouse || '所有仓库'}</td>
        <td><input data-bu="${i}" type="number" step="any" value="${b.upper_qty || 0}"/></td>
        <td><input data-bl="${i}" type="number" step="any" value="${b.lower_qty || 0}"/></td>
        <td><button type="button" class="ge-add-link" data-bdel="${i}">删除</button></td>
      </tr>`).join('');
    $('goodsEditBody').innerHTML = `
      <div class="ge-sec">
        <h3>基本信息 <span class="ge-sec-extra">带 * 为必填</span></h3>
        <div class="ge-grid">
          <label><span class="req">*</span>商品名称</label>
          <input id="geName" value="${(p.name || '').replace(/"/g, '&quot;')}"/>
          <label><span class="req">*</span>货号或编号</label>
          <input id="geSku" value="${(p.sku || '').replace(/"/g, '&quot;')}"/>
          <label><span class="req">*</span>商品类型</label>
          <select id="geType"><option>普通商品</option></select>
          <label>商品分类</label>
          <input id="geCat" value="${(p.category || '').replace(/"/g, '&quot;')}"/>
          <label>商品条码</label>
          <input id="geBarcode" value="${(p.barcode || '').replace(/"/g, '&quot;')}"/>
          <label>默认供应商</label>
          <input id="geSup" value="${(p.supplier || '').replace(/"/g, '&quot;')}"/>
          <label><span class="req">*</span>基本单位</label>
          <input id="geUnit" value="${baseLab}"/>
          <label>品牌</label>
          <input id="geBrand" value="${(p.brand || '').replace(/"/g, '&quot;')}"/>
          <label>规格</label>
          <input id="geSpec" value="${(p.spec || '').replace(/"/g, '&quot;')}"/>
          <label>型号</label>
          <input id="geModel" value="${(p.model || '').replace(/"/g, '&quot;')}"/>
          <label>备注</label>
          <textarea id="geNote">${(p.note || '').replace(/</g, '&lt;')}</textarea>
        </div>
      </div>
      <div class="ge-sec">
        <h3>行业特性</h3>
        <div class="ge-toggle-row">
          <div class="ge-toggle">规格管理 <span class="sw" id="geSpecOff"></span> 已关闭</div>
          <div class="ge-toggle-desc">适用于服装等行业，用于对颜色、尺码管理</div>
        </div>
        <div class="ge-toggle-row">
          <div class="ge-toggle">多单位 <span class="sw ${Number(p.use_multi_unit) ? 'on' : ''}" id="geMultiSw"></span>
            ${Number(p.use_multi_unit) ? '已启用' : '已关闭'}</div>
          <div class="ge-toggle-desc">端子盘/箱、胶壳包/箱：如 1包=100 PCS（个）、1箱=1200 PCS（个）；成本按基本单位</div>
        </div>
      </div>
      <div class="ge-sec" id="geMultiSec" style="${Number(p.use_multi_unit) ? '' : 'display:none'}">
        <h3>多单位设置</h3>
        <div class="ge-unit-head">基本单位：<strong id="geBaseUnitLab">${baseLab}</strong></div>
        <datalist id="geUnitNameList"><option value="包"></option><option value="盘"></option><option value="箱"></option><option value="盒"></option></datalist>
        <div class="ge-unit-list" id="geUnitBody">${unitCards}</div>
        <button type="button" class="ge-add-link" id="geAddUnit">＋ 添加辅助单位</button>
        ${ratioHtml ? `<div class="ge-unit-ratio">${ratioHtml}</div>` : ''}
        <div class="ge-unit-defaults">
          <div class="ge-ud-item"><label>开单默认单位</label><select id="geBillUnit">${unitDefaultOptionsHtml(unitNames, p.bill_unit)}</select></div>
          <div class="ge-ud-item"><label>采购单位</label><select id="geBuyUnit">${unitDefaultOptionsHtml(unitNames, p.buy_unit)}</select></div>
          <div class="ge-ud-item"><label>销售单位</label><select id="geSaleUnit">${unitDefaultOptionsHtml(unitNames, p.sale_unit)}</select></div>
          <div class="ge-ud-item"><label>库存单位</label><select id="geStockUnit">${unitDefaultOptionsHtml(unitNames, p.stock_unit)}</select></div>
        </div>
      </div>
      <div class="ge-sec">
        <h3>价格</h3>
        <table class="ge-price-table">
          <thead><tr><th>商品单位</th>${priceHead}</tr></thead>
          <tbody>${priceBody}</tbody>
        </table>
        <div class="ge-hint">进价/售价以<strong>基本单位 PCS（个）</strong>为准；包/盘/箱价 = 个价 × 换算率（空位已自动带出，可改）</div>
      </div>
      <div class="ge-sec">
        <h3>库存信息</h3>
        <p style="margin:0;font-size:0.84rem;color:#64748b">新增商品时可录入各仓库期初库存与成本；当前库存合计
          <strong>${Number(p.stock_qty || 0).toLocaleString('zh-CN')}</strong>（${baseLab}）</p>
        <div class="ge-wh-pills" id="geWhPills">
          <button type="button" class="on">默认仓</button>
        </div>
      </div>
      <div class="ge-sec">
        <h3>库存预警</h3>
        <table class="ge-bound-table">
          <thead><tr><th>仓库</th><th>上限</th><th>下限</th><th></th></tr></thead>
          <tbody id="geBoundBody">${boundRows}</tbody>
        </table>
        <button type="button" class="ge-add-link" id="geAddBound">＋ 添加特殊预警</button>
      </div>`;
    $('geMultiSw').onclick = () => {
      p.use_multi_unit = Number(p.use_multi_unit) ? 0 : 1;
      collectGoodsEditFields();
      renderGoodsEdit();
    };
    if ($('geAddUnit')) $('geAddUnit').onclick = () => {
      collectGoodsEditFields();
      if (!goodsEditDraft.units) goodsEditDraft.units = [{ unit_name: goodsEditDraft.unit, rate: 1, is_base: 1 }];
      const n = (goodsEditDraft.units.filter((u) => !Number(u.is_base)).length);
      goodsEditDraft.units.push({ unit_name: guessNextAuxName(goodsEditDraft, n), rate: 1, is_base: 0 });
      goodsEditDraft.use_multi_unit = 1;
      renderGoodsEdit();
    };
    document.querySelectorAll('[data-udel]').forEach((btn) => {
      btn.onclick = () => {
        collectGoodsEditFields();
        const auxAll = (goodsEditDraft.units || []).filter((u) => !Number(u.is_base));
        auxAll.splice(Number(btn.dataset.udel), 1);
        const base = (goodsEditDraft.units || []).find((u) => Number(u.is_base)) || {
          unit_name: goodsEditDraft.unit || 'PCS（个）', rate: 1, is_base: 1,
        };
        goodsEditDraft.units = [base, ...auxAll];
        renderGoodsEdit();
      };
    });
    // 改单位名/换算率后刷新价格矩阵带出
    document.querySelectorAll('[data-u-rate], [data-u-name]').forEach((inp) => {
      inp.onchange = () => { collectGoodsEditFields(); renderGoodsEdit(); };
    });
    $('geAddBound').onclick = () => {
      collectGoodsEditFields();
      goodsEditDraft.bounds = goodsEditDraft.bounds || [];
      goodsEditDraft.bounds.push({ warehouse: '特殊仓', warehouse_id: Date.now() % 100000, lower_qty: 0, upper_qty: 0 });
      renderGoodsEdit();
    };
    $('geBoundBody').querySelectorAll('[data-bdel]').forEach((btn) => {
      btn.onclick = () => {
        collectGoodsEditFields();
        goodsEditDraft.bounds.splice(Number(btn.dataset.bdel), 1);
        renderGoodsEdit();
      };
    });
  }

  function collectGoodsEditFields() {
    if (!goodsEditDraft) return;
    const p = goodsEditDraft;
    p.name = $('geName').value.trim();
    p.sku = $('geSku').value.trim();
    p.category = $('geCat').value.trim();
    p.barcode = $('geBarcode').value.trim();
    p.supplier = $('geSup').value.trim();
    p.unit = $('geUnit').value.trim() || 'PCS（个）';
    p.brand = $('geBrand').value.trim();
    p.spec = $('geSpec').value.trim();
    p.model = $('geModel').value.trim();
    p.note = $('geNote').value;
    p.goods_type = $('geType').value;
    // units
    const base = { unit_name: p.unit, rate: 1, is_base: 1 };
    const aux = [];
    document.querySelectorAll('[data-u-name]').forEach((inp) => {
      const i = Number(inp.dataset.uName);
      const rateEl = document.querySelector(`[data-u-rate="${i}"]`);
      const rateRaw = String((rateEl && rateEl.value) || '').replace(/,/g, '').trim();
      const rateNum = Number(rateRaw);
      aux[i] = {
        unit_name: inp.value.trim() || '辅助单位',
        rate: Number.isFinite(rateNum) && rateNum > 0 ? rateNum : 1,
        is_base: 0,
      };
    });
    p.units = [base, ...aux.filter(Boolean)];
    const pickUnit = (id) => (($(id) && $(id).value) || '开单时选择').trim() || '开单时选择';
    if ($('geBillUnit')) p.bill_unit = pickUnit('geBillUnit');
    if ($('geBuyUnit')) p.buy_unit = pickUnit('geBuyUnit');
    if ($('geSaleUnit')) p.sale_unit = pickUnit('geSaleUnit');
    if ($('geStockUnit')) p.stock_unit = pickUnit('geStockUnit');
    // prices
    const prices = [];
    document.querySelectorAll('[data-price]').forEach((inp) => {
      const [unit_name, price_id] = inp.dataset.price.split('|');
      const names = { 1: '进价', 2: '零售价', 3: '批发价', 1118: '21+批发价', 1119: '22+批发价', 1120: '23+批发价' };
      prices.push({
        unit_name, price_id: Number(price_id), price_name: names[price_id] || ('价格' + price_id),
        price_value: Number(inp.value || 0),
      });
      if (unit_name === p.unit || (p.units[0] && unit_name === p.units[0].unit_name)) {
        if (Number(price_id) === 1) p.cost = Number(inp.value || 0);
        if (Number(price_id) === 2) p.price = Number(inp.value || 0);
        if (Number(price_id) === 3) p.trade_price = Number(inp.value || 0);
      }
    });
    p.prices = prices;
    const bounds = [];
    document.querySelectorAll('[data-bu]').forEach((inp) => {
      const i = Number(inp.dataset.bu);
      const lo = document.querySelector(`[data-bl="${i}"]`);
      const old = (p.bounds || [])[i] || {};
      bounds[i] = {
        warehouse: old.warehouse || '所有仓库',
        warehouse_id: old.warehouse_id || 0,
        upper_qty: Number(inp.value || 0),
        lower_qty: Number(lo && lo.value || 0),
      };
    });
    p.bounds = bounds.filter(Boolean);
  }

  async function openGoodsEdit(id) {
    if (id) {
      const j = await api('/api/erp/products/' + id);
      if (!j.ok) { alert(j.error || '加载失败'); return; }
      goodsEditDraft = j.product;
    } else {
      goodsEditDraft = emptyGoodsDraft();
    }
    ensureTab('goods_edit', id ? '编辑商品' : '新增商品');
    showTab('goods_edit');
    renderGoodsEdit();
  }

  async function saveGoodsEdit() {
    collectGoodsEditFields();
    const body = Object.assign({}, goodsEditDraft);
    for (let i = 0; i < 3; i++) {
      const j = await api('/api/erp/products', { method: 'POST', body: JSON.stringify(body) });
      if (j && j.ok) {
        alert('保存成功');
        ensureTab('goods', '商品信息');
        showTab('goods');
        loadGoods();
        return;
      }
      const kind = j && j.need_confirm;
      if (!kind) { alert((j && j.error) || '保存失败'); return; }
      if (!confirm((j && j.error) || '确认仍要保存？')) return;
      if (kind === 'dup_name') body.force_dup_name = true;
      else if (kind === 'dup_barcode') body.force_dup_barcode = true;
    }
    alert('保存失败');
  }

  async function loadStock(opts) {
    opts = opts || {};
    const onlyNeg = !!opts.onlyNeg || !!window._stockOnlyNeg;
    const q = ($('stockQ') && $('stockQ').value.trim()) || '';
    const showZero = !!( $('stockShowZero') && $('stockShowZero').checked );
    const showNeg = onlyNeg ? true : !!( !$('stockShowNeg') || $('stockShowNeg').checked );
    if (onlyNeg && $('stockShowNeg')) $('stockShowNeg').checked = true;
    // 日期筛选：优先尝试传参给后端，后端不支持则前端过滤
    const dr = getStockDateRange(stockDateRange);
    let url = '/api/erp/inventory' + (q ? '?q=' + encodeURIComponent(q) : '');
    if (dr) {
      url += (q ? '&' : '?') + 'from_date=' + encodeURIComponent(dr.from) + '&to_date=' + encodeURIComponent(dr.to);
    }
    const j = await api(url);
    let rows = j.rows || []
    const negAll = (j.rows || []).filter((r) => Number(r.stock_qty != null ? r.stock_qty : r.qty || 0) < -0.0001).length;
    const zeroAll = (j.rows || []).filter((r) => Math.abs(Number(r.stock_qty != null ? r.stock_qty : r.qty || 0)) <= 0.0001).length;
    rows = rows.filter((r) => {
      const qty = Number(r.stock_qty != null ? r.stock_qty : r.qty || 0);
      if (onlyNeg) return qty < -0.0001;
      if (!showZero && Math.abs(qty) <= 0.0001) return false;
      if (!showNeg && qty < -0.0001) return false;
      return true;
    });
    // 分类筛选：前端过滤（后端 inventory API 不支持 category 参数）
    if (stockSelectedCat !== 'all') {
      rows = rows.filter((r) => String(r.category || r.cat_name || '') === stockSelectedCat);
    }
    // 日期前端兜底过滤：若后端未按日期过滤（返回数据包含非目标日期的行），在此处做二次过滤
    if (dr) {
      const fromD = dr.from, toD = dr.to;
      rows = rows.filter((r) => {
        const d = String(r.created_at || r.updated_at || r.modify_time || r.stock_date || '').slice(0, 10);
        if (!d) return true; // 无日期字段不过滤
        return d >= fromD && d <= toD;
      });
    }
    window._stockRows = rows;
    const tb = $('stockTable').querySelector('tbody');
    const foot = $('stockTableFoot');
    tb.innerHTML = '';
    if (foot) foot.innerHTML = '';
    const distEl = $('stockDistSummary');
    const kpiEl = $('stockKpiCards');
    if (!rows.length) {
      if (distEl) {
        distEl.innerHTML = `口径（管家婆）：实时库存=过账账面 · 占用=已过账销订未发 · <strong>草稿不占</strong> · 可用=实时−占用`
          + `　· 负库存 <strong style="color:#b91c1c">${negAll}</strong> 行 · 零库存 ${zeroAll} 行`
          + (onlyNeg ? '　<strong style="color:#b91c1c">当前：只看负库存</strong>' : '');
      }
      if (kpiEl) kpiEl.innerHTML = smartKpiHtml([{label:'实时库存金额',value:'0元'},{label:'可用库存数量',value:'0个'},{label:'库存不足商品数',value:0},{label:'库存积压商品数',value:0}]);
      tb.innerHTML = `<tr><td colspan="9"><div class="empty">${onlyNeg ? '暂无负库存' : '暂无匹配库存'}</div></td></tr>`;
      renderMobileStockCards([]);
      return;
    }
    const byWh = {};
    let totalQty = 0;
    let totalRes = 0;
    let totalAvail = 0;
    let totalAmt = 0;
    let negCnt = 0;
    const lowSkus = new Set();
    const overSkus = new Set();
    rows.forEach((r) => {
      const qty = Number(r.stock_qty != null ? r.stock_qty : r.qty || 0);
      const res = Number(r.reserved_qty || 0);
      const avail = r.available_qty != null ? Number(r.available_qty) : (qty - res);
      const cost = Number(r.cost || r.avg_cost || 0);
      const wh = r.warehouse || '默认仓';
      byWh[wh] = (byWh[wh] || 0) + qty;
      totalQty += qty;
      totalRes += res;
      totalAvail += avail;
      totalAmt += qty * cost;
      if (qty < -0.0001) negCnt += 1;
      if (avail <= 0) lowSkus.add(r.sku);
      if (avail >= 1000) overSkus.add(r.sku);
    });
    if (kpiEl) {
      kpiEl.innerHTML = smartKpiHtml([
        {label: '实时库存金额', value: money(totalAmt)},
        {label: '可用库存数量', value: totalAvail.toLocaleString('zh-CN') + '个'},
        {label: '库存不足商品数', value: lowSkus.size},
        {label: '库存积压商品数', value: overSkus.size},
      ]);
    }
    if (distEl) {
      const parts = Object.keys(byWh).sort().map((w) => `${w} ${Number(byWh[w]).toLocaleString('zh-CN')}`);
      distEl.innerHTML = `口径（管家婆）：实时库存=过账账面 · 占用=已过账销订未发 · <strong>草稿不占</strong> · 可用=实时−占用`
        + `　· 筛选后负库存 <strong style="color:#b91c1c">${negCnt}</strong> / 全库 ${negAll}`
        + (onlyNeg ? '　<strong style="color:#b91c1c">只看负库存</strong>' : '')
        + `<br/>仓库分布：${parts.join(' · ')}　实时 <strong>${totalQty.toLocaleString('zh-CN')}</strong>　订单占 ${totalRes.toLocaleString('zh-CN')}　可用 <strong>${totalAvail.toLocaleString('zh-CN')}</strong>　库存金额 <strong>${money(totalAmt)}</strong>`;
    }
    rows.slice(0, 500).forEach((r, i) => {
      const tr = document.createElement('tr');
      const qty = Number(r.stock_qty != null ? r.stock_qty : r.qty || 0);
      const res = Number(r.reserved_qty || 0);
      const avail = r.available_qty != null ? Number(r.available_qty) : (qty - res);
      const cost = Number(r.cost || r.avg_cost || 0);
      const qtyStyle = qty < -0.0001 ? ' style="color:#b91c1c;font-weight:700"' : '';
      const name = String(r.name || '');
      const tradePrice = r.trade_price != null ? r.trade_price : (r.price || 0);
      tr.innerHTML = `
        <td>${r.warehouse || ''}</td>
        <td class="cell-ellipsis" title="${name.replace(/"/g, '&quot;')}">${name}</td>
        <td>${r.sku || ''}</td>
        <td class="num"${qtyStyle}>${qty.toLocaleString('zh-CN')}</td>
        <td class="num">${money(cost)}</td>
        <td class="num">${money(qty * cost)}</td>
        <td class="num">${money(tradePrice)}</td>
        <td>${r.unit || ''}</td>
        <td><button type="button" class="btn-ghost" onclick="viewStockDetail('${(r.sku||'').replace(/'/g,"\\'")}','${(r.warehouse||'').replace(/'/g,"\\'")}')" title="查看详情">详情</button></td>`;
      tb.appendChild(tr);
    });
    if (foot) {
      const showN = Math.min(rows.length, 500);
      foot.innerHTML = `<tr class="docs-total-row"><td colspan="3">合计（显示 ${showN} / 共 ${rows.length} 行）</td>
        <td class="num">${totalQty.toLocaleString('zh-CN')}</td>
        <td></td>
        <td class="num">${money(totalAmt)}</td>
        <td></td>
        <td></td>
        <td></td></tr>`;
    }
    renderMobileStockCards(rows);
  }

  /** 渲染库存查询左侧商品分类树 */
  async function renderStockCatTree() {
    const tree = $('stockCatTree');
    const q = ($('stockCatQ') && $('stockCatQ').value || '').trim().toLowerCase();
    if (!tree) return;
    tree.innerHTML = '';
    // 全部商品根节点
    const allBtn = document.createElement('button');
    allBtn.type = 'button';
    allBtn.dataset.cat = 'all';
    allBtn.dataset.catId = '0';
    allBtn.className = stockSelectedCat === 'all' ? 'on' : '';
    allBtn.textContent = '全部商品';
    allBtn.onclick = () => selectStockCategory('all', 0);
    tree.appendChild(allBtn);

    // 尝试从 product-categories API 获取分类，失败则从 inventory 数据中提取
    let cats = [];
    try {
      const j = await api('/api/erp/product-categories');
      cats = j.rows || [];
    } catch (e) {
      // 降级：从 productList 提取分类
      try {
        const pj = await api('/api/erp/products?limit=200&only_enabled=1');
        const catSet = new Map();
        (pj.rows || []).forEach((p) => {
          const cn = (p.category || p.cat_name || '').trim();
          if (cn && !catSet.has(cn)) catSet.set(cn, { name: cn, id: 0, parent_id: 0 });
        });
        cats = Array.from(catSet.values());
      } catch (e2) { /* 静默：无分类数据时仅显示全部商品 */ }
    }

    // 只取一级分类（parent_id === 0 或无 parent_id），按 sort_order 或 name 排序
    const roots = cats.filter((c) => Number(c.parent_id || 0) === 0).sort(
      (a, b) => (Number(a.sort_order || 0) - Number(b.sort_order || 0)) || ((a.name || '').localeCompare(b.name || '', 'zh-CN'))
    );

    const filterQ = (c) => {
      if (!q) return true;
      return (c.name || '').toLowerCase().includes(q);
    };

    roots.forEach((c) => {
      if (!filterQ(c)) return;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.cat = c.name || '';
      btn.dataset.catId = String(c.id || 0);
      btn.className = (stockSelectedCat === (c.name || '')) ? 'on' : '';
      btn.textContent = c.name || '';
      btn.onclick = () => selectStockCategory(c.name || '', Number(c.id || 0));
      tree.appendChild(btn);
    });

    if (tree.children.length <= 1) {
      const hint = document.createElement('div');
      hint.style.cssText = 'padding:12px 14px;font-size:0.8rem;color:#94a3b8;';
      hint.textContent = cats.length ? '无匹配分类' : '暂无分类数据';
      tree.appendChild(hint);
    }
  }

  function selectStockCategory(name, id) {
    stockSelectedCat = name || 'all';
    stockSelectedCatId = Number(id || 0) || 0;
    renderStockCatTree();
    loadStock().catch((e) => toast(e.message || '加载失败', 'err'));
  }

  async function loadStockWarn(opts) {
    opts = opts || {};
    const statsMode = !!opts.statsMode;
    if ($('stockWarnTitle') && !statsMode) $('stockWarnTitle').textContent = '库存预警';
    const q = (($('stockWarnQ') && $('stockWarnQ').value) || '').trim().toLowerCase();
    const j = await api('/api/erp/low-stock?limit=1000');
    let rows = j.rows || [];
    if (q) {
      rows = rows.filter((r) =>
        String(r.sku || '').toLowerCase().includes(q)
        || String(r.name || '').toLowerCase().includes(q)
        || String(r.warehouse || '').toLowerCase().includes(q)
        || String(r.brand || '').toLowerCase().includes(q)
      );
    }
    const tb = $('stockWarnTable') && $('stockWarnTable').querySelector('tbody');
    const foot = $('stockWarnTableFoot');
    const sum = $('stockWarnSummary');
    const whBox = $('stockWarnWhKpis');
    if (!tb) return;
    tb.innerHTML = '';
    if (foot) foot.innerHTML = '';
    const total = Number(j.count || rows.length || 0);
    const thr = Number(j.threshold || 10);
    // 按仓 KPI
    const byWh = {};
    rows.forEach((r) => {
      const wh = r.warehouse || '（未分仓）';
      if (!byWh[wh]) byWh[wh] = { n: 0, qty: 0, amt: 0 };
      const qty = Number(r.stock_qty || 0);
      const cost = Number(r.cost || 0);
      const amt = Number(r.stock_amt != null ? r.stock_amt : qty * cost);
      byWh[wh].n += 1;
      byWh[wh].qty += qty;
      byWh[wh].amt += amt;
    });
    const whList = Object.keys(byWh).sort((a, b) => byWh[b].n - byWh[a].n);
    if (sum) {
      sum.innerHTML = total
        ? `有 <strong>${total}</strong> 个商品低于库存预警线（默认 &lt; ${thr}），涉及 <strong>${whList.length}</strong> 个仓库；当前筛选 ${rows.length} 行。`
        : `暂无低于预警线（&lt; ${thr}）的商品。`;
    }
    if (whBox) {
      if (whList.length) {
        whBox.hidden = false;
        whBox.innerHTML = '<div class="sw-wh-lab">按仓预警</div>'
          + whList.slice(0, 12).map((wh) => {
            const x = byWh[wh];
            return `<button type="button" class="sw-wh-chip" data-wh="${wh.replace(/"/g, '')}">`
              + `<strong>${wh}</strong><span>${x.n} SKU</span>`
              + `<span class="num">${money(x.amt)}</span></button>`;
          }).join('');
        whBox.querySelectorAll('button.sw-wh-chip').forEach((b) => {
          b.onclick = () => {
            if ($('stockWarnQ')) $('stockWarnQ').value = b.dataset.wh || '';
            loadStockWarn({ statsMode }).catch((e) => toast(e.message || '加载失败', 'err'));
          };
        });
      } else {
        whBox.hidden = true;
        whBox.innerHTML = '';
      }
    }
    if (!rows.length) {
      tb.innerHTML = `<tr><td colspan="11"><div class="empty">${total ? '无匹配筛选' : '暂无库存预警'}</div></td></tr>`;
      return;
    }
    let qtySum = 0;
    let amtSum = 0;
    rows.forEach((r, i) => {
      const qty = Number(r.stock_qty || 0);
      const cost = Number(r.cost || 0);
      const amt = Number(r.stock_amt != null ? r.stock_amt : qty * cost);
      qtySum += qty;
      amtSum += amt;
      const tr = document.createElement('tr');
      tr.className = 'sw-row-click';
      tr.title = '点击查看出入库明细';
      tr.dataset.sku = r.sku || '';
      tr.dataset.wh = r.warehouse || '';
      tr.innerHTML = `
        <td>${i + 1}</td>
        <td>${r.warehouse || ''}</td>
        <td>${r.sku || ''}</td>
        <td>${r.name || ''}</td>
        <td>${r.brand || ''}</td>
        <td>${r.spec || ''}</td>
        <td class="num" style="color:#b91c1c;font-weight:600">${qty.toLocaleString('zh-CN')}</td>
        <td class="num">${Number(r.warn_qty != null ? r.warn_qty : thr).toLocaleString('zh-CN')}</td>
        <td class="num">${money(cost)}</td>
        <td class="num">${money(amt)}</td>
        <td>${r.unit || ''}</td>`;
      tr.onclick = () => {
        if (!r.sku) { toast('该行无货号', 'err'); return; }
        viewStockDetail(r.sku, r.warehouse || '').catch((e) => toast(e.message || '打开明细失败', 'err'));
      };
      tb.appendChild(tr);
    });
    if (foot) {
      foot.innerHTML = `<tr class="docs-total-row"><td colspan="6">合计（${rows.length} 行）</td>
        <td class="num">${qtySum.toLocaleString('zh-CN')}</td><td></td><td></td>
        <td class="num">${money(amtSum)}</td><td></td></tr>`;
    }
  }

  // ===== 库存历史明细（对齐管家婆图2） =====
  let _stockHistoryCtx = { sku: '', warehouse: '' };

  async function viewStockDetail(sku, warehouse) {
    if (!sku) { toast('缺少货号', 'err'); return; }
    _stockHistoryCtx = { sku, warehouse: warehouse || '' };

    // 显示弹窗
    const mask = $('stockHistoryMask');
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');

    // 设置标题
    $('stockHistorySku').textContent = sku;
    $('stockHistoryWh').textContent = warehouse || '全部仓库';

    // 默认查询最近6个月
    const end = new Date();
    const start = new Date();
    start.setMonth(start.getMonth() - 6);
    $('stockHistoryEnd').value = end.toISOString().split('T')[0];
    $('stockHistoryStart').value = start.toISOString().split('T')[0];

    await loadStockHistory();
  }

  async function loadStockHistory() {
    const { sku, warehouse } = _stockHistoryCtx;
    const startDate = $('stockHistoryStart').value || '';
    const endDate = $('stockHistoryEnd').value || '';

    $('stockHistoryBody').innerHTML = '<tr><td colspan="12" class="empty">加载中…</td></tr>';

    try {
      let url = '/api/erp/sku-stock-history?sku=' + encodeURIComponent(sku);
      if (warehouse) url += '&warehouse=' + encodeURIComponent(warehouse);
      if (startDate) url += '&start_date=' + encodeURIComponent(startDate);
      if (endDate) url += '&end_date=' + encodeURIComponent(endDate);

      const j = await api(url);
      if (!j.ok) {
        $('stockHistoryBody').innerHTML = `<tr><td colspan="12" class="empty">${j.error || '加载失败'}</td></tr>`;
        return;
      }

      // 更新商品名
      $('stockHistoryName').textContent = j.name || '-';

      // 更新公式区
      const s = j.summary || {};
      $('shOpeningQty').textContent = Number(s.opening_qty || 0).toLocaleString('zh-CN');
      $('shTotalIn').textContent = Number(s.total_in || 0).toLocaleString('zh-CN');
      $('shTotalOut').textContent = Number(s.total_out || 0).toLocaleString('zh-CN');
      $('shClosingQty').textContent = Number(s.closing_qty || 0).toLocaleString('zh-CN');

      // 渲染明细表
      const rows = j.rows || [];
      if (!rows.length) {
        $('stockHistoryBody').innerHTML = '<tr><td colspan="12" class="empty">该期间无出入库记录</td></tr>';
        return;
      }

      $('stockHistoryBody').innerHTML = rows.map((r) => {
        const qtyIn = Number(r.qty_in || 0);
        const qtyOut = Number(r.qty_out || 0);
        return `<tr>
          <td>${r.date || ''}</td>
          <td>${r.biz_type || ''}</td>
          <td>${r.doc_name || ''}</td>
          <td>${r.doc_no || ''}</td>
          <td>${r.sku || ''}</td>
          <td>${r.product_name || ''}</td>
          <td>${r.unit || ''}</td>
          <td class="num">${Number(r.qty_before || 0).toLocaleString('zh-CN')}</td>
          <td class="num" style="color:#16a34a">${qtyIn > 0 ? '+' + qtyIn.toLocaleString('zh-CN') : ''}</td>
          <td class="num" style="color:#dc2626">${qtyOut > 0 ? '-' + qtyOut.toLocaleString('zh-CN') : ''}</td>
          <td class="num" style="font-weight:600">${Number(r.qty_after || 0).toLocaleString('zh-CN')}</td>
          <td>${r.warehouse || ''}</td>
        </tr>`;
      }).join('');
    } catch (e) {
      $('stockHistoryBody').innerHTML = `<tr><td colspan="12" class="empty">${e.message || '加载失败'}</td></tr>`;
    }
  }

  function closeStockHistory() {
    const mask = $('stockHistoryMask');
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
  }

  // 绑定库存历史弹窗事件
  if ($('btnStockHistoryClose')) {
    $('btnStockHistoryClose').onclick = closeStockHistory;
  }
  if ($('btnStockHistoryFilter')) {
    $('btnStockHistoryFilter').onclick = loadStockHistory;
  }
  if ($('stockHistoryMask')) {
    $('stockHistoryMask').addEventListener('click', (e) => {
      if (e.target === $('stockHistoryMask')) closeStockHistory();
    });
  }
  // ESC关闭
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('stockHistoryMask') && $('stockHistoryMask').style.display === 'flex') {
      closeStockHistory();
    }
  });

  function partnerCode(r, isCust) {
    const raw = String(r.code || r.partner_no || r.gjp_id || r.id || '').trim();
    if (/^[CS]\d+/i.test(raw)) return raw;
    const n = String(r.id || raw || '').replace(/\D/g, '') || '0';
    return (isCust ? 'C' : 'S') + n.padStart(4, '0');
  }

  /** 管家婆销售单「单据来源」三档推断（有关联单号优先「自动转入」，不被库内默认「手工开单」盖住） */
  function billSourceLabel(r) {
    const rem = String(r.remark || '');
    if (/微商城|商城下单|网店/.test(rem) || /微商城|商城/.test(String(r.bill_source || r.doc_source || ''))) {
      return '微商城下单';
    }
    if (r.ref_doc_no || /关联销售订单|关联进货订单|订单转入|自动转入|转销售单|转进货单/.test(rem)) {
      return '自动转入';
    }
    const raw = String(r.bill_source || r.doc_source || r.source || '').trim();
    if (raw && raw !== '手工开单' && raw !== '手动开单') return raw;
    return '手工开单';
  }

  async function loadPartners() {
    document.querySelectorAll('#partnerKind button').forEach((b) => b.classList.toggle('on', b.dataset.k === partnerKind));
    const canWrite = partnerKind === 'customer' ? hasErpPerm('erp.customers.write') : hasErpPerm('erp.suppliers.write');
    const bn = $('btnNewPartner');
    if (bn) bn.style.display = canWrite ? '' : 'none';
    const isCust = partnerKind === 'customer';
    const head = $('partnerTableHead');
    if (head) {
      // 对齐管家婆：编号·名称·分类·期初·累计·额度·控制·销售价格·统一/特殊折扣·默认业务员·状态·创建时间（保留联系人电话便于打电话）
      head.innerHTML = isCust
        ? '<tr><th>#</th><th>客户编号</th><th>客户名称</th><th>客户分类</th><th class="num">期初应收(元)</th><th class="num">累计应收(元)</th><th class="num">应收额度</th><th>应收控制</th><th>销售价格</th><th>统一折扣</th><th>特殊折扣</th><th>默认业务员</th><th>联系人</th><th>电话</th><th>状态</th><th>创建时间</th><th>操作</th></tr>'
        : '<tr><th>#</th><th>供应商编号</th><th>供应商名称</th><th>供应商分类</th><th class="num">期初应付(元)</th><th class="num">累计应付(元)</th><th class="num">应付额度</th><th>应付控制</th><th>采购价格</th><th>统一折扣</th><th>特殊折扣</th><th>默认业务员</th><th>联系人</th><th>电话</th><th>状态</th><th>创建时间</th><th>操作</th></tr>';
    }
    const q = $('partnerQ').value.trim();
    let url = '/api/erp/partners?kind=' + encodeURIComponent(partnerKind);
    if (q) url += '&q=' + encodeURIComponent(q);
    const [j, balJ] = await Promise.all([
      api(url),
      api('/api/erp/partner-balances?kind=' + encodeURIComponent(partnerKind)).catch(() => ({ rows: [] })),
    ]);
    const balMap = {};
    (balJ.rows || []).forEach((b) => {
      balMap[String(b.name || '')] = b;
    });
    let rows = j.rows || [];
    if (q) {
      const ql = q.toLowerCase();
      rows = rows.filter((r) => {
        const code = partnerCode(r, isCust);
        return code.toLowerCase().includes(ql)
          || String(r.name || '').toLowerCase().includes(ql)
          || String(r.phone || '').toLowerCase().includes(ql)
          || String(r.contact || '').toLowerCase().includes(ql)
          || String(r.category || '').toLowerCase().includes(ql)
          || String(r.salesperson || r.default_salesperson || '').toLowerCase().includes(ql);
      });
    }
    const tb = $('partnerTable').querySelector('tbody');
    tb.innerHTML = '';
    if (!rows.length) {
      tb.innerHTML = `<tr><td colspan="17"><div class="empty">暂无往来 · 点「新建」直接建档（不必回管家婆）</div></td></tr>`;
      return;
    }
    rows.forEach((r, i) => {
      const tr = document.createElement('tr');
      const balRow = balMap[String(r.name || '')] || {};
      const bal = Number(balRow.balance != null ? balRow.balance : 0);
      // 期初：优先档案字段；否则用贷方/借方近似占位（无开账时显示 0）
      const opening = Number(
        r.opening_ar != null ? r.opening_ar
          : (r.opening_ap != null ? r.opening_ap
            : (r.opening_balance != null ? r.opening_balance : (balRow.opening != null ? balRow.opening : 0)))
      );
      const limitRaw = r.credit_limit != null ? r.credit_limit : r.ar_limit;
      const limitTxt = (limitRaw == null || limitRaw === '' || Number(limitRaw) <= 0) ? '不限制' : money(limitRaw);
      const ctrl = r.credit_control || r.ar_control || '不控制';
      const priceLab = r.sale_price_name || r.price_type || r.default_price || (isCust ? '零售价' : '进价');
      const uniDisc = r.unified_discount != null && r.unified_discount !== ''
        ? (String(r.unified_discount).includes('%') ? r.unified_discount : (Number(r.unified_discount) > 0 ? (Number(r.unified_discount) <= 1 ? (Number(r.unified_discount) * 100) + '%' : r.unified_discount + '%') : '不打折'))
        : '不打折';
      const specDisc = r.special_discount || r.spec_discount || '—';
      const sp = r.salesperson || r.default_salesperson || r.salesman || '—';
      const st = Number(r.is_stop || 0) ? '停用' : '启用';
      tr.innerHTML = `
        <td>${i + 1}</td>
        <td>${partnerCode(r, isCust)}</td>
        <td>${r.name || ''}</td>
        <td>${r.category || '未分类'}</td>
        <td class="num">${money(opening)}</td>
        <td class="num">${money(bal)}</td>
        <td class="num">${limitTxt}</td>
        <td>${ctrl}</td>
        <td>${priceLab}</td>
        <td>${uniDisc}</td>
        <td>${specDisc}</td>
        <td>${sp}</td>
        <td>${r.contact || ''}</td>
        <td>${r.phone || ''}</td>
        <td>${st}</td>
        <td>${String(r.created_at || '').replace('T', ' ').slice(0, 19)}</td>
        <td>${canWrite ? '<button type="button" class="link-muted btn-edit-p">编辑</button> ' : ''}<button type="button" class="link-muted btn-more-p">更多 ▾</button></td>`;
      const editBtn = tr.querySelector('.btn-edit-p');
      if (editBtn) editBtn.onclick = () => savePartner(r);
      const moreBtn = tr.querySelector('.btn-more-p');
      if (moreBtn) {
        moreBtn.onclick = (ev) => {
          ev.stopPropagation();
          openPartnerQuickMenu(r, moreBtn);
        };
      }
      tb.appendChild(tr);
    });
  }

  function openPartnerQuickMenu(r, anchor) {
    const name = String((r && r.name) || '').trim();
    if (!name) return;
    let menu = $('partnerQuickMenu');
    if (!menu) {
      menu = document.createElement('div');
      menu.id = 'partnerQuickMenu';
      menu.style.cssText = 'position:fixed;z-index:10050;background:#fff;border:1px solid #e2e8f0;border-radius:8px;box-shadow:0 8px 24px rgba(15,23,42,.12);padding:6px;min-width:160px';
      document.body.appendChild(menu);
    }
    const isCust = partnerKind !== 'supplier';
    menu.innerHTML = isCust
      ? `<button type="button" data-act="so">开销售订单</button>
         <button type="button" data-act="out">开销售单</button>
         <button type="button" data-act="recv">收款</button>
         <button type="button" data-act="recon">客户对账</button>`
      : `<button type="button" data-act="po">开进货订单</button>
         <button type="button" data-act="in">开进货单</button>
         <button type="button" data-act="pay">付款</button>`;
    menu.querySelectorAll('button').forEach((b) => {
      b.style.cssText = 'display:block;width:100%;text-align:left;border:0;background:transparent;padding:8px 10px;cursor:pointer;font-size:13px';
      b.onmouseenter = () => { b.style.background = '#f1f5f9'; };
      b.onmouseleave = () => { b.style.background = 'transparent'; };
      b.onclick = async () => {
        menu.style.display = 'none';
        const act = b.dataset.act;
        try {
          if (act === 'so' || act === 'out' || act === 'po' || act === 'in') {
            const dtype = { so: 'so', out: 'outbound', po: 'po', in: 'inbound' }[act];
            await openNewDoc(dtype);
            if ($('dnPartner')) $('dnPartner').value = name;
            await applyPartnerOpenHint();
          } else if (act === 'recv') {
            await openNewDoc('receipt');
            if ($('dnPartner')) $('dnPartner').value = name;
            await applyPartnerOpenHint();
          } else if (act === 'pay') {
            await openNewDoc('payment');
            if ($('dnPartner')) $('dnPartner').value = name;
            await applyPartnerOpenHint();
          } else if (act === 'recon') {
            await openItem({ id: 'customer_recon', title: '客户对账', status: 'live' });
            const q = $('reconQ') || $('partnerQ') || document.querySelector('#panelRecon input[type=search]');
            if (q) { q.value = name; q.dispatchEvent(new Event('input', { bubbles: true })); }
          }
        } catch (e) {
          toast((e && e.message) || '操作失败', 'err');
        }
      };
    });
    const rect = (anchor || document.body).getBoundingClientRect();
    menu.style.left = Math.min(window.innerWidth - 180, rect.left) + 'px';
    menu.style.top = (rect.bottom + 4) + 'px';
    menu.style.display = 'block';
    const closer = (e) => {
      if (!menu.contains(e.target) && e.target !== anchor) {
        menu.style.display = 'none';
        document.removeEventListener('click', closer);
      }
    };
    setTimeout(() => document.addEventListener('click', closer), 0);
  }

  async function savePartner(existing) {
    const kind = partnerKind;
    const name = prompt(kind === 'customer' ? '客户名称' : '供应商名称', (existing && existing.name) || '');
    if (!name || !name.trim()) return;
    const contact = prompt('联系人', (existing && existing.contact) || '') || '';
    const phone = prompt('电话', (existing && existing.phone) || '') || '';
    const note = prompt('备注', (existing && (existing.note || existing.remark)) || '') || '';
    const limitDef = existing && (existing.credit_limit != null ? existing.credit_limit : existing.ar_limit);
    const limitRaw = prompt(
      (kind === 'customer' ? '应收额度（元，0=不限制）' : '应付额度（元，0=不限制）'),
      (limitDef != null && limitDef !== '') ? String(limitDef) : '0'
    );
    if (limitRaw === null) return;
    const ctrlDef = (existing && (existing.credit_control || existing.ar_control)) || '不控制';
    const ctrlRaw = prompt('额度控制：不控制 / 提示 / 严格控制', ctrlDef);
    if (ctrlRaw === null) return;
    const j = await api('/api/erp/partners', {
      method: 'POST',
      body: JSON.stringify({
        id: existing && existing.id ? existing.id : undefined,
        name: name.trim(),
        kind,
        contact,
        phone,
        note,
        credit_limit: Number(limitRaw || 0),
        credit_control: (ctrlRaw || '不控制').trim(),
      }),
    });
    if (!j.ok) { alert(j.error || '保存失败'); return; }
    toast((j.updated ? '已改档 ' : '已新建 ') + name.trim());
    loadPartners();
  }

  async function loadWarehouses() {
    const canWrite = hasErpPerm('erp.warehouses.write') || hasErpPerm('erp.inventory.write');
    if ($('btnNewWh')) $('btnNewWh').style.display = canWrite ? '' : 'none';
    if ($('whNewName')) $('whNewName').style.display = canWrite ? '' : 'none';
    const j = await api('/api/erp/warehouses');
    const tb = $('whTable').querySelector('tbody');
    tb.innerHTML = '';
    const rows = j.rows || [];
    rows.forEach((r, i) => {
      const code = r.code || ('W' + String(i + 1).padStart(4, '0'));
      const st = r.configured === false ? '系统识别' : '启用';
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${i + 1}</td><td>${code}</td><td><strong>${r.name || ''}</strong></td>
        <td>${st}</td><td>${r.sku_count || 0}</td>
        <td class="num">${Number(r.stock_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${Number(r.available_qty || 0).toLocaleString('zh-CN')}</td>
        <td class="num">${money(r.stock_amt)}</td>`;
      tb.appendChild(tr);
    });
    if (!rows.length) tb.innerHTML = '<tr><td colspan="8" class="empty">暂无仓库</td></tr>';
  }

  async function addWarehouse() {
    const name = (($('whNewName') && $('whNewName').value) || '').trim();
    if (!name) { alert('请填写仓库名称'); return; }
    const j = await api('/api/erp/warehouses', { method: 'POST', body: JSON.stringify({ name }) });
    if (!j.ok) { alert(j.error || '建仓失败'); return; }
    $('whNewName').value = '';
    toast('已建仓 ' + name);
    loadWarehouses();
  }

  let _opRoleOptions = [];
  let _opEditingAccount = '';

  async function loadOperators() {
    const j = await api('/api/erp/operators');
    _opRoleOptions = j.role_options || [];
    if ($('opsBanner')) {
      $('opsBanner').textContent = j.banner
        || (`用户数：${j.user_count || 0}，启用：${j.enabled_count || 0}（同一账号可在电脑端、手机端、Pad、POS 端登录）`);
    }
    const aiBox = $('aiAgentsList');
    if (aiBox) {
      const agents = j.ai_agents || [];
      aiBox.innerHTML = agents.length
        ? agents.map((a) =>
            `<div><code>${a.account || ''}</code> · <b>${a.name || ''}</b> · ${a.role_post || ''} · ${a.remark || ''}</div>`
          ).join('')
        : '<div class="muted">尚未开通 AI 账号（跑 scripts/seed_ai_agent_operators.py）</div>';
    }
    const logBox = $('aiWorklogList');
    if (logBox) {
      const rows = j.agent_worklog || [];
      logBox.innerHTML = rows.length
        ? rows.map((r) =>
            `<div style="padding:4px 0;border-bottom:1px solid #eee">`
            + `<span class="muted">${r.at || ''}</span> `
            + `<b>${r.agent || ''}</b> `
            + `${r.title || ''}`
            + (r.area ? ` <span class="muted">[${r.area}]</span>` : '')
            + (r.detail ? `<div class="muted" style="margin-top:2px">${r.detail}</div>` : '')
            + `</div>`
          ).join('')
        : '<div class="muted">暂无施工记录</div>';
    }
    const box = $('opsCards');
    if (!box) return;
    box.innerHTML = '';
    const canManage = !!j.can_manage;
    if ($('btnAddPost')) $('btnAddPost').style.display = canManage ? '' : 'none';
    (j.cards || []).forEach((card) => {
      const el = document.createElement('div');
      el.className = 'ops-card';
      const members = card.members || [];
      const head = `<div class="ops-member ops-member-hd">
        <span>序号</span><span>账号</span><span>姓名</span><span></span>
      </div>`;
      const rows = members.map((m, i) => {
        const titles = (m.titles || []).join('、');
        const acc = m.account || '';
        const isAi = String(m.name || '').startsWith('AI·') || String(acc).startsWith('agent-');
        const isOwn = !!m.is_ownership || String(m.name || '') === '委外审计' || acc === '19315214308';
        const canDel = canManage && m.can_delete !== false && !isOwn;
        let acts = '';
        if (canManage) {
          acts += `<button type="button" class="link btn-op-reset" data-account="${acc}">重置密码</button>`;
          acts += `<button type="button" class="link btn-op-edit" data-account="${acc}">修改</button>`;
          if (canDel) {
            acts += `<button type="button" class="link-red btn-op-del" data-account="${acc}" data-name="${String(m.name || '').replace(/"/g, '&quot;')}">删除</button>`;
          }
        } else {
          acts += `<button type="button" class="link-muted btn-op-view" data-account="${acc}">查看</button>`;
        }
        return `<div class="ops-member"${isAi ? ' style="background:#f7fbff"' : ''}${isOwn ? ' data-ownership="1"' : ''}>
          <span class="ops-idx">${i + 1}</span>
          <span class="ops-acc" title="登录账号">${acc}</span>
          <span class="ops-name" title="${titles}">${m.name || ''}${m.enabled === false ? '（停用）' : ''}${isAi ? ' ·AI' : ''}${isOwn ? ' ·所有权' : ''}</span>
          <span class="ops-acts">${acts}</span>
        </div>`;
      }).join('') || '<div class="ops-empty">暂无操作员</div>';
      el.innerHTML = `
        <div class="ops-card-hd">
          <div>
            <div class="ops-post">岗位：${card.label || card.post || ''}</div>
            <div class="ops-blurb">${card.blurb || ''}</div>
          </div>
          <div class="ops-card-acts">
            <button type="button" class="btn-ghost btn-post-perm" data-post="${card.post || ''}">岗位权限设置</button>
          </div>
        </div>
        <div class="ops-members">${head}${rows}</div>
        <div class="ops-card-ft">
          <button type="button" class="btn-ghost btn-add-op" data-post="${card.post || ''}" ${canManage ? '' : 'disabled'}>＋ 添加操作员</button>
        </div>`;
      el.querySelectorAll('.btn-post-perm').forEach((b) => {
        b.onclick = () => openPostPerm(b.dataset.post);
      });
      el.querySelectorAll('.btn-add-op').forEach((b) => {
        b.onclick = () => openOperatorEdit({ role_post: b.dataset.post || card.post || 'sales_lead' });
      });
      const openRow = (acc) => {
        const m = members.find((x) => String(x.account || '') === acc);
        if (!m) return;
        openOperatorEdit(m);
      };
      el.querySelectorAll('.btn-op-view, .btn-op-edit').forEach((b) => {
        b.onclick = () => openRow(b.dataset.account || '');
      });
      el.querySelectorAll('.btn-op-reset').forEach((b) => {
        b.onclick = () => resetOperatorPassword(b.dataset.account || '').catch((e) => alert(e.message || '重置失败'));
      });
      el.querySelectorAll('.btn-op-del').forEach((b) => {
        b.onclick = () => deleteOperator(b.dataset.account || '', b.dataset.name || '').catch((e) => alert(e.message || '删除失败'));
      });
      box.appendChild(el);
    });
    if (!(j.cards || []).length) {
      box.innerHTML = '<div class="empty">暂无岗位卡片</div>';
    }
  }

  function closeOperatorEdit() {
    const mask = $('opEditMask');
    if (!mask) return;
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
    _opEditingAccount = '';
  }

  async function deleteOperator(account, name) {
    const acc = String(account || '').trim();
    if (!acc) return;
    if (!confirm(`确认删除操作员「${name || acc}」？\n账号：${acc}\n删除后无法用此账号登录。`)) return;
    const r = await api('/api/erp/operators/delete', {
      method: 'POST',
      body: JSON.stringify({ account: acc }),
    }).catch((e) => ({ ok: false, error: e.message }));
    if (!r || r.ok === false) {
      alert((r && r.error) || '删除失败');
      return;
    }
    toast('已删除：' + (name || acc));
    await loadOperators();
    try { await loadUsers(); } catch (_) {}
  }

  async function resetOperatorPassword(account) {
    const acc = String(account || '').trim();
    if (!acc) return;
    if (!confirm(`将「${acc}」密码重置为系统默认口令？`)) return;
    const r = await api('/api/erp/operators/reset-password', {
      method: 'POST',
      body: JSON.stringify({ account: acc }),
    }).catch((e) => ({ ok: false, error: e.message }));
    if (!r || r.ok === false) {
      alert((r && r.error) || '重置失败');
      return;
    }
    const pwd = r.password || '';
    alert(`已重置「${r.name || acc}」密码。\n默认口令：${pwd}\n请通知本人登录后尽快修改。`);
    toast('密码已重置');
  }

  function openOperatorEdit(m) {
    const mask = $('opEditMask');
    if (!mask) return;
    m = m || {};
    _opEditingAccount = m.account || '';
    const isNew = !_opEditingAccount;
    if ($('opEditTitle')) $('opEditTitle').textContent = isNew ? '添加操作员' : '操作员信息';
    const sel = $('opRole');
    if (sel) {
      sel.innerHTML = (_opRoleOptions.length ? _opRoleOptions : [
        { post: 'owner', label: '老板/CEO' },
        { post: 'sales_lead', label: '销售主管' },
      ]).map((r) => `<option value="${r.post}">${r.label}</option>`).join('');
      sel.value = m.role_post || m.erp_posts?.[0] || 'sales_lead';
    }
    if ($('opAccount')) {
      $('opAccount').value = m.account || '';
      $('opAccount').readOnly = !isNew;
    }
    if ($('opName')) $('opName').value = m.name || '';
    if ($('opMobile')) $('opMobile').value = m.mobile || m.phone || '';
    if ($('opPhone')) $('opPhone').value = m.phone || m.mobile || '';
    if ($('opWh')) $('opWh').value = m.default_warehouse || '默认仓';
    if ($('opBindSp')) $('opBindSp').value = m.bind_salesperson || m.name || '';
    if ($('opJoin')) $('opJoin').value = (m.join_date || '').slice(0, 10);
    if ($('opEnabled')) $('opEnabled').value = m.enabled === false ? '0' : '1';
    if ($('opRemark')) $('opRemark').value = m.note || m.remark || '';
    const p = m.perms || {};
    if ($('opCostView')) $('opCostView').checked = p.cost_view !== false;
    if ($('opSalesPriceView')) $('opSalesPriceView').checked = p.sales_price_view !== false;
    if ($('opCreditEdit')) $('opCreditEdit').checked = !!p.customer_credit_edit;
    if ($('opOtherDocs')) $('opOtherDocs').value = p.other_creator_docs || 'view';
    if ($('opWhScope')) $('opWhScope').value = p.warehouse_scope || 'all';
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');
  }

  async function saveOperatorEdit() {
    const account = (($('opAccount') && $('opAccount').value) || '').trim();
    const name = (($('opName') && $('opName').value) || '').trim();
    const role_post = ($('opRole') && $('opRole').value) || '';
    if (!account || !name || !role_post) {
      alert('请填写账号、姓名、所属角色');
      return;
    }
    const perms = {
      cost_view: !!($('opCostView') && $('opCostView').checked),
      sales_price_view: !!($('opSalesPriceView') && $('opSalesPriceView').checked),
      customer_credit_edit: !!($('opCreditEdit') && $('opCreditEdit').checked),
      other_creator_docs: ($('opOtherDocs') && $('opOtherDocs').value) || 'view',
      warehouse_scope: ($('opWhScope') && $('opWhScope').value) || 'all',
      access_ports: 'all',
    };
    const body = {
      account,
      name,
      mobile: (($('opMobile') && $('opMobile').value) || '').trim(),
      phone: (($('opPhone') && $('opPhone').value) || '').trim(),
      role_post,
      default_warehouse: (($('opWh') && $('opWh').value) || '默认仓').trim(),
      bind_salesperson: (($('opBindSp') && $('opBindSp').value) || name).trim(),
      join_date: ($('opJoin') && $('opJoin').value) || '',
      enabled: ($('opEnabled') && $('opEnabled').value) !== '0',
      remark: (($('opRemark') && $('opRemark').value) || '').trim(),
      perms,
    };
    const r = await api('/api/erp/operators', { method: 'POST', body: JSON.stringify(body) })
      .catch((e) => ({ ok: false, error: e.message }));
    if (!r || r.ok === false) {
      alert((r && r.error) || '保存失败');
      return;
    }
    closeOperatorEdit();
    await loadOperators();
    try { await loadUsers(); } catch (_) {}
    toast('操作员已保存：' + account);
  }

  let _ppPost = '';
  let _ppCanManage = false;

  async function openPostPerm(post) {
    const mask = $('postPermMask');
    if (!mask) return;
    const j = await api('/api/erp/posts/' + encodeURIComponent(post) + '/permissions');
    if (!j.ok) { alert(j.error || '打不开岗位权限'); return; }
    _ppPost = j.post || post;
    _ppCanManage = !!j.can_manage;
    $('ppName').value = j.label || post;
    $('ppBlurb').value = j.blurb || '';
    $('ppNote').textContent = (j.note || '') + (j.overridden ? ' · 已有自定义覆盖' : ' · 当前为岗位默认模板');
    if ($('btnPostPermSave')) $('btnPostPermSave').style.display = _ppCanManage ? '' : 'none';
    const tb = $('ppTable').querySelector('tbody');
    tb.innerHTML = '';
    (j.groups || []).forEach((g) => {
      const hr = document.createElement('tr');
      hr.className = 'pp-group';
      hr.innerHTML = `<td colspan="3"><strong>${g.group || ''}</strong></td>`;
      tb.appendChild(hr);
      (g.rows || []).forEach((row) => {
        const tr = document.createElement('tr');
        const chips = (row.funcs || []).map((f) =>
          `<button type="button" class="pp-chip${f.on ? ' on' : ''}" data-perm="${f.perm || ''}" data-on="${f.on ? '1' : '0'}">${f.label}</button>`
        ).join('');
        tr.innerHTML = `
          <td>${row.name || ''}</td>
          <td><button type="button" class="pp-toggle${row.module_on ? ' on' : ''}" data-mod="1">${row.module_on ? '开' : '关'}</button></td>
          <td class="pp-funcs">${chips || '—'}</td>`;
        const modBtn = tr.querySelector('.pp-toggle');
        if (modBtn && _ppCanManage) {
          modBtn.onclick = () => {
            const turnOn = !modBtn.classList.contains('on');
            modBtn.classList.toggle('on', turnOn);
            modBtn.textContent = turnOn ? '开' : '关';
            tr.querySelectorAll('.pp-chip').forEach((c) => {
              c.classList.toggle('on', turnOn);
              c.dataset.on = turnOn ? '1' : '0';
            });
          };
        }
        tr.querySelectorAll('.pp-chip').forEach((c) => {
          if (!_ppCanManage) return;
          c.onclick = () => {
            const on = c.classList.toggle('on');
            c.dataset.on = on ? '1' : '0';
            const any = [...tr.querySelectorAll('.pp-chip')].some((x) => x.classList.contains('on'));
            if (modBtn) {
              modBtn.classList.toggle('on', any);
              modBtn.textContent = any ? '开' : '关';
            }
          };
        });
        tb.appendChild(tr);
      });
    });
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');
  }

  async function savePostPerm() {
    if (!_ppPost) return;
    if (!_ppCanManage) { alert('仅老板可改岗位权限'); return; }
    const held = [];
    document.querySelectorAll('#ppTable .pp-chip.on').forEach((c) => {
      const p = c.dataset.perm;
      if (p && !held.includes(p)) held.push(p);
    });
    const r = await api('/api/erp/posts/' + encodeURIComponent(_ppPost) + '/permissions', {
      method: 'POST',
      body: JSON.stringify({ held }),
    }).catch((e) => ({ ok: false, error: e.message }));
    if (!r || r.ok === false) {
      alert((r && r.error) || '保存失败');
      return;
    }
    toast('岗位权限已保存 · ' + (r.label || _ppPost));
    closePostPerm();
  }

  function closePostPerm() {
    const mask = $('postPermMask');
    if (!mask) return;
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
    _ppPost = '';
  }

  async function loadSalespeople() {
    const q = (($('spQ') && $('spQ').value) || '').trim();
    let url = '/api/erp/salespeople';
    if (q) url += '?q=' + encodeURIComponent(q);
    const j = await api(url);
    if (!j.ok) {
      const tb0 = $('spTable') && $('spTable').querySelector('tbody');
      if (tb0) tb0.innerHTML = `<tr><td colspan="11" class="empty">${j.error || '无权限'}</td></tr>`;
      return;
    }
    const can = !!j.can_manage;
    if ($('btnSpAdd')) $('btnSpAdd').style.display = can ? '' : 'none';
    const tb = $('spTable').querySelector('tbody');
    tb.innerHTML = '';
    const rows = j.rows || [];
    if (!rows.length) {
      tb.innerHTML = '<tr><td colspan="11" class="empty">暂无业务员 · 点「添加」新建</td></tr>';
      return;
    }
    rows.forEach((r, i) => {
      const tr = document.createElement('tr');
      const acts = can
        ? `<span class="sp-acts">
            <button type="button" class="sp-ico" data-act="del" title="删除">🗑</button>
            <button type="button" class="sp-ico" data-act="edit" title="修改">✎</button>
            <button type="button" class="sp-ico" data-act="up" title="上移">↑</button>
            <button type="button" class="sp-ico" data-act="down" title="下移">↓</button>
            <button type="button" class="sp-ico" data-act="top" title="置顶">⤒</button>
            <button type="button" class="sp-ico" data-act="toggle" title="启停">⊘</button>
          </span>`
        : '—';
      tr.innerHTML = `
        <td>${i + 1}</td>
        <td>${acts}</td>
        <td>${r.code || ''}</td>
        <td><strong>${r.name || ''}</strong></td>
        <td>${r.mnemonic || ''}</td>
        <td>${r.join_date || ''}</td>
        <td>${r.phone || ''}</td>
        <td>${r.email || ''}</td>
        <td>${r.note || ''}</td>
        <td>${r.status || '启用'}</td>
        <td class="sp-idcard">${r.id_card
          ? `<span class="sp-idcard-bound">${r.id_card}</span>`
          : `<button type="button" class="sp-idcard-bind" data-act="bind">未绑定，点击绑定</button>`}</td>`;
      tr.querySelectorAll('.sp-ico').forEach((b) => {
        b.onclick = () => spAction(r, b.dataset.act);
      });
      const bindBtn = tr.querySelector('.sp-idcard-bind');
      if (bindBtn) bindBtn.onclick = () => spAction(r, 'bind');
      tb.appendChild(tr);
    });
  }

  function openSpEdit(row) {
    const mask = $('spEditMask');
    if (!mask) return;
    const isNew = !row || !row.id;
    if ($('spEditTitle')) $('spEditTitle').textContent = isNew ? '添加业务员' : '修改业务员';
    if ($('spEditId')) $('spEditId').value = isNew ? '' : (row.id || '');
    if ($('spCode')) $('spCode').value = (row && row.code) || '';
    if ($('spName')) $('spName').value = (row && row.name) || '';
    if ($('spMnemonic')) $('spMnemonic').value = (row && row.mnemonic) || '';
    if ($('spJoin')) $('spJoin').value = (row && row.join_date) || '';
    if ($('spPhone')) $('spPhone').value = (row && row.phone) || '';
    if ($('spEmail')) $('spEmail').value = (row && row.email) || '';
    if ($('spNote')) $('spNote').value = (row && row.note) || '';
    if ($('spStatus')) $('spStatus').value = (row && row.status) || '启用';
    if ($('spIdCard')) $('spIdCard').value = (row && row.id_card) || '';
    mask.style.display = 'flex';
    mask.setAttribute('aria-hidden', 'false');
    if ($('spName')) $('spName').focus();
  }

  function closeSpEdit() {
    const mask = $('spEditMask');
    if (!mask) return;
    mask.style.display = 'none';
    mask.setAttribute('aria-hidden', 'true');
  }

  async function saveSpEdit() {
    const name = (($('spName') && $('spName').value) || '').trim();
    if (!name) { alert('请填写名称'); return; }
    const sid = (($('spEditId') && $('spEditId').value) || '').trim();
    const body = {
      id: sid || undefined,
      code: (($('spCode') && $('spCode').value) || '').trim(),
      name,
      mnemonic: (($('spMnemonic') && $('spMnemonic').value) || '').trim(),
      join_date: (($('spJoin') && $('spJoin').value) || '').trim(),
      phone: (($('spPhone') && $('spPhone').value) || '').trim(),
      email: (($('spEmail') && $('spEmail').value) || '').trim(),
      note: (($('spNote') && $('spNote').value) || '').trim(),
      status: (($('spStatus') && $('spStatus').value) || '启用').trim(),
      id_card: (($('spIdCard') && $('spIdCard').value) || '').trim(),
    };
    const j = await api('/api/erp/salespeople', { method: 'POST', body: JSON.stringify(body) });
    if (!j.ok) { alert(j.error || '保存失败'); return; }
    toast(sid ? '已修改' : '已添加');
    closeSpEdit();
    loadSalespeople();
  }

  async function spAction(row, act) {
    if (act === 'edit' || act === 'add' || act === 'bind') {
      openSpEdit(act === 'add' ? null : row);
      if (act === 'bind' && $('spIdCard')) {
        setTimeout(() => { try { $('spIdCard').focus(); } catch (_) {} }, 50);
      }
      return;
    }
    if (act === 'del') {
      if (!confirm('删除业务员「' + (row.name || '') + '」？')) return;
      const j = await api('/api/erp/salespeople/delete', { method: 'POST', body: JSON.stringify({ id: row.id }) });
      if (!j.ok) { alert(j.error || '删除失败'); return; }
      toast('已删除');
      loadSalespeople();
      return;
    }
    if (act === 'up' || act === 'down' || act === 'top') {
      const j = await api('/api/erp/salespeople/move', {
        method: 'POST', body: JSON.stringify({ id: row.id, direction: act }),
      });
      if (!j.ok) { alert(j.error || '排序失败'); return; }
      loadSalespeople();
      return;
    }
    if (act === 'toggle') {
      const next = (row.status === '启用') ? '停用' : '启用';
      const j = await api('/api/erp/salespeople', {
        method: 'POST',
        body: JSON.stringify({ ...row, status: next }),
      });
      if (!j.ok) { alert(j.error || '失败'); return; }
      toast('已' + next);
      loadSalespeople();
    }
  }

  function openPartnerClass(kind, title) {
    partnerClassKind = kind === 'supplier' ? 'supplier' : 'customer';
    const key = partnerClassKind === 'supplier' ? 'pc_supplier' : 'pc_customer';
    const tit = title || (partnerClassKind === 'supplier' ? '供应商分类' : '客户分类');
    tabCtx[key] = { kind: partnerClassKind, title: tit };
    if ($('pcQ')) $('pcQ').value = '';
    ensureTab(key, tit);
    showTab(key);
  }

  async function loadPartnerClass() {
    const kind = partnerClassKind === 'supplier' ? 'supplier' : 'customer';
    const q = (($('pcQ') && $('pcQ').value) || '').trim();
    let url = '/api/erp/partner-categories?kind=' + encodeURIComponent(kind);
    if (q) url += '&q=' + encodeURIComponent(q);
    const tb = $('pcTable') && $('pcTable').querySelector('tbody');
    if (!tb) return;
    tb.innerHTML = '<tr><td class="empty" colspan="2">加载中…</td></tr>';
    const j = await api(url).catch((e) => ({ ok: false, error: e.message || '加载失败' }));
    if (!j.ok) {
      tb.innerHTML = `<tr><td class="empty" colspan="2">${j.error || '加载失败'}</td></tr>`;
      return;
    }
    partnerClassCanManage = j.can_manage !== false;
    if ($('btnPcAddRoot')) $('btnPcAddRoot').style.display = partnerClassCanManage ? '' : 'none';
    if ($('btnPcClear')) $('btnPcClear').style.display = partnerClassCanManage ? '' : 'none';
    if ($('btnPcSyncGjp')) $('btnPcSyncGjp').style.display = partnerClassCanManage ? '' : 'none';
    const rows = j.rows || [];
    tb.innerHTML = '';
    if (!rows.length) {
      tb.innerHTML = '<tr><td class="empty" colspan="2">暂无分类</td></tr>';
      return;
    }
    rows.forEach((r) => {
      const tr = document.createElement('tr');
      tr.draggable = partnerClassCanManage && !r.system;
      tr.dataset.id = r.id;
      tr.dataset.parent = r.parent_id || '';
      const depth = Number(r.depth || 0);
      const pad = depth ? `padding-left:${12 + depth * 18}px` : '';
      const sys = !!r.system || r.name === '未分类';
      const ops = partnerClassCanManage
        ? `<span class="pc-acts">
            ${sys ? '' : '<button type="button" class="link" data-act="child">新增下级</button>'}
            <button type="button" class="link" data-act="more">更多</button>
          </span>`
        : '—';
      tr.innerHTML = `<td style="${pad}"><span class="pc-name">${r.name || ''}</span></td><td>${ops}</td>`;
      tr.querySelectorAll('[data-act]').forEach((b) => {
        b.onclick = (ev) => { ev.stopPropagation(); pcAction(r, b.dataset.act); };
      });
      if (tr.draggable) {
        tr.ondragstart = (ev) => {
          _pcDragId = r.id;
          tr.classList.add('pc-dragging');
          try { ev.dataTransfer.setData('text/plain', r.id); } catch (_) {}
        };
        tr.ondragend = () => { tr.classList.remove('pc-dragging'); _pcDragId = ''; };
        tr.ondragover = (ev) => { ev.preventDefault(); tr.classList.add('pc-dragover'); };
        tr.ondragleave = () => tr.classList.remove('pc-dragover');
        tr.ondrop = async (ev) => {
          ev.preventDefault();
          tr.classList.remove('pc-dragover');
          const fromId = _pcDragId || (ev.dataTransfer && ev.dataTransfer.getData('text/plain'));
          if (!fromId || fromId === r.id) return;
          if ((r.parent_id || '') !== (rows.find((x) => x.id === fromId) || {}).parent_id) {
            toast('只能在同一级内拖动排序');
            return;
          }
          const sibs = rows.filter((x) => (x.parent_id || '') === (r.parent_id || ''));
          const ids = sibs.map((x) => x.id);
          const from = ids.indexOf(fromId);
          const to = ids.indexOf(r.id);
          if (from < 0 || to < 0) return;
          ids.splice(from, 1);
          ids.splice(to, 0, fromId);
          const j2 = await api('/api/erp/partner-categories/reorder', {
            method: 'POST',
            body: JSON.stringify({ kind, ids }),
          });
          if (!j2.ok) { alert(j2.error || '排序失败'); return; }
          loadPartnerClass();
        };
      }
      tb.appendChild(tr);
    });
  }

  async function pcAction(row, act) {
    const kind = partnerClassKind === 'supplier' ? 'supplier' : 'customer';
    if (act === 'child') {
      const name = prompt('下级分类名称', '新分类');
      if (!name || !name.trim()) return;
      const j = await api('/api/erp/partner-categories/child', {
        method: 'POST',
        body: JSON.stringify({ kind, parent_id: row.id, name: name.trim() }),
      });
      if (!j.ok) { alert(j.error || '失败'); return; }
      toast('已增加下级');
      loadPartnerClass();
      return;
    }
    if (act === 'more') {
      if (row.system || row.name === '未分类') {
        toast('「未分类」为系统项，不可改名或删除');
        return;
      }
      const name = prompt('分类名称（清空并确定=打开排序/删除）', row.name || '');
      if (name == null) return;
      if (name.trim() && name.trim() !== row.name) {
        const j = await api('/api/erp/partner-categories', {
          method: 'POST',
          body: JSON.stringify({ kind, id: row.id, name: name.trim(), parent_id: row.parent_id || '' }),
        });
        if (!j.ok) { alert(j.error || '失败'); return; }
        toast('已改名');
        loadPartnerClass();
        return;
      }
      const op = prompt('输入：上移 / 下移 / 删除', '上移');
      if (!op) return;
      if (op.includes('删')) {
        if (!confirm('删除「' + row.name + '」及其下级？')) return;
        const j = await api('/api/erp/partner-categories/delete', {
          method: 'POST', body: JSON.stringify({ kind, id: row.id }),
        });
        if (!j.ok) { alert(j.error || '删除失败'); return; }
        toast('已删除');
      } else if (op.includes('下')) {
        const j = await api('/api/erp/partner-categories/move', {
          method: 'POST', body: JSON.stringify({ kind, id: row.id, direction: 'down' }),
        });
        if (!j.ok) { alert(j.error || '失败'); return; }
      } else {
        const j = await api('/api/erp/partner-categories/move', {
          method: 'POST', body: JSON.stringify({ kind, id: row.id, direction: 'up' }),
        });
        if (!j.ok) { alert(j.error || '失败'); return; }
      }
      loadPartnerClass();
    }
  }

    const DOC_SORT_FIELDS = {
    '单据编号': ['doc_no', 'text'], '单号': ['doc_no', 'text'],
    '入库仓库': ['warehouse', 'text'], '出库仓库': ['warehouse', 'text'], '仓库': ['warehouse', 'text'],
    '出货仓库': ['warehouse', 'text'],
    '备注': ['remark', 'text'], '单据备注': ['remark', 'text'],
    '业务日期': ['doc_date', 'date'], '日期': ['doc_date', 'date'],
    '状态': ['_status', 'text'], '单据状态': ['_status', 'text'], '业务员': ['_salesperson', 'text'], '业务员名称': ['_salesperson', 'text'],
    '客户名称': ['partner_name', 'text'], '订货金额': ['total_amt', 'number'], '收款金额': ['paid_amt', 'number'],
    '期初应收': ['opening_ar', 'number'], '累计应收': ['partner_balance', 'number'], '期初应付': ['opening_ap', 'number'], '累计应付': ['partner_balance', 'number'],
    '结算类型': ['settle_type', 'text'], '收款金额（元）': ['total_amt', 'number'], '付款金额（元）': ['total_amt', 'number'], '优惠（元）': ['discount_amt', 'number'],
    '结算单据数量': ['total_qty', 'number'], '单据数量': ['total_qty', 'number'], '单据金额（元）': ['total_amt', 'number'], '本次分摊': ['total_amt', 'number'],
    '本单此前已收': ['prev_paid_amt', 'number'], '本单此前剩余未收': ['prev_remain_amt', 'number'],
    '本单此前已付': ['prev_paid_amt', 'number'], '本单此前剩余未付': ['prev_remain_amt', 'number'],
    '收款信息': ['product_hint', 'text'], '付款信息': ['product_hint', 'text'],
    '预收金额（元）': ['total_amt', 'number'], '预付金额（元）': ['total_amt', 'number'], '核销金额（元）': ['total_amt', 'number'], '往来单位': ['partner_name', 'text'],
    '供应商': ['partner_name', 'text'], '客户': ['partner_name', 'text'], '往来': ['partner_name', 'text'],
    '类型': ['_type', 'text'], '单据类型': ['_type', 'text'],
    '实际销售数量': ['total_qty', 'number'], '实际进货数量': ['total_qty', 'number'], '数量': ['total_qty', 'number'],
    '退货数量': ['total_qty', 'number'], '订货数量': ['total_qty', 'number'], '单据数量': ['total_qty', 'number'],
    '实际销售金额': ['total_amt', 'number'], '实际销售金额(元)': ['total_amt', 'number'],
    '实际进货金额': ['total_amt', 'number'], '金额': ['total_amt', 'number'],
    '销售成本(元)': ['cost_total', 'number'], '费用(元)': ['fee_total', 'number'],
    '应收金额(元)': ['total_amt', 'number'], '本单收款(元)': ['paid_amt', 'number'],
    '整单优惠(元)': ['discount_amt', 'number'], '毛利(元)': ['profit_amt', 'number'],
    '退货金额(元)': ['total_amt', 'number'], '订货金额(元)': ['total_amt', 'number'], '单据金额': ['total_amt', 'number'],
    '费用金额(元)': ['total_amt', 'number'], '收入金额(元)': ['total_amt', 'number'], '金额(元)': ['total_amt', 'number'],
    '调整金额(元)': ['total_amt', 'number'], '调整数量': ['total_qty', 'number'], '盘点数量': ['total_qty', 'number'],
    '付款日期': ['doc_date', 'date'], '收款日期': ['doc_date', 'date'],
    '来源单号': ['ref_doc_no', 'text'], '制单人': ['created_by', 'text'], '制单日期': ['created_at', 'date'],
    '制单时间': ['created_at', 'date'], '过账时间': ['confirmed_at', 'date'], '过账人': ['confirmed_by', 'text'],
    '单据来源': ['bill_source', 'text'], '收款账户': ['settle_account', 'text'], '付款账户': ['settle_account', 'text'],
    '转出账户': ['warehouse', 'text'], '转入账户': ['warehouse_to', 'text'], '账户': ['warehouse', 'text'],
    '调出仓库': ['warehouse', 'text'], '调入仓库': ['warehouse_to', 'text'],
  };

  const DOC_COL_DEFAULT_WIDTHS = {
    '选择': 42, '#': 48, '单据编号': 170, '单号': 170,
    '入库仓库': 140, '出库仓库': 140, '仓库': 140, '调出仓库': 140, '调入仓库': 140,
    '备注': 160, '业务日期': 120, '日期': 120, '状态': 100, '单据状态': 100,
    '业务员': 110, '供应商': 250, '客户': 250, '往来': 230, '制单人': 110, '来源单号': 160,
    '类型': 120, '实际销售数量': 140, '实际进货数量': 140, '数量': 120, '退货数量': 120, '订货数量': 120,
    '实际销售金额': 150, '实际进货金额': 150, '金额': 140, '退货金额(元)': 140, '订货金额(元)': 140,
    '付款日期': 120, '收款日期': 120, '操作': 210,
  };

  function docsPreferencePageKey() {
    const tab = String(activeTab || '');
    if (tab.startsWith('docs:')) return tab;
    return 'docs:' + (docsType || 'all') + (docsTag ? ':' + docsTag : '');
  }

  function docsPreferenceStorageKey(kind) {
    return 'zzerp:docs-' + kind + ':v1:'
      + encodeURIComponent(String(user || 'anonymous')) + ':'
      + encodeURIComponent(docsPreferencePageKey());
  }

  function docsColumnStorageKey() {
    return docsPreferenceStorageKey('col-widths');
  }

  function readDocsPreference(kind, fallback = null) {
    try {
      const raw = localStorage.getItem(docsPreferenceStorageKey(kind));
      return raw == null ? fallback : JSON.parse(raw);
    } catch (_) { return fallback; }
  }

  function saveDocsPreference(kind, value) {
    try { localStorage.setItem(docsPreferenceStorageKey(kind), JSON.stringify(value)); } catch (_) { /* ignore */ }
  }

  /** 冻结列不可隐藏：复选、单据号、操作 */
  function docsProtectedColumnLabels() {
    return new Set(['选择', '#', '操作', '单据编号', '单号']);
  }

  function docsColumnLabels() {
    const head = $('docsTableHead');
    return head ? [...head.children].map((th, i) => {
      if (th.dataset.colLabel) return th.dataset.colLabel;
      const sortLab = th.querySelector('.docs-sort-btn')?.dataset?.label;
      if (sortLab) return sortLab;
      if (i === 0 || th.querySelector('#docsCheckAll, .doc-check, .erp-col-gear')) return '选择';
      return (th.textContent || '').replace(/[↑↓⚙]/g, '').trim();
    }) : [];
  }

  function applyDocsColumnVisibility(hiddenLabels) {
    const hidden = new Set(Array.isArray(hiddenLabels) ? hiddenLabels : []);
    const protectedLabels = docsProtectedColumnLabels();
    const labels = docsColumnLabels();
    const table = $('docsTable');
    if (!table) return;
    labels.forEach((label, i) => {
      const hide = hidden.has(label) && !protectedLabels.has(label);
      const col = table.querySelector(`colgroup col:nth-child(${i + 1})`);
      if (col) col.style.display = hide ? 'none' : '';
      table.querySelectorAll(`tr > *:nth-child(${i + 1})`).forEach((cell) => {
        cell.style.display = hide ? 'none' : '';
      });
    });
  }

  function openDocsColumnsPanel() {
    const panel = $('docsColumnsPanel');
    const list = $('docsColumnsList');
    if (!panel || !list) return;
    const hidden = new Set(readDocsPreference('hidden-cols', []));
    const protectedLabels = docsProtectedColumnLabels();
    list.innerHTML = docsColumnLabels().map((label) =>
      `<label><input type="checkbox" value="${label.replace(/"/g, '&quot;')}" ${hidden.has(label) ? '' : 'checked'} ${protectedLabels.has(label) ? 'disabled' : ''}/> ${label}${protectedLabels.has(label) ? '（固定）' : ''}</label>`
    ).join('');
    panel.hidden = false;
  }

  function wireDocsColGear() {
    const gear = $('docsColGear');
    if (!gear) return;
    gear.onclick = (e) => {
      e.preventDefault();
      e.stopPropagation();
      openDocsColumnsPanel();
    };
  }

  function syncDocsSelectionUi() {
    const boxes = [...document.querySelectorAll('#docsTable .doc-check')];
    const count = docsSelectedIds.size;
    const pageCount = boxes.filter((c) => c.checked).length;
    const label = $('docsSelectedCount');
    if (label) {
      label.hidden = count === 0;
      label.textContent = `已选 ${count} 张`;
      label.title = count ? '跨分页保留选择；点击清空' : '';
    }
    const all = $('docsCheckAll');
    if (all) {
      all.checked = boxes.length > 0 && pageCount === boxes.length;
      all.indeterminate = pageCount > 0 && pageCount < boxes.length;
    }
  }

  function activateDocsRow(index) {
    const rows = [...document.querySelectorAll('#docsTable tbody tr[data-doc-id]')];
    if (!rows.length) return;
    docsActiveRowIndex = Math.max(0, Math.min(index, rows.length - 1));
    rows.forEach((row, i) => row.classList.toggle('docs-row-active', i === docsActiveRowIndex));
    rows[docsActiveRowIndex].scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }

  function docsScrollGuardMs() {
    const raw = getComputedStyle(document.documentElement).getPropertyValue('--zz-scroll-guard-ms').trim();
    const n = parseInt(raw, 10);
    return Number.isFinite(n) && n > 0 ? n : 120;
  }

  function bindDocsScrollGuard() {
    if (docsScrollGuardBound) return;
    const host = document.querySelector('#panelDocs .table-wrap, #panelDocs .ms-docs-table-wrap, #panelDocs .erp-table-scroll');
    if (!host) return;
    docsScrollGuardBound = true;
    host.addEventListener('scroll', () => {
      docsScrollGuardUntil = Date.now() + docsScrollGuardMs();
    }, { passive: true });
  }

  function wireDocsRowInteractions() {
    bindDocsScrollGuard();
    const rows = [...document.querySelectorAll('#docsTable tbody tr[data-doc-id]')];
    docsLastCheckedIndex = -1;
    docsActiveRowIndex = rows.length ? 0 : -1;
    rows.forEach((row, index) => {
      row.ondblclick = (e) => {
        if (e.target.closest('button,a,input,select,label,.doc-ops,.gjp-row-acts,.doc-more-menu')) return;
        openDocDetail(Number(row.dataset.docId));
      };
      row.onclick = (e) => {
        // 操作钮 / 复选 / 链接自行处理；整行热区进详情
        if (e.target.closest('button,a,input,select,label,.doc-ops,.gjp-row-acts,.doc-more-menu')) {
          activateDocsRow(index);
          return;
        }
        if (Date.now() < docsScrollGuardUntil) return;
        activateDocsRow(index);
        openDocDetail(Number(row.dataset.docId));
      };
      const box = row.querySelector('.doc-check');
      if (box) {
        box.checked = docsSelectedIds.has(String(box.dataset.id));
        box.onclick = (e) => {
        e.stopPropagation();
        if (e.shiftKey && docsLastCheckedIndex >= 0) {
          const from = Math.min(docsLastCheckedIndex, index);
          const to = Math.max(docsLastCheckedIndex, index);
          rows.slice(from, to + 1).forEach((r) => {
            const c = r.querySelector('.doc-check');
            if (c) {
              c.checked = box.checked;
              if (c.checked) docsSelectedIds.add(String(c.dataset.id));
              else docsSelectedIds.delete(String(c.dataset.id));
            }
          });
        }
        if (box.checked) docsSelectedIds.add(String(box.dataset.id));
        else docsSelectedIds.delete(String(box.dataset.id));
        docsLastCheckedIndex = index;
        activateDocsRow(index);
        syncDocsSelectionUi();
        };
      }
    });
    syncDocsSelectionUi();
  }

  function readDocsColumnWidths() {
    try {
      const saved = JSON.parse(localStorage.getItem(docsColumnStorageKey()) || '{}');
      return saved && typeof saved === 'object' ? saved : {};
    } catch (_) {
      return {};
    }
  }

  function saveDocsColumnWidths(widths) {
    try { localStorage.setItem(docsColumnStorageKey(), JSON.stringify(widths)); } catch (_) { /* ignore */ }
  }

  function applyDocsColumnWidths(widths) {
    const table = $('docsTable');
    const head = $('docsTableHead');
    if (!table || !head) return;
    const ths = [...head.children];
    let cg = table.querySelector('colgroup');
    if (!cg) {
      cg = document.createElement('colgroup');
      table.insertBefore(cg, table.firstChild);
    }
    cg.innerHTML = '';
    let total = 0;
    ths.forEach((th, i) => {
      const label = th.dataset.colLabel || (i === 0 ? '选择' : (th.textContent || '').trim());
      const fallback = DOC_COL_DEFAULT_WIDTHS[label] || 120;
      const width = Math.max(56, Math.min(720, Number(widths[label]) || fallback));
      const col = document.createElement('col');
      col.style.width = width + 'px';
      col.dataset.colLabel = label;
      cg.appendChild(col);
      th.style.width = width + 'px';
      total += width;
    });
    const firstCol = cg.querySelector('col');
    table.style.setProperty('--docs-left-select-width', (firstCol ? parseFloat(firstCol.style.width) : 56) + 'px');
    table.style.setProperty('--docs-table-width', total + 'px');
  }

  function wireDocsColumnResize() {
    const table = $('docsTable');
    const head = $('docsTableHead');
    if (!table || !head) return;
    const widths = readDocsColumnWidths();
    const ths = [...head.children];
    ths.forEach((th, i) => {
      const label = i === 0 ? '选择' : ((th.querySelector('.docs-sort-btn')?.dataset.label) || (th.textContent || '').trim());
      th.dataset.colLabel = label;
      if (i === ths.length - 1) return;
      const handle = document.createElement('span');
      handle.className = 'docs-col-resizer';
      handle.title = '左右拖动调整“' + label + '”列宽';
      handle.setAttribute('aria-hidden', 'true');
      handle.onpointerdown = (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        const startX = e.clientX;
        const startWidth = th.getBoundingClientRect().width;
        const guide = document.createElement('div');
        guide.className = 'docs-col-guide';
        guide.style.left = e.clientX + 'px';
        const wrap = table.closest('.table-wrap');
        const rect = wrap ? wrap.getBoundingClientRect() : table.getBoundingClientRect();
        guide.style.top = Math.max(0, rect.top) + 'px';
        guide.style.height = Math.max(0, Math.min(window.innerHeight, rect.bottom) - Math.max(0, rect.top)) + 'px';
        document.body.appendChild(guide);
        document.body.classList.add('docs-col-resizing');
        handle.classList.add('on');
        const move = (ev) => { guide.style.left = ev.clientX + 'px'; };
        const up = (ev) => {
          const next = Math.max(56, Math.min(720, Math.round(startWidth + ev.clientX - startX)));
          widths[label] = next;
          saveDocsColumnWidths(widths);
          applyDocsColumnWidths(widths);
          guide.remove();
          handle.classList.remove('on');
          document.body.classList.remove('docs-col-resizing');
          document.removeEventListener('pointermove', move);
          document.removeEventListener('pointerup', up);
          document.removeEventListener('pointercancel', up);
        };
        document.addEventListener('pointermove', move);
        document.addEventListener('pointerup', up);
        document.addEventListener('pointercancel', up);
      };
      handle.ondblclick = (e) => {
        e.preventDefault();
        e.stopPropagation();
        delete widths[label];
        saveDocsColumnWidths(widths);
        applyDocsColumnWidths(widths);
      };
      th.appendChild(handle);
    });
    applyDocsColumnWidths(widths);
  }

  function docsSortValue(row, key) {
    if (key === '_status' || key === 'status') return statusText(row.status, row);
    if (key === '_salesperson' || key === 'salesperson') return row.salesperson || row.created_by || '';
    if (key === '_type') return (row.type_label || row.doc_type || '').split('（')[0];
    if (key === 'paid_amt') return row.paid_amt != null ? row.paid_amt : (row.deposit_amt || 0);
    return row[key] == null ? '' : row[key];
  }

  const DOC_SORT_KEYS_EXTRA = [
    'doc_no', 'doc_date', 'remark', 'warehouse', 'partner_name',
    'total_qty', 'total_amt', 'paid_amt', '_status', 'status',
    '_salesperson', 'salesperson',
  ];

  function readDocsSortPreference() {
    const none = { key: '', type: '', dir: '' };
    try {
      const saved = JSON.parse(localStorage.getItem(docsPreferenceStorageKey('sort')) || 'null');
      if (!saved || !saved.key || !['asc', 'desc'].includes(saved.dir)) return none;
      const allowed = Object.values(DOC_SORT_FIELDS).some((spec) => spec[0] === saved.key)
        || DOC_SORT_KEYS_EXTRA.includes(saved.key);
      if (!allowed) return none;
      return { key: saved.key, type: saved.type || 'text', dir: saved.dir };
    } catch (_) {
      return none;
    }
  }

  function saveDocsSortPreference() {
    try {
      localStorage.setItem(docsPreferenceStorageKey('sort'), JSON.stringify({
        key: docsSort.key || '',
        type: docsSort.type || '',
        dir: docsSort.dir || '',
      }));
    } catch (_) { /* ignore */ }
  }

  function applyDocsSort() {
    if (!docsSort.key || !docsSort.dir) {
      docsRowsCache = docsRowsOriginal.slice();
      return;
    }
    const dir = docsSort.dir === 'asc' ? 1 : -1;
    const type = docsSort.type || 'text';
    docsRowsCache = docsRowsOriginal.slice().sort((a, b) => {
      let av = docsSortValue(a, docsSort.key);
      let bv = docsSortValue(b, docsSort.key);
      let cmp = 0;
      if (type === 'number') {
        cmp = Number(av || 0) - Number(bv || 0);
      } else {
        cmp = String(av || '').localeCompare(String(bv || ''), 'zh-CN', { numeric: true });
      }
      return cmp === 0 ? Number(a.__docsSeq || 0) - Number(b.__docsSeq || 0) : cmp * dir;
    });
  }

  function updateDocsSortHeaders() {
    document.querySelectorAll('#docsTableHead .docs-sort-btn').forEach((b) => {
      const active = b.dataset.key === docsSort.key ? docsSort.dir : '';
      b.dataset.dir = active;
      b.classList.toggle('on', !!active);
      b.setAttribute('aria-sort', active === 'asc' ? 'ascending' : (active === 'desc' ? 'descending' : 'none'));
      const lab = b.dataset.label || '';
      const direction = active === 'asc'
        ? ((b.dataset.type === 'date') ? '由远到近' : '升序')
        : (active === 'desc' ? ((b.dataset.type === 'date') ? '由近到远' : '降序') : '不排序');
      b.title = `${lab}：${direction}（点击切换）`;
    });
  }

  function wireDocsSortHeaders() {
    const head = $('docsTableHead');
    if (!head) return;
    head.querySelectorAll('th').forEach((th) => {
      let b = th.querySelector('.docs-sort-btn');
      if (!b) {
        // 非 ErpTable：按列名映射；已有按钮的（so/po ErpTable）跳过重写，避免「单据编号↑↓」丢匹配
        const label = th.dataset.colLabel || (th.textContent || '').trim();
        const spec = DOC_SORT_FIELDS[label];
        if (!spec) return;
        const [key, type] = spec;
        th.dataset.colLabel = label;
        th.innerHTML = `<button type="button" class="docs-sort-btn" data-key="${key}" data-type="${type}" data-label="${label}">
          <span>${label}</span><span class="docs-sort-arrows" aria-hidden="true"><i class="up">↑</i><i class="down">↓</i></span>
        </button>`;
        b = th.querySelector('.docs-sort-btn');
      }
      if (!b) return;
      if (!th.dataset.colLabel) th.dataset.colLabel = b.dataset.label || '';
      const key = b.dataset.key;
      const type = b.dataset.type || 'text';
      b.onclick = (e) => {
        e.stopPropagation();
        if (docsSort.key !== key) docsSort = { key, type, dir: 'asc' };
        else if (docsSort.dir === 'asc') docsSort = { key, type, dir: 'desc' };
        else if (docsSort.dir === 'desc') docsSort = { key: '', type: '', dir: '' };
        else docsSort = { key, type, dir: 'asc' };
        saveDocsSortPreference();
        docsPage = 1;
        // 客户端三态排序（升/降/取消）；服务端 sort 参数暂不依赖
        applyDocsSort();
        renderDocsPage();
        updateDocsSortHeaders();
      };
    });
    updateDocsSortHeaders();
  }

  function renderDocsPage() {
    const total = docsServerPaged ? docsServerTotal : docsRowsCache.length;
    const pages = Math.max(1, Math.ceil(total / docsPageSize));
    docsPage = Math.max(1, Math.min(docsPage, pages));
    const start = docsServerPaged ? (docsPage - 1) * docsPageSize : (docsPage - 1) * docsPageSize;
    const pageRows = docsServerPaged
      ? docsRowsCache
      : docsRowsCache.slice(start, start + docsPageSize);
    fmtDocsRows(pageRows, $('docsTable').querySelector('tbody'), { fullOps: true, docType: docsType, offset: start });
    [...$('docsTable').querySelectorAll('tbody tr')].forEach((tr, i) => {
      if (pageRows[i]) tr.dataset.docId = pageRows[i].id;
    });
    const qty = docsServerPaged ? docsServerSumQty : docsRowsCache.reduce((sum, r) => sum + Number(r.total_qty || 0), 0);
    const amt = docsServerPaged ? docsServerSumAmt : docsRowsCache.reduce((sum, r) => sum + Number(r.total_amt || 0), 0);
    const foot = $('docsTableFoot');
    if (foot) {
      let footHtml = `<tr class="docs-total-row"><td></td><td colspan="6">合计（当前筛选 ${total} 张）</td><td>${qty.toLocaleString('zh-CN')}</td><td>${money(amt)}</td><td colspan="2"></td></tr>`;
      if (docsType === 'inbound') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="8">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="3"></td></tr>`;
      } else if (docsType === 'outbound') {
        const costS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.cost_total || 0), 0);
        const feeS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.fee_total || 0), 0);
        const paidS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.paid_amt != null ? r.paid_amt : (r.deposit_amt || 0)), 0);
        const discS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.discount_amt != null ? r.discount_amt : (r.preferential_amt || 0)), 0);
        const profitS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.profit_amt != null ? r.profit_amt : (Number(r.total_amt || 0) - Number(r.cost_total || 0) - Number(r.fee_total || 0))), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="7">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td class="num">${money(costS)}</td><td class="num">${money(feeS)}</td><td class="num">${money(amt)}</td><td></td><td class="num">${money(paidS)}</td><td></td><td class="num">${money(discS)}</td><td class="num">${money(profitS)}</td><td colspan="7"></td></tr>`;
      } else if (docsType === 'sales_return') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="7">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="4"></td></tr>`;
      } else if (docsType === 'purchase_return') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="6">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="4"></td></tr>`;
      } else if (docsType === 'po') {
        // 列：勾选|序号|仓库|单号|备注|日期|状态|业务员|供应商|数量|金额|操作
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="8">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td></td></tr>`;
      } else if (docsType === 'so') {
        const paidS = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.paid_amt != null ? r.paid_amt : (r.deposit_amt || 0)), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="6">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td></td><td></td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(paidS)}</td><td></td></tr>`;
      } else if (!docsType && isHistoryDocsList()) {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="8">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="5"></td></tr>`;
      } else if (docsType === 'receipt') {
        const discSum = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.discount_amt != null ? r.discount_amt : (r.preferential_amt != null ? r.preferential_amt : (r.fee_total || 0))), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="10">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td class="num">${money(amt)}</td><td></td><td></td><td class="num">${money(discSum)}</td><td></td><td class="num">${money(amt)}</td><td colspan="3"></td></tr>`;
      } else if (docsType === 'payment') {
        const discSum = docsServerPaged ? 0 : docsRowsCache.reduce((s, r) => s + Number(r.discount_amt != null ? r.discount_amt : (r.preferential_amt != null ? r.preferential_amt : (r.fee_total || 0))), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="4">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="6"></td><td class="num">${money(amt)}</td><td class="num">${money(amt)}</td><td></td><td></td><td class="num">${money(discSum)}</td><td colspan="3"></td></tr>`;
      } else if (docsType === 'pre_receipt' || docsType === 'pre_payment' || docsType === 'writeoff') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="4">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="6"></td></tr>`;
      } else if (docsType === 'other_in' || docsType === 'other_out') {
        const costSum = docsServerPaged ? amt : docsRowsCache.reduce((s, r) => s + Number(r.cost_total != null ? r.cost_total : r.total_amt || 0), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="7">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(costSum)}</td><td colspan="3"></td></tr>`;
      } else if (docsType === 'stock_transfer') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="8">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="2"></td></tr>`;
      } else if (docsType === 'other_expense') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="4">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="6"></td></tr>`;
      } else if (docsType === 'other_income') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="4">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="6"></td></tr>`;
      } else if (docsType === 'transfer') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="6">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="4"></td></tr>`;
      } else if (docsType === 'acct_adjust' || docsType === 'voucher') {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="5">合计（当前筛选 ${total} 张）</td><td class="num">${money(amt)}</td><td colspan="3"></td></tr>`;
      } else if (docsType === 'stock_adjust' || docsType === 'stock_check') {
        const costSum = docsRowsCache.reduce((s, r) => s + Number(r.cost_total != null ? r.cost_total : r.total_amt || 0), 0);
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="7">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(costSum)}</td><td colspan="3"></td></tr>`;
      } else if (!docsType && isHistoryDocsList()) {
        footHtml = `<tr class="docs-total-row"><td></td><td colspan="8">合计（当前筛选 ${total} 张）</td><td class="num">${qty.toLocaleString('zh-CN')}</td><td class="num">${money(amt)}</td><td colspan="5"></td></tr>`;
      }
      foot.innerHTML = footHtml;
    }
    if ($('docsPagerTotal')) $('docsPagerTotal').textContent = `共 ${total} 条`;
    if ($('docsPagerPage')) $('docsPagerPage').textContent = `${docsPage} / ${pages}`;
    if ($('docsPageJump')) {
      $('docsPageJump').value = String(docsPage);
      $('docsPageJump').max = String(pages);
    }
    if ($('btnDocsFirst')) $('btnDocsFirst').disabled = docsPage <= 1;
    if ($('btnDocsPrev')) $('btnDocsPrev').disabled = docsPage <= 1;
    if ($('btnDocsNext')) $('btnDocsNext').disabled = docsPage >= pages;
    if ($('btnDocsLast')) $('btnDocsLast').disabled = docsPage >= pages;
    const ca = $('docsCheckAll');
    if (ca) {
      ca.checked = false;
      ca.onchange = () => {
        document.querySelectorAll('#docsTable .doc-check').forEach((c) => {
          c.checked = ca.checked;
          if (c.checked) docsSelectedIds.add(String(c.dataset.id));
          else docsSelectedIds.delete(String(c.dataset.id));
        });
        syncDocsSelectionUi();
      };
    }
    applyDocsColumnVisibility(readDocsPreference('hidden-cols', []));
    wireDocsRowInteractions();
    if (docsType === 'so' || docsType === 'po') {
      try { wireDocsSortHeaders(); } catch (_) { /* ignore */ }
      try { wireDocsColumnResize(); } catch (_) { /* ignore */ }
      try { wireDocsColGear(); } catch (_) { /* ignore */ }
    }
    updateDocsSortHeaders();
    renderMobileDocsCards(pageRows);
  }

  async function loadDocs() {
    docsSelectedIds.clear();
    try { updateDocsFilterSummary(); } catch (_) { /* ignore */ }
    $('docsTitle').textContent = docsLabel;
    const panelDocsEl = $('panelDocs');
    if (panelDocsEl) {
      [...panelDocsEl.classList].filter((c) => c.startsWith('docs-type-')).forEach((c) => panelDocsEl.classList.remove(c));
      if (docsType) panelDocsEl.classList.add('docs-type-' + docsType);
    }
    const canNewType = ['po','inbound','so','outbound','sales_return','purchase_return','receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust','other_in','other_out','stock_adjust','stock_transfer','stock_check'].includes(docsType);
    const bn = $('btnNewDoc');
    if (bn) {
      const show = canNewType && canWriteDocType(docsType);
      bn.style.display = show ? '' : 'none';
      const nm = docsBizLabel || (DOC_NEW_LABELS[docsType] || docsLabel || '单据');
      bn.textContent = '＋ 新增' + String(nm).replace(/列表$|统计$/g, '');
      // 管家婆：销售单有「单据导入」；进货单列表顶栏不放导入
      const showImport = show && docsType !== 'inbound';
      if ($('btnDocsImport')) $('btnDocsImport').style.display = showImport ? '' : 'none';
      if ($('btnDocsTemplate')) $('btnDocsTemplate').style.display = showImport ? '' : 'none';
    }
    syncDocsStatusChips();
    try { syncDocsAuditChrome(); } catch (_) { /* ignore */ }
    docsPageSize = Number(readDocsPreference('page-size', 50)) || 50;
    if (![20, 50, 100].includes(docsPageSize)) docsPageSize = 50;
    if ($('docsPageSize')) $('docsPageSize').value = String(docsPageSize);
    if (isAdvDocsList()) {
      const savedAdv = localStorage.getItem(docsPreferenceStorageKey('adv-open'));
      if (savedAdv != null) docsAdvOpen = savedAdv === '1';
    }
    syncDocsAdvChrome();
    try { refreshDocsAdvPresetSelect(); } catch (_) { /* ignore */ }
    const head = $('docsTableHead');
    if (head) {
      // 管家婆进货单列表列序：业务日期 / 备注 / 单据编号 / 单据状态 / 供应商 / 实际进货数量金额 / 付款日期 / 操作
      let headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>类型</th><th>日期</th><th>往来</th><th>仓库</th><th>数量</th><th>金额</th><th>状态</th><th>操作</th>';
      if (docsType === 'inbound') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>业务日期</th><th>备注</th><th>单据编号</th><th>单据状态</th><th>供应商</th><th>入库仓库</th><th>业务员</th><th>实际进货数量</th><th>实际进货金额</th><th>付款日期</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'outbound') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>备注</th><th>业务日期</th><th>状态</th><th>客户</th><th>业务员</th><th>实际销售数量</th><th>实际销售金额(元)</th><th>销售成本(元)</th><th>费用(元)</th><th>应收金额(元)</th><th>收款日期</th><th>本单收款(元)</th><th>出库仓库</th><th>整单优惠(元)</th><th>毛利(元)</th><th>制单日期</th><th>单据来源</th><th>收款账户</th><th>来源单号</th><th>制单人</th><th>过账人</th><th>操作</th>';
      } else if (docsType === 'sales_return') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>备注</th><th>业务日期</th><th>状态</th><th>客户</th><th>业务员</th><th>退货数量</th><th>退货金额(元)</th><th>入库仓库</th><th>来源单号</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'purchase_return') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>业务日期</th><th>备注</th><th>单据编号</th><th>单据状态</th><th>供应商</th><th>退货数量</th><th>退货金额(元)</th><th>出库仓库</th><th>来源单号</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'po') {
        // 密度表由 renderPoDocsTable 重写 thead；此处作首屏占位列名
        headHtml = '<th style="width:40px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>序号</th><th>入库仓库</th><th>单据编号</th><th>单据备注</th><th>业务日期</th><th>状态</th><th>业务员</th><th>供应商</th><th>订货数量</th><th>订货金额</th><th>操作</th>';
      } else if (docsType === 'so') {
        headHtml = '<th style="width:40px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>序号</th><th>单据编号</th><th>业务日期</th><th>单据备注</th><th>状态</th><th>客户名称</th><th>订货金额</th><th>出库仓库</th><th>业务员</th><th>订货数量</th><th>收款金额</th><th>操作</th>';
      } else if (docsType === 'receipt') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>客户</th><th class="num">期初应收</th><th class="num">累计应收</th><th>业务员名称</th><th>结算类型</th><th class="num">结算单据数量</th><th class="num">单据数量</th><th class="num">单据金额（元）</th><th class="num">本次分摊</th><th class="num">本单此前已收</th><th class="num">本单此前剩余未收</th><th class="num">优惠（元）</th><th>收款信息</th><th class="num">收款金额（元）</th><th>制单日期</th><th>备注</th><th>操作</th>';
      } else if (docsType === 'payment') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>供应商</th><th class="num">付款金额（元）</th><th class="num">期初应付</th><th class="num">累计应付</th><th>业务员名称</th><th>结算类型</th><th class="num">结算单据数量</th><th class="num">单据数量</th><th class="num">单据金额（元）</th><th class="num">本次分摊</th><th class="num">本单此前已付</th><th class="num">本单此前剩余未付</th><th class="num">优惠（元）</th><th>付款信息</th><th>制单日期</th><th>备注</th><th>操作</th>';
      } else if (docsType === 'pre_receipt' || docsType === 'pre_payment') {
        const isPay = docsType === 'pre_payment';
        headHtml = `<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>${isPay ? '供应商' : '客户'}</th><th class="num">${isPay ? '预付金额（元）' : '预收金额（元）'}</th><th>业务员</th><th>${isPay ? '付款账户' : '收款账户'}</th><th>制单日期</th><th>备注</th><th>制单人</th><th>操作</th>`;
      } else if (docsType === 'writeoff') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>往来单位</th><th class="num">核销金额（元）</th><th>业务员</th><th>备注</th><th>制单日期</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'other_in' || docsType === 'other_out') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>备注</th><th>业务日期</th><th>状态</th><th>仓库</th><th>商品摘要</th><th>数量</th><th>成本金额</th><th>业务员</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'stock_transfer') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>备注</th><th>业务日期</th><th>状态</th><th>调出仓库</th><th>调入仓库</th><th>商品摘要</th><th>数量</th><th>成本金额</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'other_expense') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>费用金额(元)</th><th>业务员</th><th>备注</th><th>制单日期</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'other_income') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>收入金额(元)</th><th>业务员</th><th>备注</th><th>制单日期</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'transfer') {
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>转出账户</th><th>转入账户</th><th>金额(元)</th><th>备注</th><th>制单日期</th><th>制单人</th><th>操作</th>';
      } else if (docsType === 'acct_adjust' || docsType === 'voucher') {
        headHtml = `<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>业务日期</th><th>状态</th><th>${docsType === 'voucher' ? '摘要/科目' : '账户'}</th><th>${docsType === 'voucher' ? '金额(元)' : '调整金额(元)'}</th><th>备注</th><th>制单人</th><th>操作</th>`;
      } else if (docsType === 'stock_adjust' || docsType === 'stock_check') {
        // 管家婆：调价/拆装/成本调整/分量盘点 走专用列名（同库存调整壳，备注带 tag）
        let qtyLab = docsType === 'stock_check' ? '盘点数量' : '调整数量';
        let amtLab = '成本金额';
        if (docsTag === '[调价]') { qtyLab = '调价数量'; amtLab = '调价金额'; }
        else if (docsTag === '[拆装]') { qtyLab = '拆装数量'; amtLab = '拆装成本'; }
        else if (docsTag === '[成本调整]') { qtyLab = '调整数量'; amtLab = '成本差额'; }
        else if (docsTag === '[分量盘点]') { qtyLab = '分量盘点数量'; amtLab = '盘点成本'; }
        headHtml = `<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>单据编号</th><th>备注</th><th>业务日期</th><th>状态</th><th>仓库</th><th>商品摘要</th><th>${qtyLab}</th><th>${amtLab}</th><th>业务员</th><th>制单人</th><th>操作</th>`;
      } else if (!docsType && isHistoryDocsList()) {
        // 管家婆经营历程 / 业务草稿列序
        headHtml = '<th style="width:36px"><input type="checkbox" id="docsCheckAll" title="全选"/></th><th>#</th><th>出货仓库</th><th>单据类型</th><th>单据编号</th><th>业务员</th><th>业务日期</th><th>客户</th><th>备注</th><th>单据数量</th><th>单据金额</th><th>制单人</th><th>制单时间</th><th>过账时间</th><th>供应商</th><th>操作</th>';
      }
      head.innerHTML = headHtml;
      wireDocsSortHeaders();
      wireDocsColumnResize();
    }
    // 同步当前页签上下文（状态筛选后仍保留）
    if (String(activeTab || '').startsWith('docs:') && tabCtx[activeTab]) {
      tabCtx[activeTab].status = docsStatus || '';
      tabCtx[activeTab].type = docsType || '';
      tabCtx[activeTab].tag = docsTag || '';
    }
    const q = $('docsQ').value.trim();
    const orderLike = isOrderDocsList();
    const advLike = isAdvDocsList();
    const adv = advLike ? readDocsAdvFilters() : null;
    // 多状态高级筛选暂走全量；其余对齐管家婆服务端分页（经营历程 3 万+ 条不卡）
    const multiStatus = !!(adv && adv.statuses && adv.statuses.length > 1);
    docsServerPaged = !multiStatus;
    docsSort = readDocsSortPreference();
    let url;
    if (docsServerPaged) {
      url = `/api/erp/docs?page=${docsPage || 1}&page_size=${docsPageSize || 50}`;
      if (docsSort.key && docsSort.dir) {
        url += '&sort=' + encodeURIComponent(docsSort.key) + '&sort_dir=' + encodeURIComponent(docsSort.dir);
      }
    } else {
      url = '/api/erp/docs?limit=50000';
    }
    if (docsType) url += '&type=' + encodeURIComponent(docsType);
    // 订单/进销正式单：高级查询多状态在前端筛；其它单据仍用顶栏芯片
    if (!advLike && docsStatus) url += '&status=' + encodeURIComponent(docsStatus);
    else if (advLike && adv && adv.statuses.length === 1) {
      url += '&status=' + encodeURIComponent(adv.statuses[0]);
    }
    if (docsTag) url += '&q=' + encodeURIComponent(docsTag);
    else if (q) url += '&q=' + encodeURIComponent(q);
    if (adv) {
      if (adv.bizD0) url += '&d0=' + encodeURIComponent(adv.bizD0);
      if (adv.bizD1) url += '&d1=' + encodeURIComponent(adv.bizD1);
      if (adv.partner) url += '&partner=' + encodeURIComponent(adv.partner);
      if (adv.warehouse) url += '&warehouse=' + encodeURIComponent(adv.warehouse);
      if (adv.salesperson) url += '&salesperson=' + encodeURIComponent(adv.salesperson);
      if (adv.product) url += '&product=' + encodeURIComponent(adv.product);
      if (adv.remark) url += '&remark=' + encodeURIComponent(adv.remark);
    }
    try { url = applyDocsQuickFiltersToUrl(url); } catch (_) { /* ignore */ }
    try { syncDocsAuditChrome(); } catch (_) { /* ignore */ }
    const j = await api(url);
    let rows = j.rows || [];
    if (docsType === 'receipt' || docsType === 'payment') {
      const kind = docsType === 'payment' ? 'supplier' : 'customer';
      const balJ = await api('/api/erp/partner-balances?kind=' + encodeURIComponent(kind)).catch(() => ({ rows: [] }));
      partnerBalByName = {};
      (balJ.rows || []).forEach((b) => { partnerBalByName[String(b.name || '')] = b; });
    }
    if (!docsServerPaged && docsTag && q) {
      const ql = q.toLowerCase();
      rows = rows.filter((r) =>
        String(r.doc_no || '').toLowerCase().includes(ql)
        || String(r.partner_name || '').toLowerCase().includes(ql)
        || String(r.remark || '').toLowerCase().includes(ql)
        || String(r.warehouse || '').toLowerCase().includes(ql)
      );
    }
    if (!docsServerPaged && adv) rows = filterDocsByAdv(rows, adv);
    docsRowsOriginal = rows.map((r, i) => ({ ...r, __docsSeq: i }));
    try {
      const qExact = (($('docsQ') && $('docsQ').value) || '').trim();
      if (qExact && docsRowsOriginal.length) {
        const hit = docsRowsOriginal.find((r) => String(r.doc_no || '').toLowerCase() === qExact.toLowerCase());
        if (hit && hit.id && docsRowsOriginal.filter((r) => String(r.doc_no || '').toLowerCase() === qExact.toLowerCase()).length === 1) {
          // 单号精确命中：直达详情（仍保留列表）
          setTimeout(() => openDocDetail(Number(hit.id)).catch(() => {}), 0);
        }
      }
    } catch (_) { /* ignore */ }
    // 无论是否服务端分页：按 localStorage 排序态做客户端排序（升/降/取消）
    applyDocsSort();
    if (docsServerPaged) {
      docsServerTotal = Number(j.total != null ? j.total : docsRowsCache.length);
      docsServerSumQty = Number(j.sum_qty || 0);
      docsServerSumAmt = Number(j.sum_amt || 0);
    } else {
      docsServerTotal = docsRowsCache.length;
      docsServerSumQty = docsRowsCache.reduce((s, r) => s + Number(r.total_qty || 0), 0);
      docsServerSumAmt = docsRowsCache.reduce((s, r) => s + Number(r.total_amt || 0), 0);
      docsPage = 1;
    }
    renderDocsPage();
    const cv = $('btnDocsConvert');
    const cvs = $('btnDocsConvertSettings');
    if (cv) {
      if (docsType === 'po' || docsType === 'so') {
        cv.style.display = '';
        cv.textContent = docsType === 'po' ? '进货订单转进货单' : '销售订单转销售单';
      } else {
        cv.style.display = 'none';
      }
    }
    if (cvs) cvs.style.display = (docsType === 'po' || docsType === 'so') ? '' : 'none';
    if ($('btnDocsLogistics')) $('btnDocsLogistics').style.display = docsType === 'outbound' ? '' : 'none';
    if ($('btnDocsSalesAnalysis')) $('btnDocsSalesAnalysis').style.display = ['so','outbound','sales_return'].includes(docsType) ? '' : 'none';
    if ($('btnDocsPurchaseAnalysis')) $('btnDocsPurchaseAnalysis').style.display = ['po','inbound','purchase_return'].includes(docsType) ? '' : 'none';
  }

  let dnProductCache = [];
  let dnWhCache = [];

  function fillSelect(el, names, preferred) {
    if (!el) return;
    const cur = preferred || el.value || '';
    el.innerHTML = '';
    const list = (names && names.length) ? names : ['默认仓'];
    list.forEach((n) => {
      const o = document.createElement('option');
      o.value = n;
      o.textContent = n;
      el.appendChild(o);
    });
    if (cur && list.indexOf(cur) >= 0) el.value = cur;
    else el.value = list[0];
  }

  async function loadDnWarehouses(preferred, preferredTo) {
    try {
      const j = await api('/api/erp/warehouses');
      dnWhCache = (j.rows || []).map((r) => r.name || r).filter(Boolean);
    } catch (_) {
      dnWhCache = ['默认仓'];
    }
    if (!dnWhCache.length) dnWhCache = ['默认仓'];
    fillSelect($('dnWh'), dnWhCache, preferred || '默认仓');
    fillSelect($('dnWhTo'), dnWhCache, preferredTo || (dnWhCache[1] || dnWhCache[0]));
    await loadDnLegalEntities(preferred && window._dnLegalPreferred);
  }

  async function loadDnLegalEntities(preferred) {
    const el = $('dnLegalEntity');
    if (!el) return;
    let rows = [];
    try {
      const j = await api('/api/erp/legal-entities');
      rows = (j.rows || []).filter((r) => (r.status || 'active') !== 'planned');
    } catch (_) {
      rows = [{ entity_id: 'le_zezong', short_name: '泽众' }];
    }
    if (!rows.length) rows = [{ entity_id: 'le_zezong', short_name: '泽众' }];
    const cur = preferred || el.value || 'le_zezong';
    el.innerHTML = '';
    rows.forEach((r) => {
      const o = document.createElement('option');
      o.value = r.entity_id || r.id || 'le_zezong';
      o.textContent = r.short_name || r.full_name || o.value;
      el.appendChild(o);
    });
    if ([...el.options].some((o) => o.value === cur)) el.value = cur;
  }

  function fillDnProductLists(rows) {
    dnProductCache = rows || [];
    const skuDl = $('dnSkuList');
    const nameDl = $('dnNameList');
    if (skuDl) {
      skuDl.innerHTML = '';
      dnProductCache.forEach((p) => {
        const o = document.createElement('option');
        o.value = p.sku || '';
        o.label = (p.name || '') + (p.stock_qty != null ? (' · 库存' + Number(p.stock_qty || 0)) : '');
        if (o.value) skuDl.appendChild(o);
      });
    }
    if (nameDl) {
      nameDl.innerHTML = '';
      dnProductCache.forEach((p) => {
        const o = document.createElement('option');
        o.value = p.name || '';
        o.label = p.sku || '';
        if (o.value) nameDl.appendChild(o);
      });
    }
  }

  async function loadDnProducts(q) {
    const qq = (q || '').trim();
    let url = '/api/erp/products?limit=120&only_enabled=1';
    if (qq) url += '&q=' + encodeURIComponent(qq);
    try {
      const j = await api(url);
      fillDnProductLists(j.rows || []);
    } catch (_) {
      fillDnProductLists([]);
    }
  }

  function pickDnProduct(q) {
    const s = (q || '').trim();
    if (!s) return null;
    return dnProductCache.find((p) => p.sku === s || p.name === s)
      || dnProductCache.find((p) => (p.sku || '').includes(s) || (p.name || '').includes(s))
      || null;
  }

  function pickDnProductUnits(sku, name) {
    const s = (sku || '').trim();
    const n = (name || '').trim();
    const hit = dnProductCache.find((p) => p.sku === s || p.name === s || p.sku === n || p.name === n)
      || dnProductCache.find((p) => (s && (p.sku || '').includes(s)) || (n && (p.name || '').includes(n)));
    if (!hit) return null;
    const base = hit.unit || '个';
    const units = hit.units && hit.units.length ? hit.units : [{ unit_name: base, rate: 1, is_base: 1 }];
    return { base, units, hit };
  }

  /** 档案价明显是箱/盘价时，默认带出包装单位（端子进货常按箱） */
  function suggestBillUnit(hit, dtype) {
    if (!hit) return '个';
    const units = (hit.units && hit.units.length)
      ? hit.units
      : [{ unit_name: hit.unit || '个', rate: 1, is_base: 1 }];
    const names = units.map((u) => String(u.unit_name || ''));
    const base = units.find((u) => Number(u.is_base)) || units[0];
    const box = units.find((u) => /箱/.test(String(u.unit_name || '')));
    const mid = units.find((u) => /盘|包/.test(String(u.unit_name || '')));
    const purchase = ['po', 'inbound', 'purchase_return'].includes(dtype);
    const ref = purchase
      ? Number(hit.cost || hit.price || 0)
      : Number(hit.price || hit.trade_price || hit.cost || 0);
    if (box && Number(box.rate) > 1.01 && ref > 10) {
      const pieceEst = ref / Number(box.rate);
      if (pieceEst < 5) return String(box.unit_name);
    }
    if (mid && Number(mid.rate) > 1.01 && ref > 10) {
      const pieceEst = ref / Number(mid.rate);
      if (pieceEst < 5) return String(mid.unit_name);
    }
    // 档案基本单位若写成 PCS，优先展示「个」
    const bu = String((base && base.unit_name) || hit.unit || '个');
    if (/^pcs$/i.test(bu) && names.includes('个')) return '个';
    return bu;
  }

  async function fetchDnProductUnits(sku) {
    const s = (sku || '').trim();
    if (!s) return null;
    try {
      const j = await api('/api/erp/search?q=' + encodeURIComponent(s));
      const rows = j.products || [];
      const hit = rows.find((p) => p.sku === s || p.name === s) || rows[0];
      if (hit && hit.units) {
        dnProductCache = dnProductCache.filter((p) => p.sku !== hit.sku).concat([hit]);
        return { base: hit.unit || '个', units: hit.units, hit };
      }
    } catch (_) { /* ignore */ }
    return null;
  }

  function buildUnitOptions(units, selected) {
    const sel = (selected || '').trim() || '';
    const list = (units || []).length ? units : [{ unit_name: '个', rate: 1, is_base: 1 }];
    const seen = new Set();
    return list.map((u) => {
      const un = u.unit_name || u.name || '个';
      if (seen.has(un)) return '';
      seen.add(un);
      const isSel = (sel && un === sel) ? ' selected' : '';
      return `<option value="${un}"${isSel}>${un}</option>`;
    }).join('');
  }

  async function applyLastTradePrice(tr, hit, side) {
    if (!tr || !hit) return;
    const priceEl = tr.querySelector('.dn-price');
    if (!priceEl) return;
    const partner = ($('dnPartner') && $('dnPartner').value) || ($('docPartner') && $('docPartner').value) || '';
    const qs = new URLSearchParams({
      side: side === 'buy' ? 'buy' : 'sell',
      sku: hit.sku || '',
      partner: partner,
    });
    if (hit.id || hit.product_id) qs.set('product_id', String(hit.id || hit.product_id));
    const j = await api('/api/erp/last-price?' + qs.toString());
    if (!j || !j.found || !(Number(j.price) > 0)) return;
    const last = Number(j.price);
    const cur = Number(priceEl.value || 0);
    // 空价或仍是档案默认价时，覆盖为最近成交价
    const catalog = side === 'buy' ? Number(hit.cost || 0) : Number(hit.price || hit.trade_price || 0);
    if (cur <= 0 || (catalog > 0 && Math.abs(cur - catalog) < 1e-6)) {
      priceEl.value = String(last);
      priceEl.title = (side === 'buy' ? '最近进价' : '最近售价')
        + ' ' + last + ' · ' + (j.doc_date || '') + ' ' + (j.partner_name || '');
      if (!j.fallback_global && partner) {
        toast((side === 'buy' ? '已带最近进价 ' : '已带该客户最近售价 ') + money(last));
      }
    } else if (Math.abs(cur - last) > 1e-6) {
      priceEl.title = '档案/手填价 ' + cur + '；最近成交 ' + last + '（' + (j.doc_date || '') + '）';
    }
  }

  async function refreshDnLineStock(tr) {
    const cell = tr && tr.querySelector('.dn-stock');
    if (!cell) return;
    const sku = ((tr.querySelector('.dn-sku') || {}).value || '').trim();
    if (!sku) { cell.textContent = '—'; cell.style.color = '#94a3b8'; return; }
    const wh = ((tr.querySelector('.dn-wh') || {}).value || ($('dnWh') || {}).value || '').trim();
    try {
      const qs = new URLSearchParams({ sku });
      if (wh) qs.set('warehouse', wh);
      const j = await api('/api/erp/sku-stock?' + qs.toString());
      if (!j || !j.ok || !j.found) {
        cell.textContent = '0';
        cell.style.color = '#94a3b8';
        cell.title = '无库存记录';
        return;
      }
      const avail = Number(j.available_qty || 0);
      cell.textContent = avail.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
      cell.style.color = avail < 0 ? '#b91c1c' : (avail < 1e-6 ? '#d97706' : '#0f766e');
      cell.title = `实际 ${j.stock_qty} · 订单占用 ${j.reserved_qty} · 可用 ${j.available_qty}`
        + (j.scope === 'warehouse' ? ` · 仓 ${wh}` : ' · 全仓合计');
    } catch (_) {
      cell.textContent = '?';
      cell.style.color = '#94a3b8';
    }
  }

  function wireDnLineInputs(tr) {
    const skuEl = tr.querySelector('.dn-sku');
    const nameEl = tr.querySelector('.dn-name');
    const priceEl = tr.querySelector('.dn-price');
    const unitEl = tr.querySelector('.dn-unit');
    const dtype = ($('dnTypeLab') && $('dnTypeLab').dataset.type) || '';
    const applyHit = (hit) => {
      if (!hit) return;
      if (skuEl && hit.sku) skuEl.value = hit.sku;
      if (nameEl && (hit.name || hit.product_name)) nameEl.value = hit.name || hit.product_name;
      if (priceEl) {
        const purchase = ['po', 'inbound', 'purchase_return'].includes(dtype);
        const p = purchase ? Number(hit.cost || hit.price || 0) : Number(hit.price || hit.trade_price || 0);
        if (p > 0) priceEl.value = String(p);
      }
      if (unitEl) {
        const units = hit.units && hit.units.length
          ? hit.units
          : [{ unit_name: hit.unit || '个', rate: 1, is_base: 1 }];
        const prefer = suggestBillUnit(hit, dtype);
        unitEl.innerHTML = buildUnitOptions(units, prefer);
        unitEl.value = prefer;
        unitEl.dataset.prevUnit = prefer;
        unitEl.dataset.units = JSON.stringify(units);
      }
      // 管家婆亮点：开单带出该客户/供应商「最近成交价」
      const tradeSide = ['po', 'inbound', 'purchase_return'].includes(dtype) ? 'buy' : 'sell';
      if (['so', 'outbound', 'sales_return', 'po', 'inbound', 'purchase_return'].includes(dtype) && hit.sku) {
        applyLastTradePrice(tr, hit, tradeSide).then(() => refreshDnLinesTotal()).catch(() => {});
      }
      refreshDnLineStock(tr).catch(() => {});
      refreshDnLinesTotal();
    };
    if (unitEl && !unitEl._wiredScale) {
      unitEl._wiredScale = true;
      unitEl.addEventListener('change', () => {
        let units = [];
        try { units = JSON.parse(unitEl.dataset.units || '[]'); } catch (_) { units = []; }
        const prev = unitEl.dataset.prevUnit || unitEl.value;
        const next = unitEl.value;
        const r0 = Number((units.find((u) => u.unit_name === prev) || {}).rate || 1);
        const r1 = Number((units.find((u) => u.unit_name === next) || {}).rate || 1);
        if (priceEl && r0 > 0 && Math.abs(r1 - r0) > 1e-9) {
          const p0 = Number(priceEl.value || 0);
          if (p0 > 0) priceEl.value = String(Math.round(p0 * (r1 / r0) * 10000) / 10000);
        }
        unitEl.dataset.prevUnit = next;
      });
    }
    let timer = null;
    const searchFill = async (raw, preferSku) => {
      const q = (raw || '').trim();
      if (q.length >= 1) await loadDnProducts(q);
      let hit = pickDnProduct(q);
      if (!hit && q) {
        try {
          const j = await api('/api/erp/search?q=' + encodeURIComponent(q));
          const rows = j.products || [];
          if (rows.length) {
            fillDnProductLists(rows.concat(dnProductCache));
            hit = rows.find((p) => p.sku === q || p.name === q) || rows[0];
          }
        } catch (_) { /* ignore */ }
      }
      if (hit) applyHit(hit);
      else if (preferSku && nameEl && !nameEl.value) nameEl.placeholder = '可下拉选品名或继续手输';
    };
    if (skuEl) {
      skuEl.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => searchFill(skuEl.value, true), 220);
      });
      skuEl.addEventListener('change', () => searchFill(skuEl.value, true));
      skuEl.addEventListener('blur', () => searchFill(skuEl.value, true));
      // 管家婆扫码：货号回车选品后自动加一行并聚焦新货号
      if (!skuEl._wiredScanEnter) {
        skuEl._wiredScanEnter = true;
        skuEl.addEventListener('keydown', async (e) => {
          if (e.key !== 'Enter') return;
          e.preventDefault();
          await searchFill(skuEl.value, true);
          const qtyEl2 = tr.querySelector('.dn-qty');
          if (qtyEl2 && !Number(qtyEl2.value)) qtyEl2.value = '1';
          refreshDnLinesTotal();
          const tb = $('dnLines').querySelector('tbody');
          const last = tb && tb.lastElementChild;
          const lastSku = last && last.querySelector('.dn-sku');
          if (last === tr || (lastSku && (lastSku.value || '').trim())) {
            dnAddLine({ qty: 1, price: 0, warehouse: $('dnWh')?.value || '默认仓' });
          }
          const next = $('dnLines').querySelector('tbody').lastElementChild;
          const nextSku = next && next.querySelector('.dn-sku');
          if (nextSku) nextSku.focus();
        });
      }
    }
    if (nameEl) {
      nameEl.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => searchFill(nameEl.value, false), 220);
      });
      nameEl.addEventListener('change', () => searchFill(nameEl.value, false));
      nameEl.addEventListener('blur', () => searchFill(nameEl.value, false));
    }
    const qtyEl = tr.querySelector('.dn-qty');
    if (qtyEl && !qtyEl._wiredTot) {
      qtyEl._wiredTot = true;
      qtyEl.addEventListener('input', () => refreshDnLinesTotal());
      qtyEl.addEventListener('change', () => refreshDnLinesTotal());
    }
    if (priceEl && !priceEl._wiredHist) {
      priceEl._wiredHist = true;
      priceEl.addEventListener('input', () => refreshDnLinesTotal());
      priceEl.addEventListener('change', () => refreshDnLinesTotal());
      priceEl.addEventListener('dblclick', () => {
        showPriceHistoryForLine(tr).catch((e) => toast(e.message || '历史价失败', 'err'));
      });
      priceEl.title = (priceEl.title || '') || '双击查看历史成交价';
    }
    const whEl = tr.querySelector('.dn-wh');
    if (whEl && !whEl._wiredStock) {
      whEl._wiredStock = true;
      whEl.addEventListener('change', () => refreshDnLineStock(tr).catch(() => {}));
    }
    refreshDnLineStock(tr).catch(() => {});
  }

  function dnAddLine(row) {
    const tb = $('dnLines').querySelector('tbody');
    const r = row || {};
    // 基础设置：多次添加同一商品 → 合并数量
    const mergeMode = (_osRuntime && osPath('basic.general.same_product_display', 'separate') === 'merge');
    const addSku = String(r.sku || '').trim();
    const addName = String(r.name || r.product_name || '').trim();
    if (mergeMode && (addSku || addName) && !r._forceSeparate) {
      const hit = Array.from(tb.querySelectorAll('tr')).find((tr) => {
        const s = (tr.querySelector('.dn-sku') || {}).value || '';
        const n = (tr.querySelector('.dn-name') || {}).value || '';
        return (addSku && s === addSku) || (addName && n === addName && addSku === s);
      });
      if (hit) {
        const qtyEl = hit.querySelector('.dn-qty');
        if (qtyEl) {
          qtyEl.value = String(Number(qtyEl.value || 0) + Number(r.qty != null ? r.qty : 1));
          refreshDnLinesTotal();
          toast('已合并到已有行');
          return;
        }
      }
    }
    const tr = document.createElement('tr');
    const dtype = ($('dnTypeLab') && $('dnTypeLab').dataset.type) || '';
    const bookCol = dtype === 'stock_check'
      ? `<td><input class="dn-book" type="number" step="0.01" value="${r.book_qty != null ? r.book_qty : 0}" style="width:80px" title="账面"/></td>`
      : '';
    const cashish = ['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(dtype);
    const whOpts = (dnWhCache.length ? dnWhCache : ['默认仓']).map((w) => {
      const sel = (r.warehouse || $('dnWh')?.value || '默认仓') === w ? ' selected' : '';
      return `<option value="${w}"${sel}>${w}</option>`;
    }).join('');
    const whCol = cashish ? '' : `<td><select class="dn-wh" style="min-width:100px">${whOpts}</select></td>`;
    const unitInfo = pickDnProductUnits(r.sku, r.name || r.product_name);
    const preferUnit = r.unit
      || (unitInfo && unitInfo.hit ? suggestBillUnit(unitInfo.hit, dtype) : null)
      || (unitInfo ? unitInfo.base : '个');
    const unitOpts = buildUnitOptions(unitInfo ? unitInfo.units : null, preferUnit);
    const unitCol = cashish ? '' : `<td><select class="dn-unit" style="min-width:72px" title="单位">${unitOpts}</select></td>`;
    const stockCol = cashish || dtype === 'stock_check'
      ? ''
      : `<td class="num dn-stock" title="可用库存（实际−订单占用）" style="min-width:72px;color:#64748b">—</td>`;
    let disc = r.discount != null ? Number(r.discount) : 1;
    if (!(disc > 0)) disc = 1;
    if (disc > 1 && disc <= 100) disc = disc / 100;
    const price0 = r.price != null ? Number(r.price) : 0;
    const dprice0 = r.discount_price != null ? Number(r.discount_price) : (price0 * disc);
    const amt0 = r.amount != null ? Number(r.amount) : (Number(r.qty != null ? r.qty : 1) * dprice0);
    const discCols = cashish || dtype === 'stock_check'
      ? ''
      : `<td><input class="dn-disc" type="number" step="0.01" min="0" max="100" value="${disc}" title="折扣系数：1=无折，0.95=95折；也可填95" style="width:64px"/></td>
      <td class="num"><input class="dn-dprice" type="number" step="0.01" min="0" value="${Number.isFinite(dprice0) ? dprice0 : 0}" title="折后单价（写入客户合同；改这里会反算折扣与金额）"/></td>`;
    tr.innerHTML = `
      <td class="dn-col-sku"><input class="dn-sku" list="dnSkuList" value="${r.sku || ''}" placeholder="${cashish ? '科目/摘要' : '点选或输入货号'}" autocomplete="off"/></td>
      <td class="dn-col-name"><input class="dn-name" list="dnNameList" value="${r.name || r.product_name || ''}" placeholder="${cashish ? '说明' : '点选或输入品名'}" autocomplete="off"/></td>
      ${whCol}
      ${unitCol}
      ${bookCol}
      ${stockCol}
      <td><input class="dn-qty" type="number" step="0.01" value="${r.qty != null ? r.qty : 1}" style="width:80px"/></td>
      <td><input class="dn-price" type="number" step="0.01" value="${price0}" style="width:90px"/></td>
      ${discCols}
      <td class="num"><input class="dn-amt" type="number" step="0.01" min="0" value="${Number.isFinite(amt0) ? Math.round(amt0 * 100) / 100 : 0}" title="金额（写入客户合同；改这里会反算折后单价）"/></td>
      <td style="text-align:center"><input class="dn-gift" type="checkbox" title="赠品：计数量不计金额" ${r.is_gift ? 'checked' : ''}/></td>
      <td><input class="dn-note" value="${(r.note || '').replace(/"/g, '&quot;')}" placeholder="商品备注" style="width:100%;min-width:90px" autocomplete="off"/></td>
      <td style="white-space:nowrap">
        <button type="button" class="link-muted dn-ins" title="在下方插入空行">插入</button>
        <button type="button" class="link-muted dn-copy" title="复制本行">复制</button>
        <button type="button" class="link-muted dn-del">删</button>
      </td>`;
    tr.querySelector('.dn-del').onclick = () => { tr.remove(); refreshDnLinesTotal(); };
    const insBtn = tr.querySelector('.dn-ins');
    if (insBtn) {
      insBtn.onclick = () => {
        const blank = { qty: 1, price: 0, discount: 1, warehouse: (tr.querySelector('.dn-wh') || {}).value || ($('dnWh') || {}).value || '默认仓' };
        const next = tr.nextSibling;
        dnAddLine(blank);
        const added = $('dnLines').querySelector('tbody').lastElementChild;
        if (added && next) $('dnLines').querySelector('tbody').insertBefore(added, next);
        toast('已插入空行');
      };
    }
    const copyBtn = tr.querySelector('.dn-copy');
    if (copyBtn) {
      copyBtn.onclick = () => {
        let d = Number((tr.querySelector('.dn-disc') || {}).value || 1);
        if (d > 1 && d <= 100) d = d / 100;
        const dpCopy = Number((tr.querySelector('.dn-dprice') || {}).value);
        const amCopy = Number((tr.querySelector('.dn-amt') || {}).value);
        dnAddLine({
          sku: (tr.querySelector('.dn-sku') || {}).value || '',
          name: (tr.querySelector('.dn-name') || {}).value || '',
          qty: Number((tr.querySelector('.dn-qty') || {}).value || 1),
          price: Number((tr.querySelector('.dn-price') || {}).value || 0),
          discount: d,
          discount_price: Number.isFinite(dpCopy) ? dpCopy : undefined,
          amount: Number.isFinite(amCopy) ? amCopy : undefined,
          unit: (tr.querySelector('.dn-unit') || {}).value || '',
          book_qty: Number((tr.querySelector('.dn-book') || {}).value || 0),
          warehouse: (tr.querySelector('.dn-wh') || {}).value || ($('dnWh') || {}).value || '默认仓',
          note: (tr.querySelector('.dn-note') || {}).value || '',
          is_gift: !!(tr.querySelector('.dn-gift') && tr.querySelector('.dn-gift').checked),
        });
        toast('已复制一行');
      };
    }
    const giftEl = tr.querySelector('.dn-gift');
    if (giftEl) giftEl.addEventListener('change', () => refreshDnLinesTotal());
    const discEl = tr.querySelector('.dn-disc');
    if (discEl) {
      discEl.addEventListener('input', () => refreshDnLinesTotal(null, 'disc'));
      discEl.addEventListener('change', () => refreshDnLinesTotal(null, 'disc'));
    }
    const dpriceEl = tr.querySelector('.dn-dprice');
    if (dpriceEl) {
      dpriceEl.addEventListener('input', () => refreshDnLinesTotal(tr, 'dprice'));
      dpriceEl.addEventListener('change', () => refreshDnLinesTotal(tr, 'dprice'));
    }
    const amtInputEl = tr.querySelector('.dn-amt');
    if (amtInputEl) {
      amtInputEl.addEventListener('input', () => refreshDnLinesTotal(tr, 'amt'));
      amtInputEl.addEventListener('change', () => refreshDnLinesTotal(tr, 'amt'));
    }
    if (!cashish) {
      wireDnLineInputs(tr);
      const unitEl = tr.querySelector('.dn-unit');
      if (unitEl) {
        unitEl.dataset.prevUnit = unitEl.value;
        if (unitInfo && unitInfo.units) unitEl.dataset.units = JSON.stringify(unitInfo.units);
        // 改单回填：异步补齐多单位下拉
        if (r.sku && (!unitInfo || !unitInfo.units || unitInfo.units.length < 2)) {
          (async () => {
            try {
              await loadDnProducts(r.sku);
              const info = pickDnProductUnits(r.sku, r.name || r.product_name);
              if (info) {
                const prefer = r.unit || suggestBillUnit(info.hit, dtype);
                unitEl.innerHTML = buildUnitOptions(info.units, prefer);
                unitEl.value = prefer;
                unitEl.dataset.units = JSON.stringify(info.units);
                unitEl.dataset.prevUnit = prefer;
              }
            } catch (_) { /* ignore */ }
          })();
        }
      }
    } else {
      const qtyEl = tr.querySelector('.dn-qty');
      const priceEl = tr.querySelector('.dn-price');
      if (qtyEl) qtyEl.addEventListener('input', () => refreshDnLinesTotal());
      if (priceEl) priceEl.addEventListener('input', () => refreshDnLinesTotal());
    }
    tb.appendChild(tr);
    refreshDnLinesTotal();
    try {
      const sku = String((tr.querySelector('.dn-sku') || {}).value || r.sku || '').trim();
      const name = String((tr.querySelector('.dn-name') || {}).value || r.name || r.product_name || '').trim();
      if (sku || name) {
        bumpFreqSku(sku, name, r.price, r.unit);
        // 输入货号后也记一次
        const skuEl = tr.querySelector('.dn-sku');
        const nameEl = tr.querySelector('.dn-name');
        const mark = () => {
          const s = String((skuEl && skuEl.value) || '').trim();
          const nm = String((nameEl && nameEl.value) || '').trim();
          if (s || nm) bumpFreqSku(s, nm, Number((tr.querySelector('.dn-price') || {}).value || 0), (tr.querySelector('.dn-unit') || {}).value);
        };
        if (skuEl && !skuEl._freqBound) { skuEl._freqBound = true; skuEl.addEventListener('change', mark); }
        if (nameEl && !nameEl._freqBound) { nameEl._freqBound = true; nameEl.addEventListener('change', mark); }
      }
      renderDnFreqChips();
    } catch (_) { /* ignore */ }
  }

  async function openNewDoc(dtype) {
    dtype = dtype || docsType;
    if (!dtype) { alert('请先从菜单进入具体单据（如销售订单）'); return; }
    // 抬高登录世代，避免 enterApp 收尾 showTab('home') 冲掉开单页
    _enterGen += 1;
    if (!canWriteDocType(dtype)) {
      const need = DOC_WRITE_PERM[dtype] || '';
      const hint = {
        'erp.sales.write': '需要销售开单权限',
        'erp.sales.ship': '销售出库只能仓库过账',
        'erp.sales.return': '需要销退权限',
        'erp.purchase.write': '需要采购开单权限',
        'erp.purchase.receive': '进货入库只能仓库过账',
        'erp.finance.write': '收付款/凭证/转账仅财务可开',
        'erp.inventory.write': '需要库存调整权限（仓库）',
        'erp.stock_moves.write': '移仓只能仓库开',
        'erp.stocktake.write': '盘点只能仓库开',
      }[need] || ('需要权限 ' + need);
      alert('您的岗位无权开此单：' + hint);
      return;
    }
    const newLab = (docsBizLabel && docsType === dtype) ? docsBizLabel : (DOC_NEW_LABELS[dtype] || dtype);
    const newKey = 'docNew:' + dtype + (docsTag && docsType === dtype ? (':' + docsTag) : '');
    tabCtx[newKey] = { dtype, tag: docsTag || '', title: '＋ 新增' + newLab };
    ensureTab(newKey, '＋ 新增' + newLab);
    showTab(newKey);
    try { renderDnFreqChips(); } catch (_) { /* ignore */ }
    $('docNewTitle').textContent = '＋ 新增' + newLab;
    $('dnTypeLab').value = newLab;
    $('dnTypeLab').dataset.type = dtype;
    $('dnPartner').value = '';
    if ($('dnDocDate')) $('dnDocDate').value = new Date().toISOString().slice(0, 10);
    const balHint = $('dnBalanceHint');
    if (balHint) { balHint.style.display = 'none'; balHint.textContent = ''; }
    const showTo = dtype === 'stock_transfer';
    $('dnWhToLab').style.display = showTo ? '' : 'none';
    const whToWrap = $('dnWhToWrap');
    if (whToWrap) whToWrap.style.display = showTo ? '' : 'none';
    else if ($('dnWhTo')) $('dnWhTo').style.display = showTo ? '' : 'none';
    await loadDnWarehouses(
      dtype === 'stock_transfer' ? '深圳1仓' : '默认仓',
      dtype === 'stock_transfer' ? '鄂州1仓' : ''
    );
    ensureOsRuntime().catch(() => {});
    $('dnNote').value = (docsTag && docsType === dtype) ? docsTag : '';
    if ($('dnLogistics')) $('dnLogistics').value = '';
    if ($('dnWaybill')) $('dnWaybill').value = '';
    _dnPendingFiles = [];
    ['dnAttachContract','dnAttachPayment','dnAttachInvoice'].forEach((fid) => { if ($(fid)) $(fid).value = ''; });
    refreshDnAttachHint();
    loadDnLogisticsList().catch(() => {});
    $('dnTypeLab').dataset.editId = '';
    const head = $('dnLines').querySelector('thead tr');
    const cashishHdr = ['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(dtype);
    if (dtype === 'stock_check') {
      head.innerHTML = '<th>货号</th><th>品名</th><th>仓库</th><th>单位</th><th>账面</th><th>实盘</th><th>单价</th><th></th>';
    } else if (cashishHdr) {
      head.innerHTML = '<th>货号</th><th>品名</th><th>数量</th><th>单价</th><th class="num">金额</th><th>备注</th><th></th>';
    } else {
      head.innerHTML = '<th>货号</th><th>品名</th><th>仓库</th><th>单位</th><th class="num">可用库存</th><th>数量</th><th>单价</th><th>折扣</th><th class="num">折后单价</th><th class="num">金额</th><th>赠品</th><th>商品备注</th><th></th>';
    }
    $('dnLines').querySelector('tbody').innerHTML = '';
    if ($('dnDiscount')) $('dnDiscount').value = '0';
    document.querySelectorAll('input[name="dnDiscountAlloc"]').forEach((el) => {
      el.checked = el.value === 'none';
    });
    if ($('dnDueDate')) $('dnDueDate').value = '';
    if ($('dnDeliveryDate')) $('dnDeliveryDate').value = '';
    if ($('dnSettleAccount')) $('dnSettleAccount').value = '';
    if ($('dnReceiver')) $('dnReceiver').value = '';
    if ($('dnReceiverPhone')) $('dnReceiverPhone').value = '';
    if ($('dnReceiverAddr')) $('dnReceiverAddr').value = '';
    if ($('dnCodPartner')) $('dnCodPartner').value = '';
    if ($('dnCodAmt')) $('dnCodAmt').value = '0';
    if ($('dnCodFee')) $('dnCodFee').value = '0';
    if ($('dnPaidAmt')) $('dnPaidAmt').value = '0';
    if ($('dnPayDate')) $('dnPayDate').value = '';
    if ($('dnFeeTotal')) $('dnFeeTotal').value = '0';
    const cHint = $('dnContactHint');
    if (cHint) { cHint.style.display = 'none'; cHint.textContent = ''; }
    if ($('dnNote')) $('dnNote').value = (docsTag && docsType === dtype) ? docsTag : '';
    const cashish = cashishHdr;
    if (cashish) {
      const cashName = {
        other_expense: '费用', other_income: '其他收入', voucher: '凭证分录',
        transfer: '账户互转', acct_adjust: '账户调整',
      }[dtype] || '款项';
      const cashSku = {
        other_expense: 'FEE', other_income: 'INC', voucher: 'VCH',
        transfer: 'XFER', acct_adjust: 'ADJ',
      }[dtype] || 'CASH';
      dnAddLine({ sku: cashSku, name: cashName, qty: 1, price: 0 });
    } else {
      await loadDnProducts('');
      dnAddLine({ qty: 1, price: 0, book_qty: 0, warehouse: $('dnWh')?.value || '默认仓' });
    }
    if ($('btnDnSave')) $('btnDnSave').textContent = '保存草稿';
    if ($('docNewTitle')) $('docNewTitle').textContent = '开单 · ' + newLab;
    const kind = (dtype === 'po' || dtype === 'inbound' || dtype === 'purchase_return' || dtype === 'payment')
      ? 'supplier' : 'customer';
    $('dnPartner').dataset.kind = kind;
    // 管家婆亮点：销/进开单也显示累计欠款（应收/应付），不只收付款单
    const showBalTypes = ['receipt', 'payment', 'so', 'outbound', 'sales_return', 'po', 'inbound', 'purchase_return'];
    $('dnPartner').dataset.showBal = showBalTypes.includes(dtype) ? '1' : '';
    if ($('dnSalesman')) {
      $('dnSalesman').value = (typeof currentUserName === 'function' ? currentUserName() : '')
        || localStorage.getItem('zezong_web_user') || '';
    }
    loadDnSalesmanList().catch(() => {});
    loadDnSettleList().catch(() => {});
    try {
      const pj = await api('/api/erp/partners?kind=' + kind);
      const dl = $('dnPartnerList');
      dl.innerHTML = '';
      (pj.rows || []).slice(0, 120).forEach((p) => {
        const o = document.createElement('option');
        o.value = p.name || '';
        dl.appendChild(o);
      });
    } catch (_) { /* ignore */ }
    refreshDnBalanceHint().catch(() => {});
    refreshDnLinesTotal();
  }

  async function loadDnSalesmanList() {
    const dl = $('dnSalesmanList');
    if (!dl) return;
    try {
      const j = await api('/api/erp/salespeople');
      dl.innerHTML = '';
      (j.rows || j.list || []).slice(0, 80).forEach((r) => {
        const o = document.createElement('option');
        o.value = r.name || r.salesperson || '';
        if (o.value) dl.appendChild(o);
      });
    } catch (_) { /* ignore */ }
  }

  function _settleArchiveName(raw) {
    let n = String(raw || '').trim();
    if (!n) return '';
    if (n.charAt(0) === '{' || n.indexOf("'name'") >= 0 || n.indexOf('"name"') >= 0) {
      const m = n.match(/['"]name['"]\s*:\s*['"]([^'"]+)['"]/);
      if (m) return m[1];
      try {
        const obj = (n.indexOf("'") >= 0) ? null : JSON.parse(n);
        if (obj && obj.name) return String(obj.name);
      } catch (_) { /* ignore */ }
    }
    return n;
  }

  async function loadDnSettleList() {
    const dl = $('dnSettleList');
    if (!dl) return;
    const fallback = ['现金', '基本户', '支付宝', '微信', '工商银行', '农业银行', '中国银行', '建设银行'];
    try {
      const j = await api('/api/erp/archives/settle');
      const rows = j.rows || (j.data && j.data.rows) || [];
      const names = [];
      rows.forEach((r) => {
        const n = _settleArchiveName(r.name || r.label || r);
        if (n && names.indexOf(n) < 0) names.push(n);
      });
      const list = names.length ? names : fallback;
      dl.innerHTML = '';
      list.slice(0, 40).forEach((n) => {
        const o = document.createElement('option');
        o.value = n;
        dl.appendChild(o);
      });
    } catch (_) {
      dl.innerHTML = '';
      fallback.forEach((n) => {
        const o = document.createElement('option');
        o.value = n;
        dl.appendChild(o);
      });
    }
  }

  async function applyPartnerOpenHint() {
    const inp = $('dnPartner');
    if (!inp) return;
    const name = (inp.value || '').trim();
    const kind = inp.dataset.kind || 'customer';
    if (!name) return;
    try {
      const j = await api('/api/erp/partner-hint?kind=' + encodeURIComponent(kind) + '&name=' + encodeURIComponent(name));
      if (!j || !j.ok) return;
      if (j.salesperson && $('dnSalesman') && !($('dnSalesman').dataset.locked === '1')) {
        $('dnSalesman').value = j.salesperson;
        $('dnSalesman').title = '来自最近成交 ' + (j.last_doc_no || '');
      }
      const cHint = $('dnContactHint');
      if (cHint) {
        const bits = [];
        if (j.contact) bits.push('联系人 ' + j.contact);
        if (j.phone) bits.push('电话 ' + j.phone);
        if (bits.length) {
          cHint.style.display = '';
          cHint.textContent = bits.join(' · ');
        } else {
          cHint.style.display = 'none';
          cHint.textContent = '';
        }
      }
      // SAL-026：空收货栏时带出联系人/电话
      if (j.contact && $('dnReceiver') && !($('dnReceiver').value || '').trim()) {
        $('dnReceiver').value = j.contact;
      }
      if (j.phone && $('dnReceiverPhone') && !($('dnReceiverPhone').value || '').trim()) {
        $('dnReceiverPhone').value = j.phone;
      }
      // CRM-001：有欠款就醒目提示；有额度则显示占用
      const bal = Number(j.balance || 0);
      const hint = $('dnBalanceHint');
      if (hint && (bal > 0.005 || Number(j.credit_limit || 0) > 0)) {
        const limit = Number(j.credit_limit || 0);
        const ctrl = j.credit_control || '不控制';
        const level = bal >= 500000 ? '高风险欠款' : (bal >= 100000 ? '欠款偏高' : (bal > 0.005 ? '有未结清' : '无欠款'));
        const limTxt = limit > 0 ? ` · 额度 ${money(limit)}（${ctrl}）` : '';
        hint.style.display = '';
        hint.style.color = (ctrl === '严格控制' && bal >= limit && limit > 0) || bal >= 100000 ? '#b45309' : '#0f766e';
        hint.innerHTML = `${kind === 'supplier' ? '累计应付' : '累计应收'} <strong>${money(bal)}</strong> · ${level}${limTxt}`;
      }
    } catch (_) { /* ignore */ }
    refreshDnBalanceHint().catch(() => {});
  }

  async function refreshDnBalanceHint() {
    const hint = $('dnBalanceHint');
    const inp = $('dnPartner');
    if (!hint || !inp || inp.dataset.showBal !== '1') {
      if (hint) { hint.style.display = 'none'; hint.textContent = ''; }
      return;
    }
    const name = (inp.value || '').trim();
    if (!name) { hint.style.display = 'none'; hint.textContent = ''; return; }
    try {
      const kind = inp.dataset.kind || 'customer';
      const dtype = ($('dnTypeLab') && $('dnTypeLab').dataset.type) || '';
      const j = await api('/api/erp/partner-balances?kind=' + kind);
      const row = (j.rows || []).find((r) => (r.name || '') === name);
      const lab = kind === 'supplier' ? '累计应付' : '累计应收';
      const tipCash = (dtype === 'receipt' || dtype === 'payment')
        ? ' · 可按此金额收款/付款'
        : ' · 开单请留意欠款';
      hint.style.display = '';
      if (!row) {
        hint.style.color = '#64748b';
        hint.textContent = lab + ' ¥0.00（尚无过账往来）';
        return;
      }
      const bal = Number(row.balance || 0);
      // CRM-001：按余额软分级（额度字段库内尚薄）
      let tier = '';
      if (bal >= 500000) tier = ' · 高风险欠款';
      else if (bal >= 100000) tier = ' · 欠款偏高';
      else if (bal > 0.005) tier = ' · 有未结清';
      hint.style.color = bal >= 100000 ? '#b45309' : (bal > 0.005 ? '#b45309' : '#0f766e');
      hint.innerHTML = `${lab} <strong>${money(bal)}</strong>${row.label ? '（' + row.label + '）' : ''}${tier}${tipCash}`;
    } catch (e) {
      hint.style.display = '';
      hint.style.color = '#94a3b8';
      hint.textContent = '余额查询失败';
    }
  }

  /** 对齐管家婆：折后单价/金额可改；source=dprice|amt 时反算，其余由单价×折扣推算。 */
  function refreshDnLinesTotal(focusTr, source) {
    const tb = $('dnLines') && $('dnLines').querySelector('tbody');
    if (!tb) return;
    let qty = 0;
    let amt = 0;
    tb.querySelectorAll('tr').forEach((tr) => {
      const q = Number((tr.querySelector('.dn-qty') || {}).value || 0);
      const p = Number((tr.querySelector('.dn-price') || {}).value || 0);
      const discEl = tr.querySelector('.dn-disc');
      const dpEl = tr.querySelector('.dn-dprice');
      const amtEl = tr.querySelector('.dn-amt');
      let disc = Number((discEl || {}).value);
      if (!(disc >= 0)) disc = 1;
      if (disc > 1 && disc <= 100) disc = disc / 100;
      const gift = !!(tr.querySelector('.dn-gift') && tr.querySelector('.dn-gift').checked);
      let dprice;
      let lineAmt;
      const editHere = focusTr === tr;
      if (editHere && source === 'dprice' && dpEl) {
        dprice = Math.round(Number(dpEl.value || 0) * 100) / 100;
        if (p > 0) {
          disc = Math.round((dprice / p) * 10000) / 10000;
          if (discEl) discEl.value = String(disc);
        }
        lineAmt = gift ? 0 : Math.round((q > 0 ? q : 0) * dprice * 100) / 100;
        if (amtEl) {
          if (gift) { amtEl.value = '0'; amtEl.disabled = true; }
          else { amtEl.disabled = false; amtEl.value = String(lineAmt); }
        }
      } else if (editHere && source === 'amt' && amtEl) {
        lineAmt = gift ? 0 : Math.round(Number(amtEl.value || 0) * 100) / 100;
        dprice = (q > 0 && !gift) ? Math.round((lineAmt / q) * 100) / 100 : 0;
        if (dpEl) dpEl.value = String(dprice);
        if (p > 0 && !gift) {
          disc = Math.round((dprice / p) * 10000) / 10000;
          if (discEl) discEl.value = String(disc);
        }
        if (gift) { amtEl.value = '0'; amtEl.disabled = true; }
        else amtEl.disabled = false;
      } else {
        dprice = Math.round(p * disc * 100) / 100;
        lineAmt = gift ? 0 : Math.round((q > 0 ? q : 0) * dprice * 100) / 100;
        if (dpEl && dpEl.tagName === 'INPUT') dpEl.value = String(dprice);
        else if (dpEl) dpEl.textContent = money(dprice);
        if (amtEl && amtEl.tagName === 'INPUT') {
          amtEl.disabled = !!gift;
          amtEl.value = String(lineAmt);
        } else if (amtEl) {
          amtEl.textContent = gift ? '赠品' : money(lineAmt);
        }
      }
      if (q > 0) { qty += q; amt += lineAmt; }
    });
    const discHdr = Math.max(0, Number(($('dnDiscount') && $('dnDiscount').value) || 0));
    const fee = Math.max(0, Number(($('dnFeeTotal') && $('dnFeeTotal').value) || 0));
    const paid = Math.max(0, Number(($('dnPaidAmt') && $('dnPaidAmt').value) || 0));
    const net = Math.max(0, amt - discHdr);
    const due = Math.max(0, net + fee - paid);
    if ($('dnTotQty')) $('dnTotQty').textContent = qty.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
    if ($('dnTotAmt')) $('dnTotAmt').textContent = money(amt);
    if ($('dnTotNet')) $('dnTotNet').textContent = money(net);
    if ($('dnTotFee')) $('dnTotFee').textContent = money(fee);
    if ($('dnTotPaid')) $('dnTotPaid').textContent = money(paid);
    if ($('dnTotDue')) $('dnTotDue').textContent = money(due);
  }

  async function showPriceHistoryForLine(tr) {
    if (!tr) return;
    const sku = ((tr.querySelector('.dn-sku') || {}).value || '').trim();
    if (!sku) { toast('先填货号再看历史价', 'err'); return; }
    const dtype = ($('dnTypeLab') && $('dnTypeLab').dataset.type) || '';
    const side = ['po', 'inbound', 'purchase_return'].includes(dtype) ? 'buy' : 'sell';
    const partner = ($('dnPartner') && $('dnPartner').value) || '';
    const qs = new URLSearchParams({ side, sku, partner, limit: '8' });
    const j = await api('/api/erp/price-history?' + qs.toString());
    if (!j || !j.ok) { toast((j && j.error) || '历史价查询失败', 'err'); return; }
    const rows = j.rows || [];
    if (!rows.length) { toast('暂无历史成交价', 'err'); return; }
    const priceEl = tr.querySelector('.dn-price');
    let html = `<div style="font-weight:600;margin-bottom:8px">${side === 'buy' ? '历史进价' : '历史售价'} · ${sku}</div>`;
    html += `<div style="font-size:12px;color:#64748b;margin-bottom:8px">${j.scope === 'partner' ? '本往来最近成交' : '全库最近成交（本往来暂无）'}</div>`;
    html += '<table class="gjp" style="width:100%;font-size:12px"><thead><tr><th>日期</th><th>单号</th><th>往来</th><th class="num">数量</th><th class="num">单价</th><th></th></tr></thead><tbody>';
    rows.forEach((r, i) => {
      html += `<tr><td>${r.doc_date || ''}</td><td>${r.doc_no || ''}</td><td class="cell-ellipsis">${r.partner_name || ''}</td>`
        + `<td class="num">${Number(r.qty || 0)}</td><td class="num"><strong>${money(r.price)}</strong></td>`
        + `<td><button type="button" class="link ph-pick" data-i="${i}">选用</button></td></tr>`;
    });
    html += '</tbody></table>';
    // lightweight modal reuse toast area or create one-shot
    let mask = $('priceHistMask');
    if (!mask) {
      mask = document.createElement('div');
      mask.id = 'priceHistMask';
      mask.style.cssText = 'position:fixed;inset:0;background:rgba(15,23,42,.35);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px';
      document.body.appendChild(mask);
    }
    mask.innerHTML = `<div style="background:#fff;border-radius:10px;max-width:640px;width:100%;max-height:70vh;overflow:auto;padding:16px 18px;box-shadow:0 12px 40px rgba(0,0,0,.18)">
      ${html}
      <div style="margin-top:12px;text-align:right"><button type="button" class="btn-ghost" id="phClose">关闭</button></div>
    </div>`;
    mask.style.display = 'flex';
    mask.onclick = (e) => { if (e.target === mask) mask.style.display = 'none'; };
    const close = mask.querySelector('#phClose');
    if (close) close.onclick = () => { mask.style.display = 'none'; };
    mask.querySelectorAll('.ph-pick').forEach((b) => {
      b.onclick = () => {
        const r = rows[Number(b.dataset.i)];
        if (priceEl && r) {
          priceEl.value = String(r.price);
          priceEl.title = `历史价 ${r.price} · ${r.doc_date || ''} ${r.doc_no || ''}`;
          refreshDnLinesTotal();
          toast('已选用历史价 ' + money(r.price));
        }
        mask.style.display = 'none';
      };
    });
  }

  async function submitNewDoc(doConfirm, continueNext, printAfter) {
    const dtype = $('dnTypeLab').dataset.type;
    const editId = Number($('dnTypeLab').dataset.editId || 0) || 0;
    const partner = $('dnPartner').value.trim() || '未命名往来';
    const warehouse = $('dnWh').value.trim() || '默认仓';
    const warehouse_to = ($('dnWhTo').value || '').trim();
    const legal_entity_id = ($('dnLegalEntity') && $('dnLegalEntity').value) || 'le_zezong';
    const logistics_name = ($('dnLogistics') && $('dnLogistics').value.trim()) || '';
    const waybill_no = ($('dnWaybill') && $('dnWaybill').value.trim()) || '';
    const salesperson = ($('dnSalesman') && $('dnSalesman').value.trim()) || '';
    const discount_amt = Math.max(0, Number(($('dnDiscount') && $('dnDiscount').value) || 0));
    const due_date = ($('dnDueDate') && $('dnDueDate').value) || '';
    const settle_account = ($('dnSettleAccount') && $('dnSettleAccount').value.trim()) || '';
    const doc_date = ($('dnDocDate') && $('dnDocDate').value) || '';
    const allocEl = document.querySelector('input[name="dnDiscountAlloc"]:checked');
    const discount_alloc = (allocEl && allocEl.value) || 'none';
    const shipReceiver = ($('dnReceiver') && $('dnReceiver').value.trim()) || '';
    const shipPhone = ($('dnReceiverPhone') && $('dnReceiverPhone').value.trim()) || '';
    const shipAddr = ($('dnReceiverAddr') && $('dnReceiverAddr').value.trim()) || '';
    const codPartner = ($('dnCodPartner') && $('dnCodPartner').value.trim()) || '';
    const codAmt = Math.max(0, Number(($('dnCodAmt') && $('dnCodAmt').value) || 0));
    const codFee = Math.max(0, Number(($('dnCodFee') && $('dnCodFee').value) || 0));
    const paid_amt = Math.max(0, Number(($('dnPaidAmt') && $('dnPaidAmt').value) || 0));
    const pay_date = ($('dnPayDate') && $('dnPayDate').value) || '';
    const fee_total = Math.max(0, Number(($('dnFeeTotal') && $('dnFeeTotal').value) || 0));
    const delivery_date = ($('dnDeliveryDate') && $('dnDeliveryDate').value) || '';
    let note = $('dnNote').value.trim();
    if (docsTag && docsType === dtype && !note.includes(docsTag)) {
      note = (docsTag + (note ? (' ' + note) : '')).trim();
    }
    let body;
    if (dtype === 'receipt' || dtype === 'payment' || dtype === 'other_expense'
        || dtype === 'other_income' || dtype === 'voucher' || dtype === 'transfer' || dtype === 'acct_adjust') {
      const price = Number(($('dnLines').querySelector('.dn-price') || {}).value || 0);
      if (dtype === 'acct_adjust') {
        if (!price) { alert('请填写调整金额（正数入账/负数出账，写在单价栏）'); return; }
      } else if (price <= 0) {
        alert('请填写金额（单价栏）'); return;
      }
      body = { type: dtype, partner, amount: price, note, legal_entity_id, logistics_name, waybill_no, salesperson, discount_amt, due_date, settle_account, doc_date, discount_alloc, paid_amt, pay_date, fee_total, delivery_date };
    } else {
      const lines = [];
      $('dnLines').querySelectorAll('tbody tr').forEach((tr) => {
        const sku = tr.querySelector('.dn-sku').value.trim();
        const name = tr.querySelector('.dn-name').value.trim() || sku;
        const qty = Number(tr.querySelector('.dn-qty').value || 0);
        const price = Number(tr.querySelector('.dn-price').value || 0);
        let discount = Number((tr.querySelector('.dn-disc') || {}).value);
        if (!(discount >= 0)) discount = 1;
        if (discount > 1 && discount <= 100) discount = discount / 100;
        const dpInput = tr.querySelector('.dn-dprice');
        let discount_price = dpInput && dpInput.tagName === 'INPUT'
          ? Math.round(Number(dpInput.value || 0) * 100) / 100
          : Math.round(price * discount * 100) / 100;
        const unitEl = tr.querySelector('.dn-unit');
        const unit = unitEl ? (unitEl.value || 'PCS') : 'PCS';
        const bookEl = tr.querySelector('.dn-book');
        const book_qty = bookEl ? Number(bookEl.value || 0) : 0;
        const whEl = tr.querySelector('.dn-wh');
        const lineWh = whEl ? (whEl.value || warehouse) : warehouse;
        const noteEl = tr.querySelector('.dn-note');
        const lineNote = noteEl ? (noteEl.value || '').trim() : '';
        const giftEl = tr.querySelector('.dn-gift');
        const is_gift = !!(giftEl && giftEl.checked) ? 1 : 0;
        const amtInput = tr.querySelector('.dn-amt');
        let amount = is_gift ? 0 : (
          amtInput && amtInput.tagName === 'INPUT'
            ? Math.round(Number(amtInput.value || 0) * 100) / 100
            : (qty > 0 ? qty * discount_price : 0)
        );
        if (!is_gift && qty > 0 && amtInput && amtInput.tagName === 'INPUT') {
          // 以界面金额为准，反推折后单价，保证合同数字一致
          discount_price = Math.round((amount / qty) * 100) / 100;
        }
        if (!name || qty <= 0) return;
        lines.push({ sku: sku || name, product_name: name, qty, price, discount, discount_price, amount, unit, book_qty, warehouse: lineWh, note: lineNote, is_gift });
      });
      if (!lines.length) { alert('请至少一行有效明细'); return; }
      // 基础设置：存草稿时金额为 0 提示
      await ensureOsRuntime();
      const zMode = osPath('basic.general.allow_zero_amount', 'allow_prompt');
      const zAt = osPath('basic.general.zero_amount_prompt_at', ['post']) || [];
      const zeroN = lines.filter((ln) => !ln.is_gift && Math.abs(Number(ln.amount || 0)) < 1e-9).length;
      if (zeroN && zAt.includes('draft')) {
        if (zMode === 'deny') { alert('基础设置禁止单据商品金额为 0'); return; }
        if (zMode === 'allow_prompt' && !confirm(`有 ${zeroN} 行金额为 0，确认仍保存草稿？`)) return;
      }
      // 低于成本：前端软提示（过账时后端再闸）
      if (!doConfirm) {
        /* draft only checks above */
      } else {
        const bcMode = osPath('basic.psi.allow_below_cost', 'allow_prompt');
        // 成本在档案侧；此处仅作粗提示，精确闸门在 confirm
        if (bcMode === 'deny' || bcMode === 'allow_prompt') {
          /* confirmDocWithOsGates 会处理 */
        }
      }
      body = { type: dtype, partner, warehouse, note, lines, legal_entity_id, logistics_name, waybill_no, salesperson, discount_amt, due_date, settle_account, doc_date, discount_alloc, paid_amt, pay_date, fee_total, delivery_date };
      if (dtype === 'stock_transfer') body.warehouse_to = warehouse_to || '默认仓';
    }
    let j;
    if (editId) {
      body.id = editId;
      j = await api('/api/erp/docs/update', { method: 'POST', body: JSON.stringify(body) });
    } else {
      j = await api('/api/erp/docs', { method: 'POST', body: JSON.stringify(body) });
    }
    if (!j.ok) { alert(j.error || '保存失败'); return; }
    let doc = j.doc;
    $('dnTypeLab').dataset.editId = '';
    // SAL-026/029：开单收货 + 代收写入物流区
    if (doc && doc.id && (shipReceiver || shipPhone || shipAddr || codPartner || codAmt > 0 || codFee > 0)) {
      try {
        const shipRes = await api('/api/erp/docs/shipping', {
          method: 'POST',
          body: JSON.stringify({
            id: doc.id,
            logistics_name,
            waybill_no,
            shipping: {
              receiver: shipReceiver,
              receiver_phone: shipPhone,
              receiver_address: shipAddr,
              cod_partner: codPartner,
              cod_amt: codAmt,
              cod_fee: codFee,
            },
          }),
        });
        if (shipRes && shipRes.ok && shipRes.doc) doc = shipRes.doc;
      } catch (_) { /* 单据已存，收货/代收失败不挡主流程 */ }
    }
    if (doc && doc.id && _dnPendingFiles.length) {
      try {
        for (const item of _dnPendingFiles) {
          await uploadDocAttaches(doc.id, [item.file], item.kind || 'other');
        }
        _dnPendingFiles = [];
        refreshDnAttachHint();
        const refreshed = await api('/api/erp/docs/' + doc.id);
        if (refreshed.ok) doc = refreshed.doc;
      } catch (e) {
        alert('单据已存，但附件上传失败：' + (e.message || e));
      }
    }
    if (doConfirm && doc && doc.id) {
      const c = await confirmDocWithOsGates(doc.id);
      if (!c.ok) { alert('草稿已存 ' + doc.doc_no + '，但过账失败：' + (c.error || '')); openDocDetail(doc.id); return; }
      doc = c.doc;
      toast('已过账 ' + doc.doc_no);
    } else {
      toast((editId ? '已改单 ' : '草稿已存 ') + doc.doc_no);
    }
    refreshHome();
    if (printAfter && doc && doc.id) {
      await openDocDetail(doc.id);
      setTimeout(() => {
        try { window.print(); } catch (_) { toast('请用浏览器菜单打印当前详情', 'err'); }
      }, 400);
      return;
    }
    if (continueNext) {
      await openNewDoc(dtype);
      toast('已开下一张空白单，可继续录');
      return;
    }
    openDocDetail(doc.id);
  }

  async function openDocEdit(d) {
    if (!d || d.status !== 'draft') { alert('只有草稿可以改单'); return; }
    const dtype = d.doc_type || '';
    if (!canWriteDocType(dtype)) { alert('您的岗位无权改此单'); return; }
    await openNewDoc(dtype);
    $('dnTypeLab').dataset.editId = String(d.id);
    $('docNewTitle').textContent = '改单 · ' + (d.doc_no || '');
    if ($('btnDnSave')) $('btnDnSave').textContent = '保存改单';
    $('dnPartner').value = d.partner_name || '';
    if ($('dnSalesman')) $('dnSalesman').value = d.salesperson || d.salesman || d.created_by || '';
    if ($('dnDiscount')) $('dnDiscount').value = String(Number(d.discount_amt || 0));
    const alloc = String(d.discount_alloc || 'none').toLowerCase() === 'to_product' ? 'to_product' : 'none';
    document.querySelectorAll('input[name="dnDiscountAlloc"]').forEach((el) => {
      el.checked = el.value === alloc;
    });
    if ($('dnDueDate')) $('dnDueDate').value = String(d.due_date || d.pay_due_date || '').slice(0, 10);
    if ($('dnDeliveryDate')) $('dnDeliveryDate').value = String(d.delivery_date || '').slice(0, 10);
    if ($('dnSettleAccount')) $('dnSettleAccount').value = d.settle_account || d.account || '';
    if ($('dnDocDate')) $('dnDocDate').value = String(d.doc_date || '').slice(0, 10);
    const ship = d.shipping || {};
    if ($('dnReceiver')) $('dnReceiver').value = ship.receiver || '';
    if ($('dnReceiverPhone')) $('dnReceiverPhone').value = ship.receiver_phone || '';
    if ($('dnReceiverAddr')) $('dnReceiverAddr').value = ship.receiver_address || '';
    if ($('dnCodPartner')) $('dnCodPartner').value = ship.cod_partner || '';
    if ($('dnCodAmt')) $('dnCodAmt').value = String(Number(ship.cod_amt || 0));
    if ($('dnCodFee')) $('dnCodFee').value = String(Number(ship.cod_fee || 0));
    if ($('dnPaidAmt')) $('dnPaidAmt').value = String(Number(d.paid_amt || d.deposit_amt || 0));
    if ($('dnPayDate')) $('dnPayDate').value = String(d.pay_date || '').slice(0, 10);
    if ($('dnFeeTotal')) $('dnFeeTotal').value = String(Number(d.fee_total || 0));
    await refreshDnBalanceHint().catch(() => {});
    applyPartnerOpenHint().catch(() => {});
    $('dnNote').value = (d.remark || '').replace(/\n\[改单 by[^\]]*\]/g, '').trim();
    if ($('dnLogistics')) $('dnLogistics').value = d.logistics_name || '';
    if ($('dnWaybill')) $('dnWaybill').value = d.waybill_no || '';
    _dnPendingFiles = [];
    ['dnAttachContract','dnAttachPayment','dnAttachInvoice'].forEach((fid) => { if ($(fid)) $(fid).value = ''; });
    refreshDnAttachHint();
    loadDnLogisticsList().catch(() => {});
    loadDnSettleList().catch(() => {});
    await loadDnWarehouses(d.warehouse || '默认仓', d.warehouse_to || '');
    $('dnLines').querySelector('tbody').innerHTML = '';
    const lines = d.lines || [];
    if (!lines.length) {
      dnAddLine({ qty: 1, price: 0, warehouse: d.warehouse || '默认仓' });
    } else {
      lines.forEach((ln) => dnAddLine({
        sku: ln.sku,
        name: ln.product_name || ln.name,
        qty: ln.qty,
        price: ln.price,
        discount: ln.discount != null ? ln.discount : 1,
        discount_price: ln.discount_price,
        unit: ln.unit,
        book_qty: ln.book_qty,
        warehouse: ln.warehouse || d.warehouse || '默认仓',
        note: ln.note || '',
        is_gift: !!(ln.is_gift || ln.gift),
      }));
    }
    refreshDnLinesTotal();
    ensureTab('docNew', '改单');
    showTab('docNew');
  }

  // —— 智管网页嫁接（与手机 App 共用 API）——
  let webSealFile = null;
  let webSealId = '';
  let webTodoSeg = 'pending';
  let webTodoFeed = null;

  function smartKpiHtml(kpis) {
    return `<div class="smart-kpi">${(kpis || []).map((k) =>
      `<div class="smart-kpi-card"><div class="l">${k.label || ''}</div><div class="v">${k.value ?? '—'}</div></div>`
    ).join('')}</div>`;
  }

  function fileToB64(file) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => {
        const s = String(fr.result || '');
        const i = s.indexOf(',');
        resolve({ name: file.name, data_b64: i >= 0 ? s.slice(i + 1) : s, mime: file.type || '' });
      };
      fr.onerror = reject;
      fr.readAsDataURL(file);
    });
  }

  async function renderSmartQuote(body, title, nav) {
    const HIST_KEY = 'zezong_smart_quote_hist_v1';
    const WARN_KEY = 'zezong_smart_quote_warn_v1';
    let hist = [];
    try { hist = JSON.parse(localStorage.getItem(HIST_KEY) || '[]'); if (!Array.isArray(hist)) hist = []; } catch (_) { hist = []; }
    const state = {
      rows: [], selected: null,
      warnPct: Number(localStorage.getItem(WARN_KEY) || 15) || 15,
      company: '', loading: false, cart: [],
    };

    const moneyTxt = (v) => (v == null || v === '' || Number.isNaN(Number(v)) ? '—' : money(v));
    const pushHist = (q) => {
      const s = String(q || '').trim();
      if (!s) return;
      hist = [s, ...hist.filter((x) => x !== s)].slice(0, 8);
      try { localStorage.setItem(HIST_KEY, JSON.stringify(hist)); } catch (_) {}
    };
    const copyText = async (txt) => {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) await navigator.clipboard.writeText(txt);
        else {
          const ta = document.createElement('textarea');
          ta.value = txt; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove();
        }
        toast('已复制');
      } catch (e) { toast('复制失败', 'err'); }
    };

    const paint = () => {
      const sel = state.selected;
      const warn = sel && sel.margin_warn;
      const flags = (sel && sel.risk_flags) || [];
      body.innerHTML = `<div class="smart-page">
        <div class="smart-hd"><div><h3>${escAttr(title || '智能报价')}</h3>
          <p class="smart-sub">${escAttr(nav.blurb || '搜货号 → 库存·进价·客户最近售价·毛利/加价 · 报价图/文案发微信')}</p></div>
          <button type="button" class="btn-ghost" id="sqSlow" style="min-height:40px">滞销驾驶舱</button></div>
        <div class="card" style="margin-top:8px">
          <div class="toolbar" style="gap:8px;flex-wrap:wrap;align-items:center">
            <input id="sqQ" type="search" list="sqHistList" autocomplete="off" placeholder="货号/品名/条码；多货号用逗号" style="flex:1;min-width:160px;min-height:44px;padding:8px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:16px" />
            <datalist id="sqHistList">${hist.map((h) => `<option value="${escAttr(h)}"></option>`).join('')}</datalist>
            <input id="sqPartner" type="text" placeholder="客户名(可选)" style="width:120px;min-height:44px;padding:8px;border:1px solid #cbd5e1;border-radius:8px" title="带入该客户最近成交价" />
            <input id="sqSell" type="number" step="0.01" inputmode="decimal" placeholder="想卖价" style="width:100px;min-height:44px;padding:8px;border:1px solid #cbd5e1;border-radius:8px" />
            <input id="sqQty" type="number" step="1" inputmode="numeric" placeholder="数量" style="width:80px;min-height:44px;padding:8px;border:1px solid #cbd5e1;border-radius:8px" />
            <input id="sqWarn" type="number" step="0.5" value="${state.warnPct}" style="width:68px;min-height:44px;padding:8px;border:1px solid #cbd5e1;border-radius:8px" title="毛利警戒%" />
            <button type="button" class="btn-red" id="sqGo" style="min-height:44px;min-width:72px">${state.loading ? '…' : '查询'}</button>
          </div>
          <p style="margin:8px 0 0;font-size:12px;color:#64748b">警戒 ${state.warnPct}% · 显示毛利率与加价率 · 零库存/超卖会黄标 · 最近搜索可下拉</p>
        </div>
        <div class="card" style="margin-top:10px">
          <h4 style="margin:0 0 8px">匹配商品 ${state.rows.length ? '(' + state.rows.length + ')' : ''}</h4>
          <div class="table-wrap"><table class="gjp"><thead><tr>
            <th>货号</th><th>品名</th><th>规格</th><th>可用</th><th>进价</th><th>最近售</th><th>建议零售</th><th></th>
          </tr></thead><tbody>${
            state.loading ? '<tr><td colspan="8" class="empty">查询中…</td></tr>'
            : (state.rows || []).length
              ? state.rows.map((r) => `<tr class="${sel && sel.product_id === r.product_id ? 'on' : ''}" data-pid="${r.product_id}">
                  <td>${escAttr(r.sku)}</td>
                  <td>${escAttr(r.name)}${(r.risk_flags || []).length ? ' <span style="color:#b45309;font-size:11px">' + escAttr((r.risk_flags || []).join('/')) + '</span>' : ''}</td>
                  <td>${escAttr(r.spec || r.model || '—')}</td>
                  <td>${r.available_qty}</td>
                  <td>${moneyTxt(r.last_buy_price)}</td>
                  <td>${moneyTxt(r.last_sell_price)}</td>
                  <td>${moneyTxt(r.suggest_retail_price)}</td>
                  <td><button type="button" class="link-red sq-pick" data-pid="${r.product_id}">选</button></td>
                </tr>`).join('')
              : '<tr><td colspan="8" class="empty">输入关键词查询（或点最近搜索）</td></tr>'
          }</tbody></table></div>
          ${hist.length ? `<div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px">${hist.map((h) =>
            `<button type="button" class="btn-ghost sq-hist" data-q="${escAttr(h)}" style="min-height:36px;font-size:12px">${escAttr(h)}</button>`
          ).join('')}</div>` : ''}
        </div>
        ${sel ? `<div class="card" style="margin-top:10px;border:${warn ? '1px solid #fecaca' : '1px solid #e2e8f0'};background:${warn ? '#fff1f2' : '#fff'}">
          <div class="kpi-bar" style="flex-wrap:wrap;gap:8px">
            <h3 style="margin:0;flex:1">${escAttr(sel.sku)} · ${escAttr(sel.name)}</h3>
            <button type="button" class="btn-ghost" id="sqCopy" style="min-height:44px">复制话术</button>
            <button type="button" class="btn-ghost" id="sqAddCart" style="min-height:44px">加入报价篮</button>
            <button type="button" class="btn-red" id="sqImg" style="min-height:44px">生成报价图</button>
            <button type="button" class="btn-ghost" id="sqOpenSo" style="min-height:44px">去开销售单</button>
          </div>
          ${flags.length ? `<p style="margin:8px 0 0;color:#b45309;font-weight:600">风险：${escAttr(flags.join(' · '))}</p>` : ''}
          <div class="kpi-row" style="grid-template-columns:repeat(auto-fit,minmax(110px,1fr));margin-top:10px">
            <div class="kpi"><div class="lab">可用/实际</div><div class="val">${sel.available_qty}</div><div class="sub">占用 ${sel.reserved_qty} · 资金 ${moneyTxt(sel.stock_value)}</div></div>
            <div class="kpi"><div class="lab">最近进价</div><div class="val">${moneyTxt(sel.last_buy_price)}</div><div class="sub">${escAttr((sel.last_buy_date || '') + ' ' + (sel.last_buy_partner || ''))}</div></div>
            <div class="kpi"><div class="lab">最近售价</div><div class="val">${moneyTxt(sel.last_sell_price)}</div><div class="sub">${sel.last_sell_customer_scoped ? '该客户' : '全库'} ${escAttr(sel.last_sell_date || '')}</div></div>
            <div class="kpi"><div class="lab">历史低/均/高</div><div class="val" style="font-size:14px">${moneyTxt(sel.hist_min_sell_price)} / ${moneyTxt(sel.hist_avg_sell_price)} / ${moneyTxt(sel.hist_max_sell_price)}</div><div class="sub">成交 ${sel.sell_trade_count || 0} · 未销 ${sel.never_sold ? '从未' : (sel.days_unsold != null ? sel.days_unsold + '天' : '—')}</div></div>
            <div class="kpi ${warn ? 'red' : 'green'}"><div class="lab">毛利 / 加价</div><div class="val" style="${warn ? 'color:#dc2626;font-size:16px' : 'font-size:16px'}">${sel.margin_pct != null ? sel.margin_pct + '%' : '—'} / ${sel.markup_pct != null ? sel.markup_pct + '%' : '—'}</div>
              <div class="sub">${escAttr(sel.cost_source || '—')} ${moneyTxt(sel.cost_basis)} · 报价 ${moneyTxt(sel.quote_price)}${sel.line_amount != null ? ' · 行额 ' + moneyTxt(sel.line_amount) : ''}</div></div>
          </div>
          ${(sel.warehouses || []).length ? `<p style="margin:10px 0 0;font-size:12px;color:#475569">分仓：${escAttr((sel.warehouses || []).map((w) => w.warehouse + ' ' + w.qty).join(' · '))}</p>` : ''}
          ${warn ? `<p style="margin:10px 0 0;color:#b91c1c;font-weight:600">⚠ 毛利率低于 ${sel.margin_warn_pct}% 警戒线，确认后再发给客户。</p>` : ''}
          <canvas id="sqCanvas" width="720" height="520" style="display:none"></canvas>
          <div id="sqPreview" style="margin-top:12px"></div>
        </div>` : ''}
        ${state.cart.length ? `<div class="card" style="margin-top:10px">
          <div class="kpi-bar"><h4 style="margin:0">报价篮 ${state.cart.length} 行</h4>
            <button type="button" class="btn-ghost" id="sqCartImg" style="min-height:40px">生成多品报价图</button>
            <button type="button" class="btn-ghost" id="sqCartClear" style="min-height:40px">清空</button></div>
          <ul style="margin:8px 0 0;padding-left:18px;font-size:13px">${state.cart.map((c) =>
            `<li>${escAttr(c.sku)} ${escAttr(c.name)} × ${c.qty || 1} @ ${moneyTxt(c.quote_price)}</li>`).join('')}</ul>
        </div>` : ''}
      </div>`;

      const run = async (opts) => {
        opts = opts || {};
        const q = (opts.q != null ? opts.q : (($('sqQ') && $('sqQ').value) || '')).trim();
        const sell = (($('sqSell') && $('sqSell').value) || '').trim();
        const qty = (($('sqQty') && $('sqQty').value) || '').trim();
        const partner = (($('sqPartner') && $('sqPartner').value) || '').trim();
        const warnPct = Number(($('sqWarn') && $('sqWarn').value) || 15);
        state.warnPct = Number.isFinite(warnPct) ? warnPct : 15;
        try { localStorage.setItem(WARN_KEY, String(state.warnPct)); } catch (_) {}
        if (!q && !(state.selected && state.selected.product_id)) {
          toast('请输入货号或品名', 'err');
          return;
        }
        state.loading = true; paint();
        if ($('sqQ')) $('sqQ').value = q;
        if ($('sqSell')) $('sqSell').value = sell;
        if ($('sqQty')) $('sqQty').value = qty;
        if ($('sqPartner')) $('sqPartner').value = partner;
        if ($('sqWarn')) $('sqWarn').value = String(state.warnPct);
        try {
          let url = '/api/erp/smart-quote?margin_warn_pct=' + encodeURIComponent(state.warnPct);
          if (opts.keepSelected && state.selected && !q) url += '&product_id=' + state.selected.product_id;
          else url += '&q=' + encodeURIComponent(q);
          if (sell) url += '&sell_price=' + encodeURIComponent(sell);
          if (qty) url += '&qty=' + encodeURIComponent(qty);
          if (partner) url += '&partner=' + encodeURIComponent(partner);
          const j = await api(url);
          if (!j || !j.ok) { toast((j && j.error) || '查询失败', 'err'); state.loading = false; paint(); return; }
          state.rows = j.rows || [];
          state.company = j.company || state.company || '';
          pushHist(q);
          if (state.selected) {
            const hit = state.rows.find((r) => r.product_id === state.selected.product_id);
            state.selected = hit || state.rows[0] || null;
          } else if (state.rows.length === 1) {
            state.selected = state.rows[0];
          }
          state.loading = false;
          paint();
          if ($('sqQ')) $('sqQ').value = q;
          if ($('sqSell')) $('sqSell').value = sell;
          if ($('sqQty')) $('sqQty').value = qty;
          if ($('sqPartner')) $('sqPartner').value = partner;
          if ($('sqWarn')) $('sqWarn').value = String(state.warnPct);
        } catch (e) {
          state.loading = false;
          paint();
          toast((e && e.message) || '查询失败', 'err');
        }
      };

      const drawQuote = (items, single) => {
        const list = items && items.length ? items : (single ? [single] : []);
        if (!list.length) return;
        const c = $('sqCanvas');
        if (!c || !c.getContext) { toast('当前环境不支持画布', 'err'); return; }
        const ctx = c.getContext('2d');
        const rowH = 36;
        const H = Math.max(420, 140 + list.length * rowH + 80);
        c.height = H;
        const W = c.width;
        ctx.fillStyle = '#0f172a';
        ctx.fillRect(0, 0, W, H);
        const g = ctx.createLinearGradient(0, 0, W, 0);
        g.addColorStop(0, '#0f766e'); g.addColorStop(1, '#115e59');
        ctx.fillStyle = g; ctx.fillRect(0, 0, W, 92);
        ctx.fillStyle = '#fff';
        ctx.font = 'bold 26px "PingFang SC","Microsoft YaHei",sans-serif';
        ctx.fillText((state.company || appBrand()) + ' · 报价单', 28, 42);
        ctx.font = '13px "PingFang SC","Microsoft YaHei",sans-serif';
        ctx.fillStyle = 'rgba(255,255,255,.88)';
        ctx.fillText(new Date().toLocaleString('zh-CN') + ' · 有效期以确认订单为准', 28, 70);
        ctx.fillStyle = '#f8fafc';
        ctx.fillRect(16, 108, W - 32, H - 140);
        ctx.fillStyle = '#64748b';
        ctx.font = '12px "PingFang SC","Microsoft YaHei",sans-serif';
        ['货号', '品名', '数量', '单价', '金额'].forEach((h, i) => {
          const xs = [28, 140, 420, 500, 600];
          ctx.fillText(h, xs[i], 132);
        });
        list.forEach((r, idx) => {
          const y = 168 + idx * rowH;
          const qn = Number(r.qty || 1);
          const up = Number(r.quote_price || 0);
          const amt = r.line_amount != null ? r.line_amount : (up * qn);
          ctx.fillStyle = '#0f172a';
          ctx.font = 'bold 14px ui-monospace,Menlo,monospace';
          ctx.fillText(String(r.sku || '—').slice(0, 14), 28, y);
          ctx.font = '14px "PingFang SC","Microsoft YaHei",sans-serif';
          ctx.fillText(String(r.name || '—').slice(0, 16), 140, y);
          ctx.fillText(String(qn), 420, y);
          ctx.fillText(up ? String(up) : '—', 500, y);
          ctx.fillText(amt ? String(amt) : '—', 600, y);
        });
        ctx.fillStyle = '#94a3b8';
        ctx.font = '12px "PingFang SC","Microsoft YaHei",sans-serif';
        ctx.fillText('不含成本信息 · 长按发微信 · 泽众工厂直联', 28, H - 24);
        const url = c.toDataURL('image/png');
        const prev = $('sqPreview');
        if (prev) {
          prev.innerHTML = `<img alt="报价单" src="${url}" style="max-width:100%;border-radius:12px;border:1px solid #e2e8f0"/>
            <p style="font-size:12px;color:#64748b;margin:8px 0 0">手机长按保存/转发；电脑可下载。</p>
            <a class="btn-ghost" download="quote-${Date.now()}.png" href="${url}" style="display:inline-flex;min-height:40px;align-items:center;margin-top:8px">下载 PNG</a>`;
        }
        toast('报价单已生成');
      };

      if ($('sqGo')) $('sqGo').onclick = () => { run().catch(() => {}); };
      if ($('sqSlow')) $('sqSlow').onclick = () => openSmartModule({ module: 'smart_slow', title: '滞销驾驶舱', id: 'smart_slow' });
      if ($('sqQ')) {
        $('sqQ').onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); run().catch(() => {}); } };
        let t = null;
        $('sqQ').oninput = () => {
          clearTimeout(t);
          t = setTimeout(() => {
            const v = ($('sqQ').value || '').trim();
            if (v.length >= 2) run({ q: v }).catch(() => {});
          }, 380);
        };
      }
      body.querySelectorAll('.sq-hist').forEach((b) => {
        b.onclick = () => { run({ q: b.getAttribute('data-q') || '' }).catch(() => {}); };
      });
      body.querySelectorAll('.sq-pick').forEach((btn) => {
        btn.onclick = () => {
          const pid = Number(btn.getAttribute('data-pid'));
          state.selected = state.rows.find((r) => r.product_id === pid) || null;
          paint();
          if ($('sqQ') && state.selected) $('sqQ').value = state.selected.sku || '';
        };
      });
      ['sqSell', 'sqQty', 'sqPartner', 'sqWarn'].forEach((id) => {
        if ($(id)) $(id).onchange = () => { run({ keepSelected: true }).catch(() => {}); };
      });
      if ($('sqImg') && state.selected) $('sqImg').onclick = () => drawQuote(null, state.selected);
      if ($('sqCartImg')) $('sqCartImg').onclick = () => drawQuote(state.cart, null);
      if ($('sqCartClear')) $('sqCartClear').onclick = () => { state.cart = []; paint(); };
      if ($('sqAddCart') && state.selected) {
        $('sqAddCart').onclick = () => {
          const r = { ...state.selected };
          r.qty = Number(($('sqQty') && $('sqQty').value) || r.qty || 1) || 1;
          state.cart = [...state.cart.filter((x) => x.product_id !== r.product_id), r];
          toast('已加入报价篮');
          paint();
        };
      }
      if ($('sqCopy') && state.selected) {
        $('sqCopy').onclick = () => {
          const r = state.selected;
          const txt = `${state.company || '泽众'}报价\n货号：${r.sku}\n品名：${r.name}\n可用库存：${r.available_qty}\n单价：${r.quote_price != null ? r.quote_price : '面议'}${r.qty ? `\n数量：${r.qty}\n金额：${r.line_amount != null ? r.line_amount : ''}` : ''}\n备注：本报价仅供参考，以书面订单为准`;
          copyText(txt);
        };
      }
      if ($('sqOpenSo') && state.selected) {
        $('sqOpenSo').onclick = () => {
          try { sessionStorage.setItem('zezong_quote_prefetch', JSON.stringify({ sku: state.selected.sku, price: state.selected.quote_price, qty: state.selected.qty || 1 })); } catch (_) {}
          openItem({ id: 'outbound', title: '销售单', status: 'live', can_new: true });
        };
      }
    };

    const seed = String((nav && nav.blurb) || '').trim();
    paint();
    if (seed && seed.length < 80 && !/搜货号|库存/.test(seed)) {
      setTimeout(() => {
        if ($('sqQ')) {
          $('sqQ').value = seed;
          const btn = $('sqGo');
          if (btn) btn.click();
        }
      }, 30);
    }
  }

  async function renderSmartSlow(body, title, nav) {
    body.innerHTML = `<div class="smart-page"><div class="smart-hd"><div><h3>${escAttr(title || '滞销驾驶舱')}</h3>
      <p class="smart-sub">90天未销 / 周转偏慢 · 按占用资金排序 · 一键复制清仓文案</p></div>
      <button type="button" class="btn-ghost" id="ssQuote" style="min-height:40px">去智能报价</button></div>
      <div class="card"><div class="empty">加载中…</div></div></div>`;
    if ($('ssQuote')) $('ssQuote').onclick = () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote' });
    try {
      const j = await api('/api/erp/smart-quote/risk?limit=50');
      if (!j || !j.ok) throw new Error((j && j.error) || '加载失败');
      const rows = j.rows || [];
      body.innerHTML = `<div class="smart-page">
        <div class="smart-hd"><div><h3>${escAttr(title || '滞销驾驶舱')}</h3>
          <p class="smart-sub">${escAttr(j.note || '')}</p></div>
          <button type="button" class="btn-ghost" id="ssQuote" style="min-height:40px">去智能报价</button></div>
        <div class="kpi-row" style="grid-template-columns:repeat(2,1fr);gap:8px;margin:8px 0">
          <div class="kpi red"><div class="lab">高风险 SKU</div><div class="val">${j.count || 0}</div></div>
          <div class="kpi orange"><div class="lab">占用资金</div><div class="val">${money(j.total_stock_amt || 0)}</div></div>
        </div>
        <div class="card"><div class="table-wrap"><table class="gjp"><thead><tr>
          <th>货号</th><th>品名</th><th>库存</th><th>占用资金</th><th>未销天</th><th>原因</th><th></th>
        </tr></thead><tbody>${
          rows.length ? rows.map((r) => `<tr>
            <td>${escAttr(r.sku)}</td><td>${escAttr(r.name)}</td>
            <td>${r.stock_qty}</td><td>${money(r.stock_amt)}</td>
            <td>${r.days_unsold != null ? r.days_unsold : '从未'}</td>
            <td>${escAttr(r.risk_reason || '')}</td>
            <td style="white-space:nowrap">
              <button type="button" class="link-red ss-copy" data-txt="${escAttr(r.promo_seed || '')}">文案</button>
              <button type="button" class="link-red ss-quote" data-sku="${escAttr(r.sku)}">报价</button>
            </td>
          </tr>`).join('') : '<tr><td colspan="7" class="empty">暂无高风险滞销</td></tr>'
        }</tbody></table></div></div>
      </div>`;
      if ($('ssQuote')) $('ssQuote').onclick = () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote' });
      body.querySelectorAll('.ss-copy').forEach((b) => {
        b.onclick = async () => {
          const txt = b.getAttribute('data-txt') || '';
          try {
            if (navigator.clipboard) await navigator.clipboard.writeText(txt);
            toast('清仓文案已复制');
          } catch (_) { toast('复制失败', 'err'); }
        };
      });
      body.querySelectorAll('.ss-quote').forEach((b) => {
        b.onclick = () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote', blurb: b.getAttribute('data-sku') || '' });
      });
    } catch (e) {
      body.innerHTML = `<div class="card empty">${(e && e.message) || '加载失败'}</div>`;
    }
  }

  async function renderBizIntel(body, title, nav) {
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd"><div>
        <h3>${title || '商业调查'}</h3>
        <p class="smart-sub">合作前摸底公司官网与域名公开面；也可自查自家暴露。不做查人开盒。</p>
      </div></div>
      <div class="card" style="margin-top:10px">
        <label style="display:block;margin:0 0 6px;font-size:13px;color:#64748b">公司名称</label>
        <input id="biCompany" type="text" placeholder="如：深圳市某某电子有限公司" style="width:100%;padding:10px;border:1px solid var(--gjp-line);border-radius:8px;margin-bottom:10px"/>
        <label style="display:block;margin:0 0 6px;font-size:13px;color:#64748b">官网域名</label>
        <input id="biDomain" type="text" placeholder="如：example.com（可只填域名）" style="width:100%;padding:10px;border:1px solid var(--gjp-line);border-radius:8px"/>
        <label style="display:flex;align-items:center;gap:8px;margin:12px 0;font-size:14px">
          <input id="biSelf" type="checkbox"/> 自查模式（自家域名暴露检查提示）
        </label>
        <div class="smart-actions" style="flex-wrap:wrap">
          <button type="button" class="btn-red" id="biRun">开始调查</button>
          <button type="button" class="btn-ghost" id="biHist">历史报告</button>
        </div>
        <p style="margin-top:12px;font-size:12px;color:#94a3b8;line-height:1.5">仅解析公开 DNS / 打开官网首页标题，不扫他人端口、不查个人社交账号。</p>
      </div>
      <div id="biOut" style="margin-top:12px"></div>
    </div>`;

    const out = $('biOut');
    const paint = (j) => {
      if (!j || !j.ok) {
        out.innerHTML = `<div class="card empty">${(j && j.error) || '调查失败'}</div>`;
        return;
      }
      const dns = j.dns || {};
      const home = j.homepage || {};
      const subs = j.subdomains_dns || [];
      const risks = j.risks || [];
      const tips = j.tips || [];
      const checks = j.checklist || [];
      out.innerHTML = `<div class="card">
        <h4>${j.domain || (j.input && j.input.company) || '调查结果'}</h4>
        <p class="smart-hint">${j.disclaimer || ''}</p>
        ${risks.length ? `<div style="margin:10px 0;padding:10px;background:#fef2f2;border-radius:8px;color:#b91c1c"><b>风险提示</b><ul class="smart-bullets">${risks.map((x)=>`<li>${x}</li>`).join('')}</ul></div>` : ''}
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:12px 0">
          <div class="card" style="padding:10px"><div style="font-size:12px;color:#64748b">解析 IP</div><div style="font-weight:600;word-break:break-all">${(dns.a||[]).join(', ') || '—'}</div></div>
          <div class="card" style="padding:10px"><div style="font-size:12px;color:#64748b">官网状态</div><div style="font-weight:600">${home.ok ? (home.status || 'OK') : '不可达'}</div></div>
          <div class="card" style="padding:10px"><div style="font-size:12px;color:#64748b">子域命中</div><div style="font-weight:600">${subs.length}</div></div>
        </div>
        <p><b>官网标题</b> ${home.title || '—'}</p>
        <p><b>访问地址</b> ${home.url || '—'}</p>
        <p><b>Server</b> ${home.server || '—'} ${home.powered_by ? '· ' + home.powered_by : ''}</p>
        <p><b>MX</b> ${(dns.mx||[]).join(', ') || '—'}</p>
        ${subs.length ? `<h4 style="margin-top:14px">常见子域（仅 DNS）</h4><ul class="smart-bullets">${subs.map((s)=>`<li>${s.host} → ${(s.ips||[]).join(', ')}</li>`).join('')}</ul>` : ''}
        ${tips.length ? `<h4 style="margin-top:14px">建议</h4><ul class="smart-bullets">${tips.map((x)=>`<li>${x}</li>`).join('')}</ul>` : ''}
        <h4 style="margin-top:14px">尽调清单</h4>
        <ul class="smart-bullets">${checks.map((c)=>`<li>${c.label}</li>`).join('')}</ul>
        <p style="font-size:12px;color:#94a3b8;margin-top:10px">耗时 ${j.elapsed_ms || 0} ms · ${j.at || ''}</p>
      </div>`;
    };

    $('biRun').onclick = async () => {
      out.innerHTML = `<div class="card"><div class="empty">调查中…</div></div>`;
      try {
        const j = await api('/api/bizintel/investigate', {
          method: 'POST',
          body: JSON.stringify({
            company: ($('biCompany') && $('biCompany').value) || '',
            domain: ($('biDomain') && $('biDomain').value) || '',
            self_check: !!( $('biSelf') && $('biSelf').checked ),
            save: true,
          }),
        });
        paint(j);
      } catch (e) {
        out.innerHTML = `<div class="card empty">${e.message || '失败'}</div>`;
      }
    };

    $('biHist').onclick = async () => {
      out.innerHTML = `<div class="card"><div class="empty">加载历史…</div></div>`;
      try {
        const j = await api('/api/bizintel/reports');
        const rows = (j && j.rows) || [];
        if (!rows.length) {
          out.innerHTML = `<div class="card empty">暂无历史报告</div>`;
          return;
        }
        out.innerHTML = `<div class="card"><h4>历史报告</h4>
          ${rows.map((r) => `<button type="button" class="btn-ghost bi-hist-row" data-id="${r.id}" style="display:block;width:100%;text-align:left;margin:6px 0">
            <b>${r.company || r.domain || r.id}</b>
            <span style="color:#64748b;font-size:12px"> · ${r.at || ''} · 风险 ${(r.risks||[]).length}</span>
          </button>`).join('')}
        </div>`;
        out.querySelectorAll('.bi-hist-row').forEach((b) => {
          b.onclick = async () => {
            const d = await api('/api/bizintel/reports?id=' + encodeURIComponent(b.dataset.id));
            if (d && d.ok && d.row && d.row.report) paint(d.row.report);
            else out.innerHTML = `<div class="card empty">${(d && d.error) || '打不开'}</div>`;
          };
        });
      } catch (e) {
        out.innerHTML = `<div class="card empty">${e.message || '失败'}</div>`;
      }
    };
  }

  async function openSmartModule(nav) {
    const mod = nav.module || '';
    const title = nav.title || mod;
    // 统一盖章页签 key，避免旧占位页 soon:contract_seal_new 残留
    const key = mod === 'seal'
      ? 'soon:smart_seal'
      : ('soon:smart_' + (mod || nav.id || 'mod'));
    // 页签切回且已是本模块内容：勿重置为「加载中」（防与 openItem 竞态）
    if (nav.restoreOnly && activeTab === key && $('soonBody') && !/加载中/.test(($('soonBody').innerText || ''))) {
      document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'soon'));
      renderTabs();
      return;
    }
    const seq = ++_soonLoadSeq;
    tabCtx[key] = { title, html: '', smartMod: mod };
    ensureTab(key, title);
    activeTab = key;
    document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.key === 'soon'));
    renderTabs();
    const body = $('soonBody');
    body.dataset.loadSeq = String(seq);
    body.innerHTML = `<div class="card"><h3>${title}</h3><div class="empty">加载中…</div></div>`;
    try {
      if (mod === 'seal') { await renderSmartSeal(body, title); return; }
      if (mod === 'todo') { await renderSmartTodo(body, title); return; }
      if (mod === 'report') { await renderSmartReport(body, title); return; }
      if (mod === 'payroll') { await renderSmartPayroll(body, title, seq); return; }
      if (mod === 'sales') { await renderSmartSales(body, title, seq); return; }
      if (mod === 'cash') { await renderSmartCash(body, title, seq); return; }
      if (mod === 'command') { await renderSmartCommand(body, title, nav); return; }
      if (mod === 'advisor') { await renderSmartAdvisor(body, title, nav, seq); return; }
      if (mod === 'wish_pool') { await renderWishPool(body, title, nav, seq); return; }
      if (mod === 'ai_order') { await renderSmartAiOrder(body, title, nav); return; }
      if (mod === 'smart_quote') { await renderSmartQuote(body, title, nav); return; }
      if (mod === 'smart_slow') { await renderSmartSlow(body, title, nav); return; }
      if (mod === 'ai_sales') { await renderSmartAiSales(body, title, seq); return; }
      if (mod === 'onboard') { await renderOnboardingGuide(body, title); return; }
      if (mod === 'org') { await renderSmartOrg(body, title, nav); return; }
      if (mod === 'bizintel') { await renderBizIntel(body, title, nav); return; }
      if (body.dataset.loadSeq !== String(seq)) return;
      body.innerHTML = `<div class="card"><h3>${title}</h3><p>${nav.blurb || ''} · 已挂菜单。</p></div>`;
    } catch (e) {
      if (body.dataset.loadSeq !== String(seq)) return;
      body.innerHTML = `<div class="card empty">${title}：${e.message || '加载失败'}</div>`;
    }
  }

  async function renderOnboardingGuide(body, title) {
    let guide = null;
    let stepId = '';
    let taskId = '';

    const goTo = (goto) => {
      if (!goto || typeof goto !== 'object') return;
      const t = goto.type;
      if (t === 'menu' && goto.id) {
        openItem({ id: goto.id, title: goto.title || goto.id, status: 'live' });
        return;
      }
      if (t === 'doc' && goto.doc_type) {
        openItem({ id: goto.doc_type, title: goto.title || goto.doc_type, doc_type: goto.doc_type, status: 'live' });
        return;
      }
      if (t === 'module' && goto.module) {
        openSmartModule({ module: goto.module, title: goto.title || goto.module, id: 'smart_' + goto.module });
        return;
      }
      if (t === 'action' && goto.id === 'absorb') {
        const b = $('btnAbsorb');
        if (b) b.click();
        else runAbsorbGjp();
        return;
      }
      if (t === 'doc_help') {
        alert(
          '业务闭环精髓（必记）：\n\n'
          + '1）建档案：员工/商品/客户/供应商\n'
          + '2）录期初：库存与往来摸清（或吸收管家婆）\n'
          + '3）做业务：销订→仓库出库→财务收款；进货订→仓库入库→付款\n'
          + '4）看报表：库存/销售/对账\n\n'
          + '铁律：销售开单不出库；采购开单不收货；动库存只有仓库。\n'
          + '详文：docs/ERP_CORE_FLOW_AND_ER.md'
        );
      }
    };

    const paint = async () => {
      body.innerHTML = '<div class="card">新手入门加载中…</div>';
      try {
        guide = await api('/api/erp/onboarding');
      } catch (e) {
        body.innerHTML = `<div class="card empty">${e.message || '加载失败'}</div>`;
        return;
      }
      if (!guide || guide.ok === false) {
        body.innerHTML = `<div class="card empty">${(guide && guide.error) || '加载失败'}</div>`;
        return;
      }
      if (!stepId) stepId = guide.current_step || (guide.steps && guide.steps[0] && guide.steps[0].id) || 'archives';
      const step = (guide.steps || []).find((s) => s.id === stepId) || (guide.steps || [])[0];
      if (!step) {
        body.innerHTML = '<div class="card empty">暂无入门步骤</div>';
        return;
      }
      if (!taskId || !(step.tasks || []).some((t) => t.id === taskId)) {
        const firstOpen = (step.tasks || []).find((t) => !t.done);
        taskId = (firstOpen && firstOpen.id) || ((step.tasks || [])[0] && (step.tasks || [])[0].id) || '';
      }
      const task = (step.tasks || []).find((t) => t.id === taskId) || (step.tasks || [])[0];
      const pct = (guide.progress && guide.progress.pct) || 0;
      const stepBar = (guide.steps || []).map((s, i) => {
        const on = s.id === step.id ? ' on' : '';
        const done = s.complete ? ' done' : '';
        return `<button type="button" class="ob-step${on}${done}" data-step="${s.id}">
          <span class="ob-n">${i + 1}</span>
          <span class="ob-t">${s.title}</span>
          <span class="ob-p">${s.done_count}/${s.task_count}</span>
        </button>`;
      }).join('');
      const taskTabs = (step.tasks || []).map((t) =>
        `<button type="button" class="ob-task-tab${t.id === (task && task.id) ? ' on' : ''}${t.done ? ' done' : ''}" data-task="${t.id}">${t.title}${t.done ? ' ✓' : ''}</button>`
      ).join('');
      const counts = guide.counts || {};
      const tip = task
        ? `<div class="ob-why"><strong>为什么要做：</strong>${task.desc || ''}</div>
           <div class="ob-actions">
             <button type="button" class="btn-red" id="obGo">去新增 / 去办理</button>
             <button type="button" class="btn-ghost" id="obMark">${task.done ? '取消完成标记' : '我已完成'}</button>
           </div>
           <p class="ob-meta">${task.auto_done ? '系统已检测到相关数据 ✓' : (task.manual_done ? '你已手动勾选完成' : '完成后点「我已完成」，或做完业务后自动点亮')}</p>`
        : '<p class="empty">本步暂无任务</p>';

      body.innerHTML = `<div class="ob-page">
        <div class="ob-hd">
          <div>
            <h3>${title || '新手入门'}</h3>
            <p class="smart-sub">${guide.thesis || ''}</p>
          </div>
          <div class="ob-pct"><span>${pct}%</span><small>总进度 ${guide.progress.done}/${guide.progress.total}</small></div>
        </div>
        <div class="ob-steps">${stepBar}</div>
        <div class="ob-iron">${(guide.iron_rules || []).map((r) => `<span>${r}</span>`).join('')}</div>
        <div class="card ob-main">
          <div class="ob-step-title">第 ${(guide.steps || []).findIndex((s) => s.id === step.id) + 1} 步 · ${step.title}</div>
          <p class="ob-blurb">${step.blurb || ''}</p>
          <div class="ob-task-tabs">${taskTabs}</div>
          <div class="ob-task-body">
            <h4>${(task && task.title) || ''}</h4>
            ${tip}
          </div>
        </div>
        <div class="card ob-stats">
          <h4>账套现状（自动检测）</h4>
          <div class="ob-stat-grid">
            <div><b>${counts.operators || 0}</b><span>操作员</span></div>
            <div><b>${counts.products || 0}</b><span>商品</span></div>
            <div><b>${counts.customers || 0}</b><span>客户</span></div>
            <div><b>${counts.suppliers || 0}</b><span>供应商</span></div>
            <div><b>${counts.inventory || 0}</b><span>有库存 SKU</span></div>
            <div><b>${counts.so_confirmed || 0}</b><span>已过账销订</span></div>
            <div><b>${counts.outbound_confirmed || 0}</b><span>已过账出库</span></div>
            <div><b>${counts.cash_confirmed || 0}</b><span>收付款单</span></div>
          </div>
        </div>
      </div>`;

      body.querySelectorAll('.ob-step').forEach((b) => {
        b.onclick = () => { stepId = b.dataset.step; taskId = ''; paint(); };
      });
      body.querySelectorAll('.ob-task-tab').forEach((b) => {
        b.onclick = () => { taskId = b.dataset.task; paint(); };
      });
      if ($('obGo') && task) $('obGo').onclick = () => goTo(task.goto);
      if ($('obMark') && task) {
        $('obMark').onclick = async () => {
          try {
            await api('/api/erp/onboarding/mark', {
              method: 'POST',
              body: JSON.stringify({ task_key: task.task_key, done: !task.done }),
            });
            await paint();
            toast(task.done ? '已取消标记' : '已记为完成');
          } catch (e) {
            alert(e.message || '标记失败');
          }
        };
      }
    };
    await paint();
  }

  async function renderSmartSeal(body, title) {
    webSealFile = null;
    webSealId = '';
    let webSealCatalog = [];
    let webMineCatalog = [];
    let webSealPlacements = [];
    let webSealActivePid = '';
    let webSealPageUrl = '';
    let dragState = null;
    let webMarkPending = null;

    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd">
        <div>
          <h3>${title}</h3>
          <p class="smart-sub">对齐苹果版办公盖章：五公司章 · 导入合同预放 · 拍照章/签名自动去底去噪转 PNG（无收费、无水印）</p>
        </div>
      </div>
      <div class="smart-seal-grid">
        <div class="card">
          <h4>内置公司章</h4>
          <p class="smart-hint">点章放到合同上；可「预放全部」后拖到签名处。</p>
          <div class="smart-seal-strip" id="webSealStrip"><div class="empty">加载章库…</div></div>
          <div class="smart-actions" style="margin-top:10px;flex-wrap:wrap">
            <button type="button" class="btn-ghost" id="webSealAddOne">放到合同上</button>
            <button type="button" class="btn-ghost" id="webSealAddAll">预放全部公司章</button>
            <button type="button" class="btn-ghost" id="webSealClear">清空预放</button>
          </div>
          <h4 style="margin-top:16px">我的印章 / 签名</h4>
          <p class="smart-hint">拍照或相册导入 → 自动去纸底/噪点 → 透明 PNG，可盖到合同上。</p>
          <div class="smart-actions" style="flex-wrap:wrap">
            <label class="btn-ghost smart-file-btn">导入印章图<input type="file" id="webMarkSealIn" accept="image/*" hidden/></label>
            <label class="btn-ghost smart-file-btn">导入签名图<input type="file" id="webMarkSigIn" accept="image/*" hidden/></label>
          </div>
          <div class="smart-mark-preview" id="webMarkPreview" style="display:none">
            <div class="smart-mark-before">
              <span>原图</span>
              <img id="webMarkRaw" alt="原图"/>
            </div>
            <div class="smart-mark-after">
              <span>去底后 PNG</span>
              <img id="webMarkClean" alt="处理后"/>
            </div>
            <div class="smart-actions" style="margin-top:8px;width:100%">
              <input id="webMarkName" placeholder="名称（可选）" style="flex:1;min-width:120px;padding:8px 10px;border:1px solid var(--gjp-line);border-radius:6px"/>
              <button type="button" class="btn-red" id="webMarkSave">保存到我的章库</button>
            </div>
          </div>
          <div class="smart-seal-strip" id="webMineStrip" style="margin-top:10px"></div>
          <div class="smart-ok" id="webMarkMsg"></div>
          <div class="smart-err" id="webMarkErr"></div>
        </div>
        <div class="card">
          <h4>导入合同</h4>
          <p class="smart-hint">图片会做扫描增强（提亮、去灰）；PDF 取末页预放，盖章时写入该页。</p>
          <div class="smart-actions">
            <label class="btn-ghost smart-file-btn">导入图片<input type="file" id="webSealImgIn" accept="image/*" hidden/></label>
            <label class="btn-red smart-file-btn">导入 PDF/文档<input type="file" id="webSealDocIn" accept="application/pdf,image/*" hidden/></label>
          </div>
          <div class="smart-file-chip" id="webSealChip">还没选文件</div>
          <label class="smart-size-row">章大小
            <input type="range" id="webSealScale" min="0.1" max="0.42" step="0.01" value="0.18"/>
            <span id="webSealScaleVal">18%</span>
          </label>
          <button type="button" class="btn-red" id="webBtnStamp" style="width:100%;margin-top:12px">一键盖章</button>
          <div class="smart-ok" id="webSealMsg"></div>
          <div class="smart-err" id="webSealErr"></div>
          <a id="webSealDl" class="smart-dl" style="display:none" href="#">下载已盖章文件</a>
        </div>
      </div>
      <div class="card" style="margin-top:12px">
        <div class="kpi-bar">
          <h4 style="margin:0">预放位置</h4>
          <span class="smart-hint" id="webSealPlaceHint">导入合同后，把章拖到签名处</span>
        </div>
        <div class="seal-place-stage" id="webSealStage">
          <div class="seal-place-empty" id="webSealPlaceEmpty">先导入 PDF 或图片合同</div>
          <div class="seal-place-fit" id="webSealFit" style="display:none">
            <img id="webSealPage" class="seal-place-page" alt="合同预览" draggable="false"/>
            <div id="webSealOverlays" class="seal-place-overlays"></div>
          </div>
        </div>
      </div>
      <div class="card" style="margin-top:12px">
        <div class="kpi-bar"><h4 style="margin:0">最近盖章</h4><button type="button" class="link-muted" id="webSealRecentBtn">刷新</button></div>
        <div id="webSealRecent"><div class="empty">加载中…</div></div>
      </div>
    </div>`;

    const sealImgUrl = (id, bust) => {
      const q = 'id=' + encodeURIComponent(id)
        + (token ? ('&token=' + encodeURIComponent(token)) : '')
        + (bust ? ('&t=' + bust) : '');
      return '/api/seal-preview?' + q;
    };
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const activePlacement = () => webSealPlacements.find((p) => p.id === webSealActivePid);

    const syncScaleUi = () => {
      const p = activePlacement();
      const range = $('webSealScale');
      const lab = $('webSealScaleVal');
      if (!range || !lab) return;
      const sc = p ? p.scale : 0.18;
      range.value = String(sc);
      lab.textContent = Math.round(sc * 100) + '%';
    };

    const paintOverlays = () => {
      const box = $('webSealOverlays');
      if (!box) return;
      box.innerHTML = webSealPlacements.map((p) => {
        const on = p.id === webSealActivePid ? ' on' : '';
        return `<div class="seal-place-mark${on}" data-pid="${p.id}" style="left:${p.rel_x * 100}%;top:${p.rel_y * 100}%;width:${p.scale * 100}%">
          <img src="${sealImgUrl(p.seal_id)}" alt="" draggable="false"
            onerror="this.onerror=null;this.src='/api/seal-preview?id=${encodeURIComponent(p.seal_id)}'"/>
          <i class="seal-place-handle" data-resize="${p.id}"></i>
          <button type="button" class="seal-place-x" data-rm="${p.id}" title="去掉">×</button>
        </div>`;
      }).join('');
      box.querySelectorAll('.seal-place-mark').forEach((el) => {
        el.onpointerdown = (ev) => {
          if (ev.target.closest('[data-rm]') || ev.target.closest('[data-resize]')) return;
          webSealActivePid = el.dataset.pid;
          paintOverlays();
          syncScaleUi();
          const fit = $('webSealFit');
          const p = activePlacement();
          if (!fit || !p) return;
          const rect = fit.getBoundingClientRect();
          dragState = {
            mode: 'move',
            pid: p.id,
            startX: ev.clientX,
            startY: ev.clientY,
            ox: p.rel_x,
            oy: p.rel_y,
            ow: rect.width,
            oh: rect.height,
            oscale: p.scale,
          };
          el.setPointerCapture(ev.pointerId);
          ev.preventDefault();
        };
      });
      box.querySelectorAll('[data-resize]').forEach((h) => {
        h.onpointerdown = (ev) => {
          const pid = h.getAttribute('data-resize');
          webSealActivePid = pid;
          const p = activePlacement();
          const fit = $('webSealFit');
          if (!p || !fit) return;
          const rect = fit.getBoundingClientRect();
          dragState = {
            mode: 'resize',
            pid,
            startX: ev.clientX,
            startY: ev.clientY,
            oscale: p.scale,
            short: Math.min(rect.width, rect.height),
          };
          h.setPointerCapture(ev.pointerId);
          paintOverlays();
          syncScaleUi();
          ev.preventDefault();
          ev.stopPropagation();
        };
      });
      box.querySelectorAll('[data-rm]').forEach((btn) => {
        btn.onclick = (ev) => {
          ev.stopPropagation();
          const pid = btn.getAttribute('data-rm');
          webSealPlacements = webSealPlacements.filter((p) => p.id !== pid);
          if (webSealActivePid === pid) webSealActivePid = (webSealPlacements[0] && webSealPlacements[0].id) || '';
          paintOverlays();
          syncScaleUi();
          $('webSealPlaceHint').textContent = webSealPlacements.length
            ? `已预放 ${webSealPlacements.length} 枚章 · 拖动调整位置`
            : '导入合同后，把章拖到签名处';
        };
      });
    };

    const onPointerMove = (ev) => {
      if (!dragState) return;
      const p = webSealPlacements.find((x) => x.id === dragState.pid);
      if (!p) return;
      if (dragState.mode === 'move') {
        const dx = (ev.clientX - dragState.startX) / Math.max(dragState.ow, 1);
        const dy = (ev.clientY - dragState.startY) / Math.max(dragState.oh, 1);
        p.rel_x = clamp(dragState.ox + dx, 0.05, 0.95);
        p.rel_y = clamp(dragState.oy + dy, 0.05, 0.95);
      } else {
        const delta = ((ev.clientX - dragState.startX) + (ev.clientY - dragState.startY)) / 2;
        p.scale = clamp(dragState.oscale + delta / Math.max(dragState.short, 1), 0.1, 0.42);
        syncScaleUi();
      }
      const el = document.querySelector(`.seal-place-mark[data-pid="${p.id}"]`);
      if (el) {
        el.style.left = (p.rel_x * 100) + '%';
        el.style.top = (p.rel_y * 100) + '%';
        el.style.width = (p.scale * 100) + '%';
      }
    };
    const onPointerUp = () => { dragState = null; };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);

    const pickSeal = (id) => {
      webSealId = id;
      document.querySelectorAll('#webSealStrip .smart-seal-item, #webMineStrip .smart-seal-item').forEach((el) => {
        el.classList.toggle('on', el.dataset.id === id);
      });
    };

    const addPlacement = (sealId, relX, relY, scale) => {
      if (!webSealPageUrl) {
        $('webSealErr').textContent = '请先导入合同，才能预放印章';
        return null;
      }
      const pid = 'p_' + sealId + '_' + Date.now() + '_' + Math.floor(Math.random() * 999);
      const item = {
        id: pid,
        seal_id: sealId,
        rel_x: relX != null ? relX : 0.72,
        rel_y: relY != null ? relY : 0.78,
        scale: scale != null ? scale : Number(($('webSealScale') && $('webSealScale').value) || 0.18),
        rotate_deg: -10,
      };
      webSealPlacements.push(item);
      webSealActivePid = pid;
      paintOverlays();
      syncScaleUi();
      $('webSealErr').textContent = '';
      $('webSealPlaceHint').textContent = `已预放 ${webSealPlacements.length} 枚章 · 拖动调整位置`;
      return item;
    };

    const bindStripClicks = (root) => {
      if (!root) return;
      root.querySelectorAll('.smart-seal-item').forEach((el) => {
        el.onclick = () => {
          const id = el.dataset.id;
          pickSeal(id);
          if (webSealPageUrl) addPlacement(id);
        };
      });
    };

    const renderMineStrip = () => {
      const box = $('webMineStrip');
      if (!box) return;
      if (!webMineCatalog.length) {
        box.innerHTML = '<div class="empty">还没有我的印章/签名，上面导入一张即可</div>';
        return;
      }
      const bust = Date.now();
      box.innerHTML = webMineCatalog.map((s) => `
        <button type="button" class="smart-seal-item" data-id="${s.id}">
          <img src="/static/seals/${encodeURIComponent(s.id)}.png?t=${bust}" alt=""
            onerror="this.onerror=null;this.src='${sealImgUrl(s.id, bust)}'"/>
          <span class="n">${s.short || s.name || s.id}</span>
          <span class="k">${s.kind || ''}</span>
        </button>`).join('');
      bindStripClicks(box);
    };

    const loadStrip = async () => {
      let company = [];
      let mine = [];
      try {
        const j = await api('/api/seals');
        company = j.company || (j.seals || []).filter((s) => (s.source || 'company') === 'company');
        mine = j.mine || (j.seals || []).filter((s) => s.source === 'user');
        if (!company.length && (j.seals || []).length) {
          company = (j.seals || []).slice(0, 5);
        }
      } catch (_) {
        try {
          company = await fetch('/static/seals/manifest.json', { cache: 'no-store' }).then((r) => r.json());
        } catch (e2) {
          $('webSealStrip').innerHTML = `<div class="empty">${e2.message || '章库加载失败'}</div>`;
          return;
        }
      }
      webSealCatalog = company;
      webMineCatalog = mine;
      if (!company.length) {
        $('webSealStrip').innerHTML = '<div class="empty">暂无五公司章（检查名录/权限）</div>';
      } else {
        $('webSealStrip').innerHTML = company.map((s) => `
          <button type="button" class="smart-seal-item" data-id="${s.id}">
            <img src="/static/seals/${encodeURIComponent(s.id)}.png" alt=""
              onerror="this.onerror=null;this.src='/api/seal-preview?id=${encodeURIComponent(s.id)}'"/>
            <span class="n">${s.short || s.name || s.id}</span>
            <span class="k">${s.kind || '公章'}</span>
          </button>`).join('');
        bindStripClicks($('webSealStrip'));
        pickSeal(company[0].id);
      }
      renderMineStrip();
    };

    const runMarkPipeline = async (file, kind) => {
      $('webMarkMsg').textContent = '';
      $('webMarkErr').textContent = '正在去底去噪…';
      try {
        const packed = await fileToB64(file);
        const j = await api('/api/mark-matte', {
          method: 'POST',
          body: JSON.stringify({ data_b64: packed.data_b64, kind }),
        });
        if (!j.ok && j.error) throw new Error(j.error);
        webMarkPending = { kind, data_b64: packed.data_b64, name: file.name.replace(/\.[^.]+$/, '') };
        const box = $('webMarkPreview');
        box.style.display = '';
        $('webMarkRaw').src = 'data:' + (file.type || 'image/png') + ';base64,' + packed.data_b64;
        $('webMarkClean').src = 'data:image/png;base64,' + j.preview_b64;
        $('webMarkName').value = webMarkPending.name || '';
        $('webMarkErr').textContent = '';
        $('webMarkMsg').textContent = j.needs_matting
          ? '已抠掉纸底/噪点，确认后点保存'
          : '已整理为透明 PNG，确认后点保存';
      } catch (e) {
        $('webMarkErr').textContent = e.message || '处理失败';
      }
    };
    if ($('webMarkSealIn')) {
      $('webMarkSealIn').onchange = () => {
        const f = $('webMarkSealIn').files && $('webMarkSealIn').files[0];
        if (f) runMarkPipeline(f, 'seal');
        $('webMarkSealIn').value = '';
      };
    }
    if ($('webMarkSigIn')) {
      $('webMarkSigIn').onchange = () => {
        const f = $('webMarkSigIn').files && $('webMarkSigIn').files[0];
        if (f) runMarkPipeline(f, 'signature');
        $('webMarkSigIn').value = '';
      };
    }
    if ($('webMarkSave')) {
      $('webMarkSave').onclick = async () => {
        if (!webMarkPending) { $('webMarkErr').textContent = '请先导入印章或签名图'; return; }
        $('webMarkErr').textContent = '';
        try {
          const j = await api('/api/mark-save', {
            method: 'POST',
            body: JSON.stringify({
              data_b64: webMarkPending.data_b64,
              kind: webMarkPending.kind,
              name: ($('webMarkName') && $('webMarkName').value) || webMarkPending.name || '',
            }),
          });
          if (!j.ok && j.error) throw new Error(j.error);
          $('webMarkMsg').textContent = '已保存：' + ((j.mark && j.mark.name) || '我的章');
          webMarkPending = null;
          $('webMarkPreview').style.display = 'none';
          await loadStrip();
          if (j.mark && j.mark.id) {
            pickSeal(j.mark.id);
            if (webSealPageUrl) addPlacement(j.mark.id);
          }
        } catch (e) {
          $('webMarkErr').textContent = e.message || '保存失败';
        }
      };
    }

    const showPreview = (dataUrl) => {
      webSealPageUrl = dataUrl;
      const empty = $('webSealPlaceEmpty');
      const fit = $('webSealFit');
      const page = $('webSealPage');
      if (empty) empty.style.display = 'none';
      if (fit) fit.style.display = '';
      if (page) page.src = dataUrl;
      paintOverlays();
    };

    const onPick = async (inp) => {
      const f = inp.files && inp.files[0];
      if (!f) return;
      webSealFile = await fileToB64(f);
      $('webSealChip').textContent = webSealFile.name;
      $('webSealMsg').textContent = '';
      $('webSealErr').textContent = '正在生成预览…';
      $('webSealDl').style.display = 'none';
      webSealPlacements = [];
      webSealActivePid = '';
      paintOverlays();
      inp.value = '';
      try {
        const low = (f.name || '').toLowerCase();
        if (low.endsWith('.pdf')) {
          const j = await api('/api/doc-preview', {
            method: 'POST',
            body: JSON.stringify({
              filename: webSealFile.name,
              data_b64: webSealFile.data_b64,
              page: 'last',
            }),
          });
          if (!j.ok && j.error) throw new Error(j.error);
          showPreview('data:image/png;base64,' + j.preview_b64);
        } else {
          showPreview('data:' + (f.type || 'image/png') + ';base64,' + webSealFile.data_b64);
        }
        $('webSealErr').textContent = '';
        $('webSealPlaceHint').textContent = '点左侧印章预放到合同上，可多枚一起盖';
      } catch (e) {
        $('webSealErr').textContent = e.message || '预览失败';
      }
    };
    $('webSealImgIn').onchange = () => onPick($('webSealImgIn'));
    $('webSealDocIn').onchange = () => onPick($('webSealDocIn'));
    $('webSealAddOne').onclick = () => {
      if (!webSealId) { $('webSealErr').textContent = '请先选章'; return; }
      addPlacement(webSealId);
    };
    $('webSealAddAll').onclick = () => {
      if (!webSealPageUrl) { $('webSealErr').textContent = '请先导入合同'; return; }
      if (!webSealCatalog.length) return;
      webSealPlacements = [];
      const n = webSealCatalog.length;
      webSealCatalog.forEach((s, i) => {
        const col = i % 3;
        const row = Math.floor(i / 3);
        addPlacement(
          s.id,
          0.28 + col * 0.22,
          0.55 + row * 0.16,
          0.16
        );
      });
      $('webSealMsg').textContent = `已预放 ${n} 枚公司章，拖到各自签名处后再盖章`;
    };
    $('webSealClear').onclick = () => {
      webSealPlacements = [];
      webSealActivePid = '';
      paintOverlays();
      syncScaleUi();
      $('webSealPlaceHint').textContent = '预放已清空';
    };
    $('webSealScale').oninput = () => {
      const sc = Number($('webSealScale').value);
      $('webSealScaleVal').textContent = Math.round(sc * 100) + '%';
      const p = activePlacement();
      if (p) { p.scale = sc; paintOverlays(); }
    };

    $('webBtnStamp').onclick = async () => {
      $('webSealMsg').textContent = '';
      $('webSealErr').textContent = '';
      $('webSealDl').style.display = 'none';
      if (!webSealFile) { $('webSealErr').textContent = '请先导入合同'; return; }
      if (!webSealPlacements.length) {
        if (webSealId) addPlacement(webSealId, 0.78, 0.82, 0.18);
      }
      if (!webSealPlacements.length) { $('webSealErr').textContent = '请先预放至少一枚印章'; return; }
      const btn = $('webBtnStamp');
      btn.disabled = true; btn.textContent = '盖章中…';
      try {
        const j = await api('/api/stamp', {
          method: 'POST',
          body: JSON.stringify({
            seal_id: webSealPlacements[0].seal_id,
            filename: webSealFile.name,
            data_b64: webSealFile.data_b64,
            pages: 'last',
            placements: webSealPlacements.map((p) => ({
              seal_id: p.seal_id,
              rel_x: p.rel_x,
              rel_y: p.rel_y,
              scale: p.scale,
              rotate_deg: p.rotate_deg,
            })),
          }),
        });
        if (!j.ok && j.error) throw new Error(j.error);
        $('webSealMsg').textContent = '搞定了：' + (j.name || '已盖章') + (j.placed ? `（${j.placed} 枚章）` : '');
        const a = $('webSealDl');
        const dlBase = j.download_url || ('/api/download/' + encodeURIComponent(j.name || ''));
        a.href = dlBase + (token ? ((dlBase.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(token)) : '');
        a.download = j.name || 'stamped';
        a.textContent = '下载 ' + (j.name || '已盖章文件');
        a.style.display = '';
        loadRecent();
      } catch (e) {
        $('webSealErr').textContent = e.message || '盖章失败';
      } finally {
        btn.disabled = false; btn.textContent = '一键盖章';
      }
    };

    const loadRecent = async () => {
      const box = $('webSealRecent');
      const withTok = (url, extra) => {
        if (!url) return '';
        const base = url.split('?')[0];
        const qs = new URLSearchParams((url.split('?')[1] || ''));
        if (token) qs.set('token', token);
        if (extra) Object.keys(extra).forEach((k) => qs.set(k, extra[k]));
        const s = qs.toString();
        return s ? (base + '?' + s) : base;
      };
      try {
        const j = await api('/api/recent');
        const rows = j.rows || j.files || j.items || [];
        if (!rows.length) { box.innerHTML = '<div class="empty">暂无最近盖章记录</div>'; return; }
        box.innerHTML = `<div class="table-wrap"><table class="gjp"><thead><tr><th>文件</th><th>时间</th><th>操作</th></tr></thead><tbody>
          ${rows.slice(0, 20).map((r) => {
            const name = r.name || r.filename || r.title || '—';
            const at = r.at || r.mtime || r.created_at || '';
            const safe = encodeURIComponent(name);
            const viewUrl = withTok(r.view_url || ('/api/download/' + safe), { inline: '1' });
            const dlUrl = withTok(r.download_url || ('/api/download/' + safe));
            return `<tr data-name="${safe}">
              <td title="${name}">${name}</td>
              <td>${at}</td>
              <td class="gjp-row-acts">
                <button type="button" class="link" data-act="view" data-name="${safe}">查看</button>
                <a class="link" href="${dlUrl}" download="${name}">下载</a>
                <button type="button" class="link" data-act="share" data-name="${safe}">分享微信</button>
                <button type="button" class="link-red" data-act="del" data-name="${safe}">删除</button>
              </td>
            </tr>`;
          }).join('')}
        </tbody></table></div>`;

        const fetchStampBlob = async (n) => {
          const url = withTok('/api/download/' + encodeURIComponent(n));
          const res = await fetch(url, { headers: token ? { 'X-Zezong-Token': token } : {} });
          if (!res.ok) {
            let msg = '文件读取失败';
            try { const j = await res.json(); if (j && j.error) msg = j.error; } catch (_) {}
            throw new Error(msg);
          }
          const blob = await res.blob();
          const mime = blob.type || (n.toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'image/png');
          return blob.type ? blob : new Blob([blob], { type: mime });
        };

        const downloadBlobLocal = (blob, n) => {
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = n || '已盖章.png';
          document.body.appendChild(a);
          a.click();
          a.remove();
          setTimeout(() => URL.revokeObjectURL(a.href), 3000);
        };

        const openWechatSharePanel = (blob, n) => {
          const old = document.getElementById('zzWechatShareMask');
          if (old) old.remove();
          const isImg = /\.(png|jpe?g|webp|gif)$/i.test(n) || (blob.type || '').startsWith('image/');
          const mask = document.createElement('div');
          mask.id = 'zzWechatShareMask';
          mask.className = 'modal-mask';
          mask.style.cssText = 'display:flex;align-items:center;justify-content:center;z-index:9999';
          mask.innerHTML = `
            <div class="modal-card" style="width:min(420px,92vw);padding:16px 18px 14px">
              <div class="modal-hd" style="margin-bottom:8px">
                <strong>分享到微信好友</strong>
                <button type="button" class="link-muted" id="zzWsClose">关闭</button>
              </div>
              <p style="margin:0 0 12px;color:#4b5563;font-size:13px;line-height:1.5">
                电脑网页不能直接打开微信选好友。请先拿到文件，再打开微信发给对方。
              </p>
              ${isImg ? `<div style="text-align:center;margin:0 0 12px;background:#f3f4f6;border-radius:8px;padding:10px">
                <img id="zzWsPreview" alt="预览" style="max-width:100%;max-height:220px;object-fit:contain" />
              </div>` : ''}
              <div style="display:flex;flex-wrap:wrap;gap:8px">
                ${isImg ? '<button type="button" class="btn-red" id="zzWsCopy">复制图片</button>' : ''}
                <button type="button" class="btn-ghost" id="zzWsDl">下载文件</button>
                <button type="button" class="btn-ghost" id="zzWsOpen">打开微信</button>
              </div>
              <p id="zzWsTip" style="margin:10px 0 0;color:#6b7280;font-size:12px">复制后：微信里选好友 → 粘贴发送</p>
            </div>`;
          document.body.appendChild(mask);
          const close = () => mask.remove();
          mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
          mask.querySelector('#zzWsClose').onclick = close;
          if (isImg) {
            const img = mask.querySelector('#zzWsPreview');
            img.src = URL.createObjectURL(blob);
            mask.querySelector('#zzWsCopy').onclick = async () => {
              try {
                if (!navigator.clipboard || !window.ClipboardItem) throw new Error('当前浏览器不支持复制图片');
                await navigator.clipboard.write([new ClipboardItem({ [blob.type || 'image/png']: blob })]);
                mask.querySelector('#zzWsTip').textContent = '已复制。打开微信 → 选好友 → 粘贴发送';
                toast('图片已复制，去微信粘贴发给好友', 'ok');
              } catch (e) {
                downloadBlobLocal(blob, n);
                mask.querySelector('#zzWsTip').textContent = '复制失败，已帮你下载。打开微信发文件/相册即可';
                toast((e && e.message) || '已改用下载', 'warn');
              }
            };
          }
          mask.querySelector('#zzWsDl').onclick = () => {
            downloadBlobLocal(blob, n);
            mask.querySelector('#zzWsTip').textContent = '已下载。打开微信 → 选好友 → 发文件';
            toast('已下载，去微信发给好友', 'ok');
          };
          mask.querySelector('#zzWsOpen').onclick = () => {
            // 尽量唤起本机微信（失败无妨，用户可手动开）
            try { window.location.href = 'weixin://'; } catch (_) {}
            toast('若未自动打开，请手动打开微信', 'ok');
          };
        };

        const shareStampToWechat = async (n, triggerBtn) => {
          if (!n) {
            toast('没有可分享的文件', 'err');
            return;
          }
          const btn = triggerBtn;
          const oldText = btn ? btn.textContent : '';
          if (btn) { btn.disabled = true; btn.textContent = '准备中…'; }
          try {
            toast('正在准备分享…', 'ok');
            const blob = await fetchStampBlob(n);
            const file = new File([blob], n, { type: blob.type || 'application/octet-stream' });
            const canFileShare = !!(navigator.share && navigator.canShare && navigator.canShare({ files: [file] }));
            // 仅在明确支持「带文件分享」时用系统面板（手机可选微信）
            if (canFileShare) {
              try {
                await navigator.share({
                  title: '已盖章文件',
                  text: '发给你一份盖好章的文件',
                  files: [file],
                });
                toast('已打开分享，请选微信好友', 'ok');
                return;
              } catch (e) {
                if (e && e.name === 'AbortError') {
                  toast('已取消分享', 'ok');
                  return;
                }
                // 其它错误继续走面板
              }
            }
            openWechatSharePanel(blob, n);
          } catch (e) {
            toast((e && e.message) || '分享失败', 'err');
            alert((e && e.message) || '分享失败');
          } finally {
            if (btn) { btn.disabled = false; btn.textContent = oldText || '分享微信'; }
          }
        };

        box.querySelectorAll('[data-act="view"]').forEach((btn) => {
          btn.onclick = () => {
            const n = decodeURIComponent(btn.getAttribute('data-name') || '');
            const url = withTok('/api/download/' + encodeURIComponent(n), { inline: '1' });
            window.open(url, '_blank', 'noopener');
          };
        });
        box.querySelectorAll('[data-act="share"]').forEach((btn) => {
          btn.onclick = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            const n = decodeURIComponent(btn.getAttribute('data-name') || '');
            shareStampToWechat(n, btn);
          };
        });
        box.querySelectorAll('[data-act="del"]').forEach((btn) => {
          btn.onclick = async () => {
            const n = decodeURIComponent(btn.getAttribute('data-name') || '');
            if (!n) return;
            if (!confirm('确定删除「' + n + '」？删除后无法恢复。')) return;
            try {
              const j = await api('/api/stamp-delete', {
                method: 'POST',
                body: JSON.stringify({ name: n }),
              });
              if (!j.ok && j.error) throw new Error(j.error);
              await loadRecent();
            } catch (e) {
              alert(e.message || '删除失败');
            }
          };
        });
      } catch (_) {
        box.innerHTML = '<div class="empty">最近记录暂不可用（不影响盖章）</div>';
      }
    };
    $('webSealRecentBtn').onclick = () => loadRecent();
    await loadStrip();
    await loadRecent();
  }

  async function renderSmartTodo(body, title) {
    webTodoSeg = 'pending';
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd">
        <div><h3>${title}</h3><p class="smart-sub">与手机待办同源 · 审批 / 我发起 / 消息</p></div>
        <div class="smart-actions">
          <button type="button" class="btn-ghost" id="webTodoRefresh">刷新</button>
          <button type="button" class="btn-red" id="webTodoNew">＋ 发起审批</button>
        </div>
      </div>
      <div class="seg" id="webTodoSeg">
        <button type="button" data-seg="pending" class="on">待我批</button>
        <button type="button" data-seg="mine">我发起的</button>
        <button type="button" data-seg="msg">消息</button>
      </div>
      <div class="card" style="margin-top:12px" id="webTodoList"><div class="empty">加载中…</div></div>
      <div class="card" id="webApDetail" style="display:none;margin-top:12px"></div>
    </div>`;

    const statusPill = (st) => {
      const m = { pending: '待批', approved: '已通过', rejected: '已驳回', done: '完成' };
      return `<span class="smart-pill">${m[st] || st || ''}</span>`;
    };

    const renderList = () => {
      const box = $('webTodoList');
      if (!webTodoFeed) { box.innerHTML = '<div class="empty">加载中…</div>'; return; }
      let rows = [];
      if (webTodoSeg === 'pending') rows = webTodoFeed.pending_approve || [];
      else if (webTodoSeg === 'mine') rows = webTodoFeed.my_approvals || [];
      else rows = webTodoFeed.notifications || [];
      if (!rows.length) {
        box.innerHTML = `<div class="empty">${webTodoSeg === 'pending' ? '没有待你审批的单据' : (webTodoSeg === 'mine' ? '你还没发起过审批' : '暂无消息')}</div>`;
        return;
      }
      if (webTodoSeg === 'msg') {
        box.innerHTML = rows.map((n) => `
          <button type="button" class="smart-list-item" data-nid="${n.id}" data-ref="${n.ref_id || ''}">
            <div class="t">${n.read ? '' : '● '}${n.title || ''}</div>
            <div class="m">${n.body || ''}<br/>${n.created_at || ''}</div>
          </button>`).join('');
        box.querySelectorAll('[data-nid]').forEach((el) => {
          el.onclick = async () => {
            try { await api('/api/todo/read', { method: 'POST', body: JSON.stringify({ id: Number(el.dataset.nid) }) }); } catch (_) {}
            if (el.dataset.ref) openAp(Number(el.dataset.ref));
            else loadFeed();
          };
        });
        return;
      }
      box.innerHTML = rows.map((a) => `
        <button type="button" class="smart-list-item" data-aid="${a.id}">
          <div class="t">${a.kind_label || ''} · ${a.title || ''} ${statusPill(a.status)}</div>
          <div class="m">${a.applicant || ''} · ${a.created_at || ''}</div>
        </button>`).join('');
      box.querySelectorAll('[data-aid]').forEach((el) => {
        el.onclick = () => openAp(Number(el.dataset.aid));
      });
    };

    const openAp = async (id) => {
      const box = $('webApDetail');
      box.style.display = '';
      box.classList.add('is-loading');
      box.innerHTML = '<div class="empty">加载详情…</div>';
      try {
        const j = await api('/api/approve/' + id);
        const a = j.approval || j;
        const p = a.payload || {};
        let extra = '';
        if (a.kind === 'leave') extra = `起止：${p.start || ''} ~ ${p.end || ''}<br/>事由：${p.reason || ''}`;
        else if (a.kind === 'expense') extra = `类别：${p.category || ''} · 金额：¥${p.amount || ''}<br/>说明：${p.reason || ''}`;
        else extra = `印章：${p.company || ''}<br/>文件：${p.file || ''}<br/>事由：${p.reason || ''}`;
        box.classList.remove('is-loading');
        box.innerHTML = `
          <h4>#${a.id} · ${a.kind_label || ''} ${statusPill(a.status)}</h4>
          <p><strong>${a.title || ''}</strong></p>
          <p class="smart-sub">申请人：${a.applicant || ''} · ${a.created_at || ''}</p>
          <p style="line-height:1.6">${extra}</p>
          ${a.can_decide ? `<div class="smart-actions" style="margin-top:12px">
            <input id="webApNote" placeholder="审批意见（可选）" style="flex:1;min-width:180px"/>
            <button type="button" class="btn-red" id="webApOk">通过</button>
            <button type="button" class="btn-ghost" id="webApNo">驳回</button>
          </div>` : ''}
          <div class="smart-err" id="webApErr"></div>`;
        const decide = async (ok) => {
          try {
            await api('/api/approve/decide', {
              method: 'POST',
              body: JSON.stringify({ id: a.id, approve: ok, note: ($('webApNote') && $('webApNote').value) || '' }),
            });
            toast(ok ? '已通过' : '已驳回');
            box.style.display = 'none';
            await loadFeed();
          } catch (e) {
            if ($('webApErr')) $('webApErr').textContent = e.message || '失败';
          }
        };
        if ($('webApOk')) $('webApOk').onclick = () => decide(true);
        if ($('webApNo')) $('webApNo').onclick = () => decide(false);
      } catch (e) {
        box.classList.remove('is-loading');
        box.innerHTML = `<div class="empty">${e.message || '打不开'}</div>`;
      }
    };

    const loadFeed = async () => {
      webTodoFeed = await api('/api/todo/feed');
      renderList();
    };

    $('webTodoSeg').onclick = (e) => {
      const b = e.target.closest('button[data-seg]');
      if (!b) return;
      webTodoSeg = b.dataset.seg;
      document.querySelectorAll('#webTodoSeg button').forEach((x) => x.classList.toggle('on', x === b));
      renderList();
    };
    $('webTodoRefresh').onclick = () => loadFeed().catch((e) => toast(e.message, 'err'));
    $('webTodoNew').onclick = () => renderSmartApproveForm(body, title);
    await loadFeed();
  }

  async function renderSmartApproveForm(body, backTitle) {
    const today = new Date().toISOString().slice(0, 10);
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd">
        <div><h3>发起审批</h3><p class="smart-sub">请假 / 报销 / 用章申请（与手机同接口）</p></div>
        <button type="button" class="btn-ghost" id="webApBack">‹ 返回待办</button>
      </div>
      <div class="card" style="max-width:560px">
        <label>类型</label>
        <select id="webApKind" style="width:100%;margin:6px 0 12px;padding:8px">
          <option value="leave">请假</option>
          <option value="expense">报销</option>
          <option value="seal_use">用章申请</option>
        </select>
        <div id="webApLeave">
          <div class="ge-grid" style="grid-template-columns:1fr 1fr;gap:8px">
            <div><label>开始</label><input type="date" id="webLeaveStart" value="${today}"/></div>
            <div><label>结束</label><input type="date" id="webLeaveEnd" value="${today}"/></div>
          </div>
          <label>事由</label><textarea id="webLeaveReason" rows="3" style="width:100%"></textarea>
        </div>
        <div id="webApExpense" style="display:none">
          <label>类别</label><input id="webExpCat" value="差旅" style="width:100%"/>
          <label>金额</label><input id="webExpAmt" type="number" step="0.01" style="width:100%"/>
          <label>说明</label><textarea id="webExpReason" rows="3" style="width:100%"></textarea>
        </div>
        <div id="webApSeal" style="display:none">
          <label>用章公司/章名</label><input id="webSealCompany" style="width:100%" placeholder="如：海南润邦电子有限公司"/>
          <label>文件说明</label><input id="webSealFile" style="width:100%" placeholder="合同名称"/>
          <label>事由</label><textarea id="webSealReason" rows="3" style="width:100%"></textarea>
        </div>
        <button type="button" class="btn-red" id="webApSubmit" style="margin-top:12px">提交审批</button>
        <div class="smart-ok" id="webApFormMsg"></div>
        <div class="smart-err" id="webApFormErr"></div>
      </div>
    </div>`;
    const sync = () => {
      const k = $('webApKind').value;
      $('webApLeave').style.display = k === 'leave' ? '' : 'none';
      $('webApExpense').style.display = k === 'expense' ? '' : 'none';
      $('webApSeal').style.display = k === 'seal_use' ? '' : 'none';
    };
    $('webApKind').onchange = sync;
    $('webApBack').onclick = () => openSmartModule({ module: 'todo', title: backTitle || '我的待办' });
    $('webApSubmit').onclick = async () => {
      $('webApFormMsg').textContent = '';
      $('webApFormErr').textContent = '';
      const kind = $('webApKind').value;
      let payload = {};
      if (kind === 'leave') payload = { start: $('webLeaveStart').value, end: $('webLeaveEnd').value, reason: $('webLeaveReason').value };
      else if (kind === 'expense') payload = { category: $('webExpCat').value, amount: $('webExpAmt').value, reason: $('webExpReason').value };
      else payload = { company: $('webSealCompany').value, file: $('webSealFile').value, reason: $('webSealReason').value };
      try {
        const j = await api('/api/approve/create', { method: 'POST', body: JSON.stringify({ kind, payload }) });
        $('webApFormMsg').textContent = '已提交，单号 #' + ((j.approval && j.approval.id) || '');
        setTimeout(() => openSmartModule({ module: 'todo', title: '我的待办' }), 600);
      } catch (e) {
        $('webApFormErr').textContent = e.message || '提交失败';
      }
    };
  }

  async function renderSmartReport(body, title) {
    const today = new Date().toISOString().slice(0, 10);
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3><p class="smart-sub">每日汇报 · 与手机同接口，进入人效原料</p></div></div>
      <div class="smart-seal-grid">
        <div class="card">
          <label>日期</label>
          <input type="date" id="webReportDate" value="${today}" style="width:100%;margin:6px 0 12px;padding:8px"/>
          <label>今日工作（每行一条）</label>
          <div id="webReportItems"></div>
          <button type="button" class="btn-ghost" id="webReportAdd" style="margin:8px 0">＋ 加一条</button>
          <label>补充说明</label>
          <textarea id="webReportExtra" rows="3" style="width:100%"></textarea>
          <button type="button" class="btn-red" id="webReportSubmit" style="margin-top:12px;width:100%">提交汇报</button>
          <div class="smart-ok" id="webReportMsg"></div>
          <div class="smart-err" id="webReportErr"></div>
        </div>
        <div class="card">
          <h4>我的提交记录</h4>
          <div id="webReportMine"><div class="empty">加载中…</div></div>
        </div>
      </div>
    </div>`;
    const addRow = (val) => {
      const row = document.createElement('div');
      row.className = 'smart-item-row';
      row.innerHTML = `<input type="text" placeholder="工作内容…" value="${(val || '').replace(/"/g, '&quot;')}"/><button type="button" class="link-muted">删</button>`;
      row.querySelector('button').onclick = () => row.remove();
      $('webReportItems').appendChild(row);
    };
    addRow(); addRow();
    $('webReportAdd').onclick = () => addRow();
    const loadMine = async () => {
      try {
        const j = await api('/api/report/mine');
        const box = $('webReportMine');
        if (!box) return;
        const rows = j.files || [];
        box.innerHTML = rows.length
          ? rows.map((f) => `<div class="smart-list-item"><div class="t">${f.name || ''}</div><div class="m">${f.mtime || ''}</div></div>`).join('')
          : '<div class="empty">还没有提交记录</div>';
      } catch (_) {
        const box = $('webReportMine');
        if (box) box.innerHTML = '<div class="empty">暂无法读取</div>';
      }
    };
    $('webReportSubmit').onclick = async () => {
      $('webReportMsg').textContent = '';
      $('webReportErr').textContent = '';
      const items = [...$('webReportItems').querySelectorAll('input')].map((i) => i.value.trim()).filter(Boolean);
      if (!items.length) { $('webReportErr').textContent = '请至少写一条'; return; }
      try {
        const j = await api('/api/report/submit', {
          method: 'POST',
          body: JSON.stringify({ date: $('webReportDate').value || today, items, extra: $('webReportExtra').value || '' }),
        });
        $('webReportMsg').textContent = '已提交：' + (j.file || 'OK');
        toast('汇报已提交');
        await loadMine();
      } catch (e) {
        $('webReportErr').textContent = e.message || '提交失败';
      }
    };
    await loadMine();
  }

  async function renderSmartPayroll(body, title, seq) {
    const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
    body.innerHTML = `<div class="smart-page"><div class="card"><h3>${title}</h3><div class="empty">加载中…</div></div></div>`;
    let j;
    try { j = await api('/api/module/payroll'); }
    catch (e) {
      if (body.dataset.loadSeq !== my) return;
      body.innerHTML = `<div class="card empty">${title}：${e.message || '加载失败'}</div>`;
      return;
    }
    if (body.dataset.loadSeq !== my) return;
    let html = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3>
        <p class="smart-sub">${j.period || ''} · 发薪日 ${j.pay_date || '—'}</p></div></div>
      ${smartKpiHtml(j.kpis)}`;
    if ((j.unreported_names || []).length) {
      html += `<div class="card"><h4>未汇报</h4><p>${j.unreported_names.join('、')}</p></div>`;
    }
    if ((j.risk_top || []).length) {
      html += `<div class="card"><h4>需关注</h4>
        ${(j.risk_top || []).map((p) => `<div class="smart-list-item"><div class="t">${p.name || ''}</div><div class="m">分 ${p.score ?? '—'} · ${p.risk || ''}</div></div>`).join('')}
      </div>`;
    }
    (j.notes || []).forEach((n) => { html += `<p class="smart-sub">· ${n}</p>`; });
    if (j.hint) html += `<p class="smart-sub">${j.hint}</p>`;
    html += `</div>`;
    body.innerHTML = html;
  }

  async function renderSmartSales(body, title, seq) {
    const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
    body.innerHTML = `<div class="smart-page"><div class="card"><h3>${title}</h3><div class="empty">加载中…</div></div></div>`;
    let j;
    try { j = await api('/api/module/sales'); }
    catch (e) {
      if (body.dataset.loadSeq !== my) return;
      body.innerHTML = `<div class="card empty">${title}：${e.message || '加载失败'}</div>`;
      return;
    }
    if (body.dataset.loadSeq !== my) return;
    let html = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3><p class="smart-sub">三线态势 · 与手机销售作战同数据</p></div></div>`;
    if (j.thesis) html += `<div class="card smart-banner">${String(j.thesis).replace(/\n/g, '<br/>')}</div>`;
    if (j.reconcile && j.reconcile.summary) {
      const r = j.reconcile;
      html += `<div class="card smart-light red"><strong>营收核对 · 以管家婆为准</strong><br/>${r.summary}<br/><span class="smart-sub">${r.date || ''} ${r.line || ''}</span></div>`;
    }
    if (j.ali) html += `<p class="smart-sub">${j.ali}</p>`;
    (j.lines || []).forEach((L) => {
      html += `<div class="card smart-light ${L.light || ''}"><strong>${L.name || ''} · ${L.light_zh || ''}</strong>
        <div class="smart-sub">负责人：${L.owner || '—'}<br/>${L.action || ''}<br/>${L.focus || ''}</div></div>`;
    });
    const z = j.zzjt || {};
    if (z.rfqs || z.orders) {
      html += `<div class="card"><h4>独立站（缓存）</h4>${smartKpiHtml([
        { label: '询盘', value: String(z.rfqs ?? '—') },
        { label: '成单', value: String(z.orders ?? '—') },
        { label: 'GMV', value: String(z.gmv ?? '—') },
        { label: '转化', value: String(z.conversion ?? '—') },
      ])}</div>`;
    }
    if ((j.top_gp || []).length) {
      html += `<div class="card"><h4>毛利 Top · ${j.sales_period || ''}</h4>
        ${j.top_gp.map((p, i) => `<div class="smart-list-item"><div class="t">${i + 1}. ${p.name || ''}</div><div class="m">${p.gp || ''}</div></div>`).join('')}
      </div>`;
    }
    if (j.hint) html += `<p class="smart-sub">${j.hint}</p>`;
    html += `</div>`;
    body.innerHTML = html;
  }

  async function renderSmartAiSales(body, title, seq) {
    const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
    body.innerHTML = `<div class="smart-page"><div class="card"><h3>${title || 'AI主动销售'}</h3><div class="empty">加载中…</div></div></div>`;
    let board, handoffs, wecom;
    try {
      [board, handoffs, wecom] = await Promise.all([
        api('/api/erp/ai-sales/board?period=month&limit=80'),
        api('/api/erp/ai-sales/handoffs?status=handoff'),
        api('/api/erp/ai-sales/wecom-status'),
      ]);
    } catch (e) {
      if (body.dataset.loadSeq !== my) return;
      body.innerHTML = `<div class="card empty">${e.message || '加载失败'}</div>`;
      return;
    }
    if (body.dataset.loadSeq !== my) return;
    const sum = board.summary || {};
    const outreach = board.outreach || [];
    const items = handoffs.items || [];
    const escapeHtml = (s) => String(s || '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    let html = `<div class="smart-page">
      <div class="smart-hd">
        <div>
          <h3>${title || 'AI主动销售'}</h3>
          <p class="smart-sub">ERP 客户分层 → 触达文案 → 高意向接管。企微自动发送需配置；默认一键复制。</p>
        </div>
        <div class="smart-actions">
          <button type="button" class="btn-ghost" id="aiSalesRefresh">刷新</button>
        </div>
      </div>
      ${smartKpiHtml([
        { label: '高价值', value: String(sum['高价值'] || 0) },
        { label: '活跃跟进', value: String(sum['活跃跟进'] || 0) },
        { label: '沉睡', value: String(sum['沉睡客户'] || 0) },
        { label: '待成交接管', value: String(items.length) },
      ])}
      <div class="card smart-light ${wecom.ready ? 'green' : ''}">
        <strong>通道：${wecom.ready ? '企业微信已就绪' : '复制发送模式'}</strong>
        <div class="smart-sub">${escapeHtml(wecom.reason || '')} · ${escapeHtml(wecom.policy || '')}</div>
      </div>
      <div class="card">
        <h4>今日建议触达（Top）</h4>
        <div id="aiSalesOutreach">
          ${outreach.length ? outreach.slice(0, 12).map((o, i) => `
            <div class="smart-list-item" data-i="${i}">
              <div class="t">${escapeHtml(o.partner)} · <span class="smart-sub">${escapeHtml(o.tag)}</span></div>
              <div class="m">${escapeHtml(o.strategy)}<br/>${escapeHtml(o.draft)}</div>
              <div class="smart-actions" style="margin-top:6px">
                <button type="button" class="btn-ghost ai-sales-copy" data-draft="${escapeHtml(o.draft)}">复制文案</button>
                <button type="button" class="btn-ghost ai-sales-handoff" data-partner="${escapeHtml(o.partner)}" data-tag="${escapeHtml(o.tag)}" data-score="75">申请人工接管</button>
              </div>
            </div>`).join('') : '<div class="empty">暂无触达建议（先确认 ERP 有客户出库数据）</div>'}
        </div>
      </div>
      <div class="card">
        <h4>模拟客户来信 → AI 回复 / 接管</h4>
        <label class="smart-sub">客户名</label>
        <input id="aiSalesPartner" placeholder="往来单位名称" style="width:100%;padding:8px;margin:6px 0;border:1px solid var(--gjp-line);border-radius:8px"/>
        <label class="smart-sub">客户消息</label>
        <textarea id="aiSalesIn" rows="2" placeholder="例如：最低折多少？怎么付？" style="width:100%;padding:8px;margin:6px 0;border:1px solid var(--gjp-line);border-radius:8px"></textarea>
        <div class="smart-actions">
          <button type="button" class="btn-red" id="aiSalesReply">生成回复</button>
        </div>
        <div id="aiSalesReplyBox" class="smart-sub" style="margin-top:10px"></div>
      </div>
      <div class="card">
        <h4>待成交 · 人工接管台</h4>
        ${items.length ? items.map((t) => `
          <div class="smart-list-item">
            <div class="t">${escapeHtml(t.partner_name)} · 意向 ${Math.round(t.intent_score || 0)}</div>
            <div class="m">${escapeHtml(t.summary || '')}<br/>负责人：${escapeHtml(t.assignee || '未认领')}</div>
            <div class="smart-actions" style="margin-top:6px">
              <button type="button" class="btn-ghost ai-sales-claim" data-id="${t.id}">我来跟</button>
              <button type="button" class="btn-ghost ai-sales-won" data-id="${t.id}">标记成交</button>
              <button type="button" class="btn-ghost ai-sales-lost" data-id="${t.id}">未成交</button>
            </div>
          </div>`).join('') : '<div class="empty">暂无待接管任务</div>'}
      </div>
      <p class="smart-sub">${escapeHtml(board.note || '')}</p>
    </div>`;
    body.innerHTML = html;

    const refresh = () => renderSmartAiSales(body, title, seq);
    if ($('aiSalesRefresh')) $('aiSalesRefresh').onclick = refresh;
    body.querySelectorAll('.ai-sales-copy').forEach((btn) => {
      btn.onclick = async () => {
        const t = btn.getAttribute('data-draft') || '';
        try { await navigator.clipboard.writeText(t); toast('已复制'); }
        catch (_) { toast(t); }
      };
    });
    body.querySelectorAll('.ai-sales-handoff').forEach((btn) => {
      btn.onclick = async () => {
        try {
          await api('/api/erp/ai-sales/handoff/create', {
            method: 'POST',
            body: JSON.stringify({
              partner: btn.getAttribute('data-partner'),
              tag: btn.getAttribute('data-tag'),
              score: Number(btn.getAttribute('data-score') || 75),
              summary: '触达列表申请接管',
            }),
          });
          toast('已加入接管台');
          refresh();
        } catch (e) { toast(e.message || '失败', 'err'); }
      };
    });
    if ($('aiSalesReply')) {
      $('aiSalesReply').onclick = async () => {
        const partner = ($('aiSalesPartner') && $('aiSalesPartner').value || '').trim();
        const text = ($('aiSalesIn') && $('aiSalesIn').value || '').trim();
        if (!partner || !text) { toast('请填客户与消息', 'err'); return; }
        try {
          const j = await api('/api/erp/ai-sales/reply', {
            method: 'POST',
            body: JSON.stringify({ partner, text, use_llm: true }),
          });
          const s = j.suggestion || {};
          const intent = s.intent || {};
          $('aiSalesReplyBox').innerHTML =
            `<strong>建议回复</strong><br/>${escapeHtml(s.reply || '')}<br/>` +
            `<span class="smart-sub">${escapeHtml(intent.reason || '')} · 分数 ${intent.score || 0}` +
            `${s.suggest_handoff ? ' · 已触发人工接管' : ''}</span>` +
            `<div class="smart-actions" style="margin-top:8px"><button type="button" class="btn-ghost" id="aiSalesCopyReply">复制回复</button></div>`;
          if ($('aiSalesCopyReply')) {
            $('aiSalesCopyReply').onclick = async () => {
              try { await navigator.clipboard.writeText(s.reply || ''); toast('已复制'); } catch (_) {}
            };
          }
          if (s.suggest_handoff) refresh();
        } catch (e) { toast(e.message || '失败', 'err'); }
      };
    }
    body.querySelectorAll('.ai-sales-claim').forEach((btn) => {
      btn.onclick = async () => {
        try {
          await api('/api/erp/ai-sales/handoff/claim', {
            method: 'POST',
            body: JSON.stringify({ thread_id: Number(btn.getAttribute('data-id')) }),
          });
          toast('已认领');
          refresh();
        } catch (e) { toast(e.message || '失败', 'err'); }
      };
    });
    const feedback = async (id, result) => {
      try {
        await api('/api/erp/ai-sales/feedback', {
          method: 'POST',
          body: JSON.stringify({ thread_id: id, result }),
        });
        toast(result === 'won' ? '已记成交' : '已记未成交');
        refresh();
      } catch (e) { toast(e.message || '失败', 'err'); }
    };
    body.querySelectorAll('.ai-sales-won').forEach((btn) => {
      btn.onclick = () => feedback(Number(btn.getAttribute('data-id')), 'won');
    });
    body.querySelectorAll('.ai-sales-lost').forEach((btn) => {
      btn.onclick = () => feedback(Number(btn.getAttribute('data-id')), 'lost');
    });
  }

  async function renderSmartCash(body, title, seq) {
    const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
    body.innerHTML = `<div class="smart-page"><div class="card"><h3>${title}</h3><div class="empty">加载中…</div></div></div>`;
    let j;
    try { j = await api('/api/module/cash'); }
    catch (e) {
      if (body.dataset.loadSeq !== my) return;
      body.innerHTML = `<div class="card empty">${title}：${e.message || '加载失败'}</div>`;
      return;
    }
    if (body.dataset.loadSeq !== my) return;
    let html = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3><p class="smart-sub">六公司资金台账 · 与手机同口径</p></div></div>
      <div class="card smart-light ${j.light || ''}"><strong>${j.light_zh || '—'}</strong>
        <div class="smart-sub">数据日 ${j.as_of || '—'} · 建议发薪日 ${j.pay_date || '—'}</div></div>
      ${smartKpiHtml(j.kpis)}`;
    if ((j.companies || []).length) {
      html += `<div class="card"><h4>六公司（截至 ${j.as_of || '—'}）</h4>
        ${j.companies.map((c) => `<div class="smart-list-item"><div class="t">${c.id} · ${c.full || ''}</div>
          <div class="m">现金 ${c.cash} · 承兑 ${c.acceptance}<br/>应收 ${c.receivables} · 应付 ${c.payables}</div></div>`).join('')}
      </div>`;
    }
    (j.advice || []).forEach((a) => { html += `<p class="smart-sub">· ${a}</p>`; });
    if (j.hint) html += `<p class="smart-sub">${j.hint}</p>`;
    html += `</div>`;
    body.innerHTML = html;
  }

  async function renderSmartAiOrder(body, title) {
    let lastDraft = null;
    let keepLlm = true;
    const paint = (j) => {
      const lines = (j && j.lines) || [];
      const warns = (j && j.warnings) || [];
      const dt = (j && j.doc_type) || 'so';
      const lineRows = lines.map((ln, i) => `<tr>
        <td contenteditable="true" data-k="product_name" data-i="${i}">${ln.product_name || ln.name || ''}</td>
        <td contenteditable="true" data-k="sku" data-i="${i}">${ln.sku || ''}</td>
        <td contenteditable="true" data-k="qty" data-i="${i}">${ln.qty ?? ''}</td>
        <td contenteditable="true" data-k="price" data-i="${i}">${ln.price ?? ''}</td>
      </tr>`).join('') || '<tr><td colspan="4" class="empty">尚未解析</td></tr>';
      body.innerHTML = `<div class="smart-page">
        <div class="smart-hd">
          <div>
            <h3>${title || 'AI助手录单'}</h3>
            <p class="smart-sub">说一句话 → 自动判断销售订单 / 销售单 / 进货订单 → 生成草稿（不过账，核对后再过账）</p>
          </div>
        </div>
        <div class="card">
          <label style="display:block;font-size:13px;color:#64748b;margin-bottom:6px">员工意图（一句话）</label>
          <textarea id="aiOrdText" rows="3" placeholder="例如：给华为卖100个端子，单价2.5"
            style="width:100%;padding:10px 12px;border:1px solid var(--gjp-line);border-radius:8px;resize:vertical;font-size:15px"></textarea>
          <div class="smart-actions" style="margin-top:10px;flex-wrap:wrap;gap:8px;align-items:center">
            <button type="button" class="btn-red" id="aiOrdParse">分析意图</button>
            <button type="button" class="btn-red" id="aiOrdOneShot" style="background:#0f766e">一键出草稿</button>
            <button type="button" class="btn-ghost" id="aiOrdCreate" ${j ? '' : 'disabled'}>确认生成草稿</button>
            <label style="display:flex;align-items:center;gap:6px;font-size:13px;color:#64748b">
              <input type="checkbox" id="aiOrdLlm" ${keepLlm ? 'checked' : ''}/> 本地大脑增强（未开机则自动用规则）
            </label>
          </div>
          <div class="smart-hint" id="aiOrdEx" style="margin-top:10px"></div>
          <div class="smart-err" id="aiOrdErr"></div>
          <div class="smart-ok" id="aiOrdOk"></div>
        </div>
        <div class="card" id="aiOrdPreview" style="${j ? '' : 'display:none'}">
          <h4>草稿预览</h4>
          <div class="smart-kpi" style="margin:8px 0">
            <div class="smart-kpi-card"><div class="l">单据类型</div>
              <select id="aiOrdType" style="margin-top:6px;font-size:14px;padding:4px 8px;border-radius:6px;border:1px solid var(--gjp-line)">
                <option value="so" ${dt === 'so' ? 'selected' : ''}>销售订单</option>
                <option value="outbound" ${dt === 'outbound' ? 'selected' : ''}>销售单（出库）</option>
                <option value="po" ${dt === 'po' ? 'selected' : ''}>进货订单</option>
              </select>
            </div>
            <div class="smart-kpi-card"><div class="l">往来单位</div><div class="v" style="font-size:16px" contenteditable="true" id="aiOrdPartner">${(j && j.partner) || ''}</div></div>
            <div class="smart-kpi-card"><div class="l">把握</div><div class="v" style="font-size:16px">${j && j.confidence != null ? Math.round(j.confidence * 100) + '%' : '—'}</div></div>
            <div class="smart-kpi-card"><div class="l">引擎</div><div class="v" style="font-size:14px">${(j && j.engine) || '—'}</div></div>
          </div>
          <p class="smart-sub">${(j && j.intent_reason) || ''}</p>
          ${warns.length ? `<ul class="smart-bullets">${warns.map((w) => `<li>${w}</li>`).join('')}</ul>` : ''}
          <div class="table-wrap"><table class="gjp"><thead><tr><th>品名</th><th>货号</th><th>数量</th><th>单价</th></tr></thead>
            <tbody id="aiOrdLines">${lineRows}</tbody></table></div>
          <p class="smart-hint">可改类型、往来、品名、数量、单价后再点「确认生成草稿」。只出草稿，不会直接过账。</p>
        </div>
      </div>`;
      if ($('aiOrdText') && j && j.source_text) $('aiOrdText').value = j.source_text;
      api('/api/erp/ai-order/examples').then((ex) => {
        const box = $('aiOrdEx');
        if (!box || !ex.examples) return;
        box.innerHTML = '试试：' + ex.examples.map((t) =>
          `<button type="button" class="btn-ghost ai-ord-ex" style="margin:2px 4px;font-size:12px">${t}</button>`
        ).join('');
        box.querySelectorAll('.ai-ord-ex').forEach((b) => {
          b.onclick = () => { if ($('aiOrdText')) $('aiOrdText').value = b.textContent; };
        });
      }).catch(() => {});
      const syncDraftFromUi = () => {
        if (!lastDraft) return lastDraft;
        const partnerEl = $('aiOrdPartner');
        if (partnerEl) lastDraft.partner = partnerEl.textContent.trim();
        const typeEl = $('aiOrdType');
        if (typeEl) {
          lastDraft.doc_type = typeEl.value;
          lastDraft.doc_type_label = ({ so: '销售订单', outbound: '销售单', po: '进货订单' })[typeEl.value] || typeEl.value;
        }
        const tb = $('aiOrdLines');
        if (tb && lastDraft.lines) {
          tb.querySelectorAll('[data-k]').forEach((cell) => {
            const i = Number(cell.dataset.i);
            const k = cell.dataset.k;
            if (!lastDraft.lines[i]) return;
            const v = cell.textContent.trim();
            lastDraft.lines[i][k] = k === 'qty' || k === 'price' ? Number(v) || 0 : v;
          });
        }
        return lastDraft;
      };
      const doParse = async () => {
        const text = ($('aiOrdText') && $('aiOrdText').value || '').trim();
        if (!text) { if ($('aiOrdErr')) $('aiOrdErr').textContent = '请先说一句话'; return null; }
        keepLlm = !!($('aiOrdLlm') && $('aiOrdLlm').checked);
        if ($('aiOrdErr')) $('aiOrdErr').textContent = '';
        if ($('aiOrdOk')) $('aiOrdOk').textContent = '分析中…';
        const r = await api('/api/erp/ai-order/parse', {
          method: 'POST',
          body: JSON.stringify({ text, use_llm: keepLlm }),
        });
        if (!r || r.ok === false) throw new Error((r && r.error) || '分析失败');
        lastDraft = r;
        paint(r);
        if ($('aiOrdOk')) $('aiOrdOk').textContent = '已理解意图，请核对后生成草稿';
        return r;
      };
      const doCreate = async () => {
        syncDraftFromUi();
        if (!lastDraft) { alert('请先分析意图'); return; }
        if ($('aiOrdErr')) $('aiOrdErr').textContent = '';
        const r = await api('/api/erp/ai-order/create', {
          method: 'POST',
          body: JSON.stringify({ draft: lastDraft }),
        });
        if (!r || r.ok === false) throw new Error((r && r.error) || '生成失败');
        const d = r.doc || {};
        if ($('aiOrdOk')) {
          $('aiOrdOk').textContent = `草稿已生成：${d.doc_no || d.id || ''}（${d.type_label || lastDraft.doc_type_label || ''}）· 未过账 · 可在业务草稿里打开`;
        }
        toast('草稿已生成 ' + (d.doc_no || ''));
        return r;
      };
      if ($('aiOrdParse')) $('aiOrdParse').onclick = async () => {
        try { await doParse(); } catch (e) {
          if ($('aiOrdOk')) $('aiOrdOk').textContent = '';
          if ($('aiOrdErr')) $('aiOrdErr').textContent = e.message || '分析失败';
        }
      };
      if ($('aiOrdOneShot')) $('aiOrdOneShot').onclick = async () => {
        try {
          await doParse();
          await doCreate();
        } catch (e) {
          if ($('aiOrdOk')) $('aiOrdOk').textContent = '';
          if ($('aiOrdErr')) $('aiOrdErr').textContent = e.message || '失败';
        }
      };
      if ($('aiOrdCreate')) $('aiOrdCreate').onclick = async () => {
        try { await doCreate(); } catch (e) {
          if ($('aiOrdErr')) $('aiOrdErr').textContent = e.message || '生成失败';
        }
      };
    };
    paint(null);
  }

  async function renderWishPool(body, title, nav, seq) {
    const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
    const hist = [];
    const paintShell = (ctx) => {
      if (body.dataset.loadSeq !== my) return;
      const tenant = (ctx && ctx.tenant) || '本租户';
      const lights = (ctx && ctx.traffic_lights) || {};
      const tips = ((ctx && ctx.suggestions) || []).map((s) =>
        `<button type="button" class="wish-chip" data-q="${String(s).replace(/"/g, '&quot;')}">${s}</button>`
      ).join('');
      body.innerHTML = `<div class="smart-page wish-pool">
        <div class="smart-hd">
          <div>
            <h3>${title || '许愿池'}</h3>
            <p class="smart-sub">AI 经营参谋 · 只读「${tenant}」舱内数据 · 像许愿一样说出今天的困惑</p>
          </div>
          <button type="button" class="btn-ghost" id="wishRefresh">刷新上下文</button>
        </div>
        ${smartKpiHtml([
          { label: '红灯', value: String(lights.red || 0) },
          { label: '黄灯', value: String(lights.yellow || 0) },
          { label: '租户', value: tenant },
          { label: '大脑', value: '待对话' },
        ])}
        <div class="wish-chips" id="wishChips">${tips || ''}</div>
        <div class="card wish-chat-card" style="margin-top:12px">
          <div class="wish-thread" id="wishThread"></div>
          <div class="wish-compose">
            <textarea id="wishInput" rows="3" placeholder="例：今天应该处理哪些事情才能把公司做得更顺？"></textarea>
            <div class="smart-actions">
              <button type="button" class="btn-red" id="wishSend">许愿 / 发送</button>
              <button type="button" class="btn-ghost" id="wishToday">生成今日行动清单</button>
              <button type="button" class="btn-ghost" id="wishAdvisor">经营参谋台账</button>
            </div>
            <div class="smart-err" id="wishErr"></div>
          </div>
        </div>
        <div class="card" style="margin-top:12px">
          <h4>今日行动清单</h4>
          <div id="wishActions"><div class="empty">发送愿望后生成</div></div>
        </div>
      </div>`;
      const bindChips = () => {
        body.querySelectorAll('.wish-chip').forEach((btn) => {
          btn.onclick = () => {
            const q = btn.getAttribute('data-q') || btn.textContent || '';
            if ($('wishInput')) $('wishInput').value = q;
            doSend(q);
          };
        });
      };
      bindChips();
      if ($('wishRefresh')) $('wishRefresh').onclick = () => loadCtx(true);
      if ($('wishAdvisor')) $('wishAdvisor').onclick = () => openSmartModule({ module: 'advisor', title: '经营参谋' });
      if ($('wishToday')) $('wishToday').onclick = () => {
        const q = '今天应该处理哪些事情才能把公司做得更顺？';
        if ($('wishInput')) $('wishInput').value = q;
        doSend(q);
      };
      if ($('wishSend')) $('wishSend').onclick = () => doSend();
      if ($('wishInput')) {
        $('wishInput').onkeydown = (e) => {
          if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
            e.preventDefault();
            doSend();
          }
        };
      }
    };

    const renderActions = (actions) => {
      const box = $('wishActions');
      if (!box) return;
      const arr = actions || [];
      if (!arr.length) {
        box.innerHTML = '<div class="empty">暂无清单项</div>';
        return;
      }
      box.innerHTML = `<ul class="smart-bullets">${arr.map((it) => {
        const lv = it.level ? `<span class="advisor-lv">${it.level}</span> ` : '';
        const own = it.owner ? `<div class="m">责任：${it.owner}</div>` : '';
        return `<li><div class="t">${lv}${it.title || ''}</div><div class="m">${it.detail || ''}</div>${own}</li>`;
      }).join('')}</ul>`;
    };

    const appendBubble = (role, text, meta) => {
      const th = $('wishThread');
      if (!th) return;
      const div = document.createElement('div');
      div.className = 'wish-bubble ' + (role === 'user' ? 'wish-user' : 'wish-bot');
      const metaHtml = meta ? `<div class="wish-meta">${meta}</div>` : '';
      div.innerHTML = `<div class="wish-role">${role === 'user' ? '我' : '参谋'}</div>
        <div class="wish-text">${String(text || '').replace(/</g, '&lt;').replace(/\n/g, '<br/>')}</div>${metaHtml}`;
      th.appendChild(div);
      th.scrollTop = th.scrollHeight;
    };

    const doSend = async (forced) => {
      const err = $('wishErr');
      if (err) err.textContent = '';
      const q = String(forced != null ? forced : (($('wishInput') && $('wishInput').value) || '')).trim();
      if (!q) {
        if (err) err.textContent = '先说一句愿望或问题';
        return;
      }
      appendBubble('user', q);
      hist.push({ role: 'user', content: q });
      if ($('wishInput')) $('wishInput').value = '';
      appendBubble('bot', '思考中…');
      const th = $('wishThread');
      const pending = th && th.lastElementChild;
      try {
        const r = await api('/api/wish-pool/chat', {
          method: 'POST',
          body: JSON.stringify({ message: q, history: hist.slice(0, -1), use_llm: true }),
        });
        const reply = (r && r.reply) || '（无回复）';
        const meta = [
          r.used_llm ? ('大脑 · ' + (r.model || 'omlx')) : '规则参谋',
          r.tenant ? ('租户 ' + r.tenant) : '',
          r.at || '',
        ].filter(Boolean).join(' · ');
        if (pending) pending.remove();
        appendBubble('bot', reply, meta);
        hist.push({ role: 'assistant', content: reply });
        renderActions(r.actions || []);
      } catch (e) {
        if (pending) pending.remove();
        appendBubble('bot', e.message || '许愿失败');
        if (err) err.textContent = e.message || '失败';
      }
    };

    const loadCtx = async (silent) => {
      try {
        const ctx = await api('/api/wish-pool/context');
        paintShell(ctx);
        if (!silent) {
          appendBubble('bot', `已接入「${ctx.tenant || '本租户'}」经营上下文。可以说出今天的困惑，或点快捷许愿。`);
        }
      } catch (e) {
        paintShell({});
        if ($('wishErr')) $('wishErr').textContent = e.message || '上下文加载失败';
      }
    };

    body.innerHTML = '<div class="card"><h3>' + (title || '许愿池') + '</h3><div class="empty">加载中…</div></div>';
    await loadCtx(false);
  }

  async function renderSmartAdvisor(body, title, nav, seq) {
    const paint = async () => {
      const my = String(seq != null ? seq : (body.dataset.loadSeq || ''));
      body.innerHTML = '<div class="card"><h3>' + (title || '经营参谋') + '</h3><div class="empty">加载中…</div></div>';
      let j;
      try {
        j = await api('/api/advisor');
      } catch (e) {
        if (body.dataset.loadSeq !== my) return;
        body.innerHTML = `<div class="card empty">${e.message || '加载失败'}</div>`;
        return;
      }
      if (body.dataset.loadSeq !== my) return;
      const lights = j.traffic_lights || {};
      const cov = j.report_coverage || {};
      const listBlock = (items, emptyTxt) => {
        const arr = items || [];
        if (!arr.length) return `<div class="empty">${emptyTxt}</div>`;
        return `<ul class="smart-bullets">${arr.map((it) => {
          if (typeof it === 'string') return `<li>${it}</li>`;
          const lv = it.level ? `<span class="advisor-lv">${it.level}</span> ` : '';
          const own = it.owner ? `<div class="m">责任：${it.owner}</div>` : '';
          return `<li><div class="t">${lv}${it.title || ''}</div><div class="m">${it.detail || ''}</div>${own}</li>`;
        }).join('')}</ul>`;
      };
      const cb = j.cursor_brief;
      let cursorHtml = '<div class="empty">Cursor 正式简报尚未写入；下面是系统规则引擎的初步判断。投喂数据后对 Cursor 说「更新经营参谋」即可刷新。</div>';
      if (cb) {
        if (cb.format === 'markdown' || cb.body) {
          cursorHtml = `<div class="advisor-cursor"><div class="t">${cb.title || 'Cursor 简报'}</div>
            <div class="m">${cb._mtime || cb.mtime || ''} · ${cb.by || 'Cursor'}</div>
            <pre class="advisor-pre">${(cb.body || cb.summary || '').slice(0, 4000)}</pre></div>`;
        } else {
          cursorHtml = `<div class="advisor-cursor"><div class="t">${cb.title || 'Cursor 简报'}</div>
            <div class="m">${cb.written_at || cb._mtime || ''} · ${cb.by || 'Cursor'}</div>
            <p>${cb.summary || ''}</p>
            <h5>策略</h5>${listBlock(cb.strategy, '—')}
            <h5>人员</h5>${listBlock(cb.people, '—')}
            <h5>薪酬</h5>${listBlock(cb.payroll, '—')}
          </div>`;
        }
      }
      const inbox = j.inbox || [];
      body.innerHTML = `<div class="smart-page">
        <div class="smart-hd">
          <div>
            <h3>${title}</h3>
            <p class="smart-sub">Cursor 主维护 · ERP + 工作汇报 + 微信投喂 → 给老板与管理层的初步判断</p>
          </div>
          <button type="button" class="btn-ghost" id="webAdvRefresh">刷新</button>
        </div>
        ${j._redacted ? `<div class="smart-hint" style="margin-bottom:8px">${j._redact_note || '已脱敏'}</div>` : ''}
        ${smartKpiHtml([
          { label: '红灯', value: String(lights.red || 0) },
          { label: '黄灯', value: String(lights.yellow || 0) },
          { label: '近14天汇报人数', value: String(cov.active_count || 0) },
          { label: '发薪日', value: j.pay_date || '—' },
        ])}
        <div class="smart-seal-grid" style="margin-top:12px">
          <div class="card">
            <h4>经营策略</h4>
            ${listBlock(j.strategy, '暂无策略建议')}
          </div>
          <div class="card">
            <h4>人员建议</h4>
            ${listBlock(j.people, '暂无人员建议')}
          </div>
        </div>
        <div class="card" style="margin-top:12px">
          <h4>薪酬 / 资金建议</h4>
          ${listBlock(j.payroll, '暂无薪酬建议（或已脱敏）')}
        </div>
        <div class="card" style="margin-top:12px">
          <h4>今日必决</h4>
          ${listBlock((j.must_decide_today || []).map((d) => ({
            level: d.severity, title: d.title, detail: (d.reason || '') + ' → ' + (d.action || ''), owner: d.owner
          })), '暂无必决项')}
        </div>
        <div class="card" style="margin-top:12px">
          <h4>Cursor 正式简报</h4>
          ${cursorHtml}
        </div>
        <div class="card" style="margin-top:12px">
          <h4>参谋 Agent（可执行工具）</h4>
          <p class="smart-hint">学自 GenOffice：先调 ERP 工具再说话。例：「超期应收」「库存紧张吗」「谁没交汇报」「今天经营概况」</p>
          <input id="webAdvAgentQ" placeholder="用一句话问经营问题…" style="width:100%;margin:8px 0;padding:8px 10px;border:1px solid var(--gjp-line);border-radius:6px"/>
          <div class="smart-actions">
            <button type="button" class="btn-red" id="webAdvAgentRun">跑一轮工具</button>
          </div>
          <pre class="advisor-pre" id="webAdvAgentOut" style="margin-top:8px;min-height:2.5em">尚未运行</pre>
        </div>
        <div class="card" style="margin-top:12px">
          <h4>投喂经营 / 微信汇报</h4>
          <p class="smart-hint">把群里的工作汇报或一段经营说明粘贴过来；Cursor 会拿来更新判断。</p>
          <input id="webAdvTitle" placeholder="标题（可选，如：销售群7.26汇报）" style="width:100%;margin:8px 0;padding:8px 10px;border:1px solid var(--gjp-line);border-radius:6px"/>
          <textarea id="webAdvText" rows="6" placeholder="粘贴微信文字或经营说明…" style="width:100%;padding:10px;border:1px solid var(--gjp-line);border-radius:6px;resize:vertical"></textarea>
          <div class="smart-actions" style="margin-top:8px">
            <button type="button" class="btn-red" id="webAdvFeed">提交投喂</button>
            <button type="button" class="btn-ghost" id="webAdvCmd">打开司令台</button>
          </div>
          <div class="smart-ok" id="webAdvMsg"></div>
          <div class="smart-err" id="webAdvErr"></div>
          <h5 style="margin-top:12px">最近投喂</h5>
          ${inbox.length ? `<ul class="smart-bullets">${inbox.map((f) => `<li><div class="t">${f.name}</div><div class="m">${f.mtime} · ${(f.preview || '').slice(0, 80)}</div></li>`).join('')}</ul>` : '<div class="empty">还没有投喂，先粘贴一段试试</div>'}
        </div>
      </div>`;
      $('webAdvRefresh').onclick = () => paint();
      $('webAdvCmd').onclick = () => openSmartModule({ module: 'command', title: '司令台' });
      if ($('webAdvAgentRun')) {
        $('webAdvAgentRun').onclick = async () => {
          const out = $('webAdvAgentOut');
          const q = (($('webAdvAgentQ') && $('webAdvAgentQ').value) || '').trim() || '今天经营概况';
          if (out) out.textContent = '执行中…';
          try {
            const r = await api('/api/advisor/agent', {
              method: 'POST',
              body: JSON.stringify({ text: q }),
            });
            if (!r.ok && r.error) throw new Error(r.error);
            const bits = [r.text || ''];
            if (r.verify) bits.push('\n[校验] ' + r.verify);
            if (out) out.textContent = bits.join('\n');
          } catch (e) {
            if (out) out.textContent = e.message || 'Agent 失败';
          }
        };
      }
      $('webAdvFeed').onclick = async () => {
        $('webAdvMsg').textContent = '';
        $('webAdvErr').textContent = '';
        const text = ($('webAdvText').value || '').trim();
        if (!text) { $('webAdvErr').textContent = '请先粘贴内容'; return; }
        try {
          const r = await api('/api/advisor/feed', {
            method: 'POST',
            body: JSON.stringify({
              text,
              title: ($('webAdvTitle').value || '').trim(),
              kind: 'wechat',
            }),
          });
          if (!r.ok && r.error) throw new Error(r.error);
          $('webAdvMsg').textContent = r.parsed_count
            ? `已收下，并识别出 ${r.parsed_count} 人的汇报条目`
            : '已收下，等 Cursor 更新经营参谋';
          $('webAdvText').value = '';
          await paint();
        } catch (e) {
          $('webAdvErr').textContent = e.message || '提交失败';
        }
      };
    };
    await paint();
  }

  async function renderSmartCommand(body, title, nav) {
    // 概况全量 overview 很慢；司令台只用轻量 KPI，避免一直「加载中」
    let ov = {};
    let todo = {};
    try {
      const light = Promise.all([
        api('/api/erp/overview?period=month&lite=1').catch(() => api('/api/erp/overview?period=month')),
        api('/api/todo/summary').catch(() => ({})),
      ]);
      const timed = new Promise((resolve) => setTimeout(() => resolve('timeout'), 4000));
      const raced = await Promise.race([light.then((v) => ({ v })), timed.then((t) => ({ t }))]);
      if (raced.v) {
        ov = raced.v[0] || {};
        todo = raced.v[1] || {};
      } else {
        // 超时仍画出可用壳，后台补数
        light.then((v) => {
          try {
            if (document.getElementById('webCmdRefresh')) renderSmartCommand(body, title, nav);
          } catch (_) { /* ignore */ }
        });
      }
    } catch (e) {
      body.innerHTML = `<div class="card empty">司令台：${e.message || '加载失败'}</div>`;
      return;
    }
    const t = ov.todos || {};
    const k = ov.kpi || {};
    const pend = (todo.pending_approve != null ? todo.pending_approve : todo.pending) || 0;
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3><p class="smart-sub">${nav.blurb || '今日必决'}</p></div>
        <button type="button" class="btn-ghost" id="webCmdRefresh">刷新</button></div>
      ${smartKpiHtml([
        { label: '待我审批', value: String(pend) },
        { label: '今日草稿待过账', value: String(t.pending_review || t.draft_today || 0) },
        { label: '库存预警', value: String(t.low_stock || t.notify_me || 0) },
        { label: '本月利润', value: money(k.profit != null ? k.profit : ov.profit_amt) },
      ])}
      <div class="smart-actions" style="margin-top:12px">
        <button type="button" class="btn-red" id="webCmdTodo">去待办</button>
        <button type="button" class="btn-ghost" id="webCmdWish">许愿池</button>
        <button type="button" class="btn-ghost" id="webCmdAdvisor">经营参谋</button>
        <button type="button" class="btn-ghost" id="webCmdAudit">去审核中心</button>
        <button type="button" class="btn-ghost" id="webCmdStock">库存预警</button>
        <button type="button" class="btn-ghost" id="webCmdQuote">智能报价</button>
        <button type="button" class="btn-ghost" id="webCmdSlow">滞销舱</button>
        <button type="button" class="btn-ghost" id="webCmdOv">经营概况</button>
      </div>
      <div class="card" style="margin-top:12px">
        <h4>今日必决建议</h4>
        <ul class="smart-bullets">
          <li>${pend > 0 ? `有 <strong>${pend}</strong> 条审批等你拍板` : '审批队列清空'}</li>
          <li>${(t.pending_review || 0) > 0 ? `有 <strong>${t.pending_review || t.draft_today}</strong> 张今日草稿待过账` : '今日草稿已清'}</li>
          <li>${(t.low_stock || 0) > 0 ? `库存预警 <strong>${t.low_stock}</strong> 条，建议补货` : '库存预警正常'}</li>
        </ul>
      </div>
    </div>`;
    if ($('webCmdRefresh')) $('webCmdRefresh').onclick = () => openSmartModule(nav);
    if ($('webCmdTodo')) $('webCmdTodo').onclick = () => openSmartModule({ module: 'todo', title: '我的待办' });
    if ($('webCmdWish')) $('webCmdWish').onclick = () => openSmartModule({ module: 'wish_pool', title: '许愿池' });
    if ($('webCmdAdvisor')) $('webCmdAdvisor').onclick = () => openSmartModule({ module: 'advisor', title: '经营参谋' });
    if ($('webCmdAudit')) $('webCmdAudit').onclick = () => { ensureTab('home', '我的工作台'); showTab('home'); };
    if ($('webCmdStock')) $('webCmdStock').onclick = () => openItem({ id: 'stock_warning', title: '库存预警', status: 'live' });
    if ($('webCmdQuote')) $('webCmdQuote').onclick = () => openSmartModule({ module: 'smart_quote', title: '智能报价', id: 'smart_quote' });
    if ($('webCmdSlow')) $('webCmdSlow').onclick = () => openSmartModule({ module: 'smart_slow', title: '滞销驾驶舱', id: 'smart_slow' });
    if ($('webCmdOv')) $('webCmdOv').onclick = () => { ensureTab('overview', '概况'); showTab('overview'); refreshOverview(); };
  }

  async function renderSmartOrg(body, title, nav) {
    const [ops, contacts] = await Promise.all([
      api('/api/erp/biz-report?kind=operators').catch(() => ({ rows: [] })),
      api('/api/contacts').catch(() => ({ sections: [] })),
    ]);
    const rows = ops.rows || [];
    const sections = contacts.sections || [];
    body.innerHTML = `<div class="smart-page">
      <div class="smart-hd"><div><h3>${title}</h3><p class="smart-sub">${nav.blurb || ''}</p></div>
        <input type="search" id="webOrgQ" placeholder="搜姓名 / 部门 / 岗位" style="min-width:200px;padding:8px 10px;border:1px solid var(--gjp-line);border-radius:6px"/></div>
      <div class="page-subtabs" id="webOrgTabs">
        <button type="button" class="on" data-org="ops">操作员花名册</button>
        <button type="button" data-org="book">通讯录</button>
      </div>
      <div id="webOrgOps" class="card" style="padding:0;overflow:hidden">
        <div class="table-wrap"><table class="gjp"><thead><tr><th>姓名</th><th>部门</th><th>岗位</th></tr></thead>
        <tbody id="webOrgOpsBody">${rows.map((r) => `<tr><td>${r.name || ''}</td><td>${r.dept || ''}</td><td>${r.roles || r.role || ''}</td></tr>`).join('') || '<tr><td colspan="3" class="empty">暂无</td></tr>'}
        </tbody></table></div>
      </div>
      <div id="webOrgBook" class="card" style="display:none"></div>
    </div>`;
    const renderBook = (q) => {
      const qq = (q || '').trim();
      const html = [];
      sections.forEach((sec) => {
        const people = (sec.people || []).filter((p) => {
          if (!qq) return true;
          const blob = `${p.name} ${(p.roles || []).join(' ')} ${p.note || ''}`;
          return blob.includes(qq);
        });
        if (!people.length) return;
        html.push(`<h4>${sec.dept || ''}</h4>`);
        people.forEach((p) => {
          html.push(`<div class="smart-list-item"><div class="t">${p.name || ''}</div>
            <div class="m">${(p.roles || []).join('、')}${p.note ? ' · ' + p.note : ''}</div></div>`);
        });
      });
      $('webOrgBook').innerHTML = html.join('') || '<div class="empty">没有匹配的人</div>';
    };
    renderBook('');
    $('webOrgTabs').onclick = (e) => {
      const b = e.target.closest('button[data-org]');
      if (!b) return;
      document.querySelectorAll('#webOrgTabs button').forEach((x) => x.classList.toggle('on', x === b));
      const book = b.dataset.org === 'book';
      $('webOrgOps').style.display = book ? 'none' : '';
      $('webOrgBook').style.display = book ? '' : 'none';
    };
    $('webOrgQ').oninput = () => {
      const q = $('webOrgQ').value;
      if ($('webOrgBook').style.display !== 'none') renderBook(q);
      else {
        const ql = q.trim().toLowerCase();
        $('webOrgOpsBody').innerHTML = rows
          .filter((r) => !ql || `${r.name}${r.dept}${r.roles || r.role || ''}`.toLowerCase().includes(ql))
          .map((r) => `<tr><td>${r.name || ''}</td><td>${r.dept || ''}</td><td>${r.roles || r.role || ''}</td></tr>`)
          .join('') || '<tr><td colspan="3" class="empty">无匹配</td></tr>';
      }
    };
  }

  async function openDocDetail(id) {
    const j = await api('/api/erp/docs/' + id);
    if (!j.ok) { alert(j.error || '打不开'); return; }
    const d = j.doc || {};
    _docDetailReturnTab = activeTab || '';
    syncDocDetailNav(id);
    const dtype = d.doc_type || '';
    const isOrder = dtype === 'po' || dtype === 'so';
    const typeShort = (d.type_label || '').split('（')[0] || '单据';
    ensureTab('docDetail', typeShort + '详情');
    showTab('docDetail');
    $('docDetailTitle').textContent = d.doc_no || typeShort;
    const lines = (d.lines || []).map((ln, i) => {
      const disc = ln.discount != null ? Number(ln.discount) : 1;
      const dprice = ln.discount_price != null ? Number(ln.discount_price) : Number(ln.price || 0) * disc;
      const amt = ln.amount != null ? Number(ln.amount) : Number(ln.qty || 0) * dprice;
      const wh = ln.warehouse || d.warehouse || '';
      return `<tr><td>${i + 1}</td><td>${ln.sku || ''}</td><td>${ln.product_name || ln.name || ''}</td><td>${wh}</td><td>${ln.unit || ''}</td><td>${ln.qty}</td><td>${money(ln.price)}</td><td>${disc}</td><td>${money(dprice)}</td><td>${money(amt)}</td></tr>`;
    }).join('');
    const sumAmt = (d.lines || []).reduce((s, ln) => s + Number(ln.amount != null ? ln.amount : (ln.qty || 0) * (ln.price || 0)), 0);
    const stockHint = (dtype === 'so' || dtype === 'po')
      ? '订单不影响库存，确认后转销售单/进货单才动库存。'
      : (dtype === 'outbound' ? '销售单过账后按明细仓库扣减库存。'
        : (dtype === 'inbound' ? '进货单过账后按明细仓库增加库存。'
          : (dtype === 'sales_return' ? '销售退货过账后增加库存。'
            : (dtype === 'purchase_return' ? '进货退货过账后扣减库存。' : ''))));
    const convertBtn = (dtype === 'so' && canWriteDocType('outbound') && d.can_convert !== false && d.status === 'confirmed' && (d.convert_remaining_qty == null || Number(d.convert_remaining_qty) > 0))
      ? `<button type="button" class="btn-red" id="btnSoToOut" style="margin-left:8px">销售订单转销售单${d.convert_remaining_qty != null ? '（剩'+d.convert_remaining_qty+'）' : ''}</button>`
      : ((dtype === 'po' && canWriteDocType('inbound') && d.can_convert !== false && d.status === 'confirmed' && (d.convert_remaining_qty == null || Number(d.convert_remaining_qty) > 0))
        ? `<button type="button" class="btn-red" id="btnPoToIn" style="margin-left:8px">进货订单转进货单${d.convert_remaining_qty != null ? '（剩'+d.convert_remaining_qty+'）' : ''}</button>` : '');
    const editBtn = (d.status === 'draft' && canWriteDocType(dtype))
      ? `<button type="button" class="btn-ghost" id="btnDocEdit">编辑</button>`
      : '';
    const confirmBtn = (d.status === 'draft' && canWriteDocType(dtype))
      ? `<button type="button" class="btn-red" id="btnDocConfirm">过账</button>`
      : '';
    const voidBtn = (d.status === 'draft' && canWriteDocType(dtype) && dtype !== 'so' && dtype !== 'po')
      ? `<button type="button" class="btn-ghost" id="btnDocVoid" style="margin-left:8px">作废</button>`
      : '';
    const redBtn = (d.status === 'confirmed' && canWriteDocType(dtype)
      && !['so', 'po'].includes(dtype)
      && !['已红冲', '红冲单'].includes(String(d.gjp_state || ''))
      && ['outbound','inbound','sales_return','purchase_return','other_in','other_out','stock_adjust','receipt','payment','other_expense','other_income','pre_receipt','pre_payment','acct_adjust','writeoff'].includes(dtype))
      ? `<button type="button" class="btn-ghost" id="btnDocRed" style="margin-left:8px">红冲</button>`
      : '';
    const recallBtn = ((dtype === 'so' || dtype === 'po') && d.status === 'confirmed' && canWriteDocType(dtype))
      ? `<button type="button" class="btn-ghost" id="btnDocRecall" style="margin-left:8px">弃审</button>` : '';
    // 退货只挂正式单（进货单/销售单）；订单是合同，不能直接退
    const returnBtn = ((((dtype === 'outbound') && canWriteDocType('sales_return'))
      || ((dtype === 'inbound') && canWriteDocType('purchase_return')))
      && d.status === 'confirmed'
      && !['已红冲', '红冲单'].includes(String(d.gjp_state || '')))
      ? `<button type="button" class="btn-ghost" id="btnDocReturn" style="margin-left:8px">退货</button>` : '';
    const forceDelBtn = ((dtype === 'so' || dtype === 'po') && canWriteDocType(dtype))
      ? `<button type="button" class="btn-ghost" id="btnDocForceDel" style="margin-left:8px">强制删除</button>` : '';
    const forceDoneBtn = ((dtype === 'so' || dtype === 'po') && d.status === 'confirmed' && d.gjp_state !== '已完成' && canWriteDocType(dtype))
      ? `<button type="button" class="btn-ghost" id="btnDocForceDone" style="margin-left:8px">强制完成</button>` : '';
    const copyBtn = canWriteDocType(dtype)
      ? `<button type="button" class="btn-ghost" id="btnDocCopy" style="margin-left:8px">复制草稿</button>` : '';
    const whLine = d.warehouse_to
      ? `<div><b>出仓→入仓</b> ${d.warehouse || '—'} → ${d.warehouse_to}</div>`
      : `<div><b>默认仓</b> ${d.warehouse || '—'} <span style="color:#94a3b8;font-size:12px">（明细可分仓）</span></div>`;
    const priceHead = (dtype === 'po' || dtype === 'inbound' || dtype === 'purchase_return')
      ? '进货单价' : '折前单价';
    const emptyMsg = (d.lines || []).length
      ? ''
      : `<tr><td colspan="10"><div class="empty">暂无明细${isBossOwner() ? ' · 点「编辑」补录，或 ' + appBrand() + '→吸收管家婆' : ' · 点「编辑」补录'}</div></td></tr>`;
    const orderFlowHint = (dtype === 'so' || dtype === 'po') && isBossOwner()
      ? `<p class="gjp-dev-only doc-hint">订单是<strong>合同/意向</strong>：草稿 → 已过账 → 部分调用 → 已完成。</p>`
      : '';
    const billHint = ['outbound','inbound','sales_return','purchase_return'].includes(dtype) && isBossOwner()
      ? `<p class="gjp-dev-only doc-hint"><b>退货</b>＝真退货；<b>红冲</b>＝开错对冲留痕。</p>`
      : '';
    const childBills = (dtype === 'so' || dtype === 'po') ? (d.child_bills || []) : [];
    const childHint = childBills.length
      ? `<p style="color:#b45309;font-size:13px">已转出正式单 ${childBills.length} 张：${
          childBills.map((c) =>
            `<button type="button" class="link child-bill-jump" data-id="${c.id}">${c.doc_no || c.id}</button>`
          ).join('、')
        }（房子还在，不能弃审/删订单；点编号打开正式单）</p>`
      : '';
    const isStockBill = ['inbound', 'outbound', 'sales_return', 'purchase_return'].includes(dtype);
    const wireDocChrome = () => {
      if (d.partner_id) {
        const kind = partnerIsSupplier(dtype) ? 'supplier' : 'customer';
        api('/api/erp/partners?kind=' + kind + '&limit=800').then((pj) => {
          const hit = (pj.rows || []).find((x) => Number(x.id) === Number(d.partner_id));
          const el = $('docPartnerBal');
          if (hit && el) el.textContent = money(hit.balance || 0);
        }).catch(() => {});
      }
      if ($('btnDocPrev')) {
        $('btnDocPrev').onclick = () => {
          if (_docDetailNav.idx > 0) openDocDetail(_docDetailNav.ids[_docDetailNav.idx - 1]);
        };
      }
      if ($('btnDocNext')) {
        $('btnDocNext').onclick = () => {
          if (_docDetailNav.idx >= 0 && _docDetailNav.idx < _docDetailNav.ids.length - 1) {
            openDocDetail(_docDetailNav.ids[_docDetailNav.idx + 1]);
          }
        };
      }
      if ($('btnDocBackList')) $('btnDocBackList').onclick = () => docDetailBack();
      if ($('btnDocClose')) $('btnDocClose').onclick = () => docDetailBack();
      if ($('btnDocOpLog')) {
        $('btnDocOpLog').onclick = () => openDocOperationLog(id).catch((e) => toast(e.message || '日志失败', 'err'));
      }
      if ($('btnDocShareFoot')) {
        $('btnDocShareFoot').onclick = () => shareDocById(id).catch((e) => toast(e.message || '分享失败', 'err'));
      }
      if ($('btnDocNewSame')) {
        $('btnDocNewSame').onclick = () => openNewDoc(dtype).catch((e) => toast(e.message || '开单失败', 'err'));
      }
      if ($('btnDocPayment')) {
        $('btnDocPayment').onclick = () => openPaymentFromPurchaseBill(id).catch((e) => toast(e.message || '付款失败', 'err'));
      }
      if ($('btnDocReceipt')) {
        $('btnDocReceipt').onclick = () => openReceiptFromSalesBill(id).catch((e) => toast(e.message || '收款失败', 'err'));
      }
      if ($('btnDocShipSave')) {
        $('btnDocShipSave').onclick = async () => {
          const j2 = await api('/api/erp/docs/shipping', {
            method: 'POST',
            body: JSON.stringify({
              id,
              logistics_name: ($('docShipLogistics') && $('docShipLogistics').value) || '',
              waybill_no: ($('docShipWaybill') && $('docShipWaybill').value) || '',
              shipping: {
                cod_partner: ($('docShipCodPartner') && $('docShipCodPartner').value) || '',
                cod_amt: Number(($('docShipCodAmt') && $('docShipCodAmt').value) || 0),
                cod_fee: Number(($('docShipCodFee') && $('docShipCodFee').value) || 0),
                receiver: ($('docShipReceiver') && $('docShipReceiver').value) || '',
                receiver_phone: ($('docShipPhone') && $('docShipPhone').value) || '',
                receiver_region: ($('docShipRegion') && $('docShipRegion').value) || '',
                receiver_address: ($('docShipAddress') && $('docShipAddress').value) || '',
              },
            }),
          });
          if (!j2.ok) { toast(j2.error || '保存失败', 'err'); return; }
          toast('物流信息已保存');
          openDocDetail(id);
        };
      }
      if ($('btnDocShipFromRemark')) {
        $('btnDocShipFromRemark').onclick = () => {
          const wb = $('btnDocShipFromRemark').dataset.wb || '';
          if ($('docShipWaybill') && wb) $('docShipWaybill').value = wb;
          toast('已填入备注里的运单号，点「保存」写入');
        };
      }
      wireFourFlowUploads(id);
      document.querySelectorAll('.doc-attach-dl').forEach((b) => {
        b.onclick = async () => {
          const fid = b.dataset.file;
          const j2 = await api('/api/erp/docs/' + id + '/attach/' + fid);
          if (!j2.ok) { toast(j2.error || '下载失败', 'err'); return; }
          const bin = atob(j2.content_b64 || '');
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          const blob = new Blob([arr], { type: j2.mime || 'application/octet-stream' });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = j2.name || '附件';
          a.click();
          URL.revokeObjectURL(a.href);
        };
      });
      document.querySelectorAll('.doc-attach-del').forEach((b) => {
        b.onclick = async () => {
          if (!confirm('删除该附件？')) return;
          const j2 = await api('/api/erp/docs/attach/delete', {
            method: 'POST',
            body: JSON.stringify({ id, file_id: b.dataset.file }),
          });
          if (!j2.ok) { toast(j2.error || '删除失败', 'err'); return; }
          toast('已删除');
          openDocDetail(id);
        };
      });
      document.querySelectorAll('.bill-ref-jump').forEach((b) => {
        b.onclick = async () => {
          const cid = Number(b.dataset.id || 0);
          if (cid > 0) {
            openDocDetail(cid);
            return;
          }
          const no = b.dataset.no;
          if (!no) return;
          try {
            const q = await api('/api/erp/docs?q=' + encodeURIComponent(no) + '&limit=5');
            const hit = (q.rows || []).find((r) => String(r.doc_no) === String(no)) || (q.rows || [])[0];
            if (hit) openDocDetail(hit.id);
            else toast('未找到关联单 ' + no, 'err');
          } catch (e) {
            toast(e.message || '打开失败', 'err');
          }
        };
      });
      const moreBtn = $('btnDocMore') || document.querySelector('#docDetailBody .doc-more-btn');
      if (moreBtn) {
        moreBtn.onclick = (e) => {
          e.stopPropagation();
          toggleFloatingMoreMenu(moreBtn, '.doc-more-menu');
        };
      }
      document.querySelectorAll('#docDetailBody .doc-more-menu [data-act]').forEach((b) => {
        b.onclick = async (e) => {
          e.stopPropagation();
          closeFloatingMoreMenus();
          const act = b.dataset.act;
          if (act === 'export') { toast('导出：请用列表「导出列表」'); return; }
          if (act === 'label-print') {
            printProductLabels(id).catch((err) => toast(err.message || '标签打印失败', 'err'));
            return;
          }
          if (act === 'share') {
            shareDocById(id).catch((err) => toast(err.message || '分享失败', 'err'));
            return;
          }
          if (act === 'copy') {
            const btn = $('btnDocCopy');
            if (btn) btn.click();
            return;
          }
          if (act === 'force-edit') {
            if (d.status === 'draft') openDocEdit(d);
            else toast('已过账单请先「红冲」再重开；草稿可直接编辑');
            return;
          }
          if (act === 'force-delete') {
            const btn = $('btnDocForceDel');
            if (btn) btn.click();
            else await runForceDeleteDoc(id, { afterOk: () => { showTab('docs'); loadDocs(); refreshHome(); } });
            return;
          }
          if (act === 'red') {
            const btn = $('btnDocRed');
            if (btn) btn.click();
          }
        };
      });
    };
    if (isOrder) {
      $('docDetailBody').innerHTML = buildGjpOrderDetailHtml(d, id);
      wireDocChrome();
    } else if (isStockBill) {
      $('docDetailBody').innerHTML = buildGjpBillDetailHtml(d, id);
      wireDocChrome();
      if ($('btnDocLinkQuery')) {
        $('btnDocLinkQuery').onclick = () => {
          openDocLinkQuery(id).catch((e) => toast(e.message || '联查失败', 'err'));
        };
      }
    } else {
    $('docDetailBody').innerHTML = `
      <div class="doc-action-bar">
        <span class="${statusCls(d.gjp_state || d.status)}">${statusText(d.status, d)}</span>
        ${confirmBtn}${editBtn}${convertBtn}${returnBtn}${redBtn}${recallBtn}${forceDoneBtn}${copyBtn}${forceDelBtn}${voidBtn}
        <button type="button" class="btn-ghost" id="btnDocPrint">打印</button>
        <button type="button" class="btn-ghost" id="btnDocReload">刷新</button>
      </div>
      <div class="doc-meta" id="docPrintArea">
        <div><b>业务日期</b> ${d.doc_date || '—'}</div>
        <div><b>业务员</b> ${d.salesman || d.salesperson || d.created_by || '—'}</div>
        <div><b>类型</b> ${(d.type_label || '').split('（')[0]}</div>
        <div><b>客户/供应商</b> ${d.partner_name || '—'}</div>
        ${whLine}
        <div><b>订货/单据金额</b> ${money(d.total_amt)}</div>
        <div><b>明细合计</b> ${money(sumAmt || d.total_amt)}</div>
        <div><b>备注</b> ${d.remark || '—'}</div>
      </div>
      <p class="doc-hint-muted">金额 = 数量 × 折后单价；折扣为系数（如 0.95 = 95 折）。折后单价与金额均可改，改后会反算写入合同。</p>
      ${orderFlowHint}
      ${billHint}
      ${childHint}
      ${stockHint ? `<p class="doc-hint-muted">${stockHint}</p>` : ''}
      <div class="table-wrap" style="margin-top:12px">
        <table class="gjp"><thead><tr><th>#</th><th>商品编号</th><th>商品名称</th><th>仓库</th><th>单位</th><th>数量</th><th>${priceHead}</th><th>折扣</th><th>折后单价</th><th>金额(元)</th></tr></thead>
        <tbody>${lines || emptyMsg}</tbody></table>
      </div>`;
    }
    const reload = $('btnDocReload');
    if (reload) reload.onclick = () => openDocDetail(id);
    const btnPrint = $('btnDocPrint');
    if (btnPrint) btnPrint.onclick = () => window.print();
    document.querySelectorAll('.child-bill-jump').forEach((b) => {
      b.onclick = () => openDocDetail(Number(b.dataset.id));
    });
    if ($('btnDocLinkQuery') && isOrder) {
      $('btnDocLinkQuery').onclick = () => {
        openDocLinkQuery(id).catch((e) => toast(e.message || '联查失败', 'err'));
      };
    }
    const btnEdit = $('btnDocEdit');
    if (btnEdit) btnEdit.onclick = () => openDocEdit(d);
    const btnConfirm = $('btnDocConfirm');
    if (btnConfirm) {
      btnConfirm.onclick = async () => {
        const dt = d.doc_type || '';
        let msg = '确认过账？';
        if (['outbound','inbound','sales_return','purchase_return','other_in','other_out','stock_adjust','stock_transfer','stock_check'].includes(dt)) {
          msg = '确认过账？将按规则变动库存（实际库存）。';
        } else if (['so','po'].includes(dt)) {
          msg = '确认订单？只改订单状态，不会变动库存。';
        } else if (['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(dt)) {
          msg = '确认过账？登记收付款/费用/凭证，不直接改库存。';
        }
        if (!confirm(msg)) return;
        btnConfirm.disabled = true;
        const oldLab = btnConfirm.textContent;
        btnConfirm.textContent = '过账中…';
        try {
          const j = await confirmDocWithOsGates(d.id);
          if (!j.ok) {
            toast(j.error || '过账失败', 'err');
            btnConfirm.disabled = false;
            btnConfirm.textContent = oldLab;
            return;
          }
          toast('已过账');
          openDocDetail(d.id);
          refreshHome();
        } catch (e) {
          toast(e.message || '过账失败', 'err');
          btnConfirm.disabled = false;
          btnConfirm.textContent = oldLab;
        }
      };
    }
    const btnVoid = $('btnDocVoid');
    if (btnVoid) {
      btnVoid.onclick = async () => {
        if (!confirm('确认作废本草稿？已过账单请用「红冲」，不要作废。')) return;
        const j = await api('/api/erp/docs/void', { method: 'POST', body: JSON.stringify({ id: d.id }) });
        if (!j.ok) { toast(j.error || '作废失败', 'err'); return; }
        toast('已作废');
        openDocDetail(d.id);
        refreshHome();
      };
    }
    const btnRed = $('btnDocRed');
    if (btnRed) {
      btnRed.onclick = async () => {
        if (!confirm('红冲本单？\n生成红字对冲单并过账，原单标「已红冲」成对留痕。\n客户真退货请点「退货」，不要红冲。')) return;
        btnRed.disabled = true;
        try {
          const j = await api('/api/erp/docs/red-storno', { method: 'POST', body: JSON.stringify({ id: d.id }) });
          if (!j.ok) { toast(j.error || '红冲失败', 'err'); btnRed.disabled = false; return; }
          toast('已红冲 → ' + (j.red && j.red.doc_no));
          openDocDetail(j.red.id);
          refreshHome();
        } catch (e) {
          toast(e.message || '红冲失败', 'err');
          btnRed.disabled = false;
        }
      };
    }
    const btnRecall = $('btnDocRecall');
    if (btnRecall) {
      btnRecall.onclick = async () => {
        try {
          if (!confirm('弃审？回到草稿后可修改再过账。')) {
            toast('已取消');
            return;
          }
          btnRecall.disabled = true;
          const oldLab = btnRecall.textContent;
          btnRecall.textContent = '弃审中…';
          const j = await api('/api/erp/docs/recall', { method: 'POST', body: JSON.stringify({ id: d.id }) });
          if (!j.ok) {
            if (handleOrderHouseApiResult(j)) {
              btnRecall.disabled = false;
              btnRecall.textContent = oldLab;
              return;
            }
            toast(j.error || '弃审失败', 'err');
            btnRecall.disabled = false;
            btnRecall.textContent = oldLab;
            return;
          }
          toast('已弃审为草稿');
          openDocDetail(d.id);
          refreshHome();
        } catch (e) {
          toast((e && e.message) || '弃审失败', 'err');
          btnRecall.disabled = false;
          btnRecall.textContent = '弃审';
        }
      };
    }
    const btnReturn = $('btnDocReturn');
    if (btnReturn) {
      btnReturn.onclick = async () => {
        const qtys = await promptReturnOrder(d);
        if (qtys == null) return;
        btnReturn.disabled = true;
        try {
          const j = await api('/api/erp/docs/return-from-order', {
            method: 'POST',
            body: JSON.stringify({ id: d.id, convert_qtys: Object.keys(qtys).length ? qtys : undefined }),
          });
          if (!j.ok) { toast(j.error || '退货失败', 'err'); btnReturn.disabled = false; return; }
          toast('退货单已过账 ' + (j.doc && j.doc.doc_no));
          openDocDetail(j.doc.id);
          refreshHome();
        } catch (e) {
          toast(e.message || '退货失败', 'err');
          btnReturn.disabled = false;
        }
      };
    }
    const btnForceDel = $('btnDocForceDel');
    if (btnForceDel) {
      btnForceDel.onclick = async () => {
        await runForceDeleteDoc(d.id, {
          afterOk: () => {
            showTab('docs');
            loadDocs();
            refreshHome();
          },
        });
      };
    }
    const btnForce = $('btnDocForceDone');
    if (btnForce) {
      btnForce.onclick = async () => {
        try {
          if (!confirm('强制完成？剩余未转数量将不再允许转单')) {
            toast('已取消');
            return;
          }
          btnForce.disabled = true;
          const oldLab = btnForce.textContent;
          btnForce.textContent = '处理中…';
          const j = await api('/api/erp/docs/force-complete', { method: 'POST', body: JSON.stringify({ id: d.id }) });
          if (!j.ok) {
            toast(j.error || '失败', 'err');
            btnForce.disabled = false;
            btnForce.textContent = oldLab;
            return;
          }
          toast('已强制完成');
          openDocDetail(d.id);
          refreshHome();
        } catch (e) {
          toast((e && e.message) || '强制完成失败', 'err');
          btnForce.disabled = false;
          btnForce.textContent = '强制完成';
        }
      };
    }
    const btnCopy = $('btnDocCopy');
    if (btnCopy) {
      btnCopy.onclick = async () => {
        const j = await api('/api/erp/docs/copy', { method: 'POST', body: JSON.stringify({ id: d.id }) });
        if (!j.ok) { toast(j.error || '复制失败', 'err'); return; }
        toast('已复制为草稿 ' + (j.doc && j.doc.doc_no));
        openDocDetail(j.doc.id);
      };
    }
    const btn = $('btnSoToOut') || $('btnPoToIn');
    if (btn) {
      btn.onclick = async () => {
        const qtys = await promptConvertOrder(d);
        if (qtys == null) return;
        btn.disabled = true;
        btn.textContent = '转换中…';
        try {
          const jdoc = await convertOrderById(d.id, Object.keys(qtys).length ? qtys : undefined);
          openDocDetail(jdoc.id);
          refreshHome();
        } catch (e) {
          alert(e.message || '转换失败');
          btn.disabled = false;
        }
      };
    }
  }

  // —— 事件 ——
  ['mousedown', 'touchstart', 'focus'].forEach((evt) => {
    $('user').addEventListener(evt, () => {
      const s = $('user');
      if (s.options.length && s.options[0].value === '' && !_usersLoading) loadUsers(true).catch(() => {});
    }, { passive: true });
  });
  $('user').addEventListener('change', () => {
    $('loginErr').textContent = '';
    syncLoginPwdBoxForPick();
    tryAutoLoginFromPick();
  });
  if ($('btnLogin')) {
    $('btnLogin').onclick = () => tryAutoLoginFromPick().catch((e) => {
      const err = $('loginErr');
      if (err) {
        err.textContent = e.message || '登录失败';
        err.classList.add('show');
      }
    });
  }
  if ($('password')) {
    $('password').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') tryAutoLoginFromPick();
    });
    $('password').addEventListener('change', () => tryAutoLoginFromPick());
  }
  // 辅助入口已移除（多入口 + 忘记密码 ~ 2026-07-29 老板要求删除）
  if ($('lpRemember')) {
    try {
      $('lpRemember').checked = localStorage.getItem('zzerp.remember') !== '0';
    } catch (_) {}
    $('lpRemember').addEventListener('change', () => {
      try { localStorage.setItem('zzerp.remember', $('lpRemember').checked ? '1' : '0'); } catch (_) {}
    });
  }
  function showLoginErr(msg) {
    const e = $('loginErr');
    if (!e) return;
    e.style.color = '';
    e.textContent = msg || '';
    if (msg) { e.classList.add('show'); } else { e.classList.remove('show'); }
  }
  if ($('btnDocShareClose')) $('btnDocShareClose').onclick = () => closeDocShareModal();
  if ($('btnHouseBlockClose')) $('btnHouseBlockClose').onclick = () => closeHouseBlockModal();
  if ($('btnHouseBlockOk')) $('btnHouseBlockOk').onclick = () => closeHouseBlockModal();
  if ($('houseBlockMask')) {
    $('houseBlockMask').addEventListener('click', (e) => {
      if (e.target === $('houseBlockMask')) closeHouseBlockModal();
    });
  }
  if ($('btnDocShareCopy')) $('btnDocShareCopy').onclick = () => copyDocShareContent().catch((e) => toast(e.message || '复制失败', 'err'));
  if ($('docShareNote')) {
    $('docShareNote').addEventListener('input', () => {
      const n = ($('docShareNote').value || '').length;
      if ($('docShareCount')) $('docShareCount').textContent = Math.min(n, 50) + '/50';
    });
  }
  if ($('docShareMask')) {
    $('docShareMask').addEventListener('click', (e) => {
      if (e.target === $('docShareMask')) closeDocShareModal();
    });
  }
  $('btnLogout').onclick = () => logout();
  document.querySelectorAll('.js-switch-new').forEach((a) => {
    a.addEventListener('click', () => {
      // 新版 /web/ 与本页同源共用 zezong_token / zezong_user，跳转前再写一遍保证免重复登录
      if (token) {
        try { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(USER_KEY, user || ''); } catch (_) { /* ignore */ }
      }
    });
  });
  if ($('btnMobileLogout')) $('btnMobileLogout').onclick = () => logout();
  if ($('btnMobileBack')) $('btnMobileBack').onclick = () => mobileGoBack();
  if ($('btnMobileSearch')) {
    // 手机壳搜索条已常显；旧放大镜钮仅作兜底聚焦
    $('btnMobileSearch').onclick = () => {
      if ($('globalQ')) $('globalQ').focus();
    };
  }
  if ($('btnSearchGo')) {
    $('btnSearchGo').onclick = () => {
      runGlobalSearch().catch((err) => toast(err.message, 'err'));
    };
  }
  if ($('btnOrientLock')) $('btnOrientLock').onclick = () => cycleOrientLock();
  if ($('mobileTabbar')) {
    $('mobileTabbar').onclick = (e) => {
      const b = e.target.closest('.mtab');
      if (!b || !b.dataset.mtab) return;
      switchMobileTab(b.dataset.mtab);
    };
  }
  $('edgeHandle').onclick = () => {
    if (usePhoneShell()) return; // 手机禁用绿色轨柄
    openSide(!sideOpen);
  };
  window.addEventListener('resize', () => {
    syncPhoneShell(false);
    syncLandscapeHint();
    if (!isPhoneShell()) openSide(true);
  });
  /* #19：matchMedia + orientationchange 双通道，避免部分 WebView 只派其一 */
  try {
    window.matchMedia('(orientation: landscape)').addEventListener('change', () => syncLandscapeHint());
  } catch (_) { /* ignore */ }
  window.addEventListener('orientationchange', () => setTimeout(syncLandscapeHint, 120));
  applyOrientLockNative(getOrientLock());
  tryPreferLandscapeOnLoad();
  bindSmartTopbarScroll();
  if ($('msSheetBackdrop')) $('msSheetBackdrop').onclick = () => closeFlyout();
  $('btnFlyoutClose').onclick = () => closeFlyout();
  if ($('btnDemoLogin')) {
    $('btnDemoLogin').onclick = () => {
      // 只选账号，不填口令、不自动登录——口令仅顾问当面告知
      const sel = $('user');
      if (sel) {
        let hit = [...sel.options].find((o) => o.value === 'ceshi' || String(o.textContent).includes('体验'));
        if (!hit) {
          if (sel.options.length && sel.options[0].value === '') sel.innerHTML = '';
          hit = document.createElement('option');
          hit.value = 'ceshi';
          hit.textContent = '体验演示（ceshi）';
          sel.appendChild(hit);
        }
        sel.value = hit.value;
      }
      if ($('password')) {
        $('password').value = '';
        $('password').focus();
      }
      if ($('pwdBox')) $('pwdBox').style.display = '';
      requirePassword = true;
      const err = $('loginErr');
      if (err) {
        err.style.color = '#64748b';
        err.textContent = '已选体验账号，请输入顾问告知的口令后点登录';
        err.classList.add('show');
      }
    };
  }
  if ($('msWizardClose')) $('msWizardClose').onclick = () => closeMsWizard();
  if ($('msWizardBackdrop')) $('msWizardBackdrop').onclick = () => closeMsWizard();
  if ($('msWizardNext')) $('msWizardNext').onclick = () => finishMsWizard().catch((e) => toast(e.message || '失败', 'err'));
  if ($('msWizardPrev')) $('msWizardPrev').onclick = () => { if (_msWizard.step > 1) { _msWizard.step -= 1; paintMsWizardStep(); } };
  if ($('btnFlyoutTitle')) {
    // 对齐管家婆：红字「××业务流程图」可点；暂作收起（流程图页后续可接）
    $('btnFlyoutTitle').onclick = () => closeFlyout();
  }
  if ($('btnHomeOnboard')) {
    $('btnHomeOnboard').onclick = () => openSmartModule({
      module: 'onboard',
      title: '新手入门',
      id: 'svc_guide',
      blurb: '建档案 → 录期初 → 做业务 → 看报表',
    });
  }
  if ($('btnAbsorb')) $('btnAbsorb').onclick = () => runAbsorbGjp();
  if ($('btnSyncGjpData')) $('btnSyncGjpData').onclick = () => runAbsorbGjp();
  if ($('tbAiSmart')) $('tbAiSmart').onclick = (e) => {
    e.stopPropagation();
    toggleTbAiDrop();
  };
  if ($('companyLogo')) {
    $('companyLogo').onclick = (e) => {
      e.preventDefault();
      ensureTab('home', '我的工作台');
      showTab('home');
    };
  }
  document.addEventListener('click', (e) => {
    const wrap = $('tbAiWrap');
    if (!wrap || wrap.contains(e.target)) return;
    closeTbAiDrop();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeTbAiDrop();
  });
  $('periodSeg').onclick = (e) => {
    const b = e.target.closest('button[data-p]');
    if (!b) return;
    period = b.dataset.p;
    document.querySelectorAll('#periodSeg button').forEach((x) => x.classList.toggle('on', x === b));
    refreshHome();
  };
  if ($('ovPeriodSeg')) {
    $('ovPeriodSeg').onclick = (e) => {
      const b = e.target.closest('button[data-p]');
      if (!b) return;
      ovPeriod = b.dataset.p;
      document.querySelectorAll('#ovPeriodSeg button').forEach((x) => x.classList.toggle('on', x === b));
      refreshOverview();
    };
  }
  if ($('ovSubTabs')) {
    $('ovSubTabs').onclick = (e) => {
      const b = e.target.closest('button[data-ov]');
      if (!b) return;
      document.querySelectorAll('#ovSubTabs button[data-ov]').forEach((x) => x.classList.toggle('on', x === b));
      const ai = b.dataset.ov === 'ai';
      if ($('ovPaneBiz')) $('ovPaneBiz').style.display = ai ? 'none' : '';
      if ($('ovPaneAi')) $('ovPaneAi').style.display = ai ? '' : 'none';
    };
  }
  if ($('ovTrendMetric')) {
    $('ovTrendMetric').onclick = (e) => {
      const b = e.target.closest('button[data-m]');
      if (!b) return;
      ovTrendMetric = b.dataset.m || 'profit';
      document.querySelectorAll('#ovTrendMetric button').forEach((x) => x.classList.toggle('on', x === b));
      if (ovCache) drawOvTrend(ovCache.trend_days || [], ovTrendMetric);
    };
  }
  if ($('btnOvRefresh')) $('btnOvRefresh').onclick = () => refreshOverview();
  if ($('btnOvCustom')) $('btnOvCustom').onclick = () => toast('自定义经营概况：与管家婆同款入口已挂好，卡片配置下一步接通。');
  if ($('btnOvCashFlow')) $('btnOvCashFlow').onclick = () => openReportTab('r_cashflow', '现金流量表', 'cashflow');
  if ($('ovArapSeg')) {
    $('ovArapSeg').onclick = (e) => {
      const b = e.target.closest('button[data-side]');
      if (!b) return;
      ovArapSide = b.dataset.side || 'ar';
      document.querySelectorAll('#ovArapSeg button').forEach((x) => x.classList.toggle('on', x === b));
      renderOvArap();
    };
  }
  if ($('btnOvArapMore')) {
    $('btnOvArapMore').onclick = () => {
      if (ovArapSide === 'ap') {
        openItem({ id: 'supplier_recon', title: '供应商对账', status: 'live' });
      } else {
        openItem({ id: 'customer_recon', title: '客户对账', status: 'live' });
      }
    };
  }
  if ($('tbMsg')) $('tbMsg').onclick = () => showMsgCenter();
  if ($('tbMsgLive')) $('tbMsgLive').onclick = () => showMsgCenter();
  if ($('btnMsgCenterClose')) $('btnMsgCenterClose').onclick = () => closeMsgCenter();
  if ($('msgCenterBackdrop')) $('msgCenterBackdrop').onclick = () => closeMsgCenter();
  if ($('tbCash')) $('tbCash').onclick = () => openReportTab('r_cashflow', '现金流量表', 'cashflow');
  if ($('tbHelp')) $('tbHelp').onclick = () => openSmartModule({ module: 'onboard', title: '新手入门', id: 'svc_guide' });
  $('docsPeriodSeg').onclick = (e) => {
    const b = e.target.closest('button[data-p]');
    if (!b) return;
    docsPeriod = b.dataset.p;
    document.querySelectorAll('#docsPeriodSeg button').forEach((x) => x.classList.toggle('on', x === b));
    refreshRecentOnly();
  };
  if ($('btnEnterAudit')) {
    $('btnEnterAudit').onclick = () => {
      openDocsListTab('drafts', '业务草稿（待审核）', '', 'draft', '', '');
    };
  }
  if ($('btnEnterOverview')) {
    $('btnEnterOverview').onclick = () => openItem({ id: 'overview', title: '概况', status: 'live' });
  }
  if ($('btnHideKpiData')) {
    $('btnHideKpiData').onclick = () => {
      hideKpiData = !hideKpiData;
      $('btnHideKpiData').textContent = hideKpiData ? '显示数据' : '隐藏数据';
      refreshHome().catch(() => {});
    };
  }
  if ($('msHeroEye')) {
    $('msHeroEye').onclick = () => {
      hideKpiData = !hideKpiData;
      refreshHome().catch(() => {});
    };
  }
  if ($('msStatToday')) {
    $('msStatToday').onclick = () => {
      openDocsListTab('outbound', '今日销售单', 'outbound', 'confirmed', '', '');
      setTimeout(() => { try { applyAdvDateQuick('biz', 'today', null); loadDocs().catch(() => {}); } catch (_) {} }, 400);
    };
  }
  if ($('msTrendDetail')) {
    $('msTrendDetail').onclick = () => {
      switchMobileTab('home', true);
      onNav(menu.find((n) => n.id === 'overview') || { id: 'overview', title: '概况' });
    };
  }
  if ($('msMoreBiz')) $('msMoreBiz').onclick = () => switchMobileTab('biz');
  if ($('msRecentSeg')) {
    $('msRecentSeg').onclick = (e) => {
      const b = e.target.closest('button[data-p]');
      if (!b) return;
      docsPeriod = b.dataset.p;
      $('msRecentSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      refreshRecentOnly().then(() => refreshHome()).catch(() => {});
    };
  }
  if ($('btnQuickSetup')) {
    $('btnQuickSetup').onclick = () => toast('自定义常用：与管家婆同款齿轮入口已挂好，配置下一步接通。');
  }
  // 审核中心：泽众以「过账」当审核；数字来自 overview.todos
  $('auditPending').onclick = () => openDocsListTab('drafts', '待我审核的（草稿）', '', 'draft', '', '');
  $('auditSubmitted').onclick = () => {
    openDocsListTab('drafts', '我提交的审核中', '', 'draft', '', '');
    setTimeout(() => {
      if ($('docsQ') && user) {
        $('docsQ').value = user;
        loadDocs().catch(() => {});
        toast('已按当前账号筛选我提交的草稿（搜制单人/业务员）');
      }
    }, 400);
  };
  $('auditRejected').onclick = () => {
    openDocsListTab('history', '我提交的已拒绝/作废', '', 'void', '', '');
  };
  $('auditNotify').onclick = () => openItem({ id: 'stock_warning', title: '知会我的 · 库存预警', status: 'live' });
  $('partnerKind').onclick = (e) => {
    const b = e.target.closest('button[data-k]');
    if (!b) return;
    partnerKind = b.dataset.k;
    loadPartners();
  };
  $('goodsQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') { goodsPage = 1; loadGoods(); } });
  $('btnGoodsRefresh').onclick = () => loadGoods();
  $('goodsEnabled').onchange = () => { goodsPage = 1; loadGoods(); };
  $('goodsPageSize').onchange = () => { goodsPageSize = Number($('goodsPageSize').value) || 50; goodsPage = 1; loadGoods(); };
  $('goodsGoto').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    goodsPage = Math.max(1, Number($('goodsGoto').value) || 1);
    loadGoods();
  });
  $('catQ') && $('catQ').addEventListener('input', () => renderCatTree());
  $('btnNewGoods').onclick = () => openGoodsEdit(0);
  $('btnQuickGoods').onclick = () => openGoodsEdit(0);
  $('btnGoodsCancel').onclick = () => { showTab('goods'); };
  $('btnGoodsSave').onclick = () => saveGoodsEdit();
  ['btnImportGoods','btnPriceGoods','btnAdvGoods','btnBulkGoods','btnPrintGoods','btnLabelGoods','btnExportGoods'].forEach((id) => {
    const el = $(id);
    if (el) el.onclick = () => alert('此操作按钮已按管家婆布局挂好，导出/打印/批量改价下一步接通。');
  });
  $('stockQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadStock(); });
  $('btnStockRefresh').onclick = () => loadStock();
  if ($('stockShowZero')) $('stockShowZero').onchange = () => { window._stockOnlyNeg = false; loadStock().catch((e) => toast(e.message || '加载失败', 'err')); };
  if ($('stockShowNeg')) $('stockShowNeg').onchange = () => { window._stockOnlyNeg = false; loadStock().catch((e) => toast(e.message || '加载失败', 'err')); };
  // 库存日期快捷筛选
  if ($('stockDateBar')) {
    $('stockDateBar').onclick = (e) => {
      const b = e.target.closest('.sa-date-btn');
      if (!b) return;
      stockDateRange = b.dataset.range || 'all';
      $('stockDateBar').querySelectorAll('.sa-date-btn').forEach((bb) => {
        bb.classList.toggle('on', (bb.dataset.range || 'all') === stockDateRange);
      });
      loadStock().catch((e) => toast(e.message || '加载失败', 'err'));
    };
  }
  // 库存分类树搜索
  if ($('stockCatQ')) {
    let _stockCatTimer = null;
    $('stockCatQ').addEventListener('input', () => {
      clearTimeout(_stockCatTimer);
      _stockCatTimer = setTimeout(() => renderStockCatTree(), 200);
    });
  }
  if ($('btnStockNegOnly')) {
    $('btnStockNegOnly').onclick = () => {
      window._stockOnlyNeg = !window._stockOnlyNeg;
      $('btnStockNegOnly').classList.toggle('on', !!window._stockOnlyNeg);
      $('btnStockNegOnly').textContent = window._stockOnlyNeg ? '看全部库存' : '只看负库存';
      loadStock({ onlyNeg: window._stockOnlyNeg }).catch((e) => toast(e.message || '加载失败', 'err'));
    };
  }
  if ($('btnStockWarnRefresh')) $('btnStockWarnRefresh').onclick = () => loadStockWarn();
  if ($('btnStockWarnToQuery')) $('btnStockWarnToQuery').onclick = () => {
    ensureTab('stock', '库存查询'); showTab('stock');
    window._stockOnlyNeg = false;
    renderStockCatTree(); loadStock();
  };
  if ($('stockWarnQ')) $('stockWarnQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadStockWarn(); });
  $('partnerQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadPartners(); });
  $('btnPartnerRefresh').onclick = () => loadPartners();
  if ($('btnNewPartner')) $('btnNewPartner').onclick = () => savePartner(null);
  if ($('btnWhRefresh')) $('btnWhRefresh').onclick = () => loadWarehouses();
  if ($('btnNewWh')) $('btnNewWh').onclick = () => addWarehouse();
  if ($('btnOpsRefresh')) $('btnOpsRefresh').onclick = () => loadOperators();
  if ($('btnSpRefresh')) $('btnSpRefresh').onclick = () => loadSalespeople();
  if ($('btnSpAdd')) $('btnSpAdd').onclick = () => spAction(null, 'add');
  if ($('spQ')) $('spQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadSalespeople(); });

  if ($('btnPcRefresh')) $('btnPcRefresh').onclick = () => loadPartnerClass();
  if ($('btnPcAddRoot')) $('btnPcAddRoot').onclick = async () => {
    const name = prompt('一级分类名称', '');
    if (!name || !name.trim()) return;
    const kind = partnerClassKind === 'supplier' ? 'supplier' : 'customer';
    const j = await api('/api/erp/partner-categories', {
      method: 'POST', body: JSON.stringify({ kind, name: name.trim(), parent_id: '' }),
    });
    if (!j.ok) { alert(j.error || '失败'); return; }
    toast('已新增一级分类');
    loadPartnerClass();
  };
  if ($('btnPcClear')) $('btnPcClear').onclick = async () => {
    if (!confirm('清空分类后只保留「未分类」，确定？')) return;
    const kind = partnerClassKind === 'supplier' ? 'supplier' : 'customer';
    const j = await api('/api/erp/partner-categories/clear', {
      method: 'POST', body: JSON.stringify({ kind }),
    });
    if (!j.ok) { alert(j.error || '失败'); return; }
    toast('已清空');
    loadPartnerClass();
  };
  if ($('btnPcSyncGjp')) $('btnPcSyncGjp').onclick = async () => {
    if (!confirm('用管家婆分类名单整表覆盖当前分类？')) return;
    const kind = partnerClassKind === 'supplier' ? 'supplier' : 'customer';
    const j = await api('/api/erp/partner-categories/sync_gjp', {
      method: 'POST', body: JSON.stringify({ kind }),
    });
    if (!j.ok) { alert(j.error || '失败'); return; }
    toast('已吸收管家婆分类 · ' + (j.count || 0) + ' 条');
    loadPartnerClass();
  };
  if ($('pcQ')) $('pcQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadPartnerClass(); });
  if ($('btnSpEditClose')) $('btnSpEditClose').onclick = () => closeSpEdit();
  if ($('btnSpEditCancel')) $('btnSpEditCancel').onclick = () => closeSpEdit();
  if ($('btnSpEditSave')) $('btnSpEditSave').onclick = () => saveSpEdit().catch((e) => alert(e.message || '保存失败'));
  if ($('spEditMask')) $('spEditMask').addEventListener('click', (e) => {
    if (e.target === $('spEditMask')) closeSpEdit();
  });
  if ($('btnArchRefresh')) $('btnArchRefresh').onclick = () => loadArchive();
  if ($('btnArchAdd')) $('btnArchAdd').onclick = () => archAction(null, 'add');
  if ($('archQ')) $('archQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadArchive(); });
  if ($('btnPostPermClose')) $('btnPostPermClose').onclick = () => closePostPerm();
  if ($('btnPostPermOk')) $('btnPostPermOk').onclick = () => closePostPerm();
  if ($('btnPostPermSave')) $('btnPostPermSave').onclick = () => savePostPerm().catch((e) => alert(e.message || '保存失败'));
  if ($('postPermMask')) $('postPermMask').addEventListener('click', (e) => {
    if (e.target === $('postPermMask')) closePostPerm();
  });
  if ($('btnOpEditClose')) $('btnOpEditClose').onclick = () => closeOperatorEdit();
  if ($('btnOpEditCancel')) $('btnOpEditCancel').onclick = () => closeOperatorEdit();
  if ($('btnOpEditSave')) $('btnOpEditSave').onclick = () => saveOperatorEdit().catch((e) => alert(e.message || '保存失败'));
  if ($('opEditMask')) $('opEditMask').addEventListener('click', (e) => {
    if (e.target === $('opEditMask')) closeOperatorEdit();
  });
  if ($('btnAddPost')) $('btnAddPost').onclick = () => {
    alert('添加新岗位：对齐管家婆——在岗位列表新增角色模板后，再给操作员挂岗。当前岗位模板已按管家婆名册固化（老板/CEO、销售主管、仓库主管…）。');
  };
  if ($('whNewName')) $('whNewName').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); addWarehouse(); }
  });
  $('docsQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadDocs(); });
  $('btnDocsRefresh').onclick = () => loadDocs();
  if ($('btnDocsBatch')) $('btnDocsBatch').onclick = (e) => {
    e.stopPropagation();
    const menu = $('docsBatchMenu');
    if (!menu) {
      // 兜底：无下拉时仍全选本页
      const boxes = [...document.querySelectorAll('#docsTable .doc-check')];
      const selectAll = boxes.some((c) => !c.checked);
      boxes.forEach((c) => {
        c.checked = selectAll;
        if (selectAll) docsSelectedIds.add(String(c.dataset.id));
        else docsSelectedIds.delete(String(c.dataset.id));
      });
      const all = $('docsCheckAll');
      if (all) all.checked = selectAll && boxes.length > 0;
      syncDocsSelectionUi();
      toast(selectAll ? `已选中 ${boxes.length} 张单据` : '已取消选择');
      return;
    }
    if ($('docsPrintMenu')) $('docsPrintMenu').hidden = true;
    menu.hidden = !menu.hidden;
  };
  if ($('docsBatchMenu')) {
    $('docsBatchMenu').onclick = (e) => {
      e.stopPropagation();
      const b = e.target.closest('button[data-batch]');
      if (!b) return;
      $('docsBatchMenu').hidden = true;
      const k = b.dataset.batch;
      if (k === 'select-page') {
        document.querySelectorAll('#docsTable .doc-check').forEach((c) => {
          c.checked = true;
          docsSelectedIds.add(String(c.dataset.id));
        });
        if ($('docsCheckAll')) $('docsCheckAll').checked = true;
        syncDocsSelectionUi();
        toast(`已选中本页 ${docsSelectedIds.size} 张`);
      } else if (k === 'clear') {
        docsSelectedIds.clear();
        document.querySelectorAll('#docsTable .doc-check').forEach((c) => { c.checked = false; });
        if ($('docsCheckAll')) $('docsCheckAll').checked = false;
        syncDocsSelectionUi();
        toast('已清空选择');
      } else if (k === 'post') {
        if ($('btnDocsBatchPost')) $('btnDocsBatchPost').click();
      } else if (k === 'print-selected') {
        const btn = document.querySelector('#docsPrintMenu button[data-print="selected"]');
        if (btn) btn.click();
        else toast('请用打印列表 ▾ → 打印已选详情');
      } else if (k === 'print-logistics') {
        printLogisticsWaybills().catch((err) => toast(err.message || '打印物流单失败', 'err'));
      } else if (k === 'copy') {
        copySelectedDocs().catch((err) => toast(err.message || '复制失败', 'err'));
      } else if (k === 'force-complete') {
        batchForceCompleteOrders().catch((err) => toast(err.message || '强制完成失败', 'err'));
      } else if (k === 'void') {
        batchVoidDrafts().catch((err) => toast(err.message || '作废失败', 'err'));
      } else if (k === 'red') {
        batchRedStornoDocs().catch((err) => toast(err.message || '红冲失败', 'err'));
      } else if (k === 'recv') {
        batchReceiptFromSales().catch((err) => toast(err.message || '收款失败', 'err'));
      } else if (k === 'pay') {
        batchPaymentFromPurchase().catch((err) => toast(err.message || '付款失败', 'err'));
      } else if (k === 'export') {
        if ($('btnDocsExportList')) $('btnDocsExportList').click();
      }
    };
  }
  document.addEventListener('click', () => {
    if ($('docsBatchMenu')) $('docsBatchMenu').hidden = true;
  });
  if ($('btnDocsOnePass')) $('btnDocsOnePass').onclick = () => batchAuditSelected('pass').catch((e) => toast(e.message || '通过失败', 'err'));
  if ($('btnDocsOneReject')) $('btnDocsOneReject').onclick = () => batchAuditSelected('reject').catch((e) => toast(e.message || '驳回失败', 'err'));
  if ($('docsQuickDates')) {
    $('docsQuickDates').onclick = (e) => {
      const b = e.target.closest('button[data-q]');
      if (!b) return;
      $('docsQuickDates').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      applyAdvDateQuick('biz', b.dataset.q || 'all', b);
      loadDocs().catch((err) => toast(err.message || '筛选失败', 'err'));
    };
  }
  if ($('btnDocsQuickGo')) $('btnDocsQuickGo').onclick = () => loadDocs().catch((e) => toast(e.message || '筛选失败', 'err'));
  if ($('docsQuickPartner')) {
    $('docsQuickPartner').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); loadDocs().catch((err) => toast(err.message || '筛选失败', 'err')); }
    });
  }
  if ($('btnDocsQuickClear')) $('btnDocsQuickClear').onclick = () => {
    if ($('docsQuickPartner')) $('docsQuickPartner').value = '';
    if ($('advPartner')) $('advPartner').value = '';
    if ($('advBizD0')) $('advBizD0').value = '';
    if ($('advBizD1')) $('advBizD1').value = '';
    if ($('docsQuickDates')) {
      $('docsQuickDates').querySelectorAll('button').forEach((b) => b.classList.toggle('on', b.dataset.q === 'all'));
    }
    loadDocs().catch((e) => toast(e.message || '筛选失败', 'err'));
  };
  if ($('btnDocsBatchPost')) $('btnDocsBatchPost').onclick = async () => {
    const btn = $('btnDocsBatchPost');
    if (btn && btn.disabled) return; // UX-079 防重复点击
    const ids = [...docsSelectedIds].map((x) => Number(x)).filter((n) => n > 0);
    if (!ids.length) {
      toast('请先勾选要过账的草稿', 'err');
      return;
    }
    const drafts = (docsRowsCache || []).filter((r) => ids.includes(Number(r.id)) && String(r.status || '') === 'draft');
    if (!drafts.length) {
      toast('勾选里没有草稿（只有草稿能批量过账）', 'err');
      return;
    }
    if (!confirm(`将把 ${drafts.length} 张草稿过账？`)) return;
    let ok = 0;
    let fail = 0;
    const failNos = [];
    if (btn) { btn.disabled = true; btn.dataset._old = btn.textContent; }
    for (let i = 0; i < drafts.length; i++) {
      const r = drafts[i];
      if (btn) btn.textContent = `过账中 ${i + 1}/${drafts.length}`;
      toast(`批量过账进度 ${i + 1}/${drafts.length}…`, 'ok');
      try {
        const j = await confirmDocWithOsGates(r.id);
        if (j && (j.ok === false || j.error)) {
          fail += 1;
          failNos.push(r.doc_no || String(r.id));
        } else ok += 1;
      } catch (_) {
        fail += 1;
        failNos.push(r.doc_no || String(r.id));
      }
    }
    if (btn) { btn.disabled = false; btn.textContent = btn.dataset._old || '批量过账'; }
    const failTip = failNos.length ? `；失败单号：${failNos.slice(0, 5).join('、')}${failNos.length > 5 ? '…' : ''}` : '';
    toast(fail ? `过账完成：成功 ${ok}，失败 ${fail}${failTip}` : `已批量过账 ${ok} 张`);
    loadDocs().catch(() => {});
  };
  if ($('docsSelectedCount')) $('docsSelectedCount').onclick = () => {
    docsSelectedIds.clear();
    document.querySelectorAll('#docsTable .doc-check').forEach((c) => { c.checked = false; });
    syncDocsSelectionUi();
    toast('已清空选择');
  };
  if ($('btnDocsColumns')) $('btnDocsColumns').onclick = () => openDocsColumnsPanel();
  if ($('btnDocsColumnsCancel')) $('btnDocsColumnsCancel').onclick = () => { $('docsColumnsPanel').hidden = true; };
  if ($('btnDocsColumnsSave')) $('btnDocsColumnsSave').onclick = () => {
    const hidden = [...$('docsColumnsList').querySelectorAll('input:not(:checked)')].map((c) => c.value);
    saveDocsPreference('hidden-cols', hidden);
    applyDocsColumnVisibility(hidden);
    $('docsColumnsPanel').hidden = true;
    toast('列表显示已保存');
  };
  if ($('btnDocsViewReset')) $('btnDocsViewReset').onclick = () => {
    ['sort', 'col-widths', 'hidden-cols', 'page-size', 'adv-open'].forEach((kind) => {
      try { localStorage.removeItem(docsPreferenceStorageKey(kind)); } catch (_) { /* ignore */ }
    });
    docsSort = { key: '', type: '', dir: '' };
    docsPageSize = 50;
    docsAdvOpen = false;
    $('docsColumnsPanel').hidden = true;
    loadDocs().then(() => toast('当前页面已还原默认值'));
  };
  if ($('btnDocsLogistics')) $('btnDocsLogistics').onclick = () => {
    printLogisticsWaybills().catch((e) => toast(e.message || '打印物流单失败', 'err'));
  };
  if ($('btnDocsSalesAnalysis')) $('btnDocsSalesAnalysis').onclick = () => {
    openItem({ id: 'sales_analysis', title: '销售分析', status: 'live' });
  };
  if ($('btnDocsPurchaseAnalysis')) $('btnDocsPurchaseAnalysis').onclick = () => {
    openItem({ id: 'purchase_analysis', title: '进货分析', status: 'live' });
  };
  if ($('btnDocsAdv')) $('btnDocsAdv').onclick = () => toggleDocsAdv();
  if ($('btnDocsAdvFilter')) $('btnDocsAdvFilter').onclick = () => {
    updateDocsFilterSummary();
    loadDocs().catch((e) => toast(e.message || '筛选失败', 'err'));
  };
  if ($('btnDocsAdvReset')) {
    $('btnDocsAdvReset').onclick = () => {
      resetDocsAdvForm();
      updateDocsFilterSummary();
      loadDocs().catch((e) => toast(e.message || '重置失败', 'err'));
    };
  }
  try { refreshDocsAdvPresetSelect(); } catch (_) { /* ignore */ }
  if ($('btnDocsAdvPresetSave')) $('btnDocsAdvPresetSave').onclick = () => saveCurrentDocsAdvPreset();
  if ($('btnDocsAdvPresetDel')) $('btnDocsAdvPresetDel').onclick = () => deleteSelectedDocsAdvPreset();
  if ($('docsAdvPresetSelect')) {
    $('docsAdvPresetSelect').onchange = () => {
      const sel = $('docsAdvPresetSelect');
      if (!sel || sel.value === '') return;
      const list = loadDocsAdvPresets();
      const p = list[Number(sel.value)];
      if (!p || !p.filters) return;
      applyDocsAdvFilters(p.filters);
      updateDocsFilterSummary();
      setDocsAdvOpen(true);
      loadDocs().catch((e) => toast(e.message || '筛选失败', 'err'));
      toast('已套用「' + (p.name || '方案') + '」', 'ok');
    };
  }
  if ($('docsAdvPanel')) {
    $('docsAdvPanel').addEventListener('click', (e) => {
      const b = e.target.closest('.docs-adv-quick button[data-q]');
      if (!b) return;
      const box = b.closest('.docs-adv-quick');
      const forKey = (box && box.dataset.for) || '';
      applyAdvDateQuick(forKey, b.dataset.q || 'all', b);
    });
  }
  if ($('docsStatusChips')) {
    $('docsStatusChips').addEventListener('click', (e) => {
      const b = e.target.closest('button.chip[data-st]');
      if (!b) return;
      docsStatus = b.dataset.st || '';
      loadDocs().catch((err) => toast(err.message || '加载失败', 'err'));
    });
  }
  if ($('btnNewDoc')) $('btnNewDoc').onclick = () => openNewDoc(docsType);
  function parseCsvRows(text) {
    const rows = [];
    let row = [], field = '', quoted = false;
    const src = String(text || '').replace(/^\uFEFF/, '');
    for (let i = 0; i < src.length; i += 1) {
      const ch = src[i];
      if (quoted) {
        if (ch === '"' && src[i + 1] === '"') { field += '"'; i += 1; }
        else if (ch === '"') quoted = false;
        else field += ch;
      } else if (ch === '"') quoted = true;
      else if (ch === ',') { row.push(field.trim()); field = ''; }
      else if (ch === '\n') { row.push(field.trim()); if (row.some(Boolean)) rows.push(row); row = []; field = ''; }
      else if (ch !== '\r') field += ch;
    }
    row.push(field.trim());
    if (row.some(Boolean)) rows.push(row);
    return rows;
  }
  async function importDocsCsv(file) {
    if (!file || !docsType || !canWriteDocType(docsType)) return;
    const matrix = parseCsvRows(await file.text());
    if (matrix.length < 2) throw new Error('CSV 至少需要表头和一行数据');
    const headers = matrix[0].map((x) => String(x || '').trim());
    const idx = (...names) => headers.findIndex((h) => names.includes(h));
    const col = {
      no: idx('单号', '导入单号'), partner: idx('往来', '往来单位', '客户', '供应商'),
      wh: idx('仓库', '出库仓库', '入库仓库'), note: idx('备注', '单据备注'),
      sku: idx('货号', '商品编号', 'SKU'), name: idx('品名', '商品名称'),
      qty: idx('数量'), price: idx('单价', '金额', '收款金额', '付款金额'),
    };
    if (col.partner < 0 || col.price < 0) throw new Error('缺少必填列：客户/供应商（或往来单位）、单价/金额');
    const cashish = ['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(docsType);
    if (!cashish && (col.qty < 0 || (col.sku < 0 && col.name < 0))) {
      throw new Error('商品单据还需要货号/品名、数量列');
    }
    const groups = new Map();
    matrix.slice(1).forEach((r, n) => {
      const partner = String(r[col.partner] || '').trim();
      if (!partner) return;
      const key = col.no >= 0 && r[col.no] ? String(r[col.no]).trim() : [partner, r[col.wh] || '', r[col.note] || ''].join('|');
      if (!groups.has(key)) groups.set(key, { partner, warehouse: col.wh >= 0 ? r[col.wh] : '', note: col.note >= 0 ? r[col.note] : '', lines: [], amount: 0, row: n + 2 });
      const g = groups.get(key);
      const amount = Number(r[col.price] || 0);
      if (cashish) g.amount += amount;
      else g.lines.push({ sku: col.sku >= 0 ? r[col.sku] : '', product_name: col.name >= 0 ? r[col.name] : '', qty: Number(r[col.qty] || 0), price: amount, warehouse: col.wh >= 0 ? r[col.wh] : '' });
    });
    if (!groups.size) throw new Error('没有可导入的数据行');
    if (!confirm(`将导入 ${groups.size} 张${docsLabel || '单据'}为草稿，确认继续？`)) return;
    let ok = 0;
    const errors = [];
    for (const [key, g] of groups) {
      const body = cashish
        ? { type: docsType, partner: g.partner, amount: g.amount, note: g.note || `CSV导入 ${key}` }
        : { type: docsType, partner: g.partner, warehouse: g.warehouse || '默认仓', note: g.note || `CSV导入 ${key}`, lines: g.lines };
      const result = await api('/api/erp/docs', { method: 'POST', body: JSON.stringify(body) });
      if (result.ok) ok += 1;
      else errors.push(`${key}: ${result.error || '失败'}`);
    }
    await loadDocs();
    if (errors.length) throw new Error(`成功 ${ok} 张，失败 ${errors.length} 张：${errors.slice(0, 3).join('；')}`);
    toast(`成功导入 ${ok} 张草稿`);
  }
  if ($('btnDocsImport')) $('btnDocsImport').onclick = () => $('docsImportFile').click();
  if ($('btnDocsTemplate')) $('btnDocsTemplate').onclick = () => {
    const cashish = ['receipt','payment','other_expense','other_income','voucher','transfer','acct_adjust'].includes(docsType);
    const rows = cashish
      ? [['导入单号','往来单位','备注','金额'],['SK-001','示例客户','示例：请删除本行后填写', '1000.00']]
      : [['导入单号','往来单位','仓库','备注','货号','品名','数量','单价'],['DJ-001','示例客户','默认仓','示例：同单号多行自动合并','SKU-001','示例商品','1','100.00']];
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = '\uFEFF' + rows.map((r) => r.map(esc).join(',')).join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    a.download = `${docsType || 'docs'}_导入模板.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
    toast('模板已生成；删除示例行后填写');
  };
  if ($('docsImportFile')) $('docsImportFile').onchange = () => {
    const file = $('docsImportFile').files && $('docsImportFile').files[0];
    importDocsCsv(file).catch((e) => toast(e.message || '导入失败', 'err')).finally(() => { $('docsImportFile').value = ''; });
  };
  function goDocsPage(nextPage) {
    docsPage = Math.max(1, Number(nextPage) || 1);
    if (docsServerPaged) {
      loadDocs().catch((e) => toast(e.message || '翻页失败', 'err'));
    } else {
      renderDocsPage();
    }
  }
  if ($('btnDocsFirst')) $('btnDocsFirst').onclick = () => goDocsPage(1);
  if ($('btnDocsPrev')) $('btnDocsPrev').onclick = () => goDocsPage(docsPage - 1);
  if ($('btnDocsNext')) $('btnDocsNext').onclick = () => goDocsPage(docsPage + 1);
  if ($('btnDocsLast')) $('btnDocsLast').onclick = () => {
    const total = docsServerPaged ? docsServerTotal : docsRowsCache.length;
    goDocsPage(Math.max(1, Math.ceil(total / docsPageSize)));
  };
  if ($('docsPageJump')) $('docsPageJump').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    goDocsPage(Number($('docsPageJump').value) || 1);
  });
  if ($('docsPageSize')) $('docsPageSize').onchange = () => {
    docsPageSize = Number($('docsPageSize').value || 50);
    saveDocsPreference('page-size', docsPageSize);
    goDocsPage(1);
  };
  document.addEventListener('keydown', (e) => {
    if (!$('panelDocs') || !$('panelDocs').classList.contains('on')) return;
    if ($('docsColumnsPanel') && !$('docsColumnsPanel').hidden && e.key === 'Escape') {
      $('docsColumnsPanel').hidden = true;
      return;
    }
    if (e.target.closest('input,textarea,select,button,a,[contenteditable="true"]')) return;
    const rows = [...document.querySelectorAll('#docsTable tbody tr[data-doc-id]')];
    if (!rows.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      activateDocsRow((docsActiveRowIndex < 0 ? 0 : docsActiveRowIndex) + (e.key === 'ArrowDown' ? 1 : -1));
    } else if (e.key === ' ') {
      e.preventDefault();
      const row = rows[Math.max(0, docsActiveRowIndex)];
      const box = row && row.querySelector('.doc-check');
      if (box) {
        box.checked = !box.checked;
        if (box.checked) docsSelectedIds.add(String(box.dataset.id));
        else docsSelectedIds.delete(String(box.dataset.id));
        syncDocsSelectionUi();
      }
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const row = rows[Math.max(0, docsActiveRowIndex)];
      if (row) openDocDetail(Number(row.dataset.docId));
    } else if (e.key === 'Home' || e.key === 'End') {
      e.preventDefault();
      activateDocsRow(e.key === 'Home' ? 0 : rows.length - 1);
    } else if (e.key === 'PageUp' || e.key === 'PageDown') {
      e.preventDefault();
      goDocsPage(docsPage + (e.key === 'PageDown' ? 1 : -1));
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a') {
      e.preventDefault();
      rows.forEach((row) => {
        const box = row.querySelector('.doc-check');
        if (box) { box.checked = true; docsSelectedIds.add(String(box.dataset.id)); }
      });
      syncDocsSelectionUi();
    }
  });
  document.addEventListener('keydown', (e) => {
    if (!$('panelDocs') || !$('panelDocs').classList.contains('on')) return;
    if (e.key === '/' && !e.target.closest('input,textarea,select,[contenteditable="true"]')) {
      e.preventDefault();
      $('docsQ').focus();
    } else if (e.key === 'Escape' && e.target === $('docsQ') && $('docsQ').value) {
      $('docsQ').value = '';
      loadDocs();
    }
  });
  if ($('btnDocNewBack')) $('btnDocNewBack').onclick = () => { showTab('docs'); loadDocs(); };
  if ($('btnDnAddLine')) $('btnDnAddLine').onclick = () => dnAddLine();
  if ($('btnDnSave')) $('btnDnSave').onclick = () => submitNewDoc(false).catch((e) => alert(e.message));
  if ($('btnDnSaveConfirm')) $('btnDnSaveConfirm').onclick = () => submitNewDoc(true).catch((e) => alert(e.message));
  function collectDnFlowFiles() {
    const map = [
      ['dnAttachContract', 'contract'],
      ['dnAttachPayment', 'payment'],
      ['dnAttachInvoice', 'invoice'],
    ];
    const out = [];
    map.forEach(([fid, kind]) => {
      const el = $(fid);
      if (!el || !el.files) return;
      Array.from(el.files).forEach((f) => out.push({ kind, file: f }));
    });
    _dnPendingFiles = out.slice(0, 15);
    refreshDnAttachHint();
  }
  ['dnAttachContract', 'dnAttachPayment', 'dnAttachInvoice'].forEach((fid) => {
    if ($(fid)) $(fid).onchange = () => collectDnFlowFiles();
  });
  if ($('dnPartner')) {
    $('dnPartner').addEventListener('change', () => applyPartnerOpenHint().catch(() => {}));
    $('dnPartner').addEventListener('blur', () => applyPartnerOpenHint().catch(() => {}));
  }
  $('btnDocBack').onclick = () => docDetailBack();
  if ($('btnReportRefresh')) $('btnReportRefresh').onclick = () => loadReport().catch((e) => alert(e.message));
  if ($('reportSaTabs')) {
    $('reportSaTabs').onclick = (e) => {
      const b = e.target.closest('button[data-sa-dim]');
      if (!b) return;
      reportSaDim = b.dataset.saDim || 'salesperson';
      reportSaPage = 1;
      reportSaFilterText = '';
      if ($('reportSaFilter')) $('reportSaFilter').value = '';
      loadReport().catch((err) => alert(err.message));
    };
  }
  if ($('reportSaDateBar')) {
    $('reportSaDateBar').onclick = (e) => {
      const b = e.target.closest('.sa-date-btn');
      if (!b) return;
      reportSaDateRange = b.dataset.range || 'all';
      reportSaPage = 1;
      $('reportSaDateBar').querySelectorAll('.sa-date-btn').forEach((bb) => {
        bb.classList.toggle('on', (bb.dataset.range || 'all') === reportSaDateRange);
      });
      loadReport().catch((err) => alert(err.message));
    };
  }
  if ($('reportPeriodSeg')) {
    $('reportPeriodSeg').onclick = (e) => {
      const b = e.target.closest('button[data-rp]');
      if (!b) return;
      reportPeriod = b.dataset.rp || 'month';
      reportSaPage = 1;
      syncReportPeriodSeg();
      if (reportMode === 'sales_analysis' || reportMode === 'purchase_analysis') {
        loadReport().catch((err) => alert(err.message));
      }
    };
  }
  if ($('reportSaFilter')) {
    let _saFilterTimer = null;
    $('reportSaFilter').addEventListener('input', () => {
      reportSaFilterText = $('reportSaFilter').value || '';
      clearTimeout(_saFilterTimer);
      _saFilterTimer = setTimeout(() => {
        if (reportMode !== 'sales_analysis') return;
        reportSaPage = 1;
        if (typeof _reportSaPaintTable === 'function' && _reportSaRowsCache.length) {
          _reportSaPaintTable(_reportSaRowsCache);
          return;
        }
        loadReport().catch((err) => alert(err.message));
      }, 220);
    });
  }
  if ($('btnSaExport')) {
    $('btnSaExport').onclick = () => {
      if (!_reportSaRowsCache.length) { toast('暂无数据可导出', 'err'); return; }
      const q = (reportSaFilterText || '').trim().toLowerCase();
      const rows = q
        ? _reportSaRowsCache.filter((r) => [r.name, r.salesperson, r.partner_name, r.product_name, r.sku].join(' ').toLowerCase().includes(q))
        : _reportSaRowsCache;
      const headers = reportSaDim === 'salesperson'
        ? ['业务员', '销售笔数', '实际销售数量', '实际销售金额', '销售毛利', '应收', '销售折扣额']
        : ['名称', '笔数', '数量', '实际销售金额', '毛利'];
      const lines = [headers.join(',')];
      rows.forEach((r) => {
        const name = r.name || r.salesperson || r.partner_name || r.product_name || r.sku || '';
        if (reportSaDim === 'salesperson') {
          lines.push([name, r.sales_count || 0, r.qty || 0, r.sales_amt || 0, r.gross_profit || 0, r.ar_balance || 0, r.discount_amt || 0].join(','));
        } else {
          lines.push([name, r.sales_count || 0, r.qty || 0, r.sales_amt || 0, r.gross_profit || 0].join(','));
        }
      });
      const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = '销售分析_' + (reportSaDim || 'export') + '.csv';
      a.click();
      URL.revokeObjectURL(a.href);
      toast('已导出 ' + rows.length + ' 条');
    };
  }
  if ($('btnSaPrint')) {
    $('btnSaPrint').onclick = () => {
      const card = document.querySelector('#reportSaLayout .sa-table-wrap');
      if (!card) { window.print(); return; }
      const w = window.open('', '_blank');
      if (!w) { toast('浏览器拦截了打印窗口', 'err'); return; }
      w.document.write('<html><head><title>打印销售明细</title><style>'
        + 'body{font-family:sans-serif;font-size:12px} table{border-collapse:collapse;width:100%}'
        + 'th,td{border:1px solid #ccc;padding:4px 6px;text-align:left} th.num,td.num{text-align:right}'
        + '.sa-col-filter,.sa-link,.sa-name-link{display:none!important}</style></head><body>');
      w.document.write('<h3>' + (($('reportSaTableTitle') && $('reportSaTableTitle').textContent) || '销售明细') + '</h3>');
      w.document.write(($('reportTable') && $('reportTable').outerHTML) || '');
      w.document.write('</body></html>');
      w.document.close();
      w.focus();
      w.print();
    };
  }
  if ($('reportSaPageSize')) {
    $('reportSaPageSize').onchange = () => {
      reportSaPageSize = Number($('reportSaPageSize').value || 50);
      reportSaPage = 1;
      if (typeof _reportSaPaintTable === 'function') _reportSaPaintTable(_reportSaRowsCache);
    };
  }
  if ($('btnSaPagePrev')) {
    $('btnSaPagePrev').onclick = () => {
      if (reportSaPage <= 1) return;
      reportSaPage -= 1;
      if (typeof _reportSaPaintTable === 'function') _reportSaPaintTable(_reportSaRowsCache);
    };
  }
  if ($('btnSaPageNext')) {
    $('btnSaPageNext').onclick = () => {
      reportSaPage += 1;
      if (typeof _reportSaPaintTable === 'function') _reportSaPaintTable(_reportSaRowsCache);
    };
  }
  $('btnSaveReturnRate').onclick = async () => {
    const body = {
      default_rate: Number($('rrDefault').value || 0),
      warn_rate: Number($('rrWarn').value || 0),
      note: $('rrNote').value || '',
    };
    const j = await api('/api/erp/settings/return_rate', { method: 'POST', body: JSON.stringify(body) });
    if (j.ok) toast('已保存退换货率设置');
    else toast(j.error || '保存失败', 'err');
  };

  if ($('btnQsAdd')) $('btnQsAdd').onclick = () => qsAddFromInput().catch((e) => toast(e.message, 'err'));
  if ($('btnQsDraft')) $('btnQsDraft').onclick = () => qsSubmit().catch((e) => toast(e.message, 'err'));
  if ($('qsProduct')) {
    let qsTimer = null;
    const updateQsUnit = async () => {
      const q = ($('qsProduct').value || '').trim();
      if (!q) return;
      let hit = qsProductCache.find((p) => p.sku === q || p.name === q);
      if (!hit) {
        try {
          const j = await api('/api/erp/search?q=' + encodeURIComponent(q));
          const rows = j.products || [];
          hit = rows.find((p) => p.sku === q || p.name === q) || rows[0];
          if (hit) qsProductCache = qsProductCache.filter((p) => p.sku !== hit.sku).concat([hit]);
        } catch (_) { /* ignore */ }
      }
      if (hit && $('qsUnit')) {
        const base = hit.unit || 'PCS';
        const units = hit.units && hit.units.length ? hit.units : [{ unit_name: base, rate: 1, is_base: 1 }];
        $('qsUnit').innerHTML = buildUnitOptions(units, base);
      }
    };
    $('qsProduct').addEventListener('input', () => { clearTimeout(qsTimer); qsTimer = setTimeout(updateQsUnit, 220); });
    $('qsProduct').addEventListener('change', updateQsUnit);
    $('qsProduct').addEventListener('blur', updateQsUnit);
    $('qsProduct').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); updateQsUnit().then(() => qsAddFromInput()); } });
  }
  if ($('qsKindSeg')) {
    window.__qsKind = 'so';
    syncQsKindUi();
    $('qsKindSeg').onclick = (e) => {
      const b = e.target.closest('button[data-k]');
      if (!b) return;
      window.__qsKind = b.dataset.k === 'po' ? 'po' : 'so';
      syncQsKindUi();
      loadQsPartners().catch(() => {});
    };
  }
  if ($('btnDocsConvert')) $('btnDocsConvert').onclick = () => convertSelectedOrders().catch((e) => toast(e.message, 'err'));
  if ($('btnDocsConvertSettings')) $('btnDocsConvertSettings').onclick = () => openConvertSettings();
  if ($('btnDnSave')) $('btnDnSave').onclick = () => submitNewDoc(false).catch((e) => alert(e.message));
  if ($('btnDnSaveContinue')) $('btnDnSaveContinue').onclick = () => submitNewDoc(false, true).catch((e) => alert(e.message));
  if ($('btnDnSavePrint')) $('btnDnSavePrint').onclick = () => submitNewDoc(false, false, true).catch((e) => alert(e.message));
  if ($('btnDnSaveConfirm')) $('btnDnSaveConfirm').onclick = () => submitNewDoc(true).catch((e) => alert(e.message));
  if ($('btnDnSaveTop')) $('btnDnSaveTop').onclick = () => submitNewDoc(false).catch((e) => alert(e.message));
  if ($('btnDnSaveConfirmTop')) $('btnDnSaveConfirmTop').onclick = () => submitNewDoc(true).catch((e) => alert(e.message));
  if ($('dnProductSearch')) {
    $('dnProductSearch').addEventListener('keydown', async (e) => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      const q = ($('dnProductSearch').value || '').trim();
      if (!q) return;
      try {
        await loadDnProducts(q);
        const hit = pickDnProduct(q);
        if (!hit) { toast('未找到商品：' + q, 'err'); return; }
        dnAddLine({
          sku: hit.sku || '',
          name: hit.name || '',
          qty: 1,
          price: Number(hit.price || hit.trade_price || 0),
          warehouse: ($('dnWh') && $('dnWh').value) || '默认仓',
          stock_qty: hit.stock_qty,
        });
        $('dnProductSearch').value = '';
        $('dnProductSearch').focus();
      } catch (err) {
        toast((err && err.message) || '加行失败', 'err');
      }
    });
  }
  if ($('dnDiscount')) {
    $('dnDiscount').addEventListener('input', () => refreshDnLinesTotal());
    $('dnDiscount').addEventListener('change', () => refreshDnLinesTotal());
  }
  ['dnPaidAmt', 'dnFeeTotal'].forEach((fid) => {
    if ($(fid)) {
      $(fid).addEventListener('input', () => refreshDnLinesTotal());
      $(fid).addEventListener('change', () => refreshDnLinesTotal());
    }
  });
  if ($('docsCheckAll')) {
    $('docsCheckAll').onchange = () => {
      const on = $('docsCheckAll').checked;
      document.querySelectorAll('#docsTable .doc-check').forEach((c) => { c.checked = on; });
    };
  }
  if ($('btnDocsPrintList')) {
    const printDocsList = (previewOnly) => {
      const wrap = $('docsTable');
      if (!wrap) return;
      const w = window.open('', '_blank');
      if (!w) { toast('浏览器拦截了打印窗口', 'err'); return; }
      w.document.write(`<html><head><title>单据列表</title><style>
        table{border-collapse:collapse;width:100%;font:13px sans-serif}
        th,td{border:1px solid #ccc;padding:4px 6px;text-align:left}
        th{background:#f1f5f9}
        .ops,.doc-check,input[type=checkbox],.docs-ops-cell,button{display:none!important}
      </style></head><body><h3>${($('docsTitle')||{}).textContent||'单据列表'}</h3>${wrap.outerHTML}
      ${previewOnly ? '<p style="color:#64748b">打印预览：确认版式后可在系统菜单「打印」</p>' : ''}</body></html>`);
      w.document.close();
      w.focus();
      if (!previewOnly) w.print();
      else toast('已打开打印预览窗口');
    };
    const printSelectedDetails = async () => {
      const ids = [...(docsSelectedIds || [])].map((x) => Number(x)).filter((n) => n > 0);
      if (!ids.length) { toast('请先勾选要打印的单据', 'err'); return; }
      if (ids.length > 20) {
        if (!confirm(`已选 ${ids.length} 张，一次最多打印 20 张详情，是否打印前 20 张？`)) return;
      }
      const take = ids.slice(0, 20);
      toast(`正在准备 ${take.length} 张详情…`);
      const blocks = [];
      for (const id of take) {
        try {
          const j = await api('/api/erp/docs/' + id);
          const d = (j && (j.doc || j.data || j)) || {};
          const lines = d.lines || d.items || [];
          const lineRows = lines.map((ln, i) => `<tr>
            <td>${i + 1}</td><td>${ln.sku || ''}</td><td>${ln.name || ln.product_name || ''}</td>
            <td class="num">${ln.qty || 0}</td><td class="num">${ln.price != null ? ln.price : ''}</td>
            <td class="num">${ln.amt != null ? ln.amt : ((Number(ln.qty||0)*Number(ln.price||0))||'')}</td>
          </tr>`).join('');
          blocks.push(`<section style="page-break-after:always;margin-bottom:24px">
            <h3>${d.doc_no || id} · ${d.type_label || d.doc_type || ''}</h3>
            <p>日期 ${d.doc_date || ''}　往来 ${d.partner_name || ''}　仓库 ${d.warehouse || ''}　状态 ${statusText(d.status, d)}</p>
            <p>数量 ${d.total_qty || 0}　金额 ${money(d.total_amt)}　备注 ${d.remark || ''}</p>
            <table><thead><tr><th>#</th><th>货号</th><th>品名</th><th>数量</th><th>单价</th><th>金额</th></tr></thead>
            <tbody>${lineRows || '<tr><td colspan="6">无明细</td></tr>'}</tbody></table>
          </section>`);
        } catch (e) {
          blocks.push(`<section><h3>单据 ${id}</h3><p style="color:#b91c1c">加载失败：${(e && e.message) || e}</p></section>`);
        }
      }
      const w = window.open('', '_blank');
      if (!w) { toast('浏览器拦截了打印窗口', 'err'); return; }
      w.document.write(`<html><head><title>已选单据详情</title><style>
        body{font:13px sans-serif;padding:16px} table{border-collapse:collapse;width:100%}
        th,td{border:1px solid #ccc;padding:4px 6px} th{background:#f1f5f9} .num{text-align:right}
      </style></head><body>${blocks.join('')}</body></html>`);
      w.document.close();
      w.focus();
      w.print();
    };
    $('btnDocsPrintList').onclick = () => printDocsList(false);
    if ($('btnDocsPrintMore')) {
      $('btnDocsPrintMore').onclick = (e) => {
        e.stopPropagation();
        const menu = $('docsPrintMenu');
        if (!menu) return;
        menu.hidden = !menu.hidden;
        $('btnDocsPrintMore').setAttribute('aria-expanded', menu.hidden ? 'false' : 'true');
      };
    }
    if ($('docsPrintMenu')) {
      $('docsPrintMenu').onclick = (e) => {
        const b = e.target.closest('button[data-print]');
        if (!b) return;
        $('docsPrintMenu').hidden = true;
        const k = b.dataset.print;
        if (k === 'list') printDocsList(false);
        else if (k === 'preview') printDocsList(true);
        else if (k === 'selected') printSelectedDetails().catch((err) => toast(err.message || '打印失败', 'err'));
        else if (k === 'labels') printSelectedProductLabels().catch((err) => toast(err.message || '标签打印失败', 'err'));
        else if (k === 'logistics') printLogisticsWaybills().catch((err) => toast(err.message || '打印物流单失败', 'err'));
      };
    }
    document.addEventListener('click', () => {
      if ($('docsPrintMenu')) $('docsPrintMenu').hidden = true;
    });
  }
  if ($('btnDocsExportList')) {
    $('btnDocsExportList').onclick = () => {
      const rows = [...document.querySelectorAll('#docsTable tbody tr')];
      if (!rows.length) { toast('无数据可导出', 'err'); return; }
      const scope = docsSelectedIds && docsSelectedIds.size
        ? `已勾选 ${docsSelectedIds.size} 张`
        : `当前列表共 ${rows.length} 行`;
      if (!confirm(`确认导出？\n范围：${scope}\n格式：CSV（可用 Excel 打开）`)) return;
      const lines = [['单号','类型','日期','往来','仓库','数量','金额','状态'].join(',')];
      const selected = docsSelectedIds && docsSelectedIds.size ? docsSelectedIds : null;
      rows.forEach((tr) => {
        if (selected) {
          const id = tr.dataset.docId || (tr.querySelector('.doc-check') || {}).dataset?.id;
          if (!id || !selected.has(String(id))) return;
        }
        const tds = [...tr.querySelectorAll('td')].map((td) => '"' + (td.textContent || '').trim().replace(/"/g, '""') + '"');
        // fullOps: checkbox, #, 单号...
        if (tds.length >= 10) lines.push([tds[2], tds[3], tds[4], tds[5], tds[6], tds[7], tds[8], tds[9]].join(','));
      });
      if (lines.length <= 1) { toast('勾选范围内无可导出行', 'err'); return; }
      const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = (docsType || 'docs') + '_list.csv';
      a.click();
      URL.revokeObjectURL(a.href);
      toast(`已导出 ${lines.length - 1} 行`);
    };
  }
  document.addEventListener('click', () => {
    closeFloatingMoreMenus();
  });
  document.addEventListener('scroll', () => {
    closeFloatingMoreMenus();
  }, true);
  window.addEventListener('resize', () => {
    closeFloatingMoreMenus();
  });
  if ($('btnQuickSaleFocus')) $('btnQuickSaleFocus').onclick = () => {
    ensureTab('home', '我的工作台'); showTab('home');
    $('qsProduct').focus();
  };
  if ($('qsProduct')) {
    $('qsProduct').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); qsAddFromInput().catch((err) => toast(err.message, 'err')); }
    });
  }
  if ($('globalQ')) {
    $('globalQ').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); runGlobalSearch().catch((err) => toast(err.message, 'err')); }
    });
    $('globalQ').addEventListener('blur', () => setTimeout(() => { if ($('globalHits')) $('globalHits').style.display = 'none'; }, 200));
  }
  document.addEventListener('keydown', (e) => {
    const tag = (e.target && e.target.tagName) || '';
    const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (e.target && e.target.isContentEditable);
    // UX-046：Esc 逐层关闭浮层（帮助 → 列自定义 → 高级查询 → 更多菜单）
    if (e.key === 'Escape') {
      const help = $('hotkeyHelpModal');
      if (help && !help.hidden) {
        e.preventDefault();
        help.hidden = true;
        return;
      }
      if ($('msgCenterModal') && !$('msgCenterModal').hidden) {
        e.preventDefault();
        closeMsgCenter();
        return;
      }
      if ($('docsColumnsPanel') && !$('docsColumnsPanel').hidden) {
        e.preventDefault();
        $('docsColumnsPanel').hidden = true;
        return;
      }
      if ($('docsPrintMenu') && !$('docsPrintMenu').hidden) {
        e.preventDefault();
        $('docsPrintMenu').hidden = true;
        return;
      }
      if ($('docsBatchMenu') && !$('docsBatchMenu').hidden) {
        e.preventDefault();
        $('docsBatchMenu').hidden = true;
        return;
      }
      if ($('panelDocs') && $('panelDocs').classList.contains('on') && docsAdvOpen) {
        e.preventDefault();
        setDocsAdvOpen(false);
        return;
      }
      if ((window.ErpTable && typeof window.ErpTable.isActionSheetOpen === 'function' && window.ErpTable.isActionSheetOpen())
        || document.querySelector('.doc-more-menu:not([hidden]), .goods-more-menu:not([hidden])')) {
        e.preventDefault();
        closeFloatingMoreMenus();
        return;
      }
    }
    if (e.key === 'F1') {
      e.preventDefault();
      // UX-045：单据列表且可新建 → 直接开新单；否则回工作台开单聚焦
      if ($('panelDocs') && $('panelDocs').classList.contains('on') && docsType && $('btnNewDoc') && !$('btnNewDoc').disabled) {
        openNewDoc(docsType).catch((err) => toast(err.message || '开单失败', 'err'));
        return;
      }
      ensureTab('home', '我的工作台'); showTab('home');
      if ($('qsProduct')) $('qsProduct').focus();
      return;
    }
    // UX-047：快捷键帮助（? 或 Ctrl+/，输入框内不触发）
    if (!typing && (e.key === '?' || (e.key === '/' && (e.ctrlKey || e.metaKey)))) {
      e.preventDefault();
      showHotkeyHelp();
    }
  });

  function showHotkeyHelp() {
    let box = $('hotkeyHelpModal');
    if (!box) {
      box = document.createElement('div');
      box.id = 'hotkeyHelpModal';
      box.className = 'hotkey-help-modal';
      box.innerHTML = `
        <div class="hotkey-help-card" role="dialog" aria-label="快捷键帮助">
          <div class="hotkey-help-head"><strong>快捷键帮助</strong>
            <button type="button" class="btn-ghost" id="btnHotkeyHelpClose">关闭</button></div>
          <table class="gjp hotkey-help-table"><tbody>
            <tr><td>F1</td><td>单据列表：新建；其它：工作台快速开单</td></tr>
            <tr><td>/</td><td>聚焦当前列表搜索框</td></tr>
            <tr><td>Enter</td><td>搜索 / 打开当前行单据</td></tr>
            <tr><td>Esc</td><td>逐层关闭帮助/列设置/高级查询/更多菜单；清空搜索</td></tr>
            <tr><td>↑ ↓</td><td>列表上下移动当前行</td></tr>
            <tr><td>空格</td><td>勾选当前行</td></tr>
            <tr><td>Home / End</td><td>跳到本页首/尾行</td></tr>
            <tr><td>PageUp / PageDown</td><td>翻页</td></tr>
            <tr><td>Ctrl/⌘ + A</td><td>全选本页</td></tr>
            <tr><td>? 或 Ctrl/⌘ + /</td><td>打开本帮助</td></tr>
          </tbody></table>
          <p class="hotkey-help-tip">对齐管家婆连续作业习惯；输入框内输入时快捷键自动让路。</p>
        </div>`;
      document.body.appendChild(box);
      box.addEventListener('click', (ev) => { if (ev.target === box) box.hidden = true; });
      const c = $('btnHotkeyHelpClose');
      if (c) c.onclick = () => { box.hidden = true; };
    }
    box.hidden = false;
  }
  window.showHotkeyHelp = showHotkeyHelp;

  // 仅手机窄屏：点内容区收起侧栏；网页 / Mac 大屏侧栏固定不藏
  $('content').addEventListener('pointerdown', (e) => {
    if (!isPhoneShell() || !sideOpen) return;
    if (e.target.closest('#flyout')) return;
    openSide(false);
  }, { passive: true });

  (async function boot() {
    applyStoreBrandChrome();
    const usersP = loadUsers().catch(() => {});
    if (!(token && user)) await usersP;
    if (token && user) {
      // 先静默验票，避免坏 token 连环打 401 刷红控制台
      try {
        const headers = { 'Content-Type': 'application/json', 'X-Zezong-Token': token };
        const res = await fetch('/api/me', { headers });
        if (!res.ok) { logout(true); return; }
        await enterApp();
        return;
      } catch (_) {
        logout(true);
      }
    }
    const saved = localStorage.getItem(USER_KEY);
    if (saved && $('user') && $('user').value) tryAutoLoginFromPick();
  })();

  // —— PWA：注册 Service Worker +「添加到主屏幕」——
  (function setupPwa() {
    let deferredPrompt = null;
    const btn = $('btnPwaInstall');
    const tip = $('loginPwaTip');
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches
      || window.navigator.standalone === true;
    if (isStandalone && tip) tip.textContent = '已从主屏幕打开 · 全屏运行';
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }
    window.addEventListener('beforeinstallprompt', (e) => {
      e.preventDefault();
      deferredPrompt = e;
      if (btn && !isStandalone) btn.hidden = false;
    });
    if (btn) {
      btn.onclick = async () => {
        if (!deferredPrompt) {
          alert('请用手机浏览器菜单里的「添加到主屏幕 / 安装应用」。\n· iPhone：Safari → 分享 → 添加到主屏幕\n· Android：Chrome → 菜单 → 安装应用 / 添加到主屏幕');
          return;
        }
        deferredPrompt.prompt();
        try { await deferredPrompt.userChoice; } catch (_) {}
        deferredPrompt = null;
        btn.hidden = true;
      };
    }
  })();

  // iShop 类实时：首页每 30 秒轻刷新（有登录态时）
  setInterval(() => {
    if (!token || !user) return;
    if (activeTab !== 'home') return;
    refreshHome().catch(() => {});
  }, 30000);

  // 冒烟/调试：暴露开菜单入口
  window.openItem = openItem;
  window.__zezongOpenItem = openItem;
  window.showMsgCenter = showMsgCenter;
  window.printLogisticsWaybills = printLogisticsWaybills;

  // 导出/打印工具栏（库存 & 商品）
  function downloadCSV(filename, headers, rows) {
    const csv = ['\ufeff' + headers.join(','), ...rows.map(r => r.map(c => '"' + String(c == null ? '' : c).replace(/"/g, '""') + '"').join(','))].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename; a.click();
    URL.revokeObjectURL(url);
  }

  window.exportStockCSV = function () {
    const rows = window._stockRows || [];
    if (!rows.length) return alert('暂无库存数据可导出');
    const headers = ['仓库', '商品名称', '商品编号', '库存量', '成本均价', '库存金额', '单位'];
    const data = rows.map(r => {
      const qty = Number(r.stock_qty != null ? r.stock_qty : r.qty || 0);
      const cost = Number(r.cost || r.avg_cost || 0);
      return [r.warehouse || '', r.name || '', r.sku || '', qty, cost.toFixed(2), (qty * cost).toFixed(2), r.unit || ''];
    });
    downloadCSV('库存报表.csv', headers, data);
  };

  window.printStockTable = function () { window.print(); };

  window.exportProductCSV = function () {
    const rows = window._goodsRows || [];
    if (!rows.length) return alert('暂无商品数据可导出');
    const headers = ['商品编号', '商品名称', '品牌', '规格', '型号', '库存数量', '状态', '默认供应商', '进价(元)', '零售价(元)', '批发价(元)', '商品性质'];
    const data = rows.map(r => [
      r.sku || '', r.name || '', r.brand || '', r.spec || '', r.model || '',
      Number(r.stock_qty != null ? r.stock_qty : 0),
      r.status_text || (Number(r.is_stop) ? '停用' : '启用'),
      r.supplier || '',
      Number(r.cost || 0).toFixed(2),
      Number(r.price || 0).toFixed(2),
      Number(r.trade_price || 0).toFixed(2),
      r.goods_type || '普通商品'
    ]);
    downloadCSV('商品列表.csv', headers, data);
  };

  window.printProductTable = function () { window.print(); };
})();