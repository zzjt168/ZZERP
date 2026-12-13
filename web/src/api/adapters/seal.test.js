import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_SCALE, MAX_SCALE, MIN_SCALE, clampScale, movePlacement, newPlacement, normalizeRecent, normalizeSeals, toStampPayload, validateStamp } from './seal.js';

test('normalizeSeals / normalizeRecent：分公司章与我的章，脏数据不崩', () => {
  const s = normalizeSeals({ company: [{ id: 'c1', short: '润邦', name: '润邦公章', kind: '公章' }], mine: [{ id: 'm1', name: '张三签名', mark_kind: 'signature', source: 'user' }] });
  assert.equal(s.company[0].short, '润邦');
  assert.equal(s.mine[0].markKind, 'signature');
  assert.deepEqual(normalizeSeals(null), { company: [], mine: [] });
  assert.equal(normalizeRecent({ files: [{ name: 'a.pdf', mtime: 't', download_url: '/api/download/a.pdf' }] })[0].downloadUrl, '/api/download/a.pdf');
});

test('newPlacement：默认比例，叠放错开且限制在页内', () => {
  const a = newPlacement('c1', []);
  const b = newPlacement('c2', [a]);
  assert.equal(a.scale, DEFAULT_SCALE);
  assert.notEqual(a.id, b.id);
  assert.ok(b.relX < a.relX && b.relY < a.relY);
  for (let n = 0; n < 12; n += 1) {
    const p = newPlacement('c', new Array(n).fill(0));
    assert.ok(p.relX >= 0.05 && p.relX <= 0.95 && p.relY >= 0.05 && p.relY <= 0.95);
  }
});

test('movePlacement：像素位移按预览宽高归一化，并限制在 0~1；宽高无效原样返回', () => {
  const p = { id: 'p', sealId: 's', relX: 0.5, relY: 0.5, scale: 0.2 };
  const m = movePlacement(p, 100, -50, 1000, 500);
  assert.equal(m.relX, 0.6);
  assert.equal(m.relY, 0.4);
  assert.equal(movePlacement(p, 99999, 99999, 100, 100).relX, 1);
  assert.equal(movePlacement(p, -99999, 0, 100, 100).relX, 0);
  assert.equal(movePlacement(p, 10, 10, 0, 0), p);
});

test('clampScale：限制在后端接受的 0.08 ~ 0.55', () => {
  assert.equal(clampScale(0.01), MIN_SCALE);
  assert.equal(clampScale(0.9), MAX_SCALE);
  assert.equal(clampScale('0.3'), 0.3);
  assert.equal(clampScale('x'), DEFAULT_SCALE);
});

test('validateStamp / toStampPayload', () => {
  const pdf = { name: '合同.PDF', size: 1000 };
  const pl = [{ id: 'p1', sealId: 'c1', relX: 0.7, relY: 0.8, scale: 0.2 }];
  assert.equal(validateStamp({ file: null, placements: pl }), '请先导入合同（PDF 或图片）');
  assert.equal(validateStamp({ file: pdf, placements: [] }), '请先点章预放到合同上');
  assert.equal(validateStamp({ file: { name: 'a.docx', size: 1 }, placements: pl }), '只支持 PDF / 图片');
  assert.match(validateStamp({ file: { name: 'a.pdf', size: 41 * 1024 * 1024 }, placements: pl }), /文件太大/);
  assert.equal(validateStamp({ file: pdf, placements: pl }), '');
  const p = toStampPayload({ filename: '合同.pdf', dataB64: 'AAA', placements: pl });
  assert.equal(p.seal_id, 'c1');
  assert.deepEqual(p.placements[0], { id: 'p1', seal_id: 'c1', rel_x: 0.7, rel_y: 0.8, scale: 0.2, rotate_deg: -10 });
  assert.equal(p.pages, 'last');
});
