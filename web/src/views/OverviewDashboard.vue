<script setup>
// 概况（只读，对齐管家婆首页「概况详情」）：收入 / 销售成本 / 费用 / 利润四卡（含月环比）、按日趋势、结算账户余额、
// 应收 / 应付排行、今日销售、热销商品。数据来自 /api/erp/overview?period=…（仅已过账单据），不写任何数据。
defineOptions({ name: 'Overview' });
import { computed, onActivated, ref, watch } from 'vue';
import { fetchOverview } from '@/api/systemTools';
import { OVERVIEW_PAGE as P, OVERVIEW_PERIODS, OVERVIEW_TREND_METRICS, momText, periodPrefix, trendPoints } from '@/api/adapters/systemTools';
import { useHotkeys } from '@/composables/useHotkeys';
import { fmtMoney } from '@/utils';

const period = ref('month');
const metric = ref('profit');
const side = ref('ar');
const data = ref(null);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const cards = computed(() => {
  const k = data.value ? data.value.kpi : null;
  const p = periodPrefix(period.value) || '累计';
  return [
    { key: 'revenue', label: `${p}收入`, val: k ? k.revenue : 0, mom: k ? k.mom.revenue : null, tone: 'blue' },
    { key: 'sales_cost', label: `${p}销售成本`, val: k ? k.salesCost : 0, mom: k ? k.mom.salesCost : null, tone: 'green' },
    { key: 'expense', label: `${p}费用`, val: k ? k.expense : 0, mom: k ? k.mom.expense : null, tone: 'orange' },
    { key: 'profit', label: `${p}利润`, val: k ? k.profit : 0, mom: k ? k.mom.profit : null, tone: 'red' },
  ];
});

const W = 640;
const H = 160;
const points = computed(() => trendPoints(data.value ? data.value.trend : [], metric.value, { w: W, h: H }));
const polyline = computed(() => points.value.map((p) => `${p.x},${p.y}`).join(' '));
const trendFoot = computed(() => {
  const ps = points.value;
  if (!ps.length) return '';
  const m = OVERVIEW_TREND_METRICS.find((x) => x.value === metric.value);
  return `${ps[0].label} → ${ps[ps.length - 1].label} · ${ps.length} 天 · 当前指标「${m ? m.label : metric.value}」`;
});
const arap = computed(() => (data.value ? (side.value === 'ap' ? data.value.ap : data.value.ar) : []));
const arapTotal = computed(() => (data.value ? (side.value === 'ap' ? data.value.apTotal : data.value.arTotal) : 0));

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const d = await fetchOverview(period.value);
    if (my === seq) data.value = d;
  } catch (e) {
    if (my === seq) loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}
watch(period, load);
onActivated(load);
useHotkeys({ F5: () => load() });
</script>

<template>
  <div class="zz-page ov" data-overview>
    <div class="ov-top">
      <h2 class="zz-page-title">{{ P.title }}<small v-if="data && data.company"> · {{ data.company }}</small></h2>
      <span v-if="data && data.updatedAt" class="ov-upd">已于 {{ data.updatedAt }} 更新</span>
    </div>
    <div class="ov-seg" role="group" aria-label="统计周期" data-ov-period>
      <button v-for="p in OVERVIEW_PERIODS" :key="p.value" type="button" class="ov-chip" :class="{ on: period === p.value }" :data-p="p.value" @click="period = p.value">{{ p.label }}</button>
    </div>
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="ov-alert" />

    <div v-loading="loading" class="ov-body">
      <div class="ov-kpis" data-ov-kpis>
        <div v-for="c in cards" :key="c.key" class="ov-kpi" :class="c.tone" :data-kpi="c.key">
          <div class="lab">{{ c.label }}</div>
          <div class="val">{{ fmtMoney(c.val) }}</div>
          <div class="sub">{{ momText(c.mom) }}</div>
        </div>
      </div>
      <p v-if="data" class="ov-formula" :class="{ warn: data.kpi.costMissing }">
        {{ data.kpi.costMissing ? '销售成本未同步时利润勿作决算。' : '对齐管家婆概况（仅已过账）：' }}{{ data.kpi.formula }}
      </p>

      <section class="ov-sec">
        <div class="ov-sec-h">
          <h3>经营趋势</h3>
          <div class="ov-seg sm" role="group" data-ov-metric>
            <button v-for="m in OVERVIEW_TREND_METRICS" :key="m.value" type="button" class="ov-chip" :class="{ on: metric === m.value }" :data-m="m.value" @click="metric = m.value">{{ m.label }}</button>
          </div>
        </div>
        <svg class="ov-svg" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" data-ov-trend>
          <text v-if="!points.length" x="20" y="80" fill="#94a3b8" font-size="13">暂无趋势数据</text>
          <template v-else>
            <polyline fill="none" stroke="#3b82f6" stroke-width="2.2" :points="polyline" />
            <circle v-for="(p, i) in points" :key="i" :cx="p.x" :cy="p.y" r="2.5" fill="#3b82f6" />
          </template>
        </svg>
        <p class="ov-foot">{{ trendFoot }}</p>
      </section>

      <div class="ov-cols">
        <section class="ov-sec" data-ov-accounts>
          <div class="ov-sec-h"><h3>结算账户</h3><b>{{ fmtMoney(data ? data.accountTotal : 0) }}</b></div>
          <ol class="ov-rank">
            <li v-for="a in (data ? data.accounts : []).slice(0, 8)" :key="a.key"><span class="n">{{ a.rank }}</span><span class="nm">{{ a.name }}</span><span class="amt">{{ fmtMoney(a.balance) }}</span></li>
            <li v-if="data && !data.accounts.length" class="empty">暂无结算账户</li>
          </ol>
        </section>
        <section class="ov-sec" data-ov-arap>
          <div class="ov-sec-h">
            <div class="ov-seg sm" role="group">
              <button type="button" class="ov-chip" :class="{ on: side === 'ar' }" data-side="ar" @click="side = 'ar'">应收</button>
              <button type="button" class="ov-chip" :class="{ on: side === 'ap' }" data-side="ap" @click="side = 'ap'">应付</button>
            </div>
            <b>{{ side === 'ap' ? '应付合计 ' : '应收合计 ' }}{{ fmtMoney(arapTotal) }}</b>
          </div>
          <ol class="ov-rank">
            <li v-for="r in arap" :key="r.key"><span class="n">{{ r.rank }}</span><span class="nm">{{ r.name }}</span><span class="amt">{{ fmtMoney(r.balance) }}</span></li>
            <li v-if="data && !arap.length" class="empty">暂无排行</li>
          </ol>
        </section>
      </div>

      <section class="ov-sec" data-ov-today>
        <div class="ov-sec-h"><h3>今日销售</h3></div>
        <div class="ov-today">
          <span>金额 <b>{{ fmtMoney(data ? data.today.amt : 0) }}</b></span>
          <span>数量 <b>{{ Number(data ? data.today.qty : 0).toLocaleString('zh-CN') }}</b></span>
          <span>单数 <b>{{ data ? data.today.bills : 0 }}</b></span>
        </div>
      </section>

      <section class="ov-sec" data-ov-hot>
        <div class="ov-sec-h"><h3>热销 / 重点商品</h3></div>
        <ol class="ov-rank">
          <li v-for="r in (data ? data.hot : [])" :key="r.key"><span class="n">{{ r.rank }}</span><span class="nm">{{ r.name }}<small>{{ r.sku }}</small></span><span class="amt">{{ fmtMoney(r.amt) }}</span></li>
          <li v-if="data && !data.hot.length" class="empty">暂无分析数据</li>
        </ol>
      </section>
    </div>
  </div>
