"""Build the native Synfig scene from hand-registered original raster parts."""
from pathlib import Path
from xml.etree import ElementTree as E
import json
import math

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'project'
SUB=E.SubElement
PAIR='pair_bone_object_bone_object'
SCALE=.58
FPS=30
ART={
    'head':(((620,405),(620,144)),123),
    'antenna':(((608,115),(625,69),(632,19)),36),
    'jacket':(((598,503),(600,459),(588,416)),110),
    'towel':(((462,351),(473,410),(474,459)),35),
    'near_arm':(((782,420),(815,387),(823,321)),35),
    'far_arm':(((447,369),(389,375),(365,439)),36),
    'front_leg':(((523,510),(576,548),(608,599)),52),
    'rear_leg':(((627,510),(545,536),(475,566)),45),
    'trainer':(((608,616),(660,676)),55),
    'trainer_far':(((608,616),(660,676)),55),
    'blink':(((620,405),(620,144)),123),
}
# Exact body keys for expression and overlapping motion are reusable independently.
BLINKS=(19,20,21,57,58,59)


def add(a,b):
    return a[0]+b[0],a[1]+b[1]


def sub(a,b):
    return a[0]-b[0],a[1]-b[1]


def times(v,s):
    return v[0]*s,v[1]*s


def rot(v,deg):
    d=math.radians(deg)
    return v[0]*math.cos(d)-v[1]*math.sin(d),v[0]*math.sin(d)+v[1]*math.cos(d)


def reg(p):
    return 242+(p[0]-566)*SCALE,552+(p[1]-505)*SCALE


def units(p):
    return (p[0]-270)/120,(480-p[1])/120


def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)


def hermite(a,va,b,vb,u):
    return ((2*u**3-3*u*u+1)*a+(u**3-2*u*u+u)*va+
            (-2*u**3+3*u*u)*b+(u**3-u*u)*vb)


def leg_joint(hip,ankle,upper,lower):
    delta=sub(ankle,hip)
    distance=max(.1,math.hypot(*delta))
    direction=times(delta,1/distance)
    stretch=max(1,distance/((upper+lower)*.98))
    upper*=stretch
    lower*=stretch
    mid=(distance*distance+upper*upper-lower*lower)/(2*distance)
    mid=min(upper,max(-upper,mid))
    bend=math.sqrt(max(0,upper**2-mid**2))
    return add(add(hip,times(direction,mid)),times((direction[1],-direction[0]),bend))


def cycle(frame):
    # Integrate the cadence smoothly during the acceleration interval.
    t=frame/FPS
    r=max(0,min(1,t-1))
    integral=1.66*t+.73*(r**3-.5*r**4+max(0,t-2))
    cadence=1.66+.73*smooth(r)
    return integral+.15,cadence


