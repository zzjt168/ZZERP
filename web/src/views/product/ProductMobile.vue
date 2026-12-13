<script setup>
// 商品列表（窄屏，管家婆 iShop 同款）：批量｜商品/套餐｜+新增；搜索 + 扫码 + 布局；分类 / 仓库 / 库存排序 / 筛选；
// 库存总量 / 总金额汇总；行：缩略图、名称、性质、零售 / 批发价、库存（含箱盘）、品牌、规格、型号，右上「…」更多。
// 数据与分页由 ProductList 持有（后端分页 + 追加），这里只渲染 + 抛事件。
import { computed, ref } from 'vue';
import { ArrowDown, Camera, Filter, Goods, Grid, List, MoreFilled, Search, Sort } from '@element-plus/icons-vue';
import CameraScanDialog from '@/components/list/CameraScanDialog.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import MHead from '@/components/mobile/MHead.vue';
import MPickSheet from '@/components/mobile/MPickSheet.vue';
import { priceText, sortByStock, stockText } from '@/api/adapters/product';
import { fmtMoney } from '@/utils';

const props = defineProps({
  rows: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  loading: Boolean,
  loadError: { type: String, default: '' },
  keyword: { type: String, default: '' },
  /** 分类：[{ value, label, depth }]（树形缩进的扁平列表） */
  categoryOptions: { type: Array, default: () => [] },
  /** 已选分类 id（字符串）数组；单选抽屉只取第一个 */
  categoryPicked: { type: Array, default: () => [] },
  warehouses: { type: Array, default: () => [] },
  warehouse: { type: String, default: '' },
  /** 'desc' | 'asc' | '' —— 库存数量排序 */
  stockOrder: { type: String, default: '' },
  includeStopped: Boolean,
  stockSum: { type: Number, default: 0 },
  stockValue: { type: Number, default: null },
  canViewCost: { type: Boolean, default: true },
  addState: { type: Object, default: () => ({ disabled: false, tip: '' }) },
  stateOf: { type: Function, default: () => ({ editable: true, reason: '' }) },
});
const emit = defineEmits(['update:keyword', 'update:warehouse', 'update:stockOrder', 'update:includeStopped', 'pick-category', 'search', 'add', 'detail', 'edit', 'delete', 'more', 'scan', 'export', 'retry', 'to-combo']);

// 后端没有 stock_value（老版本）= 不认 warehouse / order 参数：库存排序退回「本页行本地排序」，仓库筛选隐藏，避免点了没反应
const serverSupports = computed(() => props.stockValue != null || !props.rows.length);
const shownRows = computed(() => (serverSupports.value ? props.rows : sortByStock(props.rows, props.stockOrder)));

const LAYOUT_KEY = 'zz:m-goods-layout';
const compact = ref(localStorage.getItem(LAYOUT_KEY) === 'compact');
function toggleLayout() {
  compact.value = !compact.value;
  localStorage.setItem(LAYOUT_KEY, compact.value ? 'compact' : 'detail');
}

const selecting = ref(false);
const picked = ref([]);
const isPicked = (r) => picked.value.includes(r.id);
function toggleBatch() {
  selecting.value = !selecting.value;
  picked.value = [];
}
function onRow(r) {
  if (!selecting.value) return emit('detail', r);
  picked.value = isPicked(r) ? picked.value.filter((id) => id !== r.id) : [...picked.value, r.id];
}
const pickedRows = computed(() => props.rows.filter(isPicked));

const catOpen = ref(false);
const catLabel = computed(() => {
  const id = props.categoryPicked[0];
  if (!id) return '全部分类';
  const hit = props.categoryOptions.find((o) => o.value === id);
  const base = hit ? hit.label : '已选分类';
  return props.categoryPicked.length > 1 ? `${base}等${props.categoryPicked.length}类` : base;
});
const catOptions = computed(() => props.categoryOptions.map((o) => ({ value: o.value, label: `${'　'.repeat(o.depth || 0)}${o.label}` })));

const whOpen = ref(false);
const whOptions = computed(() => props.warehouses.map((w) => ({ value: w, label: w })));

const sortText = computed(() => `库存数量${props.stockOrder === 'asc' ? '（低到高）' : props.stockOrder === 'desc' ? '（高到低）' : ''}`);
const nextOrder = () => emit('update:stockOrder', props.stockOrder === 'desc' ? 'asc' : 'desc');

const fOpen = ref(false);
const draftStopped = ref(false);
function openFilter() {
  draftStopped.value = props.includeStopped;
  fOpen.value = true;
}
function applyFilter() {
  emit('update:includeStopped', draftStopped.value);
  emit('search');
  fOpen.value = false;
}

const scanOpen = ref(false);
function onScan(code) {
  scanOpen.value = false;
  emit('scan', code);
}

const moreRow = ref(null);
const moreOpen = ref(false);
const moreState = computed(() => (moreRow.value ? props.stateOf(moreRow.value) : { editable: false, reason: '' }));
function openMore(r) {
  moreRow.value = r;
  moreOpen.value = true;
}
function act(name) {
  moreOpen.value = false;
  emit(name, moreRow.value);
}

