<script setup>
// 对账明细（只读）：某个往来方的已过账单据流水 + 累计余额，最后一行余额 = 对账总表上的余额。
import { ref } from 'vue';
import { notifyError } from '@/utils/notify';
import { fmtMoney } from '@/utils';
import { fetchStatementDocs } from '@/api/arap';
import { buildStatement, reconKind } from '@/api/adapters/arap';

const props = defineProps({ kind: { type: String, default: 'customer' } });
const K = reconKind(props.kind);

const visible = ref(false);
const loading = ref(false);
const partner = ref(null);
const stmt = ref({ rows: [], balance: 0 });

async function open(row) {
  partner.value = row;
  stmt.value = { rows: [], balance: 0 };
  visible.value = true;
  loading.value = true;
  try {
    stmt.value = buildStatement(await fetchStatementDocs(K.kind, row.name), K.kind, row.name);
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
  <el-dialog v-model="visible" :title="partner ? `${K.title} · ${partner.name}` : K.title" width="1040px" class="zz-dlg" destroy-on-close append-to-body>
    <div v-loading="loading" class="st">
      <div v-if="partner" class="st-head">
        <span>{{ K.partnerLabel }}：<b>{{ partner.name }}</b></span>
        <span v-if="partner.contact || partner.phone">{{ partner.contact }} {{ partner.phone }}</span>
        <span>{{ K.balanceLabel }}：<b :class="{ 'st-owe': stmt.balance > 0.005 }">{{ fmtMoney(stmt.balance) }}</b></span>
      </div>
      <el-table :data="stmt.rows" row-key="key" max-height="420" empty-text="暂无已过账单据" class="st-table">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="docDate" label="业务日期" width="110" />
        <el-table-column prop="typeLabel" label="单据类型" width="110" />
        <el-table-column prop="docNo" label="单据编号" width="150" show-overflow-tooltip />
        <el-table-column prop="stateLabel" label="标记" width="70" />
        <el-table-column :label="K.debitLabel" width="110" align="right">
          <template #default="{ row }">{{ row.debit ? fmtMoney(row.debit) : '' }}</template>
        </el-table-column>
        <el-table-column :label="K.creditLabel" width="110" align="right">
          <template #default="{ row }">{{ row.credit ? fmtMoney(row.credit) : '' }}</template>
        </el-table-column>
        <el-table-column label="累计余额" width="120" align="right">
          <template #default="{ row }">{{ fmtMoney(row.balance) }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="120" show-overflow-tooltip />
      </el-table>
      <p class="st-tip">只含已过账单据（草稿不算）；红冲的原单与红字单都列出，互相抵消。</p>
    </div>
    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.st { min-height: 120px; font-size: var(--zz-fs-14); }
.st-head { display: flex; flex-wrap: wrap; gap: var(--zz-space-8) var(--zz-space-24); margin-bottom: var(--zz-space-12); }
.st-owe { color: var(--zz-danger); }
.st-table { font-size: var(--zz-fs-14); font-variant-numeric: tabular-nums; }
.st-tip { margin: var(--zz-space-12) 0 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); }
</style>
