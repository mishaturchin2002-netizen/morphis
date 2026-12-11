const get = id => document.getElementById(id);
const fmt = (value, digits = 1) => Number(value).toLocaleString('ru-RU', {minimumFractionDigits:digits, maximumFractionDigits:digits});
const assets = './public/blueprint/';

const menu = get('menu-toggle');
const nav = get('nav');
function toggleMenu(open) {
  menu.setAttribute('aria-expanded', String(open));
  nav.classList.toggle('open', open);
}
menu.addEventListener('click', () => toggleMenu(!nav.classList.contains('open')));
nav.addEventListener('click', event => {
  if (event.target.closest('a')) toggleMenu(false);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && nav.classList.contains('open')) {
    toggleMenu(false);
    menu.focus();
  }
});
const sections = [...nav.querySelectorAll('a[href^="#"]')];
const updateSection = () => {
  const active = [...sections].reverse().find(link => document.querySelector(link.hash).getBoundingClientRect().top < 124);
  for (const link of sections) {
    if (link === active) link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  }
};
window.addEventListener('scroll', updateSection, {passive:true});
updateSection();

function source(path) {
  return path.startsWith('./') ? path : assets + path;
}

function gallery(id, items) {
  const figures = items.map(([path, title, full, print]) => {
    const figure = document.createElement('figure');
    figure.className = 'drawing';
    const link = document.createElement('a');
    link.href = source(full || path);
    const image = document.createElement('img');
    image.alt = title;
    image.loading = 'lazy';
    image.src = source(path);
    link.append(image);
    const caption = document.createElement('figcaption');
    const name = document.createElement('span');
    name.textContent = title;
    caption.append(name);
    if (print) {
      const download = document.createElement('a');
      download.href = source(print);
      download.download = '';
      download.textContent = 'Белый фон ↓';
      caption.append(download);
    }
    figure.append(link, caption);
    return figure;
  });
  get(id).append(...figures);
}
gallery('drawings', [
  ['./public/media/poster.webp','Общий вид'],
  ['exploded.webp','Сервисная разнесённая сборка'],
  ['front.webp','Вид спереди'],
  ['side.webp','Вид сбоку'],
  ['top.webp','Вид сверху · 120°'],
  ['./public/media/cutaway.webp','Разрез кожуха'],
  ['finger.webp','Двухзвенный палец и шарниры'],
  ['finger-kinematics.svg','Силы и радиусы шкивов'],
  ['cable.webp','Тросовый ввод и монтаж'],
  ['./public/media/differential.webp','Два коромысла'],
  ['internal.webp','Привод и измерительно-упругий узел'],
  ['transparent.webp','Передача под кожухом'],
  ['./docs/Transmission_R1.webp','Схема тросов и шкивов · R1'],
  ['./public/media/nut.webp','Контактные накладки · гайка'],
  ['./public/media/egg.webp','Захват яйца'],
  ['./public/media/tennis.webp','Захват мяча'],
  ['./public/media/bottle.webp','Захват бутылки'],
  ['./public/media/offset.webp','Захват смещённого мяча'],
]);
gallery('research-charts', [
  ['charts/height.svg','Габаритная высота',null,'charts/height-print.svg'],
  ['charts/bottle.svg','Удержание бутылки и потери',null,'charts/bottle-print.svg'],
  ['charts/egg.svg','Остановка привода для яйца',null,'charts/egg-print.svg'],
  ['charts/stroke.svg','Ход привода по сценариям',null,'charts/stroke-print.svg'],
  ['charts/offset.svg','Три ветви при смещении мяча',null,'charts/offset-print.svg'],
  ['charts/contacts.svg','Порядок расчётного контакта',null,'charts/contacts-print.svg'],
]);

