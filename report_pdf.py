# -*- coding: utf-8 -*-
"""
PDF 风险报告生成器 v2 — Wall Street Edition
reportlab 原生矢量图表（条形/环形/直方/CDF 曲线）+ 机构级版式。

设计体系与 web 端 erm-design-tokens 同源：
  藏青 #0B1F3A · 金 #C4A35A · 象牙 #FBFAF7 · 等级色（CVD 安全）
页面装置：页眉（密级 + 企业）、页脚（金线 + 页码）；封面机构版式。
"""

import os
from datetime import datetime
from typing import Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image,
)
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from report_base import BaseReportGenerator
from risk_engine import AssessmentResult  # noqa: F401

# ── 字体注册：常规 + 粗体成对（错位根因：此前常规/粗体共用同一文件） ──
_FONT_NAME = "Helvetica"
_FONT_NAME_BOLD = "Helvetica-Bold"
_FONT_READY = False

_FONT_PAIRS = [
    # (regular, bold) —— Windows
    (("C:\\Windows\\Fonts\\msyh.ttc", 0), ("C:\\Windows\\Fonts\\msyhbd.ttc", 0),
     "MSYH", "MSYHB"),
    (("C:\\Windows\\Fonts\\simsun.ttc", 0), ("C:\\Windows\\Fonts\\simsun.ttc", 0),
     "SimSun", "SimSunB"),
    (("C:\\Windows\\Fonts\\simhei.ttf", 0), ("C:\\Windows\\Fonts\\simhei.ttf", 0),
     "SimHei", "SimHeiB"),
    # Linux 生产服务器
    (("/usr/share/fonts/truetype/simhei.ttf", 0), ("/usr/share/fonts/truetype/simhei.ttf", 0),
     "SimHei", "SimHeiB"),
    (("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
     ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0), "WQY", "WQYB"),
    (("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
     ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0), "NotoCJK", "NotoCJK B"),
]


def _try_register_font(name: str, path: str, index: int = 0) -> bool:
    try:
        pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index))
        return True
    except Exception:
        return False


def _setup_fonts() -> None:
    global _FONT_NAME, _FONT_NAME_BOLD, _FONT_READY
    env_font = (os.environ.get("ERM_PDF_FONT") or "").strip()
    if env_font and os.path.exists(env_font):
        name = os.path.splitext(os.path.basename(env_font))[0] or "ERMFont"
        if _try_register_font(name, env_font, 0):
            _FONT_NAME = _FONT_NAME_BOLD = name
            _FONT_READY = True
            return
    for (r_path, r_idx), (b_path, b_idx), r_name, b_name in _FONT_PAIRS:
        if os.path.exists(r_path) and _try_register_font(r_name, r_path, r_idx):
            _FONT_NAME = r_name
            if os.path.exists(b_path) and _try_register_font(b_name, b_path, b_idx):
                _FONT_NAME_BOLD = b_name
            else:
                _FONT_NAME_BOLD = r_name
            _FONT_READY = True
            return


_setup_fonts()


def _x(v) -> str:
    """reportlab Paragraph 是 XML 迷你语言——用户文本必须转义后传入。"""
    from xml.sax.saxutils import escape
    return escape(str(v if v is not None else ""))


# ── 设计体系（与 erm-design-tokens.css 同源） ──
INK = HexColor("#0B1F3A")        # 藏青
INK_SOFT = HexColor("#1E3A5F")
GOLD = HexColor("#C4A35A")       # 金
GOLD_SOFT = HexColor("#E5D5B0")
IVORY = HexColor("#FBFAF7")
SLATE = HexColor("#475569")
SLATE_LIGHT = HexColor("#94A3B8")
LINE = HexColor("#D8DEE7")
RED = HexColor("#B42318")
ORANGE = HexColor("#C7661F")
AMBER = HexColor("#D4A72C")
GREEN = HexColor("#2E7D32")
GRAY = HexColor("#808080")

_LEVEL_COLOR = {
    "低风险": GREEN,
    "中等风险": AMBER,
    "高风险": ORANGE,
    "极高风险": RED,
}

PAGE_W, PAGE_H = A4
M_LEFT = M_RIGHT = 20 * mm
M_TOP = 26 * mm
M_BOTTOM = 22 * mm
CONTENT_W = PAGE_W - M_LEFT - M_RIGHT  # ≈ 170mm


