export function fmtAttachSize(sz) {
  sz = Number(sz || 0);
  if (sz >= 1048576) return (sz / 1048576).toFixed(2) + 'MB';
  if (sz >= 1024) return (sz / 1024).toFixed(2) + 'KB';
  return sz + 'B';
}
