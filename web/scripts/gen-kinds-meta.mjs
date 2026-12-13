// 生成 src/config/kindsMeta.js：路由 / 侧栏菜单只需要各「单据种类 / 页面」的几个元数据字段（路径、路由名、标题、权限…），
// 但原先直接 import 了 api/adapters/*（含列配置、规范化函数，压缩后约 55KB），导致登录页也得下载它们。
// 这里把元数据抽成一个小文件，路由 / 菜单改读它；适配器仍是唯一数据源，src/config/kindsMeta.test.js 会校验两边一致。
// 用法：node scripts/gen-kinds-meta.mjs        （改了适配器里的这些字段后重新生成；--check 只校验不写文件）
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
export const OUT = path.join(root, 'src/config/kindsMeta.js');

export const FIELDS = ['routeName', 'listPath', 'path', 'menuId', 'title', 'group', 'newPath', 'writePerm', 'writePerms', 'addText', 'editOnly', 'quick'];

// [适配器文件, 导出名, 'map' = { 种类: 配置 } | 'one' = 单个配置 | 'raw' = 原样（字符串常量）]
export const SOURCES = [
  ['saleOrder', 'DOC_KINDS', 'map'],
  ['docRead', 'READ_KINDS', 'map'],
  ['archive', 'ARCHIVE_KINDS', 'map'],
  ['partnerCategory', 'CATEGORY_KINDS', 'map'],
  ['report', 'REPORT_KINDS', 'map'],
  ['receipt', 'CASH_KINDS', 'map'],
  ['adjust', 'ADJUST_KINDS', 'map'],
  ['osSettings', 'OS_PAGES', 'map'],
  ['smart', 'SMART_BOARDS', 'map'],
  ['stockHistory', 'STOCK_HISTORY_PAGE', 'one'],
  ['returnRate', 'RETURN_RATE_PAGE', 'one'],
  ['seal', 'SEAL_PAGE', 'one'],
  ['systemTools', 'COST_RECALC_PAGE', 'one'],
  ['systemTools', 'CLOSING_PAGE', 'one'],
  ['systemTools', 'BACKUP_PAGE', 'one'],
  ['systemTools', 'INIT_PAGE', 'one'],
  ['systemTools', 'OVERVIEW_PAGE', 'one'],
  ['operator', 'OPERATOR_PERM', 'raw'],
];

export const pick = (o) => Object.fromEntries(FIELDS.filter((f) => o[f] !== undefined).map((f) => [f, o[f]]));

export async function buildMeta() {
  const out = {};
  for (const [file, name, mode] of SOURCES) {
    const mod = await import(pathToFileURL(path.join(root, 'src/api/adapters', `${file}.js`)).href);
    const v = mod[name];
    if (v === undefined) throw new Error(`适配器 ${file}.js 没有导出 ${name}`);
    out[name] = mode === 'map' ? Object.fromEntries(Object.entries(v).map(([k, c]) => [k, pick(c)])) : mode === 'one' ? pick(v) : v;
  }
  return out;
}

export async function render() {
  const meta = await buildMeta();
  const lines = [
    '// 自动生成，勿手改：node scripts/gen-kinds-meta.mjs（来源与字段见该脚本；src/config/kindsMeta.test.js 校验与适配器一致）',
    '// 路由 / 侧栏菜单只依赖这份小元数据，不再把 api/adapters/* 整包拉进入口。',
  ];
  for (const [name, v] of Object.entries(meta)) lines.push(`export const ${name} = ${JSON.stringify(v, null, 1).replace(/\n\s*/g, '')};`);
  return lines.join('\n') + '\n';
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const text = await render();
  if (process.argv.includes('--check')) {
    if (!fs.existsSync(OUT) || fs.readFileSync(OUT, 'utf8') !== text) {
      console.error('kindsMeta.js 与适配器不一致：请运行 node scripts/gen-kinds-meta.mjs');
      process.exit(1);
    }
    console.log('kindsMeta.js 与适配器一致');
  } else {
    fs.writeFileSync(OUT, text);
    console.log(`已写入 ${path.relative(root, OUT)}（${text.length} 字节）`);
  }
}
