import {topics,findTopics} from './docs-data.js';

const $=id=>document.getElementById(id);
const dialog=$('user-docs'),query=$('docs-query'),list=$('docs-topics'),article=$('docs-page');
const byId=new Map(topics.map(t=>[t.id,t]));
const small=matchMedia('(max-width: 720px)');
const watchTabs={watch:'OceanWatch',baseline:'OceanWatch',health:'Health',alerts:'Alerts',projects:'Projects',
  investigate:'Investigate',events:'Events',demo:'Demo',surface:'Surface',upload:'Upload'};
let app,current;
function node(tag,text,cls=''){
  return Object.assign(document.createElement(tag),{textContent:text,className:cls});
}
function button(text,handler,cls){
  const b=node('button',text,cls);
  b.type='button';b.onclick=handler;
  return b;
}
function leaveDocs(id){
  dialog.close();
  if(id==='story'&&$('story').open)return;
  if($('story').open)$('story').close();
  if($('expedition').open){
    if(id==='xray'||id==='scientist'){
      $(id==='xray'?'dive-tab':'brief-tab').click();
      return;
    }
    $('expedition').close();
  }
  const watch=$('ocean-watch');
  if(watchTabs[id]){
    if(watch.open&&watch.querySelector('[aria-pressed=true]')?.textContent===watchTabs[id])return;
    return app.watch(watchTabs[id]);
  }
  if(watch.open)watch.close();
  const reveal=target=>{
    $('mobile-nav').querySelector('[data-mobile=results]').click();
    $(target).scrollIntoView({block:'center'});
  };
  switch(id){
    case 'story':$('show-story').click();break;
    case 'workspace':case 'connection':break;
    case 'history':$('archive-months').click();break;
    case 'scientist':$('scientist').click();break;
    case 'tour':$('start-tour').click();break;
    case 'start':case 'search':$('profile-search').click();break;
    case 'voice':case 'ask':app.ask();break;
    case 'filters':
      if($('filters-drawer').hidden)$('filters-toggle').click();
      reveal('filters-drawer');$('variable').focus({preventScroll:true});break;
    case 'units':case 'lab':app.openLab(0);break;
    case 'missing':case 'bgc':app.openLab(3);break;
    case 'track':case 'map':reveal('map-wrap');$('map').focus({preventScroll:true});break;
    case 'xray':$('dive-launch').click();break;
    case 'export':$('export').click();break;
    default:app.openTab(id);
  }
}

