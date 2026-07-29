<!-- AUTO-GENERATED draft · 2026-07-28 12:36 · page_id=goods_list · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="goods_list">
    <div class="toolbar">
      <el-button size="small">查询</el-button>
      <el-button size="small">新增</el-button>
      <el-button size="small">导出</el-button>
      <el-button size="small">分享</el-button>
      <el-button size="small">列表自定义</el-button>
      <el-button size="small">删除</el-button>
      <el-button size="small">刷新</el-button>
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
    { prop: 'c0', label: "货号", minWidth: 110 },
    { prop: 'c1', label: "品名", minWidth: 110 },
    { prop: 'c2', label: "规格", minWidth: 110 },
    { prop: 'c3', label: "单位", minWidth: 110 },
    { prop: 'c4', label: "库存", minWidth: 110 },
    { prop: 'c5', label: "成本", minWidth: 110 },
    { prop: 'c6', label: "售价", minWidth: 110 },
    { prop: 'c7', label: "操作", minWidth: 110 }
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page { display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; }
.pager { display: flex; justify-content: flex-end; padding: 6px 0; }
</style>
