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
ROLE={'owner':'业主','state_direct':'主管局直营','military':'军方','regulator':'监管/招标平台','holding':'控股集团'}
ORD={'owner':0,'holding':1,'state_direct':2,'military':3,'regulator':4}
rows.sort(key=lambda r:(ORD.get(r['role'],9), -r['airport_count'], r['country'], r['name_zh']))

wb=Workbook(); ws=wb.active; ws.title='Owners'
NAVY='FF0A3644'; TEAL='FF087F94'; LINE='FFE0DCC9'; ALT='FFF6F1E2'
HEAD=Font(name='Microsoft YaHei', size=10, bold=True, color='FFFFFFFF')
BODY=Font(name='Microsoft YaHei', size=9.5, color='FF14333E')
SMALL=Font(name='Microsoft YaHei', size=9, color='FF5C7376')
thin=Side(style='thin', color=LINE)
COLS=[('序号',6),('国家',10),('角色',13),('业主（中文）',22),('业主（英文）',40),('类型',12),
      ('旗下机场数',9),('2025 客流合计',13),('IATA 代码',30),('机场清单（代码 城市）',52),
      ('官网',34),('联系页',32),('采购 / 投标直达',40),('公开邮箱',30),('公开电话',18),('传真',16),
      ('地址',44),('备注',56),('logo 来源',11),
      ('具名决策人',10),('跟进判断',12),('跟进说明',40)]
ws.append([c[0] for c in COLS])
for i,(name,w) in enumerate(COLS,1):
    ws.column_dimensions[get_column_letter(i)].width=w
    c=ws.cell(row=1,column=i); c.font=HEAD; c.fill=PatternFill('solid',fgColor=NAVY)
    c.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
ws.row_dimensions[1].height=30

for n,o in enumerate(rows,1):
    r=n+1
    vals=[n,o['country'],ROLE.get(o['role'],o['role']),o['name_zh'],o['name_en'],o['type'],o['airport_count'] or None,
          o['airport_pax'] or None,' '.join(o['airports']) or '–',
          ' · '.join(o['airport_list']) or '–',o['site'] or '–',o.get('contact_url') or '–',
          o['procurement'] or '–',' / '.join(o['emails']) or '–',' / '.join(o['phones']) or '–',
          ' / '.join(o.get('fax') or []) or '–',o.get('address') or '–',o['note'],o['logo_source'],
          len(o.get('people') or []) or None,o.get('stance_tag') or '–',o.get('stance') or '–']
    for i,v in enumerate(vals,1):
        c=ws.cell(row=r,column=i,value=v); c.font=BODY
        c.alignment=Alignment(vertical='top', wrap_text=i in (4,5,9,10,11,12,13,14,17,18,22))
        c.border=Border(bottom=thin)
        if n%2==0: c.fill=PatternFill('solid',fgColor=ALT)
    for col in (1,3,7):
        ws.cell(row=r,column=col).alignment=Alignment(horizontal='center',vertical='top')
    ws.cell(row=r,column=8).number_format='#,##0'
    ws.cell(row=r,column=8).alignment=Alignment(horizontal='right',vertical='top')
    for col in (11,12,13):
        cell=ws.cell(row=r,column=col)
        if isinstance(cell.value,str) and cell.value.startswith('http'):
            cell.hyperlink=cell.value; cell.font=Font(name='Microsoft YaHei',size=9.5,color='FF0A7B8C',underline='single')
ws.freeze_panes='E2'
ws.auto_filter.ref=f"A1:{get_column_letter(len(COLS))}{len(rows)+1}"

