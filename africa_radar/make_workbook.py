"""Create the download workbook attached to the Africa economy page."""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT_NAME = "非洲54国重点机场.xlsx"  # 54 by UN M49; kept in sync with countries.json
OUT = REPO / "africa" / "assets" / OUT_NAME

GREEN = "0B3B2E"
GREEN_MID = "145B44"
GOLD = "EAB851"
SAGE = "EDF3EA"
LINE = "D9E1D2"
INK = "15382B"

thin = Side(style="thin", color=LINE)
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def _style_table(ws, widths, header_row=1, freeze="A2"):
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = freeze
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_view.showGridLines = False
    for cell in ws[header_row]:
        if cell.value is None:
            continue
        cell.fill = PatternFill("solid", fgColor=GREEN)
        cell.font = Font(name="Microsoft YaHei", bold=True, color="FFFFFF", size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[header_row].height = 31
    for row in ws.iter_rows(min_row=header_row + 1):
        for cell in row:
            cell.font = Font(name="Microsoft YaHei", size=10, color=INK)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = BORDER
            if cell.row % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=SAGE)


def build_workbook(countries):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "重点机场"
    headers = [
        "国家", "ISO", "机场中文名", "机场英文名", "IATA", "ICAO", "城市",
        "启用/投运", "业主", "运营方", "类型", "旅客/容量", "BHS / 旅检要点", "说明", "来源",
    ]
    ws.append(headers)
    rows = 0
    for c in countries:
        for a in c.get("major_airports", []):
            rows += 1
            ws.append([
                c["name_zh"], c["iso"].upper(), a.get("name_zh", ""), a.get("name_en", ""),
                a.get("iata", ""), a.get("icao", ""), a.get("city", ""), a.get("opened", ""),
                a.get("owner", ""), a.get("operator", ""), a.get("type", ""), a.get("pax", ""),
                a.get("bhs", ""), a.get("note", ""), a.get("source", ""),
            ])
            cell = ws.cell(row=ws.max_row, column=len(headers), value=a.get("source", ""))
            if a.get("source"):
                cell.hyperlink = a["source"]
                cell.font = Font(name="Microsoft YaHei", size=10, color="0D7B58", underline="single")
    _style_table(ws, [10, 7, 27, 27, 8, 8, 14, 18, 28, 22, 17, 22, 46, 52, 44])
    # taller rows for readable wrapping
    for r in range(2, ws.max_row + 1):
        ws.row_dimensions[r].height = 54

    # Macro view for quick country screening.
    ws2 = wb.create_sheet("国别宏观")
    ws2.append(["国家", "ISO", "次区域", "首都", "人口（2025）", "GDP（亿美元，2025）",
                "人均 GDP（美元，2025）", "实际增速（%，2025）", "风险关注", "货币", "主要来源"])
    for c in countries:
        m = c["macro"]
        ws2.append([
            c["name_zh"], c["iso"].upper(), c["subregion"], c["capital"], m.get("pop"),
            round(m["gdp_usd"] / 1e8, 1) if m.get("gdp_usd") else None,
            round(m["gdp_pc"], 1) if m.get("gdp_pc") else None,
            round(m["growth"], 1) if m.get("growth") is not None else None,
            {"high": "高风险关注", "mid": "局部风险", "low": "总体稳定"}.get(c["risk"], c["risk"]),
            c["currency"], c["macro_source_url"],
        ])
        cell = ws2.cell(row=ws2.max_row, column=11)
        cell.hyperlink = c["macro_source_url"]
        cell.font = Font(name="Microsoft YaHei", size=10, color="0D7B58", underline="single")
    _style_table(ws2, [11, 7, 11, 31, 16, 21, 23, 22, 16, 26, 44])
    for r in range(2, ws2.max_row + 1):
        ws2.row_dimensions[r].height = 36
        for col in range(5, 9):
            ws2.cell(row=r, column=col).number_format = "#,##0.0"

    ws3 = wb.create_sheet("说明")
    ws3.sheet_view.showGridLines = False
    notes = [
        (f"非洲 {len(countries)} 国 · 重点机场与宏观口径", True),
        ("", False),
        ("首版快照：2026-12-25（北京时间）", False),
        ("范围：UN M49 非洲 54 国（北非 6、西非 16、中非 9、东非 18、南部非洲 5），西撒哈拉与索马里兰不单列。", False),
        (f"机场口径：南非、肯尼亚、埃塞俄比亚、尼日利亚、加纳、卢旺达、坦桑尼亚、乌干达、塞内加尔、科特迪瓦、摩洛哥、埃及 12 国为人工筛选的重点机场（带业主、BHS 与来源）；其余 42 国按 OurAirports 定期航班大型/中型机场自动列出，BHS 字段留空。", False),
        ("覆盖条数：" + str(sum(len(c.get("major_airports") or []) for c in countries)) + " 座机场，不代表全非机场总数。", False),
        ("未披露：表示首版公开检索未找到可靠证据，不代表该机场没有行李系统或安检设备。", False),
        ("BHS / 旅检：按“公开文件明确写明”与“行业媒体/检索摘要”区分；未披露合同和供应商不补造。", False),
        ("宏观：世界银行 2025 年公开指标（GDP 现价美元、GDP 人均、实际增速、人口）；来源链接见“国别宏观”工作表。", False),
        ("风险关注：高风险关注/局部风险/总体稳定为首版编辑判断，不是信用评级，也不构成投资或差旅建议。", False),
        ("底部来源：每条来源链接可打开原文；部分海外网站对自动化访问返回 403/Cloudflare，本表不因此视为死链。", False),
    ]
    for i, (text, bold) in enumerate(notes, 1):
        ws3.cell(row=i, column=1, value=text).font = Font(
            name="Microsoft YaHei", bold=bold, size=18 if i == 1 else 10.5,
            color=GREEN if i == 1 else INK,
        )
        ws3.cell(row=i, column=1).alignment = Alignment(wrap_text=True, vertical="top")
        if i == 1:
            ws3.row_dimensions[i].height = 32
        elif i > 2:
            ws3.row_dimensions[i].height = 26
    ws3.column_dimensions["A"].width = 120
    wb.save(OUT)
    return OUT, rows


def main():
    countries = json.loads((ROOT / "data" / "countries.json").read_text(encoding="utf-8"))
    path, rows = build_workbook(countries)
    print(f"Wrote workbook {path} ({rows} airports)")


if __name__ == "__main__":
    main()