def poses(frame):
    t=frame/FPS
    phase,cadence=cycle(frame)
    angle=phase*2*math.pi
    accel=smooth((t-1)/.92)
    bob=6*(1-math.cos(2*angle))
    drift=-9*accel+2.4*math.sin(angle*.51)
    root=(drift,-bob+3*accel)
    actor={}
    contacts={}
    chest=reg((598,503))
    head_or=reg((620,405))
    head_tilt=-2-6*accel+2.8*math.sin(angle+.4)
    head_shift=add(root,(2.0+3.4*accel,1.7*math.sin(angle*2-.55)))

    def head_motion(p):
        return add(add(head_or,head_shift),rot(sub(reg(p),head_or),head_tilt))

    for name in ('head','blink'):
        actor[name]=tuple(head_motion(p) for p in ART[name][0])
    antenna=[head_motion(p) for p in ART['antenna'][0]]
    antenna[1]=add(antenna[1],(-2+2.9*math.sin(angle-.9),1.3*math.cos(2*angle)))
    antenna[2]=add(antenna[2],(-5*accel+5.7*math.sin(angle-1.05),2.6*math.cos(angle-.8)))
    actor['antenna']=tuple(antenna)
    actor['jacket']=tuple(add(add(reg(p),root),(i*(1.1+2.1*accel+math.sin(angle)),i*math.sin(2*angle-.5)*1.7))
                        for i,p in enumerate(ART['jacket'][0]))
    actor['towel']=tuple(add(add(reg(p),root),(-i*(2+2.8*accel)+i*2.0*math.sin(angle-1.15),
                                             i*2.8*math.sin(angle-1.56)))
                        for i,p in enumerate(ART['towel'][0]))

    for far,leg,shoe,arm in ((False,'front_leg','trainer','near_arm'),(True,'rear_leg','trainer_far','far_arm')):
        p=(phase+(.5 if far else 0))%1
        stance=.42-.05*accel
        step=62+23*accel
        forward=step*.52
        back=-step*.48
        belt_phase_v=-step/stance
        v=-step*cadence/stance
        center=237+drift*.15+(-15 if far else 8)
        belt_y=628 if far else 637
        if p<=stance:
            u=p/stance
            x=forward-step*u
            lift=0.0
            shoe_tilt=-8*(1-smooth(u/.42))+16*smooth((u-.72)/.28)
        else:
            u=(p-stance)/(1-stance)
            x=hermite(back,belt_phase_v*(1-stance)*.47,forward,belt_phase_v*(1-stance)*.30,u)
            lift=(24+13*accel)*math.sin(math.pi*u)**1.4
            shoe_tilt=16*(1-u)-8*u+27*math.sin(2*math.pi*u)
        sole=(center+x,belt_y-lift)
        # Lift the contact anchor to the sole; rotate the foot around it.
        shoe_rest_origin=reg(ART[shoe][0][0])
        shoe_pad=reg((658,680))
        shoe_size=.85 if far else .96
        align=28+shoe_tilt
        heel=add(sole,times(rot(sub(shoe_rest_origin,shoe_pad),align),shoe_size))
        shoe_tail=add(sole,times(rot(sub(reg(ART[shoe][0][1]),shoe_pad),align),shoe_size))
        actor[shoe]=(heel,shoe_tail)
        hip=add(reg(ART[leg][0][0]),add(root,(6 if not far else -5,0)))
        actor[leg]=(hip,leg_joint(hip,heel,34 if far else 35,32),heel)
        contacts['far' if far else 'near']=dict(stance=p<=stance,sole=list(sole),belt_y=belt_y,speed=v,phase=p)

        base=[reg(q) for q in ART[arm][0]]
        a=angle+(math.pi if far else 0)
        val=math.sin(a-.55)
        lift_arm=3+9*accel
        actor[arm]=(add(base[0],root),
                    add(add(base[1],root),((10+7*accel)*val,6*math.cos(a+.17)-lift_arm*.45)),
                    add(add(base[2],root),((16+9*accel)*val,12*math.cos(a+.12)-lift_arm)))
    return actor,contacts,dict(root=root,chest=chest)


def child(parent,tag,value):
    e=SUB(parent,tag)
    if tag=='vector':
        for key,v in zip(('x','y'),value):
            SUB(e,key).text=fmt(v)
    elif tag=='string':
        e.text=value
    else:
        e.set('value',fmt(value))
    return e


def fmt(v):
    return f'{v:.8f}'.rstrip('0').rstrip('.') if isinstance(v,float) else str(v)


def param(parent,name,tag,value):
    return child(SUB(parent,'param',name=name),tag,value)


def animated(parent,tag,frames,interp='auto'):
    elem=SUB(parent,'animated',type=tag)
    for f,value in frames:
        child(SUB(elem,'waypoint',time=f'{f}f',before=interp,after=interp),tag,value)
    return elem


def segment(points,j):
    p,q=map(units,points[j:j+2])
    d=sub(q,p)
    return p,math.degrees(math.atan2(d[1],d[0])),math.hypot(*d)


def stable_id(n):
    return f'{n:032X}'


def bone(parent,n,name,values,radius,active):
    b=SUB(parent,'bone',type='bone_object',guid=stable_id(n))
    child(SUB(b,'name'),'string',name)
    SUB(SUB(b,'parent'),'bone_valuenode',type='bone_object',guid=stable_id(1))
    for index,(key,tag) in enumerate((('origin','vector'),('angle','angle'),('scalelx','real'))):
        node=SUB(b,key)
        series=[(frame,v[index]) for frame,v in values]
        if active:
            animated(node,tag,series)
        else:
            child(node,tag,series[0][1])
    for k,v in [('length',1),('width',radius),('tipwidth',radius),('scalex',1),('bone_depth',0)]:
        child(SUB(b,k),'real',v)


def image(c,name,corners,opacity=1):
    layer=SUB(c,'layer',type='import',active='true',version='0.1',desc=name)
    param(layer,'filename','string',f'layers/{name}.png')
    param(layer,'tl','vector',units(corners[:2]))
    param(layer,'br','vector',units(corners[2:]))
    param(layer,'amount','real',opacity)
    param(layer,'blend_method','integer',0)
    param(layer,'c','integer',2)
    return layer


def group(c,name):
    g=SUB(c,'layer',type='group',active='true',version='0.3',desc=name)
    param(g,'amount','real',1)
    param(g,'blend_method','integer',0)
    return g,SUB(SUB(g,'param',name='canvas'),'canvas')


