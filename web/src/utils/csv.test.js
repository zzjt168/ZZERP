import { test } from 'node:test';
import assert from 'node:assert/strict';
import { csvCell, toCsv } from './csv.js';

test('csvCell：引号转义，空值为空串', () => {
  assert.equal(csvCell('a"b'), '"a""b"');
  assert.equal(csvCell(null), '""');
  assert.equal(csvCell(0), '"0"');
});

test('toCsv：BOM + CRLF + 表头在前', () => {
  const s = toCsv(['编号', '名称'], [['A1', '端子,公头'], ['A2', '胶壳']]);
  assert.equal(s, '\ufeff"编号","名称"\r\n"A1","端子,公头"\r\n"A2","胶壳"');
});