</template>

<style scoped>
.ov { max-width: 1100px; }
.ov-top { display: flex; align-items: baseline; justify-content: space-between; gap: var(--zz-space-12); flex-wrap: wrap; }
.ov-top small { font-size: var(--zz-fs-13); font-weight: 400; color: var(--zz-text-secondary); }
.ov-upd { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.ov-seg { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); margin: var(--zz-space-8) 0; }
.ov-seg.sm { margin: 0; }
.ov-chip { min-height: var(--zz-op-min); padding: 0 var(--zz-space-16); border: 1px solid var(--zz-border); border-radius: 999px; background: #fff; color: var(--zz-text); font-size: var(--zz-fs-13); cursor: pointer; touch-action: manipulation; }
.ov-chip.on { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9, #ecf5ff); color: var(--el-color-primary); font-weight: 600; }
.ov-alert { margin-bottom: var(--zz-space-8); }
.ov-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--zz-space-12); }
.ov-kpi { padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-left-width: 4px; border-radius: 6px; background: #fff; }
.ov-kpi.blue { border-left-color: #3b82f6; }
.ov-kpi.green { border-left-color: #22c55e; }
.ov-kpi.orange { border-left-color: #f59e0b; }
.ov-kpi.red { border-left-color: #ef4444; }
.ov-kpi .lab { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.ov-kpi .val { margin: 2px 0; font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
.ov-kpi .sub { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.ov-formula { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); line-height: 1.6; }
.ov-formula.warn { color: var(--zz-danger); }
.ov-sec { margin-top: var(--zz-space-12); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; }
.ov-sec-h { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); flex-wrap: wrap; margin-bottom: var(--zz-space-8); }
.ov-sec-h h3 { margin: 0; font-size: var(--zz-fs-14); font-weight: 600; }
.ov-svg { display: block; width: 100%; height: 160px; }
.ov-foot { margin: var(--zz-space-4) 0 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.ov-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: var(--zz-space-12); }
.ov-cols .ov-sec { margin-top: var(--zz-space-12); }
.ov-rank { margin: 0; padding: 0; list-style: none; }
.ov-rank li { display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) 0; border-bottom: 1px dashed var(--zz-border); font-size: var(--zz-fs-13); }
.ov-rank li.empty { color: var(--zz-text-secondary); justify-content: center; }
.ov-rank .n { width: 22px; height: 22px; line-height: 22px; text-align: center; border-radius: 50%; background: var(--zz-bg-subtle, #f1f5f9); font-size: var(--zz-fs-12); flex-shrink: 0; }
.ov-rank .nm { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ov-rank .nm small { margin-left: var(--zz-space-8); color: var(--zz-text-secondary); }
.ov-rank .amt { font-variant-numeric: tabular-nums; font-weight: 600; }
.ov-today { display: flex; flex-wrap: wrap; gap: var(--zz-space-8) var(--zz-space-24); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.ov-today b { margin-left: var(--zz-space-4); color: var(--zz-text); font-size: var(--zz-fs-16); font-variant-numeric: tabular-nums; }
@media (max-width: 1023.98px) {
  .ov-cols { grid-template-columns: 1fr; }
}
</style>
