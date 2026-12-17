<script>
export default { name: 'MobileMe' };
</script>

<script setup>
// 我的（窄屏，管家婆「我的」同款）：企业名 + 当前企业、泽众信息卡（账号 / 部门 / 版本）、功能入口列表、退出登录。
// 企业名取概况接口的 company；取不到（无权限 / 离线）只显示品牌名，不造数据。
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ArrowRight, Avatar, DocumentChecked, Folder, Headset, MagicStick, Service, Setting, UserFilled, Tools } from '@element-plus/icons-vue';
import MEntryList from '@/components/mobile/MEntryList.vue';
import MHead from '@/components/mobile/MHead.vue';
import { meEntries } from '@/config/mobile';
import { fetchOverview } from '@/api/systemTools';
import { useActivatedLoad } from '@/composables/useActivatedLoad';
import { useAuthStore } from '@/stores/auth';
import { useMenuStore } from '@/stores/menu';
import { useTabsStore } from '@/stores/tabs';

const router = useRouter();
const auth = useAuthStore();
const tabs = useTabsStore();
const company = ref('');

async function load() {
  try {
    company.value = (await fetchOverview('month')).company || '';
  } catch (_) {
    company.value = '';
  }
}
useActivatedLoad(load);

const ICONS = { operator: UserFilled, audit: DocumentChecked, archive: Folder, settings: Setting, ui: Tools, help: Headset, smart: MagicStick, service: Service };
const menu = useMenuStore();
const sections = computed(() =>
  meEntries(menu.groups, auth.can).map((e) => ({
    title: '',
    items: [{ key: e.key, title: e.title, desc: e.desc, icon: ICONS[e.key], path: e.to }],
  })),
);

function logout() {
  auth.clear();
  tabs.reset();
  useMenuStore().reset();
  router.replace({ name: 'Login' });
}
</script>

<template>
  <div class="m-page me" data-m-page="me">
    <MHead title="我的" />
    <div class="m-scroll">
      <button type="button" class="me-company" @click="router.push('/settings')">
        <el-icon class="me-avatar"><Avatar /></el-icon>
        <span class="me-name">{{ company || 'ZZERP' }}</span>
        <span class="me-tag">当前企业</span>
        <el-icon class="me-arrow"><ArrowRight /></el-icon>
      </button>
      <section class="me-card" data-me-card>
        <b>泽众AI赋能企业智管系统</b>
        <span>账号：{{ auth.user }}<template v-if="auth.dept">　部门：{{ auth.dept }}</template></span>
      </section>
      <MEntryList class="me-list" :sections="sections" @go="(it) => router.push(it.path)" />
      <div class="me-logout"><button type="button" class="m-pill" data-me-logout @click="logout">退出登录</button></div>
    </div>
  </div>
</template>

<style scoped>
.me { background: #f5f5f5; }
.me :deep(.m-head) { background: #fff; }
.me-company { display: flex; align-items: center; gap: var(--zz-space-12); width: 100%; min-height: 64px; padding: var(--zz-space-12) var(--zz-space-16); font: inherit; text-align: left; background: #fff; border: 0; cursor: pointer; touch-action: manipulation; }
.me-company:active { background: var(--zz-tap-active-bg); }
.me-avatar { flex-shrink: 0; width: 44px; height: 44px; font-size: 28px; color: var(--zz-m-accent); background: var(--zz-m-accent-bg); border-radius: 50%; }
.me-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--zz-fs-14); font-weight: 600; color: var(--zz-text); }
.me-tag { flex-shrink: 0; padding: 0 8px; font-size: var(--zz-fs-12); line-height: 22px; color: #d48806; background: #fff7e6; border-radius: 11px; }
.me-arrow { margin-left: auto; color: #c0c4cc; }
.me-card { display: flex; flex-direction: column; gap: 4px; margin: 0 var(--zz-space-12) var(--zz-space-8); padding: var(--zz-space-12) var(--zz-space-16); font-size: var(--zz-fs-12); color: #4a5568; background: #e9edf5; border-radius: 4px; }
.me-card b { font-size: var(--zz-fs-14); color: var(--zz-text); }
.me-list { margin-top: var(--zz-space-8); }
.me-list :deep(.m-entry) { margin-bottom: var(--zz-space-8); border-bottom: 0; }
.me-list :deep(.m-entry-main) { min-height: 52px; }
.me-list :deep(.m-entry-main .m-entry-ico) { align-self: center; margin-top: 0; }
.me-list :deep(.m-entry-text) { flex-direction: row; align-items: center; justify-content: space-between; gap: var(--zz-space-12); }
.me-list :deep(.m-entry-title) { flex-shrink: 0; }
.me-list :deep(.m-entry-desc) { text-align: right; }
.me-logout { display: flex; justify-content: center; padding: var(--zz-space-16) var(--zz-space-16) var(--zz-space-24); }
.me-logout .m-pill { width: 100%; border-radius: 4px; color: var(--zz-danger); }
</style>
