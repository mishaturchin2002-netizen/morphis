import { scenarios,parts,comparisons } from './data.js';

const get=id=>document.getElementById(id);
const file=(path)=>'./'+path;
const option=(value,label)=>{
  const el=document.createElement('option');
  el.value=value;el.textContent=label;return el;
};
const make=(tag,text,cls)=>{
  const n=document.createElement(tag);
  if(text)n.textContent=text;
  if(cls)n.className=cls;
  return n;
};
const fmt=(n,d=2)=>Number(n).toLocaleString('ru-RU',{minimumFractionDigits:d,maximumFractionDigits:d});
const scenario=get('scenario');
scenario.append(...scenarios.map(s=>option(s.id,s.name)));
const viewerPart=get('viewer-part');
for(const [name,pattern] of [
  ['Кожух и адаптер',parts[0][3]],['Привод',parts[1][3]],['Дифференциал',parts[4][3]+'|'+parts[5][3]],
  ['Тросовая передача',parts[7][3]],['Шарнирные пальцы',parts[8][3]],
  ['Возвратные пружины',parts[9][3]],['Контактные накладки',parts[10][3]],
]) viewerPart.add(option(pattern,name));
const scenarioNotes={
  '01_Assembly':'Монтажный адаптер и половины кожуха отходят от собранного механизма.',
  '02_Differential':'Шток через упругую ступень перемещает коромысла и ползуны.',
};
function describeScenario() {
  const spec=scenarios.find(s=>s.id===scenario.value);
  get('scenario-note').textContent=spec.text??scenarioNotes[spec.id];
}
describeScenario();

let viewer;
let initialization;
let selectedNode=0;
let highlightPattern=null;
const launch=get('activate');

async function activate() {
  if(viewer)return viewer;
  if(initialization)return initialization;
  launch.disabled=true;
  get('viewer-status').textContent='Подготовка 3D-просмотрщика…';
  initialization=import('./viewer.js').then(({createViewer})=>{
    viewer=createViewer(scenarios,highlightPattern);
    launch.hidden=true;
    return viewer;
  }).catch(error=>{
    get('viewer-status').textContent=error.message||'Не удалось запустить 3D.';
    initialization=undefined;
    launch.disabled=false;
    launch.textContent='Повторить загрузку 3D';
  });
  return initialization;
}

async function openScene(id,clear) {
  scenario.value=id;
  describeScenario();
  if(clear) { highlightPattern=null; viewerPart.value=''; get('hide-part').checked=false; get('hide-part').disabled=true; }
  const v=await activate();
  if(!v || scenario.value!==id)return;
  v.highlight(highlightPattern, get('hide-part').checked ? viewerPart.value : null);
  await v.load(id);
}

launch.addEventListener('click',()=>openScene(scenario.value,false));
scenario.addEventListener('change',()=>openScene(scenario.value,true));
function showPart(){
  highlightPattern=viewerPart.value||null;
  get('hide-part').disabled=!highlightPattern;
  if(!highlightPattern) get('hide-part').checked=false;
  viewer?.highlight(highlightPattern,get('hide-part').checked?highlightPattern:null);
}
viewerPart.addEventListener('change',showPart);
get('hide-part').addEventListener('change',showPart);
document.addEventListener('morphis:atlas-show',event=>{
  const {name,pattern,enclosed}=event.detail;
  viewerPart.querySelector('[data-atlas]')?.remove();
  const atlasOption=option(pattern,'Атлас · '+name);
  atlasOption.dataset.atlas='';
  viewerPart.add(atlasOption);
  viewerPart.value=pattern;
  get('hide-part').checked=false;
  get('hide-part').disabled=false;
  get('atlas-picked').hidden=true;
  highlightPattern=pattern;
  get('display-mode').value=enclosed?'whole':'open';
  openScene(enclosed?'01_Assembly':'02_Differential',false);
});
scenario.addEventListener('change',()=>{ get('atlas-picked').hidden=true; });


function describe(index){
  selectedNode=index;
  const [name,body,image]=parts[index];
  for(const [i,button] of [...get('part-buttons').children].entries())button.setAttribute('aria-pressed',String(index===i));
  get('part-description').textContent=body;
  get('part-image').src=file('public/media/'+image+'.webp');
  get('part-image').alt=name+' в модели MORPHIS_FINAL';
  get('part-caption').textContent=name+' · MORPHIS_FINAL';
}
for(const [i,[name]] of parts.entries()){
  const button=make('button',name);
  button.type='button';
  button.addEventListener('click',()=>describe(i));
  get('part-buttons').append(button);
}
describe(0);
get('highlight').addEventListener('click',()=>{
  highlightPattern=parts[selectedNode][3];
  viewerPart.value='';
  get('hide-part').checked=false;
  get('hide-part').disabled=true;
  get('display-mode').value=selectedNode===0?'whole':'open';
  openScene(selectedNode===0?'01_Assembly':'02_Differential',false);
});

