<script setup>
// 旧版面板内嵌：每个旧版标签一个常驻 iframe（v-show 切换，不销毁），切标签不丢旧版里的筛选/滚动；
// 刷新标签靠 tabs.keyOf 换 key 重建，关标签即卸载。同源，zezong_token 共用。
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { useTabsStore } from '@/stores/tabs';
import { legacyEmbedSrc } from '@/config/legacy';

const route = useRoute();
const tabs = useTabsStore();
const frames = computed(() => tabs.tabs.filter((t) => t.legacy));
</script>

<template>
  <iframe
    v-for="t in frames"
    :key="tabs.keyOf(t.path)"
    v-show="t.path === route.path"
    class="zz-legacy-frame"
    :src="legacyEmbedSrc(t.legacy.id, t.legacy.isNew)"
    :title="t.title"
    :data-legacy="t.legacy.id"
  />
</template>
