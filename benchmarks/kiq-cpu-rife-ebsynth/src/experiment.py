"""Run installed RIFE and EbSynth CLIs on the pinned KIQ production input."""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

BENCH = Path(__file__).resolve().parents[1]
REPO = BENCH.parents[1]
LAB = Path(os.environ.get('KIQ_COMPARE_WORK', REPO.parent/'work'))
TOOLS = Path(os.environ.get('KIQ_COMPARE_TOOLS', REPO.parent/'tools'))
EVIDENCE = BENCH/'evidence'
OUT = BENCH/'output'
INPUTS = BENCH/'inputs'
MODEL = TOOLS/'rife/rife-ncnn-vulkan-20221029-ubuntu/rife-v4.6'
RIFE = MODEL.parent/'rife-ncnn-vulkan'
EB = TOOLS/'ebsynth/bin/ebsynth'
ORIGINAL = REPO/'output/kiq-gym-run-3s.mp4'
SIZE = (360,640)
ROI = (50,157,307,448)
FRAME_COUNT = 90


def write_json(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def path_for(folder,n):
    return folder/f'{n:04}.png'


def image(path):
    with Image.open(path) as im:
        return im.convert('RGB')


def cpu_env(n=4):
    # Explicit CPU modes are still passed to both application CLIs.
    return dict(os.environ,OMP_NUM_THREADS=str(n),OMP_DYNAMIC='FALSE',
                VK_DRIVER_FILES=str(LAB/'no-vulkan-drivers.json'),CUDA_VISIBLE_DEVICES='')


def measured(cmd, log, env=None):
    start=time.monotonic()
    with log.open('wb') as handle:
        handle.write((' '.join(map(str,cmd))+'\n').encode())
        handle.flush()
        proc=subprocess.Popen(list(map(str,cmd)),stdout=handle,stderr=subprocess.STDOUT,env=env)
        _,status,usage=os.wait4(proc.pid,0)
        proc.returncode=os.waitstatus_to_exitcode(status)
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode,cmd)
    elapsed=time.monotonic()-start
    total=usage.ru_utime+usage.ru_stime
    return dict(wall_s=elapsed,cpu_s=total,average_cores=total/elapsed,peak_rss_bytes=usage.ru_maxrss*1024)


def summarize(values):
    wall=sum(r['wall_s'] for r in values)
    cpu=sum(r['cpu_s'] for r in values)
    return dict(wall_s=wall,cpu_s=cpu,average_cores=cpu/wall,peak_rss_bytes=max(r['peak_rss_bytes'] for r in values))


def plate():
    # Compose a stationary registered key from 01's original raster cutouts.
    # This uses the production register, not a new motion renderer.
    layers=REPO/'project/layers'
    bounds=json.loads((layers/'registration.json').read_text())
    canvas=image(REPO/'originals/06_empty_treadmill_background.png').resize(SIZE,Image.Resampling.LANCZOS).convert('RGBA')

    def point(x,y):
        return ((242+(x-566)*.58)*2/3,(552+(y-505)*.58)*2/3)

    for name in ('rear_leg','front_leg','far_arm','jacket','antenna','head','towel','near_arm','trainer','foreground'):
        x0,y0,x1,y1=bounds[name]
        a,b,c,d=(x0*2/3,y0*2/3,x1*2/3,y1*2/3) if name=='foreground' else (*point(x0,y0),*point(x1,y1))
        with Image.open(layers/f'{name}.png') as original:
            layer=original.convert('RGBA').resize((round(c-a),round(d-b)),Image.Resampling.LANCZOS)
        canvas.alpha_composite(layer,(round(a),round(b)))
    canvas.convert('RGB').save(INPUTS/'ebsynth-source-plate.png')
    return canvas.convert('RGB')


def guides(img, colpath, edgepath):
    color=img.filter(ImageFilter.GaussianBlur(.8))
    color.save(colpath)
    edge=ImageOps.grayscale(color).filter(ImageFilter.FIND_EDGES)
    edge=np.asarray(edge).copy()
    edge[[0,-1],:]=0
    edge[:,[0,-1]]=0
    Image.fromarray(edge).save(edgepath)


