// Assemble the approved reusable asset packs, body choreography and editable face controls.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {ART, animateBody, ease, interval, mix} from './body.mjs';

const here=path.dirname(fileURLToPath(import.meta.url));
const root=process.env.RIGBY_SRC;
if(!root) throw new Error('Set RIGBY_SRC to the existing Rigby2D v0.6.2 source checkout.');
const load=name=>import(pathToFileURL(path.resolve(root,'src',name)));
const [{Skeleton,makeAttachment,makeBone,makeSlot},{Pose},{Animation,makeKey},
       {transform},{STEPPED},{capturePose},{zip,unzip},{decodePng}]=await Promise.all([
  'core/model.js','core/pose.js','core/animation.js','core/math.js','core/curve.js','core/poses.js',
  'editor/zip.js','mcp/png.js',
].map(load));
const json = async name=>JSON.parse(await fs.readFile(path.resolve(here,name),'utf8'));
const story=await json(process.argv[2]??'story.json');
const library=await json('expressions.json');
if (story.character!=='kiq-gym'||story.motion!=='treadmill-run') throw new Error('Unknown character or motion asset.');
const entries=unzip(await fs.readFile(path.resolve(here,'../rigby-gym-run/kiq-gym-run.rigby')));
const doc=Skeleton.fromJson(new TextDecoder().decode(entries.get('project.json')));
const byID=new Map(library.presets.map(p=>[p.id,p]));
for (const [,id] of story.faces) if (!byID.has(id)) throw new Error(`Unknown expression ${id}`);
const bone=name=>{
  const idx=doc.bones.findIndex(p=>p.name===name);
  if(idx<0) throw new Error(`Missing bone ${name}`);
  return idx;
};
const slot=name=>{
  const idx=doc.slots.findIndex(p=>p.name===name);
  if(idx<0) throw new Error(`Missing slot ${name}`);
  return idx;
};
const key=(anim,index,channel,t,v)=>anim.boneTimelineMut(index)[channel].push(makeKey(t,v));
const show=(anim,index,t,v)=>anim.slotTimelineMut(index).alpha.push(makeKey(t,v));
const select=(anim,index,t,v)=>anim.slotTimelineMut(index).attachment.push(makeKey(t,v,STEPPED));

doc.name=story.title;
doc.settings.frame={...story.camera};
doc.settings.fps=story.fps;
doc.animations=[];
doc.poses=[];
doc.controllers=[];
doc.audio=[];
for (const old of ['blink','mouth_worry','mouth_pant']) doc.slots[slot(old)].attachment=null;
const bgBytes=await fs.readFile(path.resolve(here,story.background.path));
entries.set(`images/${story.background.image}.png`,bgBytes);
const head=bone('head');

for (const id of ['head_clean','eye_big','eye_small','pupil_big','pupil_small','brow_big','brow_small','lid_big','lid_small','mouth','blush']) {
  const bytes=await fs.readFile(path.join(here,'character',`${id}.png`));
  const image=decodePng(bytes);
  doc.images.push({name:id,path:null,width:image.width,height:image.height});
  entries.set(`images/${id}.png`,bytes);
}
doc.slots[slot('head')].attachments[0].image='head_clean';

function makeControl(name,parent,abs) {
  const p=new Pose(doc).world[parent];
  const [x,y]=p.inverse().apply(ART(abs));
  doc.bones.push(makeBone(name,parent,transform(x,y,-p.rotation()),0));
  return doc.bones.length-1;
}

function artSlot(name,id,driver,size) {
  doc.slots.push(makeSlot(name,driver,makeAttachment(name,id,transform(),...size.map(v=>v*1.2))));
  return doc.slots.length-1;
}

