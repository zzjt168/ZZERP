<!-- AUTO-GENERATED draft · 2026-07-28 12:36 · page_id=sell_analysis_deep · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="sell_analysis_deep">
    <div class="toolbar">
      <el-button size="small">新增</el-button>
      <el-button size="small">保存</el-button>
      <el-button size="small">打印</el-button>
      <el-button size="small">导出</el-button>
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
    { prop: 'c0', label: "客户分类 | 客户名称 | 销售笔数 | 实际销售数量 | 实际销售金额(元) | 销售金额(元) | 退货金额(元) | 销售数量 | 退货数量 | 销售毛利(元) | 应收(元) | 销售回款(元)", minWidth: 110 },
    { prop: 'c1', label: "未分类 | 爱习发上海萌琪电子有限公司 | 305 | 55907900 | 6731844.294 | 7097451.926 | 365607.632 | 60234400 | 4326500 | 1756368.5043 | 6692520.294 | 39324", minWidth: 110 },
    { prop: 'c2', label: "未分类 | 爱习发重庆乾美汽车电子有限公司（颢翔） | 221 | 40987251 | 3447934.3631 | 3544368.0831 | 96433.72 | 41868051 | 880800 | 962802.6661 | 2946801.5706 | 501132.7925", minWidth: 110 },
    { prop: 'c3', label: "未分类 | 青岛励拓电子有限公司 | 400 | 32874750 | 3582120.0885 | 3637395.0545 | 55274.966 | 33503650 | 628900 | 869087.5201 | 2889535.4725 | 692581.976", minWidth: 110 },
    { prop: 'c4', label: "未分类 | 泽连发重庆乾美汽车电子有限公司 | 143 | 41001650 | 3348733.7595 | 3434452.1695 | 85718.41 | 41840065 | 838415 | 839835.5453 | 3348733.7595 | 0", minWidth: 110 },
    { prop: 'c5', label: "未分类 | 潮州市潮兴电子有限公司 | 293 | 27732493 | 3236735.64 | 3369960.31 | 133224.67 | 28959713 | 1227220 | 746511.7633 | 3218551.04 | 18184.6", minWidth: 110 },
    { prop: 'c6', label: "未分类 | 乐清市先丰电子有限公司 | 123 | 24818500 | 2450473.928 | 2505852.028 | 55378.1 | 25442000 | 623500 | 733381.9268 | 2450473.928 | 0", minWidth: 110 },
    { prop: 'c7', label: "未分类 | 泽众发甘肃沪佑正通电气系统有限公司 | 97 | 9195500 | 1928307.699 | 1936167.075 | 7859.376 | 9227000 | 31500 | 729078.7289 | 1605831.7 | 322475.999", minWidth: 110 }
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page { display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; }
.pager { display: flex; justify-content: flex-end; padding: 6px 0; }
</style>
