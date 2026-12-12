<script setup>
// 列表页顶部固定筛选条：一个搜索框（防抖 300ms）+ 标签按钮点选的常用筛选 + 右上「新增 / 导出 / 扫码」。
// 不用下拉框堆叠；窄屏筛选标签一行内横向滑动，所有按钮 ≥ --zz-tap-min（宽屏 32px 控件高度）。
import { nextTick, onBeforeUnmount, ref } from 'vue';
import { Camera, Download, Plus, Search } from '@element-plus/icons-vue';
import { SEARCH_DEBOUNCE_MS, createDebouncer, toggleChip } from './filterBar';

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
});
const emit = defineEmits(['update:keyword', 'update:filters', 'update:range', 'search', 'add', 'export', 'scan']);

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
  const next = { ...props.filters, [group.key]: toggleChip(props.filters[group.key] || '', value) };
  if (group.custom && next[group.key] !== 'custom') emit('update:range', []);
  emit('update:filters', next);
  debouncer.cancel();
  emit('search');
}
function onRange(v) {
  emit('update:range', v || []);
  debouncer.cancel();
  emit('search');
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
        <el-button class="lfb-btn lfb-scan-btn" :class="{ 'is-on': scanOpen }" :icon="Camera" title="扫码（扫码枪 / 摄像头）" @click="toggleScan">扫码</el-button>
        <div v-if="scanOpen" class="lfb-scan" role="dialog" aria-label="扫码">
          <el-input
            ref="scanEl"
            v-model="scanCode"
            clearable
            :placeholder="scanPlaceholder"
            @keyup.enter="onScanEnter"
            @keyup.esc="scanOpen = false"
          />
          <el-tooltip content="TODO：摄像头扫码即将上线，目前请用 USB / 蓝牙扫码枪" placement="bottom">
            <span><el-button class="lfb-btn lfb-cam" disabled>摄像头扫码（即将上线）</el-button></span>
          </el-tooltip>
        </div>
      </span>
      <div class="lfb-actions">
        <el-tooltip v-if="showAdd" :content="addTip" :disabled="!addTip" placement="bottom">
          <span class="lfb-add-wrap">
            <el-button class="lfb-btn lfb-add" type="danger" :icon="Plus" :disabled="addDisabled" @click="emit('add')">{{ addText }}</el-button>
          </span>
        </el-tooltip>
        <el-tooltip v-if="showExport" :content="exportTip" :disabled="!exportTip" placement="bottom">
          <span>
            <el-button class="lfb-btn" :icon="Download" :loading="exporting" @click="emit('export')">导出</el-button>
          </span>
        </el-tooltip>
      </div>
    </div>

    <div v-if="groups.length" class="lfb-chips">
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
        <el-date-picker
          v-if="g.custom && filters[g.key] === 'custom'"
          class="lfb-range"
          :model-value="range && range.length ? range : null"
          type="daterange"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          value-format="YYYY-MM-DD"
          @update:model-value="onRange"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.lfb { flex-shrink: 0; position: sticky; top: 0; z-index: 5; background: #fff; border-bottom: 1px solid var(--zz-border); }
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
.lfb-chip:active { background: var(--zz-tap-active-bg); }
.lfb-chip.is-on { color: var(--zz-primary); border-color: var(--zz-primary); background: var(--zz-info-bg); font-weight: 600; }
.lfb-range { flex-shrink: 0; width: 260px; }

@media (max-width: 1023.98px) {
  .lfb-row { flex-wrap: wrap; padding: var(--zz-space-8); }
  .lfb-search { flex: 1; max-width: none; }
  .lfb-scan-wrap { flex: none; }
  .lfb-scan-wrap :deep(.el-button) { min-width: var(--zz-tap-min); }
  .lfb-actions { width: 100%; margin-left: 0; }
  .lfb-actions > * { flex: 1; }
  .lfb-actions > .lfb-add-wrap { flex: 2; }
  .lfb-actions :deep(.el-button),
  .lfb-actions > span { width: 100%; }
  .lfb-add.el-button { height: var(--zz-tap-min); }
  .lfb-scan { position: fixed; left: var(--zz-space-8); right: var(--zz-space-8); top: auto; width: auto; max-width: none; }
  .lfb-chips { padding: 0 var(--zz-space-8) var(--zz-space-8); }
  .lfb-chip { height: var(--zz-tap-min); padding: 0 var(--zz-space-16); font-size: var(--zz-fs-14); }
  .lfb-range { width: 280px; }
}
</style>
