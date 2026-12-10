import {strict as assert} from 'node:assert';
import {mkdir,writeFile,readFile,stat} from 'node:fs/promises';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {resolve,extname,sep} from 'node:path';

const [entry,executable,url = 'http://morphis.test/morphis/'] = process.argv.slice(2);
const {chromium}=await import(pathToFileURL(resolve(entry)));
const browser=await chromium.launch({executablePath:executable,headless:true,chromiumSandbox:true,args:['--disable-background-networking','--no-first-run']});
const failures=[];
const checks={scenarios:[],links:0,videos:0};
const project=fileURLToPath(new URL('../',import.meta.url));
const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.webp':'image/webp','.json':'application/json','.csv':'text/csv','.mp4':'video/mp4','.glb':'model/gltf-binary','.svg':'image/svg+xml','.png':'image/png','.ico':'image/x-icon','.jpg':'image/jpeg'};
async function offlinePage(options){
 const ctx=await browser.newContext(options);
 await ctx.route('**/*',async route=>{
   const request=route.request();
   if(!request.url().startsWith(url)) return route.abort();
   const pathname=decodeURIComponent(request.url().slice(url.length).split(/[?#]/)[0])||'index.html';
   const path=resolve(project,pathname);
   if(!path.startsWith(resolve(project)+sep))return route.fulfill({status:403,body:''});
   const info=await stat(path).catch(()=>null);
   if(!info?.isFile())return route.fulfill({status:404,body:''});
   const contentType=mime[extname(path)]||'application/octet-stream';
   if(request.method()==='HEAD')return route.fulfill({status:200,contentType,headers:{'Content-Length':String(info.size)},body:''});
   const range=request.headers().range?.match(/^bytes=(\d+)-(\d*)$/);
   if(range){
     const body=await readFile(path);
     const start=Number(range[1]),end=range[2]?Math.min(Number(range[2]),body.length-1):body.length-1;
     return route.fulfill({status:206,contentType,headers:{'Content-Range':(`bytes ${start}-${end}/${body.length}`).replaceAll('\\',''),'Accept-Ranges':'bytes'},body:body.subarray(start,end+1)});
   }
   return route.fulfill({status:200,contentType,path});
 });
 return ctx.newPage();
}
const page=await offlinePage({viewport:{width:1440,height:1000}});
const requestErrors=[];
page.on('pageerror',e=>failures.push(e.message));
page.on('response',r=>{if(r.status()>=400&&r.url().startsWith(url))requestErrors.push(r.status()+': '+r.url());});
try {
 await page.goto(url,{waitUntil:'networkidle'});
 const icon=page.locator('link[rel="icon"][type="image/svg+xml"]');
 const iconURL=await icon.evaluate(el=>el.href);
 assert.equal(await page.evaluate(async href=>(await fetch(href)).status,iconURL),200);
 await page.locator('#revision').selectOption('3');
 assert.match(await page.locator('#revision-view').textContent(),/341,03 мм/);
 await page.locator('#revision').selectOption('4');
 assert.match(await page.locator('#egg-result').textContent(),/62,90 Н/);
 await page.locator('#egg-calculator [name="delay"]').fill('100');
 assert.match(await page.locator('#egg-result').textContent(),/63,50 Н/);
 await page.locator('#differential-demo input').fill('8');
 await page.locator('#differential-demo select').selectOption('0');
 assert.match(await page.locator('#differential-demo p').first().textContent(),/4,0 мм.*10,0 мм.*10,0 мм/);
 assert.equal(await page.locator('#drawings figure').count(),18);
 assert.equal(await page.locator('#research-charts figure').count(),6);
 const dir=new URL('../screenshots/',import.meta.url);
 await mkdir(dir,{recursive:true});
 await page.screenshot({path:resolve(decodeURIComponent(dir.pathname).replace(/^\/(?=[a-zA-Z]:)/,''),'01_Desktop.png')});
 const fileLinks=page.locator('#file-list a');
 await fileLinks.first().waitFor();
 for(const h of await fileLinks.evaluateAll(links=>links.map(link=>link.href))){
   const status=await page.evaluate(async href=>(await fetch(href,{method:'HEAD'})).status,h);
   assert.equal(status,200,h);
   checks.links++;
 }
 await page.locator('#eta option[value="0.7"]').waitFor({state:'attached'});
 await page.locator('#eta').selectOption('0.7');
 assert.match(await page.locator('#calc-result').textContent(),/7,77 Н.*дефицит/);
 await page.locator('#eta').selectOption('0.8');
 assert.match(await page.locator('#calc-result').textContent(),/9,35 Н.*запас/);
 await page.locator('#engineering').screenshot({path:resolve(decodeURIComponent(dir.pathname).replace(/^\/(?=[a-zA-Z]:)/,''),'03_Engineering.png')});
 await page.locator('#activate').click();
 await page.locator('#viewer #play:enabled').waitFor({timeout:30000});
 assert.equal(await page.locator('#viewport canvas').count(),1);
 const values=await page.locator('#scenario option').evaluateAll(nodes=>nodes.map(n=>n.value));
 for(const slug of values){
   if(slug!==values[0]){
     const loaded=page.waitForResponse(r=>r.url().endsWith('/'+slug+'.glb')&&r.ok(),{timeout:30000});
     await page.locator('#scenario').selectOption(slug);
     await loaded;
     await page.locator('#viewer #play:enabled').waitFor({timeout:30000});
   }
   await page.locator('#restart').click();
   await page.locator('#play').click();
   await page.waitForFunction(()=>Number(document.querySelector('#timeline').value)>.15);
   await page.locator('#play').click();
   await page.locator('#timeline').focus();
   await page.keyboard.press('End');
   const timeline=await page.locator('#timeline').evaluate(el=>({max:+el.max,value:+el.value}));
   assert(timeline.max>12,slug);
   assert(Math.abs(timeline.value-timeline.max)<.011,slug);
   checks.scenarios.push(slug);
 }
 await page.locator('#display-mode').selectOption('open');
 await page.locator('#viewer-part').selectOption({label:'Контактные накладки'});
 await page.locator('#hide-part').check();
 await page.locator('#hide-part').uncheck();
 await page.locator('#viewer-part').selectOption('');
 await page.locator('#camera').selectOption('front');
 await page.locator('#speed').selectOption('.5');
 await page.locator('#reset').click();
 await page.locator('#viewer').screenshot({path:resolve(decodeURIComponent(dir.pathname).replace(/^\/(?=[a-zA-Z]:)/,''),'02_Viewer.png')});
 for(const detail of await page.locator('#media-list details').all()){
   await detail.locator('summary').click();
   const vid=detail.locator('video');
   const source=await vid.getAttribute('src');
   assert(source);
   const status=await page.evaluate(async href=>(await fetch(href,{headers:{Range:'bytes=0-65535'}})).status,new URL(source,url).href);
   assert([200,206].includes(status),source);
   await detail.locator('summary').click();
   checks.videos++;
 }
 const mobile=await offlinePage({viewport:{width:390,height:844},isMobile:true,deviceScaleFactor:1,hasTouch:true});
 mobile.on('pageerror',e=>failures.push(e.message));
 await mobile.goto(url,{waitUntil:'networkidle'});
 assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile document overflow');
 await mobile.locator('#menu-toggle').tap();
 assert(await mobile.locator('#nav').isVisible());
 await mobile.locator('#nav a[href="#viewer"]').tap();
 assert(!(await mobile.locator('#nav').isVisible()));
 await mobile.evaluate(()=>scrollTo(0,0));
 await mobile.screenshot({path:resolve(decodeURIComponent(dir.pathname).replace(/^\/(?=[a-zA-Z]:)/,''),'04_Mobile.png')});
 await mobile.locator('#activate').tap();
 await mobile.locator('#viewer #play:enabled').waitFor({timeout:30000});
 assert(await mobile.locator('#stage canvas').isVisible());
 assert.equal(failures.length,0,JSON.stringify(failures));
 assert.equal(requestErrors.length,0,JSON.stringify(requestErrors));
 checks.mobile={viewport:390,touchTap:true,noOverflow:true};
 await writeFile(new URL('../engineering/browser_checks.json',import.meta.url),JSON.stringify(checks,null,2));
 console.log(JSON.stringify(checks));
}finally{await browser.close();}