ws2=wb.create_sheet('口径')
notes=[['口径说明',''],
 ['覆盖范围','中东 12 国（沙特、阿联酋、卡塔尔、科威特、阿曼、巴林、约旦、黎巴嫩、叙利亚、伊拉克、也门、土耳其）130 座机场'],
 ['业主定义','实际掌控机场的实体（机场公司、特许运营商、地方当局）。民航局仅在「无独立机场公司、由主管局直营」的国家单列，并标为主管局直营，不计入业主数'],
 ['角色口径','业主 27 家、主管局直营 4 家（也门/叙利亚/科威特/黎巴嫩）、控股集团 1 家（Matarat）、监管/招标平台 3 家（沙特 GACA、阿联酋 GCAA、伊拉克 ICAA）；合计 35 家'],
 ['机场数校验','27 家业主 113 座 + 主管局直营 17 座 = 130 座，与平台机场库一致'],
 ['机场归属','按平台《中东12国机场详情》的 IATA 代码逐座绑定，一座机场只归一个业主'],
 ['联系方式','逐站深入到官网 contact 页取邮箱/电话/传真/地址，含 Cloudflare 混淆邮箱解码与动态渲染；未公开写「–」并注明走官网表单，不做推测'],
 ['采购入口','优先填可投标的具体页（供应商注册/招标公告），而非只给官网首页'],
 ['logo 来源','official=官网取图；favicon=仅取到站点图标；monogram=官方站拦截，用首字母字标'],
 ['核实日期','2026-12-28'],
 ['军方口径','2026-12-28 已按平台重构要求移除军方业主（沙特皇家空军 KMC），实体数由 36 降为 35，机场数由 131 降为 130'],
 ['决策人口径','A=官网/官方公告，B=权威媒体，C=商业库或二手引用，I=2026-12-28 内部名单核对（含领导提供的 LinkedIn 与邮箱）；未公开的个人手机与私人邮箱不填'],
 ['注意','Matarat 为沙特机场控股母公司，不直接持有运营机场，故机场数为 0；DAEP 为迪拜工程发包主体，同样不计机场']]
for i,(k,v) in enumerate(notes,1):
    ws2.cell(row=i,column=1,value=k).font=Font(name='Microsoft YaHei',size=10,bold=True,color='FF0A3644')
    ws2.cell(row=i,column=2,value=v).font=BODY
    ws2.cell(row=i,column=2).alignment=Alignment(wrap_text=True,vertical='top')
ws2.column_dimensions['A'].width=16; ws2.column_dimensions['B'].width=110

ws3=wb.create_sheet('决策人')
PCOLS=[('序号',6),('国家',10),('业主（中文）',22),('姓名',24),('职称（中文）',26),('职称（英文）',34),
       ('层级',12),('信度',7),('邮箱',30),('电话',20),('LinkedIn',52),('核实日期',12),('来源 / 备注',60)]
ws3.append([c[0] for c in PCOLS])
for i,(name,w) in enumerate(PCOLS,1):
    ws3.column_dimensions[get_column_letter(i)].width=w
    c=ws3.cell(row=1,column=i); c.font=HEAD; c.fill=PatternFill('solid',fgColor=TEAL)
    c.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
ws3.row_dimensions[1].height=26
_n=0
for o in rows:
    for q in (o.get('people') or []):
        _n+=1; r=_n+1
        vals=[_n,o['country'],o['name_zh'],q.get('person') or '–',q.get('title_zh') or '–',q.get('title') or '–',
              q.get('tier') or '–',q.get('conf') or '–',q.get('email') or '–',q.get('phone') or '–',
              q.get('linkedin') or '–',q.get('date') or '–',
              ' · '.join(x for x in [q.get('src'),q.get('note')] if x) or '–']
        for i,v in enumerate(vals,1):
            c=ws3.cell(row=r,column=i,value=v); c.font=BODY
            c.alignment=Alignment(vertical='top',wrap_text=i in (3,5,6,11,13))
            c.border=Border(bottom=thin)
            if _n%2==0: c.fill=PatternFill('solid',fgColor=ALT)
        for col in (1,2,8,12):
            ws3.cell(row=r,column=col).alignment=Alignment(horizontal='center',vertical='top')
        if isinstance(vals[8],str) and '@' in vals[8]:
            c=ws3.cell(row=r,column=9); c.hyperlink='mailto:'+vals[8]; c.font=Font(name='Microsoft YaHei',size=9.5,color='FF0A7B8C',underline='single')
        if isinstance(vals[10],str) and vals[10].startswith('http'):
            c=ws3.cell(row=r,column=11); c.hyperlink=vals[10]; c.font=Font(name='Microsoft YaHei',size=9.5,color='FF0A7B8C',underline='single')
ws3.freeze_panes='E2'
ws3.auto_filter.ref=f"A1:{get_column_letter(len(PCOLS))}{_n+1}"

out=ROOT/'assets'/'中东12国机场业主.xlsx'
wb.save(out)
print('saved',out, 'owners',len(rows), 'people',_n)
