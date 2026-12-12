<script setup>
import { computed, ref } from 'vue';
import { notifyError } from '@/utils/notify';
import { fetchProduct } from '@/api/products';
import { READONLY_REASON, editState } from '@/api/adapters/product';
import { useAuthStore } from '@/stores/auth';
import { fmtMoney } from '@/utils';
import { useIsWide } from '@/composables/useIsWide';

const emit = defineEmits(['edit']);
const auth = useAuthStore();
const wide = useIsWide();
const canWrite = computed(() => auth.can('erp.products.write') || auth.can('erp.archives.write'));
const editable = computed(() => !!p.value && editState(p.value, canWrite.value).editable);
function onEdit() {
  const id = p.value.id;
  visible.value = false;
  emit('edit', id);
}
const visible = ref(false);
const loading = ref(false);
const p = ref(null);

async function open(id) {
  visible.value = true;
  loading.value = true;
  p.value = null;
  try {
    p.value = await fetchProduct(id);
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
  <el-dialog v-model="visible" title="商品详情" width="720px" class="zz-dlg" append-to-body>
    <div v-loading="loading" style="min-height: 120px">
      <template v-if="p">
        <el-alert
          v-if="p.source === 'gjp'"
          :title="READONLY_REASON"
          type="info"
          show-icon
          :closable="false"
          style="margin-bottom: 12px"
        />
        <el-descriptions :column="wide ? 2 : 1" border size="small">
          <el-descriptions-item label="商品编号">{{ p.code }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ p.name }}</el-descriptions-item>
          <el-descriptions-item label="分类">{{ p.category || '—' }}</el-descriptions-item>
          <el-descriptions-item label="单位">{{ p.unit }}</el-descriptions-item>
          <el-descriptions-item label="采购价">{{ auth.canViewCost ? fmtMoney(p.costPrice) : '—' }}</el-descriptions-item>
          <el-descriptions-item label="销售价">{{ fmtMoney(p.salePrice) }}</el-descriptions-item>
          <el-descriptions-item label="批发价">{{ fmtMoney(p.tradePrice) }}</el-descriptions-item>
          <el-descriptions-item label="库存">{{ p.stock }}</el-descriptions-item>
          <el-descriptions-item label="条码">{{ p.barcode || '—' }}</el-descriptions-item>
          <el-descriptions-item label="助记码">{{ p.memCode || '—' }}</el-descriptions-item>
          <el-descriptions-item label="品牌">{{ p.brand || '—' }}</el-descriptions-item>
          <el-descriptions-item label="规格 / 型号">
            {{ [p.spec, p.model].filter(Boolean).join(' / ') || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="供应商">{{ p.supplier || '—' }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ p.disabled ? '停用' : '启用' }}</el-descriptions-item>
          <el-descriptions-item label="来源">
            {{ p.source === 'gjp' ? `同步档案（ID ${p.gjpId}）` : '泽众自建' }}
          </el-descriptions-item>
          <el-descriptions-item label="更新时间">{{ p.updatedAt || '—' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="wide ? 2 : 1">{{ p.note || '—' }}</el-descriptions-item>
        </el-descriptions>

        <template v-if="p.units.length">
          <div class="pd-sub">单位</div>
          <el-table :data="p.units" size="small" border>
            <el-table-column prop="name" label="单位" />
            <el-table-column prop="rate" label="换算率" align="right" />
            <el-table-column label="基本单位" align="center">
              <template #default="{ row }">{{ row.isBase ? '是' : '' }}</template>
            </el-table-column>
          </el-table>
        </template>

        <template v-if="p.prices.length">
          <div class="pd-sub">价格</div>
          <el-table :data="p.prices" size="small" border>
            <el-table-column prop="name" label="价格名称" />
            <el-table-column prop="unit" label="单位" />
            <el-table-column label="价格" align="right">
              <template #default="{ row }">{{ fmtMoney(row.value) }}</template>
            </el-table-column>
          </el-table>
        </template>

        <template v-if="p.warehouseStocks.length">
          <div class="pd-sub">分仓库存</div>
          <el-table :data="p.warehouseStocks" size="small" border>
            <el-table-column prop="warehouse" label="仓库" />
            <el-table-column prop="qty" label="数量" align="right" />
          </el-table>
        </template>
      </template>
    </div>
    <template #footer>
      <el-button v-if="editable" type="primary" @click="onEdit">编辑</el-button>
      <el-button @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.pd-sub {
  margin: 16px 0 8px;
  font-size: var(--zz-fs-13);
  font-weight: 600;
}
</style>
