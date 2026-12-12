<script setup>
// 列表页顶部固定筛选条：一个搜索框（防抖 300ms）+ 标签按钮点选的常用筛选 + 右上「新增 / 导出 / 扫码」。
// 不用下拉框堆叠；窄屏筛选标签一行内横向滑动，所有按钮 ≥ --zz-tap-min（宽屏 32px 控件高度）。
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { Camera, Close, Download, Filter, Plus, Search } from '@element-plus/icons-vue';
import { useIsWide } from '@/composables/useIsWide';
import { SEARCH_DEBOUNCE_MS, createDebouncer, toggleChip, validRange } from './filterBar';
import FilterChips from './FilterChips.vue';
import MultiSelectSheet from './MultiSelectSheet.vue';
import CameraScanDialog from './CameraScanDialog.vue';

const props = defineProps({
  keyword: { type: String, default: '' },
  placeholder: { type: String, default: '搜索' },
  /** [{ key, label, options: [{ value, label }], custom?: true }]；custom 组选中 'custom' 时露出日期范围选择器 */
  groups: { type: Array, default: () => [] },
  /** { [groupKey]: 选中的 value；'' = 全部 } */
  filters: { type: Object, default: () => ({}) },
  /** 自定义日期范围 [from, to]（YYYY-MM-DD） */
  range: { type: Array, default: () => [] },
  showAdd: { type: Boolean, default: true },
  addText: { type: String, default: '新增' },
  addDisabled: Boolean,
  addTip: { type: String, default: '' },
  showExport: { type: Boolean, default: true },
  exporting: Boolean,
  exportTip: { type: String, default: '' },
  showScan: { type: Boolean, default: true },
  scanPlaceholder: { type: String, default: '请用扫码枪扫描条码，回车确认' },
  /** 多选弹窗型筛选 [{ key, label, title?, options: [{ value, label, depth? }] }]：标签行里一个按钮，点开「已选 N 个」多选弹窗 */
  pickers: { type: Array, default: () => [] },
  /** { [pickerKey]: 已选 value 数组 } */
  picked: { type: Object, default: () => ({}) },
  /** 已生效筛选的回显标签 [{ key, label, text }]；点标签 → clear-tag(key)，「清空」→ clear-tags */
  tags: { type: Array, default: () => [] },
});
const emit = defineEmits(['update:keyword', 'update:filters', 'update:range', 'update:picked', 'search', 'add', 'export', 'scan', 'clear-tag', 'clear-tags']);
const wide = useIsWide();

