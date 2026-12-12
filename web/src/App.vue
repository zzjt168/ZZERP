<script setup>
import zhCn from 'element-plus/es/locale/lang/zh-cn';
import GlobalLoading from '@/components/GlobalLoading.vue';
</script>

<template>
  <el-config-provider :locale="zhCn">
    <GlobalLoading />
    <RouterView />
  </el-config-provider>
</template>
