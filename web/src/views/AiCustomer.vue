<script>
export default { name: 'AiCustomer' };
</script>

<script setup>
// AI客户宝工作台（文档 §3 / §8）：概览 · 客户 · 沉睡候选 · 跟进队列 · 商机 · 经营归因。
// 纯新增页面，不改任何现有 ERP 逻辑。数据来自 ai_customer_* 独立业务表；
// 未接入 / 无数据一律显示"待接入"或空状态，绝不填假数（文档红线）。
// 视觉遵守 DESIGN.md / tokens.css：全宽不包白卡、token 变量、触控热区、状态用 el-tag。
import { computed, onActivated, ref } from 'vue';
import { MagicStick, Refresh, WarningFilled } from '@element-plus/icons-vue';
import {
  fetchOverview, fetchDormant, fetchCustomers, fetchTasks, fetchOpportunities, fetchProfit,
} from '@/api/aiCustomer';

defineOptions({ name: 'AiCustomer' });

const tab = ref('overview');
const loading = ref(false);
const loadError = ref('');

const overview = ref(null);
const dormant = ref(null);
const customers = ref(null);
const tasks = ref(null);
const opps = ref(null);
const profit = ref(null);

const GRADE_LABEL = {
  S: '战略客户', A: '高价值', B: '普通成交', C: '潜客', D: '暂无需求', U: '待识别', X: '无效/拒绝',
};
const TIER_LABEL = {
  '56-90': '优先激活', '91-180': '深度跟进', '181-365': '重新开发', '366+': '重新评估',
};
function gradeLabel(g) { return GRADE_LABEL[g] || g || '待识别'; }

// 概览卡片：值为 null/未接入时显示"待接入"
const kpis = computed(() => {
  const o = overview.value;
  if (!o || o.ok === false) return null;
  const d = o.overview || {};
  return [
    { label: '沉睡候选', value: d.dormant_count, tone: 'warn' },
    { label: '新客池', value: d.new_customer_count, tone: 'info' },
    { label: '客户画像', value: d.profile_count, tone: 'plain' },
    { label: '进行中商机', value: d.opportunity_count, tone: 'success' },
  ];
});

async function load() {
  loading.value = true;
  loadError.value = '';
  try {
    if (tab.value === 'overview') overview.value = await fetchOverview();
    else if (tab.value === 'dormant') dormant.value = await fetchDormant();
    else if (tab.value === 'customers') customers.value = await fetchCustomers();
    else if (tab.value === 'tasks') tasks.value = await fetchTasks();
    else if (tab.value === 'opps') opps.value = await fetchOpportunities();
    else if (tab.value === 'profit') profit.value = await fetchProfit();
  } catch (e) {
    // 未接入（404/未实现）明确提示，不当成崩溃
    loadError.value = (e && e.message) || '数据未接入';
  } finally {
    loading.value = false;
  }
}

function onTabChange() { load(); }
onActivated(() => { if (!overview.value && !loadError.value) load(); });

const dRows = computed(() => (dormant.value && dormant.value.dormant) || []);
const cRows = computed(() => (customers.value && customers.value.rows) || []);
const tRows = computed(() => (tasks.value && tasks.value.rows) || []);
const oRows = computed(() => (opps.value && opps.value.rows) || []);
const pRows = computed(() => (profit.value && profit.value.rows) || []);
</script>