// 窄屏：默认只一行工具栏（搜索 / 筛选 / 扫码 / 新增），日期·状态·仓库等收进「高级查询」抽屉；横屏矮屏（高 ≤500）用右侧抽屉，免得被挤得没处放
const advOpen = ref(false);
const hasAdvanced = computed(() => props.groups.length > 0 || props.pickers.length > 0);
const shortScreen = ref(typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(max-height: 500px)').matches : false);
const advDirection = computed(() => (wide.value || shortScreen.value ? 'rtl' : 'btt'));
const advSize = computed(() => (wide.value ? '360px' : shortScreen.value ? '60%' : '70%'));
let mqShort = null;
const syncShort = (e) => (shortScreen.value = e.matches);
onMounted(() => {
  if (typeof window === 'undefined' || !window.matchMedia) return;
  mqShort = window.matchMedia('(max-height: 500px)');
  shortScreen.value = mqShort.matches;
  mqShort.addEventListener('change', syncShort);
});
onBeforeUnmount(() => mqShort && mqShort.removeEventListener('change', syncShort));

const debouncer = createDebouncer(() => emit('search'), SEARCH_DEBOUNCE_MS);
onBeforeUnmount(() => debouncer.cancel());

function onInput(v) {
  emit('update:keyword', v);
  debouncer.call();
}
const onEnter = () => debouncer.flush();
const onClear = () => {
  emit('update:keyword', '');
  debouncer.flush();
};

function pick(group, value) {
  // 自定义区间：不在标签行里塞日期控件，点开抽屉选；确定后才生效，取消则保持原筛选
  if (group.custom && value === 'custom') return openRange(group);
  const next = { ...props.filters, [group.key]: toggleChip(props.filters[group.key] || '', value) };
  if (group.custom) emit('update:range', []);
  emit('update:filters', next);
  debouncer.cancel();
  emit('search');
}

const rangeOpen = ref(false);
const rangeGroup = ref(null);
const draft = ref({ from: '', to: '' });
const draftOk = computed(() => validRange(draft.value.from, draft.value.to));
const draftBad = computed(() => !!draft.value.from && !!draft.value.to && !draftOk.value);
function openRange(group) {
  rangeGroup.value = group;
  const [from = '', to = ''] = props.filters[group.key] === 'custom' && props.range ? props.range : [];
  draft.value = { from, to };
  rangeOpen.value = true;
}
function applyRange() {
  if (!draftOk.value || !rangeGroup.value) return;
  emit('update:range', [draft.value.from, draft.value.to]);
  emit('update:filters', { ...props.filters, [rangeGroup.value.key]: 'custom' });
  rangeOpen.value = false;
  debouncer.cancel();
  emit('search');
}

const pickOpen = ref(false);
const pickCur = ref(null);
function openPicker(p) {
  pickCur.value = p;
  pickOpen.value = true;
}
function applyPicked(values) {
  if (!pickCur.value) return;
  emit('update:picked', { ...props.picked, [pickCur.value.key]: values });
  debouncer.cancel();
  emit('search');
}

const camOpen = ref(false);
function onCamScan(code) {
  emit('scan', code);
  scanOpen.value = false;
}

const scanOpen = ref(false);
const scanCode = ref('');
const scanEl = ref(null);
async function toggleScan() {
  scanOpen.value = !scanOpen.value;
  if (scanOpen.value) {
    await nextTick();
    scanEl.value && scanEl.value.focus();
  }
}
function onScanEnter() {
  const code = scanCode.value.trim();
  if (!code) return;
  scanCode.value = '';
  emit('scan', code);
  scanOpen.value = false;
}
</script>

<template>
  <div class="lfb">
    <div class="lfb-row">
      <el-input
        :model-value="keyword"
        class="lfb-search"
        clearable
        type="search"
        :placeholder="placeholder"
        :prefix-icon="Search"
        @update:model-value="onInput"
        @keyup.enter="onEnter"
        @clear="onClear"
      />
      <el-button v-if="!wide && hasAdvanced" class="lfb-btn lfb-adv" :class="{ 'is-on': tags.length }" :icon="Filter" aria-label="高级查询" @click="advOpen = true">
        <span class="lfb-txt">筛选</span><em v-if="tags.length" class="lfb-badge">{{ tags.length }}</em>
      </el-button>
      <span v-if="showScan" class="lfb-scan-wrap">
        <el-button class="lfb-btn lfb-scan-btn" :class="{ 'is-on': scanOpen }" :icon="Camera" title="扫码（扫码枪 / 摄像头）" aria-label="扫码" @click="toggleScan"><span class="lfb-txt">扫码</span></el-button>
        <div v-if="scanOpen" class="lfb-scan" role="dialog" aria-label="扫码">
          <el-input
            ref="scanEl"
            v-model="scanCode"
            clearable
            :placeholder="scanPlaceholder"
            @keyup.enter="onScanEnter"
            @keyup.esc="scanOpen = false"
          />
          <el-button class="lfb-btn lfb-cam" :icon="Camera" @click="camOpen = true">摄像头扫码</el-button>
        </div>
      </span>
      <div class="lfb-actions">
        <el-tooltip v-if="showAdd" :content="addTip" :disabled="!addTip" placement="bottom">
          <span class="lfb-add-wrap">
            <el-button class="lfb-btn lfb-add" type="danger" :icon="Plus" :disabled="addDisabled" @click="emit('add')">{{ addText }}</el-button>
          </span>
        </el-tooltip>
        <el-tooltip v-if="showExport && (wide || !hasAdvanced)" :content="exportTip" :disabled="!exportTip" placement="bottom">
          <span>
            <el-button class="lfb-btn" :icon="Download" :loading="exporting" @click="emit('export')">导出</el-button>
          </span>
        </el-tooltip>
      </div>
    </div>

    <div v-if="tags.length" class="lfb-tags" role="group" aria-label="当前筛选">
      <span class="lfb-label">已筛选</span>
      <button v-for="t in tags" :key="t.key" type="button" class="lfb-tag" :title="`清除「${t.label}」`" @click="emit('clear-tag', t.key)">
        <span class="lfb-tag-k">{{ t.label }}：</span>{{ t.text }}
        <el-icon class="lfb-tag-x"><Close /></el-icon>
      </button>
      <button v-if="tags.length > 1" type="button" class="lfb-tag lfb-tag-all" @click="emit('clear-tags')">清空</button>
    </div>

    <FilterChips v-if="wide && hasAdvanced" :groups="groups" :filters="filters" :pickers="pickers" :picked="picked" @pick="pick" @open-picker="openPicker" />

    <el-drawer
      v-if="!wide && hasAdvanced"
      v-model="advOpen"
      class="lfb-drawer lfb-adv-drawer"
      :direction="advDirection"
      :size="advSize"
      title="高级查询"
      append-to-body
    >
      <FilterChips wrap :groups="groups" :filters="filters" :pickers="pickers" :picked="picked" @pick="pick" @open-picker="openPicker" />
      <template #footer>
        <div class="lfb-range-foot">
          <el-button class="lfb-btn" :disabled="!tags.length" @click="emit('clear-tags')">清空</el-button>
          <el-button v-if="showExport" class="lfb-btn" :icon="Download" :loading="exporting" @click="emit('export')">导出</el-button>
          <el-button class="lfb-btn" type="primary" @click="advOpen = false">完成</el-button>
        </div>
      </template>
    </el-drawer>

    <MultiSelectSheet
      v-model="pickOpen"
      :title="pickCur ? pickCur.title || `选择${pickCur.label}` : ''"
      :options="pickCur ? pickCur.options : []"
      :selected="pickCur ? picked[pickCur.key] || [] : []"
      @confirm="applyPicked"
    />
    <CameraScanDialog v-model="camOpen" @scan="onCamScan" />

    <el-drawer
      v-model="rangeOpen"
      class="lfb-drawer"
      :direction="wide ? 'rtl' : 'btt'"
      :size="wide ? '360px' : '340px'"
      title="自定义时间"
      append-to-body
    >
      <div class="lfb-range-form">
        <label class="lfb-range-field">
          <span>开始日期</span>
          <input v-model="draft.from" class="lfb-date" type="date" :max="draft.to || undefined" />
        </label>
        <label class="lfb-range-field">
          <span>结束日期</span>
          <input v-model="draft.to" class="lfb-date" type="date" :min="draft.from || undefined" />
        </label>
        <p v-if="draftBad" class="lfb-range-err">开始日期不能晚于结束日期</p>
      </div>
      <template #footer>
        <div class="lfb-range-foot">
          <el-button class="lfb-btn" @click="rangeOpen = false">取消</el-button>
          <el-button class="lfb-btn" type="primary" :disabled="!draftOk" @click="applyRange">确定</el-button>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.lfb { flex-shrink: 0; position: sticky; top: calc(-1 * var(--zz-page-pad-x)); z-index: 5; background: #fff; border-bottom: 1px solid var(--zz-border); }
.lfb-row { display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) var(--zz-page-pad-x); }
.lfb-search { flex: 1; min-width: 0; max-width: 420px; }
.lfb-actions { margin-left: auto; display: flex; align-items: center; gap: var(--zz-space-8); }
.lfb-btn { touch-action: manipulation; }
/* 「新增」主钮：DESIGN.md 新增主钮红（--zz-danger）实心白字，比其它钮高一档、加粗，列表顶部第一眼可见 */
.lfb-add.el-button { min-width: 120px; height: var(--el-component-size-large, 40px); padding: 0 var(--zz-space-24, 24px); font-size: var(--zz-fs-14); font-weight: 600; }
.lfb-add.el-button:not(.is-disabled):active { filter: brightness(0.92); }
.lfb-btn.is-on { border-color: var(--zz-primary); color: var(--zz-primary); }
.lfb-scan-wrap { position: relative; }
.lfb-scan {
  position: absolute;
  right: 0;
  top: calc(100% + var(--zz-space-4));
  z-index: 10;
  width: 320px;
  max-width: calc(100vw - var(--zz-space-16));
  display: flex;
  flex-direction: column;
  gap: var(--zz-space-8);
  padding: var(--zz-space-12);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.12);
}
.lfb-cam { width: 100%; }

