import {get,make,table,decimal,doc,link} from './dossier-ui.js';

export const formulas={
  moment:(force,radius,angle)=>force*radius/1000*Math.sin(angle*Math.PI/180),
  hooke:(stiffness,deformation)=>stiffness*deformation,
  cable:(alpha,beta)=>(10*alpha+7*beta)*Math.PI/180,
  split:force=>[force/3,force/3,force/3],
};
const models=[
  ['Момент силы',[['Натяжение, Н',0,100,1,40],['Радиус, мм',1,30,1,10],['Угол между радиусом и силой, °',0,180,1,90]],formulas.moment,
    result=>decimal(Math.abs(result),3)+' Н·м','M = F · r · sin α. Радиус в расчёте переведён из мм в м.'],
  ['Закон Гука',[['Жёсткость, Н/мм',1,80,1,30],['Деформация, мм',0,6,.1,2]],formulas.hooke,
    result=>decimal(result)+' Н','F = kx. Для патрона в расчётах принята жёсткость 30 Н/мм.'],
  ['Выборка троса',[['Поворот первого шарнира, °',0,90,1,30],['Поворот второго шарнира, °',0,90,1,20]],formulas.cable,
    result=>decimal(result,3)+' мм','s = 10Δq₁ + 7Δq₂. Углы переведены в радианы, эффективные радиусы 10 и 7 мм.'],
  ['Натяжение в трёх ветвях',[['Сила в общей тяге, Н',0,200,1,60]],formulas.split,
    values=>values.map((x,i)=>'№ '+(i+1)+' · '+decimal(x)+' Н').join(' / '),
    'В идеальной модели 44T₂ = 22(T₁ + T₃), T₁ = T₃ из плеч 29/29 мм. Допущения: параллельные силы, без трения.'],
];
function hookeGraph(k,x){
  const graph=make('div');
  const Y=y=>116-94*y/480;
  const X=n=>40+n*38;
  graph.innerHTML='<svg class="lab-chart" viewBox="0 0 300 145" role="img" aria-label="Линейная зависимость силы от деформации"><path d="M40 20v97h236" stroke="#9bb9ca" fill="none"/><path d="M40 116L268 '+Y(6*k)+'" stroke="#f3aa78" stroke-width="3"/><circle cx="'+X(x)+'" cy="'+Y(x*k)+'" r="4" fill="#fff"/><g fill="#b3d2df" font-size="11"><text x="6" y="22">480 Н</text><text x="26" y="127">0</text><text x="243" y="137">6 мм</text></g></svg>';
  return graph.firstElementChild;
}
export function learning(){
  const root=get('physics-lab');
  for(const [title,fields,calc,format,hint] of models){
    const box=make('details',undefined,'dossier-details lab-topic');
    const heading=make('summary',title);
    const form=make('div',undefined,'lab-fields');
    const result=make('output');
    result.setAttribute('aria-live','polite');
    const graphic=make('div');
    const inputs=fields.map(([label,min,max,step,initial])=>{
      const field=make('label',label);
      const input=make('input');
      input.type='range';input.min=min;input.max=max;input.step=step;input.value=initial;
      const value=make('span',decimal(initial));
      field.append(input,value);form.append(field);
      return [input,value];
    });
    function update(){
      const values=inputs.map(([input,value])=>{value.textContent=decimal(input.valueAsNumber);return input.valueAsNumber;});
      result.value=format(calc(...values));
      if(calc===formulas.hooke)graphic.replaceChildren(hookeGraph(...values));
    }
    form.addEventListener('input',update);
    box.append(heading,make('p',hint),form,result,graphic);
    root.append(box);update();
  }
  const electronics=[
    ['Тензодатчик','Мост преобразует деформацию в электрический сигнал. После тарировки получаем общую тягу.'],
    ['Измерительный модуль','Усилитель и АЦП преобразуют аналоговый сигнал в цифровые отсчёты. Фильтрация увеличивает задержку.'],
    ['Микроконтроллер','Выбирает команду движения. Сравнивает оценённую силу с уставкой и посылает команду остановки.'],
    ['Драйвер','Управляет направлением тока и подаёт питание на двигатель. Отключает привод по команде.'],
    ['Линейный привод','Двигает шток и нагружает механизм. Пока привод останавливается, деформируется упругий патрон.'],
    ['Концевые выключатели','Ограничивают крайние положения штока. Тензодатчик измеряет силу и может дать команду остановки между концами хода.'],
    ['Питание','В проектной схеме источник 12 В питает силовую цепь. Параметры защиты и стабилизации подлежат проверке.'],
  ];
  const stages=['Задан захват. Контроллер включает движение.','Шток перемещается, затем пальцы касаются предмета.','Нагрузка в силовой цепи растёт, патрон сжимается.','АЦП и контроллер оценивают общую силу.','Измеренная сила достигает уставки.','Драйвер получает команду остановки. Из-за задержки возможен выбег.'];
  const selector=get('electronics-select');
  electronics.forEach(([label],i)=>selector.add(new Option(label,i)));
  const show=()=>{get('electronics-role').textContent=electronics[+selector.value][1];};
  selector.addEventListener('change',show);
  const step=get('feedback-step');
  const sequence=()=>{get('feedback-output').textContent=(Number(step.value)+1)+' / '+stages.length+' · '+stages[+step.value];};
  step.addEventListener('input',sequence);show();sequence();
}
const audits=[
  ['Валидность CAD','FreeCAD','MORPHIS_FINAL','189 объектов, 231 твёрдое тело STEP, список невалидных форм пуст','Цифровая геометрия читается','Качество изготовления и допуски','audit_static.json'],
  ['Пересечения','Blender','MORPHIS_FINAL','В проверенных рабочих позах замечаний не зафиксировано','Совместимость проверенных поз','Непрерывный контроль всего движения','scene_audit.json'],
  ['Кинематические позы','Blender и Python','MORPHIS_FINAL · проверка выходных сцен','5 предметных сцен по 77 контрольных кадров','Кинематическая осуществимость проверенных поз','Физическое поведение и ресурс','scene_audit.json'],
  ['Снятие кожуха','FreeCAD','MORPHIS_FINAL','20 дискретных положений','Сервисное снятие в заданных траекториях','Снятие при других позах и допусках','audit_static.json'],
  ['Смещённый захват','Python','FINAL_RELEASE · расчёт перенесён на ту же кинематику','Порядок контактов 1 → 3 → 2 в выбранном сценарии','Разный ход ветвей','Любое смещение и захват произвольных предметов','release_calculation.json'],
  ['Рабочий ход','Python и паспорт','FINAL_RELEASE · расчётная кинематика','До 14,4834 мм хода на расчётных траекториях','В расчёте есть запас относительно полного хода','Надёжность и нагрев, реальные пределы не испытаны','release_calculation.json'],
  ['Удержание бутылки','Python','FINAL_RELEASE · квазистатический расчёт','7,77 / 9,35 Н для передачи 70 / 80%','Чувствительность к потерям при заданном трении','Удержание в физическом опыте','holding_sensitivity.csv'],
  ['Выбег с яйцом','Модель пружины','MORPHIS_FINAL · инженерный сценарий','62,90 Н пик на общей тяге при заданных параметрах','Расчётное влияние задержки','Силу на скорлупе и реальную остановку',''],
  ['Воспроизводимость','CSV/JSON и SVG','Опубликованное досье','Графики и исходные точки повторно сверены','Согласованность опубликованных данных','Полный повторный прогон SciPy не подтверждён',''],
];
export function debrief(){
  const select=get('audit-filter');
  for(const value of ['FreeCAD','Blender','Python','Модель пружины','CSV/JSON']) select.add(new Option(value,value));
  function show(){
    const value=select.value;
    const rows=audits.filter(r=>!value||r[1].includes(value)).map(r=>[
      ...r.slice(0,6),r[6]?link('./engineering/'+r[6],'Исходные данные ↗','textlink'):doc('Validation.md','Примечания ↗'),
    ]);
    table(get('audit-live'),['Проверка','Инструмент','Ревизия','Результат','Подтверждает','Граница проверки','Источник'],rows);
  }
  select.addEventListener('change',show);show();
}
