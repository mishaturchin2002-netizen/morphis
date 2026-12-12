const get = id => document.getElementById(id);
const rub = n => n.toLocaleString('ru-RU') + ' ₽';
function make(tag, text) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  return el;
}
async function json(name) {
  const res = await fetch('./public/dossier/' + name + '.json');
  if (!res.ok) throw new Error('Не удалось загрузить данные');
  return res.json();
}
function definition(target, title, rows) {
  const list = make('dl');
  for (const [label, value] of rows) list.append(make('dt', label), make('dd', value));
  target.replaceChildren(make('h4', title), list);
}
function table(target, headers, rows) {
  const result = make('table');
  const head = result.createTHead().insertRow();
  for (const name of headers) {
    const th = make('th', name);
    th.scope = 'col';
    head.append(th);
  }
  const body = result.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) {
      const cell = row.insertCell();
      if (value instanceof Node) cell.append(value);
      else cell.textContent = value;
    }
  }
  target.replaceChildren(result);
}
function link(url, label) {
  const result = make('a', label);
  result.href = url;
  return result;
}
async function atlas() {
  const groups = await json('components');
  const select = get('atlas-select');
  const picture = get('atlas-picture');
  const details = get('atlas-detail');
  const highlight = get('atlas-highlight');
  const position = group => String(group.position).padStart(2, '0');
  for (const group of groups) select.add(new Option(position(group) + ' · ' + group.name, group.id));
  function current() {
    return groups.find(g=>g.id===select.value);
  }
  function show() {
    const group = current();
    const index = group.position-1;
    picture.style.backgroundPosition = (index%5)*25 + '% ' + Math.floor(index/5)*100/3 + '%';
    picture.setAttribute('aria-label', group.name + ' · отдельный вид и положение в сборке');
    definition(details, group.name, [
      ['Количество',group.count],['Расположение',group.location],['Принцип',group.role],
      ['Параметры',group.spec],['Материал',group.material],['Изготовление',group.process],['Связи',group.links],
    ]);
  }
  function focus(group) {
    document.dispatchEvent(new CustomEvent('morphis:atlas-show',{detail:{
      name:group.name, pattern:'^(?:'+group.cad.join('|')+')$', enclosed: ['guard','adapter','fasteners'].includes(group.id),
    }}));
  }
  select.addEventListener('change',show);
  highlight.addEventListener('click',()=>focus(current()));
  document.addEventListener('morphis:cad-picked',event=>{
    const group = groups.find(g=>g.cad.includes(event.detail));
    if (!group) return;
    select.value=group.id;
    show();
    const card=get('atlas-picked');
    card.replaceChildren(make('b',group.name),document.createTextNode(' · '+group.role+' '),link('#component-atlas','Открыть паспорт узла ↗'));
    card.hidden=false;
  });
  show();
}
async function materials() {
  const rows=await json('materials');
  const select=get('material-select');
  const target=get('material-detail');
  rows.forEach(([name],i)=>select.add(new Option(name,i)));
  function show() {
    const [name,where,reason,other,limit,method,color]=rows[+select.value];
    definition(target,name,[['Детали',where],['Свойства',reason],['Альтернатива',other],['Ограничение',limit],['Операция',method]]);
    const swatch=make('span');
    swatch.className='material-sample';
    swatch.setAttribute('aria-hidden','true');
    swatch.style.backgroundColor=color;
    target.querySelector('h4').prepend(swatch);
  }
  select.addEventListener('change',show);
  show();
}
async function comparison() {
  const rows=await json('comparison');
  table(get('dossier-comparison'),['Решение','Пальцы','Приводы','Адаптация','Компромисс','Отличие'],rows.map(r=>[
    r[6]?link(r[6],r[0]):r[0],...r.slice(1,6),
  ]));
}
async function budget() {
  const [{items,lot,reservePercent},summary]=await Promise.all([json('budget'),json('budget-summary')]);
  const metrics=[
    ['Один образец с резервом '+reservePercent+'%',summary.prototype],
    ['Партия, '+lot+' шт.',summary.lotTotal],
    ['В партии на один образец',Math.round(summary.lotTotal/lot)],
  ];
  for (const [label,value] of metrics) {
    const cell=make('div');
    cell.append(make('strong',rub(value)),make('span',label));
    get('budget-totals').append(cell);
  }
  table(get('budget-table'),['Статья','Количество','Один образец','Партия за шт.','Разово для партии','Основание'],
    items.map(([,name,unit,qty,price,series,setup,note,url])=>[
      name,qty+' '+unit,rub(qty*price),rub(series),rub(setup),url?link(url,note):note,
    ]));
}
for (const [update,id] of [[atlas,'atlas-detail'],[materials,'material-detail'],[comparison,'dossier-comparison'],[budget,'budget-totals']]) {
  update().catch(error=>{
    get(id).textContent=error.message;
    if(id==='atlas-detail') get('atlas-highlight').hidden=true;
  });
}
