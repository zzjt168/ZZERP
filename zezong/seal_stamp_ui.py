"""销售部 · 合同盖章小工具（多公司电子章 + PDF/图片）。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .seal_stamp import (
    PRESETS,
    ensure_seal_png,
    hub_seal_dir,
    list_seals,
    output_dir,
    resolve_seal_path,
    stamp_image_file,
    stamp_pdf_file,
)


class SealStampPage(QWidget):
    """集团多主体电子章：销售选章 → 盖 PDF/客户图。"""

    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.src_path: Path | None = None
        self._seals: list[dict[str, Any]] = []

        root = QVBoxLayout(self)

        title = QLabel("合同盖章 · 集团电子章")
        title.setFont(QFont("PingFang SC", 20, QFont.Weight.Bold))
        root.addWidget(title)

        tip = QLabel(
            "销售盖合同：先选本公司章，再选 PDF 或客户图片；盖完只存资料库，不放桌面。\n"
            "章库：_系统/印章/集团印章 · 已盖章：_系统/印章/已盖章\n"
            "襄阳泽连 / 泽众芯诚 / 海南润邦 / 苏州爱习 / 湖北枣能行政章 已入库。\n"
            "手机（华为鸿蒙试装）：装「泽众盖章」App，Mac 开盖章服务并用数据线连接即可。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #1F2937; margin-bottom: 8px;")
        root.addWidget(tip)

        pick = QHBoxLayout()
        pick.addWidget(QLabel("盖哪枚章"))
        self.seal_combo = QComboBox()
        self.seal_combo.setMinimumWidth(320)
        self.seal_combo.currentIndexChanged.connect(self.reload_seal_preview)
        pick.addWidget(self.seal_combo, stretch=1)
        root.addLayout(pick)

        seal_row = QHBoxLayout()
        self.seal_lbl = QLabel()
        self.seal_lbl.setFixedSize(110, 110)
        self.seal_lbl.setStyleSheet("border: 1px solid #E5E7EB; background: #FFF;")
        self.seal_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        seal_row.addWidget(self.seal_lbl)

        seal_info = QVBoxLayout()
        self.seal_path_lbl = QLabel("")
        self.seal_path_lbl.setWordWrap(True)
        self.seal_path_lbl.setStyleSheet("color: #374151; font-size: 12px;")
        seal_info.addWidget(self.seal_path_lbl)
        btn_seal = QPushButton("追加新章图片…")
        btn_seal.clicked.connect(self.import_seal)
        btn_open_seal = QPushButton("打开印章文件夹")
        btn_open_seal.clicked.connect(self.open_seal_folder)
        btn_open_out = QPushButton("打开已盖章文件夹")
        btn_open_out.clicked.connect(self.open_output_folder)
        btn_refresh = QPushButton("刷新章库")
        btn_refresh.clicked.connect(self.reload_seal_list)
        row_s = QHBoxLayout()
        row_s.addWidget(btn_seal)
        row_s.addWidget(btn_open_seal)
        row_s.addWidget(btn_open_out)
        row_s.addWidget(btn_refresh)
        row_s.addStretch(1)
        seal_info.addLayout(row_s)
        seal_row.addLayout(seal_info, stretch=1)
        root.addLayout(seal_row)

        file_row = QHBoxLayout()
        self.file_lbl = QLabel("还没选文件")
        self.file_lbl.setStyleSheet("color: #1F2937;")
        btn_pdf = QPushButton("选 PDF 合同")
        btn_pdf.setMinimumHeight(40)
        btn_pdf.clicked.connect(lambda: self.pick_file("pdf"))
        btn_img = QPushButton("选客户图片")
        btn_img.setMinimumHeight(40)
        btn_img.clicked.connect(lambda: self.pick_file("image"))
        file_row.addWidget(btn_pdf)
        file_row.addWidget(btn_img)
        file_row.addWidget(self.file_lbl, stretch=1)
        root.addLayout(file_row)

        opt = QHBoxLayout()
        opt.addWidget(QLabel("盖章位置"))
        self.preset = QComboBox()
        self.preset.addItems(list(PRESETS.keys()))
        self.preset.setCurrentText("右下签名处")
        opt.addWidget(self.preset)

        opt.addWidget(QLabel("PDF 盖哪页"))
        self.pages = QComboBox()
        self.pages.addItems(["最后一页", "全部页", "第1页"])
        opt.addWidget(self.pages)

        opt.addWidget(QLabel("图片增强"))
        self.enhance = QComboBox()
        self.enhance.addItems(["扫描清晰", "黑白清晰", "不增强"])
        opt.addWidget(self.enhance)
        opt.addStretch(1)
        root.addLayout(opt)

        fine = QHBoxLayout()
        self.scale_s = self._slider("章大小", 8, 40, 18)
        self.opacity_s = self._slider("透明度", 40, 100, 90)
        self.rot_s = self._slider("旋转°", -30, 30, -10)
        for w in (self.scale_s[0], self.opacity_s[0], self.rot_s[0]):
            fine.addWidget(w)
        root.addLayout(fine)

        go = QPushButton("一键盖章 → 存入资料库")
        go.setMinimumHeight(48)
        go.setStyleSheet(
            "QPushButton { background: #B91C1C; color: white; font-size: 15px; "
            "font-weight: 600; border-radius: 8px; padding: 8px 16px; }"
            "QPushButton:hover { background: #991B1B; }"
        )
        go.clicked.connect(self.do_stamp)
        root.addWidget(go)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: #065F46;")
        root.addWidget(self.status)
        root.addStretch(1)

        self.reload_seal_list()

    def _slider(self, name: str, lo: int, hi: int, val: int) -> tuple[QWidget, QSlider]:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 8, 0)
        lab = QLabel(f"{name}: {val}")
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.valueChanged.connect(lambda v, l=lab, n=name: l.setText(f"{n}: {v}"))
        lay.addWidget(lab)
        lay.addWidget(s)
        return box, s

    def reload_seal_list(self) -> None:
        ensure_seal_png(self.cfg)
        self._seals = list_seals(self.cfg)
        cur = self.seal_combo.currentData()
        self.seal_combo.blockSignals(True)
        self.seal_combo.clear()
        for s in self._seals:
            label = f"{s.get('short') or s.get('name')} · {s.get('kind') or '章'}"
            self.seal_combo.addItem(label, s.get("id"))
        self.seal_combo.blockSignals(False)
        if cur:
            idx = self.seal_combo.findData(cur)
            if idx >= 0:
                self.seal_combo.setCurrentIndex(idx)
        self.reload_seal_preview()

    def _current_seal_path(self) -> Path:
        sid = self.seal_combo.currentData()
        return resolve_seal_path(self.cfg, str(sid) if sid else None)

    def reload_seal_preview(self) -> None:
        path = self._current_seal_path()
        sid = self.seal_combo.currentData()
        meta = next((s for s in self._seals if s.get("id") == sid), {})
        name = meta.get("name") or path.name
        code = meta.get("code") or ""
        self.seal_path_lbl.setText(
            f"当前章：{name}\n"
            + (f"编号：{code}\n" if code else "")
            + f"文件：{path.name}"
        )
        pix = QPixmap(str(path))
        if not pix.isNull():
            self.seal_lbl.setPixmap(
                pix.scaled(
                    104,
                    104,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def import_seal(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "追加新章图片",
            str(Path.home()),
            "图片 (*.png *.jpg *.jpeg *.webp)",
        )
        if not path:
            return
        dest_dir = hub_seal_dir(self.cfg) / "集团印章"
        dest_dir.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image

            im = Image.open(path).convert("RGBA")
            # 去白底
            px = im.load()
            for y in range(im.height):
                for x in range(im.width):
                    r, g, b, a = px[x, y]
                    if r > 235 and g > 235 and b > 235:
                        px[x, y] = (r, g, b, 0)
            name = Path(path).stem
            dest = dest_dir / f"{name}.png"
            im.save(dest, "PNG")
            # 追加名录
            import json

            from .seal_stamp import load_seals_registry, seals_registry_path

            reg = load_seals_registry(self.cfg)
            seals = list(reg.get("seals") or [])
            seals.append(
                {
                    "id": name,
                    "name": name,
                    "short": name[:16],
                    "kind": "公章",
                    "file": f"集团印章/{dest.name}",
                    "path": str(dest),
                }
            )
            reg["seals"] = seals
            seals_registry_path(self.cfg).write_text(
                json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            self.reload_seal_list()
            QMessageBox.information(self, "已追加", f"新章已入库：\n{dest}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "追加失败", str(e))

    def open_seal_folder(self) -> None:
        import subprocess

        subprocess.run(["open", str(hub_seal_dir(self.cfg) / "集团印章")], check=False)

    def open_output_folder(self) -> None:
        import subprocess

        d = output_dir(self.cfg)
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["open", str(d)], check=False)

    def pick_file(self, kind: str) -> None:
        if kind == "pdf":
            path, _ = QFileDialog.getOpenFileName(
                self, "选择 PDF 合同", str(Path.home()), "PDF (*.pdf)"
            )
        else:
            path, _ = QFileDialog.getOpenFileName(
                self,
                "选择客户发来的图片",
                str(Path.home()),
                "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)",
            )
        if not path:
            return
        self.src_path = Path(path)
        self.file_lbl.setText(self.src_path.name)

    def _params(self) -> dict[str, float]:
        preset = PRESETS.get(self.preset.currentText(), PRESETS["右下签名处"])
        return {
            "rel_x": float(preset["rel_x"]),
            "rel_y": float(preset["rel_y"]),
            "scale": self.scale_s[1].value() / 100.0,
            "opacity": self.opacity_s[1].value() / 100.0,
            "rotate_deg": float(self.rot_s[1].value()),
        }

    def _pages_arg(self) -> str:
        t = self.pages.currentText()
        if t == "全部页":
            return "all"
        if t == "第1页":
            return "1"
        return "last"

    def _enhance_arg(self) -> str:
        t = self.enhance.currentText()
        if t == "黑白清晰":
            return "bw"
        if t == "不增强":
            return "off"
        return "scan"

    def do_stamp(self) -> None:
        if not self.src_path or not self.src_path.exists():
            QMessageBox.information(self, "提示", "请先选择 PDF 合同或客户图片。")
            return
        seal_path = self._current_seal_path()
        params = self._params()
        try:
            suf = self.src_path.suffix.lower()
            if suf == ".pdf":
                out = stamp_pdf_file(
                    self.src_path,
                    self.cfg,
                    pages=self._pages_arg(),
                    seal_path=seal_path,
                    **params,
                )
            else:
                out = stamp_image_file(
                    self.src_path,
                    self.cfg,
                    enhance=self._enhance_arg(),
                    seal_path=seal_path,
                    **params,
                )
            seal_name = self.seal_combo.currentText()
            msg = f"搞定了。已用「{seal_name}」盖章，已存入资料库：\n{out}"
            self.status.setText(msg)
            QMessageBox.information(self, "盖章完成", msg)
            import subprocess

            subprocess.run(["open", "-R", str(out)], check=False)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "盖章失败", str(e))
            self.status.setText(f"失败：{e}")
            self.status.setStyleSheet("color: #B91C1C;")
