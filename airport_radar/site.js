const $ = id => document.getElementById(id);
const page = document.body.dataset.page;
const data = window.__SNAPSHOT__;
const COUNTRIES = ['叙利亚','黎巴嫩','塞浦路斯','伊拉克','约旦','科威特','沙特阿拉伯','巴林','卡塔尔','阿联酋','阿曼','也门'];
const BHS_PARTS = ['值机托运/自助托运','行李输送','分拣/转运','到达提取','安检/HBS/EDS','BRS/追踪','控制/集成','维保/升级'];
const PASSENGER_PARTS = ['安检区改造','随身行李 CT','安检机采购','安检门 / 人身检查','爆炸物痕量 / 液体检测','检查区升级','到达行李检查','安检系统集成','生物识别通行'];
const STAGE = {tracking:'持续跟进',planning:'规划中',awarded:'已授标',closed:'已截止',cancelled:'已取消',candidate:'聚合站线索 · 原站待核',open:'开放中',portal:'采购入口',source:'动态来源',background:'背景资料',monitor:'范围待核',delivered:'已交付',renewed:'维保续约',unknown:'待核实',outside_scope:'非目标标',verified:'可触达',project_showcase:'项目落地展示',project_interview:'项目访谈',product_demo:'设备演示'};
const TOPICS = [['all','全部资料'],['经济','经济统计'],['局势','政治局势'],['战略','发展战略'],['历史','历史资料'],['概况','国别概况']];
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
const bhsComponents = r => {try{return JSON.parse(r.bhs_components||'[]')}catch{return []}};
const thirdParty = r => /聚合|第三方/.test(r.source_type)||/tendersinfo|tendersontime|globaltenders|instantmarkets|tendersarabia|protenders/.test(r.url);
const international = r => r.source_type==='国际机构';
let track='bhs',view=page==='tenders'?'notices':page==='leads'?'projects':page==='economy'?'all':'projects',subtype='';
function metric(label,value,accent=false){return `<div class="metric ${accent?'accent':''}"><small>${esc(label)}</small><strong>${esc(value)}</strong></div>`}
function bhsProjectSignals(){
 const current=new Set(['planning','tracking','awarded','open','renewed','delivered','monitor']);
 const rows=[...items('lead_opportunity'),...items('tender_notice')].filter(x=>x.track==='bhs'&&recentEvidence(x)&&x.details.scope_grade==='explicit'&&current.has(x.effective_status||x.status));
 const unique=new Map();for(const x of rows)unique.set(x.details.project_key||x.item_key,x);return [...unique.values()];
}
function renderMetrics(){
 const tenders=data.resources.filter(r=>r.section==='tender');
 const portals=tenders.filter(r=>r.bhs_scope!=='explicit');
 const notices=items('tender_notice');const history=items('historical_project');
 const projects=bhsProjectSignals();
 const followupRows=items('lead_opportunity').filter(x=>x.track==='bhs'&&recentEvidence(x)&&x.details.scope_grade==='explicit'&&x.details.actionability==='followup'&&!['closed','cancelled'].includes(x.status));
 const followups=[...new Map(followupRows.map(x=>[x.details.project_key||x.item_key,x])).values()];
 const scopeWatch=items('lead_opportunity').filter(x=>x.track==='bhs'&&recentEvidence(x)&&x.details.scope_grade==='monitor'&&!['closed','cancelled'].includes(x.status)).length;
 const openBhs=notices.filter(x=>x.track==='bhs'&&(x.effective_status||x.status)==='open'&&x.details.official_notice_url&&x.details.deadline).length;
 const recentNotices=notices.filter(recentEvidence).length;
 const todayN=(data.today_feed||[]).length;
 const counts={home:[['今日更新',todayN+' 条'],['近两年明确 BHS 项目',`${projects.length} / 200`],['有明确跟进行动',`${followups.length} / 50`],['旅检视频',items('video').length+' 条'],['官方仍开放 BHS 标',openBhs+' 条',true]],
  leads:[['今日更新',todayN+' 条'],['近两年明确 BHS 项目',`${projects.length} / 200`],['有明确跟进行动',`${followups.length} / 50`],['BHS 范围待确认',scopeWatch+' 条'],['旅检视频',items('video').length+' 条',true]],
  tenders:[['今日更新',todayN+' 条'],['官方仍开放 BHS 标',openBhs+' 条',true],['近两年具体公告',recentNotices+' 条'],['入口动态（含已截止）',items('portal_update').length+' 条'],['公开列表可读',(data.tender_access||[]).filter(x=>x.status==='list').length+' 个'],['本轮受限',(data.tender_access||[]).filter(x=>x.status==='blocked').length+' 个']],
  history:[['今日更新',todayN+' 条'],['已归档案例',history.length+' 个'],['覆盖国家',new Set(history.map(x=>x.country)).size+' / 12'],['BHS 案例',history.filter(x=>x.track==='bhs').length+' 个'],['已披露系统合同额',history.filter(x=>x.details.amount).length+' 个',true]],
  economy:[['今日更新',todayN+' 条'],['研究范围','12 国'],['经济来源',data.resources.filter(x=>x.section==='economy'&&x.category==='经济').length+' 条'],['国别资料',data.resources.filter(x=>x.section==='economy').length+' 条'],['最近核查',date(data.generated_at)]]};
 $('metrics').innerHTML=(counts[page]||[]).map(x=>metric(...x)).join('');
}
function renderNotice(){
 const count=bhsProjectSignals().length;
 const followupRows=items('lead_opportunity').filter(x=>x.track==='bhs'&&recentEvidence(x)&&x.details.scope_grade==='explicit'&&x.details.actionability==='followup'&&!['closed','cancelled'].includes(x.status));
 const followups=[...new Map(followupRows.map(x=>[x.details.project_key||x.item_key,x])).values()].length;
 const notes={home:`近两年明确 BHS 项目 ${count}/200；有明确跟进行动 ${followups}/50。范围待核和非机场扫描设备单列，第三方聚合公告不冒充已确认招标。`,leads:`默认只看 ${RECENT_CUTOFF} 以来有原站日期的项目；可切换全部日期。当前明确 BHS 项目 ${count}/200，其中 ${followups} 条有下一步跟进动作；范围待核另列。`,tenders:'招标网站按“公开列表可读 / 仅入口或部分 / 本轮受限”筛选。公开预览能提示新增条目；BHS 范围、是否仍开放须以采购人原公告为准。',history:'金额、设备供应商和备件只在项目证据能支持时填写。',economy:'国别数据按统计期和原始发布日期查看。'};
 $('notice').textContent=notes[page]||'';
}
function spotCard(f){
 const ph=esc(String(f.country||'·').slice(0,2));
 const img=f.thumb?`<img loading="lazy" src="${esc(f.thumb)}" alt="${esc(f.country)} 来源配图" onerror="this.style.display='none'">`:`<span class="ph">${ph}</span>`;
 return `<article class="spot ${esc(f.accent||'news')}"><div class="spot-img">${img}${f.thumb_tile?'':`<span class="country-chip">${esc(f.country)}</span>`}</div><div class="spot-body"><span class="eyetag">${esc(f.label)}</span><h3>${esc(f.title)}</h3><p>${esc(f.note)}</p><div class="spot-foot">${link(f.url,f.cta)}${reportBtn(f.key,f.url)}</div></div></article>`;
}
const TODAY_KEYS=new Set((data.today_feed||[]).map(f=>f.key));
function renderSpotlight(){
 const feed=data.today_feed||[];
 $('spotlight').hidden=false;
 $('spot-subtitle').textContent=feed.length?`今日最值得打开的 ${feed.length} 条 · 左右滑动查看更多`:'';
 $('spot-cards').innerHTML=feed.length?feed.map(spotCard).join(''):'<article class="spot-empty">今日无行业讯息</article>';
}
function renderFeed(){
 const events=data.events_today.filter(e=>isToday(e.observed_at)&&e.kind==='material');
 const relevant=page==='home'?events:events.filter(e=>e.section===({leads:'lead',tenders:'tender',economy:'economy'}[page]));
 $('today').hidden=false;
 $('feed-subtitle').textContent=relevant.length?`${relevant.length} 条数据库实质变化（新增来源不计入）`:'新增来源、入口补充不视为实质进展';
 if(!relevant.length){$('feed').innerHTML='<div class="empty-feed">今日无实质进展：没有项目的招标状态、BHS 范围或原站证据发生变化。</div>';return}
 $('feed').innerHTML=relevant.slice(0,6).map(e=>`<article class="feed-item"><small>${esc(e.country)} · ${e.kind==='material'?'实质变化':'新来源'}</small><b>${esc(e.headline)}</b><p>${esc(e.resource_title)}</p>${link(e.evidence_url,'查看证据')}</article>`).join('');
}
function renderVideo(){
 const show=page==='home'||((page==='leads'||page==='history')&&track==='passenger');
 $('video-section').hidden=!show;
 if(!show)return;
 $('video-cards').innerHTML=items('video').filter(x=>x.track==='passenger').sort((a,b)=>(b.published_at||'').localeCompare(a.published_at||'')).map(x=>{const d=x.details;const preview=d.thumbnail_url?`<img loading="lazy" src="${esc(d.thumbnail_url)}" alt="${esc(x.title)} 视频缩略图" onerror="this.style.display='none'">`:`<span class="poster">${esc(d.relevance_type||'公开视频')}<br>${esc(x.country)}</span>`;const evidence=d.project_url||d.evidence_urls?.[0]||x.source_url;return `<article class="video-card"><a class="frame" href="${esc(d.video_url||x.source_url)}" target="_blank" rel="noopener noreferrer">${preview}<span class="play" aria-hidden="true">▶</span></a><div class="info"><span class="eyetag">${esc(d.relevance_type||STAGE[x.status]||x.status)} · ${esc(x.country)}</span><h3>${esc(x.title)}</h3><p>${esc(d.publisher||'公开视频')} · 原站 ${esc(date(x.published_at))}</p><p>${esc(d.note)}</p><div class="video-links">${link(evidence,'项目/原始出处')} ${link(x.source_url,'视频页面')}</div></div></article>`}).join('');
}
function pageRows(){return data.resources.filter(r=>r.section===({leads:'lead',tenders:'tender',economy:'economy'}[page]))}
function renderCountries(){
 const grid=$('country-grid');if(!['economy','history'].includes(page)){grid.hidden=true;return}
 grid.hidden=false;const selected=$('country').value;
 grid.innerHTML=COUNTRIES.map(c=>{const n=page==='history'?items('historical_project').filter(x=>x.country===c&&x.track===track).length:pageRows().filter(x=>x.country===c).length;return `<button class="country-tile ${selected===c?'active':''}" data-country="${esc(c)}"><strong>${esc(c)}</strong><span>${n?`${n} 条有证据资料`:page==='history'?'装机证据待补':'暂无国别资料'}</span></button>`}).join('');
 grid.querySelectorAll('button').forEach(b=>b.onclick=()=>{$('country').value=b.dataset.country;renderBody()});
}
function renderTracks(){
 const el=$('track-tabs');el.hidden=!['leads','tenders','history'].includes(page);if(el.hidden)return;
 el.innerHTML=[['bhs','BHS · 行李系统'],['passenger','旅检 · 旅客安检']].map(([key,label])=>`<button data-track="${key}" class="${track===key?'active':''}" aria-pressed="${track===key}">${label}</button>`).join('');
 el.querySelectorAll('button').forEach(b=>b.onclick=()=>{track=b.dataset.track;subtype='';renderBody()});
}
function renderTabs(){
 let choices=[];
 if(page==='leads')choices=[['projects','项目机会'],['specialists','专业厂商'],['signals','机场动态入口']];
 if(page==='tenders')choices=[['notices',`具体公告（${items('tender_notice').length}）`],['portals',`全部招标入口（${pageRows().filter(r=>r.bhs_scope!=='explicit').length}）`],['aggregators','第三方平台'],['official','政府 / 机场'],['development','国际机构']];
 if(page==='economy')choices=TOPICS;
 $('view-tabs').hidden=page==='history';
 $('view-tabs').innerHTML=choices.map(([key,label])=>`<button class="${view===key?'active':''}" data-view="${esc(key)}" aria-pressed="${view===key}">${esc(label)}</button>`).join('');
 $('view-tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{view=b.dataset.view;subtype='';renderBody()});
}
function renderSubtypes(){
 const show=page==='history'||page==='leads'&&view==='projects'||page==='tenders'&&view==='notices';const el=$('components');el.hidden=!show;if(!show)return;
 const parts=track==='bhs'?BHS_PARTS:PASSENGER_PARTS;
 el.innerHTML=[['','全部细分'],...parts.map(x=>[x,x])].map(([key,label])=>`<button class="${subtype===key?'active':''}" data-subtype="${esc(key)}">${esc(label)}</button>`).join('');
 el.querySelectorAll('button').forEach(b=>b.onclick=()=>{subtype=b.dataset.subtype;renderBody()});
}
function options(el,choices){const old=el.value;el.innerHTML=choices.map(([a,b])=>`<option value="${esc(a)}">${esc(b)}</option>`).join('');if(choices.some(x=>x[0]===old))el.value=old}
function renderFilters(){
 const title={leads:'可跟进项目',tenders:view==='notices'?'公开公告 · 截止状态':'招标网站目录',history:'已落地项目与历史授标',economy:'国家观察入口'};
 const sub={leads:'按方向与设备细分查找近两年项目；卡片显示公开业主联系渠道和下一步动作。',tenders:view==='notices'?'第三方聚合公告标出国家、发布日期、截止日和原站复核结果。':'按公开列表可读性、国家和平台筛选；每个入口显示本轮访问结果。',history:'供应商、总包、合同金额与备件字段按证据填写。',economy:'选择国家和主题，按原站日期判断时效。'};
 $('work-title').textContent=title[page];$('work-subtitle').textContent=sub[page];
 const stageChoices=page==='leads'&&view==='projects'?[['','全部阶段'],['tracking','持续跟进'],['planning','规划中'],['awarded','已授标'],['monitor','范围待核']]:page==='tenders'&&view==='notices'?[['','全部状态'],['open','开放中'],['closed','已截止'],['cancelled','已取消'],['candidate','聚合站待核']]:page==='tenders'?[['','全部访问状态'],['list','公开列表可读'],['partial','仅入口 / 部分'],['blocked','本轮受限']]:[['','全部阶段']];
 options($('stage-filter'),stageChoices);$('stage-filter').hidden=stageChoices.length===1;
 const hosts=[...new Set(pageRows().map(r=>{try{return new URL(r.url).hostname.replace(/^www\./,'')}catch{return ''}}))].filter(Boolean).sort();
 const sourceChoices=page==='tenders'&&view!=='notices'?[['','全部平台'],...hosts.map(h=>[h,h])]:[['','全部来源']];
 options($('source-filter'),sourceChoices);$('source-filter').hidden=sourceChoices.length===1;
 $('date-filter').hidden=!(page==='leads'&&view==='projects'||page==='tenders'&&view==='notices');
 $('sort').hidden=page==='history';
 $('search').placeholder=page==='economy'?'国家、经济指标、局势关键词':page==='history'?'机场、供应商、部件':'机场、项目、采购人或网站';
 $('list-hint').textContent=page==='tenders'&&view!=='notices'?'入口可读性是本轮快照，不等于已核实开放 BHS 标':page==='history'?'空白字段表示无可靠项目证据':page==='leads'?'监测入口不等于已确认 BHS 包件':'聚合站线索须回查原站';
}
function matches(item,keys){const term=$('search').value.trim().toLowerCase(),country=$('country').value,stage=$('stage-filter').value;
 if(country&&item.country!==country)return false;if(stage&&item.status!==stage&&item.stage!==stage)return false;
 const aliases={'值机托运/自助托运':['值机','自助托运','check-in'],'行李输送':['输送','conveyor'],'分拣/转运':['分拣','转运','sort','ICS','CrisBag'],'到达提取':['到达','提取','reclaim','carousel'],'安检/HBS/EDS':['HBS','EDS','托运安检'],'BRS/追踪':['BRS','追踪','Bag Manager'],'控制/集成':['控制','软件','SCADA','HLC'],'维保/升级':['维保','运维','维护','升级','O&M'],'随身行李 CT':['手提行李','CTiX','随身行李'],'安检机采购':['手提行李X光','安检机','CBS']};
 const parts=[item.subtype||'',...(item.parts||[])].join(' ').replace(/\s+/g,'').toLowerCase();
 if(subtype&&![subtype,...(aliases[subtype]||[])].some(p=>parts.includes(p.replace(/\s+/g,'').toLowerCase())))return false;
 return !term||term.split(/\s+/).every(word=>keys.filter(Boolean).join(' ').toLowerCase().includes(word));
}
function card(r){
 const tag=r.category==='招标'?STAGE[r.stage]:r.category;const isChanged=isToday(r.last_change_at),isNew=isToday(r.added_at)&&r.origin!=='首版';
 const contact=page==='leads'?contacts(r.id):[];const update=page==='tenders'?portalUpdate(r.id):null;const access=page==='tenders'?tenderAccess(r.id):null;
 let brief=page==='tenders'&&update?`<div class="portal-spot ${update.status==='outside_scope'?'outside':''}"><b>${esc(update.details.latest_title)}</b><span>${esc(update.details.note)}</span><br><small>原站 ${esc(date(update.published_at))} · 截止 ${esc(date(update.details.deadline))} · 观察 ${esc(date(update.observed_at))}</small> ${link(update.source_url,'该站条目')}</div>`:`<p class="summary">${esc(r.summary)}</p>`;
 if(access)brief+=`<p class="access-note">${esc(access.note)}</p>`;
 return `<article class="card ${isChanged?'updated':isNew?'new':''}"><div class="tag-row"><span class="tag">${esc(r.country)}</span><span class="tag stage ${esc(r.stage)}">${esc(tag||'入口')}</span>${page==='tenders'?`<span class="tag">${thirdParty(r)?'第三方':international(r)?'国际机构':'官方 / 业主'}</span>${access?`<span class="tag access-${esc(access.status)}">${esc(ACCESS_LABEL[access.status])}</span>`:''}`:''}${isChanged?'<span class="tag change">今日实质进展</span>':''}</div><h3>${link(r.url,r.title)}</h3>${brief}${contact.length?`<div class="contact-line">可触达：${contact.map(c=>link(c.details.contact_url,c.details.organisation)).join(' · ')}</div>`:''}<div class="card-foot"><span>${page==='tenders'&&access?'入口审计 '+esc(date(access.observed_at)):'发布 '+esc(date(r.source_published_at))}</span><span>${page==='tenders'?'原站成功核查':'核查'} ${esc(date(r.checked_at))}</span><button data-detail="r:${r.id}">查看证据</button>${reportBtn('r:'+r.id,r.url)}</div></article>`;
}
function curatedCard(x){
 const d=x.details;const contactsFor=(d.contact_keys||[]).map(k=>items('project_contact').find(v=>v.item_key===k)).filter(Boolean);
 const contactLinks=contactsFor.map(c=>`${link(c.details.contact_url,c.details.organisation)}${c.details.email?` · <a href="mailto:${esc(c.details.email)}">${esc(c.details.email)}</a>`:''}${c.details.phone?` · <a href="tel:${esc(c.details.phone.replace(/[^+\d]/g,''))}">${esc(c.details.phone)}</a>`:''}`).join(' · ');
 return `<article class="card ${isToday(x.published_at)?'updated':''} ${TODAY_KEYS.has(x.item_key)?'today':''}"><div class="tag-row"><span class="tag">${esc(x.country)}</span><span class="tag">${track==='passenger'?'旅检':'BHS'}</span><span class="tag">${esc(x.subtype)}</span><span class="tag stage ${esc(x.effective_status||x.status)}">${esc(STAGE[x.effective_status||x.status]||x.effective_status||x.status)}</span>${isToday(x.published_at)?'<span class="tag change">原站今日发布</span>':''}${x.stale?`<span class="tag warn">证据 ${Math.round((x.evidence_age_days||0)/30)} 个月未更新</span>`:''}</div><h3>${link(x.source_url,x.title)}</h3><p class="summary">${esc(d.note)}</p>${contactLinks?`<div class="contact-line">公开触达：${contactLinks}</div>`:''}<div class="card-foot"><span>原站 ${esc(date(x.published_at))}</span>${x.kind==='tender_notice'?`<span>截止 ${esc(date(d.deadline))}</span>`:`<span>入库观察 ${esc(date(x.observed_at))}</span>`}<button data-detail="c:${esc(x.item_key)}">查看证据</button>${reportBtn('c:'+x.item_key,x.source_url)}</div></article>`;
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
  if(view==='notices')rows=items('tender_notice').filter(x=>x.track===track&&passesDateFilter(x)).map(x=>({type:'curated',item:x}));
  else rows=pageRows().filter(r=>r.bhs_scope!=='explicit'&&viewMatch(r)).map(r=>({type:'resource',item:r}));
 }else rows=pageRows().filter(viewMatch).map(r=>({type:'resource',item:r}));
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
 $('cards').hidden=false;$('history-cards').hidden=true;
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
 }else{const r=resource(Number(key.slice(2)));if(!r)return;html=`<h2>${esc(r.title)}</h2><p>${esc(r.summary)}</p><p>${esc(r.bhs_note||'')}</p><p><b>最近成功核查：</b>${esc(date(r.checked_at))}　<b>上次全量核查结果：</b>${esc(r.last_check_outcome)}</p><p>${link(r.url,'打开来源')} ${link(r.evidence_url,'摘要证据')}</p>`;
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
function renderBody(){renderTracks();renderTabs();renderSubtypes();renderFilters();renderCountries();renderVideo();renderCards()}
function setup(){
 document.querySelectorAll('[data-nav]').forEach(a=>{if(a.dataset.nav===page)a.classList.add('current')});
 $('asof').textContent=`快照 ${date(data.generated_at)} · 北京时间`;
 $('home-block').hidden=page!=='home';$('workbench').hidden=page==='home';
 if(page!=='home'){
  options($('country'),[['','全部国家'],...COUNTRIES.map(c=>[c,c]),['跨区域','跨区域']]);
  ['search','country','stage-filter','source-filter','date-filter','sort'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',()=>{if(id==='country')renderCountries();renderCards()}));
 }
 $('close-detail').onclick=()=>$('detail').close();$('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
 renderMetrics();renderNotice();renderSpotlight();renderFeed();if(page==='home')renderVideo();else renderBody();
}
setup();
if(location.protocol!=='file:')fetch('/api/state',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(x=>{if(!x)return;Object.assign(data,x);setup()}).catch(()=>{});
