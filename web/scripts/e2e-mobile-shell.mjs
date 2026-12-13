// 窄屏管家婆 iShop 式壳 e2e（12-13）：六个 Tab / 首页 / 客户 / 商品 / 报表中心 / 我的 / 功能分组页；≥1024 桌面壳不回退。
// 前置：后端（一次性数据目录 + seed-demo；商品有库存更佳）与 `npm run dev`（或 vite --port）已在跑。
// 用法：node scripts/e2e-mobile-shell.mjs [前端地址] [后端地址]   CHROME_PATH 指向 Chrome；E2E_OUT 截图目录。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome', headless: true, args: ['--no-sandbox'] });
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

async function open(viewport, path) {
  const touch = viewport.width < 1024;
  const ctx = await browser.newContext({ viewport, hasTouch: touch, isMobile: touch });
  await ctx.addInitScript(([t, u]) => {
    if (sessionStorage.getItem('__seeded')) return;
    sessionStorage.setItem('__seeded', '1');
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:a2hs-dismissed', String(Date.now()));
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(web + path);
  return { ctx, page, errors };
}
const box = (loc) => loc.evaluate((el) => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, b: r.bottom }; });
const shot = (page, name) => page.screenshot({ path: `${out}/mshell-${name}.png` });

/* ───────── 390 手机：五屏 ───────── */
{
  const { ctx, page, errors } = await open({ width: 390, height: 844 }, '/');
  await page.waitForSelector('[data-m-page="home"]');

  // 壳：六个 Tab，首页自带页头（无壳层顶栏 / 标签条）
  const labels = await page.locator('.zz-bottomtabs .zz-bt').allInnerTexts();
  check(labels.join('|') === '首页|客户|商品|报表|沟通|我的', `390 Tab：${labels.join('/')}`);
  check((await page.locator('.zz-topbar').count()) === 0 && (await page.locator('.zz-tabs').count()) === 0, '390 首页：无壳层顶栏 / 标签条（自带页头）');

  // 首页
  check((await page.locator('[data-mh-hero]').innerText()).includes('今日实际销售金额'), '390 首页：今日实际销售金额大字区');
  check(/应收/.test(await page.locator('.mh-hero-sub').innerText()) && /实际销售数量/.test(await page.locator('.mh-hero-sub').innerText()), '390 首页：应收 / 实际销售数量');
  const amtBox = await box(page.locator('[data-mh-amt]'));
  const amtFs = await page.locator('[data-mh-amt]').evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
  check(amtFs >= 28, `390 首页：金额大字 ${amtFs}px`);
  check((await page.locator('.mh-grid button').allInnerTexts()).join('|') === '进货|销售|库存|财务', '390 首页：四宫格 进货/销售/库存/财务');
  const quickTitles = await page.locator('.mh-quick .m-entry-title').allInnerTexts();
  check(quickTitles.length >= 3 && quickTitles.includes('销售订单'), `390 首页：快捷功能 ${quickTitles.join('/')}`);
  const plus = await box(page.locator('.mh-quick .m-entry-plus').first());
  check(plus.w >= 44 && plus.h >= 44, `390 首页：右侧红「+」热区 ${plus.w.toFixed(0)}x${plus.h.toFixed(0)}`);
  const bodyFs = await page.locator('.mh-quick .m-entry-title').first().evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
  check(bodyFs <= 14.5, `390 首页：快捷功能标题字号 ${bodyFs}px（对齐管家婆 14）`);
  await shot(page, '1-home');
  check(['库存查询', '商品', '价格跟踪报表', '经营历程', '利润分析'].every((t) => quickTitles.some((q) => q.includes(t))) && quickTitles.some((q) => q.includes('概况')), `390 首页：快捷含 库存查询/商品/价格跟踪/经营概况/经营历程/利润分析（${quickTitles.length} 项）`);
  check(/往来欠款/.test(quickTitles.join('|')), '390 首页：往来欠款入口');
  check(/您的商品总数:\d+/.test(await page.locator('[data-entry="goods_list"]').innerText()), '390 首页：商品行显示「您的商品总数:N」');
  const mb = await box(page.locator('[data-mh-menu]'));
  const sb = await box(page.locator('[data-mh-scan]'));
  const searchBox = await box(page.locator('.mh-top .m-search'));
  check(mb.x + mb.w <= sb.x + 1 && mb.w >= 32 && mb.h >= 36, `390 首页：三条杠在扫码左侧（${mb.w.toFixed(0)}x${mb.h.toFixed(0)}）`);
  check(searchBox.w >= 100, `390 首页：搜索框缩短后仍可用（${searchBox.w.toFixed(0)}px）`);
  check((await page.locator('.zz-side.is-open').count()) === 0, '390 首页：侧栏默认收起');
  await page.locator('[data-mh-menu]').click();
  await page.waitForSelector('.zz-side.is-open .zz-nav-item');
  await page.waitForTimeout(300);
  const navTexts = await page.locator('.zz-side.is-open .zz-nav-item').allInnerTexts();
  check(['商品', '客户', '进货', '销售', '库存', '财务', '报表'].every((t) => navTexts.some((n) => n.includes(t))), `390 三条杠：侧栏抽屉打开，含 ${navTexts.length} 个一级项`);
  check((await page.locator('.zz-side-mask').count()) === 1, '390 三条杠：打开后有遮罩');
  await shot(page, '1b-home-drawer');
  await page.locator('.zz-side.is-open .zz-nav-item', { hasText: '销售' }).first().click();
  await page.waitForSelector('.zz-fly .zz-fly-item');
  await page.locator('.zz-fly .zz-fly-item').first().click();
  await page.waitForFunction(() => location.pathname !== '/');
  check((await page.locator('.zz-side.is-open').count()) === 0 && (await page.locator('.zz-side-mask').count()) === 0, `390 三条杠：点菜单项跳转 ${new URL(page.url()).pathname} 并收起抽屉`);
  await page.locator('.zz-bt', { hasText: '首页' }).click();
  await page.waitForSelector('[data-m-page="home"]');
  await page.locator('[data-mh-menu]').click();
  await page.waitForSelector('.zz-side.is-open');
  await page.locator('.zz-side-mask').click({ position: { x: 370, y: 400 } });
  await page.waitForFunction(() => !document.querySelector('.zz-side.is-open'));
  check((await page.locator('.zz-bottomtabs .zz-bt').allInnerTexts()).join('|') === '首页|客户|商品|报表|沟通|我的', '390 三条杠：点遮罩收起，底栏六 Tab 不变');
  // 搜索：功能下拉
  await page.fill('[data-mh-search]', '销售订单');
  await page.waitForSelector('[data-mh-results] .mh-res');
  check((await page.locator('[data-mh-results] .mh-res').count()) >= 2, '390 首页：搜索「销售订单」出功能 + 搜商品 / 搜客户');
  await page.fill('[data-mh-search]', '');
  // 四宫格 → 功能分组页，红「+」直达开单
  await page.locator('.mh-grid [data-grid="sales"]').click();
  await page.waitForURL(/\/m\/group\/sales$/);
  await page.waitForSelector('[data-m-page="group"] .m-entry');
  check((await page.locator('[data-m-page="group"] .m-band').count()) >= 1, '390 销售分组页：按列分段');
  const aligned = await page.locator('[data-m-page="group"] .m-entry-main:not(.has-desc)').first().evaluate((el) => {
    const i = el.querySelector('.m-entry-ico').getBoundingClientRect();
    const t = el.querySelector('.m-entry-title').getBoundingClientRect();
    return Math.abs((i.top + i.height / 2) - (t.top + t.height / 2));
  });
  check(aligned <= 3, `390 分组页：无说明行的图标与标题垂直居中（偏差 ${aligned.toFixed(1)}px）`);
  check((await page.locator('.zz-bt.is-active').innerText()) === '首页', '390 销售分组页：底部仍高亮「首页」');
  await page.locator('[data-m-page="group"] [data-entry="0/so"] .m-entry-plus').click();
  await page.waitForURL(/\/sales\/orders\/new$/);
  check((await page.locator('.zz-bottomtabs').count()) === 0, '390 开单页：隐藏底部 Tab（保存栏优先）');

  // 客户
  await page.goto(web + '/');
  await page.waitForSelector('[data-m-page="home"]');
  await page.locator('.zz-bt', { hasText: '客户' }).click();
  await page.waitForSelector('[data-m-page="partners"] [data-pm-list] .pm-row');
  const head = await page.locator('[data-m-page="partners"] .m-head').innerText();
  check(/批量操作/.test(head) && /客户/.test(head) && /供应商/.test(head) && /新增/.test(head), '390 客户：批量操作｜客户/供应商｜+新增');
  check((await page.locator('[data-pm-sum]').innerText()).match(/共\d+个/) !== null, `390 客户：汇总条「${(await page.locator('[data-pm-sum]').innerText()).replace(/\s+/g, ' ')}」`);
  const rowTxt = await page.locator('.pm-row').first().innerText();
  check(/应收/.test(rowTxt), `390 客户：行含应收（${rowTxt.replace(/\s+/g, ' ').slice(0, 40)}）`);
  check(/打电话/.test(rowTxt), '390 客户：每行都有「打电话」（无号码时置灰）');
  const nRows = await page.locator('.pm-row').count();
  await page.fill('[data-pm-search]', '深圳');
  await page.waitForTimeout(600);
  const nSearch = await page.locator('.pm-row').count();
  check(nSearch >= 1 && nSearch <= nRows, `390 客户：搜索「深圳」${nRows} → ${nSearch}`);
  await page.fill('[data-pm-search]', '');
  await page.waitForTimeout(600);
  // 分类抽屉
  await page.locator('[data-pm-cat]').click();
  await page.waitForSelector('.mps-drawer:visible .mps-row');
  check((await page.locator('.mps-drawer:visible .mps-row').first().innerText()).includes('全部分类'), '390 客户：分类抽屉首行「全部分类」');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  // 排序钮：高/低切换
  const s0 = await page.locator('[data-pm-sort]').innerText();
  await page.locator('[data-pm-sort]').click();
  const s1 = await page.locator('[data-pm-sort]').innerText();
  check(/从高到低/.test(s0) && /从低到高/.test(s1), `390 客户：应收排序切换（${s0.trim()} → ${s1.trim()}）`);
  // 批量
  await page.locator('[data-pm-batch]').click();
  await page.locator('.pm-row').first().click();
  check((await page.locator('[data-pm-batchbar]').innerText()).includes('已选 1'), '390 客户：批量操作选中 1 户');
  await page.locator('[data-pm-batch]').click();
  await shot(page, '2-customers');
  // 供应商切换
  await page.locator('[data-pm-seg] button', { hasText: '供应商' }).click();
  await page.waitForURL(/\/suppliers$/);
  await page.waitForSelector('[data-m-page="partners"]');
  check((await page.locator('.zz-bt.is-active').innerText()) === '客户', '390 供应商：底部仍高亮「客户」');
  check(/应付/.test(await page.locator('[data-pm-sum]').innerText()), '390 供应商：汇总条是应付');

  // 商品
  await page.locator('.zz-bt', { hasText: '商品' }).click();
  await page.waitForSelector('[data-m-page="goods"] [data-gm-list] .gm-row');
  const gh = await page.locator('[data-m-page="goods"] .m-head').innerText();
  check(/批量操作/.test(gh) && /商品/.test(gh) && /套餐/.test(gh) && /新增/.test(gh), '390 商品：批量｜商品/套餐｜+新增');
  const filt = await page.locator('[data-m-page="goods"] .m-filter-row').innerText();
  check(/全部分类/.test(filt) && /全部仓库/.test(filt) && /库存数量/.test(filt) && /筛选/.test(filt), `390 商品：分类/仓库/库存排序/筛选「${filt.replace(/\s+/g, ' ')}」`);
  check(/库存总数量/.test(await page.locator('[data-gm-sum]').innerText()), `390 商品：汇总「${(await page.locator('[data-gm-sum]').innerText()).replace(/\s+/g, ' ')}」`);
  const gRow = await page.locator('.gm-row').first().innerText();
  check(['商品性质', '零售价', '批发价', '库存数量', '品牌', '规格', '型号'].every((k) => gRow.includes(k)), '390 商品：行含 性质/零售价/批发价/库存/品牌/规格/型号');
  // 库存排序：点一下 → 高到低，数量应单调不增
  const qtyOf = async () => (await page.locator('.gm-row').allInnerTexts()).map((t) => Number((/库存数量：([\d,.-]+)/.exec(t) || [])[1]?.replace(/,/g, '')));
  await page.locator('[data-gm-sort]').click();
  await page.waitForTimeout(900);
  const desc = await qtyOf();
  check(desc.length > 1 && desc.every((v, i) => i === 0 || v <= desc[i - 1]), `390 商品：库存高到低 ${desc.slice(0, 5).join(',')}`);
  await page.locator('[data-gm-sort]').click();
  await page.waitForTimeout(900);
  const asc = await qtyOf();
  check(asc.length > 1 && asc.every((v, i) => i === 0 || v >= asc[i - 1]), `390 商品：库存低到高 ${asc.slice(0, 5).join(',')}`);
  // 分类（库里有分类时）：选一类后行数变少，「全部分类」恢复
  await page.locator('[data-gm-cat]').click();
  await page.waitForSelector('.mps-drawer:visible .mps-row');
  const catRows = await page.locator('.mps-drawer:visible .mps-row').allInnerTexts();
  if (catRows.length > 1) {
    const before = await page.locator('.gm-row').count();
    await page.locator('.mps-drawer:visible .mps-row').nth(1).click();
    await page.waitForTimeout(900);
    const after = await page.locator('.gm-row').count();
    check(after >= 1 && after <= before && (await page.locator('[data-gm-cat]').innerText()).trim() === catRows[1].replace(/[✓\s　]/g, ''), `390 商品：分类选「${catRows[1].trim()}」${before} → ${after}`);
    await page.locator('[data-gm-cat]').click();
    await page.waitForSelector('.mps-drawer:visible .mps-row');
    await page.locator('.mps-drawer:visible .mps-row').first().click();
    await page.waitForTimeout(900);
    check((await page.locator('[data-gm-cat]').innerText()).includes('全部分类') && (await page.locator('.gm-row').count()) === before, '390 商品：选「全部分类」恢复');
  } else {
    await page.keyboard.press('Escape');
    check(true, '390 商品：库里没有分类，跳过分类选择');
  }
  // 仓库
  await page.locator('[data-gm-wh]').click();
  await page.waitForSelector('.mps-drawer:visible .mps-row');
  const whRows = await page.locator('.mps-drawer:visible .mps-row').allInnerTexts();
  if (whRows.length > 1) {
    const sum0 = await page.locator('[data-gm-sum]').innerText();
    await page.locator('.mps-drawer:visible .mps-row').nth(1).click();
    await page.waitForTimeout(900);
    check((await page.locator('[data-gm-wh]').innerText()).trim() === whRows[1].replace('✓', '').trim(), `390 商品：仓库选「${whRows[1].trim()}」`);
    check((await page.locator('[data-gm-sum]').innerText()) !== '' && sum0 !== undefined, '390 商品：选仓库后汇总仍在');
  } else check(true, '390 商品：库里没有仓库档案，跳过仓库选择');
  // 「…」更多
  await page.locator('.gm-more').first().click();
  await page.waitForSelector('.gm-acts:visible');
  check((await page.locator('.gm-acts .zz-op').count()) === 3, '390 商品：「…」出 详情 / 编辑 / 删除');
  await page.keyboard.press('Escape');
  await shot(page, '3-goods');

  // 报表中心
  await page.locator('.zz-bt', { hasText: '报表' }).click();
  await page.waitForSelector('[data-m-page="reports"] .m-entry');
  const bands = await page.locator('[data-m-page="reports"] .m-band').allInnerTexts();
  check(['进货', '销售', '库存', '财务', '业务'].every((b) => bands.includes(b)), `390 报表中心：分组 ${bands.join('/')}`);
  const repText = await page.locator('[data-m-page="reports"]').innerText();
  check(['历史库存查询', '库存分布表', '库存周转率报表', '利润表', '资产负债表', '利润分析', '费用报表', '价格跟踪报表', '赠品报表'].every((t) => repText.includes(t)), '390 报表中心：库存 / 财务 / 业务组补全（库存分布 / 周转率 / 利润表 / 资产负债表 / 价格跟踪 / 赠品…）');
  const e0 = await page.locator('[data-m-page="reports"] .m-entry').first().innerText();
  check(/经营概况/.test(e0) && /体检企业经营情况/.test(e0), '390 报表中心：经营概况 + 一句说明');
  check((await page.locator('[data-m-page="reports"] .m-entry-arrow').count()) >= 10, '390 报表中心：每行右箭头');
  await shot(page, '4-reports');
  await page.locator('[data-entry="进货/purchase_analysis"] .m-entry-main').click();
  await page.waitForURL(/\/reports\//);
  check((await page.locator('.zz-topbar').count()) === 1 && (await page.locator('[data-topbar-back]').isVisible()), '390 报表详情：保留壳层顶栏并有返回钮');
  await page.goBack();
  await page.waitForSelector('[data-m-page="reports"]');

  // 我的
  await page.locator('.zz-bt', { hasText: '我的' }).click();
  await page.waitForSelector('[data-m-page="me"] .m-entry');
  check((await page.locator('.me-tag').innerText()) === '当前企业', '390 我的：企业名 + 当前企业');
  const meText = await page.locator('[data-m-page="me"]').innerText();
  check(['基础档案', '系统设置', '帮助中心', '服务'].every((k) => meText.includes(k)), '390 我的：入口列表（基础档案 / 系统设置 / 帮助中心 / 服务 …）');
  check(meText.includes('审核中心') && !meText.includes('员工账号/权限'), '390 我的：有审核中心；陈犇无 erp.operators，不显示员工账号/权限');
  check(!/投诉|隐私协议|第三方信息|管家婆AI/.test(meText), '390 我的：不放无对应页的投诉 / 隐私 / 第三方清单');
  await shot(page, '5-me');
  await page.locator('[data-entry="settings"] .m-entry-main').click();
  await page.waitForURL(/\/m\/group\/settings$/);
  check((await page.locator('.zz-bt.is-active').innerText()) === '我的', '390 系统设置分组页：底部高亮「我的」');
  check(errors.length === 0, `390：无页面错误 ${errors.join(' | ')}`);
  await ctx.close();
}

/* ───────── 390：有员工管理权限的账号（张正博）在「我的」里看到「员工账号/权限」 ───────── */
{
  const admin = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '张正博', password: '' }) })).json();
  if (admin.token) {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
    await ctx.addInitScript(([t, u]) => {
      localStorage.setItem('zezong_token', t);
      localStorage.setItem('zezong_user', u);
      localStorage.setItem('zz:a2hs-dismissed', String(Date.now()));
    }, [admin.token, admin.user]);
    const page = await ctx.newPage();
    await page.goto(web + '/me');
    await page.waitForSelector('[data-m-page="me"] .m-entry');
    const t = await page.locator('[data-m-page="me"]').innerText();
    check(t.includes('员工账号/权限') && t.includes('审核中心'), '390 我的（张正博）：员工账号/权限 + 审核中心');
    await ctx.close();
  } else check(true, '390 我的（张正博）：本机登录名单没有该账号，跳过');
}

