from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json,re,time
countries={'SA':('沙特阿拉伯','103514'),'AE':('阿联酋','103517'),'QA':('卡塔尔','103513'),'KW':('科威特','103509'),'BH':('巴林','103503'),'OM':('阿曼','103512'),'JO':('约旦','103508'),'LB':('黎巴嫩','103510'),'IQ':('伊拉克','103506'),'SY':('叙利亚','103515'),'CY':('塞浦路斯','103504'),'YE':('也门','103518')}
terms=['baggage','BHS','carousel','conveyor','EDS','checked baggage','hold baggage','baggage handling','security screening','x-ray','explosive detection','screening']
pos=re.compile(r'baggage|bhs|carousel|conveyor|checked baggage|hold baggage|explosive detection|security screening|airport security|terminal security|baggage claim',re.I)
neg=re.compile(r'hospital|medical|health|dental|blood|tuberculosis|virus|laboratory|pharmacy|clinic|university|school|vehicle|truck|road|water|electric|power line|printer|paper|food|furniture|cleaning|landscap|irrigation|fodder|seed|textile|clothing|mattress|tablet|computer|software|game food',re.I)
H={'Referer':'https://www.tendersontime.com/advance-search/','X-Requested-With':'XMLHttpRequest','Origin':'https://www.tendersontime.com'}
rows={}; summary=[]
with sync_playwright() as p:
 b=p.chromium.connect_over_cdp('http://127.0.0.1:9333'); ctx=b.contexts[0]
 for code,(cn,rid) in countries.items():
  for term in terms:
   d={'totno':'','docrefno':'','region[]':rid,'competition':'','postingdatefrom':'','postingdateto':'','datefrom':'','dateto':'','purchasername':'','status':'1','keywords':term,'excludekeywords':'','page':'1','orderBy':'id','shortBy':'desc','perPage':'100','cpv':'','category':''}
   try:
    r=ctx.request.post('https://www.tendersontime.com/ApiTenders/getsearchTender',form=d,headers=H,timeout=30000)
    j=json.loads(r.text().lstrip()); total=j.get('totalFound') or 0
   except Exception as e:
    print('ERR',code,term,str(e)[:80],flush=True); summary.append([code,term,'ERR']); continue
   summary.append([code,term,total])
   if not total: continue
   soup=BeautifulSoup(j.get('table',''),'html.parser')
   for tr in soup.select('tbody tr') or soup.select('tr'):
    tds=tr.select('td')
    if len(tds)<4: continue
    title=tds[1].get_text(' ',strip=True); link=tr.select_one('a[href*="tenders-details"]')
    if not link: continue
    url=link.get('href')
    if not pos.search(title) or neg.search(title): continue
    i=url.rstrip('/').split('-')[-1]
    rows[i]={'id':i,'country':cn,'code':code,'title':title,'posting':tds[2].get_text(' ',strip=True),'deadline':tds[3].get_text(' ',strip=True),'url':url,'query':term}
   print(code,cn,term,'total',total,'kept',len(rows),flush=True)
json.dump(list(rows.values()),open('.scratch/tot12-adv-2026-12-12.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
json.dump(summary,open('.scratch/tot12-adv-summary.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('TOTAL',len(rows))
