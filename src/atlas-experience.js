import {get,make,json,link,definition,table,rub,doc} from './dossier-ui.js';

const kinds={
  drive:'Привод и контроль усилия', differential:'Дифференциал', cable:'Тросовая передача',
  fingers:'Пальцы и шарниры', frame:'Корпус и каркас', fasteners:'Крепёж',
};
function kind(position) {
  if(position<4) return 'drive';
  if(position<8) return 'differential';
  if(position<11) return 'cable';
  if(position<16) return 'fingers';
  if(position<19) return 'frame';
  return 'fasteners';
}
const panelRoot='./public/dossier/atlas-hd/';
const position=g=>String(g.position).padStart(2,'0');
const format=g=>position(g)+' · '+g.name;

function photo(group, angle, label, dialog) {
  const p=panelRoot+group.id+'-'+angle+'.webp';
  const figure=make('figure',undefined,'atlas-shot');
  const img=make('img');
  img.src=p; img.alt=label+' — '+group.name; img.loading='lazy';img.decoding='async';
  img.width=1680;img.height=1160;
  const view=link(p,'Увеличить ↗','textlink');
  view.setAttribute('aria-label','Увеличить: '+img.alt);
  const clickImage=link(p);
  clickImage.append(img);
  for(const control of [view,clickImage]){
    control.addEventListener('click',event=>{
      if(!dialog.showModal) return;
      event.preventDefault();
      get('atlas-zoom-image').src=p;
      get('atlas-zoom-image').alt=img.alt;
      get('atlas-zoom-title').textContent=img.alt;
      get('atlas-zoom-open').href=p;
      dialog.showModal();
    });
  }
  const caption=make('figcaption');
  caption.append(make('span',label),view);
  figure.append(clickImage,caption);
  return figure;
}

function cells(source) {
  const data=[];
  let row=[], cell='', quoted=false;
  const text=source.replace(/^\uFEFF/,'');
  for(let i=0;i<text.length;i++){
    const c=text[i];
    if(c==='"'){
      if(quoted && text[i+1]==='"') {cell+='"';i++;}
      else quoted=!quoted;
    } else if(!quoted && (c===',' || c==='\n')){
      row.push(cell.replace(/\r$/,''));
      cell='';
      if(c==='\n'){data.push(row);row=[];}
    } else cell+=c;
  }
  if(cell||row.length){row.push(cell);data.push(row);}
  return data.slice(1);
}

async function bom(groups) {
  const csv=await fetch('./public/dossier/cad-bom.csv');
  if(!csv.ok)throw new Error('Ведомость недоступна');
  const entries=cells(await csv.text());
  const select=get('bom-group'),order=get('bom-order'),search=get('bom-search');
  const labels={Base:'Ладонь',Finger1:'Палец 1',Finger2:'Палец 2',Finger3:'Палец 3',Differential:'Дифференциал',Actuator:'Привод и каркас',Routing:'Прокладка тросов',ServiceGuard:'Кожух и адаптер'};
  for(const key of new Set(entries.map(r=>r[1]))) select.add(new Option(labels[key]||key,key));
  const details=(row)=>{
    const block=make('details');
    block.append(make('summary',row[0]),make('p',row[3]||row[0]));
    return block;
  };
  function render() {
    const query=search.value.trim().toLocaleLowerCase();
    const rows=entries.filter(row=>(!select.value||row[1]===select.value)&&
      (!query||[...row,labels[row[1]]].join(' ').toLocaleLowerCase().includes(query)));
    if(order.value==='name')rows.sort((a,b)=>a[0].localeCompare(b[0]));
    else if(order.value==='group')rows.sort((a,b)=>(labels[a[1]]||a[1]).localeCompare(labels[b[1]]||b[1],'ru')||a[0].localeCompare(b[0]));
    get('bom-count').textContent=rows.length+' из '+entries.length+' объектов';
    const byPos=new Map(groups.map(g=>[String(g.position),g]));
    const display=rows.map(row=>{
      const actions=make('span',undefined,'part-links');
      for(const p of row[2].split('/').filter(Boolean)){
        const g=byPos.get(p);
        if(g)actions.append(link('#part-'+g.id,position(g)+' · '+g.name,'textlink'));
      }
      if(!actions.childElementCount) actions.textContent='—';
      return [details(row),labels[row[1]]||row[1],actions];
    });
    table(get('bom-table'),['Объект CAD и подробности','Группа','Позиции атласа'],display);
  }
  search.addEventListener('input',render);
  select.addEventListener('change',render);
  order.addEventListener('change',render);
  render();
}

