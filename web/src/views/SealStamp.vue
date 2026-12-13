<script setup>
// 合同盖章 new：选章（五公司章 / 我的印章签名）→ 导入合同（PDF 取末页 / 图片）→ 在预览上拖动预放 → 一键盖章 → 下载。
// 与手机 App 同一章库、同一接口；只写泽众本地盖章输出目录，不碰管家婆。
defineOptions({ name: 'SealStamp' });
import { computed, onActivated, onBeforeUnmount, ref } from 'vue';
import { Delete, Download, Plus } from '@element-plus/icons-vue';
import { deleteStamped, fetchRecent, fetchSeals, matteMark, previewDoc, readAsBase64, saveMark, sealDownloadHref, sealImgUrl, sealViewHref, stamp } from '@/api/seal';
import { MARK_MAX_MB, MAX_SCALE, MIN_SCALE, clampScale, markKindLabel, movePlacement, newPlacement, validateStamp } from '@/api/adapters/seal';
import { confirmAction } from '@/utils/confirmAction';
import { notifyError, notifySuccess } from '@/utils/notify';
import { hintFor, useDownloadAttr } from '@/utils/sealDownload';

const seals = ref({ company: [], mine: [] });
const sealsError = ref('');
const file = ref(null);
const dataB64 = ref('');
const pageUrl = ref('');
const previewing = ref(false);
const placements = ref([]);
const activeId = ref('');
const stamping = ref(false);
const result = ref(null);
const err = ref('');
const recent = ref([]);
const fitRef = ref(null);

const ua = typeof navigator !== 'undefined' ? navigator.userAgent : '';
const dlAttr = (name) => (useDownloadAttr(ua) ? name : undefined);
const dlHint = (name) => hintFor(ua, name);

const active = computed(() => placements.value.find((p) => p.id === activeId.value) || null);
const allSeals = computed(() => [...seals.value.company, ...seals.value.mine]);
const nameOf = (id) => (allSeals.value.find((s) => s.id === id) || {}).short || id;

async function loadSeals() {
  sealsError.value = '';
  try {
    seals.value = await fetchSeals();
  } catch (e) {
    sealsError.value = e.message;
  }
}
async function loadRecent() {
  try {
    recent.value = await fetchRecent();
  } catch (_) {
    recent.value = [];
  }
}

async function onFile(f) {
  err.value = '';
  result.value = null;
  if (!f) return;
  file.value = f;
  previewing.value = true;
  pageUrl.value = '';
  try {
    dataB64.value = await readAsBase64(f);
    pageUrl.value = await previewDoc(f.name, dataB64.value);
  } catch (e) {
    err.value = e.message || '预览失败';
  } finally {
    previewing.value = false;
  }
}
const onPick = (ev) => {
  onFile(ev.target.files && ev.target.files[0]);
  ev.target.value = '';
};

function addSeal(id) {
  if (!file.value) {
    err.value = '请先导入合同';
    return;
  }
  const p = newPlacement(id, placements.value);
  placements.value.push(p);
  activeId.value = p.id;
}
function addAll() {
  if (!file.value) {
    err.value = '请先导入合同';
    return;
  }
  seals.value.company.forEach((s) => addSeal(s.id));
}
function clearAll() {
  placements.value = [];
  activeId.value = '';
}
const removePlacement = (id) => {
  placements.value = placements.value.filter((p) => p.id !== id);
  if (activeId.value === id) activeId.value = '';
};

/* 拖动预放 */
let drag = null;
function onDown(ev, p) {
  activeId.value = p.id;
  const rect = fitRef.value.getBoundingClientRect();
  drag = { id: p.id, x: ev.clientX, y: ev.clientY, w: rect.width, h: rect.height };
  ev.currentTarget.setPointerCapture(ev.pointerId);
  ev.preventDefault();
}
function onMove(ev) {
  if (!drag) return;
  const idx = placements.value.findIndex((p) => p.id === drag.id);
  if (idx < 0) return;
  placements.value[idx] = movePlacement(placements.value[idx], ev.clientX - drag.x, ev.clientY - drag.y, drag.w, drag.h);
  drag = { ...drag, x: ev.clientX, y: ev.clientY };
}
const onUp = () => {
  drag = null;
};
function onScale(v) {
  if (!active.value) return;
  const idx = placements.value.findIndex((p) => p.id === active.value.id);
  placements.value[idx] = { ...placements.value[idx], scale: clampScale(v) };
}

