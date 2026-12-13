import { defineComponent, h } from 'vue';

/**
 * 开单类单据共用 SaleOrderList / SaleOrderEdit，每种单据套一层具名壳（名字 = keep-alive 缓存名）并写死 kind。
 * 返回路由用的懒加载函数；每个路由记录只调用一次，所以壳组件天然只建一次。
 */
const shell = (file, name, kind) => () =>
  (file === 'list' ? import('./SaleOrderList.vue') : import('./SaleOrderEdit.vue')).then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

export const docListView = (name, kind) => shell('list', name, kind);
export const docEditView = (name, kind) => shell('edit', name, kind);

/** 客户 / 供应商共用 PartnerList */
export const partnerListView = (name, kind) => () =>
  import('./PartnerList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 收款单 / 付款单共用 ReceiptList */
export const cashListView = (name, kind) => () =>
  import('./ReceiptList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 库存业务单据只读列表共用 DocReadList */
export const readListView = (name, kind) => () =>
  import('./DocReadList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 客户对账 / 供应商对账共用 ReconList */
export const reconListView = (name, kind) => () =>
  import('./ReconList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 档案类（仓库 / 结算账户 / 物流商 / 费用科目 / 收入科目 / 业务员）共用 ArchiveList */
export const archiveListView = (name, kind) => () =>
  import('./ArchiveList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 客户分类 / 供应商分类共用 CategoryList */
export const categoryListView = (name, kind) => () =>
  import('./CategoryList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 报表类（销售 / 进货分析、明细、日报、排行、库存汇总、利润）共用 ReportList */
export const reportListView = (name, kind) => () =>
  import('./ReportList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 基础设置 / 单据设置共用 OsSettings（同一份设置树，按页签拆两页） */
export const osSettingsView = (name, kind) => () =>
  import('./OsSettings.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** 调价单 / 成本调整单共用 AdjustList */
export const adjustListView = (name, kind) => () =>
  import('./AdjustList.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { kind }) }),
  }));

/** AI 智管 / 信息类看板共用 SmartBoard */
export const smartBoardView = (name, board) => () =>
  import('./SmartBoard.vue').then((m) => ({
    default: defineComponent({ name, render: () => h(m.default, { board }) }),
  }));
