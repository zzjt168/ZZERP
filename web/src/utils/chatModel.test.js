import test from 'node:test';
import assert from 'node:assert/strict';
import { avatarChar, dayLabel, decorate, fmtChatTime, fmtListTime, lastId, mergeMessages, parseAt, shiftDate, validateOutgoing } from './chatModel.js';
import { fitSize } from './chatImage.js';

const NOW = new Date(2026, 11, 13, 20, 0, 0);

test('parseAt 解析后端时间串；坏值返回 null', () => {
  const d = parseAt('2026-12-13 09:05:07');
  assert.equal(d.getHours(), 9);
  assert.equal(d.getSeconds(), 7);
  assert.equal(parseAt(''), null);
  assert.equal(parseAt('昨天'), null);
});

test('fmtChatTime：今天 / 昨天 / 今年 / 跨年', () => {
  assert.equal(fmtChatTime('2026-12-13 09:05:00', NOW), '09:05');
  assert.equal(fmtChatTime('2026-12-12 23:59:00', NOW), '昨天 23:59');
  assert.equal(fmtChatTime('2026-03-01 08:00:00', NOW), '03-01 08:00');
  assert.equal(fmtChatTime('2025-03-01 08:00:00', NOW), '2025-03-01 08:00');
  assert.equal(fmtChatTime('', NOW), '');
});

test('fmtListTime：今天时分，昨天，更早月-日', () => {
  assert.equal(fmtListTime('2026-12-13 09:05:00', NOW), '09:05');
  assert.equal(fmtListTime('2026-12-12 09:05:00', NOW), '昨天');
  assert.equal(fmtListTime('2026-11-02 09:05:00', NOW), '11-02');
});

test('mergeMessages 按 id 去重升序，后来的覆盖；lastId', () => {
  const a = [{ id: 3, text: 'c' }, { id: 1, text: 'a' }];
  const out = mergeMessages(a, [{ id: 2, text: 'b' }, { id: 3, text: 'c2' }]);
  assert.deepEqual(out.map((m) => m.id), [1, 2, 3]);
  assert.equal(out[2].text, 'c2');
  assert.equal(lastId(out), 3);
  assert.equal(lastId([]), 0);
  assert.deepEqual(mergeMessages(null, undefined), []);
});

test('decorate：第一条 / 间隔≥5 分钟显示时间；汇报频道别人连发只在换人时显示名字', () => {
  const list = [
    { id: 1, sender: '甲', mine: false, at: '2026-12-13 09:00:00' },
    { id: 2, sender: '甲', mine: false, at: '2026-12-13 09:01:00' },
    { id: 3, sender: '乙', mine: false, at: '2026-12-13 09:02:00' },
    { id: 4, sender: '我', mine: true, at: '2026-12-13 09:10:00' },
  ];
  const d = decorate(list, { names: true });
  assert.deepEqual(d.map((m) => m.showTime), [true, false, false, true]);
  assert.deepEqual(d.map((m) => m.showName), [true, false, true, false]);
  assert.deepEqual(decorate(list).map((m) => m.showName), [false, false, false, false]);
});

test('validateOutgoing：空 / 超长 / 图太多 / 仅图片可发', () => {
  assert.equal(validateOutgoing('  ', 0), '请写点内容或附一张图');
  assert.equal(validateOutgoing('', 1), '');
  assert.equal(validateOutgoing('hi', 0), '');
  assert.match(validateOutgoing('x'.repeat(4001), 0), /太长/);
  assert.match(validateOutgoing('hi', 7), /最多 6 张/);
});

test('日期条：shiftDate 跨月、dayLabel 今天 / 昨天 / 月-日', () => {
  assert.equal(shiftDate('2026-12-01', -1), '2026-11-30');
  assert.equal(shiftDate('2026-12-31', 1), '2027-01-01');
  assert.equal(dayLabel('2026-12-13', '2026-12-13'), '今天');
  assert.equal(dayLabel('2026-12-12', '2026-12-13'), '昨天');
  assert.equal(dayLabel('2026-12-01', '2026-12-13'), '12-01');
});

test('avatarChar 取第一个字（含代理对），空名回退 ?', () => {
  assert.equal(avatarChar('陈犇'), '陈');
  assert.equal(avatarChar('𠮷野'), '𠮷');
  assert.equal(avatarChar(''), '?');
});

test('fitSize：长边缩到 1600、不放大、保持比例', () => {
  assert.deepEqual(fitSize(4000, 3000), { w: 1600, h: 1200 });
  assert.deepEqual(fitSize(800, 600), { w: 800, h: 600 });
  assert.deepEqual(fitSize(3000, 4000, 1000), { w: 750, h: 1000 });
  assert.deepEqual(fitSize(0, 0), { w: 0, h: 0 });
});
