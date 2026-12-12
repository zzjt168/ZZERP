// CSV 导出（带 BOM，Excel 直接打开不乱码）。纯函数 toCsv 可测；downloadCsv 只在浏览器里用。

export const csvCell = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;

export function toCsv(head, rows) {
  const lines = [head.map(csvCell).join(',')];
  for (const r of rows) lines.push(r.map(csvCell).join(','));
  return '\ufeff' + lines.join('\r\n');
}

export function downloadCsv(filename, head, rows) {
  const blob = new Blob([toCsv(head, rows)], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}
