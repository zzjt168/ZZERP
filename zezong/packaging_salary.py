"""写入包装部 5/6 月工资明细（从企微截图录入），供 absorb 合并。"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

# 标准补贴包（截图中多数小时工行）
PKG = 2000 + 512.25 + 1127.93 + 454.82  # 4095.0


def _full(name: str, cost: float, bonus: float | None = None) -> dict:
    """完整补贴包 + 奖金；用工成本=实发。"""
    b = cost - PKG if bonus is None else bonus
    return {
        "company": "泽众包装",
        "name": name,
        "cost": cost,
        "social": 0.0,
        "absent": 0.0,
        "card": name,
        "hourly": 2000.0,
        "pers": 512.25,
        "co": 1127.93,
        "hf": 454.82,
        "bonus": round(b, 2),
        "payout": cost,
        "tax": 0.0,
    }


def _bare(name: str, cost: float, hourly: float | None = None) -> dict:
    """无补贴包，按成本实发（多为不足整包或仅底薪）。"""
    h = cost if hourly is None else hourly
    return {
        "company": "泽众包装",
        "name": name,
        "cost": cost,
        "social": 0.0,
        "absent": 0.0,
        "card": name,
        "hourly": h,
        "pers": 0.0,
        "co": 0.0,
        "hf": 0.0,
        "bonus": 0.0,
        "payout": cost,
        "tax": 0.0,
    }


# 5月包装部（对照截图；裴志乾/李兰兰已在总表泽众行，此处不重复）
MAY_PACK: list[dict] = [
    _full("冯耀春", 10785, 6690),
    _full("蒋文利", 5342, 1247),
    _bare("余博伟", 1055),
    _full("黄旭东", 4165, 70),
    _bare("饶俊", 458.5),
    _full("罗向立", 4309, 214),
    _full("董随志", 3868, -227),
    _full("王福江", 3460),  # 4095+奖金（负）
    _full("赵海燕", 3905),
    _bare("吉克阿机木", 817.75),
    _full("周开红", 3930.5),
    _full("陈雪连", 3228.5),
    _bare("罗桂风", 1922.75),
    _full("梁团昌", 2561.75),
    _bare("吴娅", 1661.25),
    _bare("罗金", 1661.25),
    _bare("吴胜玩", 1953.5),
]

# 6月包装部（唐冲/玲儿运营已在总表，此处不重复）
JUN_PACK: list[dict] = [
    _full("冯耀春", 12500, 8405),
    _full("蒋文利", 6300, 2205),
    _full("黄旭东", 4323, 228),
    _full("罗向立", 3920),
    _full("董随志", 4286, 191),
    _bare("王福江", 1044),
    _full("周开红", 4832, 737),
    _full("陈雪连", 3794),
    _full("罗桂风", 3611),
    _full("梁团昌", 4116, 21),
    _full("吴胜玩", 4751, 656),
    _full("卢冬情", 3945),
    _full("陆胜优", 3571),
    _full("陈薇", 2944),
    _full("郭明慧", 4128, 33),
    _bare("赵海燕", 153),
    _full("罗玉琪", 2369),
    _full("杨秀雯", 2342),
]


HEADERS = [
    "公司",
    "费用月份",
    "业绩统计人",
    "当月用工成本小计",
    "上缴社保局部分",
    "缺工减项",
    "卡号姓名",
    "小时工基本费用4小时/日",
    "个人社保未代缴部分补贴",
    "公司发放社保补贴",
    "公司发放公积金补贴",
    "奖金",
    "按这行发放自动求和",
    "公司带扣个人个税扣除",
]


def _write_sheet(ws, month: int, rows: list[dict]) -> None:
    ws.append(HEADERS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1B5E6B")
        c.alignment = Alignment(wrap_text=True, horizontal="center")
    for r in rows:
        ws.append(
            [
                r["company"],
                month,
                r["name"],
                r["cost"],
                r["social"],
                r["absent"],
                r["card"],
                r["hourly"],
                r["pers"],
                r["co"],
                r["hf"],
                r["bonus"],
                r["payout"],
                r["tax"],
            ]
        )
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["G"].width = 12


def write_packaging_book(out: Path | None = None) -> Path:
    out = out or Path("/Users/admin/ai-hq/泽众人效管理系统/薪资/包装部_2026-05_2026-06.xlsx")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws5 = wb.active
    ws5.title = "26.05"
    _write_sheet(ws5, 5, MAY_PACK)
    ws6 = wb.create_sheet("26.06")
    _write_sheet(ws6, 6, JUN_PACK)
    # 校验：整包行 cost == payout == 4095+bonus
    for label, rows in (("5月", MAY_PACK), ("6月", JUN_PACK)):
        for r in rows:
            if r["pers"] > 0:
                expect = round(PKG + r["bonus"], 2)
                assert abs(r["cost"] - expect) < 0.02, (label, r["name"], r["cost"], expect)
                assert abs(r["payout"] - r["cost"]) < 0.02
    wb.save(out)
    return out


if __name__ == "__main__":
    p = write_packaging_book()
    print("wrote", p)
    print("may", len(MAY_PACK), "jun", len(JUN_PACK))
    print("may cost", sum(r["cost"] for r in MAY_PACK))
    print("jun cost", sum(r["cost"] for r in JUN_PACK))
