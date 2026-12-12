export const get = id => document.getElementById(id);
export const rub = n => n.toLocaleString('ru-RU',{maximumFractionDigits:0}) + ' ₽';
export const decimal=(n,places=2)=>n.toLocaleString('ru-RU',{maximumFractionDigits:places});
export function make(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className=cls;
  return el;
}
const cache=new Map();
export async function json(name) {
  if(!cache.has(name)){
    cache.set(name,fetch('./public/dossier/'+name+'.json').then(res=>{
      if (!res.ok) throw new Error('Не удалось загрузить данные');
      return res.json();
    }).catch(error=>{cache.delete(name);throw error;}));
  }
  return cache.get(name);
}
export function definition(target, title, rows) {
  const list = make('dl');
  for (const [label,value] of rows) {
    const cell=make('dd');
    if(value instanceof Node)cell.append(value);
    else cell.textContent=value;
    list.append(make('dt',label),cell);
  }
  target.replaceChildren(make('h4',title),list);
}
export function table(target, headers, rows) {
  const result=make('table');
  const head=result.createTHead().insertRow();
  for(const name of headers){
    const th=make('th',name);th.scope='col';head.append(th);
  }
  const body=result.createTBody();
  for(const values of rows){
    const row=body.insertRow();
    for(const value of values){
      const cell=row.insertCell();
      if(value instanceof Node)cell.append(value);
      else cell.textContent=value;
    }
  }
  target.replaceChildren(result);
  return body;
}
export function link(url,label,cls) {
  const result=make('a',label,cls);
  result.href=url;
  return result;
}
export function doc(path,label) {
  const online=location.hostname.endsWith('.github.io');
  const base=online?'https://github.com/mishaturchin2002-netizen/morphis/blob/main/docs/':'./docs/';
  return link(base+path,label,'textlink');
}