async function onStamp() {
  err.value = '';
  const msg = validateStamp({ file: file.value, placements: placements.value });
  if (msg) {
    err.value = msg;
    return;
  }
  stamping.value = true;
  try {
    result.value = await stamp({ filename: file.value.name, dataB64: dataB64.value, placements: placements.value });
    notifySuccess(`已盖章 ${result.value.placed} 枚`);
    await loadRecent();
  } catch (e) {
    err.value = e.message || '盖章失败';
    notifyError(e);
  } finally {
    stamping.value = false;
  }
}

async function onDeleteStamped(name) {
  if (!(await confirmAction({ title: '删除盖章文件', message: `确定删除「${name}」？`, danger: true, confirmText: '删除' }))) return;
  try {
    await deleteStamped(name);
    if (result.value && result.value.name === name) result.value = null;
    await loadRecent();
    notifySuccess('已删除');
  } catch (e) {
    notifyError(e);
  }
}

/* 我的印章 / 签名：拍照或相册 → 自动去底转透明 PNG → 保存 */
const mark = ref({ open: false, kind: 'seal', raw: '', clean: '', name: '', busy: false });
async function onMarkFile(ev, kind) {
  const f = ev.target.files && ev.target.files[0];
  ev.target.value = '';
  if (!f) return;
  if (f.size > MARK_MAX_MB * 1024 * 1024) return notifyError(new Error(`图片太大（限 ${MARK_MAX_MB}MB）`));
  mark.value = { open: true, kind, raw: '', clean: '', name: '', busy: true };
  try {
    const b64 = await readAsBase64(f);
    mark.value.raw = b64;
    const r = await matteMark(b64, kind);
    mark.value.clean = r.previewB64;
  } catch (e) {
    notifyError(e);
    mark.value.open = false;
  } finally {
    mark.value.busy = false;
  }
}
async function onSaveMark() {
  if (!mark.value.clean) return;
  mark.value.busy = true;
  try {
    await saveMark(mark.value.clean, mark.value.kind, mark.value.name.trim());
    notifySuccess(`已保存到我的${markKindLabel(mark.value.kind)}`);
    mark.value.open = false;
    await loadSeals();
  } catch (e) {
    notifyError(e);
  } finally {
    mark.value.busy = false;
  }
}

onActivated(() => {
  loadSeals();
  loadRecent();
});
onBeforeUnmount(() => {
  drag = null;
});
</script>

