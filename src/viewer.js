import * as THREE from 'three';
import { OrbitControls } from '../public/vendor/three/addons/controls/OrbitControls.js';
import { GLTFLoader } from '../public/vendor/three/addons/loaders/GLTFLoader.js';

const find = id => document.getElementById(id);
const directions = {iso:[1.3,.72,1.55],front:[0,.12,2],side:[2,.12,0],top:[0,2,.001]};
const shell = /^(GuardFront|GuardRear|GuardBolt|MountAdapter|AdapterBolt)/i;
const frameParts = /^Tower/i;
const cadName = object => object.userData.cad_name || object.name.replace(/\.\d{3}$/, '');

export function createViewer(scenarios, initialHighlight) {
  const stage=find('stage');
  const viewport=find('viewport');
  const message=find('viewer-status');
  const play=find('play');
  const range=find('timeline');
  let renderer;
  try {
    renderer=new THREE.WebGLRenderer({alpha:false,antialias:true,powerPreference:'low-power'});
  } catch {
    throw new Error('WebGL недоступен. Финальный рендер остаётся на экране. Сценарии доступны в разделе с видео.');
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.6));
  renderer.setClearColor(0x1f2a36);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.24;
  viewport.append(renderer.domElement);
  stage.classList.add('loaded');

  const world=new THREE.Scene();
  const view=new THREE.PerspectiveCamera(37,1,.005,12);
  const controls=new OrbitControls(view,renderer.domElement);
  controls.enableDamping=true;
  controls.dampingFactor=.13;
  controls.minDistance=.12;
  controls.maxDistance=2.5;
  world.add(new THREE.HemisphereLight(0xe5efff,0x77808a,2.35));
  const key=new THREE.DirectionalLight(0xffe9db,3.45);
  key.position.set(1.7,2.1,1.7);
  const fill=new THREE.DirectionalLight(0x90b2ee,2.1);
  fill.position.set(-1.7,.7,-1.5);
  world.add(key,fill);
  const raycaster=new THREE.Raycaster();
  let press;
  const canvas=renderer.domElement;
  canvas.addEventListener('pointerdown',event=>{
    press=event.isPrimary && event.button===0 ? [event.clientX,event.clientY] : null;
  });
  canvas.addEventListener('pointercancel',()=>{press=null;});
  canvas.addEventListener('pointerup',event=>{
    const start=press;
    press=null;
    if (!root || viewport.hidden || !start || Math.hypot(event.clientX-start[0],event.clientY-start[1])>5) return;
    const rect=canvas.getBoundingClientRect();
    raycaster.setFromCamera(new THREE.Vector2((event.clientX-rect.left)/rect.width*2-1,1-(event.clientY-rect.top)/rect.height*2),view);
    for (const hit of raycaster.intersectObject(root,true)) {
      let cad;
      let visible=true;
      for (let obj=hit.object;obj;obj=obj.parent) {
        visible=visible && obj.visible;
        cad ||= obj.userData.cad_name || (/_RunningTendon(?:\.\d{3})?$/.test(obj.name) ? cadName(obj) : null);
      }
      if (!visible) continue;
      if (cad) document.dispatchEvent(new CustomEvent('morphis:cad-picked',{detail:cad}));
      break;
    }
  });
  const loader=new GLTFLoader();
  const clock=new THREE.Clock();
  const highlightMaterial=new THREE.MeshStandardMaterial({color:0xf99d56,emissive:0xb34a19,emissiveIntensity:.26,roughness:.39});
  let root,mixer,action,duration=0,time=0,token=0,playing=false,selected=initialHighlight,concealed,allocated;
  let target=new THREE.Vector3();
  let radius=.25;
  let dirty=true;
  controls.addEventListener('change',()=>{dirty=true;});
  const resize=()=>{
    const w=viewport.clientWidth,h=viewport.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w,h,false);
    view.aspect=w/h;
    view.updateProjectionMatrix();
    dirty=true;
  };
  new ResizeObserver(resize).observe(viewport);

  function updateCamera() {
    const angle=directions[find('camera').value]??directions.iso;
    const portrait=Math.min(1,view.aspect);
    const distance=radius/Math.sin(THREE.MathUtils.degToRad(view.fov/2))*1.12/portrait;
    controls.target.copy(target);
    view.position.copy(target).add(new THREE.Vector3(...angle).normalize().multiplyScalar(distance));
    controls.update();
    dirty=true;
  }

  function style() {
    if (!root) return;
    const mode=find('display-mode').value;
    const pattern=selected?new RegExp(selected,'i'):null;
    const hidden=concealed?new RegExp(concealed,'i'):null;
    root.traverse(o=>{
      const cad=cadName(o);
      o.visible=!((mode!=='whole'&&shell.test(cad))||(mode==='inside'&&frameParts.test(cad))||(hidden&&hidden.test(cad)));
      if (!o.isMesh) return;
      o.userData.originalMaterial??=o.material;
      o.material=pattern&&pattern.test(cad)?highlightMaterial:o.userData.originalMaterial;
    });
    dirty=true;
  }

  function release(item) {
    if (!item) return;
    const geometries=new Set(),materials=new Set(),textures=new Set();
    item.traverse(o=>{
      if (!o.isMesh) return;
      geometries.add(o.geometry);
      for(const m of [o.material,o.userData.originalMaterial].flat().filter(Boolean)) if(m!==highlightMaterial) materials.add(m);
    });
    for(const m of materials) for(const v of Object.values(m)) if(v?.isTexture) textures.add(v);
    geometries.forEach(g=>g.dispose());
    materials.forEach(m=>m.dispose());
    textures.forEach(t=>t.dispose());
  }

  function scrub(next) {
    if (!action) return;
    time=THREE.MathUtils.clamp(next,0,duration);
    action.enabled=true;
    action.paused=true;
    action.time=time;
    mixer.update(0);
    range.value=String(time);
    find('time-readout').value=Number(time).toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+' с';
    dirty=true;
  }

  function setPlaying(value) {
    playing=value;
    play.textContent=value?'Пауза':'Пуск';
  }

  async function load(id) {
    const current=++token;
    const spec=scenarios.find(s=>s.id===id);
    setPlaying(false);
    play.disabled=range.disabled=find('restart').disabled=true;
    message.textContent='Загрузка · '+spec.name;
    find('fallback').hidden=false;
    viewport.hidden=true;
    const loaded=await loader.loadAsync('./models/'+encodeURIComponent(id)+'.glb',event=>{
      if(current===token && event.total>0) message.textContent='Загрузка · '+Math.floor(event.loaded/event.total*100)+'%';
    }).catch(()=>{
      if(current===token) message.textContent='3D-файл не загрузился. Можно выбрать другой сценарий или открыть видео.';
    });
    if(!loaded) return;
    if(current!==token){release(loaded.scene);return;}
    if(root){world.remove(root);if(mixer)mixer.uncacheRoot(root);release(root);}
    root=loaded.scene;
    world.add(root);
    allocated=new THREE.Box3().setFromObject(root);
    const clip=new THREE.AnimationClip(id,-1,loaded.animations.flatMap(c=>c.tracks));
    duration=clip.duration;
    mixer=new THREE.AnimationMixer(root);
    action=mixer.clipAction(clip).setLoop(THREE.LoopOnce,1);
    action.clampWhenFinished=true;
    action.play();
    range.max=String(duration);
    scrub(spec.id==='01_Assembly'?Math.max(duration-.02,0):0);
    allocated.union(new THREE.Box3().setFromObject(root));
    allocated.getCenter(target);
    radius=Math.max(allocated.getSize(new THREE.Vector3()).length()*.45,.16);
    viewport.hidden=false;
    find('fallback').hidden=true;
    message.textContent='';
    resize();
    updateCamera();
    style();
    play.disabled=range.disabled=find('restart').disabled=find('reset').disabled=false;
    find('fullscreen').disabled=!stage.requestFullscreen;
    find('viewer-part').disabled=false;
  }

  play.addEventListener('click',()=>{
    if (!playing && time>=duration-.025) scrub(0);
    setPlaying(!playing);
  });
  find('restart').addEventListener('click',()=>{setPlaying(false);scrub(0);});
  range.addEventListener('input',()=>{setPlaying(false);scrub(Number(range.value));});
  find('camera').addEventListener('change',updateCamera);
  find('reset').addEventListener('click',()=>{find('camera').value='iso';updateCamera();});
  find('display-mode').addEventListener('change',style);
  find('fullscreen').addEventListener('click',()=>{
    if(document.fullscreenElement) document.exitFullscreen().catch(()=>{});
    else stage.requestFullscreen().catch(()=>{message.textContent='Полноэкранный режим недоступен в этом браузере.';});
  });
  document.addEventListener('fullscreenchange',resize);
  renderer.domElement.addEventListener('webglcontextlost',event=>{
    event.preventDefault();setPlaying(false);viewport.hidden=true;find('fallback').hidden=false;
    message.textContent='Графический контекст потерян. Видео доступны ниже.';
  });
  const onScreen=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;});
  let visible=true;
  onScreen.observe(stage);
  renderer.setAnimationLoop(()=>{
    const delta=Math.min(clock.getDelta(),.05);
    if(!visible||viewport.hidden) return;
    if(playing){
      const next=time+delta*Number(find('speed').value);
      if(next>=duration){
        if(find('repeat').checked) scrub(next%duration);
        else {scrub(duration);setPlaying(false);}
      } else scrub(next);
    }
    controls.update();
    if(dirty){renderer.render(world,view);dirty=false;}
  });
  return {load,highlight(pattern,hidden){selected=pattern;concealed=hidden;style();}};
}
