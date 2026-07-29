<!-- AUTO-GENERATED draft · 2026-07-28 11:16 · page_id=sell_daily_deep · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="sell_daily_deep">
    <div class="toolbar">
      <el-button size="small">导出</el-button>
      <el-button size="small">打印</el-button>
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
    { prop: 'c0', label: "时间 | 实际销售数量 | 实际销售金额(元) | 销售毛利(元) | 应收(元) | 操作", minWidth: 110 },
    { prop: 'c1', label: "合计 | 21038769 | 2488809.17 | 601237.06 | 2488809.17", minWidth: 110 }
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page { display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; }
.pager { display: flex; justify-content: flex-end; padding: 6px 0; }
</style>