<template>
  <div class="zz-page ss" data-seal-page>
    <h2 class="zz-page-title">合同盖章new</h2>
    <p class="zz-page-hint">五公司章 · 导入合同预放 · 拍照章 / 签名自动去底转 PNG（与手机 App 同章库）</p>
    <el-alert v-if="sealsError" :title="sealsError" type="error" show-icon :closable="false" class="ss-alert" />

    <div class="ss-grid">
      <section class="ss-card" data-seal-library>
        <h4 class="ss-h">内置公司章</h4>
        <p class="ss-hint">先导入合同，再点章放到合同上；可「预放全部」后拖到签名处。</p>
        <div class="ss-strip">
          <button v-for="s in seals.company" :key="s.id" type="button" class="ss-seal" :data-seal-id="s.id" @click="addSeal(s.id)">
            <img :src="sealImgUrl(s.id)" alt="" draggable="false" /><span>{{ s.short }}</span>
          </button>
          <span v-if="!seals.company.length" class="ss-hint">章库为空</span>
        </div>
        <div class="ss-row">
          <el-button data-seal-add-all @click="addAll">预放全部公司章</el-button>
          <el-button :disabled="!placements.length" data-seal-clear @click="clearAll">清空预放</el-button>
        </div>

        <h4 class="ss-h ss-gap">我的印章 / 签名</h4>
        <div class="ss-strip">
          <button v-for="s in seals.mine" :key="s.id" type="button" class="ss-seal" :data-seal-id="s.id" @click="addSeal(s.id)">
            <img :src="sealImgUrl(s.id)" alt="" draggable="false" /><span>{{ s.short }}</span>
          </button>
          <span v-if="!seals.mine.length" class="ss-hint">还没有，下面导入一个</span>
        </div>
        <div class="ss-row">
          <label class="ss-file"><el-button tag="span" :icon="Plus">导入印章图</el-button><input type="file" accept="image/*" hidden data-seal-mark-seal @change="(e) => onMarkFile(e, 'seal')" /></label>
          <label class="ss-file"><el-button tag="span" :icon="Plus">导入签名图</el-button><input type="file" accept="image/*" hidden data-seal-mark-sig @change="(e) => onMarkFile(e, 'signature')" /></label>
        </div>
      </section>

      <section class="ss-card" data-seal-doc>
        <h4 class="ss-h">导入合同</h4>
        <p class="ss-hint">图片做扫描增强；PDF 取末页预放，盖章时写入该页。</p>
        <label class="ss-file"><el-button tag="span" type="primary" :icon="Plus">导入 PDF / 图片</el-button><input type="file" accept="application/pdf,image/*" hidden data-seal-file @change="onPick" /></label>
        <div class="ss-chip" data-seal-chip>{{ file ? file.name : '还没选文件' }}</div>
        <label v-if="active" class="ss-size" data-seal-size>
          章大小（{{ nameOf(active.sealId) }}）
          <input type="range" :min="MIN_SCALE" :max="MAX_SCALE" step="0.01" :value="active.scale" @input="(e) => onScale(e.target.value)" />
          <span>{{ Math.round(active.scale * 100) }}%</span>
        </label>
        <el-button type="primary" class="ss-stamp" :loading="stamping" :disabled="!file || !placements.length" data-seal-stamp @click="onStamp">一键盖章（{{ placements.length }} 枚）</el-button>
        <p v-if="err" class="ss-err" data-seal-err>{{ err }}</p>
        <p v-if="result" class="ss-ok" data-seal-result>
          盖章完成：{{ result.name }}
          <el-link type="primary" underline="never" :href="sealDownloadHref(result.downloadUrl)" :download="dlAttr(result.name)" target="_blank" :icon="Download" data-seal-download>下载</el-link>
          <el-link type="primary" underline="never" :href="sealViewHref(result.downloadUrl)" target="_blank" data-seal-view>查看</el-link>
        </p>
        <p v-if="result && dlHint(result.name)" class="ss-hint" data-seal-hint>{{ dlHint(result.name) }}</p>
      </section>
    </div>

    <section class="ss-card ss-stage-card" data-seal-stage>
      <h4 class="ss-h">预放位置 <span class="ss-hint">导入合同后，把章拖到签名处</span></h4>
      <div v-loading="previewing" class="ss-stage">
        <div v-if="!pageUrl" class="ss-empty">先导入 PDF 或图片合同</div>
        <div v-else ref="fitRef" class="ss-fit" data-seal-fit>
          <img :src="pageUrl" class="ss-page" alt="合同预览" draggable="false" />
          <div
            v-for="p in placements"
            :key="p.id"
            class="ss-mark"
            :class="{ 'is-on': p.id === activeId }"
            :style="{ left: `${p.relX * 100}%`, top: `${p.relY * 100}%`, width: `${p.scale * 100}%` }"
            :data-seal-placement="p.sealId"
            @pointerdown="(e) => onDown(e, p)"
            @pointermove="onMove"
            @pointerup="onUp"
            @pointercancel="onUp"
          >
            <img :src="sealImgUrl(p.sealId)" alt="" draggable="false" />
            <button type="button" class="ss-x" aria-label="去掉" @pointerdown.stop @click.stop="removePlacement(p.id)">×</button>
          </div>
        </div>
      </div>
    </section>

    <section class="ss-card" data-seal-recent>
      <h4 class="ss-h">最近盖章 <el-button text type="primary" @click="loadRecent">刷新</el-button></h4>
      <div v-for="f in recent" :key="f.name" class="ss-file-row">
        <div class="ss-fn"><div class="t">{{ f.name }}</div><div class="ss-hint">{{ f.mtime }}</div></div>
        <el-link type="primary" underline="never" :href="sealDownloadHref(f.downloadUrl)" :download="dlAttr(f.name)" target="_blank" data-seal-recent-download>下载</el-link>
        <el-link type="primary" underline="never" :href="sealViewHref(f.downloadUrl)" target="_blank" data-seal-recent-view>查看</el-link>
        <el-button :icon="Delete" text type="danger" aria-label="删除" @click="onDeleteStamped(f.name)" />
      </div>
      <div v-if="!recent.length" class="ss-hint">还没有盖章记录</div>
      <div v-else-if="dlHint(recent[0].name)" class="ss-hint" data-seal-hint>{{ dlHint(recent[0].name) }}</div>
    </section>

    <el-dialog v-model="mark.open" :title="`导入我的${markKindLabel(mark.kind)}`" width="420px" append-to-body destroy-on-close>
      <div v-loading="mark.busy" class="ss-mark-prev">
        <div><span class="ss-hint">原图</span><img v-if="mark.raw" :src="`data:image/*;base64,${mark.raw}`" alt="原图" /></div>
        <div><span class="ss-hint">去底后 PNG</span><img v-if="mark.clean" :src="`data:image/png;base64,${mark.clean}`" alt="处理后" /></div>
      </div>
      <el-input v-model="mark.name" placeholder="名称（可选）" maxlength="30" class="ss-gap" />
      <template #footer>
        <el-button @click="mark.open = false">取消</el-button>
        <el-button type="primary" :disabled="!mark.clean" :loading="mark.busy" @click="onSaveMark">保存到我的章库</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.ss { max-width: 1120px; }
