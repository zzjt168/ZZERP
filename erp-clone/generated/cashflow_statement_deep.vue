<!-- AUTO-GENERATED draft · 2026-07-28 11:09 · page_id=cashflow_statement_deep · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="cashflow_statement_deep">
    <div class="toolbar">
      <el-button size="small">导出</el-button>
      <el-button size="small">打印</el-button>
      <el-button size="small">收起</el-button>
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
    { prop: 'c0', label: "科目编号 | 科目名称 | 期初(元) | 资金流入(元) | 资金流出(元) | 资金净流入(元) | 本期余额(元) | 操作", minWidth: 110 },
    { prop: 'c1', label: "01040201 | 支付宝 | 0 | 0 | 0 | 0 | 0 | 账本明细", minWidth: 110 },
    { prop: 'c2', label: "01040401 | 支付通 | 0 | 0 | 0 | 0 | 0 | 账本明细", minWidth: 110 },
    { prop: 'c3', label: "01040501 | 工商银行 | 0 | 73766.949 | 0 | 73766.949 | 73766.949 | 账本明细", minWidth: 110 },
    { prop: 'c4', label: "010409 | 拉卡拉 | 0 | 0 | 0 | 0 | 0 | 账本明细", minWidth: 110 },
    { prop: 'c5', label: "010410 | 抖音账户 | 0 | 0 | 0 | 0 | 0 | 账本明细", minWidth: 110 }
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page { display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; }
.pager { display: flex; justify-content: flex-end; padding: 6px 0; }
</style>