def prep():
    start=time.monotonic()
    for p in (LAB,EVIDENCE,INPUTS,OUT):
        p.mkdir(parents=True,exist_ok=True)
    truth=LAB/'truth'
    truth.mkdir(exist_ok=True)
    decoding=measured(['ffmpeg','-v','error','-nostdin','-y','-i',ORIGINAL,
                       '-vf','scale=360:640:flags=lanczos','-threads','2','-start_number','0',truth/'%04d.png'],
                      EVIDENCE/'decode.log')
    assert [p.stem for p in sorted(truth.glob('*.png'))]==[f'{n:04}' for n in range(90)]
    style=plate().crop(ROI)
    style.save(INPUTS/'ebsynth-style.png')
    guides(style,INPUTS/'ebsynth-source-guide.png',INPUTS/'ebsynth-source-edge.png')
    # Fixed crop windows put the published pose illustrations on equal canvases.
    specs={'01-running':('01_KIQ_master_treadmill.png',(464,0,1290,911)),
           '03-running':('03_KIQ_running_pose.png',(479,0,1170,760)),
           '05-stretching':('05_KIQ_stretching.png',(249,11,1190,1069))}
    for slug,(name,box) in specs.items():
        crop=image(REPO/'originals'/name).crop(box)
        anchor=ImageOps.fit(crop,(320,352),Image.Resampling.LANCZOS)
        anchor.save(INPUTS/f'{slug}.png')
    target=LAB/'target-guides'
    target.mkdir(exist_ok=True)
    for n in range(FRAME_COUNT):
        crop=image(path_for(truth,n)).crop(ROI)
        guides(crop,target/f'{n:04}-rgb.png',target/f'{n:04}-edge.png')
    write_json(EVIDENCE/'preparation.json',dict(wall_s=time.monotonic()-start,decode=decoding,
         roi=ROI,full_internal_size=SIZE,keyframe_crops=specs,original_mp4_sha256=sha(ORIGINAL),
         style_paths=[p.name for p in sorted(INPUTS.glob('*.png'))]))


def rife_command():
    return [RIFE,'-g','-1','-j','1:3:1','-m',MODEL]


def run_rife(source_name,mode):
    source=LAB/source_name
    anchors=LAB/f'{mode}-anchors'
    raw=LAB/f'{mode}-native'
    build=LAB/mode
    for folder in (anchors,raw,build):
        folder.mkdir(exist_ok=True)
    # This upstream CPU build corrupts rows at width 360. The measured
    # 32-pixel-aligned input avoids that bug without changing the image scale.
    width,height=SIZE
    extra=(-width)%32
    for n in range(0,90,2):
        pixels=np.asarray(image(path_for(source,n)))
        pad=np.pad(pixels,((0,(-height)%32),(0,extra),(0,0)),mode='edge')
        Image.fromarray(pad).save(path_for(anchors,n),compress_level=1)
    result=measured(rife_command()+['-i',anchors,'-o',raw,'-n','90','-f','%04d.png'],
                    EVIDENCE/f'{mode}-native.log',cpu_env(3))
    assert sorted(p.name for p in raw.glob('*.png'))==[f'{n:04}.png' for n in range(1,91)]
    # Native output starts at 1. Keep genuine anchors and the genuine final
    # frame. RIFE clamps its last sample, since anchor 88 has no 90 neighbor.
    for n in range(90):
        if n%2 and n<89:
            image(path_for(raw,n+1)).crop((0,0,width,height)).save(path_for(build,n),compress_level=1)
        else:
            shutil.copyfile(path_for(source,n),path_for(build,n))
    write_json(EVIDENCE/f'{mode}-render.json',dict(**result,native_midpoints=44,
               unchanged_anchors=46,padded_size=[width+extra,height+(-height)%32],args='-g -1 -j 1:3:1 -m rife-v4.6 -n 90'))


def key_rife():
    results={}
    for target in ('03-running','05-stretching'):
        results[target]=[]
        for step in (.25,.5,.75):
            dst=EVIDENCE/f'rife-art-{target}-{round(step*100):02}.png'
            stats=measured(rife_command()+['-0',INPUTS/'01-running.png','-1',INPUTS/f'{target}.png',
                        '-s',str(step),'-o',dst],EVIDENCE/f'rife-art-{target}-{round(step*100):02}.log',cpu_env(3))
            results[target].append(dict(t=step,**stats,sha256=sha(dst)))
    write_json(EVIDENCE/'rife-art-render.json',results)


