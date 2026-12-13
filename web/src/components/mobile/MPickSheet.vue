<script setup>
// 单选底部抽屉（分类 / 仓库）：点一行立即选中并关闭；首行「全部」清空筛选。
import { computed, ref, watch } from 'vue';

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '请选择' },
  /** [{ value, label }]，value 为字符串；'' 保留给「全部」 */
  options: { type: Array, default: () => [] },
  selected: { type: String, default: '' },
  allLabel: { type: String, default: '全部' },
  /** 选项超过这个数才出搜索框 */
  searchFrom: { type: Number, default: 10 },
});
const emit = defineEmits(['update:modelValue', 'pick']);

const keyword = ref('');
watch(() => props.modelValue, (open) => open && (keyword.value = ''));
const list = computed(() => {
  const k = keyword.value.trim().toLowerCase();
  const rows = k ? props.options.filter((o) => String(o.label).toLowerCase().includes(k)) : props.options;
  return k ? rows : [{ value: '', label: props.allLabel }, ...rows];
});
function choose(v) {
  emit('pick', v);
  emit('update:modelValue', false);
}
</script>

<template>
  <el-drawer :model-value="modelValue" class="mps-drawer" direction="btt" size="60%" :title="title" append-to-body @update:model-value="(v) => emit('update:modelValue', v)">
    <input v-if="options.length > searchFrom" v-model="keyword" class="mps-search" type="search" placeholder="搜索" enterkeyhint="search" />
    <ul class="mps-list" role="listbox">
      <li v-for="o in list" :key="o.value">
        <button type="button" class="mps-row" :class="{ 'is-on': o.value === selected }" role="option" :aria-selected="o.value === selected" @click="choose(o.value)">
          <span>{{ o.label }}</span>
          <i v-if="o.value === selected">✓</i>
        </button>
      </li>
    </ul>
    <p v-if="!list.length" class="mps-empty">没有匹配的选项</p>
  </el-drawer>
</template>

<style scoped>
.mps-search { width: 100%; height: var(--tap-min); margin-bottom: var(--zz-space-8); padding: 0 var(--zz-space-12); font: inherit; font-size: var(--zz-fs-14); border: 1px solid var(--zz-border); border-radius: 4px; box-sizing: border-box; }
.mps-search:focus { outline: 0; border-color: var(--zz-m-accent); }
.mps-list { margin: 0; padding: 0; list-style: none; }
.mps-row { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: var(--row-min); padding: 0 var(--zz-space-4); font: inherit; font-size: var(--zz-fs-14); color: var(--zz-text); text-align: left; background: #fff; border: 0; border-bottom: 1px solid #f0f0f0; cursor: pointer; touch-action: manipulation; }
.mps-row:active { background: var(--zz-tap-active-bg); }
.mps-row.is-on { color: var(--zz-m-accent); font-weight: 600; }
.mps-row i { font-style: normal; }
.mps-empty { padding: var(--zz-space-24); text-align: center; color: var(--zz-text-secondary); }
</style>
