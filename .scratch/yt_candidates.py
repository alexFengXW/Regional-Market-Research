import yt_dlp, json, re
queries=[
 'Smiths Detection airport CT scanner installation',
 'airport security checkpoint CT scanner installation 2026',
 'Nuctech airport security scanner',
 'Rapiscan airport security CT scanner',
 'airport automated tray return system',
 'airport security checkpoint expansion opening 2026',
]
bad=re.compile(r'\b(tsa rules|what can stay|tips|review|simulation|top 10|asmr|explained|how to|guide|packing|carry-on)\b',re.I)
good=re.compile(r'(airport|terminal|checkpoint|screening)',re.I)
sig=re.compile(r'(ct scanner|ct scan|x-ray|screening|security|checkpoint|tray return|deploy|install|upgrade|expansion|opens|opening)',re.I)
seen={}
with yt_dlp.YoutubeDL({'quiet':True,'no_warnings':True,'extract_flat':True}) as ydl:
 for q in queries:
  try:
   info=ydl.extract_info('ytsearch8:'+q,download=False)
  except Exception as e:
   print('QERR',q,e); continue
  for e in info.get('entries',[]):
   vid=e.get('id')
   if not vid or vid in seen: continue
   title=e.get('title') or ''
   if good.search(title) and sig.search(title) and not bad.search(title):
    seen[vid]={'id':vid,'title':title,'channel':e.get('channel'),'query':q}
print('candidates',len(seen),flush=True)
out=[]
with yt_dlp.YoutubeDL({'quiet':True,'no_warnings':True,'skip_download':True}) as ydl:
 for vid,base in seen.items():
  try:
   d=ydl.extract_info('https://www.youtube.com/watch?v='+vid,download=False)
  except Exception as e:
   print('DERR',vid,e); continue
  desc=(d.get('description') or '')[:1200]
  out.append({**base,'upload_date':d.get('upload_date'),'duration':d.get('duration'),'description':desc})
  print(vid,d.get('upload_date'),(d.get('title') or '')[:90],flush=True)
open('.scratch/yt-candidates.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
print('saved',len(out))