function onSearchInput(e) {
  emit('update:keyword', e.target.value);
  emit('search');
}
const money = (n) => fmtMoney(n);
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
</script>

<template>
  <div class="m-page gm" data-m-page="goods">
    <MHead>
      <template #left>
        <button type="button" class="m-pill" data-gm-batch @click="toggleBatch">{{ selecting ? '取消' : '批量操作' }}</button>
      </template>
      <div class="m-seg" role="group" aria-label="商品类型" data-gm-seg>
        <button type="button" class="is-on">商品</button>
        <button type="button" data-gm-combo @click="emit('to-combo')">套餐</button>
      </div>
      <template #right>
        <button type="button" class="m-pill is-add" data-gm-add :disabled="addState.disabled" :title="addState.tip" @click="emit('add')">＋ 新增</button>
      </template>
    </MHead>

    <div class="m-search-row">
      <label class="m-search">
        <el-icon><Search /></el-icon>
        <input :value="keyword" type="search" enterkeyhint="search" placeholder="商品名称、编码、助记符、品牌、规格" data-gm-search @input="onSearchInput" />
        <button type="button" class="gm-inline" aria-label="扫码" data-gm-scan @click="scanOpen = true"><el-icon><Camera /></el-icon></button>
      </label>
      <button type="button" class="m-icon-btn" :aria-label="compact ? '详细布局' : '紧凑布局'" data-gm-layout @click="toggleLayout"><el-icon><component :is="compact ? Grid : List" /></el-icon></button>
    </div>

    <div class="m-filter-row">
      <button type="button" class="m-filter-btn" :class="{ 'is-on': categoryPicked.length }" data-gm-cat @click="catOpen = true"><span>{{ catLabel }}</span><el-icon><ArrowDown /></el-icon></button>
      <button v-if="serverSupports" type="button" class="m-filter-btn" :class="{ 'is-on': !!warehouse }" data-gm-wh @click="whOpen = true"><span>{{ warehouse || '全部仓库' }}</span><el-icon><ArrowDown /></el-icon></button>
      <button type="button" class="m-filter-btn" :class="{ 'is-on': !!stockOrder }" data-gm-sort @click="nextOrder"><span>{{ sortText }}</span><el-icon><Sort /></el-icon></button>
      <button type="button" class="m-filter-btn" :class="{ 'is-on': includeStopped }" data-gm-filter @click="openFilter"><span>筛选</span><el-icon><Filter /></el-icon></button>
    </div>

    <div class="m-sum" data-gm-sum>
      <span>库存总数量：<b>{{ qty(stockSum) }}</b></span>
      <span v-if="canViewCost && stockValue != null">库存总金额：<b>¥ {{ money(stockValue) }}</b></span>
    </div>

    <div class="m-scroll">
      <p v-if="loadError" class="m-empty"><span class="m-red">{{ loadError }}</span>　<el-link type="primary" underline="never" @click="emit('retry')">重试</el-link></p>
      <p v-else-if="loading && !rows.length" class="m-empty">加载中…</p>
      <p v-else-if="!rows.length" class="m-empty">暂无商品</p>
      <ul v-else class="gm-list" data-gm-list>
        <li v-for="r in shownRows" :key="r.id" class="gm-row" :data-sku="r.code" @click="onRow(r)">
          <i v-if="selecting" class="gm-check" :class="{ 'is-on': isPicked(r) }" aria-hidden="true" />
          <span class="gm-thumb"><el-icon><Goods /></el-icon></span>
          <div class="gm-body">
            <div class="gm-title">
              <b>[{{ r.code }}]{{ r.name }}</b>
              <button type="button" class="gm-more" aria-label="更多" @click.stop="openMore(r)"><el-icon><MoreFilled /></el-icon></button>
            </div>
            <template v-if="!compact">
              <div class="gm-grid">
                <span>商品性质：{{ r.goodsType }}</span>
                <span>零售价：{{ priceText(r.salePrice) }}</span>
                <span>批发价：{{ priceText(r.tradePrice) }}</span>
                <span class="gm-wide">库存数量：{{ stockText(r) }}</span>
                <span>品牌：{{ r.brand }}</span>
                <span class="gm-ell">规格：{{ r.spec }}</span>
                <span class="gm-wide gm-ell">型号：{{ r.model }}</span>
              </div>
            </template>
            <div v-else class="gm-compact"><span>零售价：{{ priceText(r.salePrice) }}</span><span>库存：{{ stockText(r) }}</span></div>
          </div>
        </li>
      </ul>
      <div v-if="rows.length" class="m-more"><LoadMore :shown="rows.length" :total="total" :loading="loading" @more="emit('more')" /></div>
    </div>

    <div v-if="selecting" class="m-batchbar" data-gm-batchbar>
      <span>已选 {{ picked.length }} 项</span>
      <el-button type="primary" :disabled="!picked.length" @click="emit('export', pickedRows)">导出所选</el-button>
    </div>

    <MPickSheet v-model="catOpen" title="商品分类" all-label="全部分类" :options="catOptions" :selected="categoryPicked[0] || ''" @pick="(v) => emit('pick-category', v)" />
    <MPickSheet v-model="whOpen" title="仓库" all-label="全部仓库" :options="whOptions" :selected="warehouse" @pick="(v) => { emit('update:warehouse', v); emit('search'); }" />
    <CameraScanDialog v-model="scanOpen" @scan="onScan" />

    <el-drawer v-model="fOpen" direction="btt" size="auto" title="筛选" append-to-body>
      <section class="gm-fgroup">
        <h3>商品状态</h3>
        <div class="gm-chips">
          <button type="button" class="gm-chip" :class="{ 'is-on': !draftStopped }" @click="draftStopped = false">仅在用</button>
          <button type="button" class="gm-chip" :class="{ 'is-on': draftStopped }" @click="draftStopped = true">含停用</button>
        </div>
      </section>
      <template #footer>
        <div class="gm-ffoot"><el-button @click="draftStopped = false">重置</el-button><el-button type="primary" @click="applyFilter">确定</el-button></div>
      </template>
    </el-drawer>

    <el-drawer v-model="moreOpen" direction="btt" size="auto" :title="moreRow ? moreRow.name : ''" append-to-body>
      <div class="gm-acts">
        <el-button class="zz-op" plain type="primary" @click="act('detail')">详情</el-button>
        <el-button class="zz-op" plain type="primary" :disabled="!moreState.editable" @click="act('edit')">编辑</el-button>
        <el-button class="zz-op" plain type="danger" :disabled="!moreState.editable" @click="act('delete')">删除</el-button>
      </div>
      <p v-if="!moreState.editable && moreState.reason" class="m-muted gm-reason">{{ moreState.reason }}</p>
    </el-drawer>
  </div>