const revisions = [
  ['V0.1','v01.webp','Исходная CAD-компоновка','Три пальца с двумя звеньями, радиальная компоновка и тросовая идея.','Подготовлены виды и сборка. В следующем этапе уточнялись кинематика, тросовые трассы и силовая цепь.'],
  ['V1.0 R1','r1.webp','Кинематика и проверка смещённого захвата','Перенесены шкив и тяга третьего пальца, пересчитана оболочка ветви № 2.','39 проверок рабочих положений плюс раскрытая сборка. Для следующей ревизии подготовлены кожух и монтажный интерфейс.'],
  ['FINAL_RELEASE','release.webp','Корпус и новый расчёт бутылки','Добавлены съёмные половины кожуха, монтажный адаптер и сценарии демонстрации. Высота открытой сборки — 366,03 мм.','Уставка бутылки пересчитана до 152 Н. Дальше требовалось уменьшить высоту и объём оболочки.'],
  ['V1.1 COMPACT','compact.webp','Компактный привод и корпус','Высота 341,03 мм. Верхняя ось привода сдвинута вниз на 25 мм. Из 189 компонентов 170 совпали с FINAL_RELEASE по BRep.','Проверены 58 дискретных положений новых деталей. Сервисный доступ и геометрию оболочки уточнили в следующей ревизии.'],
  ['MORPHIS_FINAL','./public/media/poster.webp','Финальная CAD-сборка','Габариты 204,81 × 192,58 × 341,03 мм. Изменены половины кожуха, крепёж и адаптер. Остальные 182 детали геометрически сохранены.','Проверено 20 положений снятия кожуха. Физический образец и ресурс требуют самостоятельных испытаний.'],
];
const revision = get('revision');
revisions.forEach(([name], index) => revision.add(new Option(name, index)));
function updateRevision() {
  const [name, path, title, change, check] = revisions[Number(revision.value)];
  const image = new Image();
  image.alt = 'Сборка ' + name;
  image.src = source(path);
  const body = document.createElement('div');
  for (const [tag, text] of [['h3', title], ['p',change], ['p',check]]) {
    const node = document.createElement(tag);
    node.textContent = text;
    body.append(node);
  }
  get('revision-view').replaceChildren(image, body);
}
revision.value = '4';
revision.addEventListener('change', updateRevision);
updateRevision();

const egg = get('egg-calculator');
function updateEgg() {
  const output = get('egg-result');
  if (!egg.checkValidity()) {
    output.value = 'Введите значения в пределах полей.';
    return;
  }
  const {force, stiffness, speed, delay, error} = Object.fromEntries(new FormData(egg));
  output.value = fmt(+force + stiffness * speed * delay / 1000 + +error, 2) + ' Н на приводе';
}
egg.addEventListener('input', updateEgg);
egg.addEventListener('submit', event => event.preventDefault());
updateEgg();

const force = get('force-demo');
force.innerHTML = `<label class="demo-control">Трение μ <input id="demo-mu" type="range" min="0" max="1" step=".05" value=".8"><output for="demo-mu"></output></label>
<label class="demo-control">Масса <input id="demo-mass" type="range" min=".05" max="1" step=".01" value=".54"><output for="demo-mass"></output></label>
<label class="demo-control">Суммарное прижатие ΣN <input id="demo-normal" type="range" min="0" max="40" step=".1" value="12"><output for="demo-normal"></output></label>
<svg class="demo-svg" role="img" aria-label="Две условные накладки, нормальные реакции, трение и вес" viewBox="0 0 440 208">
<defs><marker id="force-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker></defs>
<path d="M 105 80 h 30 v 76 h -30 z M 305 80 h 30 v 76 h -30 z" fill="#536e82"/>
<rect x="152" y="64" width="136" height="101" rx="33" fill="#28485b" stroke="#acd8ec"/>
<g fill="none" stroke-width="3" marker-end="url(#force-arrow)">
<path d="M 95 114 h 82 M 345 114 h -82" stroke="#acd8ec"/>
<path d="M 220 120 v 71" stroke="#ffa77a"/>
<path id="friction-arrows" stroke="#acd8ec"/>
</g><g fill="#eef5f8" font-size="15"><text x="89" y="100">N</text><text x="340" y="100">N</text><text x="231" y="186">mg</text><text x="35" y="29">↑ Предел трения</text></g>
</svg><p id="demo-forces" aria-live="polite"></p>
<small>Учебная схема: горизонтальные реакции, подъём с ускорением 0,5 м/с², коэффициент запаса 1,5. ΣN — сумма сил на накладках, не усилие привода. Реальные точки MORPHIS — в калькуляторе бутылки выше.</small>`;
const forceInputs = ['demo-mu', 'demo-mass', 'demo-normal'].map(get);
function updateForce() {
  const [mu, mass, normal] = forceInputs.map(input => input.valueAsNumber);
  const available = mu * normal;
  const required = 1.5 * mass * (9.81 + 0.5);
  const margin = available - required;
  const [muLabel, massLabel, normalLabel] = force.querySelectorAll('output');
  muLabel.value = fmt(mu, 2);
  massLabel.value = fmt(mass, 2) + ' кг';
  normalLabel.value = fmt(normal, 1) + ' Н';
  const length = available > 0 ? Math.min(85, 10 + available * 2) : 0;
  force.querySelector('#friction-arrows').setAttribute('d', length ? `M 145 151 v -${length} M 295 151 v -${length}` : '');
  const balance = Math.abs(margin) < 0.005 ? 'На границе по модели' :
    (margin > 0 ? 'Запас ' : 'Не хватает ') + fmt(Math.abs(margin), 2) + ' Н';
  get('demo-forces').textContent = `Доступно: ${fmt(available, 2)} Н · Нужно: ${fmt(required, 2)} Н · ${balance}.`;
}
forceInputs.forEach(input => input.addEventListener('input', updateForce));
updateForce();

