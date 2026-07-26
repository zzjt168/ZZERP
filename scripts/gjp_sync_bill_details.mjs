/**
 * 从已打开的管家婆会话拉单据详情 → 灌入泽众。
 * 用法（Playwright MCP / node 内嵌调用思路相同）：
 * 优先：本地已有 gjp_bill_id 但无明细的单据。
 */
export const KIND_MAP = {
  po: { report: "Bill.BuyOrderPC", detail: "/apc/bill/buyorder/detail" },
  inbound: { report: "Bill.BuyBillPC", detail: "/apc/bill/buybill/detail" },
  so: { report: "Bill.SaleOrderPC", detail: "/apc/bill/saleorder/detail" },
  outbound: { report: "Bill.SaleBillPC", detail: "/apc/bill/salebill/detail" },
  // 待 gjp_probe_reports 钉死后改 verified 值
  sales_return: { report: "Bill.SaleReturnBillPC", detail: "/apc/bill/salereturnbill/detail" },
  purchase_return: { report: "Bill.BuyReturnBillPC", detail: "/apc/bill/buyreturnbill/detail" },
  receipt: { report: "Bill.ReceiveBillPC", detail: "/apc/bill/receivebill/detail" },
  payment: { report: "Bill.PayBillPC", detail: "/apc/bill/paybill/detail" },
};

export const LIST_BODY = {
  billdate_f: "1970-01-01",
  billdate_t: "2035-01-01",
  sdate_f: "1970-01-01",
  sdate_t: "2035-01-01",
  udate_f: "1970-01-01",
  udate_t: "2035-01-01",
  cdate_f: "1970-01-01",
  cdate_t: "2035-01-01",
  mshopid: "",
  deptid: "",
  supid: "",
  custid: "",
  storeid: "",
  goodsid: "",
  empid: "",
  detailremarks: "",
  billremarks: "",
  toAudit: "",
  filter: "",
};