</template>

<style scoped>
.gm-inline { flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px; font-size: 18px; color: var(--zz-text); background: transparent; border: 0; cursor: pointer; touch-action: manipulation; }
.gm-list { margin: 0; padding: 0 var(--zz-space-12); list-style: none; }
.gm-row { display: flex; align-items: flex-start; gap: var(--zz-space-12); padding: var(--zz-space-12) 0; border-bottom: 1px solid #f0f0f0; cursor: pointer; touch-action: manipulation; }
.gm-row:active { background: var(--zz-tap-active-bg); }
.gm-check { flex-shrink: 0; align-self: center; width: 22px; height: 22px; border: 2px solid var(--zz-border); border-radius: 50%; background: #fff; }
.gm-check.is-on { border-color: var(--zz-m-accent); background: var(--zz-m-accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3 8.5l3.2 3.2L13 5' fill='none' stroke='%23fff' stroke-width='2'/%3E%3C/svg%3E") center / 100% no-repeat; }
.gm-thumb { flex-shrink: 0; display: flex; align-items: center; justify-content: center; width: 72px; height: 72px; font-size: 36px; color: #9bd3cc; background: var(--zz-m-accent-bg); border-radius: 4px; }
.gm-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.gm-title { display: flex; align-items: flex-start; gap: var(--zz-space-4); }
.gm-title b { flex: 1; min-width: 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-size: var(--zz-fs-14); font-weight: 600; line-height: 1.4; color: var(--zz-text); word-break: break-all; }
.gm-more { flex-shrink: 0; position: relative; display: inline-flex; align-items: center; justify-content: center; width: 32px; height: 20px; color: #999; background: #f0f0f0; border: 0; border-radius: 4px; cursor: pointer; touch-action: manipulation; }
.gm-more::after { content: ''; position: absolute; inset: -12px -6px; }
.gm-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 2px var(--zz-space-8); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); line-height: 1.6; }
.gm-grid > span { min-width: 0; }
.gm-wide { grid-column: 1 / -1; }
.gm-ell { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gm-compact { display: flex; flex-wrap: wrap; gap: 2px var(--zz-space-12); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.gm-fgroup h3 { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.gm-chips { display: flex; gap: var(--zz-space-8); }
.gm-chip { min-width: 96px; min-height: 40px; padding: 0 var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); background: #f5f5f5; border: 1px solid transparent; border-radius: 4px; cursor: pointer; touch-action: manipulation; }
.gm-chip.is-on { color: var(--zz-m-accent); background: var(--zz-m-accent-bg); border-color: var(--zz-m-accent); }
.gm-ffoot { display: flex; gap: var(--zz-space-8); }
.gm-ffoot .el-button { flex: 1; }
.gm-acts { display: flex; flex-direction: column; gap: var(--zz-op-gap); }
.gm-acts .el-button { width: 100%; margin: 0; }
.gm-reason { margin: var(--zz-space-8) 0 0; font-size: var(--zz-fs-12); }
</style>
