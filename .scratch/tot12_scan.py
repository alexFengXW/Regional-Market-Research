from playwright.sync_api import sync_playwright
import json,re,datetime
countries={'SA':('沙特阿拉伯','103514'),'AE':('阿联酋','103517'),'QA':('卡塔尔','103513'),'KW':('科威特','103509'),'BH':('巴林','103503'),'OM':('阿曼','103512'),'JO':('约旦','103508'),'LB':('黎巴嫩','103510'),'IQ':('伊拉克','103506'),'SY':('叙利亚','103515'),'CY':('塞浦路斯','103504'),'YE':('也门','103518')}
terms=['baggage','airport','security screening','x-ray','carousel']
key=re.compile(r'baggage|bhs|carousel|conveyor|eds|hold baggage|checked baggage|security screening|x-?ray|screening|baggage claim|baggage handling',re.I)
H={'Referer':'https://www.tendersontime.com/ai/tender-search','X-Requested-With':'XMLHttpRequest','Origin':'https://www.tendersontime.com'}
rows={}
with sync_playwright() as p:
 b=p.chromium.connect_over_cdp('http://127.0.0.1:9333'); ctx=b.contexts[0]
 for code,(cn,rid) in countries.items():
  for term in terms:
   d={'searchType':'1','mainsearch':'','tendersaction':'FilterTenders','region[]':rid,'status':'1','purchasername':'','keyword':term,'postingfrom':'','postingto':'','deadlinefrom':'','deadlineto':'','startpage':'1','per_page':'250','order_by':'Posting_Date DESC'}
   try:
    r=ctx.request.post('https://www.tendersontime.com/Ai/getfilterTender',form=d,headers=H)
    arr=json.loads(r.text().lstrip()).get('searchdata') or []
   except Exception as e:
    print('ERR',code,term,e); continue
   n=0
   for x in arr:
    if x.get('Purchaser_Country_Id')!=code: continue
    title=x.get('Tender_Summery') or ''
    if not key.search(title): continue
    i=str(x.get('id')); n+=1
    if i not in rows:
     rows[i]={'id':i,'country':cn,'code':code,'title':title,'deadline':x.get('Bid_Deadline_1'),'posting':(x.get('Posting_Date') or '')[:10],'url':x.get('Tender_url'),'query':term}
   print(code,cn,term,'api',len(arr),'matched',n,flush=True)
json.dump(list(rows.values()),open('.scratch/tot12-2026-12-12.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('TOTAL',len(rows))
