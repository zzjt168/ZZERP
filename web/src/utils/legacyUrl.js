/** 旧版内嵌面板地址：`<旧版根>?embed=1#open=<菜单项 id>[&new=1]`；hash 参数由旧版 gjp_web.js 的 embedReq 解析 */
export function buildEmbedSrc(legacyBase, id, isNew = false) {
  const base = String(legacyBase || '/').split(/[?#]/)[0];
  return `${base}?embed=1#open=${encodeURIComponent(id)}${isNew ? '&new=1' : ''}`;
}
