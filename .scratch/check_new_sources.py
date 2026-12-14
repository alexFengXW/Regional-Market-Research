from playwright.sync_api import sync_playwright
urls=[
 'https://www.jedairports.com/en/',
 'https://tibahairports.com/en-EN',
 'https://www.mataraht.com.sa/en/',
 'https://www.redseaglobal.com/en/procurement',
 'https://www.neom.com/en-us/suppliers',
 'https://www.dubaiairports.ae/corporate/business-opportunities',
 'https://www.riyadhairports.com/en/business',
]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe',headless=True,args=['--no-sandbox'])
 ctx=b.new_context(locale='en-US')
 for u in urls:
  pg=ctx.new_page()
  try:
   r=pg.goto(u,wait_until='domcontentloaded',timeout=35000)
   t=pg.inner_text('body')
   print('\n===',u,'|',r.status if r else '?','|',pg.title()[:80],'| len',len(t))
   print(t[:400].replace('\n',' | '))
   hits=[]
   for a in pg.query_selector_all('a'):
    h=a.get_attribute('href') or ''; tx=(a.inner_text() or '').strip().replace('\n',' ')
    if any(k in (tx+' '+h).lower() for k in ['tender','procurement','supplier','business opportunit']):
     hits.append((tx[:60],h[:120]))
   for x in hits[:12]: print('LINK',x)
  except Exception as e: print('ERR',u,type(e).__name__,str(e)[:120])
  finally: pg.close()
 b.close()