const blushing=[makeControl('cheek-left',head,[520,342]),makeControl('cheek-right',head,[731,334])];
artSlot('cheek-left','blush',blushing[0],[37,18]);
artSlot('cheek-right','blush',blushing[1],[30,16]);
const eyes=[makeControl('eye-left',head,[571,280]),makeControl('eye-right',head,[682,270])];
artSlot('eye-left','eye_big',eyes[0],[149,143]);
artSlot('eye-right','eye_small',eyes[1],[88,91]);
const pupils=[makeControl('pupil-left',eyes[0],[590,277]),makeControl('pupil-right',eyes[1],[672,269])];
artSlot('pupil-left','pupil_big',pupils[0],[38,38]);
artSlot('pupil-right','pupil_small',pupils[1],[25,25]);
const closedEyes=[makeControl('closed-left',head,[571,280]),makeControl('closed-right',head,[682,270])];
const lids=[artSlot('lid-left','lid_big',closedEyes[0],[115,22]),artSlot('lid-right','lid_small',closedEyes[1],[69,22])];
for (const id of lids) doc.slots[id].color[3]=0;
const brows=[makeControl('brow-left',head,[577,192]),makeControl('brow-right',head,[679,206])];
artSlot('brow-left','brow_big',brows[0],[76,26]);
artSlot('brow-right','brow_small',brows[1],[55,24]);

const mouth=makeControl('jaw',head,[631,369]);
const corners=[makeControl('mouth-corner-left',mouth,[566,369]),makeControl('mouth-corner-right',mouth,[696,369])];
const mouthSlot=artSlot('mouth-shape','mouth',mouth,[178,85]);

// One continuous mouth mesh. The corner bones raise and lower the edges without exchanging any drawings.
function mouthMesh() {
  const m=doc.slots[mouthSlot].attachments[0];
  const p=new Pose(doc);
  const weights=[],uvs=[],triangles=[];
  const cols=11,rows=5;
  for (let row=0;row<rows;row++) for (let col=0;col<cols;col++) {
    const u=col/(cols-1), v=row/(rows-1), side=u<.5?0:1;
    const weight=ease(Math.abs(u-.5)*2);
    const wp=p.world[mouth].apply([(u-.5)*m.width,(.5-v)*m.height]);
    const vertex=[{bone:mouth,weight:1-weight},{bone:corners[side],weight}].filter(x=>x.weight>1e-9);
    weights.push(vertex.map(e=>{
      const [x,y]=p.world[e.bone].inverse().apply(wp);
      return {...e,x,y};
    }));
    uvs.push(u,v);
    if(row<rows-1&&col<cols-1) {
      const a=row*cols+col;
      triangles.push(a,a+cols,a+1,a+1,a+cols,a+cols+1);
    }
  }
  doc.slots[mouthSlot].attachments[0]={...m,type:'mesh',uvs,triangles,weights,hull:0};
  delete doc.slots[mouthSlot].attachments[0].offset;
}
mouthMesh();

function sample(t,keys) {
  const [a,b,w]=interval(keys,t);
  const v=byID.get(a[1]).value, q=byID.get(b[1]).value;
  return Object.fromEntries(library.parameters.map((p,i)=>[p,mix(v[i],q[i],w)]));
}

function channels(f,blink=0) {
  const values=[];
  const attach=(id,transform)=>values.push([id,transform]);
  const eyeOpen=1-.955*blink;
  attach(eyes[0],{scale:[1.0,Math.max(.04,f.leftLid*eyeOpen)]});
  attach(eyes[1],{scale:[1.0,Math.max(.04,f.rightLid*eyeOpen)]});
  attach(pupils[0],{translate:[f.lookX*22,f.lookY*20],scale:[1-.1*blink,1-.90*blink]});
  attach(pupils[1],{translate:[f.lookX*17,f.lookY*15],scale:[1-.1*blink,1-.90*blink]});
  for (const [i,name] of ['left','right'].entries()) {
    attach(brows[i],{translate:[0,f[`${name}BrowY`]+blink*4],rotate:f[`${name}BrowAngle`]});
    attach(blushing[i],{translate:[i?-f.cheek*2:f.cheek*2,2*f.cheek],scale:[.10+.78*f.cheek,.12+.75*f.cheek]});
    attach(corners[i],{translate:[i?2:-2,f.mouthCurl*(i ? .90 : 1.03)]});
  }
  attach(mouth,{scale:[f.mouthW,f.mouthH],rotate:f.mouthAngle,translate:[0,-5*Math.max(0,f.mouthH-.75)]});
  return values;
}

