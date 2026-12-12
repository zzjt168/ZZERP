<script setup>
// 列表页顶部固定筛选条：一个搜索框（防抖 300ms）+ 标签按钮点选的常用筛选 + 右上「新增 / 导出 / 扫码」。
// 不用下拉框堆叠。≥1024 筛选标签直接铺在条上；<1024 条上只留「搜索 + 主按钮 + 高级查询」一行，
// 日期 / 状态 / 仓库等收进「高级查询」底部抽屉（草稿态，点「确定」才生效），把屏幕让给表格。
import { computed, nextTick, onBeforeUnmount, reactive, ref } from 'vue';
import { Camera, Close, Download, Filter, Plus, Search } from '@element-plus/icons-vue';
import { useIsWide } from '@/composables/useIsWide';
import { SEARCH_DEBOUNCE_MS, createDebouncer, toggleChip, validRange } from './filterBar';
import { pickSummary } from './pickSheet';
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
  if (advOpen.value) {
    adv.picked = { ...adv.picked, [pickCur.value.key]: values };
    return;
  }
  emit('update:picked', { ...props.picked, [pickCur.value.key]: values });
  debouncer.cancel();
  emit('search');
}
const pickSelected = computed(() => {
  if (!pickCur.value) return [];
  return (advOpen.value ? adv.picked : props.picked)[pickCur.value.key] || [];
});

