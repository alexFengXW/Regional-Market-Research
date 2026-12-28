const $ = id => document.getElementById(id);
const page = document.body.dataset.page;
const data = window.__SNAPSHOT__;
const COUNTRIES = ['叙利亚','黎巴嫩','伊拉克','约旦','科威特','沙特阿拉伯','巴林','卡塔尔','阿联酋','阿曼','也门','土耳其'];
const BHS_PARTS = ['值机托运/自助托运','行李输送','分拣/转运','到达提取','安检/HBS/EDS','BRS/追踪','控制/集成','维保/升级'];
const PASSENGER_PARTS = ['安检区改造','随身行李 CT','安检机采购','安检门 / 人身检查','爆炸物痕量 / 液体检测','检查区升级','到达行李检查','安检系统集成','生物识别通行'];
const STAGE = {tracking:'持续跟进',planning:'规划中',awarded:'已授标',closed:'已截止',cancelled:'已取消',candidate:'聚合站线索 · 原站待核',open:'开放中',portal:'采购入口',source:'动态来源',background:'背景资料',monitor:'范围待核',delivered:'已交付',renewed:'维保续约',unknown:'待核实',outside_scope:'非目标标',verified:'可触达',project_showcase:'项目落地展示',project_interview:'项目访谈',product_demo:'设备演示'};
const TOPICS = [['news','今日要闻'],['all','观察入口'],['经济','经济统计'],['局势','政治局势'],['战略','发展战略'],['历史','历史资料'],['概况','国别概况']];
const esc = x => String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const REPORTED = (window.__SNAPSHOT__ && window.__SNAPSHOT__.reports && window.__SNAPSHOT__.reports.open_urls) || {};
const reported = url => REPORTED[url] || 0;
const reportBtn = (target,url,extra='') => { const n=reported(url); return `<button class="report-link${n?' flagged':''}" data-report="${esc(target)}" data-url="${esc(url)}" title="链接打不开或访问被拒时点这里反馈">${n?`已报告 ${n} 次`:'报告问题'}${extra}</button>`; };
const link = (url,label) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>` : '';
const date = x => x ? String(x).slice(0,10) : '未披露';
const today = data.server_date;
const isToday = x => Boolean(x && String(x).slice(0,10)===today);
function yearsBefore(iso,n){const [y,m,d]=String(iso).slice(0,10).split('-').map(Number);const yy=y-n;const dd=Math.min(d,new Date(yy,m,0).getDate());return `${yy}-${String(m).padStart(2,'0')}-${String(dd).padStart(2,'0')}`}
const RECENT_CUTOFF=yearsBefore(today,2);
const recentEvidence=x=>Boolean(x&&(x.published_at||x.source_published_at)&&String(x.published_at||x.source_published_at).slice(0,10)>=RECENT_CUTOFF);
const passesDateFilter=x=>$('date-filter')?.value!=='2y'||recentEvidence(x);
const items = kind => data.curated.filter(x=>x.kind===kind);
const resource = id => data.resources.find(x=>x.id===id);
const contacts = id => items('project_contact').filter(x=>x.linked_resource_id===id);
const portalUpdate = id => items('portal_update').find(x=>x.details.portal_resource_id===id);
const tenderAccess = id => (data.tender_access||[]).find(x=>x.resource_id===id);
const ACCESS_LABEL = {list:'公开列表可读',partial:'仅入口 / 部分',blocked:'本轮受限'};
const CHECK_LABEL = {targeted_readable:'专项核查可读',baseline:'首次入库核实',unchanged:'已核查无实质变化',changed:'发现实质变化',blocked:'访问受限',pending:'待核查'};
const bhsComponents = r => {try{return JSON.parse(r.bhs_components||'[]')}catch{return []}};
const thirdParty = r => /聚合|第三方/.test(r.source_type)||/tendersinfo|tendersontime|globaltenders|instantmarkets|tendersarabia|protenders/.test(r.url);
const international = r => r.source_type==='国际机构';
let track='bhs',view=page==='tenders'?'portals':page==='leads'?'projects':page==='economy'?'news':'projects',subtype='';
function metric(label,value,accent=false){return `<div class="metric ${accent?'accent':''}"><small>${esc(label)}</small><strong>${esc(value)}</strong></div>`}
function bhsProjectSignals(){
 const current=new Set(['planning','tracking','awarded','open','renewed','delivered','monitor']);
 const rows=[...items('lead_opportunity'),...items('tender_notice')].filter(x=>x.track==='bhs'&&recentEvidence(x)&&x.details.scope_grade==='explicit'&&current.has(x.effective_status||x.status));
 const unique=new Map();for(const x of rows)unique.set(x.details.project_key||x.item_key,x);return [...unique.values()];
}
function renderMetrics(){
 // The box row is gone; only the two numbers that change daily sit next to the
 // 今日更新 heading. Everything else moved into the one-line notice below.
 const notices=items('tender_notice');
 const openBhs=notices.filter(x=>x.status!=='outside_scope'&&x.details.scope_grade==='explicit'&&['bhs','passenger'].includes(x.track)&&(x.effective_status||x.status)==='open'&&x.details.official_notice_url&&x.details.deadline).length;
 const todayFeed=((data.feeds&&data.feeds[page])||data.today_feed||[]);
 const closedN=notices.filter(x=>x.status==='closed'&&x.details.scope_grade==='explicit').length;
 const todayN=page==='tenders'?todayFeed.filter(x=>x.status!=='closed').length:todayFeed.length;
 const todayLabel=page==='tenders'?'招标线索':'今日更新';
 $('today-summary').innerHTML=
  `<span class="sum"><small>${todayLabel}</small><b>${todayN}</b>条</span>`+
  `<span class="sum${openBhs?' accent':''}"><small>官方仍开放 BHS/旅检 标</small><b>${openBhs}</b>条</span>`+
  (page==='tenders'?`<span class="sum"><small>已截止（累计）</small><b>${closedN}</b>条</span>`:'');
}
function renderNotice(){/* 说明行已按要求移除，口径写进各区块标题与详情 */}
function spotCard(f){
 const tender=f.accent==='tender'||f.kind==='tender_notice';
 const ph=esc(String(f.country||'·').slice(0,2));
 const img=f.thumb?`<img loading="lazy" src="${esc(f.thumb)}" alt="${esc(f.country)} 来源配图" onerror="this.style.display='none'">`:`<span class="ph">${ph}</span>`;
 const plain=tender||page==='history';
 const media=plain?'':`<div class="spot-img">${img}${f.thumb_tile?'':`<span class="country-chip">${esc(f.country)}</span>`}</div>`;
 const cn=plain?`<span class="spot-cn">${esc(f.country)}</span>`:'';
 const tkey=String(f.key||'').slice(2);
 const isTracked=page==='tenders'&&((data.tracked)||[]).some(x=>x.item_key===tkey);
 const trackBtn=(page==='tenders'&&String(f.key||'').startsWith('c:'))
  ?`<button class="track-btn${isTracked?' done':''}" data-track-key="${esc(tkey)}"${isTracked?' disabled':''}>${isTracked?'已归档':'归档到跟踪'}</button>`:'';
 return `<article class="spot ${esc(f.accent||'news')}${plain?' no-img':''}">${media}<div class="spot-body"><div class="spot-tags">${cn}<span class="eyetag">${esc(f.label)}</span></div><h3>${esc(f.title)}</h3><p>${esc(f.note)}</p><div class="spot-foot">${link(f.url,f.cta)}${trackBtn}${reportBtn(f.key,f.url)}</div></div></article>`;
}
const TODAY_KEYS=new Set((data.today_feed||[]).map(f=>f.key));
function renderSpotlight(){
 const rawFeed=(data.feeds&&data.feeds[page])||data.today_feed||[];
 // 招标页今日区只放在招 / 新开公告；已截止与历史标在下方「具体公告」清单里按状态查看
 const feed=page==='tenders'?rawFeed.filter(x=>x.status!=='closed'):rawFeed;
 const SUB={home:'跨线索、招标与国别要闻',leads:'最新扩建、改造与翻新线索',tenders:'BHS 与旅客安检招标（聚合站线索，逐条回查官方入口）',economy:'区域内各国重要新闻',history:'近期装机与合同动态'};
 $('spotlight').hidden=false;
 $('spot-subtitle').textContent=feed.length?`${SUB[page]||'今日更新'} · 共 ${feed.length} 条 · 左右滑动查看更多`:'';
 const EMPTY={leads:'今日无新增扩建 / 翻新线索',tenders:'当前没有 BHS / 旅检招标线索',economy:'今日无重要新闻',history:'今日无新装机证据'};
 const emptyText=EMPTY[page]||'今日无行业讯息';
 $('spot-cards').innerHTML=feed.length?feed.map(spotCard).join(''):`<article class="spot-empty">${emptyText}</article>`;
 $('spot-cards').querySelectorAll('[data-track-key]').forEach(b=>b.onclick=()=>archiveItem(b.dataset.trackKey,b));
}
function renderVideo(){
 const show=page==='home'||((page==='leads'||page==='history')&&track==='passenger');
 $('video-section').hidden=!show;
 if(!show)return;
 const list=items('video').filter(x=>x.track==='passenger').sort((a,b)=>(b.first_seen||'').localeCompare(a.first_seen||'')||(b.published_at||'').localeCompare(a.published_at||''));
 $('video-count').textContent=list.length;
 $('video-cards').innerHTML=list.length?list.map(x=>{
  const d=x.details;
  const preview=d.thumbnail_url?`<img loading="lazy" src="${esc(d.thumbnail_url)}" alt="${esc(x.title)} 视频缩略图" onerror="this.style.display='none'">`:`<span class="poster">${esc(d.relevance_type||'公开视频')}<br>${esc(x.country)}</span>`;
  const evidence=d.project_url||d.evidence_urls?.[0]||x.source_url;
  return `<article class="video-card"><a class="frame" href="${esc(d.video_url||x.source_url)}" target="_blank" rel="noopener noreferrer">${preview}<span class="play" aria-hidden="true">▶</span></a><div class="info"><span class="eyetag">${esc(d.relevance_type||STAGE[x.status]||x.status)} · ${esc(x.country)}</span><h3>${esc(x.title)}</h3><p>${esc(d.publisher||'公开视频')} · 原站 ${esc(date(x.published_at))}</p><p>${esc(d.note)}</p><div class="video-links">${link(evidence,'项目/原始出处')} ${link(x.source_url,'视频页面')}</div></div></article>`;
 }).join(''):'<p class="spot-empty">暂无旅检视频线索。</p>';
 const dlg=$('video-dialog');
 if(dlg&&!dlg.dataset.bound){
  dlg.dataset.bound='1';
  $('video-close').onclick=()=>dlg.close();
  dlg.addEventListener('click',e=>{const r=dlg.getBoundingClientRect();
   if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dlg.close();});
 }
 $('video-open').onclick=()=>{if(list.length)dlg.showModal();};
}

// 同一个设备在多语种里写法不同：中文检索要能命中英文/阿语/法语等原文
const SEARCH_ALIASES=[
 {keys:['自动回框','回框','回筐','托盘回收','ars'],terms:['tray return','return system','tray handling','صواني','tepsi','δίσκ','retour des bacs','سینی']},
 {keys:['回框系统'],terms:['automated return system']}
];
function hitTerm(text,word){const t=(text||'').toLowerCase(),w=(word||'').toLowerCase();
 if(!w)return true;if(t.includes(w))return true;
 return SEARCH_ALIASES.some(g=>g.keys.some(k=>w.includes(k))&&g.terms.some(x=>t.includes(x.toLowerCase())))}
const PART_ALIASES={'值机托运/自助托运':['值机','自助托运','check-in','bag drop','柜台','值机岛'],'行李输送':['输送','conveyor','diverter','辊道','皮带','输送线'],'分拣/转运':['分拣','转运','sort','ICS','CrisBag','tilt-tray','cross-belt','make-up','早到','EBS'],'到达提取':['到达','提取','reclaim','claim','carousel','转盘'],'安检/HBS/EDS':['HBS','EDS','CBIS','托运安检','hold baggage'],'BRS/追踪':['BRS','追踪','Bag Manager'],'控制/集成':['控制','软件','SCADA','HLC'],'维保/升级':['维保','运维','维护','升级','O&M','maintenance'],'随身行李 CT':['手提行李','CTiX','随身行李'],'安检机采购':['手提行李X光','安检机','CBS']};
function trackStatus(x){return (x.details&&x.details.status)||x.status||''}
function archiveItem(key,btn){
 btn.disabled=true;btn.textContent='归档中…';
 fetch('/api/track',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({item_key:key})})
  .then(r=>r.ok?r.json():r.json().then(e=>Promise.reject(e)))
  .then(rec=>{
    data.tracked=data.tracked||[];
    if(!data.tracked.some(x=>x.item_key===key))data.tracked.unshift(rec);
    btn.textContent='已归档';btn.classList.add('done');btn.disabled=true;
    renderSpotlight();
    $('toast').textContent='已加入「招投标跟踪」（今日更新里保留到明天，之后只留在跟踪区）';
    setTimeout(()=>{$('toast').textContent=''},2200);
    renderTracking();
  })
  .catch(e=>{btn.disabled=false;btn.textContent='归档到跟踪';
    $('toast').textContent='归档失败：'+((e&&e.error)||'需要在本机服务下打开（python app.py serve）');
    setTimeout(()=>{$('toast').textContent=''},4200)});
}
function untrackItem(key,btn){
 btn.disabled=true;btn.textContent='移出中…';
 fetch('/api/untrack',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({item_key:key})})
  .then(r=>r.ok?r.json():r.json().then(e=>Promise.reject(e)))
  .then(()=>{data.tracked=(data.tracked||[]).filter(x=>x.item_key!==key);renderTracking()})
  .catch(()=>{btn.disabled=false;btn.textContent='移出跟踪'});
}
function renderTracking(){
 const box=$('tracking');if(!box)return;
 if(page!=='tenders'){box.hidden=true;return}
 box.hidden=false;
 const rows=data.tracked||[];
 options($('track-part'),[['','全部细分'],...Object.keys(PART_ALIASES).map(k=>[k,k])]);
 options($('track-stage'),[['','全部状态'],['open','开放中'],['tracking','跟踪中'],['closed','已截止'],['cancelled','已取消'],['candidate','待核实']]);
 options($('track-country'),[['','全部国家'],...COUNTRIES.map(c=>[c,c])]);
 const kind=$('track-kind').value,part=$('track-part').value,stage=$('track-stage').value,ctry=$('track-country').value,term=$('track-search').value.trim().toLowerCase();
 const list=rows.filter(x=>{
  if(kind&&x.track!==kind)return false;
  const st=trackStatus(x);
  if(stage&&st!==stage&&x.status!==stage)return false;
  if(part){
   const bag=((x.subtype||'')+' '+((x.details&&x.details.note)||'')+' '+((x.details&&x.details.components)||'')).replace(/\s+/g,'').toLowerCase();
   if(![part,...(PART_ALIASES[part]||[])].some(k=>bag.includes(String(k).replace(/\s+/g,'').toLowerCase())))return false;
  }
  if(ctry&&x.country!==ctry)return false;
  if(term&&!(`${x.title||''} ${x.country||''} ${(x.details&&x.details.note)||''} ${(x.details&&x.details.reference)||''}`.toLowerCase().includes(term)))return false;
  return true;
 });
 $('tracking-subtitle').textContent=rows.length
  ?`已归档 ${rows.length} 条 · 从「今日更新」卡片点「归档到跟踪」加入，默认 BHS 与旅检合并显示`
  :'还没有归档条目：在「今日更新」卡片上点「归档到跟踪」，项目会移到这里长期跟。';
 if(!rows.length){$('tracking-cards').innerHTML='<div class="no-results">暂无跟踪项目。</div>';return}
 $('tracking-cards').innerHTML=list.length?list.map(x=>{
  const d=x.details||{};const st=trackStatus(x);
  const dead=d.deadline?`<span>截止 ${esc(date(d.deadline))}</span>`:'';
  return `<article class="card tracked"><div class="tag-row"><span class="tag">${esc(x.country)}</span>`
   +`<span class="tag">${x.track==='passenger'?'旅检':'BHS'}</span>`
   +`<span class="tag stage ${esc(st)}">${esc(STAGE[st]||st||'跟踪中')}</span>`
   +`<span class="tag">归档 ${esc(date(x.tracked_at))}</span></div>`
   +`<h3>${link(x.source_url,x.title)}</h3><p class="summary">${esc(String((d&&d.note)||'').slice(0,180))}</p>`
   +`<div class="card-foot"><span>原站 ${esc(date(x.published_at))}</span>${dead}`
   +`<button data-detail="c:${esc(x.item_key)}">查看证据</button>`
   +`<button data-untrack="${esc(x.item_key)}">移出跟踪</button></div></article>`
 }).join(''):'<div class="no-results">当前筛选下没有跟踪项目。</div>';
 $('tracking-cards').querySelectorAll('[data-untrack]').forEach(b=>b.onclick=()=>untrackItem(b.dataset.untrack,b));
 bindDetails($('tracking-cards'));
}
function renderArchive(){
 const groups=(data.archives&&data.archives[page])||[];
 const box=$('archive'), list=$('archive-list');
 if(!box||!list) return;
 if(page==='tenders'){box.hidden=true;list.innerHTML='';return}
 box.hidden=false;
 const total=groups.reduce((n,g)=>n+g.count,0);
 const cnt=$('archive-count'); if(cnt) cnt.textContent=total;
 const sub=$('archive-subtitle');
 if(!groups.length){if(sub)sub.textContent='暂无往日更新：昨天及更早新进库的条目会沉到这里，按日期分组。';list.innerHTML='';return}
 if(sub)sub.textContent=`昨日及更早新进库 ${total} 条 · 分 ${groups.length} 天 · 只做留档，不再占今日更新`;
 list.innerHTML=groups.map(g=>{
  const rows=g.items.map(f=>`<div class="arch-row"><span class="cty">${esc(f.country)}</span>`
   +`<span class="ttl">${esc(f.title)}<em>${esc(f.label||'')}</em></span>`
   +`${f.url?`<a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">${esc(f.cta||'查看')} ↗</a>`:'<span></span>'}</div>`).join('');
  return `<div class="arch-day"><div class="arch-head"><b>${esc(g.date)}</b><span>${g.count} 条</span></div>${rows}</div>`;
 }).join('');
 const dlg=$('archive-dialog');
 if(dlg&&!dlg.dataset.bound){
  dlg.dataset.bound='1';
  $('archive-close').onclick=()=>dlg.close();
  dlg.addEventListener('click',e=>{const r=dlg.getBoundingClientRect();
   if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dlg.close();});
 }
 const btn=$('archive-open');
 if(btn)btn.onclick=()=>{if(groups.length)dlg.showModal();};
}
function pageRows(){return data.resources.filter(r=>r.section===({leads:'lead',tenders:'tender',economy:'economy'}[page]))}
function renderCountries(){
 const grid=$('country-grid');if(!['economy','history'].includes(page)){grid.hidden=true;return}
 grid.hidden=false;const selected=$('country').value;
 const iso=name=>((data.countries||[]).find(c=>c.name_zh===name)|| { }).iso||'';
 grid.innerHTML=COUNTRIES.map(c=>{const n=page==='history'?items('historical_project').filter(x=>x.country===c&&x.track===track).length:pageRows().filter(x=>x.country===c).length;const flag=iso(c)?`<img loading="lazy" src="thumbs/flags/${esc(iso(c))}.png" alt="">`:'';return `<button class="country-tile ${selected===c?'active':''}" data-country="${esc(c)}">${flag}<strong>${esc(c)}</strong><span class="n">${n||'—'}</span></button>`}).join('');
 grid.querySelectorAll('button').forEach(b=>b.onclick=()=>{$('country').value=b.dataset.country;renderBody()});
}
function renderTracks(){
 const el=$('track-tabs');el.hidden=!['leads','history'].includes(page);if(el.hidden)return;
 el.innerHTML=[['bhs','BHS · 行李系统'],['passenger','旅检 · 旅客安检']].map(([key,label])=>`<button data-track="${key}" class="${track===key?'active':''}" aria-pressed="${track===key}">${label}</button>`).join('');
 el.querySelectorAll('button').forEach(b=>b.onclick=()=>{track=b.dataset.track;subtype='';renderBody()});
}
function renderTabs(){
 let choices=[];
 if(page==='tenders'){
  const count=r=>pageRows().filter(viewMatch).length;
  options($('entry-filter'),[['portals',`全部招标入口（${pageRows().length}）`],['aggregators','第三方平台'],['official','政府 / 机场'],['development','国际机构']]);
  $('entry-filter').hidden=false;
  options($('entry-filter'),[['portals',`全部招标入口（${pageRows().length}）`],['aggregators','第三方平台'],['official','政府 / 机场'],['development','国际机构']]);
  $('entry-filter').value=view;
  $('view-tabs').hidden=true;$('view-tabs').innerHTML='';
  return;
 }
 $('entry-filter').hidden=true;
 if(page==='leads')choices=[['projects','项目机会'],['specialists','专业厂商'],['signals','机场动态入口']];
 if(page==='economy')choices=TOPICS;
 $('view-tabs').hidden=page==='history';
 $('view-tabs').innerHTML=choices.map(([key,label])=>`<button class="${view===key?'active':''}" data-view="${esc(key)}" aria-pressed="${view===key}">${esc(label)}</button>`).join('');
 $('view-tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{view=b.dataset.view;subtype='';renderBody()});
}
function renderSubtypes(){
 const show=page==='history'||page==='leads'&&view==='projects';const el=$('components');el.hidden=!show;if(!show)return;
 const parts=track==='bhs'?BHS_PARTS:PASSENGER_PARTS;
 el.innerHTML=[['','全部细分'],...parts.map(x=>[x,x])].map(([key,label])=>`<button class="${subtype===key?'active':''}" data-subtype="${esc(key)}">${esc(label)}</button>`).join('');
 el.querySelectorAll('button').forEach(b=>b.onclick=()=>{subtype=b.dataset.subtype;renderBody()});
}
function options(el,choices){const old=el.value;el.innerHTML=choices.map(([a,b])=>`<option value="${esc(a)}">${esc(b)}</option>`).join('');if(choices.some(x=>x[0]===old))el.value=old}
function renderFilters(){
 const title={leads:'可跟进项目',tenders:'招标网站目录',history:'已落地项目与历史授标',economy:view==='news'?'区域要闻 · 按国查看':view==='all'?'要闻与观察入口':'国家观察入口'};
 const sub={leads:'按方向与设备细分查找近两年项目；卡片显示公开业主联系渠道和下一步动作。',tenders:'按国家、入口类型与公开列表可读性筛选；每个入口显示本轮访问结果。',history:'供应商、总包、合同金额与备件字段按证据填写。',economy:view==='news'?'每条附原站配图，点标题看原文；跨国事件标「跨国动态」。':'统计机构与官方入口，按可读性与主题筛选。'};
 $('work-title').textContent=title[page];$('work-subtitle').textContent=sub[page];
 const stageChoices=page==='leads'&&view==='projects'?[['','全部阶段'],['tracking','持续跟进'],['planning','规划中'],['awarded','已授标'],['monitor','范围待核']]:page==='tenders'&&view==='notices'?[['','全部状态'],['open','开放中'],['closed','已截止'],['cancelled','已取消'],['candidate','聚合站待核']]:page==='tenders'?[['','全部访问状态'],['list','公开列表可读'],['partial','仅入口 / 部分'],['blocked','本轮受限']]:[['','全部阶段']];
 options($('stage-filter'),stageChoices);$('stage-filter').hidden=stageChoices.length===1;
 const hosts=[...new Set(pageRows().map(r=>{try{return new URL(r.url).hostname.replace(/^www\./,'')}catch{return ''}}))].filter(Boolean).sort();
 const sourceChoices=page==='tenders'&&view!=='notices'?[['','全部平台'],...hosts.map(h=>[h,h])]:[['','全部来源']];
 options($('source-filter'),sourceChoices);$('source-filter').hidden=sourceChoices.length===1;
 $('date-filter').hidden=!(page==='leads'&&view==='projects');
 $('sort').hidden=page==='history';
 $('search').placeholder=page==='economy'?'国家、事件、局势关键词':page==='history'?'机场、供应商、部件':'机场、项目、采购人或网站';
 $('list-hint').textContent=page==='tenders'&&view!=='notices'?'入口可读性是本轮快照，不等于已核实开放 BHS 标':page==='history'?'空白字段表示无可靠项目证据':page==='leads'?'监测入口不等于已确认 BHS 包件':'聚合站线索须回查原站';
}
function matches(item,keys){const term=$('search').value.trim().toLowerCase(),country=$('country').value,stage=$('stage-filter').value;
 if(country&&item.country!==country)return false;if(stage&&item.status!==stage&&item.stage!==stage)return false;
 const aliases={'值机托运/自助托运':['值机','自助托运','check-in'],'行李输送':['输送','conveyor'],'分拣/转运':['分拣','转运','sort','ICS','CrisBag'],'到达提取':['到达','提取','reclaim','carousel'],'安检/HBS/EDS':['HBS','EDS','托运安检'],'BRS/追踪':['BRS','追踪','Bag Manager'],'控制/集成':['控制','软件','SCADA','HLC'],'维保/升级':['维保','运维','维护','升级','O&M'],'随身行李 CT':['手提行李','CTiX','随身行李'],'安检机采购':['手提行李X光','安检机','CBS']};
 const parts=[item.subtype||'',...(item.parts||[])].join(' ').replace(/\s+/g,'').toLowerCase();
 if(subtype&&![subtype,...(aliases[subtype]||[])].some(p=>parts.includes(p.replace(/\s+/g,'').toLowerCase())))return false;
 return !term||term.split(/\s+/).every(word=>hitTerm(keys.filter(Boolean).join(' '),word));
}
function countryIso(name){const c=(data.countries||[]).find(v=>v.name_zh===name);return c?c.iso:''}
function flagThumb(name){const iso=countryIso(name);if(!iso)return '';return `<div class="card-thumb flagfull"><img loading="lazy" src="thumbs/flags/${esc(iso)}.png" alt="${esc(name)}国旗"></div>`}
function card(r){
 const tag=r.category==='招标'?STAGE[r.stage]:r.category;const isChanged=isToday(r.last_change_at),isNew=isToday(r.added_at)&&r.origin!=='首版';
 const contact=page==='leads'?contacts(r.id):[];const update=page==='tenders'?portalUpdate(r.id):null;const access=page==='tenders'?tenderAccess(r.id):null;
 let brief=page==='tenders'&&update?`<div class="portal-spot ${update.status==='outside_scope'?'outside':''}"><b>${esc(update.details.latest_title)}</b><span>${esc(update.details.note)}</span><br><small>原站 ${esc(date(update.published_at))} · 截止 ${esc(date(update.details.deadline))} · 观察 ${esc(date(update.observed_at))}</small> ${link(update.source_url,'该站条目')}</div>`:`<p class="summary">${esc(r.summary)}</p>`;
 if(access)brief=(update?brief:'')+`<p class="access-note">${esc(access.note)}</p>`;
 const sym=(page==='tenders'||page==='history')?'':flagThumb(r.country);
 return `<article class="card ${isChanged?'updated':isNew?'new':''}">${sym}<div class="tag-row"><span class="tag">${esc(r.country)}</span><span class="tag stage ${esc(r.stage)}">${esc(tag||'入口')}</span>${page==='tenders'?`<span class="tag">${thirdParty(r)?'第三方':international(r)?'国际机构':'官方 / 业主'}</span>${access?`<span class="tag access-${esc(access.status)}">${esc(ACCESS_LABEL[access.status])}</span>`:''}`:''}${isChanged?'<span class="tag change">今日更新</span>':''}</div><h3>${link(r.url,r.title)}</h3>${brief}${contact.length?`<div class="contact-line">可触达：${contact.map(c=>link(c.details.contact_url,c.details.organisation)).join(' · ')}</div>`:''}<div class="card-foot"><span>${page==='tenders'&&access?'入口审计 '+esc(date(access.observed_at)):'发布 '+esc(date(r.source_published_at))}</span><span>${page==='tenders'?'原站成功核查':'核查'} ${esc(date(r.checked_at))}</span><button data-detail="r:${r.id}">查看证据</button>${reportBtn('r:'+r.id,r.url)}</div></article>`;
}
function curatedCard(x){
 const d=x.details;const contactsFor=(d.contact_keys||[]).map(k=>items('project_contact').find(v=>v.item_key===k)).filter(Boolean);
 const contactLinks=contactsFor.map(c=>`${link(c.details.contact_url,c.details.organisation)}${c.details.email?` · <a href="mailto:${esc(c.details.email)}">${esc(c.details.email)}</a>`:''}${c.details.phone?` · <a href="tel:${esc(c.details.phone.replace(/[^+\d]/g,''))}">${esc(c.details.phone)}</a>`:''}`).join(' · ');
 const flagIso=((data.countries||[]).find(c=>c.name_zh===x.country)||{ }).iso;
 const clean=v=>esc(String(v||'').replace(/&nbsp;/g,' ').replace(/&amp;/g,'&').replace(/\s+/g,' ').trim());
 const thumb=(page==='tenders'||page==='history')?''
  : x.thumb
   ? `<div class="card-thumb"><img loading="lazy" src="${esc(x.thumb)}" alt="${esc(x.country)} 配图" onerror="this.parentNode.style.display='none'"></div>`
   : flagThumb(x.country);
 return `<article class="card ${isToday(x.published_at)?'updated':''} ${TODAY_KEYS.has(x.item_key)?'today':''}">${thumb}<div class="tag-row">${x.kind==='country_news'
  ? `<span class="tag">${esc(x.country)}</span><span class="tag">国别要闻</span>${d.cross_border?'<span class="tag change">跨国动态</span>':''}`
  : `<span class="tag">${esc(x.country)}</span><span class="tag">${(x.track||track)==='passenger'?'旅检':'BHS'}</span><span class="tag">${esc(x.subtype)}</span><span class="tag stage ${esc(x.effective_status||x.status)}">${esc(STAGE[x.effective_status||x.status]||x.effective_status||x.status)}</span>`}${isToday(x.published_at)?'<span class="tag change">原站今日发布</span>':''}${x.stale?`<span class="tag warn">证据 ${Math.round((x.evidence_age_days||0)/30)} 个月未更新</span>`:''}</div><h3>${link(x.source_url,x.title)}</h3><p class="summary">${clean(d.note)}</p>${contactLinks?`<div class="contact-line">公开触达：${contactLinks}</div>`:''}<div class="card-foot"><span>原站 ${esc(date(x.published_at))}</span>${x.kind==='tender_notice'?`<span>截止 ${esc(date(d.deadline))}</span>`:`<span>入库观察 ${esc(date(x.observed_at))}</span>`}<button data-detail="c:${esc(x.item_key)}">查看证据</button>${reportBtn('c:'+x.item_key,x.source_url)}</div></article>`;
}
function viewMatch(r){
 if(page==='leads')return view==='projects'?r.bhs_scope==='explicit':view==='specialists'?r.bhs_scope==='specialized':r.bhs_scope==='monitor';
 if(page==='tenders')return view==='portals'||view==='notices'?true:view==='aggregators'?thirdParty(r):view==='development'?international(r):!thirdParty(r)&&!international(r);
 return view==='all'||r.category===view;
}
function renderCards(){
 if(page==='history'){renderHistory();return}
 let rows=[];if(page==='leads'){
  const existing=pageRows().filter(viewMatch).filter(r=>view!=='projects'||track==='bhs');
  rows=existing.map(r=>({type:'resource',item:r}));
  if(view==='projects')rows.push(...items('lead_opportunity').filter(x=>x.track===track&&passesDateFilter(x)).map(x=>({type:'curated',item:x})));
 }else if(page==='tenders'){
  rows=pageRows().filter(r=>r.bhs_scope!=='explicit'&&viewMatch(r)).map(r=>({type:'resource',item:r}));
 }else if(page==='economy'&&view==='news')rows=items('country_news').filter(passesDateFilter).map(x=>({type:'curated',item:x}));
 else if(page==='economy'&&view==='all')rows=[...items('country_news').filter(passesDateFilter).map(x=>({type:'curated',item:x})),...pageRows().filter(viewMatch).map(r=>({type:'resource',item:r}))];
 else rows=pageRows().filter(viewMatch).map(r=>({type:'resource',item:r}));
 const source=$('source-filter').value;
 rows=rows.filter(({item:x,type})=>{
  if(source&&type==='resource'&&new URL(x.url).hostname.replace(/^www\./,'')!==source)return false;
  const parts=type==='resource'?bhsComponents(x):[];const subtypeValue=type==='curated'?x.subtype:'';
  return matches({country:x.country,stage:page==='tenders'&&type==='resource'?tenderAccess(x.id)?.status:x.stage,status:x.effective_status||x.status,subtype:subtypeValue,parts},[x.title,x.summary,x.url,x.source_url,x.country,x.subtype,x.details?.note,tenderAccess(x.id)?.note,...parts]);
 });
 if($('sort').value==='published')rows.sort((a,b)=>(b.item.source_published_at||b.item.published_at||'').localeCompare(a.item.source_published_at||a.item.published_at||''));
 else if($('sort').value==='checked')rows.sort((a,b)=>(b.item.checked_at||b.item.observed_at||'').localeCompare(a.item.checked_at||a.item.observed_at||''));
 else rows.sort((a,b)=>page==='tenders'&&view!=='notices'?({list:0,partial:1,blocked:2}[tenderAccess(a.item.id)?.status]??3)-({list:0,partial:1,blocked:2}[tenderAccess(b.item.id)?.status]??3):Number(isToday(b.item.last_change_at))-Number(isToday(a.item.last_change_at))||({tracking:0,planning:1,monitor:2,open:0,closed:3,awarded:4,portal:5}[a.item.stage||a.item.status]??5)-({tracking:0,planning:1,monitor:2,open:0,closed:3,awarded:4,portal:5}[b.item.stage||b.item.status]??5)||(b.item.source_published_at||b.item.published_at||'').localeCompare(a.item.source_published_at||a.item.published_at||''));
 $('results').textContent=`匹配 ${rows.length} 条`;
 $('cards').hidden=false;$('history-cards').hidden=true;$('cards').classList.toggle('econ',page==='economy');
 $('cards').innerHTML=rows.length?rows.map(({item,type})=>type==='resource'?card(item):curatedCard(item)).join(''):'<div class="no-results">当前筛选下没有经证据支持的条目；可切换方向或查看全部网站入口。</div>';
 bindDetails($('cards'));
}
function renderHistory(){
 const rows=items('historical_project').filter(x=>x.track===track).filter(x=>matches({country:x.country,stage:x.status,status:x.status,subtype:x.subtype,parts:[x.details.components||'']},[x.title,x.country,x.details.airport,x.details.supplier,x.details.components,x.details.main_contractor]));
 $('results').textContent=`${rows.length} 个证据案例 · ${new Set(rows.map(x=>x.country)).size} 国`;
 $('cards').hidden=true;$('history-cards').hidden=false;
 const selected=$('country').value;
 $('history-cards').innerHTML=rows.length?rows.map(x=>{const d=x.details;return `<article class="history-card"><div class="tag-row"><span class="tag">${esc(x.country)}</span><span class="tag">${esc(x.subtype)}</span><span class="tag stage">${esc(STAGE[x.status]||x.status)}</span></div><h3>${esc(x.title)}</h3><p>${esc(d.airport)}</p><dl><dt>供应商</dt><dd>${esc(d.supplier||'未确认')}</dd><dt>系统</dt><dd>${esc(d.components||'未公开')}</dd><dt>金额</dt><dd>${esc(d.amount||d.amount_scope||'未公开')}</dd><dt>备件</dt><dd>${esc(d.spares_supplier||'供应商待核')}</dd></dl>${link(x.source_url,'原始案例')} <button data-detail="c:${esc(x.item_key)}" class="close" style="float:none">证据链</button></article>`}).join(''):`<div class="no-results">${esc(selected||'当前方向')}尚无可核实的装机记录；不以其他机场或国家替代。</div>`;
 bindDetails($('history-cards'));
}
function bindDetails(container){container.querySelectorAll('[data-detail]').forEach(b=>b.onclick=()=>openDetail(b.dataset.detail))}
async function openDetail(key){
 let html='';if(key.startsWith('c:')){const x=data.curated.find(i=>i.item_key===key.slice(2));if(!x)return;const d=x.details;
  html=`<h2>${esc(x.title)}</h2><p>${esc(d.note||'')}</p><p><b>原站发布：</b>${esc(date(x.published_at))}　<b>记录观察：</b>${esc(date(x.observed_at))}</p>`;
  for(const [label,field] of [['采购人','buyer'],['编号','reference'],['截止日期','deadline'],['业主','owner'],['总包','main_contractor'],['供应商','supplier'],['细分设备','components'],['合同金额口径','amount_scope'],['备件供应商','spares_supplier'],['公开邮箱','email'],['公开电话','phone'],['下一步动作','follow_up_action'],['范围等级','scope_grade'],['访问说明','access_note']])if(d[field])html+=`<p><b>${label}：</b>${esc(Array.isArray(d[field])?d[field].join('、'):d[field])}</p>`;
  const contactRecords=(d.contact_keys||[]).map(k=>items('project_contact').find(i=>i.item_key===k)).filter(Boolean);
  if(contactRecords.length)html+=`<h3>公开触达</h3>${contactRecords.map(c=>`<p><b>${esc(c.details.organisation)}</b> · ${esc(c.details.role)}<br>${esc(c.details.note)}<br>${link(c.details.contact_url,'联系页面')} ${c.details.email?` · <a href="mailto:${esc(c.details.email)}">${esc(c.details.email)}</a>`:''}${c.details.phone?` · <a href="tel:${esc(c.details.phone.replace(/[^+\d]/g,''))}">${esc(c.details.phone)}</a>`:''}</p>`).join('')}`;
  html+=`<p>${link(x.source_url,'打开原始来源')} ${link(d.contact_url,'公开接洽入口')} ${link(d.video_url,'观看视频')}</p>`;
  if(d.evidence_urls?.length)html+=`<h3>交叉证据</h3>${d.evidence_urls.map((u,i)=>`<p>${link(u,'证据 '+(i+1))}</p>`).join('')}`;
 }else{const r=resource(Number(key.slice(2)));if(!r)return;html=`<h2>${esc(r.title)}</h2><p>${esc(r.summary)}</p><p>${esc(r.bhs_note||'')}</p><p><b>最近成功核查：</b>${esc(date(r.checked_at))}　<b>最近资源记录：</b>${esc(CHECK_LABEL[r.last_check_outcome]||r.last_check_outcome)}</p><p>${link(r.url,'打开来源')} ${link(r.evidence_url,'摘要证据')}</p>`;
  const audit=tenderAccess(r.id);if(audit)html+=`<h3>本轮招标入口可读性</h3><p><b>${esc(ACCESS_LABEL[audit.status])}</b> · ${esc(date(audit.observed_at))} · ${esc(audit.method)}</p><p>${esc(audit.note)}</p><p>${link(audit.evidence_url,'本轮入口证据')}</p>`;
  const c=contacts(r.id);if(c.length)html+=`<h3>公开触达</h3>${c.map(i=>`<p><b>${esc(i.details.role)}</b> · ${esc(i.details.organisation)}<br>${esc(i.details.note)}<br>${link(i.details.contact_url,'官网入口')} ${i.details.email?` · ${esc(i.details.email)}`:''}</p>`).join('')}`;
  if(location.protocol!=='file:'){try{const resp=await fetch('/api/history?resource_id='+r.id);if(resp.ok){const events=(await resp.json()).events;html+=`<h3>变更记录</h3>${events.slice(0,8).map(e=>`<div class="history-item">${esc(date(e.observed_at))} · ${esc(e.headline)} ${link(e.evidence_url,'证据')}</div>`).join('')}`}}catch(e){}}
 }
 $('detail-content').innerHTML=html;$('detail').showModal();
}

// ---- 链接问题反馈 -------------------------------------------------------
const REPORT_KEY='radar.reportQueue.v1';
const queue=()=>{try{return JSON.parse(localStorage.getItem(REPORT_KEY)||'[]')}catch{return []}};
const saveQueue=q=>localStorage.setItem(REPORT_KEY,JSON.stringify(q));
function toast(msg){const t=$('toast');if(!t)return;t.textContent=msg;t.classList.add('on');clearTimeout(t._t);t._t=setTimeout(()=>t.classList.remove('on'),3200)}
async function submitReport(payload){
 if(location.protocol==='file:'){const q=queue();q.push(payload);saveQueue(q);return {queued:true}}
 const r=await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 if(!r.ok)throw new Error('提交失败');
 return r.json();
}
async function flushQueue(){
 if(location.protocol==='file:')return;
 const q=queue();if(!q.length)return;const keep=[];
 for(const p of q){try{await submitReport(p)}catch{keep.push(p)}}
 saveQueue(keep);
 if(keep.length<q.length)toast(`已提交 ${q.length-keep.length} 条链接问题反馈`);
}
document.addEventListener('click',async e=>{
 const btn=e.target.closest('[data-report]');
 if(!btn)return;
 e.preventDefault();
 const form=$('report-form');
 form.dataset.target=btn.dataset.report;form.dataset.url=btn.dataset.url;
 $('report-url').textContent=btn.dataset.url;
 $('report-note').value='';
 $('report-dialog').showModal();
});
document.addEventListener('DOMContentLoaded',()=>{
 const form=$('report-form');
 if(!form)return;
 form.addEventListener('submit',async ev=>{
  ev.preventDefault();
  const payload={url:form.dataset.url,target:form.dataset.target,reason:$('report-reason').value,note:$('report-note').value.trim()};
  const btn=$('report-submit');btn.disabled=true;
  try{
   const res=await submitReport(payload);
   $('report-dialog').close();
   document.querySelectorAll(`[data-report="${CSS.escape(form.dataset.target)}"]`).forEach(b=>{b.classList.add('flagged');b.textContent='已反馈'});
   toast(res&&res.queued?'已记录在本机：用 python app.py serve 打开平台后会自动提交':'已提交，下次平台更新会重新核查该链接');
  }catch(err){toast('提交失败：'+(err.message||'请改用本地服务打开'))}
  btn.disabled=false;
 });
 $('report-cancel').onclick=()=>$('report-dialog').close();
 $('report-dialog').onclick=e=>{if(e.target===$('report-dialog'))$('report-dialog').close()};
 flushQueue();
});
function levelClass(l){const t=String(l||'');return /高/.test(t)?'high':/局部|中/.test(t)?'mid':''}
function renderEconBand(){
 const band=$('econ-band');if(!band)return;
 band.hidden=page!=='economy';if(page!=='economy')return;
 const cs=(data.countries||[]).filter(c=>c.metrics);
 const gdp=cs.reduce((a,c)=>a+(c.metrics.gdp_bn||0),0);
 const gs=cs.map(c=>c.metrics.growth).filter(v=>v!=null);
 const gavg=gs.length?gs.reduce((a,b)=>a+b,0)/gs.length:null;
 const risk=cs.filter(c=>c.metrics.risk==='high').length;
 $('k-count').textContent=cs.length;
 $('k-gdp').textContent=(gdp/1000).toFixed(2);
 $('k-growth').textContent=(gavg==null?'–':(gavg>0?'+':'')+gavg.toFixed(1)+'%');
 $('k-risk').textContent=risk;
 const max=Math.max(...cs.map(c=>c.metrics.gdp_bn||0),1);
 $('gdp-bars').innerHTML=cs.slice().sort((a,b)=>(b.metrics.gdp_bn||0)-(a.metrics.gdp_bn||0)).map(c=>{
  const v=c.metrics.gdp_bn||0;
  return `<div class="gbar ${esc(c.metrics.risk)}"><span class="nm">${esc(c.name_zh)}</span><span class="track"><i style="width:${Math.max(2,Math.round(v/max*100))}%"></i></span><b>${v>=1000?(v/1000).toFixed(1)+'k':Math.round(v)}</b></div>`;
 }).join('');
}
function renderAirportDownload(){
 const box=$('airport-download');if(!box)return;
 box.hidden=page!=='economy';
}
function countryCardsHTML(){
 const RISK={high:'高风险',mid:'局部风险',low:'总体稳定'};
 const num=(v,d=1)=>v==null?'–':(Math.round(v*Math.pow(10,d))/Math.pow(10,d)).toLocaleString('en-US');
 const cap=v=>String(v||'').split(/[（(]/)[0].trim();
 return (data.countries||[]).map(function(c){
  const m=c.metrics||{},g=m.growth;
  return '<a class="ccard" href="country-'+esc(c.iso)+'.html">'
   +'<div class="ccard-top"><img loading="lazy" src="thumbs/flags/'+esc(c.iso)+'.png" alt="'+esc(c.name_zh)+'国旗">'
   +'<div><b>'+esc(c.name_zh)+'</b><small>'+esc(c.name_en||'')+' · '+esc(cap(c.capital)||'待核实')+'</small></div></div>'
   +'<div class="ccard-nums">'
   +'<div><small>GDP</small><b>'+num(m.gdp_bn,0)+'</b><i>十亿美元</i></div>'
   +'<div><small>人均</small><b>'+num(m.gdp_pc?m.gdp_pc/1000:null,1)+'</b><i>万美元</i></div>'
   +'<div><small>增速</small><b class="'+(g==null?'':g>=0?'up':'down')+'">'+(g==null?'–':(g>0?'+':'')+g.toFixed(1))+'</b><i>%</i></div>'
   +'</div>'
   +'<div class="ccard-foot"><span class="risk '+esc(m.risk||'')+'">'+esc(RISK[m.risk]||c.security_level||'待核实')+'</span><span>国别专页 →</span></div></a>';
 }).join('');
}
function renderCountryProfiles(){
 const box=$('country-profiles');if(!box)return;
 box.hidden=page!=='economy';
 if(page!=='economy')return;
 $('country-cards').innerHTML=countryCardsHTML();
}
function renderHomeCountryProfiles(){
 const box=$('home-country-profiles');if(!box)return;
 if(page!=='home'){box.hidden=true;return}
 box.hidden=false;
 const grid=$('home-country-cards');
 if(grid&&!grid.innerHTML) grid.innerHTML=countryCardsHTML();
}

/* ===== 业主表 / owners ===== */
const OW = (window.__OWNERS__||[]);
const FLAG = {sa:'sa',ae:'ae',qa:'qa',kw:'kw',bh:'bh',om:'om',jo:'jo',lb:'lb',sy:'sy',iq:'iq',ye:'ye',tr:'tr'};
const TYPE = {centre:'协'};
function owFlag(iso){ return `<img class="ow-flag" src="thumbs/flags/${FLAG[iso]||iso}.png" alt="">`; }
function owTypeCls(t){
  if(t.indexOf('控股')>=0) return 'group';
  if(t.indexOf('监管')>=0) return 'reg';
  return '';
}
function owRoleBadge(r){
  const M={owner:['业主','owner'],holding:['控股','group'],state_direct:['主管局直营','direct'],military:['军方','mil'],regulator:['监管/平台','reg']};
  const x=M[r]||[r,'reg'];
  return `<span class="ow-role ${x[1]}">${x[0]}</span>`;
}
const CONF_LABEL={A:'官方页/公告',B:'权威媒体',C:'商业库/二手',I:'内部名单核对'};
function liBtn(u){return u?`<a class="pp-li" href="${esc(u)}" target="_blank" rel="noopener noreferrer" title="${esc(u)}">LinkedIn ↗</a>`:''}
function peopleCell(o){
  const ps=o.people||[];
  if(!ps.length){
    const hint=/CEO 席位空缺/.test(o.note||'')?'<div class="ow-none">CEO 席位空缺，走 COO 办公室</div>':'';
    return `<div class="ow-people"><span class="ow-none">无具名决策人</span>${hint}</div>`;
  }
  const chips=ps.slice(0,2).map(q=>`<span class="ow-pchip">${esc(q.person)}<em>${esc(q.title_zh||'')}</em></span>`).join('');
  return `<div class="ow-people"><span class="ow-pcount">${ps.length}</span>位${ps.length>2?'<span class="ow-none">（含采购）</span>':''}<br>${chips}
   <button class="ow-pbtn" data-people="${esc(o.slug)}">查看全部 ${ps.length} 人 →</button></div>`;
}
function owStanceCell(o){
  if(!o.stance_tag) return '<span class="ow-none">—</span>';
  return `<span class="ow-stance st-${esc(o.stance_tag)}">${esc(o.stance_tag)}</span>${o.stance?`<span class="ow-stance-txt">${esc(o.stance)}</span>`:''}`;
}
function owRow(o){
  const codes = (o.airports||[]);
  const shown = codes.slice(0,12).map(c=>`<span class="ow-code">${esc(c)}</span>`).join('');
  const more = codes.length>12?`<span class="ow-code more">+${codes.length-12}</span>`:'';
  const logo = o.logo? `<img src="${esc(o.logo)}" alt="${esc(o.name_zh)}">` : '<span class="ow-none">无图</span>';
  const mails = (o.emails||[]).map(m=>`<div><span class="lbl">邮箱</span><a class="mail" href="mailto:${esc(m)}">${esc(m)}</a></div>`).join('');
  const phones = (o.phones||[]).map(t=>`<div><span class="lbl">电话</span><a href="tel:${esc(t)}">${esc(t)}</a></div>`).join('');
  const fax = (o.fax||[]).map(t=>`<div><span class="lbl">传真</span>${esc(t)}</div>`).join('');
  const home = o.site? `<div><span class="lbl">官网</span><a href="${esc(o.site)}" target="_blank" rel="noopener">${esc(o.site.replace(/^https?:\/\//,'').replace(/\/$/,'').slice(0,40))}</a></div>`:'';
  const curl = (o.contact_url && o.contact_url!==o.site)? `<div><span class="lbl">联系页</span><a href="${esc(o.contact_url)}" target="_blank" rel="noopener">${esc(o.contact_url.replace(/^https?:\/\//,'').slice(0,40))}</a></div>`:'';
  const proc = o.procurement? `<div><span class="lbl">采购</span><a class="proc" href="${esc(o.procurement)}" target="_blank" rel="noopener">${esc(o.procurement.replace(/^https?:\/\//,'').slice(0,42))}</a></div>`:'';
  const addr = o.address? `<div class="ow-addr"><span class="lbl">地址</span>${esc(o.address.slice(0,80))}</div>`:'';
  return `<tr>
<td><div class="ow-owner"><div class="ow-logo">${logo}</div><div class="ow-name"><b>${esc(o.name_zh)}</b><small>${esc(o.name_en)}</small></div></div>${o.note?`<div class="ow-note" title="${esc(o.note)}">${esc(o.note)}</div>`:''}</td>
<td>${owFlag(o.iso)}<span class="ow-cty">${esc(o.country)}</span><div>${owRoleBadge(o.role)}</div><div><span class="ow-type ${owTypeCls(o.type)}">${esc(o.type)}</span></div></td>
<td class="ow-apts"><span class="ow-count">${o.airport_count||0}</span>${o.airport_count?` 座<div class="ow-codes">${shown}${more}</div>`:'<div class="ow-none">不直接持有机场</div>'}</td>
<td>${peopleCell(o)}</td>
<td><div class="ow-touch">${home}${curl}${proc}${mails}${phones}${fax}${addr}${(!mails&&!phones&&!proc)?'<div class="ow-none">无公开邮箱/电话 · 只能走官网联系表单</div>':''}</div></td>
<td>${owStanceCell(o)}</td></tr>`;
}
function owCard(o){
  const logo=o.logo?`<div class="ow-logo"><img src="${esc(o.logo)}" alt=""></div>`:'';
  const codes=(o.airports||[]).slice(0,18).map(c=>`<span class="ow-code">${esc(c)}</span>`).join('');
  const mails=(o.emails||[]).map(m=>`<a class="mail" href="mailto:${esc(m)}">${esc(m)}</a>`).join('<br>');
  return `<article class="ow-card">${logo}<h3>${esc(o.name_zh)}</h3><p class="sub">${esc(o.name_en)}</p>
  <div class="ow-touch"><div>${owFlag(o.iso)}${esc(o.country)} · <span class="ow-count">${o.airport_count||0}</span> 座</div>
  <div class="ow-codes">${codes}</div>
  <div><a href="${esc(o.site)}" target="_blank" rel="noopener">官网 ↗</a></div>${mails}</div></article>`;
}
function owFilter(){
  const q=($('ow-search').value||'').trim().toLowerCase();
  const c=$('ow-country')?$('ow-country').value:'', t=$('ow-type')?$('ow-type').value:'';
  const st=$('ow-stance')?$('ow-stance').value:'', srt=$('ow-sort')?$('ow-sort').value:'apts';
  let rows=OW.filter(o=>{
    if(c && o.country!==c) return false;
    if(t && o.type!==t) return false;
    if(st && (o.stance_tag||'')!==st) return false;
    if(!q) return true;
    const hay=[o.name_zh,o.name_en,o.country,o.type,o.role,o.address,o.stance,o.note,(o.airports||[]).join(' '),(o.airport_list||[]).join(' '),(o.emails||[]).join(' '),(o.phones||[]).join(' '),o.site,o.procurement,(o.people||[]).map(x=>[x.person,x.title_zh,x.title,x.email,x.linkedin].join(' ')).join(' ')].join(' ').toLowerCase();
    return hay.indexOf(q)>=0;
  });
  if(srt==='name') rows.sort((a,b)=>a.name_zh.localeCompare(b.name_zh,'zh'));
  else if(srt==='country') rows.sort((a,b)=>a.country.localeCompare(b.country,'zh')||b.airport_count-a.airport_count);
  else if(srt==='people') rows.sort((a,b)=>((b.people||[]).length-(a.people||[]).length)||(b.airport_count-a.airport_count));
  else { const ORD={owner:0,holding:1,state_direct:2,military:3,regulator:4};
    rows.sort((a,b)=>((ORD[a.role]??9)-(ORD[b.role]??9))||(b.airport_count-a.airport_count)||a.name_zh.localeCompare(b.name_zh,'zh')); }
  const tb=$('ow-body'); if(tb) tb.innerHTML=rows.map(owRow).join('')||'<tr><td colspan="6" class="ow-none">没有匹配的实体</td></tr>';
  if(tb) tb.querySelectorAll('[data-people]').forEach(b=>b.onclick=()=>openPeople(b.dataset.people));
  const cd=$('ow-cards'); if(cd) cd.innerHTML=rows.map(owCard).join('');
  const total=rows.reduce((n,o)=>n+(o.airport_count||0),0);
  const owners=rows.filter(o=>o.role==='owner').length;
  const cnt=$('ow-count'); if(cnt) cnt.textContent=`${rows.length} 个实体（其中业主 ${owners} 家）· 覆盖 ${total} 座机场`;
  renderOwnerStats(rows);
}
function renderOwnerStats(rows){
  const box=$('ow-stats'); if(!box) return;
  const all=rows.reduce((a,o)=>a.concat((o.people||[]).map(q=>({q,o})),[]),[]);
  const li=all.filter(x=>x.q.linkedin).length, mail=all.filter(x=>x.q.email).length, ph=all.filter(x=>x.q.phone).length;
  const apts=rows.reduce((n,o)=>n+(o.airport_count||0),0);
  const tag=n=>rows.filter(o=>o.stance_tag===n).length;
  const kpi=(label,val,sub,accent)=>`<div class="ow-stat${accent?' accent':''}"><small>${esc(label)}</small><b>${esc(val)}</b><i>${esc(sub)}</i></div>`;
  box.innerHTML=[
    kpi('业主 / 实体',rows.length,`业主 ${rows.filter(o=>o.role==='owner').length} · 控股 1 · 直营 ${rows.filter(o=>o.role==='state_direct').length} · 监管 ${rows.filter(o=>o.role==='regulator').length}`),
    kpi('覆盖机场',apts,'座'),
    kpi('具名决策人',all.length,`最高决策 ${all.filter(x=>/最高决策/.test(x.q.tier||'')).length} · 采购 ${all.filter(x=>/采购/.test(x.q.title_zh||'')||x.q.tier==='采购').length}`,true),
    kpi('LinkedIn',li,`占具名 ${all.length?Math.round(li/all.length*100):0}%`),
    kpi('可用邮箱',mail,ph?`电话 ${ph}`:'电话未收录'),
    kpi('跟进分布',`客户 ${tag('客户')}`, `推进 ${tag('推进')} · 观察 ${tag('观察')} · 锁定 ${tag('锁定')} · 机会 ${tag('机会')}`)
  ].join('');
  const n=$('ow-pp-all-n'); if(n) n.textContent=all.length;
}
function personCard(q,owner,withOwner){
  const mail=q.email?`<div class="pp-row"><span class="lbl">邮箱</span><a href="mailto:${esc(q.email)}">${esc(q.email)}</a></div>`:'';
  const tel=q.phone?`<div class="pp-row"><span class="lbl">电话</span><a href="tel:${esc(String(q.phone).replace(/[^+\d]/g,''))}">${esc(q.phone)}</a></div>`:'';
  return `<article class="pp-card${/最高决策/.test(q.tier||'')?' own':''}">
   <div class="pp-name">${esc(q.person)}${q.alias?`<span>亦作 ${esc(q.alias)}</span>`:''}</div>
   <div class="pp-title">${esc(q.title_zh||q.title||'')}${withOwner&&owner?` · ${esc(owner.name_zh)}`:''}</div>
   ${mail}${tel}
   <div class="pp-row"><span class="lbl">LinkedIn</span>${q.linkedin?liBtn(q.linkedin):'<span class="ow-none">未收录</span>'}</div>
   <div class="pp-tags"><span class="pp-tag">${esc(q.tier||'成员')}</span><span class="pp-tag conf-${esc(q.conf||'')}">信度 ${esc(q.conf||'—')} ${esc(CONF_LABEL[q.conf]||'')}</span>${q.date?`<span class="pp-tag">${esc(q.date)}</span>`:''}</div>
   ${q.note?`<div class="pp-note">${esc(q.note)}</div>`:''}
  </article>`;
}
function openPeople(slug){
  const o=OW.find(x=>x.slug===slug); if(!o) return;
  const ps=o.people||[];
  const dlg=$('people-dialog'), box=$('people-content');
  const li=ps.filter(q=>q.linkedin).length, mail=ps.filter(q=>q.email).length;
  box.innerHTML=`<h2>${esc(o.name_zh)} · 决策人</h2>
   <p class="pp-sub">${esc(o.name_en)} · ${esc(o.country)} · ${esc(o.type)} · ${esc(o.stance_tag||'未标注')}</p>
   <div class="pp-kpis"><span class="pp-kpi"><b>${ps.length}</b>位具名</span><span class="pp-kpi"><b>${li}</b>条 LinkedIn</span><span class="pp-kpi"><b>${mail}</b>个邮箱</span>${o.stance?`<span class="pp-kpi"><b>判断</b>${esc(o.stance)}</span>`:''}</div>
   ${ps.length?`<div class="pp-grid">${ps.map(q=>personCard(q,o,false)).join('')}</div>`:'<div class="pp-empty">该实体暂无具名决策人；联系方式见业主行的官网与采购入口。</div>'}
   ${o.stance?`<div class="pp-note">跟进判断（2026-12-28 领导批注）：${esc(o.stance)}</div>`:''}`;
  dlg.showModal();
}
function openPeopleAll(){
  const dlg=$('people-dialog'), box=$('people-content');
  const all=[]; OW.forEach(o=>(o.people||[]).forEach(q=>all.push({q,o})));
  const li=all.filter(x=>x.q.linkedin).length, mail=all.filter(x=>x.q.email).length;
  const conf=n=>all.filter(x=>(x.q.conf||'')===n).length;
  const byCountry={}; all.forEach(x=>{(byCountry[x.o.country]=byCountry[x.o.country]||[]).push(x)});
  const order=Object.keys(byCountry).sort((a,b)=>COUNTRIES.indexOf(a)-COUNTRIES.indexOf(b));
  box.innerHTML=`<h2>决策人总览</h2>
   <p class="pp-sub">覆盖 ${Object.keys(byCountry).length} 国 ${OW.length} 个实体；信度 A=官网/官方公告，B=权威媒体，C=商业库/二手，I=内部名单核对 2026-12-28。未公开的个人手机与私人邮箱不填。</p>
   <div class="pp-kpis"><span class="pp-kpi"><b>${all.length}</b>位具名</span><span class="pp-kpi"><b>${li}</b>条 LinkedIn</span><span class="pp-kpi"><b>${mail}</b>个邮箱</span><span class="pp-kpi"><b>${conf('A')}</b>信度 A</span><span class="pp-kpi"><b>${conf('I')}</b>内部名单</span></div>
   ${order.map(c=>`<div class="pp-owner-h">${esc(c)} · ${byCountry[c].length} 位</div><div class="pp-grid">${byCountry[c].map(x=>personCard(x.q,x.o,true)).join('')}</div>`).join('')}`;
  dlg.showModal();
}
function renderOwners(){
  const box=$('owners-section'); if(!box) return;
  if(page!=='owners'){box.hidden=true;const f=$('owner-flow');if(f)f.hidden=true;return;}
  box.hidden=false;
  ['spotlight','video-section','archive','home-country-profiles','country-profiles','tracking','econ-band'].forEach(id=>{const n=$(id); if(n) n.hidden=true;});
  if(!box.dataset.init){
    const cs=[...new Set(OW.map(o=>o.country))];
    $('ow-country').innerHTML='<option value="">全部国家</option>'+cs.map(c=>`<option>${esc(c)}</option>`).join('');
    const ts=[...new Set(OW.map(o=>o.type))];
    $('ow-type').innerHTML='<option value="">全部类型</option>'+ts.map(t=>`<option>${esc(t)}</option>`).join('');
    const ss=['客户','推进','观察','机会','锁定','中央机构','外围'];
    $('ow-stance').innerHTML='<option value="">全部跟进判断</option>'+ss.map(t=>`<option>${esc(t)}（${OW.filter(o=>o.stance_tag===t).length}）</option>`).join('');
    ['ow-search','ow-country','ow-type','ow-stance','ow-sort'].forEach(id=>$(id).addEventListener(id==='ow-search'?'input':'change',owFilter));
    box.dataset.init='1';
  }
  const allBtn=$('ow-pp-all'); if(allBtn) allBtn.onclick=openPeopleAll;
  owFilter();
  renderOwnerFlow();
}
function renderOwnerFlow(){
  const holder=$('owner-flow'); if(!holder) return;
  holder.hidden=false;
  const rows=[...items('lead_opportunity'),...items('tender_notice')].filter(passesDateFilter)
    .sort((a,b)=>String(b.published_at||'').localeCompare(String(a.published_at||'')));
  const box=$('flow-cards');
  if(box) box.innerHTML=rows.length?rows.slice(0,48).map(curatedCard).join(''):'<div class="flow-empty">当前来源未采到近两年的 BHS / 旅检项目机会与招标公告；各国招标入口见业主行「联系与采购通道」。</div>';
  const sum=$('flow-summary');
  if(sum) sum.innerHTML=`<span class="sum">线索 <b>${items('lead_opportunity').length}</b></span><span class="sum">招标 <b>${items('tender_notice').length}</b></span><span class="sum accent">近两年 <b>${rows.length}</b></span>`;
}
function renderBody(){renderTracks();renderTabs();renderSubtypes();renderFilters();renderCountries();renderVideo();renderCards();renderTracking()}
function setup(){
 document.querySelectorAll('[data-nav]').forEach(a=>{if(a.dataset.nav===page)a.classList.add('current')});
 const asof=$('asof'); if(asof) asof.textContent=`快照 ${date(data.generated_at)} · 北京时间`;
 const ownPage = page==='owners';
 $('workbench').hidden=page==='home'||ownPage;
 if(ownPage){ ['spotlight','video-section','archive','home-country-profiles','country-profiles','tracking','econ-band'].forEach(id=>{const n=$(id); if(n) n.hidden=true;}); }
 const pd=$('people-close'); if(pd) pd.onclick=()=>$('people-dialog').close();
 const pdg=$('people-dialog'); if(pdg) pdg.onclick=e=>{if(e.target===pdg)pdg.close()};
 if(page!=='home'&&!ownPage){
  options($('country'),[['','全部国家'],...COUNTRIES.map(c=>[c,c]),['跨区域','跨区域']]);
  ['search','country','stage-filter','source-filter','date-filter','sort'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',()=>{if(id==='country')renderCountries();renderCards()}));
  if(page==='tenders'){
   $('entry-filter').addEventListener('change',()=>{view=$('entry-filter').value;renderCards()});
   ['track-search','track-kind','track-part','track-stage','track-country'].forEach(id=>$(id).addEventListener(id==='track-search'?'input':'change',renderTracking));
  }
 }
 $('close-detail').onclick=()=>$('detail').close();$('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
 renderMetrics();renderNotice();renderEconBand();renderAirportDownload();renderSpotlight();renderCountryProfiles();renderHomeCountryProfiles();if(page==='home')renderVideo();
 renderArchive();if(page!=='home'&&page!=='owners')renderBody();renderOwners();
}
setup();
if(location.protocol!=='file:')fetch('/api/state',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(x=>{if(!x)return;Object.assign(data,x);setup()}).catch(()=>{});