function example(title,pairs,caption){
  const box=node('section','','docs-example');
  const values=node('dl','');
  for(const [label,value] of pairs){
    const pair=node('div','');
    pair.append(node('dt',label),node('dd',value));
    values.append(pair);
  }
  box.append(node('h4',title),values,node('p',caption));
  return box;
}
function evidence(topic){
  // Historical examples are pinned to the archived screen and OISST pair, never the active filters.
  if(topic.id==='bgc'){
    const definitions=node('dl','','docs-terms');
    for(const [label,meaning] of [
      ['Oxygen','Gas dissolved in water that many marine animals need to breathe.'],
      ['Nitrate','A nutrient that microscopic algae use to grow.'],
      ['pH','A measure of acidity. A lower number means more acidic water.'],
      ['Chlorophyll-a','A pigment in microscopic algae, measured in milligrams per cubic metre.'],
      ['Backscatter','Light scattered back toward a sensor by particles in the water.']
    ])definitions.append(node('dt',label),node('dd',meaning));
    return definitions;
  }
  if(['baseline','watch'].includes(topic.id)){
    return example('Arabian Sea · 22 July 2019 · 475–500 m',[
      ['Earlier Julys','12.32°C'],['Float 2902269','12.63°C'],['Difference','+0.31°C']
    ],'The water was about 0.31°C warmer than the historical median. Earlier years varied little, so this reading earned a review flag. One reading cannot confirm a heatwave.');
  }
  if(topic.id==='surface'){
    return example('Historical pair · 2 February 2019 · float 2902269',[
      ['NOAA surface','25.25°C'],['Argo at 104.4 m','22.89°C'],['Difference','−2.36°C']
    ],'The underwater reading was 2.36°C cooler. The NOAA grid centre was about 17 km from the float.');
  }
  if(['start','profile','compare','table'].includes(topic.id)){
    const a=app?.analysis();
    if(!a)return;
    const c=a.counts;
    return example(a.snapshot.fixture?'Test data in this workspace':'Your current selection',
      [['Floats',c.floats],['Profiles',c.profiles],['Readings',c.rows]].map(([k,n])=>[k,n.toLocaleString()]),
      c.rows?'Count the instruments first, then their sampling trips, then the measurements taken during those trips.':'No readings matched the current filters. Try a wider date or depth range.');
  }
}
function addAction(t){
  const bar=node('div','','docs-actions');
  const needsData=['xray','scientist'].includes(t.id)&&$('dive-launch').disabled;
  const target=needsData?'search':t.id;
  const go=button(needsData?'Find a profile first':t.action,()=>leaveDocs(target),'docs-go');
  go.append(node('span',' ↗'));
  go.disabled=!app&&!['story','workspace','connection'].includes(t.id);
  bar.append(go);
  if(go.disabled)bar.append(node('small','You can read all guides while the workspace is unavailable.'));
  article.append(bar);
}
function showPage(t,focus=false){
  current=t;
  dialog.dataset.view='page';
  for(const el of list.querySelectorAll('button'))el.setAttribute('aria-current',String(el.dataset.topic===t.id));
  const heading=node('h3',t.title);
  heading.id='docs-heading';heading.tabIndex=-1;
  const back=button(query.value?'← Search results':'← All guides',()=>{
    dialog.dataset.view='list';list.querySelector('[aria-current=true]')?.focus();
  },'docs-back');
  article.replaceChildren(back,node('small',t.group,'docs-kicker'),heading,node('p',t.intro,'docs-intro'));
  const box=evidence(t);
  if(box)article.append(box);
  const steps=node('ol','');
  for(const step of t.steps)steps.append(node('li',step));
  article.append(node('h4','How to use it'),steps,node('p',t.read,'docs-note'));
  addAction(t);
  const links=node('div','','docs-more');
  links.append(node('h4','Related guides'));
  for(const other of t.related){
    const item=byId.get(other);
    links.append(button(item.title,()=>browse(other,true)));
  }
  if(t.id==='sources'){
    for(const [text,href] of [['Argo profile guidance','https://argo.ucsd.edu/data/how-to-use-argo-files/'],
        ['TEOS-10 depth method','https://www.teos-10.org/pubs/gsw/html/gsw_z_from_p.html']]){
      const link=node('a',text+' ↗');link.href=href;link.target='_blank';link.rel='noopener noreferrer';
      links.append(link);
    }
  }
  article.append(links);
  article.scrollTop=0;
  if(focus)heading.focus({preventScroll:true});
}
function renderList(){
  const results=findTopics(query.value);
  const searching=Boolean(query.value.trim());
  list.replaceChildren();
  $('docs-count').textContent=results.length+(results.length===1?' guide':' guides');
  let group;
  for(const t of results){
    if(!searching&&t.group!==group){
      group=t.group;list.append(node('h3',group,'docs-kicker'));
    }
    const b=button(t.title,()=>showPage(t,true));
    b.dataset.topic=t.id;
    if(searching)b.append(node('small',t.group));
    list.append(b);
  }
  list.scrollTop=0;
  if(!results.length){
    list.append(node('h3','No guides found'),node('p','Try one word like “oxygen”, “depth” or “alerts”.'),
      button('Clear search',()=>{browse('start');dialog.dataset.view='list';query.focus();}));
    article.replaceChildren(node('h3','Looking for measurements?'),node('p','Use Search in the workspace for float IDs, places and dates.'));
    current=null;
    if(app)article.append(button('Search observations',()=>leaveDocs('search'),'docs-go'));
  }
  return results;
}
function browse(id,focus=false){
  query.value='';
  const t=byId.get(id)||topics[0];
  renderList();showPage(t,focus);
  if(dialog.open&&!small.matches)list.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'});
}
function openDocs(id){
  query.autofocus=!small.matches;
  if(!dialog.open)dialog.showModal();
  browse(id);
  if(small.matches)$('docs-heading').focus({preventScroll:true});
  else query.focus();
}
query.oninput=()=>{
  const results=renderList();
  if(results.length)showPage(results[0]);
  dialog.dataset.view='list';
};
query.onkeydown=e=>{
  if(e.isComposing)return;
  if(e.key==='Enter'&&current){e.preventDefault();showPage(current,true);}
  if(e.key==='ArrowDown'){e.preventDefault();dialog.dataset.view='list';list.querySelector('button')?.focus();}
};
list.onkeydown=e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault();
    const buttons=[...list.querySelectorAll('button')];
    const index=buttons.indexOf(e.target)+(e.key==='ArrowDown'?1:-1);
    (index<0?query:buttons[index])?.focus();
  }
};
$('docs-close').onclick=()=>dialog.close();
$('docs-tour').onclick=()=>leaveDocs('tour');
document.addEventListener('click',e=>{
  const trigger=e.target.closest('[data-docs]');
  if(!trigger)return;
  let id=trigger.dataset.docs;
  if(trigger.id==='x-docs'&&!$('brief-panel').hidden)id='scientist';
  if(id==='lab'){
    const active=document.querySelector('#result-body .lab-options [aria-pressed=true]');
    if(active)id=['units','units','lab','bgc','search'][[...active.parentElement.children].indexOf(active)]||id;
  }
  openDocs(id);
});
const storyHelp=button('Docs',()=>openDocs('story'));
storyHelp.id='story-docs';
$('story-status').after(storyHelp);
function linkedGuide(){
  const match=location.hash.match(/^#docs(?:\/([a-z-]+))?$/);
  if(match)openDocs(match[1]);
}
window.addEventListener('hashchange',linkedGuide);
linkedGuide();

// The handbook is independent of the ocean API. Only shortcuts need a running workspace.
export function connectDocs(workspace){
  app=workspace;
  const tour=$('start-tour');
  const sync=()=>{
    $('docs-tour').disabled=tour.disabled;
    if(dialog.open&&current){
      const view=dialog.dataset.view;
      const top=article.scrollTop;
      showPage(current);
      dialog.dataset.view=view;article.scrollTop=top;
    }
  };
  new MutationObserver(sync).observe(tour,{attributes:true,attributeFilter:['disabled']});
  sync();
}