// 窄屏「高级查询」抽屉：草稿 → 确定才写回父级并查询；取消 / 点遮罩丢弃
const advOpen = ref(false);
const adv = reactive({ filters: {}, from: '', to: '', picked: {} });
const advCustomOn = computed(() => props.groups.some((g) => g.custom && adv.filters[g.key] === 'custom'));
const advRangeOk = computed(() => !advCustomOn.value || validRange(adv.from, adv.to));
const advRangeBad = computed(() => advCustomOn.value && !!adv.from && !!adv.to && !validRange(adv.from, adv.to));
const hasAdv = computed(() => props.groups.length > 0 || props.pickers.length > 0 || props.showScan || props.showExport);
function openAdv() {
  adv.filters = { ...props.filters };
  const [from = '', to = ''] = props.range || [];
  adv.from = from;
  adv.to = to;
  adv.picked = Object.fromEntries(props.pickers.map((p) => [p.key, [...(props.picked[p.key] || [])]]));
  advOpen.value = true;
}
function advPick(group, value) {
  adv.filters = { ...adv.filters, [group.key]: value ? toggleChip(adv.filters[group.key] || '', value) : '' };
}
function advReset() {
  adv.filters = {};
  adv.from = '';
  adv.to = '';
  adv.picked = {};
}
function advApply() {
  if (!advRangeOk.value) return;
  const filters = { ...adv.filters };
  for (const g of props.groups) if (!filters[g.key]) filters[g.key] = '';
  emit('update:range', advCustomOn.value ? [adv.from, adv.to] : []);
  emit('update:filters', filters);
  if (props.pickers.length) emit('update:picked', { ...props.picked, ...adv.picked });
  advOpen.value = false;
  debouncer.cancel();
  emit('search');
}
function advScan() {
  advOpen.value = false;
  toggleScan();
}
function advExport() {
  advOpen.value = false;
  emit('export');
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
      <span v-if="showScan" class="lfb-scan-wrap">
        <el-button v-if="wide" class="lfb-btn lfb-scan-btn" :class="{ 'is-on': scanOpen }" :icon="Camera" title="扫码（扫码枪 / 摄像头）" @click="toggleScan">扫码</el-button>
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
        <el-tooltip v-if="showExport && wide" :content="exportTip" :disabled="!exportTip" placement="bottom">
          <span>
            <el-button class="lfb-btn" :icon="Download" :loading="exporting" @click="emit('export')">导出</el-button>
          </span>
        </el-tooltip>
        <el-button v-if="!wide && hasAdv" class="lfb-btn lfb-adv" :class="{ 'is-on': tags.length }" :icon="Filter" @click="openAdv">
          高级查询<b v-if="tags.length" class="lfb-badge">{{ tags.length }}</b>
        </el-button>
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

    <div v-if="wide && (groups.length || pickers.length)" class="lfb-chips">
      <div v-for="g in groups" :key="g.key" class="lfb-group">
        <span class="lfb-label">{{ g.label }}</span>
        <button type="button" class="lfb-chip" :class="{ 'is-on': !filters[g.key] }" @click="pick(g, '')">全部</button>
        <button
          v-for="o in g.options"
          :key="o.value"
          type="button"
          class="lfb-chip"
          :class="{ 'is-on': filters[g.key] === o.value }"
          @click="pick(g, o.value)"
        >
          {{ o.label }}
        </button>
      </div>
      <div v-for="p in pickers" :key="p.key" class="lfb-group">
        <span class="lfb-label">{{ p.label }}</span>
        <button type="button" class="lfb-chip lfb-pick" :class="{ 'is-on': (picked[p.key] || []).length }" :data-picker="p.key" @click="openPicker(p)">
          {{ pickSummary(p.options, picked[p.key] || []) }}<span class="lfb-pick-caret" aria-hidden="true">▾</span>
        </button>
      </div>
    </div>

    <MultiSelectSheet
      v-model="pickOpen"
      :title="pickCur ? pickCur.title || `选择${pickCur.label}` : ''"
      :options="pickCur ? pickCur.options : []"
      :selected="pickSelected"
      @confirm="applyPicked"
    />
    <CameraScanDialog v-model="camOpen" @scan="onCamScan" />

    <el-drawer
      v-if="!wide"
      v-model="advOpen"
      class="lfb-drawer lfb-adv-drawer"
      direction="btt"
      size="auto"
      title="高级查询"
      append-to-body
    >
      <div class="lfb-adv-body">
        <div v-for="g in groups" :key="g.key" class="lfb-adv-group" :data-group="g.key">
          <span class="lfb-label">{{ g.label }}</span>
          <div class="lfb-adv-chips">
            <button type="button" class="lfb-chip" :class="{ 'is-on': !adv.filters[g.key] }" @click="advPick(g, '')">全部</button>
            <button
              v-for="o in g.options"
              :key="o.value"
              type="button"
              class="lfb-chip"
              :class="{ 'is-on': adv.filters[g.key] === o.value }"
              @click="advPick(g, o.value)"
            >
              {{ o.label }}
            </button>
          </div>
          <div v-if="g.custom && adv.filters[g.key] === 'custom'" class="lfb-adv-range">
            <input v-model="adv.from" class="lfb-date" type="date" aria-label="开始日期" :max="adv.to || undefined" />
            <span class="lfb-adv-to">至</span>
            <input v-model="adv.to" class="lfb-date" type="date" aria-label="结束日期" :min="adv.from || undefined" />
          </div>
        </div>
        <p v-if="advRangeBad" class="lfb-range-err">开始日期不能晚于结束日期</p>
        <div v-for="p in pickers" :key="p.key" class="lfb-adv-group">
          <span class="lfb-label">{{ p.label }}</span>
          <div class="lfb-adv-chips">
            <button type="button" class="lfb-chip lfb-pick" :class="{ 'is-on': (adv.picked[p.key] || []).length }" :data-picker="p.key" @click="openPicker(p)">
              {{ pickSummary(p.options, adv.picked[p.key] || []) }}<span class="lfb-pick-caret" aria-hidden="true">▾</span>
            </button>
          </div>
        </div>
        <div v-if="showScan || showExport" class="lfb-adv-group">
          <span class="lfb-label">更多</span>
          <div class="lfb-adv-chips">
            <button v-if="showScan" type="button" class="lfb-chip lfb-adv-more" data-act="scan" @click="advScan">扫码</button>
            <button v-if="showExport" type="button" class="lfb-chip lfb-adv-more" data-act="export" @click="advExport">导出</button>
          </div>
        </div>
      </div>
      <template #footer>
        <div class="lfb-range-foot">
          <el-button class="lfb-btn" @click="advReset">重置</el-button>
          <el-button class="lfb-btn" type="primary" :disabled="!advRangeOk" @click="advApply">确定</el-button>
        </div>
      </template>
    </el-drawer>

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

.lfb-chips { display: flex; flex-direction: column; gap: var(--zz-space-4); padding: 0 var(--zz-page-pad-x) var(--zz-space-8); }
.lfb-group { display: flex; align-items: center; gap: var(--zz-space-8); min-width: 0; overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; }
.lfb-group::-webkit-scrollbar { display: none; }
.lfb-label { flex-shrink: 0; min-width: 32px; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
.lfb-chip {
  flex-shrink: 0;
  height: calc(var(--el-component-size, 32px));
  padding: 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-13);
  color: var(--zz-text);
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  cursor: pointer;
  white-space: nowrap;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.lfb-pick-caret { margin-left: var(--zz-space-4); font-size: var(--zz-fs-12); }
.lfb-chip:active { background: var(--zz-tap-active-bg); }
.lfb-chip.is-on { color: var(--zz-primary); border-color: var(--zz-primary); background: var(--zz-info-bg); font-weight: 600; }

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

@media (max-width: 1023.98px) {
  /* 窄屏一行：搜索（吃剩余宽度）+ 新增主钮 + 高级查询；其余筛选全在抽屉里 */
  .lfb-row { flex-wrap: nowrap; padding: var(--zz-space-8); }
  .lfb-search { flex: 1; min-width: 0; max-width: none; }
  .lfb-scan-wrap { display: contents; }
  .lfb-actions { flex: none; margin-left: 0; }
  .lfb-actions :deep(.el-button) { height: var(--zz-btn-h); }
  .lfb-add.el-button { min-width: 0; height: var(--zz-btn-h); padding: 0 var(--zz-space-12); }
  .lfb-adv.el-button { padding: 0 var(--zz-space-12); }
  .lfb-badge { min-width: 16px; height: 16px; margin-left: var(--zz-space-4); padding: 0 var(--zz-space-4); font-size: var(--zz-fs-12); font-weight: 600; line-height: 16px; text-align: center; color: #fff; background: var(--zz-primary); border-radius: 8px; box-sizing: border-box; }
  .lfb-scan { position: fixed; left: var(--zz-space-8); right: var(--zz-space-8); top: auto; bottom: var(--zz-space-8); width: auto; max-width: none; }
  .lfb-tags { gap: var(--tap-gap); padding-inline: var(--zz-space-8); padding-block: calc((var(--tap-min) - var(--zz-btn-h)) / 2); padding-top: 0; }
  .lfb-chip { position: relative; height: var(--zz-btn-h); padding: 0 var(--zz-space-16); font-size: var(--zz-fs-14); }
  .lfb-tag { position: relative; height: var(--zz-btn-h); padding: 0 var(--zz-space-8) 0 var(--zz-space-16); font-size: var(--zz-fs-14); }
  .lfb-chip::after,
  .lfb-tag::after { content: ''; position: absolute; inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)); }
  .lfb-tag-all { padding: 0 var(--zz-space-16); }

  :global(.lfb-adv-drawer.el-drawer) { max-height: 90vh; }
  .lfb-adv-body { display: flex; flex-direction: column; gap: var(--zz-space-16); }
  .lfb-adv-group { display: flex; flex-direction: column; gap: var(--zz-space-8); }
  .lfb-adv-chips { display: flex; flex-wrap: wrap; gap: var(--zz-space-12) var(--zz-space-8); }
  .lfb-adv-range { display: flex; align-items: center; gap: var(--zz-space-8); }
  .lfb-adv-range .lfb-date { flex: 1; min-width: 0; }
  .lfb-adv-to { flex-shrink: 0; font-size: var(--zz-fs-13); color: var(--zz-text-secondary); }
}
@media (max-width: 480px) {
  .lfb-add :deep(.el-icon) { display: none; }
  .lfb-add :deep(.el-icon + span) { margin-left: 0; }
}
@media (max-width: 1023.98px) and (max-height: 520px) {
  .lfb-row { padding-block: 2px; }
  .lfb-adv-body { gap: var(--zz-space-8); }
  .lfb-adv-group { gap: var(--zz-space-4); }
  .lfb-adv-chips { row-gap: var(--zz-space-8); }
}
</style>
