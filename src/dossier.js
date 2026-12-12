import {get,make,json,link,doc,definition,table,decimal} from './dossier-ui.js';
import {atlas} from './atlas-experience.js';
import {budget} from './cost-lab.js';
import {learning,debrief} from './learning.js';

async function materials() {
  const rows=await json('materials');
  const select=get('material-select');
  const target=get('material-detail');
  rows.forEach(([name],i)=>select.add(new Option(name,i)));
  const texture=['print','brushed','steel','strand','rubber','spring','hose'];
  function show() {
    const [name,where,reason,other,limit,method,color]=rows[+select.value];
    definition(target,name,[['Детали',where],['Свойства',reason],['Альтернатива',other],['Ограничение',limit],['Операция',method]]);
    const sample=get('material-pattern');
    sample.dataset.texture=texture[+select.value];
    sample.style.setProperty('--sample',color);
    sample.setAttribute('aria-label','Условная фактура · '+name);
  }
  const volume=get('density-volume');
  function changeVolume(){
    const value=volume.valueAsNumber;
    get('density-output').textContent=decimal(value,0)+' см³';
    get('density-al').textContent='Алюминий · '+decimal(value*2.70,1)+' г';
    get('density-steel').textContent='Сталь · '+decimal(value*7.85,1)+' г';
  }
  select.addEventListener('change',show);
  volume.addEventListener('input',changeVolume);
  show();changeVolume();
}
async function comparison() {
  const [rows,full]=await Promise.all([json('comparison'),json('compare-detail')]);
  table(get('dossier-comparison'),['Решение','Пальцы','Приводы','Адаптация','Компромисс','Отличие'],rows.map(r=>[
    r[6]?link(r[6],r[0]):r[0],...r.slice(1,6),
  ]));
  const first=get('compare-a'),second=get('compare-b');
  for(const select of [first,second])full.forEach((r,i)=>select.add(new Option(r[0],i)));
  second.value='4';
  const labels=['Пальцы','Архитектура привода','Адаптация','Регулирование силы','Конструкция','Уровень готовности','Назначение','Преимущество','Ограничение','Источник'];
  const isDoc=s=>s.startsWith('./docs/');
  const primary=s=>isDoc(s)?doc(s.split('/').at(-1),'Документация ↗'):link(s,'Первоисточник ↗','textlink');
  function illustrate(device,index){
    const a=make('figure',undefined,'analogue-scheme');
    const count=index===7||index===1?2:index===6?1:parseInt(device[1],10);
    const radial=[0,3,4,5].includes(index), flex=[4,6].includes(index);
    const strokes=Array.from({length:count},(_,i)=>{
      const angle=radial?360/count*i:180*i;
      const contour=flex?'M126 20Q143 32 127 54Q117 62 119 77':'M122 20v25l12 14-8 17';
      return '<path d="'+contour+'" transform="rotate('+angle+' 126 91)" />';
    }).join('');
    // The drawing uses fixed, authored paths and integer angles, never external markup.
    a.innerHTML='<svg viewBox="0 0 250 180" aria-hidden="true"><circle cx="126" cy="91" r="15" fill="#385766"/><g fill="none" stroke="#e99f72" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">'+strokes+'</g></svg>';
    a.append(make('figcaption','Условная схема · '+device[0]));
    return a;
  }
  function render(){
    const a=full[+first.value],b=full[+second.value];
    get('compare-schemes').replaceChildren(illustrate(a,+first.value),illustrate(b,+second.value));
    table(get('compare-live'),['Характеристика',a[0],b[0]],labels.map((label,i)=>[
      label,i===9?primary(a[i+1]):a[i+1],i===9?primary(b[i+1]):b[i+1],
    ]));
  }
  first.addEventListener('change',render);second.addEventListener('change',render);render();
}
for(const [update,id] of [[atlas,'atlas-detail'],[materials,'material-detail'],[comparison,'compare-live'],[budget,'budget-totals'],[learning,'physics-lab'],[debrief,'audit-live']]){
  Promise.resolve().then(update).catch(error=>{
    get(id).textContent=error.message;
    if(id==='atlas-detail')get('atlas-highlight').hidden=true;
  });
}
