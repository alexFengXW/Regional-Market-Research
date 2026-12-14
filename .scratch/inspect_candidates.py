from playwright.sync_api import sync_playwright
import re
urls=[
 ('178','https://www.newswiretoday.com/news/186854/'),
 ('207','https://www.wedoany.com/'),
 ('53','https://www.bahrainairport.bh/corporate-portal/news/'),
 ('17','https://www.hermesairports.com/corporate/press-office/media-releases/hermes-airports-completes-phase-2-expansion-of-larnaca-airport'),
 ('8','https://www.ppa.gov.lb/en/tenders'),
 ('47','https://www.pif.gov.sa/en/our-investments/our-portfolio/king-salman-international-airport/'),
 ('70','https://dubaiairports.ae/corporate/our-story/dwc-dubai-world-central'),
 ('87','https://cama.gov.ye/en'),
]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe',headless=True,args=['--no-sandbox'])
 ctx=b.new_context(locale='en-US')
 for tag,u in urls:
  pg=ctx.new_page()
  try:
   pg.goto(u,wait_until='domcontentloaded',timeout=45000)
   t=pg.inner_text('body')
   print('\n\n===== ',tag,u,'|',pg.title()[:100],'| len',len(t))
   print(t[:2500].replace('\n',' | '))
   print('--- BHS links ---')
   for a in pg.query_selector_all('a'):
    h=a.get_attribute('href') or ''; tx=(a.inner_text() or '').strip().replace('\n',' ')
    if any(k in (tx+' '+h).lower() for k in ['baggage','bhs','carousel','conveyor','security','screening']):
     print(repr(tx[:100]),h[:160])
  except Exception as e: print('ERR',tag,type(e).__name__,e)
  finally: pg.close()
 b.close()