class PDFReportGenerator(BaseReportGenerator):
    """PDF 格式风险评估报告生成器 — Wall Street Edition"""

    # 兼容旧引用
    PRIMARY = INK
    SECONDARY = INK_SOFT
    RED = RED
    ORANGE = ORANGE
    YELLOW = AMBER
    GREEN = GREEN
    GRAY = GRAY
    LIGHT_GRAY = HexColor("#F2F4F7")

    # ---------- 样式 ----------
    def _style(self):
        styles = ParagraphStyle  # noqa: F841 (占位说明)
        s = {}
        s["CoverEyebrow"] = ParagraphStyle(
            "CoverEyebrow", fontName=_FONT_NAME_BOLD, fontSize=10,
            textColor=GOLD, alignment=TA_LEFT, leading=14,
        )
        s["CoverTitle"] = ParagraphStyle(
            "CoverTitle", fontName=_FONT_NAME_BOLD, fontSize=30,
            textColor=white, alignment=TA_LEFT, leading=40,
        )
        s["CoverCompany"] = ParagraphStyle(
            "CoverCompany", fontName=_FONT_NAME_BOLD, fontSize=17,
            textColor=GOLD_SOFT, alignment=TA_LEFT, leading=24,
        )
        s["CoverMeta"] = ParagraphStyle(
            "CoverMeta", fontName=_FONT_NAME, fontSize=10.5,
            textColor=HexColor("#C9D3E0"), alignment=TA_LEFT, leading=17,
        )
        s["H1"] = ParagraphStyle(
            "H1", fontName=_FONT_NAME_BOLD, fontSize=15,
            textColor=INK, leading=20, spaceBefore=0, spaceAfter=0,
        )
        s["H1En"] = ParagraphStyle(
            "H1En", fontName=_FONT_NAME, fontSize=8.5,
            textColor=SLATE_LIGHT, leading=11,
        )
        s["Body"] = ParagraphStyle(
            "Body", fontName=_FONT_NAME, fontSize=9.8,
            leading=15.5, alignment=TA_LEFT, textColor=HexColor("#1F2937"),
            spaceAfter=5,
        )
        s["BodySmall"] = ParagraphStyle(
            "BodySmall", fontName=_FONT_NAME, fontSize=8.5,
            leading=13, textColor=SLATE, spaceAfter=4,
        )
        s["ChartNote"] = ParagraphStyle(
            "ChartNote", fontName=_FONT_NAME, fontSize=8.8,
            leading=14, textColor=SLATE, spaceBefore=4, spaceAfter=10,
        )
        s["TableCell"] = ParagraphStyle(
            "TableCell", fontName=_FONT_NAME, fontSize=8.8, leading=12.5,
            textColor=HexColor("#1F2937"),
        )
        s["TableCellB"] = ParagraphStyle(
            "TableCellB", fontName=_FONT_NAME_BOLD, fontSize=8.8, leading=12.5,
            textColor=INK,
        )
        s["TableHeader"] = ParagraphStyle(
            "TableHeader", fontName=_FONT_NAME_BOLD, fontSize=8.8,
            textColor=white, leading=12.5,
        )
        s["KpiNum"] = ParagraphStyle(
            "KpiNum", fontName=_FONT_NAME_BOLD, fontSize=14.5,
            textColor=INK, alignment=TA_CENTER, leading=18,
        )
        s["KpiLabel"] = ParagraphStyle(
            "KpiLabel", fontName=_FONT_NAME, fontSize=7.2,
            textColor=SLATE_LIGHT, alignment=TA_CENTER, leading=9.5,
        )
        return s

    # ---------- 页面装置 ----------
    def _page_furniture(self, canv: pdfcanvas.Canvas, doc):
        canv.saveState()
        # 页眉
        canv.setStrokeColor(INK)
        canv.setLineWidth(0.8)
        canv.line(M_LEFT, PAGE_H - 14 * mm, PAGE_W - M_RIGHT, PAGE_H - 14 * mm)
        canv.setFillColor(GOLD)
        canv.rect(M_LEFT, PAGE_H - 14.4 * mm, 24 * mm, 0.9 * mm, stroke=0, fill=1)
        canv.setFillColor(SLATE)
        canv.setFont(_FONT_NAME, 7.5)
        canv.drawString(M_LEFT, PAGE_H - 12.2 * mm, "企业风险评估报告 · 机密 CONFIDENTIAL")
        canv.drawRightString(PAGE_W - M_RIGHT, PAGE_H - 12.2 * mm,
                             _x(self.result.company_name))
        # 页脚
        canv.setStrokeColor(GOLD)
        canv.setLineWidth(0.7)
        canv.line(M_LEFT, 15 * mm, PAGE_W - M_RIGHT, 15 * mm)
        canv.setFillColor(SLATE)
        canv.setFont(_FONT_NAME, 7.5)
        canv.drawString(M_LEFT, 11 * mm, "CIRI · SENTINEL  Enterprise Risk AI")
        canv.drawRightString(PAGE_W - M_RIGHT, 11 * mm,
                             f"第 {canv.getPageNumber()} 页")
        canv.restoreState()

    def _cover_furniture(self, canv: pdfcanvas.Canvas, doc):
        """封面：顶部藏青色块 + 金线（全宽出血）。"""
        canv.saveState()
        band_h = 118 * mm
        canv.setFillColor(INK)
        canv.rect(0, PAGE_H - band_h, PAGE_W, band_h, stroke=0, fill=1)
        canv.setFillColor(GOLD)
        canv.rect(0, PAGE_H - band_h, PAGE_W, 1.6 * mm, stroke=0, fill=1)
        canv.setFont(_FONT_NAME, 8)
        canv.setFillColor(GOLD_SOFT)
        canv.drawString(M_LEFT, PAGE_H - 16 * mm,
                        "CIRI · SENTINEL   |   ENTERPRISE RISK AI   |   风险管理研究院")
        canv.drawRightString(PAGE_W - M_RIGHT, PAGE_H - 16 * mm,
                             datetime.now().strftime("%Y-%m-%d"))
        canv.setFont(_FONT_NAME, 7.5)
        canv.setFillColor(HexColor("#8FA3BD"))
        canv.drawRightString(PAGE_W - M_RIGHT, 12 * mm, "仅供内部管理参考，请勿外传")
        canv.restoreState()

    # ---------- 组件 ----------
    def _risk_color(self, level_value: str):
        return _LEVEL_COLOR.get(level_value, GRAY)

    def _section_header(self, num_cn: str, title: str, en: str = "") -> Table:
        """金色粗线 + 藏青大标题 + 英文小注"""
        s = self._style()
        row = [[Paragraph(f"{_x(num_cn)}　{_x(title)}", s["H1"])]]
        if en:
            row.append([Paragraph(_x(en), s["H1En"])])
        t = Table(row, colWidths=[CONTENT_W])
        t.setStyle(TableStyle([
            ("LINEBEFORE", (0, 0), (0, -1), 2.2, GOLD),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (0, 0), 2),
            ("BOTTOMPADDING", (0, -1), (-1, -1), 2),
            ("NOSPLIT", (0, 0), (-1, -1)),
        ]))
        return t

    def _kpi_tiles(self, tiles: list[tuple[str, str, str]]) -> Table:
        """KPI 磁贴行：[(数值, 标签, 颜色), ...]"""
        s = self._style()
        cells = []
        for num, label, color in tiles:
            num_style = ParagraphStyle(
                f"KpiNum_{label}", parent=s["KpiNum"], textColor=color)
            cells.append([Paragraph(_x(num), num_style),
                          Paragraph(_x(label), s["KpiLabel"])])
        n = len(cells)
        w = CONTENT_W / n
        t = Table([[c for c in cells]], colWidths=[w] * n)
        cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("LINEABOVE", (0, 0), (-1, 0), 1.2, INK),
            ("LINEBELOW", (0, -1), (-1, -1), 0.5, LINE),
        ]
        for i in range(1, n):
            cmds.append(("LINEBEFORE", (i, 0), (i, 0), 0.5, LINE))
        t.setStyle(TableStyle(cmds))
        # 磁贴内部两行（数值+标签）需要转为多行——用嵌套表
        inner = []
        for c in cells:
            inner.append(Table([[c[0]], [c[1]]], colWidths=[w - 4]))
        t2 = Table([inner], colWidths=[w] * n)
        t2.setStyle(TableStyle(cmds))
        return t2

    def _styled_table(self, headers, rows, col_widths=None, header_bg=INK,
                      level_col=None, zebra=True, bold_cols=()):
        s = self._style()
        data = [[Paragraph(_x(h), s["TableHeader"]) for h in headers]]
        for r in rows:
            line = []
            for ci, c in enumerate(r):
                st = s["TableCellB"] if ci in bold_cols else s["TableCell"]
                line.append(Paragraph(_x(c), st))
            data.append(line)
        if col_widths is None:
            col_widths = [CONTENT_W / len(headers)] * len(headers)
        t = Table(data, colWidths=col_widths, repeatRows=1)
        cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("LINEBELOW", (0, 0), (-1, 0), 1.0, GOLD),
            ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
        if zebra:
            for i in range(1, len(data)):
                if i % 2 == 0:
                    cmds.append(("BACKGROUND", (0, i), (-1, i), HexColor("#F5F7FA")))
        if level_col is not None:
            for i, r in enumerate(rows):
                lv = r[level_col]
                c = self._risk_color(lv)
                cmds.append(("TEXTCOLOR", (level_col, i + 1), (level_col, i + 1), c))
        t.setStyle(TableStyle(cmds))
        return t

    # ---------- 图表（reportlab 原生矢量） ----------
    def _chart_dim_scores(self, sorted_dims) -> Optional[object]:
        """各维度评分水平条形图（手绘矢量：按等级着色 + 网格 + 数值标签）"""
        try:
            from reportlab.graphics.shapes import Drawing, String, Rect, Line

            dims = list(sorted_dims)[:16]
            n = len(dims)
            if n < 3:
                return None
            row_h = 6.0 * mm
            bar_h = 3.4 * mm
            label_w = 30 * mm
            right_pad = 14 * mm
            plot_w = CONTENT_W - label_w - right_pad
            top_axis = 10 * mm
            d = Drawing(CONTENT_W, n * row_h + top_axis + 8 * mm)

            def sx(score: float) -> float:
                return label_w + (plot_w * (min(max(score, 0.0), 4.0) / 4.0))

            # 网格 + 轴刻度（0 / 1 / 2 / 3 / 4）
            for tick in (0.0, 1.0, 2.0, 3.0, 4.0):
                gx = sx(tick)
                d.add(Line(gx, top_axis, gx, top_axis + n * row_h,
                           strokeColor=HexColor("#E5EAF0"), strokeWidth=0.5))
                d.add(String(gx - 4, top_axis - 3.2 * mm, f"{tick:.0f}",
                             fontName=_FONT_NAME, fontSize=6.5,
                             fillColor=SLATE_LIGHT, textAnchor="end"))
            # 轴线
            d.add(Line(label_w, top_axis, label_w + plot_w, top_axis,
                       strokeColor=LINE, strokeWidth=0.8))

            y_cursor = top_axis + n * row_h - row_h * 0.55
            for dim in dims:
                y = y_cursor
                d.add(String(label_w - 3, y + 0.6 * mm, _x(dim.name),
                             fontName=_FONT_NAME, fontSize=7.6,
                             fillColor=HexColor("#1F2937"), textAnchor="end"))
                w = plot_w * (min(max(float(dim.score), 0.0), 4.0) / 4.0)
                d.add(Rect(label_w, y, max(w, 1.2), bar_h,
                           fillColor=self._risk_color(dim.level.value),
                           strokeColor=None))
                d.add(String(label_w + w + 2.5, y + 0.5 * mm,
                             f"{float(dim.score):.2f}",
                             fontName=_FONT_NAME_BOLD, fontSize=7.2, fillColor=INK))
                y_cursor -= row_h
            return d
        except Exception:
            return None

    def _chart_level_donut(self, level_counts: dict) -> Optional[object]:
        """风险等级分布环形图（手绘 Wedge + 白芯）"""
        try:
            import math
            from reportlab.graphics.shapes import Drawing, Wedge, Circle, String

            order = ["低风险", "中等风险", "高风险", "极高风险"]
            items = [(lv, int(level_counts.get(lv) or 0)) for lv in order
                     if int(level_counts.get(lv) or 0) > 0]
            if not items:
                return None
            total = sum(c for _, c in items) or 1
            size = 50 * mm
            cx = cy = size / 2
            r_out = size / 2 - 2 * mm
            r_in = r_out * 0.58
            d = Drawing(size, size)
            ang = 90.0  # 12 点方向起，顺时针（Wedge 要求 ang1<ang2，用负扫角反转端点）
            for lv, c in items:
                sweep = -360.0 * c / total
                d.add(Wedge(cx, cy, r_out, ang + sweep, ang,
                            fillColor=self._risk_color(lv),
                            strokeColor=white, strokeWidth=0.8))
                ang += sweep
            d.add(Circle(cx, cy, r_in, fillColor=white, strokeColor=None))
            d.add(String(cx, cy - 1.5 * mm, str(total),
                         fontName=_FONT_NAME_BOLD, fontSize=12,
                         fillColor=INK, textAnchor="middle"))
            d.add(String(cx, cy - 6 * mm, "维度",
                         fontName=_FONT_NAME, fontSize=7,
                         fillColor=SLATE_LIGHT, textAnchor="middle"))
            return d
        except Exception:
            return None

    def _chart_mc_hist(self, mc: dict) -> Optional[object]:
        """蒙特卡洛评分分布直方 + CDF 累计曲线（双轴语义：柱=频次，线=累计%）"""
        try:
            from reportlab.graphics.shapes import Drawing
            from reportlab.graphics.charts.barcharts import VerticalBarChart
            from reportlab.graphics.charts.lineplots import LinePlot

            dist = mc.get("distribution") or {}
            labels = [str(x) for x in (dist.get("labels") or [])]
            counts = [float(x) for x in (dist.get("counts") or [])]
            if not labels or not counts or sum(counts) <= 0:
                return None
            total = sum(counts)
            cum = []
            run = 0.0
            for c in counts:
                run += c
                cum.append(round(run / total * 100.0, 1))

            d = Drawing(CONTENT_W, 62 * mm)
            bar = VerticalBarChart()
            bar.x = 14 * mm
            bar.y = 14 * mm
            bar.width = CONTENT_W - 22 * mm
            bar.height = 40 * mm
            bar.valueAxis.valueMin = 0
            bar.valueAxis.valueMax = max(counts) * 1.15
            bar.valueAxis.labels.fontName = _FONT_NAME
            bar.valueAxis.labels.fontSize = 6.5
            bar.valueAxis.labels.fillColor = SLATE_LIGHT
            bar.valueAxis.strokeColor = LINE
            bar.valueAxis.gridStrokeColor = HexColor("#E5EAF0")
            bar.valueAxis.visibleGrid = True
            bar.categoryAxis.categoryNames = labels
            bar.categoryAxis.labels.fontName = _FONT_NAME
            bar.categoryAxis.labels.fontSize = 6.8
            bar.categoryAxis.labels.fillColor = SLATE
            bar.categoryAxis.strokeColor = LINE
            bar.data = [counts]
            bar.bars[0].fillColor = HexColor("#9DB2CC")
            bar.bars[0].strokeColor = None
            bar.barLabels.fontName = _FONT_NAME
            bar.barLabels.fontSize = 6
            bar.barLabels.fillColor = SLATE
            bar.barLabelFormat = "%d"
            d.add(bar)

            # CDF 曲线（右轴语义 0-100%，映射到同一绘图区）
            cdf = LinePlot()
            cdf.x = bar.x
            cdf.y = bar.y
            cdf.width = bar.width
            cdf.height = bar.height
            cdf.data = [[(i, v) for i, v in enumerate(cum)]]
            cdf.lines[0].strokeColor = GOLD
            cdf.lines[0].strokeWidth = 1.4
            cdf.lines[0].symbol = None
            cdf.xValueAxis.valueMin = -0.5
            cdf.xValueAxis.valueMax = len(labels) - 0.5
            cdf.xValueAxis.visible = False
            cdf.yValueAxis.valueMin = 0
            cdf.yValueAxis.valueMax = 100
            cdf.yValueAxis.visible = False
            d.add(cdf)
            # 图例
            from reportlab.graphics.shapes import Rect, String
            d.add(Rect(bar.x + 2 * mm, 58 * mm, 3 * mm, 2.2 * mm,
                       fillColor=HexColor("#9DB2CC"), strokeColor=None))
            d.add(String(bar.x + 6 * mm, 58.4 * mm, "模拟频次分布",
                         fontName=_FONT_NAME, fontSize=7, fillColor=SLATE))
            d.add(Rect(bar.x + 34 * mm, 58 * mm, 3 * mm, 2.2 * mm,
                       fillColor=GOLD, strokeColor=None))
            d.add(String(bar.x + 38 * mm, 58.4 * mm, "累计概率 CDF（%）",
                         fontName=_FONT_NAME, fontSize=7, fillColor=SLATE))
            return d
        except Exception:
            return None

    def _chart_fair_ale(self, fair: dict) -> Optional[object]:
        """FAIR 年化损失：Top 风险 ALE P90 手绘条形图（万元）"""
        try:
            from reportlab.graphics.shapes import Drawing, String, Rect, Line

            risks = [r for r in (fair.get("risks") or [])
                     if float(r.get("ale_p90_wan") or 0) > 0][:8]
            if len(risks) < 3:
                return None
            risks = list(reversed(risks))  # 条形图自下而上
            n = len(risks)
            row_h = 6.0 * mm
            bar_h = 3.4 * mm
            label_w = 34 * mm
            right_pad = 16 * mm
            plot_w = CONTENT_W - label_w - right_pad
            top_axis = 10 * mm
            vmax = float(risks[-1]["ale_p90_wan"]) * 1.15
            d = Drawing(CONTENT_W, n * row_h + top_axis + 8 * mm)

            def sx(v: float) -> float:
                return label_w + plot_w * (min(max(v, 0.0), vmax) / vmax)

            step = _nice_step(vmax)
            tick = 0.0
            while tick <= vmax + 1e-9:
                gx = sx(tick)
                d.add(Line(gx, top_axis, gx, top_axis + n * row_h,
                           strokeColor=HexColor("#E5EAF0"), strokeWidth=0.5))
                d.add(String(gx - 4, top_axis - 3.2 * mm, f"{tick:.0f}",
                             fontName=_FONT_NAME, fontSize=6.5,
                             fillColor=SLATE_LIGHT, textAnchor="end"))
                tick += step
            d.add(Line(label_w, top_axis, label_w + plot_w, top_axis,
                       strokeColor=LINE, strokeWidth=0.8))

            y_cursor = top_axis + n * row_h - row_h * 0.55
            for r in risks:
                y = y_cursor
                d.add(String(label_w - 3, y + 0.6 * mm, _x(r.get("dimension") or ""),
                             fontName=_FONT_NAME, fontSize=7.6,
                             fillColor=HexColor("#1F2937"), textAnchor="end"))
                v = float(r.get("ale_p90_wan") or 0)
                w = plot_w * (v / vmax)
                d.add(Rect(label_w, y, max(w, 1.2), bar_h,
                           fillColor=INK_SOFT, strokeColor=None))
                d.add(String(label_w + w + 2.5, y + 0.5 * mm, f"{v:.0f}",
                             fontName=_FONT_NAME_BOLD, fontSize=7.2, fillColor=INK))
                y_cursor -= row_h
            return d
        except Exception:
            return None

    # ---------- 报告主体 ----------
    def generate(self) -> str:
        if self.output_path is None:
            output_dir = r"D:\_Work\02_Documents\信息搜集表格"
            os.makedirs(output_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.output_path = os.path.join(
                output_dir, f"企业风险评估报告_{self.result.company_name}_{timestamp}.pdf"
            )

        doc = SimpleDocTemplate(
            self.output_path, pagesize=A4,
            topMargin=M_TOP, bottomMargin=M_BOTTOM,
            leftMargin=M_LEFT, rightMargin=M_RIGHT,
            title=f"企业风险评估报告 - {self.result.company_name}",
            author="CIRI · SENTINEL Enterprise Risk AI",
        )

        s = self._style()
        story = []
        sorted_dims = self._sorted_dimensions()
        key_risks = self._all_key_risks()
        basic = (self.result.all_raw_data or {}).get("企业基本信息", {})
        industry = str(basic.get("所属行业") or basic.get("行业") or "") or "—"

        # 预取分析包（失败静默降级）
        analytics, deep, fair = {}, {}, {}
        try:
            from risk_analytics import enrich_assessment
            analytics = enrich_assessment(self.result, basic_info=basic)
        except Exception:
            pass
        try:
            from risk_deep_analysis import run_deep_analysis
            from risk_analytics import compute_confidence
            conf = compute_confidence(getattr(self.result, "form_stats", None)).get("score", 50)
            deep = run_deep_analysis(self.result, basic, confidence_pct=conf)
        except Exception:
            pass
        try:
            from risk_fair import run_loss_quantification
            fair = run_loss_quantification(self.result, self.result.all_raw_data or {},
                                           confidence_pct=(analytics.get("confidence") or {}).get("score"))
        except Exception:
            pass

        # ══ 封面 ══
        meta_rows = [
            ["报告对象", _x(self.result.company_name)],
            ["所属行业", industry],
            ["报告日期", _x(self.result.report_date)],
            ["综合评分", f"{self.result.overall_score:.2f} / 4.00（{_x(self.result.overall_level.value)}）"],
            ["评估口径", "ISO 31000:2018 · COSO ERM 2017 · TCFD · ISO 22301 · ISO 37001"],
            ["数据来源", "企业风险管理信息搜集表（自动化评估引擎）"],
        ]
        cover_meta = Table(
            [[Paragraph(f"<b>{_x(r[0])}</b>", ParagraphStyle(
                "CvK", fontName=_FONT_NAME_BOLD, fontSize=9.5, textColor=GOLD_SOFT, leading=15)),
              Paragraph(_x(r[1]) if r[0] != "综合评分" else r[1], ParagraphStyle(
                  "CvV", fontName=_FONT_NAME, fontSize=9.5,
                  textColor=HexColor("#333F4E"), leading=15))]
             for r in meta_rows],
            colWidths=[28 * mm, 128 * mm],
        )
        cover_meta.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -2), 0.3, HexColor("#2A4A73")),
        ]))
        story.append(Spacer(1, 52 * mm))
        story.append(Paragraph("ENTERPRISE RISK ASSESSMENT", s["CoverEyebrow"]))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph("企业风险评估报告", s["CoverTitle"]))
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(_x(f"{self.result.company_name}　·　{industry}"), s["CoverCompany"]))
        story.append(Spacer(1, 14 * mm))
        story.append(cover_meta)
        story.append(Spacer(1, 10 * mm))
        conf_band = Table(
            [[Paragraph("机密 CONFIDENTIAL — 本报告基于企业风险管理信息搜集表由评估引擎自动生成，"
                        "仅供管理层内部决策参考，请勿外传。",
                        ParagraphStyle("Conf", fontName=_FONT_NAME, fontSize=8.5,
                                       textColor=HexColor("#C9D3E0"), leading=13))]],
            colWidths=[CONTENT_W],
        )
        conf_band.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), HexColor("#132C4C")),
            ("LINEBEFORE", (0, 0), (0, 0), 2, GOLD),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ]))
        story.append(conf_band)
        story.append(PageBreak())

        # ══ 一、评估概要 ══
        story.append(self._section_header("01", "评估概要", "EXECUTIVE OVERVIEW"))
        story.append(Spacer(1, 3 * mm))
        mat = analytics.get("erm_maturity", {})
        conf_an = analytics.get("confidence", {})
        lv_counts = {}
        for d in sorted_dims:
            lv_counts[d.level.value] = lv_counts.get(d.level.value, 0) + 1
        risk_color_overall = self._risk_color(self.result.overall_level.value)
        story.append(self._kpi_tiles([
            (f"{self.result.overall_score:.2f}", "综合风险评分 / 4.00", INK),
            (_x(self.result.overall_level.value), "综合风险等级", risk_color_overall),
            (f"{len(sorted_dims)}", "评估维度", INK_SOFT),
            (f"{len(key_risks)}", "关键风险点", RED if key_risks else GREEN),
            (f"{mat.get('level', '—')}/5", "ERM 成熟度", INK_SOFT),
            (f"{conf_an.get('score', '—')}%", "数据置信度", INK_SOFT),
        ]))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(
            f"本报告对 <b>{_x(self.result.company_name)}</b> 的风险状况进行全面评估。"
            "评估基于企业风险管理信息搜集表所填数据，从财务、负债、行业市场、法律合规、税务、"
            "公司治理、供应链、技术信息、人力资源、ESG 等维度进行系统性分析；"
            "量化层采用蒙特卡洛模拟与 FAIR 年化损失估计，方法论对齐 ISO 31000:2018 · "
            "COSO ERM 2017 · TCFD。",
            s["Body"],
        ))
        story.append(Spacer(1, 3 * mm))

        if analytics.get("executive_summary"):
            story.append(Paragraph("<b>核心判断</b>", s["Body"]))
            for line in analytics["executive_summary"]:
                story.append(Paragraph(f"• {_x(line)}", s["Body"]))
            cross = analytics.get("cross_risk_alerts", [])
            if cross:
                story.append(Paragraph(
                    "<b>交叉风险提示：</b>" + _x("；".join(
                        c.get("message", "") for c in cross[:3])),
                    ParagraphStyle("CrossRisk", parent=s["Body"], textColor=RED),
                ))
            story.append(Spacer(1, 2 * mm))
        story.append(PageBreak())

        # ══ 二、风险画像：评分结构 ══
        story.append(self._section_header("02", "风险画像 · 评分结构", "RISK PROFILE & SCORING"))
        story.append(Spacer(1, 3 * mm))
        dim_chart = self._chart_dim_scores(sorted_dims)
        if dim_chart is not None:
            story.append(dim_chart)
            top3 = sorted_dims[:3]
            story.append(Paragraph(
                "<b>图 1 解析　</b>评分条形图按等级着色（绿→黄→橙→红）。当前风险结构由 "
                + "、".join(f"<b>{_x(d.name)}（{d.score:.2f}）</b>" for d in top3)
                + f" 构成第一梯队；高于 3.0 的维度进入红色预警区，"
                  f"应优先配置整改资源。全公司 {len(sorted_dims)} 个维度中，"
                  f"高风险及以上 {sum(1 for d in sorted_dims if d.score >= 3.0)} 项、"
                  f"中等风险 {lv_counts.get('中等风险', 0)} 项、"
                  f"低风险 {lv_counts.get('低风险', 0)} 项。",
                s["ChartNote"],
            ))
            story.append(Spacer(1, 3 * mm))

        # 等级分布（环形图 + 图例，右侧留白）
        donut = self._chart_level_donut(lv_counts)
        if donut is not None:
            legend_rows = []
            total_lv = sum(lv_counts.values()) or 1
            for lv in ("极高风险", "高风险", "中等风险", "低风险"):
                c = lv_counts.get(lv, 0)
                legend_rows.append([
                    "", lv, f"{c}", f"{c / total_lv * 100:.0f}%",
                ])
            legend = Table(
                [[Paragraph("", s["TableCell"]),
                  Paragraph(_x(r[1]), s["TableCell"]),
                  Paragraph(_x(r[2]), s["TableCellB"]),
                  Paragraph(_x(r[3]), s["TableCell"])] for r in legend_rows],
                colWidths=[8 * mm, 34 * mm, 16 * mm, 22 * mm],
            )
            lg_cmds = [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
            for i, r in enumerate(legend_rows):
                lg_cmds.append(("BACKGROUND", (0, i), (0, i), self._risk_color(r[1])))
            legend.setStyle(TableStyle(lg_cmds))
            wrap = Table(
                [[donut, legend]],
                colWidths=[60 * mm, CONTENT_W - 60 * mm],
                style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]),
            )
            story.append(wrap)
            story.append(Paragraph(
                "<b>图 2 解析　</b>等级分布环形图给出风险结构的整体形态："
                + "、".join(f"{_x(lv)} {lv_counts.get(lv, 0)} 项"
                            for lv in ("极高风险", "高风险", "中等风险", "低风险")
                            if lv_counts.get(lv))
                + "。健康组合应呈「低/中为主、少量高、接近零极高」的金字塔；"
                  "若高危象限占比上升，说明风险敞口正向尾部集中。",
                s["ChartNote"],
            ))

        # 维度评分总表
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("<b>维度评分总表</b>", s["Body"]))
        story.append(self._styled_table(
            ["风险维度", "评分", "等级", "建议行动"],
            [[d.name, f"{d.score:.2f}", d.level.value, self._suggest_action(d)]
             for d in sorted_dims],
            col_widths=[46 * mm, 18 * mm, 24 * mm, 82 * mm],
            level_col=2,
        ))
        story.append(PageBreak())

        # ══ 三、损失量化 ══
        story.append(self._section_header("03", "损失量化 · FAIR 年化估计", "LOSS QUANTIFICATION (FAIR-LITE)"))
        story.append(Spacer(1, 3 * mm))
        if fair.get("ok") and not fair.get("gate_blocked"):
            ale_chart = self._chart_fair_ale(fair)
            if ale_chart is not None:
                story.append(ale_chart)
                story.append(Paragraph(
                    f"<b>图 3 解析　</b>年化损失期望区间（ALE P90，万元）：总额 P50 "
                    f"<b>{fair.get('total_ale_p50_wan', '—')}</b> 万、P90 <b>{fair.get('total_ale_p90_wan', '—')}</b> 万，"
                    f"最大贡献维度 <b>{_x(fair.get('top_contributor', '—'))}</b>（占 "
                    f"{fair.get('top_contributor_share_pct', '—')}%）。"
                    "P90 口径即「较坏年份」的年损失上限参考，用于风险偏好与资本缓冲决策；"
                    "单次强度采用对数正态分布（众数 = 行业锚点 × 规模因子），重尾特征已纳入。",
                    s["ChartNote"],
                ))
                story.append(Spacer(1, 2 * mm))
            risks = fair.get("risks") or []
            if risks:
                story.append(self._styled_table(
                    ["维度", "损失驱动", "频率/年", "强度众数(万)", "ALE P50(万)", "ALE P90(万)"],
                    [[r.get("dimension"), r.get("driver"),
                      r.get("lef_per_year"), r.get("severity_mode_wan"),
                      r.get("ale_p50_wan"), r.get("ale_p90_wan")] for r in risks[:8]],
                    col_widths=[30 * mm, 42 * mm, 20 * mm, 26 * mm, 26 * mm, 26 * mm],
                ))
                story.append(Paragraph(
                    "注：频率为先验 × 评分带乘数（非企业实测事故率）；金额为决策级区间参考，"
                    "非精算结果。规模因子 ×" + str(fair.get("size_factor", "—")) +
                    "（" + _x(fair.get("size_basis", "")) + "）。",
                    s["BodySmall"],
                ))
        elif fair.get("gate_blocked"):
            story.append(Paragraph(
                f"数据置信度 {conf_an.get('score', '—')}% 低于 40% 诚实门禁：损失量化被封堵，"
                "以下金额仅为方法演示值，禁止引用。",
                s["Body"],
            ))
        else:
            story.append(Paragraph("损失量化暂不可用（需完成关键风险维度填报后自动生成）。", s["Body"]))
        story.append(PageBreak())

        # ══ 四、深度量化 · 蒙特卡洛 ══
        mc = deep.get("monte_carlo") or {}
        if mc:
            story.append(self._section_header("04", "深度量化 · 蒙特卡洛模拟", "MONTE CARLO UNCERTAINTY"))
            story.append(Spacer(1, 3 * mm))
            hist_chart = self._chart_mc_hist(mc)
            if hist_chart is not None:
                story.append(hist_chart)
                pct = mc.get("percentiles") or {}
                ci = mc.get("confidence_interval_80") or []
                story.append(Paragraph(
                    f"<b>图 4 解析　</b>综合评分的不确定性：{mc.get('iterations', 10000):.0f} 次模拟，"
                    f"均值 <b>{mc.get('mean_score', '—')}</b>、80% 区间 <b>[{_x(ci[0] if len(ci) > 0 else '—')}, "
                    f"{_x(ci[1] if len(ci) > 1 else '—')}]</b>、P95={_x(mc.get('score_p95', '—'))}。"
                    "金色曲线为累计概率（CDF）：读法为「综合分 ≤ X 的概率」——例如 CDF 在 2.5 处的值即"
                    "评分不超过 2.5 的置信水平。区间越窄说明评级证据越收敛；"
                    "右尾越长说明低置信数据可能掩盖更高风险。",
                    s["ChartNote"],
                ))
            if mc.get("interpretation"):
                story.append(Paragraph(_x(mc["interpretation"]), s["Body"]))
            tld = deep.get("three_lines_of_defense")
            if tld:
                story.append(Paragraph(
                    f"<b>三道防线：</b>综合成熟度 {_x(tld.get('overall_maturity'))}，"
                    f"最弱防线 {_x(tld.get('weakest_line'))}。",
                    s["Body"],
                ))
            pb = deep.get("industry_playbook")
            if pb and pb.get("tailored_note"):
                story.append(Paragraph(f"<b>行业路径：</b>{_x(pb['tailored_note'])}", s["Body"]))
            story.append(PageBreak())

        # ══ 五、维度详细分析 ══
        story.append(self._section_header("05", "维度详细分析", "DIMENSION FINDINGS"))
        story.append(Spacer(1, 3 * mm))
        for dim in sorted_dims:
            color = self._risk_color(dim.level.value)
            hdr = Table(
                [[Paragraph(
                    f"<b>{_x(dim.name)}</b>　·　评分 {dim.score:.2f}　·　{_x(dim.level.value)}",
                    ParagraphStyle("DimHeader", fontName=_FONT_NAME_BOLD, fontSize=10.5,
                                   textColor=color, leading=14),
                )]],
                colWidths=[CONTENT_W],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), HexColor("#F8F9FB")),
                    ("LINEBEFORE", (0, 0), (0, 0), 2.2, color),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.6, color),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]),
            )
            body_bits = []
            if dim.findings:
                body_bits = [Paragraph(f"• {_x(f)}", s["Body"]) for f in dim.findings]
            else:
                body_bits = [Paragraph("（无详细发现项）", s["Body"])]
            if dim.key_risks:
                body_bits.append(Spacer(1, 1.5 * mm))
                body_bits.append(Paragraph(
                    f"<b>关键风险：</b>{_x('；'.join(dim.key_risks))}",
                    ParagraphStyle("KeyRisk", parent=s["Body"], textColor=RED),
                ))
            card = Table([[hdr], [body_bits]], colWidths=[CONTENT_W])
            card.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, 0), 0),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
                ("LEFTPADDING", (0, 1), (-1, 1), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 3),
            ]))
            story.append(card)
            story.append(Spacer(1, 3 * mm))

        story.append(PageBreak())

        # ══ 六、核心风险总结 ══
        story.append(self._section_header("06", "核心风险总结", "KEY RISK REGISTER"))
        story.append(Spacer(1, 3 * mm))
        if key_risks:
            story.append(Paragraph(f"共识别 <b>{len(key_risks)}</b> 项关键风险点：", s["Body"]))
            story.append(Spacer(1, 2 * mm))
            story.append(self._styled_table(
                ["序号", "所属维度", "关键风险点"],
                [[str(i), dn, kr] for i, (dn, kr) in enumerate(key_risks, 1)],
                col_widths=[14 * mm, 42 * mm, 114 * mm],
                header_bg=RED,
            ))
        else:
            story.append(Paragraph("未识别出关键风险点，整体风险可控。", s["Body"]))
        story.append(PageBreak())

        # ══ 七、整改行动路线图 ══
        try:
            from action_planner import build_action_plans
            plans = build_action_plans(self.result)
            if plans.get("action_items"):
                story.append(self._section_header("07", "整改行动路线图", "REMEDIATION ROADMAP"))
                story.append(Spacer(1, 3 * mm))
                story.append(Paragraph(
                    f"共 {plans.get('total_actions', 0)} 项可执行行动，P0 立即启动 "
                    f"{plans.get('p0_count', 0)} 项。以下按 ISO 31000 风险处理流程编制。",
                    s["Body"],
                ))
                story.append(Spacer(1, 2 * mm))
                story.append(self._styled_table(
                    ["编号", "优先级", "维度", "行动", "责任人", "周期(天)"],
                    [[a.get("id", ""), a.get("priority", ""), a.get("dimension", ""),
                      a.get("title", "")[:28], a.get("owner", ""),
                      str(a.get("timeline_days", ""))]
                     for a in plans.get("action_items", [])[:15]],
                    col_widths=[24 * mm, 14 * mm, 28 * mm, 52 * mm, 30 * mm, 22 * mm],
                ))
                story.append(PageBreak())
        except Exception:
            pass

        # ══ 八、数据闭环与 KRI 告警 ══
        try:
            from risk_closed_loop import build_export_closed_loop
            pkg = build_export_closed_loop(self.result)
            cl = pkg.get("closed_loop") or {}
            alerts = pkg.get("alerts") or {}
            v = cl.get("remediation_verification") or {}
            ts = cl.get("timeseries") or {}
            if cl or alerts.get("alerts"):
                story.append(self._section_header("08", "数据闭环与 KRI 告警", "CLOSED LOOP & KRI ALERTS"))
                story.append(Spacer(1, 3 * mm))
                if alerts.get("alerts"):
                    story.append(Paragraph(
                        f"<b>告警摘要：</b>{_x(alerts.get('summary', ''))}", s["Body"]))
                    for a in alerts.get("alerts", [])[:8]:
                        story.append(Paragraph(
                            f"• [{_x(a.get('severity', '').upper())}] {_x(a.get('title'))}"
                            f" — {_x(a.get('message'))}",
                            s["Body"],
                        ))
                if v:
                    story.append(Paragraph(
                        f"<b>整改验证：</b>{_x(v.get('verification_label', '—'))}；"
                        f"评分变化 {_x(v.get('overall_delta', '—'))}；"
                        f"行动完成率 {_x(v.get('actions_tracked', {}).get('completion_pct', 0))}%。",
                        s["Body"],
                    ))
                    if v.get("recommendation"):
                        story.append(Paragraph(_x(v["recommendation"]), s["Body"]))
                if ts.get("has_trend"):
                    story.append(Paragraph(
                        f"<b>KPI 时序：</b>{_x(ts.get('message', ''))}（{_x(ts.get('period', ''))}）",
                        s["Body"],
                    ))
                if cl.get("summary"):
                    story.append(Paragraph(_x(cl["summary"]), s["Body"]))
                story.append(PageBreak())
        except Exception:
            pass

        # ══ 附录 ══
        story.append(self._section_header("附录", "原始数据摘要", "APPENDIX — RAW DATA"))
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("以下为各 Sheet 中提取的关键数据字段摘要：", s["Body"]))
        story.append(Spacer(1, 2 * mm))
        for sheet_name, data in self.result.all_raw_data.items():
            if not data:
                continue
            items = [(k, v) for k, v in data.items() if v is not None and str(v).strip()]
            if not items:
                continue
            story.append(Paragraph(f"<b>{_x(sheet_name)}</b>", s["Body"]))
            story.append(self._styled_table(
                ["字段", "填写内容"],
                [(str(k), str(v)[:120]) for k, v in items],
                col_widths=[58 * mm, 112 * mm],
                header_bg=SLATE,
                zebra=True,
            ))
            story.append(Spacer(1, 3 * mm))

        doc.build(story, onFirstPage=self._cover_furniture, onLaterPages=self._page_furniture)
        print(f"OK PDF 风险评估报告已生成: {self.output_path}")
        return self.output_path


def _nice_step(vmax: float) -> float:
    """值轴取整步长"""
    if vmax <= 0:
        return 1.0
    raw = vmax / 5.0
    for m in (1, 2, 2.5, 5):
        for p in (1, 10, 100, 1000, 10000):
            step = m * p
            if raw <= step:
                return float(step)
    return float(round(raw, -2))
