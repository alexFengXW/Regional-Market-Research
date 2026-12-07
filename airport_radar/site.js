const $ = id => document.getElementById(id);
const page = document.body.dataset.page;
const data = window.__SNAPSHOT__;
const COUNTRIES = ['叙利亚','黎巴嫩','塞浦路斯','伊拉克','约旦','科威特','沙特阿拉伯','巴林','卡塔尔','阿联酋','阿曼','也门'];
const BHS_PARTS = ['值机托运/自助托运','行李输送','分拣/转运','到达提取','安检/HBS/EDS','BRS/追踪','控制/集成','维保/升级'];
const PASSENGER_PARTS = ['安检区改造','随身行李 CT','安检机采购','安检门 / 人身检查','爆炸物痕量 / 液体检测','检查区升级','到达行李检查','安检系统集成','生物识别通行'];
const STAGE = {tracking:'持续跟进',planning:'规划中',awarded:'已授标',closed:'已截止',candidate:'聚合站线索 · 原站待核',open:'开放中',portal:'采购入口',source:'动态来源',background:'背景资料',monitor:'范围待核',delivered:'已交付',renewed:'维保续约',unknown:'待核实',outside_scope:'非目标标',verified:'可触达',project_showcase:'项目落地展示',project_interview:'项目访谈',product_demo:'设备演示'};
const TOPICS = [['all','全部资料'],['经济','经济统计'],['局势','政治局势'],['战略','发展战略'],['历史','历史资料'],['概况','国别概况']];
const esc = x => String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link = (url,label) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>` : '';
const date = x => x ? String(x).slice(0,10) : '未披露';
const today = data.server_date;
const isToday = x => Boolean(x && String(x).slice(0,10)===today);
const items = kind => data.curated.filter(x=>x.kind===kind);
const resource = id => data.resources.find(x=>x.id===id);
const contacts = id => items('project_contact').filter(x=>x.linked_resource_id===id);
const portalUpdate = id => items('portal_update').find(x=>x.details.portal_resource_id===id);
const bhsComponents = r => {try{return JSON.parse(r.bhs_components||'[]')}catch{return []}};
const thirdParty = r => /聚合|第三方/.test(r.source_type)||/tendersinfo|tendersontime|globaltenders|instantmarkets|tendersarabia|protenders/.test(r.url);
const international = r => r.source_type==='国际机构';
let track='bhs',view=page==='tenders'?'notices':page==='leads'?'projects':page==='economy'?'all':'projects',subtype='';
function metric(label,value,accent=false){return `<div class="metric ${accent?'accent':''}"><small>${esc(label)}</small><strong>${esc(value)}</strong></div>`}
function renderMetrics(){
 const leads=data.resources.filter(r=>r.section==='lead'&&r.bhs_scope==='explicit');
 const tenders=data.resources.filter(r=>r.section==='tender');
 const portals=tenders.filter(r=>r.bhs_scope!=='explicit');
 const notices=items('tender_notice');const history=items('historical_project');
 const open=notices.filter(x=>x.status==='open').length+tenders.filter(x=>x.bhs_scope==='explicit'&&x.stage==='open').length;
 const counts={home:[['BHS 项目线索',leads.length+' 条'],['旅检线索',items('lead_opportunity').length+' 条'],['招标入口',portals.length+' 个'],['核实开放标',open+' 条',true]],
  leads:[['BHS 项目',leads.length+' 条'],['旅检跟进',items('lead_opportunity').length+' 条'],['公开触达',items('project_contact').length+' 条'],['旅检视频',items('video').length+' 条',true]],
  tenders:[['核实开放',open+' 条',true],['具体公告',notices.length+' 条'],['招标入口',portals.length+' 个'],['可读网站快照',items('portal_update').length+' 条']],
  history:[['已归档案例',history.length+' 个'],['覆盖国家',new Set(history.map(x=>x.country)).size+' / 12'],['BHS 案例',history.filter(x=>x.track==='bhs').length+' 个'],['已披露系统合同额',history.filter(x=>x.details.amount).length+' 个',true]],
  economy:[['研究范围','12 国'],['经济来源',data.resources.filter(x=>x.section==='economy'&&x.category==='经济').length+' 条'],['国别资料',data.resources.filter(x=>x.section==='economy').length+' 条'],['最近核查',date(data.generated_at)]]};
 $('metrics').innerHTML=(counts[page]||[]).map(x=>metric(...x)).join('');
}
function renderNotice(){
 const notes={home:'截至快照：历史公告和采购网站分别展示，开放状态须有采购人公告与截止日。',leads:'项目跟进显示业主、公开采购入口和已知总包；设备分包未证实会单独说明。',tenders:'先看具体公告，再浏览全部采购网站；报价是投标价，不能当作合同额。',history:'系统合同额与备件供应商仅在有项目证据时填写；缺证据的国家保持空白。',economy:'国别数据请核对统计期和原始发布日期。'};
 $('notice').textContent=notes[page]||'';
}
function spotCard(eyebrow,title,note,url,cta){return `<article class="spot"><div class="spot-visual" aria-hidden="true"></div><div class="spot-body"><span class="eyetag">${esc(eyebrow)}</span><h3>${esc(title)}</h3><p>${esc(note)}</p>${link(url,cta)}</div></article>`}
function renderSpotlight(){
 let cards=[];
 if(page==='home')cards=[spotCard('12/07 原站发布 · BHS','大马士革机场招聘 BHS 主管','明确运营与维修需求；招聘不代表开放招标。',items('lead_opportunity').find(x=>x.item_key==='damascus-bhs-supervisor-20261207')?.source_url,'查看雇主'),spotCard('旅检 · 官方公告','巴林 BIA 19/20 登机口 ETD / LEDS','2026-10-14 已截止；下次关注同站后续批次。',items('tender_notice').find(x=>x.item_key==='btb-402-2026')?.source_url,'查看公告'),spotCard('采购触达','DAEP 预资格入口','可申请参与 DXB / AMIA 未来采购。',items('project_contact').find(x=>x.item_key==='amia-owner')?.source_url,'申请入口')];
 if(page==='leads')cards=[spotCard('12/07 发布 · BHS','大马士革机场 BHS 主管招聘','明确运营及维保场景，可通过 UCC 供应链入口追踪。',items('lead_opportunity').find(x=>x.item_key==='damascus-bhs-supervisor-20261207')?.source_url,'查看雇主'),spotCard('扩建 · BHS / 旅检','Larnaca 二期：安检区与行李提取','Hermes 指名联合总包；尚未见设备分包公告。',resource(17)?.url,'查看业主公告'),spotCard('旅检 · 授标','DXB 安检 CT：Smiths Detection','跟踪分期交付、软件和后续维保，不当作开放标。',items('lead_opportunity').find(x=>x.item_key==='dxb-ct-rollout')?.source_url,'查看供应商')];
 if(page==='tenders')cards=[spotCard('巴林 · 旅检','ETD×2 / LEDS×2','2026-09-10 发布，10-14 截止；原站有开标信息。',items('tender_notice').find(x=>x.item_key==='btb-402-2026')?.source_url,'官方公告'),spotCard('巴林 · BHS','BIA 五年运维招标','2024 年历史公告；已见开标报价，非合同金额。',items('tender_notice').find(x=>x.item_key==='btb-758-2024')?.source_url,'官方公告'),spotCard('阿曼 · HBS / CBS','RFQ 29079：原站待核','聚合站写 2026-08-13 截止；需登录采购人核实。',items('tender_notice').find(x=>x.item_key==='oman-rfq-29079-bhs')?.source_url,'查看聚合页')];
 if(page==='history')cards=[spotCard('科威特 · BHS','T2 BEUMER / T4 Leonardo','两套不同航站楼系统，供应商和组件有原始公告。',items('historical_project').find(x=>x.item_key==='kuwait-t4')?.source_url,'查看公告'),spotCard('卡塔尔 · 旅检','Hamad 既有安检设备 C2 升级','Smiths 项目案例明确 52 台既有设备升级。',items('historical_project').find(x=>x.item_key==='hamad-screening')?.source_url,'查看案例'),spotCard('阿联酋 · BHS','DXB 高层控制升级','Vanderlande 官方发布已完成软件升级。',items('historical_project').find(x=>x.item_key==='dxb-hlc')?.source_url,'查看成果')];
 $('spotlight').hidden=!cards.length;$('spot-subtitle').textContent='来源日期见原文；这里是今天整理的导航，不代表今天新发布';$('spot-cards').innerHTML=cards.join('');
}
function renderFeed(){
 const events=data.events_today.filter(e=>isToday(e.observed_at)&&['material','new_source'].includes(e.kind));
 const relevant=page==='home'?events:events.filter(e=>e.section===({leads:'lead',tenders:'tender',economy:'economy'}[page]));
 $('today').hidden=!relevant.length;
 $('feed-subtitle').textContent=`${relevant.length} 条数据库实质变化 / 新来源`;
 $('feed').innerHTML=relevant.slice(0,6).map(e=>`<article class="feed-item ${e.kind==='new_source'?'added':''}"><small>${esc(e.country)} · ${e.kind==='material'?'实质变化':'新来源'}</small><b>${esc(e.headline)}</b><p>${esc(e.resource_title)}</p>${link(e.evidence_url,'查看证据')}</article>`).join('');
}
function renderVideo(){
 const show=page==='home'||((page==='leads'||page==='history')&&track==='passenger');
 $('video-section').hidden=!show;
 if(!show)return;
 $('video-cards').innerHTML=items('video').filter(x=>x.track==='passenger').map(x=>`<article class="video-card"><a class="frame" href="${esc(x.details.video_url)}" target="_blank" rel="noopener noreferrer"><img loading="lazy" src="${esc(x.details.thumbnail_url)}" alt="${esc(x.title)} 原视频平台缩略图"><span class="play" aria-hidden="true">▶</span></a><div class="info"><span class="eyetag">${esc(STAGE[x.status])} · ${esc(x.country)}</span><h3>${esc(x.title)}</h3><p>${esc(x.details.publisher)} · ${esc(date(x.published_at))}</p><p>${esc(x.details.note)}</p></div></article>`).join('');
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
 const sub={leads:'按方向与设备细分查找项目；公开接洽渠道直接附在卡片上。',tenders:view==='notices'?'原始采购公告优先；历史记录保留截止日。':'目录列出所有现有采购入口；有可读列表的网站另显示最近看到的项目。',history:'供应商、总包、合同金额与备件字段按证据填写。',economy:'选择国家和主题，按原站日期判断时效。'};
 $('work-title').textContent=title[page];$('work-subtitle').textContent=sub[page];
 const stageChoices=page==='leads'&&view==='projects'?[['','全部阶段'],['tracking','持续跟进'],['planning','规划中'],['awarded','已授标'],['monitor','范围待核']]:page==='tenders'&&view==='notices'?[['','全部状态'],['open','开放中'],['closed','已截止'],['candidate','原站待核']]:[['','全部阶段']];
 options($('stage-filter'),stageChoices);$('stage-filter').hidden=stageChoices.length===1;
 const hosts=[...new Set(pageRows().map(r=>{try{return new URL(r.url).hostname.replace(/^www\./,'')}catch{return ''}}))].filter(Boolean).sort();
 const sourceChoices=page==='tenders'&&view!=='notices'?[['','全部平台'],...hosts.map(h=>[h,h])]:[['','全部来源']];
 options($('source-filter'),sourceChoices);$('source-filter').hidden=sourceChoices.length===1;
 $('sort').hidden=page==='history';
 $('search').placeholder=page==='economy'?'国家、经济指标、局势关键词':page==='history'?'机场、供应商、部件':'机场、项目、采购人或网站';
 $('list-hint').textContent=page==='tenders'&&view!=='notices'?'无可读快照的网站仍可直接打开原站':page==='history'?'空白字段表示无可靠项目证据':'点击详情查看长摘要与证据链';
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
 const contact=page==='leads'?contacts(r.id):[];const update=page==='tenders'?portalUpdate(r.id):null;
 let brief=page==='tenders'&&update?`<div class="portal-spot ${update.status==='outside_scope'?'outside':''}"><b>${esc(update.details.latest_title)}</b><span>${esc(update.details.note)}</span><br><small>原站 ${esc(date(update.published_at))} · 截止 ${esc(date(update.details.deadline))} · 观察 ${esc(date(update.observed_at))}</small> ${link(update.source_url,'该站条目')}</div>`:`<p class="summary">${esc(r.summary)}</p>`;
 if(page==='tenders'&&!update&&r.bhs_scope!=='explicit')brief='<div class="portal-spot outside">最近公开公告尚未逐条核实；请打开原站按国别与设备词查看。</div>';
 return `<article class="card ${isChanged?'updated':isNew?'new':''}"><div class="tag-row"><span class="tag">${esc(r.country)}</span><span class="tag stage ${esc(r.stage)}">${esc(tag||'入口')}</span>${page==='tenders'?`<span class="tag">${thirdParty(r)?'第三方':international(r)?'国际机构':'官方 / 业主'}</span>`:''}${isChanged?'<span class="tag change">今日实质进展</span>':''}</div><h3>${link(r.url,r.title)}</h3>${brief}${contact.length?`<div class="contact-line">可触达：${contact.map(c=>link(c.details.contact_url,c.details.organisation)).join(' · ')}</div>`:''}<div class="card-foot"><span>发布 ${esc(date(r.source_published_at))}</span><span>${r.last_check_outcome==='blocked'?'最近受限':'核查'} ${esc(date(r.checked_at))}</span><button data-detail="r:${r.id}">查看证据</button></div></article>`;
}
function curatedCard(x){
 const d=x.details;const contactsFor=(d.contact_keys||[]).map(k=>items('project_contact').find(v=>v.item_key===k)).filter(Boolean);
 return `<article class="card ${isToday(x.published_at)?'updated':''}"><div class="tag-row"><span class="tag">${esc(x.country)}</span><span class="tag">${track==='passenger'?'旅检':'BHS'}</span><span class="tag">${esc(x.subtype)}</span><span class="tag stage ${esc(x.status)}">${esc(STAGE[x.status]||x.status)}</span>${isToday(x.published_at)?'<span class="tag change">原站今日发布</span>':''}</div><h3>${link(x.source_url,x.title)}</h3><p class="summary">${esc(d.note)}</p>${contactsFor.length?`<div class="contact-line">可触达：${contactsFor.map(c=>link(c.details.contact_url,c.details.organisation)).join(' · ')}</div>`:''}<div class="card-foot"><span>原站 ${esc(date(x.published_at))}</span>${x.kind==='tender_notice'?`<span>截止 ${esc(date(d.deadline))}</span>`:`<span>入库观察 ${esc(date(x.observed_at))}</span>`}<button data-detail="c:${esc(x.item_key)}">查看证据</button></div></article>`;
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
  if(view==='projects')rows.push(...items('lead_opportunity').filter(x=>x.track===track).map(x=>({type:'curated',item:x})));
 }else if(page==='tenders'){
  if(view==='notices')rows=items('tender_notice').filter(x=>x.track===track).map(x=>({type:'curated',item:x}));
  else rows=pageRows().filter(r=>r.bhs_scope!=='explicit'&&viewMatch(r)).map(r=>({type:'resource',item:r}));
 }else rows=pageRows().filter(viewMatch).map(r=>({type:'resource',item:r}));
 const source=$('source-filter').value;
 rows=rows.filter(({item:x,type})=>{
  if(source&&type==='resource'&&new URL(x.url).hostname.replace(/^www\./,'')!==source)return false;
  const parts=type==='resource'?bhsComponents(x):[];const subtypeValue=type==='curated'?x.subtype:'';
  return matches({country:x.country,stage:x.stage,status:x.status,subtype:subtypeValue,parts},[x.title,x.summary,x.url,x.source_url,x.country,x.subtype,x.details?.note,...parts]);
 });
 if($('sort').value==='published')rows.sort((a,b)=>(b.item.source_published_at||b.item.published_at||'').localeCompare(a.item.source_published_at||a.item.published_at||''));
 else if($('sort').value==='checked')rows.sort((a,b)=>(b.item.checked_at||b.item.observed_at||'').localeCompare(a.item.checked_at||a.item.observed_at||''));
 else rows.sort((a,b)=>Number(isToday(b.item.last_change_at))-Number(isToday(a.item.last_change_at))||({tracking:0,planning:1,monitor:2,open:0,closed:3,awarded:4,portal:5}[a.item.stage||a.item.status]??5)-({tracking:0,planning:1,monitor:2,open:0,closed:3,awarded:4,portal:5}[b.item.stage||b.item.status]??5)||(b.item.source_published_at||b.item.published_at||'').localeCompare(a.item.source_published_at||a.item.published_at||''));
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
  for(const [label,field] of [['采购人','buyer'],['编号','reference'],['截止日期','deadline'],['业主','owner'],['总包','main_contractor'],['供应商','supplier'],['细分设备','components'],['合同金额口径','amount_scope'],['备件供应商','spares_supplier'],['公开邮箱','email']])if(d[field])html+=`<p><b>${label}：</b>${esc(d[field])}</p>`;
  html+=`<p>${link(x.source_url,'打开原始来源')} ${link(d.contact_url,'公开接洽入口')} ${link(d.video_url,'观看视频')}</p>`;
  if(d.evidence_urls?.length)html+=`<h3>交叉证据</h3>${d.evidence_urls.map((u,i)=>`<p>${link(u,'证据 '+(i+1))}</p>`).join('')}`;
 }else{const r=resource(Number(key.slice(2)));if(!r)return;html=`<h2>${esc(r.title)}</h2><p>${esc(r.summary)}</p><p>${esc(r.bhs_note||'')}</p><p><b>最近核查：</b>${esc(date(r.checked_at))}　<b>状态：</b>${esc(r.last_check_outcome)}</p><p>${link(r.url,'打开来源')} ${link(r.evidence_url,'摘要证据')}</p>`;
  const c=contacts(r.id);if(c.length)html+=`<h3>公开触达</h3>${c.map(i=>`<p><b>${esc(i.details.role)}</b> · ${esc(i.details.organisation)}<br>${esc(i.details.note)}<br>${link(i.details.contact_url,'官网入口')} ${i.details.email?` · ${esc(i.details.email)}`:''}</p>`).join('')}`;
  if(location.protocol!=='file:'){try{const resp=await fetch('/api/history?resource_id='+r.id);if(resp.ok){const events=(await resp.json()).events;html+=`<h3>变更记录</h3>${events.slice(0,8).map(e=>`<div class="history-item">${esc(date(e.observed_at))} · ${esc(e.headline)} ${link(e.evidence_url,'证据')}</div>`).join('')}`}}catch(e){}}
 }
 $('detail-content').innerHTML=html;$('detail').showModal();
}
function renderBody(){renderTracks();renderTabs();renderSubtypes();renderFilters();renderCountries();renderVideo();renderCards()}
function setup(){
 document.querySelectorAll('[data-nav]').forEach(a=>{if(a.dataset.nav===page)a.classList.add('current')});
 $('asof').textContent=`快照 ${date(data.generated_at)} · 北京时间`;
 $('home-block').hidden=page!=='home';$('workbench').hidden=page==='home';
 if(page!=='home'){
  options($('country'),[['','全部国家'],...COUNTRIES.map(c=>[c,c]),['跨区域','跨区域']]);
  ['search','country','stage-filter','source-filter','sort'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',()=>{if(id==='country')renderCountries();renderCards()}));
 }
 $('close-detail').onclick=()=>$('detail').close();$('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
 renderMetrics();renderNotice();renderSpotlight();renderFeed();if(page==='home')renderVideo();else renderBody();
}
setup();
if(location.protocol!=='file:')fetch('/api/state',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(x=>{if(!x)return;Object.assign(data,x);setup()}).catch(()=>{});
