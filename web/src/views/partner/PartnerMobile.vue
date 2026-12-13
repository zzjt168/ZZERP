<script setup>
// 客户 / 供应商列表（窄屏，管家婆 iShop 同款）：批量操作｜客户/供应商切换｜+新增；搜索；分类 / 应收排序 / 筛选；汇总条；
// 行：头像、名称、分类、应收（红）、打电话。数据与筛选状态全部由 PartnerList 持有，这里只渲染 + 抛事件。
import { computed, ref } from 'vue';
import { ArrowDown, Filter, Phone, Search, Sort, User } from '@element-plus/icons-vue';
import LoadMore from '@/components/list/LoadMore.vue';
import MHead from '@/components/mobile/MHead.vue';
import MPickSheet from '@/components/mobile/MPickSheet.vue';
import { fmtMoney } from '@/utils';

const props = defineProps({
  page: { type: Object, required: true },
  rows: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  summary: { type: Object, default: () => ({ count: 0, owing: 0, owe: 0 }) },
  loading: Boolean,
  loadError: { type: String, default: '' },
  keyword: { type: String, default: '' },
  category: { type: String, default: '' },
  categories: { type: Array, default: () => [] },
  groups: { type: Array, default: () => [] },
  filters: { type: Object, default: () => ({}) },
  /** 'desc' | 'asc' | '' —— 按应收 / 应付余额 */
  sortOrder: { type: String, default: '' },
  canWrite: Boolean,
  emptyText: { type: String, default: '' },
});
const emit = defineEmits(['update:keyword', 'update:category', 'update:filters', 'update:sortOrder', 'search', 'add', 'open', 'more', 'switch-kind', 'export', 'retry']);

const isCustomer = computed(() => props.page.kind === 'customer');

const selecting = ref(false);
const picked = ref([]);
const isPicked = (r) => picked.value.includes(r.id);
function toggleRow(r) {
  picked.value = isPicked(r) ? picked.value.filter((id) => id !== r.id) : [...picked.value, r.id];
}
function toggleBatch() {
  selecting.value = !selecting.value;
  picked.value = [];
}
function onRow(r) {
  if (selecting.value) toggleRow(r);
  else emit('open', r);
}
const pickedRows = computed(() => props.rows.filter((r) => isPicked(r)));
const allShown = computed(() => props.rows.length > 0 && props.rows.every(isPicked));
const toggleAll = () => (picked.value = allShown.value ? [] : props.rows.map((r) => r.id));

const catOpen = ref(false);
const catOptions = computed(() => props.categories.map((c) => ({ value: c, label: c })));
const catLabel = computed(() => props.category || '全部分类');

const sortText = computed(() => `${props.page.oweLabel}（${props.sortOrder === 'asc' ? '从低到高' : '从高到低'}）`);
const nextOrder = () => emit('update:sortOrder', props.sortOrder === 'desc' ? 'asc' : 'desc');

const fOpen = ref(false);
const draft = ref({});
const fActive = computed(() => props.groups.some((g) => props.filters[g.key]));
function openFilter() {
  draft.value = { ...props.filters };
  fOpen.value = true;
}
const chip = (g, v) => (draft.value = { ...draft.value, [g.key]: draft.value[g.key] === v ? '' : v });
function applyFilter() {
  emit('update:filters', { ...draft.value });
  emit('search');
  fOpen.value = false;
}
function resetFilter() {
  draft.value = Object.fromEntries(props.groups.map((g) => [g.key, '']));
}

function onSearchInput(e) {
  emit('update:keyword', e.target.value);
  emit('search');
}
</script>

