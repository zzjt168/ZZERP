<script>
export default { name: 'Customers' };
</script>

<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import { fetchCustomers } from '@/api/partners';
import { pageSlice } from '@/api/adapters/partner';
import { sliceUpTo } from '@/components/list/loadMore';
import AppList from '@/components/list/AppList.vue';
import ListFilterBar from '@/components/list/ListFilterBar.vue';
import LoadMore from '@/components/list/LoadMore.vue';
import { useIsWide } from '@/composables/useIsWide';
import { useHotkeys } from '@/composables/useHotkeys';

const PAGE_SIZE = 20;
const wide = useIsWide();

const keyword = ref('');
const page = ref(1);
const all = ref([]);
const loading = ref(false);
const loadError = ref('');
let seq = 0;

const columns = computed(() => [
  { prop: 'name', label: '名称', width: 260, card: 'title', noTooltip: true },
  { prop: 'category', label: '分类', width: 140 },
  { prop: 'contact', label: '联系人', width: 140 },
  { prop: 'phone', label: '电话', width: 160, card: 'sub' },
  { prop: 'note', label: '备注', minWidth: 200 },
]);

function tone(row) {
  if (row.kind === 'both') return 'info';
  return 'success';
}

async function load() {
  const my = ++seq;
  loading.value = true;
  loadError.value = '';
  try {
    const r = await fetchCustomers({ q: keyword.value });
    if (my !== seq) return;
    all.value = r.rows;
  } catch (e) {
    if (my !== seq) return;
    loadError.value = e.message;
  } finally {
    if (my === seq) loading.value = false;
  }
}

function onSearch() {
  page.value = 1;
  load();
}

function onPage(p) {
  page.value = p;
}

function onMore() {
  page.value += 1;
}

function reload() {
  if (!wide.value) page.value = 1;
  load();
}

const rows = computed(() => {
  if (!all.value.length) return [];
  return wide.value
    ? pageSlice(all.value, page.value, PAGE_SIZE)
    : sliceUpTo(all.value, page.value, PAGE_SIZE);
});

const total = computed(() => all.value.length);

useHotkeys({
  F5: () => reload(),
});

watch(wide, (w) => {
  if (w) page.value = 1;
});

onMounted(() => {
  load();
});
</script>

<template>
  <div class="pl">
    <section class="pl-main">
      <ListFilterBar
        v-model:keyword="keyword"
        placeholder="搜索 名称 / 联系人 / 电话 / 分类"
        :show-add="false"
        :show-export="false"
        :show-scan="false"
        @search="onSearch"
      />

      <div class="pl-table">
        <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
        <AppList
          table-key="customers"
          :columns="columns"
          :data="rows"
          :loading="loading"
          row-key="id"
          status-field="kindLabel"
          :status-tone="tone"
          empty-text="暂无客户"
        >
          <template #col-name="{ row }">
            <span class="pl-name" :title="row.name">{{ row.name }}</span>
          </template>
        </AppList>
      </div>

      <div class="pl-pager">
        <span v-if="wide" class="pl-total">共 {{ total }} 条</span>
        <LoadMore v-if="!wide" :shown="rows.length" :total="total" :loading="loading" @more="onMore" />
        <el-pagination
          v-else
          background
          :pager-count="7"
          layout="prev, pager, next, jumper"
          :page-size="PAGE_SIZE"
          :total="total"
          :current-page="page"
          @current-change="onPage"
        />
      </div>
    </section>
  </div>
</template>

<style scoped>
.pl-table { display: flex; flex-direction: column; }
.pl-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; vertical-align: middle; display: inline-block; max-width: calc(100% - 56px); }
</style>
