// Authored treadmill motion. The caller supplies a Rigby project and its key-writing functions.
export const mix = (a,b,w)=>a+(b-a)*w;
export const clamp = (v,a=0,b=1)=>Math.max(a,Math.min(b,v));
export const ease = v=>{const q=clamp(v); return q*q*(3-2*q);};
const sub = (a,b)=>[a[0]-b[0],a[1]-b[1]];
const wrap = n=>n-Math.floor(n);
export const SCREEN = ([x,y])=>[2*x,1920-2*y];
export const ART = ([x,y])=>SCREEN([229+(x-566)*.6,550+(y-505)*.6]);
const rotate = ([x,y],d)=>{
  const a=d*Math.PI/180, s=Math.sin(a),c=Math.cos(a);
  return [x*c-y*s,x*s+y*c];
};

export function interval(keys,t) {
  const i=keys.findIndex(([time])=>time>t);
  if (i<0) return [keys.at(-1),keys.at(-1),0];
  if (i===0) return [keys[0],keys[0],0];
  return [keys[i-1],keys[i],ease((t-keys[i-1][0])/(keys[i][0]-keys[i-1][0]))];
}

function running(keys,t) {
  const [a,b,w]=interval(keys,t);
  return a.slice(1).map((v,i)=>mix(v,b[i+1],w));
}

function hermite(a,da,b,db,t) {
  const q=t*t,r=q*t;
  return (2*r-3*q+1)*a+(r-2*q+t)*da+(-2*r+3*q)*b+(r-q)*db;
}

