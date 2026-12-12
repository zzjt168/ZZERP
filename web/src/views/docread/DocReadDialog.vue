<script setup>
// 库存业务单据明细（只读）：头部信息 + 商品明细表。
import { computed, ref } from 'vue';
import StatusTag from '@/components/StatusTag.vue';
import { notifyError } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import { fetchReadDoc } from '@/api/docRead';
import { readKind } from '@/api/adapters/docRead';
import { PHASE_TONE } from '@/api/adapters/saleOrder';

const props = defineProps({ kind: { type: String, default: 'stock_transfer' } });
const K = readKind(props.kind);

const visible = ref(false);
const loading = ref(false);
const doc = ref(null);
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
const whText = computed(() => (doc.value ? [doc.value.warehouse, doc.value.warehouseTo].filter(Boolean).join(' → ') : ''));

async function open(id) {
  doc.value = null;
  visible.value = true;
  loading.value = true;
  try {
    doc.value = await fetchReadDoc(id, props.kind);
  } catch (e) {
    notifyError(e);
    visible.value = false;
  } finally {
    loading.value = false;
  }
}

defineExpose({ open });
</script>

<template>
  <el-dialog v-model="visible" :title="doc ? `${K.title} ${doc.docNo}` : K.title" width="760px" class="zz-dlg" destroy-on-close append-to-body>
    <div v-loading="loading" class="dr">
      <template v-if="doc">
        <div class="dr-head">
          <div><label>状态</label><StatusTag :label="doc.statusLabel" :tone="PHASE_TONE[doc.phase]" /></div>
          <div><label>业务日期</label><span>{{ doc.docDate }}</span></div>
          <div><label>{{ K.hasTo ? '调出 → 调入' : K.whLabel }}</label><span>{{ whText || '—' }}</span></div>
          <div><label>经手人</label><span>{{ doc.createdBy || '—' }}</span></div>
          <div class="wide"><label>备注</label><span>{{ doc.remark || '—' }}</span></div>
        </div>
        <el-table :data="doc.lines" row-key="key" size="default" class="dr-lines" empty-text="暂无明细" max-height="360">
          <el-table-column type="index" label="序号" width="60" align="center" />
          <el-table-column prop="sku" label="商品编号" width="130" show-overflow-tooltip />
          <el-table-column prop="name" label="商品名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="unit" label="单位" width="70" />
          <el-table-column v-if="K.lineExtra" label="账面数量" width="100" align="right">
            <template #default="{ row }">{{ qty(row.bookQty) }}</template>
          </el-table-column>
          <el-table-column :label="K.lineExtra ? '盘点数量' : '数量'" width="100" align="right">
            <template #default="{ row }">{{ qty(row.qty) }}</template>
          </el-table-column>
          <el-table-column v-if="K.lineExtra" label="盈亏" width="90" align="right">
            <template #default="{ row }"><span :class="{ 'dr-neg': row.diff < 0 }">{{ qty(row.diff) }}</span></template>
          </el-table-column>
          <el-table-column label="单价" width="100" align="right">
            <template #default="{ row }">{{ fmtMoney(row.price) }}</template>
          </el-table-column>
          <el-table-column label="金额" width="110" align="right">
            <template #default="{ row }">{{ fmtMoney(row.amount) }}</template>
          </el-table-column>
        </el-table>
        <p class="dr-tip">本页只读；新建 / 修改请点侧栏「{{ K.title }}」右侧的「+」，或在旧版里操作。</p>
      </template>
    </div>
    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.dr { min-height: 120px; }
.dr-head { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--zz-space-8) var(--zz-space-24); margin-bottom: var(--zz-space-12); font-size: var(--zz-fs-14); }
.dr-head .wide { grid-column: span 2; }
.dr-head label { display: inline-block; min-width: 84px; color: var(--zz-text-secondary); }
.dr-lines { font-size: var(--zz-fs-14); }
.dr-neg { color: var(--zz-danger); font-weight: 600; }
.dr-tip { margin: var(--zz-space-12) 0 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
@media (max-width: 1023.98px) {
  .dr-head { grid-template-columns: 1fr; }
  .dr-head .wide { grid-column: auto; }
}
</style>
