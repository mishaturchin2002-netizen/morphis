import {get,make,json,link,table,rub} from './dossier-ui.js';

const controls=[
  ['actuator','Привод, ₽/шт.',[0]],
  ['materials','Материалы, ₽/экз.',[5,6]],
  ['machining','Изготовление, ₽/экз.',[7,8]],
  ['hours','Сборка, ч/экз.',[9]],
  ['logistics','Доставка, ₽/экз.',[11]],
];
const unitCost=(row,count)=>count===1?row[3]*row[4]:row[5];

export function estimate(items,count,reserve,changes={}) {
  const unit=items.map(row=>unitCost(row,count));
  for(const [key,,indices] of controls){
    const override=changes[key];
    if(override===undefined)continue;
    const value=key==='hours'?override*items[9][4]:override;
    const sum=indices.reduce((total,i)=>total+unit[i],0);
    if(sum>0)indices.forEach(i=>{unit[i]=value*unit[i]/sum;});
    else unit[indices[0]]=value;
  }
  const lines=items.map((row,i)=>{
    const variable=unit[i]*count;
    const fixed=count>1?row[6]:0;
    return {variable,fixed,category:row[0],index:i};
  });
  const variable=lines.reduce((sum,line)=>sum+line.variable,0);
  const fixed=lines.reduce((sum,line)=>sum+line.fixed,0);
  const contingency=Math.ceil((fixed+variable)*reserve/100);
  return {lines,variable,fixed,contingency,total:fixed+variable+contingency};
}

export async function budget() {
  const [{items,lot,reservePercent},summary]=await Promise.all([json('budget'),json('budget-summary')]);
  const metrics=[['Один образец с резервом '+reservePercent+'%',summary.prototype],['Партия, '+lot+' шт.',summary.lotTotal],['В партии на один образец',Math.round(summary.lotTotal/lot)]];
  const totals=get('budget-totals');
  for(const [label,value] of metrics){
    const cell=make('div');cell.append(make('strong',rub(value)),make('span',label));totals.append(cell);
  }
  const tbody=table(get('budget-table'),['Статья','Количество','Один образец','Партия за шт.','Разово для партии','Основание'],
    items.map(([,name,unit,qty,price,series,setup,note,url])=>[
      name,qty+' '+unit,rub(qty*price),rub(series),rub(setup),url?link(url,note):note,
    ]));
  Array.from(tbody.rows).forEach((row,i)=>{row.id='cost-row-'+i;});
  const published=get('budget-table').closest('details');
  function reveal(){
    if(!/^#cost-row-\d+$/.test(location.hash))return;
    published.open=true;
    document.getElementById(location.hash.slice(1))?.scrollIntoView({block:'center'});
  }
  window.addEventListener('hashchange',reveal);
  reveal();

  const form=get('cost-calc'), inputs={}, dirty=new Set();
  const categoryUI=get('cost-chart');
  const explainer=get('cost-category');
  let chosen;
  const categories=[...new Set(items.map(row=>row[0]))];
  for(const [key,label] of controls){
    const wrapper=make('label',label);
    const input=make('input');
    input.type='number';input.required=true;input.min='0';input.max=key==='hours'?'100':'10000000';
    input.step=key==='hours'?'0.25':'1';input.name=key;
    wrapper.append(input);get('cost-fields').append(wrapper);inputs[key]=input;
    input.addEventListener('input',()=>dirty.add(key));
  }
  function defaults(count,overwrite=false){
    for(const [key,,indices] of controls){
      if(!overwrite&&dirty.has(key))continue;
      const total=indices.reduce((n,i)=>n+unitCost(items[i],count),0);
      inputs[key].value=key==='hours'?total/items[9][4]:total;
    }
  }
  function render(){
    const count=get('cost-count').valueAsNumber,reserve=get('cost-reserve').valueAsNumber;
    if(!form.checkValidity()){
      get('cost-result').textContent='Проверьте пределы числовых полей.';
      categoryUI.replaceChildren();explainer.replaceChildren();
      return;
    }
    defaults(count);
    const changes=Object.fromEntries([...dirty].map(key=>[key,inputs[key].valueAsNumber]));
    const result=estimate(items,count,reserve,changes);
    const compared=summary.prototype*count-result.total;
    const official=!dirty.size&&reserve===reservePercent&&(count===1||count===lot);
    get('cost-mode').textContent=official?'Опубликованный сценарий':'Пользовательский сценарий · оценка';
    get('cost-result').textContent=rub(result.total)+' за '+count+' шт. · '+rub(result.total/count)+' в среднем на экземпляр';
    get('cost-breakdown').textContent='Переменные '+rub(result.variable)+' · разовые '+rub(result.fixed)+' · резерв '+rub(result.contingency)+
      ' · '+(compared>=0?'разница в пользу партии ':'дороже отдельных образцов на ')+rub(Math.abs(compared));
    const bars=categories.map(name=>[name,result.lines.filter(line=>line.category===name)]);
    bars.push(['Резерв',[{fixed:result.contingency,variable:0}]]);
    const active=chosen||bars[0][0];
    categoryUI.replaceChildren(...bars.map(([name,lines])=>{
      const value=lines.reduce((sum,l)=>sum+l.variable+l.fixed,0);
      const button=make('button',name+' · '+rub(value),'cost-bar');
      button.type='button';button.style.setProperty('--share',(result.total?value/result.total*100:0)+'%');
      button.setAttribute('aria-pressed',String(name===active));
      button.addEventListener('click',()=>{
        chosen=name;
        render();
        for(const btn of categoryUI.querySelectorAll('button'))if(btn.getAttribute('aria-pressed')==='true')btn.focus();
      });
      return button;
    }));
    const lines=bars.find(([name])=>name===active)[1];
    const list=make('ul');
    for(const line of lines){
      const li=make('li');
      if(line.index===undefined)li.textContent='Резерв к сумме разовых и переменных расходов.';
      else li.append(link('#cost-row-'+line.index,items[line.index][1],'textlink'),document.createTextNode(' · '+rub(line.variable+line.fixed)));
      list.append(li);
    }
    explainer.replaceChildren(make('strong',active),list);
    if(active==='Резерв')return;
    if(active==='Логистика'||active==='Сборка'||active==='Проверки')return;
    explainer.append(link('#component-atlas','Связанные детали и групповые статьи в атласе ↗','textlink'));
  }
  get('cost-count').value=lot;get('cost-reserve').value=reservePercent;
  defaults(lot,true);
  form.addEventListener('submit',event=>event.preventDefault());
  form.addEventListener('input',render);
  get('cost-reset').addEventListener('click',()=>{
    dirty.clear();chosen=undefined;
    get('cost-count').value=lot;get('cost-reserve').value=reservePercent;
    defaults(lot,true);render();
  });
  render();
}
