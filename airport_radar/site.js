const $ = id => document.getElementById(id);
const page = document.body.dataset.page;
const vocabulary = window.__BHS_KEYWORDS__;
const COUNTRIES = ['叙利亚','黎巴嫩','塞浦路斯','伊拉克','约旦','科威特','沙特阿拉伯','巴林','卡塔尔','阿联酋','阿曼','也门'];
const STAGE_LABELS = {tracking:'持续跟进',planning:'规划 / 待核实施',awarded:'已授标 / 历史',closed:'已截止',open:'开放中',portal:'采购入口',source:'监测来源',background:'背景资料',unknown:'阶段待核实'};
const SCOPE_LABELS = {explicit:'原始来源明确 BHS',specialized:'BHS 专业来源',monitor:'监测入口',context:'国别资料'};
const TOPIC_LABELS = {all:'全部资料',economic:'经济数据',politics:'政治局势',strategy:'战略政策',history:'历史脉络',profile:'国别概况'};
const SECTION_BY_PAGE = {leads:'lead',tenders:'tender',economy:'economy'};
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const today = () => new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const date = value => value ? String(value).slice(0,10) : '待核实';
const sameDay = value => Boolean(value && String(value).slice(0,10)===today());
const changed = r => sameDay(r.last_change_at);
const newly = r => ['每日发现','人工维护'].includes(r.origin) && sameDay(r.added_at);
const components = r => {try{return JSON.parse(r.bhs_components||'[]')}catch{return []}};
const aliases = Object.entries(vocabulary.terms).flatMap(([part,terms])=>terms.map(term=>({part,term:term.toLowerCase()}))).sort((a,b)=>b.term.length-a.term.length);
const general = [...vocabulary.general].map(x=>x.toLowerCase()).sort((a,b)=>b.length-a.length);
let data=window.__SNAPSHOT__, view=page==='leads'?'projects':page==='tenders'?'aggregators':'all', component='';
function removeTerm(query,term){
  if(/^[a-z0-9 -]+$/.test(term)&&term.length<=4){
    const re=new RegExp('(^|[^a-z0-9])'+term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?=$|[^a-z0-9])','i');
    return query.replace(re,(_,prefix)=>prefix).trim();
  }
  return query.replace(term,' ').trim();
}
function searchQuery(raw){
  if(page==='economy')return {parts:[],text:raw.trim().toLowerCase()};
  let remaining=raw.trim().toLowerCase(),parts=[];
  for(const term of general){let next=removeTerm(remaining,term);if(next!==remaining){remaining=next;break}}
  for(const {part,term} of aliases){let next=removeTerm(remaining,term);if(next!==remaining){parts.push(part);remaining=next}}
  return {parts:[...new Set(parts)],text:remaining.replace(/[\/，、,+;:]+/g,' ').replace(/\s+/g,' ').trim()};
}
function pageRows(){return data.resources.filter(r=>r.section===SECTION_BY_PAGE[page])}
function topicMatch(r,topic){
  if(topic==='all')return true;
  if(topic==='economic')return ['经济','概况'].includes(r.category);
  if(topic==='politics')return ['局势','概况'].includes(r.category);
  if(topic==='strategy')return ['战略','概况'].includes(r.category);
  if(topic==='history')return ['历史','概况'].includes(r.category);
  return r.category==='概况';
}
function viewMatch(r){
  if(page==='leads')return view==='projects'?r.bhs_scope==='explicit':view==='specialists'?r.bhs_scope==='specialized':r.bhs_scope==='monitor';
  if(page==='tenders'){
    if(view==='notices')return r.bhs_scope==='explicit';
    if(view==='aggregators')return r.source_type==='聚合站';
    if(view==='development')return r.source_type==='国际机构';
    return r.source_type==='机构/业主';
  }
  return topicMatch(r,view);
}
function sourceLabel(r){
  if(page==='tenders'&&view==='aggregators'){
    const host=new URL(r.url).hostname.replace(/^www\./,'');
    return ({'tendersinfo.com':'TendersInfo','tendersontime.com':'TendersOnTime','globaltenders.com':'GlobalTenders','instantmarkets.com':'InstantMarkets','iraq-businessnews.com':'Iraq Business News'})[host]||host;
  }
  return r.source_type;
}
function stageOptions(){
  if(page==='leads'&&view==='projects')return [['','全部项目阶段'],['tracking','持续跟进'],['planning','规划 / 待核实施'],['awarded','已授标 / 历史'],['closed','已截止'],['unknown','阶段待核实']];
  if(page==='tenders'&&view==='notices')return [['','全部公告状态'],['open','开放中'],['closed','已截止'],['awarded','已授标'],['unknown','状态待核实']];
  return [];
}
function setSelectOptions(id,items,keep=true){const el=$(id),old=el.value;el.innerHTML=items.map(([value,label])=>`<option value="${esc(value)}">${esc(label)}</option>`).join('');if(keep&&items.some(x=>x[0]===old))el.value=old}
function setup(){
  document.querySelectorAll('[data-nav]').forEach(a=>{if(a.dataset.nav===page){a.classList.add('current');a.setAttribute('aria-current','page')}});
  $('asof').textContent=`快照生成 ${date(data.generated_at)} · ${data.timezone}`;
  if(page==='home'){$('home-block').hidden=false;$('workbench').hidden=true}else{$('home-block').hidden=true;$('workbench').hidden=false}
  if(page!=='home'){
    setSelectOptions('country',[['','全部国家 / 跨区域'],...COUNTRIES.map(c=>[c,c]),['跨区域','跨区域']],false);
    $('search').placeholder=page==='economy'?'搜索国家、经济指标、局势或历史资料':'搜索机场、采购人、BHS / HBS / BRS 或网址';
    $('examples').hidden=page==='economy';
    ['search','country','stage-filter','source-filter','status','sort'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',render));
    $('examples').querySelectorAll('button').forEach(b=>b.onclick=()=>{$('search').value=b.dataset.query;render();$('search').focus()});
  }
  $('close-detail').onclick=()=>$('detail').close();
  $('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
}
function metric(label,value,accent=false){return `<div class="metric ${accent?'accent':''}"><small>${esc(label)}</small><strong>${esc(value)}</strong></div>`}
function renderMetrics(){
  const rows=data.resources,leads=rows.filter(r=>r.section==='lead'),tenders=rows.filter(r=>r.section==='tender'),economy=rows.filter(r=>r.section==='economy');
  const leadProjects=leads.filter(r=>r.bhs_scope==='explicit'),explicitTenders=tenders.filter(r=>r.bhs_scope==='explicit');
  const material=data.events_today.filter(e=>sameDay(e.observed_at)&&e.kind==='material'&&['lead','tender'].includes(e.section)).length;
  let boxes=[];
  if(page==='home')boxes=[['BHS 项目线索',leadProjects.length+' 条'],['明确 BHS 招标',explicitTenders.length+' 条'],['国别窗口','12 国'],['今日实质进展',material+' 条',true]];
  if(page==='leads')boxes=[['明确 BHS 项目',leadProjects.length+' 条'],['规划 / 持续跟进',leadProjects.filter(r=>['planning','tracking'].includes(r.stage)).length+' 条'],['历史授标参考',leadProjects.filter(r=>r.stage==='awarded').length+' 条'],['专业及动态来源',leads.length-leadProjects.length+' 条',true]];
  if(page==='tenders')boxes=[['已核实开放公告',explicitTenders.filter(r=>r.stage==='open').length+' 条'],['明确 BHS 公告',explicitTenders.length+' 条'],['已截止 / 授标',explicitTenders.filter(r=>['closed','awarded'].includes(r.stage)).length+' 条'],['采购监测入口',tenders.length-explicitTenders.length+' 个',true]];
  if(page==='economy')boxes=[['覆盖国家','12 国'],['国别概况',economy.filter(r=>r.category==='概况').length+' 条'],['经济统计',economy.filter(r=>r.category==='经济').length+' 条'],['政治 / 历史 / 战略',economy.filter(r=>['局势','历史','战略'].includes(r.category)).length+' 条',true]];
  $('metrics').innerHTML=boxes.map(x=>metric(...x)).join('');
  if(page==='home'){$('lead-count').textContent=leadProjects.length+' 条项目';$('tender-count').textContent=explicitTenders.length+' 条明确公告';$('economy-count').textContent='12 国窗口'}
}
function renderNotice(){
  const html={
    home:'<b>阅读口径</b>　项目线索、明确 BHS 招标及国别资料分层呈现。招标入口不是招标公告；已授标和已截止记录不当作开放商机。黄色为今日实质进展，青色为今日新入库。',
    leads:'<b>线索判定</b>　这里的项目须有原始来源明确写出 BHS 范围。规划和已签合同用于持续跟踪或了解装机，不代表现在可投标；专业厂商与机场新闻入口另列。',
    tenders:'<b>招标判定</b>　“明确公告”须有 BHS 招标范围；“采购监测入口”仅提供站内搜索渠道。当前开放状态只在原站公告、截止日期和投标资格核实后标注。',
    economy:'<b>国别资料</b>　按国家查看经济统计、政治局势、政策战略和历史概况。不同来源的统计期、发布时间与视角可能不同；本页不是项目或招标公告。'
  };
  $('notice').innerHTML=html[page];
}
function renderFeed(){
  const events=data.events_today.filter(e=>sameDay(e.observed_at)&&['material','new_source'].includes(e.kind)&&(page==='home'||e.section===SECTION_BY_PAGE[page])).sort((a,b)=>Number(b.kind==='material')-Number(a.kind==='material')||b.observed_at.localeCompare(a.observed_at));
  $('feed-subtitle').textContent=events.length?`本页记录 ${events.length} 条今日进展或新入库来源；以原站日期为准`:'当前快照没有录入今日新进展，不代表全部来源已核查';
  $('feed').innerHTML=events.length?`<div class="feed">${events.slice(0,page==='home'?6:3).map(e=>`<article class="feed-item ${e.kind==='new_source'?'added':''}"><small>${esc(e.country)} · ${e.kind==='material'?'实质进展':'今日新入库'}${e.resource_active===0?' · 来源已归档':''}</small><b>${esc(e.resource_title)}</b><p>${esc(e.headline)} · ${esc(e.detail).slice(0,105)}${e.detail.length>105?'…':''}</p>${e.evidence_url?`<a href="${esc(e.evidence_url)}" target="_blank" rel="noopener noreferrer">查看证据</a>`:''}</article>`).join('')}</div>`:`<div class="empty-feed"><b>今日尚无核实的实质进展。</b> 这表示当前快照没有相应记录，不能据此断言所有网站都无更新。</div>`;
  $('today').hidden=page==='economy' && !events.length;
}
function renderTabs(){
  let choices=[];
  if(page==='leads')choices=[['projects','项目机会'],['specialists','BHS 专业来源'],['signals','机场动态入口']];
  if(page==='tenders'){
    const rows=data.resources.filter(r=>r.section==='tender');
    choices=[
      ['aggregators',`第三方招标信息站（${rows.filter(r=>r.source_type==='聚合站').length}）`],
      ['official',`政府 / 机场采购入口（${rows.filter(r=>r.source_type==='机构/业主').length}）`],
      ['development',`国际机构采购（${rows.filter(r=>r.source_type==='国际机构').length}）`],
      ['notices',`明确 BHS 招标（${rows.filter(r=>r.bhs_scope==='explicit').length}）`]
    ];
  }
  if(page==='economy')choices=Object.entries(TOPIC_LABELS);
  $('view-tabs').innerHTML=choices.map(([value,label])=>`<button data-view="${esc(value)}" class="${view===value?'active':''}" aria-pressed="${view===value}">${esc(label)}</button>`).join('');
  $('view-tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{view=b.dataset.view;component='';$('stage-filter').value='';render()});
}
function renderFilters(){
  const stages=stageOptions();$('stage-filter').classList.toggle('hidden-filter',!stages.length);setSelectOptions('stage-filter',stages);
  const sourceRows=pageRows().filter(viewMatch);
  const types=[...new Set(sourceRows.map(r=>sourceLabel(r)).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh'));
  $('source-filter').classList.toggle('hidden-filter',page==='leads');
  setSelectOptions('source-filter',[['',page==='tenders'&&view==='aggregators'?'全部第三方网站':'全部来源类型'],...types.map(t=>[t,t])]);
  const showParts=(page==='leads'&&view!=='signals')||(page==='tenders'&&view==='notices');
  $('components').hidden=!showParts;
  if(showParts){$('components').innerHTML=`<button data-component="" class="${component===''?'active':''}">全部部件</button>`+vocabulary.components.map(c=>`<button data-component="${esc(c)}" class="${component===c?'active':''}">${esc(c)}</button>`).join('');$('components').querySelectorAll('button').forEach(b=>b.onclick=()=>{component=b.dataset.component;render()})}
  const titles={leads:['持续跟踪 BHS 项目','按项目阶段、部件与国家筛选；专业来源与机场动态入口单独查看'],tenders:['第三方招标信息站与采购入口','默认展示第三方汇总站，可按平台筛选；公告范围与截止日期请回查采购人原文'],economy:['12 国国别窗口','选择国家，按经济、局势、战略、历史与概况查阅资料']};
  $('work-title').textContent=titles[page][0];$('work-subtitle').textContent=titles[page][1];
  $('list-hint').textContent=page==='tenders'&&view==='aggregators'?'第三方汇总信息须回到采购人原公告核实':page==='tenders'&&view==='official'?'采购入口不代表已有BHS招标':page==='economy'?'按来源发布日与核查日判断时效':'项目阶段须结合原站证据';
}
function renderCountries(){
  if(page!=='economy')return;
  const all=data.resources.filter(r=>r.section==='economy');const current=$('country').value;
  $('country-grid').hidden=false;
  $('country-grid').innerHTML=COUNTRIES.map(c=>{const rows=all.filter(r=>r.country===c);return `<button class="country-tile ${current===c?'active':''}" data-country="${esc(c)}"><strong>${esc(c)}</strong><span>${rows.length} 条国别资料 · ${rows.filter(r=>r.category==='经济').length} 条经济统计</span></button>`}).join('');
  $('country-grid').querySelectorAll('button').forEach(b=>b.onclick=()=>{$('country').value=b.dataset.country;view='all';render();$('workbench').scrollIntoView({behavior:'smooth',block:'start'})});
  $('country-focus').hidden=!current||current==='跨区域';
  if(current&&current!=='跨区域'){
    const rows=all.filter(r=>r.country===current);
    const groups=[['economic','经济数据'],['politics','政治局势'],['strategy','发展战略'],['history','历史脉络']];
    $('country-focus').innerHTML=`<h3>${esc(current)} · 国家观察</h3><p>下方是可追溯的资料入口和各自摘要；具体指标与局势请查看原始来源的发布时间。</p><div class="pillars">${groups.map(([key,label])=>`<button class="pillar" data-topic="${key}"><b>${label}</b><small>${rows.filter(r=>topicMatch(r,key)).length} 条相关来源</small></button>`).join('')}</div>`;
    $('country-focus').querySelectorAll('button').forEach(b=>b.onclick=()=>{view=b.dataset.topic;render()});
  }
}
function checkText(r){
  if(r.last_check_outcome==='blocked')return '本次访问受限，尚不能判断有无新内容。';
  if(r.last_check_outcome==='unchanged')return '最近一次核查未发现可确认的新进展。';
  if(r.summary_status==='pending')return '最近条目仍待核实，不能视为“无更新”。';
  if(r.last_check_outcome==='changed')return '最近一次核查记录了实质进展，见证据与历史。';
  return '资料快照；此后尚无新的核查记录。';
}
function card(r){
  const cls=changed(r)?'updated':newly(r)?'new':'';
  const tags=components(r).map(t=>`<span class="tag component">${esc(t)}</span>`).join('');
  const stage=page==='economy'?r.category:STAGE_LABELS[r.stage]||'阶段待核实';
  return `<article class="card ${cls}"><div class="tag-row"><span class="tag">${esc(r.country)}</span><span class="tag scope">${esc(SCOPE_LABELS[r.bhs_scope]||'待分类')}</span><span class="tag stage ${esc(r.stage)}">${esc(stage)}</span><span class="tag">${esc(r.priority)} 级</span>${changed(r)?'<span class="tag change">今日进展</span>':newly(r)?'<span class="tag new">今日新入库</span>':''}</div><h3><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)}</a></h3><div class="component-tags">${tags}</div><p class="summary">${esc(r.summary)}</p><p class="check-note ${r.last_check_outcome==='blocked'?'blocked':''}">${esc(r.bhs_note?r.bhs_note+' '+checkText(r):checkText(r))}</p><div class="card-foot"><div class="dates"><span>来源发布：${esc(date(r.source_published_at))}</span><span>最近核查：${esc(date(r.checked_at))}</span></div><div class="linkrow"><span>${esc(sourceLabel(r))} · ${esc(r.access)}</span>${r.evidence_url?`<a href="${esc(r.evidence_url)}" target="_blank" rel="noopener noreferrer">摘要证据</a>`:''}</div><div class="linkrow"><span>${esc(r.origin)} · 建议${esc(r.frequency)}查看</span><button class="history-button" data-history="${r.id}">查看记录</button></div></div></article>`;
}
function renderCards(){
  const rows=pageRows().filter(viewMatch),q=searchQuery($('search').value),country=$('country').value,stage=$('stage-filter').value,source=$('source-filter').value,status=$('status').value,sort=$('sort').value;
  let matches=rows.filter(r=>{
    if(country&&r.country!==country||stage&&r.stage!==stage||source&&sourceLabel(r)!==source)return false;
    if(component&&!components(r).includes(component))return false;
    if(q.parts.length&&!(page==='tenders'&&['aggregators','official','development'].includes(view))&&!(page==='leads'&&view==='signals')&&!q.parts.every(x=>components(r).includes(x)))return false;
    if(q.text){const haystack=[r.title,r.url,r.country,r.purpose,r.summary,r.bhs_note,r.category,...components(r)].join(' ').toLowerCase();if(!q.text.split(' ').every(word=>haystack.includes(word)))return false}
    return !status||status==='today'&&changed(r)||status==='verified'&&r.summary_status==='verified'||status==='pending'&&r.summary_status==='pending'||status==='blocked'&&r.summary_status==='blocked';
  });
  matches.sort((a,b)=>{
    if(sort==='published')return (b.source_published_at||'').localeCompare(a.source_published_at||'')||a.id-b.id;
    if(sort==='checked')return (b.checked_at||'').localeCompare(a.checked_at||'')||a.id-b.id;
    if(sort==='country')return a.country.localeCompare(b.country,'zh')||a.id-b.id;
    const ranks={tracking:0,open:0,planning:1,unknown:2,awarded:3,closed:4,portal:5,source:5,background:6};
    return Number(changed(b))-Number(changed(a))||(ranks[a.stage]??7)-(ranks[b.stage]??7)||a.priority.localeCompare(b.priority)||(b.source_published_at||'').localeCompare(a.source_published_at||'')||a.id-b.id;
  });
  $('results').textContent=`显示 ${matches.length} / ${rows.length} 条`;
  $('cards').innerHTML=matches.length?matches.map(card).join(''):'<div class="no-results">没有匹配的来源。请调整国家、阶段、主题或关键词；当前没有经核实的开放招标时也会如实显示。</div>';
  $('cards').querySelectorAll('[data-history]').forEach(b=>b.onclick=()=>openHistory(+b.dataset.history));
}
async function openHistory(id){
  const r=data.resources.find(x=>x.id===id);if(!r)return;
  let events=[];
  if(location.protocol!=='file:'){try{const response=await fetch('/api/history?resource_id='+id);if(response.ok)events=(await response.json()).events}catch(e){}}
  else events=data.events_today.filter(e=>e.resource_id===id);
  $('detail-content').innerHTML=`<h2>${esc(r.title)}</h2><p>${esc(r.summary)}</p><p><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">打开来源</a></p><h3>变化记录</h3>${events.length?events.map(e=>`<div class="history-item"><b>${esc(e.kind==='material'?'实质进展':e.kind==='new_source'?'新增来源':e.kind)}</b> · <small>记录 ${esc(date(e.observed_at))} / 来源 ${esc(date(e.published_at))}</small><p>${esc(e.headline)}：${esc(e.detail)}</p>${e.evidence_url?`<a href="${esc(e.evidence_url)}" target="_blank" rel="noopener noreferrer">证据</a>`:''}</div>`).join(''):'<p>暂无经核实的变化记录。</p>'}`;
  $('detail').showModal();
}
function render(){
  $('asof').textContent=`快照生成 ${date(data.generated_at)} · ${data.timezone}`;
  renderMetrics();renderNotice();renderFeed();
  if(page!=='home'){renderTabs();renderFilters();renderCountries();renderCards()}
}
setup();render();
if(location.protocol!=='file:')fetch('/api/state',{cache:'no-store'}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(x=>{data=x;render()}).catch(()=>{});
