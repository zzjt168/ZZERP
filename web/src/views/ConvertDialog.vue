<script setup>
// 订单转单（销售订单→销售单 / 进货订单→进货单）：列出订单明细，本次数量默认 = 订货数量（后端按剩余取小，所以部分转过的订单直接确定就是转出全部剩余）。
// 注意：后端转单会直接生成并过账正式单（动库存、动往来），所以确认框里写清楚。
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import { convertOrder, fetchOrder } from '@/api/saleOrders';
import { DOC_KINDS, convertLines, docKind, toConvertQtys } from '@/api/adapters/saleOrder';

const props = defineProps({ kind: { type: String, default: 'so' } });
const emit = defineEmits(['done']);
const K = docKind(props.kind);
const T = DOC_KINDS[K.convertTo] || DOC_KINDS.outbound;
const router = useRouter();

const visible = ref(false);
const loading = ref(false);
const busy = ref(false);
const order = ref(null);
const lines = ref([]);
const qty = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 4 });
const picked = computed(() => lines.value.filter((l) => Number(l.qty) > 0));
const sumAmt = computed(() => picked.value.reduce((s, l) => s + Number(l.qty) * Number(l.price), 0));

async function open(id) {
  order.value = null;
  lines.value = [];
  visible.value = true;
  loading.value = true;
  try {
    order.value = await fetchOrder(id, props.kind);
    lines.value = convertLines(order.value.lines);
    if (!order.value.canConvert) throw new Error(`该${K.title}当前不能${K.convertText}（需已过账且还有未转出的数量）`);
  } catch (e) {
    notifyError(e);
    visible.value = false;
  } finally {
    loading.value = false;
  }
}

async function submit() {
  const qtys = toConvertQtys(lines.value);
  if (!qtys || busy.value) return;
  const ok = await confirmAction({
    title: K.convertText,
    message: `将按所填数量生成并直接过账一张${T.title}（${picked.value.length} 行，约 ${fmtMoney(sumAmt.value)}），同时${T.type === 'outbound' ? '扣减' : '增加'}库存；订单变为「部分调用 / 已完成」。确定？`,
    confirmText: K.convertText,
  });
  if (!ok) return;
  busy.value = true;
  try {
    const r = await convertOrder(order.value.id, qtys);
    notifySuccess(`已生成${T.title} ${r.doc.doc_no}，订单状态：${r.orderState || '已更新'}`);
    visible.value = false;
    emit('done', r.doc);
    router.push(`${T.listPath}/${r.doc.id}`);
  } catch (e) {
    notifyError(e);
  } finally {
    busy.value = false;
  }
}

defineExpose({ open });
</script>

<template>
  <el-dialog v-model="visible" :title="order ? `${K.convertText} · ${order.docNo}` : K.convertText" width="860px" class="zz-dlg" destroy-on-close append-to-body>
    <div v-loading="loading" class="cv">
      <p class="cv-tip">本次数量默认等于订货数量；已转出过一部分的订单，超出的部分系统按剩余数量截断。数量填 0 的行不转。</p>
      <el-table :data="lines" row-key="key" max-height="360" empty-text="没有可转的明细">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="sku" label="商品编号" width="130" show-overflow-tooltip />
        <el-table-column prop="name" label="商品名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="unit" label="单位" width="70" />
        <el-table-column label="订货数量" width="100" align="right">
          <template #default="{ row }">{{ qty(row.ordered) }}</template>
        </el-table-column>
        <el-table-column label="本次转出" width="130" align="right">
          <template #default="{ row }">
            <el-input-number v-model="row.qty" :min="0" :max="row.ordered" :controls="false" :precision="4" inputmode="decimal" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="单价" width="100" align="right">
          <template #default="{ row }">{{ fmtMoney(row.price) }}</template>
        </el-table-column>
      </el-table>
    </div>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="busy" :disabled="!picked.length" @click="submit">{{ K.convertText }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.cv { min-height: 120px; font-size: var(--zz-fs-14); }
.cv-tip { margin: 0 0 var(--zz-space-12); font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
</style>
