from urllib.parse import quote
from playwright.sync_api import sync_playwright
import re,json
countries=['saudi-arabia','uae','qatar','kuwait','bahrain','oman','jordan','lebanon','iraq','syria','yemen','gcc']
terms=['baggage','conveyor','EDS','x-ray','screening','BHS']
out={}
with sync_playwright() as p:
 b=p.chromium.connect_over_cdp('http://127.0.0.1:9333')
 pg=b.contexts[0].new_page()
 for r in countries:
  out[r]={}
  for kw in terms:
   u=f'https://www.tendersarabia.com/tenders/search?q={quote(kw)}&r={r}'
   try:
    pg.goto(u,wait_until='domcontentloaded',timeout=30000)
    t=pg.inner_text('body')
    m=re.search(r'Total Result Found:\s*\n\s*(\d+)',t)
    out[r][kw]=int(m.group(1)) if m else None
   except Exception as e:
    out[r][kw]=f'ERR:{type(e).__name__}'
   print(r,kw,out[r][kw],flush=True)
open('.scratch/tendersarabia-matrix.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
