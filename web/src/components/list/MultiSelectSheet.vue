<script setup>
// 多选弹窗（仓库 / 供应商 / 分类等「选项多、要点选多个」的筛选）：窄屏底部抽屉、宽屏右侧抽屉。
// 整行可点（≥ --row-min）、底栏「已选 N 个」+ 清空 / 取消 / 确定；确定才生效，取消保持原选择。
import { computed, ref, watch } from 'vue';
import { useIsWide } from '@/composables/useIsWide';
import { filterOptions, pickAll, togglePick } from './pickSheet';

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '请选择' },
  /** [{ value, label, depth? }]；depth 用于树形缩进 */
  options: { type: Array, default: () => [] },
  /** 已生效的选中值 */
  selected: { type: Array, default: () => [] },
  /** 选项超过这个数才出搜索框 */
  searchFrom: { type: Number, default: 8 },
});
const emit = defineEmits(['update:modelValue', 'confirm']);

const wide = useIsWide();
const draft = ref([]);
const keyword = ref('');
const visible = computed(() => filterOptions(props.options, keyword.value));
const showSearch = computed(() => props.options.length > props.searchFrom);

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      draft.value = [...props.selected];
      keyword.value = '';
    }
  },
);

const isOn = (v) => draft.value.includes(v);
const toggle = (v) => (draft.value = togglePick(draft.value, v));
const close = () => emit('update:modelValue', false);
function confirm() {
  emit('confirm', [...draft.value]);
  close();
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    class="mss-drawer"
    :direction="wide ? 'rtl' : 'btt'"
    :size="wide ? '360px' : '75%'"
    :title="title"
    append-to-body
    @update:model-value="(v) => emit('update:modelValue', v)"
  >
    <div class="mss">
      <input v-if="showSearch" v-model="keyword" class="mss-search" type="search" placeholder="搜索" enterkeyhint="search" />
      <div class="mss-bulk">
        <button type="button" class="mss-link" @click="draft = pickAll(draft, visible)">全选{{ keyword ? '搜索结果' : '' }}</button>
        <button type="button" class="mss-link" @click="draft = []">清空</button>
      </div>
      <div v-if="!visible.length" class="mss-empty">没有匹配的选项</div>
      <ul class="mss-list" role="listbox" aria-multiselectable="true">
        <li v-for="o in visible" :key="o.value">
          <button
            type="button"
            class="mss-row"
            :class="{ 'is-on': isOn(o.value) }"
            role="option"
            :aria-selected="isOn(o.value)"
            :style="o.depth ? { paddingLeft: `calc(var(--zz-space-16) + ${o.depth * 16}px)` } : null"
            @click="toggle(o.value)"
          >
            <i class="mss-box" />
            <span class="mss-label">{{ o.label }}</span>
          </button>
        </li>
      </ul>
    </div>
    <template #footer>
      <div class="mss-foot">
        <span class="mss-n">已选 {{ draft.length }} 个</span>
        <el-button class="mss-btn" @click="close">取消</el-button>
        <el-button class="mss-btn" type="primary" @click="confirm">确定</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.mss { display: flex; flex-direction: column; gap: var(--tap-gap); }
.mss-search {
  height: var(--tap-min);
  padding: 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-14);
  border: 1px solid var(--zz-border);
  border-radius: 2px;
  box-sizing: border-box;
}
.mss-search:focus { outline: 0; border-color: var(--zz-primary); }
.mss-bulk { display: flex; gap: var(--tap-gap); }
.mss-link {
  min-width: var(--tap-min);
  height: var(--tap-min);
  padding: 0 var(--zz-space-12);
  font: inherit;
  font-size: var(--zz-fs-14);
  color: var(--zz-primary);
  background: transparent;
  border: 0;
  cursor: pointer;
  touch-action: manipulation;
}
.mss-empty { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
.mss-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: var(--tap-gap); }
.mss-row {
  width: 100%;
  min-height: var(--row-min);
  display: flex;
  align-items: center;
  gap: var(--zz-space-12);
  padding: 0 var(--zz-space-16);
  font: inherit;
  font-size: var(--zz-fs-14);
  color: var(--zz-text);
  text-align: left;
  background: #fff;
  border: 1px solid var(--zz-border);
  border-radius: 4px;
  cursor: pointer;
  touch-action: manipulation;
  transition: background var(--zz-tap-feedback-ms) ease;
}
.mss-row:active { background: var(--zz-tap-active-bg); }
.mss-row.is-on { background: var(--zz-info-bg); border-color: var(--zz-primary); }
.mss-box { flex-shrink: 0; width: 22px; height: 22px; border: 2px solid var(--zz-border); border-radius: 2px; background: #fff; box-sizing: border-box; }
.mss-row.is-on .mss-box { border-color: var(--zz-primary); background: var(--zz-primary) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3 8.5l3.2 3.2L13 5' fill='none' stroke='%23fff' stroke-width='2'/%3E%3C/svg%3E") center / 100% no-repeat; }
.mss-label { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mss-foot { display: flex; align-items: center; gap: var(--tap-gap); }
.mss-n { margin-right: auto; font-size: var(--zz-fs-14); font-weight: 600; color: var(--zz-info-text); }
.mss-btn { min-width: 88px; height: var(--tap-min); }
</style>