.ss-alert { margin-bottom: var(--zz-space-12); }
.ss-grid { display: grid; grid-template-columns: 1fr; gap: var(--zz-space-12); margin-bottom: var(--zz-space-12); }
.ss-card { margin-bottom: var(--zz-space-12); padding: var(--zz-space-12); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; min-width: 0; }
.ss-grid .ss-card { margin-bottom: 0; }
.ss-h { margin: 0 0 var(--zz-space-8); font-size: var(--zz-fs-14); font-weight: 600; }
.ss-gap { margin-top: var(--zz-space-12); }
.ss-hint { color: var(--zz-text-secondary); font-size: var(--zz-fs-12); font-weight: 400; }
.ss-strip { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); margin: var(--zz-space-8) 0; }
.ss-seal { display: flex; flex-direction: column; align-items: center; gap: 4px; width: 84px; padding: var(--zz-space-8); border: 1px solid var(--zz-border); border-radius: 6px; background: #fff; cursor: pointer; font-size: var(--zz-fs-12); }
.ss-seal img { width: 56px; height: 56px; object-fit: contain; }
.ss-row { display: flex; flex-wrap: wrap; gap: var(--zz-space-8); }
.ss-file { display: inline-flex; cursor: pointer; }
.ss-chip { margin: var(--zz-space-8) 0; padding: 6px 10px; border-radius: 4px; background: var(--zz-muted-bg, #f5f7fa); font-size: var(--zz-fs-12); word-break: break-all; }
.ss-size { display: flex; align-items: center; gap: var(--zz-space-8); margin: var(--zz-space-8) 0; font-size: var(--zz-fs-12); color: var(--zz-text-secondary); flex-wrap: wrap; }
.ss-size input { flex: 1; min-width: 120px; }
.ss-stamp { width: 100%; margin-top: var(--zz-space-8); }
.ss-err { margin: var(--zz-space-8) 0 0; color: var(--zz-danger); font-size: var(--zz-fs-12); }
.ss-ok { margin: var(--zz-space-8) 0 0; color: var(--zz-success-text); font-size: var(--zz-fs-14); }
.ss-stage { position: relative; min-height: 160px; display: flex; justify-content: center; background: #f3f4f6; border-radius: 6px; padding: var(--zz-space-8); }
.ss-empty { align-self: center; color: var(--zz-text-secondary); font-size: var(--zz-fs-14); }
.ss-fit { position: relative; display: inline-block; max-width: 100%; touch-action: none; user-select: none; }
.ss-page { display: block; max-width: 100%; max-height: 70vh; height: auto; box-shadow: 0 1px 6px rgba(0, 0, 0, 0.15); }
.ss-mark { position: absolute; transform: translate(-50%, -50%) rotate(-10deg); cursor: grab; touch-action: none; }
.ss-mark img { display: block; width: 100%; opacity: 0.92; pointer-events: none; }
.ss-mark.is-on { outline: 1px dashed var(--el-color-primary); }
.ss-x { position: absolute; top: -10px; right: -10px; width: 20px; height: 20px; border: 0; border-radius: 50%; background: var(--el-color-danger); color: #fff; line-height: 20px; cursor: pointer; }
.ss-file-row { display: flex; align-items: center; gap: var(--zz-space-8); padding: var(--zz-space-8) 0; border-top: 1px solid var(--zz-border); }
.ss-file-row:first-of-type { border-top: 0; }
.ss-fn { flex: 1; min-width: 0; }
.ss-fn .t { font-size: var(--zz-fs-14); word-break: break-all; }
.ss-mark-prev { display: grid; grid-template-columns: 1fr 1fr; gap: var(--zz-space-8); min-height: 120px; }
.ss-mark-prev img { display: block; width: 100%; max-height: 180px; object-fit: contain; background: #f3f4f6; }
@media (min-width: 1024px) { .ss-grid { grid-template-columns: 1fr 1fr; align-items: start; } }
</style>
