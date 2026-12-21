// Compile the approved KIQ plates and authored motion into a native Rigby2D project.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const home = path.dirname(fileURLToPath(import.meta.url));
const upstream = process.env.RIGBY_SRC;
if (!upstream) throw new Error('Set RIGBY_SRC to the pinned Rigby2D source checkout.');
const load = name => import(pathToFileURL(path.resolve(upstream, 'src', name)));
const [model, math, poses, timeline, curves, auto, meshgen, geometry, png, archive] = await Promise.all([
  'core/model.js', 'core/math.js', 'core/pose.js', 'core/animation.js', 'core/curve.js',
  'core/autorig.js', 'core/meshgen.js', 'core/meshgeom.js', 'mcp/png.js', 'editor/zip.js',
].map(load));
const {Skeleton, makeBone, makeSlot, makeAttachment} = model;
const {transform, toAffine} = math;
const {Pose} = poses;
const {Animation, makeKey} = timeline;
const {STEPPED} = curves;

const rig = new Skeleton();
rig.name = 'KIQ – Hold That Pace';
rig.workspace = 'film';
rig.settings = {fps: 30, width: 1080, height: 1920, background: [1, 1, 1, 1],
                frame: {x: 540, y: 960, scale: 1}};
rig.settingsInFile = true;
const art = new Map();
const reg = JSON.parse(await fs.readFile(path.join(home, 'art/registration.json')));
const byteEncoder = new TextEncoder();
const lerp = (a,b,s) => a+(b-a)*s;
const limit = (x, a=0, b=1) => Math.max(a,Math.min(b,x));
const smooth = u => {const v=limit(u); return v*v*(3-2*v);};
const add = (a,b) => [a[0]+b[0],a[1]+b[1]];
const sub = (a,b) => [a[0]-b[0],a[1]-b[1]];
const world = ([x,y]) => [x*2,1920-y*2];
const actor = ([x,y]) => [229+(x-566)*.60,550+(y-505)*.60];
const point = p => world(actor(p));
const deg = (x,y) => Math.atan2(y,x)*180/Math.PI;
const rotate = ([x,y],a) => {
  const s = Math.sin(a*Math.PI/180), c = Math.cos(a*Math.PI/180);
  return [x*c-y*s,x*s+y*c];
};
const sourceOrder = ['background','belt-line','shadow','rear_leg','trainer_far','far_arm','jacket',
                     'head','antenna','blink','mouth_worry','mouth_pant','towel','near_arm',
                     'front_leg','trainer','sweat','foreground'];

for (const name of sourceOrder) {
  const bytes = await fs.readFile(path.join(home, 'art', `${name}.png`));
  const decoded = png.decodePng(bytes);
  art.set(name,{bytes,...decoded,alpha:png.alphaOf(decoded)});
  rig.images.push({name,path:null,width:decoded.width,height:decoded.height});
}

function region(name, image, at, size, visible=true) {
  const attachment = makeAttachment(name,image,transform(...world(at)),...size.map(v=>v*2));
  const slot = makeSlot(name,0,attachment);
  if (!visible) slot.attachment=null;
  rig.slots.push(slot);
  return rig.slots.length-1;
}

function part(name) {
  const [x0,y0,x1,y1] = reg[name];
  const toStage = name === 'foreground' ? p=>p : actor;
  const a=toStage([x0,y0]), b=toStage([x1,y1]);
  return region(name,name,[(a[0]+b[0])/2,(a[1]+b[1])/2],sub(b,a));
}

region('background','background',[270,480],[540,960]);
const belt = Array.from({length:8},(_,i)=>region(`belt-${i}`,'belt-line',[0,0],[47-i%3*8,2.2]));
const shadow = region('shadow','shadow',[235,635],[140,24]);
for (const name of sourceOrder.slice(3,-2)) part(name);
const sweat = Array.from({length:4},(_,i)=>region(`sweat-${i}`,'sweat',[0,0],[14,19],false));
part('foreground');
const slotIndex = name => rig.slots.findIndex(s=>s.name===name);
const boneIndex = name => rig.bones.findIndex(b=>b.name===name);

