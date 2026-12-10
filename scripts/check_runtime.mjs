import {strict as assert} from 'node:assert';
import {registerHooks} from 'node:module';
import {readFile} from 'node:fs/promises';
const file=p=>new URL('../'+p,import.meta.url);
const threeURL=file('public/vendor/three/three.module.js');
registerHooks({resolve(specifier,context,next){
  return specifier==='three'?{url:threeURL.href,shortCircuit:true}:next(specifier,context);
}});
const THREE=await import(threeURL);
const {GLTFLoader}=await import(file('public/vendor/three/addons/loaders/GLTFLoader.js'));
const {scenarios}=await import(file('src/data.js'));
const checks=[];
for(const scene of scenarios){
  const buffer=await readFile(file('models/'+scene.id+'.glb'));
  const data=buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength);
  const item=await new GLTFLoader().parseAsync(data,'');
  const clip=new THREE.AnimationClip(scene.id,-1,item.animations.flatMap(a=>a.tracks));
  assert(item.scene && clip.duration>12 && clip.tracks.length>70);
  let moving;
  const marker=scene.id==='01_Assembly'?/^GuardFront/:/^F1_DistBody/;
  item.scene.traverse(obj=>{if(marker.test(obj.userData.cad_name||obj.name))moving=obj;});
  assert(moving,scene.id);
  const mix=new THREE.AnimationMixer(item.scene);
  const controller=mix.clipAction(clip).setLoop(THREE.LoopOnce,1);
  controller.clampWhenFinished=true;
  controller.play();controller.paused=true;
  controller.time=0;mix.update(0);
  const from=moving.position.clone(), q=moving.quaternion.clone();
  controller.time=clip.duration*(scene.id==='01_Assembly'?.94:.46);mix.update(0);
  assert(moving.position.distanceTo(from)>.001||moving.quaternion.angleTo(q)>.001,'Pose did not change: '+scene.id);
  checks.push([scene.id,clip.tracks.length,clip.duration.toFixed(2)]);
}
const catalog=JSON.parse(await readFile(file('public/files.json'),'utf8'));
for(const [label,path,bytes] of catalog.files)assert.equal((await readFile(file(path))).length,bytes,label);
console.log(JSON.stringify({scenes:checks,downloads:catalog.files.length}));
