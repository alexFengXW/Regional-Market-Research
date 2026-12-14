from playwright.sync_api import sync_playwright
import json
urls={
 'Etimad':'https://tenders.etimad.sa/Tender/AllTendersForVisitor?PageNumber=1',
 'JONEPS':'https://www.joneps.gov.jo/',
 'GACA':'https://www.gaca.gov.sa/web/en-gb/page/tenders',
 'DABID':'https://www.dabid.dubaiairports.ae/esop/toolkit/opportunity/current/list.si',
 'Riyadh Airports':'https://tendering.riyadhairports.com/esop/toolkit/opportunity/current/list.si',
 'Abu Dhabi Airports':'https://www.adairports.ae/en/Partners/Procurement',
 'DAEP':'https://www.daep.gov.ae/en/open-contracts',
 'CAPT':'https://capt.gov.kw/en/tenders/opening-tenders/',
 'Monaqasat':'https://monaqasat.mof.gov.qa/TendersOnlineServices/AvailableMinistriesTenders/1',
}
out={}
with sync_playwright() as p:
 b=p.chromium.connect_over_cdp('http://127.0.0.1:9333'); ctx=b.contexts[0]
 for name,url in urls.items():
  pg=ctx.new_page()
  try:
   r=pg.goto(url,wait_until='domcontentloaded',timeout=45000); pg.wait_for_timeout(2500)
   body=pg.inner_text('body')[:600].replace('\n',' | ')
   out[name]={'status':r.status if r else None,'title':pg.title(),'url':pg.url,'body':body}
  except Exception as e:
   out[name]={'error':str(e)[:200],'url':pg.url}
  print(name,out[name].get('status'),out[name].get('title'),out[name].get('error',''),flush=True)
  pg.close()
json.dump(out,open('.scratch/blocked-recheck-2026-12-12.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