// Let Rigby infer and weight the compact torso, plus neck/head. Curled limbs have artist-set joints.
const roles = Object.fromEntries(rig.slots.map(({name})=>[name,'none']));
Object.assign(roles,{jacket:'torso',head:'head'});
const autoReport = auto.autoRig(rig,name=>art.get(name)?.alpha,{roles,meshes:'deforming',ik:true});
const hip=boneIndex('hip'), chest=boneIndex('chest'), head=boneIndex('head');
if (Math.min(hip,chest,head)<1) throw new Error('AutoRig failed to create the torso and head chain.');

function addBone(name, parent, at, end=at) {
  const parentWorld=new Pose(rig).world[parent];
  const where=parentWorld.inverse().apply(at);
  const absoluteRotation=at===end ? 0 : deg(...sub(end,at));
  rig.bones.push(makeBone(name,parent,transform(...where,absoluteRotation-parentWorld.rotation()),Math.hypot(...sub(end,at))));
  return rig.bones.length-1;
}

function bind(slotId, boneId) {
  const s=rig.slots[slotId], pose=new Pose(rig);
  for (const att of s.attachments) model.moveAttachment(att,pose.world[boneId].inverse().mul(pose.world[s.bone]));
  s.bone=boneId;
}

function skin(name, bones) {
  const i=slotIndex(name), s=rig.slots[i], old=s.attachments[0];
  const {alpha}=art.get(name);
  const result=meshgen.generateMesh(alpha,{points:40,expand:2,interior:'medium',islands:'merge'});
  if (!result) throw new Error(`No Rigby mesh for ${name}`);
  const pose=new Pose(rig);
  const texture=pose.world[s.bone].mul(toAffine(old.offset));
  const points=result.uvs.reduce((out,u,j,list)=> {
    if (j%2===0) out.push(texture.apply([(u-.5)*old.width,(.5-list[j+1])*old.height]));
    return out;
  },[]);
  const segments=bones.map(bone=>({bone,from:pose.world[bone].apply([0,0]),
                                  to:pose.world[bone].apply([rig.bones[bone].length,0])}));
  const weights=geometry.autoWeights(points,segments).map((weights,j)=>weights.map(({bone,weight})=>{
    const [x,y]=pose.world[bone].inverse().apply(points[j]);
    return {bone,x,y,weight};
  }));
  s.attachments[0]={name:old.name,type:'mesh',image:old.image,width:old.width,height:old.height,
                    uvs:result.uvs,triangles:result.triangles,hull:result.hull,edges:result.edges,weights};
  s.bone=bones[0];
}

function limb(name,parent,points,isLeg) {
  const [a,b,c]=points.map(point);
  const upper=addBone(`${name}-upper`,parent,a,b);
  const lower=addBone(`${name}-lower`,upper,b,c);
  const goal=addBone(`${name}-IK`,0,c);
  skin(name,[upper,lower]);
  const [[ax,ay],[bx,by]]=[sub(b,a),sub(c,b)];
  rig.ik.push({name:`${name}-bend`,order:rig.ik.length,skinRequired:false,bones:[upper,lower],target:goal,
               mix:1,softness:0,bendPositive:isLeg ? false : ax*by-ay*bx>0,
               compress:false,stretch:isLeg,uniform:false});
  return {goal,upper,lower};
}

function follow(name,parent,points) {
  const [a,b,c]=points.map(point);
  const first=addBone(`${name}-base`,parent,a,b);
  const last=addBone(`${name}-tip`,first,b,c);
  skin(name,[first,last]);
  return [first,last];
}

const antennas=follow('antenna',head,[[608,115],[620,75],[629,27]]);
const towel=follow('towel',chest,[[458,349],[478,399],[478,467]]);
const arms = [limb('near_arm',chest,[[782,420],[815,387],[823,321]],false),
              limb('far_arm',chest,[[447,369],[389,375],[365,439]],false)];
const heelRest=point([608,616]);
const soleRest=point([657,683]);
const legs = [limb('front_leg',hip,[[523,510],[576,548],[608,616]],true),
              limb('rear_leg',hip,[[625,509],[541,535],[478,565]],true)];
for (const [i,name] of ['trainer','trainer_far'].entries()) {
  const id=slotIndex(name), att=rig.slots[id].attachments[0];
  const end=new Pose(rig).world[legs[i].goal].apply([0,0]);
  const size=i ? .84 : 1;
  const savedOrigin=[att.offset.x,att.offset.y];
  const translated=add(end,sub(savedOrigin,heelRest).map(v=>v*size));
  Object.assign(att.offset,{x:translated[0],y:translated[1]});
  att.width*=size;
  att.height*=size;
  const shoe=addBone(`${name}-ankle`,0,end);
  bind(id,shoe);
  Object.assign(legs[i],{shoe,pad:sub(soleRest,heelRest).map(v=>v*size)});
}