export async function atlas() {
  const [groups,notes,positions,{items}]=await Promise.all([json('components'),json('atlas-notes'),json('atlas-hd/positions'),json('budget')]);
  const select=get('atlas-select'),filter=get('atlas-group'),search=get('atlas-search');
  const picture=get('atlas-picture'),details=get('atlas-detail'),highlight=get('atlas-highlight'),dialog=get('atlas-dialog');
  const previous=get('atlas-prev'),next=get('atlas-next'),copy=get('atlas-address');
  const markers=get('service-markers'),summary=get('service-summary');
  let active=groups[0],matches=groups;
  const markerMap=new Map();
  for(const [key,label] of Object.entries(kinds)) filter.add(new Option(label,key));
  for(const group of groups){
    const button=make('button',position(group),'service-point');
    button.type='button';
    button.setAttribute('aria-label',format(group));button.title=group.name;
    button.setAttribute('aria-pressed','false');
    const [x,y]=positions[group.id];
    button.style.left=x+'%';button.style.top=y+'%';
    button.addEventListener('click',()=>choose(group,{fromMarker:true}));
    markers.append(button);
    markerMap.set(group.id,button);
  }
  function focus(group) {
    document.dispatchEvent(new CustomEvent('morphis:atlas-show',{detail:{
      name:group.name,pattern:'^(?:'+group.cad.join('|')+')$',enclosed:['guard','adapter','fasteners'].includes(group.id),
    }}));
  }
  function rowsFor(group, note) {
    const list=make('div',undefined,'atlas-cost');
    if(note.direct===undefined) list.append(make('strong','Индивидуальная стоимость уточняется'));
    for(const index of note.rows){
      const [category,name,unit,qty,price,,,explanation,url]=items[index];
      const p=make('p');
      if(note.direct===index) p.append(make('strong',rub(price)+' × '+qty+' '+unit+' = '+rub(qty*price)+'. '));
      else p.append(make('span',category+' · общая статья '+rub(qty*price)+'. '));
      p.append(link('#cost-row-'+index,name,'textlink'),document.createTextNode(' — '+explanation+'.'));
      if(url) p.append(document.createTextNode(' '),link(url,'Источник ↗','textlink'));
      list.append(p);
    }
    return list;
  }
  function paint() {
    const group=active;
    const note=notes[group.id];
    const related=make('div',undefined,'part-links');
    for(const number of note.related){
      const g=groups.find(item=>item.position===number);
      related.append(link('#part-'+g.id,format(g),'textlink'));
    }
    picture.replaceChildren(photo(group,'detail','Крупный ракурс',dialog),photo(group,'assembly','Положение в сборке',dialog));
    definition(details,format(group),[
      ['Количество',group.count],['Расположение',group.location],
      ['Зачем нужна эта деталь?',note.purpose],['Как она работает?',group.role],
      ['Что произойдёт без неё?',note.without],['Параметры',group.spec],
      ['Материал',group.material],['Изготовление',group.process],['Ограничения',note.limit],
      ['Связанные узлы',related],['Предварительная стоимость',rowsFor(group,note)],
      ['Документация',doc('Components.md','Состав и назначение ↗')],
    ]);
    copy.href='#part-'+group.id;
    for(const [id,button] of markerMap)button.setAttribute('aria-pressed',String(id===group.id));
    const toAtlas=link('#part-'+group.id,'Открыть паспорт детали ↗','textlink');
    const toViewer=link('#viewer','Подсветить в 3D ↗','textlink');
    toViewer.addEventListener('click',()=>focus(group));
    summary.replaceChildren(make('strong',format(group)),make('p',note.purpose),toAtlas,document.createTextNode(' · '),toViewer);
    const i=matches.indexOf(group);
    previous.disabled=i<=0;next.disabled=i===-1||i+1>=matches.length;
  }
  function filtered() {
    const q=search.value.trim().toLocaleLowerCase();
    matches=groups.filter(g=>(!filter.value||kind(g.position)===filter.value)&&
      (!q||[String(g.position),position(g),g.name,...g.cad].join(' ').toLocaleLowerCase().includes(q)));
    select.replaceChildren(...matches.map(g=>new Option(format(g),g.id)));
    if(!matches.length){
      get('atlas-no-match').hidden=false;
      previous.disabled=next.disabled=true;
      select.disabled=true;
      picture.replaceChildren();
      details.replaceChildren();
      highlight.hidden=copy.hidden=true;
      return;
    }
    get('atlas-no-match').hidden=true;
    select.disabled=false;highlight.hidden=copy.hidden=false;
    if(!matches.includes(active))active=matches[0];
    select.value=active.id;
    paint();
  }
  function choose(group,{scroll=false,fromMarker=false}={}) {
    if(!matches.includes(group)){search.value='';filter.value='';}
    active=group;
    filtered();
    if(scroll) get('component-atlas').scrollIntoView({block:'start'});
    if(fromMarker) summary.focus({preventScroll:true});
  }
  select.addEventListener('change',()=>choose(groups.find(g=>g.id===select.value)));
  search.addEventListener('input',filtered);
  filter.addEventListener('change',filtered);
  previous.addEventListener('click',()=>choose(matches[matches.indexOf(active)-1]));
  next.addEventListener('click',()=>choose(matches[matches.indexOf(active)+1]));
  highlight.addEventListener('click',()=>focus(active));
  dialog.addEventListener('close',()=>get('atlas-zoom-image').removeAttribute('src'));
  document.addEventListener('click',event=>{
    const target=event.target.closest('a[href^="#part-"]');
    if(!target||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const g=groups.find(x=>'#part-'+x.id===target.hash);
    if(!g)return;
    event.preventDefault();
    if(location.hash!==target.hash)location.hash=target.hash;
    else choose(g,{scroll:true});
  });
  function onHash(){
    const g=groups.find(x=>'#part-'+x.id===location.hash);
    if(g)choose(g,{scroll:true});
  }
  window.addEventListener('hashchange',onHash);
  document.addEventListener('morphis:cad-picked',event=>{
    const group=groups.find(g=>g.cad.includes(event.detail));
    if(!group)return;
    choose(group);
    const card=get('atlas-picked');
    card.replaceChildren(make('b',group.name),document.createTextNode(' · '+notes[group.id].purpose+' '),link('#part-'+group.id,'Открыть паспорт узла ↗'));
    card.hidden=false;
  });
  filtered();
  onHash();
  get('bom').addEventListener('toggle',()=>{
    if(!get('bom').open||get('bom').dataset.loading)return;
    get('bom').dataset.loading='true';
    bom(groups).catch(error=>{get('bom-count').textContent=error.message;delete get('bom').dataset.loading;});
  });
}