export function animateBody({doc,Pose,story,limits,scene,bone,slot,key,show,select,sampleFace}) {
  const {fps,durationSeconds} = story;
  const frames = Math.round(durationSeconds*fps);
  const contacts=[], toeChecks=[];
  const planted=[false,false];
  const pose = new Pose(doc);
  const lookup = {
    hip:bone('hip'), chest:bone('chest'), head:bone('head'),
    antenna:[bone('antenna-base'),bone('antenna-tip')], towel:[bone('towel-base'),bone('towel-tip')],
    shadow:bone('ground-shadow'),
    arms:['near_arm','far_arm'].map(n=>bone(`${n}-IK`)),
  };
  const footPad=sub(ART([657,683]),ART([608,616]));
  const legs=['front_leg','rear_leg'].map((n,i)=>({
    goal:bone(`${n}-IK`), lower:bone(`${n}-lower`),
    shoe:bone(`${i?'trainer_far':'trainer'}-ankle`), pad:footPad.map(v=>v*(i ? .84 : 1)),
  }));
  const put = (index,t,world)=>{
    const {x,y}=doc.bones[index].setup;
    key(scene,index,'translate',t,sub(world,[x,y]));
  };
  const rotation=(i,t,d)=>key(scene,i,'rotate',t,d);
  const scale=(i,t,v)=>key(scene,i,'scale',t,v);
  let phase=.27, travel=0, sag=0, antennaLag=0, antennaSpeed=0, towelLag=0, towelSpeed=0;
  let maxFootError=0,leftPlants=0,rightPlants=0;

  const sweat = Array.from({length:4},(_,i)=>({id:slot(`sweat-${i}`),bone:bone(`sweat-motion-${i}`)}));
  for (const {id} of sweat) select(scene,id,0,doc.slots[id].attachments[0].name);
  for (let frame=0;frame<=frames;frame++) {
    const t=frame/fps, [speed,effort,lean]=running(story.running,t);
    const emotion=sampleFace(t);
    const a=phase*Math.PI*2;
    const anticipation=-5.5*Math.sin(Math.PI*clamp((t-.66)/.36))
                       -3.7*Math.sin(Math.PI*clamp((t-1.60)/.33));
    const alarm=9*Math.sin(Math.PI*clamp((t-1.94)/.50));
    const stride=56+31*effort, stance=.49-.095*effort;
    const bounce=(3.5+3.9*effort)*(1-Math.cos(a*2-.56));
    const squash=(bounce-6)*.0037;
    const drift=4.4*Math.sin(t*3)-9*effort+3*alarm*.18;
    sag=mix(sag,-3.6*effort,.18);
    key(scene,lookup.hip,'translate',t,[drift*2,2*(bounce+sag+anticipation)]);
    rotation(lookup.chest,t,-7.4*lean+1.8*Math.sin(a-.22)+alarm*.38);
    scale(lookup.chest,t,[1-squash*.72,1+squash]);
    rotation(lookup.head,t,emotion.headAngle+4.0*lean+Math.sin(a-.65)*2);

    antennaSpeed=(antennaSpeed+(Math.sin(a)*7+emotion.antennaAngle*.66-antennaLag)*.29)*.72;
    antennaLag+=antennaSpeed;
    towelSpeed=(towelSpeed+(Math.sin(a-.5)*16-8.5*effort-towelLag)*.25)*.78;
    towelLag+=towelSpeed;
    rotation(lookup.antenna[0],t,antennaLag*.64);
    rotation(lookup.antenna[1],t,antennaLag*1.17-antennaSpeed*.86);
    rotation(lookup.towel[0],t,towelLag*.69);
    rotation(lookup.towel[1],t,towelLag*.94-towelSpeed*.90);
    scale(lookup.shadow,t,[1-.014*bounce,1-.02*bounce]);
    show(scene,slot(story.props.shadow),t,.89-bounce*.028);

    for (const [i,leg] of legs.entries()) {
      const p=wrap(phase+i*.5), ground=p<=stance;
      const u=ground ? p/stance : (p-stance)/(1-stance);
      const derivative=-(1-stance)/stance;
      const sweep=ground ? .5-u : hermite(-.5,derivative,.5,derivative,u);
      const lift=ground?0:(17+36*effort)*Math.sin(Math.PI*u)**1.40;
      const sole=SCREEN([(i?223:247)+stride*sweep,(i?629:638)-lift]);
      const tilt=ground ? -10*(1-ease(u/.23))+23*ease((u-.76)/.24)
                        : mix(23,-10,ease(u))+25*Math.sin(2*Math.PI*u);
      const angle=-29-tilt;
      const ankle=sub(sole,rotate(leg.pad,angle));
      put(leg.goal,t,ankle);
      put(leg.shoe,t,ankle);
      rotation(leg.shoe,t,angle);
      if (ground&&!planted[i]&&frame<frames) contacts.push({frame,time:t,side:i?'right':'left'});
      planted[i]=ground;
      if (frame<frames) toeChecks.push({frame,leg,sole,ankle,ground,side:i});

      const arm=lookup.arms[i];
      const base=doc.bones[arm].setup;
      const swing=Math.sin(a+(i?0:Math.PI)-.50);
      const reach=(16+13*effort)*swing+drift+alarm*(i?-.36:.58);
      const armY=bounce+sag-anticipation*.48-7.8*swing+6*effort+alarm*.34;
      put(arm,t,[base.x+2*reach,base.y+armY*2]);
    }
    for (let i=0;i<8;i++) {
      const x=54+wrap(i/8-travel/355)*345;
      put(bone(`belt-motion-${i}`),t,SCREEN([x,624+i%4*3.8]));
      show(scene,slot(`belt-${i}`),t,Math.min(ease((x-53)/29),ease((400-x)/30))*(.25+.57*effort));
    }
    for (const [i,s] of sweat.entries()) {
      const start=2.77+i*.24;
      const p=t<start?0:wrap((t-start)/.78);
      const side=i%2?-1:1;
      put(s.bone,t,SCREEN([264+side*(98+64*p)+drift,382-82*p+121*p*p-i*9]));
      rotation(s.bone,t,side*(-25+85*p));
      show(scene,s.id,t,ease(p*9)*(1-ease((p-.39)/.59))*ease((t-start)/.08)*(1-ease((t-4.00)/.29)));
    }
    phase+=running(story.running,(frame+.5)/fps)[0]/fps;
    travel+=stride*speed/stance/fps;
  }
  for (const entry of toeChecks) {
    const {frame,leg,sole,ground}=entry;
    pose.reset(doc);
    pose.apply(doc,scene,frame/fps,1);
    pose.updateWorld(doc);
    const contact=pose.world[leg.shoe].apply(leg.pad);
    const solved=pose.world[leg.lower].apply([doc.bones[leg.lower].length,0]);
    const soleError=Math.hypot(...sub(contact,sole));
    const ankleError=Math.hypot(...sub(solved,entry.ankle));
    if (ground) {
      if (entry.side) rightPlants++; else leftPlants++;
      maxFootError=Math.max(maxFootError,soleError,ankleError);
    }
  }
  if (maxFootError > limits.contactErrorPx) throw new Error(`Contact target missed by ${maxFootError.toFixed(2)} px`);
  return {contacts,maxFootError,leftPlants,rightPlants};
}