for (const name of ['blink','mouth_worry','mouth_pant']) {
  const id=slotIndex(name);
  bind(id,head);
  rig.slots[id].attachment=null;
}
const movingArt = (id,name)=>{
  const bone=addBone(name,0,[0,0]);
  bind(id,bone);
  // These overlays were authored around a zero pixel translation, with their initial y at the top.
  const att=rig.slots[id].attachments[0];
  att.offset.y-=1920;
  return bone;
};
const beltBones=belt.map((id,i)=>movingArt(id,`belt-motion-${i}`));
const sweatBones=sweat.map((id,i)=>movingArt(id,`sweat-motion-${i}`));
const shadowBone=addBone('ground-shadow',0,world([235,635]));
bind(shadow,shadowBone);

const scene=new Animation('gym-run',5);
scene.markers=['Confident','Accelerating','Uh-oh','All out','Back in control']
  .map((name,time)=>({name,time}));
rig.animations.push(scene);
const key=(bone,channel,t,value)=>scene.boneTimelineMut(bone)[channel].push(makeKey(t,value));
const select=(slot,t,value)=>scene.slotTimelineMut(slot).attachment.push(makeKey(t,value,STEPPED));
const translate=(bone,t,absolute)=>{
  const {x,y}=rig.bones[bone].setup;
  key(bone,'translate',t,sub(absolute,[x,y]));
};
const visibility=(slot,t,a)=>scene.slotTimelineMut(slot).alpha.push(makeKey(t,a));
const roll=(bone,t,rotation)=>key(bone,'rotate',t,rotation);
const cadence=t=>1.46+.3*smooth(t)-.72*smooth((t-4.02)/.88)+.6*smooth((t-1)/.93)+.30*smooth(t-3);
const frac=x=>x-Math.floor(x);
const contacts=[];
const evaluation=[];
let phase=.17, travel=0;
const prior=[false,false];
const fps=30;
const breath=t=>Math.sin(2*Math.PI*t*2.02);
const express=(name,inFrame,outFrame)=>{
  select(slotIndex(name),inFrame/fps,name);
  select(slotIndex(name),outFrame/fps,null);
};
for (const [start,end] of [[18,20],[50,52],[84,86],[118,120],[139,141]]) express('blink',start,end);
for (const [start,end] of [[60,73],[86,97],[106,118]]) express('mouth_worry',start,end);
for (const [start,end] of [[73,86],[97,106],[118,125]]) express('mouth_pant',start,end);

