class CashRiskPage(QWidget):
    """资金风控 · 六公司现金/承兑/应收/应付（财务维护，审计可看）。"""

    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self._editable = True
        root = QVBoxLayout(self)
        title = QLabel("资金风控 · 六公司资金台账")
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        title.setStyleSheet("color:#111827;")
        root.addWidget(title)
        tip = QLabel(
            "财务部维护「截至此刻」各公司：现金、承兑、应收账款、应付账款。\n"
            "公司：润邦 · 泽众 · 泽连 · 港源绣花 · 东莞泽众 · 爱习。"
            "委外审计/总办可随时查看；发薪缺口按现金合计测算（承兑另列，不直接当现金）。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#1F2937; font-size:13px;")
        root.addWidget(tip)

        kpi = QHBoxLayout()
        self.k_light = self._kpi("健康灯", "—")
        self.k_liquid = self._kpi("现金合计", "—")
        self.k_acc = self._kpi("承兑合计", "—")
        self.k_ar = self._kpi("应收合计", "—")
        self.k_ap = self._kpi("应付合计", "—")
        self.k_gap = self._kpi("发薪缺口", "—")
        for w in (self.k_light, self.k_liquid, self.k_acc, self.k_ar, self.k_ap, self.k_gap):
            kpi.addWidget(w)
        root.addLayout(kpi)

        asof_row = QHBoxLayout()
        asof_lbl = QLabel("统计截止日")
        asof_lbl.setStyleSheet("color:#111827; font-weight:600;")
        asof_row.addWidget(asof_lbl)
        from PyQt6.QtWidgets import QLineEdit

        self.as_of = QLineEdit()
        self.as_of.setMaximumWidth(140)
        self.as_of.setStyleSheet("color:#111827;")
        asof_row.addWidget(self.as_of)
        asof_row.addStretch(1)
        root.addLayout(asof_row)

        head = QLabel("各公司账户（单位：元）—— 点格子改数，改完点保存")
        head.setStyleSheet("color:#111827; font-weight:700; margin-top:6px;")
        root.addWidget(head)

        self.co_table = QTableWidget(0, 6)
        self.co_table.setHorizontalHeaderLabels(
            ["公司", "全称", "现金", "承兑", "应收账款", "应付账款"]
        )
        self.co_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.co_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in range(2, 6):
            self.co_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)
        self.co_table.setMinimumHeight(220)
        self.co_table.setStyleSheet(
            "QTableWidget { color:#111827; gridline-color:#D1D5DB; }"
            "QHeaderView::section { color:#111827; font-weight:700; background:#F3F4F6; }"
        )
        root.addWidget(self.co_table)

        extra = QHBoxLayout()
        left = QVBoxLayout()
        right = QVBoxLayout()
        self.fields: dict[str, Any] = {}
        specs = [
            ("cash_on_hand", "集团备用金（另计）", True),
            ("payroll_reserve", "已预留发薪资金", True),
            ("social_due", "社保等刚性待付", True),
            ("expected_inflow_7d", "未来7天预计回款", True),
            ("expected_outflow_7d", "未来7天预计支出", True),
        ]
        for i, (key, label, _is_num) in enumerate(specs):
            row = QHBoxLayout()
            lab = QLabel(label)
            lab.setStyleSheet("color:#111827;")
            row.addWidget(lab)
            from PyQt6.QtWidgets import QDoubleSpinBox

            w = QDoubleSpinBox()
            w.setRange(-1_000_000_000, 1_000_000_000)
            w.setDecimals(2)
            w.setSingleStep(1000)
            w.setMaximumWidth(180)
            w.setStyleSheet("color:#111827;")
            row.addWidget(w)
            row.addStretch(1)
            self.fields[key] = w
            (left if i < 3 else right).addLayout(row)
        extra.addLayout(left)
        extra.addLayout(right)
        root.addLayout(extra)

        note_lbl = QLabel("备注")
        note_lbl.setStyleSheet("color:#111827; font-weight:600;")
        root.addWidget(note_lbl)
        self.notes = QTextEdit()
        self.notes.setMaximumHeight(60)
        self.notes.setStyleSheet("color:#111827;")
        root.addWidget(self.notes)

        bar = QHBoxLayout()
        self.save_btn = QPushButton("保存六公司台账")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.setStyleSheet(
            "QPushButton { background:#1D4ED8; color:white; font-weight:600; border-radius:8px; }"
        )
        self.save_btn.clicked.connect(self.save_metrics)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)
        open_dir = QPushButton("打开财务台账文件夹")
        open_dir.clicked.connect(self.open_finance_dir)
        abs_g = QPushButton("吸收管家婆导出")
        abs_g.clicked.connect(self.absorb_graspishop)
        bar.addWidget(self.save_btn)
        bar.addWidget(refresh)
        bar.addWidget(open_dir)
        bar.addWidget(abs_g)
        bar.addStretch(1)
        root.addLayout(bar)

        self.edit_hint = QLabel("")
        self.edit_hint.setStyleSheet("color:#B45309; font-weight:600;")
        root.addWidget(self.edit_hint)

        self.body = QTextEdit()
        self.body.setReadOnly(True)
        self.body.setStyleSheet("color:#111827;")
        root.addWidget(self.body, stretch=1)
        self.reload()

    def _kpi(self, title: str, value: str) -> QWidget:
        box = QWidget()
        box.setStyleSheet("background:#F8FAFC; border:1px solid #E5E7EB; border-radius:8px;")
        lay = QVBoxLayout(box)
        t = QLabel(title)
        t.setStyleSheet("color:#1F2937; font-size:12px; font-weight:600;")
        v = QLabel(value)
        v.setObjectName("kpi_val")
        v.setStyleSheet("color:#111827;")
        v.setFont(QFont("PingFang SC", 14, QFont.Weight.DemiBold))
        lay.addWidget(t)
        lay.addWidget(v)
        return box

    def _set_kpi(self, box: QWidget, text: str) -> None:
        lab = box.findChild(QLabel, "kpi_val")
        if lab:
            lab.setText(text)

    def open_finance_dir(self) -> None:
        import subprocess

        from .cashflow import finance_dir

        subprocess.run(["open", str(finance_dir(self.cfg))], check=False)

    def absorb_graspishop(self) -> None:
        from .graspishop_bridge import absorb_graspishop_exports, api_status, export_dir

        try:
            snap = absorb_graspishop_exports(self.cfg)
            QMessageBox.information(
                self,
                "管家婆已吸收",
                f"{api_status(self.cfg)}\n\n"
                f"文件：{len(snap.get('files') or [])} 个\n"
                f"库存行：{snap.get('counts', {}).get('inventory', 0)}\n"
                f"回填现金流：{snap.get('cash_patch') or '无（请导出余额/应收应付）'}\n\n"
                f"导出目录：\n{export_dir(self.cfg)}\n\n"
                "提示：六公司分列请财务在本页表格核对后保存。",
            )
            self.reload()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "吸收失败", str(e))

    def _collect(self) -> dict[str, Any]:
        from PyQt6.QtWidgets import QDoubleSpinBox

        from .cashflow import empty_company_row

        companies = []
        for r in range(self.co_table.rowCount()):
            id_item = self.co_table.item(r, 0)
            cid = (id_item.text() if id_item else "").strip()
            if not cid:
                continue
            row = empty_company_row(cid)
            full_item = self.co_table.item(r, 1)
            if full_item and full_item.text().strip():
                row["full"] = full_item.text().strip()
            for col, key in enumerate(("cash", "acceptance", "receivables", "payables"), start=2):
                it = self.co_table.item(r, col)
                try:
                    row[key] = float((it.text() if it else "0").replace(",", "") or 0)
                except ValueError:
                    row[key] = 0.0
            companies.append(row)

        data: dict[str, Any] = {"companies": companies, "as_of": self.as_of.text().strip()}
        for k, w in self.fields.items():
            if isinstance(w, QDoubleSpinBox):
                data[k] = float(w.value())
        data["notes"] = self.notes.toPlainText().strip()
        return data

    def save_metrics(self) -> None:
        from .access import session_from_cfg
        from .cashflow import can_edit_cashflow, save_cashflow

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        if not can_edit_cashflow(user):
            QMessageBox.warning(self, "只读", "当前账号为查看权限。请财务同事维护数字后保存。")
            return
        path = save_cashflow(self._collect(), self.cfg, user=user)
        QMessageBox.information(self, "已保存", f"六公司资金台账已写入：\n{path}")
        self.reload()

    def reload(self) -> None:
        from PyQt6.QtWidgets import QDoubleSpinBox

        from .access import session_from_cfg
        from .cashflow import analyze_cashflow, can_edit_cashflow, load_cashflow
        from .decision_engine import build_command_brief

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        self._editable = can_edit_cashflow(user)
        self.save_btn.setEnabled(self._editable)
        self.co_table.setEditTriggers(
            QAbstractItemView.EditTrigger.AllEditTriggers
            if self._editable
            else QAbstractItemView.EditTrigger.NoEditTriggers
        )
        for w in self.fields.values():
            w.setReadOnly(not self._editable)
        self.as_of.setReadOnly(not self._editable)
        self.notes.setReadOnly(not self._editable)
        self.edit_hint.setText(
            "" if self._editable else "你当前是查看模式（委外审计/非财务岗）。数字由财务部维护。"
        )

        m = load_cashflow(self.cfg)
        self.as_of.setText(str(m.get("as_of") or ""))
        companies = m.get("companies") or []
        self.co_table.setRowCount(len(companies))
        for i, co in enumerate(companies):
            vals = [
                co.get("id") or "",
                co.get("full") or co.get("name") or "",
                f"{float(co.get('cash') or 0):,.2f}",
                f"{float(co.get('acceptance') or 0):,.2f}",
                f"{float(co.get('receivables') or 0):,.2f}",
                f"{float(co.get('payables') or 0):,.2f}",
            ]
            for c, t in enumerate(vals):
                item = QTableWidgetItem(t)
                if c == 0:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.co_table.setItem(i, c, item)

        for k, w in self.fields.items():
            if isinstance(w, QDoubleSpinBox):
                w.setValue(float(m.get(k) or 0))
        self.notes.setPlainText(str(m.get("notes") or ""))

        brief = build_command_brief(self.cfg)
        wage = float(brief.get("wage_suggest_total") or 0)
        pay_date = str(brief.get("pay_date") or "")
        a = analyze_cashflow(m, wage_suggest=wage, pay_date=pay_date)

        self._set_kpi(self.k_light, a["light_zh"])
        self._set_kpi(self.k_liquid, f"{a['liquid']:,.0f}")
        self._set_kpi(self.k_acc, f"{a.get('acceptance_total') or 0:,.0f}")
        self._set_kpi(self.k_ar, f"{a.get('receivables') or 0:,.0f}")
        self._set_kpi(self.k_ap, f"{a.get('payables') or 0:,.0f}")
        gap = a["payroll_gap"]
        self._set_kpi(self.k_gap, f"{gap:,.0f}" if gap > 0 else "充足")

        lines = [
            f"统计截止：{a.get('as_of')} · 建议发薪日：{pay_date}",
            f"建议发薪合计：{wage:,.2f} 元 · 发薪所需（含社保）：{a['payroll_need']:,.2f} 元",
            f"现金合计：{a['liquid']:,.2f} · 承兑合计：{a.get('acceptance_total') or 0:,.2f} · 营运资金：{a['working_capital']:,.2f}",
            "",
            "分公司一览：",
        ]
        for co in a.get("companies") or companies:
            lines.append(
                f"· {co.get('id')}（{co.get('full') or ''}）"
                f"  现金 {float(co.get('cash') or 0):,.0f}"
                f" / 承兑 {float(co.get('acceptance') or 0):,.0f}"
                f" / 应收 {float(co.get('receivables') or 0):,.0f}"
                f" / 应付 {float(co.get('payables') or 0):,.0f}"
            )
        lines += ["", "建议：", *[f"· {x}" for x in a["advice"]], "", "资金相关决策："]
        for d in brief.get("decisions") or []:
            if d.get("module_id") in {"cash", "payroll"}:
                lines.append(
                    f"[{SEVERITY_ZH.get(d.get('severity'), d.get('severity'))}] {d.get('title')}\n"
                    f"  原因：{d.get('reason')}\n"
                    f"  动作：{d.get('action')} · {d.get('owner')}"
                )
        upd = m.get("updated_at") or ""
        by = m.get("updated_by") or ""
        if upd:
            lines += ["", f"上次更新：{upd}" + (f" · {by}" if by else "")]
        self.body.setPlainText("\n".join(lines))