const diff = get('differential-demo');
diff.innerHTML = `<label class="demo-control">Средний ход u <input type="range" min="0" max="12" step=".1" value="4"></label>
<label>Остановить ветвь <select><option value="-1">Свободный ход</option><option value="0">Палец 1</option><option value="1">Палец 2</option><option value="2">Палец 3</option></select></label>
<svg class="demo-svg" role="img" aria-label="Две ступени дифференциала и три тросовые ветви" viewBox="0 0 440 208">
<g stroke="#acd8ec" fill="none" stroke-width="2"><path id="lever-1"/><path id="lever-2"/><path id="branches"/></g>
<g fill="#ffa77a"><circle cx="197" cy="67" r="5"/><circle cx="299" cy="118" r="5"/></g>
<g fill="#eef5f8" font-size="15"><text x="121" y="52">44 мм</text><text x="219" y="52">22 мм</text><text x="231" y="103">29 мм</text><text x="321" y="103">29 мм</text><text x="62" y="191">№ 2</text><text x="218" y="191">№ 1</text><text x="361" y="191">№ 3</text></g>
</svg><p aria-live="polite"></p><p>Упрощённая кинематика при равном ходе свободных ветвей. Схема исключает трение, люфт и деформации.</p>`;
const range = diff.querySelector('input');
const blocked = diff.querySelector('select');
function updateDiff() {
  const u = Number(range.value);
  const fixed = Math.min(4,u);
  const stroke = Array.from({length:3}, (_, i) => +blocked.value < 0 ? u : i === +blocked.value ? fixed : (3*u-fixed)/2);
  const tilt1 = (stroke[1] - u) * 1.7;
  const tilt2 = (stroke[0] - stroke[2]) * .9;
  diff.querySelector('#lever-1').setAttribute('d', `M 73 ${67+tilt1} L 197 67 L 259 ${67-tilt1/2} L 299 118`);
  diff.querySelector('#lever-2').setAttribute('d', `M 228 ${118+tilt2} L 299 118 L 370 ${118-tilt2}`);
  diff.querySelector('#branches').setAttribute('d', `M 73 ${67+tilt1} V ${129+stroke[1]*2} M 228 ${118+tilt2} V ${129+stroke[0]*2} M 370 ${118-tilt2} V ${129+stroke[2]*2}`);
  diff.querySelector('p').textContent = `u = ${fmt(u)} мм · ` + stroke.map((v,i) => `№ ${i+1}  ${fmt(v)} мм`).join(' · ');
}
range.addEventListener('input', updateDiff);
blocked.addEventListener('change', updateDiff);
updateDiff();

const projectDocs = 'https://github.com/mishaturchin2002-netizen/morphis/blob/main/docs/';
for (const link of document.querySelectorAll('[data-doc]')) {
  if (location.hostname.endsWith('.github.io')) link.href = projectDocs + link.dataset.doc;
}

async function presentation() {
  const response = await fetch('./public/presentation.json');
  if (!response.ok) return;
  const {slides, pdf} = await response.json();
  if (!slides?.length || !pdf) return;
  const viewer = get('presentation-viewer');
  const image = new Image();
  const controls = document.createElement('div');
  controls.className = 'presentation-controls';
  const previous = document.createElement('button');
  previous.textContent = 'Назад';
  const next = document.createElement('button');
  next.textContent = 'Вперёд';
  const count = document.createElement('output');
  count.setAttribute('aria-live','polite');
  const fullscreen = document.createElement('button');
  fullscreen.textContent = 'Во весь экран';
  fullscreen.hidden = !viewer.requestFullscreen;
  fullscreen.addEventListener('click', () => {
    const change = document.fullscreenElement ? document.exitFullscreen() : viewer.requestFullscreen();
    change.catch(() => { count.textContent = 'Полноэкранный режим недоступен.'; });
  });
  const download = document.createElement('a');
  download.href = pdf;
  download.download = '';
  download.className = 'textlink';
  download.textContent = 'Скачать PDF ↓';
  let index = 0;
  function draw() {
    image.src = slides[index];
    image.alt = 'Слайд ' + (index+1);
    count.value = (index+1) + ' / ' + slides.length;
    previous.disabled = index === 0;
    next.disabled = index === slides.length-1;
  }
  previous.addEventListener('click', () => { index--; draw(); });
  next.addEventListener('click', () => { index++; draw(); });
  controls.append(previous,count,next,fullscreen,download);
  viewer.append(image,controls);
  draw();
  viewer.hidden = false;
  get('presentation-status').hidden = true;
}
presentation().catch(() => {});