for (let j=0;j<=150;j++) {
  const t=j/fps;
  const speed=cadence(t), effort=smooth((t-1)/.95)*(1-smooth((t-4.02)/.74));
  const gasp=smooth((t-1.94)/.16)*(1-smooth((t-4.08)/.37));
  const lean=1.5+4*effort;
  const stride=64+13*effort, stance=.445-.055*effort;
  const a=phase*2*Math.PI;
  const bounce=(4.3+1.9*effort)*(1-Math.cos(a*2-.75));
  const xDrift=Math.sin(t*2.4)*2-7*effort;
  key(hip,'translate',t,[xDrift*2,bounce*2]);
  roll(chest,t,-lean+2.6*Math.sin(a)+.8*breath(t));
  key(chest,'scale',t,[1-.022*Math.sin(a*2),1+.027*Math.sin(a*2)]);
  roll(head,t,lean*.62+1.5*Math.sin(a-.42)+3*gasp*Math.sin(6*t));
  roll(antennas[0],t,6.5*Math.sin(a-.76)+5*effort);
  roll(antennas[1],t,8*Math.sin(a-1.44)+7*effort);
  roll(towel[0],t,-8*Math.sin(a-.75)-8*effort);
  roll(towel[1],t,-14*Math.sin(a-1.42)-7*effort);
  key(shadowBone,'scale',t,[1-.017*bounce,1-.018*bounce]);
  visibility(shadow,t,.94-bounce*.036);

  for (const [i,leg] of legs.entries()) {
    const p=frac(phase+i*.5), near=i===0;
    const walking=p<=stance;
    const u=walking ? p/stance : (p-stance)/(1-stance);
    const sweep=walking ? .5-u : -.5+smooth(u)-.12*Math.sin(2*Math.PI*u);
    const lift=walking ? 0 : (24+18*effort)*Math.sin(Math.PI*u)**1.45;
    const sole=world([(near ? 246 : 223)+stride*sweep,(near ? 638 : 629)-lift]);
    const tilt=walking ? -7*(1-smooth(u/.24))+16*smooth((u-.71)/.29) : lerp(16,-7,u)+22*Math.sin(2*Math.PI*u);
    const angle=-29-tilt;
    const ankle=sub(sole,rotate(leg.pad,angle));
    translate(leg.goal,t,ankle);
    translate(leg.shoe,t,ankle);
    roll(leg.shoe,t,angle);
    if (walking && !prior[i]) contacts.push({frame:j,time:t,side:near?'left':'right'});
    prior[i]=walking;
    if (j<150) evaluation.push({frame:j,leg:i,walking,sole,ankle});

    const fist=arms[i].goal, rest=rig.bones[fist].setup;
    const armSwing=Math.sin(a+(near ? Math.PI : 0)-.6);
    translate(fist,t,[rest.x+xDrift*2+(15+8*effort)*armSwing*2,
                      rest.y+bounce*1.6+(.4-armSwing)*16+9*gasp]);
  }

  for (const [i,bone] of beltBones.entries()) {
    const x=54+frac(i/8-travel/355)*346, y=624+4*(i%4);
    translate(bone,t,world([x,y]));
    const edge=Math.min(smooth((x-53)/28),smooth((400-x)/29));
    visibility(belt[i],t,edge*(.33+.39*effort));
  }
  for (const [i,bone] of sweatBones.entries()) {
    const start=2.76+i*.24;
    const u=t<start ? 0 : frac((t-start)/.82);
    const sign=i%2 ? -1 : 1;
    const visible=t>=start && t<4.19;
    translate(bone,t,world([264+sign*(97+59*u)+xDrift,398-83*u+109*u*u+bounce*.3-i*11]));
    roll(bone,t,sign*(-27+74*u));
    visibility(sweat[i],t,visible ? smooth(u*8)*(1-smooth((u-.44)/.56))*.95 : 0);
  }
  phase+=cadence((j+.5)/fps)/fps;
  travel+=stride*speed/stance/fps;
}
for (const id of sweat) select(id,0,rig.slots[id].attachments[0].name);

const checks={left_plant_frames:0,right_plant_frames:0,max_IK_ankle_error_px:0,max_sole_error_px:0};
const poseset=new Pose(rig);
for (const {frame,leg:index,walking,sole,ankle} of evaluation) {
  const leg=legs[index];
  poseset.reset(rig);
  poseset.apply(rig,scene,frame/fps,1);
  poseset.updateWorld(rig);
  if (walking) checks[index ? 'right_plant_frames' : 'left_plant_frames']++;
  const solved=poseset.world[leg.lower].apply([rig.bones[leg.lower].length,0]);
  const ground=poseset.world[leg.shoe].apply(leg.pad);
  checks.max_IK_ankle_error_px=Math.max(checks.max_IK_ankle_error_px,Math.hypot(...sub(solved,ankle)));
  checks.max_sole_error_px=Math.max(checks.max_sole_error_px,Math.hypot(...sub(ground,sole)));
}

const entries=[...art].map(([name,data])=>({path:`images/${name}.png`,bytes:data.bytes}));
const audioFile=path.join(home,'soundtrack.wav');
try {
  const wav=await fs.readFile(audioFile);
  rig.audio=[{sound:'soundtrack.wav',animation:'gym-run',offset:0,volume:1}];
  entries.push({path:'audio/soundtrack.wav',bytes:wav});
} catch (e) {if (e.code!=='ENOENT') throw e;}
const error=rig.validate();
if (error) throw new Error(error);
entries.unshift({path:'project.json',bytes:byteEncoder.encode(rig.toJson())});
await fs.writeFile(path.join(home,'kiq-gym-run.rigby'),archive.zip(entries));
await fs.writeFile(path.join(home,'motion-check.json'),JSON.stringify({autorig:autoReport,
  bones:rig.bones.length, weighted_meshes:rig.slots.filter(s=>s.attachments[0].weights).map(s=>s.name),
  ik:rig.ik.map(c=>c.name), checks, contacts, duration_s:5, fps},null,2)+'\n');
console.log(checks);
