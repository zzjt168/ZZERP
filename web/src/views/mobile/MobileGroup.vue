<script>
export default { name: 'MobileGroup' };
</script>

<script setup>
// 功能分组页（窄屏）：首页四宫格（进货 / 销售 / 库存 / 财务）与「我的」里的档案 / 设置 / 服务都进这里。
// 内容就是该分组在菜单里的全部项（按岗位裁剪），按列分段；带「+ 新增」的项右侧给红色「+」直达开单。
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Document } from '@element-plus/icons-vue';
import MEntryList from '@/components/mobile/MEntryList.vue';
import MHead from '@/components/mobile/MHead.vue';
import { groupSections } from '@/config/mobile';
import { quickAllowed } from '@/config/menu';
import { useAuthStore } from '@/stores/auth';
import { useMenuStore } from '@/stores/menu';
import { notifyError } from '@/utils/notify';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const menu = useMenuStore();

const group = computed(() => {
  // 如果是 ai_smart 分组，使用 ai_smart_home 菜单 ID
  // 注意：/ai/smart 路由指向 AiSmartCenter.vue，这里只处理 /m/group/ai_smart
  const groupId = route.params.id === 'ai_smart' ? 'ai_smart_home' : route.params.id;
  return menu.groups.find((g) => g.id === groupId) || null;
});
const sections = computed(() =>
  groupSections(group.value).map((s, ci) => ({
    title: s.title,
    items: s.items.map((it) => ({
      key: `${ci}/${it.id}`,
      title: it.title,
      desc: it.desc,
      path: it.path,
      quick: it.quick,
      plus: it.quick ? { disabled: !quickAllowed(it.quick, auth.can), tip: it.quick.text } : null,
    })),
  })),
);

function plus(it) {
  if (it.plus && it.plus.disabled) return notifyError(new Error('您的岗位无此项新增权限'));
  router.push(it.quick.to);
}
</script>

<template>
  <div class="m-page" data-m-page="group">
    <MHead :title="group ? group.title : '功能'" back />
    <div class="m-scroll">
      <MEntryList :sections="sections" :fallback-icon="Document" @go="(it) => router.push(it.path)" @plus="plus" />
      <p v-if="!sections.length" class="m-empty">没有可用的功能，请联系管理员开通岗位权限</p>
    </div>
  </div>
</template>