for(const item of scenarios.filter(s=>s.text)){
  const card=make('article',null,'case-card');
  const image=make('img');
  image.src=file('public/media/'+item.image+'.webp');
  image.alt=item.name+' — расчётная поза';image.loading='lazy';
  const copy=make('div',null,'case-copy');
  const button=make('button','Смотреть в 3D ↗');
  button.type='button';
  button.addEventListener('click',()=>{
    get('viewer').scrollIntoView({block:'start'});
    openScene(item.id,true);
  });
  copy.append(make('h3',item.name),make('p',item.size),make('p',item.text),button);
  card.append(image,copy);get('case-list').append(card);
}
for(const item of [{id:'demo',image:'poster',name:'Общий ролик · 55 секунд · FINAL_POLISHED'},...scenarios]){
  const detail=make('details');
  const video=make('video');
  video.controls=true;video.preload='none';video.playsInline=true;
  video.poster=file('public/media/'+item.image+'.webp');
  video.setAttribute('aria-label',item.name);
  detail.append(make('summary',item.name),video);
  detail.addEventListener('toggle',()=>{
    if(detail.open&&!video.getAttribute('src'))video.src=file('public/media/'+item.id+'.mp4');
    if(!detail.open)video.pause();
  });
  get('media-list').append(detail);
}
for(const [name,setup,operation,source] of comparisons){
  const tr=make('tr'),td=make('td',source?null:name);
  if(source){const a=make('a',name);a.href=source;td.append(a);}
  tr.append(td,make('td',setup),make('td',operation));
  get('comparison-body').append(tr);
}

async function downloads(){
  const result=await fetch(file('public/files.json'));
  if(!result.ok)throw new Error();
  const {files,repository}=await result.json();
  for(const [name,path,bytes] of files){
    const link=make('a');link.href=file(path);link.download='';
    const extension=path.split('.').at(-1);
    const size=bytes>=1e6?fmt(bytes/1e6,1)+' МБ':fmt(bytes/1e3,0)+' КБ';
    link.append(make('b',name),make('span',extension+' · '+size));
    get('file-list').append(link);
  }
  if(repository){
    const link=make('a',repository.replace(/^https:\/\//,''),'textlink');
    link.href=repository;
    get('repo-state').replaceChildren(link);
    for(const a of document.querySelectorAll('[data-repo-link]'))a.href=repository;
  }
}
downloads().catch(()=>get('file-list').textContent='Список файлов не загрузился.');

const svgNS='http://www.w3.org/2000/svg';
function plot(tag,attrs,content){
  const node=document.createElementNS(svgNS,tag);
  for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
  if(content!==undefined)node.textContent=content;
  return node;
}
async function calculator(){
  const response=await fetch(file('engineering/holding_sensitivity.csv'));
  if(!response.ok)throw new Error();
  const data=(await response.text()).trim().split(/\r?\n/).slice(1).map(l=>l.split(','))
    .filter(r=>r[0]==='Bottle'&&Number(r[1])===152)
    .map(r=>({eta:+r[2],mu:+r[3],capacity:+r[5],normal:+r[6]}));
  const mus=[...new Set(data.map(r=>r.mu))].sort((a,b)=>a-b);
  const etas=[...new Set(data.map(r=>r.eta))].sort((a,b)=>a-b);
  const mu=get('mu'),eta=get('eta');
  mu.append(...mus.map(x=>option(x,fmt(x))));
  eta.append(...etas.map(x=>option(x,fmt(x*100,0)+'%')));
  mu.value='0.8';eta.value='0.8';
  function draw(){
    const rows=data.filter(r=>r.eta===+eta.value).sort((a,b)=>a.mu-b.mu);
    const row=rows.find(r=>r.mu===+mu.value);
    if(!row)return;
    const requirement=8.3511;
    const delta=row.capacity-requirement;
    get('calc-result').textContent=fmt(row.capacity)+' Н удержания · '+(delta>=0?'запас ':'дефицит ')+fmt(Math.abs(delta))+' Н';
    const svg=get('hold-graph');
    svg.replaceChildren();
    const top=Math.ceil(Math.max(requirement,...data.map(r=>r.capacity))/2)*2;
    const x=i=>68+i*(445/(rows.length-1));
    const y=v=>182-155*v/top;
    for(const value of [0,top/2,top]){
      svg.append(plot('line',{x1:46,x2:535,y1:y(value),y2:y(value),stroke:'#536271'}));
      svg.append(plot('text',{x:8,y:y(value)+4,fill:'#b0bdc9','font-size':14},fmt(value,0)));
    }
    svg.append(plot('line',{x1:46,x2:535,y1:y(requirement),y2:y(requirement),stroke:'#f2f2f2','stroke-dasharray':'5 6'}));
    rows.forEach((r,i)=>{
      svg.append(plot('line',{x1:x(i),x2:x(i),y1:y(0),y2:y(r.capacity),stroke:r===row?'#ed9259':'#8797a8','stroke-width':r===row?12:7}));
      svg.append(plot('circle',{cx:x(i),cy:y(r.capacity),r:5,fill:'#f0f2f4'}));
      svg.append(plot('text',{x:x(i),y:206,'text-anchor':'middle',fill:'#b0bdc9','font-size':15},fmt(r.mu)));
    });
  }
  mu.addEventListener('change',draw);eta.addEventListener('change',draw);draw();
}
calculator().catch(()=>get('calc-result').textContent='Расчётная таблица недоступна.');
