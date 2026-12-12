<script>
export default { name: 'PurchaseOrders' };
</script>

<script setup>
import SaleOrderList from './SaleOrderList.vue';
</script>

<template>
  <SaleOrderList kind="po" />
</template>