def build():
    c=E.Element('canvas',version='1.2',width='1080',height='1920',fps='30',
                **{'view-box':'-2.25 4 2.25 -4','begin-time':'0f','end-time':'89f'})
    SUB(c,'name').text='KIQ — Gym Run'
    bonelist=SUB(c,'bones')
    SUB(bonelist,'bone_root',type='bone_object',guid=stable_id(1))
    registry=json.loads((PROJECT/'layers/registration.json').read_text())
    timings={i:poses(i) for i in range(90)}
    regular=set(range(0,90,2))|{89}
    # Ground contact changes produce explicit hold/release keys between the regular samples.
    for f in range(1,90):
        if any(timings[f][1][k]['stance']!=timings[f-1][1][k]['stance'] for k in ('near','far')):
            regular.update((f-1,f))
    samples=sorted(regular)
    image(c,'background',(0,0,540,960))
    # Animate detail strictly inside the belt area, behind all feet and foreground rails.
    _,belt=group(c,'Belt movement')
    travel=0
    travel_by_frame=[]
    for f in range(90):
        travel_by_frame.append(travel)
        travel-=timings[f][1]['near']['speed']/FPS
    for row in range(2):
        for mark in range(8):
            layer=image(belt,'belt-streak',(0,0,1,1))
            values=[]
            for f,d in enumerate(travel_by_frame):
                x=55+(mark*45+row*17-d)%360
                y=625+row*10
                alpha=smooth((x-62)/16)*smooth((399-x)/19)*(.41+row*.10)
                values.append((f,x,y,alpha))
            for key,tag,make in (
                ('tl','vector',lambda x,y,a:units((x,y))),
                ('br','vector',lambda x,y,a:units((x+16,y+1.8))),
                ('amount','real',lambda x,y,a:a),
            ):
                node=layer.find(f'param[@name="{key}"]')
                node.clear()
                node.set('name',key)
                animated(node,tag,[(f,make(x,y,a)) for f,x,y,a in values],'constant')
    image(c,'shadow',(138,617,333,650),.64)
    layers=('rear_leg','trainer_far','far_arm','front_leg','trainer','jacket','antenna','head','blink','towel','near_arm')
    idn=2
    for art in layers:
        g,contents=group(c,art)
        if art=='blink':
            amount=g.find('param[@name="amount"]')
            amount.clear()
            amount.set('name','amount')
            animated(amount,'real',[(f,1 if f in BLINKS else 0) for f in (0,18,19,20,21,22,56,57,58,59,60,89)],'constant')
        x0,y0,x1,y1=registry[art]
        rect=(*reg((x0,y0)),*reg((x1,y1)))
        image(contents,art,rect)
        deform=SUB(contents,'layer',type='skeleton_deformation',active='true',version='0.2',desc=f'{art} | raster mesh')
        param(deform,'amount','real',1)
        param(deform,'blend_method','integer',1)
        param(deform,'point1','vector',units((rect[0]-3,rect[1]-3)))
        param(deform,'point2','vector',units((rect[2]+3,rect[3]+3)))
        subdivisions=14 if art in ('head','blink','trainer','trainer_far') else 20
        param(deform,'x_subdivisions','integer',subdivisions)
        param(deform,'y_subdivisions','integer',subdivisions+6)
        pairs=SUB(SUB(deform,'param',name='bones'),'static_list',type=PAIR)
        ref,radius=ART[art]
        rest=list(map(reg,ref))
        for j in range(len(rest)-1):
            bone(bonelist,idn,f'{art} rest {j}',[(0,segment(rest,j))],radius/120,False)
            bone(bonelist,idn+1,f'{art} pose {j}',[(f,segment(timings[f][0][art],j)) for f in samples],radius/120,True)
            p=SUB(SUB(pairs,'entry'),'composite',type=PAIR)
            SUB(SUB(p,'first'),'bone',type='bone_object',guid=stable_id(idn))
            SUB(SUB(p,'second'),'bone',type='bone_object',guid=stable_id(idn+1))
            idn+=2
    image(c,'foreground',tuple(registry['foreground']))
    E.indent(c)
    E.ElementTree(c).write(PROJECT/'kiq-gym-run.sif',encoding='UTF-8',xml_declaration=True)
    (ROOT/'motion/kiq-gym-run.json').write_text(json.dumps(dict(fps=FPS,frames=90,key_frames=samples,
        controls=[dict(frame=f,layers=p,contact=a,body=g) for f,(p,a,g) in timings.items()]),indent=2)+'\n')


if __name__=='__main__':
    build()