/* ───────── 820 平板（<1024）同走窄屏壳；1280 / 1920 桌面壳不回退 ───────── */
{
  const { ctx, page } = await open({ width: 820, height: 1180 }, '/customers');
  await page.waitForSelector('[data-m-page="partners"]');
  check((await page.locator('.zz-bottomtabs').count()) === 1, '820：窄屏壳（底部 Tab）');
  await ctx.close();
}
for (const [w, h] of [[1024, 800], [1280, 800], [1920, 1080]]) {
  const { ctx, page } = await open({ width: w, height: h }, '/');
  await page.waitForSelector('.zz-topbar');
  check((await page.locator('.zz-bottomtabs').count()) === 0, `${w} 桌面：无底部 Tab`);
  check((await page.locator('.zz-side').count()) === 1 && (await page.locator('.zz-tabs').count()) === 1, `${w} 桌面：侧栏 + 标签条`);
  check((await page.locator('.home-card').count()) >= 4 && (await page.locator('[data-m-page]').count()) === 0, `${w} 桌面：首页是模块卡片`);
  check(!(await page.locator('[data-topbar-back]').isVisible()), `${w} 桌面：顶栏无返回钮`);
  await page.goto(web + '/customers');
  await page.waitForSelector('.zz-applist, .so-table');
  check((await page.locator('[data-m-page="partners"]').count()) === 0 && (await page.locator('.lfb').count()) === 1, `${w} 桌面：客户页仍是筛选条 + 表格`);
  await page.goto(web + '/goods');
  await page.waitForSelector('.pl-tree');
  check((await page.locator('[data-m-page="goods"]').count()) === 0, `${w} 桌面：商品页仍有左侧分类树`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