function facialKeys(anim,t,f,blink=0) {
  for (const [index,values] of channels(f,blink)) {
    for (const [ch,value] of Object.entries(values)) key(anim,index,ch,t,value);
  }
  const closed=ease((blink-.62)/.30);
  for(const id of lids) show(anim,id,t,closed);
  for(const name of ['eye-left','eye-right','pupil-left','pupil-right']) show(anim,slot(name),t,1-closed);
}

const name='gym-run-v2';
const scene=new Animation(name,story.durationSeconds);
scene.markers=story.beats.map(([time,label])=>({name:label,time}));
doc.animations.push(scene);
const contact=animateBody({doc,Pose,story,scene,bone,slot,key,show,select,
                           limits:{contactErrorPx:3},sampleFace:t=>sample(t,story.faces)});
const renderedFrames=Math.round(story.durationSeconds*story.fps);
for(let frame=0;frame<=renderedFrames;frame++) {
  const t=frame/story.fps;
  const blink=Math.max(0,...story.blinks.map(([start,length])=>{
    const u=(t-start)/length;
    return u<0||u>1 ? 0 : ease(u/.40)*(1-ease((u-.40)/.60));
  }));
  facialKeys(scene,t,sample(t,story.faces),blink);
}

// The preset atlas holds each expression before easing towards the next. The native Pose library
// and facial controllers expose the same poses independently of this exercise animation.
const presetDuration=library.presets.length*.5;
const gallery=new Animation('expression-library',presetDuration);
const faceOnly=new Set(channels(sample(0,story.faces)).map(([i])=>i));
faceOnly.add(head);
faceOnly.add(bone('antenna-base'));
const galleryKeys=[];
for (const [i,p] of library.presets.entries()) {
  const begin=i*.5;
  galleryKeys.push([begin,p.id],[begin+.28,p.id]);
  gallery.markers.push({name:p.label,time:begin});
  const staticPose=new Animation(p.id,1);
  const face=sample(0,[[0,p.id]]);
  facialKeys(staticPose,0,face);
  key(staticPose,head,'rotate',0,face.headAngle);
  key(staticPose,bone('antenna-base'),'rotate',0,face.antennaAngle);
  const pose=new Pose(doc);
  pose.apply(doc,staticPose,0,1);
  doc.poses.push(capturePose(doc,pose,p.label,[...faceOnly],[]));
  if(p.id!=='neutral') doc.controllers.push({name:p.label,from:'평상시',to:p.label,value:0});
}
for (let frame=0;frame<=Math.round(presetDuration*story.fps);frame++) {
  const t=frame/story.fps, f=sample(t,galleryKeys);
  facialKeys(gallery,t,f);
  key(gallery,head,'rotate',t,f.headAngle);
  key(gallery,bone('antenna-base'),'rotate',t,f.antennaAngle);
}
doc.animations.push(gallery);

entries.delete('audio/soundtrack.wav');
try {
  const wav=await fs.readFile(path.join(here,'soundtrack.wav'));
  doc.audio=[{sound:'soundtrack.wav',animation:name,offset:0,volume:1}];
  entries.set('audio/soundtrack.wav',wav);
} catch(e) {
  if(e.code!=='ENOENT') throw e;
}
const structuralError=doc.validate();
if(structuralError) throw new Error(structuralError);
entries.set('project.json',new TextEncoder().encode(doc.toJson()));
await fs.writeFile(path.join(here,'kiq-gym-run-v2.rigby'),zip([...entries].map(([path,bytes])=>({path,bytes}))));
await fs.writeFile(path.join(here,'motion-check.json'),JSON.stringify({
  ...contact, frames:renderedFrames,fps:story.fps,presets:doc.poses.map(p=>p.name),
  face_control_bones:[...faceOnly].map(i=>doc.bones[i].name),
  meshes:doc.slots.flatMap(s=>s.attachments.filter(a=>a.type==='mesh').map(a=>a.name)),
  ik:doc.ik.map(x=>x.name),camera:story.camera,
},null,2)+'\n');