<template>
  <div class="m-page pm" data-m-page="partners">
    <MHead>
      <template #left>
        <button type="button" class="m-pill" data-pm-batch @click="toggleBatch">{{ selecting ? '取消' : '批量操作' }}</button>
      </template>
      <div class="m-seg" role="group" aria-label="往来类型" data-pm-seg>
        <button type="button" :class="{ 'is-on': isCustomer }" @click="!isCustomer && emit('switch-kind')">客户</button>
        <button type="button" :class="{ 'is-on': !isCustomer }" @click="isCustomer && emit('switch-kind')">供应商</button>
      </div>
      <template #right>
        <button type="button" class="m-pill is-add" data-pm-add :disabled="!canWrite" :title="canWrite ? '' : page.deny" @click="emit('add')">＋ 新增</button>
      </template>
    </MHead>

    <div class="m-search-row">
      <label class="m-search">
        <el-icon><Search /></el-icon>
        <input :value="keyword" type="search" enterkeyhint="search" :placeholder="`${page.label}名称、联系人或电话号码、备注`" data-pm-search @input="onSearchInput" />
      </label>
    </div>

    <div class="m-filter-row">
      <button type="button" class="m-filter-btn" :class="{ 'is-on': !!category }" data-pm-cat @click="catOpen = true"><span>{{ catLabel }}</span><el-icon><ArrowDown /></el-icon></button>
      <button type="button" class="m-filter-btn is-on" data-pm-sort @click="nextOrder"><span>{{ sortText }}</span><el-icon><Sort /></el-icon></button>
      <button type="button" class="m-filter-btn" :class="{ 'is-on': fActive }" data-pm-filter @click="openFilter"><span>筛选</span><el-icon><Filter /></el-icon></button>
    </div>

    <div class="m-sum" data-pm-sum>
      <span>共{{ summary.count }}个</span>
      <span>{{ page.oweLabel }}{{ page.label }}：{{ summary.owing }}</span>
      <span>{{ page.oweLabel }}：<b>¥ {{ fmtMoney(summary.owe) }}</b></span>
    </div>

    <div class="m-scroll">
      <p v-if="loadError" class="m-empty"><span class="m-red">{{ loadError }}</span>　<el-link type="primary" underline="never" @click="emit('retry')">重试</el-link></p>
      <p v-else-if="loading && !rows.length" class="m-empty">加载中…</p>
      <p v-else-if="!rows.length" class="m-empty">{{ emptyText }}</p>
      <ul v-else class="pm-list" data-pm-list>
        <li v-for="r in rows" :key="r.id ?? r.name" class="pm-row" :class="{ 'is-picked': selecting && isPicked(r) }" :data-partner="r.name" @click="onRow(r)">
          <i v-if="selecting" class="pm-check" :class="{ 'is-on': isPicked(r) }" aria-hidden="true" />
          <span class="pm-avatar"><el-icon><User /></el-icon></span>
          <div class="pm-body">
            <div class="pm-name"><b>{{ r.name }}</b><span v-if="r.kind === 'both'" class="m-badge">客商</span></div>
            <div class="pm-cat">{{ r.category }}</div>
            <div class="pm-foot">
              <span class="pm-owe">{{ page.oweLabel }}：<em :class="{ 'm-red': r.balance > 0.005 }">¥ {{ fmtMoney(r.balance) }}</em></span>
              <template v-if="!selecting">
                <a v-if="r.phone" class="pm-tel" :href="`tel:${r.phone}`" @click.stop><el-icon><Phone /></el-icon>打电话</a>
                <span v-else class="pm-tel is-off"><el-icon><Phone /></el-icon>打电话</span>
              </template>
            </div>
          </div>
        </li>
      </ul>
      <div v-if="rows.length" class="m-more"><LoadMore :shown="rows.length" :total="total" :loading="loading" @more="emit('more')" /></div>
    </div>

    <div v-if="selecting" class="m-batchbar" data-pm-batchbar>
      <el-button @click="toggleAll">{{ allShown ? '取消全选' : '全选' }}</el-button>
      <span>已选 {{ picked.length }} 户</span>
      <el-button type="primary" :disabled="!picked.length" @click="emit('export', pickedRows)">导出所选</el-button>
    </div>

    <MPickSheet v-model="catOpen" :title="`${page.label}分类`" all-label="全部分类" :options="catOptions" :selected="category" @pick="(v) => { emit('update:category', v); emit('search'); }" />

    <el-drawer v-model="fOpen" class="pm-fdrawer" direction="btt" size="auto" title="筛选" append-to-body>
      <section v-for="g in groups" :key="g.key" class="pm-fgroup">
        <h3>{{ g.label }}</h3>
        <div class="pm-chips">
          <button v-for="o in g.options" :key="o.value" type="button" class="pm-chip" :class="{ 'is-on': draft[g.key] === o.value }" @click="chip(g, o.value)">{{ o.label }}</button>
        </div>
      </section>
      <template #footer>
        <div class="pm-ffoot"><el-button @click="resetFilter">重置</el-button><el-button type="primary" @click="applyFilter">确定</el-button></div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.pm-list { margin: 0; padding: 0 var(--zz-space-12); list-style: none; }
.pm-row { display: flex; align-items: flex-start; gap: var(--zz-space-12); padding: var(--zz-space-12) 0; border-bottom: 1px solid #f0f0f0; cursor: pointer; touch-action: manipulation; }
.pm-row:active { background: var(--zz-tap-active-bg); }
.pm-check { flex-shrink: 0; align-self: center; width: 22px; height: 22px; border: 2px solid var(--zz-border); border-radius: 50%; background: #fff; }
.pm-check.is-on { border-color: var(--zz-m-accent); background: var(--zz-m-accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3 8.5l3.2 3.2L13 5' fill='none' stroke='%23fff' stroke-width='2'/%3E%3C/svg%3E") center / 100% no-repeat; }
.pm-avatar { flex-shrink: 0; display: flex; align-items: center; justify-content: center; width: 56px; height: 56px; font-size: 32px; color: #9bd3cc; background: var(--zz-m-accent-bg); border-radius: 4px; }
.pm-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.pm-name { display: flex; align-items: center; gap: var(--zz-space-8); min-width: 0; font-size: var(--zz-fs-14); }
.pm-name b { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; color: var(--zz-text); }
.pm-cat { font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.pm-foot { display: flex; align-items: center; justify-content: space-between; gap: var(--zz-space-8); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
.pm-owe em { font-style: normal; font-size: var(--zz-fs-14); font-variant-numeric: tabular-nums; }
.pm-tel { display: inline-flex; align-items: center; gap: 2px; min-height: 32px; padding: 0 4px; font-size: var(--zz-fs-14); color: #555; text-decoration: none; position: relative; }
.pm-tel::after { content: ''; position: absolute; inset: -6px -4px; }
.pm-tel.is-off { color: #c0c4cc; }
.pm-fgroup { margin-bottom: var(--zz-space-16); }
.pm-fgroup h3 { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.pm-chips { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.pm-chip { min-width: 88px; min-height: 40px; padding: 0 var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); background: #f5f5f5; border: 1px solid transparent; border-radius: 4px; cursor: pointer; touch-action: manipulation; }
.pm-chip.is-on { color: var(--zz-m-accent); background: var(--zz-m-accent-bg); border-color: var(--zz-m-accent); }
.pm-ffoot { display: flex; gap: var(--zz-space-8); }
.pm-ffoot .el-button { flex: 1; }
</style>
