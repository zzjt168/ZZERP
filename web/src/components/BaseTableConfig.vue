<script setup>
// BaseTable 的列配置按钮（⚙ + 弹层）：桌面放在最后一列表头，窄屏冻结组里放在序号列表头（对标管家婆首列齿轮）。
import { Setting, ArrowUp, ArrowDown } from '@element-plus/icons-vue';

defineProps({ list: { type: Array, required: true }, placement: { type: String, default: 'bottom-end' } });
defineEmits(['toggle', 'move', 'reset']);
</script>

<template>
  <el-popover :placement="placement" :width="260" trigger="click">
    <template #reference>
      <el-icon class="bt-gear zz-hit" title="列配置（显隐 / 顺序）" @click.stop><Setting /></el-icon>
    </template>
    <div class="bt-cfg">
      <div class="bt-cfg-head">
        <strong>列配置</strong>
        <el-button link type="primary" @click="$emit('reset')">恢复默认</el-button>
      </div>
      <div v-for="(it, i) in list" :key="it.prop" class="bt-cfg-row">
        <el-checkbox :model-value="it.visible" @change="(v) => $emit('toggle', it.prop, v)">{{ it.label }}</el-checkbox>
        <span class="bt-cfg-mv">
          <el-button link :icon="ArrowUp" :disabled="i === 0" @click="$emit('move', it.prop, -1)" />
          <el-button link :icon="ArrowDown" :disabled="i === list.length - 1" @click="$emit('move', it.prop, 1)" />
        </span>
      </div>
      <div class="bt-cfg-foot">选择、编号、操作列固定；设置保存在本机浏览器</div>
    </div>
  </el-popover>
</template>

<style scoped>
.bt-gear { vertical-align: middle; cursor: pointer; font-size: 14px; color: var(--zz-text-secondary); }
.bt-gear:hover { color: var(--zz-primary); }
.bt-cfg-head { display: flex; align-items: center; justify-content: space-between; padding-bottom: var(--zz-space-4); }
.bt-cfg-row { display: flex; align-items: center; justify-content: space-between; height: 32px; }
.bt-cfg-mv .el-button + .el-button { margin-left: 0; }
.bt-cfg-foot { margin-top: var(--zz-space-8); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
</style>