def eb_frames():
    truth=LAB/'truth'
    target=LAB/'target-guides'
    raw=LAB/'ebsynth-native'
    dest=LAB/'ebsynth'
    logs=LAB/'ebsynth-logs'
    for p in (raw,dest,logs):
        p.mkdir(exist_ok=True)
    weights=('-weight','5.0')
    args=('-backend','cpu','-patchsize','5','-pyramidlevels','4','-searchvoteiters','3','-patchmatchiters','3','-uniformity','1800')
    records=[]
    # A pixel-aligned smooth transition preserves the original guide exterior.
    # The blend is only at the rectangular ROI boundary, not on the character.
    mask=Image.new('L',(ROI[2]-ROI[0],ROI[3]-ROI[1]),0)
    ImageDraw.Draw(mask).rectangle((7,7,mask.width-8,mask.height-8),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(2.1))
    start=time.monotonic()
    for n in range(90):
        crop=path_for(raw,n)
        rgb=target/f'{n:04}-rgb.png'
        edge=target/f'{n:04}-edge.png'
        cmd=[EB,'-style',INPUTS/'ebsynth-style.png','-guide',INPUTS/'ebsynth-source-guide.png',rgb,*weights,
             '-guide',INPUTS/'ebsynth-source-edge.png',edge,'-weight','0.95','-output',crop,*args]
        stats=measured(cmd,logs/f'{n:04}.log',cpu_env())
        if 'backend: cpu' not in (logs/f'{n:04}.log').read_text().lower():
            raise RuntimeError(f'EbSynth did not report CPU backend at frame {n}')
        out=image(path_for(truth,n))
        transferred=image(crop)
        assert transferred.size==mask.size
        out.paste(transferred,ROI[:2],mask)
        out.save(path_for(dest,n),compress_level=1)
        records.append(dict(frame=n,**stats))
        if n%15==14:
            print(f'EbSynth {n+1}/90 frames, {time.monotonic()-start:.1f}s',flush=True)
    write_json(EVIDENCE/'ebsynth-render.json',dict(**summarize(records),stage_wall_s=time.monotonic()-start,
               native_inputs=90,args=args,cpu_backend_confirmed_frames=90,frame_costs=records))
    for n in (0,20,59,89):
        shutil.copyfile(logs/f'{n:04}.log',EVIDENCE/f'ebsynth-frame-{n:04}.log')


def encode():
    for mode in ('rife','ebsynth-rife'):
        measured_json=EVIDENCE/f'{mode}-render.json'
        assert measured_json.exists() and json.loads(measured_json.read_text())['padded_size']==[384,640], mode
    for kind in ('rife','ebsynth','ebsynth-rife'):
        dst=OUT/f'kiq-{kind}-3s.mp4'
        info=measured(['ffmpeg','-v','error','-nostdin','-y','-framerate','30','-start_number','0',
                       '-i',LAB/kind/'%04d.png','-vf','scale=1080:1920:flags=lanczos','-c:v','libx264',
                       '-preset','fast','-crf','18','-profile:v','high','-level:v','4.1','-threads','4',
                       '-pix_fmt','yuv420p','-movflags','+faststart',dst],EVIDENCE/f'{kind}-encode.log')
        stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
                                           '-show_streams','-of','json',dst]))['streams'][0]
        assert (stream['width'],stream['height'],stream['avg_frame_rate'],stream['nb_read_frames'],float(stream['duration']))==(1080,1920,'30/1','90',3.)
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',dst,'-f','null','-'],check=True)
        write_json(EVIDENCE/f'{kind}-encode.json',dict(**info,sha256=sha(dst),byte_size=dst.stat().st_size,
                   decode_errors=0,ffprobe=stream))


if __name__=='__main__':
    args=ArgumentParser(description=__doc__)
    args.add_argument('stage',choices=('prep','rife','rife-keys','ebsynth','combo','encode'))
    which=args.parse_args().stage
    {'prep':prep,'rife':lambda:run_rife('truth','rife'),'rife-keys':key_rife,
     'ebsynth':eb_frames,'combo':lambda:run_rife('ebsynth','ebsynth-rife'),'encode':encode}[which]()
