<!-- AUTO-GENERATED draft · 2026-07-28 12:36 · page_id=purchase_order_list · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="purchase_order_list">
    <div class="toolbar">
      <el-button size="small">新增</el-button>
      <el-button size="small">保存</el-button>
      <el-button size="small">打印</el-button>
      <el-button size="small">重置</el-button>
      <el-button size="small">过账</el-button>
      <el-button size="small">分享</el-button>
      <el-button size="small">列表自定义</el-button>
      <el-button size="small">刷新</el-button>
    </div>
    <el-table :data="rows" border stripe height="100%" style="width: 100%">
     
 
<
e
l
-
t
a
b
l
e
-
c
o
l
u
m
n
 
v
-
f
o
r
=
"
c
 
i
n
 
c
o
l
u
m
n
s
"
 
:
k
e
y
=
"
c
.
p
r
o
p
"
 
:
p
r
o
p
=
"
c
.
p
r
o
p
"
 
:
l
a
b
e
l
=
"
c
.
l
a
b
e
l
"
 
:
m
i
n
-
w
i
d
t
h
=
"
c
.
m
i
n
W
i
d
t
h
"
 
s
h
o
w
-
o
v
e
r
f
l
o
w
-
t
o
o
l
t
i
p
 
/
>
    </el-table>
    <div class="pager">
      <el-pagination layout="total, sizes, prev, pager, next" :total="total" />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
const columns = ref([
    { prop: 'c0', label: "单据编号", minWidth: 110 },
    { prop: 'c1', label: "备注", minWidth: 110 },
    { prop: 'c2', label: "业务日期", minWidth: 110 },
    { prop: 'c3', label: "状态", minWidth: 110 },
    { prop: 'c4', label: "供应商", minWidth: 110 },
    { prop: 'c5', label: "业务员", minWidth: 110 },
    { prop: 'c6', label: "数量", minWidth: 110 },
    { prop: 'c7', label: "金额", minWidth: 110 },
    { prop: 'c8', label: "操作", minWidth: 110 }
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page { display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; }
.pager { display: flex; justify-content: flex-end; padding: 6px 0; }
</style>