<template>
  <section class="zz-ac" aria-label="AI客户宝工作台">
    <header class="zz-ac__bar">
      <div class="zz-ac__title">
        <el-icon><MagicStick /></el-icon>
        <span>AI客户宝</span>
        <span class="zz-ac__hint">第一经营应用 · 泽连汽车端子</span>
      </div>
      <el-button text :icon="Refresh" :loading="loading" @click="load">刷新</el-button>
    </header>

    <div class="zz-ac__body">
      <div v-if="loadError" class="zz-ac__pending">
        <el-icon><WarningFilled /></el-icon>
        <span>数据未接入：{{ loadError }}</span>
        <span class="zz-ac__pending-sub">后端接口就绪后点击刷新即可显示真实数据；此处不填假数。</span>
      </div>

      <el-tabs v-model="tab" class="zz-ac__tabs" @tab-change="onTabChange">
        <!-- 概览 -->
        <el-tab-pane label="经营概览" name="overview">
          <div v-if="kpis" class="zz-ac__kpis">
            <div v-for="k in kpis" :key="k.label" class="zz-ac__kpi" :class="`is-${k.tone}`">
              <div class="zz-ac__kpi-label">{{ k.label }}</div>
              <div class="zz-ac__kpi-value">{{ k.value == null ? '待接入' : k.value }}</div>
            </div>
          </div>
          <div v-else class="zz-ac__empty">暂无数据（未接入或尚未同步）</div>
          <p class="zz-ac__note">首页核心问题：<strong>今天挣钱了没有？</strong> 利润与待审批事项优先于技术状态；真实利润以财务确认为准。</p>
        </el-tab-pane>

        <!-- 沉睡候选（55天） -->
        <el-tab-pane label="沉睡候选" name="dormant">
          <p class="zz-ac__note">口径：已确认有效销售单最新业务日期起算，第 56 天入池；排除草稿/作废/退货/红冲，在途订单不计已完成。</p>
          <el-table v-if="dRows.length" :data="dRows" size="small" border class="zz-ac__table">
            <el-table-column prop="name" label="客户" min-width="140" />
            <el-table-column prop="last_sale_date" label="最后成交" width="120" />
            <el-table-column prop="days" label="沉睡天数" width="100" align="right" />
            <el-table-column label="分层" width="120">
              <template #default="s">{{ TIER_LABEL[s.row.tier] || s.row.tier }}</template>
            </el-table-column>
            <el-table-column label="评级" width="110">
              <template #default="s"><el-tag size="small" type="info">{{ gradeLabel(s.row.grade) }}</el-tag></template>
            </el-table-column>
            <el-table-column label="触达" width="140">
              <template #default="s">
                <el-tag size="small" :type="s.row.auto_reach ? 'success' : 'warning'">
                  {{ s.row.auto_reach ? '可触达' : (s.row.hold_reason || '暂缓') }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
          <div v-else class="zz-ac__empty">暂无沉睡候选（无数据或已全部暂缓）</div>
        </el-tab-pane>

        <!-- 客户画像 -->
        <el-tab-pane label="客户画像" name="customers">
          <el-table v-if="cRows.length" :data="cRows" size="small" border class="zz-ac__table">
            <el-table-column prop="partner_id" label="客户ID" width="90" />
            <el-table-column label="等级" width="120">
              <template #default="s"><el-tag size="small">{{ gradeLabel(s.row.grade) }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="industry" label="行业" min-width="120" />
            <el-table-column prop="purchase_cycle_days" label="采购周期(天)" width="120" align="right" />
            <el-table-column prop="last_contact_date" label="最近联系" width="120" />
            <el-table-column prop="next_follow_date" label="下次跟进" width="120" />
            <el-table-column prop="owner_sales" label="负责销售" width="110" />
          </el-table>
          <div v-else class="zz-ac__empty">暂无客户画像（未同步客户身份）</div>
        </el-tab-pane>

        <!-- 跟进队列 -->
        <el-tab-pane label="跟进队列" name="tasks">
          <el-table v-if="tRows.length" :data="tRows" size="small" border class="zz-ac__table">
            <el-table-column prop="partner_id" label="客户ID" width="100" />
            <el-table-column label="状态" width="120">
              <template #default="s"><el-tag size="small" type="info">{{ s.row.state }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="channel" label="渠道" width="110" />
            <el-table-column prop="content_summary" label="内容摘要（脱敏）" min-width="200" />
            <el-table-column prop="next_action" label="下一步" min-width="160" />
          </el-table>
          <div v-else class="zz-ac__empty">暂无跟进任务</div>
        </el-tab-pane>

        <!-- 商机 -->
        <el-tab-pane label="商机" name="opps">
          <el-table v-if="oRows.length" :data="oRows" size="small" border class="zz-ac__table">
            <el-table-column prop="partner_id" label="客户ID" width="100" />
            <el-table-column prop="sku" label="型号/SKU" min-width="140" />
            <el-table-column prop="qty" label="数量" width="90" align="right" />
            <el-table-column prop="price" label="报价" width="110" align="right" />
            <el-table-column prop="lead_time" label="交期" width="110" />
            <el-table-column label="状态" width="110">
              <template #default="s"><el-tag size="small" type="warning">{{ s.row.state }}</el-tag></template>
            </el-table-column>
          </el-table>
          <div v-else class="zz-ac__empty">暂无商机（报价只写独立表，不改商品主档）</div>
        </el-tab-pane>

        <!-- 经营归因 -->
        <el-tab-pane label="经营归因" name="profit">
          <p class="zz-ac__note">归因台账为管理口径，需财务审核；撤单/退货/退款须反向调整，不等同法定净利润。</p>
          <el-table v-if="pRows.length" :data="pRows" size="small" border class="zz-ac__table">
            <el-table-column prop="order_id" label="订单" width="100" />
            <el-table-column prop="attribution_type" label="归因类型" min-width="140" />
            <el-table-column prop="ratio" label="归因比例" width="110" align="right" />
          </el-table>
          <div v-else class="zz-ac__empty">暂无归因记录（待财务审核）</div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </section>
</template>

<style scoped>
.zz-ac { display: flex; flex-direction: column; min-height: 0; height: 100%; background: var(--zz-page-bg); }
.zz-ac__bar { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-12); min-height: 40px; padding: 0 var(--zz-page-pad-x); background: var(--zz-head-bg); border-bottom: 1px solid var(--zz-border); flex: 0 0 auto; }
.zz-ac__title { display: flex; align-items: center; gap: var(--zz-space-8); font-size: var(--zz-fs-14); color: var(--zz-text); }
.zz-ac__hint { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.zz-ac__body { flex: 1 1 auto; min-height: 0; padding: var(--zz-space-12) var(--zz-page-pad-x); overflow: auto; }
.zz-ac__tabs :deep(.el-tabs__item) { min-height: var(--zz-tap-min); }
.zz-ac__kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: var(--zz-space-12); margin-bottom: var(--zz-space-16); }
.zz-ac__kpi { background: var(--zz-head-bg); border: 1px solid var(--zz-border); border-radius: 4px; padding: var(--zz-space-16); }
.zz-ac__kpi-label { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.zz-ac__kpi-value { font-size: var(--zz-fs-16); color: var(--zz-text); font-weight: 600; margin-top: var(--zz-space-8); }
.zz-ac__kpi.is-warn .zz-ac__kpi-value { color: var(--zz-warn-text); }
.zz-ac__kpi.is-info .zz-ac__kpi-value { color: var(--zz-info-text); }
.zz-ac__kpi.is-success .zz-ac__kpi-value { color: var(--zz-success-text); }
.zz-ac__note { font-size: var(--zz-fs-13); color: var(--zz-text-secondary); line-height: 1.6; margin: 0 0 var(--zz-space-12); }
.zz-ac__empty, .zz-ac__pending { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
.zz-ac__pending { display: flex; flex-direction: column; align-items: center; gap: var(--zz-space-8); background: var(--zz-warn-bg); border: 1px solid var(--zz-border); border-radius: 4px; margin-bottom: var(--zz-space-16); }
.zz-ac__pending-sub { font-size: var(--zz-fs-12); }
.zz-ac__table { width: 100%; }
</style>