.lfb-tags { display: flex; align-items: center; gap: var(--zz-space-8); padding: 0 var(--zz-page-pad-x) var(--zz-space-8); overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; }
.lfb-tags::-webkit-scrollbar { display: none; }
.lfb-tag {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: var(--zz-space-4);
  height: calc(var(--el-component-size, 32px));
  padding: 0 var(--zz-space-8) 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-13);
  color: var(--zz-info-text);
  background: var(--zz-info-bg);
  border: 1px solid var(--zz-info-text);
  border-radius: 2px;
  cursor: pointer;
  white-space: nowrap;
  touch-action: manipulation;
}
.lfb-tag:active { filter: brightness(0.94); }
.lfb-tag-k { color: var(--zz-text-secondary); }
.lfb-tag-x { font-size: var(--zz-fs-12); }
.lfb-tag-all { padding: 0 var(--zz-space-12); color: var(--zz-text-secondary); background: #fff; border-color: var(--zz-border); }

.lfb-range-form { display: flex; flex-direction: column; gap: var(--zz-space-16); }
.lfb-range-field { display: flex; flex-direction: column; gap: var(--zz-space-4); font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.lfb-date {
  height: var(--zz-tap-min);
  padding: 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-14);
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  box-sizing: border-box;
}
.lfb-date:focus { outline: 0; border-color: var(--zz-primary); }
.lfb-range-err { margin: 0; font-size: var(--zz-fs-13); color: var(--zz-danger); }
.lfb-range-foot { display: flex; gap: var(--zz-space-12); }
.lfb-range-foot .el-button { flex: 1; }

.lfb-badge { margin-left: var(--zz-space-4); min-width: 16px; padding: 0 4px; font-style: normal; font-size: var(--zz-fs-12); line-height: 16px; text-align: center; color: #fff; background: var(--zz-primary); border-radius: 8px; }

@media (max-width: 1023.98px) {
  /* 一行工具栏：搜索（弹性）+ 筛选 + 扫码(图标) + 新增(红)；按钮视觉 28、热区 40 */
  .lfb-row { flex-wrap: nowrap; gap: var(--zz-space-4); padding: var(--zz-space-4) var(--zz-space-8); }
  .lfb-search { flex: 1; min-width: 0; max-width: none; }
  .lfb-actions { margin-left: 0; width: auto; flex: none; }
  .lfb-row > .lfb-btn,
  .lfb-scan-wrap :deep(.el-button),
  .lfb-actions :deep(.el-button) { position: relative; height: var(--zz-btn-h); min-width: 0; padding: 0 var(--zz-space-12); font-size: var(--zz-fs-14); }
  .lfb-row > .lfb-btn::after,
  .lfb-scan-wrap :deep(.el-button)::after,
  .lfb-actions :deep(.el-button)::after { content: ''; position: absolute; inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)); }
  .lfb-scan-wrap { flex: none; }
  .lfb-scan-wrap .lfb-txt { display: none; }
  .lfb-adv { padding: 0 var(--zz-space-8); }
  .lfb-scan-wrap :deep(.el-button .el-icon) { margin: 0; }
  .lfb-scan-wrap :deep(.el-button > span) { margin: 0; }
  .lfb-add.el-button { min-width: 0; padding: 0 var(--zz-space-12); font-weight: 600; }
  .lfb-scan { position: fixed; left: var(--zz-space-8); right: var(--zz-space-8); top: auto; width: auto; max-width: none; }
  /* 已生效筛选回显：单行横滑，视觉 28、热区 40 */
  .lfb-tags { padding: calc((var(--tap-min) - var(--zz-btn-h)) / 2 - var(--zz-space-4)) var(--zz-space-8); gap: var(--tap-gap); }
  .lfb-label { font-size: var(--zz-fs-12); }
  .lfb-tag { position: relative; height: var(--zz-btn-h); padding: 0 var(--zz-space-8) 0 var(--zz-space-12); font-size: var(--zz-fs-14); }
  .lfb-tag::after { content: ''; position: absolute; inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)); }
  .lfb-tag-all { padding: 0 var(--zz-space-12); }
}
/* 竖屏手机：「筛选」只留图标（+ 条件数徽标），把宽度让给搜索框 */
@media (max-width: 599.98px) {
  .lfb-adv .lfb-txt { display: none; }
  .lfb-adv :deep(.el-icon) { margin: 0; }
  .lfb-badge { margin-left: var(--zz-space-4); }
}
</style>
