from __future__ import annotations

import re
from typing import Any

from .local_llm_client import LocalLlmClient, extract_json_block

SYSTEM = """你是公司管理助理，从微信群工作汇报中提取结构化数据。
只输出 JSON 数组，不要解释。每项字段：
person_name(姓名), work_content(工作内容摘要), hours(工时数字), output_count(产出项数数字), quality_hint(0到1质量估计), raw_excerpt(原文摘录)
规则：
- hours 无法判断时估 8
- output_count 按完成事项条数估算，至少 1
- quality_hint：清晰可验证偏高，含糊敷衍偏低
- 同一人多条合并为一条
"""


def heuristic_parse(text: str) -> list[dict[str, Any]]:
    """oMLX 不可用时的兜底解析：按行抓「姓名：内容」。"""
    rows: dict[str, dict[str, Any]] = {}
    line_re = re.compile(
        r"^\s*(?:【)?([\u4e00-\u9fffA-Za-z]{2,8})(?:】)?\s*[:：\-—]\s*(.+)$"
    )
    for raw in text.splitlines():
        m = line_re.match(raw.strip())
        if not m:
            continue
        name, content = m.group(1), m.group(2).strip()
        if name in {"日报", "周报", "汇报", "今天", "群公告"}:
            continue
        hours = 8.0
        hm = re.search(r"(\d+(?:\.\d+)?)\s*小时", content)
        if hm:
            hours = float(hm.group(1))
        parts = re.split(r"[;；。]|[0-9]+[\.、]", content)
        outputs = max(1, len([p for p in parts if len(p.strip()) >= 4]))
        quality = 0.75
        if any(k in content for k in ("大概", "随便", "摸鱼", "没事做", "无进展")):
            quality = 0.35
        if any(k in content for k in ("完成", "交付", "上线", "客户", "订单")):
            quality = min(1.0, quality + 0.15)
        if name not in rows:
            rows[name] = {
                "person_name": name,
                "work_content": content,
                "hours": hours,
                "output_count": float(outputs),
                "quality_hint": quality,
                "raw_excerpt": raw.strip(),
            }
        else:
            rows[name]["work_content"] += "；" + content
            rows[name]["hours"] = max(rows[name]["hours"], hours)
            rows[name]["output_count"] += float(outputs)
            rows[name]["quality_hint"] = (rows[name]["quality_hint"] + quality) / 2
            rows[name]["raw_excerpt"] += " | " + raw.strip()
    return list(rows.values())


class ReportAnalyzer:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.client = LocalLlmClient(cfg)

    def analyze(self, text: str) -> tuple[list[dict[str, Any]], str]:
        text = text.strip()
        if not text:
            return [], "空文本"
        ok, msg = self.client.healthy()
        if not ok:
            rows = heuristic_parse(text)
            return rows, f"本地 LLM 不可用（{msg}），已用本地规则兜底解析 {len(rows)} 人"
        try:
            raw = self.client.chat(
                SYSTEM,
                f"请提取以下群聊/汇报：\n\n{text[:12000]}",
            )
            data = extract_json_block(raw)
            if isinstance(data, dict) and "items" in data:
                data = data["items"]
            if not isinstance(data, list):
                raise ValueError("JSON 不是数组")
            rows: list[dict[str, Any]] = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("person_name") or "").strip()
                if not name:
                    continue
                rows.append(
                    {
                        "person_name": name,
                        "work_content": str(item.get("work_content") or "").strip(),
                        "hours": float(item.get("hours") or 8),
                        "output_count": float(item.get("output_count") or 1),
                        "quality_hint": float(item.get("quality_hint") or 0.7),
                        "raw_excerpt": str(item.get("raw_excerpt") or "")[:500],
                    }
                )
            if not rows:
                rows = heuristic_parse(text)
                return rows, "模型未抽出有效人员，已用规则兜底"
            return rows, f"oMLX 解析成功 · {len(rows)} 人"
        except Exception as e:  # noqa: BLE001
            rows = heuristic_parse(text)
            return rows, f"oMLX 解析失败（{e}），已用规则兜底 · {len(rows)} 人"
