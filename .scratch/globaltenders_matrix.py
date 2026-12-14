from urllib.parse import quote
from playwright.sync_api import sync_playwright
import re,json
countries={'SA':'Saudi Arabia','AE':'UAE','QA':'Qatar','KW':'Kuwait','BH':'Bahrain','OM':'Oman','JO':'Jordan','LB':'Lebanon','IQ':'Iraq','SY':'Syria','CY':'Cyprus','YE':'Yemen'}
terms=['baggage','conveyor','EDS','x-ray','screening','BHS']
base='https://www.globaltenders.com/gtsearch?status=menu&limit=0&keyword%5B%5D={kw}&region_name%5B%5D={cc}&notice_type=gpn%2Cpp%2Cspn%2Crei%2Cppn%2Cacn%2Crfc&cpv=&bidding_type=&tender_type=live&postrange=&deadline=&posting_id=&est_cost_currency=USD&est_cost='
out={}
with sync_playwright() as p:
 b=p.chromium.connect_over_cdp('http://127.0.0.1:9333')
 pg=b.contexts[0].new_page()
 for cc,name in countries.items():
  out[cc]={}
  for kw in terms:
   u=base.format(kw=quote(kw),cc=cc)
   try:
    pg.goto(u,wait_until='domcontentloaded',timeout=30000)
    t=pg.inner_text('body')
    m=re.search(r'(\d+)\s+Results\.',t)
    out[cc][kw]=int(m.group(1)) if m else None
   except Exception as e:
    out[cc][kw]=f'ERR:{type(e).__name__}'
   print(cc,kw,out[cc][kw],flush=True)
open('.scratch/globaltenders-matrix.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
