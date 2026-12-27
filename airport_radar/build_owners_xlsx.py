# -*- coding: utf-8 -*-
"""从 data/owners.json 生成 assets/中东12国机场业主.xlsx（页面「导出 Excel」直接下载）。"""
import json, sys
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parent
rows=json.loads((ROOT/'data'/'owners.json').read_text(encoding='utf-8'))
rows.sort(key=lambda r:(-r['airport_count'], r['country'], r['name_zh']))

wb=Workbook(); ws=wb.active; ws.title='Owners'
NAVY='FF0A3644'; TEAL='FF087F94'; LINE='FFE0DCC9'; ALT='FFF6F1E2'
HEAD=Font(name='Microsoft YaHei', size=10, bold=True, color='FFFFFFFF')
BODY=Font(name='Microsoft YaHei', size=9.5, color='FF14333E')
SMALL=Font(name='Microsoft YaHei', size=9, color='FF5C7376')
thin=Side(style='thin', color=LINE)
COLS=[('序号',6),('国家',10),('业主（中文）',22),('业主（英文）',40),('类型',12),
      ('旗下机场数',9),('2025 客流合计',13),('IATA 代码',30),('机场清单（代码 城市）',52),
      ('官网',34),('采购 / 供应商入口',38),('公开邮箱',26),('公开电话',18),('备注',56),('logo 来源',11)]
ws.append([c[0] for c in COLS])
for i,(name,w) in enumerate(COLS,1):
    ws.column_dimensions[get_column_letter(i)].width=w
    c=ws.cell(row=1,column=i); c.font=HEAD; c.fill=PatternFill('solid',fgColor=NAVY)
    c.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
ws.row_dimensions[1].height=30

for n,o in enumerate(rows,1):
    r=n+1
    vals=[n,o['country'],o['name_zh'],o['name_en'],o['type'],o['airport_count'] or None,
          o['airport_pax'] or None,' '.join(o['airports']) or '–',
          ' · '.join(o['airport_list']) or '–',o['site'],o['procurement'] or '–',
          ' / '.join(o['emails']) or '–',' / '.join(o['phones']) or '–',o['note'],o['logo_source']]
    for i,v in enumerate(vals,1):
        c=ws.cell(row=r,column=i,value=v); c.font=BODY
        c.alignment=Alignment(vertical='top', wrap_text=i in (3,4,8,9,10,11,14))
        c.border=Border(bottom=thin)
        if n%2==0: c.fill=PatternFill('solid',fgColor=ALT)
    ws.cell(row=r,column=1).alignment=Alignment(horizontal='center',vertical='top')
    ws.cell(row=r,column=6).alignment=Alignment(horizontal='center',vertical='top')
    ws.cell(row=r,column=7).number_format='#,##0'
    ws.cell(row=r,column=7).alignment=Alignment(horizontal='right',vertical='top')
    for col in (10,11):
        cell=ws.cell(row=r,column=col)
        if isinstance(cell.value,str) and cell.value.startswith('http'):
            cell.hyperlink=cell.value; cell.font=Font(name='Microsoft YaHei',size=9.5,color='FF0A7B8C',underline='single')
ws.freeze_panes='C2'
ws.auto_filter.ref=f"A1:{get_column_letter(len(COLS))}{len(rows)+1}"

ws2=wb.create_sheet('口径')
notes=[['口径说明',''],
 ['覆盖范围','中东 12 国（沙特、阿联酋、卡塔尔、科威特、阿曼、巴林、约旦、黎巴嫩、叙利亚、伊拉克、也门、土耳其）131 座机场'],
 ['业主定义','机场的所有者或实际发包主体（含特许运营商与国有管理局）；控股集团单列但不重复计机场'],
 ['机场归属','按平台《中东12国机场详情》的 IATA 代码逐座绑定，一座机场只归一个业主'],
 ['联系方式','只收官网公开的通用邮箱/电话；未披露写「–」，不做推测'],
 ['logo 来源','official=官网取图；favicon=仅取到站点图标；monogram=官方站拦截，用首字母字标'],
 ['核实日期','2026-12-27'],
 ['注意','Matarat 为沙特机场控股母公司，不直接持有运营机场，故机场数为 0；DAEP 为迪拜工程发包主体，同样不计机场']]
for i,(k,v) in enumerate(notes,1):
    ws2.cell(row=i,column=1,value=k).font=Font(name='Microsoft YaHei',size=10,bold=True,color='FF0A3644')
    ws2.cell(row=i,column=2,value=v).font=BODY
    ws2.cell(row=i,column=2).alignment=Alignment(wrap_text=True,vertical='top')
ws2.column_dimensions['A'].width=16; ws2.column_dimensions['B'].width=110

out=ROOT/'assets'/'中东12国机场业主.xlsx'
wb.save(out)
print('saved',out, 'rows',len(rows))
